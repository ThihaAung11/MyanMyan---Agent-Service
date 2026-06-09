from pydantic import BaseModel, Field


class DraftOrderItemCreateRequest(BaseModel):
    item_id: str | None = None
    item_name: str
    unit_price: float
    quantity: float
    line_total: float
    note: str | None = None


class DraftOrderCreateRequest(BaseModel):
    business_id: str
    customer_id: str
    status: str
    currency: str
    subtotal: float
    tax_total: float
    grand_total: float
    created_by_type: str
    created_by_user_id: str | None = None
    items: list[DraftOrderItemCreateRequest]


class DraftOrderResponse(BaseModel):
    id: str
    business_id: str
    customer_id: str
    thread_id: str | None = None
    status: str
    currency: str
    subtotal: float
    tax_total: float
    grand_total: float
    customer_note: str | None = None
    rejection_reason: str | None = None


class DraftOrderItemResponse(BaseModel):
    id: str
    item_id: str | None = None
    item_name: str
    unit_price: float
    quantity: float
    line_total: float
    note: str | None = None


class DraftOrderCustomerResponse(BaseModel):
    id: str
    display_name: str | None = None
    email: str | None = None
    phone: str | None = None


class DraftOrderDetailResponse(DraftOrderResponse):
    customer: DraftOrderCustomerResponse
    items: list[DraftOrderItemResponse]


class DraftOrderRejectRequest(BaseModel):
    reason: str | None = Field(default=None, min_length=1)


class OrderResponse(BaseModel):
    id: str
    business_id: str
    customer_id: str
    draft_order_id: str | None = None
    status: str
    currency: str
    subtotal: float
    tax_total: float
    grand_total: float
