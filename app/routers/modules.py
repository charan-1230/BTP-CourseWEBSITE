from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import modules as modules_service
from app.services import papers as papers_service

router = APIRouter(tags=["modules"])


def modules_table(request: Request, db: Session, template: str = "modules/_table.html"):
    """The modules + papers list partial; paper routes return it too."""
    context = {"modules": modules_service.list_modules(db), "papers": papers_service.list_by_module(db)}
    return templates.TemplateResponse(request, template, context)


@router.get("/modules")
def modules_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return modules_table(request, db, "modules/index.html")


@router.post("/modules")
def create(request: Request, module_name: str = Form(...), module_description: str = Form(""),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    modules_service.create_module(db, user, module_name, module_description)
    return modules_table(request, db)


@router.post("/modules/{module_id}")
def update(request: Request, module_id: int, module_name: str = Form(...), module_description: str = Form(""),
           ordering_locked: bool = Form(False), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    modules_service.update_module(db, user, module_id, module_name, module_description, ordering_locked)
    return modules_table(request, db)


@router.post("/modules/{module_id}/move")
def move(request: Request, module_id: int, direction: str = Form(...),
         db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    modules_service.move_module(db, user, module_id, direction)
    return modules_table(request, db)


@router.delete("/modules/{module_id}")
def delete(request: Request, module_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    modules_service.delete_module(db, user, module_id)
    return modules_table(request, db)
