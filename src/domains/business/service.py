import re
from typing import Any
from uuid import uuid4

from src.domains.business.schemas import (
    BusinessCreateRequest,
    BusinessItemCreateRequest,
    BusinessItemResponse,
    BusinessItemUpdateRequest,
    BusinessResponse,
    BusinessUpdateRequest,
)
from src.domains.files.ports import FileStorage
from src.domains.files.schemas import UploadedFileLinkResponse
from src.domains.identity.entities import AuthenticatedPrincipal
from src.shared.errors import AppError
from src.shared.pagination import PaginatedResponse, PaginationParams, paginated_response


ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024


class BusinessService:
    def __init__(
        self,
        *,
        core_repository: Any,
        business_repository: Any,
        files_repository: Any,
        file_storage: FileStorage,
    ) -> None:
        self.core_repository = core_repository
        self.business_repository = business_repository
        self.files_repository = files_repository
        self.file_storage = file_storage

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

    async def _available_slug(self, name: str) -> str:
        base_slug = _slugify(name)
        candidate = base_slug
        suffix = 2
        while await self.core_repository.get_business_by_slug(candidate) is not None:
            candidate = f"{base_slug}-{suffix}"
            suffix += 1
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


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or f"business-{uuid4()}"
