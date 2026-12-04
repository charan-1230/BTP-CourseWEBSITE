"""Research papers (B6-B10, B26). Same layout as services/modules.py.

Papers are ordered per module (position 1..n, no gaps). `ordering_locked` on a module freezes its papers: nothing
can be added, reordered, moved in/out or deleted while it is locked (B7). Metadata edits are still allowed.
"""
from collections import defaultdict

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Conflict, NotFound, RuleViolation, ValidationFailed
from app.core.unit_of_work import transaction
from app.models import CourseModule, ResearchPaper, User
from app.repositories import modules as modules_repo
from app.repositories import papers as papers_repo
from app.services.auth import ensure_role
from app.services.modules import STAFF
from app.utils import limits
from app.utils.time import utcnow
from app.utils.validators import check_length, normalize_doi, validate_url


def _semester() -> str:
    return get_settings().current_semester


def _clean(title, paper_url, abstract, publication_year, doi, pdf_url) -> dict:
    title = check_length((title or "").strip(), limits.PAPER_TITLE, "Title")
    if not title:
        raise ValidationFailed("Title is required.")
    year = str(publication_year or "").strip()
    if year and not (year.isdigit() and 1900 <= int(year) <= 2100):
        raise ValidationFailed("Publication year must be between 1900 and 2100.")
    abstract = check_length((abstract or "").strip(), limits.PAPER_ABSTRACT, "Abstract")
    pdf_url = (pdf_url or "").strip()
    return {
        "title": title,
        "paper_url": validate_url(paper_url, "Paper URL"),
        "abstract": abstract or None,
        "publication_year": int(year) if year else None,
        "doi": normalize_doi(doi),  # B9: bare, lowercase
        "pdf_url": validate_url(pdf_url, "PDF URL") if pdf_url else None,
    }


def _renumber(papers: list[ResearchPaper]) -> None:
    for position, paper in enumerate(papers, start=1):
        paper.position = position  # B8: 1..n, no gaps


def _in_module(db: Session, module_id: int) -> list[ResearchPaper]:
    return [p for p in papers_repo.list_in_semester(db, _semester()) if p.module_id == module_id]


def _module(db: Session, module_id: int) -> CourseModule:
    module = modules_repo.get_in_semester(db, module_id, _semester())
    if module is None:
        raise NotFound("Module not found.")
    return module


def _require_unlocked(module: CourseModule) -> None:  # B7
    if module.ordering_locked:
        raise RuleViolation(f"Cannot change papers: ordering is locked for module '{module.module_name}'. Unlock it first.")


def _check_doi_free(db: Session, doi: str | None, exclude_id: int | None = None) -> None:  # B9
    if doi and papers_repo.doi_exists(db, _semester(), doi, exclude_id):
        raise Conflict("A paper with this DOI already exists.")


def list_by_module(db: Session) -> dict[int, list[ResearchPaper]]:
    grouped = defaultdict(list)
    for paper in papers_repo.list_in_semester(db, _semester()):
        grouped[paper.module_id].append(paper)
    return grouped


def get_paper(db: Session, paper_id: int) -> ResearchPaper:
    paper = papers_repo.get_in_semester(db, paper_id, _semester())
    if paper is None:
        raise NotFound("Paper not found.")
    return paper


def delete_impact(db: Session, paper_id: int) -> dict[str, int]:
    return papers_repo.delete_impact(db, get_paper(db, paper_id).paper_id)


def add_paper(db: Session, actor: User, module_id: int, title: str, paper_url: str, abstract: str | None = None,
              publication_year: str | None = None, doi: str | None = None, pdf_url: str | None = None) -> ResearchPaper:
    ensure_role(actor, *STAFF)
    module = _module(db, module_id)
    _require_unlocked(module)
    fields = _clean(title, paper_url, abstract, publication_year, doi, pdf_url)
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        _check_doi_free(db, fields["doi"])
        count = len(_in_module(db, module_id))
        return papers_repo.add(
            db,
            ResearchPaper(**fields, module_id=module_id, position=count + 1,
                          added_by_user_id=actor.user_id, placed_by_user_id=actor.user_id),
        )


def update_paper(db: Session, actor: User, paper_id: int, title: str, paper_url: str, abstract: str | None = None,
                 publication_year: str | None = None, doi: str | None = None, pdf_url: str | None = None) -> ResearchPaper:
    ensure_role(actor, *STAFF)
    paper = get_paper(db, paper_id)
    fields = _clean(title, paper_url, abstract, publication_year, doi, pdf_url)
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        _check_doi_free(db, fields["doi"], exclude_id=paper.paper_id)
        for name, value in fields.items():
            setattr(paper, name, value)
    return paper


def reorder_paper(db: Session, actor: User, paper_id: int, direction: str) -> None:
    """Swap with the neighbour above ("up") or below ("down") inside the module. No-op at the ends."""
    ensure_role(actor, *STAFF)
    if direction not in ("up", "down"):
        raise ValidationFailed("Direction must be up or down.")
    paper = get_paper(db, paper_id)
    _require_unlocked(_module(db, paper.module_id))
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        papers = _in_module(db, paper.module_id)
        index = papers.index(paper)
        other = index - 1 if direction == "up" else index + 1
        if not 0 <= other < len(papers):
            return
        papers[index], papers[other] = papers[other], papers[index]
        _renumber(papers)
        for swapped in (papers[index], papers[other]):  # both changed position: record who and when
            swapped.placed_by_user_id, swapped.placed_at = actor.user_id, utcnow()


def move_paper(db: Session, actor: User, paper_id: int, target_module_id: int) -> None:
    """Move to the end of another module. B7: both the source and the destination module must be unlocked."""
    ensure_role(actor, *STAFF)
    paper = get_paper(db, paper_id)
    source = _module(db, paper.module_id)
    target = _module(db, target_module_id)
    if source.module_id == target.module_id:
        raise ValidationFailed("The paper is already in this module.")
    _require_unlocked(source)
    _require_unlocked(target)
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        remaining = [p for p in _in_module(db, source.module_id) if p.paper_id != paper.paper_id]
        paper.position = len(_in_module(db, target.module_id)) + 1  # deferred unique allows the transient state
        paper.module_id = target.module_id
        paper.placed_by_user_id, paper.placed_at = actor.user_id, utcnow()
        _renumber(remaining)


def delete_paper(db: Session, actor: User, paper_id: int) -> None:
    ensure_role(actor, *STAFF)
    paper = get_paper(db, paper_id)
    _require_unlocked(_module(db, paper.module_id))
    if papers_repo.has_graded_submission(db, paper.paper_id):  # B10
        raise RuleViolation("Cannot delete: a submission for this paper has already been graded.")
    with transaction(db):
        modules_repo.lock_ordering(db, _semester())
        module_id = paper.module_id
        papers_repo.delete(db, paper)
        _renumber(_in_module(db, module_id))
