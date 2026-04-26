from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TelegramUser

from support_bot.domain.enums import UserRole
from support_bot.domain.models import User
from support_bot.storage.interface import IStorage


class UserContextMiddleware(BaseMiddleware):
    def __init__(self, storage: IStorage, admin_ids: set[int]) -> None:
        self.storage = storage
        self.admin_ids = admin_ids

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        telegram_user: TelegramUser | None = data.get("event_from_user")
        if telegram_user is None:
            return await handler(event, data)

        user = await self.storage.get_user(telegram_user.id)
        if user is None:
            user = User(
                telegram_id=telegram_user.id,
                username=telegram_user.username,
                full_name=telegram_user.full_name,
                phone=None,
                role=UserRole.ADMIN if telegram_user.id in self.admin_ids else UserRole.GUEST,
            )
        else:
            user.username = telegram_user.username
            user.full_name = telegram_user.full_name
            if telegram_user.id in self.admin_ids:
                user.role = UserRole.ADMIN

        await self.storage.save_user(user)
        data["current_user"] = user
        data["user_role"] = user.role
        data["is_admin"] = user.telegram_id in self.admin_ids
        return await handler(event, data)


class RoleCheckMiddleware(BaseMiddleware):
    def __init__(self, allowed_roles: set[UserRole]) -> None:
        self.allowed_roles = allowed_roles

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user: User | None = data.get("current_user")
        if user is None or user.role not in self.allowed_roles:
            return None
        return await handler(event, data)
