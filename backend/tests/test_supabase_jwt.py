"""
Tests for Supabase JWT verification.

Tests cover both JWKS-based asymmetric verification (RS256/ES256) and
legacy HS256 verification during migration.
"""

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock
from uuid import uuid4
import jwt as pyjwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa, ec
from cryptography.hazmat.backends import default_backend

from app.core.supabase_jwt import (
    SupabaseJwtError,
    LegacyTokenError,
    SupabaseJwksError,
    verify_supabase_token,
    verify_legacy_token,
    extract_supabase_user_id,
    extract_legacy_user_id,
    get_jwks_client,
    SupabaseJwksClient,
    DEFAULT_SUPABASE_AUDIENCE,
)


class TestLegacyTokenVerification:
    """Tests for legacy HS256 JWT verification."""

    def test_verify_legacy_token_valid(self):
        """Test valid legacy token verification."""
        from app.core.config import settings
        original_secret = settings.JWT_SECRET_KEY

        try:
            secret = "test_legacy_secret_key_for_testing_purposes_only"
            settings.JWT_SECRET_KEY = secret

            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "email": "test@example.com",
                "iat": now,
                "exp": now + 3600,
            }
            token = pyjwt.encode(payload, secret, algorithm="HS256")

            result = verify_legacy_token(token)
            assert result["sub"] == payload["sub"]
            assert result["email"] == payload["email"]
        finally:
            settings.JWT_SECRET_KEY = original_secret

    def test_verify_legacy_token_invalid_signature(self):
        """Test legacy token with invalid signature is rejected."""
        from app.core.config import settings
        original_secret = settings.JWT_SECRET_KEY

        try:
            settings.JWT_SECRET_KEY = "correct_secret_for_testing_purposes_only"

            payload = {
                "sub": str(uuid4()),
                "iat": int(datetime.now(timezone.utc).timestamp()),
                "exp": int(datetime.now(timezone.utc).timestamp()) + 3600,
            }
            # Sign with wrong secret
            token = pyjwt.encode(payload, "wrong_secret_for_testing_purposes_only_32_bytes", algorithm="HS256")

            with pytest.raises(LegacyTokenError):
                verify_legacy_token(token)
        finally:
            settings.JWT_SECRET_KEY = original_secret

    def test_verify_legacy_token_expired(self):
        """Test expired legacy token is rejected."""
        from app.core.config import settings
        original_secret = settings.JWT_SECRET_KEY

        try:
            settings.JWT_SECRET_KEY = "test_secret_for_testing_purposes_12345"

            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "iat": now - 7200,
                "exp": now - 3600,  # Expired 1 hour ago
            }
            token = pyjwt.encode(payload, "test_secret_for_testing_purposes_12345", algorithm="HS256")

            with pytest.raises(LegacyTokenError):
                verify_legacy_token(token)
        finally:
            settings.JWT_SECRET_KEY = original_secret

    def test_verify_legacy_token_missing_secret(self):
        """Test legacy verification fails when secret is not configured."""
        from app.core.config import settings
        original_secret = settings.JWT_SECRET_KEY

        try:
            settings.JWT_SECRET_KEY = ""

            token = pyjwt.encode(
                {"sub": str(uuid4())},
                "some_secret_for_testing_purposes_only_32_bytes",
                algorithm="HS256"
            )

            with pytest.raises(LegacyTokenError, match="not configured"):
                verify_legacy_token(token)
        finally:
            settings.JWT_SECRET_KEY = original_secret


