from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.dependencies import get_current_principal
from src.domains.identity.entities import AuthenticatedPrincipal
from src.domains.identity.schemas import (
    AuthSessionResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    ForgotPasswordVerifyRequest,
    ForgotPasswordVerifyResponse,
    GoogleOAuthCallbackRequest,
    GoogleOAuthStartResponse,
    LoginRequest,
    MeResponse,
    RegisterOtpResponse,
    RegisterRequest,
    RegisterResendOtpRequest,
    RegisterVerifyRequest,
    ResetPasswordRequest,
    ResetPasswordResponse,
)
from src.domains.identity.service import AuthService
from src.infrastructure.auth.google_oauth import GoogleOAuthClient
from src.infrastructure.auth.jwt import JwtTokenService
from src.infrastructure.auth.password import Argon2PasswordHasher
from src.infrastructure.database.core.repository import SqlAlchemyOtpStore
from src.infrastructure.database.identity.repository import SqlAlchemyUserRepository
from src.infrastructure.database.session import get_db_session
from src.infrastructure.mail.resend import ResendMailService
from src.shared.config import get_settings

router = APIRouter()


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthService:
    settings = get_settings()
    return AuthService(
        oauth_client=GoogleOAuthClient(),
        token_service=JwtTokenService(),
        password_hasher=Argon2PasswordHasher(),
        otp_store=SqlAlchemyOtpStore(session),
        mail_service=ResendMailService(),
        user_repository=SqlAlchemyUserRepository(session),
        registration_otp_expire_minutes=settings.registration_otp_expire_minutes,
        password_reset_otp_expire_minutes=settings.password_reset_otp_expire_minutes,
        password_reset_token_expire_minutes=settings.password_reset_token_expire_minutes,
    )


@router.post("/register", response_model=RegisterOtpResponse)
async def register(
    payload: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
) -> RegisterOtpResponse:
    return await service.register(payload)


@router.post("/register/resend-otp", response_model=RegisterOtpResponse)
async def resend_registration_otp(
    payload: RegisterResendOtpRequest,
    service: AuthService = Depends(get_auth_service),
) -> RegisterOtpResponse:
    return await service.resend_registration_otp(payload)


@router.post("/register/verify", response_model=AuthSessionResponse)
async def verify_registration(
    payload: RegisterVerifyRequest,
    service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    return await service.verify_registration(payload)


@router.post("/login", response_model=AuthSessionResponse)
async def login(
    payload: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    return await service.login(payload)


@router.post("/token", response_model=AuthSessionResponse)
async def token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    return await service.login(
        LoginRequest(email=form_data.username, password=form_data.password)
    )


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    service: AuthService = Depends(get_auth_service),
) -> ForgotPasswordResponse:
    return await service.request_password_reset(payload)


@router.post("/forgot-password/verify", response_model=ForgotPasswordVerifyResponse)
async def verify_forgot_password(
    payload: ForgotPasswordVerifyRequest,
    service: AuthService = Depends(get_auth_service),
) -> ForgotPasswordVerifyResponse:
    return await service.verify_password_reset(payload)


@router.post("/reset-password", response_model=ResetPasswordResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    service: AuthService = Depends(get_auth_service),
) -> ResetPasswordResponse:
    return await service.reset_password(payload)


@router.get("/google", response_model=GoogleOAuthStartResponse)
async def start_google_login(
    service: AuthService = Depends(get_auth_service),
) -> GoogleOAuthStartResponse:
    return service.start_google_login()


@router.post("/google/callback", response_model=AuthSessionResponse)
async def complete_google_login(
    payload: GoogleOAuthCallbackRequest,
    service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    return await service.complete_google_login(payload)


@router.get("/me", response_model=MeResponse)
async def me(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> MeResponse:
    return MeResponse.from_principal(principal)
