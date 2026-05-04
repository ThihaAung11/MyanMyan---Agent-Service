from pydantic import BaseModel


class FileCreateRequest(BaseModel):
    business_id: str
    bucket: str
    path: str
    mime_type: str | None = None
    size_bytes: int | None = None
    uploaded_by_user_id: str | None = None


class FileResponse(BaseModel):
    id: str
    business_id: str
    bucket: str
    path: str
    mime_type: str | None = None
    size_bytes: int | None = None


class FileLinkCreateRequest(BaseModel):
    business_id: str
    file_id: str
    entity_type: str
    entity_id: str
    purpose: str
    sort_order: int = 0


class FileLinkResponse(BaseModel):
    id: str
    business_id: str
    file_id: str
    entity_type: str
    entity_id: str
    purpose: str
    sort_order: int


class UploadedFileLinkResponse(BaseModel):
    id: str
    business_id: str
    file_id: str
    entity_type: str
    entity_id: str
    purpose: str
    bucket: str
    path: str
    mime_type: str
    size_bytes: int
