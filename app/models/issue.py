from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKeyConstraint, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column

_T = "graded_item_issues"


def _pending_unique(name: str, col: str) -> Index:
    return Index(f"uq_{_T}_pending_{name}", "raised_by_user_id", col, unique=True,
                 postgresql_where=text(f"issue_status = 'pending' AND {col} IS NOT NULL"))


def _target_index(name: str, col: str) -> Index:
    return Index(f"ix_{_T}_{name}", col, postgresql_where=text(f"{col} IS NOT NULL"))


class GradedItemIssue(Base):
    """An objection to a graded item. Exactly one target FK is set and must match issue_type."""
    __tablename__ = _T
    __table_args__ = (
        ForeignKeyConstraint(["raised_by_user_id"], ["users.user_id"], name=f"fk_{_T}_raised_by", ondelete="RESTRICT"),
        ForeignKeyConstraint(["paper_submission_id"], ["paper_submissions.submission_id"], name=f"fk_{_T}_submission", ondelete="RESTRICT"),
        ForeignKeyConstraint(["proposal_id"], ["proposals.proposal_id"], name=f"fk_{_T}_proposal", ondelete="RESTRICT"),
        ForeignKeyConstraint(["term_paper_id"], ["term_papers.term_paper_id"], name=f"fk_{_T}_term_paper", ondelete="RESTRICT"),
        ForeignKeyConstraint(["feedback_id"], ["feedback.feedback_id"], name=f"fk_{_T}_feedback", ondelete="RESTRICT"),
        ForeignKeyConstraint(["resolved_by_user_id"], ["users.user_id"], name=f"fk_{_T}_resolved_by", ondelete="RESTRICT"),
        CheckConstraint("issue_type IN ('submission', 'proposal', 'term_paper', 'feedback')", name=f"ck_{_T}_type"),
        CheckConstraint("issue_status IN ('pending', 'resolved')", name=f"ck_{_T}_status"),
        CheckConstraint(
            "(issue_type = 'submission' AND paper_submission_id IS NOT NULL AND proposal_id IS NULL AND term_paper_id IS NULL AND feedback_id IS NULL) "
            "OR (issue_type = 'proposal' AND proposal_id IS NOT NULL AND paper_submission_id IS NULL AND term_paper_id IS NULL AND feedback_id IS NULL) "
            "OR (issue_type = 'term_paper' AND term_paper_id IS NOT NULL AND paper_submission_id IS NULL AND proposal_id IS NULL AND feedback_id IS NULL) "
            "OR (issue_type = 'feedback' AND feedback_id IS NOT NULL AND paper_submission_id IS NULL AND proposal_id IS NULL AND term_paper_id IS NULL)",
            name=f"ck_{_T}_target"),
        CheckConstraint(
            "(issue_status = 'pending' AND resolved_by_user_id IS NULL AND resolved_at IS NULL AND resolution_note IS NULL) "
            "OR (issue_status = 'resolved' AND resolved_by_user_id IS NOT NULL AND resolved_at IS NOT NULL)",
            name=f"ck_{_T}_resolution"),
        _pending_unique("submission", "paper_submission_id"),
        _pending_unique("proposal", "proposal_id"),
        _pending_unique("term_paper", "term_paper_id"),
        _pending_unique("feedback", "feedback_id"),
        Index(f"ix_{_T}_inbox", "issue_status", "raised_at"),
        Index(f"ix_{_T}_raised_by", "raised_by_user_id"),
        _target_index("submission", "paper_submission_id"),
        _target_index("proposal", "proposal_id"),
        _target_index("term_paper", "term_paper_id"),
        _target_index("feedback", "feedback_id"),
    )

    issue_id: Mapped[int] = pk_column()
    raised_by_user_id: Mapped[int] = mapped_column(BigInteger)
    paper_submission_id: Mapped[int | None] = mapped_column(BigInteger)
    proposal_id: Mapped[int | None] = mapped_column(BigInteger)
    term_paper_id: Mapped[int | None] = mapped_column(BigInteger)
    feedback_id: Mapped[int | None] = mapped_column(BigInteger)
    issue_type: Mapped[str] = mapped_column(String(15))
    issue_description: Mapped[str] = mapped_column(Text)
    issue_status: Mapped[str] = mapped_column(String(10), server_default=text("'pending'"))
    raised_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    resolved_by_user_id: Mapped[int | None] = mapped_column(BigInteger)
    resolved_at: Mapped[datetime | None] = mapped_column(Timestamp)
    resolution_note: Mapped[str | None] = mapped_column(Text)
