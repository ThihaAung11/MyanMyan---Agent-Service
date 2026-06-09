from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.agent.orm import (
    AgentRetrievalHitORM,
    AgentRunORM,
    AgentRunStepORM,
    AgentToolCallORM,
)
from src.infrastructure.observability.ai import summarize_safe_payload


class AgentTraceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_run(
        self,
        *,
        business_id: str,
        thread_id: str | None,
        customer_id: str | None,
        request_id: str | None,
        provider_trace_id: str | None = None,
        model_name: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AgentRunORM:
        run = AgentRunORM(
            id=str(uuid4()),
            business_id=business_id,
            thread_id=thread_id,
            customer_id=customer_id,
            request_id=request_id,
            provider_trace_id=provider_trace_id,
            model_name=model_name,
            outcome="started",
            latency_ms=None,
            token_metadata_json={},
            metadata_json=summarize_safe_payload(metadata),
        )
        self.session.add(run)
        await self.session.flush()
        return run

    async def finish_run(
        self,
        run: AgentRunORM,
        *,
        outcome: str,
        latency_ms: int | None = None,
        token_metadata: dict[str, Any] | None = None,
    ) -> AgentRunORM:
        run.outcome = outcome
        run.latency_ms = latency_ms
        run.token_metadata_json = summarize_safe_payload(token_metadata)
        await self.session.flush()
        return run

    async def create_step(
        self,
        *,
        run_id: str,
        name: str,
        status: str,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
        duration_ms: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AgentRunStepORM:
        step = AgentRunStepORM(
            id=str(uuid4()),
            run_id=run_id,
            name=name,
            status=status,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            metadata_json=summarize_safe_payload(metadata),
        )
        self.session.add(step)
        await self.session.flush()
        return step

    async def create_retrieval_hit(
        self,
        *,
        run_id: str,
        source_type: str,
        source_id: str,
        title: str | None,
        score: float | None,
        metadata: dict[str, Any] | None = None,
    ) -> AgentRetrievalHitORM:
        hit = AgentRetrievalHitORM(
            id=str(uuid4()),
            run_id=run_id,
            source_type=source_type,
            source_id=source_id,
            title=title,
            score=score,
            metadata_json=summarize_safe_payload(metadata),
        )
        self.session.add(hit)
        await self.session.flush()
        return hit

    async def create_tool_call(
        self,
        *,
        run_id: str,
        tool_name: str,
        status: str,
        duration_ms: int | None = None,
        arguments: dict[str, Any] | None = None,
        output: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> AgentToolCallORM:
        call = AgentToolCallORM(
            id=str(uuid4()),
            run_id=run_id,
            tool_name=tool_name,
            status=status,
            duration_ms=duration_ms,
            arguments_summary_json=summarize_safe_payload(arguments),
            output_summary_json=summarize_safe_payload(output),
            error=error[:500] if error is not None else None,
        )
        self.session.add(call)
        await self.session.flush()
        return call
