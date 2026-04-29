from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Myan Myan Backend"
    api_version: str = "0.1.0"
    environment: str = "local"
    log_level: str = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    database_url: str = "sqlite+aiosqlite:///./myanmyan.db"
    sentry_dsn: str | None = None
    sentry_traces_sample_rate: float = 0.0

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24

    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:3000/auth/google/callback"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="MYANMYAN_",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
