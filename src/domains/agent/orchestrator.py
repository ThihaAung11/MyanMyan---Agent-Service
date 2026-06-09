from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from src.domains.agent.tools import AgentToolbox
from src.domains.customer.schemas import PublicAgentSourceResponse


class AgentDecision(TypedDict):
    reply: str
    sources: list[PublicAgentSourceResponse]
    handoff_recommended: bool
    identity_prompt_reason: str | None
    confidence: float
    outcome: str


class AgentState(TypedDict, total=False):
    settings: Any
    message: str
    normalized_message: str
    business_id: str
    customer_id: str
    run_id: str | None
    active_answers: list[Any]
    quick_answer: Any | None
    retrieval_hits: list[tuple[Any, float]]
    item_matches: list[dict[str, Any]]
    order_intent: bool
    decision: AgentDecision


class LangGraphAgentOrchestrator:
    def __init__(
        self,
        *,
        business_repository: Any,
        embedding_provider: Any | None,
        toolbox: AgentToolbox,
        trace_repository: Any | None,
        decision_provider: Any,
        rag_top_k: int,
        rag_min_similarity: float,
    ) -> None:
        self.business_repository = business_repository
        self.embedding_provider = embedding_provider
        self.toolbox = toolbox
        self.trace_repository = trace_repository
        self.decision_provider = decision_provider
        self.rag_top_k = rag_top_k
        self.rag_min_similarity = rag_min_similarity
        self.graph = self._build_graph()

    async def run(
        self,
        *,
        settings: Any,
        message: str,
        customer_id: str,
        run_id: str | None,
    ) -> AgentDecision:
        initial: AgentState = {
            "settings": settings,
            "message": message,
            "normalized_message": _normalize_text(message),
            "business_id": settings.business_id,
            "customer_id": customer_id,
            "run_id": run_id,
        }
        result = await self.graph.ainvoke(initial)
        return result["decision"]

    def _build_graph(self) -> Any:
        graph = StateGraph(AgentState)
        graph.add_node("load_quick_answers", self._load_quick_answers)
        graph.add_node("exact_quick_answer", self._exact_quick_answer)
        graph.add_node("classify_intent", self._classify_intent)
        graph.add_node("retrieve_knowledge", self._retrieve_knowledge)
        graph.add_node("call_item_tools", self._call_item_tools)
        graph.add_node("finalize", self._finalize)
        graph.set_entry_point("load_quick_answers")
        graph.add_edge("load_quick_answers", "exact_quick_answer")
        graph.add_conditional_edges(
            "exact_quick_answer",
            self._after_quick_answer,
            {"done": END, "continue": "classify_intent"},
        )
        graph.add_edge("classify_intent", "retrieve_knowledge")
        graph.add_edge("retrieve_knowledge", "call_item_tools")
        graph.add_edge("call_item_tools", "finalize")
        graph.add_edge("finalize", END)
        return graph.compile()

    async def _load_quick_answers(self, state: AgentState) -> dict[str, Any]:
        active_answers = await self.business_repository.list_active_quick_answers(
            state["business_id"]
        )
        return {"active_answers": active_answers}

    async def _exact_quick_answer(self, state: AgentState) -> dict[str, Any]:
        for quick_answer in state["active_answers"]:
            if _normalize_text(quick_answer.question) == state["normalized_message"]:
                await self._record_step(
                    state,
                    name="exact_quick_answer",
                    status="matched",
                    metadata={"quick_answer_id": quick_answer.id},
                )
                return {
                    "quick_answer": quick_answer,
                    "decision": {
                        "reply": quick_answer.answer,
                        "sources": [
                            PublicAgentSourceResponse(
                                type="quick_answer",
                                id=quick_answer.id,
                                title=quick_answer.question,
                            )
                        ],
                        "handoff_recommended": False,
                        "identity_prompt_reason": None,
                        "confidence": 1.0,
                        "outcome": "answered",
                    },
                }
        await self._record_step(state, name="exact_quick_answer", status="miss")
        return {"quick_answer": None}

    def _after_quick_answer(self, state: AgentState) -> str:
        return "done" if state.get("decision") is not None else "continue"

    async def _classify_intent(self, state: AgentState) -> dict[str, Any]:
        order_intent = _identity_prompt_reason(state["message"]) == "order"
        await self._record_step(
            state,
            name="classify_intent",
            status="completed",
            metadata={"order_intent": order_intent},
        )
        return {"order_intent": order_intent}

    async def _retrieve_knowledge(self, state: AgentState) -> dict[str, Any]:
        if self.embedding_provider is None:
            await self._record_step(state, name="rag_retrieval", status="disabled")
            return {"retrieval_hits": []}
        query_embedding = (await self.embedding_provider.embed_texts([state["message"]]))[0]
        hits = await self.business_repository.search_knowledge_chunks(
            business_id=state["business_id"],
            query_embedding=query_embedding,
            top_k=self.rag_top_k,
            min_similarity=self.rag_min_similarity,
        )
        await self._record_step(
            state,
            name="rag_retrieval",
            status="hit" if hits else "miss",
            metadata={"hit_count": len(hits)},
        )
        if self.trace_repository is not None and state.get("run_id") is not None:
            for chunk, score in hits:
                await self.trace_repository.create_retrieval_hit(
                    run_id=state["run_id"],
                    source_type=chunk.source_type,
                    source_id=chunk.source_id,
                    title=chunk.title,
                    score=score,
                    metadata={
                        "chunk_id": chunk.id,
                        "chunk_index": chunk.chunk_index,
                        "source_version": chunk.source_version,
                    },
                )
        return {"retrieval_hits": hits}

    async def _call_item_tools(self, state: AgentState) -> dict[str, Any]:
        matches = await self.toolbox.search_business_items(
            run_id=state.get("run_id"),
            business_id=state["business_id"],
            query=state["message"],
        )
        if matches:
            first = await self.toolbox.get_business_item(
                run_id=state.get("run_id"),
                business_id=state["business_id"],
                item_id=matches[0]["id"],
            )
            await self.toolbox.get_item_images(
                run_id=state.get("run_id"),
                business_id=state["business_id"],
                item_id=matches[0]["id"],
            )
            matches = [first] if first is not None else matches
        await self.toolbox.get_customer_profile(
            run_id=state.get("run_id"),
            customer_id=state["customer_id"],
        )
        if state.get("order_intent"):
            await self.toolbox.get_draft_orders(
                run_id=state.get("run_id"),
                business_id=state["business_id"],
                customer_id=state["customer_id"],
            )
        return {"item_matches": matches}

    async def _finalize(self, state: AgentState) -> dict[str, Any]:
        hits = state.get("retrieval_hits", [])
        if hits:
            top_chunk, confidence = hits[0]
            structured = await self.decision_provider.decide(
                {
                    "reply": top_chunk.content,
                    "confidence": confidence,
                    "outcome": "answered",
                    "handoff_recommended": False,
                    "identity_prompt_reason": "order" if state.get("order_intent") else None,
                    "sources": [{"type": top_chunk.source_type, "id": top_chunk.source_id}],
                    "fallback_message": state["settings"].fallback_message,
                }
            )
            return {
                "decision": {
                    "reply": structured.reply,
                    "sources": [
                        PublicAgentSourceResponse(
                            type=top_chunk.source_type,
                            id=top_chunk.source_id,
                            title=top_chunk.title or top_chunk.source_type,
                        )
                    ],
                    "handoff_recommended": structured.handoff_recommended,
                    "identity_prompt_reason": structured.identity_prompt_reason,
                    "confidence": structured.confidence,
                    "outcome": structured.outcome,
                }
            }

        item_matches = state.get("item_matches", [])
        if item_matches:
            item = item_matches[0]
            price = (
                f"{item['price']} {item['currency'] or ''}".strip()
                if item.get("price") is not None
                else "Please ask the shop to confirm price."
            )
            reply = (
                f"{item['name']} is {item['availability_mode']}. "
                f"Price: {price}. Final availability must be confirmed by the shop."
            )
            structured = await self.decision_provider.decide(
                {
                    "reply": reply,
                    "confidence": 0.9,
                    "outcome": "answered",
                    "handoff_recommended": False,
                    "identity_prompt_reason": "order" if state.get("order_intent") else None,
                    "item": item,
                    "fallback_message": state["settings"].fallback_message,
                }
            )
            return {
                "decision": {
                    "reply": structured.reply,
                    "sources": [
                        PublicAgentSourceResponse(
                            type="business_item",
                            id=item["id"],
                            title=item["name"],
                        )
                    ],
                    "handoff_recommended": structured.handoff_recommended,
                    "identity_prompt_reason": structured.identity_prompt_reason,
                    "confidence": structured.confidence,
                    "outcome": structured.outcome,
                }
            }

        reason = _identity_prompt_reason(state["message"])
        await self.toolbox.recommend_handoff(run_id=state.get("run_id"), reason=reason)
        structured = await self.decision_provider.decide(
            {
                "fallback_message": state["settings"].fallback_message,
                "identity_prompt_reason": reason,
            }
        )
        return {
            "decision": {
                "reply": structured.reply,
                "sources": [],
                "handoff_recommended": structured.handoff_recommended,
                "identity_prompt_reason": structured.identity_prompt_reason,
                "confidence": structured.confidence,
                "outcome": structured.outcome,
            }
        }

    async def _record_step(
        self,
        state: AgentState,
        *,
        name: str,
        status: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        if self.trace_repository is None or state.get("run_id") is None:
            return
        await self.trace_repository.create_step(
            run_id=state["run_id"],
            name=name,
            status=status,
            metadata=metadata,
        )


def _normalize_text(value: str) -> str:
    return " ".join(value.lower().split())


def _identity_prompt_reason(message: str) -> str:
    normalized = _normalize_text(message)
    order_words = {"buy", "order", "preorder", "purchase", "booking", "book"}
    if any(word in normalized for word in order_words):
        return "order"
    return "handoff"
