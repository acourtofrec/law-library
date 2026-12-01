"""Request dependencies: database session, signed-in user, roles, sign-in factors."""
import ipaddress
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import token_hash
from app.db.session import get_session
from app.models.accounts import STAFF_ROLES, AuthSession, Role, User
from app.services.entitlements import Entitlements, get_entitlements

DB = Depends(get_session)


def client_ip(request: Request) -> str | None:
    # Cloudflare passes the visitor's address; otherwise the proxy-corrected client.
    return request.headers.get("cf-connecting-ip") or (request.client.host if request.client else None)


def paywall(point: str, message: str, **extra) -> HTTPException:
    """402 response the website turns into the tier-choice screen (P1-P5)."""
    return HTTPException(status.HTTP_402_PAYMENT_REQUIRED, detail={"paywall": point, "message": message, **extra})


@dataclass
class Current:
    user: User
    session: AuthSession

    @property
    def id(self) -> uuid.UUID:
        return self.user.id


async def _load(request: Request, db: AsyncSession, authorization: str | None) -> Current | None:
    s = get_settings()
    token = request.cookies.get(s.session_cookie_name)
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:]
    if not token:
        return None
    now = datetime.now(timezone.utc)
    row = (await db.execute(
        select(AuthSession, User).join(User, User.id == AuthSession.user_id).where(
            AuthSession.token_hash == token_hash(token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
    )).first()
    if not row:
        return None
    sess, user = row
    if user.deactivated_at:
        return None
    # last use (also drives the one-year inactivity rule); written at most once a minute
    if not user.last_active_at or (now - user.last_active_at).total_seconds() > 60:
        user.last_active_at = now
        await db.commit()
    return Current(user=user, session=sess)


async def optional_user(request: Request, db: AsyncSession = DB,
                        authorization: str | None = Header(None)) -> Current | None:
    return await _load(request, db, authorization)


async def current_user(request: Request, db: AsyncSession = DB,
                       authorization: str | None = Header(None)) -> Current:
    cur = await _load(request, db, authorization)
    if cur is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in required")
    return cur


async def verified_user(cur: Current = Depends(current_user)) -> Current:
    """Email verified (every account) and any required second factor completed."""
    if not cur.user.email_verified_at:
        raise HTTPException(status.HTTP_403_FORBIDDEN, {"code": "email_unverified", "message": "Verify your email first."})
    if not cur.session.mfa_satisfied:
        raise HTTPException(status.HTTP_403_FORBIDDEN, {"code": "mfa_required", "message": "Finish signing in."})
    return cur


async def entitlements(cur: Current = Depends(verified_user), db: AsyncSession = DB) -> Entitlements:
    return await get_entitlements(db, cur.user)


def require_roles(*roles: Role):
    async def dep(cur: Current = Depends(verified_user)) -> Current:
        if cur.user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
        return cur
    return dep


require_staff = require_roles(*STAFF_ROLES)
require_admin = require_roles(Role.ADMIN)
require_moderator = require_roles(Role.ADMIN, Role.MODERATOR)
require_special_master = require_roles(Role.SPECIAL_MASTER, Role.ADMIN)


async def require_agent(request: Request, authorization: str | None = Header(None)) -> str:
    """Internal agent API: Bearer AGENT_MASTER_KEY from the cluster network only."""
    s = get_settings()
    if not s.agent_master_key or not authorization or authorization != f"Bearer {s.agent_master_key}":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Agent key required")
    peer = request.client.host if request.client else ""
    try:
        ip = ipaddress.ip_address(peer)
        if not any(ip in ipaddress.ip_network(c) for c in s.agent_allowed_cidrs):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Address not allowed")
    except ValueError:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Address not allowed")
    return request.headers.get("x-agent-name", "gram")
