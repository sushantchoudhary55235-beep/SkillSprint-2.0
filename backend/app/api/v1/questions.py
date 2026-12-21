"""
Question Bank API Routes

Endpoints for question bank management:
- Categories (hierarchical)
- Tags
- Questions (CRUD, search, filter, pagination)
- Question Options (MCQ)
- Coding Test Cases
- Status workflow (submit, approve, reject, archive)
- Bulk operations
"""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import (
    get_current_user,
    get_current_active_user,
    get_current_student,
    get_current_teacher,
    get_current_admin_user,
    require_role,
)
from app.models.user import User, UserRole
from app.models.teacher_profile import TeacherProfile
from app.models.question import (
    Question,
    QuestionCategory,
    QuestionType,
    QuestionStatus,
    QuestionVisibility,
    TestCaseType,
    PracticeSessionStatus,
    PracticeAttemptStatus,
)
from app.schemas.question import (
    QuestionCategoryCreate,
    QuestionCategoryUpdate,
    QuestionCategoryResponse,
    QuestionCategoryTree,
    QuestionTagCreate,
    QuestionTagResponse,
    QuestionCreate,
    QuestionUpdate,
    QuestionResponse,
    QuestionStudentResponse,
    QuestionListResponse,
    QuestionListParams,
    QuestionStatusChange,
    QuestionOptionCreate,
    QuestionOptionUpdate,
    QuestionOptionResponse,
    QuestionOptionStudentResponse,
    CodingTestCaseCreate,
    CodingTestCaseUpdate,
    CodingTestCaseResponse,
    CodingTestCaseStudentResponse,
    BulkStatusRequest,
    BulkStatusResult,
    QuestionImportPreview,
    QuestionImportPreviewRow,
    QuestionImportResult,
    QuestionImportTemplate,
    RejectionCategory,
    QuestionApprovalHistoryResponse,
    PracticeSessionCreate,
    PracticeSessionResponse,
    PracticeSessionListResponse,
    PracticeAttemptResponse,
    PracticeAttemptDetailResponse,
    PracticeAnswerCreate,
    PracticeAnswerResponse,
    PracticeNextQuestionResponse,
    PracticeSubmitAnswerRequest,
    PracticeSubmitAnswerResponse,
    PracticeCompleteSessionRequest,
    PracticeCompleteSessionResponse,
    PracticeSessionResultResponse,
)
from app.services.question_service import (
    QuestionService,
    get_question_service,
    QuestionPermissionError,
    QuestionValidationError,
)


router = APIRouter(prefix="/questions", tags=["Questions"])


# ==================== Dependency Helpers ====================

async def get_teacher_profile_for_user(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> Optional[TeacherProfile]:
    """Get teacher profile for current user if they are a teacher."""
    if current_user.role != UserRole.TEACHER:
        return None

    from sqlalchemy import select
    result = await db.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == current_user.id)
    )
    return result.scalar_one_or_none()


# ==================== Category Endpoints ====================

@router.get(
    "/categories",
    response_model=List[QuestionCategoryResponse],
    summary="List categories",
    description="Get a list of question categories with optional filters.",
)
async def list_categories(
    parent_id: Optional[UUID] = Query(None, description="Filter by parent category"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    question_service: QuestionService = Depends(get_question_service),
) -> List[QuestionCategoryResponse]:
    """List categories."""
    categories = await question_service.list_categories(db, parent_id, is_active, skip, limit)
    return [
        QuestionCategoryResponse(
            id=cat.id,
            name=cat.name,
            slug=cat.slug,
            description=cat.description,
            parent_id=cat.parent_id,
            path=cat.path,
            level=cat.level,
            sort_order=cat.sort_order,
            is_active=cat.is_active,
            created_at=cat.created_at,
            updated_at=cat.updated_at,
        )
        for cat in categories
    ]


@router.get(
    "/categories/tree",
    response_model=List[QuestionCategoryTree],
    summary="Get category tree",
    description="Get hierarchical category tree starting from root.",
)
async def get_category_tree(
    parent_id: Optional[UUID] = Query(None, description="Root parent ID (None for all roots)"),
    db: AsyncSession = Depends(get_db),
    question_service: QuestionService = Depends(get_question_service),
) -> List[QuestionCategoryTree]:
    """Get category tree with nested children."""
    # Service now returns the tree directly
    return await question_service.get_category_tree(db, parent_id)


@router.get(
    "/categories/{category_id}",
    response_model=QuestionCategoryResponse,
    summary="Get category by ID",
    description="Get detailed category information by ID.",
)
async def get_category(
    category_id: UUID,
    db: AsyncSession = Depends(get_db),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionCategoryResponse:
    """Get category by ID."""
    category = await question_service.get_category_by_id(db, category_id)
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )
    return QuestionCategoryResponse(
        id=category.id,
        name=category.name,
        slug=category.slug,
        description=category.description,
        parent_id=category.parent_id,
        path=category.path,
        level=category.level,
        sort_order=category.sort_order,
        is_active=category.is_active,
        created_at=category.created_at,
        updated_at=category.updated_at,
    )


@router.post(
    "/categories",
    response_model=QuestionCategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create category (admin only)",
    description="Create a new question category.",
)
async def create_category(
    category_data: QuestionCategoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionCategoryResponse:
    """Create a new category."""
    try:
        category = await question_service.create_category(db, category_data)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    return QuestionCategoryResponse(
        id=category.id,
        name=category.name,
        slug=category.slug,
        description=category.description,
        parent_id=category.parent_id,
        path=category.path,
        level=category.level,
        sort_order=category.sort_order,
        is_active=category.is_active,
        created_at=category.created_at,
        updated_at=category.updated_at,
    )


@router.patch(
    "/categories/{category_id}",
    response_model=QuestionCategoryResponse,
    summary="Update category (admin only)",
    description="Update category information.",
)
async def update_category(
    category_id: UUID,
    category_data: QuestionCategoryUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionCategoryResponse:
    """Update category."""
    try:
        category = await question_service.update_category(db, category_id, category_data)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )

    return QuestionCategoryResponse(
        id=category.id,
        name=category.name,
        slug=category.slug,
        description=category.description,
        parent_id=category.parent_id,
        path=category.path,
        level=category.level,
        sort_order=category.sort_order,
        is_active=category.is_active,
        created_at=category.created_at,
        updated_at=category.updated_at,
    )


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete category (admin only)",
    description="Delete a category (only if no children and no questions).",
)
async def delete_category(
    category_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    question_service: QuestionService = Depends(get_question_service),
) -> None:
    """Delete category."""
    try:
        deleted = await question_service.delete_category(db, category_id)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )


