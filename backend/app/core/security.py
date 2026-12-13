"""
Security Configuration

Centralized security utilities including password hashing context.
This module avoids circular imports between auth_service and user_service.
"""
from passlib.context import CryptContext

# Password hashing context using Argon2
# This is shared between AuthService and UserService to avoid circular imports
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
