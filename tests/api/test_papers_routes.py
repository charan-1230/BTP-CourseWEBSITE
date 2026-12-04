import json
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
        r = client.post(f"/modules/{m1}/papers", data={"title": t, "paper_url": "https://e.org/x"}, headers=h)
    assert r.text.index("Alpha") < r.text.index("Beta")
    assert json.loads(r.headers["HX-Trigger-After-Swap"])["toast"]["message"] == "Paper added."
    a = int(re.findall(r'data-paper="(\d+)"', r.text)[0])
    r = client.post(f"/papers/{a}", data={"title": "Alpha2", "paper_url": "https://e.org/x", "abstract": "**hi**",
                                          "publication_year": "20x"}, headers=h)
    assert r.status_code == 422  # year is not a number
    r = client.post(f"/papers/{a}", data={"title": "Alpha2", "paper_url": "https://e.org/x", "abstract": "**hi**"}, headers=h)
    assert "Alpha2" in r.text and "<strong>hi</strong>" in r.text
    page = client.get(f"/papers/{a}")
    assert "0 discussions" in page.text and "Delete" in page.text and "DOI" not in page.text
    r = client.delete(f"/papers/{a}", headers=h)
    assert r.status_code == 200 and r.headers["HX-Redirect"] == "/modules"
    assert "Paper deleted." in client.get("/modules").text  # the toast waits for the next page
    assert client.get(f"/papers/{a}").status_code == 404


def test_adding_to_a_module_that_was_locked_in_the_database_still_works(client, make_user, db):  # B7 superseded
    from app.models import CourseModule

    h, m1, _ = _setup(client, make_user)
    db.get(CourseModule, m1).ordering_locked = True
    db.flush()
    r = client.post(f"/modules/{m1}/papers", data={"title": "T", "paper_url": "https://e.org/x"}, headers=h)
    assert r.status_code == 200


def test_student_views_but_cannot_write_and_anonymous_is_401(client, make_user):
    h, m1, _ = _setup(client, make_user)
    r = client.post(f"/modules/{m1}/papers", data={"title": "T", "paper_url": "https://e.org/x"}, headers=h)
    pid = int(re.search(r'id="paper-(\d+)"', r.text).group(1))
    client.post("/logout", headers=h)
    assert client.get(f"/papers/{pid}").status_code == 401
    make_user("st@example.com")
    sh = {"X-CSRF-Token": _login(client, "st@example.com")}
    page = client.get(f"/papers/{pid}")
    assert page.status_code == 200 and "Delete" not in page.text
    assert client.post(f"/papers/{pid}", data={"title": "x", "paper_url": "https://e.org/x"}, headers=sh).status_code == 403
    assert client.delete(f"/papers/{pid}", headers=sh).status_code == 403


def test_paper_page_breadcrumb_and_edit_form(client, make_user):
    h, m1, _ = _setup(client, make_user)
    r = client.post(f"/modules/{m1}/papers", data={"title": "Alpha", "paper_url": "https://e.org/x"}, headers=h)
    pid = int(re.search(r'id="paper-(\d+)"', r.text).group(1))
    page = client.get(f"/papers/{pid}").text
    assert 'class="breadcrumb-item"><a href="/modules">M1</a>' in page and 'aria-label="Edit paper"' in page and 'aria-label="Delete paper"' in page
    assert 'maxlength="500"' in page
    r = client.post(f"/papers/{pid}", data={"title": "Alpha2", "paper_url": "https://e.org/x"}, headers=h)
    assert "Alpha2" in r.text and json.loads(r.headers["HX-Trigger-After-Swap"])["toast"]["message"] == "Paper saved."


def test_student_paper_page_has_no_edit_controls(client, make_user):
    h, m1, _ = _setup(client, make_user)
    r = client.post(f"/modules/{m1}/papers", data={"title": "Alpha", "paper_url": "https://e.org/x"}, headers=h)
    pid = int(re.search(r'id="paper-(\d+)"', r.text).group(1))
    client.post("/logout", headers=h)
    make_user("st@example.com")
    _login(client, "st@example.com")
    page = client.get(f"/papers/{pid}").text
    assert 'aria-label="Edit paper"' not in page and 'aria-label="Delete paper"' not in page and "Alpha" in page


def test_delete_from_the_modules_page_returns_the_list_and_stays_there(client, make_user):
    h, m1, _ = _setup(client, make_user)
    r = client.post(f"/modules/{m1}/papers", data={"title": "Alpha", "paper_url": "https://e.org/x"}, headers=h)
    pid = int(re.search(r'id="paper-(\d+)"', r.text).group(1))
    assert f'hx-delete="/papers/{pid}?from=modules"' in client.get("/modules").text
    r = client.delete(f"/papers/{pid}", params={"from": "modules"}, headers=h)
    assert r.status_code == 200 and "HX-Redirect" not in r.headers and 'id="modules-table"' in r.text and "Alpha" not in r.text
    assert json.loads(r.headers["HX-Trigger-After-Swap"])["toast"]["message"] == "Paper deleted."
