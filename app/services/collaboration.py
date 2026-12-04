"""Term paper collaboration (B21, B22, B23, B26). Reference for membership/request rows.

Everything starts with a request from the user. The owner accepts or rejects it; accepting is the only way a
membership is created or reactivated (`_activate`), so the owner can never become a member (B21). Rows are
never deleted except a cancelled pending request (B23). Every write locks the term paper row first, and once the
term paper is graded nothing about its membership can change (request, resolve, remove, withdraw).
"""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Conflict, Forbidden, NotFound, RuleViolation, ValidationFailed
from app.core.unit_of_work import transaction
from app.models import CollaborationRequest, TermPaper, TermPaperCollaborator, User
from app.repositories import collaboration as repo
from app.repositories import term_papers as term_papers_repo
from app.repositories import users as users_repo
from app.utils import limits
from app.utils.time import utcnow
from app.utils.validators import check_length

GRADED = "This term paper has been graded; its collaborators can no longer change."


@dataclass
class Panel:
    term_paper: TermPaper
    is_owner: bool
    members: list[TermPaperCollaborator]  # active only
    former: list[TermPaperCollaborator]  # left or removed; the owner only
    my_exit: TermPaperCollaborator | None  # the viewer's own membership if they left or were removed
    requests: list[CollaborationRequest]  # owner: all; others: their own
    can_request: bool
    closed_reason: str | None
    names: dict[int, str]


def _semester() -> str:
    return get_settings().current_semester


def _term_paper(db: Session, term_paper_id: int, for_update: bool = False) -> TermPaper:
    term_paper = term_papers_repo.get_in_semester(db, term_paper_id, _semester(), for_update)
    if term_paper is None:
        raise NotFound("Term paper not found.")
    return term_paper


def _require_open(db: Session, term_paper: TermPaper) -> None:  # B20: a graded item is frozen
    if term_papers_repo.is_graded(db, term_paper.term_paper_id):
        raise RuleViolation(GRADED)


def _activate(db: Session, term_paper: TermPaper, user_id: int) -> None:
    """The only writer of memberships: create, or reactivate the existing row (B21, B22)."""
    if user_id == term_paper.owner_user_id:
        raise RuleViolation("The owner cannot be a collaborator.")
    member = repo.get_member(db, term_paper.term_paper_id, user_id)
    if member is None:
        repo.add(db, TermPaperCollaborator(term_paper_id=term_paper.term_paper_id, user_id=user_id))
    else:
        member.collaborator_status, member.joined_at = "active", utcnow()


def get_panel(db: Session, actor: User, term_paper_id: int) -> Panel:
    term_paper = _term_paper(db, term_paper_id)
    is_owner = term_paper.owner_user_id == actor.user_id
    members = repo.list_active_members(db, term_paper_id)
    requests = repo.list_requests(db, term_paper_id, None if is_owner else actor.user_id)
    closed = GRADED if term_papers_repo.is_graded(db, term_paper_id) else None
    is_member = any(m.user_id == actor.user_id for m in members)
    pending = any(r.requester_user_id == actor.user_id and r.request_status == "pending" for r in requests)
    former = repo.list_former_members(db, term_paper_id) if is_owner else []
    names = users_repo.names_by_id(db, {m.user_id for m in members + former} | {r.requester_user_id for r in requests})
    my_exit = None if is_owner or is_member else repo.get_member(db, term_paper_id, actor.user_id)
    return Panel(term_paper, is_owner, members, former, my_exit, requests, not (is_owner or is_member or pending or closed), closed, names)


def request_collaboration(db: Session, actor: User, term_paper_id: int, message: str | None) -> CollaborationRequest:
    message = check_length((message or "").strip(), limits.REQUEST_MESSAGE, "Message") or None
    with transaction(db):
        term_paper = _term_paper(db, term_paper_id, for_update=True)
        if term_paper.owner_user_id == actor.user_id:  # B21
            raise RuleViolation("You own this term paper.")
        _require_open(db, term_paper)
        member = repo.get_member(db, term_paper_id, actor.user_id)
        if member is not None and member.collaborator_status == "active":  # B21
            raise RuleViolation("You are already a collaborator on this term paper.")
        if repo.pending_request(db, term_paper_id, actor.user_id):
            raise Conflict("You already have a pending request for this term paper.")
        request = CollaborationRequest(term_paper_id=term_paper_id, requester_user_id=actor.user_id, request_message=message)
        repo.add(db, request)
        return request


def resolve_request(db: Session, actor: User, request_id: int, decision: str) -> CollaborationRequest:
    """B22: only the owner resolves. Accepting creates or reactivates the membership in the same transaction."""
    if decision not in ("accept", "reject"):
        raise ValidationFailed("Decision must be accept or reject.")
    request = repo.get_request(db, request_id)
    if request is None:
        raise NotFound("Request not found.")
    with transaction(db):
        term_paper = _term_paper(db, request.term_paper_id, for_update=True)
        if term_paper.owner_user_id != actor.user_id:
            raise Forbidden("Only the owner of the term paper can resolve requests.")
        _require_open(db, term_paper)
        request = repo.get_request(db, request_id, refresh=True)
        if request is None or request.request_status != "pending":
            raise RuleViolation("This request has already been resolved or withdrawn.")
        request.request_status = "accepted" if decision == "accept" else "rejected"
        request.reviewed_by_user_id, request.reviewed_at = actor.user_id, utcnow()
        if decision == "accept":
            _activate(db, term_paper, request.requester_user_id)
        return request


def cancel_request(db: Session, actor: User, request_id: int) -> int:
    """B23: only the requester, only while pending; the row is deleted. Returns the term paper id.
    (Not a membership change, so it stays allowed after grading.)"""
    request = repo.get_request(db, request_id)
    if request is None:
        raise NotFound("Request not found.")
    if request.requester_user_id != actor.user_id:
        raise Forbidden("You can only cancel your own request.")
    term_paper_id = request.term_paper_id
    with transaction(db):
        _term_paper(db, term_paper_id, for_update=True)
        request = repo.get_request(db, request_id, refresh=True)
        if request is None or request.request_status != "pending":
            raise RuleViolation("Only a pending request can be cancelled.")
        repo.delete(db, request)
    return term_paper_id


def remove_collaborator(db: Session, actor: User, term_paper_id: int, user_id: int) -> None:
    """The owner removes a member ('removed'), or a member leaves ('withdrawn'). The row is kept (B22)."""
    with transaction(db):
        term_paper = _term_paper(db, term_paper_id, for_update=True)
        if actor.user_id == term_paper.owner_user_id:
            status = "removed"
        elif actor.user_id == user_id:
            status = "withdrawn"
        else:
            raise Forbidden("Only the owner or the collaborator themself can do this.")
        _require_open(db, term_paper)
        member = repo.get_member(db, term_paper_id, user_id)
        if member is None or member.collaborator_status != "active":
            raise NotFound("This user is not an active collaborator.")
        member.collaborator_status = status
