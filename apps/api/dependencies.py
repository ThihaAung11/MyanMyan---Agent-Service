from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer

from src.domains.identity.entities import AuthenticatedPrincipal
from src.domains.identity.value_objects import UserRole
from src.infrastructure.auth.jwt import JwtTokenService


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/token",
    auto_error=False,
)


def get_current_principal(
    request: Request,
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
) -> AuthenticatedPrincipal:
    principal = None
    if token:
        principal = JwtTokenService().verify_access_token(token)
    if principal is None:
        principal = getattr(request.state, "principal", None)
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return principal


def require_business_user(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> AuthenticatedPrincipal:
    if principal.role not in {UserRole.BUSINESS_OWNER, UserRole.BUSINESS_STAFF}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Business access required",
        )
    return principal
