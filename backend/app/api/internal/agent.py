"""Internal agent API for GRAM's agents (intake, drafting, courier, adversary).

Reachable only on the cluster network with Bearer AGENT_MASTER_KEY; never
routed through the public website. Folder access: an agent unlocks one
matter's folder for a stated purpose; every unlock is logged; the key passes
with the matter on hand-offs (2026-11-29).
"""
import base64
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, require_agent
from app.core.config import get_settings
from app.core.crypto import decrypt
from app.models.accounts import Notification, Role, User
from app.models.library import Citation, LibraryDocument
from app.models.matters import (
    AgentJob, AgentName, ChecklistItem, DocStage, Intake, KeyUnlockEvent, Matter, MatterOption, MatterStatus,
    UserDocument,
)
from app.models.publishing import AUTO_PUBLISH_KINDS, PublishedRecord, PublishStatus
from app.services import storage
from app.services.audit import audit, notify_gram
from app.services.messaging_out import send_email

router = APIRouter(prefix="/internal/agent", tags=["internal agent"])
AGENT = Depends(require_agent)


@router.get("/healthz")
async def healthz(agent: str = AGENT):
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(agent: str = AGENT, db: AsyncSession = DB):
    await db.execute(text("SELECT 1"))
    return {"status": "ready"}


@router.get("/jobs")
async def jobs(agent_name: AgentName | None = None, agent: str = AGENT, db: AsyncSession = DB):
    q = select(AgentJob).where(AgentJob.status == "queued")
    if agent_name:
        q = q.where(AgentJob.agent == agent_name)
    rows = (await db.execute(q.order_by(AgentJob.created_at).limit(50))).scalars()
    return [{"id": str(j.id), "agent": j.agent.value, "kind": j.kind, "matter_id": str(j.matter_id) if j.matter_id else None,
             "payload": j.payload, "attempts": j.attempts} for j in rows]


@router.get("/intake-queue")
async def intake_queue(agent: str = AGENT, db: AsyncSession = DB):
    rows = (await db.execute(select(Intake).where(Intake.submitted_at.is_not(None), Intake.picked_up_at.is_(None))
                             .order_by(Intake.submitted_at).limit(50))).scalars()
    return [{"intake_id": str(i.id), "matter_id": str(i.matter_id), "submitted_at": i.submitted_at} for i in rows]


class UnlockIn(BaseModel):
    agent: AgentName
    purpose: str = Field(min_length=3, max_length=200)


@router.post("/matters/{matter_id}/unlock")
async def unlock(matter_id: uuid.UUID, body: UnlockIn, agent: str = AGENT, db: AsyncSession = DB):
    """Opens one matter's folder for one agent; returns intake answers and the file list."""
    m = await db.get(Matter, matter_id)
    if not m or m.status == MatterStatus.PURGED:
        raise HTTPException(404, "Not found")
    if m.current_agent and m.current_agent != body.agent.value:
        raise HTTPException(409, f"Matter is held by the {m.current_agent} agent; hand it off first.")
    fk, _ = await storage.folder_key_for(db, m.user_id)
    ev = KeyUnlockEvent(folder_key_id=fk.id, matter_id=m.id, agent=body.agent.value, purpose=body.purpose)
    db.add(ev)
    m.current_agent = body.agent.value
    intake = (await db.execute(select(Intake).where(Intake.matter_id == m.id))).scalar_one_or_none()
    if intake and intake.picked_up_at is None:
        intake.picked_up_at = datetime.now(timezone.utc)
    docs = (await db.execute(select(UserDocument).where(UserDocument.matter_id == m.id,
                                                        UserDocument.deleted_at.is_(None)))).scalars().all()
    await db.commit()
    return {
        "unlock_id": str(ev.id), "matter": {"id": str(m.id), "title": m.title, "stage": m.stage,
                                            "control_level": m.user_control_level},
        "intake": json.loads(decrypt(intake.answers_encrypted)) if intake else None,
        "documents": [{"id": str(d.id), "filename": d.filename, "origin": d.origin, "size": d.size_bytes} for d in docs],
    }


