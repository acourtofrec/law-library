"""FastAPI application (stage 1: health checks only; full API arrives in stage 2)."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import dispose_engine, engine, init_engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_engine()
    yield
    await dispose_engine()  # clean shutdown on SIGTERM (UPS stop -t 15)


settings = get_settings()
app = FastAPI(title=settings.app_site_name, lifespan=lifespan, docs_url=None, redoc_url=None)


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict:
    async with engine().connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ready"}