# ==================== Tag Endpoints ====================

@router.get(
    "/tags",
    response_model=List[QuestionTagResponse],
    summary="List tags",
    description="Get a list of question tags with optional filters.",
)
async def list_tags(
    tag_type: Optional[str] = Query(None, description="Filter by tag type"),
    is_system: Optional[bool] = Query(None, description="Filter by system/custom"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    question_service: QuestionService = Depends(get_question_service),
) -> List[QuestionTagResponse]:
    """List tags."""
    tags = await question_service.list_tags(db, tag_type, is_system, skip, limit)
    return [
        QuestionTagResponse(
            id=tag.id,
            name=tag.name,
            tag_type=tag.tag_type,
            description=tag.description,
            is_system=tag.is_system,
            created_at=tag.created_at,
        )
        for tag in tags
    ]


@router.post(
    "/tags",
    response_model=QuestionTagResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create custom tag (teacher+)",
    description="Create a custom tag (non-system).",
)
async def create_tag(
    tag_data: QuestionTagCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionTagResponse:
    """Create a custom tag."""
    try:
        tag = await question_service.create_tag(
            db, tag_data.name, tag_data.tag_type, tag_data.description, is_system=False,
            created_by=teacher_profile.id if teacher_profile else None
        )
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    return QuestionTagResponse(
        id=tag.id,
        name=tag.name,
        tag_type=tag.tag_type,
        description=tag.description,
        is_system=tag.is_system,
        created_at=tag.created_at,
    )


@router.get(
    "/tags/{tag_id}",
    response_model=QuestionTagResponse,
    summary="Get tag by ID",
    description="Get tag information by ID.",
)
async def get_tag(
    tag_id: UUID,
    db: AsyncSession = Depends(get_db),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionTagResponse:
    """Get tag by ID."""
    tag = await question_service.get_tag_by_id(db, tag_id)
    if not tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )
    return QuestionTagResponse(
        id=tag.id,
        name=tag.name,
        tag_type=tag.tag_type,
        description=tag.description,
        is_system=tag.is_system,
        created_at=tag.created_at,
    )


@router.delete(
    "/tags/{tag_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete custom tag (teacher+)",
    description="Delete a custom tag (only non-system tags, only by creator or admin).",
)
async def delete_tag(
    tag_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.TEACHER, UserRole.ADMIN)),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> None:
    """Delete custom tag."""
    try:
        deleted = await question_service.delete_tag(db, tag_id, current_user, teacher_profile)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )


# ==================== Question Endpoints ====================

