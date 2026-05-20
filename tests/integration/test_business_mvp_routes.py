from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import Depends
from sqlalchemy import func, select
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


def test_business_routes_use_specific_openapi_tags() -> None:
    schema = app.openapi()

    assert schema["paths"]["/api/v1/businesses"]["post"]["tags"] == ["businesses"]
    assert schema["paths"]["/api/v1/businesses/{business_id}/items"]["post"]["tags"] == [
        "business items"
    ]
    assert schema["paths"]["/api/v1/businesses/{business_id}/quick-answers"]["post"][
        "tags"
    ] == ["quick answers"]
    assert schema["paths"]["/api/v1/businesses/{business_id}/quick-answer-templates"]["get"][
        "tags"
    ] == ["quick answers"]
    assert schema["paths"]["/api/v1/businesses/{business_id}/documents/{document_id}/file"][
        "post"
    ]["tags"] == ["business documents"]
    assert schema["paths"]["/api/v1/businesses/{business_id}/agent-settings"]["post"][
        "tags"
    ] == ["agent settings"]
    assert schema["paths"]["/api/v1/businesses/{business_id}/agent-settings/preview"]["post"][
        "tags"
    ] == ["agent settings"]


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
        assert avatar_payload["purpose"] == "profile_image"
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
                "name": "Black T-shirt",
                "description": "Oversized cotton T-shirt",
                "price": 15000,
                "currency": "MMK",
                "item_type": "clothing",
                "availability_mode": "ask_shop",
                "requires_owner_confirmation": True,
                "options": {
                    "sizes": ["S", "M", "L", "XL"],
                    "colors": ["Black", "White"],
                },
            },
            headers=headers,
        )
        assert item_response.status_code == 201
        item = item_response.json()
        UUID(item["id"])
        assert item["status"] == "active"
        assert item["item_type"] == "clothing"
        assert item["availability_mode"] == "ask_shop"
        assert item["requires_owner_confirmation"] is True
        assert item["options"]["sizes"] == ["S", "M", "L", "XL"]

        second_item_response = await client.post(
            f"/api/v1/businesses/{business['id']}/items",
            json={"name": "Green Tea", "item_type": "food"},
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

        update_response = await client.patch(
            f"/api/v1/businesses/{business['id']}/items/{item['id']}",
            json={
                "availability_mode": "limited",
                "requires_owner_confirmation": False,
                "options": {"sizes": ["M", "L"], "colors": ["Black"]},
            },
            headers=headers,
        )
        assert update_response.status_code == 200
        updated_item = update_response.json()
        assert updated_item["availability_mode"] == "limited"
        assert updated_item["requires_owner_confirmation"] is False
        assert updated_item["options"] == {"sizes": ["M", "L"], "colors": ["Black"]}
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


async def test_business_item_rejects_unsupported_type_and_availability(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Phone Shop"},
            headers=headers,
        )
        business = business_response.json()

        invalid_type_response = await client.post(
            f"/api/v1/businesses/{business['id']}/items",
            json={"name": "iPhone", "item_type": "vehicle"},
            headers=headers,
        )
        assert invalid_type_response.status_code == 422

        invalid_availability_response = await client.post(
            f"/api/v1/businesses/{business['id']}/items",
            json={"name": "iPhone", "availability_mode": "in_stock"},
            headers=headers,
        )
        assert invalid_availability_response.status_code == 422
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_quick_answer_templates_are_business_scoped_and_static(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Cake Shop"},
            headers=headers,
        )
        business = business_response.json()

        response = await client.get(
            f"/api/v1/businesses/{business['id']}/quick-answer-templates",
            headers=headers,
        )
        assert response.status_code == 200
        templates = response.json()
        assert {template["id"] for template in templates} >= {
            "delivery",
            "opening-hours",
            "payment-methods",
        }
        delivery = next(template for template in templates if template["id"] == "delivery")
        assert delivery["translations"]["en"]["question"] == "Do you deliver?"
        assert delivery["translations"]["my"]["question"] == "ပို့ဆောင်ပေးပါသလား?"

        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            result = await session.execute(select(func.count()).select_from(business_orm.FaqEntryORM))
            assert result.scalar_one() == 0
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_quick_answer_templates_filter_by_item_type(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Bakery"},
            headers=headers,
        )
        business = business_response.json()

        response = await client.get(
            f"/api/v1/businesses/{business['id']}/quick-answer-templates?item_type=bakery",
            headers=headers,
        )
        assert response.status_code == 200
        template_ids = {template["id"] for template in response.json()}
        assert "delivery" in template_ids
        assert "cake-preorder" in template_ids
        assert "warranty" not in template_ids
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_quick_answer_templates_reject_invalid_item_type(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Phone Shop"},
            headers=headers,
        )
        business = business_response.json()

        response = await client.get(
            f"/api/v1/businesses/{business['id']}/quick-answer-templates?item_type=vehicle",
            headers=headers,
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "unsupported_item_type"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_quick_answer_templates_require_membership(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        response = await client.get(
            "/api/v1/businesses/not-a-member/quick-answer-templates",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "business_access_denied"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_quick_answer_create_list_update_and_deactivate_flow(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Bakery"},
            headers=headers,
        )
        business = business_response.json()

        create_response = await client.post(
            f"/api/v1/businesses/{business['id']}/quick-answers",
            json={
                "question": "Do you deliver?",
                "answer": "Yes, delivery fee depends on township.",
                "sort_order": 10,
            },
            headers=headers,
        )
        assert create_response.status_code == 201
        quick_answer = create_response.json()
        UUID(quick_answer["id"])
        assert quick_answer["question"] == "Do you deliver?"
        assert quick_answer["answer"] == "Yes, delivery fee depends on township."
        assert quick_answer["sort_order"] == 10
        assert quick_answer["is_active"] is True

        list_response = await client.get(
            f"/api/v1/businesses/{business['id']}/quick-answers?limit=1&offset=0",
            headers=headers,
        )
        assert list_response.status_code == 200
        page = list_response.json()
        assert page["total"] == 1
        assert page["total_pages"] == 1
        assert page["items"][0]["id"] == quick_answer["id"]

        update_response = await client.patch(
            f"/api/v1/businesses/{business['id']}/quick-answers/{quick_answer['id']}",
            json={
                "answer": "Yes, we deliver in Yangon.",
                "sort_order": 1,
            },
            headers=headers,
        )
        assert update_response.status_code == 200
        updated = update_response.json()
        assert updated["answer"] == "Yes, we deliver in Yangon."
        assert updated["sort_order"] == 1

        delete_response = await client.delete(
            f"/api/v1/businesses/{business['id']}/quick-answers/{quick_answer['id']}",
            headers=headers,
        )
        assert delete_response.status_code == 204

        active_list_response = await client.get(
            f"/api/v1/businesses/{business['id']}/quick-answers",
            headers=headers,
        )
        assert active_list_response.status_code == 200
        assert active_list_response.json()["total"] == 0

        inactive_list_response = await client.get(
            f"/api/v1/businesses/{business['id']}/quick-answers?status=inactive",
            headers=headers,
        )
        assert inactive_list_response.status_code == 200
        inactive_page = inactive_list_response.json()
        assert inactive_page["total"] == 1
        assert inactive_page["items"][0]["is_active"] is False

        all_list_response = await client.get(
            f"/api/v1/businesses/{business['id']}/quick-answers?status=all",
            headers=headers,
        )
        assert all_list_response.status_code == 200
        assert all_list_response.json()["total"] == 1
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_quick_answer_rejects_duplicate_active_question(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Food Shop"},
            headers=headers,
        )
        business = business_response.json()

        first_response = await client.post(
            f"/api/v1/businesses/{business['id']}/quick-answers",
            json={"question": "Do you deliver?", "answer": "Yes."},
            headers=headers,
        )
        assert first_response.status_code == 201

        duplicate_response = await client.post(
            f"/api/v1/businesses/{business['id']}/quick-answers",
            json={"question": "  do   you DELIVER?  ", "answer": "Different answer."},
            headers=headers,
        )
        assert duplicate_response.status_code == 409
        assert duplicate_response.json()["error"]["code"] == "quick_answer_duplicate"

        await client.delete(
            f"/api/v1/businesses/{business['id']}/quick-answers/{first_response.json()['id']}",
            headers=headers,
        )

        recreated_response = await client.post(
            f"/api/v1/businesses/{business['id']}/quick-answers",
            json={"question": "Do you deliver?", "answer": "Yes, updated."},
            headers=headers,
        )
        assert recreated_response.status_code == 201
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_quick_answer_rejects_invalid_status_filter(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Service Shop"},
            headers=headers,
        )
        business = business_response.json()

        response = await client.get(
            f"/api/v1/businesses/{business['id']}/quick-answers?status=deleted",
            headers=headers,
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "unsupported_quick_answer_status"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_quick_answers_require_membership(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        response = await client.get(
            "/api/v1/businesses/not-a-member/quick-answers",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "business_access_denied"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_document_file_upload_is_resource_owned(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Phone Shop"},
            headers=headers,
        )
        business = business_response.json()

        document_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents",
            json={
                "title": "Warranty Policy",
                "description": "Warranty and exchange rules",
            },
            headers=headers,
        )
        assert document_response.status_code == 201
        document = document_response.json()
        UUID(document["id"])
        assert document["business_id"] == business["id"]
        assert document["is_active"] is True

        upload_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}/file",
            files={"file": ("warranty.txt", b"Warranty is 7 days.", "text/plain")},
            headers=headers,
        )
        assert upload_response.status_code == 201
        upload = upload_response.json()
        assert upload["business_id"] == business["id"]
        assert upload["entity_type"] == "business_document"
        assert upload["entity_id"] == document["id"]
        assert upload["purpose"] == "source"
        assert upload["bucket"] == "business-documents"
        assert upload["mime_type"] == "text/plain"
        assert upload["size_bytes"] == len(b"Warranty is 7 days.")
        assert (tmp_path / upload["bucket"] / upload["path"]).read_bytes() == b"Warranty is 7 days."

        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            files_count = await session.scalar(select(func.count()).select_from(files_orm.FileORM))
            links_count = await session.scalar(
                select(func.count()).select_from(files_orm.FileLinkORM)
            )
            link = (
                await session.execute(
                    select(files_orm.FileLinkORM).where(
                        files_orm.FileLinkORM.entity_type == "business_document",
                        files_orm.FileLinkORM.entity_id == document["id"],
                        files_orm.FileLinkORM.purpose == "source",
                    )
                )
            ).scalar_one()
            assert files_count == 1
            assert links_count == 1
            assert link.file_id == upload["file_id"]
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_document_file_upload_validates_membership_type_and_size(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Cake Shop"},
            headers=headers,
        )
        business = business_response.json()
        document_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents",
            json={"title": "Preorder Guide"},
            headers=headers,
        )
        document = document_response.json()

        non_member_response = await client.post(
            f"/api/v1/businesses/not-a-member/documents/{document['id']}/file",
            files={"file": ("guide.txt", b"Guide", "text/plain")},
            headers=headers,
        )
        assert non_member_response.status_code == 403
        assert non_member_response.json()["error"]["code"] == "business_access_denied"

        unsupported_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}/file",
            files={"file": ("script.sh", b"rm -rf /", "application/x-sh")},
            headers=headers,
        )
        assert unsupported_response.status_code == 400
        assert unsupported_response.json()["error"]["code"] == "unsupported_document_type"

        empty_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}/file",
            files={"file": ("empty.txt", b"", "text/plain")},
            headers=headers,
        )
        assert empty_response.status_code == 400
        assert empty_response.json()["error"]["code"] == "invalid_document_size"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_agent_settings_create_update_state_and_preview_flow(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Tea Shop", "default_language": "en"},
            headers=headers,
        )
        business = business_response.json()

        create_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={
                "greeting_message": "Hi! Welcome to Tea Shop.",
                "fallback_message": "I am not sure yet. A team member can help.",
                "handoff_message": "A team member will reply soon.",
            },
            headers=headers,
        )
        assert create_response.status_code == 201
        settings = create_response.json()
        UUID(settings["id"])
        assert settings["business_id"] == business["id"]
        assert settings["status"] == "paused"
        assert settings["public_slug"].startswith("tea-shop-")
        assert settings["public_url"] == f"/agents/{settings['public_slug']}"
        assert settings["greeting_message"] == "Hi! Welcome to Tea Shop."
        assert settings["default_language"] == "en"

        get_response = await client.get(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            headers=headers,
        )
        assert get_response.status_code == 200
        assert get_response.json()["id"] == settings["id"]

        update_response = await client.patch(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={"fallback_message": "Please wait for our staff."},
            headers=headers,
        )
        assert update_response.status_code == 200
        assert update_response.json()["fallback_message"] == "Please wait for our staff."

        activate_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/activate",
            headers=headers,
        )
        assert activate_response.status_code == 200
        assert activate_response.json()["status"] == "active"

        pause_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/pause",
            headers=headers,
        )
        assert pause_response.status_code == 200
        assert pause_response.json()["status"] == "paused"

        quick_answer_response = await client.post(
            f"/api/v1/businesses/{business['id']}/quick-answers",
            json={
                "question": "Do you deliver?",
                "answer": "Yes, delivery fee depends on township.",
            },
            headers=headers,
        )
        assert quick_answer_response.status_code == 201

        preview_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/preview",
            json={"message": "Do you deliver?"},
            headers=headers,
        )
        assert preview_response.status_code == 200
        preview = preview_response.json()
        assert preview["mode"] == "preview"
        assert preview["reply"] == "Yes, delivery fee depends on township."
        assert preview["handoff_recommended"] is False
        assert preview["used_sources"][0]["type"] == "quick_answer"
        assert preview["used_sources"][0]["title"] == "Do you deliver?"

        fallback_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/preview",
            json={"message": "Can you repair phones?"},
            headers=headers,
        )
        assert fallback_response.status_code == 200
        fallback = fallback_response.json()
        assert fallback["reply"] == "Please wait for our staff."
        assert fallback["handoff_recommended"] is True
        assert fallback["used_sources"] == []
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_agent_settings_require_membership(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}

        response = await client.post(
            "/api/v1/businesses/not-a-member/agent-settings",
            json={},
            headers=headers,
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "business_access_denied"

        preview_response = await client.post(
            "/api/v1/businesses/not-a-member/agent-settings/preview",
            json={"message": "Hello"},
            headers=headers,
        )
        assert preview_response.status_code == 403
        assert preview_response.json()["error"]["code"] == "business_access_denied"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()
