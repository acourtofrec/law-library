"""Library search and reading.

- Search and result lists are open to every account (and anonymous visitors).
- Full text: tier scope, or 3 full cases a day on a free account (P1 on the 4th).
- Each case page shows citation status, 'Cited by', citations and the site's own
  summary (never West headnotes).
"""
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, optional_user, paywall, verified_user
from app.core.config import get_settings
from app.models.billing import DailyCaseCounter, PaywallEvent
from app.models.library import (
    Citation, Court, DocKind, EducationItem, Jurisdiction, LegalStatus, LibraryDocument, SavedDocument,
)
from app.models.publishing import PublishedRecord, PublishStatus
from app.services.entitlements import get_entitlements

router = APIRouter(prefix="/library", tags=["library"])


def _card(d: LibraryDocument, jur: str | None) -> dict:
    return {
        "id": str(d.id), "kind": d.kind.value, "title": d.title, "citation": d.standard_citation,
        "parallel_citations": d.parallel_citations or [], "date": d.decision_date,
        "jurisdiction": jur, "status": d.status.value, "landmark": d.is_landmark,
        "summary": (d.summary or "")[:400] or None,
    }


@router.get("/search")
async def search(
    q: str = Query("", max_length=500), kind: DocKind | None = None, jurisdiction: str | None = None,
    court_id: uuid.UUID | None = None, status: LegalStatus | None = None, date_from: date | None = None,
    date_to: date | None = None, landmark: bool | None = None, page: int = Query(1, ge=1, le=500),
    page_size: int = Query(20, ge=1, le=100), db: AsyncSession = DB,
):
    conds = []
    rank = None
    if q.strip():
        ts = func.websearch_to_tsquery("english", q)
        cite_hit = LibraryDocument.standard_citation.ilike(f"%{q.strip()}%")
        conds.append(LibraryDocument.search_vector.op("@@")(ts) | cite_hit)
        rank = func.ts_rank_cd(LibraryDocument.search_vector, ts)
    if kind:
        conds.append(LibraryDocument.kind == kind)
    if jurisdiction:
        conds.append(Jurisdiction.code == jurisdiction.upper())
    if court_id:
        conds.append(LibraryDocument.court_id == court_id)
    if status:
        conds.append(LibraryDocument.status == status)
    if date_from:
        conds.append(LibraryDocument.decision_date >= date_from)
    if date_to:
        conds.append(LibraryDocument.decision_date <= date_to)
    if landmark is not None:
        conds.append(LibraryDocument.is_landmark.is_(landmark))

    base = select(LibraryDocument, Jurisdiction.code).outerjoin(
        Jurisdiction, Jurisdiction.id == LibraryDocument.jurisdiction_id).where(and_(*conds) if conds else True)
    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    order = [rank.desc()] if rank is not None else []
    order.append(LibraryDocument.decision_date.desc().nulls_last())
    rows = (await db.execute(base.order_by(*order).offset((page - 1) * page_size).limit(page_size))).all()
    return {"total": total, "page": page, "results": [_card(d, j) for d, j in rows]}


