from fastapi import APIRouter, Depends

from apps.api.dependencies import get_current_principal
from src.domains.identity.entities import AuthenticatedPrincipal
from src.domains.identity.schemas import (
    AuthSessionResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    GoogleOAuthCallbackRequest,
    GoogleOAuthStartResponse,
    LoginRequest,
    MeResponse,
    RegisterRequest,
)
from src.domains.identity.service import AuthService
from src.infrastructure.auth.google_oauth import GoogleOAuthClient
from src.infrastructure.auth.jwt import JwtTokenService
from src.infrastructure.auth.password import Argon2PasswordHasher

router = APIRouter()


def get_auth_service() -> AuthService:
    return AuthService(
        oauth_client=GoogleOAuthClient(),
        token_service=JwtTokenService(),
        password_hasher=Argon2PasswordHasher(),
    )


@router.post("/register", response_model=AuthSessionResponse)
async def register(
    payload: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    return await service.register(payload)


@router.post("/login", response_model=AuthSessionResponse)
async def login(
    payload: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    return await service.login(payload)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    service: AuthService = Depends(get_auth_service),
) -> ForgotPasswordResponse:
    return await service.request_password_reset(payload)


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
