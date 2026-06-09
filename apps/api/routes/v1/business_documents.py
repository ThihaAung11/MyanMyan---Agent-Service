from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status

from apps.api.dependencies import get_current_principal
from apps.api.routes.v1.businesses import get_business_service
from src.domains.business.schemas import DocumentCreateRequest, DocumentResponse
from src.domains.business.service import BusinessService
from src.domains.files.schemas import UploadedFileLinkResponse
from src.domains.identity.entities import AuthenticatedPrincipal


router = APIRouter()


async def _upload_metadata(file: UploadFile) -> tuple[str, str, bytes]:
    content = await file.read()
    return file.filename or "document", file.content_type or "", content


@router.post(
    "/{business_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_document(
    business_id: str,
    payload: DocumentCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> DocumentResponse:
    return await service.create_document(principal, business_id, payload)


@router.get("/{business_id}/documents", response_model=list[DocumentResponse])
async def list_documents(
    business_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> list[DocumentResponse]:
    return await service.list_documents(principal, business_id)


@router.get("/{business_id}/documents/{document_id}", response_model=DocumentResponse)
async def get_document(
    business_id: str,
    document_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> DocumentResponse:
    return await service.get_document(principal, business_id, document_id)


@router.post(
    "/{business_id}/documents/{document_id}/file",
    response_model=UploadedFileLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document_file(
    business_id: str,
    document_id: str,
    file: Annotated[UploadFile, File()],
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> UploadedFileLinkResponse:
    filename, mime_type, content = await _upload_metadata(file)
    return await service.attach_document_file(
        principal,
        business_id=business_id,
        document_id=document_id,
        filename=filename,
        mime_type=mime_type,
        content=content,
    )


@router.post(
    "/{business_id}/documents/{document_id}/indexing/retry",
    response_model=DocumentResponse,
)
async def retry_document_indexing(
    business_id: str,
    document_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> DocumentResponse:
    return await service.retry_document_indexing(principal, business_id, document_id)
