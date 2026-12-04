from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import submissions as submissions_service

router = APIRouter(tags=["submissions"])


def _panel(request: Request, db: Session, user: User, paper_id: int):
    panel = submissions_service.get_panel(db, user, paper_id)
    return templates.TemplateResponse(request, "submissions/_panel.html", {"panel": panel, "paper": panel.paper})


@router.post("/papers/{paper_id}/submission")
def save(request: Request, paper_id: int, content: str = Form(...),
         db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    submissions_service.save_submission(db, user, paper_id, content)
    return _panel(request, db, user, paper_id)


@router.post("/papers/{paper_id}/submission-settings")
def settings(request: Request, paper_id: int, submission_enabled: bool = Form(False), submission_deadline: str = Form(""),
             db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    submissions_service.set_settings(db, user, paper_id, submission_enabled, submission_deadline)
    return _panel(request, db, user, paper_id)


@router.get("/papers/{paper_id}/submissions")
def submission_list(request: Request, paper_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    paper, submissions, names = submissions_service.list_for_paper(db, user, paper_id)
    return templates.TemplateResponse(request, "submissions/list.html",
                                      {"paper": paper, "submissions": submissions, "names": names})


@router.get("/submissions/{submission_id}")
def submission_page(request: Request, submission_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    submission, student = submissions_service.get_submission(db, user, submission_id)
    return templates.TemplateResponse(request, "submissions/detail.html", {"submission": submission, "student": student})
