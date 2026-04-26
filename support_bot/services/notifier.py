from __future__ import annotations

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from support_bot.domain.enums import UserRole
from support_bot.domain.models import Ticket
from support_bot.storage.interface import IStorage


class Notifier:
    def __init__(
        self,
        bot: Bot | None,
        storage: IStorage,
        admin_ids: set[int] | None = None,
    ) -> None:
        self.bot = bot
        self.storage = storage
        self.admin_ids = admin_ids or set()

    async def notify_operator(self, ticket: Ticket) -> None:
        recipients = await self._operator_recipients()
        text = (
            f"Новый тикет #{ticket.id[:8]}\n"
            f"Тема: {ticket.topic}\n"
            f"Приоритет: {ticket.priority}"
        )
        await self._broadcast(recipients, text)

    async def notify_user(self, ticket: Ticket) -> None:
        text = f"Статус тикета #{ticket.id[:8]} изменён: {ticket.status.value}"
        await self._safe_send(ticket.user_id, text)

    async def notify_admin(self, text: str) -> None:
        await self._broadcast(self.admin_ids, text)

    async def _operator_recipients(self) -> set[int]:
        users = await self.storage.list_users()
        operator_ids = {
            user.telegram_id
            for user in users
            if user.role in {UserRole.OPERATOR, UserRole.ADMIN}
        }
        return operator_ids | self.admin_ids

    async def _broadcast(self, recipients: set[int], text: str) -> None:
        for chat_id in recipients:
            await self._safe_send(chat_id, text)

    async def _safe_send(self, chat_id: int, text: str) -> None:
        if self.bot is None:
            return

        try:
            await self.bot.send_message(chat_id=chat_id, text=text)
        except TelegramAPIError:
            return
