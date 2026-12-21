"""
Supabase JWT Verification

Verifies Supabase-issued JWTs and extracts the authenticated user identity.
Supports both JWKS-based asymmetric verification (RS256/ES256) and legacy
HS256 verification during migration.

JWKS verification fetches public keys from the Supabase JWKS endpoint and
caches them for performance. Key rotation is handled automatically.
"""

import time
from typing import Optional, Dict, List
from uuid import UUID

import jwt
import httpx
from jwt import PyJWK, PyJWKClient, PyJWKSet

from app.core.config import settings

# Default Supabase Auth audience value
DEFAULT_SUPABASE_AUDIENCE = "authenticated"


class SupabaseJwtError(Exception):
    """Supabase JWT verification failed."""
    pass


class LegacyTokenError(Exception):
    """Legacy application JWT verification failed."""
    pass


class SupabaseJwksError(SupabaseJwtError):
    """JWKS retrieval or key resolution failed."""
    pass


# ---------------------------------------------------------------------------
# JWKS Client with caching
# ---------------------------------------------------------------------------

class SupabaseJwksClient:
    """Client for fetching and caching Supabase JWKS public keys.

    Uses PyJWKClient for automatic key caching and rotation support.
    Keys are cached in memory and refreshed automatically on key ID mismatch.
    """

    def __init__(
        self,
        jwks_uri: str,
        cache_timeout: int = 300,
        request_options: Optional[Dict] = None,
    ):
        """
        Initialize the JWKS client.

        Args:
            jwks_uri: The JWKS endpoint URL (e.g., https://<project>.supabase.co/auth/v1/jwks)
            cache_timeout: Seconds to cache keys before refresh (default 5 minutes)
            request_options: Optional httpx request options for custom headers/timeout
        """
        self.jwks_uri = jwks_uri
        self.cache_timeout = cache_timeout
        self.request_options = request_options or {}
        self._jwks_client: Optional[PyJWKClient] = None

    def _get_jwks_client(self) -> PyJWKClient:
        """Lazy-initialize and return the PyJWKClient."""
        if self._jwks_client is None:
            self._jwks_client = PyJWKClient(
                self.jwks_uri,
                cache_timeout=self.cache_timeout,
                options=self.request_options,
            )
        return self._jwks_client

    def get_signing_key(self, kid: str) -> PyJWK:
        """
        Get the signing key for a given key ID.

        Args:
            kid: The key ID from the JWT header

        Returns:
            The PyJWK signing key

        Raises:
            SupabaseJwksError: If the key cannot be retrieved or resolved
        """
        try:
            jwks_client = self._get_jwks_client()
            signing_key = jwks_client.get_signing_key(kid)
            if signing_key is None:
                raise SupabaseJwksError(f"Signing key not found for kid: {kid}")
            return signing_key
        except SupabaseJwksError:
            raise
        except Exception as exc:
            raise SupabaseJwksError(f"Failed to get signing key: {exc}")

    def get_signing_key_from_jwt(self, token: str) -> PyJWK:
        """
        Extract the key ID from a JWT and get the corresponding signing key.

        Args:
            token: The JWT token

        Returns:
            The PyJWK signing key

        Raises:
            SupabaseJwksError: If the key ID cannot be extracted or the key cannot be retrieved
        """
        try:
            jwks_client = self._get_jwks_client()
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            if signing_key is None:
                raise SupabaseJwksError("Could not extract signing key from JWT")
            return signing_key
        except SupabaseJwksError:
            raise
        except Exception as exc:
            raise SupabaseJwksError(f"Failed to get signing key from JWT: {exc}")


# Module-level JWKS client instance (lazy-initialized)
_jwks_client: Optional[SupabaseJwksClient] = None


def get_jwks_client() -> SupabaseJwksClient:
    """Get or create the module-level JWKS client."""
    global _jwks_client
    if _jwks_client is None:
        jwks_uri = settings.SUPABASE_JWKS_URI
        if not jwks_uri:
            # Fallback to default JWKS URI construction from SUPABASE_URL
            supabase_url = settings.SUPABASE_URL
            if supabase_url:
                # Remove trailing slash if present
                supabase_url = supabase_url.rstrip("/")
                jwks_uri = f"{supabase_url}/auth/v1/jwks"
            else:
                raise SupabaseJwksError(
                    "SUPABASE_JWKS_URI or SUPABASE_URL not configured"
                )
        _jwks_client = SupabaseJwksClient(jwks_uri)
    return _jwks_client


def _now_seconds() -> int:
    return int(time.time())


def verify_supabase_token(token: str) -> Dict[str, object]:
    """
    Verify a Supabase Auth JWT and return its payload.

    Uses JWKS-based asymmetric verification (RS256/ES256) when
    SUPABASE_URL or SUPABASE_JWKS_URI is configured. Falls back to
    HS256 verification with SUPABASE_JWT_SECRET for backward compatibility
    during migration.

    Raises SupabaseJwtError when verification fails or Supabase is
    not configured.
    """
    # Try JWKS verification first if Supabase URL is configured
    if settings.SUPABASE_URL or settings.SUPABASE_JWKS_URI:
        try:
            return _verify_supabase_token_jwks(token)
        except SupabaseJwtError:
            # If JWKS verification fails, fall through to HS256
            pass

    # Fallback to HS256 with JWT secret
    if settings.SUPABASE_JWT_SECRET:
        return _verify_supabase_token_hs256(token)

    raise SupabaseJwtError("Supabase JWT verification is not configured")


