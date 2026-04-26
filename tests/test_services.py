import pytest

from support_bot.domain.enums import SenderType, TicketStatus
from support_bot.domain.models import FAQ
from support_bot.services.faq_service import FAQService
from support_bot.services.ticket_service import TicketService
from support_bot.storage.json_storage import JSONStorage


@pytest.mark.asyncio
async def test_ticket_service_creates_ticket_and_initial_message(tmp_path) -> None:
    storage = JSONStorage(tmp_path)
    service = TicketService(storage)

    ticket = await service.create_ticket(
        user_id=1,
        topic="Доставка",
        description="Посылка не приехала",
    )
    messages = await storage.list_messages_by_ticket(ticket.id)

    assert ticket.status == TicketStatus.NEW
    assert ticket.operator_id is None
    assert messages[0].sender_type == SenderType.CLIENT
    assert messages[0].content_text == "Посылка не приехала"


@pytest.mark.asyncio
async def test_ticket_service_rejects_empty_message(tmp_path) -> None:
    storage = JSONStorage(tmp_path)
    service = TicketService(storage)

    with pytest.raises(ValueError):
        await service.add_message("ticket_1", SenderType.CLIENT, "  ")


@pytest.mark.asyncio
async def test_faq_service_loads_cache_and_searches(tmp_path) -> None:
    storage = JSONStorage(tmp_path)
    await storage.save_faq(
        FAQ(
            id="faq_delivery",
            question="Когда приедет заказ?",
            answer="Обычно доставка занимает 2-4 дня.",
            category="Доставка",
            keywords=["доставка", "срок"],
        )
    )
    service = FAQService(storage)

    await service.load_cache()

    assert service.categories() == ["Доставка"]
    assert service.search("срок доставки")[0].id == "faq_delivery"
