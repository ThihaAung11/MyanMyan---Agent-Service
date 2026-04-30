from src.domains.identity.entities import AuthenticatedPrincipal, User
from src.domains.identity.ports import OAuthClient, PasswordHasher, TokenService
from src.domains.identity.schemas import (
    AuthSessionResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    GoogleOAuthCallbackRequest,
    GoogleOAuthStartResponse,
    LoginRequest,
    RegisterRequest,
)
from src.domains.identity.value_objects import UserRole, UserStatus
from src.shared.time import utc_now


class AuthService:
    def __init__(
        self,
        oauth_client: OAuthClient,
        token_service: TokenService,
        password_hasher: PasswordHasher,
    ) -> None:
        self.oauth_client = oauth_client
        self.token_service = token_service
        self.password_hasher = password_hasher

    async def register(self, payload: RegisterRequest) -> AuthSessionResponse:
        password_hash = self.password_hasher.hash(payload.password)
        user = self._temporary_user(
            user_id=f"email:{payload.email}",
            email=str(payload.email),
            full_name=payload.full_name,
        )
        # Persistence and duplicate-email checks are wired in the repository step.
        _ = password_hash
        return self._create_session(user)

    async def login(self, payload: LoginRequest) -> AuthSessionResponse:
        # Temporary scaffold until persisted password credentials are available.
        user = self._temporary_user(
            user_id=f"email:{payload.email}",
            email=str(payload.email),
            full_name=None,
        )
        return self._create_session(user)

    async def request_password_reset(
        self, payload: ForgotPasswordRequest
    ) -> ForgotPasswordResponse:
        # Always return the same message to avoid email enumeration.
        _ = payload
        return ForgotPasswordResponse(
            message="If the email exists, password reset instructions will be sent."
        )

    def start_google_login(self) -> GoogleOAuthStartResponse:
        return GoogleOAuthStartResponse(
            authorization_url=self.oauth_client.build_authorization_url()
        )

    async def complete_google_login(
        self, payload: GoogleOAuthCallbackRequest
    ) -> AuthSessionResponse:
        profile = await self.oauth_client.exchange_code(payload)
        user = self._temporary_user(
            user_id=f"google:{profile.provider_subject}",
            email=str(profile.email),
            full_name=profile.full_name,
            avatar_url=str(profile.avatar_url) if profile.avatar_url else None,
        )
        return self._create_session(user)

    def _temporary_user(
        self,
        user_id: str,
        email: str,
        full_name: str | None,
        avatar_url: str | None = None,
    ) -> User:
        # Temporary domain-level placeholder until database repository is wired.
        return User(
            id=user_id,
            email=email,
            full_name=full_name,
            avatar_file_id=None,
            avatar_url=avatar_url,
            role=UserRole.BUSINESS_OWNER,
            status=UserStatus.ACTIVE,
            created_at=utc_now(),
            updated_at=utc_now(),
        )

    def _create_session(self, user: User) -> AuthSessionResponse:
        principal = AuthenticatedPrincipal(
            user_id=user.id,
            email=user.email,
            role=user.role,
        )
        return AuthSessionResponse(
            access_token=self.token_service.create_access_token(principal),
            user_id=user.id,
            email=user.email,
            role=user.role,
        )
