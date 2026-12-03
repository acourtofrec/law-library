"""Matters: intake, checklist, chunked uploads, GRAM's options, documents, deadlines,
attorney referrals.

Flow (site map D1-D9): intake -> checklist (have / can get / need) -> uploads ->
GRAM evaluates when uploads are complete -> options list (affidavits first) ->
the first tap on an option's box opens P3 unless the plan includes
administrative services -> produced documents appear in the folder.
Every activity moves the 90-day deletion date forward (2026-11-06).
"""
import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, paywall, verified_user
from app.core.config import get_settings
from app.core.crypto import decrypt, encrypt
from app.models.accounts import RequestLog
from app.models.billing import PaywallEvent
from app.models.library import DeadlineRule
from app.models.matters import (
    AgentJob, AgentName, AttorneyReferral, ChecklistItem, ChecklistState, Deadline, DocStage, Intake,
    Matter, MatterOption, MatterStatus, UploadSession, UserDocument,
)
from app.services import deadlines as deadline_svc
from app.services import storage
from app.services.audit import audit, notify_gram
from app.services.entitlements import get_entitlements

router = APIRouter(tags=["matters"])
TOOL_NOTICE = ("Tool-created document. Verify every citation yourself and confirm it applies to your facts "
               "before filing (AG1 Section 3).")


def touch(m: Matter) -> None:
    now = datetime.now(timezone.utc)
    m.last_activity_at = now
    m.purge_after = now + timedelta(days=get_settings().folder_retention_days)
    m.retention_warning_sent_at = None


async def own_matter(db: AsyncSession, cur: Current, matter_id: uuid.UUID) -> Matter:
    m = await db.get(Matter, matter_id)
    if not m or m.user_id != cur.id or m.status == MatterStatus.PURGED:
        raise HTTPException(404, "Not found")
    return m


class IntakeIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    jurisdiction_code: str | None = None
    court_id: uuid.UUID | None = None
    stage: str | None = None
    answers: dict


@router.post("/matters", status_code=201)
async def create_matter(body: IntakeIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    from app.models.library import Jurisdiction
    jid = None
    if body.jurisdiction_code:
        j = (await db.execute(select(Jurisdiction).where(Jurisdiction.code == body.jurisdiction_code.upper()))).scalar_one_or_none()
        jid = j.id if j else None
    m = Matter(user_id=cur.id, title=body.title, jurisdiction_id=jid, court_id=body.court_id, stage=body.stage,
               status=MatterStatus.CHECKLIST, current_agent=AgentName.INTAKE.value)
    touch(m)
    db.add(m)
    await db.flush()
    now = datetime.now(timezone.utc)
    db.add(Intake(matter_id=m.id, answers_encrypted=encrypt(__import__("json").dumps(body.answers)), submitted_at=now))
    db.add(RequestLog(user_id=cur.id, title=body.title[:200], requested_on=now.date()))  # titles and dates only
    db.add(AgentJob(matter_id=m.id, agent=AgentName.INTAKE, kind="intake", payload={"matter_id": str(m.id)}))
    await notify_gram(db, "intake.submitted", {"matter_id": str(m.id)})
    await db.commit()
    return {"id": str(m.id), "status": m.status.value}


@router.get("/matters")
async def list_matters(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(Matter).where(Matter.user_id == cur.id, Matter.status != MatterStatus.PURGED)
                             .order_by(Matter.updated_at.desc()))).scalars().all()
    return [{"id": str(m.id), "title": m.title, "status": m.status.value, "stage": m.stage,
             "delete_after": m.purge_after} for m in rows]


