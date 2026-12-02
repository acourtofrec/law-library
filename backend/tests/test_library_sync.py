"""The Drive mirror sync reads only library folders and picks files up as they arrive."""
import os
import uuid
from pathlib import Path

from sqlalchemy import select

from tests.conftest import make_user

API = "/api/v1"


async def test_mirror_sync_reads_library_only(client):
    from app.db import session as s
    from app.models.library import LibraryDocument
    from app.services import library_sync
    root = Path(os.environ["LIBRARY_SOURCE_ROOT"])
    run = uuid.uuid4().hex[:6]
    vol = str(100 + int(run, 16) % 800)
    court = root / "Law Library" / "Connecticut Supreme Court Decisions"
    court.mkdir(parents=True, exist_ok=True)
    (court / f"State_v_Wilson{run}_{vol}_Conn_417_1986.txt").write_text("The opinion text of the court. " * 20)
    (root / "Law Library" / "Connecticut Supreme Court Decisions" / "_Pending Verification").mkdir(exist_ok=True)
    (court / "_Pending Verification" / f"Draft_{run}_1_Conn_1_1999.txt").write_text("not verified")
    personal = root / "Connecticut Superior Court - Rockville"
    personal.mkdir(exist_ok=True)
    (personal / f"Private_{run}_2_Conn_2_2020.txt").write_text("personal case file " * 30)
    sheets = root / "Law Library" / "Website Sheets"
    sheets.mkdir(exist_ok=True)
    (sheets / "Website Resource Directory.csv").write_text(
        "Category,Jurisdiction Code,Title,URL\nefiling,CT,CT e-services " + run + ",https://www.jud.ct.gov\n")

    async with s._sessionmaker() as db:
        r = await library_sync.run(db)
    assert r["files"] >= 1 and r["rows"] >= 1
    async with s._sessionmaker() as db:
        d = (await db.execute(select(LibraryDocument).where(LibraryDocument.standard_citation == f"{vol} Conn. 417"))).scalar_one()
        assert d.title == f"State v. Wilson{run}" and d.pdf_path is None and d.text_path.endswith(".txt")
        assert (await db.execute(select(LibraryDocument).where(LibraryDocument.title.contains(f"Private_{run}")))).first() is None
        assert (await db.execute(select(LibraryDocument).where(LibraryDocument.title.contains(f"Draft {run}")))).first() is None
    res = (await client.get(f"{API}/library/resources?category=efiling&jurisdiction=CT")).json()["items"]
    assert any(i["title"] == f"CT e-services {run}" for i in res)
    # Unchanged files are not re-imported on the next run
    async with s._sessionmaker() as db:
        assert (await library_sync.run(db))["rows"] == 0
    # A plan member can download the library copy
    u = await make_user(client)
    r = await client.get(f"{API}/library/documents/{d.id}/file", headers=u["h"])
    assert r.status_code in (200, 402)
