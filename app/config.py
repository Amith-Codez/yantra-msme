"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for Yantra API, security limits, and Gemini adapter."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    app_version: str = "0.1.0"

    rate_limit_requests: int = Field(default=120, ge=1)  # one fleet refresh is ~10 calls
    rate_limit_window_seconds: int = Field(default=60, ge=1)
    max_body_bytes: int = Field(default=65536, ge=1024)
    static_cache_max_age_seconds: int = Field(default=3600, ge=0)

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "openai/gpt-oss-120b"
    ai_timeout_seconds: float = Field(default=8.0, gt=0)
    ai_cache_max_size: int = Field(default=128, ge=1)
    ai_cache_ttl_seconds: int = Field(default=3600, ge=1)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