@router.get("/matters/{matter_id}")
async def get_matter(matter_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    m = await own_matter(db, cur, matter_id)
    items = (await db.execute(select(ChecklistItem).where(ChecklistItem.matter_id == m.id)
                              .order_by(ChecklistItem.position))).scalars().all()
    docs = (await db.execute(select(UserDocument).where(UserDocument.matter_id == m.id,
                                                        UserDocument.deleted_at.is_(None)))).scalars().all()
    return {
        "id": str(m.id), "title": m.title, "status": m.status.value, "stage": m.stage, "delete_after": m.purge_after,
        "checklist": [{"id": str(i.id), "name": i.name, "rule": i.rule_citation, "where": i.where_to_get,
                       "state": i.state.value} for i in items],
        "documents": [{"id": str(d.id), "filename": d.filename, "origin": d.origin, "stage": d.stage.value,
                       "size": d.size_bytes, "tool_created": d.tool_created, "ocr": d.ocr_status,
                       "notice": TOOL_NOTICE if d.tool_created else None} for d in docs],
    }


class ChecklistPatch(BaseModel):
    state: ChecklistState


@router.patch("/matters/{matter_id}/checklist/{item_id}")
async def mark_item(matter_id: uuid.UUID, item_id: uuid.UUID, body: ChecklistPatch,
                    cur: Current = Depends(verified_user), db: AsyncSession = DB):
    m = await own_matter(db, cur, matter_id)
    item = await db.get(ChecklistItem, item_id)
    if not item or item.matter_id != m.id:
        raise HTTPException(404, "Not found")
    item.state = body.state
    touch(m)
    await db.commit()
    return {"ok": True}


# ---------------- chunked, resumable uploads ----------------
class UploadInit(BaseModel):
    matter_id: uuid.UUID | None = None
    filename: str = Field(min_length=1, max_length=300)
    total_bytes: int = Field(gt=0)


@router.post("/documents/upload")
async def upload_init(body: UploadInit, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    s = get_settings()
    if body.total_bytes > s.max_upload_bytes:
        raise HTTPException(413, f"Files up to {s.max_upload_bytes // (1024 * 1024)} MB.")
    if body.matter_id:
        await own_matter(db, cur, body.matter_id)
    up = UploadSession(user_id=cur.id, matter_id=body.matter_id, filename=body.filename,
                       total_bytes=body.total_bytes, chunk_bytes=s.upload_chunk_bytes,
                       expires_at=datetime.now(timezone.utc) + timedelta(days=2))
    db.add(up)
    await db.commit()
    return {"upload_id": str(up.id), "chunk_bytes": up.chunk_bytes, "received_bytes": 0}


@router.get("/documents/upload/{upload_id}")
async def upload_status(upload_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    up = await db.get(UploadSession, upload_id)
    if not up or up.user_id != cur.id:
        raise HTTPException(404, "Not found")
    return {"received_bytes": up.received_bytes, "total_bytes": up.total_bytes, "status": up.status}


@router.put("/documents/upload/{upload_id}")
async def upload_chunk(upload_id: uuid.UUID, offset: int, request: Request,
                       cur: Current = Depends(verified_user), db: AsyncSession = DB):
    up = await db.get(UploadSession, upload_id)
    if not up or up.user_id != cur.id or up.status != "open":
        raise HTTPException(404, "Not found")
    if offset != up.received_bytes:
        raise HTTPException(409, {"message": "Resume from the server's position.", "received_bytes": up.received_bytes})
    data = await request.body()
    if not data or len(data) > up.chunk_bytes or up.received_bytes + len(data) > up.total_bytes:
        raise HTTPException(400, "Bad chunk size")
    path = storage.part_path(up.id)
    import asyncio

    def _append():
        with open(path, "ab") as f:
            f.write(data)
    await asyncio.to_thread(_append)
    up.received_bytes += len(data)
    await db.commit()
    return {"received_bytes": up.received_bytes}


@router.post("/documents/upload/{upload_id}/complete")
async def upload_complete(upload_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    up = await db.get(UploadSession, upload_id)
    if not up or up.user_id != cur.id or up.status != "open":
        raise HTTPException(404, "Not found")
    if up.received_bytes != up.total_bytes:
        raise HTTPException(409, {"message": "Upload incomplete", "received_bytes": up.received_bytes})
    import asyncio
    path = storage.part_path(up.id)
    data = await asyncio.to_thread(path.read_bytes)
    fk, key = await storage.folder_key_for(db, cur.id)
    doc_id = uuid.uuid4()
    rel, digest = await storage.write_encrypted(cur.id, doc_id, data, key)
    await asyncio.to_thread(lambda: path.unlink(missing_ok=True))
    mime = ("application/pdf" if data[:4] == b"%PDF" else "image/jpeg" if data[:3] == b"\xff\xd8\xff"
            else "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "application/octet-stream")
    doc = UserDocument(id=doc_id, user_id=cur.id, matter_id=up.matter_id, origin="upload", filename=up.filename,
                       storage_path=rel, mime_type=mime, size_bytes=len(data), sha256=digest)
    db.add(doc)
    up.status = "complete"
    if up.matter_id:
        m = await db.get(Matter, up.matter_id)
        touch(m)
        if m.status == MatterStatus.CHECKLIST:
            m.status = MatterStatus.UPLOADS
    await db.commit()
    return {"document_id": str(doc_id), "sha256": digest}


@router.get("/documents/{doc_id}/download")
async def download(doc_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    d = await db.get(UserDocument, doc_id)
    if not d or d.user_id != cur.id or d.deleted_at:
        raise HTTPException(404, "Not found")
    _, key = await storage.folder_key_for(db, cur.id)
    data = await storage.read_decrypted(d.storage_path, key)
    await db.commit()
    return Response(data, media_type=d.mime_type,
                    headers={"Content-Disposition": f'attachment; filename="{d.filename}"'})


@router.delete("/documents/{doc_id}")
async def delete_doc(doc_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    d = await db.get(UserDocument, doc_id)
    if not d or d.user_id != cur.id:
        raise HTTPException(404, "Not found")
    await storage.delete_user_file(d.storage_path)
    d.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    return {"deleted": True}


# ---------------- evaluation and options ----------------
@router.post("/matters/{matter_id}/evaluate")
async def evaluate(matter_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    m = await own_matter(db, cur, matter_id)
    m.status = MatterStatus.EVALUATING
    touch(m)
    db.add(AgentJob(matter_id=m.id, agent=AgentName.INTAKE, kind="evaluate", payload={"matter_id": str(m.id)}))
    await notify_gram(db, "matter.evaluate", {"matter_id": str(m.id)})
    await db.commit()
    return {"status": m.status.value}


@router.get("/matters/{matter_id}/options")
async def options(matter_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    m = await own_matter(db, cur, matter_id)
    rows = (await db.execute(select(MatterOption).where(MatterOption.matter_id == m.id)
                             .order_by(MatterOption.position))).scalars().all()
    return [{"id": str(o.id), "group": o.group, "title": o.title, "rule": o.rule_citation,
             "recommended": o.recommended, "reason": o.recommended_reason, "selected": bool(o.selected_at)} for o in rows]


@router.post("/matters/{matter_id}/options/{option_id}/select")
async def select_option(matter_id: uuid.UUID, option_id: uuid.UUID, cur: Current = Depends(verified_user),
                        db: AsyncSession = DB):
    m = await own_matter(db, cur, matter_id)
    opt = await db.get(MatterOption, option_id)
    if not opt or opt.matter_id != m.id:
        raise HTTPException(404, "Not found")
    ent = await get_entitlements(db, cur.user)
    if not ent.admin_services:
        db.add(PaywallEvent(user_id=cur.id, point="P3", context={"matter_id": str(m.id), "option": opt.code}))
        await db.commit()
        raise paywall("P3", "Producing documents is part of Full administrative services.")
    opt.selected_at = datetime.now(timezone.utc)
    m.status = MatterStatus.PRODUCING
    m.current_agent = AgentName.DRAFTING.value
    touch(m)
    db.add(AgentJob(matter_id=m.id, agent=AgentName.DRAFTING, kind="produce",
                    payload={"matter_id": str(m.id), "option_id": str(opt.id), "code": opt.code}))
    await notify_gram(db, "option.selected", {"matter_id": str(m.id), "option_id": str(opt.id)})
    await db.commit()
    return {"status": m.status.value}


# ---------------- deadlines ----------------
class DeadlineIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due_on: date
    matter_id: uuid.UUID | None = None
    trigger_date: date | None = None
    deadline_rule_id: uuid.UUID | None = None
    reminders: list[int] = [7, 1]


@router.post("/deadlines", status_code=201)
async def add_deadline(body: DeadlineIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    if body.matter_id:
        await own_matter(db, cur, body.matter_id)
    rule = await db.get(DeadlineRule, body.deadline_rule_id) if body.deadline_rule_id else None
    conflict, note = deadline_svc.check(rule, body.trigger_date, body.due_on)
    d = Deadline(user_id=cur.id, matter_id=body.matter_id, title=body.title, due_on=body.due_on,
                 trigger_date=body.trigger_date, deadline_rule_id=rule.id if rule else None,
                 conflict_detected=conflict, conflict_note=note, reminders=body.reminders)
    db.add(d)
    await db.commit()
    return {"id": str(d.id), "conflict": conflict, "note": note}


@router.get("/deadlines")
async def list_deadlines(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(Deadline).where(Deadline.user_id == cur.id, Deadline.completed_at.is_(None))
                             .order_by(Deadline.due_on))).scalars().all()
    return [{"id": str(d.id), "title": d.title, "due_on": d.due_on, "conflict": d.conflict_detected,
             "note": d.conflict_note} for d in rows]


@router.get("/deadline-rules")
async def rules(jurisdiction: str, db: AsyncSession = DB):
    from app.models.library import Jurisdiction
    rows = (await db.execute(select(DeadlineRule).join(Jurisdiction, Jurisdiction.id == DeadlineRule.jurisdiction_id)
                             .where(Jurisdiction.code == jurisdiction.upper()))).scalars().all()
    return [{"id": str(r.id), "citation": r.rule_citation, "trigger": r.trigger_event, "days": r.days,
             "day_type": r.day_type} for r in rows]


# ---------------- attorney referral ----------------
class ReferralIn(BaseModel):
    matter_id: uuid.UUID | None = None
    area: str = Field(pattern="^(civil_rights|constitutional)$")
    notes: str | None = Field(None, max_length=4000)


@router.post("/referrals", status_code=201)
async def referral(body: ReferralIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    if body.matter_id:
        await own_matter(db, cur, body.matter_id)
    r = AttorneyReferral(user_id=cur.id, matter_id=body.matter_id, area=body.area, notes=body.notes)
    db.add(r)
    await db.flush()
    db.add(AgentJob(matter_id=body.matter_id, agent=AgentName.COURIER, kind="attorney_briefing",
                    payload={"referral_id": str(r.id)}))
    await notify_gram(db, "referral.requested", {"referral_id": str(r.id)})
    await db.commit()
    return {"id": str(r.id), "status": r.status}
