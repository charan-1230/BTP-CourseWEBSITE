"""Course module queries. A module belongs to a semester through its creator (created_by_user_id)."""
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models import CourseModule, ResearchPaper, User


def list_in_semester(db: Session, semester: str) -> list[CourseModule]:
    stmt = (
        select(CourseModule)
        .join(User, User.user_id == CourseModule.created_by_user_id)
        .where(User.semester == semester)
        .order_by(CourseModule.module_order)
    )
    return list(db.scalars(stmt))


def get_in_semester(db: Session, module_id: int, semester: str) -> CourseModule | None:
    return next((m for m in list_in_semester(db, semester) if m.module_id == module_id), None)


def count_papers(db: Session, module_id: int) -> int:
    return db.scalar(select(func.count()).select_from(ResearchPaper).where(ResearchPaper.module_id == module_id))


def lock_ordering(db: Session, semester: str) -> None:
    """Serialise order changes within a semester until the transaction ends (there is no DB unique on module_order)."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": f"module_order:{semester}"})


def add(db: Session, module: CourseModule) -> CourseModule:
    db.add(module)
    db.flush()
    return module


def delete(db: Session, module: CourseModule) -> None:
    db.delete(module)
    db.flush()
