from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ValidationFailed
from app.core.templating import flash, notify, templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import users as users_service

router = APIRouter(tags=["users"])


def _table(request: Request, db: Session, user: User, new_password: str | None = None, new_email: str | None = None):
    ctx = {"users": users_service.list_users(db, user), "new_password": new_password, "new_email": new_email}
    return templates.TemplateResponse(request, "users/_table.html", ctx)


@router.get("/users")
def team_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return templates.TemplateResponse(request, "users/index.html", {"users": users_service.list_users(db, user)})


@router.post("/users/tas")
def add_ta(request: Request, full_name: str = Form(...), email: str = Form(...),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ta, password = users_service.add_ta(db, user, full_name, email)
    return notify(_table(request, db, user, password, ta.email), "TA added. Copy the temporary password now.")


@router.post("/users/{user_id}/active")
def set_active(request: Request, user_id: int, active: bool = Form(...),
               db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ta = users_service.set_active(db, user, user_id, active)
    return notify(_table(request, db, user), f"{ta.full_name} {'activated' if active else 'deactivated'}.")


def _profile(request: Request, error: str | None = None, password_error: str | None = None, status_code: int = 200):
    context = {"error": error, "password_error": password_error}
    return templates.TemplateResponse(request, "users/profile.html", context, status_code=status_code)


@router.get("/profile")
def profile_page(request: Request, user: User = Depends(get_current_user)):
    return _profile(request)


@router.post("/profile")
def update_profile(request: Request, github_username: str = Form(""),
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        users_service.update_github(db, user, github_username)
    except ValidationFailed as exc:
        return _profile(request, error=exc.message, status_code=422)
    flash(request, "Profile saved.")
    return _profile(request)


@router.post("/profile/password")
def change_password(request: Request, current_password: str = Form(""), new_password: str = Form(""),
                    confirm_password: str = Form(""), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        users_service.change_password(db, user, current_password, new_password, confirm_password)
    except ValidationFailed as exc:
        return _profile(request, password_error=exc.message, status_code=422)
    flash(request, "Password changed.")
    return _profile(request)
