from src.infrastructure.database.base import Base
from src.infrastructure.database.business import orm as business_orm  # noqa: F401
from src.infrastructure.database.commerce import orm as commerce_orm  # noqa: F401
from src.infrastructure.database.core import orm as core_orm  # noqa: F401
from src.infrastructure.database.files import orm as files_orm  # noqa: F401


def test_expected_schema_tables_exist_in_metadata() -> None:
    table_keys = set(Base.metadata.tables.keys())

    expected = {
        "core.users",
        "core.businesses",
        "core.business_memberships",
        "core.user_identities",
        "files.files",
        "files.file_links",
        "business.business_items",
        "business.faq_entries",
        "business.documents",
        "business.agent_settings",
        "commerce.customers",
        "commerce.customer_channel_identities",
        "commerce.draft_orders",
        "commerce.draft_order_items",
        "commerce.orders",
        "commerce.order_items",
    }

    assert expected.issubset(table_keys)


def test_file_links_has_entity_lookup_columns() -> None:
    file_links = Base.metadata.tables["files.file_links"]

    assert "entity_type" in file_links.c
    assert "entity_id" in file_links.c
    assert "purpose" in file_links.c
