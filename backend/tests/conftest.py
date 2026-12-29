"""
Pytest Configuration for Backend Tests

Provides fixtures for database, test client, and authentication.
Uses a session-scoped in-memory SQLite database with transaction rollback
for test isolation. Patches the global database instance to prevent
production database access during tests.
"""

import os
import sys
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

# Fix Windows event loop policy for psycopg async compatibility
# Must be set before any asyncio event loop is created
# psycopg 3 works with SelectorEventLoopPolicy on Windows
if sys.platform == "win32":
    import asyncio

    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Set test database URL BEFORE importing app modules
# This ensures any module-level database initialization uses the test database
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

# Now import app modules (after DATABASE_URL is set)
from app.main import app
from app.core.config import settings
from app.core.database import Base, database, get_db
from app.models.user import User, UserRole, UserStatus
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.core.security import pwd_context
from app.services.auth_service import AuthService


# Test database URL - in-memory SQLite shared across test session
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """
    Create a session-scoped test database engine.
    Uses StaticPool to share the same in-memory database across connections.
    """
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    # Create all tables once per test session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Patch the global database instance to use this test engine
    # This ensures app lifespan's init_db() uses the test database
    database._engine = engine
    database._session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    yield engine

    # Cleanup at end of test session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()

    # Restore global database instance
    database._engine = None
    database._session_factory = None


