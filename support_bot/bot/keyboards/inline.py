from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from support_bot.domain.models import FAQ, Ticket


TICKET_TOPICS = ("Доставка", "Оплата", "Возврат", "Товары", "Другое")


def faq_categories_keyboard(categories: list[str]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=category, callback_data=f"faq_cat:{category}")]
            for category in categories
        ]
    )


def faq_items_keyboard(items: list[FAQ]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=item.question[:60], callback_data=f"faq_item:{item.id}")]
            for item in items
        ]
    )


def faq_feedback_keyboard(faq_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Помогло", callback_data=f"faq_ok:{faq_id}"),
                InlineKeyboardButton(text="Нужен оператор", callback_data=f"faq_op:{faq_id}"),
            ]
        ]
    )


def ticket_topics_keyboard(prefix: str = "ticket_topic") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=topic, callback_data=f"{prefix}:{topic}")]
            for topic in TICKET_TOPICS
        ]
    )


def confirm_ticket_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Создать", callback_data="ticket_confirm"),
                InlineKeyboardButton(text="Отмена", callback_data="ticket_cancel"),
            ]
        ]
    )


def create_ticket_keyboard(reason: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Создать тикет", callback_data=f"ticket_quick:{reason}")],
        ]
    )


def ticket_details_keyboard(ticket: Ticket, is_operator: bool = False) -> InlineKeyboardMarkup:
    if is_operator:
        rows = [
            [
                InlineKeyboardButton(text="Взять", callback_data=f"op_take:{ticket.id}"),
                InlineKeyboardButton(text="Ответить", callback_data=f"op_reply:{ticket.id}"),
            ],
            [InlineKeyboardButton(text="Закрыть", callback_data=f"op_close:{ticket.id}")],
        ]
    else:
        rows = [
            [InlineKeyboardButton(text="Ответить", callback_data=f"user_reply:{ticket.id}")],
        ]

    return InlineKeyboardMarkup(inline_keyboard=rows)


def tickets_keyboard(tickets: list[Ticket], prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"#{ticket.id[:8]} · {ticket.topic} · {ticket.status.value}",
                    callback_data=f"{prefix}:{ticket.id}",
                )
            ]
            for ticket in tickets
        ]
    )


def rating_keyboard(ticket_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"{rating}★", callback_data=f"fb_rate:{ticket_id}:{rating}")
                for rating in range(1, 6)
            ]
        ]
    )
