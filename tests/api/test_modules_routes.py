import re


def _login(client, email, password="pw"):
    token = re.search(r'name="csrf_token" value="([^"]+)"', client.get("/login").text).group(1)
    client.post("/login", data={"email": email, "password": password, "csrf_token": token})
    return re.search(r'name="csrf_token" value="([^"]+)"', client.get("/").text).group(1)


def test_student_reads_but_cannot_write(client, make_user):
    make_user("st@example.com")
    token = _login(client, "st@example.com")
    r = client.get("/modules")
    assert r.status_code == 200 and "Add module" not in r.text
    r = client.post("/modules", data={"module_name": "X"}, headers={"X-CSRF-Token": token})
    assert r.status_code == 403


def test_anonymous_gets_401(client):
    assert client.get("/modules").status_code == 401


def test_staff_flow(client, make_user):
    make_user("ta@example.com", role="TA")
    h = {"X-CSRF-Token": _login(client, "ta@example.com")}
    assert "Add module" in client.get("/modules").text
    for n in ("Alpha", "Beta"):
        r = client.post("/modules", data={"module_name": n, "module_description": "**bold**"}, headers=h)
    assert r.text.index("Alpha") < r.text.index("Beta") and "<strong>bold</strong>" in r.text
    ids = [int(i) for i in re.findall(r"/modules/(\d+)/move", r.text)][::2]
    r = client.post(f"/modules/{ids[1]}/move", data={"direction": "up"}, headers=h)
    assert r.text.index("Beta") < r.text.index("Alpha")
    r = client.post(f"/modules/{ids[0]}", data={"module_name": "Alpha", "ordering_locked": "true"}, headers=h)
    assert "locked" in r.text
    r = client.delete(f"/modules/{ids[0]}", headers=h)
    assert r.status_code == 409 and "locked" in r.text
    client.post(f"/modules/{ids[0]}", data={"module_name": "Alpha"}, headers=h)
    r = client.delete(f"/modules/{ids[0]}", headers=h)
    assert r.status_code == 200 and "Alpha" not in r.text
