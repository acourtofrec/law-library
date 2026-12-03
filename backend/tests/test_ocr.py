"""Phone scans (image-only PDFs) and photos get their text read and saved, encrypted."""
from pathlib import Path

import pytest

from tests.conftest import AGENT, make_user

API = "/api/v1"
HERE = Path(__file__).parent


@pytest.mark.parametrize("fname", ["fixtures_scan.pdf", "fixtures_photo.jpg"])
async def test_scan_is_read(client, fname):
    from app.db import session as s
    from app.services import ocr
    if not ocr.available():
        pytest.skip("tesseract not installed")
    u = await make_user(client)
    mid = (await client.post(f"{API}/matters", headers=u["h"], json={
        "title": "Housing", "jurisdiction_code": "CT", "answers": {"issue": "eviction"}})).json()["id"]
    data = (HERE / fname).read_bytes()
    up = (await client.post(f"{API}/documents/upload", headers=u["h"],
                            json={"matter_id": mid, "filename": fname, "total_bytes": len(data)})).json()["upload_id"]
    await client.put(f"{API}/documents/upload/{up}?offset=0", headers=u["h"], content=data)
    doc = (await client.post(f"{API}/documents/upload/{up}/complete", headers=u["h"])).json()["document_id"]
    for _ in range(10):   # earlier tests leave other uploads in the queue
        async with s._sessionmaker() as db:
            await ocr.run(db)
        if (await client.get(f"{API}/matters/{mid}", headers=u["h"])).json()["documents"][0]["ocr"] != "pending":
            break
    m = (await client.get(f"{API}/matters/{mid}", headers=u["h"])).json()
    assert m["documents"][0]["ocr"] == "done"
    unlock = (await client.post(f"/api/internal/agent/matters/{mid}/unlock", headers=AGENT,
                                json={"agent": "intake", "purpose": "evaluate"})).json()["unlock_id"]
    t = (await client.get(f"/api/internal/agent/matters/{mid}/documents/{doc}/text", headers=AGENT,
                          params={"unlock_id": unlock})).json()
    assert "APPEARANCE" in t["text"].upper()
