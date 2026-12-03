from functools import lru_cache
import os
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_database_url() -> str:
    if os.getenv("RENDER") and not os.getenv("DATABASE_URL"):
        return "sqlite:///./taskapi.db"
    return "postgresql+psycopg://taskapi:taskapi_secret@localhost:5432/taskapi_db"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    app_name: str = "Mini AI Assistant API"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = False

    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    # Database
    database_url: str = Field(default_factory=_default_database_url)

    # Optional single-service static frontend hosting (used in cloud deploys like Render)
    serve_frontend: bool = False
    frontend_dist_dir: str = "../frontend/dist"

    # JWT
    jwt_secret_key: str = "dev-secret-change-in-production-at-least-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    # AI Provider
    ai_provider: Literal["auto", "openai", "gemini", "free", "mock"] = "auto"
    allow_free_ai: bool = True
    allow_mock_fallback: bool = True

    free_ai_url: str = "https://text.pollinations.ai/openai"
    free_ai_model: str = "openai"

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    ai_timeout_seconds: float = 30.0
    ai_system_prompt: str = (
        "You are a helpful, concise, and accurate AI assistant. "
        "Provide clear and well-structured answers."
    )

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        url = v.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg" not in url.split("://", 1)[0]:
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @field_validator("cors_origins")
    @classmethod
    def normalize_cors(cls, v: str) -> str:
        return v.strip()

    def get_cors_origin_list(self) -> list[str]:
        if not self.cors_origins:
            return []
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
