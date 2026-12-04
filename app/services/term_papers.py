"""Term papers (B19, B20, B26). Reference for a status that mirrors another row.

A term paper is started from an available proposal. Creating one marks the proposal `taken` and deleting one
sets it back to `available`, both in the same transaction (B19). This service is the only writer of
`proposal_status`. Lock order is always proposal first, then term paper. Only the owner edits; the owner or the
professor deletes; a graded term paper is frozen (B20).
"""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Forbidden, NotFound, RuleViolation
from app.core.unit_of_work import transaction
from app.models import Proposal, TermPaper, User
from app.repositories import proposals as proposals_repo
from app.repositories import term_papers as repo
from app.repositories import users as users_repo
from app.utils import limits
from app.utils.validators import check_length, required_text, validate_url


@dataclass
class Row:
    term_paper: TermPaper
    proposal_title: str
    owner: str


@dataclass
class Detail(Row):
    proposal: Proposal
    edit_block: str | None  # why it cannot be edited right now (None = editable)


def _semester() -> str:
    return get_settings().current_semester


def _clean(title: str, description: str | None, url: str) -> dict:
    description = check_length((description or "").strip(), limits.TERM_PAPER_DESCRIPTION, "Description")
    return {
        "title": required_text(title, limits.PROPOSAL_TITLE, "Title"),
        "description": description or None,
        "github_repo_url": validate_url(url, "Link", https_only=True),
    }


def _load(db: Session, term_paper_id: int, for_update: bool = False) -> TermPaper:
    term_paper = repo.get_in_semester(db, term_paper_id, _semester(), for_update)
    if term_paper is None:
        raise NotFound("Term paper not found.")
    return term_paper


def _edit_block(db: Session, term_paper: TermPaper) -> str | None:  # B20
    if repo.is_graded(db, term_paper.term_paper_id):
        return "This term paper has been graded and can no longer be changed."
    return None


def _delete_block(db: Session, term_paper: TermPaper) -> str | None:  # B20
    if repo.is_graded(db, term_paper.term_paper_id):
        return "Cannot delete: this term paper has been graded."
    if repo.has_graded_feedback(db, term_paper.term_paper_id):
        return "Cannot delete: feedback on this term paper has been graded."
    if repo.has_issue(db, term_paper.term_paper_id):
        return "Cannot delete: an objection exists for this term paper."
    return None


def list_term_papers(db: Session, q: str = "") -> list[Row]:
    term_papers = repo.list_in_semester(db, _semester(), q.strip())
    titles = {t.proposal_id: proposals_repo.get_in_semester(db, t.proposal_id, _semester()).title for t in term_papers}
    names = users_repo.names_by_id(db, {t.owner_user_id for t in term_papers})
    return [Row(t, titles[t.proposal_id], names[t.owner_user_id]) for t in term_papers]


def get_term_paper(db: Session, term_paper_id: int) -> Detail:
    term_paper = _load(db, term_paper_id)
    proposal = proposals_repo.get_in_semester(db, term_paper.proposal_id, _semester())
    owner = users_repo.names_by_id(db, {term_paper.owner_user_id})[term_paper.owner_user_id]
    return Detail(term_paper, proposal.title, owner, proposal, _edit_block(db, term_paper))


def create_term_paper(db: Session, actor: User, proposal_id: int, title: str, description: str | None, url: str) -> TermPaper:
    fields = _clean(title, description, url)  # validate before touching anything
    with transaction(db):
        proposal = proposals_repo.get_in_semester(db, proposal_id, _semester(), for_update=True)
        if proposal is None:
            raise NotFound("Proposal not found.")
        if proposal.proposal_status != "available":
            raise RuleViolation("This proposal is already taken by another term paper.")
        term_paper = repo.add(db, TermPaper(**fields, proposal_id=proposal_id, owner_user_id=actor.user_id))
        proposal.proposal_status = "taken"  # B19: same transaction as the insert
        return term_paper


def update_term_paper(db: Session, actor: User, term_paper_id: int, title: str, description: str | None, url: str) -> TermPaper:
    term_paper = _load(db, term_paper_id, for_update=True)
    if term_paper.owner_user_id != actor.user_id:
        raise Forbidden("Only the owner can edit this term paper.")
    if reason := _edit_block(db, term_paper):
        raise RuleViolation(reason)
    fields = _clean(title, description, url)
    with transaction(db):
        for name, value in fields.items():
            setattr(term_paper, name, value)
    return term_paper


def delete_term_paper(db: Session, actor: User, term_paper_id: int) -> None:
    term_paper = _load(db, term_paper_id)
    if term_paper.owner_user_id != actor.user_id and actor.role != "professor":
        raise Forbidden("Only the owner or the professor can delete this term paper.")
    with transaction(db):
        proposal = proposals_repo.get_in_semester(db, term_paper.proposal_id, _semester(), for_update=True)  # parent first
        term_paper = _load(db, term_paper_id, for_update=True)
        if reason := _delete_block(db, term_paper):
            raise RuleViolation(reason)
        repo.delete(db, term_paper)
        proposal.proposal_status = "available"  # B19: same transaction as the delete