async def _open_unlock(db: AsyncSession, unlock_id: uuid.UUID, matter_id: uuid.UUID) -> KeyUnlockEvent:
    ev = await db.get(KeyUnlockEvent, unlock_id)
    if not ev or ev.matter_id != matter_id or ev.relocked_at or ev.handed_off_to:
        raise HTTPException(403, "Unlock the matter first.")
    return ev


@router.get("/matters/{matter_id}/documents/{doc_id}")
async def get_document(matter_id: uuid.UUID, doc_id: uuid.UUID, unlock_id: uuid.UUID,
                       agent: str = AGENT, db: AsyncSession = DB):
    await _open_unlock(db, unlock_id, matter_id)
    d = await db.get(UserDocument, doc_id)
    if not d or d.matter_id != matter_id:
        raise HTTPException(404, "Not found")
    _, key = await storage.folder_key_for(db, d.user_id)
    data = await storage.read_decrypted(d.storage_path, key)
    if d.stage == DocStage.SUBMITTED:
        d.stage = DocStage.AGENT_REVIEW
    await db.commit()
    return Response(data, media_type=d.mime_type)


@router.get("/matters/{matter_id}/documents/{doc_id}/text")
async def get_document_text(matter_id: uuid.UUID, doc_id: uuid.UUID, unlock_id: uuid.UUID,
                            agent: str = AGENT, db: AsyncSession = DB):
    """The OCR text of a scan or photo (or the PDF's own text layer)."""
    await _open_unlock(db, unlock_id, matter_id)
    d = await db.get(UserDocument, doc_id)
    if not d or d.matter_id != matter_id:
        raise HTTPException(404, "Not found")
    if not d.ocr_text_path:
        return {"status": d.ocr_status, "text": None}
    _, key = await storage.folder_key_for(db, d.user_id)
    return {"status": d.ocr_status, "text": (await storage.read_decrypted(d.ocr_text_path, key)).decode("utf8", "replace")}


class HandoffIn(BaseModel):
    unlock_id: uuid.UUID
    to_agent: AgentName
    reason: str = Field(min_length=3, max_length=300)


@router.post("/matters/{matter_id}/handoff")
async def handoff(matter_id: uuid.UUID, body: HandoffIn, agent: str = AGENT, db: AsyncSession = DB):
    """Reworks and bot failures: the key passes with the matter, logged."""
    ev = await _open_unlock(db, body.unlock_id, matter_id)
    ev.handed_off_to, ev.relocked_at = body.to_agent.value, datetime.now(timezone.utc)
    m = await db.get(Matter, matter_id)
    m.current_agent = body.to_agent.value
    db.add(AgentJob(matter_id=m.id, agent=body.to_agent, kind="handoff",
                    payload={"from": ev.agent, "reason": body.reason}))
    await db.commit()
    return {"held_by": m.current_agent}


@router.post("/matters/{matter_id}/relock")
async def relock(matter_id: uuid.UUID, unlock_id: uuid.UUID, agent: str = AGENT, db: AsyncSession = DB):
    ev = await _open_unlock(db, unlock_id, matter_id)
    ev.relocked_at = datetime.now(timezone.utc)
    await db.commit()
    return {"relocked": True}


class ChecklistOut(BaseModel):
    name: str
    rule_citation: str | None = None
    where_to_get: str | None = None


class OptionOut(BaseModel):
    group: str
    code: str
    title: str
    rule_citation: str | None = None
    recommended: bool = False
    recommended_reason: str | None = None


class ProducedDoc(BaseModel):
    filename: str
    content_base64: str
    mime_type: str = "application/pdf"


class FulfillIn(BaseModel):
    unlock_id: uuid.UUID
    checklist: list[ChecklistOut] | None = None
    options: list[OptionOut] | None = None
    documents: list[ProducedDoc] | None = None
    job_id: uuid.UUID | None = None
    message_to_user: str | None = Field(None, max_length=2000)


