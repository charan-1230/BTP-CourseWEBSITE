import re

from tests.api.test_modules_routes import _login


def _paper(client, make_user):
    make_user("ta@example.com", role="TA")
    h = {"X-CSRF-Token": _login(client, "ta@example.com")}
    r = client.post("/modules", data={"module_name": "M"}, headers=h)
    mid = re.search(r"/modules/(\d+)/papers", r.text).group(1)
    r = client.post(f"/modules/{mid}/papers", data={"title": "P", "paper_url": "https://e.org/x"}, headers=h)
    pid = int(re.search(r"/papers/(\d+)\"", r.text).group(1))
    return pid, h


def _student(client, make_user, email):
    client.post("/logout", headers={"X-CSRF-Token": ""})
    make_user(email)
    return {"X-CSRF-Token": _login(client, email)}


def test_student_submits_edits_and_staff_reads(client, make_user):
    pid, th = _paper(client, make_user)
    h = _student(client, make_user, "ann@example.com")
    assert "Submit" in client.get(f"/papers/{pid}").text
    r = client.post(f"/papers/{pid}/submission", data={"content": "my **take**"}, headers=h)
    assert r.status_code == 200 and "Save changes" in r.text and "my **take**" in r.text
    sid = int(re.search(r"/submissions/(\d+)\"", r.text).group(1))
    r = client.post(f"/papers/{pid}/submission", data={"content": "v2"}, headers=h)
    assert "v2" in r.text and "edited" in r.text
    assert "<p>v2</p>" in client.get(f"/submissions/{sid}").text
    assert client.get(f"/papers/{pid}/submissions", headers=h).status_code == 403
    assert client.post(f"/papers/{pid}/submission-settings", data={}, headers=h).status_code == 403
    assert client.delete(f"/submissions/{sid}", headers=h).status_code == 405
    # another student cannot read it
    h2 = _student(client, make_user, "bob@example.com")
    assert client.get(f"/submissions/{sid}").status_code == 403
    # staff
    client.post("/logout", headers=h2)
    th = {"X-CSRF-Token": _login(client, "ta@example.com")}
    page = client.get(f"/papers/{pid}/submissions")
    assert page.status_code == 200 and "Test User" in page.text
    assert client.get(f"/submissions/{sid}").status_code == 200


def test_closed_paper_blocks_with_reason(client, make_user):
    pid, th = _paper(client, make_user)
    r = client.post(f"/papers/{pid}/submission-settings", data={"submission_deadline": "2000-01-01T10:00",
                                                                "submission_enabled": "true"}, headers=th)
    assert r.status_code == 200 and "Deadline:" in r.text
    h = _student(client, make_user, "ann@example.com")
    assert "deadline has passed" in client.get(f"/papers/{pid}").text
    r = client.post(f"/papers/{pid}/submission", data={"content": "late"}, headers=h)
    assert r.status_code == 409 and "deadline" in r.text
    client.post("/logout", headers=h)
    th = {"X-CSRF-Token": _login(client, "ta@example.com")}
    r = client.post(f"/papers/{pid}/submission-settings", data={"submission_deadline": "bad"}, headers=th)
    assert r.status_code == 422


def test_anonymous_is_401(client):
    assert client.get("/submissions/1").status_code == 401
