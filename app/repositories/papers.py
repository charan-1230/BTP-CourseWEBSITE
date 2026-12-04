"""Research paper queries. A paper belongs to a semester through its module (module -> creator -> semester)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (CourseModule, Discussion, DiscussionComment, PaperSubmission, ResearchPaper,
                        SubmissionReview, User)


def list_in_semester(db: Session, semester: str) -> list[ResearchPaper]:
    stmt = (
        select(ResearchPaper)
        .join(CourseModule, CourseModule.module_id == ResearchPaper.module_id)
        .join(User, User.user_id == CourseModule.created_by_user_id)
        .where(User.semester == semester)
        .order_by(CourseModule.module_order, ResearchPaper.position)
    )
    return list(db.scalars(stmt))


def get_in_semester(db: Session, paper_id: int, semester: str) -> ResearchPaper | None:
    return next((p for p in list_in_semester(db, semester) if p.paper_id == paper_id), None)


def doi_exists(db: Session, semester: str, doi: str, exclude_id: int | None = None) -> bool:
    return any(p.doi == doi and p.paper_id != exclude_id for p in list_in_semester(db, semester))


def has_graded_submission(db: Session, paper_id: int) -> bool:
    stmt = (
        select(func.count())
        .select_from(SubmissionReview)
        .join(PaperSubmission, PaperSubmission.submission_id == SubmissionReview.submission_id)
        .where(PaperSubmission.paper_id == paper_id, SubmissionReview.grade.is_not(None))
    )
    return db.scalar(stmt) > 0


def delete_impact(db: Session, paper_id: int) -> dict[str, int]:
    """What a delete would also remove (the DB cascades these)."""
    discussions = select(Discussion.discussion_id).where(Discussion.paper_id == paper_id)
    comments = select(func.count()).select_from(DiscussionComment).where(DiscussionComment.discussion_id.in_(discussions))
    submissions = select(func.count()).select_from(PaperSubmission).where(PaperSubmission.paper_id == paper_id)
    return {
        "discussions": db.scalar(select(func.count()).select_from(Discussion).where(Discussion.paper_id == paper_id)),
        "comments": db.scalar(comments),
        "submissions": db.scalar(submissions),  # all ungraded, otherwise the delete is refused
    }


def add(db: Session, paper: ResearchPaper) -> ResearchPaper:
    db.add(paper)
    db.flush()
    return paper


def delete(db: Session, paper: ResearchPaper) -> None:
    db.delete(paper)
    db.flush()


def lock(db: Session, paper_id: int) -> ResearchPaper:
    """Lock the paper row and re-read it, so work that hangs off the paper (a first summary) runs one at a time."""
    stmt = select(ResearchPaper).where(ResearchPaper.paper_id == paper_id).with_for_update().execution_options(populate_existing=True)
    return db.scalar(stmt)
