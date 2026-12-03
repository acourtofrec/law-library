"""Matters (a user's case work): intake, checklist, uploads, GRAM's options,
produced documents, per-user folder keys, deadlines and attorney referrals.

- User folders live on the server (ARCHIVE_STORAGE_PATH), encrypted with a
  per-user key. A key is unlocked only for the agent working that matter; the
  key passes with the matter on hand-offs; every unlock is logged (2026-11-29).
- Everything except the permanent directory is user-controlled and deleted
  after 90 days (2026-11-06); the timer is tracked per matter.
"""
import enum
import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ts_now, ts_updated, uuid_pk
from app.models._types import str_enum


class FolderKey(Base):
    __tablename__ = "folder_keys"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    wrapped_key: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)  # wrapped by FOLDER_MASTER_KEY
    created_at: Mapped[datetime] = ts_now()
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MatterStatus(str, enum.Enum):
    INTAKE = "intake"
    CHECKLIST = "checklist"
    UPLOADS = "uploads"
    EVALUATING = "evaluating"        # GRAM evaluates when uploads are complete
    OPTIONS_READY = "options_ready"  # D7 options list
    PRODUCING = "producing"
    READY = "ready"
    CLOSED = "closed"
    PURGED = "purged"


class Matter(Base):
    __tablename__ = "matters"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    jurisdiction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jurisdictions.id"))
    court_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("courts.id"))
    stage: Mapped[str | None] = mapped_column(String(80))
    issue_type: Mapped[str | None] = mapped_column(String(20))  # church / state / undetermined
    status: Mapped[MatterStatus] = mapped_column(
        str_enum(MatterStatus, "matter_status"), default=MatterStatus.INTAKE, nullable=False
    )
    # The agent currently holding the matter (key travels with it)
    current_agent: Mapped[str | None] = mapped_column(String(40))
    user_control_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # more knowledge, more control
    last_activity_at: Mapped[datetime] = ts_now()
    retention_warning_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purge_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_updated()


class Intake(Base):
    """Structured intake answers (encrypted JSON), routed to GRAM's queue."""
    __tablename__ = "intakes"

    id: Mapped[uuid.UUID] = uuid_pk()
    matter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("matters.id", ondelete="CASCADE"), index=True)
    answers_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # by the intake agent
    created_at: Mapped[datetime] = ts_now()


class ChecklistState(str, enum.Enum):
    HAVE = "have"
    CAN_GET = "can_get"
    NEED = "need"


class ChecklistItem(Base):
    __tablename__ = "checklist_items"

    id: Mapped[uuid.UUID] = uuid_pk()
    matter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("matters.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    rule_citation: Mapped[str | None] = mapped_column(String(200))
    where_to_get: Mapped[str | None] = mapped_column(Text)
    state: Mapped[ChecklistState] = mapped_column(
        str_enum(ChecklistState, "checklist_state"), default=ChecklistState.NEED, nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class DocStage(str, enum.Enum):
    SUBMITTED = "submitted"
    AGENT_REVIEW = "agent_review"
    PREPARED = "prepared"
    READY = "ready"


class UserDocument(Base):
    """Uploads and tool-created documents in the user's encrypted folder."""
    __tablename__ = "user_documents"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id", ondelete="CASCADE"), index=True)
    origin: Mapped[str] = mapped_column(String(20), nullable=False)  # upload, produced, affidavit
    filename: Mapped[str] = mapped_column(String(300), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)  # relative, encrypted at rest
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    ocr_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    # pending -> text_layer (already readable) | done (OCR text saved) | no_text | failed | not_applicable
    ocr_text_path: Mapped[str | None] = mapped_column(String(500))   # encrypted, same folder key
    stage: Mapped[DocStage] = mapped_column(str_enum(DocStage, "doc_stage"), default=DocStage.SUBMITTED)
    tool_created: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # AG1 §3 notice shown
    created_at: Mapped[datetime] = ts_now()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UploadSession(Base):
    """Chunked, resumable uploads for phones on weak signal."""
    __tablename__ = "upload_sessions"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(300), nullable=False)
    total_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    received_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    chunk_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)  # open, complete, aborted
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = ts_now()


