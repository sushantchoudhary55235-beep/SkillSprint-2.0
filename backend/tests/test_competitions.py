"""Tests for leaderboards, daily challenges, weekly missions and competitions."""

import uuid
from datetime import datetime, timezone, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.models.competition import Competition, CompetitionParticipant, RankingHistory
from app.models.gamification import StudentXpLevel
from app.models.question import (
    Question,
    QuestionOption,
    QuestionCategory,
    QuestionType,
    QuestionStatus,
    QuestionVisibility,
)
from app.models.student_profile import StudentProfile
from app.models.institution import Institution

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def competition_questions(test_session):
    suffix = uuid.uuid4().hex[:8]
    category = QuestionCategory(name="Competition Topic", slug=f"comp-{suffix}", path=f"/comp-{suffix}/", level=0)
    test_session.add(category)
    await test_session.flush()
    questions = []
    for index in range(6):
        question = Question(
            title=f"Competition Q{index}",
            stem="Choose the correct option.",
            question_type=QuestionType.MCQ_SINGLE,
            difficulty="medium",
            status=QuestionStatus.APPROVED,
            visibility=QuestionVisibility.PLATFORM,
            owner_type="platform",
            points=1,
            category_id=category.id,
        )
        test_session.add(question)
        await test_session.flush()
        correct_id = None
        for opt_index in range(3):
            option = QuestionOption(
                question_id=question.id,
                text=f"Choice {opt_index}",
                is_correct=opt_index == (index % 3),
                sort_order=opt_index,
            )
            test_session.add(option)
            await test_session.flush()
            if opt_index == (index % 3):
                correct_id = option.id
        questions.append((question, correct_id))
    await test_session.flush()
    return questions


class TestPeriodicEvents:
    async def test_list_creates_daily_weekly_monthly_events(
        self, client, created_student, student_token, competition_questions
    ):
        response = await client.get("/api/v1/competitions", headers=_auth(student_token))
        assert response.status_code == 200
        body = response.json()
        kinds = {item["kind"] for item in body["items"]}
        assert "daily_challenge" in kinds
        assert "weekly_mission" in kinds
        assert "daily_challenge" in kinds
        for item in body["items"]:
            assert item["question_count"] > 0

    async def test_events_are_not_duplicated_on_repeated_lists(
        self, client, test_session, created_student, student_token, competition_questions
    ):
        await client.get("/api/v1/competitions", headers=_auth(student_token))
        await client.get("/api/v1/competitions", headers=_auth(student_token))
        count = len((await test_session.execute(
            select(Competition).where(Competition.kind == "daily_challenge")
        )).scalars().all())
        assert count == 1


