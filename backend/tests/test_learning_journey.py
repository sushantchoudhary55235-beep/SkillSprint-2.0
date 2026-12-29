"""Tests for opt-in personalized learning journey and gamification integration."""

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.models.gamification import Badge, Achievement, StudentXpLevel, Streak, XpAward, RewardHistory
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
from app.models.user import User, UserRole, UserStatus
from app.services.learning_journey_service import LearningJourneyService, LearningValidationError

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _make_category(test_session, name: str, slug: str) -> QuestionCategory:
    category = QuestionCategory(name=name, slug=slug, path=f"/{slug}/", level=0, sort_order=0)
    test_session.add(category)
    await test_session.flush()
    return category


async def _make_question(test_session, category, *, difficulty="easy", correct_index=0, title=None):
    question = Question(
        title=title or f"Question {uuid.uuid4().hex[:6]}",
        stem="Pick the right answer.",
        question_type=QuestionType.MCQ_SINGLE,
        difficulty=difficulty,
        status=QuestionStatus.APPROVED,
        visibility=QuestionVisibility.PLATFORM,
        owner_type="platform",
        points=2,
        estimated_time_seconds=60,
        category_id=category.id,
    )
    test_session.add(question)
    await test_session.flush()
    correct_option_id = None
    for index in range(3):
        option = QuestionOption(
            question_id=question.id,
            text=f"Option {index}",
            is_correct=index == correct_index,
            sort_order=index,
        )
        test_session.add(option)
        await test_session.flush()
        if index == correct_index:
            correct_option_id = option.id
    await test_session.flush()
    return question, correct_option_id


@pytest_asyncio.fixture
async def question_bank(test_session):
    suffix = uuid.uuid4().hex[:8]
    weak_category = await _make_category(test_session, "Weak Topic", f"weak-{suffix}")
    strong_category = await _make_category(test_session, "Strong Topic", f"strong-{suffix}")
    weak_questions = []
    for _ in range(6):
        weak_questions.append(await _make_question(test_session, weak_category, difficulty="easy"))
    strong_questions = []
    for _ in range(2):
        strong_questions.append(await _make_question(test_session, strong_category, difficulty="medium"))
    return {
        "weak_category": weak_category,
        "strong_category": strong_category,
        "weak_questions": weak_questions,
        "strong_questions": strong_questions,
    }


@pytest_asyncio.fixture
async def diagnostic_attempt(test_session, created_student, question_bank):
    weak_question, weak_correct = question_bank["weak_questions"][0]
    strong_question, _ = question_bank["strong_questions"][0]
    assessment = Assessment(
        title="Diagnostic Test",
        assessment_type=AssessmentType.DIAGNOSTIC,
        status=AssessmentStatus.ACTIVE,
        visibility=QuestionVisibility.PLATFORM,
        owner_type="platform",
        passing_score=50,
    )
    test_session.add(assessment)
    await test_session.flush()
    test_session.add(AssessmentQuestion(assessment_id=assessment.id, question_id=weak_question.id, order_index=0))
    test_session.add(AssessmentQuestion(assessment_id=assessment.id, question_id=strong_question.id, order_index=1))
    await test_session.flush()
    attempt = AssessmentAttempt(
        assessment_id=assessment.id,
        student_id=created_student.id,
        status=AssessmentAttemptStatus.SUBMITTED,
        started_at=datetime.now(timezone.utc),
        submitted_at=datetime.now(timezone.utc),
        score=50.0,
        passed=False,
        responses={
            str(weak_question.id): {"is_correct": False, "points_earned": 0},
            str(strong_question.id): {"is_correct": True, "points_earned": 1},
        },
    )
    test_session.add(attempt)
    await test_session.flush()
    return {"assessment": assessment, "attempt": attempt, "weak_question": weak_question, "strong_question": strong_question}


@pytest_asyncio.fixture
async def seeded_achievements(test_session):
    suffix = uuid.uuid4().hex[:8]
    badge = Badge(slug=f"test-badge-{suffix}", title="Test Badge")
    test_session.add(badge)
    await test_session.flush()
    for code in ("first_steps", "diagnostic_done", "daily_learner", "challenge_winner"):
        test_session.add(Achievement(
            code=code,
            title=code.replace("_", " ").title(),
            badge_id=badge.id,
            category="test",
            is_system=True,
        ))
    await test_session.flush()


