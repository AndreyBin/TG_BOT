from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message as TgMessage

from support_bot.bot.keyboards.inline import rating_keyboard, ticket_details_keyboard, tickets_keyboard
from support_bot.domain.enums import SenderType, TicketStatus, UserRole
from support_bot.domain.models import User
from support_bot.services.faq_service import FAQService
from support_bot.services.ticket_service import TicketService
from support_bot.storage.interface import IStorage

router = Router(name="operator")


class OperatorReplyStates(StatesGroup):
    message = State()


class AddFAQStates(StatesGroup):
    question = State()
    answer = State()
    category = State()
    keywords = State()


class EditFAQStates(StatesGroup):
    answer = State()


@router.message(Command("operator"))
@router.message(F.text == "Панель оператора")
async def operator_panel(
    message: TgMessage,
    current_user: User,
    ticket_service: TicketService,
) -> None:
    if current_user.role not in {UserRole.OPERATOR, UserRole.ADMIN}:
        await message.answer("Панель доступна только оператору или администратору.")
        return

    tickets = await ticket_service.queue()
    if not tickets:
        await message.answer("Очередь тикетов пуста.")
        return

    await message.answer("Очередь тикетов:", reply_markup=tickets_keyboard(tickets, "op_view"))


@router.callback_query(F.data.startswith("op_view:"))
async def show_operator_ticket(
    callback: CallbackQuery,
    current_user: User,
    repository: IStorage,
    ticket_service: TicketService,
) -> None:
    if current_user.role not in {UserRole.OPERATOR, UserRole.ADMIN}:
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    ticket_id = callback.data.split(":", 1)[1]
    ticket = await repository.get_ticket(ticket_id)
    if ticket is None:
        await callback.answer("Тикет не найден", show_alert=True)
        return

    history = await ticket_service.history(ticket.id)
    lines = [
        f"Тикет #{ticket.id[:8]}",
        f"Пользователь: {ticket.user_id}",
        f"Тема: {ticket.topic}",
        f"Статус: {ticket.status.value}",
        "",
        "История:",
    ]
    for item in history[-8:]:
        lines.append(f"{item.sender_type.value}: {item.content_text}")

    await callback.message.answer(
        "\n".join(lines),
        reply_markup=ticket_details_keyboard(ticket, is_operator=True),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("op_take:"))
async def take_ticket(
    callback: CallbackQuery,
    current_user: User,
    ticket_service: TicketService,
) -> None:
    if current_user.role not in {UserRole.OPERATOR, UserRole.ADMIN}:
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    ticket_id = callback.data.split(":", 1)[1]
    ticket = await ticket_service.assign_operator(ticket_id, current_user.telegram_id)
    if ticket is None:
        await callback.answer("Тикет не найден", show_alert=True)
        return

    await callback.message.answer(f"Вы взяли тикет #{ticket.id[:8]} в работу.")
    await callback.answer()


@router.callback_query(F.data.startswith("op_reply:"))
async def start_operator_reply(
    callback: CallbackQuery,
    state: FSMContext,
    current_user: User,
    repository: IStorage,
) -> None:
    if current_user.role not in {UserRole.OPERATOR, UserRole.ADMIN}:
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    ticket_id = callback.data.split(":", 1)[1]
    ticket = await repository.get_ticket(ticket_id)
    if ticket is None or ticket.status == TicketStatus.CLOSED:
        await callback.answer("Нельзя ответить в этот тикет", show_alert=True)
        return

    await state.update_data(ticket_id=ticket_id)
    await state.set_state(OperatorReplyStates.message)
    await callback.message.answer("Напишите ответ клиенту.")
    await callback.answer()


