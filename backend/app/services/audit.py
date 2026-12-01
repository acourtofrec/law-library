"""Append-only audit trail and signed webhooks to GRAM."""
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.publishing import AuditEvent, WebhookDelivery


async def audit(
    db: AsyncSession, action: str, *, actor_type: str, actor_id: str | None = None,
    target_type: str | None = None, target_id: str | None = None,
    ip_hash: str | None = None, **detail,
) -> None:
    db.add(AuditEvent(
        actor_type=actor_type, actor_id=actor_id, action=action, target_type=target_type,
        target_id=str(target_id) if target_id else None, ip_hash=ip_hash, detail=detail,
    ))


async def notify_gram(db: AsyncSession, event: str, payload: dict) -> None:
    """Queue a webhook; the worker delivers and retries."""
    db.add(WebhookDelivery(
        event=event, payload=payload, status="pending", next_attempt_at=datetime.now(timezone.utc)
    ))


def sign(body: bytes, timestamp: str) -> str:
    secret = get_settings().gram_webhook_secret.encode()
    mac = hmac.new(secret, timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return f"sha256={mac}"


def build_webhook(event: str, payload: dict) -> tuple[bytes, dict]:
    body = json.dumps({"event": event, "data": payload}, default=str, separators=(",", ":")).encode()
    ts = str(int(time.time()))
    headers = {
        "Content-Type": "application/json",
        "X-GRAM-Timestamp": ts,
        "X-GRAM-Signature": sign(body, ts),
        "X-GRAM-Event": event,
    }
    return body, headers
