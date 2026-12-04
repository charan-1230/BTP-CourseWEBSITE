"""User and role management (B1, B4, B5; B2 by never changing a role). Audit is deferred (B25)."""
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Conflict, NotFound, RuleViolation, ValidationFailed
from app.core.security import generate_password, hash_password, verify_password
from app.core.unit_of_work import transaction
from app.models import User
from app.repositories import users as users_repo
from app.services.auth import ensure_role
from app.utils.validators import check_length, normalize_email, validate_github_username

MIN_PASSWORD_LENGTH = 8
NAME_LIMIT = 150


def create_user(db: Session, full_name: str, email: str, role: str, password: str) -> User:
    """Create an account in the current semester. Used by add_ta and the scripts."""
    full_name = check_length((full_name or "").strip(), NAME_LIMIT, "Name")
    if not full_name:
        raise ValidationFailed("Name is required.")
    email = normalize_email(email)
    semester = get_settings().current_semester
    if users_repo.get_by_email_semester(db, email, semester):
        raise Conflict(f"An account for {email} already exists this semester.")
    with transaction(db):
        return users_repo.add(
            db, User(full_name=full_name, email=email, role=role, semester=semester, password_hash=hash_password(password))
        )


def bootstrap_professor(db: Session, full_name: str, email: str, password: str) -> User:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationFailed(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if users_repo.professor_exists(db, get_settings().current_semester):
        raise RuleViolation("A professor already exists for this semester.")
    return create_user(db, full_name, email, "professor", password)


def add_ta(db: Session, actor: User, full_name: str, email: str) -> tuple[User, str]:
    """B1. Returns the new TA and a temporary password to show once."""
    ensure_role(actor, "professor")
    password = generate_password()
    return create_user(db, full_name, email, "TA", password), password


def list_users(db: Session, actor: User) -> list[User]:
    """The team: the professor and the TAs."""
    ensure_role(actor, "professor")
    return users_repo.list_staff(db, get_settings().current_semester)


def set_active(db: Session, actor: User, user_id: int, active: bool) -> User:
    """B1/B4: removing a TA = deactivate. History stays; nothing is deleted. Only TAs can be switched here."""
    ensure_role(actor, "professor")
    user = users_repo.get_in_semester(db, user_id, get_settings().current_semester)
    if user is None or user.role != "TA":
        raise NotFound("TA not found.")
    with transaction(db):
        user.is_active = active
    return user


def change_password(db: Session, actor: User, current: str, new: str, confirm: str) -> None:
    if not verify_password(current or "", actor.password_hash):
        raise ValidationFailed("Your current password is not correct.")
    if len(new or "") < MIN_PASSWORD_LENGTH:
        raise ValidationFailed(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if new != confirm:
        raise ValidationFailed("The new passwords do not match.")
    if new == current:
        raise ValidationFailed("Choose a password different from the current one.")
    with transaction(db):
        actor.password_hash = hash_password(new)


def update_github(db: Session, actor: User, github_username: str | None) -> User:
    username = validate_github_username(github_username)
    with transaction(db):
        actor.github_username = username
    return actor
