"""Research tools added from the 2026-12-01 gap list (GRAM: "if we don't have it, I want it").

- Citation checker: finds every citation in pasted text, matches it to the library, reports
  each authority's status, checks quotations against the opinion text, and builds a table
  of authorities. (Our own version of Quick Check / Brief Analyzer / Authority Check.)
- 50-state survey: one query, best matches grouped by state.
- Topic index: the site's own topic system, written from the opinions themselves.
- Judges directory, dockets, alerts (citation, saved search, docket), private notes,
  plain-language guides, and per-document extras (versions, citing timeline, related cases).
"""
import re
import uuid
from collections import Counter, defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, verified_user
from app.models.library import Citation, DocKind, Jurisdiction, LibraryDocument
from app.models.research import (
    Docket, DocketEntry, DocumentNote, DocumentTopic, Guide, Judge, ResearchAlert, Topic,
)

router = APIRouter(prefix="/research", tags=["research"])

# ---------------------------------------------------------------- citation checker

_REPORTERS = (
    r"U\.\s?S\.|S\.\s?Ct\.|L\.\s?Ed\.(?:\s?2d)?|F\.(?:\s?(?:2d|3d|4th))?|F\.\s?Supp\.(?:\s?(?:2d|3d))?|F\.\s?App'x|"
    r"B\.R\.|Conn\.(?:\s?App\.)?|Conn\.\s?Supp\.|A\.(?:\s?(?:2d|3d))?|N\.E\.(?:\s?(?:2d|3d))?|N\.W\.(?:\s?2d)?|"
    r"S\.E\.(?:\s?2d)?|S\.W\.(?:\s?(?:2d|3d))?|So\.(?:\s?(?:2d|3d))?|P\.(?:\s?(?:2d|3d))?|Cal\.(?:\s?(?:2d|3d|4th|5th))?|"
    r"N\.Y\.(?:\s?(?:2d|3d))?|Wall\.|Pet\.|How\.|Black|Dall\.|Cranch|Wheat\.|Mass\.|Ill\.(?:\s?2d)?|Pa\."
)
CASE_RE = re.compile(rf"\b(\d{{1,4}})\s+({_REPORTERS})\s+(\d{{1,5}})(?:,\s*(\d{{1,5}}(?:[-–]\d{{1,5}})?))?")
STATUTE_RE = re.compile(r"\b(\d{1,3})\s+U\.\s?S\.\s?C\.\s+§{1,2}\s*([\w.\-]+)|\b(?:C\.?G\.?S\.|Conn\.\s?Gen\.\s?Stat\.)\s+§{1,2}\s*([\w.\-]+)")
CASE_NAME_RE = re.compile(r"([A-Z][\w.'&\- ]{1,80}? v\. [A-Z][\w.'&\- ]{1,80}?),\s*$")
QUOTE_RE = re.compile(r"[\"“]([^\"”]{20,600})[\"”]")


_SIGNALS = {"see", "but", "cf.", "accord", "also", "e.g.,", "in", "as", "held", "under", "compare", "with", "and"}
_CONNECT = {"of", "the", "and", "&", "for", "ex", "rel.", "de", "la"}


def _trim_name(raw: str) -> str:
    """'As held in Good v. Law' -> 'Good v. Law': keep the capitalized words just before 'v.'."""
    left, _, right = raw.partition(" v. ")
    words = left.split()
    keep = []
    for w in reversed(words):
        if w[:1].isupper() and w.lower() not in _SIGNALS or (w.lower() in _CONNECT and keep):
            keep.insert(0, w)
        else:
            break
    while keep and keep[0].lower() in _CONNECT:
        keep.pop(0)
    return f"{' '.join(keep) or left.strip()} v. {right.strip()}"


def _norm(c: str) -> str:
    return re.sub(r"\s+", " ", c).strip()


def _key(c: str) -> str:
    return re.sub(r"[\s.]", "", c).lower()


class CiteCheckIn(BaseModel):
    text: str = Field(min_length=1, max_length=400_000)


