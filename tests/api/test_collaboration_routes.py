import re

from tests.api.test_modules_routes import _login
from tests.helpers import created_id


def _as(client, make_user, email):
    make_user(email)
    return {"X-CSRF-Token": _login(client, email)}


def _switch(client, h, email):
    client.post("/logout", headers=h)
    return {"X-CSRF-Token": _login(client, email)}


def _term_paper(client, make_user):
    ho = _as(client, make_user, "owner@example.com")
    r = client.post("/proposals", data={"title": "Idea", "description": "d"}, headers=ho)
    pid = created_id(r)
    r = client.post(f"/proposals/{pid}/term-paper", data={"title": "TP", "github_repo_url": "https://github.com/x/y"}, headers=ho)
    return int(r.headers["HX-Redirect"].rsplit("/", 1)[1]), ho


def test_full_flow(client, make_user):
    tid, ho = _term_paper(client, make_user)
    make_user("bob@example.com")
    hb = _switch(client, ho, "bob@example.com")
    assert "Request to collaborate" in client.get(f"/term-papers/{tid}").text
    r = client.post(f"/term-papers/{tid}/requests", data={"message": "<b>me</b>"}, headers=hb)
    assert "pending" in r.text and "&lt;b&gt;me&lt;/b&gt;" in r.text and "Request to collaborate" not in r.text
    rid = int(re.search(r"/collaboration-requests/(\d+)\"", r.text).group(1))  # cancel button
    assert client.post(f"/collaboration-requests/{rid}", data={"decision": "accept"}, headers=hb).status_code == 403
    ho = _switch(client, hb, "owner@example.com")
    r = client.post(f"/collaboration-requests/{rid}", data={"decision": "accept"}, headers=ho)
    assert "accepted" in r.text and "Remove" in r.text
    assert client.post(f"/collaboration-requests/{rid}", data={"decision": "accept"}, headers=ho).status_code == 409
    hb = _switch(client, ho, "bob@example.com")
    assert "Leave" in client.get(f"/term-papers/{tid}").text
    bob_id = int(re.search(r"/collaborators/(\d+)\"", client.get(f"/term-papers/{tid}").text).group(1))
    r = client.delete(f"/term-papers/{tid}/collaborators/{bob_id}", headers=hb)
    assert r.status_code == 200 and "No collaborators yet" in r.text
    r = client.post(f"/term-papers/{tid}/requests", data={}, headers=hb)  # rejoin = new request
    assert r.status_code == 200 and "pending" in r.text
    rid2 = int(re.search(r"/collaboration-requests/(\d+)\"", r.text).group(1))
    r = client.delete(f"/collaboration-requests/{rid2}", headers=hb)
    assert r.status_code == 200 and "pending" not in r.text


def test_permissions_and_errors(client, make_user):
    tid, ho = _term_paper(client, make_user)
    r = client.post(f"/term-papers/{tid}/requests", data={}, headers=ho)
    assert r.status_code == 409 and "own" in r.text
    make_user("bob@example.com")
    make_user("cat@example.com")
    hb = _switch(client, ho, "bob@example.com")
    client.post(f"/term-papers/{tid}/requests", data={}, headers=hb)
    assert client.post(f"/term-papers/{tid}/requests", data={}, headers=hb).status_code == 409
    hc = _switch(client, hb, "cat@example.com")
    assert client.delete(f"/term-papers/{tid}/collaborators/1", headers=hc).status_code == 403
    assert client.get(f"/term-papers/{tid}").text.count("pending") == 0  # cat cannot see bob's request


def test_anonymous_is_401(client):
    assert client.post("/term-papers/1/requests", data={}).status_code in (401, 403)


def test_panel_buttons_follow_the_viewer(client, make_user):
    tid, ho = _term_paper(client, make_user)
    make_user("bob@example.com")
    make_user("cat@example.com")
    hb = _switch(client, ho, "bob@example.com")
    r = client.post(f"/term-papers/{tid}/requests", data={"message": "hi"}, headers=hb)
    assert "Cancel" in r.text and "Accept" not in r.text and "Send request" not in r.text  # requester view
    hc = _switch(client, hb, "cat@example.com")
    page = client.get(f"/term-papers/{tid}").text
    assert "Send request" in page and 'hx-delete="/collaboration-requests' not in page and "Accept" not in page and ">hi</blockquote>" not in page
    _switch(client, hc, "owner@example.com")
    owner = client.get(f"/term-papers/{tid}").text
    assert "Accept" in owner and "Reject" in owner and "Request to collaborate" not in owner and 'hx-delete="/collaboration-requests' not in owner


