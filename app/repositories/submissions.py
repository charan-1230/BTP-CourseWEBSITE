"""Summary submission queries. A submission's semester comes through its paper (paper -> module -> creator)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CourseModule, PaperSubmission, ResearchPaper, SubmissionReview, User


def get_for_student(db: Session, paper_id: int, student_id: int, for_update: bool = False) -> PaperSubmission | None:
    stmt = select(PaperSubmission).where(PaperSubmission.paper_id == paper_id, PaperSubmission.student_user_id == student_id)
    if for_update:
        stmt = stmt.with_for_update()  # a concurrent grading write must not slip between check and edit (B13)
    return db.scalar(stmt)


def get_in_semester(db: Session, submission_id: int, semester: str) -> PaperSubmission | None:
    stmt = (
        select(PaperSubmission)
        .join(ResearchPaper, ResearchPaper.paper_id == PaperSubmission.paper_id)
        .join(CourseModule, CourseModule.module_id == ResearchPaper.module_id)
        .join(User, User.user_id == CourseModule.created_by_user_id)
        .where(PaperSubmission.submission_id == submission_id, User.semester == semester)
    )
    return db.scalar(stmt)


def list_for_paper(db: Session, paper_id: int) -> list[PaperSubmission]:
    return list(db.scalars(select(PaperSubmission).where(PaperSubmission.paper_id == paper_id).order_by(PaperSubmission.submitted_at)))


def is_graded(db: Session, submission_id: int) -> bool:
    stmt = select(SubmissionReview.review_id).where(SubmissionReview.submission_id == submission_id, SubmissionReview.grade.is_not(None))
    return db.scalar(stmt) is not None


def add(db: Session, submission: PaperSubmission) -> PaperSubmission:
    db.add(submission)
    db.flush()
    return submission
