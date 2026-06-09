from typing import Any


class AgentToolbox:
    def __init__(
        self,
        *,
        business_repository: Any,
        commerce_repository: Any,
        files_repository: Any | None = None,
        trace_repository: Any | None = None,
    ) -> None:
        self.business_repository = business_repository
        self.commerce_repository = commerce_repository
        self.files_repository = files_repository
        self.trace_repository = trace_repository

    async def search_business_items(
        self,
        *,
        run_id: str | None,
        business_id: str,
        query: str,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        items = await self.business_repository.list_items(business_id, limit=50, offset=0)
        query_words = set(_words(query))
        ranked: list[tuple[int, Any]] = []
        for item in items:
            haystack = " ".join(
                [
                    item.name or "",
                    item.description or "",
                    item.item_type or "",
                    str(item.options_json or {}),
                ]
            )
            score = len(query_words.intersection(_words(haystack)))
            if score > 0:
                ranked.append((score, item))
        ranked.sort(key=lambda row: row[0], reverse=True)
        result = [self._item_summary(item) for _score, item in ranked[:limit]]
        await self._record_tool_call(
            run_id,
            "search_business_items",
            arguments={"business_id": business_id, "query": query, "limit": limit},
            output={"count": len(result), "item_ids": [item["id"] for item in result]},
        )
        return result

    async def get_business_item(
        self,
        *,
        run_id: str | None,
        business_id: str,
        item_id: str,
    ) -> dict[str, Any] | None:
        item = await self.business_repository.get_item(business_id, item_id)
        result = self._item_summary(item) if item is not None else None
        await self._record_tool_call(
            run_id,
            "get_business_item",
            arguments={"business_id": business_id, "item_id": item_id},
            output={"found": result is not None},
        )
        return result

    async def get_item_images(
        self,
        *,
        run_id: str | None,
        business_id: str,
        item_id: str,
    ) -> list[dict[str, Any]]:
        if self.files_repository is None:
            result: list[dict[str, Any]] = []
        else:
            links = await self.files_repository.list_entity_files(
                business_id,
                "business_item",
                item_id,
            )
            result = [
                {
                    "file_id": link.file_id,
                    "purpose": link.purpose,
                    "sort_order": link.sort_order,
                }
                for link in links
                if link.purpose == "image"
            ]
        await self._record_tool_call(
            run_id,
            "get_item_images",
            arguments={"business_id": business_id, "item_id": item_id},
            output={"count": len(result)},
        )
        return result

    async def get_customer_profile(
        self,
        *,
        run_id: str | None,
        customer_id: str,
    ) -> dict[str, Any] | None:
        customer = await self.commerce_repository.get_customer(customer_id)
        result = (
            {
                "id": customer.id,
                "display_name": customer.display_name,
                "email": customer.email,
                "phone": customer.phone,
            }
            if customer is not None
            else None
        )
        await self._record_tool_call(
            run_id,
            "get_customer_profile",
            arguments={"customer_id": customer_id},
            output={"found": result is not None},
        )
        return result

    async def get_customer_orders(
        self,
        *,
        run_id: str | None,
        business_id: str,
        customer_id: str,
    ) -> list[dict[str, Any]]:
        orders = await self.commerce_repository.list_customer_orders(
            business_id=business_id,
            customer_id=customer_id,
        )
        result = [
            {
                "id": order.id,
                "status": order.status,
                "grand_total": float(order.grand_total),
                "currency": order.currency,
            }
            for order in orders
        ]
        await self._record_tool_call(
            run_id,
            "get_customer_orders",
            arguments={"business_id": business_id, "customer_id": customer_id},
            output={"count": len(result)},
        )
        return result

    async def get_draft_orders(
        self,
        *,
        run_id: str | None,
        business_id: str,
        customer_id: str,
    ) -> list[dict[str, Any]]:
        drafts = await self.commerce_repository.list_customer_draft_orders(
            business_id=business_id,
            customer_id=customer_id,
        )
        result = [
            {
                "id": draft.id,
                "status": draft.status,
                "customer_note": draft.customer_note,
            }
            for draft in drafts
        ]
        await self._record_tool_call(
            run_id,
            "get_draft_orders",
            arguments={"business_id": business_id, "customer_id": customer_id},
            output={"count": len(result)},
        )
        return result

    async def recommend_handoff(
        self,
        *,
        run_id: str | None,
        reason: str,
    ) -> dict[str, str]:
        result = {"recommendation": "handoff", "reason": reason}
        await self._record_tool_call(
            run_id,
            "recommend_handoff",
            arguments={"reason": reason},
            output=result,
        )
        return result

    async def _record_tool_call(
        self,
        run_id: str | None,
        tool_name: str,
        *,
        arguments: dict[str, Any],
        output: dict[str, Any],
    ) -> None:
        if self.trace_repository is None or run_id is None:
            return
        await self.trace_repository.create_tool_call(
            run_id=run_id,
            tool_name=tool_name,
            status="completed",
            arguments=arguments,
            output=output,
        )

    def _item_summary(self, item: Any) -> dict[str, Any]:
        return {
            "id": item.id,
            "name": item.name,
            "description": item.description,
            "price": float(item.price) if item.price is not None else None,
            "currency": item.currency,
            "status": item.status,
            "item_type": item.item_type,
            "availability_mode": item.availability_mode,
            "requires_owner_confirmation": item.requires_owner_confirmation,
            "options": item.options_json or {},
        }


def _words(value: str) -> list[str]:
    return [word.strip(".,!?()[]{}:;\"'").lower() for word in value.split() if word.strip()]
