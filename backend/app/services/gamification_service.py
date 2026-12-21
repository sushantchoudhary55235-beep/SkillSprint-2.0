"""
Gamification Service

Handles XP awards, level calculation, streak updates, and achievement unlocking.
All award events are transaction-safe and duplicate-protected via unique event keys.
"""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select, func, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import User
from app.models.gamification import (
    XpLevel,
    Badge,
    Achievement,
    AchievementBadge,
    StudentAchievement,
    XpAward,
    StudentXpLevel,
    Streak,
    RewardHistory,
)


class GamificationError(Exception):
    """Base gamification exception."""
    pass


class XpAwardDuplicateError(GamificationError):
    """Raised when an XP award event already exists for the given key."""
    pass


class AchievementAlreadyUnlockedError(GamificationError):
    """Raised when an achievement is already unlocked for the student."""
    pass


class XpAwardSourceType:
    ASSESSMENT_COMPLETED = "assessment_completed"
    QUESTION_ANSWERED_CORRECTLY = "question_answered_correctly"


# ==================== Level helpers ====================


def compute_level(total_xp: int, level_table_rows: Optional[List[XpLevel]] = None) -> int:
    """Compute level from cumulative XP using level thresholds.

    If level_table_rows is provided it is used directly; otherwise callers should
    load XpLevel rows once and pass them in for efficiency.
    """
    if not level_table_rows:
        return 1
    best_level = 1
    for row in level_table_rows:
        if row.xp_required <= total_xp:
            best_level = row.level
        else:
            break
    return best_level


def compute_xp_for_level(level: int) -> int:
    """Standard XP curve: XP required at level N is N * 100.

    This matches a simple linear threshold so level tables can be pre-seeded
    with xp_required = level * 100.
    """
    return level * 100


def _utc_date(value: Optional[datetime]) -> Optional[datetime]:
    """Return a naive midnite UTC datetime for a given datetime (or None)."""
    if value is None:
        return None
    return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)


def _utc_now_midnight() -> datetime:
    """Naive midnight UTC for today."""
    now = datetime.now(timezone.utc)
    return datetime(now.year, now.month, now.day, tzinfo=timezone.utc)


# ==================== Core service ====================


