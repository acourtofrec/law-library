"""Outbound email and text messages, behind swappable adapters.

EMAIL: SMTP (any provider) or 'stub' when SMTP_HOST is empty (logs only).
TEXT:  SMS_PROVIDER = stub | textbee | twilio (GRAM may switch with a setting).
Sending runs in a thread so the event loop is never blocked.
"""
import asyncio
import logging
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import get_settings

log = logging.getLogger("outbound")
SENT_LOG: list[dict] = []  # last messages in stub mode (used by tests)


def _remember(kind: str, to: str, subject: str, body: str) -> None:
    SENT_LOG.append({"kind": kind, "to": to, "subject": subject, "body": body})
    del SENT_LOG[:-200]


def _smtp_send(to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"] = f"{s.mail_from_name} <{s.mail_from_address}>"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
        if s.smtp_starttls:
            smtp.starttls()
        if s.smtp_username:
            smtp.login(s.smtp_username, s.smtp_password)
        smtp.send_message(msg)


async def send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    if not s.smtp_host or s.smtp_host == "CHANGE_ME":
        log.info("EMAIL (stub) to=%s subject=%s", to, subject)
        _remember("email", to, subject, body)
        return
    await asyncio.to_thread(_smtp_send, to, subject, body)


async def send_sms(to: str, body: str) -> None:
    s = get_settings()
    provider = s.sms_provider
    if provider == "stub":
        log.info("SMS (stub) to=%s", to)
        _remember("sms", to, "", body)
        return
    async with httpx.AsyncClient(timeout=20) as client:
        if provider == "textbee":
            # textbee self-hosted gateway (Android phone). VERIFY the path against the
            # textbee version installed; this follows its published REST API.
            r = await client.post(
                f"{s.textbee_base_url.rstrip('/')}/api/v1/gateway/devices/{s.textbee_device_id}/send-sms",
                headers={"x-api-key": s.textbee_api_key},
                json={"recipients": [to], "message": body},
            )
        elif provider == "twilio":
            r = await client.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{s.twilio_account_sid}/Messages.json",
                auth=(s.twilio_account_sid, s.twilio_auth_token),
                data={"To": to, "From": s.twilio_from_number, "Body": body},
            )
        else:
            raise RuntimeError(f"Unknown SMS_PROVIDER {provider!r}")
        r.raise_for_status()
