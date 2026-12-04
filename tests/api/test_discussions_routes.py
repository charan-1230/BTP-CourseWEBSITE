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
