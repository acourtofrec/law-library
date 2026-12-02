"""The law library: jurisdictions, courts, documents, citations, status,
summaries, subjects, search vectors and the education shelf.

Data arrives from the Drive library catalog (Roz, WS-001..WS-006). West
headnotes are never stored; summaries are written from the opinion text only.
"""
import enum
import uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean, Computed, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import get_settings
from app.db.base import Base, ts_now, ts_updated, uuid_pk
from app.models._types import str_enum

EMBED_DIM = get_settings().embedding_dimensions


class JurisdictionKind(str, enum.Enum):
    FEDERAL = "federal"
    STATE = "state"
    TERRITORY = "territory"
    TRIBAL = "tribal"


class Jurisdiction(Base):
    __tablename__ = "jurisdictions"

    id: Mapped[uuid.UUID] = uuid_pk()
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # US, CT, US-CA2 ...
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[JurisdictionKind] = mapped_column(str_enum(JurisdictionKind, "jurisdiction_kind"))
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jurisdictions.id"))
    loaded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # banner shown only when true


class Court(Base):
    __tablename__ = "courts"

    id: Mapped[uuid.UUID] = uuid_pk()
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jurisdictions.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    abbreviation: Mapped[str | None] = mapped_column(String(40))
    level: Mapped[str] = mapped_column(String(30), nullable=False)  # supreme, appellate, trial, probate, ...


class DocKind(str, enum.Enum):
    OPINION = "opinion"
    CONSTITUTION = "constitution"
    STATUTE = "statute"
    RULE = "rule"                  # court rules, Practice Book
    REGULATION = "regulation"
    FORM = "form"                  # official court forms
    SECONDARY = "secondary"        # public-domain treatises/encyclopedias (WS-006)
    REFERENCE = "reference"        # the site's own reference articles
    # 2026-12-01 gap list (GRAM): everything the big services carry, procured by Roz (WS-015+)
    BRIEF = "brief"                          # briefs, motions, pleadings, trial-court filings
    LEGISLATIVE_HISTORY = "legislative_history"
    AG_OPINION = "ag_opinion"                # attorney general opinions
    ADMIN_DECISION = "admin_decision"        # agency / administrative decisions
    LAW_REVIEW = "law_review"                # open-access law review articles
    VERDICT = "verdict"                      # jury verdicts and settlements (public records)
    INTERNATIONAL = "international"          # foreign and international law


class LegalStatus(str, enum.Enum):
    GOOD_LAW = "good_law"
    OVERRULED = "overruled"
    PARTLY_OVERRULED = "partly_overruled"
    UNKNOWN = "unknown"


class LibraryDocument(Base):
    __tablename__ = "library_documents"
    __table_args__ = (
        Index("ix_library_documents_search", "search_vector", postgresql_using="gin"),
        Index("ix_library_documents_citation_trgm", "standard_citation",
              postgresql_using="gin", postgresql_ops={"standard_citation": "gin_trgm_ops"}),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    catalog_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)  # stable ID from Roz (WS-004)
    kind: Mapped[DocKind] = mapped_column(str_enum(DocKind, "doc_kind"), index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    jurisdiction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jurisdictions.id"), index=True)
    court_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("courts.id"), index=True)
    decision_date: Mapped[date | None] = mapped_column(Date, index=True)
    docket_number: Mapped[str | None] = mapped_column(String(120))
    standard_citation: Mapped[str | None] = mapped_column(String(120), index=True)   # WS-002
    parallel_citations: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list)

    # Citation status — the site's own version of a citator (WS-003)
    status: Mapped[LegalStatus] = mapped_column(
        str_enum(LegalStatus, "legal_status"), default=LegalStatus.UNKNOWN, nullable=False
    )
    status_source_citation: Mapped[str | None] = mapped_column(String(200))
    status_source_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("library_documents.id"))
    status_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Original summary written from the opinion text only (WS-005)
    summary: Mapped[str | None] = mapped_column(Text)
    summary_source_note: Mapped[str | None] = mapped_column(String(300))

    full_text: Mapped[str | None] = mapped_column(Text)
    pdf_path: Mapped[str | None] = mapped_column(String(500))   # relative to the archive root
    text_path: Mapped[str | None] = mapped_column(String(500))
    source_label: Mapped[str | None] = mapped_column(String(120))  # "Official PDF", "CAP scan" ...
    source_url: Mapped[str | None] = mapped_column(String(1000))
    # Statute / regulation versions: same version_group across editions (WS-012)
    version_group: Mapped[str | None] = mapped_column(String(80), index=True)
    edition_label: Mapped[str | None] = mapped_column(String(40))   # "2024 ed.", "2022 ed."
    author_judge_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("judges.id"), index=True)
    # Oral-argument audio for the case (supremecourt.gov / Oyez), gathered by Roz (WS-009)
    audio_url: Mapped[str | None] = mapped_column(String(1000))
    publication_year: Mapped[int | None] = mapped_column(Integer)   # secondary sources (public domain check)
    copyright_status: Mapped[str | None] = mapped_column(String(40))
    copyright_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    is_landmark: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    free_tier_visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    search_vector: Mapped[str | None] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(title,'')), 'A') || "
            "setweight(to_tsvector('english', coalesce(standard_citation,'')), 'A') || "
            "setweight(to_tsvector('english', coalesce(summary,'')), 'B') || "
            "setweight(to_tsvector('english', coalesce(left(full_text, 900000),'')), 'C')",
            persisted=True,
        ),
    )
    added_at: Mapped[datetime] = ts_now()     # "New this month" section
    updated_at: Mapped[datetime] = ts_updated()


