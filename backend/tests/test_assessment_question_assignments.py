"""API regression tests for ordered assessment question assignments."""

from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.question import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentStatus,
    AssessmentType,
    AssessmentAttemptStatus,
    Question,
    QuestionStatus,
    QuestionType,
    QuestionVisibility,
)
from app.models.teacher_profile import TeacherProfile
from app.models.user import User, UserRole, UserStatus

pytestmark = pytest.mark.asyncio


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def make_question(session, owner_id, title, *, status=QuestionStatus.APPROVED, visibility=QuestionVisibility.TEACHER_PRIVATE):
    question = Question(
        title=title,
        stem=f"Stem for {title}",
        question_type=QuestionType.MCQ_SINGLE,
        difficulty="hard",
        visibility=visibility,
        owner_type="teacher",
        owner_id=owner_id,
        status=status,
        points=2,
    )
    session.add(question)
    await session.flush()
    return question


async def make_assessment(session, teacher_profile, questions, title="Assignment regression"):
    assessment = Assessment(
        title=title,
        assessment_type=AssessmentType.MOCK_TEST,
        status=AssessmentStatus.DRAFT,
        visibility=QuestionVisibility.TEACHER_PRIVATE,
        owner_type="teacher",
        owner_id=teacher_profile.id,
    )
    session.add(assessment)
    await session.flush()
    for order_index, question in enumerate(questions):
        session.add(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_id=question.id,
                order_index=order_index,
                points=question.points,
            )
        )
    await session.flush()
    return assessment


async def test_assessment_detail_returns_ordered_question_metadata(
    client, test_session, approved_teacher, approved_teacher_token
):
    profile = (await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )).scalar_one()
    first = await make_question(test_session, profile.id, "First assigned question")
    second = await make_question(test_session, profile.id, "Second assigned question")
    assessment = await make_assessment(test_session, profile, [first, second])

    response = await client.get(
        f"/api/v1/assessments/{assessment.id}/questions",
        headers=auth(approved_teacher_token),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert [item["question_id"] for item in body] == [str(first.id), str(second.id)]
    assert [item["order_index"] for item in body] == [0, 1]
    assert [item["question_title"] for item in body] == [first.title, second.title]
    assert [item["question_type"] for item in body] == ["mcq_single", "mcq_single"]
    assert [item["difficulty"] for item in body] == ["hard", "hard"]


async def test_patch_replaces_assignments_in_requested_order(
    client, test_session, approved_teacher, approved_teacher_token
):
    profile = (await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )).scalar_one()
    first = await make_question(test_session, profile.id, "Original first")
    second = await make_question(test_session, profile.id, "Original second")
    third = await make_question(test_session, profile.id, "Replacement third")
    assessment = await make_assessment(test_session, profile, [first, second])

    response = await client.patch(
        f"/api/v1/assessments/{assessment.id}",
        headers=auth(approved_teacher_token),
        json={"question_ids": [str(third.id), str(first.id)]},
    )

    assert response.status_code == 200, response.text
    questions = response.json()["questions"]
    assert [item["question_id"] for item in questions] == [str(third.id), str(first.id)]
    assert [item["order_index"] for item in questions] == [0, 1]
    persisted = (await test_session.execute(
        select(AssessmentQuestion).where(AssessmentQuestion.assessment_id == assessment.id).order_by(AssessmentQuestion.order_index)
    )).scalars().all()
    assert [link.question_id for link in persisted] == [third.id, first.id]


async def test_patch_rejects_duplicate_question_ids(
    client, test_session, approved_teacher, approved_teacher_token
):
    profile = (await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )).scalar_one()
    question = await make_question(test_session, profile.id, "Duplicate candidate")
    assessment = await make_assessment(test_session, profile, [])

    response = await client.patch(
        f"/api/v1/assessments/{assessment.id}",
        headers=auth(approved_teacher_token),
        json={"question_ids": [str(question.id), str(question.id)]},
    )

    assert response.status_code == 422, response.text