class TestSupabaseJwtVerificationHS256:
    """Tests for Supabase JWT verification using HS256."""

    def test_verify_supabase_token_hs256_valid(self):
        """Test valid HS256 Supabase token verification."""
        from app.core.config import settings
        original_secret = settings.SUPABASE_JWT_SECRET
        original_issuer = settings.SUPABASE_JWT_ISSUER
        original_audience = settings.SUPABASE_JWT_AUDIENCE

        try:
            secret = "test_supabase_jwt_secret_for_testing"
            settings.SUPABASE_JWT_SECRET = secret
            settings.SUPABASE_JWT_ISSUER = "https://test.supabase.co/auth/v1"
            settings.SUPABASE_JWT_AUDIENCE = "authenticated"
            # Clear JWKS settings to force HS256 path
            settings.SUPABASE_URL = ""
            settings.SUPABASE_JWKS_URI = ""

            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "email": "test@example.com",
                "iss": "https://test.supabase.co/auth/v1",
                "aud": "authenticated",
                "iat": now,
                "exp": now + 3600,
            }
            token = pyjwt.encode(payload, secret, algorithm="HS256")

            result = verify_supabase_token(token)
            assert result["sub"] == payload["sub"]
            assert result["email"] == payload["email"]
        finally:
            settings.SUPABASE_JWT_SECRET = original_secret
            settings.SUPABASE_JWT_ISSUER = original_issuer
            settings.SUPABASE_JWT_AUDIENCE = original_audience

    def test_verify_supabase_token_hs256_invalid_signature(self):
        """Test HS256 token with invalid signature is rejected."""
        from app.core.config import settings
        original_secret = settings.SUPABASE_JWT_SECRET

        try:
            settings.SUPABASE_JWT_SECRET = "correct_secret_for_testing_purposes_only_32_bytes"
            settings.SUPABASE_URL = ""
            settings.SUPABASE_JWKS_URI = ""

            payload = {
                "sub": str(uuid4()),
                "iat": int(datetime.now(timezone.utc).timestamp()),
                "exp": int(datetime.now(timezone.utc).timestamp()) + 3600,
            }
            token = pyjwt.encode(payload, "wrong_secret_for_testing_purposes_only_32_bytes", algorithm="HS256")

            with pytest.raises(SupabaseJwtError):
                verify_supabase_token(token)
        finally:
            settings.SUPABASE_JWT_SECRET = original_secret

    def test_verify_supabase_token_hs256_expired(self):
        """Test expired HS256 token is rejected."""
        from app.core.config import settings
        original_secret = settings.SUPABASE_JWT_SECRET

        try:
            settings.SUPABASE_JWT_SECRET = "test_secret_for_testing_purposes_only_32_bytes"
            settings.SUPABASE_URL = ""
            settings.SUPABASE_JWKS_URI = ""

            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "iat": now - 7200,
                "exp": now - 3600,
            }
            token = pyjwt.encode(payload, "test_secret_for_testing_purposes_only_32_bytes", algorithm="HS256")

            with pytest.raises(SupabaseJwtError):
                verify_supabase_token(token)
        finally:
            settings.SUPABASE_JWT_SECRET = original_secret

    def test_verify_supabase_token_hs256_issuer_mismatch(self):
        """Test HS256 token with wrong issuer is rejected."""
        from app.core.config import settings
        original_secret = settings.SUPABASE_JWT_SECRET
        original_issuer = settings.SUPABASE_JWT_ISSUER

        try:
            settings.SUPABASE_JWT_SECRET = "test_secret_for_testing_purposes_only_32_bytes"
            settings.SUPABASE_JWT_ISSUER = "https://correct.supabase.co/auth/v1"
            settings.SUPABASE_URL = ""
            settings.SUPABASE_JWKS_URI = ""

            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "iss": "https://wrong.supabase.co/auth/v1",
                "iat": now,
                "exp": now + 3600,
            }
            token = pyjwt.encode(payload, "test_secret_for_testing_purposes_only_32_bytes", algorithm="HS256")

            with pytest.raises(SupabaseJwtError, match="issuer"):
                verify_supabase_token(token)
        finally:
            settings.SUPABASE_JWT_SECRET = original_secret
            settings.SUPABASE_JWT_ISSUER = original_issuer

    def test_verify_supabase_token_hs256_audience_mismatch(self):
        """Test HS256 token with wrong audience is rejected."""
        from app.core.config import settings
        original_secret = settings.SUPABASE_JWT_SECRET
        original_audience = settings.SUPABASE_JWT_AUDIENCE

        try:
            settings.SUPABASE_JWT_SECRET = "test_secret_for_testing_purposes_only_32_bytes"
            settings.SUPABASE_JWT_AUDIENCE = "authenticated"
            settings.SUPABASE_URL = ""
            settings.SUPABASE_JWKS_URI = ""

            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "aud": "wrong_audience",
                "iat": now,
                "exp": now + 3600,
            }
            token = pyjwt.encode(payload, "test_secret_for_testing_purposes_only_32_bytes", algorithm="HS256")

            with pytest.raises(SupabaseJwtError, match="audience"):
                verify_supabase_token(token)
        finally:
            settings.SUPABASE_JWT_SECRET = original_secret
            settings.SUPABASE_JWT_AUDIENCE = original_audience


