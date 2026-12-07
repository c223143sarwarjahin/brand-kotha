import json
from typing import Annotated

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Not a real credential — the one placeholder value the production guard
# below refuses to boot with. bandit's B105 flags the comparison as a
# "hardcoded password" without that context.
_INSECURE_DEV_JWT_SECRET = "default_insecure_development_secret_key_change_me_in_prod"  # nosec B105


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General Project Info
    APP_NAME: str = "BrandKotha"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # CORS Origins — accepted as a JSON list ( ["a","b"] ) or a plain
    # comma-separated string (A=a,b). `NoDecode` stops pydantic-settings
    # from trying to JSON-decode the raw env value itself (which crashes
    # at boot on a plain, non-JSON value for a list[str] field, before
    # our own validator below ever gets a chance to run).
    BACKEND_CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, raw: object) -> object:
        if isinstance(raw, str):
            raw = raw.strip()
            if raw.startswith("["):
                return json.loads(raw)
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        return raw

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://brandkotha_user:brandkotha_secret_password@localhost:5432/brandkotha_db"
    SYNC_DATABASE_URL: str = (
        "postgresql://brandkotha_user:brandkotha_secret_password@localhost:5432/brandkotha_db"
    )

    # Redis — cache, refresh-token rotation/revocation, rate limiting,
    # WS tickets, settings cache, chat Pub/Sub fan-out (ADR 009: no Celery).
    REDIS_URL: str = "redis://localhost:6379/0"

    # Authentication & Security
    JWT_SECRET_KEY: str = _INSECURE_DEV_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS: int = 24
    PASSWORD_RESET_TOKEN_EXPIRE_HOURS: int = 1
    FRONTEND_URL: str = "http://localhost:3000"

    # ADR 008 — Argon2id parameters. Trial default is the OWASP minimum
    # (19 MiB / t=2 / p=1), sized for Render free's 0.1 CPU / 512 MB.
    # Raise via env vars only on hardware that can carry 64 MiB / t=3 / p=4;
    # the cost factor travels with the hash, so existing passwords rehash
    # transparently on next login.
    ARGON2_MEMORY_COST: int = 19456
    ARGON2_TIME_COST: int = 2
    ARGON2_PARALLELISM: int = 1

    # Media (A3 — MediaStorage protocol)
    MEDIA_PROVIDER: str = "local"
    MEDIA_LOCAL_PATH: str = "./media"
    S3_ENDPOINT_URL: str = ""
    S3_BUCKET: str = "brandkotha-media"
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""
    S3_REGION: str = "auto"

    # Email (A0 — EmailProvider protocol)
    EMAIL_PROVIDER: str = "console"
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    RESEND_API_KEY: str = ""
    BREVO_API_KEY: str = ""
    EMAIL_FROM: str = "no-reply@brandkotha.com"

    # Observability
    SENTRY_DSN: str = ""

    @model_validator(mode="after")
    def _guard_production_boot(self) -> "Settings":
        if self.ENVIRONMENT == "production":
            if self.JWT_SECRET_KEY == _INSECURE_DEV_JWT_SECRET:
                raise ValueError(
                    "Refusing to boot: ENVIRONMENT=production with the default JWT_SECRET_KEY. "
                    "Set a real secret (e.g. `openssl rand -hex 32`)."
                )
            if self.DEBUG:
                raise ValueError(
                    "Refusing to boot: ENVIRONMENT=production with DEBUG=True. "
                    "DEBUG echoes every SQL statement and its parameters."
                )
        return self


settings = Settings()
