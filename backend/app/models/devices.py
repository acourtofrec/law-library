"""Phones registered for push alerts (iPhone and Android apps)."""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ts_now, uuid_pk


class DeviceToken(Base):
    __tablename__ = "device_tokens"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    platform: Mapped[str] = mapped_column(String(10), nullable=False)  # ios, android
    created_at: Mapped[datetime] = ts_now()
    last_seen_at: Mapped[datetime] = ts_now()
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
