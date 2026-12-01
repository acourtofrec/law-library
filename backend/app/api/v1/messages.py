"""Message threads (member to GRAM, special master, Chat Now history). Bodies are encrypted."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Current, verified_user
from app.core.crypto import decrypt, encrypt
from app.models.messaging import Message, MessageThread
from app.services.audit import notify_gram

router = APIRouter(prefix="/messages", tags=["messages"])


@router.get("/threads")
async def threads(cur: Current = Depends(verified_user), db: AsyncSession = DB):
    rows = (await db.execute(select(MessageThread).where(MessageThread.user_id == cur.id)
                             .order_by(MessageThread.last_message_at.desc().nulls_last()))).scalars()
    return [{"id": str(t.id), "kind": t.kind, "subject": t.subject, "last_message_at": t.last_message_at} for t in rows]


class NewThread(BaseModel):
    kind: str = Field(pattern="^(gram|special_master|chat_now)$")
    subject: str | None = Field(None, max_length=200)
    matter_id: uuid.UUID | None = None
    body: str = Field(min_length=1, max_length=20000)


@router.post("/threads", status_code=201)
async def new_thread(body: NewThread, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    now = datetime.now(timezone.utc)
    t = MessageThread(user_id=cur.id, matter_id=body.matter_id, kind=body.kind, subject=body.subject,
                      last_message_at=now)
    db.add(t)
    await db.flush()
    db.add(Message(thread_id=t.id, sender_kind="user", sender_user_id=cur.id, body_encrypted=encrypt(body.body)))
    if body.kind in ("gram", "chat_now"):
        await notify_gram(db, "message.new", {"thread_id": str(t.id)})
    await db.commit()
    return {"id": str(t.id)}


@router.get("/threads/{thread_id}")
async def read_thread(thread_id: uuid.UUID, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    t = await db.get(MessageThread, thread_id)
    if not t or t.user_id != cur.id:
        raise HTTPException(404, "Not found")
    rows = (await db.execute(select(Message).where(Message.thread_id == t.id).order_by(Message.created_at))).scalars()
    return {"id": str(t.id), "kind": t.kind, "subject": t.subject, "messages": [
        {"id": str(m.id), "from": m.sender_kind, "body": decrypt(m.body_encrypted).decode(),
         "created_at": m.created_at} for m in rows]}


class Reply(BaseModel):
    body: str = Field(min_length=1, max_length=20000)


@router.post("/threads/{thread_id}", status_code=201)
async def reply(thread_id: uuid.UUID, body: Reply, cur: Current = Depends(verified_user), db: AsyncSession = DB):
    t = await db.get(MessageThread, thread_id)
    if not t or t.user_id != cur.id:
        raise HTTPException(404, "Not found")
    db.add(Message(thread_id=t.id, sender_kind="user", sender_user_id=cur.id, body_encrypted=encrypt(body.body)))
    t.last_message_at = datetime.now(timezone.utc)
    if t.kind in ("gram", "chat_now"):
        await notify_gram(db, "message.new", {"thread_id": str(t.id)})
    await db.commit()
    return {"ok": True}
