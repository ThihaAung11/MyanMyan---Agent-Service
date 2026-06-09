from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, AsyncEngine, async_sessionmaker, create_async_engine

from src.infrastructure.database.base import Base
from src.domains.knowledge.service import FakeEmbeddingProvider
from src.infrastructure.database.business.orm import BusinessItemORM
from src.infrastructure.database.business.repository import BusinessRepository
from src.infrastructure.database.commerce.orm import (
    CustomerORM,
    DraftOrderItemORM,
    DraftOrderORM,
)
from src.infrastructure.database.commerce.repository import CommerceRepository
from src.infrastructure.database.core.orm import BusinessMembershipORM, BusinessORM, UserORM
from src.infrastructure.database.core.orm import PasswordCredentialORM
from src.infrastructure.database.core.repository import SqlAlchemyOtpStore
from src.infrastructure.database.identity.repository import SqlAlchemyUserRepository
from src.infrastructure.database.files.orm import FileLinkORM, FileORM
from src.infrastructure.database.files.repository import FilesRepository


async def _make_session() -> tuple[AsyncSession, AsyncEngine]:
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
    return session_factory(), engine


async def test_repository_flow_user_business_file_and_draft_order_confirm() -> None:
    session, engine = await _make_session()
    try:

        # Seed minimum tenant/user state.
        business = BusinessORM(
            id="biz-1",
            name="Demo Biz",
            slug="demo-biz",
            timezone="UTC",
            default_language="en",
            status="active",
        )
        user = UserORM(
            id="usr-1",
            email="owner@example.com",
            full_name="Owner",
            role="business_owner",
            status="active",
        )
        membership = BusinessMembershipORM(
            id="mem-1",
            business_id=business.id,
            user_id=user.id,
            role="business_owner",
        )
        session.add_all([business, user, membership])
        await session.flush()

        # File + file link flow.
        files_repo = FilesRepository(session)
        file_row = await files_repo.create_file(
            FileORM(
                id="file-1",
                business_id=business.id,
                bucket="avatars",
                path="users/usr-1.png",
                mime_type="image/png",
                size_bytes=42,
                uploaded_by_user_id=user.id,
            )
        )
        await files_repo.attach_file(
            FileLinkORM(
                id="flink-1",
                business_id=business.id,
                file_id=file_row.id,
                entity_type="user",
                entity_id=user.id,
                purpose="avatar",
                sort_order=0,
            )
        )
        linked = await files_repo.list_entity_files(business.id, "user", user.id)
        assert len(linked) == 1

        # Item flow.
        business_repo = BusinessRepository(session)
        item = await business_repo.create_item(
            BusinessItemORM(
                id="item-1",
                business_id=business.id,
                name="Burger",
                description="Spicy burger",
                price=10.0,
                currency="USD",
                status="active",
                item_type="food",
                availability_mode="ask_shop",
                requires_owner_confirmation=True,
                options_json={"spice_levels": ["mild", "spicy"]},
            )
        )
        listed_items = await business_repo.list_items(business.id)
        assert len(listed_items) == 1
        assert listed_items[0].id == item.id
        assert listed_items[0].item_type == "food"
        assert listed_items[0].availability_mode == "ask_shop"
        assert listed_items[0].requires_owner_confirmation is True
        assert listed_items[0].options_json == {"spice_levels": ["mild", "spicy"]}
        assert await business_repo.count_items(business.id) == 1

        # Draft order + confirm flow.
        session.add(
            CustomerORM(
                id="cus-1",
                business_id=business.id,
                display_name="Alice",
                email="alice@example.com",
                phone=None,
            )
        )
        await session.flush()

        commerce_repo = CommerceRepository(session)
        draft = await commerce_repo.create_draft_order(
            draft_order=DraftOrderORM(
                id="drf-1",
                business_id=business.id,
                customer_id="cus-1",
                status="pending_review",
                currency="USD",
                subtotal=10.0,
                tax_total=0.5,
                grand_total=10.5,
                created_by_type="agent",
                created_by_user_id=user.id,
            ),
            draft_items=[
                DraftOrderItemORM(
                    id="dri-1",
                    draft_order_id="drf-1",
                    item_id=item.id,
                    item_name="Burger",
                    unit_price=10.0,
                    quantity=1,
                    line_total=10.0,
                    note=None,
                )
            ],
        )
        assert draft.id == "drf-1"

        order = await commerce_repo.confirm_draft_order("drf-1", confirmed_by_user_id=user.id)
        assert order is not None
        assert order.status == "confirmed"
    finally:
        await session.close()
        await engine.dispose()


