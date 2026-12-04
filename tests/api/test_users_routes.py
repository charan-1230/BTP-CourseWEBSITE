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
    ta, st = make_user("ta@example.com", role="TA"), make_user("st@example.com")
    token = _login(client, "prof@example.com")
    r = client.post(f"/users/{ta.user_id}/active", data={"active": "false"}, headers={"X-CSRF-Token": token})
    assert r.status_code == 200 and "Activate" in r.text and "deactivated" in r.headers["HX-Trigger-After-Swap"] and "st@example.com" not in r.text
    assert ta.is_active is False
    assert client.post(f"/users/{st.user_id}/active", data={"active": "false"}, headers={"X-CSRF-Token": token}).status_code == 404
    assert st.is_active is True


def test_profile_update_and_anonymous(client, make_user):
    assert client.get("/profile").status_code == 401
    st = make_user()
    token = _login(client, "s@example.com")
    assert client.get("/profile").status_code == 200
    r = client.post("/profile", data={"github_username": "octocat"}, headers={"X-CSRF-Token": token})
    assert "Profile saved." in r.text and st.github_username == "octocat"


def test_invalid_github_username_shows_inline_error(client, make_user):
    st = make_user()
    token = _login(client, "s@example.com")
    r = client.post("/profile", data={"github_username": "not valid!"}, headers={"X-CSRF-Token": token, "accept": "text/html"})
    assert r.status_code == 422 and "Invalid GitHub username." in r.text and "GitHub username" in r.text
    assert st.github_username is None


def test_team_table_lists_staff_only_with_copy_and_confirm(client, make_user):
    prof = make_user("prof@example.com", role="professor")
    make_user("ta@example.com", role="TA")
    make_user("st@example.com")
    token = _login(client, "prof@example.com")
    html = client.get("/users").text
    assert "ta@example.com" in html and "prof@example.com" in html and "st@example.com" not in html
    assert html.count("hx-confirm") == 1 and f"/users/{prof.user_id}/active" not in html  # no button on the professor
    r = client.post("/users/tas", data={"full_name": "New", "email": "new@example.com"}, headers={"X-CSRF-Token": token})
    assert "data-copy" in r.text and "data-copy" not in client.get("/users").text


def test_change_password_via_profile(client, make_user):
    make_user("st@example.com", password="old-password")
    token = _login(client, "st@example.com", "old-password")
    h = {"X-CSRF-Token": token}
    r = client.post("/profile/password", data={"current_password": "nope", "new_password": "new-password", "confirm_password": "new-password"}, headers=h)
    assert r.status_code == 422 and "current password is not correct" in r.text
    r = client.post("/profile/password", data={"current_password": "old-password", "new_password": "new-password", "confirm_password": "new-password"}, headers=h)
    assert r.status_code == 200 and "Password changed." in r.text
    client.cookies.clear()
    assert "Welcome" in (_login(client, "st@example.com", "new-password") and client.get("/").text)
    client.cookies.clear()
    assert client.post("/profile/password", data={}).status_code in (401, 403)
