from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile, status

from apps.api.dependencies import get_current_principal
from apps.api.pagination import get_pagination_params
from apps.api.routes.v1.businesses import get_business_service
from src.domains.business.schemas import (
    BusinessItemCreateRequest,
    BusinessItemResponse,
    BusinessItemUpdateRequest,
)
from src.domains.business.service import BusinessService
from src.domains.files.schemas import UploadedFileLinkResponse
from src.domains.identity.entities import AuthenticatedPrincipal
from src.shared.pagination import PaginatedResponse, PaginationParams


router = APIRouter()


async def _upload_metadata(file: UploadFile) -> tuple[str, str, bytes]:
    content = await file.read()
    return file.filename or "image", file.content_type or "", content


@router.post(
    "/{business_id}/items",
    response_model=BusinessItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_item(
    business_id: str,
    payload: BusinessItemCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> BusinessItemResponse:
    return await service.create_item(principal, business_id, payload)


@router.get(
    "/{business_id}/items",
    response_model=PaginatedResponse[BusinessItemResponse],
)
async def list_items(
    business_id: str,
    pagination: PaginationParams = Depends(get_pagination_params),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> PaginatedResponse[BusinessItemResponse]:
    return await service.list_items(principal, business_id, pagination)


@router.patch("/{business_id}/items/{item_id}", response_model=BusinessItemResponse)
async def update_item(
    business_id: str,
    item_id: str,
    payload: BusinessItemUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> BusinessItemResponse:
    return await service.update_item(principal, business_id, item_id, payload)


@router.delete("/{business_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    business_id: str,
    item_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> Response:
    await service.delete_item(principal, business_id, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{business_id}/items/{item_id}/image",
    response_model=UploadedFileLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_item_image(
    business_id: str,
    item_id: str,
    file: Annotated[UploadFile, File()],
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> UploadedFileLinkResponse:
    filename, mime_type, content = await _upload_metadata(file)
    return await service.attach_image(
        principal,
        business_id=business_id,
        entity_type="business_item",
        entity_id=item_id,
        purpose="image",
        filename=filename,
        mime_type=mime_type,
        content=content,
    )
