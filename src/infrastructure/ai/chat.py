from typing import Any

from src.domains.agent.llm import (
    DeterministicStructuredDecisionProvider,
    StructuredAgentDecision,
    StructuredDecisionProvider,
)
from src.shared.config import Settings


class LangChainStructuredDecisionProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str | None = None,
    ) -> None:
        from langchain_openai import ChatOpenAI

        kwargs: dict[str, Any] = {"api_key": api_key, "model": model}
        if base_url:
            kwargs["base_url"] = base_url
        self.client = ChatOpenAI(**kwargs).with_structured_output(StructuredAgentDecision)

    async def decide(self, context: dict[str, Any]) -> StructuredAgentDecision:
        prompt = (
            "Return a customer support decision using only the provided grounded context. "
            "Do not invent price, availability, chronology, or customer details.\n"
            f"Context: {context}"
        )
        result = await self.client.ainvoke(prompt)
        if not isinstance(result, StructuredAgentDecision):
            return StructuredAgentDecision.model_validate(result)
        return result


def create_structured_decision_provider(settings: Settings) -> StructuredDecisionProvider:
    provider = settings.chat_provider.strip().lower()
    if provider == "openai":
        if not settings.llm_api_key:
            raise RuntimeError("MYANMYAN_LLM_API_KEY is required for OpenAI chat")
        return LangChainStructuredDecisionProvider(
            api_key=settings.llm_api_key,
            model=settings.chat_model,
            base_url=settings.llm_base_url or None,
        )
    if provider == "fake":
        return DeterministicStructuredDecisionProvider()
    raise RuntimeError(f"Unsupported chat provider: {settings.chat_provider}")
