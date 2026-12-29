"""
SkillSprint Core Configuration

Centralized application configuration using Pydantic Settings.
"""

from typing import List
from urllib.parse import urlparse
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "SkillSprint"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "production"
    DEBUG: bool = False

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
        # `.env.local` (git-ignored) overrides `.env` for local development.
        # The existing `.env` (Supabase) configuration stays unchanged.
        env_file = (".env", ".env.local")
        env_file_encoding = "utf-8"
        case_sensitive = True


settings = Settings()


def validate_production_settings(config: Settings | None = None) -> None:
    """Fail startup when production is configured with unsafe defaults."""
    config = config or settings
    if config.APP_ENV.strip().lower() not in {"prod", "production"}:
        return

    problems: list[str] = []
    if config.DEBUG:
        problems.append("DEBUG must be false")
    if config.AUTO_CREATE_SCHEMA:
        problems.append("AUTO_CREATE_SCHEMA must be false")
    if not config.DATABASE_URL or not config.DATABASE_URL.lower().startswith("postgresql+"):
        problems.append("DATABASE_URL must use an async PostgreSQL driver")
    placeholder_markers = ("change-in-production", "your-secret", "replace", "placeholder")
    if (
        len(config.JWT_SECRET_KEY.encode("utf-8")) < 32
        or any(marker in config.JWT_SECRET_KEY.lower() for marker in placeholder_markers)
    ):
        problems.append("JWT_SECRET_KEY must be a non-placeholder secret of at least 32 bytes")
    supabase_endpoint = config.SUPABASE_JWKS_URI or config.SUPABASE_URL
    if not (supabase_endpoint or config.SUPABASE_JWT_SECRET):
        problems.append("Supabase JWT verification must be configured")
    elif supabase_endpoint:
        parsed_supabase = urlparse(supabase_endpoint.strip())
        if (
            parsed_supabase.scheme != "https"
            or not parsed_supabase.hostname
            or parsed_supabase.hostname in {"localhost", "127.0.0.1", "::1"}
            or any(marker in parsed_supabase.hostname.lower() for marker in ("your-project", "example", "placeholder", "replace"))
        ):
            problems.append("Supabase endpoint must be a configured HTTPS project URL")
    if config.SUPABASE_JWT_SECRET and any(
        marker in config.SUPABASE_JWT_SECRET.lower() for marker in placeholder_markers
    ):
        problems.append("SUPABASE_JWT_SECRET must not be a placeholder")
    if not config.SUPABASE_ANON_KEY or any(
        marker in config.SUPABASE_ANON_KEY.lower() for marker in placeholder_markers
    ):
        problems.append("SUPABASE_ANON_KEY must be configured for the frontend")
    if not config.CORS_ORIGINS:
        problems.append("CORS_ORIGINS must contain explicit origins")
    else:
        for origin in config.CORS_ORIGINS:
            parsed_origin = urlparse(origin.strip())
            if (
                parsed_origin.scheme != "https"
                or not parsed_origin.netloc
                or parsed_origin.hostname in {"localhost", "127.0.0.1", "::1"}
                or parsed_origin.hostname is None
                or any(marker in parsed_origin.hostname.lower() for marker in ("your-domain", "example", "placeholder", "replace"))
            ):
                problems.append("CORS_ORIGINS must contain valid HTTPS production origins")
                break

    if problems:
        raise RuntimeError("Invalid production configuration: " + ", ".join(problems))
