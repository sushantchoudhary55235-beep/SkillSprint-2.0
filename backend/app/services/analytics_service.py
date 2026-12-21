"""
Teacher Analytics Service

Read-only analytics computed from students, assessments and attempts.
All results are scoped by existing teacher/admin permissions and institution
boundaries. No fake statistics.
"""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import User, UserRole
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
)
from app.schemas.analytics import (
    DashboardResponse,
    TeacherDashboardSummary,
    StudentPerformanceSnapshot,
    AssessmentAnalyticsItem,
    AssessmentAnalyticsListResponse,
    QuestionPerformanceItem,
    AssessmentQuestionPerformanceResponse,
    DifficultyPerformanceItem,
    AssessmentDifficultyPerformanceResponse,
    StudentAnalyticsQueryParams,
    StudentAnalyticsSummary,
    StudentTrendPoint,
    StudentCategoryStrengthItem,
    StudentAnalyticsResponse,
    ClassAnalyticsSummary,
    ClassStudentComparisonItem,
    ClassAnalyticsResponse,
    InstitutionAnalyticsSummary,
    InstitutionAnalyticsResponse,
)


class TeacherAnalyticsError(Exception):
    """Base analytics exception."""


class AnalyticsPermissionError(TeacherAnalyticsError):
    """Raised when the caller cannot access the requested scope."""


def _needs_attention(
    *,
    submitted_attempts: int,
    average_score: Optional[float],
    last_activity: Optional[datetime],
) -> bool:
    """Transparent criteria for flagging students needing attention."""
    if submitted_attempts == 0:
        return True
    if average_score is not None and average_score < 50.0:
        return True
    if last_activity is not None:
        now = datetime.now(timezone.utc)
        if last_activity.tzinfo is None:
            last_activity = last_activity.replace(tzinfo=timezone.utc)
        thirty_days_ago = now - timedelta(days=30)
        if last_activity < thirty_days_ago:
            return True
    return False


def _is_teacher_profile_visible_to_user(
    current_user: User,
    teacher_profile: Optional[TeacherProfile],
) -> bool:
    """Return True if the current user may act as the given teacher profile."""
    if current_user.role == UserRole.ADMIN:
        return True
    if current_user.role == UserRole.TEACHER and teacher_profile is not None:
        return teacher_profile.user_id == current_user.id
    return False


def _teacher_scope_filter(
    current_user: User,
    teacher_profile: Optional[TeacherProfile],
) -> Optional[Tuple[str, Optional[uuid.UUID]]]:
    """Return (owner_type, owner_id) filter for assessments the caller may see.

    Admins can see platform-wide assessments. Teachers can see their own
    teacher-owned assessments. Institution admins can see platform-wide
    assessments within their institution.
    """
    if current_user.role == UserRole.ADMIN:
        return ("platform", None)
    if current_user.role == UserRole.TEACHER and teacher_profile is not None:
        if teacher_profile.institution_id is not None:
            return ("institution", teacher_profile.institution_id)
        return ("teacher", teacher_profile.id)
    return (None, None)


