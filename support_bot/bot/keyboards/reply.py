from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from support_bot.domain.enums import UserRole


def main_menu_keyboard(role: UserRole) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text="FAQ"), KeyboardButton(text="Создать тикет")],
    ]

    if role in {UserRole.CLIENT, UserRole.OPERATOR, UserRole.ADMIN}:
        rows.append([KeyboardButton(text="Статус заказа"), KeyboardButton(text="Мои тикеты")])

    if role in {UserRole.OPERATOR, UserRole.ADMIN}:
        rows.append([KeyboardButton(text="Панель оператора")])

    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        input_field_placeholder="Выберите действие",
    )
