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


class OtpStore(Protocol):
    # Implemented by src.infrastructure.database.core.repository.SqlAlchemyOtpStore.
    async def create_pending_registration(
        self,
        *,
        email: str,
        full_name: str | None,
        password_hash: str,
        expires_minutes: int,
    ) -> None:
        ...

    async def get_pending_registration(self, *, email: str) -> object | None:
        ...

    async def complete_pending_registration(self, *, email: str) -> None:
        ...

    async def create_email_otp(
        self,
        *,
        email: str,
        purpose: str,
        otp_hash: str,
        expires_minutes: int,
    ) -> None:
        ...

    async def verify_email_otp(
        self,
        *,
        email: str,
        purpose: str,
        otp_code: str,
        password_hasher: PasswordHasher,
    ) -> bool:
        ...

    async def get_user_id_by_email(self, *, email: str) -> str | None:
        ...

    async def create_password_reset_token(
        self,
        *,
        user_id: str,
        token_hash: str,
        expires_minutes: int,
    ) -> None:
        ...

    async def verify_password_reset_token(
        self,
        *,
        reset_token: str,
        password_hasher: PasswordHasher,
    ) -> str | None:
        ...

    async def update_password(self, *, user_id: str, password_hash: str) -> None:
        ...


class MailService(Protocol):
    # Implemented by src.infrastructure.mail.resend.ResendMailService.
    async def send_otp_email(
        self,
        *,
        to_email: str,
        otp_code: str,
        purpose: str,
        expires_minutes: int,
    ) -> str:
        ...


class UserRepository(Protocol):
    # Implemented by src.infrastructure.database.identity.repository.SqlAlchemyUserRepository.
    async def get_by_email(self, email: str) -> User | None:
        ...

    async def get_password_hash(self, *, user_id: str) -> str | None:
        ...

    async def create_email_user(
        self,
        *,
        email: str,
        full_name: str | None,
        password_hash: str,
    ) -> User:
        ...

    async def upsert_google_user(self, profile: GoogleOAuthProfile) -> User:
        ...
