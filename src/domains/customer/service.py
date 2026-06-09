from dataclasses import dataclass
from decimal import Decimal
import re
from typing import Any
from uuid import uuid4

from src.domains.commerce.schemas import (
    DraftOrderCustomerResponse,
    DraftOrderDetailResponse,
    DraftOrderItemResponse,
)
from src.domains.customer.schemas import (
    PublicAgentResponse,
    PublicAgentSourceResponse,
    PublicCustomerResponse,
    InboxCustomerResponse,
    InboxMessageCreateRequest,
    InboxThreadDetailResponse,
    InboxThreadListItemResponse,
    InboxThreadStateResponse,
    PublicCustomerUpdateRequest,
    PublicMessageExchangeResponse,
    PublicMessageRequest,
    PublicMessageResponse,
    PublicSessionResponse,
    PublicThreadResponse,
    SuggestedReplyResponse,
    ThreadSummaryResponse,
)
from src.domains.agent.orchestrator import LangGraphAgentOrchestrator
from src.domains.agent.tools import AgentToolbox
from src.domains.agent.llm import DeterministicStructuredDecisionProvider
from src.domains.identity.entities import AuthenticatedPrincipal
from src.shared.errors import AppError
from src.shared.pagination import PaginatedResponse, PaginationParams, paginated_response
from src.infrastructure.database.commerce.orm import DraftOrderItemORM, DraftOrderORM


@dataclass(frozen=True)
class DraftOrderExtraction:
    item_id: str | None
    item_name: str
    unit_price: float
    quantity: float
    line_total: float
    note: str


