import pytest
import pytest_asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from app.models.user import User, UserRole, UserStatus
from app.models.teacher_profile import TeacherProfile
from app.models.student_profile import StudentProfile
from app.models.institution import Institution
from app.models.question import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentType,
    AssessmentStatus,
    AssessmentAttemptStatus,
    Question,
    QuestionCategory,
    QuestionType,
)

from app.core.security import pwd_context


# ---------------- local helpers ----------------


async def create_question(db, teacher_user, count=1):
    from app.services.question_service import QuestionService
    from app.models.question import QuestionStatus
    from app.schemas.question import (
        QuestionCreate,
        QuestionType,
        QuestionVisibility,
        QuestionOptionCreate,
    )

    svc = QuestionService()
    questions = []
    for i in range(count):
        data = QuestionCreate(
            title=f"Test question {i}",
            stem="Test stem",
            question_type=QuestionType.MCQ_SINGLE,
            difficulty="medium",
            visibility=QuestionVisibility.TEACHER_PRIVATE,
            points=1,
            options=[
                QuestionOptionCreate(text="Correct", is_correct=True),
                QuestionOptionCreate(text="Wrong", is_correct=False),
            ],
        )
        question = await svc.create_question(db, data, teacher_user)
        question.status = QuestionStatus.APPROVED
        db.add(question)
        await db.flush()
        questions.append(question)
    return questions


async def create_assessment(db, teacher_user, questions, title="Test", publish=True):
    from app.services.assessment_service import AssessmentService
    from app.models.teacher_profile import TeacherProfile
    from app.schemas.question import (
        AssessmentCreate,
        AssessmentType,
        QuestionVisibility,
    )
    from sqlalchemy import select

    svc = AssessmentService()
    result = await db.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == teacher_user.id)
    )
    tp = result.scalar_one_or_none()
    data = AssessmentCreate(
        title=title,
        assessment_type=AssessmentType.PRACTICE_TEST,
        # Analytics scenarios need a student-visible assessment so an actual
        # attempt can be created. Private assessments remain teacher-only.
        visibility=QuestionVisibility.PLATFORM,
        question_ids=[q.id for q in questions],
    )
    assessment = await svc.create_assessment(db, data, teacher_user, tp)
    if publish and tp is not None:
        await svc.publish_assessment(db, assessment.id, teacher_user, tp)
    return assessment


async def create_assessment_attempt(db, student_user, assessment, status=None):
    from app.services.assessment_service import AssessmentService

    svc = AssessmentService()
    attempt = await svc.start_attempt(db, assessment.id, student_user)
    if status is not None:
        attempt = await svc.finalize_attempt(db, attempt.id, student_user, status)
    return attempt


async def finalize_attempt(db, attempt, student_user, action="submit"):
    from app.services.assessment_service import AssessmentService

    svc = AssessmentService()
    return await svc.finalize_attempt(db, attempt.id, student_user, action)


# ---------------- tests ----------------