@pytest_asyncio.fixture(scope="function")
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """
    Create a test database session with transaction rollback for isolation.
    Each test gets a fresh transaction that rolls back after the test.
    """
    # Create a new connection for each test
    async with test_engine.connect() as conn:
        # Begin a transaction (savepoint for nested transaction support)
        trans = await conn.begin()

        # Create session bound to this connection
        async_session = async_sessionmaker(
            bind=conn,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

        async with async_session() as session:
            yield session

        # Roll back the test transaction to isolate tests.
        # Only roll back if the connection still has an active transaction;
        # if the test already rolled back (or otherwise ended) the transaction,
        # rolling back again can emit "transaction already deassociated from
        # connection" and must be avoided.
        try:
            state = await conn.get_transaction()
        except Exception:
            state = None
        if state is not None and state.is_active:
            await trans.rollback()
        await conn.close()


@pytest_asyncio.fixture(scope="function")
async def client(test_session) -> AsyncGenerator[AsyncClient, None]:
    """Create a test client with overridden database dependency."""

    async def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def auth_service() -> AuthService:
    """Provide an AuthService instance for testing."""
    return AuthService()


@pytest.fixture
def test_user_data():
    """Provide test user data."""
    return {
        "email": "test@example.com",
        "password": "TestPass123!",
        "full_name": "Test User",
    }


@pytest.fixture
def test_institution_data():
    """Provide test institution data."""
    return {
        "name": "Test University",
        "code": "TESTUNIV",
        "email_domain": "testuniv.edu",
    }


@pytest_asyncio.fixture
async def institution(test_session, test_institution_data):
    """Create a test institution in the database."""
    institution = Institution(
        name=test_institution_data["name"],
        code=test_institution_data["code"],
        email_domain=test_institution_data["email_domain"],
    )
    test_session.add(institution)
    await test_session.commit()
    await test_session.refresh(institution)
    return institution


@pytest.fixture
def test_student_data(institution):
    """Provide test student registration data."""
    return {
        "first_name": "John",
        "last_name": "Doe",
        "email": "john.doe@example.com",
        "student_id": "STU123456",
        "institution_id": institution.id,
        "password": "TestPass123!",
        "confirm_password": "TestPass123!",
    }


@pytest.fixture
def test_teacher_data(institution):
    """Provide test teacher registration data."""
    return {
        "first_name": "Prof",
        "last_name": "Smith",
        "email": "prof.smith@example.com",
        "employee_id": "EMP123456",
        "institution_id": institution.id,
        "department": "Computer Science",
        "designation": "Assistant Professor",
        "password": "TestPass123!",
        "confirm_password": "TestPass123!",
    }


@pytest_asyncio.fixture
async def created_student(test_session, test_student_data):
    """Create a student user in the database."""
    from app.services.user_service import UserService
    from app.schemas.auth import StudentRegistrationRequest

    user_service = UserService()
    request = StudentRegistrationRequest(**test_student_data)
    await user_service.create_student(test_session, request)

    # Get the created user
    user = await test_session.execute(
        select(User).where(User.email == test_student_data["email"])
    )
    return user.scalar_one()


@pytest_asyncio.fixture
async def created_teacher(test_session, test_teacher_data):
    """Create a teacher user in the database (pending approval)."""
    from app.services.user_service import UserService
    from app.schemas.auth import TeacherRegistrationRequest

    user_service = UserService()
    request = TeacherRegistrationRequest(**test_teacher_data)
    await user_service.create_teacher(test_session, request)

    user = await test_session.execute(
        select(User).where(User.email == test_teacher_data["email"])
    )
    return user.scalar_one()


@pytest_asyncio.fixture
async def approved_teacher(test_session, institution):
    """Create an approved teacher user in the database."""
    from datetime import datetime, timezone

    user = User(
        email="approved.teacher@example.com",
        password_hash=pwd_context.hash("TestPass123!"),
        full_name="Approved Teacher",
        role=UserRole.TEACHER,
        status=UserStatus.ACTIVE,
        is_verified=True,
    )
    test_session.add(user)
    await test_session.flush()

    teacher_profile = TeacherProfile(
        user_id=user.id,
        employee_id="EMP999999",
        institution_id=institution.id,
        approval_status="approved",
        approved_at=datetime.now(timezone.utc),
    )
    test_session.add(teacher_profile)
    await test_session.commit()
    await test_session.refresh(user)

    return user


@pytest_asyncio.fixture
async def admin_user(test_session):
    """Create an admin user in the database."""
    user = User(
        email="admin@example.com",
        password_hash=pwd_context.hash("AdminPass123!"),
        full_name="Admin User",
        role=UserRole.ADMIN,
        status=UserStatus.ACTIVE,
        is_verified=True,
        is_superuser=True,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)

    return user


@pytest_asyncio.fixture
async def admin_token(admin_user):
    """Generate access token for admin user."""
    auth_service = AuthService()
    token = auth_service.create_access_token(
        user_id=admin_user.id,
        email=admin_user.email,
        role=admin_user.role,
    )
    return token


@pytest_asyncio.fixture
async def approved_teacher_token(approved_teacher):
    """Generate access token for approved teacher user."""
    auth_service = AuthService()
    token = auth_service.create_access_token(
        user_id=approved_teacher.id,
        email=approved_teacher.email,
        role=approved_teacher.role,
    )
    return token


@pytest_asyncio.fixture
async def gamification_service(test_session):
    from app.services.gamification_service import GamificationService

    svc = GamificationService()
    await svc.ensure_level_table(test_session)
    yield svc


@pytest_asyncio.fixture
async def student_token(created_student):
    """Generate access token for student user."""
    auth_service = AuthService()
    token = auth_service.create_access_token(
        user_id=created_student.id,
        email=created_student.email,
        role=created_student.role,
    )
    return token


@pytest_asyncio.fixture
async def student_without_institution_token(student_without_institution):
    """Generate access token for student without institution."""
    auth_service = AuthService()
    token = auth_service.create_access_token(
        user_id=student_without_institution.id,
        email=student_without_institution.email,
        role=student_without_institution.role,
    )
    return token


@pytest_asyncio.fixture
async def student_without_institution(test_session):
    """Create a second active student for cross-user authorization tests."""
    user = User(
        email="second.student@example.com",
        password_hash=pwd_context.hash("TestPass123!"),
        full_name="Second Student",
        role=UserRole.STUDENT,
        status=UserStatus.ACTIVE,
        is_verified=True,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user
