import re

from tests.api.test_modules_routes import _login


def _setup(client, make_user):
    make_user("ta@example.com", role="TA")
    h = {"X-CSRF-Token": _login(client, "ta@example.com")}
    client.post("/modules", data={"module_name": "M1"}, headers=h)
    r = client.post("/modules", data={"module_name": "M2"}, headers=h)
    m1, m2 = [int(i) for i in re.findall(r"/modules/(\d+)/papers", r.text)]
    return h, m1, m2


def test_staff_flow(client, make_user):
    h, m1, m2 = _setup(client, make_user)
    for t in ("Alpha", "Beta"):
        r = client.post(f"/modules/{m1}/papers", data={"title": t, "paper_url": "https://e.org/x", "doi": ""}, headers=h)
    assert r.text.index("Alpha") < r.text.index("Beta")
    a, b = [int(i) for i in re.findall(r"/papers/(\d+)/move", r.text)][::4]
    r = client.post(f"/papers/{b}/move", data={"direction": "up"}, headers=h)
    assert r.text.index("Beta") < r.text.index("Alpha")
    r = client.post(f"/papers/{a}/move", data={"module_id": m2}, headers=h)
    assert r.status_code == 200
    r = client.post(f"/papers/{a}/move", data={}, headers=h)
    assert r.status_code == 422
    r = client.post(f"/papers/{a}", data={"title": "Alpha2", "paper_url": "https://e.org/x", "abstract": "**hi**",
                                          "doi": "10.1/x"}, headers=h)
    assert r.status_code == 422  # DOI too short
    r = client.post(f"/papers/{a}", data={"title": "Alpha2", "paper_url": "https://e.org/x", "abstract": "**hi**",
                                          "doi": "10.1234/x"}, headers=h)
    assert "Alpha2" in r.text and "<strong>hi</strong>" in r.text
    page = client.get(f"/papers/{a}")
    assert "0 discussions" in page.text and "Delete" in page.text
    r = client.delete(f"/papers/{a}", headers=h)
    assert r.status_code == 200 and r.headers["HX-Redirect"] == "/modules"
    assert client.get(f"/papers/{a}").status_code == 404


def test_locked_module_gives_409(client, make_user):
    h, m1, _ = _setup(client, make_user)
    client.post(f"/modules/{m1}", data={"module_name": "M1", "ordering_locked": "true"}, headers=h)
    r = client.post(f"/modules/{m1}/papers", data={"title": "T", "paper_url": "https://e.org/x"}, headers=h)
    assert r.status_code == 409 and "locked" in r.text


def test_student_views_but_cannot_write_and_anonymous_is_401(client, make_user):
    h, m1, _ = _setup(client, make_user)
    r = client.post(f"/modules/{m1}/papers", data={"title": "T", "paper_url": "https://e.org/x"}, headers=h)
    pid = int(re.search(r"/papers/(\d+)\"", r.text).group(1))
    client.post("/logout", headers=h)
    assert client.get(f"/papers/{pid}").status_code == 401
    make_user("st@example.com")
    sh = {"X-CSRF-Token": _login(client, "st@example.com")}
    page = client.get(f"/papers/{pid}")
    assert page.status_code == 200 and "Delete" not in page.text
    assert client.post(f"/papers/{pid}/move", data={"direction": "down"}, headers=sh).status_code == 403
    assert client.delete(f"/papers/{pid}", headers=sh).status_code == 403
