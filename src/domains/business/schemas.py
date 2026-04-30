from pydantic import BaseModel


class BusinessItemCreateRequest(BaseModel):
    business_id: str
    name: str
    description: str | None = None
    price: float | None = None
    currency: str | None = None
    status: str


class BusinessItemResponse(BaseModel):
    id: str
    business_id: str
    name: str
    description: str | None = None
    price: float | None = None
    currency: str | None = None
    status: str


class DocumentCreateRequest(BaseModel):
    business_id: str
    title: str
    description: str | None = None
    is_active: bool = True


class DocumentResponse(BaseModel):
    id: str
    business_id: str
    title: str
    description: str | None = None
    is_active: bool
