"""Application settings loaded from environment variables (never hardcode secrets)."""

from functools import lru_cache

from pydantic import Field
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

    # AI. When no API key is configured the AI endpoints run in a clearly labeled demo mode.
    anthropic_api_key: str | None = None
    ai_model: str = "claude-opus-5-5"
    ai_effort: str = "low"
    ai_timeout_seconds: float = 60.0

    # Startup behaviour
    seed_demo_data: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def ai_live(self) -> bool:
        return bool(self.anthropic_api_key and self.anthropic_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
