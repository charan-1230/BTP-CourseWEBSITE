"""Login and current-user rules (B4, B5). The only place that knows about passwords:
replacing this login with IIIT CAS later must not change how other modules get the user."""
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Forbidden, NotAuthenticated
from app.core.security import hash_password, verify_password
from app.models import User
from app.repositories import users as users_repo
from app.utils.validators import normalize_email

_BAD_LOGIN = "Invalid email or password."
_DUMMY_HASH = hash_password("not-a-real-password")  # keeps timing similar for unknown emails


def authenticate(db: Session, email: str, password: str) -> User:
    try:
        email = normalize_email(email)
    except Exception:
        raise NotAuthenticated(_BAD_LOGIN)
    user = users_repo.get_by_email_semester(db, email, get_settings().current_semester)  # B5
    if user is None:
        verify_password(password, _DUMMY_HASH)
        raise NotAuthenticated(_BAD_LOGIN)
    if not verify_password(password, user.password_hash):
        raise NotAuthenticated(_BAD_LOGIN)
    if not user.is_active:  # B4 (said only after the password is right)
        raise NotAuthenticated("This account is deactivated.")
    return user


def get_active_user(db: Session, user_id: int | None) -> User:
    """Used on every request: deactivation (B4) or a semester change ends existing sessions."""
    user = users_repo.get_by_id(db, user_id) if user_id else None
    if user is None or not user.is_active or user.semester != get_settings().current_semester:
        raise NotAuthenticated()
    return user


def ensure_role(user: User, *roles: str) -> None:
    """Authorization check used by services (B1, B2, B3, B6...). Call it first, before any other check."""
    if user.role not in roles:
        raise Forbidden()