@router.get(
    "/",
    response_model=List[QuestionListResponse],
    summary="List questions",
    description="Get paginated list of questions with filters and search.",
)
async def list_questions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: Optional[str] = Query(None, description="Search query (title, stem)"),
    question_type: Optional[List[QuestionType]] = Query(None),
    difficulty: Optional[List[str]] = Query(None),
    category_id: Optional[UUID] = Query(None),
    category_path: Optional[str] = Query(None, description="Match category.path prefix"),
    status: Optional[List[QuestionStatus]] = Query(None),
    visibility: Optional[List[QuestionVisibility]] = Query(None),
    owner_type: Optional[str] = Query(None),
    owner_id: Optional[UUID] = Query(None),
    tag_ids: Optional[List[UUID]] = Query(None),
    is_important: Optional[bool] = Query(None),
    has_test_cases: Optional[bool] = Query(None),
    sort_by: str = Query("created_at", pattern="^(created_at|updated_at|title|difficulty|attempt_count|correct_rate)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> List[QuestionListResponse]:
    """List questions with filters and pagination."""
    params = QuestionListParams(
        page=page,
        page_size=page_size,
        q=q,
        question_type=question_type,
        difficulty=difficulty,
        category_id=category_id,
        category_path=category_path,
        status=status,
        visibility=visibility,
        owner_type=owner_type,
        owner_id=owner_id,
        tag_ids=tag_ids,
        is_important=is_important,
        has_test_cases=has_test_cases,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    questions, total = await question_service.list_questions(db, params, current_user, teacher_profile)

    return [
        QuestionListResponse(
            id=q.id,
            title=q.title,
            question_type=q.question_type,
            difficulty=q.difficulty,
            category_id=q.category_id,
            category_name=q.category.name if q.category else None,
            visibility=q.visibility,
            status=q.status,
            is_important=q.is_important,
            owner_type=q.owner_type,
            owner_id=q.owner_id,
            attempt_count=q.attempt_count,
            correct_rate=q.correct_rate,
            created_at=q.created_at,
            updated_at=q.updated_at,
        )
        for q in questions
    ]


@router.post(
    "/",
    response_model=QuestionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create question",
    description="Create a new question in DRAFT status.",
)
async def create_question(
    question_data: QuestionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionResponse:
    """Create a new question."""
    # Only teachers, institution admins, and platform admins can create
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot create questions",
        )

    try:
        question = await question_service.create_question(db, question_data, current_user, teacher_profile)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    # Load relations for response
    question = await question_service.get_question_by_id(db, question.id)
    return _build_question_response(question)


@router.get(
    "/{question_id}",
    response_model=QuestionResponse,
    summary="Get question (teacher/admin)",
    description="Get full question details including correct answers (teacher/admin only).",
)
async def get_question(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionResponse:
    """Get question with full details (correct answers visible)."""
    question = await question_service.get_question_by_id(db, question_id)
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    # Check read permission
    if not await question_service._can_read_question(question, current_user, teacher_profile, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to view this question",
        )

    return _build_question_response(question)


@router.get(
    "/{question_id}/student",
    response_model=QuestionStudentResponse,
    summary="Get question (student)",
    description="Get question for student (no correct answers, no hidden test cases).",
)
async def get_question_student(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionStudentResponse:
    """Get question for student (excludes correct answers)."""
    question = await question_service.get_question_for_student(db, question_id)
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    # Additional visibility check for students
    if question.visibility == QuestionVisibility.TEACHER_PRIVATE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Question not available",
        )
    if question.visibility == QuestionVisibility.INSTITUTION:
        # Check student's institution
        from app.models.student_profile import StudentProfile
        from app.models.teacher_profile import TeacherProfile
        from sqlalchemy import select
        result = await db.execute(
            select(StudentProfile).where(StudentProfile.user_id == current_user.id)
        )
        student_profile = result.scalar_one_or_none()
        if not student_profile:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Question not available",
            )

        # For institution-owned questions, check institution_id matches
        if question.owner_type == "institution":
            if student_profile.institution_id != question.owner_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Question not available",
                )
        # For teacher-owned questions with INSTITUTION visibility, check owner teacher's institution
        elif question.owner_type == "teacher":
            owner_teacher_result = await db.execute(
                select(TeacherProfile).where(TeacherProfile.id == question.owner_id)
            )
            owner_teacher = owner_teacher_result.scalar_one_or_none()
            if not owner_teacher or owner_teacher.institution_id != student_profile.institution_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Question not available",
                )

    # Only approved questions visible to students
    if question.status != QuestionStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Question not available",
        )

    return _build_question_student_response(question)


@router.patch(
    "/{question_id}",
    response_model=QuestionResponse,
    summary="Update question",
    description="Update question (only DRAFT or REJECTED).",
)
async def update_question(
    question_id: UUID,
    question_data: QuestionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionResponse:
    """Update question."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot update questions",
        )

    try:
        question = await question_service.update_question(db, question_id, question_data, current_user, teacher_profile)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    # Load relations for response
    question = await question_service.get_question_by_id(db, question.id)
    return _build_question_response(question)


@router.post(
    "/{question_id}/submit",
    response_model=QuestionResponse,
    summary="Submit for approval",
    description="Submit question for approval (DRAFT -> PENDING_APPROVAL).",
)
async def submit_question(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionResponse:
    """Submit question for approval."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot submit questions",
        )

    try:
        question = await question_service.submit_question(db, question_id, current_user, teacher_profile)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    question = await question_service.get_question_by_id(db, question.id)
    return _build_question_response(question)


@router.post(
    "/{question_id}/approve",
    response_model=QuestionResponse,
    summary="Approve question (admin/institution admin)",
    description="Approve question (PENDING_APPROVAL -> APPROVED).",
)
async def approve_question(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionResponse:
    """Approve question."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot approve questions",
        )

    try:
        question = await question_service.approve_question(db, question_id, current_user, teacher_profile)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    question = await question_service.get_question_by_id(db, question.id)
    return _build_question_response(question)


@router.post(
    "/{question_id}/reject",
    response_model=QuestionResponse,
    summary="Reject question (admin/institution admin)",
    description="Reject question (PENDING_APPROVAL -> REJECTED). Requires reason. Supports structured rejection feedback.",
)
async def reject_question(
    question_id: UUID,
    request: QuestionStatusChange,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionResponse:
    """Reject question with structured feedback."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot reject questions",
        )

    if request.action != "reject":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Action must be 'reject'",
        )

    if not request.reason:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rejection reason is required",
        )

    try:
        question = await question_service.reject_question(
            db,
            question_id,
            request.reason,
            current_user,
            teacher_profile,
            rejection_category=request.rejection_category,
            rejection_message=request.rejection_message,
        )
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    question = await question_service.get_question_by_id(db, question.id)
    return _build_question_response(question)


