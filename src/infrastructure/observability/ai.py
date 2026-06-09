import os
from collections.abc import Mapping
from typing import Any

from src.shared.config import Settings, get_settings


SENSITIVE_KEY_PARTS = (
    "api_key",
    "authorization",
    "cookie",
    "otp",
    "password",
    "secret",
    "token",
)


def configure_ai_observability(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    provider = settings.ai_tracing_provider.strip().lower()

    if provider != "langsmith":
        os.environ.setdefault("LANGSMITH_TRACING", "false")
        return

    if not settings.langsmith_tracing_enabled:
        os.environ["LANGSMITH_TRACING"] = "false"
        return

    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint
    if settings.langsmith_api_key:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key


def summarize_safe_payload(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    if payload is None:
        return {}
    return {str(key): _safe_value(str(key), value) for key, value in payload.items()}


def _safe_value(key: str, value: Any) -> Any:
    normalized_key = key.lower()
    if any(part in normalized_key for part in SENSITIVE_KEY_PARTS):
        return "[REDACTED]"
    if isinstance(value, Mapping):
        return summarize_safe_payload(value)
    if isinstance(value, list):
        return [_safe_value(key, item) for item in value[:20]]
    if isinstance(value, tuple):
        return [_safe_value(key, item) for item in value[:20]]
    if isinstance(value, str):
        return value if len(value) <= 500 else f"{value[:500]}..."
    return value
