"""Special masters: calendar, session requests, confirmation, video tokens,
and the ecclesiastical court of record.

Rules (Website protocol §2):
- Calendar visible only to the special master tier and members; anonymous
  special masters (public name only if they gave one).
- Requests are confirmed by the special master. A declined request shows the
  reason and the next open slots.
- Emergency meeting only after an initial completed session, at the special
  master's discretion.
- Payment: an included session (2 a month on the tier) or a purchase
  (users $89.99, members $49.99) — otherwise paywall P5.
- Sessions start as text; video (Jitsi) by appointment for the session itself.
- The request pop-up (SMP) must be acknowledged before the first request.
"""
import hashlib
import secrets
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, paywall, require_special_master, verified_user
from app.core.config import get_settings
from app.core.security import jitsi_token
from app.models.accounts import Notification, Role
from app.models.agreements import AgreementAcceptance, AgreementVersion
from app.models.billing import Payment
from app.models.special_master import (
    AvailabilitySlot, EcclesiasticalRecord, SessionCredit, SessionStatus, SlotStatus, SpecialMaster,
    SpecialMasterSession,
)
from app.services.audit import audit
from app.services.entitlements import get_entitlements

router = APIRouter(prefix="/special-master", tags=["special master"])


async def _tier_ok(db: AsyncSession, cur: Current):
    ent = await get_entitlements(db, cur.user)
    if not (ent.special_master or ent.member or ent.staff):
        raise paywall("P4", "The special master calendar is part of the Special master tier.")
    return ent


async def _next_open(db: AsyncSession, n: int = 5) -> list[dict]:
    rows = (await db.execute(select(AvailabilitySlot).where(
        AvailabilitySlot.status == SlotStatus.OPEN, AvailabilitySlot.starts_at > datetime.now(timezone.utc))
        .order_by(AvailabilitySlot.starts_at).limit(n))).scalars()
    return [{"slot_id": str(s.id), "starts_at": s.starts_at, "ends_at": s.ends_at} for s in rows]