@router.post("/matters/{matter_id}/fulfill")
async def fulfill(matter_id: uuid.UUID, body: FulfillIn, agent: str = AGENT, db: AsyncSession = DB):
    """Agents deliver checklist items, the options list, or produced documents."""
    await _open_unlock(db, body.unlock_id, matter_id)
    m = await db.get(Matter, matter_id)
    if body.checklist is not None:
        for i, c in enumerate(body.checklist):
            db.add(ChecklistItem(matter_id=m.id, name=c.name, rule_citation=c.rule_citation,
                                 where_to_get=c.where_to_get, position=i))
    if body.options is not None:
        # Affidavits first, then grouped by kind (site map D7)
        ordered = sorted(body.options, key=lambda o: (0 if "affidavit" in o.group.lower() else 1, o.group))
        for i, o in enumerate(ordered):
            db.add(MatterOption(matter_id=m.id, group=o.group, code=o.code, title=o.title,
                                rule_citation=o.rule_citation, recommended=o.recommended,
                                recommended_reason=o.recommended_reason, position=i))
        m.status = MatterStatus.OPTIONS_READY
    if body.documents:
        _, key = await storage.folder_key_for(db, m.user_id)
        for d in body.documents:
            data = base64.b64decode(d.content_base64)
            doc_id = uuid.uuid4()
            rel, digest = await storage.write_encrypted(m.user_id, doc_id, data, key)
            db.add(UserDocument(id=doc_id, user_id=m.user_id, matter_id=m.id, origin="produced",
                                filename=d.filename, storage_path=rel, mime_type=d.mime_type,
                                size_bytes=len(data), sha256=digest, stage=DocStage.READY, tool_created=True))
        m.status = MatterStatus.READY
    if body.job_id:
        job = await db.get(AgentJob, body.job_id)
        if job:
            job.status = "done"
    if body.message_to_user or body.options is not None or body.documents:
        db.add(Notification(user_id=m.user_id, kind="matter_update", title=f"Update: {m.title[:80]}",
                            body=body.message_to_user, link=f"/matters/{m.id}", send_email=True))
    await db.commit()
    return {"status": m.status.value}


class JobUpdate(BaseModel):
    status: str = Field(pattern="^(running|done|failed)$")
    result: dict | None = None


@router.post("/jobs/{job_id}")
async def update_job(job_id: uuid.UUID, body: JobUpdate, agent: str = AGENT, db: AsyncSession = DB):
    job = await db.get(AgentJob, job_id)
    if not job:
        raise HTTPException(404, "Not found")
    job.status, job.result = body.status, body.result
    job.attempts += 1 if body.status == "running" else 0
    await db.commit()
    return {"ok": True}


class PublishIn(BaseModel):
    kind: str = Field(pattern="^(notice|article|fee_schedule|new_case_banner|case_counter|landmark|banner)$")
    slug: str = Field(min_length=3, max_length=200)
    title: str = Field(min_length=1, max_length=300)
    body: str
    language: str = "en"
    jurisdiction_code: str | None = None
    data: dict = {}
    source_citation: str | None = None


@router.post("/publish", status_code=201)
async def publish(body: PublishIn, agent: str = AGENT, db: AsyncSession = DB):
    """Split rule: case counter and new-case banners from an official source go live now;
    everything else waits for the administrator, who is alerted at once and every 3 hours."""
    now = datetime.now(timezone.utc)
    auto = body.kind in AUTO_PUBLISH_KINDS and bool(body.source_citation)
    rec = (await db.execute(select(PublishedRecord).where(PublishedRecord.slug == body.slug))).scalar_one_or_none()
    if rec is None:
        rec = PublishedRecord(slug=body.slug)
        db.add(rec)
    rec.kind, rec.title, rec.body, rec.language = body.kind, body.title, body.body, body.language
    rec.jurisdiction_code, rec.data, rec.source_citation = body.jurisdiction_code, body.data, body.source_citation
    rec.created_by_agent, rec.auto_publish = agent, auto
    if auto:
        rec.status, rec.published_at = PublishStatus.PUBLISHED, now
    else:
        rec.status, rec.first_alert_at, rec.last_alert_at, rec.alert_count = PublishStatus.PENDING_APPROVAL, now, now, 1
        admins = (await db.execute(select(User.id).where(User.role == Role.ADMIN))).scalars().all()
        for uid in admins:
            db.add(Notification(user_id=uid, kind="publish_approval", title=f"Approval needed: {body.title[:120]}",
                                link="/admin/publish-queue", send_email=True, send_sms=True))
        await notify_gram(db, "publish.pending", {"slug": body.slug, "kind": body.kind})
    await audit(db, "agent.publish", actor_type="agent", actor_id=agent, target_id=body.slug, auto=auto)
    await db.commit()
    if not auto and get_settings().admin_alert_email:
        await send_email(get_settings().admin_alert_email, "Approval needed on the site",
                         f"{body.kind}: {body.title}\nOpen the admin publish queue to approve or reject.")
    return {"status": rec.status.value}


