"""FastAPI application."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.internal import agent
from app.api.v1 import account, admin, auth, billing, board, library, matters, messages, public, research, services, sharing, special_master
from app.core.config import get_settings
from app.db.session import dispose_engine, engine, init_engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_engine()
    yield
    await dispose_engine()  # clean shutdown on SIGTERM (UPS: docker compose stop -t 15)


settings = get_settings()
app = FastAPI(title=settings.app_site_name, lifespan=lifespan,
              docs_url=None if settings.is_production else "/api/docs", redoc_url=None,
              openapi_url=None if settings.is_production else "/api/openapi.json")

if settings.cors_allowed_origins:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_allowed_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Cache-Control", "no-store")
    # Streaming responses must not be buffered by proxies (Brief Part 2, A)
    if response.headers.get("content-type", "").startswith("text/event-stream"):
        response.headers["X-Accel-Buffering"] = "no"
    return response


for r in (public.router, auth.router, account.router, library.router, matters.router, billing.router,
          board.router, special_master.router, messages.router, admin.router, research.router, sharing.router, services.router):
    app.include_router(r, prefix="/api/v1")
app.include_router(agent.router, prefix="/api")


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict:
    async with engine().connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ready"}
