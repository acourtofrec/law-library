"""The signed-in user's own account: profile, phone, authenticator, agreements,
notifications, previous requests, and closing the account."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, client_ip, current_user, verified_user
from app.core.crypto import decrypt, encrypt, lookup_hash
from app.core.security import ip_hash, new_totp_secret, totp_uri, verify_totp
from app.models.accounts import MfaCredential, MfaKind, Notification, RequestLog, User
from app.models.agreements import AgreementAcceptance, AgreementVersion
from app.models.devices import DeviceToken
from app.services.audit import audit
from app.services.entitlements import get_entitlements
from app.services.messaging_out import send_sms
from app.api.v1.auth import _check_code, _issue_code

router = APIRouter(prefix="/account", tags=["account"])


@router.get("/me")
async def me(cur: Current = Depends(current_user), db: AsyncSession = DB):
    u = cur.user
    ent = await get_entitlements(db, u)
    return {
        "id": str(u.id), "username": u.username, "email": decrypt(u.email_encrypted).decode(),
        "role": u.role.value, "language": u.language,
        "email_verified": bool(u.email_verified_at), "phone_verified": bool(u.phone_verified_at),
        "signed_in_fully": cur.session.mfa_satisfied, "entitlements": ent.as_dict(),
    }


class Prefs(BaseModel):
    language: str | None = None


@router.patch("/me")
async def update_me(body: Prefs, cur: Current = Depends(current_user), db: AsyncSession = DB):
    if body.language in ("en", "es"):
        cur.user.language = body.language
    await db.commit()
    return {"ok": True}


class PhoneIn(BaseModel):
    phone: str  # E.164, e.g. +18605551234


class CodeIn(BaseModel):
    code: str


@router.post("/phone")
async def add_phone(body: PhoneIn, cur: Current = Depends(current_user), db: AsyncSession = DB):
    phone = body.phone.strip()
    if not phone.startswith("+") or not phone[1:].isdigit() or len(phone) < 11:
        raise HTTPException(400, "Enter the number with country code, for example +18605551234.")
    cur.user.phone_hash, cur.user.phone_encrypted, cur.user.phone_verified_at = lookup_hash(phone), encrypt(phone), None
    code = await _issue_code(db, cur.user, MfaKind.SMS, "verify_phone")
    await db.commit()
    await send_sms(phone, f"Your verification code is {code}")
    return {"sent": True}


@router.post("/phone/verify")
async def verify_phone(body: CodeIn, cur: Current = Depends(current_user), db: AsyncSession = DB):
    if not await _check_code(db, cur.user, "verify_phone", body.code):
        raise HTTPException(400, "That code is not valid or has expired.")
    cur.user.phone_verified_at = datetime.now(timezone.utc)
    cur.session.mfa_satisfied = True   # verifying the phone completes the text-code factor
    await db.commit()
    return {"verified": True}


@router.post("/mfa/totp/setup")
async def totp_setup(cur: Current = Depends(current_user), db: AsyncSession = DB):
    secret = new_totp_secret()
    cred = MfaCredential(user_id=cur.id, kind=MfaKind.TOTP, label="Authenticator app",
                         secret_encrypted=encrypt(secret), revoked_at=datetime.now(timezone.utc))
    db.add(cred)  # inactive (revoked) until confirmed with a first code
    await db.commit()
    return {"credential_id": str(cred.id), "secret": secret,
            "otpauth_uri": totp_uri(secret, cur.user.username)}


class TotpConfirm(BaseModel):
    credential_id: str
    code: str


@router.post("/mfa/totp/confirm")
async def totp_confirm(body: TotpConfirm, cur: Current = Depends(current_user), db: AsyncSession = DB):
    cred = await db.get(MfaCredential, body.credential_id)
    if not cred or cred.user_id != cur.id or cred.kind != MfaKind.TOTP:
        raise HTTPException(404, "Not found")
    if not verify_totp(decrypt(cred.secret_encrypted).decode(), body.code):
        raise HTTPException(400, "That code is not valid.")
    cred.revoked_at = None
    cur.session.mfa_satisfied = True
    await audit(db, "mfa.totp_added", actor_type="user", actor_id=str(cur.id))
    await db.commit()
    return {"enabled": True}


@router.get("/agreements")
async def my_agreements(cur: Current = Depends(current_user), db: AsyncSession = DB):
    rows = (await db.execute(
        select(AgreementAcceptance, AgreementVersion).join(AgreementVersion).where(
            AgreementAcceptance.user_id == cur.id).order_by(AgreementAcceptance.accepted_at))).all()
    return [{"code": v.code, "version": v.version, "title": v.title, "accepted_at": a.accepted_at} for a, v in rows]


@router.post("/agreements/{version_id}/accept")
async def accept(version_id: str, request: Request, cur: Current = Depends(current_user), db: AsyncSession = DB):
    v = await db.get(AgreementVersion, version_id)
    if v is None:
        raise HTTPException(404, "Agreement not found")
    db.add(AgreementAcceptance(user_id=cur.id, agreement_version_id=v.id,
                               ip_hash=ip_hash(client_ip(request)),
                               user_agent=(request.headers.get("user-agent") or "")[:300]))
    await db.commit()
    return {"accepted": v.code, "version": v.version}


@router.get("/notifications")
async def notifications(cur: Current = Depends(current_user), db: AsyncSession = DB):
    rows = (await db.execute(select(Notification).where(Notification.user_id == cur.id)
                             .order_by(Notification.created_at.desc()).limit(100))).scalars().all()
    return [{"id": str(n.id), "kind": n.kind, "title": n.title, "body": n.body, "link": n.link,
             "read": bool(n.read_at), "created_at": n.created_at} for n in rows]


@router.post("/notifications/{nid}/read")
async def mark_read(nid: str, cur: Current = Depends(current_user), db: AsyncSession = DB):
    await db.execute(update(Notification).where(Notification.id == nid, Notification.user_id == cur.id)
                     .values(read_at=datetime.now(timezone.utc)))
    await db.commit()
    return {"ok": True}


@router.get("/requests")
async def previous_requests(cur: Current = Depends(current_user), db: AsyncSession = DB):
    rows = (await db.execute(select(RequestLog).where(RequestLog.user_id == cur.id)
                             .order_by(RequestLog.requested_on.desc()))).scalars().all()
    return [{"title": r.title, "date": r.requested_on} for r in rows]


class DeviceIn(BaseModel):
    token: str
    platform: str


@router.post("/devices")
async def register_device(body: DeviceIn, cur: Current = Depends(current_user), db: AsyncSession = DB):
    """The iPhone / Android app registers this phone for push alerts."""
    if body.platform not in ("ios", "android") or not 20 <= len(body.token) <= 512:
        raise HTTPException(400, "Unknown device")
    d = (await db.execute(select(DeviceToken).where(DeviceToken.token == body.token))).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if d is None:
        db.add(DeviceToken(user_id=cur.id, token=body.token, platform=body.platform))
    else:
        d.user_id, d.platform, d.last_seen_at, d.disabled_at = cur.id, body.platform, now, None
    await db.commit()
    return {"registered": True}


@router.delete("/devices")
async def unregister_devices(cur: Current = Depends(current_user), db: AsyncSession = DB):
    await db.execute(update(DeviceToken).where(DeviceToken.user_id == cur.id)
                     .values(disabled_at=datetime.now(timezone.utc)))
    await db.commit()
    return {"ok": True}
