from app.core.config import settings
from app.core.supabase_jwt import get_jwks_client, SupabaseJwksError

original_url = settings.SUPABASE_URL
original_jwks_uri = settings.SUPABASE_JWKS_URI

try:
    settings.SUPABASE_URL = ""
    settings.SUPABASE_JWKS_URI = ""
    try:
        get_jwks_client()
        print("NO_ERROR")
    except SupabaseJwksError as exc:
        print("RAISED:", repr(exc))
        print("MESSAGE:", str(exc))
    except Exception as exc:
        print("OTHER_EXCEPTION:", type(exc).__name__, repr(exc))
finally:
    settings.SUPABASE_URL = original_url
    settings.SUPABASE_JWKS_URI = original_jwks_uri
