"""
Profile Schemas

Pydantic models for student and teacher profile management.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class StudentProfileBase(BaseModel):
    """Base student profile fields."""
    student_id: str = Field(..., min_length=1, max_length=50, description="Student ID")
    institution_id: Optional[UUID] = Field(None, description="Institution ID")


class StudentProfileCreate(StudentProfileBase):
    """Student profile creation request."""
    pass


class StudentProfileUpdate(BaseModel):
    """Student profile update request."""
    student_id: Optional[str] = Field(None, min_length=1, max_length=50)
    institution_id: Optional[UUID] = None


class StudentProfileResponse(BaseModel):
    """Student profile response."""
    id: UUID
    user_id: UUID
    student_id: str
    institution_id: Optional[UUID] = None
    institution_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TeacherProfileBase(BaseModel):
    """Base teacher profile fields."""
    employee_id: str = Field(..., min_length=1, max_length=50, description="Employee ID")
    institution_id: Optional[UUID] = Field(None, description="Institution ID")
    department: Optional[str] = Field(None, max_length=255, description="Department")
    designation: Optional[str] = Field(None, max_length=100, description="Designation")


class TeacherProfileCreate(TeacherProfileBase):
    """Teacher profile creation request."""
    pass


class TeacherProfileUpdate(BaseModel):
    """Teacher profile update request."""
    employee_id: Optional[str] = Field(None, min_length=1, max_length=50)
    institution_id: Optional[UUID] = None
    department: Optional[str] = Field(None, max_length=255)
    designation: Optional[str] = Field(None, max_length=100)


class TeacherProfileResponse(BaseModel):
    """Teacher profile response."""
    id: UUID
    user_id: UUID
    employee_id: str
    institution_id: Optional[UUID] = None
    institution_name: Optional[str] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    approval_status: str
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProfileResponse(BaseModel):
    """Combined profile response for user profile endpoint."""
    user: "UserResponse"
    student_profile: Optional[StudentProfileResponse] = None
    teacher_profile: Optional[TeacherProfileResponse] = None

    class Config:
        from_attributes = True


# Forward references
from app.schemas.auth import UserResponse
ProfileResponse.model_rebuild()