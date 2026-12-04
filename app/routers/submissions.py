from fastapi import APIRouter, Depends, Form, Request, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import flash, notify, templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import modules as modules_service
from app.services import papers as papers_service
from app.services import submissions as submissions_service

router = APIRouter(tags=["submissions"])


def _panel(request: Request, db: Session, user: User, paper_id: int):
    panel = submissions_service.get_panel(db, user, paper_id)
    return templates.TemplateResponse(request, "submissions/_panel.html", {"panel": panel, "paper": panel.paper})


def _page(request: Request, db: Session, template: str, paper, **context):
    """A full page under a paper: add the module for the breadcrumb."""
    context.update(paper=paper, module=modules_service.get_module(db, paper.module_id))
    return templates.TemplateResponse(request, template, context)


@router.get("/papers/{paper_id}/submission")
def submit_page(request: Request, paper_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    panel = submissions_service.get_submit_page(db, user, paper_id)
    return _page(request, db, "submissions/submit.html", panel.paper, panel=panel)


@router.post("/papers/{paper_id}/submission")
def save(request: Request, paper_id: int, content: str = Form(...), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    submissions_service.save_submission(db, user, paper_id, content)
    flash(request, "Summary saved.")
    return Response(status_code=200, headers={"HX-Redirect": f"/papers/{paper_id}"})


@router.post("/papers/{paper_id}/submission-settings")
def settings(request: Request, paper_id: int, submission_enabled: bool = Form(False), submission_deadline: str = Form(""),
             db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    submissions_service.set_settings(db, user, paper_id, submission_enabled, submission_deadline)
    return notify(_panel(request, db, user, paper_id), "Summary settings saved.")


@router.get("/papers/{paper_id}/submissions")
def submission_list(request: Request, paper_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    paper, submissions, names = submissions_service.list_for_paper(db, user, paper_id)
    return _page(request, db, "submissions/list.html", paper, submissions=submissions, names=names)


@router.get("/submissions/{submission_id}")
def submission_page(request: Request, submission_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    submission, student = submissions_service.get_submission(db, user, submission_id)
    paper = papers_service.get_paper(db, submission.paper_id)
    return _page(request, db, "submissions/detail.html", paper, submission=submission, student=student)