@router.post(
    "/{question_id}/archive",
    response_model=QuestionResponse,
    summary="Archive question",
    description="Archive question (soft delete).",
)
async def archive_question(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionResponse:
    """Archive question."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot archive questions",
        )

    try:
        question = await question_service.archive_question(db, question_id, current_user, teacher_profile)
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    question = await question_service.get_question_by_id(db, question.id)
    return _build_question_response(question)


@router.delete(
    "/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete question",
    description="Hard delete question (only DRAFT, no versions).",
)
async def delete_question(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> None:
    """Delete question."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot delete questions",
        )

    try:
        deleted = await question_service.delete_question(db, question_id, current_user, teacher_profile)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )


@router.post(
    "/{question_id}/clone",
    response_model=QuestionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Clone question",
    description="Clone question to new DRAFT owned by current user.",
)
async def clone_question(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionResponse:
    """Clone question."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot clone questions",
        )

    try:
        question = await question_service.clone_question(db, question_id, current_user, teacher_profile)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    question = await question_service.get_question_by_id(db, question.id)
    return _build_question_response(question)


# ==================== Question Option Endpoints ====================

@router.post(
    "/{question_id}/options",
    response_model=QuestionOptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add option",
    description="Add an option to MCQ question.",
)
async def add_option(
    question_id: UUID,
    option_data: QuestionOptionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionOptionResponse:
    """Add option to question."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot add options",
        )

    try:
        option = await question_service.add_option(db, question_id, option_data, current_user, teacher_profile)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    return QuestionOptionResponse(
        id=option.id,
        question_id=option.question_id,
        text=option.text,
        is_correct=option.is_correct,
        sort_order=option.sort_order,
        explanation=option.explanation,
        created_at=option.created_at,
    )


@router.patch(
    "/options/{option_id}",
    response_model=QuestionOptionResponse,
    summary="Update option",
    description="Update an option.",
)
async def update_option(
    option_id: UUID,
    option_data: QuestionOptionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionOptionResponse:
    """Update option."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot update options",
        )

    try:
        option = await question_service.update_option(db, option_id, option_data, current_user, teacher_profile)
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not option:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Option not found",
        )

    return QuestionOptionResponse(
        id=option.id,
        question_id=option.question_id,
        text=option.text,
        is_correct=option.is_correct,
        sort_order=option.sort_order,
        explanation=option.explanation,
        created_at=option.created_at,
    )


@router.delete(
    "/options/{option_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete option",
    description="Delete an option.",
)
async def delete_option(
    option_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> None:
    """Delete option."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot delete options",
        )

    try:
        deleted = await question_service.delete_option(db, option_id, current_user, teacher_profile)
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Option not found",
        )


@router.post(
    "/{question_id}/options/reorder",
    response_model=List[QuestionOptionResponse],
    summary="Reorder options",
    description="Bulk reorder options.",
)
async def reorder_options(
    question_id: UUID,
    option_orders: List[dict],  # [{"option_id": "...", "sort_order": 1}, ...]
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> List[QuestionOptionResponse]:
    """Reorder options."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot reorder options",
        )

    try:
        # Convert to list of tuples
        orders = [(UUID(item["option_id"]), item["sort_order"]) for item in option_orders]
        options = await question_service.reorder_options(db, question_id, orders, current_user, teacher_profile)
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    return [
        QuestionOptionResponse(
            id=opt.id,
            question_id=opt.question_id,
            text=opt.text,
            is_correct=opt.is_correct,
            sort_order=opt.sort_order,
            explanation=opt.explanation,
            created_at=opt.created_at,
        )
        for opt in options
    ]


# ==================== Coding Test Case Endpoints ====================

@router.post(
    "/{question_id}/test-cases",
    response_model=CodingTestCaseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add test case",
    description="Add a test case to coding question.",
)
async def add_test_case(
    question_id: UUID,
    test_case_data: CodingTestCaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> CodingTestCaseResponse:
    """Add test case to question."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot add test cases",
        )

    try:
        test_case = await question_service.add_test_case(db, question_id, test_case_data, current_user, teacher_profile)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    return CodingTestCaseResponse(
        id=test_case.id,
        question_id=test_case.question_id,
        input_data=test_case.input_data,
        expected_output=test_case.expected_output,
        test_case_type=test_case.test_case_type,
        sort_order=test_case.sort_order,
        weight=test_case.weight,
        time_limit_ms=test_case.time_limit_ms,
        memory_limit_mb=test_case.memory_limit_mb,
        description=test_case.description,
        created_at=test_case.created_at,
    )


