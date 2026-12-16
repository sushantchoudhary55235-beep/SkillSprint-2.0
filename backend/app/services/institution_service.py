"""
Institution Service

Handles institution CRUD operations.
"""
from datetime import datetime, timezone
from typing import Optional, List
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.institution import Institution
from app.schemas.institution import InstitutionCreate, InstitutionUpdate


class InstitutionService:
    """Service for institution management operations."""

    async def get_by_id(self, db: AsyncSession, institution_id: UUID) -> Optional[Institution]:
        """Get institution by ID."""
        result = await db.execute(
            select(Institution).where(Institution.id == institution_id)
        )
        return result.scalar_one_or_none()

    async def get_by_code(self, db: AsyncSession, code: str) -> Optional[Institution]:
        """Get institution by code."""
        result = await db.execute(
            select(Institution).where(Institution.code == code)
        )
        return result.scalar_one_or_none()

    async def get_by_email_domain(self, db: AsyncSession, email_domain: str) -> Optional[Institution]:
        """Get institution by email domain."""
        result = await db.execute(
            select(Institution).where(Institution.email_domain == email_domain)
        )
        return result.scalar_one_or_none()

    async def create(self, db: AsyncSession, institution_data: InstitutionCreate) -> Institution:
        """Create a new institution."""
        institution = Institution(**institution_data.model_dump())
        db.add(institution)
        await db.commit()
        await db.refresh(institution)
        return institution

    async def update(
        self,
        db: AsyncSession,
        institution_id: UUID,
        institution_data: InstitutionUpdate,
    ) -> Optional[Institution]:
        """Update institution information."""
        institution = await self.get_by_id(db, institution_id)
        if not institution:
            return None

        update_data = institution_data.model_dump(exclude_unset=True)

        # Check for duplicate code if code is being updated
        if "code" in update_data and update_data["code"] != institution.code:
            existing = await self.get_by_code(db, update_data["code"])
            if existing:
                raise ValueError("Institution code already exists")

        # Check for duplicate email_domain if email_domain is being updated
        if "email_domain" in update_data and update_data["email_domain"] != institution.email_domain:
            if update_data["email_domain"] is not None:
                existing = await self.get_by_email_domain(db, update_data["email_domain"])
                if existing:
                    raise ValueError("Email domain already in use")

        for field, value in update_data.items():
            setattr(institution, field, value)

        institution.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(institution)

        return institution

    async def list_institutions(
        self,
        db: AsyncSession,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Institution]:
        """List institutions with optional filters."""
        query = select(Institution)

        if is_active is not None:
            query = query.where(Institution.is_active == is_active)

        query = query.offset(skip).limit(limit).order_by(Institution.name)

        result = await db.execute(query)
        return list(result.scalars().all())

    async def search_by_name(
        self,
        db: AsyncSession,
        name_query: str,
        limit: int = 10,
    ) -> List[Institution]:
        """Search institutions by name (partial match)."""
        result = await db.execute(
            select(Institution)
            .where(Institution.name.ilike(f"%{name_query}%"))
            .where(Institution.is_active == True)
            .limit(limit)
            .order_by(Institution.name)
        )
        return list(result.scalars().all())


def get_institution_service() -> InstitutionService:
    """Dependency injection for InstitutionService."""
    return InstitutionService()