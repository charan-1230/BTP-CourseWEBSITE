from datetime import datetime

from sqlalchemy import (BigInteger, CheckConstraint, ForeignKeyConstraint, Index, String, Text, UniqueConstraint,
                        text)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp, pk_column


class Discussion(Base):
    __tablename__ = "discussions"
    __table_args__ = (
        ForeignKeyConstraint(["paper_id"], ["research_papers.paper_id"], name="fk_discussions_paper", ondelete="CASCADE"),
        ForeignKeyConstraint(["author_user_id"], ["users.user_id"], name="fk_discussions_author", ondelete="RESTRICT"),
        Index("ix_discussions_paper", "paper_id"),
    )

    discussion_id: Mapped[int] = pk_column()
    paper_id: Mapped[int] = mapped_column(BigInteger)
    author_user_id: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    updated_at: Mapped[datetime | None] = mapped_column(Timestamp)


class DiscussionComment(Base):
    __tablename__ = "discussion_comments"
    __table_args__ = (
        UniqueConstraint("comment_id", "discussion_id", name="uq_discussion_comments_id_discussion"),
        ForeignKeyConstraint(["discussion_id"], ["discussions.discussion_id"], name="fk_discussion_comments_discussion", ondelete="CASCADE"),
        ForeignKeyConstraint(["author_user_id"], ["users.user_id"], name="fk_discussion_comments_author", ondelete="RESTRICT"),
        # Composite self-FK: a reply must live in the same discussion as its parent.
        ForeignKeyConstraint(
            ["parent_comment_id", "discussion_id"],
            ["discussion_comments.comment_id", "discussion_comments.discussion_id"],
            name="fk_discussion_comments_parent", ondelete="CASCADE",
        ),
        CheckConstraint("parent_comment_id IS NULL OR parent_comment_id <> comment_id",
                        name="ck_discussion_comments_not_self_parent"),
        Index("ix_discussion_comments_thread", "discussion_id", "created_at"),
        Index("ix_discussion_comments_parent", "parent_comment_id", "discussion_id"),
    )

    comment_id: Mapped[int] = pk_column()
    discussion_id: Mapped[int] = mapped_column(BigInteger)
    author_user_id: Mapped[int] = mapped_column(BigInteger)
    parent_comment_id: Mapped[int | None] = mapped_column(BigInteger)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=text("now()"))
    updated_at: Mapped[datetime | None] = mapped_column(Timestamp)