@router.patch(
    "/test-cases/{test_case_id}",
    response_model=CodingTestCaseResponse,
    summary="Update test case",
    description="Update a test case.",
)
async def update_test_case(
    test_case_id: UUID,
    test_case_data: CodingTestCaseUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> CodingTestCaseResponse:
    """Update test case."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot update test cases",
        )

    try:
        test_case = await question_service.update_test_case(db, test_case_id, test_case_data, current_user, teacher_profile)
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not test_case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case not found",
        )

    return CodingTestCaseResponse(
        id=test_case.id,
        question_id=test_case.question_id,
        input_data=test_case.input_data,
        expected_output=test_case.expected_output,
        test_case_type=test_case.test_case_type,
        sort_order=test_case.sort_order,
        weight=test_case.weight,
        time_limit_ms=test_case.time_limit_ms,
        memory_limit_mb=test_case.memory_limit_mb,
        description=test_case.description,
        created_at=test_case.created_at,
    )


@router.delete(
    "/test-cases/{test_case_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete test case",
    description="Delete a test case.",
)
async def delete_test_case(
    test_case_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> None:
    """Delete test case."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot delete test cases",
        )

    try:
        deleted = await question_service.delete_test_case(db, test_case_id, current_user, teacher_profile)
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case not found",
        )


# ==================== Bulk Operations ====================

