import re

from tests.api.test_modules_routes import _login


def _paper(client, make_user):
    make_user("ta@example.com", role="TA")
    h = {"X-CSRF-Token": _login(client, "ta@example.com")}
    r = client.post("/modules", data={"module_name": "M"}, headers=h)
    mid = re.search(r"/modules/(\d+)/papers", r.text).group(1)
    r = client.post(f"/modules/{mid}/papers", data={"title": "P", "paper_url": "https://e.org/x"}, headers=h)
    pid = int(re.search(r"/papers/(\d+)\"", r.text).group(1))
    client.post("/logout", headers=h)
    return pid


def _as(client, make_user, email, role="student"):
    if role == "student":
        make_user(email)
    return {"X-CSRF-Token": _login(client, email)}


def test_student_flow_and_ownership(client, make_user):
    pid = _paper(client, make_user)
    h = _as(client, make_user, "ann@example.com")
    r = client.post(f"/papers/{pid}/discussions", data={"title": "Why?", "body": "**hmm**"}, headers=h)
    assert "Why?" in r.text
    did = int(re.search(r"/discussions/(\d+)\"", r.text).group(1))
    assert "Why?" in client.get(f"/papers/{pid}").text
    r = client.post(f"/discussions/{did}/comments", data={"body": "first"}, headers=h)
    cid = int(re.search(r"/comments/(\d+)\"", r.text).group(1))
    r = client.post(f"/discussions/{did}/comments", data={"body": "reply!", "parent_comment_id": cid}, headers=h)
    assert "reply!" in r.text
    r = client.post(f"/comments/{cid}", data={"body": "**edited**"}, headers=h)
    assert "<strong>edited</strong>" in r.text and "edited" in r.text
    r = client.delete(f"/comments/{cid}", headers=h)  # has a reply
    assert r.status_code == 409 and "replies" in r.text
    # another student
    client.post("/logout", headers=h)
    h2 = _as(client, make_user, "bob@example.com")
    assert client.post(f"/discussions/{did}", data={"title": "x", "body": "y"}, headers=h2).status_code == 403
    assert client.post(f"/comments/{cid}", data={"body": "x"}, headers=h2).status_code == 403
    assert client.delete(f"/discussions/{did}", headers=h2).status_code == 403
    # author cannot delete once others commented
    client.post(f"/discussions/{did}/comments", data={"body": "bob here"}, headers=h2)
    client.post("/logout", headers=h2)
    h = {"X-CSRF-Token": _login(client, "ann@example.com")}
    r = client.delete(f"/discussions/{did}", headers=h)
    assert r.status_code == 409 and "commented" in r.text


def test_staff_moderation_and_redirect(client, make_user):
    pid = _paper(client, make_user)
    h = _as(client, make_user, "ann@example.com")
    r = client.post(f"/papers/{pid}/discussions", data={"title": "T", "body": "b"}, headers=h)
    did = int(re.search(r"/discussions/(\d+)\"", r.text).group(1))
    client.post(f"/discussions/{did}/comments", data={"body": "c"}, headers=h)
    client.post("/logout", headers=h)
    th = {"X-CSRF-Token": _login(client, "ta@example.com")}
    r = client.delete(f"/discussions/{did}", headers=th)
    assert r.status_code == 200 and r.headers["HX-Redirect"] == f"/papers/{pid}"
    assert client.get(f"/discussions/{did}").status_code == 404


def test_anonymous_is_401(client):
    assert client.get("/discussions/1").status_code == 401


def _thread_with_replies(client, make_user, depth=1):
    pid = _paper(client, make_user)
    h = _as(client, make_user, "ann@example.com")
    r = client.post(f"/papers/{pid}/discussions", data={"title": "<b>Why?</b>", "body": "<script>x</script> body"}, headers=h)
    did = int(re.search(r"/discussions/(\d+)\"", r.text).group(1))
    r = client.post(f"/discussions/{did}/comments", data={"body": "top"}, headers=h)
    parent = int(re.search(r"/comments/(\d+)\"", r.text).group(1))
    for level in range(depth):
        r = client.post(f"/discussions/{did}/comments", data={"body": f"level {level}", "parent_comment_id": parent}, headers=h)
        parent = max(int(i) for i in re.findall(r"/comments/(\d+)\"", r.text))
    return pid, did, h


def test_list_shows_role_badge_count_and_escapes_content(client, make_user):
    pid, did, _ = _thread_with_replies(client, make_user)
    page = client.get(f"/papers/{pid}").text
    assert "student</span>" in page and "&lt;b&gt;Why?&lt;/b&gt;" in page and "<script>" not in page
    assert 'maxlength="200"' in page and "Start discussion" in page


def test_empty_states(client, make_user):
    pid = _paper(client, make_user)
    _as(client, make_user, "ann@example.com")
    assert "No discussions yet." in client.get(f"/papers/{pid}").text


def test_thread_page_breadcrumb_badges_and_author_marker(client, make_user):
    pid, did, _ = _thread_with_replies(client, make_user)
    page = client.get(f"/discussions/{did}").text
    assert f'href="/papers/{pid}"' in page and 'href="/modules">M</a>' in page and "Discussion</li>" in page
    assert page.count(">Author</span>") == 2 and "student</span>" in page  # her two comments carry the author marker
    assert "&lt;script&gt;" in page and "<script>x" not in page


def test_thread_controls_by_viewer(client, make_user):
    pid, did, h = _thread_with_replies(client, make_user)
    author_view = client.get(f"/discussions/{did}").text
    assert 'aria-label="Delete discussion"' in author_view and 'aria-label="Edit discussion"' in author_view and "bi-pencil" in author_view
    client.post("/logout", headers=h)
    _as(client, make_user, "bob@example.com")
    other = client.get(f"/discussions/{did}").text
    assert 'aria-label="Delete discussion"' not in other and 'aria-label="Edit discussion"' not in other and "Reply" in other
    client.cookies.clear()
    make_user("prof@example.com", role="professor")
    _login(client, "prof@example.com")
    staff = client.get(f"/discussions/{did}").text
    assert 'aria-label="Delete discussion"' in staff and 'aria-label="Edit discussion"' not in staff


def test_deep_replies_stop_indenting(client, make_user):
    _, did, _ = _thread_with_replies(client, make_user, depth=7)
    assert client.get(f"/discussions/{did}").text.count('class="comment-reply ') == 4


def test_thread_without_comments_shows_empty_state(client, make_user):
    pid = _paper(client, make_user)
    h = _as(client, make_user, "ann@example.com")
    r = client.post(f"/papers/{pid}/discussions", data={"title": "T", "body": "b"}, headers=h)
    did = int(re.search(r"/discussions/(\d+)\"", r.text).group(1))
    assert "No comments yet." in client.get(f"/discussions/{did}").text
