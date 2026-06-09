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
from apps.worker.jobs.documents import process_document_indexing_jobs
from apps.worker.jobs.messages import process_message_jobs
from src.domains.business.service import BusinessService
from src.domains.identity.service import AuthService
from src.infrastructure.auth.google_oauth import GoogleOAuthClient
from src.infrastructure.auth.jwt import JwtTokenService
from src.infrastructure.auth.password import Argon2PasswordHasher
from src.infrastructure.database.base import Base
from src.infrastructure.database.agent import orm as agent_orm  # noqa: F401
from src.infrastructure.database.agent.orm import (
    AgentRetrievalHitORM,
    AgentRunORM,
    AgentRunStepORM,
    AgentToolCallORM,
)
from src.infrastructure.database.business import orm as business_orm  # noqa: F401
from src.infrastructure.database.commerce import orm as commerce_orm  # noqa: F401
from src.infrastructure.database.commerce.orm import MessageProcessingJobORM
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
    assert schema["paths"]["/api/v1/public/agents/{public_slug}"]["get"]["tags"] == [
        "public agent runtime"
    ]
    assert schema["paths"]["/api/v1/public/agents/{public_slug}/session"]["post"][
        "tags"
    ] == ["public agent runtime"]
    assert schema["paths"]["/api/v1/public/agents/{public_slug}/thread/messages"]["post"][
        "tags"
    ] == ["public agent runtime"]
    assert schema["paths"]["/api/v1/businesses/{business_id}/inbox/threads"]["get"]["tags"] == [
        "business inbox"
    ]
    assert schema["paths"][
        "/api/v1/businesses/{business_id}/inbox/threads/{thread_id}/messages"
    ]["post"]["tags"] == ["business inbox"]
    assert schema["paths"][
        "/api/v1/businesses/{business_id}/inbox/threads/{thread_id}/summary"
    ]["post"]["tags"] == ["business inbox"]
    assert schema["paths"][
        "/api/v1/businesses/{business_id}/inbox/threads/{thread_id}/suggested-replies"
    ]["post"]["tags"] == ["business inbox"]
    assert schema["paths"][
        "/api/v1/businesses/{business_id}/documents/{document_id}/indexing/retry"
    ]["post"]["tags"] == ["business documents"]
    assert schema["paths"]["/api/v1/businesses/{business_id}/orders/drafts"]["get"]["tags"] == [
        "business orders"
    ]
    assert schema["paths"][
        "/api/v1/businesses/{business_id}/orders/drafts/{draft_order_id}/confirm"
    ]["post"]["tags"] == ["business orders"]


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
        assert document["indexing_status"] == "not_uploaded"
        assert document["current_file_id"] is None
        assert document["current_file_version"] == 0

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

        document_detail_response = await client.get(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}",
            headers=headers,
        )
        assert document_detail_response.status_code == 200
        document_detail = document_detail_response.json()
        assert document_detail["indexing_status"] == "pending"
        assert document_detail["current_file_id"] == upload["file_id"]
        assert document_detail["current_file_version"] == 1

        second_upload_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}/file",
            files={"file": ("warranty-v2.txt", b"Warranty is 14 days.", "text/plain")},
            headers=headers,
        )
        assert second_upload_response.status_code == 201
        second_upload = second_upload_response.json()
        assert second_upload["file_id"] != upload["file_id"]

        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            files_count = await session.scalar(select(func.count()).select_from(files_orm.FileORM))
            links_count = await session.scalar(
                select(func.count()).select_from(files_orm.FileLinkORM)
            )
            jobs_count = await session.scalar(
                select(func.count()).select_from(business_orm.DocumentIndexingJobORM)
            )
            links_result = await session.execute(
                select(files_orm.FileLinkORM).where(
                    files_orm.FileLinkORM.entity_type == "business_document",
                    files_orm.FileLinkORM.entity_id == document["id"],
                    files_orm.FileLinkORM.purpose == "source",
                )
            )
            links = list(links_result.scalars().all())
            assert files_count == 2
            assert links_count == 2
            assert jobs_count == 2
            assert {link.file_id for link in links} == {upload["file_id"], second_upload["file_id"]}

        updated_document_response = await client.get(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}",
            headers=headers,
        )
        assert updated_document_response.status_code == 200
        updated_document = updated_document_response.json()
        assert updated_document["current_file_id"] == second_upload["file_id"]
        assert updated_document["current_file_version"] == 2
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_document_indexing_worker_and_manual_retry_flow(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Document Shop"},
            headers=headers,
        )
        business = business_response.json()
        document_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents",
            json={"title": "Menu"},
            headers=headers,
        )
        document = document_response.json()
        upload_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}/file",
            files={"file": ("menu.txt", b"Tea 1000 MMK", "text/plain")},
            headers=headers,
        )
        assert upload_response.status_code == 201

        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            processed = await process_document_indexing_jobs(
                session=session,
                file_storage=LocalFileStorage(str(tmp_path)),
            )
            await session.commit()
            assert processed == 1
            chunks = (
                await session.execute(
                    select(business_orm.KnowledgeChunkORM).where(
                        business_orm.KnowledgeChunkORM.business_id == business["id"],
                        business_orm.KnowledgeChunkORM.source_type == "business_document",
                        business_orm.KnowledgeChunkORM.source_id == document["id"],
                        business_orm.KnowledgeChunkORM.status == "active",
                    )
                )
            ).scalars().all()
            assert len(chunks) == 1
            assert chunks[0].content == "Tea 1000 MMK"
            assert len(chunks[0].embedding_json) == 1536

        indexed_response = await client.get(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}",
            headers=headers,
        )
        assert indexed_response.status_code == 200
        indexed = indexed_response.json()
        assert indexed["indexing_status"] == "indexed"
        assert indexed["indexed_at"] is not None
        assert indexed["indexing_error"] is None

        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            document_row = await session.get(business_orm.DocumentORM, document["id"])
            document_row.indexing_status = "failed"
            document_row.indexing_error = "previous failure"
            await session.commit()

        retry_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}/indexing/retry",
            headers=headers,
        )
        assert retry_response.status_code == 200
        retry = retry_response.json()
        assert retry["indexing_status"] == "pending"
        assert retry["indexing_error"] is None

        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            jobs_count = await session.scalar(
                select(func.count()).select_from(business_orm.DocumentIndexingJobORM)
            )
            assert jobs_count == 2
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_document_indexing_worker_retries_three_times_before_failed(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Retry Shop"},
            headers=headers,
        )
        business = business_response.json()
        document_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents",
            json={"title": "Missing File"},
            headers=headers,
        )
        document = document_response.json()
        upload_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}/file",
            files={"file": ("missing.txt", b"content", "text/plain")},
            headers=headers,
        )
        upload = upload_response.json()
        (tmp_path / upload["bucket"] / upload["path"]).unlink()

        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            for attempt in range(1, 4):
                processed = await process_document_indexing_jobs(
                    session=session,
                    file_storage=LocalFileStorage(str(tmp_path)),
                )
                await session.commit()
                assert processed == 1
                document_row = await session.get(business_orm.DocumentORM, document["id"])
                job = (
                    await session.execute(select(business_orm.DocumentIndexingJobORM))
                ).scalar_one()
                assert job.attempt_count == attempt
                if attempt < 3:
                    assert job.status == "pending"
                    assert document_row.indexing_status == "pending"
                else:
                    assert job.status == "failed"
                    assert document_row.indexing_status == "failed"
                    assert document_row.indexing_error is not None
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


