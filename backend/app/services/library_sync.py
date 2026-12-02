"""Library sync from the server's identical mirror of the Google Drive (GRAM, 2026-12-01).

The Drive is mirrored, unchanged, to LIBRARY_SOURCE_PATH (mounted read-only at /library_source).
This job reads ONLY the library folders listed in LIBRARY_FOLDERS. Everything else in the mirror
(Mike's own court-case folders, personal folders, Dan, Holly, Family Church, drafts) is never read,
indexed or published.

Layout it understands (as found in the Drive on 2026-12-01):
  Law Library/<Court Name> Decisions/[_Source PDFs/]Case_Name_<vol>_<Reporter>_<page>_<year>.pdf
  Law Library/United States Code/Title <n> - <Name>/...
  Law Library/Federal District Courts/...
  U.S. Reports - Complete Library/...
  Rules Library/<rule set>/...          Court Forms/...          Amendment Archives/...
Working folders whose names start with "_" are skipped (pending verification, fetch working,
superseded, audits), except "_Source PDFs".

Roz's sheets, exported by the mirror as .csv or .xlsx and found anywhere inside the library folders,
are imported by file name: "Website Test Set", "Website Resource Directory", "Judges", "Dockets",
"Docket Entries", "Document Topics", "Topics". Column names are matched loosely (case, spaces and
punctuation ignored), so Roz's final WS-004 names can differ slightly.

A file that is not there yet simply is not imported; the next run picks it up when it arrives.
"""
import csv
import hashlib
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.library import Court, Jurisdiction, LibraryDocument
from app.models.research import MirrorFile

log = logging.getLogger("library_sync")

LIBRARY_FOLDERS = ["Law Library", "U.S. Reports - Complete Library", "Rules Library", "Court Forms",
                   "Amendment Archives", "Court Rules"]
KEEP_UNDERSCORE = {"_Source PDFs"}
DOC_EXT = {".pdf", ".txt", ".docx", ".htm", ".html"}
SHEETS = {"websitetestset": "documents", "websiteresourcedirectory": "resources", "judges": "judges",
          "dockets": "dockets", "docketentries": "docket_entries", "documenttopics": "document_topics",
          "topics": "topics"}

STATE_NAMES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO",
    "Connecticut": "CT", "Delaware": "DE", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID",
    "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA",
    "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
    "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY", "North Carolina": "NC",
    "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA",
    "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX",
    "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV",
    "Wisconsin": "WI", "Wyoming": "WY", "District of Columbia": "DC",
}
# Federal folders under Law Library (folder name without " Decisions") -> (jurisdiction, level)
FEDERAL = {
    "United States Supreme Court": ("US", "supreme"), "Second Circuit Court of Appeals": ("US-CA2", "appellate"),
    "District of Connecticut": ("US", "trial"), "Federal District Courts": ("US", "trial"),
}
CIRCUIT_ORD = {"First": 1, "Second": 2, "Third": 3, "Fourth": 4, "Fifth": 5, "Sixth": 6, "Seventh": 7,
               "Eighth": 8, "Ninth": 9, "Tenth": 10, "Eleventh": 11}
# Case_Name_199_Conn_417_1986  /  Case_Name_96_US_360_1878
FILE_CITE = re.compile(r"^(?P<name>.+?)_(?P<vol>\d{1,4})_(?P<rep>[A-Za-z][A-Za-z0-9_.]{0,20}?)_(?P<page>\d{1,5})_(?P<year>1[6-9]\d\d|20\d\d)$")
REPORTER_FIX = {"US": "U.S.", "SCt": "S. Ct.", "Conn": "Conn.", "ConnApp": "Conn. App.", "F2d": "F.2d", "F3d": "F.3d",
                "F4th": "F.4th", "FSupp": "F. Supp.", "FSupp2d": "F. Supp. 2d", "FSupp3d": "F. Supp. 3d",
                "A2d": "A.2d", "A3d": "A.3d", "LEd": "L. Ed.", "LEd2d": "L. Ed. 2d"}


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _court_for(folder: str) -> tuple[str | None, str, str]:
    """'Connecticut Supreme Court Decisions' -> ('CT', 'Connecticut Supreme Court', 'supreme')."""
    name = re.sub(r"\s+Decisions$", "", folder).strip()
    if name in FEDERAL:
        j, level = FEDERAL[name]
        return j, name, level
    m = re.match(r"(\w+) Circuit Court of Appeals", name)
    if m and m.group(1) in CIRCUIT_ORD:
        return f"US-CA{CIRCUIT_ORD[m.group(1)]}", name, "appellate"
    low = name.lower()
    level = ("supreme" if "supreme" in low and "new york supreme" not in low else
             "appellate" if "appeal" in low or "appellate" in low else "trial")
    for state, code in sorted(STATE_NAMES.items(), key=lambda kv: -len(kv[0])):
        if state.lower() in low:
            return code, name, level
    return None, name, level


