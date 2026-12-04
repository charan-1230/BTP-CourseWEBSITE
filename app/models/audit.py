"""AuditLog. The table exists so the DB supports future audit logging; the backend does NOT write to it yet."""
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, ForeignKeyConstraint, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        ForeignKeyConstraint(["actor_user_id"], ["users.user_id"], name="fk_audit_logs_actor", ondelete="RESTRICT"),
        CheckConstraint("actor_role IN ('professor', 'TA', 'student')", name="ck_audit_logs_actor_role"),
        CheckConstraint("previous_values IS NOT NULL OR new_values IS NOT NULL", name="ck_audit_logs_snapshot"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id", "created_at", "audit_log_id"),
        Index("ix_audit_logs_actor", "actor_user_id", "created_at"),
    )

    audit_log_id: Mapped[int] = pk_column()
    actor_user_id: Mapped[int] = mapped_column(BigInteger)
    actor_role: Mapped[str] = mapped_column(String(10))
    action_type: Mapped[str] = mapped_column(String(50))
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[int] = mapped_column(BigInteger)
    previous_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    new_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
