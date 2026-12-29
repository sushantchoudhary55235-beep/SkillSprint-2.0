"""Personalized learning journey service.

Generates per-student daily sessions from the diagnostic skill profile, grades
answers on the server, adapts difficulty and feeds gamification with real events.
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select, or_, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.learning_journey import LearningProfile, DailyLearningSession
from app.models.question import (
    Question,
    QuestionCategory,
    QuestionStatus,
    QuestionType,
    QuestionVisibility,
    Assessment,
    AssessmentAttempt,
    AssessmentAttemptStatus,
    AssessmentType,
)
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.user import User, UserRole
from app.services.gamification_service import GamificationService, get_gamification_service


class LearningJourneyError(Exception):
    """Base error for learning journey operations."""


class LearningPermissionError(LearningJourneyError):
    """Raised when the student cannot access the requested learning data."""


class LearningValidationError(LearningJourneyError):
    """Raised when a learning operation is not valid right now."""


CHALLENGE_TIME_LIMIT_SECONDS = 15 * 60
QUESTION_COUNTS = {"daily": None, "practice": 5, "challenge": 10, "revision": 5}
MODE_BONUS_XP = {"daily": 5, "practice": 0, "challenge": 15, "revision": 5}


def grade_mcq_answer(question: Question, selected_option_ids: List[Any]) -> tuple[bool, float]:
    """Grade a single/multi choice question from stored option correctness."""
    if question.question_type not in (QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI):
        return False, 0.0
    correct = {str(option.id) for option in (question.options or []) if option.is_correct}
    selected = {str(option_id) for option_id in (selected_option_ids or [])}
    if not correct or not selected:
        return False, 0.0
    if question.question_type == QuestionType.MCQ_SINGLE:
        if selected == correct:
            return True, 1.0
        return False, 0.0
    true_positives = len(selected & correct)
    total_relevant = max(len(correct), len(selected), 1)
    return selected == correct, max(0.0, true_positives / total_relevant)


def _parse_uuid(value: Any) -> Optional[uuid.UUID]:
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def _as_utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _student_question_scope(student_institution_id: Optional[uuid.UUID], teacher_ids: List[uuid.UUID]):
    platform = Question.visibility == QuestionVisibility.PLATFORM
    if student_institution_id is None:
        return platform
    institution_clause = and_(
        Question.visibility == QuestionVisibility.INSTITUTION,
        or_(
            and_(Question.owner_type == "institution", Question.owner_id == student_institution_id),
            and_(Question.owner_type == "teacher", Question.owner_id.in_(teacher_ids)),
        ),
    )
    return or_(platform, institution_clause)


class LearningJourneyService:
    """Service for opt-in personalized learning."""

    def __init__(self, gamification: Optional[GamificationService] = None) -> None:
        self.gamification = gamification or get_gamification_service()

    # ---------- helpers ----------

    async def _get_profile(self, db: AsyncSession, student_id: uuid.UUID) -> Optional[LearningProfile]:
        result = await db.execute(select(LearningProfile).where(LearningProfile.student_id == student_id))
        return result.scalar_one_or_none()

    async def _student_context(self, db: AsyncSession, student_id: uuid.UUID) -> tuple[Optional[uuid.UUID], List[uuid.UUID]]:
        student_result = await db.execute(
            select(StudentProfile).where(StudentProfile.user_id == student_id)
        )
        student_profile = student_result.scalar_one_or_none()
        institution_id = student_profile.institution_id if student_profile else None
        if institution_id is None:
            return None, []
        teacher_result = await db.execute(
            select(TeacherProfile.id).where(TeacherProfile.institution_id == institution_id)
        )
        return institution_id, list(teacher_result.scalars().all())

    async def _active_categories(self, db: AsyncSession, student_id: uuid.UUID) -> List[QuestionCategory]:
        institution_id, teacher_ids = await self._student_context(db, student_id)
        scope = _student_question_scope(institution_id, teacher_ids)
        result = await db.execute(
            select(QuestionCategory)
            .join(Question, Question.category_id == QuestionCategory.id)
            .where(
                QuestionCategory.is_active.is_(True),
                Question.status == QuestionStatus.APPROVED,
                Question.question_type.in_([QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI]),
                scope,
            )
            .distinct()
            .order_by(QuestionCategory.sort_order, QuestionCategory.name)
        )
        return list(result.scalars().all())

    async def _select_questions(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        category_id: Optional[uuid.UUID],
        difficulty: Optional[str],
        limit: int,
        exclude_ids: Optional[set[str]] = None,
    ) -> List[Question]:
        institution_id, teacher_ids = await self._student_context(db, student_id)
        scope = _student_question_scope(institution_id, teacher_ids)
        conditions = [
            Question.status == QuestionStatus.APPROVED,
            Question.question_type.in_([QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI]),
            scope,
        ]
        if category_id is not None:
            conditions.append(Question.category_id == category_id)
        if difficulty:
            conditions.append(Question.difficulty == difficulty)
        query = (
            select(Question)
            .where(*conditions)
            .options(selectinload(Question.options), selectinload(Question.category))
            .order_by(Question.id)
            .limit(max(limit * 4, 20))
        )
        result = await db.execute(query)
        excluded = exclude_ids or set()
        questions = [q for q in result.scalars().all() if str(q.id) not in excluded]
        return questions[:limit]

    def _safe_question(self, question: Question, session: Optional[DailyLearningSession] = None) -> Dict[str, Any]:
        response = session.responses.get(str(question.id)) if session and session.responses else None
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
            "selected_option_ids": response.get("selected_option_ids", []) if response else [],
            "answered": response is not None,
            "is_correct": response.get("is_correct") if response else None,
        }

    async def _serialize_session(
        self,
        db: AsyncSession,
        session: DailyLearningSession,
        include_questions: bool = True,
    ) -> Dict[str, Any]:
        topic_name = ""
        category = await db.get(QuestionCategory, session.topic_id)
        if category:
            topic_name = category.name
        questions = []
        if include_questions and session.question_ids:
            ids = [_parse_uuid(q) for q in session.question_ids]
            ids = [q for q in ids if q is not None]
            result = await db.execute(
                select(Question)
                .where(Question.id.in_(ids))
                .options(selectinload(Question.options), selectinload(Question.category))
            )
            by_id = {str(q.id): q for q in result.scalars().all()}
            for raw_id in session.question_ids:
                question = by_id.get(str(raw_id))
                if question:
                    questions.append(self._safe_question(question, session))
        time_limit = CHALLENGE_TIME_LIMIT_SECONDS if session.mode == "challenge" else None
        return {
            "id": session.id,
            "session_date": session.session_date,
            "mode": session.mode,
            "difficulty": session.difficulty,
            "topic_id": session.topic_id,
            "topic_name": topic_name,
            "total_questions": session.total_questions or len(session.question_ids or []),
            "answered_questions": len(session.responses or {}),
            "correct_count": session.correct_count,
            "completed": session.completed,
            "xp_awarded": session.xp_awarded,
            "time_limit_seconds": time_limit,
            "created_at": session.created_at,
            "completed_at": session.completed_at,
            "questions": questions,
        }

    # ---------- opt-in lifecycle ----------

    async def get_status(self, db: AsyncSession, student_id: uuid.UUID) -> Dict[str, Any]:
        profile = await self._get_profile(db, student_id)
        if profile is None:
            return {
                "activated": False,
                "status": "not_started",
                "skill_profile": {},
                "current_difficulty": "easy",
                "daily_goal_questions": 5,
                "diagnostic_attempt_id": None,
                "activated_at": None,
                "paused_at": None,
                "last_session_date": None,
            }
        return {
            "activated": True,
            "status": profile.status,
            "skill_profile": profile.skill_profile or {},
            "current_difficulty": profile.current_difficulty,
            "daily_goal_questions": profile.daily_goal_questions,
            "diagnostic_attempt_id": profile.diagnostic_attempt_id,
            "activated_at": profile.activated_at,
            "paused_at": profile.paused_at,
            "last_session_date": profile.last_session_date,
        }

    async def activate(self, db: AsyncSession, student_id: uuid.UUID) -> LearningProfile:
        profile = await self._get_profile(db, student_id)
        if profile is None:
            profile = LearningProfile(
                student_id=student_id,
                status="pending_diagnostic",
                skill_profile={},
                activated_at=datetime.now(timezone.utc),
            )
            db.add(profile)
        elif profile.status == "paused":
            profile.status = "active"
            profile.paused_at = None
        await db.flush()
        await db.refresh(profile)
        return profile

    async def pause(self, db: AsyncSession, student_id: uuid.UUID) -> LearningProfile:
        profile = await self._get_profile(db, student_id)
        if profile is None:
            raise LearningValidationError("Personalized learning is not activated")
        profile.status = "paused"
        profile.paused_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(profile)
        return profile

    async def resume(self, db: AsyncSession, student_id: uuid.UUID) -> LearningProfile:
        profile = await self._get_profile(db, student_id)
        if profile is None:
            raise LearningValidationError("Personalized learning is not activated")
        if profile.status == "paused":
            profile.status = "active"
            profile.paused_at = None
        await db.flush()
        await db.refresh(profile)
        return profile

    # ---------- diagnostic skill profile ----------

    async def complete_diagnostic(
        self, db: AsyncSession, student_id: uuid.UUID
    ) -> tuple[LearningProfile, Dict[str, Any]]:
        """Build the skill profile from the student's latest submitted diagnostic attempt."""
        attempt_result = await db.execute(
            select(AssessmentAttempt)
            .join(Assessment, Assessment.id == AssessmentAttempt.assessment_id)
            .where(
                AssessmentAttempt.student_id == student_id,
                AssessmentAttempt.status.in_(
                    [AssessmentAttemptStatus.SUBMITTED, AssessmentAttemptStatus.COMPLETED]
                ),
                Assessment.assessment_type == AssessmentType.DIAGNOSTIC,
            )
            .options(selectinload(AssessmentAttempt.assessment))
            .order_by(desc(AssessmentAttempt.submitted_at), desc(AssessmentAttempt.created_at))
            .limit(1)
        )
        attempt = attempt_result.scalar_one_or_none()
        if attempt is None:
            raise LearningValidationError("No submitted diagnostic assessment was found")

        profile = await self._get_profile(db, student_id)
        if profile is None:
            profile = LearningProfile(student_id=student_id, status="pending_diagnostic", skill_profile={})
            db.add(profile)
            await db.flush()

        skill_profile = await self.build_skill_profile(db, attempt)
        profile.skill_profile = skill_profile
        profile.diagnostic_attempt_id = attempt.id
        profile.status = "active"
        profile.paused_at = None
        if profile.activated_at is None:
            profile.activated_at = datetime.now(timezone.utc)
        overall = skill_profile.get("overall_accuracy")
        if overall is None:
            profile.current_difficulty = "easy"
        elif overall < 40:
            profile.current_difficulty = "easy"
        elif overall < 75:
            profile.current_difficulty = "medium"
        else:
            profile.current_difficulty = "hard"
        await db.flush()
        await db.refresh(profile)
        return profile, skill_profile

    async def build_skill_profile(self, db: AsyncSession, attempt: AssessmentAttempt) -> Dict[str, Any]:
        responses = attempt.responses or {}
        question_ids = [qid for qid in (_parse_uuid(k) for k in responses.keys()) if qid is not None]
        questions = []
        if question_ids:
            result = await db.execute(
                select(Question)
                .where(Question.id.in_(question_ids))
                .options(selectinload(Question.category))
            )
            questions = list(result.scalars().all())

        categories: Dict[str, Dict[str, Any]] = {}
        answered = 0
        correct = 0
        for question in questions:
            resp = responses.get(str(question.id))
            if resp is None:
                continue
            answered += 1
            is_correct = bool(resp.get("is_correct"))
            if is_correct:
                correct += 1
            category = question.category
            if category is None:
                continue
            entry = categories.setdefault(
                str(category.id),
                {
                    "category_id": str(category.id),
                    "category_name": category.name,
                    "category_path": category.path,
                    "questions_answered": 0,
                    "questions_correct": 0,
                    "accuracy": 0.0,
                },
            )
            entry["questions_answered"] += 1
            if is_correct:
                entry["questions_correct"] += 1
        for entry in categories.values():
            if entry["questions_answered"] > 0:
                entry["accuracy"] = (entry["questions_correct"] / entry["questions_answered"]) * 100

        weak = sorted(
            [c for c in categories.values() if c["accuracy"] < 60],
            key=lambda c: c["accuracy"],
        )
        strong = sorted(
            [c for c in categories.values() if c["accuracy"] >= 80],
            key=lambda c: c["accuracy"],
            reverse=True,
        )
        return {
            "generated_from_attempt": str(attempt.id),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "overall_accuracy": (correct / answered * 100) if answered else None,
            "questions_answered": answered,
            "questions_correct": correct,
            "categories": categories,
            "weak_topics": weak,
            "strong_topics": strong,
        }

    async def handle_diagnostic_attempt(self, db: AsyncSession, attempt: AssessmentAttempt) -> None:
        """Called when a diagnostic attempt is submitted. Updates only opted-in profiles."""
        profile = await self._get_profile(db, attempt.student_id)
        if profile is None:
            return
        skill_profile = await self.build_skill_profile(db, attempt)
        profile.skill_profile = skill_profile
        profile.diagnostic_attempt_id = attempt.id
        profile.status = "active"
        profile.paused_at = None
        overall = skill_profile.get("overall_accuracy")
        if overall is None:
            profile.current_difficulty = "easy"
        elif overall < 40:
            profile.current_difficulty = "easy"
        elif overall < 75:
            profile.current_difficulty = "medium"
        else:
            profile.current_difficulty = "hard"
        await db.flush()

    # ---------- session generation ----------

    async def _choose_topic(
        self,
        db: AsyncSession,
        profile: LearningProfile,
        student_id: uuid.UUID,
    ) -> QuestionCategory:
        categories = await self._active_categories(db, student_id)
        if not categories:
            raise LearningValidationError("No approved practice questions are available yet")
        by_id = {str(c.id): c for c in categories}
        skill = profile.skill_profile or {}
        weak = skill.get("weak_topics") or []
        for item in weak:
            cat = by_id.get(str(item.get("category_id")))
            if cat:
                return cat
        recorded = skill.get("categories") or {}
        recorded_candidates = []
        for key, item in recorded.items():
            cat = by_id.get(key)
            if cat and item.get("accuracy") is not None:
                recorded_candidates.append((item.get("accuracy"), cat))
        if recorded_candidates:
            recorded_candidates.sort(key=lambda pair: pair[0])
            return recorded_candidates[0][1]
        return sorted(categories, key=lambda c: (c.sort_order, c.name))[0]

    async def _wrong_question_ids(self, db: AsyncSession, student_id: uuid.UUID) -> List[str]:
        result = await db.execute(
            select(DailyLearningSession).where(
                DailyLearningSession.student_id == student_id,
                DailyLearningSession.completed.is_(True),
            )
        )
        ordered: List[str] = []
        for session in result.scalars().all():
            for qid, resp in (session.responses or {}).items():
                if not resp.get("is_correct") and qid not in ordered:
                    ordered.append(qid)
        attempts = await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.student_id == student_id,
                AssessmentAttempt.status.in_(
                    [AssessmentAttemptStatus.SUBMITTED, AssessmentAttemptStatus.COMPLETED]
                ),
            )
        )
        for attempt in attempts.scalars().all():
            for qid, resp in (attempt.responses or {}).items():
                if not resp.get("is_correct") and qid not in ordered:
                    ordered.append(qid)
        return ordered

    async def _create_session(
        self,
        db: AsyncSession,
        profile: LearningProfile,
        student_id: uuid.UUID,
        mode: str,
        session_date: date,
    ) -> DailyLearningSession:
        if profile.status == "paused":
            raise LearningValidationError("Personalized learning is paused. Resume it to start a session.")
        if profile.status == "pending_diagnostic":
            raise LearningValidationError("Complete your diagnostic assessment first to build your plan.")

        topic = await self._choose_topic(db, profile, student_id)
        count = QUESTION_COUNTS.get(mode) or profile.daily_goal_questions or 5
        difficulty = profile.current_difficulty or "easy"
        if mode == "challenge":
            difficulty = "hard" if difficulty == "medium" else "medium"
        elif mode == "revision":
            difficulty = "easy" if difficulty == "hard" else difficulty

        selected: List[Question] = []
        if mode == "revision":
            wrong_ids = await self._wrong_question_ids(db, student_id)
            wrong_uuids = [q for q in (_parse_uuid(v) for v in wrong_ids) if q is not None]
            if wrong_uuids:
                result = await db.execute(
                    select(Question)
                    .where(
                        Question.id.in_(wrong_uuids),
                        Question.status == QuestionStatus.APPROVED,
                        Question.question_type.in_([QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI]),
                    )
                    .options(selectinload(Question.options), selectinload(Question.category))
                )
                by_id = {str(q.id): q for q in result.scalars().all()}
                for raw in wrong_ids:
                    q = by_id.get(str(raw))
                    if q and str(q.id) not in {str(x.id) for x in selected}:
                        selected.append(q)
                    if len(selected) >= count:
                        break

        if not selected:
            selected = await self._select_questions(db, student_id, topic.id, difficulty, count)
        if len(selected) < count:
            extra = await self._select_questions(
                db, student_id, topic.id, None, count - len(selected),
                exclude_ids={str(q.id) for q in selected},
            )
            selected.extend(extra)
        if len(selected) < count:
            other = await self._select_questions(
                db, student_id, None, difficulty, count - len(selected),
                exclude_ids={str(q.id) for q in selected},
            )
            selected.extend(other)
        if len(selected) < count:
            other = await self._select_questions(
                db, student_id, None, None, count - len(selected),
                exclude_ids={str(q.id) for q in selected},
            )
            selected.extend(other)
        if not selected:
            raise LearningValidationError("No approved practice questions are available for this topic")

        session = DailyLearningSession(
            student_id=student_id,
            session_date=session_date,
            topic_id=selected[0].category_id or topic.id,
            mode=mode,
            difficulty=difficulty,
            question_ids=[str(q.id) for q in selected],
            responses={},
            total_questions=len(selected),
            correct_count=0,
            completed=False,
        )
        db.add(session)
        await db.flush()
        await db.refresh(session)
        return session

    async def get_or_create_today_session(
        self, db: AsyncSession, student_id: uuid.UUID, mode: str = "daily"
    ) -> DailyLearningSession:
        profile = await self._get_profile(db, student_id)
        if profile is None:
            raise LearningPermissionError("Personalized learning is not activated")
        today = datetime.now(timezone.utc).date()
        result = await db.execute(
            select(DailyLearningSession)
            .where(
                DailyLearningSession.student_id == student_id,
                DailyLearningSession.session_date == today,
                DailyLearningSession.mode == mode,
            )
            .order_by(desc(DailyLearningSession.created_at))
            .limit(1)
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            return existing
        return await self._create_session(db, profile, student_id, mode, today)

    async def create_session(
        self, db: AsyncSession, student_id: uuid.UUID, mode: str
    ) -> DailyLearningSession:
        if mode not in QUESTION_COUNTS:
            raise LearningValidationError("Unknown learning mode")
        profile = await self._get_profile(db, student_id)
        if profile is None:
            raise LearningPermissionError("Personalized learning is not activated")
        if mode == "daily":
            return await self.get_or_create_today_session(db, student_id, "daily")
        today = datetime.now(timezone.utc).date()
        return await self._create_session(db, profile, student_id, mode, today)

    # ---------- session interaction ----------

    async def get_session(
        self, db: AsyncSession, student_id: uuid.UUID, session_id: uuid.UUID
    ) -> Dict[str, Any]:
        result = await db.execute(
            select(DailyLearningSession).where(
                DailyLearningSession.id == session_id,
                DailyLearningSession.student_id == student_id,
            )
        )
        session = result.scalar_one_or_none()
        if session is None:
            raise LearningPermissionError("Learning session not found")
        return await self._serialize_session(db, session, include_questions=True)

    async def submit_answer(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        session_id: uuid.UUID,
        question_id: uuid.UUID,
        selected_option_ids: List[Any],
        time_spent_seconds: int = 0,
    ) -> Dict[str, Any]:
        result = await db.execute(
            select(DailyLearningSession).where(
                DailyLearningSession.id == session_id,
                DailyLearningSession.student_id == student_id,
            )
        )
        session = result.scalar_one_or_none()
        if session is None:
            raise LearningPermissionError("Learning session not found")
        if session.completed:
            raise LearningValidationError("This session is already completed")
        if str(question_id) not in [str(q) for q in (session.question_ids or [])]:
            raise LearningValidationError("Question is not part of this session")
        if session.mode == "challenge":
            created = _as_utc(session.created_at)
            if created and datetime.now(timezone.utc) > created + timedelta(seconds=CHALLENGE_TIME_LIMIT_SECONDS):
                raise LearningValidationError("Challenge time expired. Start a new timed challenge.")
        responses = dict(session.responses or {})
        if str(question_id) in responses:
            raise LearningValidationError("Question already answered in this session")

        question_result = await db.execute(
            select(Question)
            .where(Question.id == question_id)
            .options(selectinload(Question.options))
        )
        question = question_result.scalar_one_or_none()
        if question is None:
            raise LearningValidationError("Question not found")

        is_correct, score = grade_mcq_answer(question, selected_option_ids)
        responses[str(question_id)] = {
            "selected_option_ids": [str(option_id) for option_id in (selected_option_ids or [])],
            "is_correct": is_correct,
            "score": score,
            "time_spent_seconds": time_spent_seconds,
            "answered_at": datetime.now(timezone.utc).isoformat(),
        }
        session.responses = responses
        if session.total_questions == 0:
            session.total_questions = len(session.question_ids or [])
        session.correct_count = sum(1 for r in responses.values() if r.get("is_correct"))
        await db.flush()
        return {
            "question_id": question_id,
            "is_correct": is_correct,
            "score": score,
            "answered_questions": len(responses),
            "total_questions": session.total_questions,
        }

    async def complete_session(
        self, db: AsyncSession, student_id: uuid.UUID, session_id: uuid.UUID
    ) -> Dict[str, Any]:
        result = await db.execute(
            select(DailyLearningSession).where(
                DailyLearningSession.id == session_id,
                DailyLearningSession.student_id == student_id,
            )
        )
        session = result.scalar_one_or_none()
        if session is None:
            raise LearningPermissionError("Learning session not found")

        responses = session.responses or {}
        answered = len(responses)
        correct = sum(1 for r in responses.values() if r.get("is_correct"))
        total = session.total_questions or len(session.question_ids or [])
        score = (correct / total * 100) if total else 0.0

        if session.completed:
            return {
                "session_id": session.id,
                "score": score,
                "correct_count": session.correct_count,
                "total_questions": total,
                "xp_awarded": session.xp_awarded,
                "newly_unlocked_achievements": [],
                "difficulty_updated": None,
            }

        xp = correct * 10
        if correct > 0:
            xp += MODE_BONUS_XP.get(session.mode, 0)
        if session.mode == "challenge" and total > 0 and correct == total:
            xp += 10
        award = await self.gamification.award_activity_xp(
            db,
            student_id,
            xp,
            event_type=f"{session.mode}_session_completed",
            event_key=f"learning_session:{session.id}",
            description=f"Completed {session.mode} session ({correct}/{total} correct)",
            source_type="learning_session",
            source_id=session.id,
            commit=False,
        )
        awarded_xp = award.xp_earned if award else 0

        session.completed = True
        session.completed_at = datetime.now(timezone.utc)
        session.correct_count = correct
        session.xp_awarded = awarded_xp

        profile = await self._get_profile(db, student_id)
        difficulty_updated = None
        if profile is not None:
            await self._update_profile_after_session(db, profile, session, score)
            difficulty_updated = profile.current_difficulty

        await self.gamification.record_activity(db, student_id, commit=False)
        newly_unlocked = await self.gamification.evaluate_achievements(db, student_id, commit=False)
        await db.flush()
        return {
            "session_id": session.id,
            "score": round(score, 2),
            "correct_count": correct,
            "total_questions": total,
            "xp_awarded": awarded_xp,
            "newly_unlocked_achievements": newly_unlocked,
            "difficulty_updated": difficulty_updated,
        }

    async def _update_profile_after_session(
        self,
        db: AsyncSession,
        profile: LearningProfile,
        session: DailyLearningSession,
        score: float,
    ) -> None:
        skill = dict(profile.skill_profile or {})
        categories = dict(skill.get("categories") or {})
        category = await db.get(QuestionCategory, session.topic_id)
        if category is not None:
            key = str(category.id)
            entry = dict(categories.get(key) or {
                "category_id": key,
                "category_name": category.name,
                "category_path": category.path,
                "questions_answered": 0,
                "questions_correct": 0,
                "accuracy": 0.0,
            })
            total = session.total_questions or 0
            entry["questions_answered"] = entry.get("questions_answered", 0) + total
            entry["questions_correct"] = entry.get("questions_correct", 0) + session.correct_count
            if entry["questions_answered"] > 0:
                entry["accuracy"] = (entry["questions_correct"] / entry["questions_answered"]) * 100
            categories[key] = entry
            skill["categories"] = categories
            skill["weak_topics"] = sorted(
                [c for c in categories.values() if c.get("accuracy", 100) < 60],
                key=lambda c: c.get("accuracy", 0),
            )
            skill["strong_topics"] = sorted(
                [c for c in categories.values() if c.get("accuracy", 0) >= 80],
                key=lambda c: c.get("accuracy", 0),
                reverse=True,
            )
            profile.skill_profile = skill

        difficulty = profile.current_difficulty or "easy"
        if score >= 80 and difficulty == "easy":
            profile.current_difficulty = "medium"
        elif score >= 80 and difficulty == "medium":
            profile.current_difficulty = "hard"
        elif score < 50 and difficulty == "hard":
            profile.current_difficulty = "medium"
        elif score < 50 and difficulty == "medium":
            profile.current_difficulty = "easy"
        profile.last_session_date = session.session_date
        await db.flush()

    async def get_history(
        self, db: AsyncSession, student_id: uuid.UUID, limit: int = 20
    ) -> List[Dict[str, Any]]:
        result = await db.execute(
            select(DailyLearningSession)
            .where(DailyLearningSession.student_id == student_id)
            .order_by(desc(DailyLearningSession.created_at))
            .limit(limit)
        )
        sessions = list(result.scalars().all())
        return [await self._serialize_session(db, s, include_questions=False) for s in sessions]


def get_learning_journey_service() -> LearningJourneyService:
    return LearningJourneyService()