class TestSupabaseJwksClient:
    """Tests for the Supabase JWKS client."""

    def test_jwks_client_initialization(self):
        """Test JWKS client can be initialized with URI."""
        client = SupabaseJwksClient("https://test.supabase.co/auth/v1/jwks")
        assert client.jwks_uri == "https://test.supabase.co/auth/v1/jwks"
        assert client.cache_timeout == 300

    def test_jwks_client_custom_cache_timeout(self):
        """Test JWKS client with custom cache timeout."""
        client = SupabaseJwksClient(
            "https://test.supabase.co/auth/v1/jwks",
            cache_timeout=600
        )
        assert client.cache_timeout == 600

    def test_jwks_client_missing_uri(self):
        """Test JWKS client raises error when URI is not configured."""
        from app.core.config import settings
        original_url = settings.SUPABASE_URL
        original_jwks_uri = settings.SUPABASE_JWKS_URI

        try:
            settings.SUPABASE_URL = ""
            settings.SUPABASE_JWKS_URI = ""

            with pytest.raises(SupabaseJwksError, match="SUPABASE_JWKS_URI or SUPABASE_URL not configured"):
                get_jwks_client()
        finally:
            settings.SUPABASE_URL = original_url
            settings.SUPABASE_JWKS_URI = original_jwks_uri


