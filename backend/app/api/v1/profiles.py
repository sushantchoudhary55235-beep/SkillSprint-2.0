"""
Profile API Routes

Endpoints for student and teacher profile management.
"""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import (
    get_current_user,
    get_current_student,
    get_current_teacher,
    get_current_admin_user,
)
from app.models.user import User, UserRole
from app.schemas.profile import (
    StudentProfileCreate,
    StudentProfileUpdate,
    StudentProfileResponse,
    TeacherProfileCreate,
    TeacherProfileUpdate,
    TeacherProfileResponse,
    ProfileResponse,
)
from app.schemas.auth import UserResponse
from app.services.profile_service import ProfileService, get_profile_service


router = APIRouter(prefix="/profiles", tags=["Profiles"])


# ==================== Student Profile Endpoints ====================

@router.get(
    "/student/me",
    response_model=ProfileResponse,
    summary="Get my student profile",
    description="Get the authenticated student's profile with user info.",
)
async def get_my_student_profile(
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
    profile_service: ProfileService = Depends(get_profile_service),
) -> ProfileResponse:
    """Get current student's profile."""
    student_profile = await profile_service.get_student_profile(db, current_user.id)
    return ProfileResponse(
        user=UserResponse(
            id=current_user.id,
            email=current_user.email,
            full_name=current_user.full_name,
            role=current_user.role.value,
            status=current_user.status.value,
            is_verified=current_user.is_verified,
            created_at=current_user.created_at,
            last_login_at=current_user.last_login_at,
        ),
        student_profile=StudentProfileResponse(
            id=student_profile.id,
            user_id=student_profile.user_id,
            student_id=student_profile.student_id,
            institution_id=student_profile.institution_id,
            institution_name=student_profile.institution.name if student_profile.institution else None,
            created_at=student_profile.created_at,
            updated_at=student_profile.updated_at,
        ) if student_profile else None,
    )


