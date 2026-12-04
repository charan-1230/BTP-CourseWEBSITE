import re

from fastapi import Depends

from app.main import app
from app.routers.deps import require_role


@app.get("/_test/staff")
def _staff_only(user=Depends(require_role("professor", "TA"))):
    return {"role": user.role}


def _csrf(client) -> str:
    html = client.get("/login").text
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def _login(client, email="s@example.com", password="pw"):
    return client.post("/login", data={"email": email, "password": password, "csrf_token": _csrf(client)})


def test_login_logout_flow(client, make_user):
    make_user()
    assert client.get("/", headers={"accept": "text/html"}).headers["location"] == "/login"
    r = _login(client)
    assert r.status_code == 303 and r.headers["location"] == "/"
    assert "Welcome, Test User" in client.get("/").text
    token = client.get("/").text.split('name="csrf_token" value="')[1].split('"')[0]
    assert client.post("/logout", data={"csrf_token": token}).status_code == 303
    assert client.get("/", headers={"accept": "text/html"}).status_code == 303


def test_wrong_password_shows_error(client, make_user):
    make_user()
    r = _login(client, password="nope")
    assert r.status_code == 401 and "Invalid email or password" in r.text


def test_post_without_csrf_is_forbidden(client, make_user):
    make_user()
    r = client.post("/login", data={"email": "s@example.com", "password": "pw"})
    assert r.status_code == 403


def test_csrf_header_accepted(client, make_user):
    make_user()
    _login(client)
    token = client.get("/").text.split('name="csrf_token" value="')[1].split('"')[0]
    assert client.post("/logout", headers={"X-CSRF-Token": token}).status_code == 303


def test_anonymous_gets_401_json_and_htmx_redirect(client):
    assert client.get("/").status_code == 401
    r = client.get("/", headers={"HX-Request": "true"})
    assert r.status_code == 401 and r.headers["HX-Redirect"] == "/login"


def test_deactivated_mid_session_is_logged_out(client, make_user):  # B4
    u = make_user()
    _login(client)
    assert client.get("/").status_code == 200
    u.is_active = False
    assert client.get("/").status_code == 401


def test_require_role(client, make_user):
    make_user("s@example.com", role="student")
    make_user("ta@example.com", role="TA")
    _login(client)
    assert client.get("/_test/staff").status_code == 403
    client.cookies.clear()
    _login(client, "ta@example.com")
    assert client.get("/_test/staff").json() == {"role": "TA"}


def test_failed_login_keeps_email_but_never_the_password(client, make_user):
    make_user()
    r = _login(client, password="secret-wrong")
    assert 'value="s@example.com"' in r.text and "secret-wrong" not in r.text


def test_home_links_depend_on_role(client, make_user):
    for role in ("student", "TA", "professor"):
        client.cookies.clear()
        make_user(f"{role}@example.com", role=role)
        _login(client, f"{role}@example.com")
        html = client.get("/").text
        assert all(f'href="{h}"' in html for h in ("/modules", "/proposals", "/term-papers"))
        assert html.count('class="tile"') == (4 if role == "professor" else 3)
