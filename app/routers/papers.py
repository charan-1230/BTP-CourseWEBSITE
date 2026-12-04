from fastapi import APIRouter, Depends, Form, Request, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ValidationFailed
from app.core.templating import templates
from app.models import User
from app.routers.deps import get_current_user
from app.routers.modules import modules_table
from app.services import discussions as discussions_service
from app.services import papers as papers_service
from app.services import submissions as submissions_service

router = APIRouter(tags=["papers"])


def _detail(request: Request, db: Session, user: User, paper_id: int, template: str):
    paper = papers_service.get_paper(db, paper_id)
    context = {"paper": paper, "impact": papers_service.delete_impact(db, paper_id),
               "discussions": discussions_service.list_for_paper(db, paper_id),
               "panel": submissions_service.get_panel(db, user, paper_id)}
    return templates.TemplateResponse(request, template, context)


@router.get("/papers/{paper_id}")
def paper_page(request: Request, paper_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _detail(request, db, user, paper_id, "papers/detail.html")


@router.post("/modules/{module_id}/papers")
def add(request: Request, module_id: int, title: str = Form(...), paper_url: str = Form(...), doi: str = Form(""),
        db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    papers_service.add_paper(db, user, module_id, title, paper_url, doi=doi)
    return modules_table(request, db)


@router.post("/papers/{paper_id}")
def update(request: Request, paper_id: int, title: str = Form(...), paper_url: str = Form(...), abstract: str = Form(""),
           publication_year: str = Form(""), doi: str = Form(""), pdf_url: str = Form(""),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    papers_service.update_paper(db, user, paper_id, title, paper_url, abstract, publication_year, doi, pdf_url)
    return _detail(request, db, user, paper_id, "papers/_detail.html")


@router.post("/papers/{paper_id}/move")
def move(request: Request, paper_id: int, direction: str | None = Form(None), module_id: int | None = Form(None),
         db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """`direction` reorders inside the module; `module_id` moves the paper to another module."""
    if direction:
        papers_service.reorder_paper(db, user, paper_id, direction)
    elif module_id:
        papers_service.move_paper(db, user, paper_id, module_id)
    else:
        raise ValidationFailed("Choose a direction or a module.")
    return modules_table(request, db)


@router.delete("/papers/{paper_id}")
def delete(paper_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    papers_service.delete_paper(db, user, paper_id)
    return Response(status_code=200, headers={"HX-Redirect": "/modules"})
