"""Discussion and comment queries. A discussion's semester comes through its paper (paper -> module -> creator)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CourseModule, Discussion, DiscussionComment, ResearchPaper, User


def get_discussion(db: Session, discussion_id: int, semester: str, for_update: bool = False) -> Discussion | None:
    stmt = (
        select(Discussion)
        .join(ResearchPaper, ResearchPaper.paper_id == Discussion.paper_id)
        .join(CourseModule, CourseModule.module_id == ResearchPaper.module_id)
        .join(User, User.user_id == CourseModule.created_by_user_id)
        .where(Discussion.discussion_id == discussion_id, User.semester == semester)
    )
    if for_update:
        stmt = stmt.with_for_update(of=Discussion)  # serialises count-then-delete rules (B12)
    return db.scalar(stmt)


def list_for_paper(db: Session, paper_id: int) -> list[Discussion]:
    return list(db.scalars(select(Discussion).where(Discussion.paper_id == paper_id).order_by(Discussion.created_at)))


def comment_counts(db: Session, paper_id: int) -> dict[int, int]:
    stmt = (
        select(DiscussionComment.discussion_id, func.count())
        .join(Discussion, Discussion.discussion_id == DiscussionComment.discussion_id)
        .where(Discussion.paper_id == paper_id)
        .group_by(DiscussionComment.discussion_id)
    )
    return dict(db.execute(stmt).all())


def list_comments(db: Session, discussion_id: int) -> list[DiscussionComment]:
    stmt = select(DiscussionComment).where(DiscussionComment.discussion_id == discussion_id).order_by(DiscussionComment.created_at, DiscussionComment.comment_id)
    return list(db.scalars(stmt))


def get_comment(db: Session, comment_id: int) -> DiscussionComment | None:
    return db.get(DiscussionComment, comment_id)


def has_comments_by_others(db: Session, discussion_id: int, author_id: int) -> bool:
    stmt = select(DiscussionComment.comment_id).where(
        DiscussionComment.discussion_id == discussion_id, DiscussionComment.author_user_id != author_id).limit(1)
    return db.scalar(stmt) is not None


def has_replies(db: Session, comment_id: int) -> bool:
    return db.scalar(select(DiscussionComment.comment_id).where(DiscussionComment.parent_comment_id == comment_id).limit(1)) is not None


def add(db: Session, row: Discussion | DiscussionComment) -> Discussion | DiscussionComment:
    db.add(row)
    db.flush()
    return row


def delete(db: Session, row: Discussion | DiscussionComment) -> None:
    db.delete(row)
    db.flush()
