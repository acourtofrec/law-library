"""Async database engine. Created inside the app's lifespan (Brief Part 2, C)."""
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def init_engine() -> AsyncEngine:
    global _engine, _sessionmaker
    _engine = create_async_engine(
        get_settings().database_url,
        pool_pre_ping=True,   # drop dead connections after power or network blips
        pool_recycle=1800,
        pool_use_lifo=True,
        pool_size=10,
        max_overflow=20,
    )
    _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


async def dispose_engine() -> None:
    if _engine is not None:
        await _engine.dispose()


async def get_session() -> AsyncIterator[AsyncSession]:
    assert _sessionmaker is not None, "Engine not initialised"
    async with _sessionmaker() as session:
        yield session


def engine() -> AsyncEngine:
    assert _engine is not None, "Engine not initialised"
    return _engine
