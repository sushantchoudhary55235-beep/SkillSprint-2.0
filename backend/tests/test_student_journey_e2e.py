"""End-to-end API test for the student personalized learning journey.

By default uses a temporary file-backed SQLite database. To run against the
local PostgreSQL development database, set E2E_DATABASE_URL to the local
postgresql+psycopg URL; the test then uses the migrated schema and removes its
own data afterwards. A fresh committed session is used per request, so every
step crosses the same transaction boundary as a real HTTP request. Covers:
admin/teacher question creation and approval -> teacher diagnostic assessment
creation and publish -> student opt-in -> diagnostic attempt -> skill profile ->
daily session -> completion -> XP/streak/rewards -> leaderboard.
"""

import os
import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import pwd_context
from app.main import app
from app.models.gamification import Achievement, Badge
from app.models.institution import Institution
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.user import User, UserRole, UserStatus
from app.services.auth_service import AuthService

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


POSTGRES_CLEANUP_TABLES = (
    "competition_answers", "competition_participants", "competitions", "ranking_history",
    "student_achievements", "xp_awards", "student_xp_levels", "streaks", "reward_history",
    "daily_learning_sessions", "learning_profiles",
    "assessment_attempts", "assessment_questions", "assessments",
    "question_approval_history", "question_options", "question_tag_links", "question_tags",
    "questions", "question_categories",
    "practice_answers", "practice_attempts", "practice_sessions", "code_submissions",
    "student_profiles", "teacher_profiles", "institutions", "users",
)