@router.get("/slots")
async def slots(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    await _tier_ok(db, cur)
    rows = (await db.execute(select(AvailabilitySlot, SpecialMaster).join(SpecialMaster).where(
        AvailabilitySlot.status == SlotStatus.OPEN, AvailabilitySlot.starts_at > datetime.now(timezone.utc),
        SpecialMaster.active.is_(True)).order_by(AvailabilitySlot.starts_at).limit(200))).all()
    return [{"slot_id": str(s.id), "starts_at": s.starts_at, "ends_at": s.ends_at,
             "special_master": m.public_name or "Special master", "video": m.offers_video} for s, m in rows]


class RequestIn(BaseModel):
    slot_id: uuid.UUID | None = None
    emergency: bool = False
    mode: str = Field("text", pattern="^(text|video)$")
    matter_id: uuid.UUID | None = None
    payment_reference: str | None = None   # a succeeded one-time session purchase


@router.post("/sessions", status_code=201)
async def request_session(body: RequestIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    ent = await _tier_ok(db, cur)
    smp = (await db.execute(select(AgreementAcceptance.id).join(AgreementVersion).where(
        AgreementAcceptance.user_id == cur.id, AgreementVersion.code == "SMP"))).first()
    if not smp:
        raise HTTPException(409, {"code": "agreement_required", "agreement": "SMP"})
    if body.emergency:
        prior = (await db.execute(select(func.count()).select_from(SpecialMasterSession).where(
            SpecialMasterSession.user_id == cur.id, SpecialMasterSession.status == SessionStatus.COMPLETED))).scalar_one()
        if not prior:
            raise HTTPException(409, "An emergency meeting is available only after an initial session.")
    elif not body.slot_id:
        raise HTTPException(400, "Choose a time on the calendar.")

    # Payment: included session first, otherwise a purchased session (P5)
    credit_id = payment_id = None
    period = date.today().replace(day=1)
    if ent.sessions_included:
        credit = (await db.execute(select(SessionCredit).where(
            SessionCredit.user_id == cur.id, SessionCredit.period_start == period))).scalar_one_or_none()
        if credit is None:
            credit = SessionCredit(user_id=cur.id, period_start=period, included=ent.sessions_included, used=0)
            db.add(credit)
            await db.flush()
        if credit.used < credit.included:
            credit.used += 1
            credit_id = credit.id
    if credit_id is None and not ent.staff:
        pay = None
        if body.payment_reference:
            pay = (await db.execute(select(Payment).where(
                Payment.provider_ref == body.payment_reference, Payment.user_id == cur.id,
                Payment.status == "succeeded", Payment.purpose == "session"))).scalar_one_or_none()
            used = pay and (await db.execute(select(SpecialMasterSession.id).where(
                SpecialMasterSession.paid_by_payment_id == pay.id))).first()
            if used:
                pay = None
        if pay is None:
            tier = "session_member" if cur.user.role == Role.MEMBER else "session_extra"
            raise paywall("P5", "Buy a session to continue.", tier=tier)
        payment_id = pay.id

    sm_id = None
    if body.slot_id:
        slot = await db.get(AvailabilitySlot, body.slot_id, with_for_update=True)
        if not slot or slot.status != SlotStatus.OPEN:
            raise HTTPException(409, {"message": "That time was just taken.", "next_open": await _next_open(db)})
        slot.status = SlotStatus.REQUESTED
        sm_id = slot.special_master_id
    sess = SpecialMasterSession(user_id=cur.id, special_master_id=sm_id, slot_id=body.slot_id,
                                matter_id=body.matter_id, is_emergency=body.emergency, mode=body.mode,
                                paid_by_credit_id=credit_id, paid_by_payment_id=payment_id)
    db.add(sess)
    await db.commit()
    return {"id": str(sess.id), "status": sess.status.value}


@router.get("/sessions")
async def my_sessions(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(SpecialMasterSession, AvailabilitySlot).outerjoin(AvailabilitySlot).where(
        SpecialMasterSession.user_id == cur.id).order_by(SpecialMasterSession.created_at.desc()))).all()
    return [{"id": str(s.id), "status": s.status.value, "mode": s.mode, "emergency": s.is_emergency,
             "starts_at": sl.starts_at if sl else None, "decline_reason": s.decline_reason} for s, sl in rows]


# ---- special master side ----
async def _me_master(db: AsyncSession, cur: Current) -> SpecialMaster:
    m = (await db.execute(select(SpecialMaster).where(SpecialMaster.user_id == cur.id))).scalar_one_or_none()
    if not m and cur.user.role != Role.ADMIN:
        raise HTTPException(403, "Not a special master")
    return m


class SlotIn(BaseModel):
    starts_at: datetime
    ends_at: datetime


@router.post("/my/slots", status_code=201)
async def add_slot(body: SlotIn, cur: Current = Depends(require_special_master), db: AsyncSession = DB):
    m = await _me_master(db, cur)
    if body.ends_at <= body.starts_at:
        raise HTTPException(400, "End must be after start.")
    s = AvailabilitySlot(special_master_id=m.id, starts_at=body.starts_at, ends_at=body.ends_at)
    db.add(s)
    await db.commit()
    return {"slot_id": str(s.id)}


@router.get("/my/requests")
async def pending(cur: Current = Depends(require_special_master), db: AsyncSession = DB):
    m = await _me_master(db, cur)
    q = select(SpecialMasterSession).where(SpecialMasterSession.status == SessionStatus.REQUESTED)
    if m:
        q = q.where((SpecialMasterSession.special_master_id == m.id) | SpecialMasterSession.special_master_id.is_(None))
    rows = (await db.execute(q.order_by(SpecialMasterSession.created_at))).scalars()
    return [{"id": str(s.id), "emergency": s.is_emergency, "mode": s.mode, "slot_id": str(s.slot_id) if s.slot_id else None}
            for s in rows]


class Decide(BaseModel):
    confirm: bool
    reason: str | None = Field(None, max_length=1000)


@router.post("/my/requests/{session_id}")
async def decide(session_id: uuid.UUID, body: Decide, cur: Current = Depends(require_special_master),
                 db: AsyncSession = DB):
    m = await _me_master(db, cur)
    s = await db.get(SpecialMasterSession, session_id)
    if not s or s.status != SessionStatus.REQUESTED:
        raise HTTPException(404, "Not found")
    slot = await db.get(AvailabilitySlot, s.slot_id) if s.slot_id else None
    if body.confirm:
        s.status = SessionStatus.CONFIRMED
        s.special_master_id = s.special_master_id or (m.id if m else None)
        if slot:
            slot.status = SlotStatus.CONFIRMED
        if s.mode == "video":
            s.jitsi_room = "cor-" + secrets.token_hex(12)
        title, text = "Session confirmed", None
    else:
        if not body.reason:
            raise HTTPException(400, "Give the reason; the user sees it with the next open times.")
        s.status, s.decline_reason = SessionStatus.DECLINED, body.reason
        if slot:
            slot.status = SlotStatus.OPEN
        if s.paid_by_credit_id:
            credit = await db.get(SessionCredit, s.paid_by_credit_id)
            credit.used = max(0, credit.used - 1)
            s.paid_by_credit_id = None
        nxt = await _next_open(db)
        title = "Session request declined"
        text = body.reason + ("\nNext open times: " + ", ".join(str(x["starts_at"]) for x in nxt) if nxt else "")
    db.add(Notification(user_id=s.user_id, kind="special_master", title=title, body=text,
                        link="/special-master", send_email=True))
    await db.commit()
    return {"status": s.status.value}


@router.get("/sessions/{session_id}/video")
async def video(session_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    s = await db.get(SpecialMasterSession, session_id)
    if not s or s.status not in (SessionStatus.CONFIRMED, SessionStatus.IN_PROGRESS) or not s.jitsi_room:
        raise HTTPException(404, "No video for this session")
    m = await db.get(SpecialMaster, s.special_master_id) if s.special_master_id else None
    is_master = bool(m and m.user_id == cur.id)
    if s.user_id != cur.id and not is_master:
        raise HTTPException(404, "Not found")
    name = (m.public_name or "Special master") if is_master else cur.user.username
    st = get_settings()
    return {"url": f"{st.jitsi_public_url}/{s.jitsi_room}", "jwt": jitsi_token(s.jitsi_room, name, is_master)}


class RecordIn(BaseModel):
    member_user_id: uuid.UUID
    session_id: uuid.UUID | None = None
    kind: str = Field(pattern="^(trespass_record|determination)$")
    title: str = Field(min_length=3, max_length=300)
    body: str = Field(min_length=10)


@router.post("/records", status_code=201)
async def issue_record(body: RecordIn, cur: Current = Depends(require_special_master), db: AsyncSession = DB):
    m = await _me_master(db, cur)
    if m is None:
        raise HTTPException(403, "Only a special master issues records.")
    n = (await db.execute(select(func.count()).select_from(EcclesiasticalRecord))).scalar_one() + 1
    rec = EcclesiasticalRecord(
        record_number=f"ECR-{datetime.now(timezone.utc):%Y}-{n:06d}", member_user_id=body.member_user_id,
        session_id=body.session_id, special_master_id=m.id, kind=body.kind, title=body.title, body=body.body,
        body_sha256=hashlib.sha256(body.body.encode()).hexdigest())
    db.add(rec)
    db.add(Notification(user_id=body.member_user_id, kind="ecclesiastical_record",
                        title=f"Record issued: {rec.record_number}", link="/special-master/records"))
    await audit(db, "ecclesiastical.record_issued", actor_type="staff", actor_id=str(cur.id), target_id=rec.record_number)
    await db.commit()
    return {"record_number": rec.record_number}


@router.get("/records")
async def my_records(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(EcclesiasticalRecord).where(EcclesiasticalRecord.member_user_id == cur.id)
                             .order_by(EcclesiasticalRecord.issued_at.desc()))).scalars()
    return [{"record_number": r.record_number, "kind": r.kind, "title": r.title, "body": r.body,
             "issued_at": r.issued_at, "sha256": r.body_sha256} for r in rows]
