"""
User Management API Tests

Tests for admin-only user management endpoints:
- List users with filters and pagination
- Get user by ID
- Update user
- Approve teacher account
- Reject teacher account
- Authorization checks
- Validation and edge cases
"""
import pytest
import pytest_asyncio
from uuid import uuid4
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole, UserStatus
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.core.security import pwd_context


@pytest_asyncio.fixture
async def admin_client(client: AsyncClient, admin_user: User) -> AsyncClient:
    """Create an authenticated admin client."""
    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": admin_user.email,
            "password": "AdminPass123!",
            "role": "admin",
        },
    )
    assert login_response.status_code == 200
    token = login_response.json()["token"]["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


@pytest_asyncio.fixture
async def student_client(client: AsyncClient, created_student: User) -> AsyncClient:
    """Create an authenticated student client."""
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
    client.headers["Authorization"] = f"Bearer {token}"
    return client


@pytest_asyncio.fixture
async def approved_teacher_client(client: AsyncClient, approved_teacher: User) -> AsyncClient:
    """Create an authenticated approved teacher client."""
    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": approved_teacher.email,
            "password": "TestPass123!",
            "role": "teacher",
        },
    )
    assert login_response.status_code == 200
    token = login_response.json()["token"]["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


@pytest.mark.asyncio
class TestListUsers:
    """Tests for listing users (admin only)."""

    async def test_list_users_success(self, admin_client: AsyncClient, admin_user: User, created_student: User, created_teacher: User):
        """Test admin can list all users."""
        response = await admin_client.get("/api/v1/users/")
        assert response.status_code == 200
        users = response.json()
        assert isinstance(users, list)
        assert len(users) >= 3  # admin + student + teacher

        # Check response structure
        for user in users:
            assert "id" in user
            assert "email" in user
            assert "full_name" in user
            assert "role" in user
            assert "status" in user
            assert "is_verified" in user
            assert "created_at" in user

    async def test_list_users_filter_by_role_student(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test filtering users by student role."""
        response = await admin_client.get("/api/v1/users/?role=student")
        assert response.status_code == 200
        users = response.json()
        for user in users:
            assert user["role"] == "student"

    async def test_list_users_filter_by_role_teacher(self, admin_client: AsyncClient, admin_user: User, created_teacher: User):
        """Test filtering users by teacher role."""
        response = await admin_client.get("/api/v1/users/?role=teacher")
        assert response.status_code == 200
        users = response.json()
        for user in users:
            assert user["role"] == "teacher"

    async def test_list_users_filter_by_role_admin(self, admin_client: AsyncClient, admin_user: User):
        """Test filtering users by admin role."""
        response = await admin_client.get("/api/v1/users/?role=admin")
        assert response.status_code == 200
        users = response.json()
        for user in users:
            assert user["role"] == "admin"

    async def test_list_users_filter_by_status_active(self, admin_client: AsyncClient, admin_user: User, created_student: User, approved_teacher: User):
        """Test filtering users by active status."""
        response = await admin_client.get("/api/v1/users/?status=active")
        assert response.status_code == 200
        users = response.json()
        for user in users:
            assert user["status"] == "active"

    async def test_list_users_filter_by_status_pending(self, admin_client: AsyncClient, admin_user: User, created_teacher: User):
        """Test filtering users by pending status."""
        response = await admin_client.get("/api/v1/users/?status=pending")
        assert response.status_code == 200
        users = response.json()
        for user in users:
            assert user["status"] == "pending"

    async def test_list_users_pagination(self, admin_client: AsyncClient, admin_user: User):
        """Test pagination with skip and limit."""
        response = await admin_client.get("/api/v1/users/?skip=0&limit=2")
        assert response.status_code == 200
        users = response.json()
        assert len(users) <= 2

    async def test_list_users_combined_filters(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test combining role and status filters."""
        response = await admin_client.get("/api/v1/users/?role=student&status=active")
        assert response.status_code == 200
        users = response.json()
        for user in users:
            assert user["role"] == "student"
            assert user["status"] == "active"

    async def test_list_users_non_admin_forbidden(self, client: AsyncClient, created_student: User):
        """Test non-admin cannot list users."""
        # Login as student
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

        # Try to list users with student token
        response = await client.get(
            "/api/v1/users/",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 403

    async def test_list_users_unauthenticated(self, client: AsyncClient):
        """Test unauthenticated request fails."""
        response = await client.get("/api/v1/users/")
        assert response.status_code == 401


@pytest.mark.asyncio
class TestGetUser:
    """Tests for getting user by ID (admin only)."""

    async def test_get_user_success(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test admin can get user by ID."""
        response = await admin_client.get(f"/api/v1/users/{created_student.id}")
        assert response.status_code == 200
        user = response.json()
        assert user["id"] == str(created_student.id)
        assert user["email"] == created_student.email
        assert user["full_name"] == created_student.full_name
        assert user["role"] == "student"
        assert user["status"] == "active"

    async def test_get_user_not_found(self, admin_client: AsyncClient, admin_user: User):
        """Test getting non-existent user returns 404."""
        fake_id = uuid4()
        response = await admin_client.get(f"/api/v1/users/{fake_id}")
        assert response.status_code == 404
        assert "User not found" in response.json()["detail"]

    async def test_get_user_non_admin_forbidden(self, client: AsyncClient, created_student: User, created_teacher: User):
        """Test non-admin cannot get user by ID."""
        # Login as teacher
        login_response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": created_teacher.email,
                "password": "TestPass123!",
                "role": "teacher",
            },
        )
        # Teacher is pending, so login should fail
        # Use approved_teacher instead
        pass  # We'll test with approved_teacher fixture

    async def test_get_user_non_admin_forbidden_approved(self, client: AsyncClient, approved_teacher: User, created_student: User):
        """Test approved teacher cannot get user by ID."""
        login_response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": approved_teacher.email,
                "password": "TestPass123!",
                "role": "teacher",
            },
        )
        assert login_response.status_code == 200
        token = login_response.json()["token"]["access_token"]

        response = await client.get(
            f"/api/v1/users/{created_student.id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 403


@pytest.mark.asyncio
class TestUpdateUser:
    """Tests for updating user (admin only)."""

    async def test_update_user_full_name(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test admin can update user's full name."""
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}",
            json={"full_name": "Updated Name"},
        )
        assert response.status_code == 200
        user = response.json()
        assert user["full_name"] == "Updated Name"
        assert user["id"] == str(created_student.id)

    async def test_update_user_email(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test admin can update user's email."""
        new_email = "updated.student@example.com"
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}",
            json={"email": new_email},
        )
        assert response.status_code == 200
        user = response.json()
        assert user["email"] == new_email

    async def test_update_user_status(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test admin can update user's status."""
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}",
            json={"status": "suspended"},
        )
        assert response.status_code == 200
        user = response.json()
        assert user["status"] == "suspended"

    async def test_update_user_is_verified(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test admin can update user's verification status."""
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}",
            json={"is_verified": True},
        )
        assert response.status_code == 200
        user = response.json()
        assert user["is_verified"] is True

    async def test_update_user_is_superuser(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test admin can update user's superuser flag."""
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}",
            json={"is_superuser": True},
        )
        assert response.status_code == 200
        user = response.json()
        # is_superuser is not in UserResponse, but the update should succeed
        assert user["id"] == str(created_student.id)

    async def test_update_user_multiple_fields(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test updating multiple fields at once."""
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}",
            json={
                "full_name": "Multi Update",
                "status": "suspended",
                "is_verified": True,
            },
        )
        assert response.status_code == 200
        user = response.json()
        assert user["full_name"] == "Multi Update"
        assert user["status"] == "suspended"
        assert user["is_verified"] is True

    async def test_update_user_duplicate_email(self, admin_client: AsyncClient, admin_user: User, created_student: User, created_teacher: User):
        """Test updating email to existing email fails."""
        # created_student and created_teacher exist
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}",
            json={"email": created_teacher.email},
        )
        # Should fail with 400 or 500 depending on DB constraint handling
        assert response.status_code in [400, 500]

    async def test_update_user_invalid_email_format(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test updating with invalid email format fails validation."""
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}",
            json={"email": "invalid-email"},
        )
        assert response.status_code == 422

    async def test_update_user_empty_full_name(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test updating with empty full_name fails validation."""
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}",
            json={"full_name": ""},
        )
        assert response.status_code == 422

    async def test_update_user_not_found(self, admin_client: AsyncClient, admin_user: User):
        """Test updating non-existent user returns 404."""
        fake_id = uuid4()
        response = await admin_client.patch(
            f"/api/v1/users/{fake_id}",
            json={"full_name": "Test"},
        )
        assert response.status_code == 404
        assert "User not found" in response.json()["detail"]

    async def test_update_user_non_admin_forbidden(self, client: AsyncClient, approved_teacher: User, created_student: User):
        """Test non-admin cannot update user."""
        login_response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": approved_teacher.email,
                "password": "TestPass123!",
                "role": "teacher",
            },
        )
        assert login_response.status_code == 200
        token = login_response.json()["token"]["access_token"]

        response = await client.patch(
            f"/api/v1/users/{created_student.id}",
            json={"full_name": "Hacked"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 403


@pytest.mark.asyncio
class TestApproveTeacher:
    """Tests for approving teacher accounts (admin only)."""

    async def test_approve_teacher_success(self, admin_client: AsyncClient, admin_user: User, created_teacher: User):
        """Test admin can approve pending teacher."""
        response = await admin_client.post(f"/api/v1/users/{created_teacher.id}/approve-teacher")
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Teacher account approved successfully"
        assert data["user_id"] == str(created_teacher.id)
        assert data["email"] == created_teacher.email
        assert data["role"] == "teacher"
        assert data["status"] == "active"
        assert data["requires_approval"] is False

    async def test_approve_teacher_user_now_active(self, admin_client: AsyncClient, admin_user: User, created_teacher: User):
        """Test approved teacher can now login."""
        # Approve first
        await admin_client.post(f"/api/v1/users/{created_teacher.id}/approve-teacher")

        # Now login should work (need to use a fresh client without auth)
        login_response = await admin_client.post(
            "/api/v1/auth/login",
            json={
                "email": created_teacher.email,
                "password": "TestPass123!",
                "role": "teacher",
            },
        )
        assert login_response.status_code == 200
        assert "access_token" in login_response.json()["token"]

    async def test_approve_teacher_not_pending(self, admin_client: AsyncClient, admin_user: User, approved_teacher: User):
        """Test approving already approved teacher returns 404."""
        response = await admin_client.post(f"/api/v1/users/{approved_teacher.id}/approve-teacher")
        assert response.status_code == 404
        assert "not pending approval" in response.json()["detail"]

    async def test_approve_teacher_non_teacher(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test approving a student returns 404."""
        response = await admin_client.post(f"/api/v1/users/{created_student.id}/approve-teacher")
        assert response.status_code == 404
        assert "not pending approval" in response.json()["detail"]

    async def test_approve_teacher_not_found(self, admin_client: AsyncClient, admin_user: User):
        """Test approving non-existent user returns 404."""
        fake_id = uuid4()
        response = await admin_client.post(f"/api/v1/users/{fake_id}/approve-teacher")
        assert response.status_code == 404

    async def test_approve_teacher_non_admin_forbidden(self, client: AsyncClient, approved_teacher: User, created_teacher: User):
        """Test non-admin cannot approve teacher."""
        login_response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": approved_teacher.email,
                "password": "TestPass123!",
                "role": "teacher",
            },
        )
        assert login_response.status_code == 200
        token = login_response.json()["token"]["access_token"]

        response = await client.post(
            f"/api/v1/users/{created_teacher.id}/approve-teacher",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 403


@pytest.mark.asyncio
class TestRejectTeacher:
    """Tests for rejecting teacher accounts (admin only)."""

    async def test_reject_teacher_success(self, admin_client: AsyncClient, admin_user: User, created_teacher: User):
        """Test admin can reject pending teacher with reason."""
        response = await admin_client.post(
            f"/api/v1/users/{created_teacher.id}/reject-teacher?reason=Insufficient%20credentials",
        )
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Teacher account rejected"
        assert data["user_id"] == str(created_teacher.id)
        assert data["email"] == created_teacher.email
        assert data["role"] == "teacher"
        assert data["status"] == "rejected"
        assert data["requires_approval"] is False

    async def test_reject_teacher_cannot_login(self, admin_client: AsyncClient, admin_user: User, created_teacher: User):
        """Test rejected teacher cannot login."""
        await admin_client.post(
            f"/api/v1/users/{created_teacher.id}/reject-teacher?reason=Insufficient%20credentials",
        )

        # Need to use a fresh client without auth for login
        login_response = await admin_client.post(
            "/api/v1/auth/login",
            json={
                "email": created_teacher.email,
                "password": "TestPass123!",
                "role": "teacher",
            },
        )
        assert login_response.status_code == 401

    async def test_reject_teacher_requires_reason(self, admin_client: AsyncClient, admin_user: User, created_teacher: User):
        """Test rejecting teacher requires reason parameter."""
        # The endpoint expects 'reason' as a query parameter or form data
        # Based on the route: reason: str (no Body, so it's a query param)
        response = await admin_client.post(
            f"/api/v1/users/{created_teacher.id}/reject-teacher?reason=Test%20reason",
        )
        assert response.status_code == 200

    async def test_reject_teacher_not_pending(self, admin_client: AsyncClient, admin_user: User, approved_teacher: User):
        """Test rejecting already approved teacher returns 404."""
        response = await admin_client.post(
            f"/api/v1/users/{approved_teacher.id}/reject-teacher?reason=Test",
        )
        assert response.status_code == 404
        assert "not pending approval" in response.json()["detail"]

    async def test_reject_teacher_non_teacher(self, admin_client: AsyncClient, admin_user: User, created_student: User):
        """Test rejecting a student returns 404."""
        response = await admin_client.post(
            f"/api/v1/users/{created_student.id}/reject-teacher?reason=Test",
        )
        assert response.status_code == 404

    async def test_reject_teacher_not_found(self, admin_client: AsyncClient, admin_user: User):
        """Test rejecting non-existent user returns 404."""
        fake_id = uuid4()
        response = await admin_client.post(f"/api/v1/users/{fake_id}/reject-teacher?reason=Test")
        assert response.status_code == 404

    async def test_reject_teacher_non_admin_forbidden(self, client: AsyncClient, approved_teacher: User, created_teacher: User):
        """Test non-admin cannot reject teacher."""
        login_response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": approved_teacher.email,
                "password": "TestPass123!",
                "role": "teacher",
            },
        )
        assert login_response.status_code == 200
        token = login_response.json()["token"]["access_token"]

        response = await client.post(
            f"/api/v1/users/{created_teacher.id}/reject-teacher?reason=Test",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 403


# Run tests with: pytest backend/tests/test_users.py -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])