@router.post("/cite-check")
async def cite_check(body: CiteCheckIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    text = body.text
    found: dict[str, dict] = {}
    for m in CASE_RE.finditer(text):
        cite = f"{m.group(1)} {m.group(2)} {m.group(3)}"
        k = _key(cite)
        name = None
        nm = CASE_NAME_RE.search(text[max(0, m.start() - 160):m.start()])
        if nm:
            name = _trim_name(nm.group(1).strip())
        e = found.setdefault(k, {"citation": _norm(cite), "type": "case", "name": name, "count": 0, "pins": []})
        e["count"] += 1
        if m.group(4):
            e["pins"].append(m.group(4))
        if name and not e["name"]:
            e["name"] = name
    for m in STATUTE_RE.finditer(text):
        cite = f"{m.group(1)} U.S.C. § {m.group(2)}" if m.group(1) else f"Conn. Gen. Stat. § {m.group(3)}"
        e = found.setdefault(_key(cite), {"citation": cite, "type": "statute", "name": None, "count": 0, "pins": []})
        e["count"] += 1

    # Match against the library (standard and parallel citations)
    keys = list(found)
    docs = []
    if keys:
        docs = (await db.execute(select(LibraryDocument).where(or_(
            func.lower(func.regexp_replace(LibraryDocument.standard_citation, r"[\s.]", "", "g")).in_(keys),
            *[LibraryDocument.parallel_citations.any(c["citation"]) for c in found.values()],
        )))).scalars().all()
    by_key = {}
    for d in docs:
        for c in [d.standard_citation, *(d.parallel_citations or [])]:
            if c:
                by_key[_key(c)] = d
    results = []
    for k, e in found.items():
        d = by_key.get(k)
        e["document_id"] = str(d.id) if d else None
        e["library_title"] = d.title if d else None
        e["status"] = d.status.value if d else "not_in_library"
        e["status_source"] = d.status_source_citation if d else None
        results.append(e)

    # Quotation check: is each quotation found word for word in one of the cited documents?
    texts = {str(d.id): re.sub(r"\s+", " ", (d.full_text or "")).lower() for d in docs}
    quotes = []
    for q in QUOTE_RE.finditer(text):
        qt = re.sub(r"\s+", " ", q.group(1)).strip()
        hit = next((doc_id for doc_id, t in texts.items() if qt.lower() in t), None)
        quotes.append({"quote": qt[:300], "found_in": hit, "verified": bool(hit)})

    def sort_name(e):
        return (e["name"] or e["library_title"] or e["citation"]).lower()
    toa = {
        "cases": sorted([e for e in results if e["type"] == "case"], key=sort_name),
        "statutes": sorted([e for e in results if e["type"] == "statute"], key=lambda e: e["citation"]),
    }
    flagged = [e for e in results if e["status"] in ("overruled", "partly_overruled")]
    return {"citations": results, "table_of_authorities": toa, "quotations": quotes,
            "summary": {"total": len(results), "in_library": sum(1 for e in results if e["document_id"]),
                        "flagged": len(flagged),
                        "quotes_unverified": sum(1 for q in quotes if not q["verified"])}}


# ---------------------------------------------------------------- 50-state survey

@router.get("/survey")
async def survey(q: str = Query(min_length=2, max_length=300), kind: DocKind | None = None,
                 per_state: int = Query(3, ge=1, le=10), db: AsyncSession = DB):
    ts = func.websearch_to_tsquery("english", q)
    rank = func.ts_rank_cd(LibraryDocument.search_vector, ts).label("rank")
    rn = func.row_number().over(partition_by=LibraryDocument.jurisdiction_id, order_by=rank.desc()).label("rn")
    conds = [LibraryDocument.search_vector.op("@@")(ts)]
    if kind:
        conds.append(LibraryDocument.kind == kind)
    sub = select(LibraryDocument.id, LibraryDocument.jurisdiction_id, rank, rn).where(and_(*conds)).subquery()
    rows = (await db.execute(
        select(LibraryDocument, Jurisdiction).join(sub, sub.c.id == LibraryDocument.id)
        .join(Jurisdiction, Jurisdiction.id == LibraryDocument.jurisdiction_id)
        .where(sub.c.rn <= per_state).order_by(Jurisdiction.name, sub.c.rank.desc()))).all()
    states = (await db.execute(select(Jurisdiction).order_by(Jurisdiction.name))).scalars().all()
    grouped = defaultdict(list)
    for d, j in rows:
        grouped[j.code].append({"id": str(d.id), "title": d.title, "citation": d.standard_citation,
                                "kind": d.kind.value, "status": d.status.value,
                                "summary": (d.summary or "")[:300] or None})
    return {"query": q, "jurisdictions": [
        {"code": j.code, "name": j.name, "loaded": j.loaded, "results": grouped.get(j.code, [])} for j in states]}


# ---------------------------------------------------------------- topic index

@router.get("/topics")
async def topics(db: AsyncSession = DB):
    counts = dict((await db.execute(select(DocumentTopic.topic_id, func.count()).group_by(DocumentTopic.topic_id))).all())
    rows = (await db.execute(select(Topic).order_by(Topic.name))).scalars().all()
    return [{"id": str(t.id), "code": t.code, "name": t.name, "parent_id": str(t.parent_id) if t.parent_id else None,
             "count": counts.get(t.id, 0)} for t in rows]


@router.get("/topics/{code}")
async def topic(code: str, page: int = Query(1, ge=1), db: AsyncSession = DB):
    t = (await db.execute(select(Topic).where(Topic.code == code))).scalar_one_or_none()
    if not t:
        raise HTTPException(404, "Not found")
    rows = (await db.execute(select(LibraryDocument, DocumentTopic.note).join(
        DocumentTopic, DocumentTopic.document_id == LibraryDocument.id).where(DocumentTopic.topic_id == t.id)
        .order_by(LibraryDocument.is_landmark.desc(), LibraryDocument.decision_date.desc().nulls_last())
        .offset((page - 1) * 50).limit(50))).all()
    subs = (await db.execute(select(Topic).where(Topic.parent_id == t.id).order_by(Topic.name))).scalars().all()
    return {"code": t.code, "name": t.name, "description": t.description,
            "subtopics": [{"code": s.code, "name": s.name} for s in subs],
            "documents": [{"id": str(d.id), "title": d.title, "citation": d.standard_citation, "status": d.status.value,
                           "point": note} for d, note in rows]}


# ---------------------------------------------------------------- judges

@router.get("/judges")
async def judges(q: str = "", jurisdiction: str | None = None, db: AsyncSession = DB):
    stmt = select(Judge)
    if q:
        stmt = stmt.where(Judge.name.ilike(f"%{q}%"))
    if jurisdiction:
        stmt = stmt.where(Judge.jurisdiction_code == jurisdiction.upper())
    rows = (await db.execute(stmt.order_by(Judge.name).limit(200))).scalars().all()
    return [{"id": str(j.id), "name": j.name, "court": j.court, "jurisdiction": j.jurisdiction_code,
             "position": j.position} for j in rows]


@router.get("/judges/{judge_id}")
async def judge(judge_id: uuid.UUID, db: AsyncSession = DB):
    j = await db.get(Judge, judge_id)
    if not j:
        raise HTTPException(404, "Not found")
    ops = (await db.execute(select(LibraryDocument).where(LibraryDocument.author_judge_id == j.id)
                            .order_by(LibraryDocument.decision_date.desc().nulls_last()).limit(200))).scalars().all()
    by_year = Counter(d.decision_date.year for d in ops if d.decision_date)
    by_status = Counter(d.status.value for d in ops)
    dockets = (await db.execute(select(Docket).where(Docket.judge_id == j.id).limit(100))).scalars().all()
    return {
        "id": str(j.id), "name": j.name, "court": j.court, "jurisdiction": j.jurisdiction_code, "position": j.position,
        "appointed_by": j.appointed_by, "start_date": j.start_date, "end_date": j.end_date, "biography": j.biography,
        "financial_disclosure_url": j.financial_disclosure_url, "source_url": j.source_url,
        "opinions": [{"id": str(d.id), "title": d.title, "citation": d.standard_citation, "status": d.status.value,
                      "date": d.decision_date} for d in ops],
        "stats": {"opinions": len(ops), "by_year": dict(sorted(by_year.items())), "by_status": dict(by_status)},
        "dockets": [{"id": str(d.id), "title": d.title, "docket_number": d.docket_number} for d in dockets],
    }


# ---------------------------------------------------------------- dockets

@router.get("/dockets")
async def dockets(q: str = "", jurisdiction: str | None = None, db: AsyncSession = DB):
    stmt = select(Docket)
    if q:
        stmt = stmt.where(or_(Docket.title.ilike(f"%{q}%"), Docket.docket_number.ilike(f"%{q}%")))
    if jurisdiction:
        stmt = stmt.where(Docket.jurisdiction_code == jurisdiction.upper())
    rows = (await db.execute(stmt.order_by(Docket.updated_at.desc()).limit(100))).scalars().all()
    return [{"id": str(d.id), "title": d.title, "court": d.court, "docket_number": d.docket_number,
             "date_filed": d.date_filed} for d in rows]


@router.get("/dockets/{docket_id}")
async def docket(docket_id: uuid.UUID, db: AsyncSession = DB):
    d = await db.get(Docket, docket_id)
    if not d:
        raise HTTPException(404, "Not found")
    entries = (await db.execute(select(DocketEntry).where(DocketEntry.docket_id == d.id)
                                .order_by(DocketEntry.entry_number))).scalars().all()
    j = await db.get(Judge, d.judge_id) if d.judge_id else None
    return {"id": str(d.id), "title": d.title, "court": d.court, "docket_number": d.docket_number,
            "date_filed": d.date_filed, "source_url": d.source_url,
            "judge": {"id": str(j.id), "name": j.name} if j else None,
            "entries": [{"number": e.entry_number, "date": e.date_filed, "description": e.description,
                         "document_url": e.document_url,
                         "document_id": str(e.library_document_id) if e.library_document_id else None} for e in entries]}


# ---------------------------------------------------------------- alerts

class AlertIn(BaseModel):
    kind: str = Field(pattern="^(citation|search|docket)$")
    document_id: uuid.UUID | None = None
    docket_id: uuid.UUID | None = None
    query: str | None = Field(None, max_length=500)
    filters: dict = {}


@router.get("/alerts")
async def alerts(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(ResearchAlert).where(ResearchAlert.user_id == cur.id, ResearchAlert.active.is_(True))
                             .order_by(ResearchAlert.created_at.desc()))).scalars().all()
    return [{"id": str(a.id), "kind": a.kind, "label": a.label,
             "document_id": str(a.document_id) if a.document_id else None,
             "docket_id": str(a.docket_id) if a.docket_id else None, "query": a.query} for a in rows]


