import re

from tests.api.test_modules_routes import _login


def _as(client, make_user, email, role="student"):
    make_user(email, role=role)
    return {"X-CSRF-Token": _login(client, email)}


def test_flow(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    r = client.post("/proposals", data={"title": "Graph nets", "description": "**why**", "reference_links": "https://e.org/p"}, headers=h)
    pid = int(re.search(r"/proposals/(\d+)\"", r.text).group(1))
    client.post("/proposals", data={"title": "Other thing", "description": "d"}, headers=h)
    page = client.get("/proposals", params={"q": "graph"})
    assert "Graph nets" in page.text and "Other thing" not in page.text.split('id="proposals-table"')[1].split("New proposal")[0]
    assert "available" in client.get("/proposals", params={"status": "available"}).text
    detail = client.get(f"/proposals/{pid}")
    assert "<strong>why</strong>" in detail.text and 'href="https://e.org/p"' in detail.text and "Delete" in detail.text
    r = client.post(f"/proposals/{pid}", data={"title": "Graph nets v2", "description": "d2"}, headers=h)
    assert "Graph nets v2" in r.text and "edited" in r.text
    assert client.post(f"/proposals/{pid}", data={"title": "x", "description": "y", "reference_links": "http://bad"}, headers=h).status_code == 422
    r = client.delete(f"/proposals/{pid}", headers=h)
    assert r.status_code == 200 and r.headers["HX-Redirect"] == "/proposals"
    assert client.get(f"/proposals/{pid}").status_code == 404


def test_others_cannot_edit_or_delete_and_professor_can_delete(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    r = client.post("/proposals", data={"title": "T", "description": "d"}, headers=h)
    pid = int(re.search(r"/proposals/(\d+)\"", r.text).group(1))
    client.post("/logout", headers=h)
    h2 = _as(client, make_user, "bob@example.com")
    page = client.get(f"/proposals/{pid}")
    assert page.status_code == 200 and "Delete" not in page.text
    assert client.post(f"/proposals/{pid}", data={"title": "x", "description": "y"}, headers=h2).status_code == 403
    assert client.delete(f"/proposals/{pid}", headers=h2).status_code == 403
    client.post("/logout", headers=h2)
    hp = _as(client, make_user, "prof@example.com", "professor")
    assert client.delete(f"/proposals/{pid}", headers=hp).status_code == 200


def test_anonymous_is_401(client):
    assert client.get("/proposals").status_code == 401
