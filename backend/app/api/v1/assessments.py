from datetime import datetime, timezone
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.core.dependencies import (
    get_current_active_user,
    get_current_student,
    get_current_teacher,
    get_current_admin_user,
    require_role,
)
from app.models.user import User, UserRole
from app.models.teacher_profile import TeacherProfile
from app.schemas.question import (
    AssessmentCreate,
    AssessmentUpdate,
    AssessmentResponse,
    AssessmentDetailResponse,
    AssessmentQuestionLinkResponse,
    AssessmentListResponse,
    AssessmentListInfo,
    AssessmentStudentResponse,
    AssessmentListParams,
    AssessmentAttemptStartResponse,
    AssessmentAttemptQuestionResponse,
    AssessmentAnswerSubmitRequest,
    AssessmentAnswerSubmitResponse,
    AssessmentSubmitRequest,
    AssessmentAttemptResultResponse,
    AssessmentAttemptResponse,
    AssessmentAttemptStartRequest,
    AttemptHistoryParams,
    StudentAttemptListParams,
    AttemptHistoryListResponse,
    AttemptHistoryResponse,
    AttemptResultDetailResponse,
)
from app.models.question import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentType,
    AssessmentStatus,
    AssessmentAttemptStatus,
    Question,
    QuestionType,
    QuestionVisibility,
)
from app.services.assessment_service import (
    AssessmentService,
    AssessmentPermissionError,
    AssessmentValidationError,
    get_assessment_service,
)

router = APIRouter()

# ==================== Helper: resolve teacher profile ====================

async def _resolve_teacher_profile(
    db: AsyncSession, current_user: User
) -> Optional[TeacherProfile]:
    from app.services.assessment_service import AssessmentService
    svc = AssessmentService()
    return await svc._get_teacher_profile(db, current_user.id)

# ==================== Assessment CRUD ====================

