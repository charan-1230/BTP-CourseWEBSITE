from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ValidationFailed
from app.core.templating import notify, templates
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
    module = modules_service.create_module(db, user, module_name, module_description)
    return notify(modules_table(request, db), "Module added.", focus=f"module-{module.module_id}")


@router.post("/modules/order")
def save_order(request: Request, modules: str = Form(""), papers: list[str] = Form([]),
               db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """`modules` is "3,1,2"; each `papers` entry is "<module id>:<paper ids in order>", e.g. "3:7,5"."""
    try:
        module_ids = [int(i) for i in modules.split(",") if i]
        by_module = {int(m): [int(i) for i in ids.split(",") if i] for m, ids in (entry.split(":", 1) for entry in papers)}
    except ValueError:
        raise ValidationFailed("The order could not be read. Reload the page and try again.")
    modules_service.save_order(db, user, module_ids, by_module)
    return notify(modules_table(request, db), "Order saved.")


@router.post("/modules/{module_id}")
def update(request: Request, module_id: int, module_name: str = Form(...), module_description: str = Form(""),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    modules_service.update_module(db, user, module_id, module_name, module_description)
    return notify(modules_table(request, db), "Module saved.", focus=f"module-{module_id}")


@router.delete("/modules/{module_id}")
def delete(request: Request, module_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    modules_service.delete_module(db, user, module_id)
    return notify(modules_table(request, db), "Module deleted.")
