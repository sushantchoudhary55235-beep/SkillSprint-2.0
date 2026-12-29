"""
Coding Practice Service

Handles coding question submission, evaluation, and integration with practice tracking.
"""

import enum
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select, update, func, and_, or_, desc, asc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from app.models.question import (
    Question,
    QuestionType,
    QuestionStatus,
    QuestionVisibility,
    CodingTestCase,
    TestCaseType,
    PracticeSession,
    PracticeAttempt,
    PracticeAnswer,
    PracticeSessionStatus,
    PracticeAttemptStatus,
    CodeSubmission,
    CodeSubmissionStatus,
)
from app.models.user import User, UserRole
from app.models.teacher_profile import TeacherProfile
from app.core.config import settings
from app.schemas.question import (
    CodeSubmissionCreate,
    CodeSubmissionTestResult,
    CodeSubmissionResponse,
    CodeSubmissionListResponse,
    CodeExecutionResult,
    CodingQuestionDetailResponse,
)
from app.services.code_execution import (
    CodeExecutionProvider,
    TestCaseInput,
    ExecutionResult,
    ExecutionStatus,
    get_execution_provider,
    SupportedLanguage,
)

logger = logging.getLogger(__name__)


class CodingPracticeError(Exception):
    """Base exception for coding practice errors."""
    pass


class CodingPermissionError(CodingPracticeError):
    """Raised when user lacks permission for coding practice operation."""
    pass


class CodingValidationError(CodingPracticeError):
    """Raised when coding practice data validation fails."""
    pass


class CodingExecutionUnavailable(CodingPracticeError):
    """Raised when no approved isolated execution environment is available."""
    pass