class PublicAgentRuntimeService:
    def __init__(
        self,
        *,
        core_repository: Any,
        business_repository: Any,
        commerce_repository: Any,
        files_repository: Any | None = None,
        embedding_provider: Any | None = None,
        decision_provider: Any | None = None,
        trace_repository: Any | None = None,
        rag_top_k: int = 4,
        rag_min_similarity: float = 0.75,
    ) -> None:
        self.core_repository = core_repository
        self.business_repository = business_repository
        self.commerce_repository = commerce_repository
        self.files_repository = files_repository
        self.embedding_provider = embedding_provider
        self.decision_provider = decision_provider or DeterministicStructuredDecisionProvider()
        self.trace_repository = trace_repository
        self.rag_top_k = rag_top_k
        self.rag_min_similarity = rag_min_similarity

    async def get_public_agent(self, public_slug: str) -> PublicAgentResponse:
        settings = await self._require_active_agent_settings(public_slug)
        business = await self.core_repository.get_business(settings.business_id)
        if business is None or business.status != "active":
            raise self._public_agent_not_found()
        return PublicAgentResponse(
            business_id=business.id,
            business_name=business.name,
            agent_status=settings.status,
            greeting_message=settings.greeting_message,
            default_language=settings.default_language,
        )

    async def create_or_restore_session(
        self,
        public_slug: str,
        anonymous_id: str | None,
    ) -> tuple[PublicSessionResponse, str, bool]:
        settings = await self._require_active_agent_settings(public_slug)
        anonymous_id = anonymous_id or str(uuid4())
        session = await self.commerce_repository.get_customer_session_by_anonymous_id(
            business_id=settings.business_id,
            anonymous_id=anonymous_id,
        )
        is_new = session is None
        if session is None:
            customer = await self.commerce_repository.create_anonymous_customer(
                customer_id=str(uuid4()),
                business_id=settings.business_id,
            )
            session = await self.commerce_repository.create_customer_session(
                session_id=str(uuid4()),
                business_id=settings.business_id,
                customer_id=customer.id,
                anonymous_id=anonymous_id,
            )
        thread = await self._get_or_create_thread(session)
        messages = await self.commerce_repository.list_thread_messages(thread.id)
        return (
            PublicSessionResponse(
                session_id=session.id,
                customer_id=session.customer_id,
                is_new=is_new,
                thread=self._thread_response(thread, messages),
            ),
            anonymous_id,
            is_new,
        )

    async def get_thread(self, public_slug: str, anonymous_id: str | None) -> PublicThreadResponse:
        settings = await self._require_active_agent_settings(public_slug)
        session = await self._require_session(
            business_id=settings.business_id,
            anonymous_id=anonymous_id,
        )
        thread = await self._get_or_create_thread(session)
        messages = await self.commerce_repository.list_thread_messages(thread.id)
        return self._thread_response(thread, messages)

    async def post_message(
        self,
        public_slug: str,
        anonymous_id: str | None,
        payload: PublicMessageRequest,
        request_id: str | None = None,
    ) -> PublicMessageExchangeResponse:
        settings = await self._require_active_agent_settings(public_slug)
        session = await self._require_session(
            business_id=settings.business_id,
            anonymous_id=anonymous_id,
        )
        thread = await self._get_or_create_thread(session)
        customer_message = await self.commerce_repository.create_message(
            message_id=str(uuid4()),
            business_id=settings.business_id,
            thread_id=thread.id,
            sender_type="customer",
            body=payload.body,
            metadata_json={},
        )
        await self.commerce_repository.create_message_processing_job(
            job_id=str(uuid4()),
            business_id=settings.business_id,
            thread_id=thread.id,
            message_id=customer_message.id,
            job_type="public_message",
            metadata_json={"public_slug": public_slug},
        )
        if thread.status == "resolved":
            thread = await self.commerce_repository.update_thread_state(
                thread,
                status="open",
            )
        if thread.agent_mode == "paused":
            if thread.status != "waiting_for_staff":
                thread = await self.commerce_repository.update_thread_state(
                    thread,
                    status="waiting_for_staff",
                )
            agent_message = await self.commerce_repository.create_message(
                message_id=str(uuid4()),
                business_id=settings.business_id,
                thread_id=thread.id,
                sender_type="agent",
                body=settings.handoff_message,
                metadata_json={
                    "used_sources": [],
                    "handoff_recommended": True,
                    "identity_prompt_reason": "handoff",
                },
            )
            return PublicMessageExchangeResponse(
                thread_id=thread.id,
                customer_message=self._message_response(customer_message),
                agent_message=self._message_response(agent_message),
                used_sources=[],
                handoff_recommended=True,
                identity_prompt_required=True,
                identity_prompt_reason="handoff",
                draft_order=None,
                confidence=0.0,
                outcome="handed_off",
            )
        trace_run = await self._create_trace_run(
            business_id=settings.business_id,
            thread_id=thread.id,
            customer_id=session.customer_id,
            request_id=request_id,
        )
        reply, sources, handoff_recommended, prompt_reason, confidence, outcome = (
            await self._reply_for_message(
                settings,
                payload.body,
                session.customer_id,
                trace_run,
            )
        )
        if handoff_recommended:
            thread = await self.commerce_repository.update_thread_state(
                thread,
                status="waiting_for_staff",
                agent_mode="paused",
            )
        draft_order = None
        if prompt_reason == "order":
            draft_order = await self._create_draft_inquiry(
                business_id=settings.business_id,
                customer_id=session.customer_id,
                thread_id=thread.id,
                customer_note=payload.body,
                trace_run=trace_run,
            )
        agent_message = await self.commerce_repository.create_message(
            message_id=str(uuid4()),
            business_id=settings.business_id,
            thread_id=thread.id,
            sender_type="agent",
            body=reply,
            metadata_json={
                "used_sources": [source.model_dump() for source in sources],
                "handoff_recommended": handoff_recommended,
                "identity_prompt_reason": prompt_reason,
            },
        )
        return PublicMessageExchangeResponse(
            thread_id=thread.id,
            customer_message=self._message_response(customer_message),
            agent_message=self._message_response(agent_message),
            used_sources=sources,
            handoff_recommended=handoff_recommended,
            identity_prompt_required=prompt_reason is not None,
            identity_prompt_reason=prompt_reason,
            draft_order=draft_order,
            agent_trace_id=trace_run.id if trace_run is not None else None,
            confidence=confidence,
            outcome=outcome,
        )

    async def update_customer(
        self,
        public_slug: str,
        anonymous_id: str | None,
        payload: PublicCustomerUpdateRequest,
    ) -> PublicCustomerResponse:
        settings = await self._require_active_agent_settings(public_slug)
        session = await self._require_session(
            business_id=settings.business_id,
            anonymous_id=anonymous_id,
        )
        customer = await self.commerce_repository.get_customer(session.customer_id)
        if customer is None:
            raise AppError(
                message="Customer session not found",
                code="customer_session_not_found",
                status_code=401,
            )
        updated = await self.commerce_repository.update_customer(
            customer,
            display_name=payload.display_name,
            email=str(payload.email) if payload.email is not None else None,
            phone=payload.phone,
        )
        return PublicCustomerResponse(
            id=updated.id,
            display_name=updated.display_name,
            email=updated.email,
            phone=updated.phone,
        )

    async def _require_active_agent_settings(self, public_slug: str) -> Any:
        settings = await self.business_repository.get_agent_settings_by_slug(public_slug)
        if settings is None or settings.status != "active":
            raise self._public_agent_not_found()
        return settings

    async def _require_session(self, *, business_id: str, anonymous_id: str | None) -> Any:
        if not anonymous_id:
            raise AppError(
                message="Customer session not found",
                code="customer_session_not_found",
                status_code=401,
            )
        session = await self.commerce_repository.get_customer_session_by_anonymous_id(
            business_id=business_id,
            anonymous_id=anonymous_id,
        )
        if session is None:
            raise AppError(
                message="Customer session not found",
                code="customer_session_not_found",
                status_code=401,
            )
        return session

    async def _get_or_create_thread(self, session: Any) -> Any:
        thread = await self.commerce_repository.get_thread_for_session(
            business_id=session.business_id,
            customer_session_id=session.id,
        )
        if thread is not None:
            return thread
        return await self.commerce_repository.create_message_thread(
            thread_id=str(uuid4()),
            business_id=session.business_id,
            customer_id=session.customer_id,
            customer_session_id=session.id,
        )

    async def _reply_for_message(
        self,
        settings: Any,
        message: str,
        customer_id: str,
        trace_run: Any | None,
    ) -> tuple[str, list[PublicAgentSourceResponse], bool, str | None, float, str]:
        toolbox = AgentToolbox(
            business_repository=self.business_repository,
            commerce_repository=self.commerce_repository,
            files_repository=self.files_repository,
            trace_repository=self.trace_repository,
        )
        orchestrator = LangGraphAgentOrchestrator(
            business_repository=self.business_repository,
            embedding_provider=self.embedding_provider,
            toolbox=toolbox,
            trace_repository=self.trace_repository,
            decision_provider=self.decision_provider,
            rag_top_k=self.rag_top_k,
            rag_min_similarity=self.rag_min_similarity,
        )
        decision = await orchestrator.run(
            settings=settings,
            message=message,
            customer_id=customer_id,
            run_id=trace_run.id if trace_run is not None else None,
        )
        await self._finish_trace_run(
            trace_run,
            outcome=decision["outcome"],
            confidence=decision["confidence"],
        )
        return (
            decision["reply"],
            decision["sources"],
            decision["handoff_recommended"],
            decision["identity_prompt_reason"],
            decision["confidence"],
            decision["outcome"],
        )

    async def _create_trace_run(
        self,
        *,
        business_id: str,
        thread_id: str,
        customer_id: str,
        request_id: str | None,
    ) -> Any | None:
        if self.trace_repository is None:
            return None
        return await self.trace_repository.create_run(
            business_id=business_id,
            thread_id=thread_id,
            customer_id=customer_id,
            request_id=request_id,
            metadata={"runtime": "public_agent"},
        )

    async def _record_trace_step(
        self,
        trace_run: Any | None,
        *,
        name: str,
        status: str,
        metadata: dict | None = None,
    ) -> None:
        if self.trace_repository is None or trace_run is None:
            return
        await self.trace_repository.create_step(
            run_id=trace_run.id,
            name=name,
            status=status,
            metadata=metadata,
        )

    async def _finish_trace_run(
        self,
        trace_run: Any | None,
        *,
        outcome: str,
        confidence: float,
    ) -> None:
        if self.trace_repository is None or trace_run is None:
            return
        await self.trace_repository.finish_run(
            trace_run,
            outcome=outcome,
            token_metadata={"confidence": confidence},
        )

    def _thread_response(self, thread: Any, messages: list[Any]) -> PublicThreadResponse:
        return PublicThreadResponse(
            id=thread.id,
            status=thread.status,
            agent_mode=thread.agent_mode,
            messages=[self._message_response(message) for message in messages],
        )

    def _message_response(self, message: Any) -> PublicMessageResponse:
        return PublicMessageResponse(
            id=message.id,
            sender_type=message.sender_type,
            body=message.body,
        )

    async def _create_draft_inquiry(
        self,
        *,
        business_id: str,
        customer_id: str,
        thread_id: str,
        customer_note: str,
        trace_run: Any | None = None,
    ) -> DraftOrderDetailResponse:
        draft_order_id = str(uuid4())
        extraction = await _extract_draft_order(
            self.business_repository,
            business_id=business_id,
            message=customer_note,
        )
        draft = await self.commerce_repository.create_draft_order(
            draft_order=DraftOrderORM(
                id=draft_order_id,
                business_id=business_id,
                customer_id=customer_id,
                thread_id=thread_id,
                status="pending_review",
                currency="MMK",
                subtotal=extraction.line_total,
                tax_total=0,
                grand_total=extraction.line_total,
                created_by_type="agent",
                created_by_user_id=None,
                customer_note=customer_note,
            ),
            draft_items=[
                DraftOrderItemORM(
                    id=str(uuid4()),
                    draft_order_id=draft_order_id,
                    item_id=extraction.item_id,
                    item_name=extraction.item_name,
                    unit_price=extraction.unit_price,
                    quantity=extraction.quantity,
                    line_total=extraction.line_total,
                    note=extraction.note,
                )
            ],
        )
        customer = await self.commerce_repository.get_customer(customer_id)
        items = await self.commerce_repository.list_draft_order_items(draft.id)
        if self.trace_repository is not None and trace_run is not None:
            await self.trace_repository.create_tool_call(
                run_id=trace_run.id,
                tool_name="create_draft_order_inquiry",
                status="completed",
                arguments={
                    "business_id": business_id,
                    "customer_id": customer_id,
                    "thread_id": thread_id,
                },
                output={
                    "draft_order_id": draft.id,
                    "status": draft.status,
                    "item_id": extraction.item_id,
                    "item_name": extraction.item_name,
                    "quantity": extraction.quantity,
                },
            )
        return _draft_order_detail_response(draft, customer, items)

    def _public_agent_not_found(self) -> AppError:
        return AppError(
            message="Public agent not found",
            code="public_agent_not_found",
            status_code=404,
        )


