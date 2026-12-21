import sys

sys.path.insert(0, "backend")

from app.core.config import settings
from app.core.supabase_jwt import get_jwks_client, SupabaseJwksError

print("before", repr(settings.SUPABASE_URL), repr(settings.SUPABASE_JWKS_URI))

orig_url = settings.SUPABASE_URL
orig_jwks = settings.SUPABASE_JWKS_URI

settings.SUPABASE_URL = ""
settings.SUPABASE_JWKS_URI = ""

print("set", repr(settings.SUPABASE_URL), repr(settings.SUPABASE_JWKS_URI))

try:
    try:
        get_jwks_client()
        print("NO_ERROR")
    except SupabaseJwksError as exc:
        print("RAISED", repr(exc), str(exc))
    except Exception as exc:
        print("OTHER", type(exc).__name__, repr(exc))
    finally:
        settings.SUPABASE_URL = orig_url
        settings.SUPABASE_JWKS_URI = orig_jwks
        print("restored", repr(settings.SUPABASE_URL), repr(settings.SUPABASE_JWKS_URI))
except Exception as exc:
    print("OUTER_OTHER", type(exc).__name__, repr(exc))