@pytest_asyncio.fixture
async def e2e_client(tmp_path):
    pg_url = os.getenv("E2E_DATABASE_URL")
    if pg_url:
        engine = create_async_engine(pg_url)
        # Use the schema created by Alembic migrations; do not create tables.
        async with engine.connect() as conn:
            table_names = await conn.run_sync(
                lambda sync_conn: set(inspect(sync_conn).get_table_names())
            )
        required = {
            "alembic_version", "learning_profiles", "daily_learning_sessions",
            "xp_levels", "badges", "achievements", "competitions",
        }
        missing = required - table_names
        assert not missing, f"Local PostgreSQL schema is missing tables: {sorted(missing)}"
    else:
        db_path = tmp_path / "journey.db"
        engine = create_async_engine(
            f"sqlite+aiosqlite:///{db_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    try:
        async with AsyncClient(app=app, base_url="http://test") as client:
            yield client, session_factory
    finally:
        app.dependency_overrides.clear()
        if pg_url:
            # Remove only the data created by this test; keep migration seeds
            # (xp_levels, badges, achievements, achievement_badges) and schema.
            async with engine.begin() as conn:
                await conn.exec_driver_sql(
                    "TRUNCATE TABLE " + ", ".join(POSTGRES_CLEANUP_TABLES) + " CASCADE"
                )
        await engine.dispose()


async def _seed_people_and_achievements(session_factory):
    async with session_factory() as db:
        institution = Institution(
            name="Journey University",
            code="JOURNEYUNI",
            email_domain="journey.edu",
        )
        db.add(institution)
        await db.flush()

        admin = User(
            email="journey.admin@example.com",
            password_hash=pwd_context.hash("AdminPass123!"),
            full_name="Journey Admin",
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        teacher_user = User(
            email="journey.teacher@example.com",
            password_hash=pwd_context.hash("TeacherPass123!"),
            full_name="Journey Teacher",
            role=UserRole.TEACHER,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        student_user = User(
            email="journey.student@example.com",
            password_hash=pwd_context.hash("StudentPass123!"),
            full_name="Journey Student",
            role=UserRole.STUDENT,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        db.add_all([admin, teacher_user, student_user])
        await db.flush()

        teacher_profile = TeacherProfile(
            user_id=teacher_user.id,
            employee_id="JTEACH001",
            institution_id=institution.id,
            approval_status="approved",
            approved_at=datetime.now(timezone.utc),
        )
        student_profile = StudentProfile(
            user_id=student_user.id,
            institution_id=institution.id,
            student_id="JSTU001",
        )
        db.add_all([teacher_profile, student_profile])
        await db.flush()

        # Achievement definitions normally seeded by migration 0004. Reuse
        # existing seed rows when present; create missing ones for plain SQLite.
        existing_codes = set(
            (await db.execute(select(Achievement.code))).scalars().all()
        )
        needed = (
            ("first_steps", "activity"),
            ("diagnostic_done", "assessment"),
            ("daily_learner", "practice"),
        )
        missing = [(code, category) for code, category in needed if code not in existing_codes]
        if missing:
            badge = Badge(
                slug=f"journey-badge-{uuid.uuid4().hex[:8]}",
                title="Journey Badge",
                icon="badge",
            )
            db.add(badge)
            await db.flush()
            for code, category in missing:
                db.add(Achievement(
                    code=code,
                    title=code.replace("_", " ").title(),
                    badge_id=badge.id,
                    category=category,
                    is_system=True,
                ))
        await db.commit()

        auth = AuthService()
        return {
            "institution_id": str(institution.id),
            "admin_token": auth.create_access_token(
                user_id=admin.id, email=admin.email, role=admin.role
            ),
            "teacher_token": auth.create_access_token(
                user_id=teacher_user.id, email=teacher_user.email, role=teacher_user.role
            ),
            "student_token": auth.create_access_token(
                user_id=student_user.id, email=student_user.email, role=student_user.role
            ),
            "student_id": str(student_user.id),
        }


async def _create_category(client, admin_token, name):
    response = await client.post(
        "/api/v1/questions/categories",
        headers=_auth(admin_token),
        json={"name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _create_approved_question(client, admin_token, category_id, title, difficulty="easy"):
    suffix = uuid.uuid4().hex[:6]
    response = await client.post(
        "/api/v1/questions/",
        headers=_auth(admin_token),
        json={
            "title": f"{title} {suffix}",
            "stem": "Pick the correct option.",
            "question_type": "mcq_single",
            "difficulty": difficulty,
            "visibility": "platform",
            "points": 1,
            "category_id": category_id,
            "options": [
                {"text": "Right", "is_correct": True, "sort_order": 0},
                {"text": "Wrong A", "is_correct": False, "sort_order": 1},
                {"text": "Wrong B", "is_correct": False, "sort_order": 2},
            ],
        },
    )
    assert response.status_code == 201, response.text
    question = response.json()

    submit = await client.post(
        f"/api/v1/questions/{question['id']}/submit", headers=_auth(admin_token)
    )
    assert submit.status_code == 200, submit.text

    approve = await client.post(
        f"/api/v1/questions/{question['id']}/approve", headers=_auth(admin_token)
    )
    assert approve.status_code == 200, approve.text

    options = approve.json()["options"]
    correct = next(o["id"] for o in options if o["is_correct"])
    wrong = next(o["id"] for o in options if not o["is_correct"])
    return {"id": question["id"], "correct": correct, "wrong": wrong}


class TestTeacherAuthoringFlow:
    async def test_teacher_creates_question_and_admin_approves_for_diagnostic(self, e2e_client):
        client, session_factory = e2e_client
        people = await _seed_people_and_achievements(session_factory)
        admin_token = people["admin_token"]
        teacher_token = people["teacher_token"]
        student_token = people["student_token"]

        category_id = await _create_category(client, admin_token, "Teacher Topic")

        created = await client.post(
            "/api/v1/questions/",
            headers=_auth(teacher_token),
            json={
                "title": "Teacher-authored question",
                "stem": "Pick one.",
                "question_type": "mcq_single",
                "difficulty": "easy",
                "visibility": "institution",
                "points": 1,
                "category_id": category_id,
                "options": [
                    {"text": "Right", "is_correct": True, "sort_order": 0},
                    {"text": "Wrong", "is_correct": False, "sort_order": 1},
                ],
            },
        )
        assert created.status_code == 201, created.text
        question = created.json()
        assert question["status"] == "draft"

        submitted = await client.post(
            f"/api/v1/questions/{question['id']}/submit", headers=_auth(teacher_token)
        )
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["status"] == "pending_approval"

        approved = await client.post(
            f"/api/v1/questions/{question['id']}/approve", headers=_auth(admin_token)
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "approved"

        assessment = await client.post(
            "/api/v1/assessments",
            headers=_auth(teacher_token),
            json={
                "title": "Teacher Diagnostic",
                "assessment_type": "diagnostic",
                "visibility": "institution",
                "question_ids": [question["id"]],
            },
        )
        assert assessment.status_code == 201, assessment.text
        assessment_id = assessment.json()["id"]

        publish = await client.post(
            f"/api/v1/assessments/{assessment_id}/publish", headers=_auth(teacher_token)
        )
        assert publish.status_code == 200, publish.text
        assert publish.json()["status"] == "active"

        student_view = await client.get(
            "/api/v1/assessments?assessment_type=diagnostic", headers=_auth(student_token)
        )
        assert student_view.status_code == 200, student_view.text
        assert assessment_id in [item["id"] for item in student_view.json()["items"]]


class TestStudentLearningJourneyEndToEnd:
    async def test_full_journey(self, e2e_client):
        client, session_factory = e2e_client
        people = await _seed_people_and_achievements(session_factory)
        admin_token = people["admin_token"]
        teacher_token = people["teacher_token"]
        student_token = people["student_token"]

        # ---------- 1. Admin creates categories and approved MCQ questions ----------
        algebra_cat = await _create_category(client, admin_token, "Algebra")
        geometry_cat = await _create_category(client, admin_token, "Geometry")

        algebra_questions = [
            await _create_approved_question(client, admin_token, algebra_cat, "Algebra Q")
            for _ in range(2)
        ]
        geometry_questions = [
            await _create_approved_question(client, admin_token, geometry_cat, "Geometry Q")
            for _ in range(4)
        ]
        all_questions = algebra_questions + geometry_questions

        # ---------- 2. Teacher creates and publishes diagnostic assessment ----------
        create_assessment = await client.post(
            "/api/v1/assessments",
            headers=_auth(teacher_token),
            json={
                "title": "Journey Diagnostic",
                "assessment_type": "diagnostic",
                "visibility": "institution",
                "shuffle_questions": False,
                "shuffle_options": False,
                "question_ids": [q["id"] for q in all_questions],
            },
        )
        assert create_assessment.status_code == 201, create_assessment.text
        assessment_id = create_assessment.json()["id"]

        publish = await client.post(
            f"/api/v1/assessments/{assessment_id}/publish", headers=_auth(teacher_token)
        )
        assert publish.status_code == 200, publish.text

        # ---------- 3. Student initializes personalized learning ----------
        status_before = await client.get("/api/v1/learning/status", headers=_auth(student_token))
        assert status_before.status_code == 200
        assert status_before.json()["activated"] is False

        activate = await client.post("/api/v1/learning/activate", headers=_auth(student_token))
        assert activate.status_code == 200, activate.text
        assert activate.json()["status"] == "pending_diagnostic"

        # Student sees the published diagnostic assessment.
        available = await client.get(
            "/api/v1/assessments?assessment_type=diagnostic", headers=_auth(student_token)
        )
        assert available.status_code == 200, available.text
        available_ids = [item["id"] for item in available.json()["items"]]
        assert assessment_id in available_ids

        # ---------- 4. Student takes the diagnostic ----------
        start = await client.post(
            f"/api/v1/assessments/{assessment_id}/attempts/start",
            headers=_auth(student_token),
        )
        assert start.status_code == 201, start.text
        attempt_id = start.json()["id"]

        algebra_ids = {q["id"] for q in algebra_questions}
        question_meta = {q["id"]: q for q in all_questions}
        attempted_question_ids = []
        for index in range(len(all_questions)):
            q_response = await client.get(
                f"/api/v1/attempts/{attempt_id}/questions/{index}",
                headers=_auth(student_token),
            )
            assert q_response.status_code == 200, q_response.text
            question = q_response.json()["question"]
            question_id = question["id"]
            attempted_question_ids.append(question_id)
            meta = question_meta[question_id]
            chosen = meta["correct"] if question_id in algebra_ids else meta["wrong"]
            # Options must not expose correctness to students.
            assert all("is_correct" not in option for option in question["options"])
            answer = await client.post(
                "/api/v1/attempts/answer",
                headers=_auth(student_token),
                json={
                    "question_id": question_id,
                    "answer_data": {"selected_option_ids": [chosen]},
                },
            )
            assert answer.status_code == 200, answer.text
            expected_correct = question_id in algebra_ids
            assert answer.json()["is_correct"] is expected_correct

        # All assigned questions were reachable through the attempt.
        assert set(attempted_question_ids) == set(question_meta.keys())

        submit = await client.post(
            f"/api/v1/attempts/{attempt_id}/submit",
            headers=_auth(student_token),
            json={"action": "submit"},
        )
        assert submit.status_code == 200, submit.text
        assert submit.json()["status"] == "submitted"

        # ---------- 5. Personalized profile is built from the diagnostic ----------
        status_after = await client.get("/api/v1/learning/status", headers=_auth(student_token))
        assert status_after.status_code == 200
        body = status_after.json()
        if body["status"] == "pending_diagnostic":
            # Frontend "Build my plan" action.
            completed = await client.post(
                "/api/v1/learning/diagnostic/complete", headers=_auth(student_token)
            )
            assert completed.status_code == 200, completed.text
            body = completed.json()
        assert body["status"] == "active"
        profile = body["skill_profile"]
        weak_ids = [topic["category_id"] for topic in profile["weak_topics"]]
        strong_ids = [topic["category_id"] for topic in profile["strong_topics"]]
        assert geometry_cat in weak_ids
        assert algebra_cat in strong_ids

        xp_after_diagnostic = (
            await client.get("/api/v1/gamification/xp", headers=_auth(student_token))
        ).json()["total_xp"]
        assert xp_after_diagnostic > 0

        # ---------- 6. Daily personalized session ----------
        session_response = await client.get(
            "/api/v1/learning/sessions/today", headers=_auth(student_token)
        )
        assert session_response.status_code == 200, session_response.text
        session = session_response.json()
        assert session["mode"] == "daily"
        assert len(session["questions"]) >= 1
        assert all("is_correct" not in option for q in session["questions"] for option in q["options"])

        for question in session["questions"]:
            meta = question_meta[question["id"]]
            answer = await client.post(
                f"/api/v1/learning/sessions/{session['id']}/answer",
                headers=_auth(student_token),
                json={"question_id": question["id"], "selected_option_ids": [meta["correct"]]},
            )
            assert answer.status_code == 200, answer.text
            assert answer.json()["is_correct"] is True

        complete = await client.post(
            f"/api/v1/learning/sessions/{session['id']}/complete",
            headers=_auth(student_token),
        )
        assert complete.status_code == 200, complete.text
        completion = complete.json()
        assert completion["correct_count"] == completion["total_questions"]
        assert completion["xp_awarded"] > 0

        # ---------- 7. Gamification: XP, streak, rewards, achievements ----------
        xp = (await client.get("/api/v1/gamification/xp", headers=_auth(student_token))).json()
        assert xp["total_xp"] > xp_after_diagnostic
        assert xp["level"] >= 1

        streak = (
            await client.get("/api/v1/gamification/streak", headers=_auth(student_token))
        ).json()
        assert streak["current_streak"] == 1
        assert streak["longest_streak"] >= 1

        rewards = (
            await client.get(
                "/api/v1/gamification/rewards/history?page=1&page_size=10",
                headers=_auth(student_token),
            )
        ).json()
        assert len(rewards["items"]) >= 2

        earned = (
            await client.get("/api/v1/gamification/achievements/earned", headers=_auth(student_token))
        ).json()
        earned_codes = {item["achievement"]["code"] for item in earned if item.get("achievement")}
        assert "first_steps" in earned_codes
        assert "diagnostic_done" in earned_codes
        assert "daily_learner" in earned_codes

        # ---------- 8. Leaderboard reflects the earned XP ----------
        leaderboard = (
            await client.get(
                "/api/v1/gamification/leaderboard?scope=global&period=weekly",
                headers=_auth(student_token),
            )
        ).json()
        assert leaderboard["period"] == "weekly"
        own_entry = next(
            (entry for entry in leaderboard["items"] if entry["is_current_student"]), None
        )
        assert own_entry is not None
        assert own_entry["total_xp"] == xp["total_xp"]
        assert leaderboard["current_student_rank"] == 1

        # ---------- 9. History endpoints reflect persisted work ----------
        history = (
            await client.get(
                "/api/v1/learning/sessions/history?limit=10", headers=_auth(student_token)
            )
        ).json()
        assert any(item["id"] == session["id"] and item["completed"] for item in history["items"])

        attempt_detail = (
            await client.get(f"/api/v1/attempts/{attempt_id}", headers=_auth(student_token))
        )
        assert attempt_detail.status_code == 200, attempt_detail.text
        assert attempt_detail.json()["status"] == "submitted"
