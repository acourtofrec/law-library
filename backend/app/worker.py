"""Background worker. Runs each job on its own schedule and stops cleanly on SIGTERM.

Jobs (Website protocol §2):
- webhooks:    deliver signed webhooks to GRAM, retry with backoff
- notify:      send email/text for notifications that ask for it
- publish:     re-alert the administrator every PUBLISH_ALERT_REPEAT_HOURS for held items
- retention:   warn 14 days before a matter's 90-day deletion; then delete its files
               (the permanent directory and agreements are never touched)
- board:       delete threads after one year with no new post
- accounts:    deactivate accounts after one year of inactivity (records kept)
- uploads:     clear abandoned upload pieces
- deadlines:   reminder notifications N days before each deadline
"""
import asyncio
import logging
import signal
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, select, update

from app.core.config import get_settings
from app.core.crypto import decrypt
from app.db.session import dispose_engine, init_engine
from app.models.accounts import Notification, Role, User
from app.models.community import BoardThread
from app.models.matters import Deadline, Matter, MatterStatus, UploadSession, UserDocument
from app.models.publishing import PublishedRecord, PublishStatus, WebhookDelivery
from app.models.devices import DeviceToken
from app.services import push, storage
from app.services.audit import build_webhook
from app.services.messaging_out import send_email, send_sms

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("worker")


def now() -> datetime:
    return datetime.now(timezone.utc)


async def job_webhooks(db) -> int:
    s = get_settings()
    if not s.gram_webhook_url:
        return 0
    rows = (await db.execute(select(WebhookDelivery).where(
        WebhookDelivery.status == "pending", WebhookDelivery.next_attempt_at <= now()).limit(50))).scalars().all()
    async with httpx.AsyncClient(timeout=10) as client:
        for w in rows:
            body, headers = build_webhook(w.event, w.payload)
            try:
                r = await client.post(s.gram_webhook_url, content=body, headers=headers)
                r.raise_for_status()
                w.status, w.delivered_at = "delivered", now()
            except Exception as e:  # noqa: BLE001
                w.attempts += 1
                w.last_error = str(e)[:500]
                w.next_attempt_at = now() + timedelta(minutes=min(60, 2 ** w.attempts))
                if w.attempts >= 12:
                    w.status = "failed"
    await db.commit()
    return len(rows)


async def job_notify(db) -> int:
    rows = (await db.execute(select(Notification, User).join(User).where(
        Notification.delivered_at.is_(None),
        (Notification.send_email.is_(True)) | (Notification.send_sms.is_(True))).limit(100))).all()
    for n, u in rows:
        try:
            text = f"{n.title}\n\n{n.body or ''}\n\n{get_settings().app_base_url}{n.link or ''}"
            if n.send_email:
                await send_email(decrypt(u.email_encrypted).decode(), n.title, text)
            if n.send_sms and u.phone_verified_at and u.phone_encrypted:
                await send_sms(decrypt(u.phone_encrypted).decode(), n.title[:150])
            if push.enabled():
                toks = (await db.execute(select(DeviceToken.token).where(
                    DeviceToken.user_id == u.id, DeviceToken.disabled_at.is_(None)))).scalars().all()
                for dead in await push.send(list(toks), n.title, n.body, n.link):
                    await db.execute(update(DeviceToken).where(DeviceToken.token == dead).values(disabled_at=now()))
        except Exception as e:  # noqa: BLE001
            log.warning("notify failed %s: %s", n.id, e)
            continue
        n.delivered_at = now()
    await db.commit()
    return len(rows)


async def job_publish_alerts(db) -> int:
    s = get_settings()
    cutoff = now() - timedelta(hours=s.publish_alert_repeat_hours)
    rows = (await db.execute(select(PublishedRecord).where(
        PublishedRecord.status == PublishStatus.PENDING_APPROVAL, PublishedRecord.last_alert_at <= cutoff))).scalars().all()
    admins = (await db.execute(select(User.id).where(User.role == Role.ADMIN))).scalars().all()
    for r in rows:
        r.last_alert_at, r.alert_count = now(), r.alert_count + 1
        for uid in admins:
            db.add(Notification(user_id=uid, kind="publish_approval", send_email=True, send_sms=True,
                                title=f"Still waiting for approval ({r.alert_count}): {r.title[:100]}",
                                link="/admin/publish-queue"))
    await db.commit()
    return len(rows)


async def job_retention(db) -> int:
    s = get_settings()
    warn_at = now() + timedelta(days=s.retention_warning_days)
    to_warn = (await db.execute(select(Matter).where(
        Matter.status != MatterStatus.PURGED, Matter.purge_after <= warn_at, Matter.purge_after > now(),
        Matter.retention_warning_sent_at.is_(None)))).scalars().all()
    for m in to_warn:
        m.retention_warning_sent_at = now()
        db.add(Notification(user_id=m.user_id, kind="retention_warning", send_email=True,
                            title=f"Your folder '{m.title[:60]}' will be deleted on {m.purge_after:%B %d, %Y}",
                            body="Open the matter or download your files to keep them. Any activity resets the 90 days.",
                            link=f"/matters/{m.id}"))
    due = (await db.execute(select(Matter).where(Matter.status != MatterStatus.PURGED,
                                                 Matter.purge_after <= now()))).scalars().all()
    for m in due:
        docs = (await db.execute(select(UserDocument).where(UserDocument.matter_id == m.id,
                                                            UserDocument.deleted_at.is_(None)))).scalars().all()
        for d in docs:
            await storage.delete_user_file(d.storage_path)
            d.deleted_at = now()
        m.status, m.purged_at = MatterStatus.PURGED, now()
    await db.commit()
    return len(due)


