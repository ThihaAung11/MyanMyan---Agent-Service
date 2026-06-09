from types import SimpleNamespace

from src.domains.customer.service import _extract_draft_order


class FakeBusinessRepository:
    def __init__(self, items: list[SimpleNamespace]) -> None:
        self.items = items

    async def list_items(self, business_id: str, *, limit: int, offset: int) -> list[SimpleNamespace]:
        return self.items


async def test_extract_draft_order_matches_active_item_quantity_and_price() -> None:
    item = SimpleNamespace(
        id="item-1",
        name="Chocolate Cake",
        description="Birthday cake",
        price=25000,
        status="active",
        availability_mode="ask_shop",
        requires_owner_confirmation=True,
    )
    repository = FakeBusinessRepository([item])

    extraction = await _extract_draft_order(
        repository,
        business_id="biz-1",
        message="I want to order 2 chocolate cakes size 1lb with message Happy Birthday",
    )

    assert extraction.item_id == "item-1"
    assert extraction.item_name == "Chocolate Cake"
    assert extraction.quantity == 2
    assert extraction.unit_price == 25000
    assert extraction.line_total == 50000
    assert "size" in extraction.note
    assert "message" in extraction.note
    assert "requires_owner_confirmation" in extraction.note


async def test_extract_draft_order_falls_back_to_customer_inquiry_without_item_match() -> None:
    repository = FakeBusinessRepository([])

    extraction = await _extract_draft_order(
        repository,
        business_id="biz-1",
        message="Can I book two cleaning sessions next week?",
    )

    assert extraction.item_id is None
    assert extraction.item_name == "Customer inquiry"
    assert extraction.quantity == 2
    assert extraction.line_total == 0
    assert extraction.note == "Created from public chat order intent"


async def test_extract_draft_order_ignores_inactive_items() -> None:
    item = SimpleNamespace(
        id="item-1",
        name="Chocolate Cake",
        description=None,
        price=25000,
        status="inactive",
        availability_mode="available",
        requires_owner_confirmation=False,
    )
    repository = FakeBusinessRepository([item])

    extraction = await _extract_draft_order(
        repository,
        business_id="biz-1",
        message="I want to order chocolate cake",
    )

    assert extraction.item_id is None
    assert extraction.item_name == "Customer inquiry"