@router.post(
    "/student",
    response_model=StudentProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create my student profile",
    description="Create a student profile for the authenticated student user.",
)
async def create_my_student_profile(
    profile_data: StudentProfileCreate,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
    profile_service: ProfileService = Depends(get_profile_service),
) -> StudentProfileResponse:
    """Create student profile for current user."""
    # Check if profile already exists
    existing = await profile_service.get_student_profile(db, current_user.id)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student profile already exists",
        )

    try:
        profile = await profile_service.create_student_profile(db, current_user.id, profile_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    return StudentProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        student_id=profile.student_id,
        institution_id=profile.institution_id,
        institution_name=profile.institution.name if profile.institution else None,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.patch(
    "/student/me",
    response_model=StudentProfileResponse,
    summary="Update my student profile",
    description="Update the authenticated student's profile.",
)
async def update_my_student_profile(
    profile_data: StudentProfileUpdate,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
    profile_service: ProfileService = Depends(get_profile_service),
) -> StudentProfileResponse:
    """Update current student's profile."""
    try:
        profile = await profile_service.update_student_profile(db, current_user.id, profile_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )

    return StudentProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        student_id=profile.student_id,
        institution_id=profile.institution_id,
        institution_name=profile.institution.name if profile.institution else None,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.delete(
    "/student/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete my student profile",
    description="Delete the authenticated student's profile.",
)
async def delete_my_student_profile(
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
    profile_service: ProfileService = Depends(get_profile_service),
) -> None:
    """Delete current student's profile."""
    deleted = await profile_service.delete_student_profile(db, current_user.id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )


# ==================== Teacher Profile Endpoints ====================

@router.get(
    "/teacher/me",
    response_model=ProfileResponse,
    summary="Get my teacher profile",
    description="Get the authenticated teacher's profile with user info.",
)
async def get_my_teacher_profile(
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
    profile_service: ProfileService = Depends(get_profile_service),
) -> ProfileResponse:
    """Get current teacher's profile."""
    teacher_profile = await profile_service.get_teacher_profile(db, current_user.id)
    return ProfileResponse(
        user=UserResponse(
            id=current_user.id,
            email=current_user.email,
            full_name=current_user.full_name,
            role=current_user.role.value,
            status=current_user.status.value,
            is_verified=current_user.is_verified,
            created_at=current_user.created_at,
            last_login_at=current_user.last_login_at,
        ),
        teacher_profile=TeacherProfileResponse(
            id=teacher_profile.id,
            user_id=teacher_profile.user_id,
            employee_id=teacher_profile.employee_id,
            institution_id=teacher_profile.institution_id,
            institution_name=teacher_profile.institution.name if teacher_profile.institution else None,
            department=teacher_profile.department,
            designation=teacher_profile.designation,
            approval_status=teacher_profile.approval_status,
            approved_at=teacher_profile.approved_at,
            rejection_reason=teacher_profile.rejection_reason,
            created_at=teacher_profile.created_at,
            updated_at=teacher_profile.updated_at,
        ) if teacher_profile else None,
    )


@router.post(
    "/teacher",
    response_model=TeacherProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create my teacher profile",
    description="Create a teacher profile for the authenticated teacher user.",
)
async def create_my_teacher_profile(
    profile_data: TeacherProfileCreate,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
    profile_service: ProfileService = Depends(get_profile_service),
) -> TeacherProfileResponse:
    """Create teacher profile for current user."""
    # Check if profile already exists
    existing = await profile_service.get_teacher_profile(db, current_user.id)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Teacher profile already exists",
        )

    try:
        profile = await profile_service.create_teacher_profile(db, current_user.id, profile_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    return TeacherProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        employee_id=profile.employee_id,
        institution_id=profile.institution_id,
        institution_name=profile.institution.name if profile.institution else None,
        department=profile.department,
        designation=profile.designation,
        approval_status=profile.approval_status,
        approved_at=profile.approved_at,
        rejection_reason=profile.rejection_reason,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.patch(
    "/teacher/me",
    response_model=TeacherProfileResponse,
    summary="Update my teacher profile",
    description="Update the authenticated teacher's profile.",
)
async def update_my_teacher_profile(
    profile_data: TeacherProfileUpdate,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
    profile_service: ProfileService = Depends(get_profile_service),
) -> TeacherProfileResponse:
    """Update current teacher's profile."""
    try:
        profile = await profile_service.update_teacher_profile(db, current_user.id, profile_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher profile not found",
        )

    return TeacherProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        employee_id=profile.employee_id,
        institution_id=profile.institution_id,
        institution_name=profile.institution.name if profile.institution else None,
        department=profile.department,
        designation=profile.designation,
        approval_status=profile.approval_status,
        approved_at=profile.approved_at,
        rejection_reason=profile.rejection_reason,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.delete(
    "/teacher/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete my teacher profile",
    description="Delete the authenticated teacher's profile.",
)
async def delete_my_teacher_profile(
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
    profile_service: ProfileService = Depends(get_profile_service),
) -> None:
    """Delete current teacher's profile."""
    deleted = await profile_service.delete_teacher_profile(db, current_user.id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher profile not found",
        )


# ==================== Admin Profile Management Endpoints ====================

@router.get(
    "/students",
    response_model=List[StudentProfileResponse],
    summary="List all student profiles (admin only)",
    description="Get a list of all student profiles with optional filters.",
)
async def list_student_profiles(
    institution_id: Optional[UUID] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    profile_service: ProfileService = Depends(get_profile_service),
) -> List[StudentProfileResponse]:
    """List all student profiles (admin only)."""
    profiles = await profile_service.list_student_profiles(db, institution_id, skip, limit)
    return [
        StudentProfileResponse(
            id=p.id,
            user_id=p.user_id,
            student_id=p.student_id,
            institution_id=p.institution_id,
            institution_name=p.institution.name if p.institution else None,
            created_at=p.created_at,
            updated_at=p.updated_at,
        )
        for p in profiles
    ]


@router.get(
    "/teachers",
    response_model=List[TeacherProfileResponse],
    summary="List all teacher profiles (admin only)",
    description="Get a list of all teacher profiles with optional filters.",
)
async def list_teacher_profiles(
    institution_id: Optional[UUID] = None,
    approval_status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    profile_service: ProfileService = Depends(get_profile_service),
) -> List[TeacherProfileResponse]:
    """List all teacher profiles (admin only)."""
    profiles = await profile_service.list_teacher_profiles(db, institution_id, approval_status, skip, limit)
    return [
        TeacherProfileResponse(
            id=p.id,
            user_id=p.user_id,
            employee_id=p.employee_id,
            institution_id=p.institution_id,
            institution_name=p.institution.name if p.institution else None,
            department=p.department,
            designation=p.designation,
            approval_status=p.approval_status,
            approved_at=p.approved_at,
            rejection_reason=p.rejection_reason,
            created_at=p.created_at,
            updated_at=p.updated_at,
        )
        for p in profiles
    ]


@router.get(
    "/students/{profile_id}",
    response_model=StudentProfileResponse,
    summary="Get student profile by ID (admin only)",
    description="Get a specific student profile by ID.",
)
async def get_student_profile(
    profile_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    profile_service: ProfileService = Depends(get_profile_service),
) -> StudentProfileResponse:
    """Get student profile by ID (admin only)."""
    profile = await profile_service.get_student_profile_by_id(db, profile_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )

    return StudentProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        student_id=profile.student_id,
        institution_id=profile.institution_id,
        institution_name=profile.institution.name if profile.institution else None,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.get(
    "/teachers/{profile_id}",
    response_model=TeacherProfileResponse,
    summary="Get teacher profile by ID (admin only)",
    description="Get a specific teacher profile by ID.",
)
async def get_teacher_profile(
    profile_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    profile_service: ProfileService = Depends(get_profile_service),
) -> TeacherProfileResponse:
    """Get teacher profile by ID (admin only)."""
    profile = await profile_service.get_teacher_profile_by_id(db, profile_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher profile not found",
        )

    return TeacherProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        employee_id=profile.employee_id,
        institution_id=profile.institution_id,
        institution_name=profile.institution.name if profile.institution else None,
        department=profile.department,
        designation=profile.designation,
        approval_status=profile.approval_status,
        approved_at=profile.approved_at,
        rejection_reason=profile.rejection_reason,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.patch(
    "/students/{profile_id}",
    response_model=StudentProfileResponse,
    summary="Update student profile (admin only)",
    description="Update a student profile by ID.",
)
async def update_student_profile_admin(
    profile_id: UUID,
    profile_data: StudentProfileUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    profile_service: ProfileService = Depends(get_profile_service),
) -> StudentProfileResponse:
    """Update student profile by ID (admin only)."""
    # Get the profile to find user_id
    profile = await profile_service.get_student_profile_by_id(db, profile_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )

    try:
        updated = await profile_service.update_student_profile(db, profile.user_id, profile_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )

    return StudentProfileResponse(
        id=updated.id,
        user_id=updated.user_id,
        student_id=updated.student_id,
        institution_id=updated.institution_id,
        institution_name=updated.institution.name if updated.institution else None,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
    )


@router.patch(
    "/teachers/{profile_id}",
    response_model=TeacherProfileResponse,
    summary="Update teacher profile (admin only)",
    description="Update a teacher profile by ID.",
)
async def update_teacher_profile_admin(
    profile_id: UUID,
    profile_data: TeacherProfileUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    profile_service: ProfileService = Depends(get_profile_service),
) -> TeacherProfileResponse:
    """Update teacher profile by ID (admin only)."""
    # Get the profile to find user_id
    profile = await profile_service.get_teacher_profile_by_id(db, profile_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher profile not found",
        )

    try:
        updated = await profile_service.update_teacher_profile(db, profile.user_id, profile_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher profile not found",
        )

    return TeacherProfileResponse(
        id=updated.id,
        user_id=updated.user_id,
        employee_id=updated.employee_id,
        institution_id=updated.institution_id,
        institution_name=updated.institution.name if updated.institution else None,
        department=updated.department,
        designation=updated.designation,
        approval_status=updated.approval_status,
        approved_at=updated.approved_at,
        rejection_reason=updated.rejection_reason,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
    )


@router.delete(
    "/students/{profile_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete student profile (admin only)",
    description="Delete a student profile by ID.",
)
async def delete_student_profile_admin(
    profile_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    profile_service: ProfileService = Depends(get_profile_service),
) -> None:
    """Delete student profile by ID (admin only)."""
    profile = await profile_service.get_student_profile_by_id(db, profile_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )

    deleted = await profile_service.delete_student_profile(db, profile.user_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )


@router.delete(
    "/teachers/{profile_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete teacher profile (admin only)",
    description="Delete a teacher profile by ID.",
)
async def delete_teacher_profile_admin(
    profile_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    profile_service: ProfileService = Depends(get_profile_service),
) -> None:
    """Delete teacher profile by ID (admin only)."""
    profile = await profile_service.get_teacher_profile_by_id(db, profile_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher profile not found",
        )

    deleted = await profile_service.delete_teacher_profile(db, profile.user_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher profile not found",
        )