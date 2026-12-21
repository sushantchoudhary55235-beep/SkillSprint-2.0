"""
User Schemas

Pydantic models for user management.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class UserBase(BaseModel):
    """Base user fields."""
    email: EmailStr = Field(..., description="User's email address")
    full_name: str = Field(..., min_length=1, max_length=255, description="Full name")
    role: str = Field(..., description="User role: student, teacher, admin")


class UserCreate(UserBase):
    """User creation request (internal/admin use)."""
    password: str = Field(..., min_length=8, max_length=128, description="Password")
    is_superuser: bool = Field(default=False, description="Superuser flag")
    status: str = Field(default="active", description="Account status")


class UserUpdate(BaseModel):
    """User update request."""
    full_name: Optional[str] = Field(None, min_length=1, max_length=255)
    email: Optional[EmailStr] = None
    status: Optional[str] = None
    is_verified: Optional[bool] = None
    is_superuser: Optional[bool] = None


class RoleChangeRequest(BaseModel):
    """Role change request (admin only)."""
    role: str = Field(..., description="Target role: student, teacher, admin")


class UserInDB(UserBase):
    """User as stored in database (includes sensitive fields)."""
    id: UUID
    password_hash: str
    status: str
    is_verified: bool
    is_superuser: bool
    created_at: datetime
    updated_at: datetime
    last_login_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class UserResponse(BaseModel):
    """User response (safe fields only)."""
    id: UUID
    email: EmailStr
    full_name: str
    role: str
    status: str
    is_verified: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None

    class Config:
        from_attributes = True