class GamificationService:
    """Service for XP, levels, streaks, and achievements."""

    # ---- level table helpers ----

    async def ensure_level_table(
        self, db: AsyncSession
    ) -> List[XpLevel]:
        """Ensure level rows exist up to level 50 and return all rows sorted by level."""
        result = await db.execute(select(XpLevel).order_by(XpLevel.level))
        rows = list(result.scalars().all())

        if not rows:
            # Seed levels 1..50
            rows_to_add = [
                XpLevel(level=level, xp_required=compute_xp_for_level(level))
                for level in range(1, 51)
            ]
            db.add_all(rows_to_add)
            await db.flush()
            for row in rows_to_add:
                rows.append(row)

        return rows

    # ---- XP / level operations ----

    async def get_student_xp_level(
        self, db: AsyncSession, student_id: uuid.UUID
    ) -> Optional[StudentXpLevel]:
        result = await db.execute(
            select(StudentXpLevel).where(StudentXpLevel.student_id == student_id)
        )
        return result.scalar_one_or_none()

    async def get_student_summary(
        self, db: AsyncSession, student_id: uuid.UUID
    ) -> Dict[str, Any]:
        """Return XP, level, streak and counts of unlocked achievements for a student.

        This is a read-only summary computed from existing records; no fake stats.
        """
        xp_level_rows = await self.ensure_level_table(db)
        student_level_row = await self.get_student_xp_level(db, student_id)

        total_xp = student_level_row.total_xp if student_level_row else 0
        level = student_level_row.level if student_level_row else 1

        streak_row = await self._get_streak_row(db, student_id)
        current_streak = streak_row.current_streak if streak_row else 0
        longest_streak = streak_row.longest_streak if streak_row else 0

        ach_result = await db.execute(
            select(func.count()).where(
                StudentAchievement.student_id == student_id
            )
        )
        unlocked_count = ach_result.scalar() or 0

        return {
            "student_id": student_id,
            "total_xp": total_xp,
            "level": level,
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "unlocked_achievements": unlocked_count,
        }

    async def award_xp(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        xp_earned: int,
        event_type: str,
        event_key: str,
        description: Optional[str] = None,
        source_type: Optional[str] = None,
        source_id: Optional[uuid.UUID] = None,
        *,
        commit: bool = True,
    ) -> XpAward:
        """Award XP for a verified activity, ensuring no duplicate awards for the same event.

        Raises XpAwardDuplicateError if the event_key was already awarded.
        """
        if xp_earned <= 0:
            raise GamificationError("XP award must be positive")

        existing = await db.execute(
            select(XpAward).where(
                XpAward.student_id == student_id,
                XpAward.event_key == event_key,
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise XpAwardDuplicateError(
                f"XP award already exists for event_key={event_key}"
            )

        award = XpAward(
            student_id=student_id,
            xp_earned=xp_earned,
            event_type=event_type,
            event_key=event_key,
            description=description,
            source_type=source_type,
            source_id=source_id,
        )
        db.add(award)

        # Update student XP/level row
        level_row = await self.get_student_xp_level(db, student_id)
        if level_row is None:
            level_row = StudentXpLevel(student_id=student_id, level=1, total_xp=0)
            db.add(level_row)

        level_row.total_xp += xp_earned
        xp_total = level_row.total_xp

        level_rows = await self.ensure_level_table(db)
        new_level = compute_level(xp_total, level_rows)
        if new_level != level_row.level:
            level_row.level = new_level

        await db.flush()

        # Record reward history entry for the XP award
        history = RewardHistory(
            student_id=student_id,
            reward_type="xp_award",
            title=description or f"Earned {xp_earned} XP",
            description=f"{event_type}: {description or ''}".strip(),
            amount=xp_earned,
            source_type=source_type,
            source_id=source_id,
        )
        db.add(history)

        if commit:
            await db.commit()
            await db.refresh(award)
            await db.refresh(level_row)

        return award

    # ---- streak operations ----

    async def _get_streak_row(
        self, db: AsyncSession, student_id: uuid.UUID
    ) -> Optional[Streak]:
        result = await db.execute(
            select(Streak).where(Streak.student_id == student_id)
        )
        return result.scalar_one_or_none()

    async def record_activity(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        *,
        commit: bool = True,
    ) -> Streak:
        """Record one learning activity and update the daily streak if appropriate.

        Consecutive-day streaks are based on UTC calendar days. If the activity
        happens on the same UTC day as last_active_date, nothing changes. If it
        is the next UTC day, the streak increments. Otherwise the streak resets.
        """
        today = _utc_now_midnight()
        streak_row = await self._get_streak_row(db, student_id)

        if streak_row is None:
            streak_row = Streak(
                student_id=student_id,
                current_streak=1,
                longest_streak=1,
                last_active_date=today,
            )
            db.add(streak_row)
        else:
            last_date = _utc_date(streak_row.last_active_date)
            if last_date == today:
                # same day, no change
                pass
            elif last_date is None:
                streak_row.current_streak = 1
                streak_row.last_active_date = today
            else:
                # Check if activity is on the next consecutive day
                next_expected = last_date + timedelta(days=1)
                if today == next_expected:
                    streak_row.current_streak += 1
                else:
                    streak_row.current_streak = 1
                streak_row.last_active_date = today

            # Update longest streak
            if streak_row.current_streak > streak_row.longest_streak:
                streak_row.longest_streak = streak_row.current_streak

        await db.flush()

        # Check streak milestone achievements and reward history
        await self._maybe_award_streak_milestones(db, streak_row, today, commit=commit)

        if commit:
            await db.commit()
            await db.refresh(streak_row)

        return streak_row

    async def _maybe_award_streak_milestones(
        self,
        db: AsyncSession,
        streak_row: Streak,
        today: datetime,
        *,
        commit: bool = True,
    ) -> None:
        """Award streaks milestones at 7, 30, 60, 100 days.

        Milestones are awarded at most once per student per threshold using
        a deterministic event key of the form streak_milestone_{days}.
        """
        milestones = (7, 30, 60, 100)
        for days in milestones:
            if streak_row.current_streak >= days:
                event_key = f"streak_milestone_{days}"
                try:
                    await self.award_xp(
                        db,
                        streak_row.student_id,
                        xp_earned=days * 10,
                        event_type="streak_milestone",
                        event_key=event_key,
                        description=f"Reach a {days}-day streak",
                        source_type="streak",
                        source_id=None,
                        commit=False,
                    )
                except XpAwardDuplicateError:
                    # already awarded previously
                    pass

        if commit:
            await db.commit()

    # ---- attempt-based progress and rewards ----

    async def compute_student_progress(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        *,
        assessment_type: Optional[str] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> "StudentProgressSummary":
        """Compute overall student progress from assessment attempts.

        Only submitted/completed attempts count toward completed assessments.
        Questions with a recorded response count as answered; others are unanswered.
        """
        from app.schemas.gamification import StudentProgressSummary
        from app.models.question import (
            AssessmentAttempt,
            AssessmentAttemptStatus,
            Assessment,
            AssessmentQuestion,
        )
        from sqlalchemy.orm import selectinload

        query = select(AssessmentAttempt).where(
            AssessmentAttempt.student_id == student_id
        )

        if assessment_type:
            query = query.join(Assessment).where(
                Assessment.assessment_type == assessment_type
            )

        if from_date:
            query = query.where(AssessmentAttempt.started_at >= from_date)
        if to_date:
            query = query.where(AssessmentAttempt.started_at <= to_date)

        result = await db.execute(query.options(
            selectinload(AssessmentAttempt.assessment).selectinload(Assessment.questions).selectinload(AssessmentQuestion.question),
        ))
        attempts = list(result.scalars().all())

        total_questions_attempted = 0
        total_questions_answered = 0
        total_questions_correct = 0
        total_questions_incorrect = 0
        total_practice_time = 0
        completed_assessments = 0
        total_assessment_points_earned = 0.0
        total_assessment_max_score = 0
        assessment_score_sum = 0.0
        assessment_score_count = 0

        for attempt in attempts:
            assessment = attempt.assessment
            if assessment is None:
                continue

            questions = assessment.questions or []
            total_questions_attempted += len(questions)
            answered = 0
            correct = 0
            incorrect = 0

            answered = 0
            correct = 0
            incorrect = 0

            if attempt.responses:
                for q in questions:
                    if q.question is None:
                        continue
                    q_id_str = str(q.question_id)
                    if q_id_str in attempt.responses:
                        answered += 1
                        resp = attempt.responses[q_id_str]
                        if resp.get("is_correct"):
                            correct += 1
                        else:
                            incorrect += 1

            total_questions_answered += answered
            total_questions_correct += correct
            total_questions_incorrect += incorrect

            total_practice_time += attempt.time_spent_seconds or 0

            # Completed assessments: submitted or completed status
            completed_statuses = {
                AssessmentAttemptStatus.SUBMITTED,
                AssessmentAttemptStatus.COMPLETED,
            }
            if attempt.status in completed_statuses:
                completed_assessments += 1
                if attempt.points_earned is not None:
                    total_assessment_points_earned += attempt.points_earned
                if attempt.max_score is not None:
                    total_assessment_max_score += attempt.max_score
                if attempt.score is not None:
                    assessment_score_sum += attempt.score
                    assessment_score_count += 1

        accuracy = None
        if total_questions_answered > 0:
            accuracy = (total_questions_correct / total_questions_answered) * 100

        avg_score = None
        if assessment_score_count > 0:
            avg_score = assessment_score_sum / assessment_score_count

        unanswered = total_questions_attempted - total_questions_answered

        return StudentProgressSummary(
            student_id=student_id,
            questions_attempted=total_questions_attempted,
            questions_answered=total_questions_answered,
            questions_correct=total_questions_correct,
            questions_incorrect=total_questions_incorrect,
            questions_unanswered=unanswered,
            accuracy=accuracy,
            total_practice_time_seconds=total_practice_time,
            completed_assessments=completed_assessments,
            avg_assessment_score=avg_score,
            total_assessment_points_earned=total_assessment_points_earned if total_assessment_points_earned else None,
            total_assessment_max_score=total_assessment_max_score if total_assessment_max_score else None,
        )

    # ---- achievements ----

    async def list_achievement_definitions(
        self, db: AsyncSession, *, category: Optional[str] = None
    ) -> List[Achievement]:
        query = select(Achievement).options(selectinload(Achievement.badge))
        if category:
            query = query.where(Achievement.category == category)
        query = query.order_by(Achievement.code)
        result = await db.execute(query)
        return list(result.scalars().all())

    async def get_earned_achievements_for_student(
        self, db: AsyncSession, student_id: uuid.UUID
    ) -> List[StudentAchievement]:
        result = await db.execute(
            select(StudentAchievement)
            .where(StudentAchievement.student_id == student_id)
            .options(selectinload(StudentAchievement.achievement).selectinload(Achievement.badge))
            .order_by(StudentAchievement.unlocked_at.desc())
        )
        return list(result.scalars().all())

    async def try_unlock_achievement(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        achievement_code: str,
        *,
        commit: bool = True,
    ) -> StudentAchievement:
        """Unlock an achievement for a student if not already unlocked.

        Raises AchievementAlreadyUnlockedError if the student already has it.
        """
        # Find achievement definition
        result = await db.execute(
            select(Achievement).where(Achievement.code == achievement_code)
        )
        achievement = result.scalar_one_or_none()
        if achievement is None:
            raise GamificationError(f"Unknown achievement code: {achievement_code}")

        # Check if already unlocked
        existing = await db.execute(
            select(StudentAchievement).where(
                StudentAchievement.student_id == student_id,
                StudentAchievement.achievement_id == achievement.id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise AchievementAlreadyUnlockedError(
                f"Achievement {achievement_code} already unlocked for student"
            )

        student_achievement = StudentAchievement(
            student_id=student_id,
            achievement_id=achievement.id,
        )
        db.add(student_achievement)

        # Reward history entry
        history = RewardHistory(
            student_id=student_id,
            reward_type="achievement_unlock",
            title=achievement.title,
            description=achievement.description or f"Achievement: {achievement.title}",
            amount=None,
            source_type="achievement",
            source_id=achievement.id,
        )
        db.add(history)

        await db.flush()

        if commit:
            await db.commit()
            await db.refresh(student_achievement)

        return student_achievement

    # ---- reward history ----

    async def get_reward_history(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[RewardHistory], int]:
        count_result = await db.execute(
            select(func.count()).where(RewardHistory.student_id == student_id)
        )
        total = count_result.scalar() or 0

        query = (
            select(RewardHistory)
            .where(RewardHistory.student_id == student_id)
            .order_by(RewardHistory.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total


def get_gamification_service() -> GamificationService:
    """Dependency provider for GamificationService."""
    return GamificationService()
