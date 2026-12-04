"""The four review tables share one shape (design 18.2). Effective grade = COALESCE(override, base); not stored."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, ForeignKeyConstraint, Index, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Grade, Timestamp, pk_column


def _review_args(table: str, target_col: str, target_ref: str, target_short: str, value: str, override: str):
    """Constraints/indexes common to all review tables, named exactly as in db/init_db.sql."""
    return (
        UniqueConstraint(target_col, name=f"uq_{table}_{target_short}"),
        ForeignKeyConstraint([target_col], [target_ref], name=f"fk_{table}_{target_short}", ondelete="CASCADE"),
        ForeignKeyConstraint(["reviewer_user_id"], ["users.user_id"], name=f"fk_{table}_reviewer", ondelete="RESTRICT"),
        ForeignKeyConstraint(["faculty_override_by_user_id"], ["users.user_id"], name=f"fk_{table}_override_by", ondelete="RESTRICT"),
        CheckConstraint(f"{value} IS NULL OR {value} BETWEEN 0 AND 10", name=f"ck_{table}_{value}"),
        CheckConstraint(f"{override} IS NULL OR {override} BETWEEN 0 AND 10", name=f"ck_{table}_{override.replace('faculty_', '')}"),
        CheckConstraint(
            f"({override} IS NULL) = (faculty_override_by_user_id IS NULL) AND ({override} IS NULL) = (faculty_override_at IS NULL)",
            name=f"ck_{table}_override_together"),
        CheckConstraint(f"faculty_override_reason IS NULL OR {override} IS NOT NULL", name=f"ck_{table}_reason_needs_override"),
        CheckConstraint(f"{override} IS NULL OR {value} IS NOT NULL", name=f"ck_{table}_override_needs_base"),
        CheckConstraint(f"published_at IS NULL OR {value} IS NOT NULL", name=f"ck_{table}_published_needs_base"),
        Index(f"ix_{table}_reviewer", "reviewer_user_id"),
    )


class _ReviewColumns:
    """Columns shared by all review tables (the grade and feedback columns differ and are per-class)."""
    reviewer_user_id: Mapped[int] = mapped_column(BigInteger)
    reviewed_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    faculty_override_by_user_id: Mapped[int | None] = mapped_column(BigInteger)
    faculty_override_at: Mapped[datetime | None] = mapped_column(Timestamp)
    faculty_override_reason: Mapped[str | None] = mapped_column(Text)
    objection_deadline: Mapped[datetime | None] = mapped_column(Timestamp)  # NULL = objections not open
    published_at: Mapped[datetime | None] = mapped_column(Timestamp)  # NULL = unpublished


class SubmissionReview(_ReviewColumns, Base):
    __tablename__ = "submission_reviews"
    __table_args__ = _review_args("submission_reviews", "submission_id", "paper_submissions.submission_id",
                                  "submission", "grade", "faculty_override_grade")
    review_id: Mapped[int] = pk_column()
    submission_id: Mapped[int] = mapped_column(BigInteger)
    grade: Mapped[Decimal | None] = mapped_column(Grade)
    feedback: Mapped[str | None] = mapped_column(Text)
    faculty_override_grade: Mapped[Decimal | None] = mapped_column(Grade)


class ProposalReview(_ReviewColumns, Base):
    __tablename__ = "proposal_reviews"
    __table_args__ = _review_args("proposal_reviews", "proposal_id", "proposals.proposal_id",
                                  "proposal", "grade", "faculty_override_grade")
    proposal_review_id: Mapped[int] = pk_column()
    proposal_id: Mapped[int] = mapped_column(BigInteger)
    grade: Mapped[Decimal | None] = mapped_column(Grade)
    feedback: Mapped[str | None] = mapped_column(Text)
    faculty_override_grade: Mapped[Decimal | None] = mapped_column(Grade)


class TermPaperReview(_ReviewColumns, Base):
    __tablename__ = "term_paper_reviews"
    __table_args__ = _review_args("term_paper_reviews", "term_paper_id", "term_papers.term_paper_id",
                                  "term_paper", "grade", "faculty_override_grade")
    term_paper_review_id: Mapped[int] = pk_column()
    term_paper_id: Mapped[int] = mapped_column(BigInteger)
    grade: Mapped[Decimal | None] = mapped_column(Grade)
    feedback: Mapped[str | None] = mapped_column(Text)
    faculty_override_grade: Mapped[Decimal | None] = mapped_column(Grade)


class FeedbackReview(_ReviewColumns, Base):
    __tablename__ = "feedback_reviews"
    __table_args__ = _review_args("feedback_reviews", "feedback_id", "feedback.feedback_id",
                                  "feedback", "score", "faculty_override_score")
    feedback_review_id: Mapped[int] = pk_column()
    feedback_id: Mapped[int] = mapped_column(BigInteger)
    score: Mapped[Decimal | None] = mapped_column(Grade)
    review_note: Mapped[str | None] = mapped_column(Text)
    faculty_override_score: Mapped[Decimal | None] = mapped_column(Grade)
