from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message as TgMessage

from support_bot.bot.keyboards.inline import create_ticket_keyboard
from support_bot.domain.enums import UserRole
from support_bot.domain.models import User
from support_bot.storage.interface import IStorage

router = Router(name="orders")

ORDER_NUMBER_RE = re.compile(r"^[A-Za-z0-9]{10,15}$")


class OrderStates(StatesGroup):
    waiting_number = State()


@router.message(Command("order"))
@router.message(F.text == "Статус заказа")
async def ask_order_number(
    message: TgMessage,
    state: FSMContext,
    current_user: User,
) -> None:
    if current_user.role == UserRole.GUEST:
        await message.answer("Статус заказа доступен клиентам. Создайте тикет, если нужна помощь.")
        return

    await state.set_state(OrderStates.waiting_number)
    await state.update_data(attempts=0)
    await message.answer("Введите номер заказа: 10-15 букв или цифр.")


@router.message(OrderStates.waiting_number)
async def check_order_number(
    message: TgMessage,
    state: FSMContext,
    repository: IStorage,
) -> None:
    order_number = (message.text or "").strip()
    data = await state.get_data()
    attempts = int(data.get("attempts", 0)) + 1

    if not ORDER_NUMBER_RE.fullmatch(order_number):
        await state.update_data(attempts=attempts)
        if attempts >= 3:
            await state.clear()
            await message.answer(
                "Номер заказа должен содержать 10-15 букв или цифр. Создадим тикет?",
                reply_markup=create_ticket_keyboard("order"),
            )
            return

        await message.answer(f"Формат неверный. Осталось попыток: {3 - attempts}.")
        return

    order = await repository.get_order_by_number(order_number)
    await state.clear()

    if order is None:
        await message.answer(
            "Заказ не найден. Можно создать тикет, оператор проверит вручную.",
            reply_markup=create_ticket_keyboard("order"),
        )
        return

    await message.answer(
        "Заказ найден:\n"
        f"Номер: {order.order_number}\n"
        f"Статус: {order.status.value}\n"
        f"Сумма: {order.total_amount:.2f}\n"
        f"Обновлён: {order.updated_at:%Y-%m-%d %H:%M}"
    )
