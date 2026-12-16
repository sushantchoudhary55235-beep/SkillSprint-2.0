"""
Institutions API Routes

Endpoints for institution management.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.core.database import get_db
from app.core.dependencies import get_current_admin_user
from app.models.institution import Institution
from app.models.user import User
from app.schemas.institution import InstitutionCreate, InstitutionUpdate, InstitutionResponse
from app.services.institution_service import InstitutionService, get_institution_service

router = APIRouter(prefix="/institutions", tags=["Institutions"])


@router.get(
    "/",
    response_model=list[InstitutionResponse],
    summary="List institutions",
    description="Get a list of all institutions.",
)
async def list_institutions(
    is_active: bool | None = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    institution_service: InstitutionService = Depends(get_institution_service),
) -> list[InstitutionResponse]:
    """List institutions."""
    institutions = await institution_service.list_institutions(db, is_active=is_active, skip=skip, limit=limit)
    return [
        InstitutionResponse(
            id=inst.id,
            name=inst.name,
            code=inst.code,
            email_domain=inst.email_domain,
            address=inst.address,
            city=inst.city,
            state=inst.state,
            country=inst.country,
            is_active=inst.is_active,
            created_at=inst.created_at,
            updated_at=inst.updated_at,
        )
        for inst in institutions
    ]


@router.get(
    "/search",
    response_model=list[InstitutionResponse],
    summary="Search institutions by name",
    description="Search institutions by name (partial match).",
)
async def search_institutions(
    q: str,
    limit: int = 10,
    db: AsyncSession = Depends(get_db),
    institution_service: InstitutionService = Depends(get_institution_service),
) -> list[InstitutionResponse]:
    """Search institutions by name."""
    institutions = await institution_service.search_by_name(db, q, limit=limit)
    return [
        InstitutionResponse(
            id=inst.id,
            name=inst.name,
            code=inst.code,
            email_domain=inst.email_domain,
            address=inst.address,
            city=inst.city,
            state=inst.state,
            country=inst.country,
            is_active=inst.is_active,
            created_at=inst.created_at,
            updated_at=inst.updated_at,
        )
        for inst in institutions
    ]


@router.get(
    "/{institution_id}",
    response_model=InstitutionResponse,
    summary="Get institution by ID",
    description="Get detailed institution information by ID.",
)
async def get_institution(
    institution_id: UUID,
    db: AsyncSession = Depends(get_db),
    institution_service: InstitutionService = Depends(get_institution_service),
) -> InstitutionResponse:
    """Get institution by ID."""
    institution = await institution_service.get_by_id(db, institution_id)
    if not institution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Institution not found",
        )

    return InstitutionResponse(
        id=institution.id,
        name=institution.name,
        code=institution.code,
        email_domain=institution.email_domain,
        address=institution.address,
        city=institution.city,
        state=institution.state,
        country=institution.country,
        is_active=institution.is_active,
        created_at=institution.created_at,
        updated_at=institution.updated_at,
    )


@router.post(
    "/",
    response_model=InstitutionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create institution (admin only)",
    description="Create a new institution.",
)
async def create_institution(
    institution_data: InstitutionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    institution_service: InstitutionService = Depends(get_institution_service),
) -> InstitutionResponse:
    """Create a new institution."""
    # Check if code already exists
    existing = await institution_service.get_by_code(db, institution_data.code)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Institution code already exists",
        )

    if institution_data.email_domain:
        existing = await institution_service.get_by_email_domain(db, institution_data.email_domain)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email domain already in use",
            )

    institution = await institution_service.create(db, institution_data)
    return InstitutionResponse(
        id=institution.id,
        name=institution.name,
        code=institution.code,
        email_domain=institution.email_domain,
        address=institution.address,
        city=institution.city,
        state=institution.state,
        country=institution.country,
        is_active=institution.is_active,
        created_at=institution.created_at,
        updated_at=institution.updated_at,
    )


@router.patch(
    "/{institution_id}",
    response_model=InstitutionResponse,
    summary="Update institution (admin only)",
    description="Update institution information.",
)
async def update_institution(
    institution_id: UUID,
    institution_data: InstitutionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    institution_service: InstitutionService = Depends(get_institution_service),
) -> InstitutionResponse:
    """Update institution information."""
    try:
        institution = await institution_service.update(db, institution_id, institution_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    if not institution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Institution not found",
        )

    return InstitutionResponse(
        id=institution.id,
        name=institution.name,
        code=institution.code,
        email_domain=institution.email_domain,
        address=institution.address,
        city=institution.city,
        state=institution.state,
        country=institution.country,
        is_active=institution.is_active,
        created_at=institution.created_at,
        updated_at=institution.updated_at,
    )