async def test_public_agent_session_reuses_single_thread_and_messages(tmp_path) -> None:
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
        settings_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={
                "greeting_message": "Hi! Welcome to Tea Shop.",
                "fallback_message": "A team member can help with that.",
                "handoff_message": "Please leave your name and phone or email.",
            },
            headers=headers,
        )
        settings = settings_response.json()
        await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/activate",
            headers=headers,
        )
        quick_answer_response = await client.post(
            f"/api/v1/businesses/{business['id']}/quick-answers",
            json={
                "question": "Do you deliver?",
                "answer": "Yes, delivery fee depends on township.",
            },
            headers=headers,
        )
        assert quick_answer_response.status_code == 201

        public_response = await client.get(f"/api/v1/public/agents/{settings['public_slug']}")
        assert public_response.status_code == 200
        public_agent = public_response.json()
        assert public_agent["business_name"] == "Tea Shop"
        assert public_agent["agent_status"] == "active"
        assert public_agent["greeting_message"] == "Hi! Welcome to Tea Shop."

        session_response = await client.post(f"/api/v1/public/agents/{settings['public_slug']}/session")
        assert session_response.status_code == 201
        assert "myanmyan_customer_session" in session_response.cookies
        session = session_response.json()
        UUID(session["session_id"])
        UUID(session["customer_id"])
        assert session["is_new"] is True
        assert session["thread"]["status"] == "open"
        assert session["thread"]["messages"] == []

        second_session_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/session"
        )
        assert second_session_response.status_code == 200
        second_session = second_session_response.json()
        assert second_session["session_id"] == session["session_id"]
        assert second_session["customer_id"] == session["customer_id"]
        assert second_session["thread"]["id"] == session["thread"]["id"]
        assert second_session["is_new"] is False

        message_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "Do you deliver?"},
        )
        assert message_response.status_code == 201
        message_payload = message_response.json()
        assert message_payload["customer_message"]["sender_type"] == "customer"
        assert message_payload["agent_message"]["sender_type"] == "agent"
        assert message_payload["agent_message"]["body"] == "Yes, delivery fee depends on township."
        assert message_payload["handoff_recommended"] is False
        assert message_payload["identity_prompt_required"] is False
        assert message_payload["used_sources"][0]["type"] == "quick_answer"
        async with async_sessionmaker(engine, expire_on_commit=False)() as db_session:
            job = (
                await db_session.execute(
                    select(MessageProcessingJobORM).where(
                        MessageProcessingJobORM.message_id == message_payload["customer_message"]["id"]
                    )
                )
            ).scalar_one()
            assert job.status == "pending"
            processed = await process_message_jobs(session=db_session)
            await db_session.commit()
            assert processed >= 1
            completed_job = await db_session.get(MessageProcessingJobORM, job.id)
            assert completed_job.status == "completed"

        fallback_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "I want to order custom cakes"},
        )
        assert fallback_response.status_code == 201
        fallback = fallback_response.json()
        assert fallback["agent_message"]["body"] == "A team member can help with that."
        assert fallback["handoff_recommended"] is True
        assert fallback["identity_prompt_required"] is True
        assert fallback["identity_prompt_reason"] == "order"

        thread_response = await client.get(f"/api/v1/public/agents/{settings['public_slug']}/thread")
        assert thread_response.status_code == 200
        thread = thread_response.json()
        assert thread["id"] == session["thread"]["id"]
        assert thread["status"] == "waiting_for_staff"
        assert thread["agent_mode"] == "paused"
        assert [message["sender_type"] for message in thread["messages"]] == [
            "customer",
            "agent",
            "customer",
            "agent",
        ]

        customer_response = await client.patch(
            f"/api/v1/public/agents/{settings['public_slug']}/customer",
            json={"display_name": "Thiha", "phone": "09123456789"},
        )
        assert customer_response.status_code == 200
        customer = customer_response.json()
        assert customer["id"] == session["customer_id"]
        assert customer["display_name"] == "Thiha"
        assert customer["phone"] == "09123456789"

        paused_message_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "Are you there?"},
        )
        assert paused_message_response.status_code == 201
        paused_payload = paused_message_response.json()
        assert paused_payload["agent_message"]["body"] == "Please leave your name and phone or email."
        assert paused_payload["handoff_recommended"] is True

        summary_response = await client.post(
            f"/api/v1/businesses/{business['id']}/inbox/threads/{thread['id']}/summary",
            headers=headers,
        )
        assert summary_response.status_code == 200
        assert "Recent conversation:" in summary_response.json()["summary"]

        suggested_response = await client.post(
            f"/api/v1/businesses/{business['id']}/inbox/threads/{thread['id']}/suggested-replies",
            headers=headers,
        )
        assert suggested_response.status_code == 201
        suggested = suggested_response.json()
        assert suggested["status"] == "draft"
        assert "A team member will help shortly" in suggested["body"]
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_public_agent_uses_document_rag_and_records_trace(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "RAG Shop", "default_language": "en"},
            headers=headers,
        )
        business = business_response.json()
        settings_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={
                "fallback_message": "A team member can help with that.",
                "handoff_message": "A team member will reply soon.",
            },
            headers=headers,
        )
        settings = settings_response.json()
        await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/activate",
            headers=headers,
        )
        document_response = await client.post(
            f"/api/v1/businesses/{business['id']}/documents",
            json={"title": "Delivery Guide"},
            headers=headers,
        )
        document = document_response.json()
        await client.post(
            f"/api/v1/businesses/{business['id']}/documents/{document['id']}/file",
            files={
                "file": (
                    "delivery.txt",
                    b"Delivery fee depends on township. Downtown delivery is 1500 MMK.",
                    "text/plain",
                )
            },
            headers=headers,
        )
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            await process_document_indexing_jobs(
                session=session,
                file_storage=LocalFileStorage(str(tmp_path)),
            )
            await session.commit()

        await client.post(f"/api/v1/public/agents/{settings['public_slug']}/session")
        message_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={
                "body": "Delivery fee depends on township. Downtown delivery is 1500 MMK."
            },
        )

        assert message_response.status_code == 201
        payload = message_response.json()
        assert payload["handoff_recommended"] is False
        assert payload["identity_prompt_required"] is False
        assert payload["outcome"] == "answered"
        assert payload["confidence"] >= 0.75
        assert payload["agent_trace_id"] is not None
        assert payload["used_sources"][0]["type"] == "business_document"
        assert payload["used_sources"][0]["id"] == document["id"]
        assert "Downtown delivery is 1500 MMK" in payload["agent_message"]["body"]

        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            run = await session.get(AgentRunORM, payload["agent_trace_id"])
            assert run is not None
            assert run.outcome == "answered"
            steps = (
                await session.execute(
                    select(AgentRunStepORM).where(AgentRunStepORM.run_id == run.id)
                )
            ).scalars().all()
            assert {step.name for step in steps} >= {"exact_quick_answer", "rag_retrieval"}
            hits = (
                await session.execute(
                    select(AgentRetrievalHitORM).where(AgentRetrievalHitORM.run_id == run.id)
                )
            ).scalars().all()
            assert len(hits) == 1
            assert hits[0].source_type == "business_document"
            assert hits[0].source_id == document["id"]
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_public_agent_uses_item_tools_for_current_item_truth(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Item Tool Shop"},
            headers=headers,
        )
        business = business_response.json()
        item_response = await client.post(
            f"/api/v1/businesses/{business['id']}/items",
            json={
                "name": "Chocolate Cake",
                "description": "Birthday cake",
                "price": 25000,
                "currency": "MMK",
                "item_type": "bakery",
                "availability_mode": "ask_shop",
                "requires_owner_confirmation": True,
            },
            headers=headers,
        )
        item = item_response.json()
        image_response = await client.post(
            f"/api/v1/businesses/{business['id']}/items/{item['id']}/image",
            files={"file": ("cake.png", b"image", "image/png")},
            headers=headers,
        )
        assert image_response.status_code == 201
        settings_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={"fallback_message": "A team member can help."},
            headers=headers,
        )
        settings = settings_response.json()
        await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/activate",
            headers=headers,
        )
        await client.post(f"/api/v1/public/agents/{settings['public_slug']}/session")

        message_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "Chocolate Cake price"},
        )

        assert message_response.status_code == 201
        payload = message_response.json()
        assert payload["handoff_recommended"] is False
        assert payload["outcome"] == "answered"
        assert payload["used_sources"][0]["type"] == "business_item"
        assert payload["used_sources"][0]["id"] == item["id"]
        assert "Chocolate Cake" in payload["agent_message"]["body"]
        assert "25000.0 MMK" in payload["agent_message"]["body"]
        assert "ask_shop" in payload["agent_message"]["body"]

        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            calls = (
                await session.execute(
                    select(AgentToolCallORM).where(
                        AgentToolCallORM.run_id == payload["agent_trace_id"]
                    )
                )
            ).scalars().all()
            tool_names = {call.tool_name for call in calls}
            assert {
                "search_business_items",
                "get_business_item",
                "get_item_images",
                "get_customer_profile",
            }.issubset(tool_names)
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_business_inbox_handoff_staff_reply_resolve_and_reopen_flow(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Inbox Shop"},
            headers=headers,
        )
        business = business_response.json()
        settings_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={
                "fallback_message": "I need a team member to help.",
                "handoff_message": "A team member will reply soon.",
            },
            headers=headers,
        )
        settings = settings_response.json()
        await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/activate",
            headers=headers,
        )

        await client.post(f"/api/v1/public/agents/{settings['public_slug']}/session")
        fallback_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "Can I order now?"},
        )
        assert fallback_response.status_code == 201
        thread_id = fallback_response.json()["thread_id"]

        list_response = await client.get(
            f"/api/v1/businesses/{business['id']}/inbox/threads?limit=10&offset=0",
            headers=headers,
        )
        assert list_response.status_code == 200
        page = list_response.json()
        assert page["total"] == 1
        assert page["total_pages"] == 1
        assert page["items"][0]["id"] == thread_id
        assert page["items"][0]["status"] == "waiting_for_staff"
        assert page["items"][0]["agent_mode"] == "paused"
        assert page["items"][0]["last_message_body"] == "I need a team member to help."

        detail_response = await client.get(
            f"/api/v1/businesses/{business['id']}/inbox/threads/{thread_id}",
            headers=headers,
        )
        assert detail_response.status_code == 200
        detail = detail_response.json()
        assert detail["id"] == thread_id
        assert [message["sender_type"] for message in detail["messages"]] == [
            "customer",
            "agent",
        ]

        staff_response = await client.post(
            f"/api/v1/businesses/{business['id']}/inbox/threads/{thread_id}/messages",
            json={"body": "Yes, please send your phone number."},
            headers=headers,
        )
        assert staff_response.status_code == 201
        staff_payload = staff_response.json()
        assert staff_payload["sender_type"] == "staff"
        assert staff_payload["body"] == "Yes, please send your phone number."

        resolve_response = await client.post(
            f"/api/v1/businesses/{business['id']}/inbox/threads/{thread_id}/resolve",
            headers=headers,
        )
        assert resolve_response.status_code == 200
        assert resolve_response.json()["status"] == "resolved"

        await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "I have another question"},
        )
        reopened_response = await client.get(
            f"/api/v1/businesses/{business['id']}/inbox/threads/{thread_id}",
            headers=headers,
        )
        assert reopened_response.status_code == 200
        reopened = reopened_response.json()
        assert reopened["status"] == "waiting_for_staff"
        assert reopened["agent_mode"] == "paused"

        return_response = await client.post(
            f"/api/v1/businesses/{business['id']}/inbox/threads/{thread_id}/return-to-agent",
            headers=headers,
        )
        assert return_response.status_code == 200
        assert return_response.json()["status"] == "open"
        assert return_response.json()["agent_mode"] == "active"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_business_inbox_filters_sorting_and_membership(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Sort Shop"},
            headers=headers,
        )
        business = business_response.json()
        settings_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={"fallback_message": "Staff needed."},
            headers=headers,
        )
        settings = settings_response.json()
        await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/activate",
            headers=headers,
        )

        first_session = await client.post(f"/api/v1/public/agents/{settings['public_slug']}/session")
        first_thread_id = first_session.json()["thread"]["id"]
        await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "Unknown first"},
        )

        client.cookies.clear()
        second_session = await client.post(f"/api/v1/public/agents/{settings['public_slug']}/session")
        second_thread_id = second_session.json()["thread"]["id"]
        await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "Unknown second"},
        )
        await client.post(
            f"/api/v1/businesses/{business['id']}/inbox/threads/{second_thread_id}/return-to-agent",
            headers=headers,
        )

        needs_staff_response = await client.get(
            f"/api/v1/businesses/{business['id']}/inbox/threads?sort=needs_staff",
            headers=headers,
        )
        assert needs_staff_response.status_code == 200
        needs_staff = needs_staff_response.json()
        assert needs_staff["items"][0]["id"] == first_thread_id

        newest_response = await client.get(
            f"/api/v1/businesses/{business['id']}/inbox/threads?sort=newest",
            headers=headers,
        )
        assert newest_response.status_code == 200
        newest = newest_response.json()
        assert newest["items"][0]["id"] == second_thread_id

        waiting_response = await client.get(
            f"/api/v1/businesses/{business['id']}/inbox/threads?status=waiting_for_staff",
            headers=headers,
        )
        assert waiting_response.status_code == 200
        assert waiting_response.json()["total"] == 1

        non_member_response = await client.get(
            "/api/v1/businesses/not-a-member/inbox/threads",
            headers=headers,
        )
        assert non_member_response.status_code == 403
        assert non_member_response.json()["error"]["code"] == "business_access_denied"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_public_order_intent_creates_draft_inquiry_and_owner_confirms(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Order Shop"},
            headers=headers,
        )
        business = business_response.json()
        settings_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={
                "fallback_message": "I will create a request for our team.",
                "handoff_message": "A team member will reply soon.",
            },
            headers=headers,
        )
        settings = settings_response.json()
        item_response = await client.post(
            f"/api/v1/businesses/{business['id']}/items",
            json={
                "name": "Chocolate Cake",
                "description": "Birthday cake with custom message",
                "price": 25000,
                "currency": "MMK",
                "item_type": "bakery",
                "availability_mode": "ask_shop",
                "requires_owner_confirmation": True,
                "options": {"sizes": ["1lb", "2lb"], "flavors": ["chocolate"]},
            },
            headers=headers,
        )
        assert item_response.status_code == 201
        item = item_response.json()
        await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/activate",
            headers=headers,
        )
        await client.post(f"/api/v1/public/agents/{settings['public_slug']}/session")
        customer_response = await client.patch(
            f"/api/v1/public/agents/{settings['public_slug']}/customer",
            json={"display_name": "Thiha", "phone": "09123456789"},
        )
        assert customer_response.status_code == 200

        message_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "I want to order 2 chocolate cakes size 1lb with message Happy Birthday"},
        )
        assert message_response.status_code == 201
        message_payload = message_response.json()
        assert message_payload["draft_order"] is not None
        draft_from_message = message_payload["draft_order"]
        assert draft_from_message["status"] == "pending_review"
        assert (
            draft_from_message["customer_note"]
            == "I want to order 2 chocolate cakes size 1lb with message Happy Birthday"
        )
        assert draft_from_message["subtotal"] == 50000
        assert draft_from_message["grand_total"] == 50000
        assert draft_from_message["items"][0]["item_id"] == item["id"]
        assert draft_from_message["items"][0]["item_name"] == "Chocolate Cake"
        assert draft_from_message["items"][0]["quantity"] == 2
        assert draft_from_message["items"][0]["unit_price"] == 25000
        assert "size" in draft_from_message["items"][0]["note"]
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            draft_tool_call = (
                await session.execute(
                    select(AgentToolCallORM).where(
                        AgentToolCallORM.run_id == message_payload["agent_trace_id"],
                        AgentToolCallORM.tool_name == "create_draft_order_inquiry",
                    )
                )
            ).scalar_one()
            assert draft_tool_call.output_summary_json["draft_order_id"] == draft_from_message["id"]
            assert draft_tool_call.output_summary_json["item_id"] == item["id"]
            assert draft_tool_call.output_summary_json["quantity"] == 2

        list_response = await client.get(
            f"/api/v1/businesses/{business['id']}/orders/drafts",
            headers=headers,
        )
        assert list_response.status_code == 200
        page = list_response.json()
        assert page["total"] == 1
        assert page["total_pages"] == 1
        draft = page["items"][0]
        assert draft["id"] == draft_from_message["id"]
        assert draft["thread_id"] == message_payload["thread_id"]
        assert draft["customer"]["display_name"] == "Thiha"
        assert draft["customer"]["phone"] == "09123456789"

        detail_response = await client.get(
            f"/api/v1/businesses/{business['id']}/orders/drafts/{draft['id']}",
            headers=headers,
        )
        assert detail_response.status_code == 200
        assert detail_response.json()["items"][0]["note"].startswith(
            "Extracted from public chat order intent"
        )

        confirm_response = await client.post(
            f"/api/v1/businesses/{business['id']}/orders/drafts/{draft['id']}/confirm",
            headers=headers,
        )
        assert confirm_response.status_code == 200
        confirmed = confirm_response.json()
        assert confirmed["status"] == "confirmed"
        assert confirmed["draft_order_id"] == draft["id"]

        confirmed_drafts_response = await client.get(
            f"/api/v1/businesses/{business['id']}/orders/drafts?status=confirmed",
            headers=headers,
        )
        assert confirmed_drafts_response.status_code == 200
        assert confirmed_drafts_response.json()["total"] == 1
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_business_order_reject_and_membership_flow(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Reject Shop"},
            headers=headers,
        )
        business = business_response.json()
        settings_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={},
            headers=headers,
        )
        settings = settings_response.json()
        await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings/activate",
            headers=headers,
        )
        await client.post(f"/api/v1/public/agents/{settings['public_slug']}/session")
        message_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "Can I book this service?"},
        )
        draft_id = message_response.json()["draft_order"]["id"]

        non_member_response = await client.get(
            "/api/v1/businesses/not-a-member/orders/drafts",
            headers=headers,
        )
        assert non_member_response.status_code == 403
        assert non_member_response.json()["error"]["code"] == "business_access_denied"

        reject_response = await client.post(
            f"/api/v1/businesses/{business['id']}/orders/drafts/{draft_id}/reject",
            json={"reason": "Unavailable today"},
            headers=headers,
        )
        assert reject_response.status_code == 200
        rejected = reject_response.json()
        assert rejected["status"] == "rejected"
        assert rejected["rejection_reason"] == "Unavailable today"

        confirm_rejected_response = await client.post(
            f"/api/v1/businesses/{business['id']}/orders/drafts/{draft_id}/confirm",
            headers=headers,
        )
        assert confirm_rejected_response.status_code == 409
        assert confirm_rejected_response.json()["error"]["code"] == "draft_order_not_confirmable"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()


async def test_public_agent_rejects_paused_or_missing_session(tmp_path) -> None:
    client, mail_service, engine = await _make_client(str(tmp_path))
    try:
        token = await _register_and_login(client, mail_service)
        headers = {"Authorization": f"Bearer {token}"}
        business_response = await client.post(
            "/api/v1/businesses",
            json={"name": "Paused Shop"},
            headers=headers,
        )
        business = business_response.json()
        settings_response = await client.post(
            f"/api/v1/businesses/{business['id']}/agent-settings",
            json={},
            headers=headers,
        )
        settings = settings_response.json()

        public_response = await client.get(f"/api/v1/public/agents/{settings['public_slug']}")
        assert public_response.status_code == 404
        assert public_response.json()["error"]["code"] == "public_agent_not_found"

        message_response = await client.post(
            f"/api/v1/public/agents/{settings['public_slug']}/thread/messages",
            json={"body": "Hello"},
        )
        assert message_response.status_code == 404
        assert message_response.json()["error"]["code"] == "public_agent_not_found"
    finally:
        app.dependency_overrides.clear()
        await client.aclose()
        await engine.dispose()
