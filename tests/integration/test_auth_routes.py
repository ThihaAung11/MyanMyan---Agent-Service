from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

import httpx
from apps.api.main import app
from apps.api.routes.v1.auth import get_auth_service
from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.domains.identity.service import AuthService
from src.infrastructure.auth.google_oauth import GoogleOAuthClient
from src.infrastructure.auth.jwt import JwtTokenService
from src.infrastructure.auth.password import Argon2PasswordHasher
from src.infrastructure.database.base import Base
from src.infrastructure.database.business import orm as business_orm  # noqa: F401
from src.infrastructure.database.commerce import orm as commerce_orm  # noqa: F401
from src.infrastructure.database.core import orm as core_orm  # noqa: F401
from src.infrastructure.database.core.orm import (
    PasswordCredentialORM,
    PendingRegistrationORM,
    UserIdentityORM,
    UserORM,
)
from src.infrastructure.database.core.repository import SqlAlchemyOtpStore
from src.infrastructure.database.files import orm as files_orm  # noqa: F401
from src.infrastructure.database.identity.repository import SqlAlchemyUserRepository


class CapturingMailService:
    def __init__(self) -> None:
        self.otp_codes: list[str] = []

    async def send_otp_email(
        self,
        *,
        to_email: str,
        otp_code: str,
        purpose: str,
        expires_minutes: int,
    ) -> str:
        self.otp_codes.append(otp_code)
        return "email-1"


def test_auth_routes_are_registered() -> None:
    paths = {route.path for route in app.routes}

    assert "/api/v1/auth/register" in paths
    assert "/api/v1/auth/register/resend-otp" in paths
    assert "/api/v1/auth/register/verify" in paths
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/auth/token" in paths
    assert "/api/v1/auth/forgot-password" in paths
    assert "/api/v1/auth/forgot-password/verify" in paths
    assert "/api/v1/auth/reset-password" in paths
    assert "/api/v1/auth/google" in paths
    assert "/api/v1/auth/google/callback" in paths
    assert "/api/v1/auth/me" in paths
    assert "/health" in paths


def test_auth_required_response_uses_error_shape() -> None:
    from fastapi.testclient import TestClient

    response = TestClient(app).get("/api/v1/auth/me", headers={"X-Request-ID": "auth-1"})

    assert response.status_code == 401
    assert response.headers["X-Request-ID"] == "auth-1"
    assert response.json() == {
        "error": {
            "code": "http_error",
            "message": "Authentication required",
            "request_id": "auth-1",
        }
    }


def test_openapi_uses_oauth2_password_bearer() -> None:
    schema = app.openapi()

    security_schemes = schema["components"]["securitySchemes"]
    assert security_schemes["OAuth2PasswordBearer"]["type"] == "oauth2"
    assert (
        security_schemes["OAuth2PasswordBearer"]["flows"]["password"]["tokenUrl"]
        == "/api/v1/auth/token"
    )


async def test_email_registration_login_and_me_use_persisted_uuid_user() -> None:
    schema_map = {
        "core": None,
        "files": None,
        "business": None,
        "commerce": None,
    }
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        execution_options={"schema_translate_map": schema_map},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    mail_service = CapturingMailService()

    async def override_db_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def override_auth_service(
        session: Annotated[AsyncSession, Depends(override_db_session)],
    ) -> AuthService:
        return AuthService(
            oauth_client=GoogleOAuthClient(),
            token_service=JwtTokenService(),
            password_hasher=Argon2PasswordHasher(),
            otp_store=SqlAlchemyOtpStore(session),
            mail_service=mail_service,
            user_repository=SqlAlchemyUserRepository(session),
        )

    app.dependency_overrides[get_auth_service] = override_auth_service
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            register_response = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "owner@example.com",
                    "password": "strong-password",
                    "full_name": "Owner",
                },
            )
            assert register_response.status_code == 200
            assert mail_service.otp_codes

            verify_response = await client.post(
                "/api/v1/auth/register/verify",
                json={
                    "email": "owner@example.com",
                    "otp_code": mail_service.otp_codes[-1],
                },
            )
            assert verify_response.status_code == 200
            verify_payload = verify_response.json()
            UUID(verify_payload["user_id"])

            async with session_factory() as session:
                user_result = await session.execute(
                    select(UserORM).where(UserORM.email == "owner@example.com")
                )
                user_row = user_result.scalar_one()
                assert user_row.id == verify_payload["user_id"]
                assert user_row.full_name == "Owner"
                assert user_row.status == "active"

                credential_result = await session.execute(
                    select(PasswordCredentialORM).where(
                        PasswordCredentialORM.user_id == user_row.id
                    )
                )
                assert credential_result.scalar_one().password_hash

                pending_result = await session.execute(
                    select(PendingRegistrationORM).where(
                        PendingRegistrationORM.email == "owner@example.com"
                    )
                )
                pending_row = pending_result.scalar_one()
                assert pending_row.status == "completed"
                assert pending_row.completed_at is not None

                identity_result = await session.execute(
                    select(UserIdentityORM).where(UserIdentityORM.user_id == user_row.id)
                )
                assert identity_result.scalars().all() == []

            login_response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "owner@example.com",
                    "password": "strong-password",
                },
            )
            assert login_response.status_code == 200
            login_payload = login_response.json()
            assert login_payload["user_id"] == verify_payload["user_id"]

            me_response = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {login_payload['access_token']}"},
            )
            assert me_response.status_code == 200
            assert me_response.json()["user_id"] == verify_payload["user_id"]

            failed_login = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "owner@example.com",
                    "password": "wrong-password",
                },
            )
            assert failed_login.status_code == 401
            assert failed_login.json()["error"]["code"] == "invalid_credentials"
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()