class MatterOption(Base):
    """GRAM's evaluation: every option for that court and stage (D7).
    The first tap on an option's box opens paywall P3."""
    __tablename__ = "matter_options"

    id: Mapped[uuid.UUID] = uuid_pk()
    matter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("matters.id", ondelete="CASCADE"), index=True)
    group: Mapped[str] = mapped_column(String(60), nullable=False)  # affidavits first, then by kind
    code: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    rule_citation: Mapped[str | None] = mapped_column(String(200))
    recommended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recommended_reason: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    selected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    produced_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("user_documents.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = ts_now()


class KeyUnlockEvent(Base):
    """Every unlock of a user's folder key by an agent (immutable; trigger-protected)."""
    __tablename__ = "key_unlock_events"

    id: Mapped[uuid.UUID] = uuid_pk()
    folder_key_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("folder_keys.id", ondelete="RESTRICT"), index=True)
    matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id", ondelete="SET NULL"))
    agent: Mapped[str] = mapped_column(String(40), nullable=False)  # intake, drafting, courier, adversary
    purpose: Mapped[str] = mapped_column(String(200), nullable=False)
    handed_off_to: Mapped[str | None] = mapped_column(String(40))
    unlocked_at: Mapped[datetime] = ts_now()
    relocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Deadline(Base):
    """Entered by the user. If it conflicts with a rule in the library,
    the user is told the time requirement that applies (2026-11-29)."""
    __tablename__ = "deadlines"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    due_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    trigger_date: Mapped[date | None] = mapped_column(Date)
    deadline_rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deadline_rules.id", ondelete="SET NULL"))
    conflict_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    conflict_note: Mapped[str | None] = mapped_column(Text)  # shows the rule and day count; confirm with clerk
    reminders: Mapped[list[int]] = mapped_column(JSONB, default=lambda: [7, 1], nullable=False)  # days before
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()


class AttorneyReferral(Base):
    """State matters go to a licensed civil rights / constitutional attorney;
    the site helps find one and prepares the user's briefing for them."""
    __tablename__ = "attorney_referrals"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id", ondelete="SET NULL"))
    area: Mapped[str] = mapped_column(String(40), nullable=False)  # civil_rights, constitutional
    status: Mapped[str] = mapped_column(String(20), default="requested", nullable=False)
    briefing_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("user_documents.id", ondelete="SET NULL"))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = ts_now()


class AgentName(str, enum.Enum):
    INTAKE = "intake"
    DRAFTING = "drafting"
    COURIER = "courier"
    ADVERSARY = "adversary"


class AgentJob(Base):
    """Work handed to GRAM's agents and handed between them (reworks, failures)."""
    __tablename__ = "agent_jobs"

    id: Mapped[uuid.UUID] = uuid_pk()
    matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id", ondelete="CASCADE"), index=True)
    agent: Mapped[AgentName] = mapped_column(str_enum(AgentName, "agent_name"), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False)  # queued, running, done, failed, handed_off
    payload: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    result: Mapped[dict | None] = mapped_column(JSONB)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    handed_off_from_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("agent_jobs.id"))
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_updated()


class FolderShare(Base):
    """Member-to-member sharing of a folder or one case (GRAM, 2026-12-02). The owner decides each
    request: allow once (one viewing session), allow always (until revoked), or deny. View only."""
    __tablename__ = "folder_shares"

    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    viewer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id", ondelete="CASCADE"))  # None = whole folder
    mode: Mapped[str | None] = mapped_column(String(20))          # one_time, permanent
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="requested")
    # requested, granted, denied, revoked, used (one-time session over)
    note: Mapped[str | None] = mapped_column(String(500))
    requested_at: Mapped[datetime] = ts_now()
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ShareAccessLog(Base):
    """Every look at shared files, shown to the owner."""
    __tablename__ = "share_access_log"

    id: Mapped[uuid.UUID] = uuid_pk()
    share_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("folder_shares.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)     # list, open_case, download
    target: Mapped[str | None] = mapped_column(String(300))
    at: Mapped[datetime] = ts_now()
