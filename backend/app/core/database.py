"""
Database Configuration

SQLAlchemy async database setup with session management.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""
    pass


class Database:
    """Database connection manager."""

    def __init__(self) -> None:
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None

    def init(self) -> None:
        """Initialize the database engine and session factory."""
        if self._engine is not None:
            return

        self._engine = create_async_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
        )

        self._session_factory = async_sessionmaker(
            self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    async def close(self) -> None:
        """Close the database engine."""
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None

    @property
    def engine(self) -> AsyncEngine:
        """Get the database engine."""
        if self._engine is None:
            self.init()
        return self._engine

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        """Get the session factory."""
        if self._session_factory is None:
            self.init()
        return self._session_factory

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get a database session."""
        async with self.session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()


# Global database instance
database = Database()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for getting a database session."""
    async with database.session() as session:
        yield session


async def init_db() -> None:
    """Initialize database tables.

    Only creates tables when AUTO_CREATE_SCHEMA is explicitly enabled.
    This prevents automatic schema creation against production databases
    (for example, the Supabase PostgreSQL database) even when APP_ENV
    is set to development. In production and during normal operation,
    schema management is handled by Alembic migrations.

    Supabase PostgreSQL is never permitted to trigger automatic schema
    creation. APP_ENV is intentionally not used as a gate here because a
    developer could set APP_ENV=development while still pointing the
    application at the Supabase connection URL.
    """
    if not settings.AUTO_CREATE_SCHEMA:
        return

    # Additional safety gate: refuse schema creation against any PostgreSQL
    # connection string. SQLite is the only supported target for this
    # convenience path, and it is used only in tests and disposable
    # local development databases.
    if settings.DATABASE_URL.startswith("postgresql"):
        return

    async with database.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """Close database connections."""
    await database.close()
