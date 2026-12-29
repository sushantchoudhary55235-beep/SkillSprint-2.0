"""
Authentication Tests

Tests for registration, login, JWT authentication, and authorization.
"""
import pytest
from uuid import uuid4
from datetime import datetime, timedelta, timezone

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.main import app
from app.core.database import get_db
from app.models.user import User, UserRole, UserStatus
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.core.security import pwd_context
from app.services.auth_service import AuthService
from app.schemas.auth import StudentRegistrationRequest, TeacherRegistrationRequest


@pytest.mark.asyncio
class TestStudentRegistration:
    """Tests for student registration."""

    async def test_register_student_success(self, client: AsyncClient):
        """Test successful student registration."""
        response = await client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "John",
                "last_name": "Doe",
                "email": "john.doe@example.com",
                "student_id": "STU123456",
                "institution_name": "Test University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["message"] == "Student account created successfully"
        assert data["role"] == "student"
        assert data["status"] == "active"
        assert data["requires_approval"] is False

    async def test_register_student_duplicate_email(self, client: AsyncClient):
        """Test registration with duplicate email fails."""
        # First registration
        await client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "John",
                "last_name": "Doe",
                "email": "duplicate@example.com",
                "student_id": "STU123456",
                "institution_name": "Test University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        # Second registration with same email
        response = await client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "Jane",
                "last_name": "Smith",
                "email": "duplicate@example.com",
                "student_id": "STU654321",
                "institution_name": "Another University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        assert response.status_code == 400
        assert "email" in response.json().get("detail", "").lower()

    async def test_register_student_duplicate_student_id(self, client: AsyncClient):
        """Test registration with duplicate student ID fails."""
        await client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "John",
                "last_name": "Doe",
                "email": "john1@example.com",
                "student_id": "DUPLICATE_ID",
                "institution_name": "Test University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        response = await client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "Jane",
                "last_name": "Smith",
                "email": "jane@example.com",
                "student_id": "DUPLICATE_ID",
                "institution_name": "Another University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        assert response.status_code == 400

    async def test_register_student_invalid_email(self, client: AsyncClient):
        """Test registration with invalid email format fails."""
        response = await client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "John",
                "last_name": "Doe",
                "email": "invalid-email",
                "student_id": "STU123456",
                "institution_name": "Test University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        assert response.status_code == 422  # Validation error

    async def test_register_student_weak_password(self, client: AsyncClient):
        """Test registration with weak password fails."""
        response = await client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "John",
                "last_name": "Doe",
                "email": "john@example.com",
                "student_id": "STU123456",
                "institution_name": "Test University",
                "password": "weak",
                "confirm_password": "weak",
            },
        )
        assert response.status_code == 422  # Validation error

    async def test_register_student_password_mismatch(self, client: AsyncClient):
        """Test registration with password mismatch fails."""
        response = await client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "John",
                "last_name": "Doe",
                "email": "john@example.com",
                "student_id": "STU123456",
                "institution_name": "Test University",
                "password": "TestPass123!",
                "confirm_password": "DifferentPass123!",
            },
        )
        assert response.status_code == 422  # Validation error

    async def test_register_student_missing_fields(self, client: AsyncClient):
        """Test registration with missing required fields fails."""
        response = await client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "John",
                # Missing last_name, email, student_id, etc.
            },
        )
        assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
