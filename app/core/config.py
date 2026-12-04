"""Application settings, loaded from environment variables / the .env file."""
from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    secret_key: str = "change-me-in-dot-env"

    # Runtime DB (role general_user) and migration DB (role admin).
    database_url: str
    migration_database_url: str | None = None
    test_database_url: str | None = None

    current_semester: str
    session_max_age_seconds: int = 8 * 60 * 60
    timezone_display: str = "Asia/Kolkata"
    paper_ordering_api_url: str = ""

    @field_validator("database_url", "migration_database_url", "test_database_url")
    @classmethod
    def _use_psycopg2_driver(cls, v: str | None) -> str | None:
        """Accept plain postgresql:// URLs and select the psycopg2 driver explicitly."""
        if v and v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+psycopg2://", 1)
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
