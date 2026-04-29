from urllib.parse import urlencode

import httpx

from src.domains.identity.schemas import GoogleOAuthCallbackRequest, GoogleOAuthProfile
from src.shared.config import get_settings


class GoogleOAuthClient:
    def build_authorization_url(self) -> str:
        settings = get_settings()
        query = urlencode(
            {
                "client_id": settings.google_client_id,
                "redirect_uri": settings.google_redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "access_type": "offline",
                "prompt": "consent",
            }
        )
        return f"https://accounts.google.com/o/oauth2/v2/auth?{query}"

    async def exchange_code(self, payload: GoogleOAuthCallbackRequest) -> GoogleOAuthProfile:
        settings = get_settings()
        async with httpx.AsyncClient(timeout=10) as client:
            token_response = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": payload.code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": payload.redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_response.raise_for_status()
            access_token = token_response.json()["access_token"]

            profile_response = await client.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            profile_response.raise_for_status()
            profile = profile_response.json()

        return GoogleOAuthProfile(
            provider_subject=profile["sub"],
            email=profile["email"],
            full_name=profile.get("name"),
            avatar_url=profile.get("picture"),
        )
