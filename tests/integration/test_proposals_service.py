import pytest

from app.core.exceptions import Forbidden, NotFound, RuleViolation, ValidationFailed
from app.models import Feedback, FeedbackReview, GradedItemIssue, Proposal, ProposalReview, TermPaper, User
from app.services import proposals as svc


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
def ta(make_user):
    return make_user("ta@example.com", role="TA")


def _new(db, who, title="T", description="D", links=None):
    return svc.create_proposal(db, who, title, description, links)


def test_every_role_can_create(db, ann, ta, prof):
    for who in (ann, ta, prof):
        assert _new(db, who).proposal_status == "available"
    assert len(svc.list_proposals(db, ann)) == 3


def test_validation(db, ann):  # B26
    for title, desc, links in (("", "d", None), ("x" * 301, "d", None), ("t", " ", None), ("t", "x" * 20_001, None),
                               ("t", "d", "http://insecure.org"), ("t", "d", "\n".join(f"https://e.org/{i}" for i in range(21)))):
        with pytest.raises(ValidationFailed):
            _new(db, ann, title, desc, links)
    p = _new(db, ann, " T ", " D ", " https://e.org/a \n\n https://e.org/b ")
    assert (p.title, p.description, p.reference_links) == ("T", "D", "https://e.org/a\nhttps://e.org/b")


def test_edit_is_author_only_and_sets_updated_at(db, ann, bob, prof):
    p = _new(db, ann)
    for who in (bob, prof):
        with pytest.raises(Forbidden):
            svc.update_proposal(db, who, p.proposal_id, "x", "y")
    assert svc.update_proposal(db, ann, p.proposal_id, "T2", "D2").updated_at is not None


def test_graded_proposal_is_frozen(db, ann, ta):  # B20
    p = _new(db, ann)
    db.add(ProposalReview(proposal_id=p.proposal_id, reviewer_user_id=ta.user_id, grade=None))
    db.commit()
    svc.update_proposal(db, ann, p.proposal_id, "still ok", "d")  # ungraded review row does not block
    db.query(ProposalReview).update({"grade": 7})
    db.commit()
    with pytest.raises(RuleViolation, match="graded"):
        svc.update_proposal(db, ann, p.proposal_id, "x", "y")
    with pytest.raises(RuleViolation, match="graded"):
        svc.delete_proposal(db, ann, p.proposal_id)
    assert svc.get_proposal(db, p.proposal_id).edit_block


def test_delete_permissions(db, ann, bob, ta, prof):
    p = _new(db, ann)
    for who in (bob, ta):
        with pytest.raises(Forbidden):
            svc.delete_proposal(db, who, p.proposal_id)
    svc.delete_proposal(db, prof, p.proposal_id)
    with pytest.raises(NotFound):
        svc.get_proposal(db, p.proposal_id)
    q = _new(db, ann)
    svc.delete_proposal(db, ann, q.proposal_id)


def test_taken_proposal_cannot_be_deleted_and_detail_shows_term_paper(db, ann, bob):  # B19
    p = _new(db, ann)
    tp = TermPaper(proposal_id=p.proposal_id, title="TP", owner_user_id=bob.user_id, github_repo_url="https://github.com/x/y")
    db.add(tp)
    p.proposal_status = "taken"
    db.commit()
    with pytest.raises(RuleViolation, match="term paper"):
        svc.delete_proposal(db, ann, p.proposal_id)
    detail = svc.get_proposal(db, p.proposal_id)
    assert detail.term_paper is tp and detail.term_paper_owner == "Test User"


def _feedback(db, proposal, author, score):
    f = Feedback(author_user_id=author.user_id, proposal_id=proposal.proposal_id, content="c")
    db.add(f)
    db.flush()
    db.add(FeedbackReview(feedback_id=f.feedback_id, reviewer_user_id=author.user_id, score=score))
    db.commit()


def test_graded_feedback_and_issue_block_delete_but_ungraded_cascades(db, ann, bob, ta):  # B20
    p = _new(db, ann)
    _feedback(db, p, bob, None)
    svc.delete_proposal(db, ann, p.proposal_id)  # ungraded feedback goes with it
    assert db.query(Feedback).count() == 0
    p2 = _new(db, ann)
    _feedback(db, p2, bob, 5)
    with pytest.raises(RuleViolation, match="feedback"):
        svc.delete_proposal(db, ann, p2.proposal_id)
    db.query(FeedbackReview).delete()
    db.query(Feedback).delete()
    db.add(GradedItemIssue(raised_by_user_id=bob.user_id, proposal_id=p2.proposal_id, issue_type="proposal", issue_description="why"))
    db.commit()
    with pytest.raises(RuleViolation, match="objection"):
        svc.delete_proposal(db, ann, p2.proposal_id)


def test_search_and_filters(db, ann, bob):
    a = _new(db, ann, "Graph Neural Nets", "about GNNs")
    b = _new(db, bob, "100% coverage", "plain")
    b.proposal_status = "taken"
    db.flush()
    titles = lambda **kw: [r.proposal.title for r in svc.list_proposals(db, ann, **kw)]
    assert titles(q="graph") == ["Graph Neural Nets"]
    assert titles(q="GNNS") == ["Graph Neural Nets"]
    assert titles(q="%") == ["100% coverage"]  # wildcard is literal
    assert titles(q="_") == []
    assert titles(status="taken") == ["100% coverage"]
    assert titles(mine=True) == ["Graph Neural Nets"]
    assert titles() == ["100% coverage", "Graph Neural Nets"]


def test_semester_isolation(db, make_user, ann):
    other = make_user("o@example.com", semester="Old2020")
    old = Proposal(title="Old", description="d", created_by_user_id=other.user_id)
    db.add(old)
    db.flush()
    assert svc.list_proposals(db, ann) == []
    for call in (lambda: svc.get_proposal(db, old.proposal_id), lambda: svc.update_proposal(db, other, old.proposal_id, "x", "y"),
                 lambda: svc.delete_proposal(db, other, old.proposal_id)):
        with pytest.raises(NotFound):
            call()
