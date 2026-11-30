"""Tiers, prices, subscriptions and payments.

One price per tier (2026-11-29/30): State $39.99, Federal $59.99,
Federal + State $79.99, Full administrative services $139.99,
Special master $209.99, extra/emergency session $89.99; members: GRAM $29.99,
each session $49.99. Prices are rows, so they change without recoding.
Price changes need advance notice to subscribers (2026-11-06).
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ts_now, ts_updated, uuid_pk
from app.models._types import str_enum


class Tier(Base):
    __tablename__ = "tiers"

    id: Mapped[uuid.UUID] = uuid_pk()
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    # free, state, federal, federal_state, full_admin, special_master,
    # member_gram, session_extra, session_member
    name_key: Mapped[str] = mapped_column(String(80), nullable=False)  # i18n key
    rank: Mapped[int] = mapped_column(Integer, nullable=False)          # each tier includes those below
    members_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_one_time: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # sessions
    features: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    agreement_code: Mapped[str | None] = mapped_column(String(10))  # AG2, AG3, AG4
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = ts_now()


class TierPrice(Base):
    __tablename__ = "tier_prices"

    id: Mapped[uuid.UUID] = uuid_pk()
    tier_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tiers.id", ondelete="RESTRICT"), index=True)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    announced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # notice to subscribers
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = ts_now()


class SubscriptionStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELED = "canceled"
    EXPIRED = "expired"


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    tier_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tiers.id", ondelete="RESTRICT"))
    state_code: Mapped[str | None] = mapped_column(String(2))  # the one state for the State tier
    status: Mapped[SubscriptionStatus] = mapped_column(
        str_enum(SubscriptionStatus, "subscription_status"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    provider_ref: Mapped[str | None] = mapped_column(String(120), index=True)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    canceled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_updated()


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("subscriptions.id", ondelete="SET NULL"))
    purpose: Mapped[str] = mapped_column(String(30), nullable=False)  # subscription, session, emergency_session
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    provider_ref: Mapped[str | None] = mapped_column(String(120), index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # pending, succeeded, failed, refunded
    receipt_number: Mapped[str | None] = mapped_column(String(40), unique=True)
    receipt_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = ts_now()


class DailyCaseCounter(Base):
    """Free accounts: 3 full cases a day; the 4th opens the tier choice (P1)."""
    __tablename__ = "daily_case_counters"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    day: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class PaywallEvent(Base):
    """Which paywall (P1-P5) a user hit, for the tier-choice screen and reporting."""
    __tablename__ = "paywall_events"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    point: Mapped[str] = mapped_column(String(4), nullable=False)  # P1..P5
    context: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    outcome: Mapped[str | None] = mapped_column(String(20))  # purchased, dismissed
    created_at: Mapped[datetime] = ts_now()


__all__ = ["Tier", "TierPrice", "Subscription", "SubscriptionStatus", "Payment", "DailyCaseCounter", "PaywallEvent"]