@router.message(OperatorReplyStates.message)
async def operator_reply(
    message: TgMessage,
    state: FSMContext,
    bot: Bot,
    current_user: User,
    ticket_service: TicketService,
    repository: IStorage,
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
        await message.answer("Тикет уже закрыт.")
        return

    if ticket.operator_id is None:
        await ticket_service.assign_operator(ticket.id, current_user.telegram_id)

    text = (message.text or "").strip()
    if not text:
        await message.answer("Отправьте текстовый ответ.")
        return

    await ticket_service.add_message(ticket.id, SenderType.OPERATOR, text)
    await ticket_service.change_status(ticket.id, TicketStatus.WAITING_CLIENT)
    await _safe_send(
        bot,
        ticket.user_id,
        f"Ответ по тикету #{ticket.id[:8]}:\n{text}",
        reply_markup=ticket_details_keyboard(ticket),
    )
    await state.clear()
    await message.answer("Ответ отправлен клиенту.")


@router.callback_query(F.data.startswith("op_close:"))
async def close_ticket(
    callback: CallbackQuery,
    bot: Bot,
    current_user: User,
    ticket_service: TicketService,
) -> None:
    if current_user.role not in {UserRole.OPERATOR, UserRole.ADMIN}:
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    ticket_id = callback.data.split(":", 1)[1]
    ticket = await ticket_service.close_ticket(ticket_id)
    if ticket is None:
        await callback.answer("Тикет не найден", show_alert=True)
        return

    await ticket_service.add_message(ticket.id, SenderType.SYSTEM, "Тикет закрыт оператором.")
    await _safe_send(
        bot,
        ticket.user_id,
        f"Тикет #{ticket.id[:8]} закрыт. Оцените поддержку:",
        reply_markup=rating_keyboard(ticket.id),
    )
    await callback.message.answer(f"Тикет #{ticket.id[:8]} закрыт.")
    await callback.answer()


@router.message(Command("stats"))
async def stats(message: TgMessage, is_admin: bool, repository: IStorage) -> None:
    if not is_admin:
        await message.answer("Команда доступна только администратору.")
        return

    users = await repository.list_users()
    tickets = await repository.list_tickets()
    orders = await repository.list_orders()
    feedback = await repository.list_feedback()
    closed = [ticket for ticket in tickets if ticket.status == TicketStatus.CLOSED]
    active = [ticket for ticket in tickets if ticket.status != TicketStatus.CLOSED]
    avg_rating = (
        sum(item.rating for item in feedback) / len(feedback)
        if feedback
        else 0
    )

    await message.answer(
        "Статистика:\n"
        f"Пользователи: {len(users)}\n"
        f"Тикеты всего: {len(tickets)}\n"
        f"Активные тикеты: {len(active)}\n"
        f"Закрытые тикеты: {len(closed)}\n"
        f"Заказы: {len(orders)}\n"
        f"Средняя оценка: {avg_rating:.2f}"
    )


@router.message(Command("add_faq"))
async def add_faq_start(message: TgMessage, state: FSMContext, is_admin: bool) -> None:
    if not is_admin:
        await message.answer("Команда доступна только администратору.")
        return

    await state.set_state(AddFAQStates.question)
    await message.answer("Введите вопрос FAQ.")


@router.message(AddFAQStates.question)
async def add_faq_question(message: TgMessage, state: FSMContext) -> None:
    await state.update_data(question=message.text or "")
    await state.set_state(AddFAQStates.answer)
    await message.answer("Введите ответ.")


@router.message(AddFAQStates.answer)
async def add_faq_answer(message: TgMessage, state: FSMContext) -> None:
    await state.update_data(answer=message.text or "")
    await state.set_state(AddFAQStates.category)
    await message.answer("Введите категорию.")


@router.message(AddFAQStates.category)
async def add_faq_category(message: TgMessage, state: FSMContext) -> None:
    await state.update_data(category=message.text or "")
    await state.set_state(AddFAQStates.keywords)
    await message.answer("Введите ключевые слова через запятую.")


@router.message(AddFAQStates.keywords)
async def add_faq_keywords(
    message: TgMessage,
    state: FSMContext,
    faq_service: FAQService,
) -> None:
    data = await state.get_data()
    keywords = [item.strip() for item in (message.text or "").split(",")]
    faq = await faq_service.add_faq(
        question=data["question"],
        answer=data["answer"],
        category=data["category"],
        keywords=keywords,
    )
    await state.clear()
    await message.answer(f"FAQ добавлен: {faq.id}")


@router.message(Command("edit_faq"))
async def edit_faq_start(
    message: TgMessage,
    command: CommandObject,
    state: FSMContext,
    is_admin: bool,
    faq_service: FAQService,
) -> None:
    if not is_admin:
        await message.answer("Команда доступна только администратору.")
        return

    faq_id = (command.args or "").strip()
    if not faq_id:
        await message.answer("Укажите id: /edit_faq faq_delivery")
        return

    faq = faq_service.get(faq_id)
    if faq is None:
        await message.answer("FAQ с таким id не найден.")
        return

    await state.update_data(faq_id=faq_id)
    await state.set_state(EditFAQStates.answer)
    await message.answer(f"Текущий ответ:\n{faq.answer}\n\nВведите новый ответ.")


@router.message(EditFAQStates.answer)
async def edit_faq_answer(
    message: TgMessage,
    state: FSMContext,
    faq_service: FAQService,
) -> None:
    data = await state.get_data()
    updated = await faq_service.update_faq(data["faq_id"], answer=message.text or "")
    await state.clear()
    if updated is None:
        await message.answer("FAQ не найден.")
        return
    await message.answer("FAQ обновлён.")


async def _safe_send(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    try:
        await bot.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
    except TelegramAPIError:
        return