class TestCompetitionFlow:
    async def test_join_answer_complete_and_history(
        self, client, test_session, created_student, student_token, competition_questions
    ):
        listing = (await client.get("/api/v1/competitions", headers=_auth(student_token))).json()
        daily = next(item for item in listing["items"] if item["kind"] == "daily_challenge")
        competition_id = daily["id"]

        join = await client.post(
            f"/api/v1/competitions/{competition_id}/join", headers=_auth(student_token)
        )
        assert join.status_code == 200
        assert join.json()["status"] == "joined"

        detail = await client.get(f"/api/v1/competitions/{competition_id}", headers=_auth(student_token))
        assert detail.status_code == 200
        questions = detail.json()["questions"]
        assert len(questions) == daily["question_count"]
        for q in questions:
            assert all("is_correct" not in opt for opt in q["options"])

        # Submit first answer correctly (find stored correct option)
        first = questions[0]
        db_question = await test_session.get(Question, uuid.UUID(first["id"]))
        options = (await test_session.execute(
            select(QuestionOption).where(QuestionOption.question_id == db_question.id)
        )).scalars().all()
        correct_option = next(o for o in options if o.is_correct)
        answer = await client.post(
            f"/api/v1/competitions/{competition_id}/answer",
            headers=_auth(student_token),
            json={"question_id": first["id"], "selected_option_ids": [str(correct_option.id)]},
        )
        assert answer.status_code == 200
        assert answer.json()["is_correct"] is True
        assert answer.json()["points_earned"] == 10.0

        duplicate = await client.post(
            f"/api/v1/competitions/{competition_id}/answer",
            headers=_auth(student_token),
            json={"question_id": first["id"], "selected_option_ids": [str(correct_option.id)]},
        )
        assert duplicate.status_code == 422

        complete = await client.post(
            f"/api/v1/competitions/{competition_id}/complete", headers=_auth(student_token)
        )
        assert complete.status_code == 200
        result = complete.json()
        assert result["rank"] == 1
        assert result["score"] == 10.0
        assert result["xp_awarded"] > 0

        leaderboard = await client.get(
            f"/api/v1/competitions/{competition_id}/leaderboard", headers=_auth(student_token)
        )
        assert leaderboard.status_code == 200
        entries = leaderboard.json()["items"]
        assert entries[0]["is_current_student"] is True
        assert entries[0]["score"] == 10.0

        history = await client.get("/api/v1/competitions/me/history", headers=_auth(student_token))
        assert history.status_code == 200
        assert any(item["competition_id"] == competition_id for item in history.json()["ranking_history"])
        assert len(history.json()["rewards"]) >= 1

        # Re-completing does not duplicate XP
        xp_before = (await test_session.execute(
            select(StudentXpLevel).where(StudentXpLevel.student_id == created_student.id)
        )).scalar_one().total_xp
        again = await client.post(
            f"/api/v1/competitions/{competition_id}/complete", headers=_auth(student_token)
        )
        assert again.status_code == 200
        await test_session.refresh((await test_session.execute(
            select(StudentXpLevel).where(StudentXpLevel.student_id == created_student.id)
        )).scalar_one())
        xp_after = (await test_session.execute(
            select(StudentXpLevel).where(StudentXpLevel.student_id == created_student.id)
        )).scalar_one().total_xp
        assert xp_after == xp_before

    async def test_cannot_answer_without_joining(
        self, client, created_student, student_token, competition_questions
    ):
        listing = (await client.get("/api/v1/competitions", headers=_auth(student_token))).json()
        daily = next(item for item in listing["items"] if item["kind"] == "daily_challenge")
        response = await client.post(
            f"/api/v1/competitions/{daily['id']}/answer",
            headers=_auth(student_token),
            json={"question_id": str(uuid.uuid4()), "selected_option_ids": []},
        )
        assert response.status_code == 403

    async def test_student_cannot_create_competition(
        self, client, created_student, student_token, competition_questions
    ):
        now = datetime.now(timezone.utc)
        response = await client.post(
            "/api/v1/competitions",
            headers=_auth(student_token),
            json={
                "title": "Bad",
                "kind": "tournament",
                "scope": "global",
                "start_at": now.isoformat(),
                "end_at": (now + timedelta(days=1)).isoformat(),
            },
        )
        assert response.status_code == 403

    async def test_institution_competition_is_isolated(
        self, client, test_session, created_student, student_token, competition_questions
    ):
        other_institution = Institution(
            name=f"Other Inst {uuid.uuid4().hex[:6]}",
            code=f"OTH{uuid.uuid4().hex[:5]}",
        )
        test_session.add(other_institution)
        await test_session.flush()
        now = datetime.now(timezone.utc)
        hidden = Competition(
            title="Other Institution Tournament",
            kind="tournament",
            scope="institution",
            institution_id=other_institution.id,
            start_at=now - timedelta(hours=1),
            end_at=now + timedelta(days=1),
            status="active",
            question_ids=[str(competition_questions[0][0].id)],
            question_count=1,
            xp_reward=10,
        )
        test_session.add(hidden)
        await test_session.flush()
        listing = await client.get("/api/v1/competitions", headers=_auth(student_token))
        ids = {item["id"] for item in listing.json()["items"]}
        assert str(hidden.id) not in ids
        detail = await client.get(f"/api/v1/competitions/{hidden.id}", headers=_auth(student_token))
        assert detail.status_code == 403

    async def test_participant_cannot_answer_question_outside_competition(
        self, client, test_session, created_student, student_token, competition_questions
    ):
        listing = (await client.get("/api/v1/competitions", headers=_auth(student_token))).json()
        daily = next(item for item in listing["items"] if item["kind"] == "daily_challenge")
        await client.post(f"/api/v1/competitions/{daily['id']}/join", headers=_auth(student_token))
        outsider = competition_questions[-1][0]
        detail = (await client.get(
            f"/api/v1/competitions/{daily['id']}", headers=_auth(student_token)
        )).json()
        listed_ids = {q["id"] for q in detail["questions"]}
        # Find a question not present in the event when the bank has more than the event size
        outside_ids = [str(q.id) for q, _ in competition_questions if str(q.id) not in listed_ids]
        if not outside_ids:
            pytest.skip("All bank questions are part of the daily challenge")
        response = await client.post(
            f"/api/v1/competitions/{daily['id']}/answer",
            headers=_auth(student_token),
            json={"question_id": outside_ids[0], "selected_option_ids": []},
        )
        assert response.status_code == 422


class TestLeaderboardPeriods:
    async def test_weekly_and_monthly_leaderboard_include_recent_xp(
        self, client, test_session, created_student, student_token, competition_questions
    ):
        listing = (await client.get("/api/v1/competitions", headers=_auth(student_token))).json()
        daily = next(item for item in listing["items"] if item["kind"] == "daily_challenge")
        await client.post(f"/api/v1/competitions/{daily['id']}/join", headers=_auth(student_token))
        await client.post(f"/api/v1/competitions/{daily['id']}/complete", headers=_auth(student_token))

        for period in ("all", "weekly", "monthly"):
            response = await client.get(
                f"/api/v1/gamification/leaderboard?scope=global&period={period}",
                headers=_auth(student_token),
            )
            assert response.status_code == 200
            body = response.json()
            assert body["period"] == period
            entry = next(item for item in body["items"] if item["is_current_student"])
            assert entry["total_xp"] > 0

    async def test_invalid_period_rejected(self, client, created_student, student_token):
        response = await client.get(
            "/api/v1/gamification/leaderboard?period=yearly", headers=_auth(student_token)
        )
        assert response.status_code == 422
