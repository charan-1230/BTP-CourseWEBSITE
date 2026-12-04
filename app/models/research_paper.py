from datetime import datetime

from sqlalchemy import (BigInteger, CheckConstraint, ForeignKeyConstraint, Index, SmallInteger, String, Text,
                        UniqueConstraint, text)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class ResearchPaper(Base):
    __tablename__ = "research_papers"
    __table_args__ = (
        ForeignKeyConstraint(["added_by_user_id"], ["users.user_id"], name="fk_research_papers_added_by", ondelete="RESTRICT"),
        ForeignKeyConstraint(["module_id"], ["course_modules.module_id"], name="fk_research_papers_module", ondelete="RESTRICT"),
        ForeignKeyConstraint(["placed_by_user_id"], ["users.user_id"], name="fk_research_papers_placed_by", ondelete="RESTRICT"),
        # DEFERRABLE so reorder/renumber inside one transaction does not collide (B8).
        UniqueConstraint("module_id", "position", name="uq_research_papers_module_position",
                         deferrable=True, initially="DEFERRED"),
        CheckConstraint("position > 0", name="ck_research_papers_position"),
        CheckConstraint("publication_year IS NULL OR publication_year BETWEEN 1900 AND 2100", name="ck_research_papers_year"),
        CheckConstraint(r"doi IS NULL OR doi ~ '^10\.\d{4,9}/\S+$'", name="ck_research_papers_doi"),
        CheckConstraint("paper_url ~* '^https?://'", name="ck_research_papers_paper_url"),
        CheckConstraint("pdf_url IS NULL OR pdf_url ~* '^https?://'", name="ck_research_papers_pdf_url"),
        Index("ix_research_papers_doi", "doi", postgresql_where=text("doi IS NOT NULL")),
    )

    paper_id: Mapped[int] = pk_column()
    title: Mapped[str] = mapped_column(String(500))
    abstract: Mapped[str | None] = mapped_column(Text)
    publication_year: Mapped[int | None] = mapped_column(SmallInteger)
    doi: Mapped[str | None] = mapped_column(String(255))
    paper_url: Mapped[str] = mapped_column(String(2048))
    pdf_url: Mapped[str | None] = mapped_column(String(2048))
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    added_by_user_id: Mapped[int] = mapped_column(BigInteger)
    module_id: Mapped[int] = mapped_column(BigInteger)
    position: Mapped[int]
    placed_by_user_id: Mapped[int] = mapped_column(BigInteger)
    placed_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    submission_enabled: Mapped[bool] = mapped_column(server_default=text("true"))
    submission_deadline: Mapped[datetime | None] = mapped_column(Timestamp)
