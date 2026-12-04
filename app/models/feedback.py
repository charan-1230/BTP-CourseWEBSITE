from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKeyConstraint, Index, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        ForeignKeyConstraint(["author_user_id"], ["users.user_id"], name="fk_feedback_author", ondelete="RESTRICT"),
        ForeignKeyConstraint(["proposal_id"], ["proposals.proposal_id"], name="fk_feedback_proposal", ondelete="CASCADE"),
        ForeignKeyConstraint(["term_paper_id"], ["term_papers.term_paper_id"], name="fk_feedback_term_paper", ondelete="CASCADE"),
        CheckConstraint("(proposal_id IS NOT NULL) <> (term_paper_id IS NOT NULL)", name="ck_feedback_one_target"),
        Index("ix_feedback_proposal", "proposal_id", "created_at"),
        Index("ix_feedback_term_paper", "term_paper_id", "created_at"),
        Index("ix_feedback_author", "author_user_id"),
    )

    feedback_id: Mapped[int] = pk_column()
    author_user_id: Mapped[int] = mapped_column(BigInteger)
    proposal_id: Mapped[int | None] = mapped_column(BigInteger)
    term_paper_id: Mapped[int | None] = mapped_column(BigInteger)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    updated_at: Mapped[datetime | None] = mapped_column(Timestamp)


class FeedbackUpvote(Base):
    __tablename__ = "feedback_upvotes"
    __table_args__ = (
        UniqueConstraint("feedback_id", "user_id", name="uq_feedback_upvotes_feedback_user"),
        ForeignKeyConstraint(["feedback_id"], ["feedback.feedback_id"], name="fk_feedback_upvotes_feedback", ondelete="CASCADE"),
        ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_feedback_upvotes_user", ondelete="RESTRICT"),
        Index("ix_feedback_upvotes_user", "user_id"),
    )

    feedback_upvote_id: Mapped[int] = pk_column()
    feedback_id: Mapped[int] = mapped_column(BigInteger)
    user_id: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
