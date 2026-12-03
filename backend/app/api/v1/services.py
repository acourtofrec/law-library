"""Member services (GRAM, 2026-12-02).

Remote notarization
  A Court of Record's staff notary holds a Connecticut commission, so Connecticut law governs every
  act: C.G.S. § 3-95b (remote notarization: live sight-and-sound video, identity proofing, the signed
  paper original mailed to the notary for certification; wills, trusts, certain powers of attorney,
  health-care instructions, real-estate closings and other listed documents may not be done remotely)
  and § 3-95 (fee: at most $10 per notarial act since P.A. 26-81, effective 2026-07-01). Before asking,
  the member reads the compliance pop-up for the state where they will be during the call and confirms
  it. Video runs on the site's own Jitsi rooms.

Printing and mailing
  In-house, same day when paid before the cut-off: $1 per printed page (every copy counts), postage,
  and $10 handling per order, sent Priority Mail to the court and every party listed.
"""
import secrets
import uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, require_roles, verified_user
from app.core.config import get_settings
from app.core.crypto import decrypt
from app.core.security import jitsi_token
from app.models.accounts import Notification, Role
from app.models.billing import Payment
from app.models.matters import UserDocument
from app.models.services import NotaryRequest, NotaryRule, PrintOrder
from app.services import storage
from app.services.audit import audit
from app.services.payments import get_provider

router = APIRouter(prefix="/services", tags=["services"])
STAFF = require_roles(Role.ADMIN, Role.NOTARY)
NY = ZoneInfo("America/New_York")


async def _charge(db: AsyncSession, cur: Current, purpose: str, cents: int) -> tuple[Payment, dict]:
    s = get_settings()
    provider = get_provider()
    ref = uuid.uuid4()
    result = await provider.create_checkout(
        ref=str(ref), tier_code=purpose, amount_cents=cents, recurring=False,
        email=decrypt(cur.user.email_encrypted).decode(),
        success_url=f"{s.app_base_url}/services?paid=1", cancel_url=f"{s.app_base_url}/services")
    pay = Payment(user_id=cur.id, purpose=purpose, amount_cents=cents, provider=provider.name,
                  provider_ref=result.provider_ref, status="pending")
    db.add(pay)
    await db.flush()
    return pay, {"redirect_url": result.redirect_url, "reference": result.provider_ref,
                 "test_mode": provider.name == "stub" and not s.is_production}


async def on_paid(db: AsyncSession, pay: Payment) -> None:
    """Called from billing when a service payment succeeds."""
    if pay.purpose == "notary":
        r = (await db.execute(select(NotaryRequest).where(NotaryRequest.payment_id == pay.id))).scalar_one_or_none()
        if r and r.status == "awaiting_payment":
            r.status = "requested"
            for staff in await _staff(db):
                db.add(Notification(user_id=staff, kind="notary", send_email=True, link="/services/staff",
                                    title="New remote notarization request"))
    elif pay.purpose == "print_mail":
        o = (await db.execute(select(PrintOrder).where(PrintOrder.payment_id == pay.id))).scalar_one_or_none()
        if o and o.status == "awaiting_payment":
            o.status = "paid"
            o.mail_on = mail_date(datetime.now(timezone.utc))
            for staff in await _staff(db):
                db.add(Notification(user_id=staff, kind="print_mail", send_email=True, link="/services/staff",
                                    title=f"Print and mail order to send {o.mail_on:%A %B %d}"))


async def _staff(db: AsyncSession) -> list[uuid.UUID]:
    from app.models.accounts import User
    return list((await db.execute(select(User.id).where(User.role.in_([Role.ADMIN, Role.NOTARY])))).scalars())


async def _my_docs(db: AsyncSession, cur: Current, ids: list[uuid.UUID]) -> list[UserDocument]:
    docs = []
    for i in ids:
        d = await db.get(UserDocument, i)
        if not d or d.user_id != cur.id or d.deleted_at:
            raise HTTPException(404, "Document not found in your folder")
        docs.append(d)
    return docs


# ---------------------------------------------------------------- notary

@router.get("/notary/rules")
async def notary_rules(db: AsyncSession = DB):
    rows = (await db.execute(select(NotaryRule).where(NotaryRule.approved.is_(True))
                             .order_by(NotaryRule.jurisdiction_code))).scalars().all()
    s = get_settings()
    return {"fee_cents_per_act": s.notary_fee_cents_per_act,
            "states": [{"code": r.jurisdiction_code, "available": r.available} for r in rows]}