def _normalize_text(value: str) -> str:
    return " ".join(value.lower().split())


def _identity_prompt_reason(message: str) -> str:
    normalized = _normalize_text(message)
    order_words = {"buy", "order", "preorder", "purchase", "booking", "book"}
    if any(word in normalized for word in order_words):
        return "order"
    return "handoff"


async def _extract_draft_order(
    business_repository: Any,
    *,
    business_id: str,
    message: str,
) -> DraftOrderExtraction:
    matched_item = await _match_business_item(business_repository, business_id, message)
    quantity = _extract_quantity(message)
    details = _extract_order_details(message, matched_item)
    if matched_item is None:
        return DraftOrderExtraction(
            item_id=None,
            item_name="Customer inquiry",
            unit_price=0.0,
            quantity=quantity,
            line_total=0.0,
            note=_draft_note("Created from public chat order intent", details),
        )

    unit_price = float(matched_item.price) if matched_item.price is not None else 0.0
    line_total = float(Decimal(str(unit_price)) * Decimal(str(quantity)))
    return DraftOrderExtraction(
        item_id=matched_item.id,
        item_name=matched_item.name,
        unit_price=unit_price,
        quantity=quantity,
        line_total=line_total,
        note=_draft_note("Extracted from public chat order intent", details),
    )


