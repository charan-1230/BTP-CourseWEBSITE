import pytest

from app.core.exceptions import Conflict, Forbidden, NotFound, RuleViolation, ValidationFailed
from app.models import CollaborationRequest, TermPaperCollaborator, TermPaperReview
from app.services import collaboration as svc
from app.services import proposals
from app.services import term_papers


@pytest.fixture()
def world(db, make_user):
    """owner (student) with a term paper, plus bob, cat (students) and a professor. Committed so refusals don't undo it."""
    users = {n: make_user(f"{n}@example.com") for n in ("owner", "bob", "cat")}
    users["prof"] = make_user("prof@example.com", role="professor")
    prop = proposals.create_proposal(db, users["owner"], "Idea", "d")
    users["tp"] = term_papers.create_term_paper(db, users["owner"], prop.proposal_id, "TP", None, "https://github.com/x/y")
    db.commit()
    return users


def _join(db, w, who):
    req = svc.request_collaboration(db, who, w["tp"].term_paper_id, None)
    svc.resolve_request(db, w["owner"], req.collaboration_request_id, "accept")
    return req


def _status(db, w, who):
    m = db.query(TermPaperCollaborator).filter_by(user_id=who.user_id).one_or_none()
    return m and m.collaborator_status


def _grade(db, w):
    db.add(TermPaperReview(term_paper_id=w["tp"].term_paper_id, reviewer_user_id=w["prof"].user_id, grade=8))
    db.commit()


def test_owner_and_active_member_cannot_request(db, world):  # B21
    tid = world["tp"].term_paper_id
    with pytest.raises(RuleViolation, match="own"):
        svc.request_collaboration(db, world["owner"], tid, None)
    _join(db, world, world["bob"])
    with pytest.raises(RuleViolation, match="already a collaborator"):
        svc.request_collaboration(db, world["bob"], tid, None)
    assert db.query(TermPaperCollaborator).filter_by(user_id=world["owner"].user_id).count() == 0


def test_duplicate_pending_and_message_limit(db, world):
    tid = world["tp"].term_paper_id
    svc.request_collaboration(db, world["bob"], tid, " hi ")
    with pytest.raises(Conflict):
        svc.request_collaboration(db, world["bob"], tid, None)
    with pytest.raises(ValidationFailed):
        svc.request_collaboration(db, world["cat"], tid, "x" * 1001)
    with pytest.raises(NotFound):
        svc.request_collaboration(db, world["cat"], 999999, None)
    assert db.query(CollaborationRequest).one().request_message == "hi"


def test_accept_creates_membership_and_reject_does_not(db, world):  # B22
    req = _join(db, world, world["bob"])
    assert _status(db, world, world["bob"]) == "active"
    assert (req.request_status, req.reviewed_by_user_id) == ("accepted", world["owner"].user_id) and req.reviewed_at
    rejected = svc.request_collaboration(db, world["cat"], world["tp"].term_paper_id, None)
    svc.resolve_request(db, world["owner"], rejected.collaboration_request_id, "reject")
    assert rejected.request_status == "rejected" and _status(db, world, world["cat"]) is None


def test_only_owner_resolves_and_only_once(db, world):  # B22
    req = svc.request_collaboration(db, world["bob"], world["tp"].term_paper_id, None)
    rid = req.collaboration_request_id
    for who in (world["prof"], world["cat"], world["bob"]):
        with pytest.raises(Forbidden):
            svc.resolve_request(db, who, rid, "accept")
    with pytest.raises(ValidationFailed):
        svc.resolve_request(db, world["owner"], rid, "maybe")
    svc.resolve_request(db, world["owner"], rid, "reject")
    with pytest.raises(RuleViolation, match="already"):
        svc.resolve_request(db, world["owner"], rid, "accept")
    with pytest.raises(NotFound):
        svc.resolve_request(db, world["owner"], 999999, "accept")


