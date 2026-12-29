"""Regression tests for assessment read authorization."""

from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.models.institution import Institution
from app.models.question import (
    Assessment,
    AssessmentStatus,
    AssessmentType,
    QuestionVisibility,
)
from app.models.teacher_profile import TeacherProfile
from app.models.user import User, UserRole, UserStatus
from app.services.assessment_service import AssessmentService
from app.schemas.question import AssessmentListParams


pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def scoped_assessments(test_session, approved_teacher, institution):
    """Create owner, same-institution, cross-institution, and private records."""
    own_profile_result = await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )
    own_profile = own_profile_result.scalar_one()

    other_institution = Institution(
        name="Other University",
        code=f"OTHER-{uuid4().hex[:8]}",
        email_domain=f"other-{uuid4().hex[:8]}.edu",
    )
    test_session.add(other_institution)
    await test_session.flush()

    async def new_teacher(email: str, employee_id: str, institution_id):
        user = User(
            email=email,
            password_hash="test-hash",
            full_name=email,
            role=UserRole.TEACHER,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        test_session.add(user)
        await test_session.flush()
        profile = TeacherProfile(
            user_id=user.id,
            employee_id=employee_id,
            institution_id=institution_id,
            approval_status="approved",
        )
        test_session.add(profile)
        return user, profile

    other_teacher, other_profile = await new_teacher(
        f"other-{uuid4().hex[:8]}@example.com", f"EMP-{uuid4().hex[:8]}", institution.id
    )
    outside_teacher, outside_profile = await new_teacher(
        f"outside-{uuid4().hex[:8]}@example.com", f"EMP-{uuid4().hex[:8]}", other_institution.id
    )
    await test_session.flush()

    def assessment(title, visibility, owner_type, owner_id, status=AssessmentStatus.DRAFT):
        row = Assessment(
            title=title,
            assessment_type=AssessmentType.MOCK_TEST,
            status=status,
            visibility=visibility,
            owner_type=owner_type,
            owner_id=owner_id,
        )
        test_session.add(row)
        return row

    own = assessment("Own private", QuestionVisibility.TEACHER_PRIVATE, "teacher", own_profile.id)
    same_institution = assessment(
        "Institution assessment", QuestionVisibility.INSTITUTION, "institution", institution.id
    )
    other_private = assessment(
        "Other teacher private", QuestionVisibility.TEACHER_PRIVATE, "teacher", other_profile.id
    )
    cross_institution = assessment(
        "Cross institution", QuestionVisibility.INSTITUTION, "institution", other_institution.id
    )
    platform = assessment("Platform assessment", QuestionVisibility.PLATFORM, "platform", None)
    await test_session.flush()

    return {
        "teacher": approved_teacher,
        "teacher_profile": own_profile,
        "other_teacher": other_teacher,
        "outside_teacher": outside_teacher,
        "outside_profile": outside_profile,
        "own": own,
        "same_institution": same_institution,
        "other_private": other_private,
        "cross_institution": cross_institution,
        "platform": platform,
    }


async def test_teacher_list_is_limited_to_assessments_they_can_access(test_session, scoped_assessments):
    data = scoped_assessments
    service = AssessmentService()
    params = AssessmentListParams()

    rows, total = await service.list_assessments(
        test_session, params, data["teacher"], data["teacher_profile"]
    )

    ids = {row.id for row in rows}
    assert ids == {
        data["own"].id,
        data["same_institution"].id,
        data["platform"].id,
    }
    assert total == 3


async def test_teacher_cannot_retrieve_other_teacher_private_or_cross_institution_assessments(
    test_session, scoped_assessments
):
    data = scoped_assessments
    service = AssessmentService()

    assert await service.get_assessment(
        test_session, data["other_private"].id, data["teacher"], data["teacher_profile"]
    ) is None
    assert await service.get_assessment(
        test_session, data["cross_institution"].id, data["teacher"], data["teacher_profile"]
    ) is None


async def test_teacher_can_retrieve_own_and_institution_assessments(test_session, scoped_assessments):
    data = scoped_assessments
    service = AssessmentService()

    own = await service.get_assessment(
        test_session, data["own"].id, data["teacher"], data["teacher_profile"]
    )
    institution = await service.get_assessment(
        test_session, data["same_institution"].id, data["teacher"], data["teacher_profile"]
    )

    assert own is not None and own.id == data["own"].id
    assert institution is not None and institution.id == data["same_institution"].id


async def test_student_active_assessment_and_admin_assessment_access_remain_available(
    test_session, scoped_assessments, created_student, admin_user
):
    data = scoped_assessments
    service = AssessmentService()
    draft_result = await service.get_assessment(
        test_session, data["platform"].id, created_student, None
    )
    assert draft_result is None

    data["platform"].status = AssessmentStatus.ACTIVE
    await test_session.flush()

    student_result = await service.get_assessment(
        test_session, data["platform"].id, created_student, None
    )
    admin_result = await service.get_assessment(
        test_session, data["other_private"].id, admin_user, None
    )

    assert student_result is not None and student_result.id == data["platform"].id
    assert admin_result is not None and admin_result.id == data["other_private"].id