class TestTeacherDashboardAnalytics:
    async def test_dashboard_empty(
        self, test_session, created_teacher, created_student
    ):
        from app.services.analytics_service import get_teacher_analytics_service

        svc = get_teacher_analytics_service()
        result = await svc.get_dashboard(test_session, created_teacher, page=1, page_size=20)
        assert result.summary.total_students == 1
        assert result.summary.active_students == 0
        assert result.summary.total_assessments_created == 0
        assert result.summary.assessment_participation_count == 0
        assert result.summary.completion_rate_percent is None
        assert result.summary.average_score_percent is None

    async def test_dashboard_with_students_and_assessments(
        self, test_session, created_teacher, created_student
    ):
        from app.services.analytics_service import get_teacher_analytics_service

        svc = get_teacher_analytics_service()
        student = created_student
        questions = await create_question(test_session, created_teacher, count=2)
        assessment = await create_assessment(
            test_session, created_teacher, questions, title="Test assessment"
        )

        attempt = await create_assessment_attempt(
            test_session, student, assessment
        )
        attempt.responses = {
            str(questions[0].id): {"is_correct": True, "points_earned": 1},
            str(questions[1].id): {"is_correct": False, "points_earned": 0},
        }
        test_session.add(attempt)
        await test_session.flush()
        attempt = await finalize_attempt(test_session, attempt, student, "submit")
        test_session.add(attempt)
        await test_session.flush()

        result = await svc.get_dashboard(test_session, created_teacher, page=1, page_size=20)
        assert result.summary.total_students == 1
        assert result.summary.total_assessments_created == 1
        assert result.summary.total_attempts == 1
        assert result.summary.submitted_attempts == 1
        assert result.summary.assessment_participation_count == 1
        assert result.summary.completed_assessment_count == 1
        assert result.summary.completion_rate_percent == 100.0
        assert result.summary.average_score_percent == 50.0
        assert len(result.student_summaries) == 1
        assert result.student_summaries[0].best_score_percent == 50.0

    async def test_dashboard_admin_sees_all_students(
        self, test_session, admin_user, created_student
    ):
        from app.services.analytics_service import get_teacher_analytics_service

        svc = get_teacher_analytics_service()
        result = await svc.get_dashboard(test_session, admin_user, page=1, page_size=20)
        assert result.summary.total_students == 1


class TestAssessmentAnalytics:
    async def test_assessment_analytics_empty(
        self, test_session, created_teacher
    ):
        from app.services.analytics_service import get_teacher_analytics_service

        svc = get_teacher_analytics_service()
        result = await svc.get_assessment_analytics(
            test_session, created_teacher, page=1, page_size=20
        )
        assert result.total == 0
        assert result.items == []

    async def test_assessment_analytics_with_attempts(
        self, test_session, created_teacher, created_student
    ):
        from app.services.analytics_service import get_teacher_analytics_service

        svc = get_teacher_analytics_service()
        student = created_student
        questions = await create_question(test_session, created_teacher, count=1)
        assessment = await create_assessment(
            test_session, created_teacher, questions, title="Test"
        )

        attempt = await create_assessment_attempt(
            test_session, student, assessment
        )
        attempt.responses = {
            str(questions[0].id): {"is_correct": False, "points_earned": 0},
        }
        test_session.add(attempt)
        await test_session.flush()
        attempt = await finalize_attempt(test_session, attempt, student, "submit")
        test_session.add(attempt)
        await test_session.flush()

        result = await svc.get_assessment_analytics(
            test_session, created_teacher, page=1, page_size=20
        )
        assert result.total == 1
        item = result.items[0]
        assert item.total_participants == 1
        assert item.total_attempts == 1
        assert item.submitted_attempts == 1
        assert item.average_score_percent == 0.0
        assert item.correct_response_rate_percent == 0.0
        assert item.incorrect_response_rate_percent == 100.0