class TestLearningOptIn:
    async def test_status_not_activated_by_default(self, client, created_student, student_token):
        response = await client.get("/api/v1/learning/status", headers=_auth(student_token))
        assert response.status_code == 200
        body = response.json()
        assert body["activated"] is False
        assert body["status"] == "not_started"

    async def test_activate_creates_pending_profile(self, client, created_student, student_token):
        response = await client.post("/api/v1/learning/activate", headers=_auth(student_token))
        assert response.status_code == 200
        body = response.json()
        assert body["activated"] is True
        assert body["status"] == "pending_diagnostic"

    async def test_non_student_cannot_use_learning(self, client, approved_teacher_token):
        response = await client.get("/api/v1/learning/status", headers=_auth(approved_teacher_token))
        assert response.status_code == 403

    async def test_session_requires_diagnostic(self, client, created_student, student_token, question_bank):
        await client.post("/api/v1/learning/activate", headers=_auth(student_token))
        response = await client.get("/api/v1/learning/sessions/today", headers=_auth(student_token))
        assert response.status_code == 422
        assert "diagnostic" in response.json()["detail"].lower()


class TestDiagnosticProfile:
    async def test_complete_diagnostic_builds_skill_profile(
        self, client, created_student, student_token, question_bank, diagnostic_attempt
    ):
        await client.post("/api/v1/learning/activate", headers=_auth(student_token))
        response = await client.post("/api/v1/learning/diagnostic/complete", headers=_auth(student_token))
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "active"
        profile = body["skill_profile"]
        assert profile["questions_answered"] == 2
        assert profile["questions_correct"] == 1
        weak_ids = [t["category_id"] for t in profile["weak_topics"]]
        strong_ids = [t["category_id"] for t in profile["strong_topics"]]
        assert str(question_bank["weak_category"].id) in weak_ids
        assert str(question_bank["strong_category"].id) in strong_ids
        assert body["diagnostic_attempt_id"] == str(diagnostic_attempt["attempt"].id)

    async def test_complete_diagnostic_without_attempt_fails(self, client, created_student, student_token):
        await client.post("/api/v1/learning/activate", headers=_auth(student_token))
        response = await client.post("/api/v1/learning/diagnostic/complete", headers=_auth(student_token))
        assert response.status_code == 422


