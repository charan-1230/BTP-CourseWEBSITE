import re


def _login(client, email, password="pw"):
    token = re.search(r'name="csrf_token" value="([^"]+)"', client.get("/login").text).group(1)
    client.post("/login", data={"email": email, "password": password, "csrf_token": token})
    return re.search(r'name="csrf_token" value="([^"]+)"', client.get("/").text).group(1)


def test_team_page_professor_only(client, make_user):
    make_user("prof@example.com", role="professor")
    make_user("ta@example.com", role="TA")
    _login(client, "ta@example.com")
    assert client.get("/users").status_code == 403
    client.cookies.clear()
    _login(client, "prof@example.com")
    assert "prof@example.com" in client.get("/users").text


def test_add_ta_shows_password_once_and_ta_can_log_in(client, make_user):
    make_user("prof@example.com", role="professor")
    token = _login(client, "prof@example.com")
    r = client.post("/users/tas", data={"full_name": "Tee Ay", "email": "tee@example.com"}, headers={"X-CSRF-Token": token})
    assert r.status_code == 200
    password = re.search(r"<code>([^<]+)</code>", r.text).group(1)
    assert "<code>" not in client.get("/users").text
    client.cookies.clear()
    _login(client, "tee@example.com", password)
    assert "Welcome, Tee Ay" in client.get("/").text


def test_toggle_active_via_route(client, make_user):
    make_user("prof@example.com", role="professor")
    st = make_user("st@example.com")
    token = _login(client, "prof@example.com")
    r = client.post(f"/users/{st.user_id}/active", data={"active": "false"}, headers={"X-CSRF-Token": token})
    assert r.status_code == 200 and "Reactivate" in r.text
    assert st.is_active is False


def test_profile_update_and_anonymous(client, make_user):
    assert client.get("/profile").status_code == 401
    st = make_user()
    token = _login(client, "s@example.com")
    assert client.get("/profile").status_code == 200
    r = client.post("/profile", data={"github_username": "octocat"}, headers={"X-CSRF-Token": token})
    assert "Saved." in r.text and st.github_username == "octocat"
