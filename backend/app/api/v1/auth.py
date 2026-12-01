"""Accounts and sign-in.

Sign-in levels (GRAM, 2026-11-29):
- Free accounts: email verified; no second factor.
- Paid tiers: a text code after the password (authenticator/passkey optional).
- Staff: authenticator app (TOTP) or passkey, required.
Must be 18 or older; the account requires agreeing to AG1.
"""
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, client_ip, current_user
from app.core.config import get_settings
from app.core.crypto import decrypt, encrypt, lookup_hash
from app.core.security import (
    code_hash, hash_password, ip_hash, new_code, new_token, token_hash, verify_password, verify_totp,
)
from app.models.accounts import (
    STAFF_ROLES, AuthSession, ChurchMember, MfaCredential, MfaKind, Role, User, VerificationCode,
)
from app.models.agreements import AgreementAcceptance, AgreementVersion
from app.services.audit import audit
from app.services.entitlements import get_entitlements
from app.services.messaging_out import send_email, send_sms

router = APIRouter(prefix="/auth", tags=["auth"])
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=200)
    username: str
    age_confirmed: bool
    language: str = "en"
    agreement_version_id: str  # the AG1 text the user was shown and agreed to


class EmailCodeIn(BaseModel):
    email: EmailStr
    code: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class MfaIn(BaseModel):
    method: str  # sms | totp | email
    code: str


async def _issue_code(db: AsyncSession, user: User, channel: MfaKind, purpose: str) -> str:
    code = new_code()
    db.add(VerificationCode(
        user_id=user.id, channel=channel, purpose=purpose,
        code_hash=code_hash(code, purpose, str(user.id)),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=get_settings().code_minutes),
    ))
    return code


async def _check_code(db: AsyncSession, user: User, purpose: str, code: str) -> bool:
    now = datetime.now(timezone.utc)
    vc = (await db.execute(
        select(VerificationCode).where(
            VerificationCode.user_id == user.id, VerificationCode.purpose == purpose,
            VerificationCode.used_at.is_(None), VerificationCode.expires_at > now,
        ).order_by(VerificationCode.created_at.desc()).limit(1)
    )).scalar_one_or_none()
    if vc is None or vc.attempts >= 5:
        return False
    vc.attempts += 1
    if vc.code_hash != code_hash(code.strip(), purpose, str(user.id)):
        await db.commit()
        return False
    vc.used_at = now
    return True


def _set_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        s.session_cookie_name, token, max_age=s.session_days * 86400, httponly=True,
        secure=s.is_production, samesite="lax", domain=s.cookie_domain if s.is_production else None, path="/",
    )


async def _user_by_email(db: AsyncSession, email: str) -> User | None:
    return (await db.execute(select(User).where(User.email_hash == lookup_hash(email)))).scalar_one_or_none()


async def _second_factor(db: AsyncSession, user: User) -> str:
    """Which second factor this account needs: none | sms | totp | sms_setup | totp_setup."""
    creds = (await db.execute(select(MfaCredential.kind).where(
        MfaCredential.user_id == user.id, MfaCredential.revoked_at.is_(None)))).scalars().all()
    if user.role in STAFF_ROLES:
        return "totp" if (MfaKind.TOTP in creds or MfaKind.PASSKEY in creds) else "totp_setup"
    ent = await get_entitlements(db, user)
    paid = bool(ent.tier_codes - {"free"})
    if not paid:
        return "none"
    if MfaKind.TOTP in creds or MfaKind.PASSKEY in creds:
        return "totp"
    return "sms" if user.phone_verified_at else "sms_setup"


@router.post("/register", status_code=201)
async def register(body: RegisterIn, request: Request, db: AsyncSession = DB):
    if not body.age_confirmed:
        raise HTTPException(400, "You must be 18 or older to open an account.")
    if not USERNAME_RE.match(body.username):
        raise HTTPException(400, "Usernames are 3-40 letters, numbers, dots, dashes or underscores.")
    ag = await db.get(AgreementVersion, body.agreement_version_id)
    if ag is None or ag.code != "AG1":
        raise HTTPException(400, "The account agreement (AG1) must be accepted.")
    if await _user_by_email(db, body.email):
        raise HTTPException(409, "An account with this email already exists.")
    if (await db.execute(select(User.id).where(User.username == body.username))).first():
        raise HTTPException(409, "That username is taken.")

    now = datetime.now(timezone.utc)
    user = User(
        email_hash=lookup_hash(body.email), email_encrypted=encrypt(body.email.lower()),
        password_hash=hash_password(body.password), username=body.username,
        language=body.language if body.language in get_settings().app_languages else "en",
        age_confirmed_at=now, role=Role.USER,
    )
    db.add(user)
    await db.flush()
    db.add(AgreementAcceptance(user_id=user.id, agreement_version_id=ag.id,
                               ip_hash=ip_hash(client_ip(request)),
                               user_agent=(request.headers.get("user-agent") or "")[:300]))
    # Church members on the list are upgraded automatically (no separate church login)
    cm = (await db.execute(select(ChurchMember).where(
        ChurchMember.email_hash == user.email_hash, ChurchMember.active.is_(True),
        ChurchMember.user_id.is_(None)))).scalar_one_or_none()
    if cm:
        user.role = Role.MEMBER
        cm.user_id, cm.linked_at = user.id, now
    code = await _issue_code(db, user, MfaKind.EMAIL, "verify_email")
    await audit(db, "account.created", actor_type="user", actor_id=str(user.id))
    await db.commit()
    await send_email(body.email, "Verify your email", f"Your verification code is {code}. It expires in "
                     f"{get_settings().code_minutes} minutes.")
    return {"id": str(user.id), "next": "verify_email"}


