"""Passwords, session tokens, one-time codes, TOTP and Jitsi room tokens."""
import hashlib
import hmac
import secrets
import time

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(stored: str, password: str) -> bool:
    try:
        return _ph.verify(stored, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def new_token() -> str:
    """Opaque session token handed to the browser/app; only its hash is stored."""
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_code(digits: int = 6) -> str:
    return "".join(secrets.choice("0123456789") for _ in range(digits))


def code_hash(code: str, purpose: str, user_id: str) -> str:
    key = get_settings().app_secret_key.encode()
    return hmac.new(key, f"{purpose}:{user_id}:{code}".encode(), hashlib.sha256).hexdigest()


def new_totp_secret() -> str:
    return pyotp.random_base32()


def totp_uri(secret: str, account: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=account, issuer_name=get_settings().app_site_name)


def verify_totp(secret: str, code: str) -> bool:
    return pyotp.TOTP(secret).verify(code, valid_window=1)


def ip_hash(ip: str | None) -> str | None:
    if not ip:
        return None
    key = get_settings().lookup_hash_pepper.encode() or b"dev"
    return hmac.new(key, ip.encode(), hashlib.sha256).hexdigest()


def jitsi_token(room: str, display_name: str, moderator: bool, minutes: int = 120) -> str:
    """JWT accepted by Jitsi (AUTH_TYPE=jwt) for one room."""
    s = get_settings()
    now = int(time.time())
    payload = {
        "aud": s.jitsi_app_id,
        "iss": s.jitsi_app_id,
        "sub": "meet.jitsi",
        "room": room,
        "iat": now,
        "nbf": now - 60,
        "exp": now + minutes * 60,
        "context": {"user": {"name": display_name, "moderator": moderator}},
    }
    return jwt.encode(payload, s.jitsi_app_secret, algorithm="HS256")
