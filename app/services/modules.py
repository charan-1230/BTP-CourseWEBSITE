"""Course modules (B6, B8, B26). Reference feature: copy this layout for new ones.

Order is changed only through `save_order` (the Edit/Save page). B7 (`ordering_locked`) is superseded: the column
stays in the database but is no longer read or written.
"""
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFound, RuleViolation, ValidationFailed
from app.utils.time import utcnow
from app.core.unit_of_work import transaction
from app.models import CourseModule, User
from app.repositories import modules as modules_repo
from app.repositories import papers as papers_repo
from app.services.auth import ensure_role
from app.utils import limits
from app.utils.validators import check_length

STAFF = ("professor", "TA")  # B6


def _clean(name: str, description: str | None) -> tuple[str, str | None]:
    name = check_length((name or "").strip(), limits.MODULE_NAME, "Module name")
    if not name:
        raise ValidationFailed("Module name is required.")
    description = check_length((description or "").strip(), limits.MODULE_DESCRIPTION, "Description")
    return name, description or None


def _renumber(modules: list[CourseModule]) -> None:
    for position, module in enumerate(modules, start=1):
        module.module_order = position  # B8: 1..n, no gaps


def _semester() -> str:
    return get_settings().current_semester


def get_module(db: Session, module_id: int) -> CourseModule:
    module = modules_repo.get_in_semester(db, module_id, _semester())
    if module is None:
        raise NotFound("Module not found.")
    return module


def list_modules(db: Session) -> list[CourseModule]:
    return modules_repo.list_in_semester(db, _semester())


def create_module(db: Session, actor: User, name: str, description: str | None) -> CourseModule:
    ensure_role(actor, *STAFF)
    name, description = _clean(name, description)
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        count = len(list_modules(db))
        return modules_repo.add(
            db,
            CourseModule(module_name=name, module_description=description, module_order=count + 1,
                         created_by_user_id=actor.user_id),
        )


def update_module(db: Session, actor: User, module_id: int, name: str, description: str | None) -> CourseModule:
    ensure_role(actor, *STAFF)
    module = get_module(db, module_id)
    name, description = _clean(name, description)
    with transaction(db):
        module.module_name, module.module_description = name, description
    return module


def save_order(db: Session, actor: User, module_ids: list[int], papers_by_module: dict[int, list[int]]) -> None:
    """Save the whole order at once: modules in `module_ids` order, each module's papers in its list order.
    Papers may change module. The ids must be exactly the semester's current modules and papers (B8: 1..n)."""
    ensure_role(actor, *STAFF)
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        modules = {m.module_id: m for m in list_modules(db)}
        papers = {p.paper_id: p for p in papers_repo.list_in_semester(db, _semester())}
        placed = [pid for ids in papers_by_module.values() for pid in ids]
        if (sorted(module_ids) != sorted(modules) or sorted(placed) != sorted(papers)
                or not set(papers_by_module) <= set(modules)):
            raise ValidationFailed("The list changed while you were editing. Reload the page and try again.")
        _renumber([modules[i] for i in module_ids])
        for module_id, ids in papers_by_module.items():
            for position, paper_id in enumerate(ids, start=1):
                paper = papers[paper_id]
                if (paper.module_id, paper.position) != (module_id, position):
                    paper.module_id, paper.position = module_id, position
                    paper.placed_by_user_id, paper.placed_at = actor.user_id, utcnow()


def delete_module(db: Session, actor: User, module_id: int) -> None:
    ensure_role(actor, *STAFF)
    module = get_module(db, module_id)
    papers = modules_repo.count_papers(db, module.module_id)
    if papers:
        raise RuleViolation(f"Cannot delete: {papers} paper(s) are in this module. Move or delete them first.")
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        modules_repo.delete(db, module)
        _renumber(list_modules(db))
