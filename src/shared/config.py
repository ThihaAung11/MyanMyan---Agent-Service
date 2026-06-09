from functools import lru_cache

from typing import Annotated

from pydantic import Field
from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Myan Myan Backend"
    api_version: str = "0.1.0"
    environment: str = "local"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_reload: bool = True
    log_level: str = "INFO"
    cors_origins: Annotated[
        list[str], NoDecode
    ] = Field(default_factory=lambda: ["http://localhost:3000"])
    database_url: str = "sqlite+aiosqlite:///./myanmyan.db"
    alembic_database_url: str = "sqlite+aiosqlite:///./myanmyan.db"
    sentry_dsn: str | None = None
    sentry_traces_sample_rate: float = 0.0
    ai_tracing_provider: str = "none"
    langsmith_tracing_enabled: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "myanmyan"
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    agent_db_tracing_enabled: bool = True
    agent_trace_sample_rate: float = 1.0
    embedding_provider: str = "fake"
    chat_provider: str = "fake"
    chat_model: str = "gpt-4.1-mini"
    llm_api_key: str = ""
    llm_base_url: str = ""
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    rag_top_k: int = 4
    rag_min_similarity: float = 0.75

    resend_api_key: str = ""
    resend_base_url: str = "https://api.resend.com"
    mail_from_email: str = "onboarding@resend.dev"
    mail_from_name: str = "Myan Myan"

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24
    registration_otp_expire_minutes: int = 10
    password_reset_otp_expire_minutes: int = 10
    password_reset_token_expire_minutes: int = 15
    local_storage_root: str = "/private/tmp/myanmyan-uploads"
    max_document_size_bytes: int = 10 * 1024 * 1024

    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:3000/auth/google/callback"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    model_config = SettingsConfigDict(
        env_file=".env.local",
        env_prefix="MYANMYAN_",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
