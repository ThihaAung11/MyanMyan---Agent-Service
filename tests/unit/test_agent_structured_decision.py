import pytest
from pydantic import ValidationError

from src.domains.agent.llm import (
    DeterministicStructuredDecisionProvider,
    StructuredAgentDecision,
)


def test_structured_agent_decision_validates_outcome() -> None:
    with pytest.raises(ValidationError):
        StructuredAgentDecision(
            reply="Unsupported",
            confidence=0.5,
            outcome="maybe",
            handoff_recommended=False,
        )


async def test_deterministic_decision_provider_returns_valid_answer() -> None:
    provider = DeterministicStructuredDecisionProvider()

    decision = await provider.decide(
        {
            "reply": "Delivery fee depends on township.",
            "confidence": 0.8,
            "outcome": "answered",
            "handoff_recommended": False,
        }
    )

    assert decision.reply == "Delivery fee depends on township."
    assert decision.confidence == 0.8
    assert decision.outcome == "answered"
