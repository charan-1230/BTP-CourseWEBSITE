from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, ForeignKeyConstraint, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class CourseModule(Base):
    __tablename__ = "course_modules"
    __table_args__ = (
        ForeignKeyConstraint(["created_by_user_id"], ["users.user_id"], name="fk_course_modules_created_by", ondelete="RESTRICT"),
        CheckConstraint("module_order > 0", name="ck_course_modules_order"),
    )

    module_id: Mapped[int] = pk_column()
    module_name: Mapped[str] = mapped_column(String(200))
    module_description: Mapped[str | None] = mapped_column(Text)
    module_order: Mapped[int]
    ordering_locked: Mapped[bool] = mapped_column(server_default=text("false"))
    created_by_user_id: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