class TestSupabaseJwtVerificationJWKS:
    """Tests for JWKS-based Supabase JWT verification."""

    @pytest.fixture
    def rsa_key_pair(self):
        """Generate an RSA key pair for testing."""
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend()
        )
        return private_key

    @pytest.fixture
    def ec_key_pair(self):
        """Generate an EC key pair for testing."""
        private_key = ec.generate_private_key(
            ec.SECP256R1(),
            default_backend()
        )
        return private_key

    def test_verify_supabase_token_rs256_valid(self, rsa_key_pair):
        """Test valid RS256 JWT verification with JWKS."""
        from app.core.config import settings
        original_url = settings.SUPABASE_URL
        original_jwks_uri = settings.SUPABASE_JWKS_URI
        original_secret = settings.SUPABASE_JWT_SECRET
        original_issuer = settings.SUPABASE_JWT_ISSUER
        original_audience = settings.SUPABASE_JWT_AUDIENCE

        try:
            settings.SUPABASE_URL = "https://test.supabase.co"
            settings.SUPABASE_JWKS_URI = ""
            settings.SUPABASE_JWT_SECRET = ""
            settings.SUPABASE_JWT_ISSUER = "https://test.supabase.co/auth/v1"
            settings.SUPABASE_JWT_AUDIENCE = "authenticated"

            private_key = rsa_key_pair
            public_key = private_key.public_key()

            # Create a mock JWKS endpoint response
            jwks_mock = {
                "keys": [
                    {
                        "kty": "RSA",
                        "kid": "test-key-1",
                        "use": "sig",
                        "alg": "RS256",
                        "n": public_key.public_numbers().n.to_bytes(
                            (public_key.key_size + 7) // 8, 'big'
                        ).hex(),
                        "e": 65537,
                    }
                ]
            }

            # Generate JWT with RSA key
            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "email": "test@example.com",
                "iss": "https://test.supabase.co/auth/v1",
                "aud": "authenticated",
                "iat": now,
                "exp": now + 3600,
            }

            # Sign with RSA private key
            token = pyjwt.encode(
                payload,
                private_key,
                algorithm="RS256",
                headers={"kid": "test-key-1"}
            )

            # Mock the JWKS client to return our test key
            mock_signing_key = MagicMock()
            mock_signing_key.key = public_key

            with patch.object(SupabaseJwksClient, 'get_signing_key_from_jwt') as mock_get_key:
                mock_get_key.return_value = mock_signing_key

                result = verify_supabase_token(token)
                assert result["sub"] == payload["sub"]
                assert result["email"] == payload["email"]

        finally:
            settings.SUPABASE_URL = original_url
            settings.SUPABASE_JWKS_URI = original_jwks_uri
            settings.SUPABASE_JWT_SECRET = original_secret
            settings.SUPABASE_JWT_ISSUER = original_issuer
            settings.SUPABASE_JWT_AUDIENCE = original_audience

    def test_verify_supabase_token_es256_valid(self, ec_key_pair):
        """Test valid ES256 JWT verification with JWKS."""
        from app.core.config import settings
        original_url = settings.SUPABASE_URL
        original_jwks_uri = settings.SUPABASE_JWKS_URI
        original_secret = settings.SUPABASE_JWT_SECRET
        original_issuer = settings.SUPABASE_JWT_ISSUER
        original_audience = settings.SUPABASE_JWT_AUDIENCE

        try:
            settings.SUPABASE_URL = "https://test.supabase.co"
            settings.SUPABASE_JWKS_URI = ""
            settings.SUPABASE_JWT_SECRET = ""
            settings.SUPABASE_JWT_ISSUER = "https://test.supabase.co/auth/v1"
            settings.SUPABASE_JWT_AUDIENCE = "authenticated"

            private_key = ec_key_pair
            public_key = private_key.public_key()

            # Create a mock JWKS endpoint response for EC key
            jwks_mock = {
                "keys": [
                    {
                        "kty": "EC",
                        "kid": "test-ec-key-1",
                        "use": "sig",
                        "alg": "ES256",
                    }
                ]
            }

            # Generate JWT with EC private key
            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "email": "test@example.com",
                "iss": "https://test.supabase.co/auth/v1",
                "aud": "authenticated",
                "iat": now,
                "exp": now + 3600,
            }

            # Sign with EC private key
            token = pyjwt.encode(
                payload,
                private_key,
                algorithm="ES256",
                headers={"kid": "test-ec-key-1"}
            )

            # Mock the JWKS client to return our test key
            mock_signing_key = MagicMock()
            mock_signing_key.key = public_key

            with patch.object(SupabaseJwksClient, 'get_signing_key_from_jwt') as mock_get_key:
                mock_get_key.return_value = mock_signing_key

                result = verify_supabase_token(token)
                assert result["sub"] == payload["sub"]
                assert result["email"] == payload["email"]

        finally:
            settings.SUPABASE_URL = original_url
            settings.SUPABASE_JWKS_URI = original_jwks_uri
            settings.SUPABASE_JWT_SECRET = original_secret
            settings.SUPABASE_JWT_ISSUER = original_issuer
            settings.SUPABASE_JWT_AUDIENCE = original_audience

    def test_verify_supabase_token_unknown_kid(self, rsa_key_pair):
        """Test JWT with unknown key ID is rejected."""
        from app.core.config import settings
        original_url = settings.SUPABASE_URL
        original_jwks_uri = settings.SUPABASE_JWKS_URI
        original_secret = settings.SUPABASE_JWT_SECRET

        try:
            settings.SUPABASE_URL = "https://test.supabase.co"
            settings.SUPABASE_JWKS_URI = ""
            settings.SUPABASE_JWT_SECRET = ""

            private_key = rsa_key_pair

            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "iat": now,
                "exp": now + 3600,
            }

            # Sign with RSA key but use unknown kid
            token = pyjwt.encode(
                payload,
                private_key,
                algorithm="RS256",
                headers={"kid": "unknown-key-id"}
            )

            # Mock the JWKS client to raise error for unknown kid
            with patch.object(SupabaseJwksClient, 'get_signing_key_from_jwt') as mock_get_key:
                mock_get_key.side_effect = SupabaseJwksError("Signing key not found")

                with pytest.raises(SupabaseJwtError):
                    verify_supabase_token(token)

        finally:
            settings.SUPABASE_URL = original_url
            settings.SUPABASE_JWKS_URI = original_jwks_uri
            settings.SUPABASE_JWT_SECRET = original_secret

    def test_verify_supabase_token_jwks_fallback_to_hs256(self, rsa_key_pair):
        """Test JWKS verification fails and falls back to HS256."""
        from app.core.config import settings
        original_url = settings.SUPABASE_URL
        original_jwks_uri = settings.SUPABASE_JWKS_URI
        original_secret = settings.SUPABASE_JWT_SECRET
        original_issuer = settings.SUPABASE_JWT_ISSUER
        original_audience = settings.SUPABASE_JWT_AUDIENCE

        try:
            settings.SUPABASE_URL = "https://test.supabase.co"
            settings.SUPABASE_JWKS_URI = ""
            settings.SUPABASE_JWT_SECRET = "hs256_secret_for_testing_purposes"
            settings.SUPABASE_JWT_ISSUER = ""
            settings.SUPABASE_JWT_AUDIENCE = ""

            # Create a valid HS256 token (audience will be checked against default 'authenticated')
            now = int(datetime.now(timezone.utc).timestamp())
            payload = {
                "sub": str(uuid4()),
                "aud": "authenticated",  # Default audience
                "iat": now,
                "exp": now + 3600,
            }
            hs256_token = pyjwt.encode(payload, "hs256_secret_for_testing_purposes", algorithm="HS256")

            # Mock JWKS to fail, then HS256 should be used
            with patch.object(SupabaseJwksClient, 'get_signing_key_from_jwt') as mock_get_key:
                mock_get_key.side_effect = SupabaseJwksError("JWKS unavailable")

                result = verify_supabase_token(hs256_token)
                assert result["sub"] == payload["sub"]

        finally:
            settings.SUPABASE_URL = original_url
            settings.SUPABASE_JWKS_URI = original_jwks_uri
            settings.SUPABASE_JWT_SECRET = original_secret
            settings.SUPABASE_JWT_ISSUER = original_issuer
            settings.SUPABASE_JWT_AUDIENCE = original_audience

    def test_verify_supabase_token_no_config(self):
        """Test verification fails when no Supabase config is set."""
        from app.core.config import settings
        original_url = settings.SUPABASE_URL
        original_jwks_uri = settings.SUPABASE_JWKS_URI
        original_secret = settings.SUPABASE_JWT_SECRET

        try:
            settings.SUPABASE_URL = ""
            settings.SUPABASE_JWKS_URI = ""
            settings.SUPABASE_JWT_SECRET = ""

            token = pyjwt.encode(
                {"sub": str(uuid4())},
                "some_secret_for_testing_purposes_only_32_bytes",
                algorithm="HS256"
            )

            with pytest.raises(SupabaseJwtError, match="not configured"):
                verify_supabase_token(token)
        finally:
            settings.SUPABASE_URL = original_url
            settings.SUPABASE_JWKS_URI = original_jwks_uri
            settings.SUPABASE_JWT_SECRET = original_secret


