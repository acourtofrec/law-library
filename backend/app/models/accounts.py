"""Accounts, sign-in security, church membership and the permanent user directory.

Protocol references: Website protocol §2 (2026-11-05 to 2026-11-30), §5 Accounts.
- 18 or older; email + password.
- Sign-in: free = email verification; paid = text code (app/passkey optional);
  staff = authenticator app or passkey required (2026-11-29).
- No Social Security numbers are ever collected (2026-11-29).
- Permanent directory keeps only: login, email, contact information, last use,
  previous requests (titles and dates only) and signed agreements.
"""
import enum
import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, ts_now, ts_updated, uuid_pk
from app.models._types import str_enum


class Role(str, enum.Enum):
    USER = "user"                    # public account (free or paid)
    MEMBER = "member"                # church member (full library access)
    ADMIN = "admin"                  # GRAM / administrator
    SPECIAL_MASTER = "special_master"
    MODERATOR = "moderator"
    DEACON = "deacon"
    NOTARY = "notary"                # staff notary public (2026-12-02)


STAFF_ROLES = {Role.ADMIN, Role.SPECIAL_MASTER, Role.MODERATOR, Role.DEACON, Role.NOTARY}


class MfaKind(str, enum.Enum):
    EMAIL = "email"        # free accounts: email verification
    SMS = "sms"            # paid tiers: text code
    TOTP = "totp"          # authenticator app (required for staff)
    PASSKEY = "passkey"    # WebAuthn (required-or-TOTP for staff)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()
    # Email kept encrypted; the hash is used to find the account at login.
    email_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    email_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)  # community board
    role: Mapped[Role] = mapped_column(str_enum(Role, "role"), default=Role.USER, nullable=False)
    language: Mapped[str] = mapped_column(String(5), default="en", nullable=False)

    age_confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)  # 18+
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    phone_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    phone_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # 1 year inactivity
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_updated()

    mfa_credentials: Mapped[list["MfaCredential"]] = relationship(back_populates="user")


class MfaCredential(Base):
    __tablename__ = "mfa_credentials"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[MfaKind] = mapped_column(str_enum(MfaKind, "mfa_kind"), nullable=False)
    label: Mapped[str | None] = mapped_column(String(80))
    # TOTP secret (encrypted)
    secret_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    # WebAuthn passkey
    credential_id: Mapped[bytes | None] = mapped_column(LargeBinary, unique=True)
    public_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    sign_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = ts_now()
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates="mfa_credentials")


class VerificationCode(Base):
    """One-time codes sent by email or text (stored hashed, short-lived)."""
    __tablename__ = "verification_codes"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    channel: Mapped[MfaKind] = mapped_column(str_enum(MfaKind, "code_channel"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(30), nullable=False)  # verify_email, login, verify_phone, reset
    code_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()


class AuthSession(Base):
    """Signed-in devices (refresh tokens stored hashed)."""
    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    mfa_satisfied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(String(300))
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = ts_now()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChurchMember(Base):
    """Members on the church's list. A matching account is upgraded automatically."""
    __tablename__ = "church_members"

    id: Mapped[uuid.UUID] = uuid_pk()
    member_ref: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)  # church list ID
    email_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    linked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()


class RequestLog(Base):
    """'Previous requests' in the permanent directory: titles and dates only (2026-11-29)."""
    __tablename__ = "request_log"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    requested_on: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = ts_now()


class Notification(Base):
    """Messages tab entries; optional email/text delivery."""
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)  # system, retention_warning, board_reply, ...
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(500))
    send_email: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    send_sms: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"
    __table_args__ = (UniqueConstraint("user_id", "kind"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    email: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sms: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class SmsSubscription(Base):
    """TCPA-style opt-in / opt-out record for text messages."""
    __tablename__ = "sms_subscriptions"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    phone_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    phone_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # opted_in, opted_out
    keyword: Mapped[str | None] = mapped_column(String(20))         # YES, NOW, STOP...
    consent_text: Mapped[str] = mapped_column(Text, nullable=False)  # exact wording shown
    source: Mapped[str] = mapped_column(String(30), nullable=False)  # web_form, inbound_text
    opted_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    opted_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = ts_now()
