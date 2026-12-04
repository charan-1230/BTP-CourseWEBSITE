"""Proposal queries. A proposal's semester comes through its creator (users.semester)."""
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (Feedback, FeedbackReview, GradedItemIssue, Proposal, ProposalReview, TermPaper, User)


def like_pattern(text: str) -> str:
    """Contains-pattern with the user's %, _ and \\ taken literally."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_in_semester(db: Session, semester: str, q: str = "", status: str = "", creator_id: int | None = None) -> list[Proposal]:
    stmt = select(Proposal).join(User, User.user_id == Proposal.created_by_user_id).where(User.semester == semester)
    if q:
        stmt = stmt.where(or_(Proposal.title.ilike(like_pattern(q), escape="\\"), Proposal.description.ilike(like_pattern(q), escape="\\")))
    if status:
        stmt = stmt.where(Proposal.proposal_status == status)
    if creator_id is not None:
        stmt = stmt.where(Proposal.created_by_user_id == creator_id)
    return list(db.scalars(stmt.order_by(Proposal.created_at.desc(), Proposal.proposal_id.desc())))


def get_in_semester(db: Session, proposal_id: int, semester: str, for_update: bool = False) -> Proposal | None:
    stmt = (
        select(Proposal)
        .join(User, User.user_id == Proposal.created_by_user_id)
        .where(Proposal.proposal_id == proposal_id, User.semester == semester)
    )
    if for_update:
        stmt = stmt.with_for_update(of=Proposal)  # serialises check-then-change (B19/B20)
    return db.scalar(stmt)


def get_term_paper(db: Session, proposal_id: int) -> TermPaper | None:
    return db.scalar(select(TermPaper).where(TermPaper.proposal_id == proposal_id))


def is_graded(db: Session, proposal_id: int) -> bool:
    stmt = select(ProposalReview.proposal_review_id).where(ProposalReview.proposal_id == proposal_id, ProposalReview.grade.is_not(None))
    return db.scalar(stmt) is not None


def has_graded_feedback(db: Session, proposal_id: int) -> bool:
    stmt = (
        select(FeedbackReview.feedback_review_id)
        .join(Feedback, Feedback.feedback_id == FeedbackReview.feedback_id)
        .where(Feedback.proposal_id == proposal_id, FeedbackReview.score.is_not(None))
    )
    return db.scalar(stmt.limit(1)) is not None


def has_issue(db: Session, proposal_id: int) -> bool:
    return db.scalar(select(GradedItemIssue.issue_id).where(GradedItemIssue.proposal_id == proposal_id).limit(1)) is not None


def add(db: Session, proposal: Proposal) -> Proposal:
    db.add(proposal)
    db.flush()
    return proposal


def delete(db: Session, proposal: Proposal) -> None:
    db.delete(proposal)
    db.flush()
