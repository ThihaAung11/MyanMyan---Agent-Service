import os

from src.infrastructure.observability.ai import configure_ai_observability, summarize_safe_payload
from src.shared.config import Settings


def test_configure_ai_observability_enables_langsmith(monkeypatch) -> None:
    for key in (
        "LANGSMITH_TRACING",
        "LANGSMITH_API_KEY",
        "LANGSMITH_PROJECT",
        "LANGSMITH_ENDPOINT",
    ):
        monkeypatch.delenv(key, raising=False)

    settings = Settings(
        ai_tracing_provider="langsmith",
        langsmith_tracing_enabled=True,
        langsmith_api_key="test-key",
        langsmith_project="myanmyan-test",
        langsmith_endpoint="https://example.langsmith.test",
    )

    configure_ai_observability(settings)

    assert os.environ["LANGSMITH_TRACING"] == "true"
    assert os.environ["LANGSMITH_API_KEY"] == "test-key"
    assert os.environ["LANGSMITH_PROJECT"] == "myanmyan-test"
    assert os.environ["LANGSMITH_ENDPOINT"] == "https://example.langsmith.test"


def test_configure_ai_observability_disables_langsmith_when_not_enabled(monkeypatch) -> None:
    monkeypatch.setenv("LANGSMITH_TRACING", "true")

    settings = Settings(
        ai_tracing_provider="langsmith",
        langsmith_tracing_enabled=False,
    )

    configure_ai_observability(settings)

    assert os.environ["LANGSMITH_TRACING"] == "false"


def test_summarize_safe_payload_redacts_sensitive_keys() -> None:
    summary = summarize_safe_payload(
        {
            "business_id": "business-1",
            "password": "secret",
            "otp_code": "123456",
            "nested": {"token": "secret-token", "safe": "ok"},
        }
    )

    assert summary["business_id"] == "business-1"
    assert summary["password"] == "[REDACTED]"
    assert summary["otp_code"] == "[REDACTED]"
    assert summary["nested"]["token"] == "[REDACTED]"
    assert summary["nested"]["safe"] == "ok"
