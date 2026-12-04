"""Collaboration queries (members and requests of a term paper)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CollaborationRequest, TermPaperCollaborator


def get_member(db: Session, term_paper_id: int, user_id: int) -> TermPaperCollaborator | None:
    stmt = select(TermPaperCollaborator).where(
        TermPaperCollaborator.term_paper_id == term_paper_id, TermPaperCollaborator.user_id == user_id)
    return db.scalar(stmt)


def list_active_members(db: Session, term_paper_id: int) -> list[TermPaperCollaborator]:
    stmt = (
        select(TermPaperCollaborator)
        .where(TermPaperCollaborator.term_paper_id == term_paper_id, TermPaperCollaborator.collaborator_status == "active")
        .order_by(TermPaperCollaborator.joined_at, TermPaperCollaborator.term_paper_collaborator_id)
    )
    return list(db.scalars(stmt))


def list_former_members(db: Session, term_paper_id: int) -> list[TermPaperCollaborator]:
    """Members who left (withdrawn) or were removed; the row is kept (B22)."""
    stmt = (
        select(TermPaperCollaborator)
        .where(TermPaperCollaborator.term_paper_id == term_paper_id, TermPaperCollaborator.collaborator_status != "active")
        .order_by(TermPaperCollaborator.term_paper_collaborator_id.desc())
    )
    return list(db.scalars(stmt))


def get_request(db: Session, request_id: int, refresh: bool = False) -> CollaborationRequest | None:
    """`refresh=True` re-reads the row (use after locking the term paper, since it may have changed meanwhile)."""
    return db.get(CollaborationRequest, request_id, populate_existing=refresh)


def pending_request(db: Session, term_paper_id: int, user_id: int) -> CollaborationRequest | None:
    stmt = select(CollaborationRequest).where(
        CollaborationRequest.term_paper_id == term_paper_id, CollaborationRequest.requester_user_id == user_id,
        CollaborationRequest.request_status == "pending")
    return db.scalar(stmt)


def list_requests(db: Session, term_paper_id: int, requester_id: int | None = None) -> list[CollaborationRequest]:
    stmt = select(CollaborationRequest).where(CollaborationRequest.term_paper_id == term_paper_id)
    if requester_id is not None:
        stmt = stmt.where(CollaborationRequest.requester_user_id == requester_id)
    return list(db.scalars(stmt.order_by(CollaborationRequest.requested_at.desc(), CollaborationRequest.collaboration_request_id.desc())))


def add(db: Session, row: TermPaperCollaborator | CollaborationRequest) -> None:
    db.add(row)
    db.flush()


def delete(db: Session, row: CollaborationRequest) -> None:
    db.delete(row)
    db.flush()
