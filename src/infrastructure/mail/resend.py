import httpx

from src.infrastructure.mail.templates import build_otp_email
from src.shared.config import get_settings


class EmailDeliveryError(Exception):
    pass


class ResendMailService:
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.settings = get_settings()
        self.client = client

    async def send_otp_email(
        self,
        *,
        to_email: str,
        otp_code: str,
        purpose: str,
        expires_minutes: int,
    ) -> str:
        content = build_otp_email(
            otp_code=otp_code,
            purpose=purpose,
            expires_minutes=expires_minutes,
        )
        return await self.send_email(
            to_email=to_email,
            subject=content.subject,
            html=content.html,
            text=content.text,
        )

    async def send_email(
        self,
        *,
        to_email: str,
        subject: str,
        html: str,
        text: str,
    ) -> str:
        if not self.settings.resend_api_key:
            raise EmailDeliveryError("Resend API key is not configured")

        payload = {
            "from": self._from_address(),
            "to": [to_email],
            "subject": subject,
            "html": html,
            "text": text,
        }
        headers = {
            "Authorization": f"Bearer {self.settings.resend_api_key}",
            "Content-Type": "application/json",
        }

        if self.client is not None:
            response = await self.client.post("/emails", json=payload, headers=headers)
        else:
            async with httpx.AsyncClient(base_url=self.settings.resend_base_url, timeout=10) as client:
                response = await client.post("/emails", json=payload, headers=headers)

        if response.status_code >= 400:
            raise EmailDeliveryError("Resend email delivery failed")

        response_payload = response.json()
        return str(response_payload.get("id", ""))

    def _from_address(self) -> str:
        if self.settings.mail_from_name:
            return f"{self.settings.mail_from_name} <{self.settings.mail_from_email}>"
        return self.settings.mail_from_email
