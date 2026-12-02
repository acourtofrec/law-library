"""Community board: every account may read; posting needs the board rules
accepted (separate checkbox, agreement code BRD). Usernames only. Each new post
moves the thread's deletion date one year out (2026-11-29). GRAM moderates;
the bot moderates under the written rules."""
import re
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, optional_user, require_moderator, verified_user
from app.core.config import get_settings
from app.models.accounts import Notification, User
from app.models.agreements import AgreementAcceptance, AgreementVersion
from app.models.community import (
    BoardBlock, BoardCategory, BoardLike, BoardMention, BoardPost, BoardReport, BoardRule, BoardThread, ModerationAction,
)

router = APIRouter(prefix="/board", tags=["board"])
MENTION_RE = re.compile(r"@([A-Za-z0-9_.-]{3,40})")


def _year() -> timedelta:
    return timedelta(days=get_settings().board_thread_inactivity_days)


async def _require_rules(db: AsyncSession, cur: Current) -> None:
    ok = (await db.execute(select(AgreementAcceptance.id).join(AgreementVersion).where(
        AgreementAcceptance.user_id == cur.id, AgreementVersion.code == "BRD"))).first()
    if not ok:
        raise HTTPException(409, {"code": "agreement_required", "agreement": "BRD"})


async def _mentions(db: AsyncSession, post: BoardPost, thread: BoardThread, author: str) -> None:
    for name in set(MENTION_RE.findall(post.body)):
        u = (await db.execute(select(User).where(User.username == name))).scalar_one_or_none()
        if u:
            db.add(BoardMention(post_id=post.id, mentioned_user_id=u.id))
            db.add(Notification(user_id=u.id, kind="board_mention", title=f"@{author} mentioned you",
                                link=f"/board/threads/{thread.id}"))


@router.get("/categories")
async def categories(db: AsyncSession = DB):
    rows = (await db.execute(select(BoardCategory).order_by(BoardCategory.kind, BoardCategory.position))).scalars()
    return [{"id": str(c.id), "kind": c.kind, "code": c.code, "name_key": c.name_key} for c in rows]


@router.get("/rules")
async def rules(language: str = "en", db: AsyncSession = DB):
    latest = (await db.execute(select(func.max(BoardRule.version)))).scalar()
    rows = (await db.execute(select(BoardRule).where(BoardRule.version == latest, BoardRule.language == language)
                             .order_by(BoardRule.number))).scalars()
    return {"version": latest, "rules": [{"number": r.number, "text": r.text} for r in rows]}


@router.get("/categories/{cat_id}/threads")
async def threads(cat_id: uuid.UUID, page: int = 1, db: AsyncSession = DB):
    rows = (await db.execute(select(BoardThread, User.username).outerjoin(User, User.id == BoardThread.author_id)
                             .where(BoardThread.category_id == cat_id, BoardThread.removed_at.is_(None))
                             .order_by(BoardThread.last_post_at.desc()).offset((page - 1) * 30).limit(30))).all()
    return [{"id": str(t.id), "title": t.title, "author": u, "last_post_at": t.last_post_at, "locked": t.locked}
            for t, u in rows]


class ThreadIn(BaseModel):
    category_id: uuid.UUID
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=1, max_length=20000)


