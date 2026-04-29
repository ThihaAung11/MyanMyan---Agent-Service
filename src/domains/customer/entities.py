from dataclasses import dataclass
from datetime import datetime

from src.domains.customer.value_objects import CustomerChannel, CustomerSessionStatus


@dataclass(frozen=True)
class Customer:
    id: str
    business_id: str
    display_name: str | None
    email: str | None
    phone: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class CustomerSession:
    id: str
    business_id: str
    channel: CustomerChannel
    external_user_id: str | None
    customer_id: str | None
    status: CustomerSessionStatus
    language: str | None
    created_at: datetime
    updated_at: datetime