class LibraryUpsert(BaseModel):
    catalog_id: str
    kind: str
    title: str
    jurisdiction_code: str | None = None
    decision_date: str | None = None
    standard_citation: str | None = None
    parallel_citations: list[str] = []
    summary: str | None = None
    summary_source_note: str | None = None
    full_text: str | None = None
    status: str | None = None
    status_source_citation: str | None = None
    cites: list[str] = []
    is_landmark: bool | None = None
    audio_url: str | None = None
    version_group: str | None = None
    edition_label: str | None = None
    author_judge_catalog_id: str | None = None


@router.post("/library/documents")
async def upsert_library(body: LibraryUpsert, agent: str = AGENT, db: AsyncSession = DB):
    """Library import from the catalog (WS-001..WS-006). Idempotent on catalog_id."""
    from datetime import date as _date
    from app.models.library import DocKind, Jurisdiction, LegalStatus
    d = (await db.execute(select(LibraryDocument).where(LibraryDocument.catalog_id == body.catalog_id))).scalar_one_or_none()
    if d is None:
        d = LibraryDocument(catalog_id=body.catalog_id)
        db.add(d)
    d.kind, d.title = DocKind(body.kind), body.title
    if body.jurisdiction_code:
        j = (await db.execute(select(Jurisdiction).where(Jurisdiction.code == body.jurisdiction_code.upper()))).scalar_one_or_none()
        d.jurisdiction_id = j.id if j else None
    d.decision_date = _date.fromisoformat(body.decision_date) if body.decision_date else None
    d.standard_citation, d.parallel_citations = body.standard_citation, body.parallel_citations
    d.summary, d.summary_source_note, d.full_text = body.summary, body.summary_source_note, body.full_text
    if body.status:
        d.status, d.status_source_citation = LegalStatus(body.status), body.status_source_citation
        d.status_checked_at = datetime.now(timezone.utc)
    if body.is_landmark is not None:
        d.is_landmark = body.is_landmark
    if body.audio_url is not None:
        d.audio_url = body.audio_url or None
    if body.version_group is not None:
        d.version_group, d.edition_label = body.version_group or None, body.edition_label
    if body.author_judge_catalog_id:
        from app.models.research import Judge
        d.author_judge_id = (await db.execute(select(Judge.id).where(
            Judge.catalog_id == body.author_judge_catalog_id))).scalar()
    await db.flush()
    if body.cites:
        from sqlalchemy import delete
        await db.execute(delete(Citation).where(Citation.citing_document_id == d.id))
        for c in body.cites:
            target = (await db.execute(select(LibraryDocument.id).where(LibraryDocument.standard_citation == c))).scalar()
            db.add(Citation(citing_document_id=d.id, cited_document_id=target, cited_text=c, normalized=c))
    await db.commit()
    return {"id": str(d.id)}


# ---------------------------------------------------------------- reference directory (WS-010)

class ResourceUpsert(BaseModel):
    category: str = Field(pattern="^(statutes|rules|local_rules|efiling|courts|fee_waiver|forms|jury_instructions|citation|founding|foia|oral_argument|news|process_servers)$")
    jurisdiction_code: str | None = Field(None, max_length=10)
    title: str = Field(max_length=300)
    url: str | None = Field(None, max_length=1000)
    address: str | None = Field(None, max_length=500)
    phone: str | None = Field(None, max_length=40)
    notes: str | None = None
    sort: int = 100
    active: bool = True


@router.post("/resources")
async def upsert_resource(body: ResourceUpsert, agent: str = AGENT, db: AsyncSession = DB):
    """Idempotent on (category, jurisdiction, title). Marks the link checked now."""
    from app.models.library import ResourceLink
    code = body.jurisdiction_code.upper() if body.jurisdiction_code else None
    r = (await db.execute(select(ResourceLink).where(
        ResourceLink.category == body.category, ResourceLink.title == body.title,
        ResourceLink.jurisdiction_code.is_(None) if code is None else ResourceLink.jurisdiction_code == code,
    ))).scalar_one_or_none()
    if r is None:
        r = ResourceLink(category=body.category, jurisdiction_code=code, title=body.title)
        db.add(r)
    r.url, r.address, r.phone, r.notes = body.url, body.address, body.phone, body.notes
    r.sort, r.active, r.verified_at = body.sort, body.active, datetime.now(timezone.utc)
    await db.commit()
    return {"id": str(r.id)}


