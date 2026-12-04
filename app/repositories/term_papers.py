"""Term paper queries. A term paper's semester comes through its proposal (proposal -> creator)."""
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Feedback, FeedbackReview, GradedItemIssue, Proposal, TermPaper, TermPaperReview, User
from app.repositories.proposals import like_pattern


def _in_semester(semester: str):
    return (
        select(TermPaper)
        .join(Proposal, Proposal.proposal_id == TermPaper.proposal_id)
        .join(User, User.user_id == Proposal.created_by_user_id)
        .where(User.semester == semester)
    )


def list_in_semester(db: Session, semester: str, q: str = "") -> list[TermPaper]:
    stmt = _in_semester(semester)
    if q:
        stmt = stmt.where(or_(TermPaper.title.ilike(like_pattern(q), escape="\\"), TermPaper.description.ilike(like_pattern(q), escape="\\")))
    return list(db.scalars(stmt.order_by(TermPaper.created_at.desc(), TermPaper.term_paper_id.desc())))


def get_in_semester(db: Session, term_paper_id: int, semester: str, for_update: bool = False) -> TermPaper | None:
    stmt = _in_semester(semester).where(TermPaper.term_paper_id == term_paper_id)
    if for_update:
        stmt = stmt.with_for_update(of=TermPaper)
    return db.scalar(stmt)


def is_graded(db: Session, term_paper_id: int) -> bool:
    stmt = select(TermPaperReview.term_paper_review_id).where(
        TermPaperReview.term_paper_id == term_paper_id, TermPaperReview.grade.is_not(None))
    return db.scalar(stmt) is not None


def has_graded_feedback(db: Session, term_paper_id: int) -> bool:
    stmt = (
        select(FeedbackReview.feedback_review_id)
        .join(Feedback, Feedback.feedback_id == FeedbackReview.feedback_id)
        .where(Feedback.term_paper_id == term_paper_id, FeedbackReview.score.is_not(None))
    )
    return db.scalar(stmt.limit(1)) is not None


def has_issue(db: Session, term_paper_id: int) -> bool:
    return db.scalar(select(GradedItemIssue.issue_id).where(GradedItemIssue.term_paper_id == term_paper_id).limit(1)) is not None


def add(db: Session, term_paper: TermPaper) -> TermPaper:
    db.add(term_paper)
    db.flush()
    return term_paper


def delete(db: Session, term_paper: TermPaper) -> None:
    db.delete(term_paper)
    db.flush()
