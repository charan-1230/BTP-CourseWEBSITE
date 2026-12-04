from fastapi import APIRouter, Depends, Form, Request, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import proposals as proposals_service

router = APIRouter(tags=["proposals"])


def _list(request: Request, db: Session, user: User, template: str, q: str = "", status: str = "", mine: bool = False):
    context = {"proposals": proposals_service.list_proposals(db, user, q, status, mine), "q": q, "status": status, "mine": mine}
    return templates.TemplateResponse(request, template, context)


def _detail(request: Request, db: Session, proposal_id: int, template: str):
    return templates.TemplateResponse(request, template, {"d": proposals_service.get_proposal(db, proposal_id)})


@router.get("/proposals")
def proposals_page(request: Request, q: str = "", status: str = "", mine: bool = False,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _list(request, db, user, "proposals/index.html", q, status, mine)


@router.post("/proposals")
def create(request: Request, title: str = Form(...), description: str = Form(...), reference_links: str = Form(""),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposals_service.create_proposal(db, user, title, description, reference_links)
    return _list(request, db, user, "proposals/_table.html")


@router.get("/proposals/{proposal_id}")
def proposal_page(request: Request, proposal_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _detail(request, db, proposal_id, "proposals/detail.html")


@router.post("/proposals/{proposal_id}")
def update(request: Request, proposal_id: int, title: str = Form(...), description: str = Form(...),
           reference_links: str = Form(""), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposals_service.update_proposal(db, user, proposal_id, title, description, reference_links)
    return _detail(request, db, proposal_id, "proposals/_detail.html")


@router.delete("/proposals/{proposal_id}")
def delete(proposal_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposals_service.delete_proposal(db, user, proposal_id)
    return Response(status_code=200, headers={"HX-Redirect": "/proposals"})
