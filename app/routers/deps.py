"""Auth dependencies used by every feature router: Depends(get_current_user) / Depends(require_role(...))."""
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import Forbidden, NotAuthenticated
from app.core.security import csrf_matches
from app.models import User
from app.services import auth as auth_service


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    try:
        request.state.user = auth_service.get_active_user(db, request.session.get("user_id"))
        return request.state.user
    except NotAuthenticated:
        request.session.clear()
        raise


def require_role(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise Forbidden()
        return user

    return checker


async def verify_csrf(request: Request) -> None:
    """Global dependency: state-changing requests must echo the session's CSRF token."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    supplied = request.headers.get("x-csrf-token")
    if supplied is None and "form" in request.headers.get("content-type", ""):
        supplied = (await request.form()).get("csrf_token")
    if not csrf_matches(request.session.get("csrf_token"), supplied):
        raise Forbidden("Invalid or missing CSRF token. Reload the page and try again.")