@router.post("/assessments", response_model=AssessmentDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_assessment(
    data: AssessmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(
        lambda: None  # placeholder; resolved inside
    ),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students cannot create assessments")

    tp = await _resolve_teacher_profile(db, current_user)
    try:
        assessment = await assessment_service.create_assessment(db, data, current_user, tp)
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except AssessmentValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    detail = await assessment_service.get_assessment(
        db, assessment.id, current_user, tp, include_questions=True
    )
    return AssessmentDetailResponse.from_orm(detail or assessment)

@router.get("/assessments/{assessment_id}", response_model=AssessmentResponse)
async def get_assessment(
    assessment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    tp = await _resolve_teacher_profile(db, current_user)
    assessment = await assessment_service.get_assessment(
        db, assessment_id, current_user, tp
    )
    if not assessment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")

    return AssessmentResponse.from_orm(assessment)


@router.get(
    "/assessments/{assessment_id}/questions",
    response_model=List[AssessmentQuestionLinkResponse],
)
async def get_assessment_question_assignments(
    assessment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    """Return ordered assigned question details to teachers/admins with assessment access."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot view assessment question assignments",
        )

    tp = await _resolve_teacher_profile(db, current_user)
    try:
        assignments = await assessment_service.get_assessment_question_assignments(
            db, assessment_id, current_user, tp
        )
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))

    if assignments is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")
    return [AssessmentQuestionLinkResponse.from_orm(item) for item in assignments]

@router.get("/assessments", response_model=AssessmentListResponse)
async def list_assessments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    assessment_type: Optional[AssessmentType] = None,
    status: Optional[List[AssessmentStatus]] = Query(None),
    visibility: Optional[List[QuestionVisibility]] = Query(None),
    owner_type: Optional[str] = None,
    owner_id: Optional[UUID] = None,
    q: Optional[str] = None,
    sort_by: str = Query("created_at", pattern="^(created_at|updated_at|title|attempt_count|average_score)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    tp = await _resolve_teacher_profile(db, current_user)
    params = AssessmentListParams(
        page=page,
        page_size=page_size,
        assessment_type=[assessment_type.value] if assessment_type else None,
        status=[s.value for s in status] if status else None,
        visibility=[v.value for v in visibility] if visibility else None,
        owner_type=owner_type,
        owner_id=owner_id,
        q=q,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    assessments, total = await assessment_service.list_assessments(db, params, current_user, tp)

    items = []
    for a in assessments:
        items.append(
            AssessmentListInfo(
                id=a.id,
                title=a.title,
                assessment_type=a.assessment_type.value if hasattr(a.assessment_type, 'value') else str(a.assessment_type),
                status=a.status.value if hasattr(a.status, 'value') else str(a.status),
                time_limit_seconds=a.time_limit_seconds,
                attempt_count=a.attempt_count,
                average_score=a.average_score,
                created_at=a.created_at,
            )
        )
    
    return AssessmentListResponse(
        items=items,
        total=total,
        page=params.page,
        page_size=params.page_size,
    )

@router.patch("/assessments/{assessment_id}", response_model=AssessmentDetailResponse)
async def update_assessment(
    assessment_id: UUID,
    data: AssessmentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    tp = await _resolve_teacher_profile(db, current_user)
    try:
        assessment = await assessment_service.update_assessment(
            db, assessment_id, data, current_user, tp
        )
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except AssessmentValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    if not assessment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")

    detail = await assessment_service.get_assessment(
        db, assessment_id, current_user, tp, include_questions=True
    )
    return AssessmentDetailResponse.from_orm(detail or assessment)

@router.post("/assessments/{assessment_id}/publish", response_model=AssessmentResponse)
async def publish_assessment(
    assessment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    tp = await _resolve_teacher_profile(db, current_user)
    try:
        assessment = await assessment_service.publish_assessment(
            db, assessment_id, current_user, tp
        )
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except AssessmentValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    if not assessment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")

    return AssessmentResponse.from_orm(assessment)

@router.post("/assessments/{assessment_id}/close", response_model=AssessmentResponse)
async def close_assessment(
    assessment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    tp = await _resolve_teacher_profile(db, current_user)
    try:
        assessment = await assessment_service.close_assessment(
            db, assessment_id, current_user, tp
        )
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except AssessmentValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    if not assessment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")

    return AssessmentResponse.from_orm(assessment)

# ==================== Attempt Lifecycle ====================

@router.post("/assessments/{assessment_id}/attempts/start", response_model=AssessmentAttemptStartResponse, status_code=201)
async def start_attempt(
    assessment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    try:
        attempt = await assessment_service.start_attempt(db, assessment_id, current_user)
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except AssessmentValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    # Get assessment to get title and time limit
    from app.models.question import Assessment
    result = await db.execute(select(Assessment).where(Assessment.id == assessment_id))
    assessment = result.scalar_one_or_none()
    
    return AssessmentAttemptStartResponse(
        id=attempt.id,
        assessment_id=assessment_id,
        assessment_title=assessment.title if assessment else "",
        status=attempt.status.value if hasattr(attempt.status, 'value') else str(attempt.status),
        time_limit_seconds=assessment.time_limit_seconds if assessment else None,
        started_at=attempt.started_at,
    )

@router.get("/attempts/{attempt_id}/questions/{question_index}", response_model=AssessmentAttemptQuestionResponse)
async def get_attempt_question(
    attempt_id: UUID,
    question_index: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    try:
        response = await assessment_service.get_attempt_question(
            db, attempt_id, question_index, current_user
        )
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except AssessmentValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    if not response:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found in attempt")

    return response

@router.post("/attempts/answer", response_model=AssessmentAnswerSubmitResponse)
async def submit_answer(
    data: AssessmentAnswerSubmitRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    try:
        result = await assessment_service.submit_answer(db, data, current_user)
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except AssessmentValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    return result

@router.post("/attempts/{attempt_id}/submit", response_model=AssessmentAttemptResponse)
async def submit_attempt(
    attempt_id: UUID,
    data: AssessmentSubmitRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    try:
        attempt = await assessment_service.finalize_attempt(
            db, attempt_id, current_user, data.action
        )
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except AssessmentValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    # Get assessment title
    from app.models.question import Assessment
    result = await db.execute(select(Assessment).where(Assessment.id == attempt.assessment_id))
    assessment = result.scalar_one_or_none()
    
    return AssessmentAttemptResponse(
        id=attempt.id,
        assessment_id=attempt.assessment_id,
        assessment_title=assessment.title if assessment else "",
        status=attempt.status.value if hasattr(attempt.status, 'value') else str(attempt.status),
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        time_spent_seconds=attempt.time_spent_seconds,
    )

@router.get("/attempts/{attempt_id}", response_model=AttemptResultDetailResponse)
async def get_attempt_detail(
    attempt_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    try:
        result = await assessment_service.get_attempt_detail(db, attempt_id, current_user)
    except AssessmentPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))

    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attempt not found")

    return result

# ==================== Teacher/admin attempt access ====================

@router.get("/students/{student_id}/attempts", response_model=AttemptHistoryListResponse)
async def list_student_attempts(
    student_id: UUID,
    assessment_id: Optional[UUID] = None,
    status: Optional[str] = Query(None),
    sort_by: str = Query("created_at", pattern="^(created_at|started_at|score)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students cannot view other students' attempts")

    tp = await _resolve_teacher_profile(db, current_user)
    params = StudentAttemptListParams(
        page=page,
        page_size=page_size,
        assessment_id=assessment_id,
        status=status,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    attempts, total = await assessment_service.get_teacher_student_attempts(
        db, student_id, current_user, tp, params
    )
    return assessment_service.build_attempt_history_response(attempts, total, page, page_size)

# ==================== Student attempt history ====================

@router.get("/my/attempts", response_model=AttemptHistoryListResponse)
async def get_my_attempt_history(
    assessment_id: Optional[UUID] = Query(None),
    status: Optional[str] = Query(None),
    sort_by: str = Query("started_at", pattern="^(created_at|started_at|score)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    assessment_service: AssessmentService = Depends(get_assessment_service),
):
    """Get current student's own attempt history."""
    params = AttemptHistoryParams(
        page=page,
        page_size=page_size,
        assessment_id=assessment_id,
        status=status,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    attempts, total = await assessment_service.get_student_attempt_history(
        db, current_user.id, params
    )
    return assessment_service.build_attempt_history_response(attempts, total, page, page_size)
