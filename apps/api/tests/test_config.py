"""Production config guard (A0) — refuses to boot with an unsafe
combination instead of silently running insecure in prod."""

import pytest

from app.core.config import Settings


def test_refuses_default_jwt_secret_in_production():
    # _env_file=None: this is testing the validator in isolation, not
    # whatever real secret a local `.env` happens to carry — without it,
    # a developer's own non-default (but still placeholder) JWT_SECRET_KEY
    # on disk silently defeats the guard this test exists to check.
    with pytest.raises(ValueError, match="default JWT_SECRET_KEY"):
        Settings(_env_file=None, ENVIRONMENT="production", DEBUG=False)


def test_refuses_debug_true_in_production():
    with pytest.raises(ValueError, match="DEBUG=True"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            JWT_SECRET_KEY="a-real-production-secret",
            DEBUG=True,
        )


def test_production_boots_with_a_real_secret_and_debug_off():
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        JWT_SECRET_KEY="a-real-production-secret",
        DEBUG=False,
    )
    assert settings.ENVIRONMENT == "production"


def test_cors_origins_accepts_comma_separated_env_value(monkeypatch):
    # The real bug this guards: a plain env value (not JSON) used to crash
    # pydantic-settings at boot because the field is typed List[str].
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", "https://a.com,https://b.com")
    settings = Settings()
    assert settings.BACKEND_CORS_ORIGINS == ["https://a.com", "https://b.com"]


def test_cors_origins_still_accepts_json_list_env_value(monkeypatch):
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", '["https://a.com", "https://b.com"]')
    settings = Settings()
    assert settings.BACKEND_CORS_ORIGINS == ["https://a.com", "https://b.com"]
