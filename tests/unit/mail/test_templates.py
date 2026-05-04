from src.infrastructure.mail.templates import build_otp_email


def test_build_otp_email_contains_safe_code_and_expiry() -> None:
    content = build_otp_email(
        otp_code="123456",
        purpose="account creation",
        expires_minutes=10,
    )

    assert content.subject == "Your Myan Myan account creation code"
    assert "123456" in content.html
    assert "expires in 10 minutes" in content.text
    assert "<!doctype html>" in content.html
