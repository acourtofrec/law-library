"""Administrator tools: held public items, prices (with notice), agreements,
church member list, staff roles, special masters. Staff sign in with an
authenticator app or passkey."""
import hashlib
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, require_admin
from app.core.crypto import lookup_hash
from app.models.accounts import ChurchMember, Notification, Role, User
from app.models.agreements import AgreementVersion
from app.models.billing import Subscription, SubscriptionStatus, Tier, TierPrice
from app.models.publishing import PublishedRecord, PublishStatus
from app.models.special_master import SpecialMaster, TrusteeOf
from app.services.audit import audit

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/publish-queue")
async def queue(cur: Current = Depends(require_admin), db: AsyncSession = DB):
    rows = (await db.execute(select(PublishedRecord).where(PublishedRecord.status == PublishStatus.PENDING_APPROVAL)
                             .order_by(PublishedRecord.created_at))).scalars()
    return [{"id": str(r.id), "kind": r.kind, "title": r.title, "body": r.body, "agent": r.created_by_agent,
             "source": r.source_citation, "waiting_since": r.created_at, "alerts_sent": r.alert_count} for r in rows]


class Decision(BaseModel):
    approve: bool
    note: str | None = None


@router.post("/publish-queue/{record_id}")
async def decide(record_id: uuid.UUID, body: Decision, cur: Current = Depends(require_admin), db: AsyncSession = DB):
    r = await db.get(PublishedRecord, record_id)
    if not r or r.status != PublishStatus.PENDING_APPROVAL:
        raise HTTPException(404, "Not found")
    now = datetime.now(timezone.utc)
    r.status = PublishStatus.PUBLISHED if body.approve else PublishStatus.REJECTED
    r.approved_by_user_id, r.approved_at = cur.id, now
    if body.approve:
        r.published_at = now
    await audit(db, "publish.approved" if body.approve else "publish.rejected", actor_type="staff",
                actor_id=str(cur.id), target_id=str(r.id), note=body.note)
    await db.commit()
    return {"status": r.status.value}


class PriceIn(BaseModel):
    tier_code: str
    amount_cents: int = Field(ge=0)
    effective_from: datetime
    note: str | None = None


@router.post("/prices", status_code=201)
async def set_price(body: PriceIn, cur: Current = Depends(require_admin), db: AsyncSession = DB):
    """New price takes effect on a future date; active subscribers are notified now."""
    tier = (await db.execute(select(Tier).where(Tier.code == body.tier_code))).scalar_one_or_none()
    if not tier:
        raise HTTPException(404, "Unknown tier")
    if body.effective_from <= datetime.now(timezone.utc):
        raise HTTPException(400, "Set a future date so subscribers get advance notice.")
    now = datetime.now(timezone.utc)
    db.add(TierPrice(tier_id=tier.id, amount_cents=body.amount_cents, effective_from=body.effective_from,
                     announced_at=now, note=body.note))
    subs = (await db.execute(select(Subscription.user_id).where(
        Subscription.tier_id == tier.id, Subscription.status == SubscriptionStatus.ACTIVE))).scalars().all()
    for uid in set(subs):
        db.add(Notification(user_id=uid, kind="price_change", send_email=True,
                            title="Price change notice",
                            body=f"Your plan's price becomes ${body.amount_cents / 100:.2f} a month on "
                                 f"{body.effective_from:%B %d, %Y}. You can cancel online at any time."))
    await audit(db, "price.set", actor_type="staff", actor_id=str(cur.id), tier=tier.code, cents=body.amount_cents)
    await db.commit()
    return {"notified": len(set(subs))}


class AgreementIn(BaseModel):
    code: str = Field(pattern="^(AG1|AG2|AG3|AG4|BRD|SMP)$")
    language: str = "en"
    title: str
    body: str


@router.post("/agreements", status_code=201)
async def publish_agreement(body: AgreementIn, cur: Current = Depends(require_admin), db: AsyncSession = DB):
    """Each change is a new permanent version; earlier versions and acceptances stay."""
    latest = (await db.execute(select(func.max(AgreementVersion.version)).where(
        AgreementVersion.code == body.code, AgreementVersion.language == body.language))).scalar() or 0
    v = AgreementVersion(code=body.code, version=latest + 1, language=body.language, title=body.title,
                         body=body.body, body_sha256=hashlib.sha256(body.body.encode()).hexdigest(),
                         published_at=datetime.now(timezone.utc))
    db.add(v)
    await db.commit()
    return {"id": str(v.id), "version": v.version}


class MemberIn(BaseModel):
    member_ref: str
    email: EmailStr


@router.post("/church-members", status_code=201)
async def add_member(body: MemberIn, cur: Current = Depends(require_admin), db: AsyncSession = DB):
    h = lookup_hash(body.email)
    cm = ChurchMember(member_ref=body.member_ref, email_hash=h)
    db.add(cm)
    user = (await db.execute(select(User).where(User.email_hash == h))).scalar_one_or_none()
    if user and user.role == Role.USER:
        user.role = Role.MEMBER
        cm.user_id, cm.linked_at = user.id, datetime.now(timezone.utc)
    await db.commit()
    return {"linked_existing_account": bool(user)}


class RoleIn(BaseModel):
    username: str
    role: Role
    trustee_of: TrusteeOf | None = None
    public_name: str | None = None


@router.post("/roles")
async def set_role(body: RoleIn, cur: Current = Depends(require_admin), db: AsyncSession = DB):
    user = (await db.execute(select(User).where(User.username == body.username))).scalar_one_or_none()
    if not user:
        raise HTTPException(404, "No such user")
    user.role = body.role
    if body.role == Role.SPECIAL_MASTER:
        if not body.trustee_of:
            raise HTTPException(400, "Special masters are trustees of A Court of Record or the Church.")
        sm = (await db.execute(select(SpecialMaster).where(SpecialMaster.user_id == user.id))).scalar_one_or_none()
        if sm is None:
            db.add(SpecialMaster(user_id=user.id, trustee_of=body.trustee_of, public_name=body.public_name))
    await audit(db, "role.set", actor_type="staff", actor_id=str(cur.id), target_id=str(user.id), role=body.role.value)
    await db.commit()
    return {"role": user.role.value}


# ---------------------------------------------------------------- guides review (2026-12-01)

@router.get("/guides")
async def guides_for_review(cur: Current = Depends(require_admin), db: AsyncSession = DB):
    from app.models.research import Guide
    rows = (await db.execute(select(Guide).order_by(Guide.published, Guide.updated_at.desc()))).scalars().all()
    return [{"slug": g.slug, "title": g.title, "jurisdiction": g.jurisdiction_code, "published": g.published,
             "summary": g.summary, "body": g.body_md, "steps": g.steps, "sources": g.sources} for g in rows]


class GuideDecision(BaseModel):
    published: bool


@router.post("/guides/{slug}")
async def publish_guide(slug: str, body: GuideDecision, cur: Current = Depends(require_admin), db: AsyncSession = DB):
    from app.models.research import Guide
    g = (await db.execute(select(Guide).where(Guide.slug == slug))).scalar_one_or_none()
    if not g:
        raise HTTPException(404, "Not found")
    g.published = body.published
    await audit(db, "guide.publish" if body.published else "guide.unpublish", actor_type="user",
                actor_id=str(cur.id), target_type="guide", target_id=str(g.id))
    await db.commit()
    return {"ok": True}
