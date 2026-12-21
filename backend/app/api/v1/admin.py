"""
Admin API Routes

Admin-only endpoints for platform-level monitoring and role information.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_admin_user
from app.models.user import User
from app.schemas.admin import (
    AdminPlatformOverviewResponse,
    AdminInstitutionAnalyticsResponse,
    RoleListResponse,
)
from app.services.admin_service import (
    AdminService,
    get_admin_service,
    AdminPermissionError,
)

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get(
    "/overview",
    response_model=AdminPlatformOverviewResponse,
    summary="Platform overview (admin only)",
    description="Platform-level monitoring counts computed from stored data.",
)
async def get_platform_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    admin_service: AdminService = Depends(get_admin_service),
) -> AdminPlatformOverviewResponse:
    """Platform overview analytics."""
    try:
        return await admin_service.get_platform_overview(db, current_user)
    except AdminPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get(
    "/analytics/institutions",
    response_model=AdminInstitutionAnalyticsResponse,
    summary="Institution analytics rollup (admin only)",
    description="Per-institution counts computed from stored users, assessments and attempts.",
)
async def get_institution_analytics(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    admin_service: AdminService = Depends(get_admin_service),
) -> AdminInstitutionAnalyticsResponse:
    """Institution-level analytics for administrators."""
    try:
        return await admin_service.get_institution_analytics(
            db, current_user, page=page, page_size=page_size
        )
    except AdminPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get(
    "/roles",
    response_model=RoleListResponse,
    summary="List roles and permissions (admin only)",
    description="List system roles and the permissions granted to each role.",
)
async def list_roles(
    current_user: User = Depends(get_current_admin_user),
    admin_service: AdminService = Depends(get_admin_service),
) -> RoleListResponse:
    """List roles and permissions."""
    try:
        return await admin_service.list_roles(current_user)
    except AdminPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
