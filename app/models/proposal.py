from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKeyConstraint, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class Proposal(Base):
    __tablename__ = "proposals"
    __table_args__ = (
        ForeignKeyConstraint(["created_by_user_id"], ["users.user_id"], name="fk_proposals_created_by", ondelete="RESTRICT"),
        CheckConstraint("proposal_status IN ('available', 'taken')", name="ck_proposals_status"),
        Index("ix_proposals_created_by", "created_by_user_id"),
    )

    proposal_id: Mapped[int] = pk_column()
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    created_by_user_id: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    updated_at: Mapped[datetime | None] = mapped_column(Timestamp)
    proposal_status: Mapped[str] = mapped_column(String(10), server_default=text("'available'"))
    reference_links: Mapped[str | None] = mapped_column(Text)
