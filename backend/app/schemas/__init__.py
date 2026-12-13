"""
SkillSprint Schemas

Pydantic models for request/response validation and serialization.
"""
from app.schemas.auth import (
    Token,
    TokenData,
    LoginRequest,
    LoginResponse,
    StudentRegistrationRequest,
    TeacherRegistrationRequest,
    RegistrationResponse,
    UserResponse,
    UserProfileResponse,
    StudentProfileResponse,
    TeacherProfileResponse,
    RefreshTokenRequest,
    PasswordChangeRequest,
)
from app.schemas.user import UserCreate, UserUpdate, UserInDB
from app.schemas.institution import InstitutionCreate, InstitutionResponse

__all__ = [
    "Token",
    "TokenData",
    "LoginRequest",
    "LoginResponse",
    "StudentRegistrationRequest",
    "TeacherRegistrationRequest",
    "RegistrationResponse",
    "UserResponse",
    "UserProfileResponse",
    "StudentProfileResponse",
    "TeacherProfileResponse",
    "RefreshTokenRequest",
    "PasswordChangeRequest",
    "UserCreate",
    "UserUpdate",
    "UserInDB",
    "InstitutionCreate",
    "InstitutionResponse",
]