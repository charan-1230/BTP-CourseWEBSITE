from datetime import datetime

from sqlalchemy import CheckConstraint, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('professor', 'TA', 'student')", name="ck_users_role"),
        CheckConstraint(
            "github_username IS NULL OR github_username ~ '^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$'",
            name="ck_users_github_username",
        ),
        Index("uq_users_email_semester", func.lower(text("email")), "semester", unique=True),
    )

    user_id: Mapped[int] = pk_column()
    full_name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    github_username: Mapped[str | None] = mapped_column(String(39))
    role: Mapped[str] = mapped_column(String(10))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    semester: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
