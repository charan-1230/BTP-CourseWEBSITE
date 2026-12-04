"""Discussions and threaded comments (B11, B12, B26). Pattern for user-generated content.

Any logged-in user may read, post and reply. Only the author edits. The author may delete only while nobody
depends on the post (B12); TA/professor moderate by deleting any post. Replies are never re-parented (B11).
"""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Forbidden, NotFound, RuleViolation, ValidationFailed
from app.core.unit_of_work import transaction
from app.models import Discussion, DiscussionComment, User
from app.repositories import discussions as repo
from app.repositories import users as users_repo
from app.services import papers as papers_service
from app.services.modules import STAFF
from app.utils import limits
from app.utils.time import utcnow
from app.utils.validators import required_text


@dataclass
class Thread:
    discussion: Discussion
    children: dict[int | None, list[DiscussionComment]]  # parent_comment_id (None = top level) -> replies
    replies: dict[int, int]  # comment_id -> number of replies below it (all depths)
    people: dict[int, User]  # user_id -> author (name and role for the badges)


@dataclass
class Row:
    discussion: Discussion
    comments: int
    author: User


def _semester() -> str:
    return get_settings().current_semester


def _discussion(db: Session, discussion_id: int, for_update: bool = False) -> Discussion:
    discussion = repo.get_discussion(db, discussion_id, _semester(), for_update)
    if discussion is None:
        raise NotFound("Discussion not found.")
    return discussion


def _comment(db: Session, comment_id: int) -> tuple[DiscussionComment, Discussion]:
    comment = repo.get_comment(db, comment_id)
    if comment is None:
        raise NotFound("Comment not found.")
    return comment, _discussion(db, comment.discussion_id, for_update=True)  # also checks the semester


def _require_author(actor: User, post: Discussion | DiscussionComment) -> None:
    if post.author_user_id != actor.user_id:
        raise Forbidden("Only the author can edit this.")


def _is_staff(actor: User) -> bool:
    return actor.role in STAFF


def list_for_paper(db: Session, paper_id: int) -> list[Row]:
    papers_service.get_paper(db, paper_id)  # 404 for other semesters
    discussions = repo.list_for_paper(db, paper_id)
    counts = repo.comment_counts(db, paper_id)
    people = users_repo.users_by_id(db, {d.author_user_id for d in discussions})
    return [Row(d, counts.get(d.discussion_id, 0), people[d.author_user_id]) for d in discussions]


def get_thread(db: Session, discussion_id: int) -> Thread:
    discussion = _discussion(db, discussion_id)
    comments = repo.list_comments(db, discussion_id)
    children: dict[int | None, list[DiscussionComment]] = {}
    for comment in comments:
        children.setdefault(comment.parent_comment_id, []).append(comment)
    replies: dict[int, int] = {}

    def count(comment_id: int) -> int:
        replies[comment_id] = sum(1 + count(c.comment_id) for c in children.get(comment_id, []))
        return replies[comment_id]

    for top in children.get(None, []):
        count(top.comment_id)
    people = users_repo.users_by_id(db, {discussion.author_user_id, *(c.author_user_id for c in comments)})
    return Thread(discussion, children, replies, people)


def create_discussion(db: Session, actor: User, paper_id: int, title: str, body: str) -> Discussion:
    paper = papers_service.get_paper(db, paper_id)
    title = required_text(title, limits.DISCUSSION_TITLE, "Title")
    body = required_text(body, limits.DISCUSSION_BODY, "Body")
    with transaction(db):
        return repo.add(db, Discussion(paper_id=paper.paper_id, author_user_id=actor.user_id, title=title, body=body))


def update_discussion(db: Session, actor: User, discussion_id: int, title: str, body: str) -> Discussion:
    discussion = _discussion(db, discussion_id)
    _require_author(actor, discussion)
    title = required_text(title, limits.DISCUSSION_TITLE, "Title")
    body = required_text(body, limits.DISCUSSION_BODY, "Body")
    with transaction(db):
        discussion.title, discussion.body, discussion.updated_at = title, body, utcnow()
    return discussion


def delete_discussion(db: Session, actor: User, discussion_id: int) -> int:
    """Returns the paper id (for the redirect). B12: an author may delete only while nobody else has commented."""
    discussion = _discussion(db, discussion_id, for_update=True)
    if not _is_staff(actor):
        _require_author(actor, discussion)
        if repo.has_comments_by_others(db, discussion_id, actor.user_id):
            raise RuleViolation("Cannot delete: other people have commented on this discussion.")
    with transaction(db):
        repo.delete(db, discussion)
    return discussion.paper_id


def add_comment(db: Session, actor: User, discussion_id: int, body: str, parent_comment_id: int | None = None) -> DiscussionComment:
    _discussion(db, discussion_id, for_update=True)
    body = required_text(body, limits.COMMENT_BODY, "Comment")
    if parent_comment_id is not None:  # B11: the parent exists, in this same discussion, and is never changed later
        parent = repo.get_comment(db, parent_comment_id)
        if parent is None or parent.discussion_id != discussion_id:
            raise ValidationFailed("The comment you are replying to is not in this discussion.")
    with transaction(db):
        return repo.add(db, DiscussionComment(discussion_id=discussion_id, author_user_id=actor.user_id,
                                              parent_comment_id=parent_comment_id, body=body))


def update_comment(db: Session, actor: User, comment_id: int, body: str) -> DiscussionComment:
    comment, _ = _comment(db, comment_id)
    _require_author(actor, comment)
    body = required_text(body, limits.COMMENT_BODY, "Comment")
    with transaction(db):
        comment.body, comment.updated_at = body, utcnow()  # parent_comment_id is never touched (B11)
    return comment


def delete_comment(db: Session, actor: User, comment_id: int) -> int:
    """Returns the discussion id. B12: an author may delete only a comment without replies; staff delete any."""
    comment, _ = _comment(db, comment_id)
    if not _is_staff(actor):
        _require_author(actor, comment)
        if repo.has_replies(db, comment_id):
            raise RuleViolation("Cannot delete: this comment has replies.")
    with transaction(db):
        repo.delete(db, comment)
    return comment.discussion_id
