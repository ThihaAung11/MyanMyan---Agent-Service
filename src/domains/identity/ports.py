from typing import Protocol

from src.domains.identity.entities import AuthenticatedPrincipal, User
from src.domains.identity.schemas import GoogleOAuthCallbackRequest, GoogleOAuthProfile


class OAuthClient(Protocol):
    def build_authorization_url(self) -> str:
        ...

    async def exchange_code(self, payload: GoogleOAuthCallbackRequest) -> GoogleOAuthProfile:
        ...


class TokenService(Protocol):
    def create_access_token(self, principal: AuthenticatedPrincipal) -> str:
        ...

    def verify_access_token(self, token: str) -> AuthenticatedPrincipal | None:
        ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str:
        ...

    def verify(self, password: str, password_hash: str) -> bool:
        ...


class UserRepository(Protocol):
    async def get_by_email(self, email: str) -> User | None:
        ...

    async def upsert_google_user(self, profile: GoogleOAuthProfile) -> User:
        ...
