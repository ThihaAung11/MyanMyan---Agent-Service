import csv
import hashlib
import json
import math
from io import StringIO
from typing import Any, Protocol


SUPPORTED_TEXT_EXTRACTION_MIME_TYPES = {
    "application/json",
    "text/csv",
    "text/markdown",
    "text/plain",
}


class EmbeddingProvider(Protocol):
    dimensions: int

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class FakeEmbeddingProvider:
    def __init__(self, dimensions: int = 1536) -> None:
        self.dimensions = dimensions

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [_fake_embedding(text, self.dimensions) for text in texts]


def extract_text(content: bytes, mime_type: str) -> str:
    if mime_type not in SUPPORTED_TEXT_EXTRACTION_MIME_TYPES:
        raise ValueError(f"Unsupported document text extraction type: {mime_type}")
    text = content.decode("utf-8")
    if mime_type == "application/json":
        return json.dumps(json.loads(text), ensure_ascii=False, indent=2)
    if mime_type == "text/csv":
        rows = list(csv.reader(StringIO(text)))
        return "\n".join(",".join(cell.strip() for cell in row) for row in rows)
    return text


def chunk_text(text: str, *, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    normalized = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if not normalized:
        return []
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        chunk = normalized[start : start + chunk_size].strip()
        if chunk:
            chunks.append(chunk)
        if start + chunk_size >= len(normalized):
            break
        start += chunk_size - overlap
    return chunks


def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def knowledge_text_for_quick_answer(*, question: str, answer: str) -> str:
    return f"Question: {question}\nAnswer: {answer}"


def knowledge_text_for_business_item(
    *,
    name: str,
    description: str | None,
    price: float | None,
    currency: str | None,
    item_type: str,
    availability_mode: str,
    requires_owner_confirmation: bool,
    options: dict[str, Any],
) -> str:
    parts = [
        f"Item: {name}",
        f"Type: {item_type}",
        f"Availability: {availability_mode}",
    ]
    if description:
        parts.append(f"Description: {description}")
    if price is not None:
        parts.append(f"Price: {price} {currency or ''}".strip())
    if requires_owner_confirmation:
        parts.append("Order policy: owner confirmation required")
    if options:
        parts.append(f"Options: {json.dumps(options, ensure_ascii=False, sort_keys=True)}")
    return "\n".join(parts)


def _fake_embedding(text: str, dimensions: int) -> list[float]:
    vector = [0.0] * dimensions
    words = [word for word in text.lower().replace("\n", " ").split(" ") if word]
    for word in words:
        digest = hashlib.sha256(word.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        vector[index] += 1.0
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]
