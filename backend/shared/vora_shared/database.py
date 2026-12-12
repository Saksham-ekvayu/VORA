"""Async SQLAlchemy engine / session for the shared Postgres `vora` database."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

_DB_STATE: dict[str, Any] = {
    "engine": None,
    "session_factory": None,
}


class Base(DeclarativeBase):
    """Declarative base for all shared models."""


def connect_db(database_url: str, *_args: Any, **_kwargs: Any) -> None:
    """Create engine, session factory, and ensure tables exist.

    Extra positional/keyword args are ignored for Beanie-era call compatibility
    (`connect_db(uri, [Model, ...])`).
    """
    if _DB_STATE["engine"] is not None:
        return

    engine = create_async_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )
    _DB_STATE["engine"] = engine
    _DB_STATE["session_factory"] = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    import vora_shared.models  # noqa: F401  # pylint: disable=cyclic-import,import-outside-toplevel,unused-import

    # Tables are now managed by Alembic migrations instead of create_all on startup
    # async with _engine.begin() as conn:
    #     await conn.run_sync(Base.metadata.create_all)


async def disconnect_db() -> None:
    engine = _DB_STATE["engine"]
    if engine is not None:
        await engine.dispose()
    _DB_STATE["engine"] = None
    _DB_STATE["session_factory"] = None


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    factory = _DB_STATE["session_factory"]
    if factory is None:
        raise RuntimeError("Database not connected — call connect_db() first")
    return factory


async def get_session() -> AsyncGenerator[AsyncSession]:
    """FastAPI dependency yielding an AsyncSession."""
    factory = get_session_factory()
    async with factory() as session:
        committed = False
        try:
            yield session
            await session.commit()
            committed = True
        finally:
            if not committed:
                await session.rollback()


@asynccontextmanager
async def session_scope() -> AsyncGenerator[AsyncSession]:
    """Async context manager for non-Depends call sites (auth, helpers)."""
    factory = get_session_factory()
    async with factory() as session:
        committed = False
        try:
            yield session
            await session.commit()
            committed = True
        finally:
            if not committed:
                await session.rollback()
