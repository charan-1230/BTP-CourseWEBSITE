"""Summary/opinion submissions (B2, B13, B20, B26).

One summary per student per paper, created and edited through `save_submission`. It is open only while the paper
accepts submissions, before its deadline, and until it is graded. There is deliberately no delete (design 17.4.5).
"""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Forbidden, NotFound, RuleViolation
from app.core.unit_of_work import transaction
from app.models import PaperSubmission, ResearchPaper, User
from app.repositories import papers as papers_repo
from app.repositories import submissions as repo
from app.repositories import users as users_repo
from app.services import papers as papers_service
from app.services.auth import ensure_role
from app.services.modules import STAFF
from app.utils import limits
from app.utils.time import parse_local_datetime, utcnow
from app.utils.validators import required_text


@dataclass
class Panel:
    paper: ResearchPaper
    submission: PaperSubmission | None
    closed_reason: str | None  # None = the student can submit/edit now


def _closed_reason(db: Session, paper: ResearchPaper, submission: PaperSubmission | None) -> str | None:
    """B13/B20: why a summary cannot be created or edited right now (also shown in the UI)."""
    if not paper.submission_enabled:
        return "Submissions are disabled for this paper."
    if paper.submission_deadline is not None and utcnow() >= paper.submission_deadline:
        return "The submission deadline has passed."
    if submission is not None and repo.is_graded(db, submission.submission_id):
        return "This summary has been graded and can no longer be edited."
    return None


def get_panel(db: Session, actor: User, paper_id: int) -> Panel:
    paper = papers_service.get_paper(db, paper_id)
    submission = repo.get_for_student(db, paper_id, actor.user_id) if actor.role == "student" else None
    return Panel(paper, submission, _closed_reason(db, paper, submission))


def get_submit_page(db: Session, actor: User, paper_id: int) -> Panel:
    """What the student's submit/edit page shows (B2): the paper, their summary and why it is closed, if it is."""
    ensure_role(actor, "student")
    return get_panel(db, actor, paper_id)


def save_submission(db: Session, actor: User, paper_id: int, content: str) -> PaperSubmission:
    ensure_role(actor, "student")  # B2
    papers_service.get_paper(db, paper_id)  # 404 for other semesters
    content = required_text(content, limits.SUBMISSION_CONTENT, "Summary")
    with transaction(db):
        paper = papers_repo.lock(db, paper_id)  # a first summary has no row to lock, so lock the paper (B13 + unique)
        submission = repo.get_for_student(db, paper_id, actor.user_id, for_update=True)
        reason = _closed_reason(db, paper, submission)
        if reason:
            raise RuleViolation(reason)
        if submission is None:
            return repo.add(db, PaperSubmission(paper_id=paper_id, student_user_id=actor.user_id, content=content))
        submission.content, submission.updated_at = content, utcnow()
        return submission


def set_settings(db: Session, actor: User, paper_id: int, enabled: bool, deadline: str | None) -> ResearchPaper:
    ensure_role(actor, *STAFF)
    paper = papers_service.get_paper(db, paper_id)
    new_deadline = parse_local_datetime(deadline)
    with transaction(db):
        paper.submission_enabled, paper.submission_deadline = enabled, new_deadline
    return paper


def list_for_paper(db: Session, actor: User, paper_id: int) -> tuple[ResearchPaper, list[PaperSubmission], dict[int, str]]:
    ensure_role(actor, *STAFF)
    paper = papers_service.get_paper(db, paper_id)
    submissions = repo.list_for_paper(db, paper_id)
    return paper, submissions, users_repo.names_by_id(db, {s.student_user_id for s in submissions})


def get_submission(db: Session, actor: User, submission_id: int) -> tuple[PaperSubmission, str]:
    """Only the author and TA/professor may read a summary. Returns the submission and the student's name."""
    submission = repo.get_in_semester(db, submission_id, get_settings().current_semester)
    if submission is None:
        raise NotFound("Submission not found.")
    if actor.role not in STAFF and submission.student_user_id != actor.user_id:
        raise Forbidden("You can only view your own summary.")
    return submission, users_repo.names_by_id(db, {submission.student_user_id})[submission.student_user_id]