def _verify_supabase_token_jwks(token: str) -> Dict[str, object]:
    """
    Verify a Supabase JWT using JWKS-based asymmetric verification.

    Supports RS256 and ES256 algorithms. Validates issuer, audience,
    expiration, and required claims.
    """
    jwks_client = get_jwks_client()

    try:
        # Get signing key from JWT (handles kid extraction and key lookup)
        signing_key = jwks_client.get_signing_key_from_jwt(token)

        # Decode and verify the token
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            options={
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True,
                "require": ["exp", "iat", "sub"],
            },
            issuer=settings.SUPABASE_JWT_ISSUER or None,
            audience=settings.SUPABASE_JWT_AUDIENCE or DEFAULT_SUPABASE_AUDIENCE,
        )

        return payload

    except jwt.ExpiredSignatureError:
        raise SupabaseJwtError("Supabase JWT has expired")
    except jwt.InvalidIssuerError:
        raise SupabaseJwtError("Supabase JWT issuer mismatch")
    except jwt.InvalidAudienceError:
        raise SupabaseJwtError("Supabase JWT audience mismatch")
    except jwt.InvalidSignatureError:
        raise SupabaseJwtError("Supabase JWT signature verification failed")
    except jwt.MissingRequiredClaimError as exc:
        raise SupabaseJwtError(f"Supabase JWT missing required claim: {exc}")
    except SupabaseJwksError:
        raise
    except jwt.PyJWError as exc:
        raise SupabaseJwtError(f"Supabase JWT verification failed: {exc}")


def _verify_supabase_token_hs256(token: str) -> Dict[str, object]:
    """
    Verify a Supabase JWT using HS256 symmetric verification.

    Legacy verification path using SUPABASE_JWT_SECRET.
    Used during migration or when JWKS is not available.
    """
    if not settings.SUPABASE_JWT_SECRET:
        raise SupabaseJwtError("SUPABASE_JWT_SECRET not configured for HS256 verification")

    try:
        payload = jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            options={
                "verify_signature": True,
                "verify_exp": True,
                "require": ["exp", "iat", "sub"],
            },
            issuer=settings.SUPABASE_JWT_ISSUER or None,
            audience=settings.SUPABASE_JWT_AUDIENCE or DEFAULT_SUPABASE_AUDIENCE,
        )
    except jwt.ExpiredSignatureError:
        raise SupabaseJwtError("Supabase JWT has expired")
    except jwt.InvalidIssuerError:
        raise SupabaseJwtError("Supabase JWT issuer mismatch")
    except jwt.InvalidAudienceError:
        raise SupabaseJwtError("Supabase JWT audience mismatch")
    except jwt.InvalidSignatureError:
        raise SupabaseJwtError("Supabase JWT signature verification failed")
    except jwt.MissingRequiredClaimError as exc:
        raise SupabaseJwtError(f"Supabase JWT missing required claim: {exc}")
    except jwt.PyJWError as exc:
        raise SupabaseJwtError(f"Supabase JWT verification failed: {exc}")

    return payload


def verify_legacy_token(token: str) -> Dict[str, object]:
    """
    Verify a legacy application JWT (signed with JWT_SECRET_KEY).

    This supports the transition period: tokens issued by the previous
    AuthService.create_access_token() path remain valid until all users
    have migrated to Supabase Auth.

    Validates issuer and audience when configured, matching Supabase
    verification behavior.
    """
    if not settings.JWT_SECRET_KEY:
        raise LegacyTokenError("Legacy JWT verification is not configured")

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={
                "verify_signature": True,
                "verify_exp": True,
                "require": ["exp", "iat", "sub"],
            },
            issuer=settings.LEGACY_JWT_ISSUER or None,
            audience=settings.LEGACY_JWT_AUDIENCE or None,
        )
    except jwt.ExpiredSignatureError:
        raise LegacyTokenError("Legacy JWT has expired")
    except jwt.InvalidIssuerError:
        raise LegacyTokenError("Legacy JWT issuer mismatch")
    except jwt.InvalidAudienceError:
        raise LegacyTokenError("Legacy JWT audience mismatch")
    except jwt.InvalidSignatureError:
        raise LegacyTokenError("Legacy JWT signature verification failed")
    except jwt.MissingRequiredClaimError as exc:
        raise LegacyTokenError(f"Legacy JWT missing required claim: {exc}")
    except jwt.PyJWError as exc:
        raise LegacyTokenError(f"Legacy JWT verification failed: {exc}")

    return payload


def extract_supabase_user_id(payload: Dict[str, object]) -> UUID:
    """Extract the Supabase Auth user id (sub claim) from a verified payload."""
    sub = payload.get("sub")
    if not sub:
        raise SupabaseJwtError("Supabase JWT missing sub claim")
    try:
        return UUID(str(sub))
    except (TypeError, ValueError) as exc:
        raise SupabaseJwtError(f"Supabase JWT sub is not a valid UUID: {exc}")


def extract_legacy_user_id(payload: Dict[str, object]) -> UUID:
    """Extract the application user id (sub claim) from a legacy payload."""
    sub = payload.get("sub")
    if not sub:
        raise LegacyTokenError("Legacy JWT missing sub claim")
    try:
        return UUID(str(sub))
    except (TypeError, ValueError) as exc:
        raise LegacyTokenError(f"Legacy JWT sub is not a valid UUID: {exc}")
