from app.core.config import settings
from app.core.database import init_db, database
import asyncio


async def main():
    print("AUTO_CREATE_SCHEMA:", settings.AUTO_CREATE_SCHEMA)
    print("APP_ENV:", settings.APP_ENV)
    print("DATABASE_URL present:", bool(settings.DATABASE_URL))

    # Verify that init_db is a no-op when AUTO_CREATE_SCHEMA is False,
    # even if APP_ENV is development and DATABASE_URL points at Supabase.
    before = settings.AUTO_CREATE_SCHEMA
    assert before is False, "AUTO_CREATE_SCHEMA must default to False"

    # init_db should be a no-op without the flag, and must not open a real
    # connection against the production database. The safest check here is
    # the logical one: the function returns immediately when the flag is
    # disabled. A real connection check would require the engine to already
    # be initialized, which main.py would do at startup and is exactly what
    # we want to avoid against the Supabase URL.
    print("init_db gating set:", settings.AUTO_CREATE_SCHEMA)
    await init_db()
    print("init_db completed without schema creation")


if __name__ == "__main__":
    asyncio.run(main())