class TeacherAnalyticsService:
    """Read-only analytics for teachers and admins."""

    async def _get_teacher_profile(
        self, db: AsyncSession, user_id: uuid.UUID
    ) -> Optional[TeacherProfile]:
        result = await db.execute(
            select(TeacherProfile).where(TeacherProfile.user_id == user_id)
        )
        return result.scalar_one_or_none()

    def _accessible_assessment_query(
        self,
        db: AsyncSession,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
        *,
        assessment_type: Optional[str] = None,
        status: Optional[str] = None,
        visibility: Optional[str] = None,
        q: Optional[str] = None,
        owner_type: Optional[str] = None,
        owner_id: Optional[uuid.UUID] = None,
    ) -> select:
        from sqlalchemy import or_

        base_query = select(Assessment)

        owner_filter = _teacher_scope_filter(current_user, teacher_profile)
        if owner_filter is not None:
            ot, oid = owner_filter
            if ot is None and oid is None:
                pass
            elif ot is None:
                base_query = base_query.where(Assessment.owner_id == oid)
            else:
                # For teachers with an institution, include both institution-scope
                # and teacher-owned assessments.
                if current_user.role == UserRole.TEACHER and teacher_profile is not None and teacher_profile.institution_id is not None:
                    base_query = base_query.where(
                        or_(
                            and_(Assessment.owner_type == ot, Assessment.owner_id == oid),
                            and_(Assessment.owner_type == "teacher", Assessment.owner_id == teacher_profile.id),
                        )
                    )
                else:
                    base_query = base_query.where(
                        and_(Assessment.owner_type == ot, Assessment.owner_id == oid)
                    )

        if owner_type is not None:
            base_query = base_query.where(Assessment.owner_type == owner_type)
        if owner_id is not None:
            base_query = base_query.where(Assessment.owner_id == owner_id)

        if assessment_type is not None:
            base_query = base_query.where(Assessment.assessment_type == assessment_type)
        if status is not None:
            base_query = base_query.where(Assessment.status == status)
        if visibility is not None:
            base_query = base_query.where(Assessment.visibility == visibility)
        if q is not None:
            base_query = base_query.where(Assessment.title.ilike(f"%{q}%"))

        return base_query

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    async def get_dashboard(
        self,
        db: AsyncSession,
        current_user: User,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> DashboardResponse:
        """Teacher dashboard analytics.

        Scoped to the teacher's institution (or platform for admins).
        """
        tp = await self._get_teacher_profile(db, current_user.id)

        if not _is_teacher_profile_visible_to_user(current_user, tp):
            raise AnalyticsPermissionError("Not authorized to view analytics")

        institution_id = tp.institution_id if tp else None

        # Total students in scope
        student_query = select(StudentProfile)
        if institution_id is not None:
            student_query = student_query.where(
                StudentProfile.institution_id == institution_id
            )
        student_result = await db.execute(student_query)
        students_in_scope = list(student_result.scalars().all())

        student_ids_in_scope = [s.user_id for s in students_in_scope]

        total_students = len(students_in_scope)

        # Active students: any attempt in the last 30 days
        thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
        active_student_ids = set()
        if student_ids_in_scope:
            active_query = select(AssessmentAttempt.student_id).where(
                AssessmentAttempt.student_id.in_(student_ids_in_scope),
                AssessmentAttempt.created_at >= thirty_days_ago,
            )
            active_result = await db.execute(active_query)
            active_student_ids = set(r[0] for r in active_result.fetchall())

        active_students = len(active_student_ids)

        # Assessments created by the teacher in scope
        assessment_query = self._accessible_assessment_query(
            db, current_user, tp
        )
        assessment_result = await db.execute(assessment_query)
        assessments_in_scope = list(assessment_result.scalars().all())

        # Teacher-owned assessments (for total_assessments_created)
        teacher_assessments: List[Assessment] = []
        if tp is not None and current_user.role == UserRole.TEACHER:
            teacher_assessment_query = select(Assessment).where(
                and_(Assessment.owner_type == "teacher", Assessment.owner_id == tp.id)
            )
            teacher_assessment_result = await db.execute(teacher_assessment_query)
            teacher_assessments = list(teacher_assessment_result.scalars().all())

        total_assessments_created = len(teacher_assessments) if teacher_assessments else len(assessments_in_scope)
        assessment_ids_in_scope = [a.id for a in assessments_in_scope]
        assessments_for_completion = assessments_in_scope

        # Attempts on those assessments by in-scope students
        total_attempts = 0
        submitted_attempts = 0
        in_progress_attempts = 0
        assessment_score_sum = 0.0
        assessment_score_count = 0
        completed_assessment_count = 0
        assessment_participation_count = 0
        student_best: Dict[uuid.UUID, float] = {}
        student_worst: Dict[uuid.UUID, float] = {}
        student_submitted: Dict[uuid.UUID, int] = {}
        student_completed_assessments: Dict[uuid.UUID, int] = {}
        student_last_activity: Dict[uuid.UUID, datetime] = {}
        student_name: Dict[uuid.UUID, Optional[str]] = {}
        student_email: Dict[uuid.UUID, Optional[str]] = {}

        if assessment_ids_in_scope and student_ids_in_scope:
            attempt_query = select(AssessmentAttempt).where(
                and_(
                    AssessmentAttempt.assessment_id.in_(assessment_ids_in_scope),
                    AssessmentAttempt.student_id.in_(student_ids_in_scope),
                )
            ).options(
                selectinload(AssessmentAttempt.assessment),
            )
            attempt_result = await db.execute(attempt_query)
            attempts = list(attempt_result.scalars().all())

            for attempt in attempts:
                total_attempts += 1
                if attempt.status == AssessmentAttemptStatus.SUBMITTED:
                    submitted_attempts += 1
                    if attempt.score is not None:
                        assessment_score_sum += attempt.score
                        assessment_score_count += 1
                    sid = attempt.student_id
                    student_submitted[sid] = student_submitted.get(sid, 0) + 1
                    if attempt.score is not None:
                        prev = student_best.get(sid)
                        if prev is None or attempt.score > prev:
                            student_best[sid] = attempt.score
                        prev = student_worst.get(sid)
                        if prev is None or attempt.score < prev:
                            student_worst[sid] = attempt.score
                elif attempt.status == AssessmentAttemptStatus.IN_PROGRESS:
                    in_progress_attempts += 1

                if attempt.assessment is not None:
                    assessment_participation_count += 1

                if attempt.status in (
                    AssessmentAttemptStatus.SUBMITTED,
                    AssessmentAttemptStatus.COMPLETED,
                ):
                    if attempt.assessment is not None:
                        sid = attempt.student_id
                        student_completed_assessments[sid] = (
                            student_completed_assessments.get(sid, 0) + 1
                        )

                last = attempt.created_at or attempt.started_at
                if last is not None:
                    sid = attempt.student_id
                    prev = student_last_activity.get(sid)
                    if prev is None or last > prev:
                        student_last_activity[sid] = last

            # completed assessments per assessment
            for assessment in assessments_for_completion:
                if assessment is None:
                    continue
                result = await db.execute(
                    select(func.count()).where(
                        and_(
                            AssessmentAttempt.assessment_id == assessment.id,
                            AssessmentAttempt.student_id.in_(student_ids_in_scope),
                            AssessmentAttempt.status.in_(
                                [AssessmentAttemptStatus.SUBMITTED, AssessmentAttemptStatus.COMPLETED]
                            ),
                        )
                    )
                )
                completed_assessment_count += result.scalar() or 0

        completion_rate_percent = None
        if assessment_participation_count > 0:
            completion_rate_percent = (
                submitted_attempts / assessment_participation_count
            ) * 100

        average_score_percent = None
        if assessment_score_count > 0:
            average_score_percent = assessment_score_sum / assessment_score_count

        summary = TeacherDashboardSummary(
            total_students=total_students,
            active_students=active_students,
            total_assessments_created=total_assessments_created,
            assessment_participation_count=assessment_participation_count,
            completed_assessment_count=completed_assessment_count,
            completion_rate_percent=completion_rate_percent,
            average_score_percent=average_score_percent,
            total_attempts=total_attempts,
            submitted_attempts=submitted_attempts,
            in_progress_attempts=in_progress_attempts,
        )

        # Student summaries
        student_summaries: List[StudentPerformanceSnapshot] = []
        for s in students_in_scope:
            sid = s.user_id
            name = None
            email = None
            if s.user is not None:
                name = s.user.full_name
                email = s.user.email
            student_summaries.append(
                StudentPerformanceSnapshot(
                    student_id=sid,
                    full_name=name,
                    email=email,
                    total_attempts=student_submitted.get(sid, 0)
                    + (0),
                    submitted_attempts=student_submitted.get(sid, 0),
                    average_score_percent=None,
                    best_score_percent=student_best.get(sid),
                    worst_score_percent=student_worst.get(sid),
                    completed_assessment_count=student_completed_assessments.get(
                        sid, 0
                    ),
                    last_activity_at=student_last_activity.get(sid),
                    needs_attention=_needs_attention(
                        submitted_attempts=student_submitted.get(sid, 0),
                        average_score=student_best.get(sid),
                        last_activity=student_last_activity.get(sid),
                    ),
                )
            )

        total_students_returned = len(student_summaries)

        # Paginate student summaries
        start = (page - 1) * page_size
        end = start + page_size
        paged_student_summaries = student_summaries[start:end]

        return DashboardResponse(
            teacher_id=current_user.id,
            institution_id=institution_id,
            summary=summary,
            student_summaries=paged_student_summaries,
            page=page,
            page_size=page_size,
            total_students_returned=total_students_returned,
        )

    # ------------------------------------------------------------------
    # Assessment analytics
    # ------------------------------------------------------------------

    async def get_assessment_analytics(
        self,
        db: AsyncSession,
        current_user: User,
        *,
        page: int = 1,
        page_size: int = 20,
        assessment_type: Optional[str] = None,
        status: Optional[str] = None,
        q: Optional[str] = None,
    ) -> AssessmentAnalyticsListResponse:
        """Assessment-wise analytics for the current teacher/admin scope."""
        tp = await self._get_teacher_profile(db, current_user.id)
        if not _is_teacher_profile_visible_to_user(current_user, tp):
            raise AnalyticsPermissionError("Not authorized to view analytics")

        query = self._accessible_assessment_query(
            db, current_user, tp, assessment_type=assessment_type, status=status, q=q
        )
        count_query = select(func.count()).select_from(query.subquery())
        count_result = await db.execute(count_query)
        total = count_result.scalar() or 0

        sort_col = Assessment.created_at.desc()
        query = query.order_by(sort_col)

        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)

        result = await db.execute(query)
        assessments = list(result.scalars().all())

        # Student scope
        student_ids_in_scope = await self._student_ids_in_scope(db, current_user, tp)

        items: List[AssessmentAnalyticsItem] = []
        for assessment in assessments:
            items.append(
                await self._assessment_analytics_item(
                    db, assessment, student_ids_in_scope
                )
            )

        return AssessmentAnalyticsListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_question_performance(
        self,
        db: AsyncSession,
        current_user: User,
        assessment_id: uuid.UUID,
    ) -> AssessmentQuestionPerformanceResponse:
        """Question-wise performance for one assessment."""
        tp = await self._get_teacher_profile(db, current_user.id)
        if not _is_teacher_profile_visible_to_user(current_user, tp):
            raise AnalyticsPermissionError("Not authorized to view analytics")

        assessment = await self._get_assessment_for_user(
            db, current_user, tp, assessment_id
        )
        if assessment is None:
            raise AnalyticsPermissionError("Assessment not found or not accessible")

        student_ids_in_scope = await self._student_ids_in_scope(db, current_user, tp)
        if not student_ids_in_scope:
            return AssessmentQuestionPerformanceResponse(
                assessment_id=assessment.id,
                assessment_title=assessment.title,
                items=[],
                total_questions=len(assessment.questions or []),
                total_answers=0,
                overall_correct_rate_percent=None,
                overall_incorrect_rate_percent=None,
            )

        result = await db.execute(
            select(AssessmentAttempt).where(
                and_(
                    AssessmentAttempt.assessment_id == assessment_id,
                    AssessmentAttempt.student_id.in_(student_ids_in_scope),
                    AssessmentAttempt.status.in_(
                        [AssessmentAttemptStatus.SUBMITTED, AssessmentAttemptStatus.COMPLETED]
                    ),
                )
            ).options(
                selectinload(AssessmentAttempt.assessment).selectinload(
                    Assessment.questions
                ).selectinload(AssessmentQuestion.question),
            )
        )
        attempts = list(result.scalars().all())

        return self._build_question_performance(assessment, attempts)

    async def get_difficulty_performance(
        self,
        db: AsyncSession,
        current_user: User,
        assessment_id: uuid.UUID,
    ) -> AssessmentDifficultyPerformanceResponse:
        """Difficulty-wise performance for one assessment."""
        tp = await self._get_teacher_profile(db, current_user.id)
        if not _is_teacher_profile_visible_to_user(current_user, tp):
            raise AnalyticsPermissionError("Not authorized to view analytics")

        assessment = await self._get_assessment_for_user(
            db, current_user, tp, assessment_id
        )
        if assessment is None:
            raise AnalyticsPermissionError("Assessment not found or not accessible")

        student_ids_in_scope = await self._student_ids_in_scope(db, current_user, tp)
        if not student_ids_in_scope:
            return AssessmentDifficultyPerformanceResponse(
                assessment_id=assessment.id,
                assessment_title=assessment.title,
                items=[],
                total_answers=0,
                overall_correct_rate_percent=None,
                overall_incorrect_rate_percent=None,
            )

        result = await db.execute(
            select(AssessmentAttempt).where(
                and_(
                    AssessmentAttempt.assessment_id == assessment_id,
                    AssessmentAttempt.student_id.in_(student_ids_in_scope),
                    AssessmentAttempt.status.in_(
                        [AssessmentAttemptStatus.SUBMITTED, AssessmentAttemptStatus.COMPLETED]
                    ),
                )
            ).options(
                selectinload(AssessmentAttempt.assessment).selectinload(
                    Assessment.questions
                ).selectinload(AssessmentQuestion.question),
            )
        )
        attempts = list(result.scalars().all())

        return self._build_difficulty_performance(assessment, attempts)

    # ------------------------------------------------------------------
    # Student analytics
    # ------------------------------------------------------------------

    async def get_student_analytics(
        self,
        db: AsyncSession,
        current_user: User,
        student_id: uuid.UUID,
        *,
        assessment_id: Optional[uuid.UUID] = None,
        category_id: Optional[uuid.UUID] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> StudentAnalyticsResponse:
        """Analytics for one student in the current scope."""
        tp = await self._get_teacher_profile(db, current_user.id)
        if not _is_teacher_profile_visible_to_user(current_user, tp):
            raise AnalyticsPermissionError("Not authorized to view analytics")

        student_ids_in_scope = await self._student_ids_in_scope(db, current_user, tp)
        if student_id not in student_ids_in_scope:
            raise AnalyticsPermissionError("Student not in your scope")

        assessment_ids_in_scope = await self._assessment_ids_in_scope(
            db, current_user, tp
        )

        trend_points = await self._student_trend(
            db,
            student_id,
            assessment_ids_in_scope,
            assessment_id=assessment_id,
            category_id=category_id,
            from_date=from_date,
            to_date=to_date,
        )

        category_strengths = await self._student_category_strengths(
            db,
            student_id,
            assessment_ids_in_scope,
            category_id=category_id,
            from_date=from_date,
            to_date=to_date,
        )

        summary = await self._student_summary(
            db,
            student_id,
            assessment_ids_in_scope,
            assessment_id=assessment_id,
            category_id=category_id,
            from_date=from_date,
            to_date=to_date,
        )

        start = (page - 1) * page_size
        end = start + page_size
        trend_page = trend_points[start:end]

        return StudentAnalyticsResponse(
            student_id=student_id,
            summary=summary,
            trend=trend_page,
            category_strengths=category_strengths,
            total_trend_points=len(trend_points),
            page=page,
            page_size=page_size,
        )

    # ------------------------------------------------------------------
    # Class analytics
    # ------------------------------------------------------------------

    async def get_class_analytics(
        self,
        db: AsyncSession,
        current_user: User,
        class_identifier: str,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> ClassAnalyticsResponse:
        """Class-level analytics.

        class_identifier is an institution code or teacher employee ID,
        used to pick the relevant group of students.
        """
        tp = await self._get_teacher_profile(db, current_user.id)
        if not _is_teacher_profile_visible_to_user(current_user, tp):
            raise AnalyticsPermissionError("Not authorized to view analytics")

        institution_id = tp.institution_id if tp else None

        # Resolve class identifier
        resolved_institution_id: Optional[uuid.UUID] = None
        class_type = "institution"
        if class_identifier and institution_id is not None:
            inst = await self._get_institution_by_code(db, class_identifier)
            if inst is not None and inst.id == institution_id:
                resolved_institution_id = institution_id
        if resolved_institution_id is None and tp is not None:
            if class_identifier == tp.employee_id:
                resolved_institution_id = tp.institution_id
                class_type = "teacher"
        if resolved_institution_id is None:
            raise AnalyticsPermissionError(
                "Class not found in your permitted scope"
            )

        student_profiles = await self._student_profiles_in_institution(
            db, resolved_institution_id
        )
        student_ids = [s.user_id for s in student_profiles]

        assessment_ids_in_scope = await self._assessment_ids_in_scope(
            db, current_user, tp
        )

        summary = await self._class_summary(
            db, student_ids, assessment_ids_in_scope, resolved_institution_id
        )

        category_strengths = await self._institution_category_strengths(
            db, student_ids, assessment_ids_in_scope
        )

        comparison = await self._class_student_comparison(
            db, student_ids, assessment_ids_in_scope
        )

        start = (page - 1) * page_size
        end = start + page_size
        comparison_page = comparison[start:end]

        return ClassAnalyticsResponse(
            summary=summary,
            student_comparison=comparison_page,
            category_performances=category_strengths,
            page=page,
            page_size=page_size,
            total_students_returned=len(student_ids),
        )

    # ------------------------------------------------------------------
    # Institution analytics
    # ------------------------------------------------------------------

    async def get_institution_analytics(
        self,
        db: AsyncSession,
        current_user: User,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> InstitutionAnalyticsResponse:
        """Institution-level analytics for the current teacher/admin."""
        tp = await self._get_teacher_profile(db, current_user.id)
        if not _is_teacher_profile_visible_to_user(current_user, tp):
            raise AnalyticsPermissionError("Not authorized to view analytics")

        institution_id = tp.institution_id if tp else None
        if institution_id is None and current_user.role != UserRole.ADMIN:
            raise AnalyticsPermissionError(
                "No institution associated with your account"
            )

        student_profiles = await self._student_profiles_in_institution(
            db, institution_id
        )
        student_ids = [s.user_id for s in student_profiles]

        assessment_ids_in_scope = await self._assessment_ids_in_scope(
            db, current_user, tp
        )

        summary = await self._institution_summary(
            db, student_ids, assessment_ids_in_scope, institution_id
        )

        assessment_summaries = await self._institution_assessment_summaries(
            db, student_ids, assessment_ids_in_scope
        )

        category_strengths = await self._institution_category_strengths(
            db, student_ids, assessment_ids_in_scope
        )

        student_summaries = [
            StudentPerformanceSnapshot(
                student_id=s.user_id,
                full_name=s.user.full_name if s.user else None,
                email=s.user.email if s.user else None,
                total_attempts=0,
                submitted_attempts=0,
                average_score_percent=None,
                best_score_percent=None,
                worst_score_percent=None,
                completed_assessment_count=0,
                last_activity_at=None,
                needs_attention=False,
            )
            for s in student_profiles
        ]

        start = (page - 1) * page_size
        end = start + page_size
        student_summaries_page = student_summaries[start:end]

        return InstitutionAnalyticsResponse(
            summary=summary,
            student_summaries=student_summaries_page,
            assessment_summaries=assessment_summaries,
            category_performances=category_strengths,
            page=page,
            page_size=page_size,
            total_students_returned=len(student_ids),
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _student_ids_in_scope(
        self, db: AsyncSession, current_user: User, tp: Optional[TeacherProfile]
    ) -> List[uuid.UUID]:
        institution_id = tp.institution_id if tp else None
        query = select(StudentProfile.user_id)
        if institution_id is not None:
            query = query.where(StudentProfile.institution_id == institution_id)
        result = await db.execute(query)
        ids = [r[0] for r in result.fetchall()]
        if current_user.role == UserRole.ADMIN:
            # admins can see all students if institution_id is None
            if institution_id is None:
                all_query = select(StudentProfile.user_id)
                all_result = await db.execute(all_query)
                ids = [r[0] for r in all_result.fetchall()]
        return ids

    async def _assessment_ids_in_scope(
        self, db: AsyncSession, current_user: User, tp: Optional[TeacherProfile]
    ) -> List[uuid.UUID]:
        query = self._accessible_assessment_query(db, current_user, tp)
        result = await db.execute(query)
        assessments = list(result.scalars().all())
        return [a.id for a in assessments if a is not None]

    async def _student_profiles_in_institution(
        self, db: AsyncSession, institution_id: Optional[uuid.UUID]
    ) -> List[StudentProfile]:
        query = select(StudentProfile)
        if institution_id is not None:
            query = query.where(StudentProfile.institution_id == institution_id)
        result = await db.execute(query)
        return list(result.scalars().all())

    async def _get_institution_by_code(
        self, db: AsyncSession, code: str
    ) -> Optional[Institution]:
        result = await db.execute(select(Institution).where(Institution.code == code))
        return result.scalar_one_or_none()

    async def _get_assessment_for_user(
        self,
        db: AsyncSession,
        current_user: User,
        tp: Optional[TeacherProfile],
        assessment_id: uuid.UUID,
    ) -> Optional[Assessment]:
        query = self._accessible_assessment_query(db, current_user, tp).where(
            Assessment.id == assessment_id
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    async def _assessment_analytics_item(
        self,
        db: AsyncSession,
        assessment: Assessment,
        student_ids_in_scope: List[uuid.UUID],
    ) -> AssessmentAnalyticsItem:
        student_ids = student_ids_in_scope or []
        total_participants = 0
        total_attempts = 0
        submitted_attempts = 0
        max_score: Optional[float] = None
        min_score: Optional[float] = None
        completed_count = 0
        pending_evaluation_count = 0
        correct_responses = 0
        incorrect_responses = 0
        total_responses = 0

        if student_ids:
            result = await db.execute(
                select(AssessmentAttempt).where(
                    and_(
                        AssessmentAttempt.assessment_id == assessment.id,
                        AssessmentAttempt.student_id.in_(student_ids),
                    )
                ).options(
                    selectinload(AssessmentAttempt.assessment).selectinload(
                        Assessment.questions
                    ).selectinload(AssessmentQuestion.question),
                )
            )
            attempts = list(result.scalars().all())

            participant_ids: set[uuid.UUID] = set()
            for attempt in attempts:
                total_attempts += 1
                participant_ids.add(attempt.student_id)
                if attempt.status == AssessmentAttemptStatus.SUBMITTED:
                    submitted_attempts += 1
                    if attempt.score is not None:
                        if max_score is None or attempt.score > max_score:
                            max_score = attempt.score
                        if min_score is None or attempt.score < min_score:
                            min_score = attempt.score
                    if attempt.assessment is not None:
                        completed_count += 1
                elif attempt.status == AssessmentAttemptStatus.IN_PROGRESS:
                    pending_evaluation_count += 1

                if attempt.responses:
                    for qid_str, resp in attempt.responses.items():
                        total_responses += 1
                        if resp.get("is_correct"):
                            correct_responses += 1
                        else:
                            incorrect_responses += 1

            total_participants = len(participant_ids)

        average_score = None
        if submitted_attempts > 0 and max_score is not None:
            pass

        # average score percent from attempt scores
        score_sum = 0.0
        score_count = 0
        if student_ids:
            res = await db.execute(
                select(func.avg(AssessmentAttempt.score)).where(
                    and_(
                        AssessmentAttempt.assessment_id == assessment.id,
                        AssessmentAttempt.student_id.in_(student_ids),
                        AssessmentAttempt.status == AssessmentAttemptStatus.SUBMITTED,
                        AssessmentAttempt.score.isnot(None),
                    )
                )
            )
            avg = res.scalar()
            if avg is not None:
                average_score = float(avg)

        completed_rate = None
        if total_participants > 0:
            completed_rate = (completed_count / total_participants) * 100

        correct_rate = None
        incorrect_rate = None
        if total_responses > 0:
            correct_rate = (correct_responses / total_responses) * 100
            incorrect_rate = (incorrect_responses / total_responses) * 100

        return AssessmentAnalyticsItem(
            assessment_id=assessment.id,
            title=assessment.title,
            assessment_type=assessment.assessment_type.value
            if hasattr(assessment.assessment_type, "value")
            else str(assessment.assessment_type),
            status=assessment.status.value
            if hasattr(assessment.status, "value")
            else str(assessment.status),
            visibility=assessment.visibility.value
            if hasattr(assessment.visibility, "value")
            else str(assessment.visibility),
            owner_type=assessment.owner_type,
            owner_id=assessment.owner_id,
            total_participants=total_participants,
            total_attempts=total_attempts,
            submitted_attempts=submitted_attempts,
            average_score_percent=average_score,
            highest_score_percent=max_score,
            lowest_score_percent=min_score,
            completed_count=completed_count,
            pending_evaluation_count=pending_evaluation_count,
            completion_rate_percent=completed_rate,
            correct_response_rate_percent=correct_rate,
            incorrect_response_rate_percent=incorrect_rate,
        )

    def _build_question_performance(
        self,
        assessment: Assessment,
        attempts: List[AssessmentAttempt],
    ) -> AssessmentQuestionPerformanceResponse:
        question_stats: Dict[uuid.UUID, Dict[str, Any]] = {}
        for link in (assessment.questions or []):
            q = link.question
            if q is None:
                continue
            question_stats[q.id] = {
                "question_id": q.id,
                "question_title": q.title,
                "question_type": q.question_type.value
                if hasattr(q.question_type, "value")
                else str(q.question_type),
                "difficulty": q.difficulty,
                "category_id": q.category_id,
                "category_name": q.category.name if q.category else None,
                "total_answers": 0,
                "correct_answers": 0,
                "incorrect_answers": 0,
            }

        total_answers = 0
        correct_answers = 0
        incorrect_answers = 0
        for attempt in attempts:
            if attempt.responses:
                for qid_str, resp in attempt.responses.items():
                    qid = uuid.UUID(qid_str)
                    stats = question_stats.get(qid)
                    if stats is None:
                        continue
                    stats["total_answers"] += 1
                    total_answers += 1
                    if resp.get("is_correct"):
                        stats["correct_answers"] += 1
                        correct_answers += 1
                    else:
                        stats["incorrect_answers"] += 1
                        incorrect_answers += 1

        items: List[QuestionPerformanceItem] = []
        for stats in question_stats.values():
            correct_rate = None
            incorrect_rate = None
            if stats["total_answers"] > 0:
                correct_rate = (stats["correct_answers"] / stats["total_answers"]) * 100
                incorrect_rate = (stats["incorrect_answers"] / stats["total_answers"]) * 100
            items.append(
                QuestionPerformanceItem(
                    question_id=stats["question_id"],
                    question_title=stats["question_title"],
                    question_type=stats["question_type"],
                    difficulty=stats["difficulty"],
                    category_id=stats["category_id"],
                    category_name=stats["category_name"],
                    total_answers=stats["total_answers"],
                    correct_answers=stats["correct_answers"],
                    incorrect_answers=stats["incorrect_answers"],
                    correct_rate_percent=correct_rate,
                    incorrect_rate_percent=incorrect_rate,
                )
            )

        overall_correct_rate = None
        overall_incorrect_rate = None
        if total_answers > 0:
            overall_correct_rate = (correct_answers / total_answers) * 100
            overall_incorrect_rate = (incorrect_answers / total_answers) * 100

        return AssessmentQuestionPerformanceResponse(
            assessment_id=assessment.id,
            assessment_title=assessment.title,
            items=items,
            total_questions=len(question_stats),
            total_answers=total_answers,
            overall_correct_rate_percent=overall_correct_rate,
            overall_incorrect_rate_percent=overall_incorrect_rate,
        )

    def _build_difficulty_performance(
        self,
        assessment: Assessment,
        attempts: List[AssessmentAttempt],
    ) -> AssessmentDifficultyPerformanceResponse:
        difficulty_stats: Dict[str, Dict[str, Any]] = {}
        for attempt in attempts:
            if attempt.responses:
                for qid_str, resp in attempt.responses.items():
                    qid = uuid.UUID(qid_str)
                    question = None
                    for link in (assessment.questions or []):
                        if link.question_id == qid and link.question is not None:
                            question = link.question
                            break
                    if question is None:
                        continue
                    diff = question.difficulty
                    stats = difficulty_stats.setdefault(
                        diff,
                        {
                            "difficulty": diff,
                            "total_answers": 0,
                            "correct_answers": 0,
                            "incorrect_answers": 0,
                        },
                    )
                    stats["total_answers"] += 1
                    if resp.get("is_correct"):
                        stats["correct_answers"] += 1
                    else:
                        stats["incorrect_answers"] += 1

        items: List[DifficultyPerformanceItem] = []
        total_answers = 0
        correct_answers = 0
        incorrect_answers = 0
        for stats in difficulty_stats.values():
            correct_rate = None
            incorrect_rate = None
            if stats["total_answers"] > 0:
                correct_rate = (
                    stats["correct_answers"] / stats["total_answers"]
                ) * 100
                incorrect_rate = (
                    stats["incorrect_answers"] / stats["total_answers"]
                ) * 100
            items.append(
                DifficultyPerformanceItem(
                    difficulty=stats["difficulty"],
                    total_answers=stats["total_answers"],
                    correct_answers=stats["correct_answers"],
                    incorrect_answers=stats["incorrect_answers"],
                    correct_rate_percent=correct_rate,
                    incorrect_rate_percent=incorrect_rate,
                )
            )
            total_answers += stats["total_answers"]
            correct_answers += stats["correct_answers"]
            incorrect_answers += stats["incorrect_answers"]

        overall_correct_rate = None
        overall_incorrect_rate = None
        if total_answers > 0:
            overall_correct_rate = (correct_answers / total_answers) * 100
            overall_incorrect_rate = (incorrect_answers / total_answers) * 100

        return AssessmentDifficultyPerformanceResponse(
            assessment_id=assessment.id,
            assessment_title=assessment.title,
            items=items,
            total_answers=total_answers,
            overall_correct_rate_percent=overall_correct_rate,
            overall_incorrect_rate_percent=overall_incorrect_rate,
        )

    async def _student_trend(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        assessment_ids: List[uuid.UUID],
        *,
        assessment_id: Optional[uuid.UUID] = None,
        category_id: Optional[uuid.UUID] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> List[StudentTrendPoint]:
        if not assessment_ids:
            return []

        query = select(AssessmentAttempt).where(
            and_(
                AssessmentAttempt.student_id == student_id,
                AssessmentAttempt.assessment_id.in_(assessment_ids),
            )
        ).options(
            selectinload(AssessmentAttempt.assessment),
        )

        if assessment_id is not None:
            query = query.where(AssessmentAttempt.assessment_id == assessment_id)
        if from_date is not None:
            query = query.where(AssessmentAttempt.started_at >= from_date)
        if to_date is not None:
            query = query.where(AssessmentAttempt.started_at <= to_date)

        result = await db.execute(query)
        attempts = list(result.scalars().all())

        points: List[StudentTrendPoint] = []
        for attempt in attempts:
            if attempt.assessment is None:
                continue
            points.append(
                StudentTrendPoint(
                    occurred_at=attempt.created_at or attempt.started_at or datetime.now(timezone.utc),
                    assessment_id=attempt.assessment_id,
                    assessment_title=attempt.assessment.title,
                    score_percent=attempt.score,
                    max_score=attempt.max_score,
                    points_earned=attempt.points_earned,
                    status=attempt.status.value
                    if hasattr(attempt.status, "value")
                    else str(attempt.status),
                )
            )

        points.sort(key=lambda p: p.occurred_at)
        return points

    async def _student_category_strengths(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        assessment_ids: List[uuid.UUID],
        *,
        category_id: Optional[uuid.UUID] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> List[StudentCategoryStrengthItem]:
        if not assessment_ids:
            return []

        result = await db.execute(
            select(AssessmentAttempt).where(
                and_(
                    AssessmentAttempt.student_id == student_id,
                    AssessmentAttempt.assessment_id.in_(assessment_ids),
                )
            ).options(
                selectinload(AssessmentAttempt.assessment).selectinload(
                    Assessment.questions
                ).selectinload(AssessmentQuestion.question).selectinload(
                    Question.category
                ),
            )
        )
        attempts = list(result.scalars().all())

        cat_stats: Dict[Optional[uuid.UUID], Dict[str, Any]] = {}
        for attempt in attempts:
            if attempt.assessment is None:
                continue
            assessment = attempt.assessment
            if category_id is not None:
                if not any(
                    (link.question.category_id == category_id)
                    for link in (assessment.questions or [])
                    if link.question is not None
                ):
                    continue
            if from_date is not None or to_date is not None:
                started = attempt.started_at
                if started is None:
                    continue
                if from_date is not None and started < from_date:
                    continue
                if to_date is not None and started > to_date:
                    continue

            for link in (assessment.questions or []):
                question = link.question
                if question is None:
                    continue
                cat = question.category
                cat_key = cat.id if cat is not None else None
                stats = cat_stats.setdefault(
                    cat_key,
                    {
                        "category_id": cat_key,
                        "category_name": cat.name if cat else None,
                        "category_path": cat.path if cat else None,
                        "questions_attempted": 0,
                        "questions_answered": 0,
                        "questions_correct": 0,
                        "questions_incorrect": 0,
                    },
                )
                stats["questions_attempted"] += 1
                if attempt.responses and str(question.id) in attempt.responses:
                    stats["questions_answered"] += 1
                    resp = attempt.responses[str(question.id)]
                    if resp.get("is_correct"):
                        stats["questions_correct"] += 1
                    else:
                        stats["questions_incorrect"] += 1

        items: List[StudentCategoryStrengthItem] = []
        for stats in cat_stats.values():
            answered = stats["questions_answered"]
            accuracy = None
            if answered > 0:
                accuracy = (stats["questions_correct"] / answered) * 100
            items.append(
                StudentCategoryStrengthItem(
                    category_id=stats["category_id"],
                    category_name=stats["category_name"],
                    category_path=stats["category_path"],
                    questions_attempted=stats["questions_attempted"],
                    questions_answered=stats["questions_answered"],
                    questions_correct=stats["questions_correct"],
                    questions_incorrect=stats["questions_incorrect"],
                    accuracy_percent=accuracy,
                )
            )
        return items

    async def _student_summary(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        assessment_ids: List[uuid.UUID],
        *,
        assessment_id: Optional[uuid.UUID] = None,
        category_id: Optional[uuid.UUID] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> StudentAnalyticsSummary:
        if not assessment_ids:
            return StudentAnalyticsSummary(student_id=student_id)

        query = select(AssessmentAttempt).where(
            and_(
                AssessmentAttempt.student_id == student_id,
                AssessmentAttempt.assessment_id.in_(assessment_ids),
            )
        ).options(
            selectinload(AssessmentAttempt.assessment),
        )

        if assessment_id is not None:
            query = query.where(AssessmentAttempt.assessment_id == assessment_id)
        if from_date is not None:
            query = query.where(AssessmentAttempt.started_at >= from_date)
        if to_date is not None:
            query = query.where(AssessmentAttempt.started_at <= to_date)

        result = await db.execute(query)
        attempts = list(result.scalars().all())

        total_attempts = len(attempts)
        submitted_attempts = 0
        score_sum = 0.0
        score_count = 0
        best: Optional[float] = None
        worst: Optional[float] = None
        completed_count = 0
        last_activity: Optional[datetime] = None

        for attempt in attempts:
            if attempt.status == AssessmentAttemptStatus.SUBMITTED:
                submitted_attempts += 1
                if attempt.score is not None:
                    score_sum += attempt.score
                    score_count += 1
                    if best is None or attempt.score > best:
                        best = attempt.score
                    if worst is None or attempt.score < worst:
                        worst = attempt.score
            if attempt.status in (
                AssessmentAttemptStatus.SUBMITTED,
                AssessmentAttemptStatus.COMPLETED,
            ):
                if attempt.assessment is not None:
                    completed_count += 1
            ts = attempt.created_at or attempt.started_at
            if ts is not None:
                if last_activity is None or ts > last_activity:
                    last_activity = ts

        avg = None
        if score_count > 0:
            avg = score_sum / score_count

        return StudentAnalyticsSummary(
            student_id=student_id,
            full_name=None,
            email=None,
            total_attempts=total_attempts,
            submitted_attempts=submitted_attempts,
            average_score_percent=avg,
            best_score_percent=best,
            worst_score_percent=worst,
            completed_assessment_count=completed_count,
            last_activity_at=last_activity,
            needs_attention=_needs_attention(
                submitted_attempts=submitted_attempts,
                average_score=best,
                last_activity=last_activity,
            ),
        )

    async def _class_summary(
        self,
        db: AsyncSession,
        student_ids: List[uuid.UUID],
        assessment_ids: List[uuid.UUID],
        institution_id: Optional[uuid.UUID],
    ) -> ClassAnalyticsSummary:
        total_students = len(student_ids)
        active_students = 0
        thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)

        active_ids: set[uuid.UUID] = set()
        if student_ids and assessment_ids:
            res = await db.execute(
                select(AssessmentAttempt.student_id).where(
                    and_(
                        AssessmentAttempt.student_id.in_(student_ids),
                        AssessmentAttempt.assessment_id.in_(assessment_ids),
                        AssessmentAttempt.created_at >= thirty_days_ago,
                    )
                )
            )
            active_ids = {r[0] for r in res.fetchall()}
        active_students = len(active_ids)

        total_attempts = 0
        submitted_attempts = 0
        score_sum = 0.0
        score_count = 0
        completed_count = 0
        assessment_count = len(assessment_ids)

        if student_ids and assessment_ids:
            res = await db.execute(
                select(AssessmentAttempt).where(
                    and_(
                        AssessmentAttempt.student_id.in_(student_ids),
                        AssessmentAttempt.assessment_id.in_(assessment_ids),
                    )
                ).options(
                    selectinload(AssessmentAttempt.assessment),
                )
            )
            attempts = list(res.scalars().all())
            for attempt in attempts:
                total_attempts += 1
                if attempt.status == AssessmentAttemptStatus.SUBMITTED:
                    submitted_attempts += 1
                    if attempt.score is not None:
                        score_sum += attempt.score
                        score_count += 1
                if attempt.status in (
                    AssessmentAttemptStatus.SUBMITTED,
                    AssessmentAttemptStatus.COMPLETED,
                ) and attempt.assessment is not None:
                    completed_count += 1

        avg = None
        if score_count > 0:
            avg = score_sum / score_count

        completed_rate = None
        if assessment_count > 0 and total_attempts > 0:
            completed_rate = (completed_count / total_attempts) * 100

        return ClassAnalyticsSummary(
            class_identifier=(
                (await self._institution_code_for_id(db, institution_id)) or "class"
            ),
            class_type="institution",
            institution_id=institution_id,
            total_students=total_students,
            active_students=active_students,
            total_assessments_created=assessment_count,
            total_attempts=total_attempts,
            submitted_attempts=submitted_attempts,
            average_score_percent=avg,
            completion_rate_percent=completed_rate,
        )

    async def _institution_code_for_id(
        self, db: AsyncSession, institution_id: Optional[uuid.UUID]
    ) -> Optional[str]:
        if institution_id is None:
            return None
        result = await db.execute(
            select(Institution.code).where(Institution.id == institution_id)
        )
        return result.scalar_one_or_none()

    async def _class_student_comparison(
        self,
        db: AsyncSession,
        student_ids: List[uuid.UUID],
        assessment_ids: List[uuid.UUID],
    ) -> List[ClassStudentComparisonItem]:
        if not student_ids or not assessment_ids:
            return []

        res = await db.execute(
            select(AssessmentAttempt).where(
                and_(
                    AssessmentAttempt.student_id.in_(student_ids),
                    AssessmentAttempt.assessment_id.in_(assessment_ids),
                )
            ).options(
                selectinload(AssessmentAttempt.student),
            )
        )
        attempts = list(res.scalars().all())

        student_stats: Dict[uuid.UUID, Dict[str, Any]] = {}
        for attempt in attempts:
            sid = attempt.student_id
            stats = student_stats.setdefault(
                sid,
                {
                    "student_id": sid,
                    "total_attempts": 0,
                    "submitted_attempts": 0,
                    "score_sum": 0.0,
                    "score_count": 0,
                    "best": None,
                    "completed": 0,
                    "last_activity": None,
                    "full_name": None,
                    "email": None,
                },
            )
            stats["total_attempts"] += 1
            if attempt.status == AssessmentAttemptStatus.SUBMITTED:
                stats["submitted_attempts"] += 1
                if attempt.score is not None:
                    stats["score_sum"] += attempt.score
                    stats["score_count"] += 1
                    if stats["best"] is None or attempt.score > stats["best"]:
                        stats["best"] = attempt.score
            if attempt.status in (
                AssessmentAttemptStatus.SUBMITTED,
                AssessmentAttemptStatus.COMPLETED,
            ) and attempt.assessment is not None:
                stats["completed"] += 1
            ts = attempt.created_at or attempt.started_at
            if ts is not None:
                if stats["last_activity"] is None or ts > stats["last_activity"]:
                    stats["last_activity"] = ts
            if attempt.student is not None:
                stats["full_name"] = attempt.student.full_name
                stats["email"] = attempt.student.email

        items: List[ClassStudentComparisonItem] = []
        for stats in student_stats.values():
            avg = None
            if stats["score_count"] > 0:
                avg = stats["score_sum"] / stats["score_count"]
            items.append(
                ClassStudentComparisonItem(
                    student_id=stats["student_id"],
                    full_name=stats["full_name"],
                    email=stats["email"],
                    total_attempts=stats["total_attempts"],
                    submitted_attempts=stats["submitted_attempts"],
                    average_score_percent=avg,
                    best_score_percent=stats["best"],
                    completed_assessment_count=stats["completed"],
                    last_activity_at=stats["last_activity"],
                    rank=None,
                )
            )
        return items

    async def _institution_summary(
        self,
        db: AsyncSession,
        student_ids: List[uuid.UUID],
        assessment_ids: List[uuid.UUID],
        institution_id: Optional[uuid.UUID],
    ) -> InstitutionAnalyticsSummary:
        institution_name = None
        if institution_id is not None:
            result = await db.execute(
                select(Institution.name).where(Institution.id == institution_id)
            )
            institution_name = result.scalar_one_or_none()

        total_students = len(student_ids)
        active_students = 0
        thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)

        active_ids: set[uuid.UUID] = set()
        if student_ids and assessment_ids:
            res = await db.execute(
                select(AssessmentAttempt.student_id).where(
                    and_(
                        AssessmentAttempt.student_id.in_(student_ids),
                        AssessmentAttempt.assessment_id.in_(assessment_ids),
                        AssessmentAttempt.created_at >= thirty_days_ago,
                    )
                )
            )
            active_ids = {r[0] for r in res.fetchall()}
        active_students = len(active_ids)

        total_attempts = 0
        submitted_attempts = 0
        score_sum = 0.0
        score_count = 0
        completed_count = 0

        if student_ids and assessment_ids:
            res = await db.execute(
                select(AssessmentAttempt).where(
                    and_(
                        AssessmentAttempt.student_id.in_(student_ids),
                        AssessmentAttempt.assessment_id.in_(assessment_ids),
                    )
                )
            )
            attempts = list(res.scalars().all())
            for attempt in attempts:
                total_attempts += 1
                if attempt.status == AssessmentAttemptStatus.SUBMITTED:
                    submitted_attempts += 1
                    if attempt.score is not None:
                        score_sum += attempt.score
                        score_count += 1
                if attempt.status in (
                    AssessmentAttemptStatus.SUBMITTED,
                    AssessmentAttemptStatus.COMPLETED,
                ):
                    completed_count += 1

        avg = None
        if score_count > 0:
            avg = score_sum / score_count

        completed_rate = None
        if total_attempts > 0:
            completed_rate = (completed_count / total_attempts) * 100

        return InstitutionAnalyticsSummary(
            institution_id=institution_id,
            institution_name=institution_name,
            total_students=total_students,
            active_students=active_students,
            total_assessments_created=len(assessment_ids),
            total_attempts=total_attempts,
            submitted_attempts=submitted_attempts,
            average_score_percent=avg,
            completion_rate_percent=completed_rate,
        )

    async def _institution_assessment_summaries(
        self,
        db: AsyncSession,
        student_ids: List[uuid.UUID],
        assessment_ids: List[uuid.UUID],
    ) -> List[AssessmentAnalyticsItem]:
        items: List[AssessmentAnalyticsItem] = []
        for aid in assessment_ids:
            result = await db.execute(
                select(Assessment).where(Assessment.id == aid)
            )
            assessment = result.scalar_one_or_none()
            if assessment is None:
                continue
            item = await self._assessment_analytics_item(
                db, assessment, student_ids
            )
            items.append(item)
        return items

    async def _institution_category_strengths(
        self,
        db: AsyncSession,
        student_ids: List[uuid.UUID],
        assessment_ids: List[uuid.UUID],
    ) -> List[StudentCategoryStrengthItem]:
        if not student_ids or not assessment_ids:
            return []
        result = await db.execute(
            select(AssessmentAttempt).where(
                and_(
                    AssessmentAttempt.student_id.in_(student_ids),
                    AssessmentAttempt.assessment_id.in_(assessment_ids),
                    AssessmentAttempt.status.in_(
                        [AssessmentAttemptStatus.SUBMITTED, AssessmentAttemptStatus.COMPLETED]
                    ),
                )
            ).options(
                selectinload(AssessmentAttempt.assessment).selectinload(
                    Assessment.questions
                ).selectinload(AssessmentQuestion.question).selectinload(
                    Question.category
                ),
            )
        )
        attempts = list(result.scalars().all())

        cat_stats: Dict[Optional[uuid.UUID], Dict[str, Any]] = {}
        total_answers = 0
        correct_answers = 0
        for attempt in attempts:
            if attempt.assessment is None:
                continue
            for link in (attempt.assessment.questions or []):
                question = link.question
                if question is None:
                    continue
                cat = question.category
                cat_key = cat.id if cat is not None else None
                stats = cat_stats.setdefault(
                    cat_key,
                    {
                        "category_id": cat_key,
                        "category_name": cat.name if cat else None,
                        "category_path": cat.path if cat else None,
                        "questions_attempted": 0,
                        "questions_answered": 0,
                        "questions_correct": 0,
                        "questions_incorrect": 0,
                    },
                )
                stats["questions_attempted"] += 1
                if attempt.responses and str(question.id) in attempt.responses:
                    stats["questions_answered"] += 1
                    resp = attempt.responses[str(question.id)]
                    total_answers += 1
                    if resp.get("is_correct"):
                        stats["questions_correct"] += 1
                        correct_answers += 1
                    else:
                        stats["questions_incorrect"] += 1
        items: List[StudentCategoryStrengthItem] = []
        for stats in cat_stats.values():
            answered = stats["questions_answered"]
            accuracy = None
            if answered > 0:
                accuracy = (stats["questions_correct"] / answered) * 100
            items.append(
                StudentCategoryStrengthItem(
                    category_id=stats["category_id"],
                    category_name=stats["category_name"],
                    category_path=stats["category_path"],
                    questions_attempted=stats["questions_attempted"],
                    questions_answered=stats["questions_answered"],
                    questions_correct=stats["questions_correct"],
                    questions_incorrect=stats["questions_incorrect"],
                    accuracy_percent=accuracy,
                )
            )
        return items


def get_teacher_analytics_service() -> TeacherAnalyticsService:
    """Dependency provider for TeacherAnalyticsService."""
    return TeacherAnalyticsService()
