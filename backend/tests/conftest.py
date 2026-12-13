"""
Pytest Configuration for Backend Tests

Provides fixtures for database, test client, and authentication.
"""
import asyncio
import pytest
import pytest_asyncio
from typing import AsyncGenerator
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.main import app
from app.core.config import settings
from app.core.database import Base, get_db
from app.models.user import User, UserRole, UserStatus
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.services.auth_service import AuthService, pwd_context


# Test database URL - use SQLite for testing or a test PostgreSQL database
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test.db"


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    """Create a test database engine."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        poolclass=NullPool,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    async_session = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session() as session:
        yield session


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
def test_student_data():
    """Provide test student registration data."""
    return {
        "first_name": "John",
        "last_name": "Doe",
        "email": "john.doe@example.com",
        "student_id": "STU123456",
        "institution_name": "Test University",
        "password": "TestPass123!",
        "confirm_password": "TestPass123!",
    }


@pytest.fixture
def test_teacher_data():
    """Provide test teacher registration data."""
    return {
        "first_name": "Prof",
        "last_name": "Smith",
        "email": "prof.smith@example.com",
        "employee_id": "EMP123456",
        "institution_name": "Test University",
        "department": "Computer Science",
        "designation": "Assistant Professor",
        "password": "TestPass123!",
        "confirm_password": "TestPass123!",
    }


@pytest_asyncio.fixture
async def created_student(test_session, test_student_data):
    """Create a student user in the database."""
    from app.services.user_service import UserService

    user_service = UserService()
    from app.schemas.auth import StudentRegistrationRequest

    request = StudentRegistrationRequest(**test_student_data)
    response = await user_service.create_student(test_session, request)

    # Get the created user
    user = await test_session.execute(
        select(User).where(User.email == test_student_data["email"])
    )
    user = user.scalar_one()

    return user


@pytest_asyncio.fixture
async def created_teacher(test_session, test_teacher_data):
    """Create a teacher user in the database (pending approval)."""
    from app.services.user_service import UserService

    user_service = UserService()
    from app.schemas.auth import TeacherRegistrationRequest

    request = TeacherRegistrationRequest(**test_teacher_data)
    response = await user_service.create_teacher(test_session, request)

    user = await test_session.execute(
        select(User).where(User.email == test_teacher_data["email"])
    )
    user = user.scalar_one()

    return user


@pytest_asyncio.fixture
async def approved_teacher(test_session):
    """Create an approved teacher user in the database."""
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


# Import datetime for approved_teacher fixture
from datetime import datetime, timezone