@router.post(
    "/bulk/status",
    response_model=BulkStatusResult,
    summary="Bulk status change",
    description="Bulk change status of multiple questions.",
)
async def bulk_status_change(
    request: BulkStatusRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> BulkStatusResult:
    """Bulk change question status."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot perform bulk operations",
        )

    # Validate rejection reason before processing
    if request.action == "reject" and not request.reason:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rejection reason is required for bulk reject",
        )

    try:
        successful, failed = await question_service.bulk_status_change(
            db, request, current_user, teacher_profile
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    return BulkStatusResult(successful=successful, failed=failed)


# ==================== Bulk Import Endpoints ====================

# Import endpoints using FastAPI's File/UploadFile
from fastapi import File, UploadFile


@router.get(
    "/import/template",
    response_model=QuestionImportTemplate,
    summary="Get import template",
    description="Get the CSV/Excel import template with column definitions and example.",
)
async def get_import_template(
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionImportTemplate:
    """Get import template."""
    return question_service.get_import_template()


@router.post(
    "/import/preview",
    response_model=QuestionImportPreview,
    summary="Preview import (file upload)",
    description="Upload and preview CSV/Excel file without creating questions.",
)
async def preview_import_file(
    file: UploadFile = File(..., description="CSV or Excel file"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionImportPreview:
    """Preview import file."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot import questions",
        )

    # Validate file type
    allowed_extensions = {'.csv', '.xlsx', '.xls'}
    file_ext = '.' + file.filename.split('.')[-1].lower() if '.' in file.filename else ''
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format. Use: {', '.join(allowed_extensions)}",
        )

    # Read file content
    file_content = await file.read()
    if len(file_content) > 10 * 1024 * 1024:  # 10MB limit
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum size: 10MB",
        )

    try:
        preview = await question_service.preview_import(
            db, file_content, file.filename, current_user, teacher_profile
        )
        return preview
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/import",
    response_model=QuestionImportResult,
    summary="Bulk import questions",
    description="Import questions from CSV/Excel file. Validates all rows, checks duplicates, creates questions in transaction.",
)
async def bulk_import_questions(
    file: UploadFile = File(..., description="CSV or Excel file"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> QuestionImportResult:
    """Bulk import questions from file."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot import questions",
        )

    # Validate file type
    allowed_extensions = {'.csv', '.xlsx', '.xls'}
    file_ext = '.' + file.filename.split('.')[-1].lower() if '.' in file.filename else ''
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format. Use: {', '.join(allowed_extensions)}",
        )

    # Read file content
    file_content = await file.read()
    if len(file_content) > 10 * 1024 * 1024:  # 10MB limit
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum size: 10MB",
        )

    try:
        result = await question_service.bulk_import_questions(
            db, file_content, file.filename, current_user, teacher_profile
        )
        return result
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )


# ==================== Approval Queue & History Endpoints ====================

@router.get(
    "/approval-queue",
    response_model=List[QuestionListResponse],
    summary="Get approval queue (admin/institution admin)",
    description="List questions pending approval with pagination and filters. Only accessible to admins and institution admins.",
)
async def get_approval_queue(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: Optional[str] = Query(None, description="Search query (title, stem)"),
    question_type: Optional[List[QuestionType]] = Query(None),
    difficulty: Optional[List[str]] = Query(None),
    category_id: Optional[UUID] = Query(None),
    category_path: Optional[str] = Query(None, description="Match category.path prefix"),
    visibility: Optional[List[QuestionVisibility]] = Query(None),
    owner_type: Optional[str] = Query(None),
    owner_id: Optional[UUID] = Query(None),
    tag_ids: Optional[List[UUID]] = Query(None),
    is_important: Optional[bool] = Query(None),
    has_test_cases: Optional[bool] = Query(None),
    sort_by: str = Query("created_at", pattern="^(created_at|updated_at|title|difficulty|attempt_count|correct_rate)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> List[QuestionListResponse]:
    """Get approval queue with filters and pagination."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot access approval queue",
        )

    try:
        params = QuestionListParams(
            page=page,
            page_size=page_size,
            q=q,
            question_type=question_type,
            difficulty=difficulty,
            category_id=category_id,
            category_path=category_path,
            visibility=visibility,
            owner_type=owner_type,
            owner_id=owner_id,
            tag_ids=tag_ids,
            is_important=is_important,
            has_test_cases=has_test_cases,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        questions, total = await question_service.get_approval_queue(db, params, current_user, teacher_profile)
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    return [
        QuestionListResponse(
            id=q.id,
            title=q.title,
            question_type=q.question_type,
            difficulty=q.difficulty,
            category_id=q.category_id,
            category_name=q.category.name if q.category else None,
            visibility=q.visibility,
            status=q.status,
            is_important=q.is_important,
            owner_type=q.owner_type,
            owner_id=q.owner_id,
            attempt_count=q.attempt_count,
            correct_rate=q.correct_rate,
            created_at=q.created_at,
            updated_at=q.updated_at,
        )
        for q in questions
    ]


@router.get(
    "/{question_id}/approval-history",
    response_model=List[QuestionApprovalHistoryResponse],
    summary="Get approval history (authorized)",
    description="Get approval status change history for a question. Accessible to question owner, admins, and institution admins.",
)
async def get_approval_history(
    question_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    teacher_profile: Optional[TeacherProfile] = Depends(get_teacher_profile_for_user),
    question_service: QuestionService = Depends(get_question_service),
) -> List[QuestionApprovalHistoryResponse]:
    """Get approval history for a question."""
    try:
        history = await question_service.get_approval_history(db, question_id, current_user, teacher_profile)
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )

    # Build response with actor email
    response = []
    for h in history:
        actor_email = h.actor.email if h.actor else None
        response.append(QuestionApprovalHistoryResponse(
            id=h.id,
            question_id=h.question_id,
            previous_status=h.previous_status,
            new_status=h.new_status,
            actor_id=h.actor_id,
            actor_email=actor_email,
            rejection_category=h.rejection_category,
            rejection_message=h.rejection_message,
            created_at=h.created_at,
        ))
    return response


# ==================== Helper Functions ====================

def _build_question_response(question: Question) -> QuestionResponse:
    """Build full question response with all relations."""
    return QuestionResponse(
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
        visibility=question.visibility,
        owner_type=question.owner_type,
        owner_id=question.owner_id,
        status=question.status,
        version=question.version,
        is_current_version=question.is_current_version,
        usage_count=question.usage_count,
        attempt_count=question.attempt_count,
        correct_rate=question.correct_rate,
        submitted_by=question.submitted_by,
        submitted_at=question.submitted_at,
        reviewed_by=question.reviewed_by,
        reviewed_at=question.reviewed_at,
        rejection_reason=question.rejection_reason,
        created_at=question.created_at,
        updated_at=question.updated_at,
        options=[
            QuestionOptionResponse(
                id=opt.id,
                question_id=opt.question_id,
                text=opt.text,
                is_correct=opt.is_correct,
                sort_order=opt.sort_order,
                explanation=opt.explanation,
                created_at=opt.created_at,
            )
            for opt in question.options
        ],
        test_cases=[
            CodingTestCaseResponse(
                id=tc.id,
                question_id=tc.question_id,
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                test_case_type=tc.test_case_type,
                sort_order=tc.sort_order,
                weight=tc.weight,
                time_limit_ms=tc.time_limit_ms,
                memory_limit_mb=tc.memory_limit_mb,
                description=tc.description,
                created_at=tc.created_at,
            )
            for tc in question.test_cases
        ],
        tags=[
            QuestionTagResponse(
                id=tag_link.tag.id,
                name=tag_link.tag.name,
                tag_type=tag_link.tag.tag_type,
                description=tag_link.tag.description,
                is_system=tag_link.tag.is_system,
                created_at=tag_link.tag.created_at,
            )
            for tag_link in question.tags
        ],
        category=QuestionCategoryResponse(
            id=question.category.id,
            name=question.category.name,
            slug=question.category.slug,
            description=question.category.description,
            parent_id=question.category.parent_id,
            path=question.category.path,
            level=question.category.level,
            sort_order=question.category.sort_order,
            is_active=question.category.is_active,
            created_at=question.category.created_at,
            updated_at=question.category.updated_at,
        ) if question.category else None,
    )


def _build_question_student_response(question: Question) -> QuestionStudentResponse:
    """Build student-safe question response."""
    # Filter options: exclude is_correct and explanation
    student_options = [
        QuestionOptionStudentResponse(
            id=opt.id,
            text=opt.text,
            sort_order=opt.sort_order,
        )
        for opt in question.options
    ]

    # Filter test cases: only SAMPLE type
    student_test_cases = [
        CodingTestCaseStudentResponse(
            id=tc.id,
            input_data=tc.input_data,
            test_case_type=tc.test_case_type,
            description=tc.description,
        )
        for tc in question.test_cases
        if tc.test_case_type == TestCaseType.SAMPLE
    ]

    return QuestionStudentResponse(
        id=question.id,
        title=question.title,
        stem=question.stem,
        question_type=question.question_type,
        difficulty=question.difficulty,
        category_id=question.category_id,
        estimated_time_seconds=question.estimated_time_seconds,
        points=question.points,
        is_important=question.is_important,
        options=student_options,
        test_cases=student_test_cases,
        category=QuestionCategoryResponse(
            id=question.category.id,
            name=question.category.name,
            slug=question.category.slug,
            description=question.category.description,
            parent_id=question.category.parent_id,
            path=question.category.path,
            level=question.category.level,
            sort_order=question.category.sort_order,
            is_active=question.category.is_active,
            created_at=question.category.created_at,
            updated_at=question.category.updated_at,
        ) if question.category else None,
    )


# ==================== Practice Session Endpoints ====================

@router.post(
    "/practice/sessions",
    response_model=PracticeSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a practice session",
    description="Start a new practice session for the authenticated student with optional filters.",
)
async def start_practice_session(
    session_data: PracticeSessionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    question_service: QuestionService = Depends(get_question_service),
) -> PracticeSessionResponse:
    """Start a new practice session."""
    try:
        session = await question_service.start_practice_session(
            db, current_user.id, session_data.mode, session_data.filters
        )
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    return PracticeSessionResponse(
        id=session.id,
        student_id=session.student_id,
        mode=session.mode,
        filters=session.filters,
        status=session.status,
        total_questions=session.total_questions,
        questions_answered=session.questions_answered,
        correct_count=session.correct_count,
        score=session.score,
        time_spent_seconds=session.time_spent_seconds,
        started_at=session.started_at,
        completed_at=session.completed_at,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


@router.get(
    "/practice/sessions",
    response_model=List[PracticeSessionListResponse],
    summary="List practice sessions",
    description="Get paginated history of student's practice sessions.",
)
async def list_practice_sessions(
    status: Optional[PracticeSessionStatus] = Query(None, description="Filter by session status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    question_service: QuestionService = Depends(get_question_service),
) -> List[PracticeSessionListResponse]:
    """Get student's practice session history."""
    skip = (page - 1) * page_size
    sessions, total = await question_service.get_practice_sessions(
        db, current_user.id, status, skip, page_size
    )

    return [
        PracticeSessionListResponse(
            id=s.id,
            mode=s.mode,
            status=s.status,
            total_questions=s.total_questions,
            questions_answered=s.questions_answered,
            correct_count=s.correct_count,
            score=s.score,
            time_spent_seconds=s.time_spent_seconds,
            started_at=s.started_at,
            completed_at=s.completed_at,
        )
        for s in sessions
    ]


@router.get(
    "/practice/sessions/{session_id}",
    response_model=PracticeSessionResponse,
    summary="Get practice session",
    description="Get practice session details by ID.",
)
async def get_practice_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    question_service: QuestionService = Depends(get_question_service),
) -> PracticeSessionResponse:
    """Get practice session by ID."""
    session = await question_service.get_practice_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    return PracticeSessionResponse(
        id=session.id,
        student_id=session.student_id,
        mode=session.mode,
        filters=session.filters,
        status=session.status,
        total_questions=session.total_questions,
        questions_answered=session.questions_answered,
        correct_count=session.correct_count,
        score=session.score,
        time_spent_seconds=session.time_spent_seconds,
        started_at=session.started_at,
        completed_at=session.completed_at,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


@router.get(
    "/practice/sessions/{session_id}/next",
    response_model=PracticeNextQuestionResponse,
    summary="Get next question",
    description="Get the next unanswered question in the practice session.",
)
async def get_next_question(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    question_service: QuestionService = Depends(get_question_service),
) -> PracticeNextQuestionResponse:
    """Get the next question in the practice session."""
    # Get session first to validate and for later use
    session = await question_service.get_practice_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )
    if session.status != PracticeSessionStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Session is {session.status.value}, not in progress",
        )

    result = await question_service.get_next_question(db, session_id, current_user.id)
    if not result:
        # No more questions
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No more questions in this session",
        )

    attempt, question = result

    # Build attempt response
    attempt_response = PracticeAttemptResponse(
        id=attempt.id,
        session_id=attempt.session_id,
        question_id=attempt.question_id,
        question_version=attempt.question_version,
        attempt_number=attempt.attempt_number,
        status=attempt.status,
        points_earned=attempt.points_earned,
        time_spent_seconds=attempt.time_spent_seconds,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        question_title=question.title,
        question_type=question.question_type,
        difficulty=question.difficulty,
    )

    # Build student-safe question response
    question_response = _build_question_student_response(question)

    # Calculate remaining
    answered = sum(1 for a in session.attempts if a.status != PracticeAttemptStatus.SKIPPED)
    remaining = session.total_questions - answered - 1  # -1 for current

    return PracticeNextQuestionResponse(
        attempt=attempt_response,
        question=question_response,
        is_last=remaining <= 0,
        remaining=max(0, remaining),
    )


