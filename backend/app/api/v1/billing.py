"""Tiers, prices, checkout, cancellation and payment webhooks.

- Every tier is monthly; sessions are one-time. One price per tier (2026-11-30).
- Each tier's agreement (AG2/AG3/AG4) must be accepted before checkout.
- Members-only prices (GRAM $29.99, session $49.99) require the member role.
- Online cancellation is always available (auto-renewal rules; see the legal memo).
"""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, verified_user
from app.core.config import get_settings
from app.core.crypto import decrypt
from app.models.accounts import Role
from app.models.agreements import AgreementAcceptance, AgreementVersion
from app.models.billing import Payment, Subscription, SubscriptionStatus, Tier, TierPrice
from app.services.audit import audit
from app.services.payments import get_provider

router = APIRouter(prefix="/billing", tags=["billing"])


async def current_price(db: AsyncSession, tier: Tier) -> TierPrice | None:
    now = datetime.now(timezone.utc)
    return (await db.execute(select(TierPrice).where(TierPrice.tier_id == tier.id, TierPrice.effective_from <= now)
                             .order_by(TierPrice.effective_from.desc()).limit(1))).scalar_one_or_none()


@router.get("/tiers")
async def tiers(db: AsyncSession = DB):
    s = get_settings()
    out = []
    for t in (await db.execute(select(Tier).where(Tier.active.is_(True)).order_by(Tier.rank))).scalars():
        p = await current_price(db, t)
        out.append({"code": t.code, "name_key": t.name_key, "members_only": t.members_only,
                    "one_time": t.is_one_time, "features": t.features, "agreement": t.agreement_code,
                    "price_cents": p.amount_cents if p else None})
    return {"label": s.price_label, "note": s.price_note, "tiers": out}


class CheckoutIn(BaseModel):
    tier_code: str
    state_code: str | None = None


@router.post("/checkout")
async def checkout(body: CheckoutIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    s = get_settings()
    tier = (await db.execute(select(Tier).where(Tier.code == body.tier_code, Tier.active.is_(True)))).scalar_one_or_none()
    if tier is None or tier.code == "free":
        raise HTTPException(404, "Unknown tier")
    if tier.members_only and cur.user.role != Role.MEMBER:
        raise HTTPException(403, "This price is for church members.")
    if "one_state" in tier.features.get("library", []) and not body.state_code:
        raise HTTPException(400, "Choose your state.")
    if tier.agreement_code:
        accepted = (await db.execute(select(AgreementAcceptance.id).join(AgreementVersion).where(
            AgreementAcceptance.user_id == cur.id, AgreementVersion.code == tier.agreement_code))).first()
        if not accepted:
            raise HTTPException(409, {"code": "agreement_required", "agreement": tier.agreement_code})
    price = await current_price(db, tier)
    ref = uuid.uuid4()
    provider = get_provider()
    result = await provider.create_checkout(
        ref=str(ref), tier_code=tier.code, amount_cents=price.amount_cents, recurring=not tier.is_one_time,
        email=decrypt(cur.user.email_encrypted).decode(),
        success_url=f"{s.app_base_url}/account?paid=1", cancel_url=f"{s.app_base_url}/pricing",
    )
    sub = None
    if not tier.is_one_time:
        sub = Subscription(id=ref, user_id=cur.id, tier_id=tier.id, status=SubscriptionStatus.PENDING,
                           state_code=(body.state_code or "").upper() or None, provider=provider.name,
                           provider_ref=result.provider_ref)
        db.add(sub)
        await db.flush()
    db.add(Payment(user_id=cur.id, subscription_id=sub.id if sub else None,
                   purpose="session" if tier.is_one_time else "subscription", amount_cents=price.amount_cents,
                   provider=provider.name, provider_ref=result.provider_ref, status="pending"))
    await db.commit()
    return {"redirect_url": result.redirect_url, "reference": result.provider_ref,
            "test_mode": provider.name == "stub" and not s.is_production}


async def _mark_paid(db: AsyncSession, provider_ref: str) -> None:
    pay = (await db.execute(select(Payment).where(Payment.provider_ref == provider_ref))).scalar_one_or_none()
    if pay is None or pay.status == "succeeded":
        return
    pay.status = "succeeded"
    pay.receipt_number = f"R{datetime.now(timezone.utc):%Y%m%d}-{str(pay.id)[:8].upper()}"
    if pay.subscription_id:
        sub = await db.get(Subscription, pay.subscription_id)
        sub.status = SubscriptionStatus.ACTIVE
        sub.current_period_end = datetime.now(timezone.utc) + timedelta(days=31)
    if pay.purpose in ("notary", "print_mail"):
        from app.api.v1.services import on_paid
        await on_paid(db, pay)
    await audit(db, "payment.succeeded", actor_type="system", target_type="payment", target_id=str(pay.id))


@router.post("/test-confirm/{reference}")
async def test_confirm(reference: str, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    """Test mode only (stub provider, not production): completes a pending checkout."""
    if get_settings().is_production or get_provider().name != "stub":
        raise HTTPException(404, "Not found")
    await _mark_paid(db, reference)
    await db.commit()
    return {"paid": True}


@router.post("/webhook/{provider}")
async def webhook(provider: str, request: Request, db: AsyncSession = DB):
    p = get_provider()
    if provider != p.name:
        raise HTTPException(404, "Not found")
    body = await request.body()
    try:
        events = p.parse_webhook(body, {k.lower(): v for k, v in request.headers.items()})
    except ValueError:
        raise HTTPException(400, "Bad signature")
    for e in events:
        if e.kind == "paid":
            await _mark_paid(db, e.provider_ref)
        elif e.kind == "canceled":
            sub = (await db.execute(select(Subscription).where(Subscription.provider_ref == e.provider_ref))).scalar_one_or_none()
            if sub:
                sub.status, sub.canceled_at = SubscriptionStatus.CANCELED, datetime.now(timezone.utc)
    await db.commit()
    return {"received": len(events)}


@router.get("/subscriptions")
async def my_subs(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(Subscription, Tier).join(Tier).where(Subscription.user_id == cur.id)
                             .order_by(Subscription.created_at.desc()))).all()
    return [{"id": str(s.id), "tier": t.code, "status": s.status.value, "state": s.state_code,
             "renews_or_ends": s.current_period_end, "cancel_at_period_end": s.cancel_at_period_end} for s, t in rows]


@router.post("/subscriptions/{sub_id}/cancel")
async def cancel(sub_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    sub = await db.get(Subscription, sub_id)
    if not sub or sub.user_id != cur.id:
        raise HTTPException(404, "Not found")
    await get_provider().cancel(sub.provider_ref or "")
    sub.cancel_at_period_end = True
    await audit(db, "subscription.cancel_requested", actor_type="user", actor_id=str(cur.id), target_id=str(sub.id))
    await db.commit()
    return {"canceled_at_period_end": True, "access_until": sub.current_period_end}


@router.get("/receipts")
async def receipts(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(Payment).where(Payment.user_id == cur.id, Payment.status == "succeeded")
                             .order_by(Payment.created_at.desc()))).scalars().all()
    return [{"receipt": p.receipt_number, "amount_cents": p.amount_cents, "purpose": p.purpose,
             "date": p.created_at} for p in rows]