async def job_board(db) -> int:
    res = await db.execute(delete(BoardThread).where(BoardThread.purge_after <= now()))
    await db.commit()
    return res.rowcount or 0


async def job_accounts(db) -> int:
    cutoff = now() - timedelta(days=get_settings().account_inactivity_days)
    res = await db.execute(update(User).where(User.deactivated_at.is_(None), User.last_active_at < cutoff,
                                              User.role.in_([Role.USER]))
                           .values(deactivated_at=now()))
    await db.commit()
    return res.rowcount or 0


async def job_uploads(db) -> int:
    rows = (await db.execute(select(UploadSession).where(UploadSession.status == "open",
                                                         UploadSession.expires_at <= now()))).scalars().all()
    for u in rows:
        p = storage.part_path(u.id)
        await asyncio.to_thread(lambda: p.unlink(missing_ok=True))
        u.status = "aborted"
    await db.commit()
    return len(rows)


async def job_deadlines(db) -> int:
    today = now().date()
    rows = (await db.execute(select(Deadline).where(Deadline.completed_at.is_(None), Deadline.due_on >= today))).scalars().all()
    n = 0
    for d in rows:
        days_left = (d.due_on - today).days
        if days_left in (d.reminders or []):
            tag = f"deadline:{d.id}:{days_left}"
            exists = (await db.execute(select(Notification.id).where(Notification.link == f"/deadlines#{tag}"))).first()
            if not exists:
                db.add(Notification(user_id=d.user_id, kind="deadline", send_email=True, link=f"/deadlines#{tag}",
                                    title=f"{d.title}: due in {days_left} day(s), {d.due_on:%B %d, %Y}"))
                n += 1
    await db.commit()
    return n


async def job_research_alerts(db) -> int:
    """Citation, saved-search and docket alerts (2026-12-01 gap list). One message per alert per run,
    listing what is new since the last check."""
    from sqlalchemy import func as _f
    from app.models.library import Citation, LibraryDocument
    from app.models.research import DocketEntry, ResearchAlert
    alerts = (await db.execute(select(ResearchAlert).where(ResearchAlert.active.is_(True)))).scalars().all()
    n = 0
    t = now()
    for a in alerts:
        since = a.last_checked_at
        items: list[str] = []
        link = None
        if a.kind == "citation" and a.document_id:
            rows = (await db.execute(select(LibraryDocument.title, LibraryDocument.standard_citation)
                                     .join(Citation, Citation.citing_document_id == LibraryDocument.id)
                                     .where(Citation.cited_document_id == a.document_id, Citation.created_at > since)
                                     .limit(20))).all()
            items = [f"{ti} {c or ''}".strip() for ti, c in rows]
            link = f"/cases/{a.document_id}"
        elif a.kind == "search" and a.query:
            ts = _f.websearch_to_tsquery("english", a.query)
            rows = (await db.execute(select(LibraryDocument.title, LibraryDocument.standard_citation).where(
                LibraryDocument.search_vector.op("@@")(ts), LibraryDocument.added_at > since).limit(20))).all()
            items = [f"{ti} {c or ''}".strip() for ti, c in rows]
            link = f"/search?q={a.query}"
        elif a.kind == "docket" and a.docket_id:
            rows = (await db.execute(select(DocketEntry.entry_number, DocketEntry.description).where(
                DocketEntry.docket_id == a.docket_id, DocketEntry.created_at > since)
                .order_by(DocketEntry.entry_number).limit(20))).all()
            items = [f"#{num}: {desc[:160]}" for num, desc in rows]
            link = f"/dockets/{a.docket_id}"
        a.last_checked_at = t
        if items:
            db.add(Notification(user_id=a.user_id, kind="research_alert", send_email=True, link=link,
                                title=a.label, body="\n".join(items)))
            n += 1
    await db.commit()
    return n


async def job_ocr(db) -> int:
    """Reads the text of new scans and photos (2026-12-02)."""
    from app.services import ocr
    return await ocr.run(db)


async def job_library_sync(db) -> int:
    """Picks up new and changed library files from the Drive mirror (2026-12-01)."""
    from app.services import library_sync
    r = await library_sync.run(db)
    return r.get("files", 0) + r.get("rows", 0)


SCHEDULE = [  # (job, every N seconds)
    (job_webhooks, 30), (job_notify, 30), (job_publish_alerts, 300), (job_retention, 3600),
    (job_board, 3600), (job_accounts, 86400), (job_uploads, 3600), (job_deadlines, 3600),
    (job_research_alerts, 900), (job_library_sync, 3600), (job_ocr, 120),
]


async def main() -> None:
    init_engine()
    from app.db import session as sess
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    last: dict = {}
    log.info("worker started")
    while not stop.is_set():
        for job, every in SCHEDULE:
            if stop.is_set():
                break
            t = loop.time()
            if t - last.get(job.__name__, -1e9) < every:
                continue
            last[job.__name__] = t
            try:
                async with sess._sessionmaker() as db:
                    n = await job(db)
                if n:
                    log.info("%s: %s", job.__name__, n)
            except Exception:  # noqa: BLE001
                log.exception("%s failed", job.__name__)
        try:
            await asyncio.wait_for(stop.wait(), timeout=5)
        except asyncio.TimeoutError:
            pass
    await dispose_engine()
    log.info("worker stopped cleanly")


if __name__ == "__main__":
    asyncio.run(main())
