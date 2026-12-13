"""
Authentication Schemas

Pydantic models for authentication-related requests and responses.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class Token(BaseModel):
    """JWT Token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class TokenData(BaseModel):
    """Decoded JWT token data."""
    sub: str  # user id
    email: EmailStr
    role: str
    exp: int
    iat: int


class LoginRequest(BaseModel):
    """Login request payload."""
    email: EmailStr = Field(..., description="User's email address")
    password: str = Field(..., min_length=1, max_length=128, description="User's password")
    role: str = Field(..., description="Selected role: student, teacher, or admin")
    remember_me: bool = Field(default=False, description="Extend token expiration")

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        allowed_roles = {"student", "teacher", "admin"}
        if v.lower() not in allowed_roles:
            raise ValueError(f"Role must be one of: {', '.join(allowed_roles)}")
        return v.lower()


class LoginResponse(BaseModel):
    """Login response with user info and token."""
    user: "UserResponse"
    token: Token


class StudentRegistrationRequest(BaseModel):
    """Student registration request payload."""
    first_name: str = Field(..., min_length=1, max_length=100, description="First name")
    last_name: str = Field(..., min_length=1, max_length=100, description="Last name")
    email: EmailStr = Field(..., description="Email address")
    student_id: str = Field(..., min_length=1, max_length=50, description="Student ID")
    institution_id: Optional[UUID] = Field(None, description="Institution ID (optional)")
    institution_name: Optional[str] = Field(None, max_length=255, description="Institution name if not in system")
    password: str = Field(..., min_length=8, max_length=128, description="Password")
    confirm_password: str = Field(..., min_length=8, max_length=128, description="Password confirmation")

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match")
        return v

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """Validate password meets minimum strength requirements."""
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in v):
            raise ValueError("Password must contain at least one special character")
        return v


class TeacherRegistrationRequest(BaseModel):
    """Teacher registration request payload."""
    first_name: str = Field(..., min_length=1, max_length=100, description="First name")
    last_name: str = Field(..., min_length=1, max_length=100, description="Last name")
    email: EmailStr = Field(..., description="Official email address")
    employee_id: str = Field(..., min_length=1, max_length=50, description="Employee ID")
    institution_id: Optional[UUID] = Field(None, description="Institution ID")
    institution_name: Optional[str] = Field(None, max_length=255, description="Institution name if not in system")
    department: Optional[str] = Field(None, max_length=255, description="Department")
    designation: Optional[str] = Field(None, max_length=100, description="Designation (e.g., Professor, Lecturer)")
    password: str = Field(..., min_length=8, max_length=128, description="Password")
    confirm_password: str = Field(..., min_length=8, max_length=128, description="Password confirmation")

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match")
        return v

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in v):
            raise ValueError("Password must contain at least one special character")
        return v


class RegistrationResponse(BaseModel):
    """Registration response."""
    message: str
    user_id: UUID
    email: EmailStr
    role: str
    status: str
    requires_approval: bool = False


class UserResponse(BaseModel):
    """User response model (safe fields only)."""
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


class UserProfileResponse(BaseModel):
    """Extended user profile response."""
    id: UUID
    email: EmailStr
    full_name: str
    role: str
    status: str
    is_verified: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None
    student_profile: Optional["StudentProfileResponse"] = None
    teacher_profile: Optional["TeacherProfileResponse"] = None

    class Config:
        from_attributes = True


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
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RefreshTokenRequest(BaseModel):
    """Refresh token request."""
    refresh_token: str = Field(..., description="Refresh token")


class PasswordChangeRequest(BaseModel):
    """Password change request."""
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match")
        return v

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in v):
            raise ValueError("Password must contain at least one special character")
        return v


# Forward references resolution
LoginResponse.model_rebuild()
UserProfileResponse.model_rebuild()