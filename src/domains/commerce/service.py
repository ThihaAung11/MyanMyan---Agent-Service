from typing import Any

from src.domains.commerce.schemas import (
    DraftOrderCustomerResponse,
    DraftOrderDetailResponse,
    DraftOrderItemResponse,
    DraftOrderRejectRequest,
    OrderResponse,
)
from src.domains.identity.entities import AuthenticatedPrincipal
from src.shared.errors import AppError
from src.shared.pagination import PaginatedResponse, PaginationParams, paginated_response


class CommerceService:
    def __init__(
        self,
        *,
        core_repository: Any,
        commerce_repository: Any,
    ) -> None:
        self.core_repository = core_repository
        self.commerce_repository = commerce_repository

    async def list_draft_orders(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        *,
        pagination: PaginationParams,
        status_filter: str,
    ) -> PaginatedResponse[DraftOrderDetailResponse]:
        await self._require_business_access(principal, business_id)
        normalized_status = self._draft_order_status_filter(status_filter)
        rows = await self.commerce_repository.list_draft_orders(
            business_id,
            status_filter=normalized_status,
            limit=pagination.limit,
            offset=pagination.offset,
        )
        total = await self.commerce_repository.count_draft_orders(
            business_id,
            status_filter=normalized_status,
        )
        items = []
        for draft, customer in rows:
            draft_items = await self.commerce_repository.list_draft_order_items(draft.id)
            items.append(_draft_order_detail_response(draft, customer, draft_items))
        return paginated_response(items=items, total=total, params=pagination)

    async def get_draft_order(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        draft_order_id: str,
    ) -> DraftOrderDetailResponse:
        await self._require_business_access(principal, business_id)
        draft = await self._require_draft_order(business_id, draft_order_id)
        customer = await self.commerce_repository.get_customer(draft.customer_id)
        items = await self.commerce_repository.list_draft_order_items(draft.id)
        return _draft_order_detail_response(draft, customer, items)

    async def confirm_draft_order(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        draft_order_id: str,
    ) -> OrderResponse:
        await self._require_business_access(principal, business_id)
        draft = await self._require_draft_order(business_id, draft_order_id)
        if draft.status != "pending_review":
            raise AppError(
                message="Draft order is not confirmable",
                code="draft_order_not_confirmable",
                status_code=409,
            )
        order = await self.commerce_repository.confirm_draft_order(
            draft.id,
            confirmed_by_user_id=principal.user_id,
        )
        if order is None:
            raise AppError(
                message="Draft order is not confirmable",
                code="draft_order_not_confirmable",
                status_code=409,
            )
        return OrderResponse(
            id=order.id,
            business_id=order.business_id,
            customer_id=order.customer_id,
            draft_order_id=order.draft_order_id,
            status=order.status,
            currency=order.currency,
            subtotal=float(order.subtotal),
            tax_total=float(order.tax_total),
            grand_total=float(order.grand_total),
        )

    async def reject_draft_order(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
        draft_order_id: str,
        payload: DraftOrderRejectRequest,
    ) -> DraftOrderDetailResponse:
        await self._require_business_access(principal, business_id)
        draft = await self._require_draft_order(business_id, draft_order_id)
        if draft.status != "pending_review":
            raise AppError(
                message="Draft order is not rejectable",
                code="draft_order_not_rejectable",
                status_code=409,
            )
        rejected = await self.commerce_repository.reject_draft_order(
            draft,
            rejected_by_user_id=principal.user_id,
            reason=payload.reason,
        )
        customer = await self.commerce_repository.get_customer(rejected.customer_id)
        items = await self.commerce_repository.list_draft_order_items(rejected.id)
        return _draft_order_detail_response(rejected, customer, items)

    async def _require_business_access(
        self,
        principal: AuthenticatedPrincipal,
        business_id: str,
    ) -> None:
        business = await self.core_repository.get_business(business_id)
        membership = await self.core_repository.get_user_membership(
            business_id=business_id,
            user_id=principal.user_id,
        )
        if business is None or membership is None:
            raise AppError(
                message="Business access denied",
                code="business_access_denied",
                status_code=403,
            )

    async def _require_draft_order(self, business_id: str, draft_order_id: str) -> Any:
        draft = await self.commerce_repository.get_business_draft_order(
            business_id=business_id,
            draft_order_id=draft_order_id,
        )
        if draft is None:
            raise AppError(
                message="Draft order not found",
                code="draft_order_not_found",
                status_code=404,
            )
        return draft

    def _draft_order_status_filter(self, status_filter: str) -> str | None:
        if status_filter == "all":
            return None
        if status_filter in {"pending_review", "confirmed", "rejected"}:
            return status_filter
        raise AppError(
            message="Unsupported draft order status",
            code="unsupported_draft_order_status",
            status_code=422,
        )


def _draft_order_detail_response(
    draft: Any,
    customer: Any | None,
    items: list[Any],
) -> DraftOrderDetailResponse:
    return DraftOrderDetailResponse(
        id=draft.id,
        business_id=draft.business_id,
        customer_id=draft.customer_id,
        thread_id=draft.thread_id,
        status=draft.status,
        currency=draft.currency,
        subtotal=float(draft.subtotal),
        tax_total=float(draft.tax_total),
        grand_total=float(draft.grand_total),
        customer_note=draft.customer_note,
        rejection_reason=draft.rejection_reason,
        customer=DraftOrderCustomerResponse(
            id=customer.id if customer is not None else draft.customer_id,
            display_name=customer.display_name if customer is not None else None,
            email=customer.email if customer is not None else None,
            phone=customer.phone if customer is not None else None,
        ),
        items=[
            DraftOrderItemResponse(
                id=item.id,
                item_id=item.item_id,
                item_name=item.item_name,
                unit_price=float(item.unit_price),
                quantity=float(item.quantity),
                line_total=float(item.line_total),
                note=item.note,
            )
            for item in items
        ],
    )