class TestExtractUserId:
    """Tests for user ID extraction from JWT payloads."""

    def test_extract_supabase_user_id_valid(self):
        """Test extracting valid UUID from Supabase JWT payload."""
        payload = {"sub": str(uuid4())}
        user_id = extract_supabase_user_id(payload)
        assert user_id is not None

    def test_extract_supabase_user_id_invalid_uuid(self):
        """Test extracting invalid UUID raises error."""
        payload = {"sub": "not-a-valid-uuid"}

        with pytest.raises(SupabaseJwtError, match="not a valid UUID"):
            extract_supabase_user_id(payload)

    def test_extract_supabase_user_id_missing_sub(self):
        """Test extracting missing sub claim raises error."""
        payload = {"email": "test@example.com"}

        with pytest.raises(SupabaseJwtError, match="missing sub"):
            extract_supabase_user_id(payload)

    def test_extract_legacy_user_id_valid(self):
        """Test extracting valid UUID from legacy JWT payload."""
        payload = {"sub": str(uuid4())}
        user_id = extract_legacy_user_id(payload)
        assert user_id is not None

    def test_extract_legacy_user_id_invalid_uuid(self):
        """Test extracting invalid UUID raises error."""
        payload = {"sub": "not-a-valid-uuid"}

        with pytest.raises(LegacyTokenError, match="not a valid UUID"):
            extract_legacy_user_id(payload)

    def test_extract_legacy_user_id_missing_sub(self):
        """Test extracting missing sub claim raises error."""
        payload = {"user_id": "some-id"}

        with pytest.raises(LegacyTokenError, match="missing sub"):
            extract_legacy_user_id(payload)


class TestDefaultAudience:
    """Tests for default audience value."""

    def test_default_audience_constant(self):
        """Test default audience is 'authenticated'."""
        assert DEFAULT_SUPABASE_AUDIENCE == "authenticated"
