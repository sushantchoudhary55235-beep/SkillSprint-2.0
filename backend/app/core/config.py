"""
SkillSprint Core Configuration

Centralized application configuration using Pydantic Settings.
"""

from typing import List
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "SkillSprint"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # Schema auto-creation is disabled by default. It must be explicitly
    # enabled only for a disposable development database. It is never
    # allowed against a production database such as the Supabase
    # PostgreSQL instance.
    AUTO_CREATE_SCHEMA: bool = False

    # API
    API_PREFIX: str = "/api/v1"

    # CORS
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173"],
        description="Allowed CORS origins",
    )

    # Database
    DATABASE_URL: str = Field(
        default="",
        description="PostgreSQL database connection URL",
    )

    # Security
    JWT_SECRET_KEY: str = Field(
        default="",
        description="Secret key for JWT token signing",
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 60 * 24 * 7  # 7 days

    # External APIs
    GEMINI_API_KEY: str = Field(
        default="",
        description="Google Gemini API key for AI features",
    )
    GEMINI_MODEL: str = Field(
        default="gemini-3.8-flash",
        description="Google Gemini model used by the production provider",
    )

    # Supabase Auth
    SUPABASE_URL: str = Field(
        default="",
        description="Supabase project URL (https://<project>.supabase.co)",
    )
    SUPABASE_ANON_KEY: str = Field(
        default="",
        description="Supabase anonymous (public) API key for frontend client",
    )
    SUPABASE_JWT_SECRET: str = Field(
        default="",
        description="Supabase JWT secret used to verify tokens issued by Supabase Auth",
    )
    SUPABASE_JWT_ISSUER: str = Field(
        default="",
        description="Expected iss claim in Supabase JWTs (usually the Supabase project URL)",
    )
    SUPABASE_JWT_AUDIENCE: str = Field(
        default="",
        description="Expected aud claim in Supabase JWTs (usually the Supabase project URL)",
    )
    SUPABASE_JWT_LEGACY_SECRET: str = Field(
        default="",
        description="Legacy application JWT secret used to verify pre-migration tokens during transition",
    )
    SUPABASE_JWKS_URI: str = Field(
        default="",
        description="Supabase JWKS endpoint URL for asymmetric key verification (optional, derived from SUPABASE_URL if not set)",
    )
    # Legacy JWT settings for migration period
    LEGACY_JWT_ISSUER: str = Field(
        default="",
        description="Expected iss claim in legacy JWTs (optional)",
    )
    LEGACY_JWT_AUDIENCE: str = Field(
        default="",
        description="Expected aud claim in legacy JWTs (optional)",
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


settings = Settings()