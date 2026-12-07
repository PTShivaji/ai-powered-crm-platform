"""Application settings loaded from environment variables (never hardcode secrets)."""

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", populate_by_name=True)

    app_name: str = "Nimbus CRM API"
    environment: str = "development"

    # Database. DATABASE_URL (environment or backend/.env) wins; LOCAL_DATABASE_URL is the fallback
    # docker-compose provides for the local PostgreSQL container.
    database_url: str = Field(
        default="postgresql+psycopg://crm:crm_password@localhost:5432/crm",
        validation_alias=AliasChoices("DATABASE_URL", "LOCAL_DATABASE_URL"),
    )
    # libpq sslmode. None = keep any sslmode in the URL; Supabase hosts default to "require".
    database_sslmode: Literal["disable", "allow", "prefer", "require", "verify-ca", "verify-full"] | None = None
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_max_overflow: int = Field(default=10, ge=0, le=50)
    # Create missing tables at startup (never alters existing ones). None = on, except in production,
    # where the app only verifies that the tables exist.
    auto_create_tables: bool | None = None

    # Auth
    jwt_secret: str = Field(default="dev-only-insecure-secret-change-me-0123456789", min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # Comma-separated list of allowed CORS origins
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    # Optional regex for extra origins, e.g. Vercel preview URLs: ^https://nimbus-crm-[a-z0-9-]+\.vercel\.app$
    cors_origin_regex: str | None = None

    # AI. The key is read from the backend environment / backend/.env only; it is never sent to the browser.
    # When no key is configured the AI endpoints run in a clearly labeled demo mode.
    anthropic_api_key: SecretStr | None = None
    ai_model: str = "claude-opus-5-5"
    ai_effort: Literal["low", "medium", "high", "xhigh", "max"] = "low"
    ai_timeout_seconds: float = Field(default=45.0, gt=0, le=300)  # per attempt (read timeout)
    ai_connect_timeout_seconds: float = Field(default=5.0, gt=0, le=60)
    ai_max_retries: int = Field(default=1, ge=0, le=5)
    ai_max_output_tokens: int = Field(default=4000, ge=1024, le=16000)
    # When the live provider fails (timeout, outage, bad key...), serve a labeled demo response instead of an error.
    ai_fallback_to_demo: bool = True

    # Startup behaviour
    seed_demo_data: bool = True

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, v: str) -> str:
        """Accept the postgres:// / postgresql:// URLs that Supabase and Render show; use psycopg 3."""
        v = v.strip()
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @model_validator(mode="after")
    def _production_guards(self) -> "Settings":
        if self.is_production:
            secret = self.jwt_secret.lower()
            if any(marker in secret for marker in ("change-this", "change-me", "dev-only", "changeme")):
                raise ValueError("JWT_SECRET must be set to a strong random value in production")
            if self.database_url.startswith("sqlite"):
                raise ValueError("SQLite is not supported in production; set DATABASE_URL")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def create_tables_on_startup(self) -> bool:
        return (not self.is_production) if self.auto_create_tables is None else self.auto_create_tables

    @property
    def cors_origin_list(self) -> list[str]:
        # Browsers send Origin without a trailing slash; tolerate "https://app.vercel.app/" in config.
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def anthropic_key_value(self) -> str | None:
        """The configured key, or None when unset, blank or still the .env.example placeholder."""
        if self.anthropic_api_key is None:
            return None
        key = self.anthropic_api_key.get_secret_value().strip()
        if not key or key.lower().startswith(("your-", "replace", "changeme", "<")):
            return None
        return key

    @property
    def ai_live(self) -> bool:
        return self.anthropic_key_value is not None


@lru_cache
def get_settings() -> Settings:
    return Settings()