@router.post("/threads", status_code=201)
async def new_thread(body: ThreadIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    await _require_rules(db, cur)
    now = datetime.now(timezone.utc)
    t = BoardThread(category_id=body.category_id, author_id=cur.id, title=body.title,
                    last_post_at=now, purge_after=now + _year())
    db.add(t)
    await db.flush()
    p = BoardPost(thread_id=t.id, author_id=cur.id, body=body.body)
    db.add(p)
    await db.flush()
    await _mentions(db, p, t, cur.user.username)
    await db.commit()
    return {"id": str(t.id)}


@router.get("/threads/{thread_id}")
async def get_thread(thread_id: uuid.UUID, db: AsyncSession = DB, cur: Current | None = Depends(optional_user)):
    t = await db.get(BoardThread, thread_id)
    if not t or t.removed_at:
        raise HTTPException(404, "Not found")
    likes = select(BoardLike.post_id, func.count().label("n")).group_by(BoardLike.post_id).subquery()
    rows = (await db.execute(
        select(BoardPost, User.username, likes.c.n).outerjoin(User, User.id == BoardPost.author_id)
        .outerjoin(likes, likes.c.post_id == BoardPost.id)
        .where(BoardPost.thread_id == t.id).order_by(BoardPost.created_at))).all()
    blocked = set()
    if cur:
        blocked = set((await db.execute(select(BoardBlock.blocked_user_id).where(BoardBlock.user_id == cur.id))).scalars())
    rows = [r for r in rows if r[0].author_id not in blocked]
    return {"id": str(t.id), "title": t.title, "locked": t.locked, "posts": [
        {"id": str(p.id), "author": "Board assistant (AI)" if p.is_bot else u,
         "body": "[removed by moderator]" if p.removed_at else p.body, "removed": bool(p.removed_at),
         "likes": n or 0, "created_at": p.created_at} for p, u, n in rows]}


class PostIn(BaseModel):
    body: str = Field(min_length=1, max_length=20000)


@router.post("/threads/{thread_id}/posts", status_code=201)
async def reply(thread_id: uuid.UUID, body: PostIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    await _require_rules(db, cur)
    t = await db.get(BoardThread, thread_id)
    if not t or t.removed_at or t.locked:
        raise HTTPException(404, "Thread closed or not found")
    p = BoardPost(thread_id=t.id, author_id=cur.id, body=body.body)
    db.add(p)
    now = datetime.now(timezone.utc)
    t.last_post_at, t.purge_after = now, now + _year()   # every post resets the year
    await db.flush()
    await _mentions(db, p, t, cur.user.username)
    if t.author_id and t.author_id != cur.id:
        db.add(Notification(user_id=t.author_id, kind="board_reply", title=f"New reply: {t.title[:80]}",
                            link=f"/board/threads/{t.id}"))
    await db.commit()
    return {"id": str(p.id)}


@router.post("/users/{username}/block")
async def block(username: str, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    """Hide everything this user posts, for you only."""
    other = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if not other or other.id == cur.id:
        raise HTTPException(404, "Not found")
    await db.execute(insert(BoardBlock).values(id=uuid.uuid4(), user_id=cur.id, blocked_user_id=other.id)
                     .on_conflict_do_nothing())
    await db.commit()
    return {"blocked": username}


@router.delete("/users/{username}/block")
async def unblock(username: str, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    from sqlalchemy import delete
    other = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if other:
        await db.execute(delete(BoardBlock).where(BoardBlock.user_id == cur.id, BoardBlock.blocked_user_id == other.id))
        await db.commit()
    return {"blocked": False}


@router.post("/posts/{post_id}/like")
async def like(post_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    await db.execute(insert(BoardLike).values(id=uuid.uuid4(), post_id=post_id, user_id=cur.id).on_conflict_do_nothing())
    await db.commit()
    return {"liked": True}


class ReportIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


@router.post("/posts/{post_id}/report", status_code=201)
async def report(post_id: uuid.UUID, body: ReportIn, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    db.add(BoardReport(post_id=post_id, reporter_id=cur.id, reason=body.reason))
    await db.commit()
    return {"reported": True}


class ModIn(BaseModel):
    action: str = Field(pattern="^(remove|restore|lock|unlock)$")
    target: str = Field(pattern="^(post|thread)$")
    rule_number: int | None = None
    note: str | None = None


@router.post("/moderate/{target_id}")
async def moderate(target_id: uuid.UUID, body: ModIn, cur: Current = Depends(require_moderator), db: AsyncSession = DB):
    now = datetime.now(timezone.utc)
    obj = await db.get(BoardPost if body.target == "post" else BoardThread, target_id)
    if not obj:
        raise HTTPException(404, "Not found")
    if body.action == "remove":
        obj.removed_at, obj.removed_reason = now, f"Rule {body.rule_number}" if body.rule_number else body.note
    elif body.action == "restore":
        obj.removed_at = obj.removed_reason = None
    elif body.target == "thread":
        obj.locked = body.action == "lock"
    db.add(ModerationAction(target_type=body.target, target_id=target_id, action=body.action,
                            rule_number=body.rule_number, actor=cur.user.username, note=body.note))
    await db.commit()
    return {"ok": True}


@router.get("/reports")
async def open_reports(cur: Current = Depends(require_moderator), db: AsyncSession = DB):
    rows = (await db.execute(select(BoardReport).where(BoardReport.status == "open").order_by(BoardReport.created_at))).scalars()
    return [{"id": str(r.id), "post_id": str(r.post_id), "reason": r.reason, "created_at": r.created_at} for r in rows]
