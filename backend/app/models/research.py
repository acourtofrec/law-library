"""Research features added from the 2026-12-01 gap list (GRAM): judges, dockets, topics
(the site's own topic index, not West Key Numbers), alerts, notes, and plain-language guides."""
import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ts_now, uuid_pk


class Judge(Base):
    """Judges directory with public biographical and financial-disclosure links (WS-016)."""
    __tablename__ = "judges"

    id: Mapped[uuid.UUID] = uuid_pk()
    catalog_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    court: Mapped[str | None] = mapped_column(String(200))
    jurisdiction_code: Mapped[str | None] = mapped_column(String(10), index=True)
    position: Mapped[str | None] = mapped_column(String(120))
    appointed_by: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    biography: Mapped[str | None] = mapped_column(Text)
    financial_disclosure_url: Mapped[str | None] = mapped_column(String(1000))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = ts_now()


class Docket(Base):
    """Court dockets (PACER / RECAP and state dockets) users can follow (WS-017)."""
    __tablename__ = "dockets"

    id: Mapped[uuid.UUID] = uuid_pk()
    catalog_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    court: Mapped[str] = mapped_column(String(200), nullable=False)
    jurisdiction_code: Mapped[str | None] = mapped_column(String(10), index=True)
    docket_number: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    judge_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("judges.id"))
    date_filed: Mapped[date | None] = mapped_column(Date)
    source_url: Mapped[str | None] = mapped_column(String(1000))
    updated_at: Mapped[datetime] = ts_now()


class DocketEntry(Base):
    __tablename__ = "docket_entries"
    __table_args__ = (UniqueConstraint("docket_id", "entry_number"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    docket_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("dockets.id", ondelete="CASCADE"), index=True)
    entry_number: Mapped[int] = mapped_column(Integer, nullable=False)
    date_filed: Mapped[date | None] = mapped_column(Date)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    document_url: Mapped[str | None] = mapped_column(String(1000))
    library_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("library_documents.id"))
    created_at: Mapped[datetime] = ts_now()


class Topic(Base):
    """The site's own topic index (our answer to the West Key Number System), written from the
    opinions themselves (WS-018)."""
    __tablename__ = "topics"

    id: Mapped[uuid.UUID] = uuid_pk()
    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("topics.id"), index=True)
    description: Mapped[str | None] = mapped_column(Text)


class DocumentTopic(Base):
    __tablename__ = "document_topics"
    __table_args__ = (UniqueConstraint("document_id", "topic_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("library_documents.id", ondelete="CASCADE"), index=True)
    topic_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"), index=True)
    note: Mapped[str | None] = mapped_column(Text)   # one-line point of law, in the site's own words


class ResearchAlert(Base):
    """Citation alerts, saved-search alerts and docket alerts."""
    __tablename__ = "research_alerts"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)   # citation, search, docket
    label: Mapped[str] = mapped_column(String(300), nullable=False)
    document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("library_documents.id", ondelete="CASCADE"))
    docket_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("dockets.id", ondelete="CASCADE"))
    query: Mapped[str | None] = mapped_column(String(500))
    filters: Mapped[dict] = mapped_column(JSONB, default=dict)
    last_checked_at: Mapped[datetime] = ts_now()
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = ts_now()


class DocumentNote(Base):
    """A member's private notes and highlights on a library document."""
    __tablename__ = "document_notes"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("library_documents.id", ondelete="CASCADE"), index=True)
    quote: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    folder: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = ts_now()


class Guide(Base):
    """Plain-language, step-by-step guides (pro se curriculum), per jurisdiction (WS-019)."""
    __tablename__ = "guides"

    id: Mapped[uuid.UUID] = uuid_pk()
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    jurisdiction_code: Mapped[str | None] = mapped_column(String(10), index=True)
    summary: Mapped[str | None] = mapped_column(Text)
    body_md: Mapped[str] = mapped_column(Text, nullable=False)
    steps: Mapped[list] = mapped_column(JSONB, default=list)        # [{"title":..., "body":...}]
    sources: Mapped[list] = mapped_column(JSONB, default=list)      # [{"label":..., "url":...}]
    sort: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = ts_now()


class MirrorFile(Base):
    """Index of library files found in the server's mirror of the Drive (2026-12-01). Lets the sync
    job pick up only new or changed files, and keeps the link from a file to its library document."""
    __tablename__ = "mirror_files"

    id: Mapped[uuid.UUID] = uuid_pk()
    path: Mapped[str] = mapped_column(String(1000), unique=True, nullable=False)   # relative to the mirror root
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    mtime: Mapped[int] = mapped_column(Integer, nullable=False)
    document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("library_documents.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="imported")  # imported, skipped, error
    note: Mapped[str | None] = mapped_column(String(500))
    seen_at: Mapped[datetime] = ts_now()
