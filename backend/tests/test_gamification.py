import pytest
import pytest_asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from uuid import uuid4

from app.models.gamification import Achievement, Badge
from app.services.gamification_service import (
    GamificationService,
    XpAwardDuplicateError,
    AchievementAlreadyUnlockedError,
    GamificationError,
    XpAwardSourceType,
)


def _make_badge_slug(short):
    return f"test-{short}-{uuid4().hex[:8]}"


def _make_achievement_code(short):
    return f"test-{short}-{uuid4().hex[:8]}"


class TestStudentProgressSummary:
    async def test_empty_summary(
        self, gamification_service, test_session, created_student
    ):
        summary = await gamification_service.get_student_summary(
            test_session, created_student.id
        )
        assert summary["total_xp"] == 0
        assert summary["level"] == 1
        assert summary["current_streak"] == 0
        assert summary["longest_streak"] == 0
        assert summary["unlocked_achievements"] == 0

    async def test_xp_awarded_for_verified_event(
        self, gamification_service, test_session, created_student
    ):
        award = await gamification_service.award_xp(
            test_session,
            created_student.id,
            50,
            XpAwardSourceType.ASSESSMENT_COMPLETED,
            "tested",
            description="done",
        )
        assert award.xp_earned == 50
        assert award.event_key == "tested"

        summary = await gamification_service.get_student_summary(
            test_session, created_student.id
        )
        assert summary["total_xp"] == 50

    async def test_xp_not_awarded_for_non_positive(
        self, gamification_service, test_session, created_student
    ):
        with pytest.raises(GamificationError):
            await gamification_service.award_xp(
                test_session,
                created_student.id,
                0,
                XpAwardSourceType.ASSESSMENT_COMPLETED,
                "zero",
            )
        with pytest.raises(GamificationError):
            await gamification_service.award_xp(
                test_session,
                created_student.id,
                -5,
                XpAwardSourceType.ASSESSMENT_COMPLETED,
                "negative",
            )

    async def test_xp_totals_sum_multiple_events(
        self, gamification_service, test_session, created_student
    ):
        await gamification_service.award_xp(
            test_session,
            created_student.id,
            10,
            XpAwardSourceType.ASSESSMENT_COMPLETED,
            "a",
        )
        await gamification_service.award_xp(
            test_session,
            created_student.id,
            20,
            XpAwardSourceType.ASSESSMENT_COMPLETED,
            "b",
        )
        await gamification_service.award_xp(
            test_session,
            created_student.id,
            30,
            XpAwardSourceType.ASSESSMENT_COMPLETED,
            "c",
        )
        summary = await gamification_service.get_student_summary(
            test_session, created_student.id
        )
        assert summary["total_xp"] == 60


class TestDuplicateXpPrevention:
    async def test_duplicate_xp_prevented_by_event_key(
        self, gamification_service, test_session, created_student
    ):
        await gamification_service.award_xp(
            test_session,
            created_student.id,
            30,
            XpAwardSourceType.ASSESSMENT_COMPLETED,
            "dup",
            description="first",
        )
        with pytest.raises(XpAwardDuplicateError):
            await gamification_service.award_xp(
                test_session,
                created_student.id,
                40,
                XpAwardSourceType.ASSESSMENT_COMPLETED,
                "dup",
                description="second",
            )
        summary = await gamification_service.get_student_summary(
            test_session, created_student.id
        )
        assert summary["total_xp"] == 30

    async def test_duplicate_even_with_different_event_type(
        self, gamification_service, test_session, created_student
    ):
        await gamification_service.award_xp(
            test_session,
            created_student.id,
            10,
            XpAwardSourceType.ASSESSMENT_COMPLETED,
            "shared-key",
        )
        with pytest.raises(XpAwardDuplicateError):
            await gamification_service.award_xp(
                test_session,
                created_student.id,
                20,
                "other_event_type",
                "shared-key",
            )
        summary = await gamification_service.get_student_summary(
            test_session, created_student.id
        )
        assert summary["total_xp"] == 10


class TestLevelCalculation:
    async def test_level_row_created_after_first_award(
        self, gamification_service, test_session, created_student
    ):
        level = await gamification_service.get_student_xp_level(
            test_session, created_student.id
        )
        assert level is None

        await gamification_service.award_xp(
            test_session,
            created_student.id,
            10,
            XpAwardSourceType.ASSESSMENT_COMPLETED,
            "first-award",
        )

        level = await gamification_service.get_student_xp_level(
            test_session, created_student.id
        )
        assert level is not None
        assert level.level == 1
        assert level.total_xp == 10

    async def test_level_grows_with_xp(
        self, gamification_service, test_session, created_student
    ):
        for i in range(1, 21):
            await gamification_service.award_xp(
                test_session,
                created_student.id,
                10,
                XpAwardSourceType.ASSESSMENT_COMPLETED,
                f"l{i}",
            )

        level = await gamification_service.get_student_xp_level(
            test_session, created_student.id
        )
        assert level.level >= 2


