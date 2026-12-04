"""Research proposals (B19, B20, B26).

Any role creates and reads. Only the author edits; the author or the professor deletes (design 17.4.7).
`proposal_status` is never set from a request: Phase 8 flips it with the term paper, in the same transaction (B19).
A graded proposal is frozen (B20); `_edit_block` / `_delete_block` return the friendly reason or None.
"""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Forbidden, NotFound, RuleViolation, ValidationFailed
from app.core.unit_of_work import transaction
from app.models import Proposal, TermPaper, User
from app.repositories import papers as papers_repo
from app.repositories import proposals as repo
from app.repositories import users as users_repo
from app.utils import limits
from app.utils.time import utcnow
from app.utils.validators import parse_reference_links, required_text


@dataclass
class Row:
    proposal: Proposal
    creator: str


@dataclass
class Detail:
    proposal: Proposal
    creator: str
    term_paper: TermPaper | None
    term_paper_owner: str | None
    edit_block: str | None  # why it cannot be edited right now (None = editable)
    paper_titles: dict[int, str]  # in-app papers linked from the references

    @property
    def _lines(self) -> list[str]:
        return (self.proposal.reference_links or "").splitlines()

    @property
    def linked_paper_ids(self) -> list[int]:
        return [int(line[len("/papers/"):]) for line in self._lines if line.startswith("/papers/")]

    @property
    def external_links(self) -> list[str]:
        return [line for line in self._lines if not line.startswith("/papers/")]


def _semester() -> str:
    return get_settings().current_semester


def _clean(db: Session, title: str, description: str, reference_links: str | None, paper_ids: list[int]) -> dict:
    """Papers picked from the app are stored as `/papers/<id>` lines in front of the external links."""
    known = {p.paper_id for p in papers_repo.list_in_semester(db, _semester())}
    if not set(paper_ids) <= known:
        raise ValidationFailed("One of the chosen papers does not exist.")
    lines = [f"/papers/{i}" for i in dict.fromkeys(paper_ids)] + (reference_links or "").splitlines()
    return {
        "title": required_text(title, limits.PROPOSAL_TITLE, "Title"),
        "description": required_text(description, limits.PROPOSAL_DESCRIPTION, "Description"),
        "reference_links": parse_reference_links("\n".join(lines), limits.MAX_REFERENCE_LINKS),
    }


def _load(db: Session, proposal_id: int, for_update: bool = False) -> Proposal:
    proposal = repo.get_in_semester(db, proposal_id, _semester(), for_update)
    if proposal is None:
        raise NotFound("Proposal not found.")
    return proposal


def _edit_block(db: Session, proposal: Proposal) -> str | None:  # B20
    if repo.is_graded(db, proposal.proposal_id):
        return "This proposal has been graded and can no longer be changed."
    return None


def _delete_block(db: Session, proposal: Proposal) -> str | None:  # B19, B20
    if repo.get_term_paper(db, proposal.proposal_id):
        return "Cannot delete: a term paper was started from this proposal. Delete the term paper first."
    if repo.is_graded(db, proposal.proposal_id):
        return "Cannot delete: this proposal has been graded."
    if repo.has_graded_feedback(db, proposal.proposal_id):
        return "Cannot delete: feedback on this proposal has been graded."
    if repo.has_issue(db, proposal.proposal_id):
        return "Cannot delete: an objection exists for this proposal."
    return None


def list_proposals(db: Session, actor: User, q: str = "", status: str = "", mine: bool = False) -> list[Row]:
    proposals = repo.list_in_semester(db, _semester(), q.strip(), status, actor.user_id if mine else None)
    names = users_repo.names_by_id(db, {p.created_by_user_id for p in proposals})
    return [Row(p, names[p.created_by_user_id]) for p in proposals]


def get_proposal(db: Session, proposal_id: int) -> Detail:
    proposal = _load(db, proposal_id)
    term_paper = repo.get_term_paper(db, proposal_id)
    ids = {proposal.created_by_user_id} | ({term_paper.owner_user_id} if term_paper else set())
    names = users_repo.names_by_id(db, ids)
    titles = {p.paper_id: p.title for p in papers_repo.list_in_semester(db, _semester())}
    return Detail(proposal, names[proposal.created_by_user_id], term_paper,
                  names[term_paper.owner_user_id] if term_paper else None, _edit_block(db, proposal), titles)


def create_proposal(db: Session, actor: User, title: str, description: str, reference_links: str | None = None,
                    paper_ids: list[int] = ()) -> Proposal:
    fields = _clean(db, title, description, reference_links, list(paper_ids))
    with transaction(db):
        return repo.add(db, Proposal(**fields, created_by_user_id=actor.user_id))


def update_proposal(db: Session, actor: User, proposal_id: int, title: str, description: str, reference_links: str | None = None,
                    paper_ids: list[int] = ()) -> Proposal:
    proposal = _load(db, proposal_id, for_update=True)
    if proposal.created_by_user_id != actor.user_id:
        raise Forbidden("Only the author can edit this proposal.")
    if reason := _edit_block(db, proposal):
        raise RuleViolation(reason)
    fields = _clean(db, title, description, reference_links, list(paper_ids))
    with transaction(db):
        for name, value in fields.items():
            setattr(proposal, name, value)
        proposal.updated_at = utcnow()
    return proposal


def delete_proposal(db: Session, actor: User, proposal_id: int) -> None:
    proposal = _load(db, proposal_id, for_update=True)
    if proposal.created_by_user_id != actor.user_id and actor.role != "professor":
        raise Forbidden("Only the author or the professor can delete this proposal.")
    if reason := _delete_block(db, proposal):
        raise RuleViolation(reason)
    with transaction(db):
        repo.delete(db, proposal)
