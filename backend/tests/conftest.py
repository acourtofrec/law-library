"""Test setup: a throwaway database migrated to head, and an in-process client."""
import os
import subprocess
import sys
import tempfile
import uuid

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://cor_app:cor_app@127.0.0.1:5433/cor_test")
os.environ.update({
    "DATABASE_URL": TEST_DB, "APP_ENV": "test",
    "PII_ENCRYPTION_KEY": "11" * 32, "FOLDER_MASTER_KEY": "22" * 32, "LOOKUP_HASH_PEPPER": "pepper",
    "APP_SECRET_KEY": "secret", "AGENT_MASTER_KEY": "agent-key", "ARCHIVE_ROOT": tempfile.mkdtemp(), "LIBRARY_SOURCE_ROOT": tempfile.mkdtemp(),
    "JITSI_APP_SECRET": "jitsi", "JITSI_PUBLIC_URL": "https://meet.example",
})

import asyncpg  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    import asyncio

    async def reset():
        conn = await asyncpg.connect(TEST_DB.replace("+asyncpg", "").replace("/cor_test", "/postgres"))
        await conn.execute("DROP DATABASE IF EXISTS cor_test WITH (FORCE)")
        await conn.execute("CREATE DATABASE cor_test")
        await conn.close()
    asyncio.run(reset())
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True,
                   cwd=os.path.dirname(os.path.dirname(__file__)))
    yield


@pytest_asyncio.fixture(scope="session")
async def app():
    from app.db.session import init_engine
    from app.main import app as fastapi_app
    init_engine()
    yield fastapi_app


@pytest_asyncio.fixture
async def client(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


AGENT = {"Authorization": "Bearer agent-key"}


async def publish_agreement(code: str) -> str:
    import hashlib
    from datetime import datetime, timezone
    from app.db import session as s
    from app.models.agreements import AgreementVersion
    async with s._sessionmaker() as db:
        from sqlalchemy import select
        v = (await db.execute(select(AgreementVersion).where(AgreementVersion.code == code))).scalars().first()
        if v:
            return str(v.id)
        v = AgreementVersion(code=code, version=1, language="en", title=code, body=f"{code} text",
                             body_sha256=hashlib.sha256(code.encode()).hexdigest(), published_at=datetime.now(timezone.utc))
        db.add(v)
        await db.commit()
        return str(v.id)


def last_code(to_contains: str | None = None) -> str:
    import re
    from app.services.messaging_out import SENT_LOG
    for m in reversed(SENT_LOG):
        if to_contains is None or to_contains in m["to"]:
            return re.search(r"(\d{6})", m["body"]).group(1)
    raise AssertionError("no code sent")


async def make_user(client, *, verify=True) -> dict:
    ag1 = await publish_agreement("AG1")
    n = uuid.uuid4().hex[:8]
    email, pw = f"u{n}@example.com", "correct horse battery"
    r = await client.post("/api/v1/auth/register", json={
        "email": email, "password": pw, "username": f"user_{n}", "age_confirmed": True,
        "agreement_version_id": ag1})
    assert r.status_code == 201, r.text
    if verify:
        r = await client.post("/api/v1/auth/verify-email", json={"email": email, "code": last_code(email)})
        assert r.status_code == 200
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    client.cookies.clear()
    return {"email": email, "password": pw, "username": f"user_{n}",
            "h": {"Authorization": f"Bearer {tok}"}, "factor": r.json()["second_factor"]}
