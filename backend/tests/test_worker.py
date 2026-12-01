"""Background jobs: 90-day deletion with warning, 3-hour approval alerts, board purge, inactivity."""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text

from app import worker
from app.db import session as s
from app.models.accounts import Notification, Role, User
from app.models.matters import Matter, MatterStatus, UserDocument
from app.models.publishing import PublishedRecord
from tests.conftest import AGENT, make_user

API = "/api/v1"


async def test_retention_warns_then_deletes(client):
    u = await make_user(client)
    mid = (await client.post(f"{API}/matters", headers=u["h"], json={"title": "Old", "answers": {}})).json()["id"]
    data = b"%PDF old"
    up = (await client.post(f"{API}/documents/upload", headers=u["h"],
                            json={"matter_id": mid, "filename": "a.pdf", "total_bytes": len(data)})).json()["upload_id"]
    await client.put(f"{API}/documents/upload/{up}?offset=0", headers=u["h"], content=data)
    doc = (await client.post(f"{API}/documents/upload/{up}/complete", headers=u["h"])).json()["document_id"]
    async with s._sessionmaker() as db:
        await db.execute(text("UPDATE matters SET purge_after = now() + interval '5 days' WHERE id = :i"), {"i": mid})
        await db.commit()
        await worker.job_retention(db)
        m = await db.get(Matter, uuid.UUID(mid))
        assert m.retention_warning_sent_at is not None and m.status != MatterStatus.PURGED
        await db.execute(text("UPDATE matters SET purge_after = now() - interval '1 minute' WHERE id = :i"), {"i": mid})
        await db.commit()
        await worker.job_retention(db)
        await db.refresh(m)
        d = await db.get(UserDocument, uuid.UUID(doc))
        assert m.status == MatterStatus.PURGED and d.deleted_at is not None
    # the permanent directory entry (title and date) survives
    assert (await client.get(f"{API}/account/requests", headers=u["h"])).json()[0]["title"] == "Old"


async def test_held_items_realert_every_3_hours(client):
    u = await make_user(client)
    async with s._sessionmaker() as db:
        admin = (await db.execute(select(User).where(User.username == u["username"]))).scalar_one()
        admin.role = Role.ADMIN
        await db.commit()
    await client.post("/api/internal/agent/publish", headers=AGENT, json={
        "kind": "article", "slug": "art-1", "title": "Article", "body": "text"})
    async with s._sessionmaker() as db:
        await db.execute(text("UPDATE published_records SET last_alert_at = now() - interval '3 hours 1 minute' WHERE slug='art-1'"))
        await db.commit()
        assert await worker.job_publish_alerts(db) == 1
        assert await worker.job_publish_alerts(db) == 0   # not again until 3 more hours
        r = (await db.execute(select(PublishedRecord).where(PublishedRecord.slug == "art-1"))).scalar_one()
        assert r.alert_count == 2


async def test_inactive_accounts_deactivated_after_a_year(client):
    u = await make_user(client)
    async with s._sessionmaker() as db:
        await db.execute(text("UPDATE users SET last_active_at = now() - interval '366 days' WHERE username = :n"),
                         {"n": u["username"]})
        await db.commit()
        await worker.job_accounts(db)
        user = (await db.execute(select(User).where(User.username == u["username"]))).scalar_one()
        assert user.deactivated_at is not None