async def _match_business_item(
    business_repository: Any,
    business_id: str,
    message: str,
) -> Any | None:
    items = await business_repository.list_items(business_id, limit=100, offset=0)
    message_words = set(_word_roots(message))
    ranked: list[tuple[int, int, Any]] = []
    normalized_message = _normalize_text(message)
    for item in items:
        if item.status != "active":
            continue
        name_words = set(_word_roots(item.name))
        description_words = set(_word_roots(item.description or ""))
        score = len(message_words.intersection(name_words)) * 3
        score += len(message_words.intersection(description_words))
        if _normalize_text(item.name) in normalized_message:
            score += 10
        if score > 0:
            ranked.append((score, len(name_words), item))
    if not ranked:
        return None
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return ranked[0][2]


def _extract_quantity(message: str) -> float:
    normalized = _normalize_text(message)
    digit_match = re.search(r"\b(\d+(?:\.\d+)?)\b", normalized)
    if digit_match is not None:
        quantity = float(digit_match.group(1))
        return quantity if quantity > 0 else 1.0
    word_quantities = {
        "one": 1.0,
        "two": 2.0,
        "three": 3.0,
        "four": 4.0,
        "five": 5.0,
        "six": 6.0,
        "seven": 7.0,
        "eight": 8.0,
        "nine": 9.0,
        "ten": 10.0,
    }
    for word, quantity in word_quantities.items():
        if f" {word} " in f" {normalized} ":
            return quantity
    return 1.0


