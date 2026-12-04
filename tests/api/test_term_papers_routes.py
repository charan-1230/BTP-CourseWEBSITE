import re

from tests.api.test_modules_routes import _login
from tests.helpers import created_id


def _as(client, make_user, email, role="student"):
    make_user(email, role=role)
    return {"X-CSRF-Token": _login(client, email)}


def _proposal(client, h):
    r = client.post("/proposals", data={"title": "Idea", "description": "d"}, headers=h)
    return created_id(r)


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


def test_list_shows_owner_proposal_and_repository_and_empty_state(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    assert "No term papers yet." in client.get("/term-papers").text and 'href="/proposals"' in client.get("/term-papers").text
    pid = _proposal(client, h)
    client.post(f"/proposals/{pid}/term-paper", data={"title": "TP", "github_repo_url": "https://github.com/x/y"}, headers=h)
    page = client.get("/term-papers").text
    assert "by Test User" in page and f'href="/proposals/{pid}"' in page and 'href="https://github.com/x/y"' in page


def test_detail_layout_by_viewer(client, make_user):
    ho = _as(client, make_user, "owner@example.com")
    pid = _proposal(client, ho)
    r = client.post(f"/proposals/{pid}/term-paper", data={"title": "TP", "github_repo_url": "https://github.com/x/y"}, headers=ho)
    tid = created_id(r)
    own = client.get(f"/term-papers/{tid}").text
    assert 'class="breadcrumb-item"><a href="/term-papers">Term papers</a>' in own and "Open repository" in own
    assert 'aria-label="Edit term paper"' in own and 'aria-label="Delete term paper"' in own and "Manage" not in own and "arrive in a later version" in own and "Based on proposal" in own
    assert "Term paper saved." in client.post(f"/term-papers/{tid}", data={"title": "TP2", "github_repo_url": "https://github.com/x/y"}, headers=ho).headers["HX-Trigger-After-Swap"]
    client.post("/logout", headers=ho)
    _as(client, make_user, "bob@example.com")
    other = client.get(f"/term-papers/{tid}").text
    assert 'aria-label="Edit term paper"' not in other and 'aria-label="Delete term paper"' not in other and "Manage" not in other
    client.post("/logout", headers={"X-CSRF-Token": ""})
    _as(client, make_user, "prof@example.com", "professor")
    prof = client.get(f"/term-papers/{tid}").text
    assert 'aria-label="Delete term paper"' in prof and 'aria-label="Edit term paper"' not in prof


def test_search_filters_by_title_and_description(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    for title, desc in (("Raft visualiser", "leader election"), ("Clock study", "50% drift_rate")):
        pid = _proposal(client, h)
        client.post(f"/proposals/{pid}/term-paper", data={"title": title, "description": desc, "github_repo_url": "https://github.com/x/y"}, headers=h)

    def found(q):
        table = client.get("/term-papers", params={"q": q}).text.split('id="term-papers-table"')[1]
        return [t for t in ("Raft visualiser", "Clock study") if t in table]

    assert found("RAFT") == ["Raft visualiser"] and found("election") == ["Raft visualiser"]
    assert found("50%") == ["Clock study"] and found("drift_rate") == ["Clock study"]  # % and _ are taken literally
    assert found("%") == ["Clock study"] and found("") == ["Raft visualiser", "Clock study"] or found("") == ["Clock study", "Raft visualiser"]
    assert "No term papers match your search." in client.get("/term-papers", params={"q": "zzz"}).text


def test_search_box_has_icon_and_no_dropdown(client, make_user):
    _as(client, make_user, "ann@example.com")
    page = client.get("/term-papers").text
    assert 'class="input-group"' in page and 'aria-label="Search"' in page and "bi-search" in page and "<select" not in page