class TestDailyLearningSession:
    async def _active_student(self, client, student_token):
        await client.post("/api/v1/learning/activate", headers=_auth(student_token))
        response = await client.post("/api/v1/learning/diagnostic/complete", headers=_auth(student_token))
        assert response.status_code == 200

    async def test_daily_session_is_personalized_from_weak_topic(
        self, client, created_student, student_token, question_bank, diagnostic_attempt
    ):
        await self._active_student(client, student_token)
        response = await client.get("/api/v1/learning/sessions/today", headers=_auth(student_token))
        assert response.status_code == 200
        body = response.json()
        assert body["mode"] == "daily"
        assert body["topic_name"] == "Weak Topic"
        assert len(body["questions"]) >= 1
        for question in body["questions"]:
            assert all("is_correct" not in option for option in question["options"])

    async def test_answer_completion_awards_xp_streak_and_adapts_difficulty(
        self, client, test_session, created_student, student_token, question_bank, diagnostic_attempt, seeded_achievements
    ):
        await self._active_student(client, student_token)
        session_body = (await client.get("/api/v1/learning/sessions/today", headers=_auth(student_token))).json()
        session_id = session_body["id"]
        questions = session_body["questions"]
        # Answer all questions correctly using stored options
        for question in questions:
            q_row = await test_session.get(Question, uuid.UUID(question["id"]))
            result = await test_session.execute(
                select(QuestionOption).where(QuestionOption.question_id == q_row.id)
            )
            correct = [o.id for o in result.scalars().all() if o.is_correct][0]
            answer_response = await client.post(
                f"/api/v1/learning/sessions/{session_id}/answer",
                headers=_auth(student_token),
                json={"question_id": question["id"], "selected_option_ids": [str(correct)]},
            )
            assert answer_response.status_code == 200
            assert answer_response.json()["is_correct"] is True
            # Duplicate answer must be rejected
            duplicate = await client.post(
                f"/api/v1/learning/sessions/{session_id}/answer",
                headers=_auth(student_token),
                json={"question_id": question["id"], "selected_option_ids": [str(correct)]},
            )
            assert duplicate.status_code == 422

        complete = await client.post(
            f"/api/v1/learning/sessions/{session_id}/complete", headers=_auth(student_token)
        )
        assert complete.status_code == 200
        result = complete.json()
        assert result["score"] == 100.0
        assert result["xp_awarded"] > 0
        assert result["difficulty_updated"] == "hard"

        # Persisted XP, streak and reward rows
        xp_row = (await test_session.execute(
            select(StudentXpLevel).where(StudentXpLevel.student_id == created_student.id)
        )).scalar_one()
        assert xp_row.total_xp == result["xp_awarded"]
        streak_row = (await test_session.execute(
            select(Streak).where(Streak.student_id == created_student.id)
        )).scalar_one()
        assert streak_row.current_streak == 1
        rewards = (await test_session.execute(
            select(RewardHistory).where(RewardHistory.student_id == created_student.id)
        )).scalars().all()
        assert len(rewards) >= 1

        # XP and streak API reflect the stored values
        xp_api = (await client.get("/api/v1/gamification/xp", headers=_auth(student_token))).json()
        assert xp_api["total_xp"] == result["xp_awarded"]
        streak_api = (await client.get("/api/v1/gamification/streak", headers=_auth(student_token))).json()
        assert streak_api["current_streak"] == 1

        # Same session completion again does not duplicate XP
        again = await client.post(
            f"/api/v1/learning/sessions/{session_id}/complete", headers=_auth(student_token)
        )
        assert again.status_code == 200
        xp_after = (await test_session.execute(
            select(StudentXpLevel).where(StudentXpLevel.student_id == created_student.id)
        )).scalar_one()
        assert xp_after.total_xp == result["xp_awarded"]

    async def test_pause_blocks_new_sessions_and_resume_restores(
        self, client, created_student, student_token, question_bank, diagnostic_attempt
    ):
        await self._active_student(client, student_token)
        pause = await client.post("/api/v1/learning/pause", headers=_auth(student_token))
        assert pause.status_code == 200
        assert pause.json()["status"] == "paused"
        blocked = await client.post(
            "/api/v1/learning/sessions", headers=_auth(student_token), json={"mode": "practice"}
        )
        assert blocked.status_code == 422
        resume = await client.post("/api/v1/learning/resume", headers=_auth(student_token))
        assert resume.status_code == 200
        assert resume.json()["status"] == "active"
        created = await client.post(
            "/api/v1/learning/sessions", headers=_auth(student_token), json={"mode": "practice"}
        )
        assert created.status_code == 201

    async def test_revision_mode_uses_incorrect_questions(
        self, client, test_session, created_student, student_token, question_bank, diagnostic_attempt
    ):
        await self._active_student(client, student_token)
        # diagnostic_attempt has one incorrect question in the weak category
        revision = await client.post(
            "/api/v1/learning/sessions", headers=_auth(student_token), json={"mode": "revision"}
        )
        assert revision.status_code == 201
        question_ids = [q["id"] for q in revision.json()["questions"]]
        assert str(diagnostic_attempt["weak_question"].id) in question_ids

    async def test_other_student_cannot_access_session(
        self, client, test_session, created_student, student_token, question_bank, diagnostic_attempt
    ):
        await self._active_student(client, student_token)
        session = (await client.get("/api/v1/learning/sessions/today", headers=_auth(student_token))).json()
        other = User(
            email=f"other-{uuid.uuid4().hex[:6]}@example.com",
            password_hash="x",
            full_name="Other Student",
            role=UserRole.STUDENT,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        test_session.add(other)
        await test_session.flush()
        from app.services.auth_service import AuthService

        other_token = AuthService().create_access_token(user_id=other.id, email=other.email, role=other.role)
        response = await client.get(f"/api/v1/learning/sessions/{session['id']}", headers=_auth(other_token))
        assert response.status_code == 404
