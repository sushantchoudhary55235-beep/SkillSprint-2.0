"""Competition, daily challenge and weekly mission service.

All scores are graded on the server from stored question options. Rankings are
computed from persisted participant rows. Institution-scoped events are only
visible to students of that institution.
"""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import select, desc, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.competition import (
    Competition,
    CompetitionParticipant,
    CompetitionAnswer,
    RankingHistory,
)
from app.models.learning_journey import DailyLearningSession, LearningProfile
from app.models.question import Question, QuestionStatus, QuestionType, QuestionVisibility
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.user import User, UserRole
from app.services.gamification_service import GamificationService, get_gamification_service
from app.services.learning_journey_service import grade_mcq_answer


class CompetitionError(Exception):
    """Base competition error."""


class CompetitionPermissionError(CompetitionError):
    """Raised on scope or ownership violations."""


class CompetitionValidationError(CompetitionError):
    """Raised when an action is not valid for the current competition state."""


KIND_TITLES = {
    "daily_challenge": "Daily Challenge",
    "weekly_mission": "Weekly Mission",
    "weekly_competition": "Weekly Competition",
    "monthly_competition": "Monthly Championship",
    "tournament": "Tournament",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value is None:
        return value
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class CompetitionService:
    def __init__(self, gamification: Optional[GamificationService] = None) -> None:
        self.gamification = gamification or get_gamification_service()

    # ---------- helpers ----------

    async def _student_institution_id(self, db: AsyncSession, student_id: uuid.UUID) -> Optional[uuid.UUID]:
        result = await db.execute(
            select(StudentProfile.institution_id).where(StudentProfile.user_id == student_id)
        )
        return result.scalar_one_or_none()

    async def _visible_condition(self, db: AsyncSession, student_id: uuid.UUID):
        institution_id = await self._student_institution_id(db, student_id)
        if institution_id is None:
            return Competition.scope == "global"
        return (
            (Competition.scope == "global")
            | ((Competition.scope == "institution") & (Competition.institution_id == institution_id))
        )

    async def _pick_questions(
        self,
        db: AsyncSession,
        count: int,
        difficulty: Optional[str] = None,
        global_only: bool = True,
    ) -> List[Question]:
        conditions = [
            Question.status == QuestionStatus.APPROVED,
            Question.question_type.in_([QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI]),
        ]
        if global_only:
            conditions.append(Question.visibility == QuestionVisibility.PLATFORM)
        if difficulty:
            conditions.append(Question.difficulty == difficulty)
        result = await db.execute(
            select(Question)
            .where(*conditions)
            .options(selectinload(Question.options), selectinload(Question.category))
            .order_by(Question.id)
            .limit(count)
        )
        return list(result.scalars().all())

    async def _safe_question_payload(self, db: AsyncSession, question: Question, participant: Optional[CompetitionParticipant] = None) -> Dict[str, Any]:
        answer = None
        if participant is not None:
            result = await db.execute(
                select(CompetitionAnswer).where(
                    CompetitionAnswer.participant_id == participant.id,
                    CompetitionAnswer.question_id == question.id,
                )
            )
            answer = result.scalar_one_or_none()
        return {
            "id": question.id,
            "title": question.title,
            "stem": question.stem,
            "question_type": question.question_type.value if hasattr(question.question_type, "value") else str(question.question_type),
            "difficulty": question.difficulty,
            "category_id": question.category_id,
            "category_name": question.category.name if question.category else None,
            "points": question.points,
            "options": [
                {"id": option.id, "text": option.text, "sort_order": option.sort_order}
                for option in (question.options or [])
            ],
            "selected_option_ids": [uuid.UUID(x) for x in (answer.selected_option_ids or [])] if answer else [],
            "answered": answer is not None,
            "is_correct": answer.is_correct if answer else None,
        }

    async def _rank_of(self, db: AsyncSession, competition_id: uuid.UUID, participant_id: uuid.UUID) -> int:
        result = await db.execute(
            select(CompetitionParticipant)
            .where(CompetitionParticipant.competition_id == competition_id)
            .order_by(
                CompetitionParticipant.score.desc(),
                CompetitionParticipant.correct_count.desc(),
                CompetitionParticipant.answered_count.desc(),
                CompetitionParticipant.id.asc(),
            )
        )
        rows = list(result.scalars().all())
        for index, row in enumerate(rows, start=1):
            if row.id == participant_id:
                return index
        return len(rows)

    # ---------- periodic events ----------

    async def ensure_periodic_events(self, db: AsyncSession) -> List[Competition]:
        """Create daily challenge, weekly mission/competition and monthly event for the current window."""
        now = _now()
        day_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)
        week_start = day_start - timedelta(days=now.weekday())
        week_end = week_start + timedelta(days=7)
        month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        if now.month == 12:
            month_end = datetime(now.year + 1, 1, 1, tzinfo=timezone.utc)
        else:
            month_end = datetime(now.year, now.month + 1, 1, tzinfo=timezone.utc)
        iso_year, iso_week, _ = now.isocalendar()

        specs = [
            {
                "kind": "daily_challenge",
                "title": f"Daily Challenge - {day_start.date().isoformat()}",
                "description": "Five questions picked from the question bank. Score points for the leaderboard.",
                "start_at": day_start,
                "end_at": day_end,
                "question_count": 5,
                "difficulty": "medium",
                "xp_reward": 15,
                "bonus_xp": 10,
            },
            {
                "kind": "weekly_mission",
                "title": f"Weekly Mission - Week {iso_week}",
                "description": "Complete ten questions this week to earn bonus XP.",
                "start_at": week_start,
                "end_at": week_end,
                "question_count": 10,
                "difficulty": None,
                "xp_reward": 40,
                "bonus_xp": 20,
            },
            {
                "kind": "weekly_competition",
                "title": f"Weekly Competition - Week {iso_week}",
                "description": "Compete with all students this week. Top three get bonus XP.",
                "start_at": week_start,
                "end_at": week_end,
                "question_count": 10,
                "difficulty": None,
                "xp_reward": 30,
                "bonus_xp": 50,
            },
            {
                "kind": "monthly_competition",
                "title": f"Monthly Championship - {now.strftime('%Y-%m')}",
                "description": "Monthly ranking event across all topics.",
                "start_at": month_start,
                "end_at": month_end,
                "question_count": 15,
                "difficulty": None,
                "xp_reward": 60,
                "bonus_xp": 100,
            },
        ]

        created: List[Competition] = []
        for spec in specs:
            existing = await db.execute(
                select(Competition).where(
                    Competition.kind == spec["kind"],
                    Competition.scope == "global",
                    Competition.start_at == spec["start_at"],
                )
            )
            if existing.scalar_one_or_none() is not None:
                continue
            questions = await self._pick_questions(
                db, spec["question_count"], difficulty=spec["difficulty"], global_only=True
            )
            if not questions:
                continue
            competition = Competition(
                title=spec["title"],
                description=spec["description"],
                kind=spec["kind"],
                scope="global",
                start_at=spec["start_at"],
                end_at=spec["end_at"],
                status="active",
                difficulty=spec["difficulty"],
                question_ids=[str(q.id) for q in questions],
                question_count=len(questions),
                xp_reward=spec["xp_reward"],
                bonus_xp=spec["bonus_xp"],
            )
            db.add(competition)
            created.append(competition)
        if created:
            await db.flush()
        return created

    async def finalize_if_ended(self, db: AsyncSession, competition: Competition) -> None:
        if competition.status == "completed":
            return
        end_at = _as_utc(competition.end_at)
        if end_at is not None and _now() < end_at:
            return
        competition.status = "completed"
        result = await db.execute(
            select(CompetitionParticipant)
            .where(CompetitionParticipant.competition_id == competition.id)
            .order_by(
                CompetitionParticipant.score.desc(),
                CompetitionParticipant.correct_count.desc(),
                CompetitionParticipant.answered_count.desc(),
                CompetitionParticipant.id.asc(),
            )
        )
        participants = list(result.scalars().all())
        period_key = f"{competition.kind}:{competition.id}"
        for index, participant in enumerate(participants, start=1):
            exists = await db.execute(
                select(RankingHistory.id).where(
                    RankingHistory.competition_id == competition.id,
                    RankingHistory.student_id == participant.student_id,
                )
            )
            if exists.scalar_one_or_none() is not None:
                continue
            db.add(RankingHistory(
                student_id=participant.student_id,
                competition_id=competition.id,
                scope=competition.scope,
                period_type="competition",
                period_key=period_key,
                rank=index,
                score=participant.score,
                xp_awarded=participant.score,
            ))
        await db.flush()

    # ---------- listing ----------

    async def list_competitions(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        kind: Optional[str] = None,
        status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        await self.ensure_periodic_events(db)
        visible = await self._visible_condition(db, student_id)
        query = select(Competition).where(visible)
        if kind:
            query = query.where(Competition.kind == kind)
        if status_filter:
            query = query.where(Competition.status == status_filter)
        query = query.order_by(Competition.end_at.desc(), Competition.start_at.desc())
        result = await db.execute(query)
        competitions = list(result.scalars().all())

        summaries: List[Dict[str, Any]] = []
        for comp in competitions:
            await self.finalize_if_ended(db, comp)
            participant_result = await db.execute(
                select(CompetitionParticipant).where(
                    CompetitionParticipant.competition_id == comp.id,
                    CompetitionParticipant.student_id == student_id,
                )
            )
            participant = participant_result.scalar_one_or_none()
            rank = None
            if participant is not None:
                rank = await self._rank_of(db, comp.id, participant.id)
            summaries.append({
                "id": comp.id,
                "title": comp.title,
                "description": comp.description,
                "kind": comp.kind,
                "scope": comp.scope,
                "status": comp.status,
                "start_at": comp.start_at,
                "end_at": comp.end_at,
                "difficulty": comp.difficulty,
                "question_count": comp.question_count,
                "xp_reward": comp.xp_reward,
                "bonus_xp": comp.bonus_xp,
                "joined": participant is not None,
                "participant_status": participant.status if participant else None,
                "score": participant.score if participant else None,
                "rank": rank,
            })
        return summaries

    async def _get_visible_competition(
        self, db: AsyncSession, student_id: uuid.UUID, competition_id: uuid.UUID
    ) -> Competition:
        visible = await self._visible_condition(db, student_id)
        result = await db.execute(
            select(Competition).where(Competition.id == competition_id, visible)
        )
        competition = result.scalar_one_or_none()
        if competition is None:
            raise CompetitionPermissionError("Competition not found")
        return competition

    async def get_detail(
        self, db: AsyncSession, student_id: uuid.UUID, competition_id: uuid.UUID
    ) -> Dict[str, Any]:
        competition = await self._get_visible_competition(db, student_id, competition_id)
        await self.finalize_if_ended(db, competition)
        participant_result = await db.execute(
            select(CompetitionParticipant).where(
                CompetitionParticipant.competition_id == competition.id,
                CompetitionParticipant.student_id == student_id,
            )
        )
        participant = participant_result.scalar_one_or_none()
        questions: List[Dict[str, Any]] = []
        if participant is not None and competition.question_ids:
            ids = []
            for raw in competition.question_ids:
                try:
                    ids.append(uuid.UUID(str(raw)))
                except (ValueError, TypeError):
                    continue
            result = await db.execute(
                select(Question)
                .where(Question.id.in_(ids))
                .options(selectinload(Question.options), selectinload(Question.category))
            )
            by_id = {str(q.id): q for q in result.scalars().all()}
            for raw in competition.question_ids:
                q = by_id.get(str(raw))
                if q:
                    questions.append(await self._safe_question_payload(db, q, participant))
        rank = await self._rank_of(db, competition.id, participant.id) if participant else None
        return {
            "id": competition.id,
            "title": competition.title,
            "description": competition.description,
            "kind": competition.kind,
            "scope": competition.scope,
            "status": competition.status,
            "start_at": competition.start_at,
            "end_at": competition.end_at,
            "difficulty": competition.difficulty,
            "question_count": competition.question_count,
            "xp_reward": competition.xp_reward,
            "bonus_xp": competition.bonus_xp,
            "joined": participant is not None,
            "participant_status": participant.status if participant else None,
            "score": participant.score if participant else None,
            "rank": rank,
            "questions": questions,
            "answered_count": participant.answered_count if participant else 0,
            "correct_count": participant.correct_count if participant else 0,
        }

    # ---------- participation ----------

    async def join(
        self, db: AsyncSession, student_id: uuid.UUID, competition_id: uuid.UUID
    ) -> CompetitionParticipant:
        competition = await self._get_visible_competition(db, student_id, competition_id)
        await self.finalize_if_ended(db, competition)
        now = _now()
        if competition.status != "active" or now > _as_utc(competition.end_at):
            raise CompetitionValidationError("This competition has ended")
        if now < _as_utc(competition.start_at):
            raise CompetitionValidationError("This competition has not started yet")
        existing_result = await db.execute(
            select(CompetitionParticipant).where(
                CompetitionParticipant.competition_id == competition.id,
                CompetitionParticipant.student_id == student_id,
            )
        )
        participant = existing_result.scalar_one_or_none()
        if participant is not None:
            return participant
        participant = CompetitionParticipant(
            competition_id=competition.id,
            student_id=student_id,
            status="joined",
        )
        db.add(participant)
        await db.flush()
        await db.refresh(participant)
        return participant

    async def _get_participant(
        self, db: AsyncSession, student_id: uuid.UUID, competition_id: uuid.UUID
    ) -> tuple[Competition, CompetitionParticipant]:
        competition = await self._get_visible_competition(db, student_id, competition_id)
        result = await db.execute(
            select(CompetitionParticipant).where(
                CompetitionParticipant.competition_id == competition.id,
                CompetitionParticipant.student_id == student_id,
            )
        )
        participant = result.scalar_one_or_none()
        if participant is None:
            raise CompetitionPermissionError("Join this competition before answering")
        return competition, participant

    async def submit_answer(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        competition_id: uuid.UUID,
        question_id: uuid.UUID,
        selected_option_ids: List[Any],
    ) -> Dict[str, Any]:
        competition, participant = await self._get_participant(db, student_id, competition_id)
        now = _now()
        if competition.status != "active" or now > _as_utc(competition.end_at) or now < _as_utc(competition.start_at):
            raise CompetitionValidationError("This competition is not accepting answers")
        if participant.status == "completed":
            raise CompetitionValidationError("You already completed this competition")
        if str(question_id) not in [str(q) for q in (competition.question_ids or [])]:
            raise CompetitionValidationError("Question is not part of this competition")
        existing = await db.execute(
            select(CompetitionAnswer).where(
                CompetitionAnswer.participant_id == participant.id,
                CompetitionAnswer.question_id == question_id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise CompetitionValidationError("Question already answered")

        question_result = await db.execute(
            select(Question)
            .where(Question.id == question_id)
            .options(selectinload(Question.options))
        )
        question = question_result.scalar_one_or_none()
        if question is None:
            raise CompetitionValidationError("Question not found")

        is_correct, score_ratio = grade_mcq_answer(question, selected_option_ids)
        points = round(score_ratio * 10, 2)
        db.add(CompetitionAnswer(
            participant_id=participant.id,
            question_id=question_id,
            selected_option_ids=[str(x) for x in (selected_option_ids or [])],
            is_correct=is_correct,
            points_earned=points,
        ))
        participant.score = round((participant.score or 0.0) + points, 2)
        participant.answered_count = (participant.answered_count or 0) + 1
        if is_correct:
            participant.correct_count = (participant.correct_count or 0) + 1
        await db.flush()
        return {
            "question_id": question_id,
            "is_correct": is_correct,
            "points_earned": points,
            "score": participant.score,
            "answered_count": participant.answered_count,
            "correct_count": participant.correct_count,
            "total_questions": competition.question_count,
        }

    async def complete(
        self, db: AsyncSession, student_id: uuid.UUID, competition_id: uuid.UUID
    ) -> Dict[str, Any]:
        competition, participant = await self._get_participant(db, student_id, competition_id)
        rank = await self._rank_of(db, competition.id, participant.id)
        newly_unlocked: List[str] = []

        if participant.status == "completed":
            return {
                "participant_id": participant.id,
                "competition_id": competition.id,
                "score": participant.score,
                "correct_count": participant.correct_count,
                "answered_count": participant.answered_count,
                "total_questions": competition.question_count,
                "rank": rank,
                "xp_awarded": 0,
                "bonus_xp": 0,
                "newly_unlocked_achievements": [],
            }

        participant.status = "completed"
        participant.completed_at = _now()

        base_award = await self.gamification.award_activity_xp(
            db,
            student_id,
            competition.xp_reward,
            event_type="competition_completed",
            event_key=f"competition_completed:{competition.id}:{student_id}",
            description=f"Completed {competition.title}",
            source_type="competition",
            source_id=competition.id,
            commit=False,
        )
        xp_awarded = base_award.xp_earned if base_award else 0
        bonus_awarded = 0
        if rank <= 3 and competition.bonus_xp > 0:
            bonus_award = await self.gamification.award_activity_xp(
                db,
                student_id,
                competition.bonus_xp,
                event_type="competition_rank_bonus",
                event_key=f"competition_rank:{competition.id}:{student_id}",
                description=f"Top {rank} finish in {competition.title}",
                source_type="competition",
                source_id=competition.id,
                commit=False,
            )
            bonus_awarded = bonus_award.xp_earned if bonus_award else 0
            if bonus_awarded:
                xp_awarded += bonus_awarded
            try:
                await self.gamification.try_unlock_achievement(db, student_id, "competition_podium", commit=False)
                newly_unlocked.append("competition_podium")
            except Exception:
                pass

        # Store competition ranking history
        existing_history = await db.execute(
            select(RankingHistory.id).where(
                RankingHistory.competition_id == competition.id,
                RankingHistory.student_id == student_id,
            )
        )
        if existing_history.scalar_one_or_none() is None:
            db.add(RankingHistory(
                student_id=student_id,
                competition_id=competition.id,
                scope=competition.scope,
                period_type="competition",
                period_key=f"{competition.kind}:{competition.id}",
                rank=rank,
                score=participant.score,
                xp_awarded=xp_awarded,
            ))

        await self.gamification.record_activity(db, student_id, commit=False)
        newly_unlocked = list(dict.fromkeys(
            newly_unlocked + await self.gamification.evaluate_achievements(db, student_id, commit=False)
        ))
        await db.flush()
        return {
            "participant_id": participant.id,
            "competition_id": competition.id,
            "score": participant.score,
            "correct_count": participant.correct_count,
            "answered_count": participant.answered_count,
            "total_questions": competition.question_count,
            "rank": rank,
            "xp_awarded": xp_awarded,
            "bonus_xp": bonus_awarded,
            "newly_unlocked_achievements": newly_unlocked,
        }

    # ---------- leaderboard / history ----------

    async def get_leaderboard(
        self, db: AsyncSession, student_id: uuid.UUID, competition_id: uuid.UUID
    ) -> Dict[str, Any]:
        competition = await self._get_visible_competition(db, student_id, competition_id)
        result = await db.execute(
            select(CompetitionParticipant, User.full_name)
            .join(User, User.id == CompetitionParticipant.student_id)
            .where(CompetitionParticipant.competition_id == competition.id)
            .order_by(
                CompetitionParticipant.score.desc(),
                CompetitionParticipant.correct_count.desc(),
                CompetitionParticipant.answered_count.desc(),
                CompetitionParticipant.id.asc(),
            )
        )
        rows = list(result.all())
        items = [
            {
                "rank": index,
                "student_id": participant.student_id,
                "display_name": full_name,
                "score": participant.score,
                "correct_count": participant.correct_count,
                "is_current_student": participant.student_id == student_id,
            }
            for index, (participant, full_name) in enumerate(rows, start=1)
        ]
        return {
            "competition_id": competition.id,
            "items": items,
            "total_participants": len(items),
        }

    async def get_history(
        self, db: AsyncSession, student_id: uuid.UUID, limit: int = 20
    ) -> Dict[str, Any]:
        area_result = await db.execute(
            select(RankingHistory)
            .where(RankingHistory.student_id == student_id)
            .order_by(desc(RankingHistory.recorded_at))
            .limit(limit)
        )
        rows = list(area_result.scalars().all())
        competition_ids = {row.competition_id for row in rows if row.competition_id}
        titles: Dict[uuid.UUID, str] = {}
        if competition_ids:
            comp_result = await db.execute(
                select(Competition.id, Competition.title).where(Competition.id.in_(competition_ids))
            )
            titles = {cid: title for cid, title in comp_result.all()}
        history = [
            {
                "id": row.id,
                "competition_id": row.competition_id,
                "competition_title": titles.get(row.competition_id) if row.competition_id else None,
                "scope": row.scope,
                "period_type": row.period_type,
                "period_key": row.period_key,
                "rank": row.rank,
                "score": row.score,
                "xp_awarded": row.xp_awarded,
                "recorded_at": row.recorded_at,
            }
            for row in rows
        ]
        rewards_raw, _ = await self.gamification.get_reward_history(db, student_id, limit=100, offset=0)
        rewards = [
            {
                "id": str(r.id),
                "reward_type": r.reward_type,
                "title": r.title,
                "description": r.description,
                "amount": r.amount,
                "source_type": r.source_type,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rewards_raw
            if r.source_type == "competition"
        ]
        return {"ranking_history": history, "rewards": rewards}

    # ---------- creation by teacher/admin ----------

    async def create_competition(
        self,
        db: AsyncSession,
        data: Any,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> Competition:
        if current_user.role == UserRole.STUDENT:
            raise CompetitionPermissionError("Students cannot create competitions")
        if _as_utc(data.end_at) <= _as_utc(data.start_at):
            raise CompetitionValidationError("End time must be after start time")

        if current_user.role == UserRole.ADMIN:
            scope = "global"
            institution_id = None
            global_only = True
        else:
            if teacher_profile is None or teacher_profile.institution_id is None:
                raise CompetitionPermissionError("Teacher has no institution")
            if data.scope != "institution":
                raise CompetitionPermissionError("Teachers can only create institution competitions")
            scope = "institution"
            institution_id = teacher_profile.institution_id
            global_only = False

        questions = await self._pick_questions(
            db, data.question_count, difficulty=data.difficulty, global_only=global_only
        )
        if not questions:
            raise CompetitionValidationError("No approved MCQ questions are available")
        competition = Competition(
            title=data.title,
            description=data.description,
            kind=data.kind,
            scope=scope,
            institution_id=institution_id,
            start_at=_as_utc(data.start_at),
            end_at=_as_utc(data.end_at),
            status="active",
            difficulty=data.difficulty,
            question_ids=[str(q.id) for q in questions],
            question_count=len(questions),
            xp_reward=data.xp_reward,
            bonus_xp=data.bonus_xp,
        )
        db.add(competition)
        await db.flush()
        await db.refresh(competition)
        return competition


def get_competition_service() -> CompetitionService:
    return CompetitionService()