@router.post("/alerts", status_code=201)
async def add_alert(body: AlertIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    if (await db.execute(select(func.count()).select_from(ResearchAlert).where(
            ResearchAlert.user_id == cur.id, ResearchAlert.active.is_(True)))).scalar() >= 200:
        raise HTTPException(400, "Alert limit reached (200).")
    if body.kind == "citation":
        d = await db.get(LibraryDocument, body.document_id) if body.document_id else None
        if not d:
            raise HTTPException(400, "Choose a document to follow.")
        label = f"New cases citing {d.title}"
    elif body.kind == "docket":
        d = await db.get(Docket, body.docket_id) if body.docket_id else None
        if not d:
            raise HTTPException(400, "Choose a docket to follow.")
        label = f"New filings in {d.title} ({d.docket_number})"
    else:
        if not body.query:
            raise HTTPException(400, "Enter search words.")
        label = f"New results for “{body.query}”"
    a = ResearchAlert(user_id=cur.id, kind=body.kind, label=label, document_id=body.document_id,
                      docket_id=body.docket_id, query=body.query, filters=body.filters)
    db.add(a)
    await db.commit()
    return {"id": str(a.id), "label": label}


@router.delete("/alerts/{alert_id}")
async def remove_alert(alert_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    a = await db.get(ResearchAlert, alert_id)
    if not a or a.user_id != cur.id:
        raise HTTPException(404, "Not found")
    a.active = False
    await db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- notes and highlights

class NoteIn(BaseModel):
    document_id: uuid.UUID
    quote: str | None = Field(None, max_length=5000)
    note: str | None = Field(None, max_length=10000)
    folder: str | None = Field(None, max_length=120)


@router.get("/notes")
async def notes(document_id: uuid.UUID | None = None, folder: str | None = None,
                cur: Current = Depends(verified_user), db: AsyncSession = DB):
    stmt = select(DocumentNote, LibraryDocument.title).join(LibraryDocument, LibraryDocument.id == DocumentNote.document_id) \
        .where(DocumentNote.user_id == cur.id)
    if document_id:
        stmt = stmt.where(DocumentNote.document_id == document_id)
    if folder:
        stmt = stmt.where(DocumentNote.folder == folder)
    rows = (await db.execute(stmt.order_by(DocumentNote.created_at.desc()))).all()
    return [{"id": str(n.id), "document_id": str(n.document_id), "title": t, "quote": n.quote, "note": n.note,
             "folder": n.folder, "created_at": n.created_at} for n, t in rows]


@router.post("/notes", status_code=201)
async def add_note(body: NoteIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    if not (body.quote or body.note):
        raise HTTPException(400, "Add a highlight or a note.")
    if not await db.get(LibraryDocument, body.document_id):
        raise HTTPException(404, "Not found")
    n = DocumentNote(user_id=cur.id, **body.model_dump())
    db.add(n)
    await db.commit()
    return {"id": str(n.id)}


@router.delete("/notes/{note_id}")
async def remove_note(note_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    n = await db.get(DocumentNote, note_id)
    if not n or n.user_id != cur.id:
        raise HTTPException(404, "Not found")
    await db.delete(n)
    await db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- guides

@router.get("/guides")
async def guides(jurisdiction: str | None = None, db: AsyncSession = DB):
    stmt = select(Guide).where(Guide.published.is_(True))
    if jurisdiction:
        stmt = stmt.where(or_(Guide.jurisdiction_code.is_(None), Guide.jurisdiction_code == jurisdiction.upper()))
    rows = (await db.execute(stmt.order_by(Guide.sort, Guide.title))).scalars().all()
    return [{"slug": g.slug, "title": g.title, "jurisdiction": g.jurisdiction_code, "summary": g.summary,
             "steps": len(g.steps or [])} for g in rows]


@router.get("/guides/{slug}")
async def guide(slug: str, db: AsyncSession = DB):
    g = (await db.execute(select(Guide).where(Guide.slug == slug, Guide.published.is_(True)))).scalar_one_or_none()
    if not g:
        raise HTTPException(404, "Not found")
    return {"slug": g.slug, "title": g.title, "jurisdiction": g.jurisdiction_code, "summary": g.summary,
            "body": g.body_md, "steps": g.steps or [], "sources": g.sources or [], "updated_at": g.updated_at}


# ---------------------------------------------------------------- per-document extras

@router.get("/documents/{doc_id}/extras")
async def extras(doc_id: uuid.UUID, db: AsyncSession = DB):
    d = await db.get(LibraryDocument, doc_id)
    if not d:
        raise HTTPException(404, "Not found")
    versions = []
    if d.version_group:
        versions = [{"id": str(v.id), "edition": v.edition_label, "title": v.title, "current": v.id == d.id}
                    for v in (await db.execute(select(LibraryDocument).where(
                        LibraryDocument.version_group == d.version_group)
                        .order_by(LibraryDocument.edition_label.desc().nulls_last()))).scalars()]
    years = (await db.execute(
        select(func.extract("year", LibraryDocument.decision_date).label("y"), func.count())
        .join(Citation, Citation.citing_document_id == LibraryDocument.id)
        .where(Citation.cited_document_id == d.id, LibraryDocument.decision_date.is_not(None))
        .group_by("y").order_by("y"))).all()
    # Related cases: documents that cite the same authorities this one cites (co-citation)
    mine = select(Citation.cited_document_id).where(Citation.citing_document_id == d.id,
                                                    Citation.cited_document_id.is_not(None))
    related = (await db.execute(
        select(LibraryDocument.id, LibraryDocument.title, LibraryDocument.standard_citation, func.count().label("shared"))
        .join(Citation, Citation.citing_document_id == LibraryDocument.id)
        .where(Citation.cited_document_id.in_(mine), LibraryDocument.id != d.id)
        .group_by(LibraryDocument.id).order_by(func.count().desc()).limit(10))).all()
    tops = (await db.execute(select(Topic.code, Topic.name, DocumentTopic.note).join(
        DocumentTopic, DocumentTopic.topic_id == Topic.id).where(DocumentTopic.document_id == d.id))).all()
    j = await db.get(Judge, d.author_judge_id) if d.author_judge_id else None
    return {
        "versions": versions,
        "citing_timeline": [{"year": int(y), "count": c} for y, c in years],
        "related": [{"id": str(i), "title": t, "citation": c, "shared": s} for i, t, c, s in related],
        "topics": [{"code": c, "name": n, "point": p} for c, n, p in tops],
        "author": {"id": str(j.id), "name": j.name} if j else None,
    }


@router.get("/compare")
async def compare(a: uuid.UUID, b: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    """Two editions of a statute or regulation side by side (the browser shows the differences)."""
    from app.api.deps import paywall
    from app.services.entitlements import get_entitlements
    x, y = await db.get(LibraryDocument, a), await db.get(LibraryDocument, b)
    if not x or not y or not x.version_group or x.version_group != y.version_group:
        raise HTTPException(400, "Pick two editions of the same provision.")
    jur = await db.get(Jurisdiction, x.jurisdiction_id) if x.jurisdiction_id else None
    ent = await get_entitlements(db, cur.user)
    if not ent.can_read(jur.code if jur else None, bool(jur and jur.kind.value == "federal")):
        raise paywall("P2", "Comparing editions is part of a paid plan for this jurisdiction.",
                      jurisdiction=jur.code if jur else None)
    return {"a": {"edition": x.edition_label, "text": x.full_text or ""},
            "b": {"edition": y.edition_label, "text": y.full_text or ""}}