# ---------------------------------------------------------------- Chat Now / GRAM messages

@router.get("/messages/pending")
async def pending_messages(agent: str = AGENT, db: AsyncSession = DB):
    """Chat Now and member-to-GRAM threads whose latest message is from the member."""
    from app.models.messaging import Message, MessageThread
    threads = (await db.execute(select(MessageThread).where(MessageThread.kind.in_(["gram", "chat_now"]))
                                .order_by(MessageThread.last_message_at.desc().nulls_last()).limit(200))).scalars().all()
    out = []
    for t in threads:
        last = (await db.execute(select(Message).where(Message.thread_id == t.id)
                                 .order_by(Message.created_at.desc()).limit(1))).scalar_one_or_none()
        if last and last.sender_kind == "user":
            out.append({"thread_id": str(t.id), "kind": t.kind, "subject": t.subject,
                        "message": decrypt(last.body_encrypted).decode(), "at": last.created_at})
    return out


class AgentReply(BaseModel):
    body: str = Field(min_length=1, max_length=20000)


@router.post("/messages/{thread_id}/reply", status_code=201)
async def agent_reply(thread_id: uuid.UUID, body: AgentReply, agent: str = AGENT, db: AsyncSession = DB):
    from app.core.crypto import encrypt
    from app.models.messaging import Message, MessageThread
    t = await db.get(MessageThread, thread_id)
    if not t or t.kind not in ("gram", "chat_now"):
        raise HTTPException(404, "Not found")
    db.add(Message(thread_id=t.id, sender_kind="gram", body_encrypted=encrypt(body.body)))
    t.last_message_at = datetime.now(timezone.utc)
    db.add(Notification(user_id=t.user_id, kind="message", title="New reply from GRAM",
                        body=None, link=f"/messages?thread={t.id}"))
    await db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- research data (WS-015..WS-019)

class JudgeUpsert(BaseModel):
    catalog_id: str = Field(max_length=80)
    name: str = Field(max_length=200)
    court: str | None = None
    jurisdiction_code: str | None = None
    position: str | None = None
    appointed_by: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    biography: str | None = None
    financial_disclosure_url: str | None = None
    source_url: str | None = None


@router.post("/judges")
async def upsert_judge(body: JudgeUpsert, agent: str = AGENT, db: AsyncSession = DB):
    from datetime import date as _date
    from app.models.research import Judge
    j = (await db.execute(select(Judge).where(Judge.catalog_id == body.catalog_id))).scalar_one_or_none()
    if j is None:
        j = Judge(catalog_id=body.catalog_id, name=body.name)
        db.add(j)
    for f in ("name", "court", "position", "appointed_by", "biography", "financial_disclosure_url", "source_url"):
        setattr(j, f, getattr(body, f))
    j.jurisdiction_code = body.jurisdiction_code.upper() if body.jurisdiction_code else None
    j.start_date = _date.fromisoformat(body.start_date) if body.start_date else None
    j.end_date = _date.fromisoformat(body.end_date) if body.end_date else None
    await db.commit()
    return {"id": str(j.id)}


class EntryIn(BaseModel):
    number: int
    date_filed: str | None = None
    description: str
    document_url: str | None = None
    library_catalog_id: str | None = None


class DocketUpsert(BaseModel):
    catalog_id: str = Field(max_length=80)
    court: str
    jurisdiction_code: str | None = None
    docket_number: str
    title: str
    judge_catalog_id: str | None = None
    date_filed: str | None = None
    source_url: str | None = None
    entries: list[EntryIn] = []


