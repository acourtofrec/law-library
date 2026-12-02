"""Community board (launched with the site, 2026-11-28).

- Open to every account; usernames only.
- Bot moderation under a written rule list; GRAM is the moderator.
- A thread is kept until it has had one year of inactivity; each new post
  resets the year (2026-11-29). `purge_after` is moved forward on every post.
- Separate checkbox for the board rules (agreement code BRD).
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ts_now, uuid_pk


class BoardCategory(Base):
    __tablename__ = "board_categories"

    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # subject, court, state
    code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    name_key: Mapped[str] = mapped_column(String(120), nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class BoardThread(Base):
    __tablename__ = "board_threads"

    id: Mapped[uuid.UUID] = uuid_pk()
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("board_categories.id"), index=True)
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = ts_now()
    last_post_at: Mapped[datetime] = ts_now()
    purge_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_reason: Mapped[str | None] = mapped_column(String(300))


class BoardPost(Base):
    __tablename__ = "board_posts"

    id: Mapped[uuid.UUID] = uuid_pk()
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("board_threads.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    is_bot: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # bot says it is an AI
    bot_cited_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("library_documents.id"))
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = ts_now()
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_reason: Mapped[str | None] = mapped_column(String(300))


class BoardLike(Base):
    __tablename__ = "board_likes"
    __table_args__ = (UniqueConstraint("post_id", "user_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("board_posts.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = ts_now()


class BoardMention(Base):
    __tablename__ = "board_mentions"

    id: Mapped[uuid.UUID] = uuid_pk()
    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("board_posts.id", ondelete="CASCADE"), index=True)
    mentioned_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)


class BoardReport(Base):
    __tablename__ = "board_reports"

    id: Mapped[uuid.UUID] = uuid_pk()
    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("board_posts.id", ondelete="CASCADE"), index=True)
    reporter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)  # open, upheld, dismissed
    reviewed_by: Mapped[str | None] = mapped_column(String(40))  # bot or moderator
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()


class ModerationAction(Base):
    __tablename__ = "moderation_actions"

    id: Mapped[uuid.UUID] = uuid_pk()
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)  # post, thread, user
    target_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(30), nullable=False)  # remove, restore, lock, warn, suspend
    rule_number: Mapped[int | None] = mapped_column(Integer)
    actor: Mapped[str] = mapped_column(String(40), nullable=False)  # bot or moderator username
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = ts_now()


class BoardRule(Base):
    __tablename__ = "board_rules"
    __table_args__ = (UniqueConstraint("version", "number", "language"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    language: Mapped[str] = mapped_column(String(5), default="en", nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    published_at: Mapped[datetime] = ts_now()


class BoardBlock(Base):
    """A user hides another user's posts (required for community features in the app stores)."""
    __tablename__ = "board_blocks"
    __table_args__ = (UniqueConstraint("user_id", "blocked_user_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    blocked_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = ts_now()