class TestStudentAnalytics:
    async def test_student_analytics_with_attempts(
        self, test_session, created_teacher, created_student
    ):
        from app.services.analytics_service import get_teacher_analytics_service

        svc = get_teacher_analytics_service()
        student = created_student
        questions = await create_question(test_session, created_teacher, count=1)
        assessment = await create_assessment(
            test_session, created_teacher, questions, title="Test"
        )

        attempt = await create_assessment_attempt(
            test_session, student, assessment
        )
        attempt.responses = {
            str(questions[0].id): {"is_correct": True, "points_earned": 1},
        }
        test_session.add(attempt)
        await test_session.flush()
        attempt = await finalize_attempt(test_session, attempt, student, "submit")
        test_session.add(attempt)
        await test_session.flush()

        result = await svc.get_student_analytics(
            test_session, created_teacher, student.id, page=1, page_size=20
        )
        assert result.summary.total_attempts == 1
        assert result.summary.submitted_attempts == 1
        assert result.summary.average_score_percent == 100.0
        assert result.summary.best_score_percent == 100.0
        assert result.summary.completed_assessment_count == 1
        assert len(result.trend) == 1

    async def test_student_analytics_category_filter(
        self, test_session, created_teacher, created_student
    ):
        from app.services.analytics_service import get_teacher_analytics_service

        svc = get_teacher_analytics_service()
        student = created_student
        cat = QuestionCategory(name="Test", slug="test", path="/test/")
        test_session.add(cat)
        await test_session.flush()

        questions = await create_question(test_session, created_teacher, count=1)
        questions[0].category_id = cat.id
        test_session.add(questions[0])
        await test_session.flush()

        assessment = await create_assessment(
            test_session, created_teacher, [questions[0]], title="Test"
        )

        attempt = await create_assessment_attempt(
            test_session, student, assessment
        )
        attempt.responses = {
            str(questions[0].id): {"is_correct": True, "points_earned": 1},
        }
        test_session.add(attempt)
        await test_session.flush()
        attempt = await finalize_attempt(test_session, attempt, student, "submit")
        test_session.add(attempt)
        await test_session.flush()

        result_all = await svc.get_student_analytics(
            test_session, created_teacher, student.id, page=1, page_size=20
        )
        assert len(result_all.category_strengths) == 1

        result_cat = await svc.get_student_analytics(
            test_session,
            created_teacher,
            student.id,
            category_id=cat.id,
            page=1,
            page_size=20,
        )
        assert len(result_cat.category_strengths) == 1

    async def test_student_analytics_needs_attention(
        self, test_session, created_teacher, created_student
    ):
        from app.services.analytics_service import get_teacher_analytics_service

        svc = get_teacher_analytics_service()
        student = created_student
        result = await svc.get_student_analytics(
            test_session, created_teacher, student.id, page=1, page_size=20
        )
        assert result.summary.needs_attention is False


class TestClassAndInstitutionAnalytics:
    async def test_institution_analytics(
        self, test_session, created_teacher, created_student
    ):
        from app.services.analytics_service import get_teacher_analytics_service

        svc = get_teacher_analytics_service()
        student = created_student
        questions = await create_question(test_session, created_teacher, count=1)
        assessment = await create_assessment(
            test_session, created_teacher, questions, title="Test"
        )

        attempt = await create_assessment_attempt(
            test_session, student, assessment
        )
        attempt.responses = {
            str(questions[0].id): {"is_correct": True, "points_earned": 1},
        }
        test_session.add(attempt)
        await test_session.flush()
        attempt = await finalize_attempt(test_session, attempt, student, "submit")
        test_session.add(attempt)
        await test_session.flush()

        result = await svc.get_institution_analytics(
            test_session, created_teacher, page=1, page_size=20
        )
        assert result.summary.total_students == 1
        assert result.summary.total_assessments_created == 1
        assert result.summary.total_attempts == 1
        assert result.summary.average_score_percent == 100.0
        assert len(result.assessment_summaries) == 1

    async def test_institution_analytics_student_sees_403(
        self, test_session, created_student
    ):
        from app.services.analytics_service import (
            TeacherAnalyticsService,
            AnalyticsPermissionError,
        )

        svc = TeacherAnalyticsService()
        with pytest.raises(AnalyticsPermissionError):
            await svc.get_institution_analytics(
                test_session, created_student, page=1, page_size=20
            )

    async def test_empty_data_cases(
        self, test_session, created_teacher, created_student
    ):
        from app.services.analytics_service import get_teacher_analytics_service
        from app.models.teacher_profile import TeacherProfile
        from sqlalchemy import select

        svc = get_teacher_analytics_service()

        dashboard = await svc.get_dashboard(test_session, created_teacher, page=1, page_size=20)
        assert dashboard.summary.total_students == 1

        assessments = await svc.get_assessment_analytics(
            test_session, created_teacher, page=1, page_size=20
        )
        assert assessments.total == 0

        result = await test_session.execute(
            select(TeacherProfile.institution_id).where(
                TeacherProfile.user_id == created_teacher.id
            )
        )
        institution_id = result.scalar_one()
        code_result = await test_session.execute(
            select(Institution.code).where(Institution.id == institution_id)
        )
        code = code_result.scalar_one()

        class_result = await svc.get_class_analytics(
            test_session, created_teacher, code, page=1, page_size=20
        )
        assert class_result.summary.total_students == 1
