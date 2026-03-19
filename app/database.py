"""
Async database engine and session management.

Provides:
- An async SQLAlchemy engine bound to the configured DATABASE_URL.
- An async session factory for creating scoped sessions.
- A FastAPI dependency (`get_db`) that yields a session per request.
"""

import logging
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

logger = logging.getLogger(__name__)

# Create the async engine.
# `echo=True` when DEBUG is on so SQL statements are logged.
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
)

# Session factory — each call produces a new AsyncSession.
async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that provides a database session.

    The session is automatically closed when the request ends.
    Rolls back on unhandled exceptions to keep the connection clean.
    """
    session = async_session_factory()
    try:
        yield session
    except Exception:
        await session.rollback()
        logger.exception("Session rollback triggered due to unhandled exception")
        raise
    finally:
        await session.close()
