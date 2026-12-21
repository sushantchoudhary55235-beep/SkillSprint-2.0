"""
Supabase Auth Schemas

Pydantic models for Supabase Auth-related requests and responses.
"""

from uuid import UUID

from pydantic import BaseModel, EmailStr


class SupabaseTokenVerificationRequest(BaseModel):
    """Request to verify a Supabase Auth JWT."""

    token: str


class SupabaseTokenVerificationResponse(BaseModel):
    """Response from Supabase Auth JWT verification."""

    valid: bool
    supabase_user_id: UUID | None = None
    email: EmailStr | None = None
    error: str | None = None


class SupabaseAccountLinkRequest(BaseModel):
    """Request to link a Supabase Auth account to an application user."""

    token: str
    user_id: UUID


class SupabaseAccountLinkResponse(BaseModel):
    """Response from successful Supabase account linking."""

    message: str
    supabase_user_id: UUID
    user_id: UUID
    linked_at: str


class SupabaseUnlinkRequest(BaseModel):
    """Request to unlink a Supabase Auth account from an application user."""

    token: str
    supabase_user_id: UUID
