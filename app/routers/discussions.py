from fastapi import APIRouter, Depends, Form, Request, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import flash, notify, templates
from app.models import User
from app.routers.deps import get_current_user
from app.services import discussions as discussions_service
from app.services import modules as modules_service
from app.services import papers as papers_service

router = APIRouter(tags=["discussions"])


def _thread(request: Request, db: Session, discussion_id: int, template: str = "discussions/_thread.html"):
    return templates.TemplateResponse(request, template, {"thread": discussions_service.get_thread(db, discussion_id)})


@router.post("/papers/{paper_id}/discussions")
def create(request: Request, paper_id: int, title: str = Form(...), body: str = Form(...),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    discussions_service.create_discussion(db, user, paper_id, title, body)
    context = {"paper": papers_service.get_paper(db, paper_id), "discussions": discussions_service.list_for_paper(db, paper_id)}
    return notify(templates.TemplateResponse(request, "discussions/_list.html", context), "Discussion posted.")


@router.get("/discussions/{discussion_id}")
def thread_page(request: Request, discussion_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    thread = discussions_service.get_thread(db, discussion_id)
    paper = papers_service.get_paper(db, thread.discussion.paper_id)  # breadcrumb: module and paper
    context = {"thread": thread, "paper": paper, "module": modules_service.get_module(db, paper.module_id)}
    return templates.TemplateResponse(request, "discussions/detail.html", context)


@router.post("/discussions/{discussion_id}")
def update(request: Request, discussion_id: int, title: str = Form(...), body: str = Form(...),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    discussions_service.update_discussion(db, user, discussion_id, title, body)
    return notify(_thread(request, db, discussion_id), "Discussion saved.")


@router.delete("/discussions/{discussion_id}")
def delete(request: Request, discussion_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    paper_id = discussions_service.delete_discussion(db, user, discussion_id)
    flash(request, "Discussion deleted.")
    return Response(status_code=200, headers={"HX-Redirect": f"/papers/{paper_id}"})


@router.post("/discussions/{discussion_id}/comments")
def comment(request: Request, discussion_id: int, body: str = Form(...), parent_comment_id: int | None = Form(None),
            db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    discussions_service.add_comment(db, user, discussion_id, body, parent_comment_id)
    return notify(_thread(request, db, discussion_id), "Comment posted.")


@router.post("/comments/{comment_id}")
def update_comment(request: Request, comment_id: int, body: str = Form(...),
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    comment = discussions_service.update_comment(db, user, comment_id, body)
    return notify(_thread(request, db, comment.discussion_id), "Comment saved.")


@router.delete("/comments/{comment_id}")
def delete_comment(request: Request, comment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    discussion_id = discussions_service.delete_comment(db, user, comment_id)
    return notify(_thread(request, db, discussion_id), "Comment deleted.")
