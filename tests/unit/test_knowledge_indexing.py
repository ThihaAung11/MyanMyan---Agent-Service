import pytest

from src.domains.knowledge.service import (
    FakeEmbeddingProvider,
    chunk_text,
    extract_text,
    knowledge_text_for_business_item,
    knowledge_text_for_quick_answer,
)


def test_chunk_text_uses_overlap() -> None:
    chunks = chunk_text("abcdefghijklmnopqrstuvwxyz", chunk_size=10, overlap=3)

    assert chunks == ["abcdefghij", "hijklmnopq", "opqrstuvwx", "vwxyz"]


def test_extract_text_supports_plain_markdown_csv_and_json() -> None:
    assert extract_text(b"hello", "text/plain") == "hello"
    assert extract_text(b"# Title", "text/markdown") == "# Title"
    assert extract_text(b"name,price\nTea,1000", "text/csv") == "name,price\nTea,1000"
    assert extract_text(b'{"name":"Tea","price":1000}', "application/json") == (
        '{\n  "name": "Tea",\n  "price": 1000\n}'
    )


def test_extract_text_rejects_unsupported_mime_type() -> None:
    with pytest.raises(ValueError, match="Unsupported document text extraction type"):
        extract_text(b"%PDF", "application/pdf")


async def test_fake_embedding_provider_returns_fixed_dimensions() -> None:
    provider = FakeEmbeddingProvider(dimensions=1536)

    vectors = await provider.embed_texts(["hello", "hello", "world"])

    assert len(vectors) == 3
    assert len(vectors[0]) == 1536
    assert vectors[0] == vectors[1]
    assert vectors[0] != vectors[2]


def test_knowledge_text_builders_include_source_truth() -> None:
    item_text = knowledge_text_for_business_item(
        name="Chocolate Cake",
        description="Birthday cake",
        price=25000,
        currency="MMK",
        item_type="bakery",
        availability_mode="ask_shop",
        requires_owner_confirmation=True,
        options={"sizes": ["1lb", "2lb"]},
    )
    quick_answer_text = knowledge_text_for_quick_answer(
        question="Do you deliver?",
        answer="Yes, delivery fee depends on location.",
    )

    assert "Chocolate Cake" in item_text
    assert "ask_shop" in item_text
    assert "owner confirmation required" in item_text
    assert "Do you deliver?" in quick_answer_text
