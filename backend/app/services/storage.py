"""User folders on the archive drive, encrypted with each user's own key.

Layout: {ARCHIVE_ROOT}/users/{user_id}/{document_id}.bin  (AES-GCM, folder key)
        {ARCHIVE_ROOT}/uploads/{upload_session_id}.part (temporary, plain, deleted on completion)
"""
import asyncio
import hashlib
import os
import shutil
import uuid
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import new_folder_key, unwrap_folder_key, wrap_folder_key
from app.models.matters import FolderKey


def root() -> Path:
    return Path(get_settings().archive_root)


def part_path(upload_id: uuid.UUID) -> Path:
    p = root() / "uploads"
    p.mkdir(parents=True, exist_ok=True)
    return p / f"{upload_id}.part"


def user_dir(user_id: uuid.UUID) -> Path:
    p = root() / "users" / str(user_id)
    p.mkdir(parents=True, exist_ok=True)
    return p


async def folder_key_for(db: AsyncSession, user_id: uuid.UUID) -> tuple[FolderKey, bytes]:
    fk = (await db.execute(select(FolderKey).where(FolderKey.user_id == user_id))).scalar_one_or_none()
    if fk is None:
        raw = new_folder_key()
        fk = FolderKey(user_id=user_id, wrapped_key=wrap_folder_key(raw))
        db.add(fk)
        await db.flush()
        return fk, raw
    return fk, unwrap_folder_key(fk.wrapped_key)


def _encrypt_to(path: Path, data: bytes, key: bytes) -> None:
    nonce = os.urandom(12)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(nonce + AESGCM(key).encrypt(nonce, data, None))
    tmp.replace(path)


async def write_encrypted(user_id: uuid.UUID, doc_id: uuid.UUID, data: bytes, key: bytes) -> tuple[str, str]:
    path = user_dir(user_id) / f"{doc_id}.bin"
    await asyncio.to_thread(_encrypt_to, path, data, key)
    return str(path.relative_to(root())), hashlib.sha256(data).hexdigest()


def _decrypt(path: Path, key: bytes) -> bytes:
    blob = path.read_bytes()
    return AESGCM(key).decrypt(blob[:12], blob[12:], None)


async def read_decrypted(relative: str, key: bytes) -> bytes:
    return await asyncio.to_thread(_decrypt, root() / relative, key)


async def delete_user_file(relative: str) -> None:
    p = root() / relative
    await asyncio.to_thread(lambda: p.unlink(missing_ok=True))


async def delete_user_folder(user_id: uuid.UUID) -> None:
    p = root() / "users" / str(user_id)
    await asyncio.to_thread(lambda: shutil.rmtree(p, ignore_errors=True))


async def write_encrypted_named(user_id: uuid.UUID, name: str, data: bytes, key: bytes) -> str:
    """Same as write_encrypted, for companion files such as OCR text."""
    path = user_dir(user_id) / name
    await asyncio.to_thread(_encrypt_to, path, data, key)
    return str(path.relative_to(root()))
