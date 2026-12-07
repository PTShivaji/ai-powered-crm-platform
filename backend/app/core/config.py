"""Application settings loaded from environment variables (never hardcode secrets)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Nimbus CRM API"
    environment: str = "development"

    # Database
    database_url: str = "postgresql+psycopg://crm:crm_password@localhost:5432/crm"

    # Auth
    jwt_secret: str = Field(default="dev-only-insecure-secret-change-me-0123456789", min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # Comma-separated list of allowed CORS origins
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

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

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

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
