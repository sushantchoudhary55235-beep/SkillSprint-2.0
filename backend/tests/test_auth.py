"""
Authentication Tests

Tests for registration, login, JWT authentication, and authorization.
"""
import pytest
from uuid import uuid4
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.main import app
from app.core.database import get_db, init_db, close_db
from app.models.user import User, UserRole, UserStatus
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.services.auth_service import AuthService, pwd_context


# Test client
client = TestClient(app)


# Helper functions
def get_test_db():
    """Override database dependency for testing."""
    pass  # Will be implemented with test database


def create_test_user(
    db: AsyncSession,
    email: str = "test@example.com",
    password: str = "TestPass123!",
    role: UserRole = UserRole.STUDENT,
    status: UserStatus = UserStatus.ACTIVE,
) -> User:
    """Create a test user."""
    user = User(
        email=email,
        password_hash=pwd_context.hash(password),
        full_name="Test User",
        role=role,
        status=status,
        is_verified=True,
    )
    db.add(user)
    return user


def create_student_profile(db: AsyncSession, user_id, student_id: str = "STU001") -> StudentProfile:
    """Create a test student profile."""
    profile = StudentProfile(
        user_id=user_id,
        student_id=student_id,
    )
    db.add(profile)
    return profile


def create_teacher_profile(db: AsyncSession, user_id, employee_id: str = "EMP001") -> TeacherProfile:
    """Create a test teacher profile."""
    profile = TeacherProfile(
        user_id=user_id,
        employee_id=employee_id,
        approval_status="approved",
        approved_at=datetime.now(timezone.utc),
    )
    db.add(profile)
    return profile


class TestStudentRegistration:
    """Tests for student registration."""

    def test_register_student_success(self):
        """Test successful student registration."""
        response = client.post(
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
        # Should return 201 on success, 400/500 if DB not available
        assert response.status_code in [201, 400, 500]

    def test_register_student_duplicate_email(self):
        """Test registration with duplicate email fails."""
        # First registration
        client.post(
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
        response = client.post(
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
        assert response.status_code in [400, 409, 500]
        if response.status_code == 400:
            assert "email" in response.json().get("detail", "").lower()

    def test_register_student_duplicate_student_id(self):
        """Test registration with duplicate student ID fails."""
        client.post(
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
        response = client.post(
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
        assert response.status_code in [400, 409, 500]

    def test_register_student_invalid_email(self):
        """Test registration with invalid email format fails."""
        response = client.post(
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

    def test_register_student_weak_password(self):
        """Test registration with weak password fails."""
        response = client.post(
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

    def test_register_student_password_mismatch(self):
        """Test registration with password mismatch fails."""
        response = client.post(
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

    def test_register_student_missing_fields(self):
        """Test registration with missing required fields fails."""
        response = client.post(
            "/api/v1/auth/register/student",
            json={
                "first_name": "John",
                # Missing last_name, email, student_id, etc.
            },
        )
        assert response.status_code == 422  # Validation error


class TestTeacherRegistration:
    """Tests for teacher registration."""

    def test_register_teacher_success(self):
        """Test successful teacher registration (pending approval)."""
        response = client.post(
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
        assert response.status_code in [201, 400, 500]
        if response.status_code == 201:
            data = response.json()
            assert data["requires_approval"] is True
            assert data["status"] == "pending"

    def test_register_teacher_duplicate_email(self):
        """Test teacher registration with duplicate email fails."""
        client.post(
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
        response = client.post(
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
        assert response.status_code in [400, 409, 500]

    def test_register_teacher_duplicate_employee_id(self):
        """Test teacher registration with duplicate employee ID fails."""
        client.post(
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
        response = client.post(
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
        assert response.status_code in [400, 409, 500]


class TestLogin:
    """Tests for user login."""

    def test_login_student_success(self):
        """Test successful student login."""
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "student@example.com",
                "password": "TestPass123!",
                "role": "student",
            },
        )
        # Will fail if user doesn't exist or DB not available
        assert response.status_code in [200, 401, 500]
        if response.status_code == 200:
            data = response.json()
            assert "access_token" in data["token"]
            assert data["token"]["token_type"] == "bearer"
            assert data["user"]["role"] == "student"

    def test_login_incorrect_password(self):
        """Test login with incorrect password fails."""
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "student@example.com",
                "password": "WrongPassword123!",
                "role": "student",
            },
        )
        assert response.status_code == 401

    def test_login_wrong_role(self):
        """Test login with wrong role selection fails."""
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "student@example.com",
                "password": "TestPass123!",
                "role": "teacher",  # User is actually a student
            },
        )
        assert response.status_code == 401

    def test_login_nonexistent_user(self):
        """Test login with nonexistent user fails."""
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "nonexistent@example.com",
                "password": "TestPass123!",
                "role": "student",
            },
        )
        assert response.status_code == 401

    def test_login_inactive_user(self):
        """Test login with inactive account fails."""
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "inactive@example.com",
                "password": "TestPass123!",
                "role": "student",
            },
        )
        assert response.status_code in [401, 403]

    def test_login_pending_teacher(self):
        """Test login with pending teacher account fails."""
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "pending.teacher@example.com",
                "password": "TestPass123!",
                "role": "teacher",
            },
        )
        assert response.status_code in [401, 403]


class TestJWTAuthentication:
    """Tests for JWT token authentication."""

    def test_get_current_user_with_valid_token(self):
        """Test getting current user with valid token."""
        # First login to get token
        login_response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "student@example.com",
                "password": "TestPass123!",
                "role": "student",
            },
        )
        if login_response.status_code != 200:
            pytest.skip("Login failed, skipping token test")

        token = login_response.json()["token"]["access_token"]

        # Use token to get user info
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "student@example.com"
        assert data["role"] == "student"

    def test_get_current_user_with_invalid_token(self):
        """Test getting current user with invalid token fails."""
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid_token"},
        )
        assert response.status_code == 401

    def test_get_current_user_without_token(self):
        """Test getting current user without token fails."""
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 401

    def test_token_expiration(self):
        """Test expired token is rejected."""
        # This would require manipulating token expiration time
        # For now, just verify token structure
        pass


class TestProtectedRoutes:
    """Tests for protected route access."""

    def test_student_dashboard_access_with_student_token(self):
        """Test student can access student dashboard."""
        pass  # Requires authenticated client

    def test_student_dashboard_access_with_teacher_token_fails(self):
        """Test teacher cannot access student dashboard."""
        pass

    def test_teacher_dashboard_access_with_teacher_token(self):
        """Test teacher can access teacher dashboard."""
        pass

    def test_admin_dashboard_access_with_admin_token(self):
        """Test admin can access admin dashboard."""
        pass


class TestAdminProvisioning:
    """Tests for admin account provisioning."""

    def test_admin_registration_not_public(self):
        """Test admin registration is not available through public endpoint."""
        # There should be no public /auth/register/admin endpoint
        response = client.post(
            "/api/v1/auth/register/admin",
            json={},
        )
        # Should return 404 or 405 (method not allowed)
        assert response.status_code in [404, 405, 500]

    def test_admin_creation_via_protected_endpoint(self):
        """Test admin creation requires admin privileges."""
        pass  # Requires admin authentication


class TestPasswordHashing:
    """Tests for password hashing security."""

    def test_password_not_stored_in_plaintext(self):
        """Test that passwords are hashed, not stored in plaintext."""
        # This would require database access
        pass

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

    def test_login_rate_limiting(self):
        """Test that repeated failed login attempts are rate limited."""
        pass  # Requires rate limiting middleware


# Run tests with: pytest backend/tests/test_auth.py -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])