async def test_user_repository_creates_uuid_user_and_password_credential() -> None:
    session, engine = await _make_session()
    try:
        repository = SqlAlchemyUserRepository(session)

        user = await repository.create_email_user(
            email="OWNER@example.com",
            full_name="Owner",
            password_hash="hashed-password",
        )

        UUID(user.id)
        assert user.email == "owner@example.com"
        assert user.role == "business_owner"

        result = await session.execute(
            select(PasswordCredentialORM).where(PasswordCredentialORM.user_id == user.id)
        )
        credential = result.scalar_one()
        assert credential.password_hash == "hashed-password"
        assert await repository.get_password_hash(user_id=user.id) == "hashed-password"

        otp_store = SqlAlchemyOtpStore(session)
        await otp_store.update_password(user_id=user.id, password_hash="new-hash")
        assert await repository.get_password_hash(user_id=user.id) == "new-hash"
    finally:
        await session.close()
        await engine.dispose()


async def test_user_repository_backfills_missing_password_credential() -> None:
    session, engine = await _make_session()
    try:
        session.add(
            UserORM(
                id="usr-existing",
                email="owner@example.com",
                full_name="Owner",
                role="business_owner",
                status="active",
            )
        )
        await session.flush()

        repository = SqlAlchemyUserRepository(session)
        user = await repository.create_email_user(
            email="owner@example.com",
            full_name="Ignored",
            password_hash="backfilled-hash",
        )

        assert user.id == "usr-existing"
        assert await repository.get_password_hash(user_id=user.id) == "backfilled-hash"
    finally:
        await session.close()
        await engine.dispose()


async def test_business_repository_indexes_and_retrieves_knowledge_chunks() -> None:
    session, engine = await _make_session()
    try:
        business_repo = BusinessRepository(session)
        embedding_provider = FakeEmbeddingProvider(dimensions=1536)
        vectors = await embedding_provider.embed_texts(
            ["Delivery fee depends on location.", "Chocolate cake preorder is required."]
        )

        await business_repo.replace_knowledge_chunks(
            business_id="biz-1",
            source_type="business_document",
            source_id="doc-1",
            source_version=1,
            chunks=[
                {
                    "title": "Delivery",
                    "content": "Delivery fee depends on location.",
                    "embedding": vectors[0],
                    "metadata": {"chunk_index": 0},
                },
                {
                    "title": "Cake",
                    "content": "Chocolate cake preorder is required.",
                    "embedding": vectors[1],
                    "metadata": {"chunk_index": 1},
                },
            ],
        )
        await business_repo.replace_knowledge_chunks(
            business_id="biz-2",
            source_type="business_document",
            source_id="doc-2",
            source_version=1,
            chunks=[
                {
                    "title": "Other tenant",
                    "content": "Delivery fee depends on location.",
                    "embedding": vectors[0],
                    "metadata": {},
                }
            ],
        )

        query_vector = (await embedding_provider.embed_texts(["Chocolate cake preorder"]))[0]
        hits = await business_repo.search_knowledge_chunks(
            business_id="biz-1",
            query_embedding=query_vector,
            top_k=1,
            min_similarity=0.0,
        )

        assert len(hits) == 1
        assert hits[0][0].business_id == "biz-1"
        assert hits[0][0].title == "Cake"
        assert hits[0][1] > 0
    finally:
        await session.close()
        await engine.dispose()
