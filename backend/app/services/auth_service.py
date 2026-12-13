"""
Authentication Service

Handles password hashing, JWT token generation/validation, and authentication logic.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.user import User, UserRole, UserStatus
from app.schemas.auth import Token, TokenData, LoginRequest, LoginResponse, UserResponse
from app.services.user_service import UserService


# Password hashing context using Argon2
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


class AuthService:
    """Authentication service for handling login, token management, and password operations."""

    def __init__(self, user_service: UserService) -> None:
        self.user_service = user_service

    def hash_password(self, password: str) -> str:
        """Hash a password using Argon2."""
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a plain password against a hashed password."""
        return pwd_context.verify(plain_password, hashed_password)

    def create_access_token(
        self,
        user_id: UUID,
        email: str,
        role: UserRole,
        expires_delta: Optional[timedelta] = None,
    ) -> str:
        """Create a JWT access token."""
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRATION_MINUTES)

        to_encode = {
            "sub": str(user_id),
            "email": email,
            "role": role.value,
            "exp": expire,
            "iat": datetime.now(timezone.utc),
        }

        encoded_jwt = jwt.encode(
            to_encode,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM,
        )
        return encoded_jwt

    def decode_token(self, token: str) -> Optional[TokenData]:
        """Decode and validate a JWT token."""
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
            )
            return TokenData(
                sub=payload.get("sub"),
                email=payload.get("email"),
                role=payload.get("role"),
                exp=payload.get("exp"),
                iat=payload.get("iat"),
            )
        except JWTError:
            return None

    async def authenticate_user(
        self,
        db: AsyncSession,
        email: str,
        password: str,
        role: UserRole,
    ) -> Optional[User]:
        """Authenticate a user with email, password, and role."""
        user = await self.user_service.get_by_email(db, email)

        if not user:
            return None

        # Verify role matches
        if user.role != role:
            return None

        # Verify password
        if not self.verify_password(password, user.password_hash):
            return None

        # Check account status
        if user.status != UserStatus.ACTIVE:
            return None

        return user

    async def login(
        self,
        db: AsyncSession,
        login_request: LoginRequest,
    ) -> Optional[LoginResponse]:
        """Process user login and return token with user info."""
        role = UserRole(login_request.role)

        user = await self.authenticate_user(
            db,
            login_request.email,
            login_request.password,
            role,
        )

        if not user:
            return None

        # Update last login timestamp
        user.last_login_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(user)

        # Determine token expiration
        if login_request.remember_me:
            expires_delta = timedelta(days=30)
        else:
            expires_delta = timedelta(minutes=settings.JWT_EXPIRATION_MINUTES)

        # Create access token
        access_token = self.create_access_token(
            user_id=user.id,
            email=user.email,
            role=user.role,
            expires_delta=expires_delta,
        )

        # Calculate expires_in seconds
        expires_in = int(expires_delta.total_seconds())

        token = Token(
            access_token=access_token,
            token_type="bearer",
            expires_in=expires_in,
        )

        user_response = UserResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role.value,
            status=user.status.value,
            is_verified=user.is_verified,
            created_at=user.created_at,
            last_login_at=user.last_login_at,
        )

        return LoginResponse(user=user_response, token=token)

    async def get_current_user(
        self,
        db: AsyncSession,
        token: str,
    ) -> Optional[User]:
        """Get current user from JWT token."""
        token_data = self.decode_token(token)
        if not token_data:
            return None

        user = await self.user_service.get_by_id(db, UUID(token_data.sub))
        if not user:
            return None

        if user.status != UserStatus.ACTIVE:
            return None

        return user


def get_auth_service() -> AuthService:
    """Dependency injection for AuthService."""
    return AuthService(UserService())