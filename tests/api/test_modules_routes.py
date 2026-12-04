import json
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


def _toast(r):
    return json.loads(r.headers.get("HX-Trigger-After-Swap") or r.headers["HX-Trigger"])["toast"]


def test_staff_flow(client, make_user):
    make_user("ta@example.com", role="TA")
    h = {"X-CSRF-Token": _login(client, "ta@example.com")}
    assert "Add module" in client.get("/modules").text
    for n in ("Alpha", "Beta"):
        r = client.post("/modules", data={"module_name": n, "module_description": "**bold**"}, headers=h)
    toast = _toast(r)
    assert toast["message"] == "Module added." and toast["kind"] == "success" and f'id="{toast["focus"]}"' in r.text
    assert r.text.index("Alpha") < r.text.index("Beta") and "<strong>bold</strong>" in r.text
    ids = [int(i) for i in re.findall(r'data-module="(\d+)"', r.text)]
    r = client.post(f"/modules/{ids[0]}", data={"module_name": "Alpha2"}, headers=h)
    assert "Alpha2" in r.text and _toast(r)["message"] == "Module saved."
    r = client.delete(f"/modules/{ids[0]}", headers=h)
    assert r.status_code == 200 and "Alpha2" not in r.text and _toast(r)["message"] == "Module deleted."


def test_save_order_route(client, make_user):
    make_user("ta@example.com", role="TA")
    h = {"X-CSRF-Token": _login(client, "ta@example.com")}
    client.post("/modules", data={"module_name": "Alpha"}, headers=h)
    r = client.post("/modules", data={"module_name": "Beta"}, headers=h)
    a, b = [int(i) for i in re.findall(r'data-module="(\d+)"', r.text)]
    r = client.post(f"/modules/{a}/papers", data={"title": "P1", "paper_url": "https://e.org/x"}, headers=h)
    p = int(re.search(r'data-paper="(\d+)"', r.text).group(1))
    r = client.post("/modules/order", data={"modules": f"{b},{a}", "papers": [f"{a}:", f"{b}:{p}"]}, headers=h)
    assert r.status_code == 200 and _toast(r)["message"] == "Order saved."
    assert r.text.index(f'data-module="{b}"') < r.text.index(f'data-paper="{p}"') < r.text.index(f'data-module="{a}"')  # in Beta, Beta first
    stale = client.post("/modules/order", data={"modules": f"{b}", "papers": []}, headers={**h, "HX-Request": "true"})
    assert stale.status_code == 422 and "changed" in stale.text and _toast(stale)["kind"] == "danger"
    assert client.post("/modules/order", data={"modules": "x", "papers": []}, headers=h).status_code == 422


def test_students_cannot_save_order(client, make_user):
    make_user("st@example.com")
    h = {"X-CSRF-Token": _login(client, "st@example.com")}
    assert client.post("/modules/order", data={"modules": "", "papers": []}, headers=h).status_code == 403


def test_modules_page_staff_controls_vs_student_view(client, make_user, db):
    from app.services import modules, papers

    ta, _st = make_user("ta@example.com", role="TA"), make_user("st@example.com")
    first = modules.create_module(db, ta, "Basics", "intro")
    modules.create_module(db, ta, "Empty", None)
    papers.add_paper(db, ta, first.module_id, "Alpha", "https://e.org/a")
    papers.add_paper(db, ta, first.module_id, "Beta", "https://e.org/b")
    db.commit()
    _login(client, "ta@example.com")
    staff = client.get("/modules").text
    assert "Add module" in staff and "Add paper" in staff and "Save module" in staff and all(f'data-mode-start="{m}"' in staff for m in ("menu", "add", "reorder", "delete", "details"))
    assert "Locked" not in staff and "DOI" not in staff
    assert "1.2" in staff and "No papers in this module yet." in staff and 'maxlength="200"' in staff
    client.cookies.clear()
    _login(client, "st@example.com")
    student = client.get("/modules").text
    for hidden in ("Add module", "Add paper", "Save module", "Delete", "Move to", "data-mode-start", "order-form"):
        assert hidden not in student
    assert "Alpha" in student and "1.2" in student


def test_modules_page_empty_state(client, make_user):
    make_user("st@example.com")
    _login(client, "st@example.com")
    assert "No modules yet." in client.get("/modules").text
