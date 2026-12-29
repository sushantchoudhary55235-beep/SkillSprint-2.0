"""
Coding Practice API Routes

Provides endpoints for coding question discovery, submission, execution, and history.
"""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_active_user
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.question import (
    CodeSubmissionCreate,
    CodeSubmissionResponse,
    CodeSubmissionListResponse,
    CodeExecutionResult,
    CodingQuestionDetailResponse,
    CodingProblemSummary,
    SupportedLanguageInfo,
)
from app.services.coding_practice_service import (
    CodingPracticeService,
    get_coding_practice_service,
    CodingPracticeError,
    CodingPermissionError,
    CodingValidationError,
    CodingExecutionUnavailable,
)
from app.services.code_execution import SupportedLanguage
from app.schemas.question import SupportedLanguageInfo

from app.services.question_service import get_question_service

router = APIRouter(prefix="/coding", tags=["coding-practice"])


# ==================== Language Support ====================

@router.get(
    "/languages",
    response_model=List[SupportedLanguageInfo],
    summary="Get supported programming languages",
    description="Returns the list of programming languages supported for code submissions.",
)
async def get_supported_languages(
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """Get list of supported programming languages."""
    return [SupportedLanguageInfo(id=lang.value) for lang in service.get_supported_languages()]


# ==================== Question Discovery ====================

@router.get(
    "/problems",
    response_model=List[CodingProblemSummary],
    summary="List coding problems",
    description="Returns a list of coding problems for the dashboard with optional filtering by difficulty and topic.",
)
async def list_coding_problems(
    difficulty: Optional[str] = Query(None, description="Filter by difficulty (easy/medium/hard)"),
    topic: Optional[str] = Query(None, description="Filter by topic/category ID"),
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(50, ge=1, le=100, description="Maximum records to return"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """List coding problems for dashboard."""
    from uuid import UUID

    category_id = None
    if topic:
        try:
            category_id = UUID(topic)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid topic/category ID: {topic}"
            )

    problems = await service.get_coding_problems_list(
        db=db,
        difficulty=difficulty,
        category_id=category_id,
        skip=skip,
        limit=limit,
    )
    return problems


@router.get(
    "/questions/{question_id}",
    response_model=CodingQuestionDetailResponse,
    summary="Get coding question detail",
    description="Returns a coding question with sample test cases only (hidden test cases excluded).",
    responses={
        403: {"description": "Access denied - question not visible to student"},
        404: {"description": "Question not found or not a coding question"},
    },
)
async def get_coding_question(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """Get coding question detail for student (sample test cases only)."""
    question = await service.get_coding_question_detail(db, question_id, current_user)
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coding question not found or not accessible"
        )
    return question


# ==================== Submission Management ====================

@router.post(
    "/submissions",
    response_model=CodeSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create code submission",
    description="Creates a new code submission with PENDING status. Use the execution endpoint to run it.",
    responses={
        400: {"description": "Invalid submission data"},
        403: {"description": "Permission denied"},
        404: {"description": "Question not found"},
    },
)
async def create_submission(
    submission_data: CodeSubmissionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """Create a new code submission."""
    try:
        submission = await service.create_submission(
            db=db,
            submission_data=submission_data,
            current_user=current_user,
            student_id=current_user.id,
        )
        # Return without test results (they're not executed yet)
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
            test_results=[],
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
    except CodingValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except CodingPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except CodingPracticeError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/submissions/{submission_id}/execute",
    response_model=CodeSubmissionResponse,
    summary="Execute code submission",
    description="Runs the submission against all test cases (including hidden). Updates submission with results.",
    responses={
        400: {"description": "Submission not in PENDING status"},
        403: {"description": "Permission denied"},
        404: {"description": "Submission not found"},
        500: {"description": "Execution failed"},
        503: {"description": "No approved isolated code execution provider is available"},
    },
)
async def execute_submission(
    submission_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """Execute a pending submission against all test cases."""
    try:
        submission = await service.execute_submission(db, submission_id, current_user)
        return await service.get_submission_response(db, submission_id, current_user)
    except CodingValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except CodingPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except CodingExecutionUnavailable as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except CodingPracticeError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/submissions/{submission_id}",
    response_model=CodeSubmissionResponse,
    summary="Get submission details",
    description="Returns full submission details including test results.",
    responses={
        403: {"description": "Permission denied"},
        404: {"description": "Submission not found"},
    },
)
async def get_submission(
    submission_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """Get submission by ID with test results."""
    submission = await service.get_submission_response(db, submission_id, current_user)
    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found"
        )
    return submission


@router.get(
    "/submissions/{submission_id}/result",
    response_model=CodeExecutionResult,
    summary="Get execution result (for polling)",
    description="Returns execution status and results for polling. Use while submission is RUNNING.",
    responses={
        403: {"description": "Permission denied"},
        404: {"description": "Submission not found"},
    },
)
async def get_execution_result(
    submission_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """Get execution result for polling."""
    result = await service.get_execution_result(db, submission_id, current_user)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found"
        )
    return result


@router.get(
    "/submissions",
    response_model=List[CodeSubmissionListResponse],
    summary="List submissions",
    description="List submissions with filters and pagination. Students see only their own.",
    responses={
        403: {"description": "Permission denied"},
    },
)
async def list_submissions(
    student_id: Optional[UUID] = Query(None, description="Filter by student ID (admin/teacher only)"),
    question_id: Optional[UUID] = Query(None, description="Filter by question ID"),
    session_id: Optional[UUID] = Query(None, description="Filter by practice session ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status"),
    language: Optional[str] = Query(None, description="Filter by language"),
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(20, ge=1, le=100, description="Maximum records to return"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """List submissions with filters."""
    from app.models.question import CodeSubmissionStatus

    # Students can only see their own
    if current_user.role == UserRole.STUDENT:
        student_id = current_user.id

    # Parse status filter
    status_enum = None
    if status_filter:
        try:
            status_enum = CodeSubmissionStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}"
            )

    # Override student_id for non-students
    if student_id is None and current_user.role != UserRole.STUDENT:
        student_id = current_user.id

    submissions, total = await service.list_submissions(
        db=db,
        current_user=current_user,
        student_id=student_id,
        question_id=question_id,
        session_id=session_id,
        status=status_enum,
        language=SupportedLanguage(language) if language else None,
        skip=skip,
        limit=limit,
    )

    # Add total count header
    from fastapi.responses import Response
    return submissions


# ==================== Submission Statistics ====================

@router.get(
    "/stats/student",
    summary="Get student submission statistics",
    description="Returns submission statistics for the current student.",
)
async def get_student_submission_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """Get submission statistics for current student."""
    if current_user.role != UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only students can access this endpoint"
        )

    stats = await service.get_student_submission_stats(db, current_user.id)
    return stats


@router.get(
    "/questions/{question_id}/stats",
    summary="Get question submission statistics",
    description="Returns submission statistics for a coding question (teacher/admin only).",
    responses={
        403: {"description": "Permission denied - teacher/admin only"},
        404: {"description": "Question not found"},
    },
)
async def get_question_submission_stats(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CodingPracticeService = Depends(get_coding_practice_service),
):
    """Get submission statistics for a question (teacher/admin)."""
    if current_user.role not in (UserRole.TEACHER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers and admins can access this endpoint"
        )

    # Verify question exists and is coding
    question_service = get_question_service()
    question = await question_service.get_question_by_id(db, question_id, include_relations=False)
    if not question or question.question_type.value != "coding":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coding question not found"
        )

    stats = await service.get_question_submission_stats(db, question_id)
    return stats
