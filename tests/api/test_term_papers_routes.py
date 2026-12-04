import re

from tests.api.test_modules_routes import _login


def _as(client, make_user, email, role="student"):
    make_user(email, role=role)
    return {"X-CSRF-Token": _login(client, email)}


def _proposal(client, h):
    r = client.post("/proposals", data={"title": "Idea", "description": "d"}, headers=h)
    return int(re.search(r"/proposals/(\d+)\"", r.text).group(1))


def test_flow(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    pid = _proposal(client, h)
    assert "Start term paper" in client.get(f"/proposals/{pid}").text
    r = client.post(f"/proposals/{pid}/term-paper", data={"title": "TP", "github_repo_url": "https://github.com/x/y", "description": "**hi**"}, headers=h)
    tid = int(r.headers["HX-Redirect"].rsplit("/", 1)[1])
    assert "taken" in client.get(f"/proposals/{pid}").text and "Start term paper" not in client.get(f"/proposals/{pid}").text
    assert f"/term-papers/{tid}" in client.get(f"/proposals/{pid}").text
    page = client.get(f"/term-papers/{tid}")
    assert "<strong>hi</strong>" in page.text and "Delete" in page.text
    assert "TP" in client.get("/term-papers").text
    r = client.post(f"/term-papers/{tid}", data={"title": "TP2", "github_repo_url": "https://github.com/x/z"}, headers=h)
    assert "TP2" in r.text
    assert client.post(f"/term-papers/{tid}", data={"title": "x", "github_repo_url": "http://bad"}, headers=h).status_code == 422
    assert client.post(f"/proposals/{pid}/term-paper", data={"title": "again", "github_repo_url": "https://e.org"}, headers=h).status_code == 409
    r = client.delete(f"/term-papers/{tid}", headers=h)
    assert r.status_code == 200 and r.headers["HX-Redirect"] == "/term-papers"
    assert "Start term paper" in client.get(f"/proposals/{pid}").text
    assert client.get(f"/term-papers/{tid}").status_code == 404


def test_other_users_and_professor(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    pid = _proposal(client, h)
    r = client.post(f"/proposals/{pid}/term-paper", data={"title": "TP", "github_repo_url": "https://github.com/x/y"}, headers=h)
    tid = r.headers["HX-Redirect"].rsplit("/", 1)[1]
    client.post("/logout", headers=h)
    h2 = _as(client, make_user, "bob@example.com")
    page = client.get(f"/term-papers/{tid}")
    assert page.status_code == 200 and "Delete" not in page.text
    assert client.post(f"/term-papers/{tid}", data={"title": "x", "github_repo_url": "https://e.org"}, headers=h2).status_code == 403
    assert client.delete(f"/term-papers/{tid}", headers=h2).status_code == 403
    client.post("/logout", headers=h2)
    hp = _as(client, make_user, "prof@example.com", "professor")
    assert client.delete(f"/term-papers/{tid}", headers=hp).status_code == 200


def test_anonymous_is_401(client):
    assert client.get("/term-papers").status_code == 401
