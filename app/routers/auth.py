from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import NotAuthenticated
from app.core.security import new_csrf_token
from app.core.templating import templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import auth as auth_service

router = APIRouter(tags=["auth"])


def _ensure_csrf(request: Request) -> None:
    if "csrf_token" not in request.session:
        request.session["csrf_token"] = new_csrf_token()


@router.get("/login")
def login_page(request: Request):
    _ensure_csrf(request)
    return templates.TemplateResponse(request, "auth/login.html", {"error": None, "email": ""})


@router.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    try:
        user = auth_service.authenticate(db, email, password)
    except NotAuthenticated as exc:
        return templates.TemplateResponse(request, "auth/login.html", {"error": exc.message, "email": email}, status_code=401)
    request.session.clear()  # new session on login (fixation)
    request.session["user_id"] = user.user_id
    request.session["csrf_token"] = new_csrf_token()
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@router.get("/")
def home(request: Request, user: User = Depends(get_current_user)):
    return templates.TemplateResponse(request, "auth/home.html", {})
