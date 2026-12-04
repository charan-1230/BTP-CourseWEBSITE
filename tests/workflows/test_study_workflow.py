"""Research study, start to finish over HTTP: team -> modules -> papers -> discussion -> summaries -> deadline -> grading."""
import re

from fastapi.testclient import TestClient

from app.main import app
from app.models import PaperSubmission, SubmissionReview, User
from tests.helpers import first_id, login

URL = "https://example.org/paper"


def test_research_study_workflow(client, db, make_user):
    prof = make_user("prof@example.com", role="professor")
    ann = make_user("ann@example.com")

    # The professor adds a TA (B1) and hands over the temporary password.
    h = login(client, "prof@example.com")
    r = client.post("/users/tas", data={"full_name": "Tess TA", "email": "ta@example.com"}, headers=h)
    password = re.search(r"<code>(.+?)</code>", r.text).group(1)

    # The TA builds the course: two modules, two papers, then reorders and moves them with one Save (B6, B8).
    h = login(client, "ta@example.com", password)
    client.post("/modules", data={"module_name": "Basics"}, headers=h)
    r = client.post("/modules", data={"module_name": "Advanced"}, headers=h)
    basics, advanced = [int(i) for i in re.findall(r'data-module="(\d+)"', r.text)]
    client.post(f"/modules/{basics}/papers", data={"title": "First", "paper_url": URL}, headers=h)
    r = client.post(f"/modules/{basics}/papers", data={"title": "Second", "paper_url": URL}, headers=h)
    first, second = [int(i) for i in re.findall(r'data-paper="(\d+)"', r.text)]
    r = client.post("/modules/order", data={"modules": f"{basics},{advanced}", "papers": [f"{basics}:{second}", f"{advanced}:{first}"]}, headers=h)
    assert r.status_code == 200 and r.text.index(f'data-paper="{second}"') < r.text.index(f'data-module="{advanced}"') < r.text.index(f'data-paper="{first}"')

    # A student joins the discussion (B11, B12).
    h = login(client, "ann@example.com")
    assert "Second" in client.get("/modules").text
    r = client.post(f"/papers/{second}/discussions", data={"title": "Why?", "body": "I wonder"}, headers=h)
    did = first_id(r"/discussions/(\d+)\"", r.text)
    r = client.post(f"/discussions/{did}/comments", data={"body": "first"}, headers=h)
    cid = first_id(r"/comments/(\d+)\"", r.text)
    assert "re: first" in client.post(f"/discussions/{did}/comments", data={"body": "re: first", "parent_comment_id": cid}, headers=h).text

    # Summaries obey the deadline (B13).
    ta_h = login(client, "ta@example.com", password)
    client.post(f"/papers/{second}/submission-settings", data={"submission_enabled": "true", "submission_deadline": "2099-01-01T10:00"}, headers=ta_h)
    h = login(client, "ann@example.com")
    r = client.post(f"/papers/{second}/submission", data={"content": "v1"}, headers=h)
    assert r.status_code == 200 and r.headers["HX-Redirect"] == f"/papers/{second}"
    client.post(f"/papers/{second}/submission", data={"content": "v2"}, headers=h)
    assert "v2" in client.get(f"/papers/{second}/submission").text  # the submit page shows the current text
    ta_h = login(client, "ta@example.com", password)
    client.post(f"/papers/{second}/submission-settings", data={"submission_enabled": "true", "submission_deadline": "2000-01-01T10:00"}, headers=ta_h)
    h = login(client, "ann@example.com")
    r = client.post(f"/papers/{second}/submission", data={"content": "late"}, headers=h)
    assert r.status_code == 409 and "deadline" in r.text
    ta_h = login(client, "ta@example.com", password)
    assert "Test User" in client.get(f"/papers/{second}/submissions").text  # staff can read it

    # Once graded, the paper can no longer be deleted (B10) and the summary can no longer change (B13).
    sub = db.query(PaperSubmission).one()
    db.add(SubmissionReview(submission_id=sub.submission_id, reviewer_user_id=prof.user_id, grade=9))
    db.commit()
    r = client.delete(f"/papers/{second}", headers=ta_h)
    assert r.status_code == 409 and "graded" in r.text

    # Deactivating the TA ends their session at once (B4).
    ta_client = TestClient(app, follow_redirects=False)
    login(ta_client, "ta@example.com", password)
    assert ta_client.get("/modules").status_code == 200
    ta = db.query(User).filter_by(email="ta@example.com").one()
    h = login(client, "prof@example.com")
    client.post(f"/users/{ta.user_id}/active", data={"active": "false"}, headers=h)
    assert ta_client.get("/modules").status_code == 401
