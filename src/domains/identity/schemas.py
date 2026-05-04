from pydantic import BaseModel, EmailStr, HttpUrl

from src.domains.identity.entities import AuthenticatedPrincipal
from src.domains.identity.value_objects import UserRole


class GoogleOAuthStartResponse(BaseModel):
    authorization_url: str


class GoogleOAuthCallbackRequest(BaseModel):
    code: str
    state: str | None = None
    redirect_uri: str


class GoogleOAuthProfile(BaseModel):
    provider_subject: str
    email: EmailStr
    full_name: str | None = None
    avatar_url: HttpUrl | None = None


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str | None = None


class RegisterOtpResponse(BaseModel):
    message: str


class RegisterVerifyRequest(BaseModel):
    email: EmailStr
    otp_code: str


class RegisterResendOtpRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str


class ForgotPasswordVerifyRequest(BaseModel):
    email: EmailStr
    otp_code: str


class ForgotPasswordVerifyResponse(BaseModel):
    reset_token: str


class ResetPasswordRequest(BaseModel):
    reset_token: str
    new_password: str


class ResetPasswordResponse(BaseModel):
    message: str


class AuthSessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: EmailStr
    role: UserRole


class MeResponse(BaseModel):
    user_id: str
    email: EmailStr
    role: UserRole
    business_id: str | None = None
    avatar_file_id: str | None = None
    avatar_url: HttpUrl | None = None

    @classmethod
    def from_principal(cls, principal: AuthenticatedPrincipal) -> "MeResponse":
        return cls(
            user_id=principal.user_id,
            email=principal.email,
            role=principal.role,
            business_id=principal.business_id,
        )


class UserProfileResponse(BaseModel):
    user_id: str
    email: EmailStr
    full_name: str | None = None
    role: UserRole
    status: str
    avatar_file_id: str | None = None
    avatar_url: HttpUrl | None = None
