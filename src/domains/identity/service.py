import secrets

from src.domains.identity.entities import AuthenticatedPrincipal, User
from src.domains.identity.ports import (
    MailService,
    OAuthClient,
    OtpStore,
    PasswordHasher,
    TokenService,
    UserRepository,
)
from src.domains.identity.schemas import (
    AuthSessionResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    ForgotPasswordVerifyRequest,
    ForgotPasswordVerifyResponse,
    GoogleOAuthCallbackRequest,
    GoogleOAuthStartResponse,
    LoginRequest,
    RegisterOtpResponse,
    RegisterRequest,
    RegisterResendOtpRequest,
    RegisterVerifyRequest,
    ResetPasswordRequest,
    ResetPasswordResponse,
)
from src.domains.identity.value_objects import UserRole, UserStatus
from src.shared.errors import AppError
from src.shared.time import utc_now


class AuthService:
    def __init__(
        self,
        oauth_client: OAuthClient,
        token_service: TokenService,
        password_hasher: PasswordHasher,
        otp_store: OtpStore | None = None,
        mail_service: MailService | None = None,
        user_repository: UserRepository | None = None,
        registration_otp_expire_minutes: int = 10,
        password_reset_otp_expire_minutes: int = 10,
        password_reset_token_expire_minutes: int = 15,
    ) -> None:
        self.oauth_client = oauth_client
        self.token_service = token_service
        self.password_hasher = password_hasher
        self.otp_store = otp_store
        self.mail_service = mail_service
        self.user_repository = user_repository
        self.registration_otp_expire_minutes = registration_otp_expire_minutes
        self.password_reset_otp_expire_minutes = password_reset_otp_expire_minutes
        self.password_reset_token_expire_minutes = password_reset_token_expire_minutes

    async def register(self, payload: RegisterRequest) -> RegisterOtpResponse:
        if self.otp_store is None or self.mail_service is None:
            return RegisterOtpResponse(
                message="If the email can register, a verification code will be sent."
            )

        await self.otp_store.create_pending_registration(
            email=str(payload.email),
            full_name=payload.full_name,
            password_hash=self.password_hasher.hash(payload.password),
            expires_minutes=self.registration_otp_expire_minutes,
        )
        await self._send_registration_otp(str(payload.email))
        return RegisterOtpResponse(
            message="If the email can register, a verification code will be sent."
        )

    async def resend_registration_otp(
        self, payload: RegisterResendOtpRequest
    ) -> RegisterOtpResponse:
        if self.otp_store is not None:
            pending = await self.otp_store.get_pending_registration(email=str(payload.email))
            if pending is not None:
                await self._send_registration_otp(str(payload.email))
        return RegisterOtpResponse(
            message="If the email can register, a verification code will be sent."
        )

    async def _send_registration_otp(self, email: str) -> None:
        if self.otp_store is None or self.mail_service is None:
            return
        otp_code = self._generate_otp_code()
        await self.otp_store.create_email_otp(
            email=email,
            purpose="registration",
            otp_hash=self.password_hasher.hash(otp_code),
            expires_minutes=self.registration_otp_expire_minutes,
        )
        await self.mail_service.send_otp_email(
            to_email=email,
            otp_code=otp_code,
            purpose="account creation",
            expires_minutes=self.registration_otp_expire_minutes,
        )

    async def verify_registration(self, payload: RegisterVerifyRequest) -> AuthSessionResponse:
        pending = None
        if self.otp_store is not None:
            pending = await self.otp_store.get_pending_registration(email=str(payload.email))
            if pending is None:
                raise AppError(
                    message="Invalid or expired registration",
                    code="invalid_registration",
                    status_code=400,
                )
            verified = await self.otp_store.verify_email_otp(
                email=str(payload.email),
                purpose="registration",
                otp_code=payload.otp_code,
                password_hasher=self.password_hasher,
            )
            if not verified:
                raise AppError(
                    message="Invalid or expired verification code",
                    code="invalid_verification_code",
                    status_code=400,
                )

        if self.user_repository is None:
            raise AppError(
                message="Registration is not configured",
                code="registration_not_configured",
                status_code=500,
            )
        user = await self.user_repository.create_email_user(
            email=str(payload.email),
            full_name=getattr(pending, "full_name", None),
            password_hash=getattr(pending, "password_hash"),
        )
        if self.otp_store is not None:
            await self.otp_store.complete_pending_registration(email=str(payload.email))
        return self._create_session(user)

    async def login(self, payload: LoginRequest) -> AuthSessionResponse:
        if self.user_repository is None:
            raise self._invalid_credentials_error()

        user = await self.user_repository.get_by_email(str(payload.email))
        if user is None:
            raise self._invalid_credentials_error()

        password_hash = await self.user_repository.get_password_hash(user_id=user.id)
        if password_hash is None or not self.password_hasher.verify(
            payload.password,
            password_hash,
        ):
            raise self._invalid_credentials_error()

        return self._create_session(user)

    def _invalid_credentials_error(self) -> AppError:
        return AppError(
            message="Invalid email or password",
            code="invalid_credentials",
            status_code=401,
        )

    async def request_password_reset(
        self, payload: ForgotPasswordRequest
    ) -> ForgotPasswordResponse:
        if self.otp_store is not None and self.mail_service is not None:
            user_id = await self.otp_store.get_user_id_by_email(email=str(payload.email))
            if user_id is not None:
                otp_code = self._generate_otp_code()
                await self.otp_store.create_email_otp(
                    email=str(payload.email),
                    purpose="password_reset",
                    otp_hash=self.password_hasher.hash(otp_code),
                    expires_minutes=self.password_reset_otp_expire_minutes,
                )
                await self.mail_service.send_otp_email(
                    to_email=str(payload.email),
                    otp_code=otp_code,
                    purpose="password reset",
                    expires_minutes=self.password_reset_otp_expire_minutes,
                )
        return ForgotPasswordResponse(
            message="If the email exists, password reset instructions will be sent."
        )

    async def verify_password_reset(
        self, payload: ForgotPasswordVerifyRequest
    ) -> ForgotPasswordVerifyResponse:
        if self.otp_store is None:
            raise AppError(
                message="Invalid or expired verification code",
                code="invalid_verification_code",
                status_code=400,
            )
        user_id = await self.otp_store.get_user_id_by_email(email=str(payload.email))
        if user_id is None:
            raise AppError(
                message="Invalid or expired verification code",
                code="invalid_verification_code",
                status_code=400,
            )
        verified = await self.otp_store.verify_email_otp(
            email=str(payload.email),
            purpose="password_reset",
            otp_code=payload.otp_code,
            password_hasher=self.password_hasher,
        )
        if not verified:
            raise AppError(
                message="Invalid or expired verification code",
                code="invalid_verification_code",
                status_code=400,
            )

        reset_token = secrets.token_urlsafe(32)
        await self.otp_store.create_password_reset_token(
            user_id=user_id,
            token_hash=self.password_hasher.hash(reset_token),
            expires_minutes=self.password_reset_token_expire_minutes,
        )
        return ForgotPasswordVerifyResponse(reset_token=reset_token)

    async def reset_password(self, payload: ResetPasswordRequest) -> ResetPasswordResponse:
        if self.otp_store is None:
            raise AppError(
                message="Invalid or expired reset token",
                code="invalid_reset_token",
                status_code=400,
            )
        user_id = await self.otp_store.verify_password_reset_token(
            reset_token=payload.reset_token,
            password_hasher=self.password_hasher,
        )
        if user_id is None:
            raise AppError(
                message="Invalid or expired reset token",
                code="invalid_reset_token",
                status_code=400,
            )

        await self.otp_store.update_password(
            user_id=user_id,
            password_hash=self.password_hasher.hash(payload.new_password),
        )
        return ResetPasswordResponse(message="Password reset successfully.")

    def start_google_login(self) -> GoogleOAuthStartResponse:
        return GoogleOAuthStartResponse(
            authorization_url=self.oauth_client.build_authorization_url()
        )

    async def complete_google_login(
        self, payload: GoogleOAuthCallbackRequest
    ) -> AuthSessionResponse:
        profile = await self.oauth_client.exchange_code(payload)
        # Google persistence is intentionally left as a follow-up auth slice.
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

    def _generate_otp_code(self) -> str:
        return f"{secrets.randbelow(1_000_000):06d}"