def test_remove_withdraw_keep_rows_and_rejoin_needs_new_request(db, world):  # B22
    tid = world["tp"].term_paper_id
    _join(db, world, world["bob"])
    _join(db, world, world["cat"])
    row_id = db.query(TermPaperCollaborator).filter_by(user_id=world["bob"].user_id).one().term_paper_collaborator_id
    svc.remove_collaborator(db, world["owner"], tid, world["bob"].user_id)
    svc.remove_collaborator(db, world["cat"], tid, world["cat"].user_id)
    assert (_status(db, world, world["bob"]), _status(db, world, world["cat"])) == ("removed", "withdrawn")
    for who in (world["bob"], world["cat"]):  # not active any more: cannot leave again
        with pytest.raises(NotFound):
            svc.remove_collaborator(db, who, tid, who.user_id)
    _join(db, world, world["bob"])  # a new request, accepted -> same row back to active
    again = db.query(TermPaperCollaborator).filter_by(user_id=world["bob"].user_id).one()
    assert again.term_paper_collaborator_id == row_id and again.collaborator_status == "active"


def test_third_parties_cannot_remove(db, world):
    tid = world["tp"].term_paper_id
    _join(db, world, world["bob"])
    for who in (world["cat"], world["prof"]):
        with pytest.raises(Forbidden):
            svc.remove_collaborator(db, who, tid, world["bob"].user_id)
    with pytest.raises(NotFound):
        svc.remove_collaborator(db, world["owner"], tid, world["cat"].user_id)


def test_cancel_only_own_pending_request_and_it_is_deleted(db, world):  # B23
    req = svc.request_collaboration(db, world["bob"], world["tp"].term_paper_id, None)
    rid = req.collaboration_request_id
    for who in (world["cat"], world["owner"], world["prof"]):
        with pytest.raises(Forbidden):
            svc.cancel_request(db, who, rid)
    assert svc.cancel_request(db, world["bob"], rid) == world["tp"].term_paper_id
    assert db.query(CollaborationRequest).count() == 0
    with pytest.raises(NotFound):
        svc.cancel_request(db, world["bob"], rid)
    done = _join(db, world, world["cat"])
    with pytest.raises(RuleViolation, match="pending"):
        svc.cancel_request(db, world["cat"], done.collaboration_request_id)


def test_nothing_changes_once_graded(db, world):  # B20: no membership changes after grading
    tid = world["tp"].term_paper_id
    _join(db, world, world["bob"])
    pending = svc.request_collaboration(db, world["cat"], tid, None)
    _grade(db, world)
    with pytest.raises(RuleViolation, match="graded"):
        svc.request_collaboration(db, world["prof"], tid, None)
    with pytest.raises(RuleViolation, match="graded"):
        svc.resolve_request(db, world["owner"], pending.collaboration_request_id, "accept")
    with pytest.raises(RuleViolation, match="graded"):
        svc.remove_collaborator(db, world["owner"], tid, world["bob"].user_id)
    with pytest.raises(RuleViolation, match="graded"):
        svc.remove_collaborator(db, world["bob"], tid, world["bob"].user_id)
    assert _status(db, world, world["bob"]) == "active" and _status(db, world, world["cat"]) is None
    panel = svc.get_panel(db, world["cat"], tid)
    assert panel.closed_reason and not panel.can_request
    svc.cancel_request(db, world["cat"], pending.collaboration_request_id)  # cancelling is not a membership change


def test_panel_visibility(db, world):
    tid = world["tp"].term_paper_id
    _join(db, world, world["bob"])
    svc.request_collaboration(db, world["cat"], tid, "pls")
    owner, bob, cat, prof = (svc.get_panel(db, world[n], tid) for n in ("owner", "bob", "cat", "prof"))
    assert owner.is_owner and len(owner.requests) == 2 and not owner.can_request
    assert [m.user_id for m in owner.members] == [world["bob"].user_id]
    assert len(bob.requests) == 1 and not bob.can_request          # member: only own, cannot request
    assert len(cat.requests) == 1 and not cat.can_request          # pending already
    assert prof.requests == [] and prof.can_request and not prof.is_owner


def test_semester_isolation_and_term_paper_delete_cascades(db, world, make_user):
    tid = world["tp"].term_paper_id
    _join(db, world, world["bob"])
    svc.request_collaboration(db, world["cat"], tid, None)
    term_papers.delete_term_paper(db, world["owner"], tid)
    assert db.query(TermPaperCollaborator).count() == 0 and db.query(CollaborationRequest).count() == 0
    other = make_user("o@example.com", semester="Old2020")
    with pytest.raises(NotFound):
        svc.get_panel(db, other, tid)
