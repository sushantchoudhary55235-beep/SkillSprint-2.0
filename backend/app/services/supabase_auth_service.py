"""
Supabase Auth Service

Handles Supabase JWT verification integration with the existing SkillSprint
database and role system. Provides account linking between Supabase Auth users
and application users without disrupting existing authentication paths.
"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.supabase_jwt import (
    SupabaseJwtError,
    verify_supabase_token,
    extract_supabase_user_id,
)
from app.models.user import User, UserRole, UserStatus
from app.models.supabase_user import SupabaseUser


class SupabaseAuthError(Exception):
    """Supabase auth integration failed."""
    pass


class SupabaseAccountLinkingError(Exception):
    """Account linking failed."""
    pass


class SupabaseAuthService:
    """
    Supabase Auth integration service.

    Responsibilities:
    - Verify Supabase-issued JWTs and extract the Supabase user identity.
    - Map a Supabase user id to an existing application User (by explicit
      mapping or by verified email fallback).
    - Link a new Supabase Auth account to an existing application User when
      the user completes Supabase registration from the application.
    - Keep FastAPI responsible for application authorization and roles.
    """

    def __init__(self) -> None:
        self._model = settings.SUPABASE_JWT_MODEL or "supabase"

    # ------------------------------------------------------------------
    # Token verification
    # ------------------------------------------------------------------

    def verify_token(self, token: str) -> dict:
        """Verify a Supabase JWT and return its payload.

        Raises SupabaseAuthError when verification fails or Supabase is
        not configured.
        """
        try:
            return verify_supabase_token(token)
        except SupabaseJwtError as exc:
            raise SupabaseAuthError(str(exc))

    def extract_user_id(self, payload: dict) -> UUID:
        """Extract the Supabase Auth user id from a verified payload."""
        return extract_supabase_user_id(payload)

    # ------------------------------------------------------------------
    # User resolution
    # ------------------------------------------------------------------

    async def resolve_user(
        self,
        db: AsyncSession,
        supabase_user_id: UUID,
        payload: dict,
    ) -> Optional[User]:
        """
        Resolve a Supabase Auth user to an application User.

        Priority:
        1. Explicit SupabaseUser mapping.
        2. Email match against existing Users (verified by Supabase).
        Returns None when no matching active User exists.
        """
        # 1. Explicit mapping.
        mapping = await db.execute(
            select(SupabaseUser).where(SupabaseUser.supabase_id == supabase_user_id)
        )
        mapping_row = mapping.scalar_one_or_none()
        if mapping_row is not None:
            user = await db.execute(
                select(User).where(User.id == mapping_row.user_id)
            )
            user = user.scalar_one_or_none()
            if user is not None and user.status == UserStatus.ACTIVE:
                return user

        # 2. Email fallback.
        email = payload.get("email")
        if email:
            user = await db.execute(
                select(User).where(User.email == email)
            )
            user = user.scalar_one_or_none()
            if user is not None and user.status == UserStatus.ACTIVE:
                return user

        return None

    async def resolve_user_by_token(
        self,
        db: AsyncSession,
        token: str,
    ) -> Optional[User]:
        """Verify a Supabase token and resolve to an application User."""
        payload = self.verify_token(token)
        supabase_user_id = self.extract_user_id(payload)
        return await self.resolve_user(db, supabase_user_id, payload)

    # ------------------------------------------------------------------
    # Account linking
    # ------------------------------------------------------------------

    async def link_account(
        self,
        db: AsyncSession,
        supabase_user_id: UUID,
        user_id: UUID,
    ) -> SupabaseUser:
        """
        Link a Supabase Auth account to an existing application User.

        Creates an explicit SupabaseUser mapping so future Supabase JWTs
        resolve directly to this User without email fallback.
        """
        # Check for duplicate Supabase mapping.
        existing = await db.execute(
            select(SupabaseUser).where(
                SupabaseUser.supabase_id == supabase_user_id
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise SupabaseAccountLinkingError(
                "Supabase account is already linked"
            )

        # Check for duplicate user mapping.
        existing_user = await db.execute(
            select(SupabaseUser).where(SupabaseUser.user_id == user_id)
        )
        if existing_user.scalar_one_or_none() is not None:
            raise SupabaseAccountLinkingError(
                "User is already linked to a Supabase account"
            )

        # Verify both ids exist.
        user = await db.execute(
            select(User).where(User.id == user_id)
        )
        user = user.scalar_one_or_none()
        if user is None:
            raise SupabaseAccountLinkingError("Application user not found")

        mapping = SupabaseUser(
            supabase_id=supabase_user_id,
            user_id=user_id,
            linked_at=datetime.now(timezone.utc),
        )
        db.add(mapping)
        await db.commit()
        await db.refresh(mapping)
        return mapping

    async def unlink_account(
        self,
        db: AsyncSession,
        supabase_user_id: UUID,
    ) -> bool:
        """
        Remove the explicit Supabase-to-User mapping.

        Returns True when a mapping was removed.
        """
        mapping = await db.execute(
            select(SupabaseUser).where(
                SupabaseUser.supabase_id == supabase_user_id
            )
        )
        mapping_row = mapping.scalar_one_or_none()
        if mapping_row is None:
            return False

        await db.delete(mapping_row)
        await db.commit()
        return True

    async def get_linked_user(
        self,
        db: AsyncSession,
        supabase_user_id: UUID,
    ) -> Optional[User]:
        """Get the application User linked to a Supabase account."""
        mapping = await db.execute(
            select(SupabaseUser).where(
                SupabaseUser.supabase_id == supabase_user_id
            )
        )
        mapping_row = mapping.scalar_one_or_none()
        if mapping_row is None:
            return None

        user = await db.execute(
            select(User).where(User.id == mapping_row.user_id)
        )
        return user.scalar_one_or_none()


def get_supabase_auth_service() -> SupabaseAuthService:
    """Dependency injection for SupabaseAuthService."""
    return SupabaseAuthService()