def _extract_order_details(message: str, matched_item: Any | None) -> str:
    details: list[str] = []
    option_keywords = (
        "size",
        "color",
        "colour",
        "flavor",
        "flavour",
        "message",
        "storage",
        "warranty",
        "delivery",
        "pickup",
        "date",
        "time",
        "address",
    )
    normalized = _normalize_text(message)
    for keyword in option_keywords:
        if keyword in normalized:
            details.append(keyword)
    if matched_item is not None and matched_item.availability_mode != "available":
        details.append(f"availability:{matched_item.availability_mode}")
    if matched_item is not None and matched_item.requires_owner_confirmation:
        details.append("requires_owner_confirmation")
    detail_text = ", ".join(dict.fromkeys(details))
    return detail_text


def _draft_note(prefix: str, details: str) -> str:
    if not details:
        return prefix
    return f"{prefix}; extracted details: {details}"


def _word_roots(value: str) -> list[str]:
    roots: list[str] = []
    for word in re.findall(r"[a-zA-Z0-9]+", value.lower()):
        roots.append(word[:-1] if len(word) > 3 and word.endswith("s") else word)
    return roots


def _draft_order_detail_response(
    draft: Any,
    customer: Any | None,
    items: list[Any],
) -> DraftOrderDetailResponse:
    return DraftOrderDetailResponse(
        id=draft.id,
        business_id=draft.business_id,
        customer_id=draft.customer_id,
        thread_id=draft.thread_id,
        status=draft.status,
        currency=draft.currency,
        subtotal=float(draft.subtotal),
        tax_total=float(draft.tax_total),
        grand_total=float(draft.grand_total),
        customer_note=draft.customer_note,
        rejection_reason=draft.rejection_reason,
        customer=DraftOrderCustomerResponse(
            id=customer.id if customer is not None else draft.customer_id,
            display_name=customer.display_name if customer is not None else None,
            email=customer.email if customer is not None else None,
            phone=customer.phone if customer is not None else None,
        ),
        items=[
            DraftOrderItemResponse(
                id=item.id,
                item_id=item.item_id,
                item_name=item.item_name,
                unit_price=float(item.unit_price),
                quantity=float(item.quantity),
                line_total=float(item.line_total),
                note=item.note,
            )
            for item in items
        ],
    )


