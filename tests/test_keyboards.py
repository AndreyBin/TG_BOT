from support_bot.bot.keyboards.reply import main_menu_keyboard
from support_bot.domain.enums import UserRole


def _button_texts(role: UserRole) -> list[str]:
    keyboard = main_menu_keyboard(role)
    return [
        button.text
        for row in keyboard.keyboard
        for button in row
    ]


def test_guest_menu_contains_guest_actions_only() -> None:
    texts = _button_texts(UserRole.GUEST)

    assert "FAQ" in texts
    assert "Создать тикет" in texts
    assert "Статус заказа" not in texts
    assert "Мои тикеты" not in texts


def test_operator_menu_contains_operator_panel() -> None:
    texts = _button_texts(UserRole.OPERATOR)

    assert "Статус заказа" in texts
    assert "Мои тикеты" in texts
    assert "Панель оператора" in texts
