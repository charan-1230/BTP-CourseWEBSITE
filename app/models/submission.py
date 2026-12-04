from datetime import datetime

from sqlalchemy import BigInteger, ForeignKeyConstraint, Index, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class PaperSubmission(Base):
    __tablename__ = "paper_submissions"
    __table_args__ = (
        ForeignKeyConstraint(["paper_id"], ["research_papers.paper_id"], name="fk_paper_submissions_paper", ondelete="CASCADE"),
        ForeignKeyConstraint(["student_user_id"], ["users.user_id"], name="fk_paper_submissions_student", ondelete="RESTRICT"),
        UniqueConstraint("paper_id", "student_user_id", name="uq_paper_submissions_paper_student"),
        Index("ix_paper_submissions_student", "student_user_id"),
    )

    submission_id: Mapped[int] = pk_column()
    paper_id: Mapped[int] = mapped_column(BigInteger)
    student_user_id: Mapped[int] = mapped_column(BigInteger)
    content: Mapped[str] = mapped_column(Text)
    submitted_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    updated_at: Mapped[datetime | None] = mapped_column(Timestamp)