def _parse_name(stem: str) -> tuple[str, str | None, int | None]:
    m = FILE_CITE.match(stem)
    if not m:
        return stem.replace("_", " ").strip(), None, None
    title = m.group("name").replace("_", " ").strip()
    title = re.sub(r"\bv\b\.?", "v.", title)
    rep = m.group("rep").replace("_", "")
    rep = REPORTER_FIX.get(rep, rep.replace("_", " "))
    return title, f"{m.group('vol')} {rep} {m.group('page')}", int(m.group("year"))


def _extract_text(path: Path) -> str | None:
    suf = path.suffix.lower()
    try:
        if suf == ".txt":
            return path.read_text(errors="replace")
        if suf in (".htm", ".html"):
            return re.sub(r"<[^>]+>", " ", path.read_text(errors="replace"))
        if suf == ".docx":
            import zipfile
            with zipfile.ZipFile(path) as z:
                xml = z.read("word/document.xml").decode("utf8", "replace")
            return re.sub(r"<[^>]+>", "", xml.replace("</w:p>", "\n"))
        if suf == ".pdf":
            from pypdf import PdfReader
            text = "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
            return text if len(text.strip()) > 200 else None   # scans without a text layer: None
    except Exception as e:  # noqa: BLE001
        log.warning("text extraction failed for %s: %s", path, e)
    return None


def _walk(root: Path):
    """Library files under the allowlisted folders only."""
    for top in LIBRARY_FOLDERS:
        base = root / top
        if not base.is_dir():
            continue
        stack = [base]
        while stack:
            d = stack.pop()
            for p in sorted(d.iterdir()):
                if p.is_symlink():
                    continue
                if p.is_dir():
                    if p.name.startswith("_") and p.name not in KEEP_UNDERSCORE:
                        continue
                    stack.append(p)
                elif p.is_file():
                    yield top, p


async def _jurisdiction(db: AsyncSession, code: str | None):
    if not code:
        return None
    return (await db.execute(select(Jurisdiction).where(Jurisdiction.code == code))).scalar_one_or_none()


async def _court(db: AsyncSession, jur, name: str, level: str):
    if jur is None:
        return None
    c = (await db.execute(select(Court).where(Court.jurisdiction_id == jur.id, Court.name == name))).scalar_one_or_none()
    if c is None:
        c = Court(jurisdiction_id=jur.id, name=name, level=level)
        db.add(c)
        await db.flush()
    return c


def _kind_and_place(top: str, rel_parts: tuple[str, ...]) -> tuple[str, str | None, str | None, str]:
    """-> (kind, jurisdiction code, court name, level)"""
    if top == "Law Library":
        first = rel_parts[1] if len(rel_parts) > 2 else ""
        if first == "United States Code":
            return "statute", "US", None, ""
        if first == "CAP scans":
            return "opinion", None, None, ""
        code, court, level = _court_for(first)
        return "opinion", code, court, level
    if top == "U.S. Reports - Complete Library":
        return "opinion", "US", "United States Supreme Court", "supreme"
    if top in ("Rules Library", "Court Rules"):
        name = " ".join(rel_parts[1:]).lower()
        return "rule", ("CT" if "ct practice book" in name or "connecticut" in name else "US"), None, ""
    if top == "Court Forms":
        return "form", None, None, ""
    return "opinion", "US", "United States Supreme Court", "supreme"      # Amendment Archives (SCOTUS opinions)


