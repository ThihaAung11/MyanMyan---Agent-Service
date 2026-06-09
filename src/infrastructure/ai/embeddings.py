from typing import Any

from src.domains.knowledge.service import EmbeddingProvider, FakeEmbeddingProvider
from src.shared.config import Settings


class LangChainOpenAIEmbeddingProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        dimensions: int,
        base_url: str | None = None,
    ) -> None:
        from langchain_openai import OpenAIEmbeddings

        kwargs: dict[str, Any] = {
            "api_key": api_key,
            "model": model,
            "dimensions": dimensions,
        }
        if base_url:
            kwargs["base_url"] = base_url
        self.client = OpenAIEmbeddings(**kwargs)
        self.dimensions = dimensions

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return await self.client.aembed_documents(texts)


def create_embedding_provider(settings: Settings) -> EmbeddingProvider:
    provider = settings.embedding_provider.strip().lower()
    if provider == "openai":
        if not settings.llm_api_key:
            raise RuntimeError("MYANMYAN_LLM_API_KEY is required for OpenAI embeddings")
        return LangChainOpenAIEmbeddingProvider(
            api_key=settings.llm_api_key,
            model=settings.embedding_model,
            dimensions=settings.embedding_dimensions,
            base_url=settings.llm_base_url or None,
        )
    if provider == "fake":
        return FakeEmbeddingProvider(dimensions=settings.embedding_dimensions)
    raise RuntimeError(f"Unsupported embedding provider: {settings.embedding_provider}")
