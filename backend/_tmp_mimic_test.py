import sys

sys.path.insert(0, "backend")

import pytest
from app.core.config import settings
from app.core.supabase_jwt import get_jwks_client, SupabaseJwksError

original_url = settings.SUPABASE_URL
original_jwks_uri = settings.SUPABASE_JWKS_URI

settings.SUPABASE_URL = ""
settings.SUPABASE_JWKS_URI = ""

try:
    with pytest.raises(SupabaseJwksError, match="SUPABASE_JWKS_URI or SUPABASE_URL not configured"):
        get_jwks_client()
    print("MATCH_OK")
except Exception as exc:
    print("MATCH_FAILED", type(exc).__name__, repr(exc))
finally:
    settings.SUPABASE_URL = original_url
    settings.SUPABASE_JWKS_URI = original_jwks_uri