class CodingPracticeService:
    """Service for coding practice operations."""

    # Maximum source code size (100KB)
    MAX_SOURCE_CODE_SIZE = 100 * 1024

    # Supported languages (map to execution provider)
    SUPPORTED_LANGUAGES = {
        SupportedLanguage.PYTHON: SupportedLanguage.PYTHON,
        SupportedLanguage.JAVASCRIPT: SupportedLanguage.JAVASCRIPT,
        SupportedLanguage.JAVA: SupportedLanguage.JAVA,
        SupportedLanguage.CPP: SupportedLanguage.CPP,
        SupportedLanguage.GO: SupportedLanguage.GO,
        SupportedLanguage.RUST: SupportedLanguage.RUST,
        SupportedLanguage.CSHARP: SupportedLanguage.CSHARP,
    }

    def __init__(
        self,
        execution_provider: Optional[CodeExecutionProvider] = None,
        provider_type: str = "local",
        provider_config: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize coding practice service.

        Args:
            execution_provider: Pre-configured execution provider (optional)
            provider_type: Type of provider to create if not provided ("local", "container", "external")
            provider_config: Configuration for the provider
        """
        if execution_provider:
            self.execution_provider = execution_provider
        else:
            config = provider_config or {}
            self.execution_provider = get_execution_provider(provider_type, **config)

    # ==================== Language Support ====================

    def get_supported_languages(self) -> List[SupportedLanguage]:
        """Get list of supported languages."""
        return list(self.SUPPORTED_LANGUAGES.keys())

    def validate_language(self, language: SupportedLanguage) -> SupportedLanguage:
        """Validate and map language to execution provider language."""
        if language not in self.SUPPORTED_LANGUAGES:
            raise CodingValidationError(f"Language {language.value} is not supported")
        return self.SUPPORTED_LANGUAGES[language]

    def _require_execution_available(self) -> None:
        """Allow host execution only in explicitly non-production environments.

        This repository does not implement or validate a production sandbox.
        In particular, container and remote providers are not treated as safe
        merely because they have timeouts or are named as sandbox providers.
        """
        environment = settings.APP_ENV.strip().lower()
        if environment not in {"development", "dev", "test", "testing"}:
            raise CodingExecutionUnavailable(
                "Code execution is unavailable: no verified isolated sandbox is configured"
            )

    # ==================== Question Access ====================

    async def _get_coding_question_for_student(
        self,
        db: AsyncSession,
        question_id: UUID,
    ) -> Optional[Question]:
        """Get coding question for student (only SAMPLE test cases)."""
        if not isinstance(question_id, UUID):
            question_id = UUID(str(question_id))

        query = select(Question).where(
            and_(
                Question.id == question_id,
                Question.question_type == QuestionType.CODING,
                Question.status == QuestionStatus.APPROVED,
            )
        ).options(
            selectinload(Question.category),
            selectinload(Question.test_cases.and_(
                CodingTestCase.test_case_type == TestCaseType.SAMPLE
            )),
        )

        result = await db.execute(query)
        return result.scalar_one_or_none()

    async def _get_coding_question_for_evaluation(
        self,
        db: AsyncSession,
        question_id: UUID,
    ) -> Optional[Question]:
        """Get coding question for evaluation (all test cases)."""
        if not isinstance(question_id, UUID):
            question_id = UUID(str(question_id))

        query = select(Question).where(
            and_(
                Question.id == question_id,
                Question.question_type == QuestionType.CODING,
                Question.status == QuestionStatus.APPROVED,
            )
        ).options(
            selectinload(Question.category),
            selectinload(Question.test_cases),
        )

        result = await db.execute(query)
        return result.scalar_one_or_none()

    def _validate_student_access(
        self,
        question: Question,
        current_user: User,
        student_profile: Optional["StudentProfile"] = None,
    ) -> bool:
        """Validate student can access this question."""
        if current_user.role != UserRole.STUDENT:
            return False

        # Check visibility
        if question.visibility == QuestionVisibility.PLATFORM:
            return True

        if question.visibility == QuestionVisibility.INSTITUTION:
            if student_profile and student_profile.institution_id:
                if question.owner_type == "institution" and question.owner_id == student_profile.institution_id:
                    return True
                # Check teacher-owned with institution visibility
                # This would require a join - simplified for now
                return True

        return False

    # ==================== Submission Handling ====================

    def _validate_submission(self, submission_data: CodeSubmissionCreate):
        """Validate submission data."""
        if not submission_data.source_code or not submission_data.source_code.strip():
            raise CodingValidationError("Source code cannot be empty")

        if len(submission_data.source_code) > self.MAX_SOURCE_CODE_SIZE:
            raise CodingValidationError(f"Source code exceeds maximum size of {self.MAX_SOURCE_CODE_SIZE} bytes")

        # Validate language
        try:
            lang = SupportedLanguage(submission_data.language)
            self.validate_language(lang)
        except ValueError:
            raise CodingValidationError(f"Unsupported language: {submission_data.language}")

    def _build_test_case_inputs(self, question: Question) -> List[TestCaseInput]:
        """Build test case inputs from question's test cases."""
        test_cases = []
        for tc in sorted(question.test_cases, key=lambda x: x.sort_order):
            test_cases.append(TestCaseInput(
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                time_limit_ms=tc.time_limit_ms or 2000,
                memory_limit_mb=tc.memory_limit_mb or 256,
                weight=tc.weight or 1,
            ))
        return test_cases

    def _build_sample_test_case_inputs(self, question: Question) -> List[TestCaseInput]:
        """Build only SAMPLE test case inputs."""
        test_cases = []
        for tc in sorted(question.test_cases, key=lambda x: x.sort_order):
            if tc.test_case_type == TestCaseType.SAMPLE:
                test_cases.append(TestCaseInput(
                    input_data=tc.input_data,
                    expected_output=tc.expected_output,
                    time_limit_ms=tc.time_limit_ms or 2000,
                    memory_limit_mb=tc.memory_limit_mb or 256,
                    weight=tc.weight or 1,
                ))
        return test_cases

    async def create_submission(
        self,
        db: AsyncSession,
        submission_data: CodeSubmissionCreate,
        current_user: User,
        student_id: UUID,
    ) -> CodeSubmission:
        """
        Create a new code submission.

        This creates the submission record with PENDING status.
        Actual execution happens via execute_submission.
        """
        # Validate user is student
        if current_user.role != UserRole.STUDENT:
            raise CodingPermissionError("Only students can submit code")

        # Validate student_id matches current user
        if str(current_user.id) != str(student_id):
            raise CodingPermissionError("Cannot submit on behalf of another student")

        # Validate submission
        self._validate_submission(submission_data)

        # Get question for evaluation (with all test cases)
        question = await self._get_coding_question_for_evaluation(db, submission_data.question_id)
        if not question:
            raise CodingValidationError("Coding question not found or not approved")

        # Validate student has access to this question
        from app.models.student_profile import StudentProfile
        result = await db.execute(
            select(StudentProfile).where(StudentProfile.user_id == student_id)
        )
        student_profile = result.scalar_one_or_none()

        if not self._validate_student_access(question, current_user, student_profile):
            raise CodingPermissionError("You don't have access to this question")

        # Validate session/attempt if provided
        session_id = submission_data.session_id
        attempt_id = submission_data.attempt_id

        if session_id:
            session = await db.execute(
                select(PracticeSession).where(
                    and_(
                        PracticeSession.id == session_id,
                        PracticeSession.student_id == student_id,
                    )
                )
            )
            session_obj = session.scalar_one_or_none()
            if not session_obj:
                raise CodingValidationError("Practice session not found")
            if session_obj.status != PracticeSessionStatus.IN_PROGRESS:
                raise CodingValidationError("Practice session is not in progress")

        if attempt_id:
            attempt = await db.execute(
                select(PracticeAttempt).where(
                    and_(
                        PracticeAttempt.id == attempt_id,
                        PracticeAttempt.session_id == session_id,
                        PracticeAttempt.question_id == submission_data.question_id,
                    )
                )
            )
            attempt_obj = attempt.scalar_one_or_none()
            if not attempt_obj:
                raise CodingValidationError("Practice attempt not found")

        # Create submission record
        submission = CodeSubmission(
            student_id=student_id,
            question_id=submission_data.question_id,
            question_version=question.version,
            session_id=session_id,
            attempt_id=attempt_id,
            language=submission_data.language,
            source_code=submission_data.source_code,
            status=CodeSubmissionStatus.PENDING,
        )

        db.add(submission)
        await db.commit()
        await db.refresh(submission)

        logger.info(f"Created code submission {submission.id} for student {student_id}, question {question.id}")
        return submission

    async def execute_submission(
        self,
        db: AsyncSession,
        submission_id: UUID,
        current_user: User,
    ) -> CodeSubmission:
        """
        Execute a pending submission against all test cases.

        This runs the code and updates the submission with results.
        """
        # Resolve and authorize before claiming the submission. Students may
        # execute only their own submissions; teacher/admin access follows the
        # existing submission retrieval policy.
        submission = await db.execute(
            select(CodeSubmission).where(CodeSubmission.id == submission_id)
        )
        submission = submission.scalar_one_or_none()

        if not submission:
            raise CodingValidationError("Submission not found")

        question = await self._get_coding_question_for_evaluation(db, submission.question_id)
        if not question:
            raise CodingValidationError("Question not found")

        if current_user.role == UserRole.STUDENT:
            if submission.student_id != current_user.id:
                raise CodingPermissionError("Cannot execute another student's submission")
        elif current_user.role == UserRole.TEACHER:
            profile_result = await db.execute(
                select(TeacherProfile).where(TeacherProfile.user_id == current_user.id)
            )
            teacher_profile = profile_result.scalar_one_or_none()
            if (
                teacher_profile is None
                or question.owner_type != "teacher"
                or question.owner_id != teacher_profile.id
            ):
                raise CodingPermissionError("Teacher may execute submissions only for owned questions")
        elif current_user.role != UserRole.ADMIN:
            raise CodingPermissionError("Role is not allowed to execute submissions")

        if submission.status != CodeSubmissionStatus.PENDING:
            raise CodingValidationError(f"Submission is not in PENDING status (current: {submission.status})")

        # Validate before claiming the row, so invalid questions cannot leave
        # a submission stuck in RUNNING.
        test_cases = self._build_test_case_inputs(question)
        exec_language = self.validate_language(SupportedLanguage(submission.language))

        # No provider in this repository has a verified production isolation
        # contract. Timeouts alone are not a sandbox, so deny execution unless
        # this is an explicit local development/test environment.
        self._require_execution_available()

        # Atomically claim the row so concurrent requests cannot both run the
        # same untrusted source code. The status predicate is the concurrency
        # guard, while the preceding ownership check governs authorization.
        claim = await db.execute(
            update(CodeSubmission)
            .where(
                CodeSubmission.id == submission_id,
                CodeSubmission.status == CodeSubmissionStatus.PENDING,
            )
            .values(
                status=CodeSubmissionStatus.RUNNING,
                started_at=datetime.now(timezone.utc),
            )
        )
        if claim.rowcount != 1:
            await db.rollback()
            raise CodingValidationError("Submission is already being executed")
        await db.commit()
        submission = await db.get(CodeSubmission, submission_id)
        if submission is None:
            raise CodingValidationError("Submission not found")

        try:
            # Execute code
            execution_result = await self.execution_provider.execute(
                source_code=submission.source_code,
                language=exec_language,
                test_cases=test_cases,
                submission_id=str(submission.id),
            )

            # Finalize only the row still owned by this RUNNING claim. Updating
            # the submission and its attempt in one transaction makes retries
            # and stale workers unable to apply results twice.
            final_status = self._map_execution_status(execution_result.status)
            points_earned = execution_result.score * question.points
            completed_at = datetime.now(timezone.utc)
            finalized = await db.execute(
                update(CodeSubmission)
                .where(
                    CodeSubmission.id == submission.id,
                    CodeSubmission.status == CodeSubmissionStatus.RUNNING,
                )
                .values(
                    status=final_status,
                    test_results=self._serialize_test_results(execution_result.test_results),
                    passed_count=execution_result.passed_count,
                    total_count=execution_result.total_count,
                    score=execution_result.score,
                    points_earned=points_earned,
                    execution_time_ms=execution_result.total_execution_time_ms,
                    max_memory_mb=execution_result.max_memory_mb,
                    error_message=execution_result.error_message,
                    error_trace=execution_result.error_trace,
                    completed_at=completed_at,
                )
            )
            if finalized.rowcount != 1:
                raise CodingValidationError("Submission execution was already finalized")

            # If linked to practice attempt, update attempt
            if submission.attempt_id:
                attempt = await db.execute(
                    select(PracticeAttempt).where(PracticeAttempt.id == submission.attempt_id)
                )
                attempt = attempt.scalar_one_or_none()
                if attempt:
                    if final_status == CodeSubmissionStatus.COMPLETED:
                        if execution_result.is_successful:
                            attempt.status = PracticeAttemptStatus.CORRECT
                        elif execution_result.score > 0:
                            attempt.status = PracticeAttemptStatus.PARTIAL
                        else:
                            attempt.status = PracticeAttemptStatus.INCORRECT
                        attempt.points_earned = points_earned
                    else:
                        attempt.status = PracticeAttemptStatus.INCORRECT
                        attempt.points_earned = 0.0
                    attempt.time_spent_seconds = execution_result.total_execution_time_ms // 1000
                    attempt.submitted_at = completed_at

            try:
                from app.services.gamification_service import get_gamification_service

                gs = get_gamification_service()
                if final_status == CodeSubmissionStatus.COMPLETED:
                    ratio = execution_result.score or 0.0
                    xp = max(1, int(round(ratio * 10)))
                    await gs.award_activity_xp(
                        db,
                        submission.student_id,
                        xp,
                        event_type="code_submission",
                        event_key=f"code_submission:{submission.id}",
                        description=f"Coding submission scored {int(ratio * 100)}%",
                        source_type="coding",
                        source_id=submission.id,
                        commit=False,
                    )
                await gs.record_activity(db, submission.student_id, commit=False)
                await gs.evaluate_achievements(db, submission.student_id, commit=False)
            except Exception:
                logger.exception("Gamification integration failed for submission %s", submission.id)

            await db.commit()
            await db.refresh(submission)

            logger.info(f"Executed submission {submission.id}: {submission.status.value}, score={submission.score}")
            return submission

        except Exception as e:
            logger.error(f"Execution failed for submission {submission.id}: {e}")
            await db.rollback()
            failed_at = datetime.now(timezone.utc)
            failure_recorded = await db.execute(
                update(CodeSubmission)
                .where(
                    CodeSubmission.id == submission.id,
                    CodeSubmission.status == CodeSubmissionStatus.RUNNING,
                )
                .values(
                    status=CodeSubmissionStatus.RUNTIME_ERROR,
                    error_message=str(e),
                    completed_at=failed_at,
                )
            )
            if failure_recorded.rowcount == 1 and submission.attempt_id:
                attempt = await db.execute(
                    select(PracticeAttempt).where(PracticeAttempt.id == submission.attempt_id)
                )
                attempt = attempt.scalar_one_or_none()
                if attempt:
                    attempt.status = PracticeAttemptStatus.INCORRECT
                    attempt.points_earned = 0.0
                    attempt.submitted_at = failed_at
            await db.commit()
            raise

    def _map_execution_status(self, exec_status: ExecutionStatus) -> CodeSubmissionStatus:
        """Map execution status to submission status."""
        mapping = {
            ExecutionStatus.COMPLETED: CodeSubmissionStatus.COMPLETED,
            ExecutionStatus.TIMEOUT: CodeSubmissionStatus.TIME_LIMIT_EXCEEDED,
            ExecutionStatus.MEMORY_LIMIT_EXCEEDED: CodeSubmissionStatus.MEMORY_LIMIT_EXCEEDED,
            ExecutionStatus.RUNTIME_ERROR: CodeSubmissionStatus.RUNTIME_ERROR,
            ExecutionStatus.COMPILATION_ERROR: CodeSubmissionStatus.COMPILATION_ERROR,
            ExecutionStatus.INTERNAL_ERROR: CodeSubmissionStatus.RUNTIME_ERROR,
            ExecutionStatus.PENDING: CodeSubmissionStatus.PENDING,
            ExecutionStatus.RUNNING: CodeSubmissionStatus.RUNNING,
        }
        return mapping.get(exec_status, CodeSubmissionStatus.RUNTIME_ERROR)

    def _serialize_test_results(self, test_results: List) -> List[Dict[str, Any]]:
        """Serialize test results for JSON storage."""
        return [
            {
                "test_case_index": r.test_case_index,
                "passed": r.passed,
                "input_data": r.input_data,
                "expected_output": r.expected_output,
                "actual_output": r.actual_output,
                "execution_time_ms": r.execution_time_ms,
                "memory_used_mb": r.memory_used_mb,
                "status": r.status.value,
                "error_message": r.error_message,
                "error_trace": r.error_trace,
            }
            for r in test_results
        ]

    def _deserialize_test_results(self, data: List[Dict[str, Any]]) -> List[CodeSubmissionTestResult]:
        """Deserialize test results from JSON storage."""
        return [
            CodeSubmissionTestResult(
                test_case_index=r.get("test_case_index", 0),
                passed=r.get("passed", False),
                input_data=r.get("input_data", ""),
                expected_output=r.get("expected_output", ""),
                actual_output=r.get("actual_output", ""),
                execution_time_ms=r.get("execution_time_ms"),
                memory_used_mb=r.get("memory_used_mb"),
                status=r.get("status", "completed"),
                error_message=r.get("error_message"),
                error_trace=r.get("error_trace"),
            )
            for r in data
        ] if data else []

    # ==================== Submission Retrieval ====================

    async def get_submission(
        self,
        db: AsyncSession,
        submission_id: UUID,
        current_user: User,
        include_hidden: bool = False,
    ) -> Optional[CodeSubmission]:
        """Get submission by ID with access control."""
        query = select(CodeSubmission).where(CodeSubmission.id == submission_id)
        result = await db.execute(query)
        submission = result.scalar_one_or_none()

        if not submission:
            return None

        # Access control: students can see own submissions; teachers can see
        # submissions only for questions owned by their profile; admins can
        # access all submissions.
        if current_user.role == UserRole.STUDENT:
            if submission.student_id != current_user.id:
                return None
        elif current_user.role == UserRole.TEACHER:
            question_result = await db.execute(
                select(Question).where(Question.id == submission.question_id)
            )
            question = question_result.scalar_one_or_none()
            profile_result = await db.execute(
                select(TeacherProfile).where(TeacherProfile.user_id == current_user.id)
            )
            teacher_profile = profile_result.scalar_one_or_none()
            if (
                question is None
                or teacher_profile is None
                or question.owner_type != "teacher"
                or question.owner_id != teacher_profile.id
            ):
                return None
        elif current_user.role == UserRole.ADMIN:
            pass
        else:
            return None

        return submission

    async def get_submission_response(
        self,
        db: AsyncSession,
        submission_id: UUID,
        current_user: User,
    ) -> Optional[CodeSubmissionResponse]:
        """Get submission as response schema with test results."""
        submission = await self.get_submission(db, submission_id, current_user)
        if not submission:
            return None

        return CodeSubmissionResponse(
            id=submission.id,
            student_id=submission.student_id,
            question_id=submission.question_id,
            question_version=submission.question_version,
            session_id=submission.session_id,
            attempt_id=submission.attempt_id,
            language=submission.language,
            source_code=submission.source_code,
            status=submission.status,
            test_results=self._deserialize_test_results(submission.test_results or []),
            passed_count=submission.passed_count,
            total_count=submission.total_count,
            score=submission.score,
            points_earned=submission.points_earned,
            execution_time_ms=submission.execution_time_ms,
            max_memory_mb=submission.max_memory_mb,
            error_message=submission.error_message,
            error_trace=submission.error_trace,
            created_at=submission.created_at,
            started_at=submission.started_at,
            completed_at=submission.completed_at,
        )

    async def list_submissions(
        self,
        db: AsyncSession,
        current_user: User,
        student_id: Optional[UUID] = None,
        question_id: Optional[UUID] = None,
        session_id: Optional[UUID] = None,
        status: Optional[CodeSubmissionStatus] = None,
        language: Optional[SupportedLanguage] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[CodeSubmissionListResponse], int]:
        """List submissions with filters and pagination."""
        # Students can only see their own submissions
        if current_user.role == UserRole.STUDENT:
            student_id = current_user.id

        query = select(CodeSubmission)

        if student_id:
            query = query.where(CodeSubmission.student_id == student_id)

        if question_id:
            query = query.where(CodeSubmission.question_id == question_id)

        if session_id:
            query = query.where(CodeSubmission.session_id == session_id)

        if status:
            query = query.where(CodeSubmission.status == status)

        if language:
            query = query.where(CodeSubmission.language == language)

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar()

        # Apply pagination
        query = query.order_by(desc(CodeSubmission.created_at))
        query = query.offset(skip).limit(limit)

        result = await db.execute(query)
        submissions = result.scalars().all()

        responses = [
            CodeSubmissionListResponse(
                id=s.id,
                question_id=s.question_id,
                question_title=s.question.title if s.question else "",
                language=s.language,
                status=s.status,
                score=s.score,
                points_earned=s.points_earned,
                execution_time_ms=s.execution_time_ms,
                created_at=s.created_at,
            )
            for s in submissions
        ]

        return responses, total

    # ==================== Coding Question Detail ====================

    async def get_coding_question_detail(
        self,
        db: AsyncSession,
        question_id: UUID,
        current_user: User,
    ) -> Optional[CodingQuestionDetailResponse]:
        """Get coding question detail for student (sample test cases only)."""
        question = await self._get_coding_question_for_student(db, question_id)
        if not question:
            return None

        # Validate student access
        if current_user.role == UserRole.STUDENT:
            from app.models.student_profile import StudentProfile
            result = await db.execute(
                select(StudentProfile).where(StudentProfile.user_id == current_user.id)
            )
            student_profile = result.scalar_one_or_none()
            if not self._validate_student_access(question, current_user, student_profile):
                return None

        # Get sample test cases
        sample_test_cases = [
            {
                "id": str(tc.id),
                "input_data": tc.input_data,
                "test_case_type": tc.test_case_type.value if tc.test_case_type else "sample",
                "description": tc.description,
                "sort_order": tc.sort_order,
            }
            for tc in sorted(question.test_cases, key=lambda x: x.sort_order)
            if tc.test_case_type == TestCaseType.SAMPLE
        ]

        return CodingQuestionDetailResponse(
            id=question.id,
            title=question.title,
            stem=question.stem,
            explanation=question.explanation,
            question_type=question.question_type,
            difficulty=question.difficulty,
            category_id=question.category_id,
            category_name=question.category.name if question.category else None,
            estimated_time_seconds=question.estimated_time_seconds,
            points=question.points,
            sample_test_cases=sample_test_cases,
            languages=self.get_supported_languages(),
        )

    # ==================== Execution Result (for async polling) ====================

    async def get_execution_result(
        self,
        db: AsyncSession,
        submission_id: UUID,
        current_user: User,
    ) -> Optional[CodeExecutionResult]:
        """Get execution result for polling."""
        submission = await self.get_submission(db, submission_id, current_user)
        if not submission:
            return None

        return CodeExecutionResult(
            submission_id=submission.id,
            status=submission.status,
            test_results=self._deserialize_test_results(submission.test_results or []),
            passed_count=submission.passed_count,
            total_count=submission.total_count,
            score=submission.score,
            execution_time_ms=submission.execution_time_ms,
            memory_used_mb=submission.max_memory_mb,
            error_message=submission.error_message,
            error_trace=submission.error_trace,
        )

    # ==================== Submission Statistics ====================

    async def get_student_submission_stats(
        self,
        db: AsyncSession,
        student_id: UUID,
    ) -> Dict[str, Any]:
        """Get submission statistics for a student."""
        # Total submissions
        total_result = await db.execute(
            select(func.count()).select_from(CodeSubmission).where(CodeSubmission.student_id == student_id)
        )
        total = total_result.scalar()

        # Completed submissions
        completed_result = await db.execute(
            select(func.count()).select_from(CodeSubmission).where(
                and_(
                    CodeSubmission.student_id == student_id,
                    CodeSubmission.status == CodeSubmissionStatus.COMPLETED,
                )
            )
        )
        completed = completed_result.scalar()

        # Success rate
        success_result = await db.execute(
            select(func.count()).select_from(CodeSubmission).where(
                and_(
                    CodeSubmission.student_id == student_id,
                    CodeSubmission.status == CodeSubmissionStatus.COMPLETED,
                    CodeSubmission.score == 1.0,
                )
            )
        )
        success = success_result.scalar()

        # By language
        lang_result = await db.execute(
            select(CodeSubmission.language, func.count())
            .where(CodeSubmission.student_id == student_id)
            .group_by(CodeSubmission.language)
        )
        by_language = {lang.value: count for lang, count in lang_result.all()}

        # Average score
        avg_result = await db.execute(
            select(func.avg(CodeSubmission.score)).where(
                and_(
                    CodeSubmission.student_id == student_id,
                    CodeSubmission.status == CodeSubmissionStatus.COMPLETED,
                )
            )
        )
        avg_score = avg_result.scalar() or 0.0

        return {
            "total_submissions": total,
            "completed_submissions": completed,
            "successful_submissions": success,
            "success_rate": success / completed if completed > 0 else 0.0,
            "average_score": float(avg_score),
            "by_language": by_language,
        }

    async def get_coding_problems_list(
        self,
        db: AsyncSession,
        difficulty: Optional[str] = None,
        category_id: Optional[UUID] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get list of coding problems for the dashboard."""
        from app.models.question import Question, QuestionType, QuestionStatus
        from sqlalchemy import select, func, desc, and_

        # Base query for approved coding questions
        query = select(Question).where(
            and_(
                Question.question_type == QuestionType.CODING,
                Question.status == QuestionStatus.APPROVED,
            )
        ).options(
            selectinload(Question.category),
        )

        # Apply difficulty filter
        if difficulty:
            query = query.where(Question.difficulty == difficulty)

        # Apply category filter
        if category_id:
            query = query.where(Question.category_id == category_id)

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar()

        # Apply ordering and pagination
        query = query.order_by(desc(Question.created_at))
        query = query.offset(skip).limit(limit)

        result = await db.execute(query)
        questions = result.scalars().all()

        # Get supported languages
        languages = [lang.value for lang in self.get_supported_languages()]

        # Build response list
        # Note: completed_count requires a separate query per question
        # For now, return 0 (frontend can show "unsolved" until we track completions)
        problems = []
        for q in questions:
            problems.append({
                "id": q.id,
                "title": q.title,
                "difficulty": q.difficulty,
                "category_id": q.category_id,
                "category_name": q.category.name if q.category else None,
                "estimated_time_seconds": q.estimated_time_seconds,
                "points": q.points,
                "languages": languages,
                "completed_count": 0,
            })

        return problems

    async def get_question_submission_stats(
        self,
        db: AsyncSession,
        question_id: UUID,
    ) -> Dict[str, Any]:
        """Get submission statistics for a question (teacher/admin only)."""
        # Total submissions
        total_result = await db.execute(
            select(func.count()).select_from(CodeSubmission).where(CodeSubmission.question_id == question_id)
        )
        total = total_result.scalar()

        # Completed
        completed_result = await db.execute(
            select(func.count()).select_from(CodeSubmission).where(
                and_(
                    CodeSubmission.question_id == question_id,
                    CodeSubmission.status == CodeSubmissionStatus.COMPLETED,
                )
            )
        )
        completed = completed_result.scalar()

        # Success rate
        success_result = await db.execute(
            select(func.count()).select_from(CodeSubmission).where(
                and_(
                    CodeSubmission.question_id == question_id,
                    CodeSubmission.status == CodeSubmissionStatus.COMPLETED,
                    CodeSubmission.score == 1.0,
                )
            )
        )
        success = success_result.scalar()

        # Average score
        avg_result = await db.execute(
            select(func.avg(CodeSubmission.score)).where(
                and_(
                    CodeSubmission.question_id == question_id,
                    CodeSubmission.status == CodeSubmissionStatus.COMPLETED,
                )
            )
        )
        avg_score = avg_result.scalar() or 0.0

        # Average execution time
        time_result = await db.execute(
            select(func.avg(CodeSubmission.execution_time_ms)).where(
                and_(
                    CodeSubmission.question_id == question_id,
                    CodeSubmission.status == CodeSubmissionStatus.COMPLETED,
                )
            )
        )
        avg_time = time_result.scalar() or 0

        return {
            "total_submissions": total,
            "completed_submissions": completed,
            "successful_submissions": success,
            "success_rate": success / completed if completed > 0 else 0.0,
            "average_score": float(avg_score),
            "average_execution_time_ms": float(avg_time),
        }


def get_coding_practice_service() -> CodingPracticeService:
    """Dependency injection for CodingPracticeService."""
    return CodingPracticeService()
