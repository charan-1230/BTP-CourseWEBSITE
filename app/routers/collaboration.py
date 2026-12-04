from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import notify, templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import collaboration as collaboration_service

router = APIRouter(tags=["collaboration"])


def panel_response(request: Request, db: Session, user: User, term_paper_id: int):
    panel = collaboration_service.get_panel(db, user, term_paper_id)
    return templates.TemplateResponse(request, "collaboration/_panel.html", {"panel": panel})


@router.post("/term-papers/{term_paper_id}/requests")
def request_to_join(request: Request, term_paper_id: int, message: str = Form(""),
                    db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    collaboration_service.request_collaboration(db, user, term_paper_id, message)
    return notify(panel_response(request, db, user, term_paper_id), "Request sent.")


@router.post("/collaboration-requests/{request_id}")
def resolve(request: Request, request_id: int, decision: str = Form(...),
            db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    resolved = collaboration_service.resolve_request(db, user, request_id, decision)
    done = "accepted" if resolved.request_status == "accepted" else "rejected"
    return notify(panel_response(request, db, user, resolved.term_paper_id), f"Request {done}.")


@router.delete("/collaboration-requests/{request_id}")
def cancel(request: Request, request_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    term_paper_id = collaboration_service.cancel_request(db, user, request_id)
    return notify(panel_response(request, db, user, term_paper_id), "Request cancelled.")


@router.delete("/term-papers/{term_paper_id}/collaborators/{user_id}")
def remove(request: Request, term_paper_id: int, user_id: int,
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    collaboration_service.remove_collaborator(db, user, term_paper_id, user_id)
    message = "You left this term paper." if user_id == user.user_id else "Collaborator removed."
    return notify(panel_response(request, db, user, term_paper_id), message)
