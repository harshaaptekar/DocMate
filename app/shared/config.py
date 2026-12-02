"""Application settings, loaded from environment variables (Twelve-Factor)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration in one typed object. Every field can be set via env or `.env`."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    app_name: str = "docmate"
    environment: Literal["local", "test", "prod"] = "local"
    log_level: str = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # Data stores
    database_url: str = "postgresql+asyncpg://docmate:docmate@localhost:5432/docmate"
    cache_url: str = Field(
        default="redis://localhost:6379/0",
        description='Valkey/Redis URL, or "memory://" for an in-process store (tests only).',
    )

    # Rate limiting (token bucket per client)
    rate_limit_capacity: int = Field(default=60, gt=0, description="Max burst size.")
    rate_limit_refill_per_second: float = Field(default=1.0, gt=0)

    # AI (any OpenAI-compatible API: OpenAI, Control Center, Ollama)
    ai_base_url: str = "https://api.openai.com/v1"
    ai_api_key: SecretStr | None = None
    ai_chat_model: str = "gpt-4.1-mini"
    ai_embedding_model: str = "text-embedding-3-small"
    ai_timeout_seconds: float = 60.0

    @property
    def is_prod(self) -> bool:
        return self.environment == "prod"


@lru_cache
def get_settings() -> Settings:
    return Settings()
