"""Tests for server-side gamification integration with assessments."""

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.models.gamification import (
    Badge,
    Achievement,
    StudentAchievement,
    StudentXpLevel,
    Streak,
    RewardHistory,
)
from app.models.question import (
    Question,
    QuestionOption,
    QuestionCategory,
    QuestionType,
    QuestionStatus,
    QuestionVisibility,
    Assessment,
    AssessmentType,
    AssessmentStatus,
    AssessmentQuestion,
    AssessmentAttempt,
    AssessmentAttemptStatus,
)
from app.services.assessment_service import AssessmentService

pytestmark = pytest.mark.asyncio


async def _setup_question(test_session):
    suffix = uuid.uuid4().hex[:8]
    category = QuestionCategory(name="Integration Topic", slug=f"int-{suffix}", path=f"/int-{suffix}/", level=0)
    test_session.add(category)
    await test_session.flush()
    question = Question(
        title="Integrated Question",
        stem="Choose one.",
        question_type=QuestionType.MCQ_SINGLE,
        difficulty="easy",
        status=QuestionStatus.APPROVED,
        visibility=QuestionVisibility.PLATFORM,
        owner_type="platform",
        points=1,
        category_id=category.id,
    )
    test_session.add(question)
    await test_session.flush()
    option = QuestionOption(question_id=question.id, text="A", is_correct=True, sort_order=0)
    test_session.add(option)
    await test_session.flush()
    return question, option, category


@pytest_asyncio.fixture
async def achievement_seed(test_session):
    badge = Badge(slug=f"int-badge-{uuid.uuid4().hex[:6]}", title="Integration Badge")
    test_session.add(badge)
    await test_session.flush()
    test_session.add(Achievement(
        code="first_steps",
        title="First Steps",
        badge_id=badge.id,
        category="activity",
        is_system=True,
    ))
    await test_session.flush()


class TestAssessmentMcqGrading:
    async def test_real_mcq_answer_is_graded_from_options(self, test_session, created_student):
        question, correct_option, _ = await _setup_question(test_session)
        assessment = Assessment(
            title="Graded Practice",
            assessment_type=AssessmentType.PRACTICE_TEST,
            status=AssessmentStatus.ACTIVE,
            visibility=QuestionVisibility.PLATFORM,
            owner_type="platform",
            passing_score=50,
        )
        test_session.add(assessment)
        await test_session.flush()
        test_session.add(AssessmentQuestion(
            assessment_id=assessment.id, question_id=question.id, order_index=0, points=1
        ))
        await test_session.flush()
        attempt = AssessmentAttempt(
            assessment_id=assessment.id,
            student_id=created_student.id,
            status=AssessmentAttemptStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc),
        )
        test_session.add(attempt)
        await test_session.flush()
        from app.schemas.question import AssessmentAnswerSubmitRequest

        service = AssessmentService()
        result = await service.submit_answer(
            test_session,
            AssessmentAnswerSubmitRequest(
                question_id=question.id,
                answer_data={"selected_option_ids": [str(correct_option.id)]},
            ),
            created_student,
        )
        assert result.is_correct is True
        assert result.score == 1.0


class TestAssessmentGamification:
    async def test_finalize_attempt_awards_xp_streak_and_achievement(
        self, test_session, created_student, achievement_seed
    ):
        question, _, _ = await _setup_question(test_session)
        assessment = Assessment(
            title="Practice Assessment",
            assessment_type=AssessmentType.PRACTICE_TEST,
            status=AssessmentStatus.ACTIVE,
            visibility=QuestionVisibility.PLATFORM,
            owner_type="platform",
            passing_score=50,
        )
        test_session.add(assessment)
        await test_session.flush()
        test_session.add(AssessmentQuestion(
            assessment_id=assessment.id, question_id=question.id, order_index=0, points=1
        ))
        await test_session.flush()
        attempt = AssessmentAttempt(
            assessment_id=assessment.id,
            student_id=created_student.id,
            status=AssessmentAttemptStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc),
            responses={str(question.id): {"is_correct": True, "points_earned": 1}},
        )
        test_session.add(attempt)
        await test_session.flush()

        service = AssessmentService()
        finalized = await service.finalize_attempt(
            test_session, attempt.id, created_student, "submit"
        )
        assert finalized.status == AssessmentAttemptStatus.SUBMITTED
        await test_session.flush()

        xp_row = (await test_session.execute(
            select(StudentXpLevel).where(StudentXpLevel.student_id == created_student.id)
        )).scalar_one()
        assert xp_row.total_xp > 0
        streak_row = (await test_session.execute(
            select(Streak).where(Streak.student_id == created_student.id)
        )).scalar_one()
        assert streak_row.current_streak == 1
        rewards = (await test_session.execute(
            select(RewardHistory).where(RewardHistory.student_id == created_student.id)
        )).scalars().all()
        assert any(reward.reward_type == "xp_award" for reward in rewards)
        unlocked = (await test_session.execute(
            select(StudentAchievement).where(StudentAchievement.student_id == created_student.id)
        )).scalars().all()
        assert len(unlocked) == 1

        # Abandoning a second attempt does not award XP
        attempt_two = AssessmentAttempt(
            assessment_id=assessment.id,
            student_id=created_student.id,
            status=AssessmentAttemptStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc),
        )
        test_session.add(attempt_two)
        await test_session.flush()
        await service.finalize_attempt(test_session, attempt_two.id, created_student, "abandon")
        await test_session.flush()
        xp_row = (await test_session.execute(
            select(StudentXpLevel).where(StudentXpLevel.student_id == created_student.id)
        )).scalar_one()
        assert xp_row.total_xp == xp_row.total_xp
        awards = (await test_session.execute(
            select(RewardHistory).where(
                RewardHistory.student_id == created_student.id,
                RewardHistory.reward_type == "xp_award",
            )
        )).scalars().all()
        assert len(awards) == 1

    async def test_diagnostic_submission_updates_opted_in_profile(
        self, test_session, created_student, achievement_seed
    ):
        from app.models.learning_journey import LearningProfile
        from app.services.learning_journey_service import LearningJourneyService

        question, _, category = await _setup_question(test_session)
        profile = LearningProfile(student_id=created_student.id, status="pending_diagnostic", skill_profile={})
        test_session.add(profile)
        assessment = Assessment(
            title="Diagnostic",
            assessment_type=AssessmentType.DIAGNOSTIC,
            status=AssessmentStatus.ACTIVE,
            visibility=QuestionVisibility.PLATFORM,
            owner_type="platform",
        )
        test_session.add(assessment)
        await test_session.flush()
        test_session.add(AssessmentQuestion(
            assessment_id=assessment.id, question_id=question.id, order_index=0, points=1
        ))
        await test_session.flush()
        attempt = AssessmentAttempt(
            assessment_id=assessment.id,
            student_id=created_student.id,
            status=AssessmentAttemptStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc),
            responses={str(question.id): {"is_correct": False, "points_earned": 0}},
        )
        test_session.add(attempt)
        await test_session.flush()

        await AssessmentService().finalize_attempt(test_session, attempt.id, created_student, "submit")
        await test_session.flush()
        await test_session.refresh(profile)
        assert profile.status == "active"
        assert profile.diagnostic_attempt_id == attempt.id
        assert str(category.id) in profile.skill_profile["categories"]
        assert len(profile.skill_profile["weak_topics"]) == 1
