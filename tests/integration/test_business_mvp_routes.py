from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from apps.api.main import app
from apps.api.routes.v1.auth import get_auth_service
from apps.api.routes.v1.businesses import get_business_service
from src.domains.business.service import BusinessService
from src.domains.identity.service import AuthService
from src.infrastructure.auth.google_oauth import GoogleOAuthClient
from src.infrastructure.auth.jwt import JwtTokenService
from src.infrastructure.auth.password import Argon2PasswordHasher
from src.infrastructure.database.base import Base
from src.infrastructure.database.business import orm as business_orm  # noqa: F401
from src.infrastructure.database.commerce import orm as commerce_orm  # noqa: F401
from src.infrastructure.database.core import orm as core_orm  # noqa: F401
from src.infrastructure.database.business.repository import BusinessRepository
from src.infrastructure.database.core.repository import CoreRepository
from src.infrastructure.database.core.repository import SqlAlchemyOtpStore
from src.infrastructure.database.files import orm as files_orm  # noqa: F401
from src.infrastructure.database.files.repository import FilesRepository
from src.infrastructure.database.identity.repository import SqlAlchemyUserRepository
from src.infrastructure.database.session import get_db_session
from src.infrastructure.storage.local import LocalFileStorage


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


async def _make_client(
    storage_root: str,
) -> tuple[httpx.AsyncClient, CapturingMailService, object]:
    schema_map = {"core": None, "files": None, "business": None, "commerce": None}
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

    async def override_business_service(
        session: Annotated[AsyncSession, Depends(override_db_session)],
    ) -> BusinessService:
        return BusinessService(
            core_repository=CoreRepository(session),
            business_repository=BusinessRepository(session),
            files_repository=FilesRepository(session),
            file_storage=LocalFileStorage(storage_root),
        )

    app.dependency_overrides[get_db_session] = override_db_session
    app.dependency_overrides[get_auth_service] = override_auth_service
    app.dependency_overrides[get_business_service] = override_business_service
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    )
    return client, mail_service, engine


async def _register_and_login(client: httpx.AsyncClient, mail_service: CapturingMailService) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@example.com",
            "password": "strong-password",
            "full_name": "Owner",
        },
    )
    assert response.status_code == 200
    response = await client.post(
        "/api/v1/auth/register/verify",
        json={"email": "owner@example.com", "otp_code": mail_service.otp_codes[-1]},
    )
    assert response.status_code == 200
    return str(response.json()["access_token"])


async def test_business_setup_profile_logo_and_item_image_flow(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}

        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Tea Shop", "timezone": "Asia/Yangon", "default_language": "en"},
            headers=headers,
        )
        assert business_response.status_code == 201
        business = business_response.json()
        UUID(business["id"])
        assert business["name"] == "Tea Shop"
        assert business["role"] == "business_owner"

        current_response = await client.get("/api/v1/businesses/current", headers=headers)
        assert current_response.status_code == 200
        assert current_response.json()["id"] == business["id"]

        avatar_response = await client.post(
            f"/api/v1/businesses/{business['id']}/profile-image",
            files={"file": ("avatar.png", b"png-bytes", "image/png")},
            headers=headers,
        )
        assert avatar_response.status_code == 201
        avatar_payload = avatar_response.json()
        assert avatar_payload["purpose"] == "avatar"
        assert (
            tmp_path / avatar_payload["bucket"] / avatar_payload["path"]
        ).read_bytes() == b"png-bytes"

        logo_response = await client.post(
            f"/api/v1/businesses/{business['id']}/logo",
            files={"file": ("logo.webp", b"webp-bytes", "image/webp")},
            headers=headers,
        )
        assert logo_response.status_code == 201
        assert logo_response.json()["entity_type"] == "business"

        item_response = await client.post(
            f"/api/v1/businesses/{business['id']}/items",
            json={
                "name": "Milk Tea",
                "description": "Sweet tea",
                "price": 2.5,
                "currency": "USD",
            },
            headers=headers,
        )
        assert item_response.status_code == 201
        item = item_response.json()
        UUID(item["id"])
        assert item["status"] == "active"

        second_item_response = await client.post(
            f"/api/v1/businesses/{business['id']}/items",
            json={"name": "Green Tea"},
            headers=headers,
        )
        assert second_item_response.status_code == 201

        item_image_response = await client.post(
            f"/api/v1/businesses/{business['id']}/items/{item['id']}/image",
            files={"file": ("milk-tea.jpg", b"jpg-bytes", "image/jpeg")},
            headers=headers,
        )
        assert item_image_response.status_code == 201
        item_image_payload = item_image_response.json()
        assert item_image_payload["entity_type"] == "business_item"
        assert (
            tmp_path / item_image_payload["bucket"] / item_image_payload["path"]
        ).read_bytes() == b"jpg-bytes"

        list_response = await client.get(
            f"/api/v1/businesses/{business['id']}/items?limit=1&offset=0",
            headers=headers,
        )
        assert list_response.status_code == 200
        page = list_response.json()
        assert len(page["items"]) == 1
        assert page["limit"] == 1
        assert page["offset"] == 0
        assert page["total"] == 2
        assert page["total_pages"] == 2
        assert page["has_more"] is True

        next_page_response = await client.get(
            f"/api/v1/businesses/{business['id']}/items?limit=1&offset=1",
            headers=headers,
        )
        assert next_page_response.status_code == 200
        next_page = next_page_response.json()
        assert len(next_page["items"]) == 1
        assert next_page["total_pages"] == 2
        assert next_page["has_more"] is False
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_business_routes_require_membership(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        response = await client.get(
            "/api/v1/businesses/not-a-member/items",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "business_access_denied"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()
