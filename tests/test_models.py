from datetime import datetime, timezone

import pytest

from support_bot.domain.enums import OrderStatus, SenderType, TicketStatus, UserRole
from support_bot.domain.models import FAQ, Feedback, Message, Order, Ticket, User


def test_user_role_helpers() -> None:
    user = User(
        telegram_id=1,
        username="client",
        full_name="Client User",
        phone=None,
        role="client",
    )

    assert user.role == UserRole.CLIENT
    assert user.is_client()
    assert not user.is_operator()
    assert not user.is_admin()


def test_ticket_status_transitions() -> None:
    ticket = Ticket(
        id="ticket_1",
        user_id=1,
        operator_id=None,
        topic="Оплата",
        status=TicketStatus.NEW,
        priority=1,
        created_at=datetime.now(timezone.utc),
    )

    ticket.assign_operator(2)
    assert ticket.operator_id == 2
    assert ticket.status == TicketStatus.IN_PROGRESS

    ticket.close()
    assert ticket.status == TicketStatus.CLOSED
    assert ticket.closed_at is not None

    ticket.change_status(TicketStatus.IN_PROGRESS)
    assert ticket.status == TicketStatus.IN_PROGRESS
    assert ticket.closed_at is None


def test_message_order_and_feedback_models() -> None:
    message = Message(
        id="message_1",
        ticket_id="ticket_1",
        sender_type="operator",
        content_text="Здравствуйте!",
    )
    order = Order(
        id="order_1",
        user_id=1,
        order_number="ORD20260001",
        status="processing",
        total_amount=1000,
    )
    feedback = Feedback(
        id="feedback_1",
        ticket_id="ticket_1",
        rating=5,
        comment="Спасибо",
    )

    assert message.sender_type == SenderType.OPERATOR
    assert order.status == OrderStatus.PROCESSING
    assert feedback.rating == 5


def test_faq_matches_query_by_keyword_question_and_category() -> None:
    faq = FAQ(
        id="faq_payment",
        question="Как оплатить заказ?",
        answer="Картой",
        category="Оплата",
        keywords=["карта", "чек"],
    )

    assert faq.matches_query("хочу оплатить картой")
    assert faq.matches_query("оплата")
    assert faq.matches_query("Как оплатить заказ?")
    assert not faq.matches_query("")


def test_feedback_rating_validation() -> None:
    with pytest.raises(ValueError):
        Feedback(
            id="feedback_bad",
            ticket_id="ticket_1",
            rating=6,
            comment=None,
        )
