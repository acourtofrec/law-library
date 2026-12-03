"""OCR for uploaded scans and phone photos (GRAM, 2026-12-02).

Phone scans arrive as PDFs made of photos (no text) or as JPEG/PNG images. The worker reads each new
upload: if it already has text, nothing is done; otherwise every page image goes through Tesseract
and the text is saved, encrypted with the member's own folder key, next to the file. GRAM's agents
read that text after they unlock the matter. Every unlock by the OCR step is logged like any agent's.
"""
import asyncio
import io
import logging
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("ocr")


def available() -> bool:
    return shutil.which("tesseract") is not None


def _tesseract(image: bytes, suffix: str) -> str:
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / f"page{suffix}"
        src.write_bytes(image)
        r = subprocess.run(["tesseract", str(src), "stdout", "-l", "eng", "--psm", "1"],
                           capture_output=True, timeout=180, check=False)
        return r.stdout.decode("utf8", "replace")


def extract(data: bytes, mime: str) -> tuple[str, str]:
    """-> (status, text)"""
    if mime in ("image/jpeg", "image/png"):
        if not available():
            return "pending", ""
        t = _tesseract(data, ".jpg" if mime == "image/jpeg" else ".png")
        return ("done" if t.strip() else "no_text"), t
    if mime != "application/pdf":
        return "not_applicable", ""
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    layer = "\n".join((p.extract_text() or "") for p in reader.pages)
    if len(layer.strip()) > 100 * max(1, len(reader.pages)) // 2:
        return "text_layer", layer
    if not available():
        return "pending", ""
    pages = []
    for i, page in enumerate(reader.pages, 1):
        texts = []
        for img in page.images:
            suffix = Path(img.name).suffix or ".png"
            texts.append(_tesseract(img.data, suffix))
        pages.append(f"--- page {i} ---\n" + "\n".join(texts))
    text = "\n".join(pages)
    return ("done" if text.replace("--- page", "").strip(" \n-0123456789") else "no_text"), text


async def run(db) -> int:
    from sqlalchemy import select
    from app.models.matters import FolderKey, KeyUnlockEvent, UserDocument
    from app.services import storage
    docs = (await db.execute(select(UserDocument).where(UserDocument.ocr_status == "pending",
                                                        UserDocument.origin == "upload",
                                                        UserDocument.deleted_at.is_(None)).limit(25))).scalars().all()
    n = 0
    for d in docs:
        fk, key = await storage.folder_key_for(db, d.user_id)
        ev = KeyUnlockEvent(folder_key_id=fk.id, matter_id=d.matter_id, agent="ocr", purpose=f"read text of {d.filename}")
        db.add(ev)
        await db.flush()
        try:
            data = await storage.read_decrypted(d.storage_path, key)
            status, text = await asyncio.to_thread(extract, data, d.mime_type)
            if status == "pending":        # Tesseract not installed: try again later
                ev.relocked_at = datetime.now(timezone.utc)
                continue
            if text.strip() and status in ("done", "text_layer"):
                d.ocr_text_path = await storage.write_encrypted_named(d.user_id, f"{d.id}.text.bin", text.encode(), key)
            d.ocr_status = status
            n += 1
        except Exception as e:  # noqa: BLE001
            log.warning("OCR failed for %s: %s", d.id, e)
            d.ocr_status = "failed"
        ev.relocked_at = datetime.now(timezone.utc)
        await db.commit()
    return n
