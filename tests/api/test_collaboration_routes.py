import re

from tests.api.test_modules_routes import _login


def _as(client, make_user, email):
    make_user(email)
    return {"X-CSRF-Token": _login(client, email)}


def _switch(client, h, email):
    client.post("/logout", headers=h)
    return {"X-CSRF-Token": _login(client, email)}


def _term_paper(client, make_user):
    ho = _as(client, make_user, "owner@example.com")
    r = client.post("/proposals", data={"title": "Idea", "description": "d"}, headers=ho)
    pid = int(re.search(r"/proposals/(\d+)\"", r.text).group(1))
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
