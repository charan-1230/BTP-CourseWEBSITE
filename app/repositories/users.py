"""User queries."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import User


def get_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_by_email_semester(db: Session, email: str, semester: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.lower(), User.semester == semester))


def get_in_semester(db: Session, user_id: int, semester: str) -> User | None:
    return db.scalar(select(User).where(User.user_id == user_id, User.semester == semester))


def list_by_semester(db: Session, semester: str) -> list[User]:
    return list(db.scalars(select(User).where(User.semester == semester).order_by(User.role, User.full_name)))


def professor_exists(db: Session, semester: str) -> bool:
    return db.scalar(select(User.user_id).where(User.role == "professor", User.semester == semester).limit(1)) is not None


def add(db: Session, user: User) -> User:
    db.add(user)
    db.flush()
    return user


def names_by_id(db: Session, user_ids: set[int]) -> dict[int, str]:
    return dict(db.execute(select(User.user_id, User.full_name).where(User.user_id.in_(user_ids))).all())