def test_graded_term_paper_hides_membership_actions(client, make_user, db):
    from app.models import TermPaperReview, User

    tid, ho = _term_paper(client, make_user)
    ta = make_user("ta@example.com", role="TA")
    db.add(TermPaperReview(term_paper_id=tid, reviewer_user_id=ta.user_id, grade=9))
    db.commit()
    page = client.get(f"/term-papers/{tid}").text
    assert "graded; its collaborators can no longer change" in page and "Accept" not in page and "Edit details" not in page
    assert "has been graded and can no longer be changed" in page
    make_user("bob@example.com")
    _switch(client, ho, "bob@example.com")
    assert "Request to collaborate" not in client.get(f"/term-papers/{tid}").text


def test_owner_sees_who_left_or_was_removed(client, make_user):
    tid, ho = _term_paper(client, make_user)
    for name in ("bob", "cat"):
        make_user(f"{name}@example.com")
    rids = {}
    for name in ("bob", "cat"):
        hx = _switch(client, ho, f"{name}@example.com")
        r = client.post(f"/term-papers/{tid}/requests", data={}, headers=hx)
        rids[name] = int(re.search(r"/collaboration-requests/(\d+)\"", r.text).group(1))
    ho = _switch(client, hx, "owner@example.com")
    for rid in rids.values():
        client.post(f"/collaboration-requests/{rid}", data={"decision": "accept"}, headers=ho)
    assert "Left or removed" not in client.get(f"/term-papers/{tid}").text
    user_ids = {n: int(m) for n, m in zip(("bob", "cat"), re.findall(r"/collaborators/(\d+)\"", client.get(f"/term-papers/{tid}").text))}
    hb = _switch(client, ho, "bob@example.com")
    r = client.delete(f"/term-papers/{tid}/collaborators/{user_ids['bob']}", headers=hb)
    assert "Left or removed" not in r.text and "You left" in r.headers["HX-Trigger-After-Swap"]  # members do not see the list
    ho = _switch(client, hb, "owner@example.com")
    client.delete(f"/term-papers/{tid}/collaborators/{user_ids['cat']}", headers=ho)
    page = client.get(f"/term-papers/{tid}").text
    assert "Left or removed" in page and "left the term paper" in page and "removed by you" in page


def test_a_member_who_left_or_was_removed_sees_their_own_notice(client, make_user):
    tid, ho = _term_paper(client, make_user)
    for name in ("bob", "cat"):
        make_user(f"{name}@example.com")
    ids = {}
    for name in ("bob", "cat"):
        hx = _switch(client, ho, f"{name}@example.com")
        r = client.post(f"/term-papers/{tid}/requests", data={}, headers=hx)
        ids[name] = int(re.search(r"/collaboration-requests/(\d+)\"", r.text).group(1))
    ho = _switch(client, hx, "owner@example.com")
    for rid in ids.values():
        client.post(f"/collaboration-requests/{rid}", data={"decision": "accept"}, headers=ho)
    users = re.findall(r"/collaborators/(\d+)\"", client.get(f"/term-papers/{tid}").text)
    bob_id, cat_id = int(users[0]), int(users[1])
    hb = _switch(client, ho, "bob@example.com")
    assert "You left" not in client.get(f"/term-papers/{tid}").text
    client.delete(f"/term-papers/{tid}/collaborators/{bob_id}", headers=hb)
    assert "You left this term paper." in client.get(f"/term-papers/{tid}").text
    ho = _switch(client, hb, "owner@example.com")
    client.delete(f"/term-papers/{tid}/collaborators/{cat_id}", headers=ho)
    assert "You left" not in client.get(f"/term-papers/{tid}").text  # the owner sees the list, not a personal notice
    _switch(client, ho, "cat@example.com")
    assert "You were removed from this term paper by the owner." in client.get(f"/term-papers/{tid}").text
    make_user("dan@example.com")
    _switch(client, hb, "dan@example.com")
    page = client.get(f"/term-papers/{tid}").text
    assert "You left" not in page and "You were removed" not in page
