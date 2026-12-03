"""Member-to-member file sharing (GRAM, 2026-12-02).

A member's folder is theirs alone unless they allow someone in. Another member asks (by community
username, for the whole folder or one case); the owner answers:
  - allow once: one viewing session, open for 2 hours from the first look, then closed;
  - allow always: until the owner takes it back;
  - deny.
The owner can also share without being asked, and can revoke at any time. Shared access is view
and download only: nothing can be changed, uploaded or deleted. Every look is logged and shown
to the owner. Looking at someone else's files never moves their 90-day deletion date.
"""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, verified_user
from app.models.accounts import Notification, User
from app.models.matters import FolderShare, Matter, MatterStatus, ShareAccessLog, UserDocument
from app.services import storage
from app.services.audit import audit

router = APIRouter(prefix="/sharing", tags=["sharing"])
ONE_TIME_WINDOW = timedelta(hours=2)


def _now():
    return datetime.now(timezone.utc)


async def _user_by_username(db: AsyncSession, username: str) -> User:
    u = (await db.execute(select(User).where(User.username == username.strip().lstrip("@")))).scalar_one_or_none()
    if not u:
        raise HTTPException(404, "No member with that username.")
    return u


async def _case_title(db, matter_id):
    if not matter_id:
        return "all files"
    m = await db.get(Matter, matter_id)
    return f"the case “{m.title}”" if m else "a case"


def _out(s: FolderShare, owner: str, viewer: str, case: str) -> dict:
    return {"id": str(s.id), "owner": owner, "viewer": viewer, "what": case,
            "matter_id": str(s.matter_id) if s.matter_id else None, "mode": s.mode, "status": s.status,
            "note": s.note, "requested_at": s.requested_at, "decided_at": s.decided_at,
            "expires_at": s.expires_at}


def _active(s: FolderShare) -> bool:
    if s.status != "granted":
        return False
    if s.mode == "one_time" and s.expires_at and s.expires_at < _now():
        return False
    return True


class RequestIn(BaseModel):
    owner_username: str = Field(min_length=2, max_length=40)
    matter_id: uuid.UUID | None = None
    note: str | None = Field(None, max_length=500)