@router.post(
    "/practice/sessions/{session_id}/answer",
    response_model=PracticeSubmitAnswerResponse,
    summary="Submit answer",
    description="Submit an answer for the current question in the practice session.",
)
async def submit_answer(
    session_id: UUID,
    request: PracticeSubmitAnswerRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    question_service: QuestionService = Depends(get_question_service),
) -> PracticeSubmitAnswerResponse:
    """Submit an answer for a practice attempt."""
    try:
        attempt, answer = await question_service.submit_answer(
            db, session_id, current_user.id, request.attempt_id, request.answer_data, request.time_spent_seconds
        )
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    attempt_response = PracticeAttemptResponse(
        id=attempt.id,
        session_id=attempt.session_id,
        question_id=attempt.question_id,
        question_version=attempt.question_version,
        attempt_number=attempt.attempt_number,
        status=attempt.status,
        points_earned=attempt.points_earned,
        time_spent_seconds=attempt.time_spent_seconds,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
    )

    answer_response = PracticeAnswerResponse(
        id=answer.id,
        attempt_id=answer.attempt_id,
        question_id=answer.question_id,
        answer_data=answer.answer_data,
        is_correct=answer.is_correct,
        score=answer.score,
        scoring_details=answer.scoring_details,
        created_at=answer.created_at,
    )

    return PracticeSubmitAnswerResponse(
        attempt=attempt_response,
        answer=answer_response,
        is_correct=answer.is_correct,
        score=answer.score,
    )


