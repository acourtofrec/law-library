"""Member services added 2026-12-02 (GRAM): remote notarization by A Court of Record's staff notary,
and same-day printing and mailing."""
import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ts_now, uuid_pk


class NotaryRule(Base):
    """Compliance notes shown in the pop-up before a remote notarization, by the state where the
    signer will be during the call. Connecticut law governs every act (the staff notary holds a
    Connecticut commission); the other states' entries add whether that state recognizes the act
    and anything its courts require. Filled by Roz (WS-029); GRAM approves each before it shows."""
    __tablename__ = "notary_rules"

    id: Mapped[uuid.UUID] = uuid_pk()
    jurisdiction_code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    popup_md: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list] = mapped_column(ARRAY(String), default=list)
    sources: Mapped[list] = mapped_column(JSONB, default=list)      # [{"label":..., "url":...}]
    verified_on: Mapped[date | None] = mapped_column(Date)
    approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = ts_now()


class NotaryRequest(Base):
    __tablename__ = "notary_requests"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    document_ids: Mapped[list] = mapped_column(ARRAY(String), default=list)
    signer_state: Mapped[str] = mapped_column(String(10), nullable=False)
    acts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)       # notarial acts (signatures)
    fee_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    rules_acknowledged_at: Mapped[datetime] = ts_now()
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="awaiting_payment")
    # awaiting_payment, requested, scheduled, awaiting_original, completed, refused, cancelled
    preferred_times: Mapped[str | None] = mapped_column(String(500))
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    jitsi_room: Mapped[str | None] = mapped_column(String(80))
    notary_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    original_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    staff_note: Mapped[str | None] = mapped_column(Text)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id"))
    created_at: Mapped[datetime] = ts_now()


class PrintOrder(Base):
    """Same-day printing and Priority Mail to the court and every party (GRAM, 2026-12-02):
    $1 per printed page (each copy counts), plus postage, plus a $10 handling fee per order."""
    __tablename__ = "print_orders"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    document_ids: Mapped[list] = mapped_column(ARRAY(String), default=list)
    pages: Mapped[int] = mapped_column(Integer, nullable=False)                 # pages in one set
    recipients: Mapped[list] = mapped_column(JSONB, default=list)               # [{name, address, role, copies}]
    printed_pages: Mapped[int] = mapped_column(Integer, nullable=False)         # pages x all copies
    print_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    handling_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    postage_estimate_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    postage_actual_cents: Mapped[int | None] = mapped_column(Integer)
    total_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    mail_on: Mapped[date] = mapped_column(Date, nullable=False)                 # same day if before the cut-off
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="awaiting_payment")
    # awaiting_payment, paid, printing, mailed, cancelled
    tracking: Mapped[list] = mapped_column(JSONB, default=list)                 # [{recipient, number}]
    staff_note: Mapped[str | None] = mapped_column(Text)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id"))
    mailed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()