class DocumentChunk(Base):
    """Passages with embeddings for meaning-based (semantic) search."""
    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index"),
        Index("ix_document_chunks_embedding", "embedding", postgresql_using="hnsw",
              postgresql_ops={"embedding": "vector_cosine_ops"}),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("library_documents.id", ondelete="CASCADE"), index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    page_start: Mapped[int | None] = mapped_column(Integer)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBED_DIM))


class Citation(Base):
    """Each citation an opinion contains (WS-001) — builds 'Cited by'."""
    __tablename__ = "citations"

    id: Mapped[uuid.UUID] = uuid_pk()
    citing_document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("library_documents.id", ondelete="CASCADE"), index=True
    )
    cited_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("library_documents.id", ondelete="SET NULL"), index=True
    )
    cited_text: Mapped[str] = mapped_column(String(300), nullable=False)   # as written
    normalized: Mapped[str | None] = mapped_column(String(120), index=True)  # standard form
    created_at: Mapped[datetime] = ts_now()   # drives citation alerts


class SavedDocument(Base):
    """'Save for offline reading' list per user."""
    __tablename__ = "saved_documents"
    __table_args__ = (UniqueConstraint("user_id", "document_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("library_documents.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = ts_now()


class EducationKind(str, enum.Enum):
    VIDEO = "video"
    PODCAST = "podcast"
    COURSE = "course"
    ARTICLE = "article"


class EducationItem(Base):
    """Educational area: videos, podcasts and courses, each with an approach label."""
    __tablename__ = "education_items"

    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[EducationKind] = mapped_column(str_enum(EducationKind, "education_kind"))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    provider: Mapped[str | None] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    embed_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approach_label: Mapped[str | None] = mapped_column(String(80))  # leaning / approach label
    language: Mapped[str] = mapped_column(String(5), default="en", nullable=False)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(60)), default=list)
    related_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("library_documents.id"))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = ts_now()


class ResourceLink(Base):
    """Reference directory (GRAM, 2026-12-01): statutes and regulations, e-filing, courthouses and
    clerks, fee waivers, local rules, jury instructions, citation guide, founding documents, FOIA,
    oral-argument audio. jurisdiction_code None = federal / nationwide."""
    __tablename__ = "resource_links"

    id: Mapped[uuid.UUID] = uuid_pk()
    category: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    jurisdiction_code: Mapped[str | None] = mapped_column(String(10), index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    url: Mapped[str | None] = mapped_column(String(1000))
    address: Mapped[str | None] = mapped_column(String(500))
    phone: Mapped[str | None] = mapped_column(String(40))
    notes: Mapped[str | None] = mapped_column(Text)
    sort: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = ts_now()


class ChecklistTemplate(Base):
    """Per-jurisdiction document checklists (confirmed against each jurisdiction's rules)."""
    __tablename__ = "checklist_templates"

    id: Mapped[uuid.UUID] = uuid_pk()
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jurisdictions.id"), index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    items: Mapped[list[dict]] = mapped_column(JSONB, default=list, nullable=False)  # name, rule cited, where to get it
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()


class DeadlineRule(Base):
    """Time requirements found in the library, used to warn users (2026-11-29)."""
    __tablename__ = "deadline_rules"

    id: Mapped[uuid.UUID] = uuid_pk()
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jurisdictions.id"), index=True)
    rule_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("library_documents.id"))
    rule_citation: Mapped[str] = mapped_column(String(200), nullable=False)
    trigger_event: Mapped[str] = mapped_column(String(200), nullable=False)
    days: Mapped[int] = mapped_column(Integer, nullable=False)
    day_type: Mapped[str] = mapped_column(String(20), default="calendar", nullable=False)  # calendar/court
    notes: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
