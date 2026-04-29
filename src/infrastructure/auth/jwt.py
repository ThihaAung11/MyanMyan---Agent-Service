from datetime import timedelta

from jose import JWTError, jwt

from src.domains.identity.entities import AuthenticatedPrincipal
from src.domains.identity.value_objects import UserRole
from src.shared.config import get_settings
from src.shared.time import utc_now


class JwtTokenService:
    def create_access_token(self, principal: AuthenticatedPrincipal) -> str:
        settings = get_settings()
        now = utc_now()
        payload = {
            "sub": principal.user_id,
            "email": principal.email,
            "role": principal.role.value,
            "business_id": principal.business_id,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
        }
        return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)

    def verify_access_token(self, token: str) -> AuthenticatedPrincipal | None:
        settings = get_settings()
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret,
                algorithms=[settings.jwt_algorithm],
            )
        except JWTError:
            return None

        return AuthenticatedPrincipal(
            user_id=payload["sub"],
            email=payload["email"],
            role=UserRole(payload["role"]),
            business_id=payload.get("business_id"),
        )
