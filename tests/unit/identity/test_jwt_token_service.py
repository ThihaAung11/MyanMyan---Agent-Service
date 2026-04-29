from src.domains.identity.entities import AuthenticatedPrincipal
from src.domains.identity.value_objects import UserRole
from src.infrastructure.auth.jwt import JwtTokenService


def test_jwt_access_token_round_trip() -> None:
    service = JwtTokenService()
    principal = AuthenticatedPrincipal(
        user_id="user-1",
        email="owner@example.com",
        role=UserRole.BUSINESS_OWNER,
        business_id="business-1",
    )

    token = service.create_access_token(principal)
    verified = service.verify_access_token(token)

    assert verified == principal


def test_invalid_jwt_returns_none() -> None:
    assert JwtTokenService().verify_access_token("not-a-token") is None
