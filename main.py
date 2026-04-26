from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from support_bot.bot.handlers import faq, operator, orders, tickets
from support_bot.bot.middlewares.role_check import UserContextMiddleware
from support_bot.config import load_config
from support_bot.services.faq_service import FAQService
from support_bot.services.notifier import Notifier
from support_bot.services.ticket_service import TicketService
from support_bot.storage.json_storage import JSONStorage


async def build_dispatcher(bot: Bot) -> Dispatcher:
    config = load_config()
    repository = JSONStorage()
    notifier = Notifier(bot=bot, storage=repository, admin_ids=config.admin_ids)
    ticket_service = TicketService(storage=repository, notifier=notifier)
    faq_service = FAQService(storage=repository)
    await faq_service.load_cache()

    dp = Dispatcher(storage=MemoryStorage())
    dp["repository"] = repository
    dp["notifier"] = notifier
    dp["ticket_service"] = ticket_service
    dp["faq_service"] = faq_service

    user_context = UserContextMiddleware(repository, config.admin_ids)
    dp.message.middleware(user_context)
    dp.callback_query.middleware(user_context)

    dp.include_router(orders.router)
    dp.include_router(tickets.router)
    dp.include_router(operator.router)
    dp.include_router(faq.router)
    return dp


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    config = load_config()
    bot = Bot(token=config.bot_token)
    dp = await build_dispatcher(bot)
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
