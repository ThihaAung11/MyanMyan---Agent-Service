import httpx

from src.infrastructure.mail.resend import EmailDeliveryError, ResendMailService
from src.shared.config import get_settings


async def test_resend_send_otp_email_posts_expected_payload() -> None:
    settings = get_settings()
    settings.resend_api_key = "test-key"
    captured: dict[str, object] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers["Authorization"]
        captured["payload"] = request.read().decode()
        return httpx.Response(200, json={"id": "email_123"})

    client = httpx.AsyncClient(
        base_url="https://api.resend.test",
        transport=httpx.MockTransport(handler),
    )
    try:
        email_id = await ResendMailService(client=client).send_otp_email(
            to_email="owner@example.com",
            otp_code="123456",
            purpose="account creation",
            expires_minutes=10,
        )
    finally:
        await client.aclose()
        settings.resend_api_key = ""

    assert email_id == "email_123"
    assert captured["url"] == "https://api.resend.test/emails"
    assert captured["authorization"] == "Bearer test-key"
    assert "owner@example.com" in str(captured["payload"])
    assert "123456" in str(captured["payload"])


async def test_resend_requires_api_key() -> None:
    settings = get_settings()
    previous_key = settings.resend_api_key
    settings.resend_api_key = ""

    try:
        try:
            await ResendMailService().send_email(
                to_email="owner@example.com",
                subject="Subject",
                html="<p>Hello</p>",
                text="Hello",
            )
        except EmailDeliveryError as error:
            assert str(error) == "Resend API key is not configured"
        else:
            raise AssertionError("Expected EmailDeliveryError")
    finally:
        settings.resend_api_key = previous_key