async def _import_file(db: AsyncSession, root: Path, top: str, path: Path) -> MirrorFile:
    from app.api.internal.agent import LibraryUpsert, upsert_library
    rel = path.relative_to(root).as_posix()
    st = path.stat()
    mf = (await db.execute(select(MirrorFile).where(MirrorFile.path == rel))).scalar_one_or_none()
    if mf and mf.size == st.st_size and mf.mtime == int(st.st_mtime):
        mf.seen_at = datetime.now(timezone.utc)
        return mf
    if mf is None:
        mf = MirrorFile(path=rel, size=st.st_size, mtime=int(st.st_mtime))
        db.add(mf)
    mf.size, mf.mtime, mf.seen_at = st.st_size, int(st.st_mtime), datetime.now(timezone.utc)
    if path.suffix.lower() not in DOC_EXT:
        mf.status, mf.note = "skipped", "not a library document type"
        return mf

    kind, code, court_name, level = _kind_and_place(top, path.relative_to(root).parts)
    title, citation, year = _parse_name(path.stem)
    if kind == "statute":
        title = f"{path.parent.name}: {title}"
    existing = None
    if mf.document_id:
        existing = await db.get(LibraryDocument, mf.document_id)
    if existing is None and citation:   # already catalogued by Roz under her own ID
        existing = (await db.execute(select(LibraryDocument).where(
            LibraryDocument.standard_citation == citation))).scalars().first()
    catalog_id = existing.catalog_id if existing else (
        ("CITE:" + _key(citation)) if citation else ("FILE:" + hashlib.sha1(rel.encode()).hexdigest()[:20]))
    text = _extract_text(path)
    body = LibraryUpsert(
        catalog_id=catalog_id, kind=kind, title=existing.title if existing else title, jurisdiction_code=code,
        decision_date=existing.decision_date.isoformat() if existing and existing.decision_date else (f"{year}-01-01" if year else None),
        standard_citation=(existing.standard_citation if existing else None) or citation,
        parallel_citations=existing.parallel_citations if existing else [],
        summary=existing.summary if existing else None,
        summary_source_note=existing.summary_source_note if existing else None,
        full_text=(existing.full_text if existing and existing.full_text and not text else text),
        status=existing.status.value if existing else None,
        status_source_citation=existing.status_source_citation if existing else None,
    )
    out = await upsert_library(body, agent="library-sync", db=db)
    d = await db.get(LibraryDocument, out["id"])
    jur = await _jurisdiction(db, code)
    court = await _court(db, jur, court_name, level or "trial") if court_name else None
    if court:
        d.court_id = court.id
    if path.suffix.lower() == ".pdf":
        d.pdf_path = rel
    else:
        d.text_path = rel
    d.source_label = d.source_label or "Library copy"
    mf.document_id, mf.status, mf.note = d.id, "imported", None if text else "no text layer: Roz to supply text"
    if jur and not jur.loaded:
        jur.loaded = True
    return mf