def _summarize_messages(messages: list[Any]) -> str:
    if not messages:
        return "No messages yet."
    recent = messages[-6:]
    lines = [f"{message.sender_type}: {message.body}" for message in recent]
    return "Recent conversation: " + " | ".join(lines)


def _suggest_reply(messages: list[Any]) -> str:
    customer_messages = [message for message in messages if message.sender_type == "customer"]
    if not customer_messages:
        return "Hi, how can we help you?"
    latest = customer_messages[-1].body
    return f"Thanks for your message. We received: \"{latest}\". A team member will help shortly."


class BusinessInboxService:
    def __init__(
        self,
        *,
        core_repository: Any,
        commerce_repository: Any,
    ) -> None:
        self.core_repository = core_repository
        self.commerce_repository = commerce_repository

    async def list_threads(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        *,
        pagination: PaginationParams,
        status_filter: str,
        sort: str,
    ) -> PaginatedResponse[InboxThreadListItemResponse]:
        await self._require_business_access(principal, business_id)
        normalized_status = self._thread_status_filter(status_filter)
        normalized_sort = self._thread_sort(sort)
        rows = await self.commerce_repository.list_threads(
            business_id,
            status_filter=normalized_status,
            sort=normalized_sort,
            limit=pagination.limit,
            offset=pagination.offset,
        )
        total = await self.commerce_repository.count_threads(
            business_id,
            status_filter=normalized_status,
        )
        return paginated_response(
            items=[
                self._thread_list_item_response(thread, customer, last_message, last_message_at)
                for thread, customer, last_message, last_message_at in rows
            ],
            total=total,
            params=pagination,
        )

    async def get_thread(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        thread_id: str,
    ) -> InboxThreadDetailResponse:
        await self._require_business_access(principal, business_id)
        thread = await self._require_thread(business_id, thread_id)
        customer = await self.commerce_repository.get_customer(thread.customer_id)
        messages = await self.commerce_repository.list_thread_messages(thread.id)
        return InboxThreadDetailResponse(
            id=thread.id,
            status=thread.status,
            agent_mode=thread.agent_mode,
            customer=self._customer_response(customer),
            messages=[self._message_response(message) for message in messages],
        )

    async def create_staff_message(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        thread_id: str,
        payload: InboxMessageCreateRequest,
    ) -> PublicMessageResponse:
        await self._require_business_access(principal, business_id)
        thread = await self._require_thread(business_id, thread_id)
        await self.commerce_repository.update_thread_state(
            thread,
            status="waiting_for_staff",
            agent_mode="paused",
        )
        message = await self.commerce_repository.create_message(
            message_id=str(uuid4()),
            business_id=business_id,
            thread_id=thread.id,
            sender_type="staff",
            body=payload.body,
            metadata_json={"staff_user_id": principal.user_id},
        )
        return self._message_response(message)

    async def resolve_thread(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        thread_id: str,
    ) -> InboxThreadStateResponse:
        await self._require_business_access(principal, business_id)
        thread = await self._require_thread(business_id, thread_id)
        updated = await self.commerce_repository.update_thread_state(
            thread,
            status="resolved",
            agent_mode="paused",
        )
        return self._thread_state_response(updated)

    async def return_thread_to_agent(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        thread_id: str,
    ) -> InboxThreadStateResponse:
        await self._require_business_access(principal, business_id)
        thread = await self._require_thread(business_id, thread_id)
        updated = await self.commerce_repository.update_thread_state(
            thread,
            status="open",
            agent_mode="active",
        )
        return self._thread_state_response(updated)

    async def generate_thread_summary(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        thread_id: str,
    ) -> ThreadSummaryResponse:
        await self._require_business_access(principal, business_id)
        thread = await self._require_thread(business_id, thread_id)
        messages = await self.commerce_repository.list_thread_messages(thread.id)
        summary_text = _summarize_messages(messages)
        summary = await self.commerce_repository.create_thread_summary(
            summary_id=str(uuid4()),
            business_id=business_id,
            thread_id=thread.id,
            summary=summary_text,
            generated_by="system",
            metadata_json={"message_count": len(messages)},
        )
        return ThreadSummaryResponse(
            id=summary.id,
            business_id=summary.business_id,
            thread_id=summary.thread_id,
            summary=summary.summary,
            generated_by=summary.generated_by,
        )

    async def generate_suggested_reply(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        thread_id: str,
    ) -> SuggestedReplyResponse:
        await self._require_business_access(principal, business_id)
        thread = await self._require_thread(business_id, thread_id)
        messages = await self.commerce_repository.list_thread_messages(thread.id)
        body = _suggest_reply(messages)
        suggested = await self.commerce_repository.create_suggested_reply(
            suggested_reply_id=str(uuid4()),
            business_id=business_id,
            thread_id=thread.id,
            body=body,
            generated_by="system",
            metadata_json={"message_count": len(messages)},
        )
        return SuggestedReplyResponse(
            id=suggested.id,
            business_id=suggested.business_id,
            thread_id=suggested.thread_id,
            body=suggested.body,
            status=suggested.status,
            generated_by=suggested.generated_by,
        )

    async def _require_business_access(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
    ) -> None:
        business = await self.core_repository.get_business(business_id)
        membership = await self.core_repository.get_user_membership(
            business_id=business_id,
            user_id=principal.user_id,
        )
        if business is None or membership is None:
            raise AppError(
                message="Business access denied",
                code="business_access_denied",
                status_code=403,
            )

    async def _require_thread(self, business_id: str, thread_id: str) -> Any:
        thread = await self.commerce_repository.get_thread(
            business_id=business_id,
            thread_id=thread_id,
        )
        if thread is None:
            raise AppError(
                message="Inbox thread not found",
                code="inbox_thread_not_found",
                status_code=404,
            )
        return thread

    def _thread_status_filter(self, status_filter: str) -> str | None:
        if status_filter == "all":
            return None
        if status_filter in {"open", "waiting_for_staff", "resolved"}:
            return status_filter
        raise AppError(
            message="Unsupported inbox thread status",
            code="unsupported_inbox_thread_status",
            status_code=422,
        )

    def _thread_sort(self, sort: str) -> str:
        if sort in {"needs_staff", "newest"}:
            return sort
        raise AppError(
            message="Unsupported inbox thread sort",
            code="unsupported_inbox_thread_sort",
            status_code=422,
        )

    def _thread_list_item_response(
        self,
        thread: Any,
        customer: Any,
        last_message: Any | None,
        last_message_at: Any | None,
    ) -> InboxThreadListItemResponse:
        return InboxThreadListItemResponse(
            id=thread.id,
            status=thread.status,
            agent_mode=thread.agent_mode,
            customer=self._customer_response(customer),
            last_message_body=last_message.body if last_message is not None else None,
            last_message_sender_type=(
                last_message.sender_type if last_message is not None else None
            ),
            last_message_at=last_message_at.isoformat() if last_message_at is not None else None,
        )

    def _customer_response(self, customer: Any | None) -> InboxCustomerResponse:
        if customer is None:
            return InboxCustomerResponse(id="", display_name=None, email=None, phone=None)
        return InboxCustomerResponse(
            id=customer.id,
            display_name=customer.display_name,
            email=customer.email,
            phone=customer.phone,
        )

    def _message_response(self, message: Any) -> PublicMessageResponse:
        return PublicMessageResponse(
            id=message.id,
            sender_type=message.sender_type,
            body=message.body,
        )

    def _thread_state_response(self, thread: Any) -> InboxThreadStateResponse:
        return InboxThreadStateResponse(
            id=thread.id,
            status=thread.status,
            agent_mode=thread.agent_mode,
        )
