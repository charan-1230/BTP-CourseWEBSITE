import pytest

from app.core.exceptions import Forbidden, NotFound, RuleViolation, ValidationFailed
from app.models import (CollaborationRequest, Feedback, FeedbackReview, GradedItemIssue, Proposal, TermPaperCollaborator,
                        TermPaperReview)
from app.services import proposals
from app.services import term_papers as svc

URL = "https://github.com/x/y"


@pytest.fixture()
def ann(make_user):
    return make_user("ann@example.com")


@pytest.fixture()
def bob(make_user):
    return make_user("bob@example.com")


@pytest.fixture()
def prof(make_user):
    return make_user("prof@example.com", role="professor")


@pytest.fixture()
def prop(db, ann):
    return proposals.create_proposal(db, ann, "Idea", "desc")


def _start(db, who, prop, title="TP", description=None, url=URL):
    return svc.create_term_paper(db, who, prop.proposal_id, title, description, url)


def test_create_marks_proposal_taken_and_makes_actor_owner(db, ann, bob, prop):  # B19
    tp = _start(db, bob, prop)  # not the proposal's author, any role may start
    assert tp.owner_user_id == bob.user_id and prop.proposal_status == "taken"
    detail = proposals.get_proposal(db, prop.proposal_id)
    assert detail.term_paper is tp


def test_taken_proposal_cannot_be_started_again(db, ann, bob, prop):  # B19
    _start(db, ann, prop)
    with pytest.raises(RuleViolation, match="already taken"):
        _start(db, bob, prop)


def test_invalid_input_leaves_proposal_available(db, ann, prop):  # atomic B19 + B26
    for kw in (dict(title=" "), dict(title="x" * 301), dict(url="http://insecure.org"), dict(url="nope"),
               dict(description="x" * 5_001)):
        with pytest.raises(ValidationFailed):
            _start(db, ann, prop, **kw)
    assert prop.proposal_status == "available"
    with pytest.raises(NotFound):
        svc.create_term_paper(db, ann, 999999, "t", None, URL)


def test_edit_is_owner_only(db, ann, bob, prof, prop):
    tp = _start(db, bob, prop)
    for who in (ann, prof):  # ann wrote the proposal, prof can delete but not edit
        with pytest.raises(Forbidden):
            svc.update_term_paper(db, who, tp.term_paper_id, "x", None, URL)
    out = svc.update_term_paper(db, bob, tp.term_paper_id, " New ", " about ", "https://github.com/x/z")
    assert (out.title, out.description, out.github_repo_url) == ("New", "about", "https://github.com/x/z")
    with pytest.raises(ValidationFailed):
        svc.update_term_paper(db, bob, tp.term_paper_id, "x", None, "http://bad")


def test_graded_term_paper_is_frozen(db, ann, prop):  # B20
    tp = _start(db, ann, prop)
    db.add(TermPaperReview(term_paper_id=tp.term_paper_id, reviewer_user_id=ann.user_id, grade=None))
    db.commit()
    svc.update_term_paper(db, ann, tp.term_paper_id, "still ok", None, URL)
    db.query(TermPaperReview).update({"grade": 9})
    db.commit()
    with pytest.raises(RuleViolation, match="graded"):
        svc.update_term_paper(db, ann, tp.term_paper_id, "x", None, URL)
    with pytest.raises(RuleViolation, match="graded"):
        svc.delete_term_paper(db, ann, tp.term_paper_id)
    assert svc.get_term_paper(db, tp.term_paper_id).edit_block
    assert prop.proposal_status == "taken"  # failed delete changed nothing


def test_delete_permissions_and_release(db, ann, bob, prof, prop):  # B19
    tp = _start(db, bob, prop)
    with pytest.raises(Forbidden):
        svc.delete_term_paper(db, ann, tp.term_paper_id)
    with pytest.raises(RuleViolation):  # Phase 7: a taken proposal cannot be deleted
        proposals.delete_proposal(db, ann, prop.proposal_id)
    svc.delete_term_paper(db, prof, tp.term_paper_id)
    assert prop.proposal_status == "available"
    again = _start(db, ann, prop)
    svc.delete_term_paper(db, ann, again.term_paper_id)
    proposals.delete_proposal(db, ann, prop.proposal_id)


def test_delete_blocked_by_graded_feedback_or_issue_but_ungraded_and_members_cascade(db, ann, bob, prop):  # B20
    tp = _start(db, ann, prop)
    db.add_all([TermPaperCollaborator(term_paper_id=tp.term_paper_id, user_id=bob.user_id),
                CollaborationRequest(term_paper_id=tp.term_paper_id, requester_user_id=bob.user_id)])
    f = Feedback(author_user_id=bob.user_id, term_paper_id=tp.term_paper_id, content="c")
    db.add(f)
    db.flush()
    review = FeedbackReview(feedback_id=f.feedback_id, reviewer_user_id=bob.user_id, score=6)
    db.add(review)
    db.commit()
    with pytest.raises(RuleViolation, match="feedback"):
        svc.delete_term_paper(db, ann, tp.term_paper_id)
    review.score = None
    db.commit()
    issue = GradedItemIssue(raised_by_user_id=bob.user_id, term_paper_id=tp.term_paper_id, issue_type="term_paper", issue_description="x")
    db.add(issue)
    db.commit()
    with pytest.raises(RuleViolation, match="objection"):
        svc.delete_term_paper(db, ann, tp.term_paper_id)
    db.delete(issue)
    db.commit()
    svc.delete_term_paper(db, ann, tp.term_paper_id)
    assert (db.query(Feedback).count(), db.query(TermPaperCollaborator).count(), db.query(CollaborationRequest).count()) == (0, 0, 0)


def test_list_and_semester_isolation(db, make_user, ann, bob, prop):
    _start(db, bob, prop)
    rows = svc.list_term_papers(db)
    assert [(r.proposal_title, r.owner) for r in rows] == [("Idea", "Test User")]
    other = make_user("o@example.com", semester="Old2020")
    old_prop = Proposal(title="Old", description="d", created_by_user_id=other.user_id)
    db.add(old_prop)
    db.commit()
    with pytest.raises(NotFound):
        _start(db, ann, old_prop)
    old_prop.proposal_status = "taken"
    from app.models import TermPaper
    old_tp = TermPaper(proposal_id=old_prop.proposal_id, title="t", owner_user_id=other.user_id, github_repo_url=URL)
    db.add(old_tp)
    db.flush()
    assert len(svc.list_term_papers(db)) == 1
    for call in (lambda: svc.get_term_paper(db, old_tp.term_paper_id), lambda: svc.delete_term_paper(db, other, old_tp.term_paper_id)):
        with pytest.raises(NotFound):
            call()