def _read_rows(path: Path) -> list[dict]:
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig", errors="replace") as f:
            return [{_key(k or ""): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    head = [_key(str(h or "")) for h in rows[0]]
    return [{head[i]: ("" if v is None else str(v).strip()) for i, v in enumerate(r) if i < len(head)} for r in rows[1:]]


def _g(row: dict, *names: str) -> str | None:
    for n in names:
        v = row.get(_key(n))
        if v:
            return v
    return None


async def _import_sheet(db: AsyncSession, kind: str, path: Path) -> int:
    from app.api.internal import agent as A
    n = 0
    for row in _read_rows(path):
        try:
            if kind == "resources":
                if not _g(row, "title") or not _g(row, "category"):
                    continue
                await A.upsert_resource(A.ResourceUpsert(
                    category=_g(row, "category"), jurisdiction_code=_g(row, "jurisdiction_code", "jurisdiction", "state"),
                    title=_g(row, "title"), url=_g(row, "url", "link"), address=_g(row, "address"),
                    phone=_g(row, "phone"), notes=_g(row, "notes")), agent="library-sync", db=db)
            elif kind == "documents":
                cid = _g(row, "catalog_id", "catalog id", "id", "stable id")
                if not cid or not _g(row, "title", "case name"):
                    continue
                await A.upsert_library(A.LibraryUpsert(
                    catalog_id=cid, kind=(_g(row, "kind", "type") or "opinion").lower(),
                    title=_g(row, "title", "case name"), jurisdiction_code=_g(row, "jurisdiction_code", "jurisdiction", "state"),
                    decision_date=_g(row, "decision_date", "date", "decided"),
                    standard_citation=_g(row, "standard citation", "citation"),
                    parallel_citations=[c.strip() for c in (_g(row, "parallel citations") or "").split(";") if c.strip()],
                    summary=_g(row, "summary"), summary_source_note=_g(row, "summary source"),
                    full_text=None, status=(_g(row, "status") or "").lower().replace(" ", "_") or None,
                    status_source_citation=_g(row, "status source"),
                    cites=[c.strip() for c in (_g(row, "cites") or "").split(";") if c.strip()],
                    audio_url=_g(row, "audio url", "audio"),
                    author_judge_catalog_id=_g(row, "author judge id", "author judge")), agent="library-sync", db=db)
            elif kind == "judges":
                if not _g(row, "catalog_id", "id") or not _g(row, "name"):
                    continue
                await A.upsert_judge(A.JudgeUpsert(
                    catalog_id=_g(row, "catalog_id", "id"), name=_g(row, "name"), court=_g(row, "court"),
                    jurisdiction_code=_g(row, "jurisdiction_code", "jurisdiction"), position=_g(row, "position"),
                    appointed_by=_g(row, "appointed_by"), start_date=_g(row, "start_date"), end_date=_g(row, "end_date"),
                    biography=_g(row, "biography"), financial_disclosure_url=_g(row, "financial_disclosure_url"),
                    source_url=_g(row, "source_url")), agent="library-sync", db=db)
            elif kind == "dockets":
                if not _g(row, "catalog_id", "id"):
                    continue
                await A.upsert_docket(A.DocketUpsert(
                    catalog_id=_g(row, "catalog_id", "id"), court=_g(row, "court") or "", jurisdiction_code=_g(row, "jurisdiction_code"),
                    docket_number=_g(row, "docket_number", "docket") or "", title=_g(row, "title") or "",
                    judge_catalog_id=_g(row, "judge catalog_id", "judge"), date_filed=_g(row, "date_filed"),
                    source_url=_g(row, "source_url")), agent="library-sync", db=db)
            elif kind == "docket_entries":
                did = _g(row, "docket catalog_id", "docket_id", "docket")
                if not did or not _g(row, "entry number", "number"):
                    continue
                from app.models.research import Docket
                dk = (await db.execute(select(Docket).where(Docket.catalog_id == did))).scalar_one_or_none()
                if not dk:
                    continue
                await A.upsert_docket(A.DocketUpsert(
                    catalog_id=did, court=dk.court, jurisdiction_code=dk.jurisdiction_code, docket_number=dk.docket_number,
                    title=dk.title, date_filed=dk.date_filed.isoformat() if dk.date_filed else None, source_url=dk.source_url,
                    entries=[A.EntryIn(number=int(float(_g(row, "entry number", "number"))), date_filed=_g(row, "date filed"),
                                       description=_g(row, "description") or "", document_url=_g(row, "document link", "document_url"))]),
                    agent="library-sync", db=db)
            elif kind == "topics":
                if _g(row, "code") and _g(row, "name"):
                    await A.upsert_topic(A.TopicUpsert(code=_g(row, "code"), name=_g(row, "name"),
                                                       parent_code=_g(row, "parent_code", "parent")), agent="library-sync", db=db)
            elif kind == "document_topics":
                if _g(row, "catalog_id") and _g(row, "topic_code"):
                    await A.tag_document(A.DocTopicIn(catalog_id=_g(row, "catalog_id"), topic_code=_g(row, "topic_code"),
                                                      note=_g(row, "point of law", "note")), agent="library-sync", db=db)
            n += 1
        except Exception as e:  # noqa: BLE001  one bad row never stops the rest
            await db.rollback()
            log.warning("%s row skipped in %s: %s", kind, path.name, e)
    return n


async def run(db: AsyncSession) -> dict:
    root = Path(get_settings().library_source_root)
    if not root.is_dir():
        return {"files": 0, "rows": 0, "note": f"mirror not found at {root}"}
    files = rows = 0
    sheets: list[tuple[str, Path]] = []
    for top, path in _walk(root):
        stem_key = _key(path.stem)
        if path.suffix.lower() in (".csv", ".xlsx") and stem_key in SHEETS:
            sheets.append((SHEETS[stem_key], path))
            continue
        try:
            await _import_file(db, root, top, path)
            files += 1
            if files % 200 == 0:
                await db.commit()
        except Exception as e:  # noqa: BLE001
            await db.rollback()
            log.warning("file skipped %s: %s", path, e)
    await db.commit()
    # Judges and topics before the rows that point at them
    order = ["judges", "topics", "dockets", "docket_entries", "documents", "document_topics", "resources"]
    for kind, path in sorted(sheets, key=lambda kp: order.index(kp[0])):
        st = path.stat()
        rel = path.relative_to(root).as_posix()
        mf = (await db.execute(select(MirrorFile).where(MirrorFile.path == rel))).scalar_one_or_none()
        if mf and mf.size == st.st_size and mf.mtime == int(st.st_mtime):
            continue
        rows += await _import_sheet(db, kind, path)
        if mf is None:
            mf = MirrorFile(path=rel, size=st.st_size, mtime=int(st.st_mtime))
            db.add(mf)
        mf.size, mf.mtime, mf.status, mf.note = st.st_size, int(st.st_mtime), "imported", f"sheet: {kind}"
        await db.commit()
    return {"files": files, "rows": rows}
