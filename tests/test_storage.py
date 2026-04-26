import pytest

from support_bot.domain.enums import OrderStatus
from support_bot.domain.models import Order
from support_bot.storage.json_storage import JSONStorage


@pytest.mark.asyncio
async def test_json_storage_creates_files_and_saves_order(tmp_path) -> None:
    storage = JSONStorage(tmp_path)
    order = Order(
        id="order_1",
        user_id=1,
        order_number="ORD20260001",
        status=OrderStatus.PROCESSING,
        total_amount=1234.5,
    )

    await storage.save_order(order)
    found = await storage.get_order_by_number("ord20260001")

    assert found is not None
    assert found.order_number == "ORD20260001"
    assert found.status == OrderStatus.PROCESSING


@pytest.mark.asyncio
async def test_json_storage_backs_up_corrupted_file(tmp_path) -> None:
    storage = JSONStorage(tmp_path)
    users_file = tmp_path / "users.json"
    users_file.write_text("{broken json", encoding="utf-8")

    users = await storage.list_users()

    assert users == []
    assert (tmp_path / "users.json.corrupted").exists()
    assert users_file.read_text(encoding="utf-8") == "[]"


@pytest.mark.asyncio
async def test_json_storage_backs_up_invalid_records(tmp_path) -> None:
    storage = JSONStorage(tmp_path)
    tickets_file = tmp_path / "tickets.json"
    tickets_file.write_text('[{"id": "broken"}]', encoding="utf-8")

    tickets = await storage.list_tickets()

    assert tickets == []
    assert (tmp_path / "tickets.json.corrupted").exists()
    assert tickets_file.read_text(encoding="utf-8") == "[]"