@router.post("/requests", status_code=201)
async def ask(body: RequestIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    owner = await _user_by_username(db, body.owner_username)
    if owner.id == cur.id:
        raise HTTPException(400, "These are already your files.")
    if body.matter_id:
        m = await db.get(Matter, body.matter_id)
        if not m or m.user_id != owner.id:
            raise HTTPException(404, "Not found")
    pending = (await db.execute(select(FolderShare).where(
        FolderShare.owner_id == owner.id, FolderShare.viewer_id == cur.id,
        FolderShare.status == "requested"))).scalars().first()
    if pending:
        raise HTTPException(400, "You already have a request waiting for this member.")
    s = FolderShare(owner_id=owner.id, viewer_id=cur.id, matter_id=body.matter_id, note=body.note, status="requested")
    db.add(s)
    await db.flush()
    db.add(Notification(user_id=owner.id, kind="share_request", send_email=True, link="/sharing",
                        title=f"{cur.user.username} asks to see {await _case_title(db, body.matter_id)}",
                        body=(body.note or "") + "\nAllow once, allow always, or deny on your Sharing page."))
    await audit(db, "share.request", actor_type="user", actor_id=str(cur.id), target_type="folder_share", target_id=str(s.id))
    await db.commit()
    return {"id": str(s.id)}


class GrantIn(BaseModel):
    viewer_username: str = Field(min_length=2, max_length=40)
    matter_id: uuid.UUID | None = None
    mode: str = Field(pattern="^(one_time|permanent)$")


@router.post("/grants", status_code=201)
async def grant(body: GrantIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    """Share without being asked."""
    viewer = await _user_by_username(db, body.viewer_username)
    if viewer.id == cur.id:
        raise HTTPException(400, "These are already your files.")
    if body.matter_id:
        m = await db.get(Matter, body.matter_id)
        if not m or m.user_id != cur.id:
            raise HTTPException(404, "Not found")
    s = FolderShare(owner_id=cur.id, viewer_id=viewer.id, matter_id=body.matter_id, mode=body.mode,
                    status="granted", decided_at=_now())
    db.add(s)
    await db.flush()
    db.add(Notification(user_id=viewer.id, kind="share_granted", send_email=True, link=f"/shared/{s.id}",
                        title=f"{cur.user.username} shared {await _case_title(db, body.matter_id)} with you",
                        body="Once" if body.mode == "one_time" else "Until they take it back"))
    await audit(db, f"share.grant.{body.mode}", actor_type="user", actor_id=str(cur.id),
                target_type="folder_share", target_id=str(s.id))
    await db.commit()
    return {"id": str(s.id)}


class DecideIn(BaseModel):
    decision: str = Field(pattern="^(allow_once|allow_always|deny)$")


@router.post("/{share_id}/decide")
async def decide(share_id: uuid.UUID, body: DecideIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    s = await db.get(FolderShare, share_id)
    if not s or s.owner_id != cur.id:
        raise HTTPException(404, "Not found")
    if s.status != "requested":
        raise HTTPException(400, "Already answered.")
    s.decided_at = _now()
    if body.decision == "deny":
        s.status = "denied"
        title = f"{cur.user.username} did not share their files"
    else:
        s.status, s.mode = "granted", ("one_time" if body.decision == "allow_once" else "permanent")
        title = f"{cur.user.username} shared {await _case_title(db, s.matter_id)} with you"
    db.add(Notification(user_id=s.viewer_id, kind="share_decision", send_email=True,
                        link=f"/shared/{s.id}" if s.status == "granted" else "/sharing", title=title,
                        body=None if s.status == "denied" else
                        ("One viewing session (2 hours from when you open it)." if s.mode == "one_time" else
                         "Until they take it back.")))
    await audit(db, f"share.{body.decision}", actor_type="user", actor_id=str(cur.id),
                target_type="folder_share", target_id=str(s.id))
    await db.commit()
    return {"status": s.status, "mode": s.mode}


@router.post("/{share_id}/revoke")
async def revoke(share_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    s = await db.get(FolderShare, share_id)
    if not s or (s.owner_id != cur.id and s.viewer_id != cur.id):   # a viewer may also give access back
        raise HTTPException(404, "Not found")
    if s.status in ("granted", "requested"):
        s.status = "revoked"
        s.decided_at = _now()
        await audit(db, "share.revoke", actor_type="user", actor_id=str(cur.id),
                    target_type="folder_share", target_id=str(s.id))
        await db.commit()
    return {"status": s.status}


@router.get("")
async def overview(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(FolderShare).where(or_(FolderShare.owner_id == cur.id, FolderShare.viewer_id == cur.id))
                             .order_by(FolderShare.requested_at.desc()).limit(300))).scalars().all()
    names = {}
    for s in rows:
        for uid in (s.owner_id, s.viewer_id):
            if uid not in names:
                names[uid] = (await db.get(User, uid)).username
    out = {"requests_to_me": [], "my_shares": [], "shared_with_me": [], "my_requests": []}
    for s in rows:
        o = _out(s, names[s.owner_id], names[s.viewer_id], await _case_title(db, s.matter_id))
        o["active"] = _active(s)
        if s.owner_id == cur.id:
            if s.status == "requested":
                out["requests_to_me"].append(o)
            else:
                log = (await db.execute(select(ShareAccessLog).where(ShareAccessLog.share_id == s.id)
                                        .order_by(ShareAccessLog.at.desc()).limit(50))).scalars().all()
                o["log"] = [{"action": a.action, "target": a.target, "at": a.at} for a in log]
                out["my_shares"].append(o)
        else:
            (out["shared_with_me"] if s.status == "granted" else out["my_requests"]).append(o)
    return out


# ---------------------------------------------------------------- viewing shared files

async def _use(db: AsyncSession, cur: Current, share_id: uuid.UUID, action: str, target: str | None) -> FolderShare:
    s = await db.get(FolderShare, share_id)
    if not s or s.viewer_id != cur.id:
        raise HTTPException(404, "Not found")
    if s.status == "granted" and s.mode == "one_time":
        if s.first_used_at is None:
            s.first_used_at, s.expires_at = _now(), _now() + ONE_TIME_WINDOW
        elif s.expires_at and s.expires_at < _now():
            s.status = "used"
    if not _active(s):
        await db.commit()
        raise HTTPException(403, "This sharing has ended. Ask the member again if you need another look.")
    db.add(ShareAccessLog(share_id=s.id, action=action, target=target))
    return s


def _matters_q(s: FolderShare):
    q = select(Matter).where(Matter.user_id == s.owner_id, Matter.status != MatterStatus.PURGED)
    return q.where(Matter.id == s.matter_id) if s.matter_id else q


@router.get("/shared/{share_id}")
async def shared_folder(share_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    s = await _use(db, cur, share_id, "list", None)
    owner = await db.get(User, s.owner_id)
    matters = (await db.execute(_matters_q(s).order_by(Matter.updated_at.desc()))).scalars().all()
    out = []
    for m in matters:
        docs = (await db.execute(select(UserDocument).where(UserDocument.matter_id == m.id,
                                                            UserDocument.deleted_at.is_(None)))).scalars().all()
        out.append({"id": str(m.id), "title": m.title, "stage": m.stage, "status": m.status.value,
                    "documents": [{"id": str(d.id), "filename": d.filename, "stage": d.stage.value,
                                   "size": d.size_bytes} for d in docs]})
    await db.commit()
    return {"owner": owner.username, "mode": s.mode, "expires_at": s.expires_at, "matters": out}


@router.get("/shared/{share_id}/documents/{doc_id}")
async def shared_download(share_id: uuid.UUID, doc_id: uuid.UUID, cur: Current = Depends(verified_user),
                          db: AsyncSession = DB):
    d = await db.get(UserDocument, doc_id)
    s = await _use(db, cur, share_id, "download", d.filename if d else None)
    if not d or d.user_id != s.owner_id or d.deleted_at or (s.matter_id and d.matter_id != s.matter_id):
        raise HTTPException(404, "Not found")
    _, key = await storage.folder_key_for(db, s.owner_id)
    data = await storage.read_decrypted(d.storage_path, key)
    await audit(db, "share.download", actor_type="user", actor_id=str(cur.id), target_type="user_document",
                target_id=str(d.id))
    await db.commit()
    return Response(data, media_type=d.mime_type,
                    headers={"Content-Disposition": f'attachment; filename="{d.filename}"'})