class TestTeacherRegistration:
    """Tests for teacher registration."""

    async def test_register_teacher_success(self, client: AsyncClient):
        """Test successful teacher registration (pending approval)."""
        response = await client.post(
            "/api/v1/auth/register/teacher",
            json={
                "first_name": "Prof",
                "last_name": "Smith",
                "email": "prof.smith@example.com",
                "employee_id": "EMP123456",
                "institution_name": "Test University",
                "department": "Computer Science",
                "designation": "Assistant Professor",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["message"] == "Teacher registration submitted for approval"
        assert data["role"] == "teacher"
        assert data["status"] == "pending"
        assert data["requires_approval"] is True

    async def test_register_teacher_duplicate_email(self, client: AsyncClient):
        """Test teacher registration with duplicate email fails."""
        await client.post(
            "/api/v1/auth/register/teacher",
            json={
                "first_name": "Prof",
                "last_name": "Smith",
                "email": "prof.dup@example.com",
                "employee_id": "EMP123456",
                "institution_name": "Test University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        response = await client.post(
            "/api/v1/auth/register/teacher",
            json={
                "first_name": "Prof",
                "last_name": "Jones",
                "email": "prof.dup@example.com",
                "employee_id": "EMP654321",
                "institution_name": "Another University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        assert response.status_code == 400

    async def test_register_teacher_duplicate_employee_id(self, client: AsyncClient):
        """Test teacher registration with duplicate employee ID fails."""
        await client.post(
            "/api/v1/auth/register/teacher",
            json={
                "first_name": "Prof",
                "last_name": "Smith",
                "email": "prof1@example.com",
                "employee_id": "DUPLICATE_EMP",
                "institution_name": "Test University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        response = await client.post(
            "/api/v1/auth/register/teacher",
            json={
                "first_name": "Prof",
                "last_name": "Jones",
                "email": "prof2@example.com",
                "employee_id": "DUPLICATE_EMP",
                "institution_name": "Another University",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        assert response.status_code == 400


@pytest.mark.asyncio
class TestLogin:
    """Tests for user login."""

    async def test_login_student_success(self, client: AsyncClient, created_student: User):
        """Test successful student login."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": created_student.email,
                "password": "TestPass123!",
                "role": "student",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data["token"]
        assert data["token"]["token_type"] == "bearer"
        assert data["user"]["role"] == "student"
        assert data["user"]["email"] == created_student.email

    async def test_login_incorrect_password(self, client: AsyncClient, created_student: User):
        """Test login with incorrect password fails."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": created_student.email,
                "password": "WrongPassword123!",
                "role": "student",
            },
        )
        assert response.status_code == 401

    async def test_login_wrong_role(self, client: AsyncClient, created_student: User):
        """Test login with wrong role selection fails."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": created_student.email,
                "password": "TestPass123!",
                "role": "teacher",  # User is actually a student
            },
        )
        assert response.status_code == 401

    async def test_login_nonexistent_user(self, client: AsyncClient):
        """Test login with nonexistent user fails."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "nonexistent@example.com",
                "password": "TestPass123!",
                "role": "student",
            },
        )
        assert response.status_code == 401

    async def test_login_inactive_user(self, client: AsyncClient, test_session: AsyncSession):
        """Test login with inactive account fails."""
        # Create an inactive user
        user = User(
            email="inactive@example.com",
            password_hash=pwd_context.hash("TestPass123!"),
            full_name="Inactive User",
            role=UserRole.STUDENT,
            status=UserStatus.SUSPENDED,
            is_verified=True,
        )
        test_session.add(user)
        await test_session.commit()

        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "inactive@example.com",
                "password": "TestPass123!",
                "role": "student",
            },
        )
        assert response.status_code == 401

    async def test_login_pending_teacher(self, client: AsyncClient, created_teacher: User):
        """Test login with pending teacher account fails."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": created_teacher.email,
                "password": "TestPass123!",
                "role": "teacher",
            },
        )
        assert response.status_code == 401


@pytest.mark.asyncio
class TestJWTAuthentication:
    """Tests for JWT token authentication."""

    async def test_get_current_user_with_valid_token(self, client: AsyncClient, created_student: User):
        """Test getting current user with valid token."""
        # First login to get token
        login_response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": created_student.email,
                "password": "TestPass123!",
                "role": "student",
            },
        )
        assert login_response.status_code == 200

        token = login_response.json()["token"]["access_token"]

        # Use token to get user info
        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == created_student.email
        assert data["role"] == "student"

    async def test_get_current_user_with_invalid_token(self, client: AsyncClient):
        """Test getting current user with invalid token fails."""
        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid_token"},
        )
        assert response.status_code == 401

    async def test_get_current_user_without_token(self, client: AsyncClient):
        """Test getting current user without token fails."""
        response = await client.get("/api/v1/auth/me")
        assert response.status_code == 401

    async def test_supabase_auth_dependency_resolves_explicit_mapping(
        self, client: AsyncClient, test_session: AsyncSession, created_student: User, monkeypatch
    ):
        from app.core import dependencies
        from app.core.config import settings
        from app.models.supabase_user import SupabaseUser

        supabase_id = uuid4()
        test_session.add(SupabaseUser(supabase_id=supabase_id, user_id=created_student.id))
        await test_session.commit()
        monkeypatch.setattr(settings, "SUPABASE_URL", "https://test-project.supabase.co")
        monkeypatch.setattr(settings, "JWT_SECRET_KEY", "")
        monkeypatch.setattr(
            dependencies,
            "verify_supabase_token",
            lambda token: {"sub": str(supabase_id), "email": "different@example.com"},
        )

        response = await client.get(
            "/api/v1/coding/languages",
            headers={"Authorization": "Bearer mocked-supabase-token"},
        )
        assert response.status_code == 200, response.text

    async def test_supabase_auth_dependency_resolves_email_fallback(
        self, client: AsyncClient, created_student: User, monkeypatch
    ):
        from app.core import dependencies
        from app.core.config import settings

        monkeypatch.setattr(settings, "SUPABASE_URL", "https://test-project.supabase.co")
        monkeypatch.setattr(settings, "JWT_SECRET_KEY", "")
        monkeypatch.setattr(
            dependencies,
            "verify_supabase_token",
            lambda token: {
                "sub": str(uuid4()),
                "email": created_student.email,
            },
        )

        response = await client.get(
            "/api/v1/coding/languages",
            headers={"Authorization": "Bearer mocked-supabase-token"},
        )
        assert response.status_code == 200, response.text

    async def test_legacy_jwt_still_authenticates_dependency_route(
        self, client: AsyncClient, created_student: User, monkeypatch
    ):
        from app.core.config import settings

        monkeypatch.setattr(settings, "SUPABASE_URL", "")
        monkeypatch.setattr(settings, "SUPABASE_JWKS_URI", "")
        token = AuthService().create_access_token(
            user_id=created_student.id,
            email=created_student.email,
            role=created_student.role,
        )
        response = await client.get(
            "/api/v1/coding/languages",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200, response.text

    async def test_token_expiration(self):
        """Test expired token is rejected."""
        # This would require manipulating token expiration time
        # For now, just verify token structure
        pass


@pytest.mark.asyncio
class TestProtectedRoutes:
    """Tests for protected route access."""

    async def test_student_dashboard_access_with_student_token(self):
        """Test student can access student dashboard."""
        pass  # Requires authenticated client

    async def test_student_dashboard_access_with_teacher_token_fails(self):
        """Test teacher cannot access student dashboard."""
        pass

    async def test_teacher_dashboard_access_with_teacher_token(self):
        """Test teacher can access teacher dashboard."""
        pass

    async def test_admin_dashboard_access_with_admin_token(self):
        """Test admin can access admin dashboard."""
        pass


class TestAdminProvisioning:
    """Tests for admin account provisioning."""

    async def test_admin_registration_not_public(self, client: AsyncClient):
        """Test admin registration is not available through public endpoint."""
        # There should be no public /auth/register/admin endpoint
        response = await client.post(
            "/api/v1/auth/register/admin",
            json={},
        )
        # Should return 404 or 405 (method not allowed)
        assert response.status_code in [404, 405]

    async def test_admin_creation_via_protected_endpoint(self):
        """Test admin creation requires admin privileges."""
        pass  # Requires admin authentication


class TestPasswordHashing:
    """Tests for password hashing security."""

    async def test_password_not_stored_in_plaintext(self, test_session: AsyncSession):
        """Test that passwords are hashed, not stored in plaintext."""
        user = User(
            email="hash_test@example.com",
            password_hash=pwd_context.hash("TestPass123!"),
            full_name="Hash Test User",
            role=UserRole.STUDENT,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        test_session.add(user)
        await test_session.commit()
        await test_session.refresh(user)

        # Verify password is not stored in plaintext
        assert user.password_hash != "TestPass123!"
        assert user.password_hash.startswith("$argon2")

    def test_argon2_hashing(self):
        """Test that Argon2 is used for password hashing."""
        service = AuthService()
        password = "TestPass123!"
        hashed = service.hash_password(password)

        # Argon2 hashes start with $argon2
        assert hashed.startswith("$argon2")

        # Verify password works
        assert service.verify_password(password, hashed) is True
        assert service.verify_password("WrongPass123!", hashed) is False


class TestRateLimiting:
    """Tests for authentication rate limiting."""

    async def test_login_rate_limiting(self):
        """Test that repeated failed login attempts are rate limited."""
        pass  # Requires rate limiting middleware


# Run tests with: pytest backend/tests/test_auth.py -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
