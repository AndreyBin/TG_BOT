from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message as TgMessage

from support_bot.bot.keyboards.inline import (
    confirm_ticket_keyboard,
    rating_keyboard,
    ticket_details_keyboard,
    ticket_topics_keyboard,
    tickets_keyboard,
)
from support_bot.bot.keyboards.reply import main_menu_keyboard
from support_bot.domain.enums import SenderType, TicketStatus, UserRole
from support_bot.domain.models import Feedback, Ticket, User
from support_bot.services.notifier import Notifier
from support_bot.services.ticket_service import TicketService
from support_bot.storage.interface import IStorage

router = Router(name="tickets")


class TicketStates(StatesGroup):
    topic = State()
    description = State()
    confirmation = State()


class ClientReplyStates(StatesGroup):
    message = State()


class FeedbackStates(StatesGroup):
    comment = State()


@router.message(CommandStart())
@router.message(Command("menu"))
async def start(message: TgMessage, current_user: User) -> None:
    await message.answer(
        "Здравствуйте! Я бот поддержки интернет-магазина.",
        reply_markup=main_menu_keyboard(current_user.role),
    )


@router.message(Command("ticket"))
@router.message(F.text == "Создать тикет")
async def start_ticket(message: TgMessage, state: FSMContext) -> None:
    await state.set_state(TicketStates.topic)
    await message.answer("Выберите тему обращения:", reply_markup=ticket_topics_keyboard())


@router.callback_query(F.data.startswith("ticket_topic:"))
async def choose_ticket_topic(callback: CallbackQuery, state: FSMContext) -> None:
    topic = callback.data.split(":", 1)[1]
    await state.update_data(topic=topic)
    await state.set_state(TicketStates.description)
    await callback.message.answer("Опишите проблему одним сообщением.")
    await callback.answer()


@router.callback_query(F.data.startswith("ticket_quick:"))
async def quick_ticket(callback: CallbackQuery, state: FSMContext) -> None:
    reason = callback.data.split(":", 1)[1]
    topic = {
        "order": "Статус заказа",
        "faq": "FAQ",
    }.get(reason, "Другое")
    await state.update_data(topic=topic)
    await state.set_state(TicketStates.description)
    await callback.message.answer("Опишите проблему, и я передам её оператору.")
    await callback.answer()


@router.message(TicketStates.description)
async def describe_ticket(message: TgMessage, state: FSMContext) -> None:
    if not message.text or len(message.text.strip()) < 5:
        await message.answer("Добавьте чуть больше деталей, минимум 5 символов.")
        return

    await state.update_data(description=message.text.strip())
    data = await state.get_data()
    await state.set_state(TicketStates.confirmation)
    await message.answer(
        f"Проверьте обращение:\n\nТема: {data['topic']}\nОписание: {data['description']}",
        reply_markup=confirm_ticket_keyboard(),
    )