@router.get("/documents/{doc_id}")
async def read_document(doc_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    row = (await db.execute(select(LibraryDocument, Jurisdiction).outerjoin(
        Jurisdiction, Jurisdiction.id == LibraryDocument.jurisdiction_id).where(LibraryDocument.id == doc_id))).first()
    if not row:
        raise HTTPException(404, "Not found")
    doc, jur = row
    ent = await get_entitlements(db, cur.user)
    federal = bool(jur and jur.kind.value == "federal")
    allowed = ent.can_read(jur.code if jur else None, federal)
    counted = None
    if not allowed:
        if ent.unlimited_cases:
            raise paywall("P2", "This jurisdiction is outside your plan.", jurisdiction=jur.code if jur else None)
        # Free account: 3 full cases a day (P1 on the 4th)
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        counter = (await db.execute(select(DailyCaseCounter).where(
            DailyCaseCounter.user_id == cur.id, DailyCaseCounter.day == today))).scalar_one_or_none()
        limit = get_settings().free_full_cases_per_day
        if counter and counter.count >= limit:
            db.add(PaywallEvent(user_id=cur.id, point="P1", context={"document_id": str(doc_id)}))
            await db.commit()
            raise paywall("P1", f"Free accounts can open {limit} full cases a day.", used=counter.count, limit=limit)
        if counter is None:
            counter = DailyCaseCounter(user_id=cur.id, day=today, count=0)
            db.add(counter)
        counter.count += 1
        counted = {"used": counter.count, "limit": limit}
        await db.commit()

    cites = (await db.execute(select(Citation.cited_text, Citation.cited_document_id).where(
        Citation.citing_document_id == doc.id))).all()
    cited_by = (await db.execute(
        select(LibraryDocument.id, LibraryDocument.title, LibraryDocument.standard_citation)
        .join(Citation, Citation.citing_document_id == LibraryDocument.id)
        .where(Citation.cited_document_id == doc.id).order_by(LibraryDocument.decision_date.desc()).limit(200))).all()
    court = await db.get(Court, doc.court_id) if doc.court_id else None
    return {
        **_card(doc, jur.code if jur else None),
        "court": court.name if court else None, "docket": doc.docket_number,
        "status_source": doc.status_source_citation, "status_checked_at": doc.status_checked_at,
        "summary": doc.summary, "summary_source": doc.summary_source_note,
        "full_text": doc.full_text, "source_label": doc.source_label, "source_url": doc.source_url,
        "has_pdf": bool(doc.pdf_path), "has_file": bool(doc.pdf_path or doc.text_path), "audio_url": doc.audio_url,
        "cites": [{"text": t, "document_id": str(i) if i else None} for t, i in cites],
        "cited_by": [{"id": str(i), "title": t, "citation": c} for i, t, c in cited_by],
        "free_cases_today": counted,
    }


@router.get("/documents/{doc_id}/file")
async def document_file(doc_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    """The library's own copy (PDF or text) from the Drive mirror. Part of a plan for that
    jurisdiction; free accounts read the text on the case page (3 a day)."""
    from pathlib import Path
    from fastapi.responses import FileResponse
    row = (await db.execute(select(LibraryDocument, Jurisdiction).outerjoin(
        Jurisdiction, Jurisdiction.id == LibraryDocument.jurisdiction_id).where(LibraryDocument.id == doc_id))).first()
    if not row or not (row[0].pdf_path or row[0].text_path):
        raise HTTPException(404, "No library copy yet")
    doc, jur = row
    ent = await get_entitlements(db, cur.user)
    if not ent.can_read(jur.code if jur else None, bool(jur and jur.kind.value == "federal")):
        raise paywall("P2", "Downloading the library copy is part of a plan for this jurisdiction.",
                      jurisdiction=jur.code if jur else None)
    root = Path(get_settings().library_source_root).resolve()
    path = (root / (doc.pdf_path or doc.text_path)).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(404, "No library copy yet")
    return FileResponse(path, filename=path.name,
                        media_type="application/pdf" if path.suffix.lower() == ".pdf" else None)


@router.post("/documents/{doc_id}/save")
async def save_doc(doc_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    await db.execute(insert(SavedDocument).values(id=uuid.uuid4(), user_id=cur.id, document_id=doc_id)
                     .on_conflict_do_nothing())
    await db.commit()
    return {"saved": True}


@router.get("/saved")
async def saved(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(LibraryDocument).join(SavedDocument, SavedDocument.document_id == LibraryDocument.id)
                             .where(SavedDocument.user_id == cur.id))).scalars().all()
    return [_card(d, None) for d in rows]


@router.get("/jurisdictions")
async def jurisdictions(db: AsyncSession = DB):
    rows = (await db.execute(select(Jurisdiction).order_by(Jurisdiction.kind, Jurisdiction.name))).scalars().all()
    return [{"code": j.code, "name": j.name, "kind": j.kind.value, "loaded": j.loaded} for j in rows]


@router.get("/home")
async def home(db: AsyncSession = DB):
    """Home page data: case counter, new this month, landmark cases, banners."""
    total = (await db.execute(select(func.count()).select_from(LibraryDocument)
                              .where(LibraryDocument.kind == DocKind.OPINION))).scalar_one()
    month_start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    new_count = (await db.execute(select(func.count()).select_from(LibraryDocument)
                                  .where(LibraryDocument.added_at >= month_start))).scalar_one()
    landmarks = (await db.execute(select(LibraryDocument).where(LibraryDocument.is_landmark.is_(True))
                                  .order_by(LibraryDocument.decision_date).limit(50))).scalars().all()
    banners = (await db.execute(select(PublishedRecord).where(
        PublishedRecord.status == PublishStatus.PUBLISHED,
        PublishedRecord.kind.in_(["new_case_banner", "banner", "notice"]))
        .order_by(PublishedRecord.published_at.desc()).limit(20))).scalars().all()
    loaded = (await db.execute(select(Jurisdiction.code).where(Jurisdiction.loaded.is_(True)))).scalars().all()
    return {
        "case_count": total, "new_this_month": new_count, "loaded_jurisdictions": loaded,
        "landmarks": [_card(d, None) for d in landmarks],
        "banners": [{"kind": b.kind, "title": b.title, "body": b.body, "jurisdiction": b.jurisdiction_code,
                     "data": b.data} for b in banners],
    }


@router.get("/education")
async def education(kind: str | None = None, db: AsyncSession = DB):
    q = select(EducationItem).where(EducationItem.active.is_(True))
    if kind:
        q = q.where(EducationItem.kind == kind)
    rows = (await db.execute(q.order_by(EducationItem.created_at.desc()))).scalars().all()
    return [{"id": str(e.id), "kind": e.kind.value, "title": e.title, "provider": e.provider, "url": e.url,
             "embed": e.embed_allowed, "approach": e.approach_label, "language": e.language,
             "tags": e.tags or []} for e in rows]


RESOURCE_CATEGORIES = ["statutes", "rules", "local_rules", "efiling", "courts", "fee_waiver", "forms",
                       "jury_instructions", "citation", "founding", "foia", "oral_argument", "news", "process_servers"]


@router.get("/resources")
async def resources(category: str | None = None, jurisdiction: str | None = None, db: AsyncSession = DB):
    """Reference directory, free for everyone. With a jurisdiction, returns that state's entries
    plus the federal / nationwide ones."""
    from sqlalchemy import or_
    from app.models.library import ResourceLink
    q = select(ResourceLink).where(ResourceLink.active.is_(True))
    if category:
        q = q.where(ResourceLink.category == category)
    if jurisdiction:
        q = q.where(or_(ResourceLink.jurisdiction_code.is_(None),
                        ResourceLink.jurisdiction_code == jurisdiction.upper()))
    rows = (await db.execute(q.order_by(ResourceLink.category, ResourceLink.jurisdiction_code.nulls_first(),
                                        ResourceLink.sort, ResourceLink.title))).scalars().all()
    return {"categories": RESOURCE_CATEGORIES, "items": [
        {"id": str(r.id), "category": r.category, "jurisdiction": r.jurisdiction_code, "title": r.title,
         "url": r.url, "address": r.address, "phone": r.phone, "notes": r.notes} for r in rows]}
