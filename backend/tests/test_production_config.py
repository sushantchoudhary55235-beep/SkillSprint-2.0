import pytest

from app.core.config import Settings, validate_production_settings


def production_settings(**overrides) -> Settings:
    values = {
        "APP_ENV": "production",
        "DEBUG": False,
        "AUTO_CREATE_SCHEMA": False,
        "DATABASE_URL": "postgresql+psycopg://app:secret@db.example.test/skillsprint",
        "JWT_SECRET_KEY": "a-secure-test-secret-with-over-32-bytes",
        "SUPABASE_URL": "https://project.supabase.co",
        "SUPABASE_ANON_KEY": "public-anon-key-from-test-project",
        "CORS_ORIGINS": ["https://app.skillsprint.org"],
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_valid_production_configuration_is_accepted():
    validate_production_settings(production_settings())


@pytest.mark.parametrize(
    ("override", "expected_message"),
    [
        ({"DEBUG": True}, "DEBUG must be false"),
        ({"AUTO_CREATE_SCHEMA": True}, "AUTO_CREATE_SCHEMA must be false"),
        ({"DATABASE_URL": "sqlite+aiosqlite:///local.db"}, "async PostgreSQL"),
        ({"JWT_SECRET_KEY": "short"}, "at least 32 bytes"),
        ({"SUPABASE_URL": "", "SUPABASE_JWKS_URI": "", "SUPABASE_JWT_SECRET": ""}, "Supabase JWT"),
        ({"SUPABASE_ANON_KEY": "REPLACE_WITH_PUBLIC_ANON_KEY"}, "SUPABASE_ANON_KEY"),
        ({"CORS_ORIGINS": ["*"]}, "valid HTTPS production origins"),
        ({"CORS_ORIGINS": ["http://localhost:5173"]}, "valid HTTPS production origins"),
    ],
)
def test_unsafe_production_configuration_fails_closed(override, expected_message):
    with pytest.raises(RuntimeError, match=expected_message):
        validate_production_settings(production_settings(**override))


def test_development_configuration_does_not_require_production_secrets():
    validate_production_settings(
        Settings(_env_file=None, APP_ENV="development", DATABASE_URL="sqlite+aiosqlite:///test.db")
    )
