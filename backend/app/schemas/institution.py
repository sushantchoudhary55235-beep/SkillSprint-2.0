"""
Institution Schemas

Pydantic models for institution management.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class InstitutionBase(BaseModel):
    """Base institution fields."""
    name: str = Field(..., min_length=1, max_length=255, description="Institution name")
    code: str = Field(..., min_length=1, max_length=50, description="Unique institution code")
    email_domain: Optional[str] = Field(None, max_length=255, description="Official email domain")
    address: Optional[str] = Field(None, max_length=500, description="Address")
    city: Optional[str] = Field(None, max_length=100, description="City")
    state: Optional[str] = Field(None, max_length=100, description="State/Province")
    country: Optional[str] = Field(None, max_length=100, description="Country")


class InstitutionCreate(InstitutionBase):
    """Institution creation request."""
    pass


class InstitutionUpdate(BaseModel):
    """Institution update request."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    email_domain: Optional[str] = Field(None, max_length=255)
    address: Optional[str] = Field(None, max_length=500)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    country: Optional[str] = Field(None, max_length=100)
    is_active: Optional[bool] = None


class InstitutionResponse(InstitutionBase):
    """Institution response."""
    id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True