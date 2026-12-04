from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKeyConstraint, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class TermPaper(Base):
    __tablename__ = "term_papers"
    __table_args__ = (
        UniqueConstraint("proposal_id", name="uq_term_papers_proposal"),
        ForeignKeyConstraint(["proposal_id"], ["proposals.proposal_id"], name="fk_term_papers_proposal", ondelete="RESTRICT"),
        ForeignKeyConstraint(["owner_user_id"], ["users.user_id"], name="fk_term_papers_owner", ondelete="RESTRICT"),
        CheckConstraint("github_repo_url ~* '^https?://'", name="ck_term_papers_url"),
        Index("ix_term_papers_owner", "owner_user_id"),
    )

    term_paper_id: Mapped[int] = pk_column()
    proposal_id: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    owner_user_id: Mapped[int] = mapped_column(BigInteger)
    github_repo_url: Mapped[str] = mapped_column(String(2048))
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
