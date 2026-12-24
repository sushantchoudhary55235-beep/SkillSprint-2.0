"""
Authentication Dependencies

FastAPI dependencies for authentication and authorization.
"""

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.core.database import get_db
from app.core.config import settings
from app.core.supabase_jwt import (
    SupabaseJwtError,
    LegacyTokenError,
    SupabaseJwksError,
    extract_supabase_user_id,
    verify_supabase_token,
    verify_legacy_token,
)
from app.models.user import User, UserRole, UserStatus
from app.services.auth_service import AuthService, get_auth_service


async def _resolve_supabase_user(
    db: AsyncSession,
    supabase_user_id: UUID,
    payload: dict,
) -> User | None:
    """Resolve a Supabase Auth user id to an application User.

    First checks the explicit Supabase user mapping table, then falls
    back to looking up a User whose email matches the email carried in
    the Supabase JWT payload. Returns None when no matching active user
    exists.
    """
    from app.models.supabase_user import SupabaseUser

    # 1. Explicit mapping (primary path after account linking).
    mapping = await db.execute(
        select(SupabaseUser).where(SupabaseUser.supabase_id == supabase_user_id)
    )
    mapping_row = mapping.scalar_one_or_none()
    if mapping_row is not None:
        user = await db.execute(select(User).where(User.id == mapping_row.user_id))
        user = user.scalar_one_or_none()
        if user is not None and user.status == UserStatus.ACTIVE:
            return user

    # 2. Fallback: match by email from the verified Supabase JWT payload.
    #    Only use this as a transition aid when there is no explicit mapping.
    #    email is verified by Supabase and carried in the decoded payload.
    email = payload.get("email")
    if email:
        user = await db.execute(select(User).where(User.email == email))
        user = user.scalar_one_or_none()
        if user is not None and user.status == UserStatus.ACTIVE:
            return user

    return None


async def get_current_user(
    authorization: str | None = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> User:
    """Get current authenticated user from JWT token.

    Supports both Supabase Auth JWTs and legacy application JWTs.
    Supabase tokens take priority when SUPABASE_JWT_SECRET is configured.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization[7:]  # Remove "Bearer "

    # Try Supabase Auth first when configured; fall back to legacy tokens.
    user = None
    payload: dict | None = None
    strategy: str | None = None

    if settings.SUPABASE_URL or settings.SUPABASE_JWKS_URI or settings.SUPABASE_JWT_SECRET:
        try:
            payload = verify_supabase_token(token)
            strategy = "supabase"
        except SupabaseJwtError:
            payload = None

    if payload is None and settings.JWT_SECRET_KEY:
        try:
            payload = verify_legacy_token(token)
            strategy = "legacy"
        except LegacyTokenError:
            payload = None

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Resolve user identity from the verified token.
    if strategy == "supabase":
        supabase_user_id = extract_supabase_user_id(payload)
        user = await _resolve_supabase_user(db, supabase_user_id, payload)
    else:
        # Legacy token: sub is the application user id directly.
        user = await auth_service.get_current_user(db, token)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or account is inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current active user (must be active status)."""
    if current_user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not active",
        )
    return current_user


async def get_current_student(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Get current user if they are a student."""
    if current_user.role != UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student access required",
        )
    return current_user


async def get_current_teacher(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Get current user if they are a teacher."""
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Teacher access required",
        )
    return current_user


async def get_current_admin(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Get current user if they are an admin."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


# Alias for admin user dependency
get_current_admin_user = get_current_admin


async def get_optional_user(
    authorization: str | None = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> User | None:
    """Get current user if token is provided, otherwise return None.

    Supports both Supabase Auth JWTs and legacy application JWTs.
    """
    if not authorization or not authorization.startswith("Bearer "):
        return None

    token = authorization[7:]
    payload: dict | None = None
    strategy: str | None = None

    if settings.SUPABASE_URL or settings.SUPABASE_JWKS_URI or settings.SUPABASE_JWT_SECRET:
        try:
            payload = verify_supabase_token(token)
            strategy = "supabase"
        except SupabaseJwtError:
            payload = None

    if payload is None and settings.JWT_SECRET_KEY:
        try:
            payload = verify_legacy_token(token)
            strategy = "legacy"
        except LegacyTokenError:
            payload = None

    if payload is None:
        return None

    user: User | None = None
    if strategy == "supabase":
        supabase_user_id = extract_supabase_user_id(payload)
        user = await _resolve_supabase_user(db, supabase_user_id, payload)
    else:
        user = await auth_service.get_current_user(db, token)

    return user


def require_role(*allowed_roles: UserRole):
    """Dependency factory for role-based access control."""
    async def role_checker(
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {[r.value for r in allowed_roles]}",
            )
        return current_user
    return role_checker
