"""Asynchronous SQLAlchemy database setup for PostgreSQL (Phase 4)."""

import logging
from collections.abc import AsyncGenerator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from config import settings

logger = logging.getLogger("dellivery-ndr-rescue.db")


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _normalize_async_url(url: str) -> str:
    """Ensure postgresql:// URLs use asyncpg and convert Neon SSL params safely."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        cleaned = "postgresql+asyncpg://" + cleaned[len("postgres://") :]
    elif cleaned.startswith("postgresql://"):
        cleaned = "postgresql+asyncpg://" + cleaned[len("postgresql://") :]

    parts = urlsplit(cleaned)
    if not parts.query:
        return cleaned

    filtered_params: list[tuple[str, str]] = []
    sslmode_val: str | None = None
    has_ssl = False

    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        key_lower = key.lower()
        if key_lower == "channel_binding":
            continue
        if key_lower == "sslmode":
            sslmode_val = value
            continue
        if key_lower == "ssl":
            has_ssl = True
        filtered_params.append((key, value))

    if sslmode_val and not has_ssl:
        filtered_params.append(("ssl", sslmode_val))

    new_query = urlencode(filtered_params)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


def get_engine() -> AsyncEngine | None:
    """Return the shared async SQLAlchemy engine if DATABASE_URL is configured."""
    global _engine, _session_factory
    if not settings.is_database_configured():
        return None
    if _engine is None:
        url = _normalize_async_url(settings.DATABASE_URL)
        _engine = create_async_engine(
            url,
            echo=False,
            pool_pre_ping=True,
            future=True,
        )
        _session_factory = async_sessionmaker(
            bind=_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        logger.info("Async SQLAlchemy engine initialized (credentials redacted).")
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession] | None:
    """Return the async session factory, initializing the engine if configured."""
    get_engine()
    return _session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session with safe rollback."""
    factory = get_session_factory()
    if factory is None:
        raise HTTPException(
            status_code=503,
            detail="DATABASE_URL is not configured in backend/.env.",
        )

    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Create missing tables without deleting or overwriting existing records."""
    engine = get_engine()
    if engine is None:
        logger.info("Skipping table creation because DATABASE_URL is not configured.")
        return

    # Import models so SQLAlchemy metadata is populated before create_all.
    import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables verified/created successfully.")


async def check_db_connectivity() -> dict:
    """Perform a lightweight SELECT 1 check without exposing DATABASE_URL."""
    if not settings.is_database_configured():
        return {
            "configured": False,
            "connected": False,
            "message": "DATABASE_URL is not set in backend/.env.",
        }
    engine = get_engine()
    if engine is None:
        return {
            "configured": False,
            "connected": False,
            "message": "Database engine could not be initialized.",
        }
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {
            "configured": True,
            "connected": True,
            "message": "Successfully connected to PostgreSQL.",
        }
    except Exception as exc:
        logger.warning("Database connectivity check failed: %s", type(exc).__name__)
        return {
            "configured": True,
            "connected": False,
            "message": f"Database connection failed ({type(exc).__name__}). Check DATABASE_URL and PostgreSQL status.",
        }


async def close_db() -> None:
    """Dispose the async database engine cleanly on application shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
        logger.info("Database engine disposed cleanly.")
