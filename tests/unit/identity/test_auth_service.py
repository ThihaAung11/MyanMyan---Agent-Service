from src.domains.identity.entities import AuthenticatedPrincipal
from src.domains.identity.schemas import (
    ForgotPasswordRequest,
    ForgotPasswordVerifyRequest,
    GoogleOAuthCallbackRequest,
    GoogleOAuthProfile,
    LoginRequest,
    RegisterResendOtpRequest,
    RegisterRequest,
    RegisterVerifyRequest,
    ResetPasswordRequest,
)
from src.domains.identity.service import AuthService
from src.domains.identity.value_objects import UserRole
from src.shared.errors import AppError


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


class FakeOtpStore:
    def __init__(self) -> None:
        self.pending: dict[str, object] | None = None
        self.created: list[dict[str, object]] = []
        self.should_verify = True
        self.user_id_by_email: str | None = "user-1"
        self.reset_token_hashes: list[str] = []
        self.updated_passwords: list[dict[str, str]] = []

    async def create_pending_registration(
        self,
        *,
        email: str,
        full_name: str | None,
        password_hash: str,
        expires_minutes: int,
    ) -> None:
        self.pending = {
            "email": email,
            "full_name": full_name,
            "password_hash": password_hash,
            "expires_minutes": expires_minutes,
        }

    async def get_pending_registration(self, *, email: str) -> object | None:
        return type("PendingRegistration", (), self.pending or {})() if self.pending else None

    async def complete_pending_registration(self, *, email: str) -> None:
        if self.pending:
            self.pending["completed"] = True

    async def create_email_otp(
        self,
        *,
        email: str,
        purpose: str,
        otp_hash: str,
        expires_minutes: int,
    ) -> None:
        self.created.append(
            {
                "email": email,
                "purpose": purpose,
                "otp_hash": otp_hash,
                "expires_minutes": expires_minutes,
            }
        )

    async def verify_email_otp(self, **kwargs) -> bool:
        return self.should_verify

    async def get_user_id_by_email(self, *, email: str) -> str | None:
        return self.user_id_by_email

    async def create_password_reset_token(
        self,
        *,
        user_id: str,
        token_hash: str,
        expires_minutes: int,
    ) -> None:
        self.reset_token_hashes.append(token_hash)

    async def verify_password_reset_token(self, **kwargs) -> str | None:
        return self.user_id_by_email if self.should_verify else None

    async def update_password(self, *, user_id: str, password_hash: str) -> None:
        self.updated_passwords.append({"user_id": user_id, "password_hash": password_hash})


class FakeUserRepository:
    def __init__(self) -> None:
        self.created: list[dict[str, str | None]] = []
        self.users_by_email: dict[str, object] = {}
        self.password_hashes_by_user_id: dict[str, str] = {}

    async def get_by_email(self, email: str) -> object | None:
        return self.users_by_email.get(email)

    async def get_password_hash(self, *, user_id: str) -> str | None:
        return self.password_hashes_by_user_id.get(user_id)

    async def create_email_user(
        self,
        *,
        email: str,
        full_name: str | None,
        password_hash: str,
    ) -> object:
        self.created.append(
            {
                "email": email,
                "full_name": full_name,
                "password_hash": password_hash,
            }
        )
        user = type(
            "User",
            (),
            {
                "id": "user-uuid-1",
                "email": email,
                "full_name": full_name,
                "avatar_file_id": None,
                "avatar_url": None,
                "role": UserRole.BUSINESS_OWNER,
                "status": "active",
            },
        )()
        self.users_by_email[email] = user
        self.password_hashes_by_user_id[user.id] = password_hash
        return user


class FakeMailService:
    def __init__(self) -> None:
        self.sent: list[dict[str, object]] = []

    async def send_otp_email(
        self,
        *,
        to_email: str,
        otp_code: str,
        purpose: str,
        expires_minutes: int,
    ) -> str:
        self.sent.append(
            {
                "to_email": to_email,
                "otp_code": otp_code,
                "purpose": purpose,
                "expires_minutes": expires_minutes,
            }
        )
        return "email-1"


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


async def test_register_creates_pending_registration_and_sends_otp() -> None:
    otp_store = FakeOtpStore()
    mail_service = FakeMailService()
    service = AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        otp_store=otp_store,
        mail_service=mail_service,
    )

    response = await service.register(
        RegisterRequest(
            email="owner@example.com",
            password="strong-password",
            full_name="Business Owner",
        )
    )

    assert response.message == "If the email can register, a verification code will be sent."
    assert otp_store.pending is not None
    assert otp_store.pending["email"] == "owner@example.com"
    assert otp_store.pending["password_hash"] == "hashed:strong-password"
    assert otp_store.created[0]["email"] == "owner@example.com"
    assert otp_store.created[0]["purpose"] == "registration"
    assert str(otp_store.created[0]["otp_hash"]).startswith("hashed:")
    assert mail_service.sent[0]["to_email"] == "owner@example.com"
    assert mail_service.sent[0]["purpose"] == "account creation"


async def test_resend_registration_otp_only_uses_existing_pending_registration() -> None:
    otp_store = FakeOtpStore()
    otp_store.pending = {"email": "owner@example.com", "full_name": "Owner"}
    mail_service = FakeMailService()
    service = AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        otp_store=otp_store,
        mail_service=mail_service,
    )

    response = await service.resend_registration_otp(
        RegisterResendOtpRequest(email="owner@example.com")
    )

    assert response.message == "If the email can register, a verification code will be sent."
    assert len(mail_service.sent) == 1


