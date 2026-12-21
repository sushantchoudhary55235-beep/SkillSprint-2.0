"""
Authentication API Routes

Endpoints for login, registration, and token management.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.core.config import settings
from app.core.database import get_db
from app.models.user import UserRole, UserStatus
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    StudentRegistrationRequest,
    TeacherRegistrationRequest,
    RegistrationResponse,
    UserResponse,
    Token,
    TokenData,
    RefreshTokenRequest,
)
from app.services.auth_service import AuthService, get_auth_service
from app.services.supabase_auth_service import SupabaseAuthService, get_supabase_auth_service
from app.services.user_service import UserService, get_user_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register/student",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student account",
    description="Create a new student account. Students are activated immediately upon registration.",
)
async def register_student(
    registration: StudentRegistrationRequest,
    db: AsyncSession = Depends(get_db),
    user_service: UserService = Depends(get_user_service),
) -> RegistrationResponse:
    """Register a new student."""
    try:
        result = await user_service.create_student(db, registration)
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/register/teacher",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new teacher account",
    description="Create a new teacher account. Teacher accounts require admin approval before activation.",
)
async def register_teacher(
    registration: TeacherRegistrationRequest,
    db: AsyncSession = Depends(get_db),
    user_service: UserService = Depends(get_user_service),
) -> RegistrationResponse:
    """Register a new teacher (pending approval)."""
    try:
        result = await user_service.create_teacher(db, registration)
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="User login",
    description="Authenticate user and return access token with user information.",
)
async def login(
    login_request: LoginRequest,
    db: AsyncSession = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    """Authenticate user and return JWT token."""
    result = await auth_service.login(db, login_request)

    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email, password, or role",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return result


@router.post(
    "/refresh",
    response_model=Token,
    summary="Refresh access token",
    description="Refresh an expired access token using a refresh token.",
)
async def refresh_token(
    refresh_request: RefreshTokenRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> Token:
    """Refresh access token."""
    # For now, we'll just decode the token and create a new one
    # In production, you'd use a separate refresh token with longer expiry
    token_data = auth_service.decode_token(refresh_request.refresh_token)

    if not token_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    # Create new access token
    access_token = auth_service.create_access_token(
        user_id=UUID(token_data.sub),
        email=token_data.email,
        role=UserRole(token_data.role),
    )

    return Token(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.JWT_EXPIRATION_MINUTES * 60,
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
    description="Get the authenticated user's profile information.",
)
async def get_current_user_profile(
    authorization: str | None = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserResponse:
    """Get current user profile from JWT token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization[7:]  # Remove "Bearer "
    user = await auth_service.get_current_user(db, token)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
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
    "/logout",
    status_code=status.HTTP_200_OK,
    summary="User logout",
    description="Logout user (client-side token removal).",
)
async def logout() -> dict:
    """Logout endpoint (client handles token removal)."""
    return {"message": "Successfully logged out"}