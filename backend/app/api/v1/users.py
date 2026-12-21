"""
Users API Routes

Endpoints for user management (admin only).
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.core.database import get_db
from app.core.dependencies import get_current_admin_user
from app.models.user import User, UserRole, UserStatus
from app.schemas.auth import UserResponse, RegistrationResponse
from app.schemas.user import UserUpdate, RoleChangeRequest
from app.services.user_service import UserService, get_user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/",
    response_model=list[UserResponse],
    summary="List all users (admin only)",
    description="Get a list of all users with optional filtering.",
)
async def list_users(
    role: UserRole | None = None,
    status: UserStatus | None = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    user_service: UserService = Depends(get_user_service),
) -> list[UserResponse]:
    """List users with optional filters."""
    users = await user_service.list_users(db, role=role, status=status, skip=skip, limit=limit)
    return [
        UserResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role.value,
            status=user.status.value,
            is_verified=user.is_verified,
            created_at=user.created_at,
            last_login_at=user.last_login_at,
        )
        for user in users
    ]


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get user by ID (admin only)",
    description="Get detailed user information by ID.",
)
async def get_user(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    user_service: UserService = Depends(get_user_service),
) -> UserResponse:
    """Get user by ID."""
    user = await user_service.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        status=user.status.value,
        is_verified=user.is_verified,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update user (admin only)",
    description="Update user information.",
)
async def update_user(
    user_id: UUID,
    user_update: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    user_service: UserService = Depends(get_user_service),
) -> UserResponse:
    """Update user information."""
    try:
        user = await user_service.update_user(db, user_id, user_update)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        status=user.status.value,
        is_verified=user.is_verified,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


@router.patch(
    "/{user_id}/role",
    response_model=UserResponse,
    summary="Change user role (admin only)",
    description="Change a user's role. Safeguards protect the caller and the last active admin.",
)
async def change_user_role(
    user_id: UUID,
    role_change: RoleChangeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    user_service: UserService = Depends(get_user_service),
) -> UserResponse:
    """Change a user's role."""
    try:
        new_role = UserRole(role_change.role)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid role",
        )

    try:
        user = await user_service.change_role(db, user_id, new_role, current_user)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        status=user.status.value,
        is_verified=user.is_verified,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


@router.post(
    "/{user_id}/approve-teacher",
    response_model=RegistrationResponse,
    summary="Approve teacher account (admin only)",
    description="Approve a pending teacher account.",
)
async def approve_teacher(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    user_service: UserService = Depends(get_user_service),
) -> RegistrationResponse:
    """Approve a pending teacher account."""
    teacher_profile = await user_service.approve_teacher(db, user_id, current_user.id)
    if not teacher_profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher not found or not pending approval",
        )

    user = await user_service.get_by_id(db, user_id)
    return RegistrationResponse(
        message="Teacher account approved successfully",
        user_id=user.id,
        email=user.email,
        role=user.role.value,
        status=user.status.value,
        requires_approval=False,
    )


@router.post(
    "/{user_id}/reject-teacher",
    response_model=RegistrationResponse,
    summary="Reject teacher account (admin only)",
    description="Reject a pending teacher account.",
)
async def reject_teacher(
    user_id: UUID,
    reason: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    user_service: UserService = Depends(get_user_service),
) -> RegistrationResponse:
    """Reject a pending teacher account."""
    teacher_profile = await user_service.reject_teacher(db, user_id, current_user.id, reason)
    if not teacher_profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher not found or not pending approval",
        )

    user = await user_service.get_by_id(db, user_id)
    return RegistrationResponse(
        message="Teacher account rejected",
        user_id=user.id,
        email=user.email,
        role=user.role.value,
        status=user.status.value,
        requires_approval=False,
    )