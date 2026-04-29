from fastapi import Depends, HTTPException, Request, status

from src.domains.identity.entities import AuthenticatedPrincipal
from src.domains.identity.value_objects import UserRole


def get_current_principal(request: Request) -> AuthenticatedPrincipal:
    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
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
