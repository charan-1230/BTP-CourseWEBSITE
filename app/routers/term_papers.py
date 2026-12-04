from fastapi import APIRouter, Depends, Form, Request, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import flash, notify, templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import collaboration as collaboration_service
from app.services import term_papers as term_papers_service

router = APIRouter(tags=["term-papers"])


def _detail(request: Request, db: Session, user: User, term_paper_id: int, template: str):
    context = {"d": term_papers_service.get_term_paper(db, term_paper_id),
               "panel": collaboration_service.get_panel(db, user, term_paper_id)}
    return templates.TemplateResponse(request, template, context)


@router.post("/proposals/{proposal_id}/term-paper")
def create(request: Request, proposal_id: int, title: str = Form(...), description: str = Form(""), github_repo_url: str = Form(...),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    term_paper = term_papers_service.create_term_paper(db, user, proposal_id, title, description, github_repo_url)
    flash(request, "Term paper started.")
    return Response(status_code=200, headers={"HX-Redirect": f"/term-papers/{term_paper.term_paper_id}"})


@router.get("/term-papers")
def term_papers_page(request: Request, q: str = "", db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    context = {"rows": term_papers_service.list_term_papers(db, q), "q": q}
    return templates.TemplateResponse(request, "term_papers/index.html", context)


@router.get("/term-papers/{term_paper_id}")
def term_paper_page(request: Request, term_paper_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _detail(request, db, user, term_paper_id, "term_papers/detail.html")


@router.post("/term-papers/{term_paper_id}")
def update(request: Request, term_paper_id: int, title: str = Form(...), description: str = Form(""),
           github_repo_url: str = Form(...), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    term_papers_service.update_term_paper(db, user, term_paper_id, title, description, github_repo_url)
    return notify(_detail(request, db, user, term_paper_id, "term_papers/_detail.html"), "Term paper saved.")


@router.delete("/term-papers/{term_paper_id}")
def delete(request: Request, term_paper_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    term_papers_service.delete_term_paper(db, user, term_paper_id)
    flash(request, "Term paper deleted.")
    return Response(status_code=200, headers={"HX-Redirect": "/term-papers"})
