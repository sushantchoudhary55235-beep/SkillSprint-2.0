import pytest
from app.core.config import settings
from app.core.supabase_jwt import get_jwks_client, SupabaseJwksError


def test_real_snippet() -> None:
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


def test_real_snippet_try_finally() -> None:
    # Exact copy of the test as written in the real module.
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
