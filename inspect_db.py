#!/usr/bin/env python
"""
Safe database inspection script for SkillSprint 2.0
Inspects Supabase PostgreSQL schema without exposing credentials.
"""
import asyncio
import os
import sys
from pathlib import Path

# Fix Windows event loop policy for psycopg async compatibility
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Load environment from backend/.env
from dotenv import load_dotenv
backend_env = Path(__file__).parent / "backend" / ".env"
load_dotenv(backend_env)

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import inspect, text


async def inspect_database():
    """Connect to database and inspect schema."""
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        print("ERROR: DATABASE_URL not set in environment")
        return False

    # Mask the URL for display (hide password)
    masked_url = database_url
    if "@" in database_url:
        parts = database_url.split("@")
        creds = parts[0].split("://")
        if len(creds) == 2:
            masked_url = f"{creds[0]}://****@{parts[1]}"
    print(f"Connecting to: {masked_url}")

    try:
        engine = create_async_engine(database_url, echo=False)

        async with engine.connect() as conn:
            # Test connection
            await conn.execute(text("SELECT 1"))
            print("[OK] Database connection successful")

            # Get table names using inspector
            def get_tables(sync_conn):
                return inspect(sync_conn).get_table_names()

            tables = await conn.run_sync(get_tables)
            print(f"\nTables found ({len(tables)}): {tables}")

            # Check for alembic_version table
            has_alembic = "alembic_version" in tables
            print(f"\nAlembic version table: {'EXISTS' if has_alembic else 'NOT FOUND'}")

            if has_alembic:
                # Get current migration version
                result = await conn.execute(text("SELECT version_num FROM alembic_version"))
                version = result.scalar()
                print(f"Current migration version: {version}")

            # Inspect each application table
            app_tables = ["users", "student_profiles", "teacher_profiles", "institutions"]

            for table_name in app_tables:
                if table_name in tables:
                    print(f"\n--- Table: {table_name} ---")
                    def get_columns(sync_conn):
                        return inspect(sync_conn).get_columns(table_name)
                    def get_pk(sync_conn):
                        return inspect(sync_conn).get_pk_constraint(table_name)
                    def get_fks(sync_conn):
                        return inspect(sync_conn).get_foreign_keys(table_name)
                    def get_indexes(sync_conn):
                        return inspect(sync_conn).get_indexes(table_name)

                    columns = await conn.run_sync(get_columns)
                    pk = await conn.run_sync(get_pk)
                    fks = await conn.run_sync(get_fks)
                    indexes = await conn.run_sync(get_indexes)

                    print(f"  Columns ({len(columns)}):")
                    for col in columns:
                        nullable = "NULL" if col["nullable"] else "NOT NULL"
                        default = f" DEFAULT {col['default']}" if col.get("default") else ""
                        print(f"    {col['name']}: {col['type']} {nullable}{default}")

                    print(f"  Primary Key: {pk.get('constrained_columns', [])}")
                    if fks:
                        print(f"  Foreign Keys:")
                        for fk in fks:
                            print(f"    {fk['constrained_columns']} -> {fk['referred_table']}.{fk['referred_columns']}")
                    if indexes:
                        print(f"  Indexes:")
                        for idx in indexes:
                            print(f"    {idx['name']}: {idx['column_names']} (unique={idx['unique']})")
                else:
                    print(f"\n--- Table: {table_name} --- NOT FOUND")

            # Check for any other tables
            other_tables = [t for t in tables if t not in app_tables and t != "alembic_version"]
            if other_tables:
                print(f"\nOther tables: {other_tables}")

        await engine.dispose()
        return True

    except Exception as e:
        print(f"[FAIL] Connection failed: {type(e).__name__}: {e}")
        return False


if __name__ == "__main__":
    success = asyncio.run(inspect_database())
    sys.exit(0 if success else 1)