@router.post(
    "/practice/sessions/{session_id}/complete",
    response_model=PracticeCompleteSessionResponse,
    summary="Complete or abandon session",
    description="Mark a practice session as completed or abandoned.",
)
async def complete_session(
    session_id: UUID,
    request: PracticeCompleteSessionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    question_service: QuestionService = Depends(get_question_service),
) -> PracticeCompleteSessionResponse:
    """Complete or abandon a practice session."""
    try:
        session = await question_service.complete_session(db, session_id, current_user.id, request.action)
    except QuestionValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except QuestionPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    return PracticeCompleteSessionResponse(
        session=PracticeSessionResponse(
            id=session.id,
            student_id=session.student_id,
            mode=session.mode,
            filters=session.filters,
            status=session.status,
            total_questions=session.total_questions,
            questions_answered=session.questions_answered,
            correct_count=session.correct_count,
            score=session.score,
            time_spent_seconds=session.time_spent_seconds,
            started_at=session.started_at,
            completed_at=session.completed_at,
            created_at=session.created_at,
            updated_at=session.updated_at,
        )
    )


@router.get(
    "/practice/sessions/{session_id}/result",
    response_model=PracticeSessionResultResponse,
    summary="Get session result",
    description="Get full session result with all attempts, answers, and scoring details.",
)
async def get_session_result(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    question_service: QuestionService = Depends(get_question_service),
) -> PracticeSessionResultResponse:
    """Get full session result with attempts and answers."""
    session = await question_service.get_session_result(db, session_id, current_user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    # Build attempt details with questions and answers
    attempt_details = []
    for attempt in session.attempts:
        question = await question_service.get_question_by_id(db, attempt.question_id, include_relations=True)

        question_response = None
        if question:
            question_response = _build_question_student_response(question)

        answer_response = None
        if attempt.answers:
            ans = attempt.answers[0]  # One answer per attempt
            answer_response = PracticeAnswerResponse(
                id=ans.id,
                attempt_id=ans.attempt_id,
                question_id=ans.question_id,
                answer_data=ans.answer_data,
                is_correct=ans.is_correct,
                score=ans.score,
                scoring_details=ans.scoring_details,
                created_at=ans.created_at,
            )

        attempt_detail = PracticeAttemptDetailResponse(
            id=attempt.id,
            session_id=attempt.session_id,
            question_id=attempt.question_id,
            question_version=attempt.question_version,
            attempt_number=attempt.attempt_number,
            status=attempt.status,
            points_earned=attempt.points_earned,
            time_spent_seconds=attempt.time_spent_seconds,
            started_at=attempt.started_at,
            submitted_at=attempt.submitted_at,
            question=question_response,
            answer=answer_response,
        )
        attempt_details.append(attempt_detail)

    # Build summary
    total = session.total_questions
    correct = session.correct_count
    incorrect = sum(1 for a in session.attempts if a.status == PracticeAttemptStatus.INCORRECT)
    partial = sum(1 for a in session.attempts if a.status == PracticeAttemptStatus.PARTIAL)
    skipped = sum(1 for a in session.attempts if a.status == PracticeAttemptStatus.SKIPPED)
    accuracy = (correct / total * 100) if total > 0 else 0

    summary = {
        "total": total,
        "correct": correct,
        "incorrect": incorrect,
        "partial": partial,
        "skipped": skipped,
        "accuracy": round(accuracy, 2),
        "time_spent_seconds": session.time_spent_seconds,
    }

    return PracticeSessionResultResponse(
        session=PracticeSessionResponse(
            id=session.id,
            student_id=session.student_id,
            mode=session.mode,
            filters=session.filters,
            status=session.status,
            total_questions=session.total_questions,
            questions_answered=session.questions_answered,
            correct_count=session.correct_count,
            score=session.score,
            time_spent_seconds=session.time_spent_seconds,
            started_at=session.started_at,
            completed_at=session.completed_at,
            created_at=session.created_at,
            updated_at=session.updated_at,
        ),
        attempts=attempt_details,
        summary=summary,
    )