@router.post("/dockets")
async def upsert_docket(body: DocketUpsert, agent: str = AGENT, db: AsyncSession = DB):
    """Idempotent on catalog_id; entries are added or updated by entry number."""
    from datetime import date as _date
    from app.models.research import Docket, DocketEntry, Judge
    d = (await db.execute(select(Docket).where(Docket.catalog_id == body.catalog_id))).scalar_one_or_none()
    if d is None:
        d = Docket(catalog_id=body.catalog_id, court=body.court, docket_number=body.docket_number, title=body.title)
        db.add(d)
    d.court, d.docket_number, d.title, d.source_url = body.court, body.docket_number, body.title, body.source_url
    d.jurisdiction_code = body.jurisdiction_code.upper() if body.jurisdiction_code else None
    d.date_filed = _date.fromisoformat(body.date_filed) if body.date_filed else None
    if body.judge_catalog_id:
        d.judge_id = (await db.execute(select(Judge.id).where(Judge.catalog_id == body.judge_catalog_id))).scalar()
    d.updated_at = datetime.now(timezone.utc)
    await db.flush()
    for e in body.entries:
        row = (await db.execute(select(DocketEntry).where(DocketEntry.docket_id == d.id,
                                                          DocketEntry.entry_number == e.number))).scalar_one_or_none()
        if row is None:
            row = DocketEntry(docket_id=d.id, entry_number=e.number, description=e.description)
            db.add(row)
        row.description, row.document_url = e.description, e.document_url
        row.date_filed = _date.fromisoformat(e.date_filed) if e.date_filed else None
        if e.library_catalog_id:
            row.library_document_id = (await db.execute(select(LibraryDocument.id).where(
                LibraryDocument.catalog_id == e.library_catalog_id))).scalar()
    await db.commit()
    return {"id": str(d.id)}


class TopicUpsert(BaseModel):
    code: str = Field(max_length=80, pattern="^[a-z0-9-]+$")
    name: str = Field(max_length=200)
    parent_code: str | None = None
    description: str | None = None


@router.post("/topics")
async def upsert_topic(body: TopicUpsert, agent: str = AGENT, db: AsyncSession = DB):
    from app.models.research import Topic
    t = (await db.execute(select(Topic).where(Topic.code == body.code))).scalar_one_or_none()
    if t is None:
        t = Topic(code=body.code, name=body.name)
        db.add(t)
    t.name, t.description = body.name, body.description
    t.parent_id = (await db.execute(select(Topic.id).where(Topic.code == body.parent_code))).scalar() if body.parent_code else None
    await db.commit()
    return {"id": str(t.id)}


class DocTopicIn(BaseModel):
    catalog_id: str
    topic_code: str
    note: str | None = None


@router.post("/document-topics")
async def tag_document(body: DocTopicIn, agent: str = AGENT, db: AsyncSession = DB):
    from app.models.research import DocumentTopic, Topic
    doc = (await db.execute(select(LibraryDocument.id).where(LibraryDocument.catalog_id == body.catalog_id))).scalar()
    top = (await db.execute(select(Topic.id).where(Topic.code == body.topic_code))).scalar()
    if not doc or not top:
        raise HTTPException(404, "Document or topic not found")
    row = (await db.execute(select(DocumentTopic).where(DocumentTopic.document_id == doc,
                                                        DocumentTopic.topic_id == top))).scalar_one_or_none()
    if row is None:
        row = DocumentTopic(document_id=doc, topic_id=top)
        db.add(row)
    row.note = body.note
    await db.commit()
    return {"ok": True}


class GuideUpsert(BaseModel):
    slug: str = Field(max_length=120, pattern="^[a-z0-9-]+$")
    title: str = Field(max_length=300)
    jurisdiction_code: str | None = None
    summary: str | None = None
    body_md: str
    steps: list[dict] = []
    sources: list[dict] = []
    sort: int = 100
    published: bool = False


@router.post("/guides")
async def upsert_guide(body: GuideUpsert, agent: str = AGENT, db: AsyncSession = DB):
    """Guides are saved unpublished; GRAM publishes from the admin page after review."""
    from app.models.research import Guide
    g = (await db.execute(select(Guide).where(Guide.slug == body.slug))).scalar_one_or_none()
    if g is None:
        g = Guide(slug=body.slug, title=body.title, body_md=body.body_md)
        db.add(g)
    data = body.model_dump()
    data["jurisdiction_code"] = data["jurisdiction_code"].upper() if data["jurisdiction_code"] else None
    for k, v in data.items():
        setattr(g, k, v)
    g.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return {"id": str(g.id)}
