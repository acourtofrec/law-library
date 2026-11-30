"""Special masters, calendar, sessions, credits and the ecclesiastical record.

- Special masters are trustees of A Court of Record or the Church of the
  Living God; anonymous unless they choose to give their name (2026-11-29).
- Calendar: users request slots; the special master confirms. Visible only to
  the special master tier and members.
- Sessions are scheduled; text first, video (Jitsi) by appointment only.
- Emergency meeting only after an initial session, at the special master's
  discretion; it uses an included session or is purchased (users $89.99,
  members $49.99).
- A declined emergency request shows the reason and the next open slots.
- Ecclesiastical record entries are permanent (trigger-protected).
"""
import enum
import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ts_now, ts_updated, uuid_pk
from app.models._types import str_enum


class TrusteeOf(str, enum.Enum):
    COURT_OF_RECORD = "court_of_record"
    CHURCH = "church"


class SpecialMaster(Base):
    __tablename__ = "special_masters"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), unique=True)
    trustee_of: Mapped[TrusteeOf] = mapped_column(str_enum(TrusteeOf, "trustee_of"), nullable=False)
    public_name: Mapped[str | None] = mapped_column(String(120))  # shown only if provided
    offers_video: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = ts_now()


class SlotStatus(str, enum.Enum):
    OPEN = "open"
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    CANCELED = "canceled"


class AvailabilitySlot(Base):
    __tablename__ = "availability_slots"

    id: Mapped[uuid.UUID] = uuid_pk()
    special_master_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("special_masters.id", ondelete="CASCADE"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[SlotStatus] = mapped_column(str_enum(SlotStatus, "slot_status"), default=SlotStatus.OPEN)


class SessionStatus(str, enum.Enum):
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    DECLINED = "declined"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELED = "canceled"
    NO_SHOW = "no_show"


class SpecialMasterSession(Base):
    __tablename__ = "special_master_sessions"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    special_master_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("special_masters.id"), index=True)
    slot_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("availability_slots.id", ondelete="SET NULL"))
    matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id", ondelete="SET NULL"))
    is_emergency: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    issue_type: Mapped[str] = mapped_column(String(20), default="undetermined", nullable=False)  # church/state
    mode: Mapped[str] = mapped_column(String(10), default="text", nullable=False)  # text, video
    status: Mapped[SessionStatus] = mapped_column(
        str_enum(SessionStatus, "session_status"), default=SessionStatus.REQUESTED
    )
    decline_reason: Mapped[str | None] = mapped_column(Text)
    jitsi_room: Mapped[str | None] = mapped_column(String(120), unique=True)
    paid_by_credit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("session_credits.id"))
    paid_by_payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id"))
    folder_access_granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # user connected
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_updated()


class SessionCredit(Base):
    """Included sessions (special master tier: 2 a month)."""
    __tablename__ = "session_credits"
    __table_args__ = (UniqueConstraint("user_id", "period_start"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    included: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class EcclesiasticalRecord(Base):
    """Entries in the Church's ecclesiastical court of record (permanent).
    Conflict-of-laws matters: a written determination the member presents
    to the civil court himself (2026-11-29)."""
    __tablename__ = "ecclesiastical_records"

    id: Mapped[uuid.UUID] = uuid_pk()
    record_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    member_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("special_master_sessions.id", ondelete="RESTRICT"))
    special_master_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("special_masters.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(30), nullable=False)  # trespass_record, determination
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    body_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    issued_at: Mapped[datetime] = ts_now()
