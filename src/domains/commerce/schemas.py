from pydantic import BaseModel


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
    status: str
    currency: str
    subtotal: float
    tax_total: float
    grand_total: float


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