@router.get("/notary/rules/{code}")
async def notary_rule(code: str, db: AsyncSession = DB):
    r = (await db.execute(select(NotaryRule).where(NotaryRule.jurisdiction_code == code.upper(),
                                                   NotaryRule.approved.is_(True)))).scalar_one_or_none()
    if not r:
        raise HTTPException(404, "Not yet available for this state")
    return {"code": r.jurisdiction_code, "available": r.available, "popup": r.popup_md,
            "citations": r.citations, "sources": r.sources, "verified_on": r.verified_on}


class NotaryIn(BaseModel):
    document_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)
    signer_state: str = Field(min_length=2, max_length=10)
    acts: int = Field(ge=1, le=50)
    preferred_times: str | None = Field(None, max_length=500)
    rules_confirmed: bool
    not_excluded_confirmed: bool


@router.post("/notary", status_code=201)
async def request_notary(body: NotaryIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rule = (await db.execute(select(NotaryRule).where(NotaryRule.jurisdiction_code == body.signer_state.upper(),
                                                      NotaryRule.approved.is_(True)))).scalar_one_or_none()
    if not rule or not rule.available:
        raise HTTPException(400, "Remote notarization is not yet offered for a signer located in that state.")
    if not (body.rules_confirmed and body.not_excluded_confirmed):
        raise HTTPException(400, "Read and confirm the rules first.")
    await _my_docs(db, cur, body.document_ids)
    fee = body.acts * get_settings().notary_fee_cents_per_act
    pay, checkout = await _charge(db, cur, "notary", fee)
    r = NotaryRequest(user_id=cur.id, document_ids=[str(i) for i in body.document_ids], signer_state=rule.jurisdiction_code,
                      acts=body.acts, fee_cents=fee, preferred_times=body.preferred_times, payment_id=pay.id)
    db.add(r)
    await audit(db, "notary.request", actor_type="user", actor_id=str(cur.id), target_type="notary_request", target_id=str(r.id))
    await db.commit()
    return {"id": str(r.id), "fee_cents": fee, **checkout}


@router.get("/notary/{req_id}/video")
async def notary_video(req_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    r = await db.get(NotaryRequest, req_id)
    if not r or r.status not in ("scheduled",) or not r.jitsi_room:
        raise HTTPException(404, "No call scheduled")
    is_notary = cur.user.role in (Role.ADMIN, Role.NOTARY)
    if r.user_id != cur.id and not is_notary:
        raise HTTPException(404, "Not found")
    st = get_settings()
    return {"url": f"{st.jitsi_public_url}/{r.jitsi_room}",
            "jwt": jitsi_token(r.jitsi_room, "Notary" if is_notary else cur.user.username, is_notary)}


class NotaryUpdate(BaseModel):
    action: str = Field(pattern="^(schedule|call_done|original_received|complete|refuse|cancel)$")
    scheduled_at: datetime | None = None
    note: str | None = Field(None, max_length=2000)


@router.post("/staff/notary/{req_id}")
async def staff_notary(req_id: uuid.UUID, body: NotaryUpdate, cur: Current = Depends(STAFF), db: AsyncSession = DB):
    r = await db.get(NotaryRequest, req_id)
    if not r:
        raise HTTPException(404, "Not found")
    now = datetime.now(timezone.utc)
    if body.action == "schedule":
        if not body.scheduled_at:
            raise HTTPException(400, "Pick a time.")
        r.status, r.scheduled_at, r.notary_user_id = "scheduled", body.scheduled_at, cur.id
        r.jitsi_room = r.jitsi_room or "cor-notary-" + secrets.token_hex(10)
        title = f"Notarization call scheduled for {body.scheduled_at.astimezone(NY):%A %B %d at %I:%M %p} Eastern"
    elif body.action == "call_done":
        r.status = "awaiting_original"
        title = "Call finished: mail the signed paper original to the notary (C.G.S. § 3-95b)"
    elif body.action == "original_received":
        r.original_received_at = now
        title = "Your signed original arrived; the notary is completing the certificate"
    elif body.action == "complete":
        r.status, r.completed_at = "completed", now
        title = "Notarization complete"
    else:
        r.status = "refused" if body.action == "refuse" else "cancelled"
        title = "Notarization " + ("refused" if body.action == "refuse" else "cancelled")
    if body.note:
        r.staff_note = body.note
    db.add(Notification(user_id=r.user_id, kind="notary", send_email=True, link="/services", title=title, body=body.note))
    await audit(db, f"notary.{body.action}", actor_type="user", actor_id=str(cur.id), target_type="notary_request", target_id=str(r.id))
    await db.commit()
    return {"status": r.status}


@router.get("/staff/notary/{req_id}/documents/{doc_id}")
async def staff_notary_file(req_id: uuid.UUID, doc_id: uuid.UUID, cur: Current = Depends(STAFF), db: AsyncSession = DB):
    """The notary opens only the documents the member put in this request (logged)."""
    from fastapi.responses import Response
    r = await db.get(NotaryRequest, req_id)
    if not r or str(doc_id) not in r.document_ids or r.status in ("completed", "refused", "cancelled", "awaiting_payment"):
        raise HTTPException(404, "Not found")
    d = await db.get(UserDocument, doc_id)
    _, key = await storage.folder_key_for(db, d.user_id)
    data = await storage.read_decrypted(d.storage_path, key)
    await audit(db, "notary.open_document", actor_type="user", actor_id=str(cur.id), target_type="user_document", target_id=str(d.id))
    await db.commit()
    return Response(data, media_type=d.mime_type, headers={"Content-Disposition": f'inline; filename="{d.filename}"'})


# ---------------------------------------------------------------- print and mail

def mail_date(paid_at: datetime) -> date:
    """Same day if paid before the cut-off on a weekday (Eastern), else the next weekday."""
    hh, mm = (int(x) for x in get_settings().print_same_day_cutoff.split(":"))
    local = paid_at.astimezone(NY)
    d = local.date()
    if local.time() >= time(hh, mm) or d.weekday() >= 5:
        d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


class Recipient(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    address: str = Field(min_length=10, max_length=500)
    role: str = Field(pattern="^(court|party|other)$")
    copies: int = Field(ge=1, le=3)


class PrintIn(BaseModel):
    document_ids: list[uuid.UUID] = Field(min_length=1, max_length=30)
    recipients: list[Recipient] = Field(min_length=1, max_length=20)


async def _count_pages(db: AsyncSession, docs: list[UserDocument]) -> int:
    import io
    from pypdf import PdfReader
    total = 0
    for d in docs:
        if d.mime_type != "application/pdf":
            total += 1                                  # a photo prints on one page
            continue
        _, key = await storage.folder_key_for(db, d.user_id)
        data = await storage.read_decrypted(d.storage_path, key)
        total += len(PdfReader(io.BytesIO(data)).pages)
    return total


def _quote(pages: int, recipients: list[Recipient]) -> dict:
    s = get_settings()
    copies = sum(r.copies for r in recipients)
    printed = pages * copies
    print_c = printed * s.print_cents_per_page
    postage = len(recipients) * s.postage_estimate_cents
    return {"pages_per_set": pages, "copies": copies, "printed_pages": printed, "print_cents": print_c,
            "handling_cents": s.print_handling_cents, "postage_estimate_cents": postage,
            "envelopes": len(recipients), "total_cents": print_c + s.print_handling_cents + postage,
            "mail_on": mail_date(datetime.now(timezone.utc)).isoformat(),
            "large": pages > 100}


@router.post("/print/quote")
async def print_quote(body: PrintIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    docs = await _my_docs(db, cur, body.document_ids)
    return _quote(await _count_pages(db, docs), body.recipients)


@router.post("/print", status_code=201)
async def print_order(body: PrintIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    docs = await _my_docs(db, cur, body.document_ids)
    q = _quote(await _count_pages(db, docs), body.recipients)
    pay, checkout = await _charge(db, cur, "print_mail", q["total_cents"])
    o = PrintOrder(user_id=cur.id, document_ids=[str(d.id) for d in docs], pages=q["pages_per_set"],
                   recipients=[r.model_dump() for r in body.recipients], printed_pages=q["printed_pages"],
                   print_cents=q["print_cents"], handling_cents=q["handling_cents"],
                   postage_estimate_cents=q["postage_estimate_cents"], total_cents=q["total_cents"],
                   mail_on=date.fromisoformat(q["mail_on"]), payment_id=pay.id)
    db.add(o)
    await audit(db, "print.order", actor_type="user", actor_id=str(cur.id), target_type="print_order", target_id=str(o.id))
    await db.commit()
    return {"id": str(o.id), **q, **checkout}


class PrintUpdate(BaseModel):
    action: str = Field(pattern="^(printing|mailed|cancel)$")
    postage_actual_cents: int | None = Field(None, ge=0)
    tracking: list[dict] = []
    note: str | None = Field(None, max_length=2000)


@router.get("/staff/print/{order_id}/documents/{doc_id}")
async def staff_print_file(order_id: uuid.UUID, doc_id: uuid.UUID, cur: Current = Depends(STAFF), db: AsyncSession = DB):
    """Staff open only the documents the member put in this order (logged)."""
    from fastapi.responses import Response
    o = await db.get(PrintOrder, order_id)
    if not o or str(doc_id) not in o.document_ids or o.status not in ("paid", "printing"):
        raise HTTPException(404, "Not found")
    d = await db.get(UserDocument, doc_id)
    _, key = await storage.folder_key_for(db, d.user_id)
    data = await storage.read_decrypted(d.storage_path, key)
    await audit(db, "print.open_document", actor_type="user", actor_id=str(cur.id), target_type="user_document", target_id=str(d.id))
    await db.commit()
    return Response(data, media_type=d.mime_type, headers={"Content-Disposition": f'inline; filename="{d.filename}"'})


@router.post("/staff/print/{order_id}")
async def staff_print(order_id: uuid.UUID, body: PrintUpdate, cur: Current = Depends(STAFF), db: AsyncSession = DB):
    o = await db.get(PrintOrder, order_id)
    if not o:
        raise HTTPException(404, "Not found")
    if body.action == "mailed":
        o.status, o.mailed_at, o.tracking = "mailed", datetime.now(timezone.utc), body.tracking
        o.postage_actual_cents = body.postage_actual_cents
        title = "Your papers were mailed by Priority Mail"
    else:
        o.status = "printing" if body.action == "printing" else "cancelled"
        title = "Your print order is being printed" if body.action == "printing" else "Your print order was cancelled"
    if body.note:
        o.staff_note = body.note
    db.add(Notification(user_id=o.user_id, kind="print_mail", send_email=True, link="/services", title=title,
                        body="\n".join(f"{t.get('recipient')}: {t.get('number')}" for t in body.tracking) or body.note))
    await audit(db, f"print.{body.action}", actor_type="user", actor_id=str(cur.id), target_type="print_order", target_id=str(o.id))
    await db.commit()
    return {"status": o.status}


# ---------------------------------------------------------------- lists

@router.get("/mine")
async def mine(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    n = (await db.execute(select(NotaryRequest).where(NotaryRequest.user_id == cur.id)
                          .order_by(NotaryRequest.created_at.desc()))).scalars().all()
    p = (await db.execute(select(PrintOrder).where(PrintOrder.user_id == cur.id)
                          .order_by(PrintOrder.created_at.desc()))).scalars().all()
    return {"notary": [{"id": str(r.id), "status": r.status, "state": r.signer_state, "acts": r.acts,
                        "fee_cents": r.fee_cents, "scheduled_at": r.scheduled_at, "note": r.staff_note} for r in n],
            "print": [{"id": str(o.id), "status": o.status, "printed_pages": o.printed_pages, "total_cents": o.total_cents,
                       "mail_on": o.mail_on, "tracking": o.tracking, "recipients": [r["name"] for r in o.recipients]} for o in p]}


@router.get("/staff/queue")
async def staff_queue(cur: Current = Depends(STAFF), db: AsyncSession = DB):
    n = (await db.execute(select(NotaryRequest).where(NotaryRequest.status.in_(
        ["requested", "scheduled", "awaiting_original"])).order_by(NotaryRequest.created_at))).scalars().all()
    p = (await db.execute(select(PrintOrder).where(PrintOrder.status.in_(["paid", "printing"]))
                          .order_by(PrintOrder.mail_on, PrintOrder.created_at))).scalars().all()
    return {"notary": [{"id": str(r.id), "status": r.status, "state": r.signer_state, "acts": r.acts,
                        "preferred_times": r.preferred_times, "scheduled_at": r.scheduled_at,
                        "documents": r.document_ids} for r in n],
            "print": [{"id": str(o.id), "status": o.status, "mail_on": o.mail_on, "pages": o.pages,
                       "printed_pages": o.printed_pages, "recipients": o.recipients, "documents": o.document_ids,
                       "postage_estimate_cents": o.postage_estimate_cents} for o in p]}
