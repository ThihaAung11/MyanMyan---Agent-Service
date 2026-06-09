from src.infrastructure.database.base import Base
from src.infrastructure.database.agent import orm as agent_orm  # noqa: F401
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
        "business.document_indexing_jobs",
        "business.knowledge_chunks",
        "business.agent_settings",
        "commerce.customers",
        "commerce.customer_sessions",
        "commerce.customer_channel_identities",
        "commerce.message_threads",
        "commerce.messages",
        "commerce.message_processing_jobs",
        "commerce.thread_summaries",
        "commerce.suggested_replies",
        "commerce.draft_orders",
        "commerce.draft_order_items",
        "commerce.orders",
        "commerce.order_items",
        "commerce.agent_runs",
        "commerce.agent_run_steps",
        "commerce.agent_retrieval_hits",
        "commerce.agent_tool_calls",
    }

    assert expected.issubset(table_keys)


def test_file_links_has_entity_lookup_columns() -> None:
    file_links = Base.metadata.tables["files.file_links"]

    assert "entity_type" in file_links.c
    assert "entity_id" in file_links.c
    assert "purpose" in file_links.c


def test_documents_have_indexing_metadata_columns() -> None:
    documents = Base.metadata.tables["business.documents"]
    jobs = Base.metadata.tables["business.document_indexing_jobs"]

    assert "indexing_status" in documents.c
    assert "indexed_at" in documents.c
    assert "indexing_error" in documents.c
    assert "current_file_id" in documents.c
    assert "current_file_version" in documents.c
    assert "attempt_count" in jobs.c
    assert "max_attempts" in jobs.c


def test_knowledge_chunks_have_pgvector_ready_columns() -> None:
    chunks = Base.metadata.tables["business.knowledge_chunks"]

    assert "source_type" in chunks.c
    assert "source_id" in chunks.c
    assert "source_version" in chunks.c
    assert "content_hash" in chunks.c
    assert "embedding" in chunks.c
    assert "embedding_json" in chunks.c
    assert "status" in chunks.c


def test_draft_orders_have_chat_review_columns() -> None:
    draft_orders = Base.metadata.tables["commerce.draft_orders"]

    assert "thread_id" in draft_orders.c
    assert "customer_note" in draft_orders.c
    assert "rejection_reason" in draft_orders.c
    assert "rejected_by_user_id" in draft_orders.c
    assert "rejected_at" in draft_orders.c


def test_agent_trace_tables_keep_debuggable_runtime_metadata() -> None:
    runs = Base.metadata.tables["commerce.agent_runs"]
    steps = Base.metadata.tables["commerce.agent_run_steps"]
    retrieval_hits = Base.metadata.tables["commerce.agent_retrieval_hits"]
    tool_calls = Base.metadata.tables["commerce.agent_tool_calls"]

    assert "request_id" in runs.c
    assert "provider_trace_id" in runs.c
    assert "outcome" in runs.c
    assert "latency_ms" in runs.c
    assert "token_metadata_json" in runs.c
    assert "duration_ms" in steps.c
    assert "score" in retrieval_hits.c
    assert "arguments_summary_json" in tool_calls.c
    assert "output_summary_json" in tool_calls.c


def test_inbox_assistance_and_message_job_tables_exist() -> None:
    jobs = Base.metadata.tables["commerce.message_processing_jobs"]
    summaries = Base.metadata.tables["commerce.thread_summaries"]
    suggested = Base.metadata.tables["commerce.suggested_replies"]

    assert "job_type" in jobs.c
    assert "attempt_count" in jobs.c
    assert "summary" in summaries.c
    assert "body" in suggested.c
