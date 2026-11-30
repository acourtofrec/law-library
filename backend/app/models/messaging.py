"""Message threads: member to GRAM, special master, Chat Now history, system."""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ts_now, uuid_pk


class MessageThread(Base):
    __tablename__ = "message_threads"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # gram, special_master, chat_now, system
    subject: Mapped[str | None] = mapped_column(String(200))
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = ts_now()


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = uuid_pk()
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("message_threads.id", ondelete="CASCADE"), index=True)
    sender_kind: Mapped[str] = mapped_column(String(20), nullable=False)  # user, gram, agent, special_master, system
    sender_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    body_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("user_documents.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = ts_now()
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
