"""Course modules (B6, B7, B8, B26). Reference feature: copy this layout for new ones.

`ordering_locked` freezes a module: it cannot be moved (nor swapped past) or deleted, and, from Phase 4 on,
its papers cannot be added, moved, reordered or deleted.
"""
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFound, RuleViolation, ValidationFailed
from app.core.unit_of_work import transaction
from app.models import CourseModule, User
from app.repositories import modules as modules_repo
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


def _get(db: Session, module_id: int) -> CourseModule:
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


def update_module(db: Session, actor: User, module_id: int, name: str, description: str | None, locked: bool) -> CourseModule:
    ensure_role(actor, *STAFF)
    module = _get(db, module_id)
    name, description = _clean(name, description)
    with transaction(db):
        module.module_name, module.module_description, module.ordering_locked = name, description, locked
    return module


def move_module(db: Session, actor: User, module_id: int, direction: str) -> None:
    """Swap with the neighbour above ("up") or below ("down"). No-op at the ends. B7: both modules must be unlocked."""
    ensure_role(actor, *STAFF)
    if direction not in ("up", "down"):
        raise ValidationFailed("Direction must be up or down.")
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        modules = list_modules(db)
        index = next((i for i, m in enumerate(modules) if m.module_id == module_id), None)
        if index is None:
            raise NotFound("Module not found.")
        other = index - 1 if direction == "up" else index + 1
        if not 0 <= other < len(modules):
            return
        if modules[index].ordering_locked or modules[other].ordering_locked:
            raise RuleViolation("Cannot reorder: ordering is locked for this module or its neighbour. Unlock it first.")
        modules[index], modules[other] = modules[other], modules[index]
        _renumber(modules)


def delete_module(db: Session, actor: User, module_id: int) -> None:
    ensure_role(actor, *STAFF)
    module = _get(db, module_id)
    if module.ordering_locked:
        raise RuleViolation("Cannot delete: ordering is locked for this module. Unlock it first.")
    papers = modules_repo.count_papers(db, module.module_id)
    if papers:
        raise RuleViolation(f"Cannot delete: {papers} paper(s) are in this module. Move or delete them first.")
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        modules_repo.delete(db, module)
        _renumber(list_modules(db))
