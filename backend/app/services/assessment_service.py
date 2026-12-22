"""Assessment Service

Handles assessment creation, management, and attempt processing.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.question import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentStatus,
    AssessmentAttemptStatus,
    Question,
    QuestionType,
    QuestionVisibility,
)
from app.models.teacher_profile import TeacherProfile
from app.models.user import User, UserRole
from app.schemas.question import (
    AssessmentCreate,
    AssessmentUpdate,
    AssessmentListParams,
    QuestionAnswerSubmission,
    AssessmentAnswerSubmitRequest,
    AssessmentAnswerSubmitResponse,
    AssessmentSubmitRequest,
    AssessmentAttemptResultResponse,
    AssessmentAttemptResponse,
    AssessmentResponse,
    AssessmentListResponse,
    AssessmentAttemptStartResponse,
    AssessmentAttemptQuestionResponse,
    AttemptHistoryParams,
    StudentAttemptListParams,
    AttemptResultDetailResponse,
    AttemptQuestionResult,
)

if TYPE_CHECKING:
    pass


# ==================== Exception Classes ====================


class AssessmentPermissionError(Exception):
    """Raised when user lacks permission for an assessment operation."""
    pass


class AssessmentValidationError(Exception):
    """Raised when assessment data fails validation."""
    pass


# ==================== Service Class ====================


class AssessmentService:
    """Service for managing assessments and attempts."""

    # ==================== Teacher Profile Helpers ====================

    async def _get_teacher_profile(
        self, db: AsyncSession, teacher_id: uuid.UUID
    ) -> Optional[TeacherProfile]:
        """Get teacher profile by user ID."""
        result = await db.execute(
            select(TeacherProfile).where(TeacherProfile.user_id == teacher_id)
        )
        return result.scalar_one_or_none()

    async def _get_owner_info(
        self, db: AsyncSession, current_user: User, tp: Optional[TeacherProfile]
    ) -> Tuple[str, Optional[uuid.UUID]]:
        """Determine owner_type and owner_id for assessment creation."""
        if current_user.role == UserRole.ADMIN:
            return ("platform", None)
        elif current_user.role == UserRole.TEACHER and tp:
            return ("teacher", tp.id)
        elif current_user.role == UserRole.ADMIN:
            return ("platform", None)
        else:
            raise AssessmentPermissionError("User cannot create assessments")

    # ==================== Assessment CRUD ====================

    async def create_assessment(
        self,
        db: AsyncSession,
        data: AssessmentCreate,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> Assessment:
        """Create a new assessment."""
        if current_user.role == UserRole.STUDENT:
            raise AssessmentPermissionError("Students cannot create assessments")

        owner_type, owner_id = await self._get_owner_info(db, current_user, teacher_profile)

        if data.question_ids:
            result = await db.execute(
                select(Question).where(
                    Question.id.in_(data.question_ids),
                    Question.status == "approved",
                )
            )
            questions = result.scalars().all()
            if len(questions) != len(data.question_ids):
                raise AssessmentValidationError(
                    "Some question IDs are invalid or not approved"
                )

        assessment = Assessment(
            title=data.title,
            description=data.description,
            assessment_type=data.assessment_type,
            time_limit_seconds=data.time_limit_seconds,
            shuffle_questions=data.shuffle_questions,
            shuffle_options=data.shuffle_options,
            allow_negative_marking=data.allow_negative_marking,
            negative_marking_value=data.negative_marking_value,
            visibility=data.visibility,
            owner_type=owner_type,
            owner_id=owner_id,
            passing_score=data.passing_score,
            status=AssessmentStatus.DRAFT,
        )
        db.add(assessment)
        await db.flush()

        if data.question_ids:
            for order_index, question_id in enumerate(data.question_ids):
                link = AssessmentQuestion(
                    assessment_id=assessment.id,
                    question_id=question_id,
                    order_index=order_index,
                    points=1,
                )
                db.add(link)

            result = await db.execute(
                select(func.sum(Question.points)).where(
                    Question.id.in_(data.question_ids)
                )
            )
            max_score = result.scalar() or 0
            assessment.max_score = max_score

        await db.flush()
        await db.refresh(assessment)
        return assessment

    async def get_assessment(
        self,
        db: AsyncSession,
        assessment_id: uuid.UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
        include_questions: bool = False,
    ) -> Optional[Assessment]:
        """Get assessment by ID with permission check."""
        query = select(Assessment)
        if include_questions:
            query = query.options(
                selectinload(Assessment.questions).selectinload(AssessmentQuestion.question)
            )

        query = query.where(Assessment.id == assessment_id)
        result = await db.execute(query)
        assessment = result.scalar_one_or_none()

        if not assessment:
            return None

        if current_user.role == UserRole.STUDENT:
            if assessment.status not in (AssessmentStatus.ACTIVE, AssessmentStatus.DRAFT):
                if assessment.visibility == QuestionVisibility.TEACHER_PRIVATE:
                    if assessment.owner_type == "teacher" and teacher_profile:
                        pass
                    else:
                        return None
                elif assessment.visibility == QuestionVisibility.INSTITUTION_PRIVATE:
                    pass

        return assessment

    async def list_assessments(
        self,
        db: AsyncSession,
        params: AssessmentListParams,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> Tuple[List[Assessment], int]:
        """List assessments with filtering and pagination."""
        query = select(Assessment)

        if params.assessment_type:
            query = query.where(Assessment.assessment_type.in_(params.assessment_type))
        if params.status:
            query = query.where(Assessment.status.in_(params.status))
        if params.visibility:
            query = query.where(Assessment.visibility.in_(params.visibility))
        if params.owner_type:
            query = query.where(Assessment.owner_type == params.owner_type)
        if params.q:
            query = query.where(Assessment.title.ilike(f"%{params.q}%"))

        count_query = select(func.count()).select_from(query.subquery())
        count_result = await db.execute(count_query)
        total = count_result.scalar() or 0

        sort_map = {
            "created_at": Assessment.created_at,
            "updated_at": Assessment.updated_at,
            "title": Assessment.title,
            "attempt_count": Assessment.attempt_count,
            "average_score": Assessment.average_score,
        }
        sort_col = sort_map.get(params.sort_by, Assessment.created_at)
        if params.sort_order == "desc":
            sort_col = sort_col.desc()
        else:
            sort_col = sort_col.asc()

        query = query.order_by(sort_col)

        offset = (params.page - 1) * params.page_size
        query = query.offset(offset).limit(params.page_size)

        result = await db.execute(query)
        assessments = list(result.scalars().all())

        return assessments, total

    async def update_assessment(
        self,
        db: AsyncSession,
        assessment_id: uuid.UUID,
        data: AssessmentUpdate,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> Optional[Assessment]:
        """Update an assessment."""
        assessment = await self.get_assessment(db, assessment_id, current_user, teacher_profile)
        if not assessment:
            return None

        if not self._can_modify_assessment(assessment, current_user, teacher_profile):
            raise AssessmentPermissionError("Not authorized to update this assessment")

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(assessment, key, value)

        await db.flush()
        await db.refresh(assessment)
        return assessment

    async def publish_assessment(
        self,
        db: AsyncSession,
        assessment_id: uuid.UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> Optional[Assessment]:
        """Publish a draft assessment."""
        assessment = await self.get_assessment(db, assessment_id, current_user, teacher_profile)
        if not assessment:
            return None

        if not self._can_modify_assessment(assessment, current_user, teacher_profile):
            raise AssessmentPermissionError("Not authorized to publish this assessment")

        if assessment.status != AssessmentStatus.DRAFT:
            raise AssessmentValidationError("Only draft assessments can be published")

        assessment.status = AssessmentStatus.ACTIVE
        assessment.activated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(assessment)
        return assessment

    async def close_assessment(
        self,
        db: AsyncSession,
        assessment_id: uuid.UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> Optional[Assessment]:
        """Close a published assessment."""
        assessment = await self.get_assessment(db, assessment_id, current_user, teacher_profile)
        if not assessment:
            return None

        if not self._can_modify_assessment(assessment, current_user, teacher_profile):
            raise AssessmentPermissionError("Not authorized to close this assessment")

        if assessment.status == AssessmentStatus.DRAFT:
            raise AssessmentValidationError("Cannot close a draft assessment")

        assessment.status = AssessmentStatus.CLOSED
        assessment.closed_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(assessment)
        return assessment

    def _can_modify_assessment(
        self,
        assessment: Assessment,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> bool:
        """Check if user can modify an assessment."""
        if current_user.role == UserRole.ADMIN:
            return True
        if current_user.role == UserRole.TEACHER and teacher_profile:
            if assessment.owner_type == "teacher" and assessment.owner_id == teacher_profile.id:
                return True
            if (
                assessment.owner_type == "institution"
                and teacher_profile.institution_id is not None
                and assessment.owner_id == teacher_profile.institution_id
            ):
                return True
        return False

    # ==================== Attempt Management ====================

    async def start_attempt(
        self,
        db: AsyncSession,
        assessment_id: uuid.UUID,
        current_user: User,
    ) -> AssessmentAttempt:
        """Start a new assessment attempt."""
        tp = await self._get_teacher_profile(db, current_user.id)
        assessment = await self.get_assessment(db, assessment_id, current_user, tp)
        if not assessment:
            raise AssessmentValidationError("Assessment not found")

        if assessment.status != AssessmentStatus.ACTIVE:
            raise AssessmentValidationError("Assessment is not active")

        result = await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.assessment_id == assessment_id,
                AssessmentAttempt.student_id == current_user.id,
                AssessmentAttempt.status == AssessmentAttemptStatus.IN_PROGRESS,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise AssessmentValidationError("You already have an active attempt for this assessment")

        attempt = AssessmentAttempt(
            assessment_id=assessment_id,
            student_id=current_user.id,
            status=AssessmentAttemptStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc),
            time_spent_seconds=0,
        )
        db.add(attempt)
        await db.flush()
        await db.refresh(attempt)
        return attempt

    async def submit_answer(
        self,
        db: AsyncSession,
        data: AssessmentAnswerSubmitRequest,
        current_user: User,
    ) -> AssessmentAnswerSubmitResponse:
        """Submit an answer for a question in an ongoing attempt."""
        question_id = data.question_id

        result = await db.execute(
            select(Question).where(Question.id == question_id)
        )
        question = result.scalar_one_or_none()
        if not question:
            raise AssessmentValidationError("Question not found")

        result = await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.student_id == current_user.id,
                AssessmentAttempt.status == AssessmentAttemptStatus.IN_PROGRESS,
            ).options(
                selectinload(AssessmentAttempt.assessment),
            )
        )
        attempts = list(result.scalars().all())

        attempt = None
        for att in attempts:
            if not att.assessment:
                continue
            result = await db.execute(
                select(AssessmentQuestion).where(
                    AssessmentQuestion.assessment_id == att.assessment_id,
                    AssessmentQuestion.question_id == question_id,
                )
            )
            link = result.scalar_one_or_none()
            if link:
                attempt = att
                break

        if not attempt:
            raise AssessmentValidationError("No active attempt found for this question")

        if attempt.status != AssessmentAttemptStatus.IN_PROGRESS:
            raise AssessmentValidationError("Attempt is not in progress")

        result = await db.execute(
            select(Question).where(Question.id == question_id)
        )
        question = result.scalar_one_or_none()
        if not question:
            raise AssessmentValidationError("Question not found")

        result = await db.execute(
            select(AssessmentQuestion).where(
                AssessmentQuestion.assessment_id == attempt.assessment_id,
                AssessmentQuestion.question_id == question_id,
            )
        )
        link = result.scalar_one_or_none()
        if not link:
            raise AssessmentValidationError("Question not part of this assessment")

        answer_data = data.answer_data or {}
        grading_result = await self._grade_answer(db, question, answer_data, attempt)

        if attempt.responses is None:
            attempt.responses = {}

        safe_answer_data = {}
        for k, v in answer_data.items():
            if isinstance(v, list):
                safe_answer_data[k] = [str(item) if isinstance(item, uuid.UUID) else item for item in v]
            elif isinstance(v, uuid.UUID):
                safe_answer_data[k] = str(v)
            else:
                safe_answer_data[k] = v

        attempt.responses[str(question_id)] = {
            "answer_data": safe_answer_data,
            "is_correct": grading_result["is_correct"],
            "points_earned": grading_result["points_earned"],
            "time_spent_seconds": 0,
            "scoring_details": grading_result["scoring_details"],
        }

        if attempt.points_earned is None:
            attempt.points_earned = 0
        attempt.points_earned += grading_result["points_earned"]

        if attempt.max_score is None:
            attempt.max_score = link.points * 10

        await db.flush()

        return AssessmentAnswerSubmitResponse(
            question_id=question_id,
            is_correct=grading_result["is_correct"],
            score=grading_result["score"],
            points_earned=grading_result["points_earned"],
            scoring_details=grading_result["scoring_details"],
        )

    async def finalize_attempt(
        self,
        db: AsyncSession,
        attempt_id: uuid.UUID,
        current_user: User,
        action: str,
    ) -> AssessmentAttempt:
        """Finalize an attempt (submit or abandon)."""
        result = await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.id == attempt_id,
                AssessmentAttempt.student_id == current_user.id,
            ).options(
                selectinload(AssessmentAttempt.assessment),
                selectinload(AssessmentAttempt.assessment).selectinload(Assessment.questions),
            )
        )
        attempt = result.scalar_one_or_none()
        if not attempt:
            raise AssessmentValidationError("Attempt not found")

        if attempt.status != AssessmentAttemptStatus.IN_PROGRESS:
            raise AssessmentValidationError("Attempt is not in progress")

        assessment = attempt.assessment

        if action == "submit":
            attempt.status = AssessmentAttemptStatus.SUBMITTED
            attempt.submitted_at = datetime.now(timezone.utc)

            if attempt.responses:
                total_points = 0
                earned_points = 0
                for q_id_str, resp in attempt.responses.items():
                    result = await db.execute(
                        select(AssessmentQuestion).where(
                            AssessmentQuestion.assessment_id == assessment.id,
                            AssessmentQuestion.question_id == uuid.UUID(q_id_str),
                        )
                    )
                    link = result.scalar_one_or_none()
                    if link:
                        total_points += link.points
                        earned_points += resp.get("points_earned", 0)

                if total_points > 0:
                    attempt.score = (earned_points / total_points) * 100
                    attempt.points_earned = earned_points
                    attempt.max_score = total_points

                    if assessment.passing_score is not None:
                        attempt.passed = attempt.score >= assessment.passing_score

            await self._update_assessment_stats(db, assessment)

        elif action == "abandon":
            attempt.status = AssessmentAttemptStatus.ABANDONED
            attempt.submitted_at = datetime.now(timezone.utc)
        else:
            raise AssessmentValidationError(f"Unknown action: {action}")

        await db.flush()
        await db.refresh(attempt)
        return attempt

    async def get_attempt_result(
        self,
        db: AsyncSession,
        attempt_id: uuid.UUID,
        current_user: User,
    ) -> Optional[AssessmentAttemptResultResponse]:
        """Get attempt result."""
        result = await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.id == attempt_id,
                AssessmentAttempt.student_id == current_user.id,
            ).options(selectinload(AssessmentAttempt.assessment))
        )
        attempt = result.scalar_one_or_none()
        if not attempt:
            return None

        return AssessmentAttemptResultResponse(
            id=attempt.id,
            assessment_id=attempt.assessment_id,
            assessment_title=attempt.assessment.title if attempt.assessment else "",
            status=attempt.status.value,
            score=attempt.score,
            points_earned=attempt.points_earned,
            max_score=attempt.max_score,
            passed=attempt.passed,
            time_spent_seconds=attempt.time_spent_seconds,
            submitted_at=attempt.submitted_at,
            responses=attempt.responses,
        )

    async def get_student_attempts(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        assessment_id: Optional[uuid.UUID] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[AssessmentAttempt], int]:
        """Get attempts for a student."""
        query = select(AssessmentAttempt).where(AssessmentAttempt.student_id == student_id)

        if assessment_id:
            query = query.where(AssessmentAttempt.assessment_id == assessment_id)

        count_query = select(func.count()).select_from(query.subquery())
        count_result = await db.execute(count_query)
        total = count_result.scalar() or 0

        query = query.order_by(AssessmentAttempt.created_at.desc())
        query = query.offset(skip).limit(limit)

        result = await db.execute(query)
        attempts = list(result.scalars().all())

        return attempts, total

    async def get_attempt_question(
        self,
        db: AsyncSession,
        attempt_id: uuid.UUID,
        question_index: int,
        current_user: User,
    ) -> Optional["AssessmentAttemptQuestionResponse"]:
        """Get a specific question for an attempt with access check."""
        from app.schemas.question import AssessmentAttemptQuestionResponse, QuestionStudentResponse, QuestionOptionStudentResponse, CodingTestCaseStudentResponse

        result = await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.id == attempt_id,
                AssessmentAttempt.student_id == current_user.id,
            ).options(
                selectinload(AssessmentAttempt.assessment),
                selectinload(AssessmentAttempt.assessment).selectinload(Assessment.questions),
                selectinload(AssessmentAttempt.assessment).selectinload(Assessment.questions).selectinload(AssessmentQuestion.question).selectinload(Question.options),
                selectinload(AssessmentAttempt.assessment).selectinload(Assessment.questions).selectinload(AssessmentQuestion.question).selectinload(Question.test_cases),
            )
        )
        attempt = result.scalar_one_or_none()
        if not attempt:
            return None

        assessment = attempt.assessment
        if not assessment or not assessment.questions:
            return None

        if question_index < 0 or question_index >= len(assessment.questions):
            return None

        link = assessment.questions[question_index]
        question = link.question

        if not question:
            return None

        prev_response = None
        if attempt.responses and str(question.id) in attempt.responses:
            prev_response = attempt.responses[str(question.id)]

        # Build student-safe question response (no correct answers exposed)
        # For MCQ: include options without is_correct flag
        # For coding: include only sample test cases (no expected output)
        options = []
        if question.options:
            for opt in question.options:
                options.append(QuestionOptionStudentResponse(
                    id=opt.id,
                    text=opt.text,
                    sort_order=opt.sort_order,
                ))

        # For coding questions, include sample test cases only (student-safe)
        test_cases = []
        if question.test_cases:
            from app.models.question import TestCaseType
            for tc in question.test_cases:
                if tc.test_case_type == TestCaseType.SAMPLE:
                    test_cases.append(CodingTestCaseStudentResponse(
                        id=tc.id,
                        input_data=tc.input_data,
                        test_case_type=tc.test_case_type,
                        description=tc.description,
                    ))

        student_question = QuestionStudentResponse(
            id=question.id,
            title=question.title,
            stem=question.stem,
            explanation=question.explanation,
            question_type=question.question_type,
            difficulty=question.difficulty,
            category_id=question.category_id,
            estimated_time_seconds=question.estimated_time_seconds,
            points=question.points,
            is_important=question.is_important,
            options=options,
            test_cases=test_cases,
        )

        return AssessmentAttemptQuestionResponse(
            question_index=question_index,
            question=student_question,
            points=link.points,
            is_skippable=link.is_skippable,
            time_limit_seconds=assessment.time_limit_seconds,
        )

    async def _update_assessment_stats(
        self, db: AsyncSession, assessment: Assessment
    ) -> None:
        """Update assessment attempt_count and average_score."""
        result = await db.execute(
            select(func.count()).where(
                AssessmentAttempt.assessment_id == assessment.id,
                AssessmentAttempt.status == AssessmentAttemptStatus.SUBMITTED,
            )
        )
        attempt_count = result.scalar() or 0
        assessment.attempt_count = attempt_count

        if attempt_count > 0:
            result = await db.execute(
                select(func.avg(AssessmentAttempt.score)).where(
                    AssessmentAttempt.assessment_id == assessment.id,
                    AssessmentAttempt.status == AssessmentAttemptStatus.SUBMITTED,
                )
            )
            avg_score = result.scalar()
            assessment.average_score = avg_score or 0.0

        await db.flush()

    # ==================== Phase 4.7: Detailed Result Methods ====================

    async def get_attempt_detail(
        self,
        db: AsyncSession,
        attempt_id: uuid.UUID,
        current_user: User,
    ) -> Optional["AttemptResultDetailResponse"]:
        """Get detailed attempt result with question breakdown."""
        from app.schemas.question import AttemptResultDetailResponse, AttemptQuestionResult

        result = await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.id == attempt_id,
                AssessmentAttempt.student_id == current_user.id,
            ).options(
                selectinload(AssessmentAttempt.assessment),
                selectinload(AssessmentAttempt.assessment).selectinload(Assessment.questions),
            )
        )
        attempt = result.scalar_one_or_none()
        if not attempt:
            return None

        assessment = attempt.assessment
        question_results = []
        total_questions = 0
        answered_questions = 0
        correct_answers = 0
        incorrect_answers = 0

        if assessment and assessment.questions:
            total_questions = len(assessment.questions)

            for link in assessment.questions:
                question = link.question
                if not question:
                    continue

                q_result = AttemptQuestionResult(
                    question_id=question.id,
                    question_title=question.title,
                    question_type=question.question_type.value,
                    points=link.points,
                )

                if attempt.responses and str(question.id) in attempt.responses:
                    resp = attempt.responses[str(question.id)]
                    q_result.answer_data = resp.get("answer_data")
                    q_result.is_correct = resp.get("is_correct")
                    q_result.points_earned = resp.get("points_earned")
                    q_result.time_spent_seconds = resp.get("time_spent_seconds")
                    q_result.scoring_details = resp.get("scoring_details")
                    answered_questions += 1

                    if resp.get("is_correct"):
                        correct_answers += 1
                    else:
                        incorrect_answers += 1

                question_results.append(q_result)

        unanswered_questions = total_questions - answered_questions

        if answered_questions > 0:
            accuracy = (correct_answers / answered_questions) * 100
        else:
            accuracy = 0.0

        if attempt.max_score and attempt.max_score > 0:
            percentage = (attempt.points_earned or 0) / attempt.max_score * 100
        else:
            percentage = attempt.score

        evaluation_status = "completed" if attempt.status in (
            AssessmentAttemptStatus.SUBMITTED,
            AssessmentAttemptStatus.COMPLETED,
        ) else "pending"

        return AttemptResultDetailResponse(
            id=attempt.id,
            assessment_id=attempt.assessment_id,
            assessment_title=assessment.title if assessment else "",
            student_id=attempt.student_id,
            status=attempt.status.value,
            started_at=attempt.started_at,
            submitted_at=attempt.submitted_at,
            time_spent_seconds=attempt.time_spent_seconds,
            total_questions=total_questions,
            answered_questions=answered_questions,
            unanswered_questions=unanswered_questions,
            correct_answers=correct_answers,
            incorrect_answers=incorrect_answers,
            score=attempt.score,
            points_earned=attempt.points_earned,
            max_score=attempt.max_score,
            percentage=percentage,
            accuracy=accuracy,
            passed=attempt.passed,
            evaluation_status=evaluation_status,
            question_results=question_results,
            responses=attempt.responses,
        )

    async def get_student_attempt_history(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        params: "AttemptHistoryParams",
    ) -> Tuple[List["AssessmentAttempt"], int]:
        """Get attempt history for a student with filtering and pagination."""
        query = select(AssessmentAttempt).where(
            AssessmentAttempt.student_id == student_id
        )

        if params.assessment_id:
            query = query.where(AssessmentAttempt.assessment_id == params.assessment_id)

        if params.status:
            try:
                status_enum = AssessmentAttemptStatus(params.status)
                query = query.where(AssessmentAttempt.status == status_enum)
            except ValueError:
                pass

        if params.assessment_type:
            query = query.join(Assessment).where(
                Assessment.assessment_type == params.assessment_type
            )

        if params.from_date:
            query = query.where(AssessmentAttempt.started_at >= params.from_date)

        if params.to_date:
            query = query.where(AssessmentAttempt.started_at <= params.to_date)

        count_query = select(func.count()).select_from(query.subquery())
        count_result = await db.execute(count_query)
        total = count_result.scalar() or 0

        sort_map = {
            "created_at": AssessmentAttempt.created_at,
            "started_at": AssessmentAttempt.started_at,
            "score": AssessmentAttempt.score,
        }
        sort_col = sort_map.get(params.sort_by, AssessmentAttempt.created_at)
        if params.sort_order == "desc":
            sort_col = sort_col.desc()
        else:
            sort_col = sort_col.asc()

        query = query.order_by(sort_col)

        offset = (params.page - 1) * params.page_size
        query = query.offset(offset).limit(params.page_size)

        result = await db.execute(query)
        attempts = list(result.scalars().all())

        return attempts, total

    async def get_teacher_student_attempts(
        self,
        db: AsyncSession,
        student_id: uuid.UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
        params: "StudentAttemptListParams",
    ) -> Tuple[List["AssessmentAttempt"], int]:
        """Get attempts for a student (teacher/admin access)."""
        if current_user.role == UserRole.STUDENT:
            raise AssessmentPermissionError("Students cannot view other students' attempts")

        query = select(AssessmentAttempt).where(
            AssessmentAttempt.student_id == student_id
        )

        if current_user.role == UserRole.TEACHER and teacher_profile:
            query = query.join(Assessment).where(
                Assessment.owner_type == "teacher",
                Assessment.owner_id == teacher_profile.id,
            )

        if params.assessment_id:
            query = query.where(AssessmentAttempt.assessment_id == params.assessment_id)

        if params.status:
            try:
                status_enum = AssessmentAttemptStatus(params.status)
                query = query.where(AssessmentAttempt.status == status_enum)
            except ValueError:
                pass

        count_query = select(func.count()).select_from(query.subquery())
        count_result = await db.execute(count_query)
        total = count_result.scalar() or 0

        sort_map = {
            "created_at": AssessmentAttempt.created_at,
            "started_at": AssessmentAttempt.started_at,
            "score": AssessmentAttempt.score,
        }
        sort_col = sort_map.get(params.sort_by, AssessmentAttempt.created_at)
        if params.sort_order == "desc":
            sort_col = sort_col.desc()
        else:
            sort_col = sort_col.asc()

        query = query.order_by(sort_col)

        offset = (params.page - 1) * params.page_size
        query = query.offset(offset).limit(params.page_size)

        result = await db.execute(query)
        attempts = list(result.scalars().all())

        return attempts, total

    async def get_attempt_for_teacher(
        self,
        db: AsyncSession,
        attempt_id: uuid.UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> Optional["AttemptResultDetailResponse"]:
        """Get attempt detail for teacher/admin (with permission check)."""
        from app.schemas.question import AttemptResultDetailResponse, AttemptQuestionResult

        result = await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.id == attempt_id,
            ).options(
                selectinload(AssessmentAttempt.assessment),
                selectinload(AssessmentAttempt.assessment).selectinload(Assessment.questions),
                selectinload(AssessmentAttempt.student),
            )
        )
        attempt = result.scalar_one_or_none()
        if not attempt:
            return None

        if current_user.role == UserRole.TEACHER and teacher_profile:
            if attempt.assessment and attempt.assessment.owner_type == "teacher":
                if attempt.assessment.owner_id != teacher_profile.id:
                    return None

        return await self.get_attempt_detail(db, attempt_id, attempt.student)

    # ==================== Grading Methods (existing) ====================

    async def _grade_answer(
        self,
        db: AsyncSession,
        question: Question,
        answer_data: Dict[str, Any],
        attempt: AssessmentAttempt,
    ) -> Dict[str, Any]:
        """Grade a single answer against a question."""
        from app.schemas.question import QuestionAnswerSubmission

        try:
            submission = QuestionAnswerSubmission(**answer_data)
        except Exception:
            return {
                "is_correct": False,
                "score": 0.0,
                "points_earned": 0.0,
                "answer_id": None,
                "scoring_details": {"error": "Invalid answer format"},
            }

        is_correct = False
        score = 0.0
        points_earned = 0.0
        scoring_details = {}

        if question.question_type == QuestionType.MCQ_SINGLE:
            is_correct, score = self._grade_mcq(question, submission.selected_option_ids or [])
            scoring_details["method"] = "mcq"
            scoring_details["selected"] = submission.selected_option_ids
            scoring_details["correct_option_ids"] = question.correct_option_ids or []

        elif question.question_type == QuestionType.MCQ_MULTI:
            is_correct, score = self._grade_multiple_select(question, submission.selected_option_ids or [])
            scoring_details["method"] = "multiselect"
            scoring_details["selected"] = submission.selected_option_ids
            scoring_details["correct_option_ids"] = question.correct_option_ids or []

        elif question.question_type == QuestionType.CODING:
            is_correct, score, scoring_details = await self._grade_coding(
                db, question, submission, attempt
            )

        elif question.question_type == QuestionType.SHORT_ANSWER:
            is_correct, score = self._grade_short_answer(question, submission)
            scoring_details["method"] = "short_answer"
            if is_correct:
                scoring_details["matched"] = True

        elif question.question_type == QuestionType.TEXT:
            is_correct, score = self._grade_text(question, submission.text or "")
            scoring_details["method"] = "text"

        points_earned = question.points * score

        safe_scoring_details = {}
        for k, v in scoring_details.items():
            if isinstance(v, list):
                safe_scoring_details[k] = [str(item) if isinstance(item, uuid.UUID) else item for item in v]
            elif isinstance(v, uuid.UUID):
                safe_scoring_details[k] = str(v)
            else:
                safe_scoring_details[k] = v

        return {
            "is_correct": is_correct,
            "score": score,
            "points_earned": points_earned,
            "answer_id": None,
            "scoring_details": safe_scoring_details,
        }

    def _grade_mcq(
        self,
        question: Question,
        selected_ids: List[uuid.UUID],
    ) -> Tuple[bool, float]:
        """Grade MCQ: must select exactly the correct option(s)."""
        correct = set(question.correct_option_ids or [])
        selected = set(selected_ids)

        if not correct:
            return True, 1.0

        if selected == correct:
            return True, 1.0

        if selected.issubset(correct):
            ratio = len(selected) / len(correct) if correct else 0.0
            return False, ratio

        return False, 0.0

    def _grade_multiple_select(
        self,
        question: Question,
        selected_ids: List[uuid.UUID],
    ) -> Tuple[bool, float]:
        """Grade multi-select: partial credit for correct selections."""
        correct = set(question.correct_option_ids or [])
        selected = set(selected_ids)

        if not correct:
            return True, 1.0

        true_positives = len(selected & correct)
        false_positives = len(selected - correct)
        false_negatives = len(correct - selected)

        total_relevant = max(len(correct), len(selected), 1)
        score = true_positives / total_relevant

        is_correct = selected == correct
        return is_correct, max(score, 0.0)

    async def _grade_coding(
        self,
        db: AsyncSession,
        question: Question,
        submission: "QuestionAnswerSubmission",
        attempt: AssessmentAttempt,
    ) -> Tuple[bool, float, Dict[str, Any]]:
        """Grade coding question."""
        scoring_details = {"method": "coding", "deferred": True}

        if not submission.code or not submission.language:
            return False, 0.0, scoring_details

        if question.coding_problem and question.coding_problem.test_cases:
            return False, 0.5, {
                "method": "coding",
                "submitted": True,
                "language": submission.language,
                "deferred": True,
                "note": "Coding answer submitted; final grading by coding engine",
            }

        return False, 0.0, scoring_details

    def _grade_short_answer(
        self,
        question: Question,
        submission: "QuestionAnswerSubmission",
    ) -> Tuple[bool, float]:
        """Grade short answer: exact or normalized match."""
        if not submission.text:
            return False, 0.0

        correct_text = question.short_answer_text

        if not correct_text:
            return True, 1.0

        student = submission.text.strip().lower()
        correct = correct_text.strip().lower()

        if student == correct:
            return True, 1.0

        if student in correct or correct in student:
            return False, 0.75

        return False, 0.0

    def _grade_text(
        self,
        question: Question,
        text: str,
    ) -> Tuple[bool, float]:
        """Grade text question (usually manually reviewed)."""
        return True, 0.0

        # ==================== Dependency ====================


def get_assessment_service() -> AssessmentService:
    """Dependency provider for AssessmentService."""
    return AssessmentService()


class AssessmentServiceHelpers:
    """Helper methods used by API layer that need service instance."""

    @staticmethod
    def build_attempt_history_response(
        attempts: List[AssessmentAttempt],
        total: int,
        page: int,
        page_size: int,
    ) -> "AttemptHistoryListResponse":
        from app.schemas.question import AttemptHistoryResponse, AttemptHistoryListResponse

        items = []
        for att in attempts:
            assessment = att.assessment
            items.append(
                AttemptHistoryResponse(
                    id=att.id,
                    assessment_id=att.assessment_id,
                    assessment_title=assessment.title if assessment else "",
                    assessment_type=assessment.assessment_type.value if assessment and hasattr(assessment.assessment_type, 'value') else '',
                    status=att.status.value if hasattr(att.status, 'value') else str(att.status),
                    score=att.score,
                    points_earned=att.points_earned,
                    max_score=att.max_score,
                    percentage=(att.score if att.score is not None else ((att.points_earned or 0) / att.max_score * 100 if att.max_score else None)),
                    passed=att.passed,
                    time_spent_seconds=att.time_spent_seconds,
                    started_at=att.started_at,
                    submitted_at=att.submitted_at,
                    total_questions=len(assessment.questions) if assessment and assessment.questions else 0,
                    answered_questions=sum(1 for q in (assessment.questions or []) if str(q.question_id) in (att.responses or {})) if assessment and assessment.questions else 0,
                )
            )

        return AttemptHistoryListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
        )


AssessmentService.build_attempt_history_response = AssessmentServiceHelpers.build_attempt_history_response



class AssessmentServiceHelpers:
    """Helper methods used by API layer that need service instance."""

    @staticmethod
    def build_attempt_history_response(
        attempts: List[AssessmentAttempt],
        total: int,
        page: int,
        page_size: int,
    ) -> "AttemptHistoryListResponse":
        from app.schemas.question import AttemptHistoryResponse, AttemptHistoryListResponse

        items = []
        for att in attempts:
            assessment = att.assessment
            items.append(
                AttemptHistoryResponse(
                    id=att.id,
                    assessment_id=att.assessment_id,
                    assessment_title=assessment.title if assessment else "",
                    assessment_type=assessment.assessment_type.value if assessment and hasattr(assessment.assessment_type, 'value') else '',
                    status=att.status.value if hasattr(att.status, 'value') else str(att.status),
                    score=att.score,
                    points_earned=att.points_earned,
                    max_score=att.max_score,
                    percentage=(att.score if att.score is not None else ((att.points_earned or 0) / att.max_score * 100 if att.max_score else None)),
                    passed=att.passed,
                    time_spent_seconds=att.time_spent_seconds,
                    started_at=att.started_at,
                    submitted_at=att.submitted_at,
                    total_questions=len(assessment.questions) if assessment and assessment.questions else 0,
                    answered_questions=sum(1 for q in (assessment.questions or []) if str(q.question_id) in (att.responses or {})) if assessment and assessment.questions else 0,
                )
            )

        return AttemptHistoryListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
        )
