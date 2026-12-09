"""Typed application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for the CodeScope API service."""

    model_config = SettingsConfigDict(
        env_file=("../../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "CodeScope API"
    service_name: str = "codescope-api"
    app_version: str = "0.1.0"
    database_url: str | None = None

    codescope_env: Literal["development", "test", "production"] = "development"
    codescope_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"],
    )
    cors_allow_credentials: bool = False

    codescope_workspace_root: Path | None = None
    ingestion_max_files: int = Field(default=5000, ge=1, le=100_000)
    ingestion_max_file_size_bytes: int = Field(default=1_048_576, ge=1, le=104_857_600)
    ingestion_max_depth: int = Field(default=25, ge=0, le=200)
    ingestion_max_entries_scanned: int = Field(default=25_000, ge=1, le=500_000)

    @field_validator("codescope_workspace_root", mode="before")
    @classmethod
    def parse_workspace_root(cls, value: object) -> Path | None:
        """Treat empty workspace strings as unset."""
        if value is None:
            return None
        if isinstance(value, Path):
            return value
        if isinstance(value, str):
            stripped = value.strip()
            return Path(stripped) if stripped else None
        raise ValueError("CODESCOPE_WORKSPACE_ROOT must be a filesystem path or empty.")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        """Accept either a list of origins or a comma-separated string."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                import json

                parsed = json.loads(stripped)
                if not isinstance(parsed, list) or not all(
                    isinstance(item, str) for item in parsed
                ):
                    raise ValueError("CORS_ORIGINS JSON value must be a list of strings.")
                return [item.strip() for item in parsed if item.strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            return [item.strip() for item in value if item.strip()]
        raise ValueError("CORS_ORIGINS must be a list of strings or a comma-separated string.")

    @model_validator(mode="after")
    def validate_cors_security(self) -> "Settings":
        """Reject insecure wildcard CORS combined with credentials."""
        if self.cors_allow_credentials and "*" in self.cors_origins:
            raise ValueError("Wildcard CORS origin '*' cannot be combined with allow_credentials.")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
