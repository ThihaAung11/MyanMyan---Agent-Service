from typing import Any, Protocol

from pydantic import BaseModel, Field, field_validator


class StructuredAgentDecision(BaseModel):
    reply: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    outcome: str
    handoff_recommended: bool
    identity_prompt_reason: str | None = None

    @field_validator("outcome")
    @classmethod
    def validate_outcome(cls, value: str) -> str:
        if value not in {"answered", "handed_off", "draft_created", "failed"}:
            raise ValueError("unsupported outcome")
        return value


class StructuredDecisionProvider(Protocol):
    async def decide(self, context: dict[str, Any]) -> StructuredAgentDecision:
        raise NotImplementedError


class DeterministicStructuredDecisionProvider:
    async def decide(self, context: dict[str, Any]) -> StructuredAgentDecision:
        if context.get("reply"):
            return StructuredAgentDecision(
                reply=context["reply"],
                confidence=_clamp_confidence(float(context.get("confidence", 0.8))),
                outcome=context.get("outcome", "answered"),
                handoff_recommended=bool(context.get("handoff_recommended", False)),
                identity_prompt_reason=context.get("identity_prompt_reason"),
            )
        return StructuredAgentDecision(
            reply=context["fallback_message"],
            confidence=0.0,
            outcome="handed_off",
            handoff_recommended=True,
            identity_prompt_reason=context.get("identity_prompt_reason") or "handoff",
        )


def _clamp_confidence(value: float) -> float:
    return max(0.0, min(1.0, value))
