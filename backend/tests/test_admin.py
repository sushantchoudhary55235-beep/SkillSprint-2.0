"""
Tests for Phase 4.11 - Admin Module: platform analytics, roles and role changes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select

from app.models.user import User, UserRole, UserStatus
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.models.question import (
    Assessment,
    AssessmentAttempt,
    AssessmentType,
    AssessmentStatus,
    AssessmentAttemptStatus,
    Question,
    QuestionType,
    QuestionStatus,
    QuestionVisibility,
)


@pytest_asyncio.fixture
async def admin_client(client: AsyncClient, admin_user: User) -> AsyncClient:
    login_response = await client.post(
        "/api/v1/auth/login",
        json={"email": admin_user.email, "password": "AdminPass123!", "role": "admin"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["token"]["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


@pytest_asyncio.fixture
async def student_client(client: AsyncClient, created_student: User) -> AsyncClient:
    login_response = await client.post(
        "/api/v1/auth/login",
        json={"email": created_student.email, "password": "TestPass123!", "role": "student"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["token"]["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


@pytest_asyncio.fixture
async def teacher_client(client: AsyncClient, approved_teacher: User) -> AsyncClient:
    login_response = await client.post(
        "/api/v1/auth/login",
        json={"email": approved_teacher.email, "password": "TestPass123!", "role": "teacher"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["token"]["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


class TestAdminPermissions:
    async def test_overview_requires_authentication(self, client: AsyncClient):
        response = await client.get("/api/v1/admin/overview")
        assert response.status_code == 401

    async def test_overview_forbidden_for_student(self, student_client: AsyncClient):
        response = await student_client.get("/api/v1/admin/overview")
        assert response.status_code == 403

    async def test_overview_forbidden_for_teacher(self, teacher_client: AsyncClient):
        response = await teacher_client.get("/api/v1/admin/overview")
        assert response.status_code == 403

    async def test_institution_analytics_forbidden_for_student(
        self, student_client: AsyncClient
    ):
        response = await student_client.get("/api/v1/admin/analytics/institutions")
        assert response.status_code == 403

    async def test_roles_forbidden_for_teacher(self, teacher_client: AsyncClient):
        response = await teacher_client.get("/api/v1/admin/roles")
        assert response.status_code == 403

    async def test_role_change_forbidden_for_student(
        self, student_client: AsyncClient, admin_user: User
    ):
        response = await student_client.patch(
            f"/api/v1/users/{admin_user.id}/role", json={"role": "student"}
        )
        assert response.status_code == 403


class TestPlatformOverview:
    async def test_overview_counts_from_stored_data(
        self, admin_client: AsyncClient, created_student: User, created_teacher: User
    ):
        response = await admin_client.get("/api/v1/admin/overview")
        assert response.status_code == 200
        summary = response.json()["summary"]

        assert summary["total_users"] == 3  # admin + student + pending teacher
        assert summary["total_students"] == 1
        assert summary["active_students"] == 1
        assert summary["total_teachers"] == 1
        assert summary["active_teachers"] == 0
        assert summary["pending_teacher_approvals"] == 1
        assert summary["total_admins"] == 1
        assert summary["active_admins"] == 1
        assert summary["total_institutions"] == 1
        assert summary["total_attempts"] == 0
        assert summary["submitted_attempts"] == 0
        assert summary["average_score_percent"] is None

    async def test_overview_reflects_attempts(
        self, admin_client: AsyncClient, test_session, created_student: User
    ):
        assessment = Assessment(
            title="Admin Overview Test",
            assessment_type=AssessmentType.MOCK_TEST,
            status=AssessmentStatus.ACTIVE,
            owner_type="platform",
            owner_id=None,
        )
        test_session.add(assessment)
        await test_session.flush()

        attempt = AssessmentAttempt(
            assessment_id=assessment.id,
            student_id=created_student.id,
            status=AssessmentAttemptStatus.SUBMITTED,
            score=80.0,
            created_at=datetime.now(timezone.utc),
        )
        test_session.add(attempt)
        await test_session.flush()

        response = await admin_client.get("/api/v1/admin/overview")
        assert response.status_code == 200
        summary = response.json()["summary"]
        assert summary["total_assessments"] == 1
        assert summary["active_assessments"] == 1
        assert summary["total_attempts"] == 1
        assert summary["submitted_attempts"] == 1
        assert summary["average_score_percent"] == 80.0
        assert summary["active_students_last_30_days"] == 1


class TestInstitutionAnalytics:
    async def test_institution_rollup(
        self,
        admin_client: AsyncClient,
        test_session,
        institution: Institution,
        created_student: User,
        approved_teacher: User,
    ):
        assessment = Assessment(
            title="Institution Assessment",
            assessment_type=AssessmentType.MOCK_TEST,
            status=AssessmentStatus.ACTIVE,
            owner_type="institution",
            owner_id=institution.id,
        )
        test_session.add(assessment)
        await test_session.flush()

        attempt = AssessmentAttempt(
            assessment_id=assessment.id,
            student_id=created_student.id,
            status=AssessmentAttemptStatus.SUBMITTED,
            score=50.0,
            created_at=datetime.now(timezone.utc),
        )
        test_session.add(attempt)
        await test_session.flush()

        response = await admin_client.get("/api/v1/admin/analytics/institutions")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert len(data["items"]) == 1
        item = data["items"][0]
        assert item["institution_id"] == str(institution.id)
        assert item["code"] == institution.code
        assert item["total_students"] == 1
        assert item["active_students_last_30_days"] == 1
        assert item["total_teachers"] == 1
        assert item["total_assessments"] == 1
        assert item["total_attempts"] == 1
        assert item["submitted_attempts"] == 1
        assert item["average_score_percent"] == 50.0

    async def test_institution_rollup_empty(
        self, admin_client: AsyncClient, institution: Institution
    ):
        response = await admin_client.get("/api/v1/admin/analytics/institutions")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        item = data["items"][0]
        assert item["total_students"] == 0
        assert item["total_assessments"] == 0
        assert item["average_score_percent"] is None


class TestRoles:
    async def test_list_roles(self, admin_client: AsyncClient):
        response = await admin_client.get("/api/v1/admin/roles")
        assert response.status_code == 200
        data = response.json()
        roles = {r["role"]: r for r in data["roles"]}
        assert set(roles.keys()) == {"student", "teacher", "admin"}
        assert "take_assessments" in roles["student"]["permissions"]
        assert "manage_own_assessments" in roles["teacher"]["permissions"]
        assert "manage_users" in roles["admin"]["permissions"]
        assert "manage_roles" in data["permission_descriptions"]

    async def test_role_change_self_forbidden(
        self, admin_client: AsyncClient, admin_user: User
    ):
        response = await admin_client.patch(
            f"/api/v1/users/{admin_user.id}/role", json={"role": "student"}
        )
        assert response.status_code == 400
        assert "own role" in response.json()["detail"]

    async def test_role_change_invalid_role(
        self, admin_client: AsyncClient, created_student: User
    ):
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}/role", json={"role": "superhero"}
        )
        assert response.status_code == 422

    async def test_role_change_not_found(self, admin_client: AsyncClient):
        response = await admin_client.patch(
            f"/api/v1/users/{uuid4()}/role", json={"role": "teacher"}
        )
        assert response.status_code == 404

    async def test_role_change_student_without_teacher_profile_rejected(
        self, admin_client: AsyncClient, created_student: User
    ):
        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}/role", json={"role": "teacher"}
        )
        assert response.status_code == 400
        assert "teacher profile" in response.json()["detail"]

    async def test_role_change_student_to_teacher(
        self, admin_client: AsyncClient, test_session, created_student: User
    ):
        profile = TeacherProfile(
            user_id=created_student.id,
            employee_id="EMP-NEW-001",
            approval_status="pending",
        )
        test_session.add(profile)
        await test_session.flush()

        response = await admin_client.patch(
            f"/api/v1/users/{created_student.id}/role", json={"role": "teacher"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "teacher"
        assert data["status"] == "active"

        result = await test_session.execute(
            select(TeacherProfile).where(TeacherProfile.user_id == created_student.id)
        )
        updated_profile = result.scalar_one()
        assert updated_profile.approval_status == "approved"
        assert updated_profile.approved_at is not None

    async def test_role_change_teacher_to_student(
        self, admin_client: AsyncClient, test_session, approved_teacher: User
    ):
        profile = StudentProfile(
            user_id=approved_teacher.id,
            student_id="STU-NEW-001",
            institution_id=None,
        )
        test_session.add(profile)
        await test_session.flush()

        response = await admin_client.patch(
            f"/api/v1/users/{approved_teacher.id}/role", json={"role": "student"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "student"
        assert data["status"] == "active"

    async def test_non_superuser_cannot_change_admin_role(
        self, admin_client: AsyncClient, test_session, admin_user: User
    ):
        other_admin = User(
            email="admin2@example.com",
            password_hash=admin_user.password_hash,
            full_name="Second Admin",
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_verified=True,
            is_superuser=False,
        )
        test_session.add(other_admin)
        await test_session.flush()

        # Demote the caller's superuser flag so the guard applies to the target.
        admin = (await test_session.execute(select(User).where(User.id == admin_user.id))).scalar_one()
        admin.is_superuser = False
        await test_session.flush()

        response = await admin_client.patch(
            f"/api/v1/users/{other_admin.id}/role", json={"role": "student"}
        )
        assert response.status_code == 400
        assert "superuser" in response.json()["detail"]

    async def test_last_active_admin_is_protected(self, test_session, admin_user: User):
        from app.services.user_service import UserService

        svc = UserService()
        actor = User(
            id=uuid4(),
            email="actor@example.com",
            password_hash="x",
            full_name="Actor",
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_superuser=True,
        )
        with pytest.raises(ValueError, match="last active admin"):
            await svc.change_role(test_session, admin_user.id, UserRole.STUDENT, actor)
