from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKeyConstraint, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class TermPaperCollaborator(Base):
    __tablename__ = "term_paper_collaborators"
    __table_args__ = (
        UniqueConstraint("term_paper_id", "user_id", name="uq_term_paper_collaborators_paper_user"),
        ForeignKeyConstraint(["term_paper_id"], ["term_papers.term_paper_id"], name="fk_term_paper_collaborators_term_paper", ondelete="CASCADE"),
        ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_term_paper_collaborators_user", ondelete="RESTRICT"),
        CheckConstraint("collaborator_status IN ('active', 'removed', 'withdrawn')", name="ck_term_paper_collaborators_status"),
        Index("ix_term_paper_collaborators_user", "user_id"),
    )

    term_paper_collaborator_id: Mapped[int] = pk_column()
    term_paper_id: Mapped[int] = mapped_column(BigInteger)
    user_id: Mapped[int] = mapped_column(BigInteger)
    joined_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    collaborator_status: Mapped[str] = mapped_column(String(10), server_default=text("'active'"))


class CollaborationRequest(Base):
    __tablename__ = "collaboration_requests"
    __table_args__ = (
        ForeignKeyConstraint(["term_paper_id"], ["term_papers.term_paper_id"], name="fk_collaboration_requests_term_paper", ondelete="CASCADE"),
        ForeignKeyConstraint(["requester_user_id"], ["users.user_id"], name="fk_collaboration_requests_requester", ondelete="RESTRICT"),
        ForeignKeyConstraint(["reviewed_by_user_id"], ["users.user_id"], name="fk_collaboration_requests_reviewer", ondelete="RESTRICT"),
        CheckConstraint("request_status IN ('pending', 'accepted', 'rejected')", name="ck_collaboration_requests_status"),
        CheckConstraint(
            "(request_status = 'pending' AND reviewed_by_user_id IS NULL AND reviewed_at IS NULL) "
            "OR (request_status <> 'pending' AND reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_collaboration_requests_resolution",
        ),
        Index("uq_collaboration_requests_pending", "term_paper_id", "requester_user_id", unique=True,
              postgresql_where=text("request_status = 'pending'")),
        Index("ix_collaboration_requests_paper_status", "term_paper_id", "request_status"),
        Index("ix_collaboration_requests_requester", "requester_user_id"),
    )

    collaboration_request_id: Mapped[int] = pk_column()
    term_paper_id: Mapped[int] = mapped_column(BigInteger)
    requester_user_id: Mapped[int] = mapped_column(BigInteger)
    request_message: Mapped[str | None] = mapped_column(String(1000))
    request_status: Mapped[str] = mapped_column(String(10), server_default=text("'pending'"))
    requested_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    reviewed_by_user_id: Mapped[int | None] = mapped_column(BigInteger)
    reviewed_at: Mapped[datetime | None] = mapped_column(Timestamp)
