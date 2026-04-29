from src.domains.identity.entities import AuthenticatedPrincipal
from src.domains.identity.schemas import (
    ForgotPasswordRequest,
    GoogleOAuthCallbackRequest,
    GoogleOAuthProfile,
    LoginRequest,
    RegisterRequest,
)
from src.domains.identity.service import AuthService
from src.domains.identity.value_objects import UserRole


class FakeOAuthClient:
    def build_authorization_url(self) -> str:
        return "https://example.test/oauth"

    async def exchange_code(self, payload: GoogleOAuthCallbackRequest) -> GoogleOAuthProfile:
        return GoogleOAuthProfile(
            provider_subject="google-user-1",
            email="owner@example.com",
            full_name="Business Owner",
        )


class FakeTokenService:
    def create_access_token(self, principal: AuthenticatedPrincipal) -> str:
        return f"token:{principal.user_id}:{principal.role.value}"

    def verify_access_token(self, token: str) -> AuthenticatedPrincipal | None:
        return None


class FakePasswordHasher:
    def hash(self, password: str) -> str:
        return f"hashed:{password}"

    def verify(self, password: str, password_hash: str) -> bool:
        return password_hash == f"hashed:{password}"


def make_service() -> AuthService:
    return AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
    )


def test_start_google_login_returns_authorization_url() -> None:
    response = make_service().start_google_login()

    assert response.authorization_url == "https://example.test/oauth"


async def test_complete_google_login_returns_business_owner_session() -> None:
    response = await make_service().complete_google_login(
        GoogleOAuthCallbackRequest(
            code="code",
            redirect_uri="http://localhost:3000/auth/google/callback",
        )
    )

    assert response.user_id == "google:google-user-1"
    assert response.email == "owner@example.com"
    assert response.role == UserRole.BUSINESS_OWNER
    assert response.access_token == "token:google:google-user-1:business_owner"


async def test_register_returns_business_owner_session() -> None:
    response = await make_service().register(
        RegisterRequest(
            email="owner@example.com",
            password="strong-password",
            full_name="Business Owner",
        )
    )

    assert response.user_id == "email:owner@example.com"
    assert response.email == "owner@example.com"
    assert response.role == UserRole.BUSINESS_OWNER


async def test_login_returns_business_owner_session() -> None:
    response = await make_service().login(
        LoginRequest(email="owner@example.com", password="strong-password")
    )

    assert response.user_id == "email:owner@example.com"
    assert response.email == "owner@example.com"
    assert response.role == UserRole.BUSINESS_OWNER


async def test_forgot_password_uses_non_enumerating_response() -> None:
    response = await make_service().request_password_reset(
        ForgotPasswordRequest(email="missing@example.com")
    )

    assert response.message == "If the email exists, password reset instructions will be sent."