@router.post("/verify-email")
async def verify_email(body: EmailCodeIn, db: AsyncSession = DB):
    user = await _user_by_email(db, body.email)
    if user is None or not await _check_code(db, user, "verify_email", body.code):
        raise HTTPException(400, "That code is not valid or has expired.")
    user.email_verified_at = datetime.now(timezone.utc)
    await db.commit()
    return {"verified": True}


@router.post("/resend-email-code")
async def resend(body: LoginIn, db: AsyncSession = DB):
    user = await _user_by_email(db, body.email)
    if user and verify_password(user.password_hash, body.password) and not user.email_verified_at:
        code = await _issue_code(db, user, MfaKind.EMAIL, "verify_email")
        await db.commit()
        await send_email(body.email, "Verify your email", f"Your verification code is {code}.")
    return {"sent": True}


@router.post("/login")
async def login(body: LoginIn, request: Request, response: Response, db: AsyncSession = DB):
    user = await _user_by_email(db, body.email)
    if user is None or not verify_password(user.password_hash, body.password) or user.deactivated_at:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is wrong.")
    if not user.email_verified_at:
        raise HTTPException(403, {"code": "email_unverified", "message": "Verify your email first."})
    factor = await _second_factor(db, user)
    token = new_token()
    sess = AuthSession(
        user_id=user.id, token_hash=token_hash(token), mfa_satisfied=(factor == "none"),
        user_agent=(request.headers.get("user-agent") or "")[:300], ip_hash=ip_hash(client_ip(request)),
        expires_at=datetime.now(timezone.utc) + timedelta(days=get_settings().session_days),
    )
    db.add(sess)
    if factor == "sms":
        code = await _issue_code(db, user, MfaKind.SMS, "login")
        await db.commit()
        await send_sms(decrypt(user.phone_encrypted).decode(), f"Your sign-in code is {code}")
    await audit(db, "auth.login", actor_type="user", actor_id=str(user.id), factor=factor)
    await db.commit()
    _set_cookie(response, token)
    return {"token": token, "second_factor": factor}


@router.post("/mfa")
async def mfa(body: MfaIn, cur: Current = Depends(current_user), db: AsyncSession = DB):
    ok = False
    if body.method == "sms":
        ok = await _check_code(db, cur.user, "login", body.code)
    elif body.method == "totp":
        creds = (await db.execute(select(MfaCredential).where(
            MfaCredential.user_id == cur.id, MfaCredential.kind == MfaKind.TOTP,
            MfaCredential.revoked_at.is_(None)))).scalars().all()
        for c in creds:
            if verify_totp(decrypt(c.secret_encrypted).decode(), body.code):
                c.last_used_at = datetime.now(timezone.utc)
                ok = True
                break
    if not ok:
        raise HTTPException(400, "That code is not valid.")
    await db.execute(update(AuthSession).where(AuthSession.id == cur.session.id).values(mfa_satisfied=True))
    await db.commit()
    return {"signed_in": True}


@router.post("/logout")
async def logout(response: Response, cur: Current = Depends(current_user), db: AsyncSession = DB):
    cur.session.revoked_at = datetime.now(timezone.utc)
    await db.commit()
    response.delete_cookie(get_settings().session_cookie_name, path="/")
    return {"signed_out": True}


class ResetStart(BaseModel):
    email: EmailStr


class ResetFinish(BaseModel):
    email: EmailStr
    code: str
    new_password: str = Field(min_length=12, max_length=200)


@router.post("/password-reset")
async def reset_start(body: ResetStart, db: AsyncSession = DB):
    user = await _user_by_email(db, body.email)
    if user:
        code = await _issue_code(db, user, MfaKind.EMAIL, "reset")
        await db.commit()
        await send_email(body.email, "Reset your password", f"Your reset code is {code}.")
    return {"sent": True}  # same answer either way


@router.post("/password-reset/confirm")
async def reset_finish(body: ResetFinish, db: AsyncSession = DB):
    user = await _user_by_email(db, body.email)
    if user is None or not await _check_code(db, user, "reset", body.code):
        raise HTTPException(400, "That code is not valid or has expired.")
    user.password_hash = hash_password(body.new_password)
    await db.execute(update(AuthSession).where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
                     .values(revoked_at=datetime.now(timezone.utc)))
    await audit(db, "auth.password_reset", actor_type="user", actor_id=str(user.id))
    await db.commit()
    return {"reset": True}