@pytest.mark.parametrize("candidate_kind", ["unapproved", "inaccessible", "missing"])
async def test_patch_rejects_unapproved_inaccessible_or_missing_questions(
    client, test_session, approved_teacher, approved_teacher_token, candidate_kind
):
    profile = (await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )).scalar_one()
    assessment = await make_assessment(test_session, profile, [])
    if candidate_kind == "unapproved":
        candidate = await make_question(
            test_session, profile.id, "Unapproved candidate", status=QuestionStatus.PENDING_APPROVAL
        )
        question_id = candidate.id
    elif candidate_kind == "inaccessible":
        candidate = await make_question(
            test_session, uuid4(), "Private to another owner", visibility=QuestionVisibility.TEACHER_PRIVATE
        )
        question_id = candidate.id
    else:
        question_id = uuid4()

    response = await client.patch(
        f"/api/v1/assessments/{assessment.id}",
        headers=auth(approved_teacher_token),
        json={"question_ids": [str(question_id)]},
    )

    assert response.status_code == 422, response.text


async def test_patch_rejects_replacement_after_attempt_exists(
    client, test_session, approved_teacher, approved_teacher_token, created_student
):
    profile = (await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )).scalar_one()
    original = await make_question(test_session, profile.id, "Existing assignment")
    replacement = await make_question(test_session, profile.id, "Late replacement")
    assessment = await make_assessment(test_session, profile, [original])
    attempt = AssessmentAttempt(
        assessment_id=assessment.id,
        student_id=created_student.id,
        status=AssessmentAttemptStatus.IN_PROGRESS,
    )
    test_session.add(attempt)
    await test_session.flush()

    response = await client.patch(
        f"/api/v1/assessments/{assessment.id}",
        headers=auth(approved_teacher_token),
        json={"question_ids": [str(replacement.id)]},
    )

    assert response.status_code == 422, response.text
    persisted = (await test_session.execute(
        select(AssessmentQuestion).where(AssessmentQuestion.assessment_id == assessment.id).order_by(AssessmentQuestion.order_index)
    )).scalars().all()
    assert [link.question_id for link in persisted] == [original.id]


async def test_student_cannot_patch_assessment_assignments(
    client, test_session, approved_teacher, approved_teacher_token, student_token
):
    profile = (await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )).scalar_one()
    question = await make_question(test_session, profile.id, "Protected assignment")
    assessment = await make_assessment(test_session, profile, [question])

    response = await client.patch(
        f"/api/v1/assessments/{assessment.id}",
        headers=auth(student_token),
        json={"question_ids": []},
    )

    assert response.status_code == 404, response.text

    assignments = await client.get(
        f"/api/v1/assessments/{assessment.id}/questions",
        headers=auth(student_token),
    )
    assert assignments.status_code == 403, assignments.text

    student_detail = await client.get(
        f"/api/v1/assessments/{assessment.id}",
        headers=auth(student_token),
    )
    assert student_detail.status_code == 404, student_detail.text


async def test_visible_non_owner_teacher_gets_forbidden_on_patch(
    client, test_session, approved_teacher, approved_teacher_token, institution
):
    profile = (await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )).scalar_one()
    question = await make_question(test_session, profile.id, "Institution question")
    assessment = await make_assessment(test_session, profile, [question])
    assessment.visibility = QuestionVisibility.INSTITUTION
    await test_session.flush()

    other = User(
        email=f"peer-{uuid4().hex[:8]}@example.com",
        password_hash="test-hash",
        full_name="Peer Teacher",
        role=UserRole.TEACHER,
        status=UserStatus.ACTIVE,
        is_verified=True,
    )
    test_session.add(other)
    await test_session.flush()
    other_profile = TeacherProfile(
        user_id=other.id,
        employee_id=f"EMP-{uuid4().hex[:8]}",
        institution_id=institution.id,
        approval_status="approved",
    )
    test_session.add(other_profile)
    await test_session.flush()
    from app.services.auth_service import AuthService

    other_token = AuthService().create_access_token(user_id=other.id, email=other.email, role=other.role)
    response = await client.patch(
        f"/api/v1/assessments/{assessment.id}",
        headers=auth(other_token),
        json={"question_ids": [str(question.id)]},
    )

    assert response.status_code == 403, response.text
