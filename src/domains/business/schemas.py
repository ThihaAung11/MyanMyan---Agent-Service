from typing import Any
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


SUPPORTED_ITEM_TYPES = {"food", "bakery", "clothing", "phone", "service", "other"}
SUPPORTED_AVAILABILITY_MODES = {"available", "limited", "ask_shop", "out_of_stock"}
SUPPORTED_AGENT_STATUSES = {"active", "paused", "needs_setup"}


class BusinessCreateRequest(BaseModel):
    name: str
    timezone: str = "UTC"
    default_language: str = "en"

    @field_validator("default_language")
    @classmethod
    def validate_default_language(cls, value: str) -> str:
        if value not in {"en", "my"}:
            raise ValueError("default_language must be en or my")
        return value


class BusinessUpdateRequest(BaseModel):
    name: str | None = None
    timezone: str | None = None
    default_language: str | None = None
    status: str | None = None

    @field_validator("default_language")
    @classmethod
    def validate_default_language(cls, value: str | None) -> str | None:
        if value is not None and value not in {"en", "my"}:
            raise ValueError("default_language must be en or my")
        return value


class BusinessResponse(BaseModel):
    id: str
    name: str
    slug: str
    timezone: str
    default_language: str
    status: str
    role: str | None = None


class BusinessItemCreateRequest(BaseModel):
    name: str
    description: str | None = None
    price: float | None = None
    currency: str | None = None
    status: str = "active"
    item_type: str = "other"
    availability_mode: str = "ask_shop"
    requires_owner_confirmation: bool = True
    options: dict[str, Any] = Field(default_factory=dict)

    @field_validator("item_type")
    @classmethod
    def validate_item_type(cls, value: str) -> str:
        if value not in SUPPORTED_ITEM_TYPES:
            raise ValueError("item_type is not supported")
        return value

    @field_validator("availability_mode")
    @classmethod
    def validate_availability_mode(cls, value: str) -> str:
        if value not in SUPPORTED_AVAILABILITY_MODES:
            raise ValueError("availability_mode is not supported")
        return value


class BusinessItemUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    price: float | None = None
    currency: str | None = None
    status: str | None = None
    item_type: str | None = None
    availability_mode: str | None = None
    requires_owner_confirmation: bool | None = None
    options: dict[str, Any] | None = None

    @field_validator("item_type")
    @classmethod
    def validate_item_type(cls, value: str | None) -> str | None:
        if value is not None and value not in SUPPORTED_ITEM_TYPES:
            raise ValueError("item_type is not supported")
        return value

    @field_validator("availability_mode")
    @classmethod
    def validate_availability_mode(cls, value: str | None) -> str | None:
        if value is not None and value not in SUPPORTED_AVAILABILITY_MODES:
            raise ValueError("availability_mode is not supported")
        return value


class BusinessItemResponse(BaseModel):
    id: str
    business_id: str
    name: str
    description: str | None = None
    price: float | None = None
    currency: str | None = None
    status: str
    item_type: str
    availability_mode: str
    requires_owner_confirmation: bool
    options: dict[str, Any]


class QuickAnswerTemplateText(BaseModel):
    question: str
    answer: str


class QuickAnswerTemplateResponse(BaseModel):
    id: str
    item_types: list[str]
    translations: dict[str, QuickAnswerTemplateText]


class QuickAnswerCreateRequest(BaseModel):
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)
    sort_order: int = 0
    is_active: bool = True


class QuickAnswerUpdateRequest(BaseModel):
    question: str | None = Field(default=None, min_length=1)
    answer: str | None = Field(default=None, min_length=1)
    sort_order: int | None = None
    is_active: bool | None = None


class QuickAnswerResponse(BaseModel):
    id: str
    business_id: str
    question: str
    answer: str
    sort_order: int
    is_active: bool


class DocumentCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None
    is_active: bool = True


class DocumentResponse(BaseModel):
    id: str
    business_id: str
    title: str
    description: str | None = None
    is_active: bool
    indexing_status: str
    indexed_at: datetime | None = None
    indexing_error: str | None = None
    current_file_id: str | None = None
    current_file_version: int


class AgentSettingsCreateRequest(BaseModel):
    greeting_message: str | None = Field(default=None, min_length=1)
    fallback_message: str | None = Field(default=None, min_length=1)
    handoff_message: str | None = Field(default=None, min_length=1)
    default_language: str | None = None

    @field_validator("default_language")
    @classmethod
    def validate_default_language(cls, value: str | None) -> str | None:
        if value is not None and value not in {"en", "my"}:
            raise ValueError("default_language must be en or my")
        return value


class AgentSettingsUpdateRequest(BaseModel):
    greeting_message: str | None = Field(default=None, min_length=1)
    fallback_message: str | None = Field(default=None, min_length=1)
    handoff_message: str | None = Field(default=None, min_length=1)
    default_language: str | None = None
    status: str | None = None

    @field_validator("default_language")
    @classmethod
    def validate_default_language(cls, value: str | None) -> str | None:
        if value is not None and value not in {"en", "my"}:
            raise ValueError("default_language must be en or my")
        return value

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str | None) -> str | None:
        if value is not None and value not in SUPPORTED_AGENT_STATUSES:
            raise ValueError("status is not supported")
        return value


class AgentSettingsResponse(BaseModel):
    id: str
    business_id: str
    status: str
    public_slug: str
    public_url: str
    greeting_message: str
    fallback_message: str
    handoff_message: str
    default_language: str


class AgentPreviewRequest(BaseModel):
    message: str = Field(min_length=1)


class AgentPreviewSource(BaseModel):
    type: str
    id: str
    title: str


class AgentPreviewResponse(BaseModel):
    reply: str
    mode: str = "preview"
    used_sources: list[AgentPreviewSource]
    handoff_recommended: bool