@router.callback_query(TicketStates.confirmation, F.data == "ticket_cancel")
async def cancel_ticket(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.answer("Создание тикета отменено.")
    await callback.answer()


@router.callback_query(TicketStates.confirmation, F.data == "ticket_confirm")
async def confirm_ticket(
    callback: CallbackQuery,
    state: FSMContext,
    current_user: User,
    ticket_service: TicketService,
) -> None:
    data = await state.get_data()
    ticket = await ticket_service.create_ticket(
        user_id=current_user.telegram_id,
        topic=data["topic"],
        description=data["description"],
    )
    await state.clear()
    await callback.message.answer(f"Тикет #{ticket.id[:8]} создан. Оператор ответит здесь.")
    await callback.answer()


@router.message(Command("my_tickets"))
@router.message(F.text == "Мои тикеты")
async def my_tickets(
    message: TgMessage,
    current_user: User,
    ticket_service: TicketService,
) -> None:
    tickets = await ticket_service.by_user(current_user.telegram_id)
    if not tickets:
        await message.answer("У вас пока нет тикетов.")
        return

    await message.answer("Ваши тикеты:", reply_markup=tickets_keyboard(tickets, "user_ticket"))


@router.callback_query(F.data.startswith("user_ticket:"))
async def show_user_ticket(
    callback: CallbackQuery,
    current_user: User,
    ticket_service: TicketService,
    repository: IStorage,
) -> None:
    ticket_id = callback.data.split(":", 1)[1]
    ticket = await repository.get_ticket(ticket_id)
    if ticket is None:
        await callback.answer("Тикет не найден", show_alert=True)
        return
    if ticket.user_id != current_user.telegram_id:
        await callback.answer("Нет доступа к этому тикету", show_alert=True)
        return

    history = await _ticket_history_text(ticket, ticket_service)
    await callback.message.answer(history, reply_markup=ticket_details_keyboard(ticket))
    await callback.answer()


@router.callback_query(F.data.startswith("user_reply:"))
async def start_client_reply(
    callback: CallbackQuery,
    state: FSMContext,
    current_user: User,
    repository: IStorage,
) -> None:
    ticket_id = callback.data.split(":", 1)[1]
    ticket = await repository.get_ticket(ticket_id)
    if ticket is None or ticket.status == TicketStatus.CLOSED:
        await callback.answer("Нельзя ответить в этот тикет", show_alert=True)
        return
    if ticket.user_id != current_user.telegram_id:
        await callback.answer("Нет доступа к этому тикету", show_alert=True)
        return

    await state.update_data(ticket_id=ticket_id)
    await state.set_state(ClientReplyStates.message)
    await callback.message.answer("Напишите сообщение оператору.")
    await callback.answer()


@router.message(ClientReplyStates.message)
async def client_reply(
    message: TgMessage,
    state: FSMContext,
    bot: Bot,
    ticket_service: TicketService,
    repository: IStorage,
    notifier: Notifier,
) -> None:
    data = await state.get_data()
    ticket_id = data["ticket_id"]
    ticket = await repository.get_ticket(ticket_id)
    if ticket is None:
        await state.clear()
        await message.answer("Тикет не найден.")
        return
    if ticket.status == TicketStatus.CLOSED:
        await state.clear()
        await message.answer("Тикет уже закрыт. Создайте новый тикет, если нужна помощь.")
        return

    text = (message.text or "").strip()
    if not text:
        await message.answer("Отправьте текстовое сообщение.")
        return

    await ticket_service.add_message(ticket_id, SenderType.CLIENT, text)
    await ticket_service.change_status(ticket_id, TicketStatus.WAITING_OPERATOR)

    if ticket.operator_id is not None:
        await _safe_send(
            bot,
            ticket.operator_id,
            f"Сообщение по тикету #{ticket.id[:8]}:\n{text}",
        )
    else:
        await notifier.notify_operator(ticket)

    await state.clear()
    await message.answer("Сообщение отправлено оператору.")


@router.callback_query(F.data.startswith("fb_rate:"))
async def feedback_rating(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, ticket_id, rating = callback.data.split(":")
    await state.update_data(ticket_id=ticket_id, rating=int(rating))
    await state.set_state(FeedbackStates.comment)
    await callback.message.answer("Спасибо! Можете оставить комментарий или отправить /skip.")
    await callback.answer()


@router.message(FeedbackStates.comment)
async def feedback_comment(
    message: TgMessage,
    state: FSMContext,
    repository: IStorage,
) -> None:
    data = await state.get_data()
    comment = None if message.text == "/skip" else message.text
    feedback = Feedback(
        id=f"{data['ticket_id']}-{data['rating']}",
        ticket_id=data["ticket_id"],
        rating=data["rating"],
        comment=comment,
    )
    await repository.save_feedback(feedback)
    await state.clear()
    await message.answer("Спасибо за оценку!")


async def _ticket_history_text(ticket: Ticket, ticket_service: TicketService) -> str:
    messages = await ticket_service.history(ticket.id)
    lines = [
        f"Тикет #{ticket.id[:8]}",
        f"Тема: {ticket.topic}",
        f"Статус: {ticket.status.value}",
        "",
        "История:",
    ]
    if not messages:
        lines.append("Сообщений пока нет.")
    for item in messages[-8:]:
        lines.append(f"{item.sender_type.value}: {item.content_text}")
    return "\n".join(lines)


async def _safe_send(bot: Bot, chat_id: int, text: str) -> None:
    try:
        await bot.send_message(chat_id=chat_id, text=text)
    except TelegramAPIError:
        return