async def test_verify_registration_requires_valid_otp() -> None:
    otp_store = FakeOtpStore()
    otp_store.pending = {"email": "owner@example.com", "full_name": "Business Owner"}
    otp_store.should_verify = False
    service = AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        otp_store=otp_store,
        mail_service=FakeMailService(),
    )

    try:
        await service.verify_registration(
            RegisterVerifyRequest(
                email="owner@example.com",
                otp_code="000000",
            )
        )
    except AppError as error:
        assert error.message == "Invalid or expired verification code"
        assert error.code == "invalid_verification_code"
        assert error.status_code == 400
    else:
        raise AssertionError("Expected invalid OTP error")


async def test_verify_registration_requires_pending_registration() -> None:
    service = AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        otp_store=FakeOtpStore(),
        mail_service=FakeMailService(),
    )

    try:
        await service.verify_registration(
            RegisterVerifyRequest(
                email="owner@example.com",
                otp_code="123456",
            )
        )
    except AppError as error:
        assert error.message == "Invalid or expired registration"
        assert error.code == "invalid_registration"
        assert error.status_code == 400
    else:
        raise AssertionError("Expected invalid registration error")


async def test_verify_registration_returns_session_after_valid_otp() -> None:
    otp_store = FakeOtpStore()
    otp_store.pending = {
        "email": "owner@example.com",
        "full_name": "Business Owner",
        "password_hash": "hashed:strong-password",
    }
    user_repository = FakeUserRepository()
    response = await AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        otp_store=otp_store,
        mail_service=FakeMailService(),
        user_repository=user_repository,
    ).verify_registration(
        RegisterVerifyRequest(
            email="owner@example.com",
            otp_code="123456",
        )
    )

    assert response.user_id == "user-uuid-1"
    assert response.email == "owner@example.com"
    assert response.role == UserRole.BUSINESS_OWNER
    assert otp_store.pending["completed"] is True
    assert user_repository.created == [
        {
            "email": "owner@example.com",
            "full_name": "Business Owner",
            "password_hash": "hashed:strong-password",
        }
    ]


async def test_login_returns_business_owner_session() -> None:
    user_repository = FakeUserRepository()
    user = await user_repository.create_email_user(
        email="owner@example.com",
        full_name="Owner",
        password_hash="hashed:strong-password",
    )
    response = await AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        user_repository=user_repository,
    ).login(
        LoginRequest(email="owner@example.com", password="strong-password")
    )

    assert response.user_id == user.id
    assert response.email == "owner@example.com"
    assert response.role == UserRole.BUSINESS_OWNER


async def test_login_rejects_wrong_password() -> None:
    user_repository = FakeUserRepository()
    await user_repository.create_email_user(
        email="owner@example.com",
        full_name="Owner",
        password_hash="hashed:strong-password",
    )
    service = AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        user_repository=user_repository,
    )

    try:
        await service.login(LoginRequest(email="owner@example.com", password="wrong-password"))
    except AppError as error:
        assert error.message == "Invalid email or password"
        assert error.code == "invalid_credentials"
        assert error.status_code == 401
    else:
        raise AssertionError("Expected invalid credentials error")


async def test_login_rejects_missing_user() -> None:
    service = AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        user_repository=FakeUserRepository(),
    )

    try:
        await service.login(LoginRequest(email="missing@example.com", password="password"))
    except AppError as error:
        assert error.message == "Invalid email or password"
        assert error.code == "invalid_credentials"
        assert error.status_code == 401
    else:
        raise AssertionError("Expected invalid credentials error")


async def test_forgot_password_uses_non_enumerating_response() -> None:
    response = await make_service().request_password_reset(
        ForgotPasswordRequest(email="missing@example.com")
    )

    assert response.message == "If the email exists, password reset instructions will be sent."


async def test_forgot_password_sends_otp_when_user_exists() -> None:
    otp_store = FakeOtpStore()
    mail_service = FakeMailService()
    service = AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        otp_store=otp_store,
        mail_service=mail_service,
    )

    response = await service.request_password_reset(
        ForgotPasswordRequest(email="owner@example.com")
    )

    assert response.message == "If the email exists, password reset instructions will be sent."
    assert otp_store.created[0]["purpose"] == "password_reset"
    assert mail_service.sent[0]["purpose"] == "password reset"


async def test_verify_password_reset_returns_reset_token() -> None:
    response = await AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        otp_store=FakeOtpStore(),
        mail_service=FakeMailService(),
    ).verify_password_reset(
        ForgotPasswordVerifyRequest(email="owner@example.com", otp_code="123456")
    )

    assert response.reset_token


async def test_reset_password_updates_password_hash() -> None:
    otp_store = FakeOtpStore()
    response = await AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        otp_store=otp_store,
        mail_service=FakeMailService(),
    ).reset_password(
        ResetPasswordRequest(reset_token="reset-token", new_password="new-password")
    )

    assert response.message == "Password reset successfully."
    assert otp_store.updated_passwords == [
        {"user_id": "user-1", "password_hash": "hashed:new-password"}
    ]


async def test_reset_password_requires_valid_reset_token() -> None:
    otp_store = FakeOtpStore()
    otp_store.should_verify = False
    service = AuthService(
        oauth_client=FakeOAuthClient(),
        token_service=FakeTokenService(),
        password_hasher=FakePasswordHasher(),
        otp_store=otp_store,
        mail_service=FakeMailService(),
    )

    try:
        await service.reset_password(
            ResetPasswordRequest(reset_token="bad-token", new_password="new-password")
        )
    except AppError as error:
        assert error.message == "Invalid or expired reset token"
        assert error.code == "invalid_reset_token"
        assert error.status_code == 400
    else:
        raise AssertionError("Expected invalid reset token error")
