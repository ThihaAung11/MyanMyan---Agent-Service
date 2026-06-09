import re
from typing import Any
from uuid import uuid4

from src.domains.business.schemas import (
    AgentPreviewRequest,
    AgentPreviewResponse,
    AgentPreviewSource,
    AgentSettingsCreateRequest,
    AgentSettingsResponse,
    AgentSettingsUpdateRequest,
    BusinessCreateRequest,
    BusinessItemCreateRequest,
    BusinessItemResponse,
    BusinessItemUpdateRequest,
    BusinessResponse,
    BusinessUpdateRequest,
    DocumentCreateRequest,
    DocumentResponse,
    QuickAnswerCreateRequest,
    QuickAnswerResponse,
    QuickAnswerTemplateResponse,
    QuickAnswerUpdateRequest,
    SUPPORTED_ITEM_TYPES,
)
from src.domains.business.quick_answer_templates import list_quick_answer_templates
from src.domains.files.ports import FileStorage
from src.domains.files.schemas import UploadedFileLinkResponse
from src.domains.identity.entities import AuthenticatedPrincipal
from src.shared.errors import AppError
from src.shared.pagination import PaginatedResponse, PaginationParams, paginated_response


ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_DOCUMENT_MIME_TYPES = {
    "application/json",
    "application/msword",
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/jpeg",
    "image/png",
    "text/csv",
    "text/markdown",
    "text/plain",
}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
DEFAULT_MAX_DOCUMENT_SIZE_BYTES = 10 * 1024 * 1024


