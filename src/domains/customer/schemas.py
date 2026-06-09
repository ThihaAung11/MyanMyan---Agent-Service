from pydantic import BaseModel, EmailStr, Field

from src.domains.commerce.schemas import DraftOrderDetailResponse


class PublicAgentResponse(BaseModel):
    business_id: str
    business_name: str
    agent_status: str
    greeting_message: str
    default_language: str


class PublicCustomerResponse(BaseModel):
    id: str
    display_name: str | None = None
    email: str | None = None
    phone: str | None = None


class PublicCustomerUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=1)


class PublicMessageRequest(BaseModel):
    body: str = Field(min_length=1)


class PublicMessageResponse(BaseModel):
    id: str
    sender_type: str
    body: str


class PublicThreadResponse(BaseModel):
    id: str
    status: str
    agent_mode: str
    messages: list[PublicMessageResponse]


class PublicSessionResponse(BaseModel):
    session_id: str
    customer_id: str
    is_new: bool
    thread: PublicThreadResponse


class PublicAgentSourceResponse(BaseModel):
    type: str
    id: str
    title: str


class PublicMessageExchangeResponse(BaseModel):
    thread_id: str
    customer_message: PublicMessageResponse
    agent_message: PublicMessageResponse
    used_sources: list[PublicAgentSourceResponse]
    handoff_recommended: bool
    identity_prompt_required: bool
    identity_prompt_reason: str | None = None
    draft_order: DraftOrderDetailResponse | None = None
    agent_trace_id: str | None = None
    confidence: float | None = None
    outcome: str | None = None


class InboxMessageCreateRequest(BaseModel):
    body: str = Field(min_length=1)


class InboxCustomerResponse(BaseModel):
    id: str
    display_name: str | None = None
    email: str | None = None
    phone: str | None = None


class InboxThreadListItemResponse(BaseModel):
    id: str
    status: str
    agent_mode: str
    customer: InboxCustomerResponse
    last_message_body: str | None = None
    last_message_sender_type: str | None = None
    last_message_at: str | None = None


class InboxThreadDetailResponse(BaseModel):
    id: str
    status: str
    agent_mode: str
    customer: InboxCustomerResponse
    messages: list[PublicMessageResponse]


class InboxThreadStateResponse(BaseModel):
    id: str
    status: str
    agent_mode: str


class ThreadSummaryResponse(BaseModel):
    id: str
    business_id: str
    thread_id: str
    summary: str
    generated_by: str


class SuggestedReplyResponse(BaseModel):
    id: str
    business_id: str
    thread_id: str
    body: str
    status: str
    generated_by: str
