"""Every by-id route must treat another semester's data as if it did not exist, and must not change it."""
import pytest

from app.models import (CollaborationRequest, CourseModule, Discussion, DiscussionComment, PaperSubmission, Proposal,
                        ResearchPaper, TermPaper, User)
from tests.helpers import TOKEN, login

URL = "https://example.org/x"
OLD = "Old2020"


@pytest.fixture()
def old(db, make_user):
    """One object of every kind in a past semester (committed so refused requests cannot undo it)."""
    ta = make_user("oldta@example.com", role="TA", semester=OLD)
    stu = make_user("oldstu@example.com", semester=OLD)
    ids = {"ta": ta.user_id, "stu": stu.user_id}
    for obj in (module := CourseModule(module_name="Old", module_order=1, created_by_user_id=ta.user_id),):
        db.add(obj)
    db.flush()
    paper = ResearchPaper(title="Old", paper_url=URL, module_id=module.module_id, position=1,
                          added_by_user_id=ta.user_id, placed_by_user_id=ta.user_id)
    proposal = Proposal(title="Old", description="d", created_by_user_id=stu.user_id, proposal_status="taken")
    db.add_all([paper, proposal])
    db.flush()
    discussion = Discussion(paper_id=paper.paper_id, author_user_id=stu.user_id, title="t", body="b")
    submission = PaperSubmission(paper_id=paper.paper_id, student_user_id=stu.user_id, content="c")
    term_paper = TermPaper(proposal_id=proposal.proposal_id, title="t", owner_user_id=ta.user_id, github_repo_url=URL)
    db.add_all([discussion, submission, term_paper])
    db.flush()
    comment = DiscussionComment(discussion_id=discussion.discussion_id, author_user_id=stu.user_id, body="c")
    request = CollaborationRequest(term_paper_id=term_paper.term_paper_id, requester_user_id=stu.user_id)
    db.add_all([comment, request])
    db.commit()
    ids.update(module=module.module_id, paper=paper.paper_id, proposal=proposal.proposal_id, discussion=discussion.discussion_id,
               submission=submission.submission_id, term_paper=term_paper.term_paper_id, comment=comment.comment_id,
               request=request.collaboration_request_id)
    return ids


def _counts(db):
    return [db.query(m).count() for m in (CourseModule, ResearchPaper, Discussion, DiscussionComment, PaperSubmission,
                                          Proposal, TermPaper, CollaborationRequest, User)]


# (method, path template, actor, form data). Actor "ta" passes the staff check, so a refusal can only be the semester.
ROUTES = [
    ("GET", "/papers/{paper}", "student", None),
    ("POST", "/papers/{paper}", "ta", {"title": "T", "paper_url": URL}),
    ("POST", "/papers/{paper}/move", "ta", {"direction": "up"}),
    ("DELETE", "/papers/{paper}", "ta", None),
    ("POST", "/papers/{paper}/discussions", "student", {"title": "t", "body": "b"}),
    ("GET", "/papers/{paper}/submission", "student", None),
    ("POST", "/papers/{paper}/submission", "student", {"content": "x"}),
    ("POST", "/papers/{paper}/submission-settings", "ta", {"submission_enabled": "true"}),
    ("GET", "/papers/{paper}/submissions", "ta", None),
    ("POST", "/modules/{module}", "ta", {"module_name": "x"}),
    ("POST", "/modules/{module}/move", "ta", {"direction": "up"}),
    ("DELETE", "/modules/{module}", "ta", None),
    ("POST", "/modules/{module}/papers", "ta", {"title": "T", "paper_url": URL}),
    ("GET", "/discussions/{discussion}", "student", None),
    ("POST", "/discussions/{discussion}", "student", {"title": "t", "body": "b"}),
    ("DELETE", "/discussions/{discussion}", "student", None),
    ("POST", "/discussions/{discussion}/comments", "student", {"body": "x"}),
    ("POST", "/comments/{comment}", "student", {"body": "x"}),
    ("DELETE", "/comments/{comment}", "student", None),
    ("GET", "/submissions/{submission}", "student", None),
    ("GET", "/proposals/{proposal}", "student", None),
    ("POST", "/proposals/{proposal}", "student", {"title": "t", "description": "d"}),
    ("DELETE", "/proposals/{proposal}", "student", None),
    ("POST", "/proposals/{proposal}/term-paper", "student", {"title": "t", "github_repo_url": URL}),
    ("GET", "/term-papers/{term_paper}", "student", None),
    ("POST", "/term-papers/{term_paper}", "student", {"title": "t", "github_repo_url": URL}),
    ("DELETE", "/term-papers/{term_paper}", "student", None),
    ("POST", "/term-papers/{term_paper}/requests", "student", {}),
    ("DELETE", "/term-papers/{term_paper}/collaborators/{stu}", "student", None),
    ("POST", "/collaboration-requests/{request}", "student", {"decision": "accept"}),
    ("DELETE", "/collaboration-requests/{request}", "student", None),
    ("POST", "/users/{stu}/active", "professor", {"active": "false"}),
]


@pytest.mark.parametrize("method,template,actor,data", ROUTES)
def test_other_semester_data_is_invisible_and_untouched(client, db, make_user, old, method, template, actor, data):
    role = {"student": "student", "ta": "TA", "professor": "professor"}[actor]
    make_user("me@example.com", role=role)
    db.commit()  # a refused call may roll back; the actor must survive that
    h = login(client, "me@example.com")
    before = _counts(db)
    r = client.request(method, template.format(**old), data=data, headers=h)
    # 404 everywhere; cancelling someone else's request is refused as 403 before the lookup
    assert r.status_code in (403, 404), r.text[:200]
    assert _counts(db) == before


def test_a_past_semester_user_cannot_log_in(client, old):
    token = TOKEN.search(client.get("/login").text).group(1)
    r = client.post("/login", data={"email": "oldstu@example.com", "password": "pw", "csrf_token": token})
    assert r.status_code == 401 and client.get("/proposals").status_code == 401