class BusinessService:
    def __init__(
        self,
        *,
        core_repository: Any,
        business_repository: Any,
        files_repository: Any,
        file_storage: FileStorage,
        max_document_size_bytes: int = DEFAULT_MAX_DOCUMENT_SIZE_BYTES,
    ) -> None:
        self.core_repository = core_repository
        self.business_repository = business_repository
        self.files_repository = files_repository
        self.file_storage = file_storage
        self.max_document_size_bytes = max_document_size_bytes

    async def create_business(
        self,
        principal: AuthenticatedPrincipal,
        payload: BusinessCreateRequest,
    ) -> BusinessResponse:
        slug = await self._available_slug(payload.name)
        business, membership = await self.core_repository.create_business_for_owner(
            owner_user_id=principal.user_id,
            name=payload.name,
            slug=slug,
            timezone=payload.timezone,
            default_language=payload.default_language,
        )
        return self._business_response(business, membership)

    async def get_current_business(self, principal: AuthenticatedPrincipal) -> BusinessResponse:
        result = await self.core_repository.get_first_user_business(user_id=principal.user_id)
        if result is None:
            raise AppError(
                message="Business not found",
                code="business_not_found",
                status_code=404,
            )
        business, membership = result
        return self._business_response(business, membership)

    async def update_business(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        payload: BusinessUpdateRequest,
    ) -> BusinessResponse:
        business, membership = await self._require_business_access(principal, business_id)
        updated = await self.core_repository.update_business(
            business,
            name=payload.name,
            timezone=payload.timezone,
            default_language=payload.default_language,
            status=payload.status,
        )
        return self._business_response(updated, membership)

    async def create_item(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        payload: BusinessItemCreateRequest,
    ) -> BusinessItemResponse:
        await self._require_business_access(principal, business_id)
        item = await self.business_repository.create_item_for_business(
            item_id=str(uuid4()),
            business_id=business_id,
            name=payload.name,
            description=payload.description,
            price=payload.price,
            currency=payload.currency,
            status=payload.status,
            item_type=payload.item_type,
            availability_mode=payload.availability_mode,
            requires_owner_confirmation=payload.requires_owner_confirmation,
            options_json=payload.options,
        )
        return self._item_response(item)

    async def list_items(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        pagination: PaginationParams,
    ) -> PaginatedResponse[BusinessItemResponse]:
        await self._require_business_access(principal, business_id)
        items = await self.business_repository.list_items(
            business_id,
            limit=pagination.limit,
            offset=pagination.offset,
        )
        total = await self.business_repository.count_items(business_id)
        return paginated_response(
            items=[self._item_response(item) for item in items],
            total=total,
            params=pagination,
        )

    async def update_item(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        item_id: str,
        payload: BusinessItemUpdateRequest,
    ) -> BusinessItemResponse:
        await self._require_business_access(principal, business_id)
        item = await self._require_item(business_id, item_id)
        updated = await self.business_repository.update_item(
            item,
            name=payload.name,
            description=payload.description,
            price=payload.price,
            currency=payload.currency,
            status=payload.status,
            item_type=payload.item_type,
            availability_mode=payload.availability_mode,
            requires_owner_confirmation=payload.requires_owner_confirmation,
            options_json=payload.options,
        )
        return self._item_response(updated)

    async def delete_item(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        item_id: str,
    ) -> None:
        await self._require_business_access(principal, business_id)
        await self._require_item(business_id, item_id)
        await self.business_repository.delete_item(business_id, item_id)

    async def list_quick_answer_templates(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        item_type: str | None = None,
    ) -> list[QuickAnswerTemplateResponse]:
        await self._require_business_access(principal, business_id)
        if item_type is not None and item_type not in SUPPORTED_ITEM_TYPES:
            raise AppError(
                message="Unsupported item type",
                code="unsupported_item_type",
                status_code=422,
            )
        return list_quick_answer_templates(item_type=item_type)

    async def create_quick_answer(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        payload: QuickAnswerCreateRequest,
    ) -> QuickAnswerResponse:
        await self._require_business_access(principal, business_id)
        if payload.is_active:
            await self._ensure_unique_active_question(
                business_id=business_id,
                question=payload.question,
            )
        quick_answer = await self.business_repository.create_quick_answer_for_business(
            quick_answer_id=str(uuid4()),
            business_id=business_id,
            question=payload.question,
            answer=payload.answer,
            sort_order=payload.sort_order,
            is_active=payload.is_active,
        )
        return self._quick_answer_response(quick_answer)

    async def list_quick_answers(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        pagination: PaginationParams,
        status_filter: str,
    ) -> PaginatedResponse[QuickAnswerResponse]:
        await self._require_business_access(principal, business_id)
        is_active = self._quick_answer_active_filter(status_filter)
        quick_answers = await self.business_repository.list_quick_answers(
            business_id,
            is_active=is_active,
            limit=pagination.limit,
            offset=pagination.offset,
        )
        total = await self.business_repository.count_quick_answers(
            business_id,
            is_active=is_active,
        )
        return paginated_response(
            items=[self._quick_answer_response(quick_answer) for quick_answer in quick_answers],
            total=total,
            params=pagination,
        )

    async def update_quick_answer(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        quick_answer_id: str,
        payload: QuickAnswerUpdateRequest,
    ) -> QuickAnswerResponse:
        await self._require_business_access(principal, business_id)
        quick_answer = await self._require_quick_answer(business_id, quick_answer_id)
        next_question = payload.question if payload.question is not None else quick_answer.question
        next_is_active = (
            payload.is_active if payload.is_active is not None else quick_answer.is_active
        )
        if next_is_active:
            await self._ensure_unique_active_question(
                business_id=business_id,
                question=next_question,
                exclude_id=quick_answer_id,
            )
        updated = await self.business_repository.update_quick_answer(
            quick_answer,
            question=payload.question,
            answer=payload.answer,
            sort_order=payload.sort_order,
            is_active=payload.is_active,
        )
        return self._quick_answer_response(updated)

    async def deactivate_quick_answer(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        quick_answer_id: str,
    ) -> None:
        await self._require_business_access(principal, business_id)
        quick_answer = await self._require_quick_answer(business_id, quick_answer_id)
        await self.business_repository.update_quick_answer(quick_answer, is_active=False)

    async def create_document(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        payload: DocumentCreateRequest,
    ) -> DocumentResponse:
        await self._require_business_access(principal, business_id)
        document = await self.business_repository.create_document_for_business(
            document_id=str(uuid4()),
            business_id=business_id,
            title=payload.title,
            description=payload.description,
            is_active=payload.is_active,
        )
        return self._document_response(document)

    async def attach_document_file(
        self,
        principal: AuthenticatedPrincipal,
        *,
        business_id: str,
        document_id: str,
        filename: str,
        mime_type: str,
        content: bytes,
    ) -> UploadedFileLinkResponse:
        await self._require_business_access(principal, business_id)
        document = await self._require_document(business_id, document_id)

        if mime_type not in ALLOWED_DOCUMENT_MIME_TYPES:
            raise AppError(
                message="Unsupported document type",
                code="unsupported_document_type",
                status_code=400,
            )
        size_bytes = len(content)
        if size_bytes <= 0 or size_bytes > self._max_document_size_bytes():
            raise AppError(
                message="Document size is not allowed",
                code="invalid_document_size",
                status_code=400,
            )

        path = self._document_path(
            business_id=business_id,
            document_id=document_id,
            filename=filename,
        )
        await self.file_storage.save(
            bucket="business-documents",
            path=path,
            content=content,
            mime_type=mime_type,
        )
        file_row, link = await self.files_repository.create_linked_file(
            file_id=str(uuid4()),
            link_id=str(uuid4()),
            business_id=business_id,
            bucket="business-documents",
            path=path,
            mime_type=mime_type,
            size_bytes=size_bytes,
            uploaded_by_user_id=principal.user_id,
            entity_type="business_document",
            entity_id=document_id,
            purpose="source",
            sort_order=document.current_file_version + 1,
        )
        await self.business_repository.mark_document_source_uploaded(
            document,
            file_id=file_row.id,
        )
        await self.business_repository.create_document_indexing_job(
            job_id=str(uuid4()),
            business_id=business_id,
            document_id=document_id,
            file_id=file_row.id,
        )
        return UploadedFileLinkResponse(
            id=link.id,
            business_id=business_id,
            file_id=file_row.id,
            entity_type=link.entity_type,
            entity_id=link.entity_id,
            purpose=link.purpose,
            bucket=file_row.bucket,
            path=file_row.path,
            mime_type=mime_type,
            size_bytes=size_bytes,
        )

    async def get_document(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        document_id: str,
    ) -> DocumentResponse:
        await self._require_business_access(principal, business_id)
        document = await self._require_document(business_id, document_id)
        return self._document_response(document)

    async def list_documents(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
    ) -> list[DocumentResponse]:
        await self._require_business_access(principal, business_id)
        documents = await self.business_repository.list_documents(business_id)
        return [self._document_response(document) for document in documents]

    async def retry_document_indexing(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        document_id: str,
    ) -> DocumentResponse:
        await self._require_business_access(principal, business_id)
        document = await self._require_document(business_id, document_id)
        if document.current_file_id is None:
            raise AppError(
                message="Business document has no source file",
                code="business_document_source_missing",
                status_code=400,
            )
        document.indexing_status = "pending"
        document.indexing_error = None
        document.indexed_at = None
        await self.business_repository.create_document_indexing_job(
            job_id=str(uuid4()),
            business_id=business_id,
            document_id=document_id,
            file_id=document.current_file_id,
        )
        return self._document_response(document)

    async def create_agent_settings(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        payload: AgentSettingsCreateRequest,
    ) -> AgentSettingsResponse:
        business, _membership = await self._require_business_access(principal, business_id)
        existing = await self.business_repository.get_agent_settings(business_id)
        if existing is not None:
            raise AppError(
                message="Agent settings already exist",
                code="agent_settings_already_exists",
                status_code=409,
            )
        public_slug = await self._available_agent_slug(business.slug)
        settings = await self.business_repository.create_agent_settings(
            settings_id=str(uuid4()),
            business_id=business_id,
            status="paused",
            public_slug=public_slug,
            greeting_message=payload.greeting_message or self._default_greeting_message(),
            fallback_message=payload.fallback_message or self._default_fallback_message(),
            handoff_message=payload.handoff_message or self._default_handoff_message(),
            default_language=payload.default_language or business.default_language,
        )
        return self._agent_settings_response(settings)

    async def get_agent_settings(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
    ) -> AgentSettingsResponse:
        await self._require_business_access(principal, business_id)
        settings = await self._require_agent_settings(business_id)
        return self._agent_settings_response(settings)

    async def update_agent_settings(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        payload: AgentSettingsUpdateRequest,
    ) -> AgentSettingsResponse:
        await self._require_business_access(principal, business_id)
        settings = await self._require_agent_settings(business_id)
        updated = await self.business_repository.update_agent_settings(
            settings,
            status=payload.status,
            greeting_message=payload.greeting_message,
            fallback_message=payload.fallback_message,
            handoff_message=payload.handoff_message,
            default_language=payload.default_language,
        )
        return self._agent_settings_response(updated)

    async def activate_agent_settings(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
    ) -> AgentSettingsResponse:
        await self._require_business_access(principal, business_id)
        settings = await self._require_agent_settings(business_id)
        updated = await self.business_repository.update_agent_settings(
            settings,
            status="active",
        )
        return self._agent_settings_response(updated)

    async def pause_agent_settings(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
    ) -> AgentSettingsResponse:
        await self._require_business_access(principal, business_id)
        settings = await self._require_agent_settings(business_id)
        updated = await self.business_repository.update_agent_settings(
            settings,
            status="paused",
        )
        return self._agent_settings_response(updated)

    async def preview_agent_settings(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        payload: AgentPreviewRequest,
    ) -> AgentPreviewResponse:
        await self._require_business_access(principal, business_id)
        settings = await self._require_agent_settings(business_id)
        active_answers = await self.business_repository.list_active_quick_answers(business_id)
        normalized_message = _normalize_question(payload.message)
        for quick_answer in active_answers:
            if _normalize_question(quick_answer.question) == normalized_message:
                return AgentPreviewResponse(
                    reply=quick_answer.answer,
                    used_sources=[
                        AgentPreviewSource(
                            type="quick_answer",
                            id=quick_answer.id,
                            title=quick_answer.question,
                        )
                    ],
                    handoff_recommended=False,
                )
        return AgentPreviewResponse(
            reply=settings.fallback_message,
            used_sources=[],
            handoff_recommended=True,
        )

    async def attach_image(
        self,
        principal: AuthenticatedPrincipal,
        *,
        business_id: str,
        entity_type: str,
        entity_id: str,
        purpose: str,
        filename: str,
        mime_type: str,
        content: bytes,
    ) -> UploadedFileLinkResponse:
        await self._require_business_access(principal, business_id)
        if entity_type == "business_item":
            await self._require_item(business_id, entity_id)
        elif entity_type == "business" and entity_id != business_id:
            raise self._business_access_error()
        elif entity_type == "user" and entity_id != principal.user_id:
            raise self._business_access_error()

        if mime_type not in ALLOWED_IMAGE_MIME_TYPES:
            raise AppError(
                message="Unsupported image type",
                code="unsupported_image_type",
                status_code=400,
            )
        size_bytes = len(content)
        if size_bytes <= 0 or size_bytes > MAX_IMAGE_SIZE_BYTES:
            raise AppError(
                message="Image size is not allowed",
                code="invalid_image_size",
                status_code=400,
            )

        path = self._image_path(
            business_id=business_id,
            entity_type=entity_type,
            entity_id=entity_id,
            filename=filename,
        )
        await self.file_storage.save(
            bucket="business-images",
            path=path,
            content=content,
            mime_type=mime_type,
        )
        file_row, link = await self.files_repository.create_linked_file(
            file_id=str(uuid4()),
            link_id=str(uuid4()),
            business_id=business_id,
            bucket="business-images",
            path=path,
            mime_type=mime_type,
            size_bytes=size_bytes,
            uploaded_by_user_id=principal.user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            purpose=purpose,
            sort_order=0,
        )
        return UploadedFileLinkResponse(
            id=link.id,
            business_id=business_id,
            file_id=file_row.id,
            entity_type=entity_type,
            entity_id=entity_id,
            purpose=purpose,
            bucket=file_row.bucket,
            path=file_row.path,
            mime_type=mime_type,
            size_bytes=size_bytes,
        )

    async def _require_business_access(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
    ) -> tuple[Any, Any]:
        business = await self.core_repository.get_business(business_id)
        membership = await self.core_repository.get_user_membership(
            business_id=business_id,
            user_id=principal.user_id,
        )
        if business is None or membership is None:
            raise self._business_access_error()
        return business, membership

    async def _require_item(self, business_id: str, item_id: str) -> Any:
        item = await self.business_repository.get_item(business_id, item_id)
        if item is None:
            raise AppError(
                message="Business item not found",
                code="business_item_not_found",
                status_code=404,
            )
        return item

    async def _require_quick_answer(
        self,
        business_id: str,
        quick_answer_id: str,
    ) -> Any:
        quick_answer = await self.business_repository.get_quick_answer(
            business_id,
            quick_answer_id,
        )
        if quick_answer is None:
            raise AppError(
                message="Quick Answer not found",
                code="quick_answer_not_found",
                status_code=404,
        )
        return quick_answer

    async def _require_document(self, business_id: str, document_id: str) -> Any:
        document = await self.business_repository.get_document(business_id, document_id)
        if document is None:
            raise AppError(
                message="Business document not found",
                code="business_document_not_found",
                status_code=404,
            )
        return document

    async def _require_agent_settings(self, business_id: str) -> Any:
        settings = await self.business_repository.get_agent_settings(business_id)
        if settings is None:
            raise AppError(
                message="Agent settings not found",
                code="agent_settings_not_found",
                status_code=404,
            )
        return settings

    async def _ensure_unique_active_question(
        self,
        *,
        business_id: str,
        question: str,
        exclude_id: str | None = None,
    ) -> None:
        normalized_question = _normalize_question(question)
        active_answers = await self.business_repository.list_active_quick_answers(business_id)
        for active_answer in active_answers:
            if active_answer.id == exclude_id:
                continue
            if _normalize_question(active_answer.question) == normalized_question:
                raise AppError(
                    message="Quick Answer question already exists",
                    code="quick_answer_duplicate",
                    status_code=409,
                )

    def _quick_answer_active_filter(self, status_filter: str) -> bool | None:
        if status_filter == "active":
            return True
        if status_filter == "inactive":
            return False
        if status_filter == "all":
            return None
        raise AppError(
            message="Unsupported Quick Answer status",
            code="unsupported_quick_answer_status",
            status_code=422,
        )

    async def _available_slug(self, name: str) -> str:
        base_slug = _slugify(name)
        candidate = base_slug
        suffix = 2
        while await self.core_repository.get_business_by_slug(candidate) is not None:
            candidate = f"{base_slug}-{suffix}"
            suffix += 1
        return candidate

    async def _available_agent_slug(self, business_slug: str) -> str:
        base_slug = _slugify(business_slug)
        while True:
            candidate = f"{base_slug}-{str(uuid4())[:6]}"
            if await self.business_repository.get_agent_settings_by_slug(candidate) is None:
                return candidate

    def _business_access_error(self) -> AppError:
        return AppError(
            message="Business access denied",
            code="business_access_denied",
            status_code=403,
        )

    def _business_response(
        self,
        business: Any,
        membership: Any,
    ) -> BusinessResponse:
        return BusinessResponse(
            id=business.id,
            name=business.name,
            slug=business.slug,
            timezone=business.timezone,
            default_language=business.default_language,
            status=business.status,
            role=membership.role,
        )

    def _item_response(self, item: Any) -> BusinessItemResponse:
        return BusinessItemResponse(
            id=item.id,
            business_id=item.business_id,
            name=item.name,
            description=item.description,
            price=float(item.price) if item.price is not None else None,
            currency=item.currency,
            status=item.status,
            item_type=item.item_type,
            availability_mode=item.availability_mode,
            requires_owner_confirmation=item.requires_owner_confirmation,
            options=item.options_json or {},
        )

    def _quick_answer_response(self, quick_answer: Any) -> QuickAnswerResponse:
        return QuickAnswerResponse(
            id=quick_answer.id,
            business_id=quick_answer.business_id,
            question=quick_answer.question,
            answer=quick_answer.answer,
            sort_order=quick_answer.sort_order,
            is_active=quick_answer.is_active,
        )

    def _document_response(self, document: Any) -> DocumentResponse:
        return DocumentResponse(
            id=document.id,
            business_id=document.business_id,
            title=document.title,
            description=document.description,
            is_active=document.is_active,
            indexing_status=document.indexing_status,
            indexed_at=document.indexed_at,
            indexing_error=document.indexing_error,
            current_file_id=document.current_file_id,
            current_file_version=document.current_file_version,
        )

    def _agent_settings_response(self, settings: Any) -> AgentSettingsResponse:
        return AgentSettingsResponse(
            id=settings.id,
            business_id=settings.business_id,
            status=settings.status,
            public_slug=settings.public_slug,
            public_url=f"/agents/{settings.public_slug}",
            greeting_message=settings.greeting_message,
            fallback_message=settings.fallback_message,
            handoff_message=settings.handoff_message,
            default_language=settings.default_language,
        )

    def _image_path(
        self,
        *,
        business_id: str,
        entity_type: str,
        entity_id: str,
        filename: str,
    ) -> str:
        safe_filename = re.sub(r"[^a-zA-Z0-9._-]+", "-", filename).strip("-")
        if not safe_filename:
            safe_filename = "image"
        return f"{business_id}/{entity_type}/{entity_id}/{uuid4()}-{safe_filename}"

    def _document_path(
        self,
        *,
        business_id: str,
        document_id: str,
        filename: str,
    ) -> str:
        safe_filename = re.sub(r"[^a-zA-Z0-9._-]+", "-", filename).strip("-")
        if not safe_filename:
            safe_filename = "document"
        return f"{business_id}/documents/{document_id}/{uuid4()}-{safe_filename}"

    def _max_document_size_bytes(self) -> int:
        return self.max_document_size_bytes

    def _default_greeting_message(self) -> str:
        return "Hi! How can I help you today?"

    def _default_fallback_message(self) -> str:
        return "I am not sure yet. A team member can help."

    def _default_handoff_message(self) -> str:
        return "A team member will reply soon."


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or f"business-{uuid4()}"


def _normalize_question(value: str) -> str:
    return " ".join(value.lower().split())
