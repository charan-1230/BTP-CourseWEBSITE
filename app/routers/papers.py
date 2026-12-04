from fastapi import APIRouter, Depends, Form, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import flash, notify, templates
from app.models import User
from app.routers.deps import get_current_user
from app.routers.modules import modules_table
from app.services import discussions as discussions_service
from app.services import modules as modules_service
from app.services import papers as papers_service
from app.services import submissions as submissions_service

router = APIRouter(tags=["papers"])


def _detail(request: Request, db: Session, user: User, paper_id: int, template: str):
    paper = papers_service.get_paper(db, paper_id)
    context = {"paper": paper, "module": modules_service.get_module(db, paper.module_id), "impact": papers_service.delete_impact(db, paper_id),
               "discussions": discussions_service.list_for_paper(db, paper_id),
               "panel": submissions_service.get_panel(db, user, paper_id)}
    return templates.TemplateResponse(request, template, context)


@router.get("/papers/{paper_id}")
def paper_page(request: Request, paper_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _detail(request, db, user, paper_id, "papers/detail.html")


@router.post("/modules/{module_id}/papers")
def add(request: Request, module_id: int, title: str = Form(...), paper_url: str = Form(...),
        db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    paper = papers_service.add_paper(db, user, module_id, title, paper_url)
    return notify(modules_table(request, db), "Paper added.", focus=f"paper-{paper.paper_id}")


@router.post("/papers/{paper_id}")
def update(request: Request, paper_id: int, title: str = Form(...), paper_url: str = Form(...), abstract: str = Form(""),
           publication_year: str = Form(""), pdf_url: str = Form(""),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    papers_service.update_paper(db, user, paper_id, title, paper_url, abstract, publication_year, None, pdf_url)
    return notify(_detail(request, db, user, paper_id, "papers/_detail.html"), "Paper saved.")


@router.delete("/papers/{paper_id}")
def delete(request: Request, paper_id: int, from_page: str = Query("", alias="from"),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """From the modules page (`?from=modules`) answer with the refreshed list; from a paper page, go to the modules."""
    papers_service.delete_paper(db, user, paper_id)
    if from_page == "modules":
        return notify(modules_table(request, db), "Paper deleted.")
    flash(request, "Paper deleted.")
    return Response(status_code=200, headers={"HX-Redirect": "/modules"})