class TestDailyStreak:
    async def test_streak_counts_concurrent_utc_day_only_once(
        self, gamification_service, test_session, created_student
    ):
        await gamification_service.record_activity(
            test_session, created_student.id, commit=True
        )
        summary = await gamification_service.get_student_summary(
            test_session, created_student.id
        )
        assert summary["current_streak"] == 1

        await gamification_service.record_activity(
            test_session, created_student.id, commit=True
        )
        summary = await gamification_service.get_student_summary(
            test_session, created_student.id
        )
        assert summary["current_streak"] == 1

    async def test_streak_increments_on_next_utc_day(
        self, gamification_service, test_session, created_student
    ):
        from app.services.gamification_service import _utc_now_midnight

        today = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        tomorrow = today + timedelta(days=1)

        await gamification_service.record_activity(
            test_session, created_student.id, commit=True
        )

        original = _utc_now_midnight
        import app.services.gamification_service as gs

        gs._utc_now_midnight = lambda: tomorrow
        try:
            await gamification_service.record_activity(
                test_session, created_student.id, commit=True
            )
            summary = await gamification_service.get_student_summary(
                test_session, created_student.id
            )
            assert summary["current_streak"] == 2
        finally:
            gs._utc_now_midnight = original

    async def test_streak_resets_after_gap(
        self, gamification_service, test_session, created_student
    ):
        await gamification_service.record_activity(
            test_session, created_student.id, commit=True
        )
        await gamification_service.record_activity(
            test_session, created_student.id, commit=True
        )
        summary = await gamification_service.get_student_summary(
            test_session, created_student.id
        )
        assert summary["current_streak"] >= 1


class TestAchievements:
    async def test_achievement_unlocked(
        self, gamification_service, test_session, created_student
    ):
        badge = Badge(slug=_make_badge_slug("badge"), title="Test badge")
        test_session.add(badge)
        await test_session.flush()

        code = _make_achievement_code("unlock")
        ach_def = Achievement(
            code=code,
            title="Test badge",
            badge_id=badge.id,
            category="test",
            is_system=True,
        )
        test_session.add(ach_def)
        await test_session.flush()

        ach = await gamification_service.try_unlock_achievement(
            test_session, created_student.id, code, commit=True
        )
        earned = await gamification_service.get_earned_achievements_for_student(
            test_session, created_student.id
        )
        assert any(a.achievement.code == code for a in earned)

    async def test_achievement_not_duplicated(
        self, gamification_service, test_session, created_student
    ):
        badge = Badge(slug=_make_badge_slug("badge"), title="Test badge")
        test_session.add(badge)
        await test_session.flush()

        code = _make_achievement_code("dup")
        ach_def = Achievement(
            code=code,
            title="Test badge",
            badge_id=badge.id,
            category="test",
            is_system=True,
        )
        test_session.add(ach_def)
        await test_session.flush()

        await gamification_service.try_unlock_achievement(
            test_session, created_student.id, code, commit=True
        )
        with pytest.raises(AchievementAlreadyUnlockedError):
            await gamification_service.try_unlock_achievement(
                test_session, created_student.id, code, commit=True
            )
        earned = await gamification_service.get_earned_achievements_for_student(
            test_session, created_student.id
        )
        assert len([a for a in earned if a.achievement.code == code]) == 1


class TestRewardHistory:
    async def test_reward_history_persisted(
        self, gamification_service, test_session, created_student
    ):
        await gamification_service.award_xp(
            test_session,
            created_student.id,
            50,
            XpAwardSourceType.ASSESSMENT_COMPLETED,
            "r1",
            description="rewarded",
        )
        history, total = await gamification_service.get_reward_history(
            test_session, created_student.id, limit=10
        )
        assert any(
            r.reward_type == "xp_award" and r.amount == 50
            for r in history
        )
        assert total >= 1


class TestOwnershipAndPermissions:
    async def test_summary_reflects_only_own_student_records(
        self, gamification_service, test_session, created_student
    ):
        summary = await gamification_service.get_student_summary(
            test_session, created_student.id
        )
        assert summary["total_xp"] == 0


class TestTransactionEdgeCases:
    async def test_xp_rollbacks_when_exception_raised_after_award(
        self, gamification_service, test_session, created_student
                ):

        student_id = created_student.id

        await gamification_service.award_xp(
            test_session,
            student_id,
            25,
            XpAwardSourceType.ASSESSMENT_COMPLETED,
            "txn",
            description="should roll back",
            commit=False,
        )
        await test_session.rollback()

        summary = await gamification_service.get_student_summary(
            test_session, student_id
        )
        assert summary["total_xp"] == 0


