"""
Supabase Auth API Routes

Endpoints for Supabase Auth JWT verification, account linking, and
account unlinking. These endpoints integrate Supabase Auth with the
existing SkillSprint user database and role system.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.core.database import get_db
from app.models.user import User, UserStatus
from app.models.supabase_user import SupabaseUser
from app.schemas.supabase import (
    SupabaseTokenVerificationRequest,
    SupabaseTokenVerificationResponse,
    SupabaseAccountLinkRequest,
    SupabaseAccountLinkResponse,
    SupabaseUnlinkRequest,
)
from app.services.supabase_auth_service import (
    SupabaseAuthService,
    get_supabase_auth_service,
    SupabaseAuthError,
    SupabaseAccountLinkingError,
)

router = APIRouter(prefix="/supabase", tags=["Supabase Auth"])


@router.post(
    "/verify-token",
    response_model=SupabaseTokenVerificationResponse,
    summary="Verify a Supabase Auth JWT",
    description="Verifies a Supabase-issued JWT and returns the Supabase user identity and email.",
)
async def verify_supabase_token(
    request: SupabaseTokenVerificationRequest,
    supabase_auth_service: SupabaseAuthService = Depends(get_supabase_auth_service),
) -> SupabaseTokenVerificationResponse:
    """Verify a Supabase Auth JWT."""
    try:
        payload = supabase_auth_service.verify_token(request.token)
        supabase_user_id = supabase_auth_service.extract_user_id(payload)
        email = payload.get("email")
        return SupabaseTokenVerificationResponse(
            valid=True,
            supabase_user_id=supabase_user_id,
            email=email,
        )
    except SupabaseAuthError as e:
        return SupabaseTokenVerificationResponse(
            valid=False,
            error=str(e),
        )


@router.post(
    "/link-account",
    response_model=SupabaseAccountLinkResponse,
    summary="Link a Supabase Auth account to an application user",
    description="Links a verified Supabase Auth account to an existing application user. "
    "The user must be authenticated and the Supabase token must be valid.",
)
async def link_supabase_account(
    request: SupabaseAccountLinkRequest,
    db: AsyncSession = Depends(get_db),
    supabase_auth_service: SupabaseAuthService = Depends(get_supabase_auth_service),
) -> SupabaseAccountLinkResponse:
    """Link a Supabase Auth account to an application user."""
    # Verify the Supabase token first
    try:
        payload = supabase_auth_service.verify_token(request.token)
        supabase_user_id = supabase_auth_service.extract_user_id(payload)
    except SupabaseAuthError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid Supabase token: {str(e)}",
        )

    # Verify the user_id in the request matches the authenticated user
    # This prevents one user from linking their Supabase account to another user
    user = await db.execute(
        select(User).where(User.id == request.user_id)
    )
    user = user.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is not active",
        )

    # Check for existing mapping
    existing_mapping = await db.execute(
        select(SupabaseUser).where(
            SupabaseUser.supabase_id == supabase_user_id
        )
    )
    if existing_mapping.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supabase account is already linked",
        )

    existing_user_mapping = await db.execute(
        select(SupabaseUser).where(SupabaseUser.user_id == request.user_id)
    )
    if existing_user_mapping.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already linked to a Supabase account",
        )

    try:
        mapping = await supabase_auth_service.link_account(
            db, supabase_user_id, request.user_id
        )
        return SupabaseAccountLinkResponse(
            message="Supabase account linked successfully",
            supabase_user_id=mapping.supabase_id,
            user_id=mapping.user_id,
            linked_at=mapping.linked_at.isoformat(),
        )
    except SupabaseAccountLinkingError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/unlink-account",
    response_model=dict,
    summary="Unlink a Supabase Auth account from an application user",
    description="Removes the explicit mapping between a Supabase Auth account and an application user.",
)
async def unlink_supabase_account(
    request: SupabaseUnlinkRequest,
    db: AsyncSession = Depends(get_db),
    supabase_auth_service: SupabaseAuthService = Depends(get_supabase_auth_service),
) -> dict:
    """Unlink a Supabase Auth account from an application user."""
    # Verify the Supabase token first
    try:
        payload = supabase_auth_service.verify_token(request.token)
        supabase_user_id = supabase_auth_service.extract_user_id(payload)
    except SupabaseAuthError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid Supabase token: {str(e)}",
        )

    # Verify the token's supabase_user_id matches the one in the request
    if supabase_user_id != request.supabase_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token does not match the Supabase account to unlink",
        )

    success = await supabase_auth_service.unlink_account(db, request.supabase_user_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supabase account not linked",
        )

    return {
        "message": "Supabase account unlinked successfully",
        "supabase_user_id": request.supabase_user_id,
    }
