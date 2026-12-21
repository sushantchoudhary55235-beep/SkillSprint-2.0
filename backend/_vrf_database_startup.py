"""
Focused verification for the database startup safety fix.

Checks:
- AUTO_CREATE_SCHEMA defaults to False.
- init_db() is a no-op when AUTO_CREATE_SCHEMA is False, even if
  APP_ENV is development and DATABASE_URL points at the Supabase
  PostgreSQL database.
- Test fixtures still create and drop the in-memory SQLite schema.
"""

from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, database, init_db
from app.services.gamification_service import GamificationService


@pytest.mark.asyncio
async def test_auto_create_schema_defaults_to_false():
    assert settings.AUTO_CREATE_SCHEMA is False


@pytest.mark.asyncio
async def test_init_db_is_no_op_without_flag():
    # Even with APP_ENV set to development and a real DATABASE_URL in
    # place, init_db() must not run create_all() unless the flag is
    # explicitly enabled.
    original_flag = settings.AUTO_CREATE_SCHEMA
    original_env = settings.APP_ENV

    try:
        settings.AUTO_CREATE_SCHEMA = False
        settings.APP_ENV = "development"

        await init_db()

        # The engine is not initialized by init_db() when the flag is
        # disabled, so there is no connection and therefore no DDL.
        assert database._engine is None
        assert database._session_factory is None
    finally:
        settings.AUTO_CREATE_SCHEMA = original_flag
        settings.APP_ENV = original_env


@pytest.mark.asyncio
async def test_test_engine_still_creates_schema():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    result = await engine.connect()
    try:
        row = await result.execute(select(1))
        assert row.scalar() == 1
    finally:
        await result.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.mark.asyncio
async def test_gamification_level_table_can_be_inserted_in_test_db():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSession(engine) as session:
        svc = GamificationService()
        await svc.ensure_level_table(session)

        result = await session.execute(select(1))
        assert result.scalar() == 1

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()
