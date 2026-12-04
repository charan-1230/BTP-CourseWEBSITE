from fastapi import APIRouter, Depends, Form, Request, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import flash, notify, templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import modules as modules_service
from app.services import papers as papers_service
from app.services import proposals as proposals_service

router = APIRouter(tags=["proposals"])


VIEWS = {"available": ("Available", "available", False), "all": ("All proposals", "", False),
         "taken": ("Taken", "taken", False), "mine": ("My proposals", "", True)}


def _list(request: Request, db: Session, user: User, template: str, q: str = "", view: str = "available"):
    view = view if view in VIEWS else "available"
    _, status, mine = VIEWS[view]
    context = {"proposals": proposals_service.list_proposals(db, user, q, status, mine), "q": q, "view": view, "views": VIEWS}
    return templates.TemplateResponse(request, template, context)


def _picker(db: Session) -> dict:
    """The papers a proposal can link to, grouped by module (for the checkbox list)."""
    return {"modules": modules_service.list_modules(db), "papers": papers_service.list_by_module(db)}


def _detail(request: Request, db: Session, proposal_id: int, template: str):
    return templates.TemplateResponse(request, template, {"d": proposals_service.get_proposal(db, proposal_id), **_picker(db)})


@router.get("/proposals")
def proposals_page(request: Request, q: str = "", view: str = "available",
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _list(request, db, user, "proposals/index.html", q, view)


@router.get("/proposals/new")  # declared before /proposals/{proposal_id}
def new_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return templates.TemplateResponse(request, "proposals/new.html", _picker(db))


@router.post("/proposals")
def create(request: Request, title: str = Form(...), description: str = Form(...), reference_links: str = Form(""),
           paper_ids: list[int] = Form([]), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposal = proposals_service.create_proposal(db, user, title, description, reference_links, paper_ids)
    flash(request, "Proposal created.")
    return Response(status_code=200, headers={"HX-Redirect": f"/proposals/{proposal.proposal_id}"})


@router.get("/proposals/{proposal_id}")
def proposal_page(request: Request, proposal_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _detail(request, db, proposal_id, "proposals/detail.html")


@router.post("/proposals/{proposal_id}")
def update(request: Request, proposal_id: int, title: str = Form(...), description: str = Form(...),
           reference_links: str = Form(""), paper_ids: list[int] = Form([]),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposals_service.update_proposal(db, user, proposal_id, title, description, reference_links, paper_ids)
    return notify(_detail(request, db, proposal_id, "proposals/_detail.html"), "Proposal saved.")


@router.delete("/proposals/{proposal_id}")
def delete(request: Request, proposal_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposals_service.delete_proposal(db, user, proposal_id)
    flash(request, "Proposal deleted.")
    return Response(status_code=200, headers={"HX-Redirect": "/proposals"})
