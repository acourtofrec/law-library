"""Public content written by GRAM's agents, and the permanent audit trail.

Agent publishing uses the split (2026-11-29): routine data from official
sources (case counter, new-case banners) goes live automatically; prices,
notices, articles and anything stating law wait for the administrator.
Held items alert the administrator at once, then every 3 hours until
reconciled.
"""
import enum
import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import INET, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ts_now, ts_updated, uuid_pk
from app.models._types import str_enum
from app.models.library import EMBED_DIM


class PublishStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    PUBLISHED = "published"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


AUTO_PUBLISH_KINDS = {"case_counter", "new_case_banner"}


class PublishedRecord(Base):
    __tablename__ = "published_records"

    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    # notice, article, fee_schedule, new_case_banner, case_counter, landmark, banner
    slug: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    language: Mapped[str] = mapped_column(String(5), default="en", nullable=False)
    jurisdiction_code: Mapped[str | None] = mapped_column(String(20), index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    source_citation: Mapped[str | None] = mapped_column(String(300))  # official source for auto items
    status: Mapped[PublishStatus] = mapped_column(
        str_enum(PublishStatus, "publish_status"), default=PublishStatus.DRAFT, nullable=False, index=True
    )
    auto_publish: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_agent: Mapped[str | None] = mapped_column(String(40))
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Alerting until reconciled
    first_alert_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_alert_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    alert_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBED_DIM))
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_updated()


class AuditEvent(Base):
    """Permanent, append-only audit trail (UPDATE/DELETE blocked by trigger)."""
    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = uuid_pk()
    occurred_at: Mapped[datetime] = ts_now()
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)  # user, agent, staff, system
    actor_id: Mapped[str | None] = mapped_column(String(80), index=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    target_type: Mapped[str | None] = mapped_column(String(40))
    target_id: Mapped[str | None] = mapped_column(String(80), index=True)
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    detail: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)


class WebhookDelivery(Base):
    """Signed (HMAC-SHA256) webhooks to GRAM, with retries."""
    __tablename__ = "webhook_deliveries"

    id: Mapped[uuid.UUID] = uuid_pk()
    event: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()
