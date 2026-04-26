from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message as TgMessage

from support_bot.bot.handlers.tickets import TicketStates
from support_bot.bot.keyboards.inline import (
    faq_categories_keyboard,
    faq_feedback_keyboard,
    faq_items_keyboard,
)
from support_bot.services.faq_service import FAQService

router = Router(name="faq")


@router.message(Command("faq"))
@router.message(F.text == "FAQ")
async def show_faq_categories(message: TgMessage, faq_service: FAQService) -> None:
    categories = faq_service.categories()
    if not categories:
        await faq_service.load_cache()
        categories = faq_service.categories()

    if not categories:
        await message.answer("FAQ пока пуст.")
        return

    await message.answer("Выберите категорию:", reply_markup=faq_categories_keyboard(categories))


@router.message(Command("search_faq"))
async def search_faq(message: TgMessage, faq_service: FAQService) -> None:
    query = (message.text or "").replace("/search_faq", "", 1).strip()
    if not query:
        await message.answer("Напишите запрос после команды: /search_faq доставка")
        return

    results = faq_service.search(query)
    if not results:
        await message.answer("Ничего не нашлось. Можно создать тикет.")
        return

    await message.answer("Нашёл похожие вопросы:", reply_markup=faq_items_keyboard(results[:5]))


@router.callback_query(F.data.startswith("faq_cat:"))
async def choose_faq_category(callback: CallbackQuery, faq_service: FAQService) -> None:
    category = callback.data.split(":", 1)[1]
    items = faq_service.by_category(category)
    if not items:
        await callback.answer("В этой категории пока пусто", show_alert=True)
        return

    if len(items) == 1:
        if not await _send_faq_answer(callback, items[0].id, faq_service):
            return
    else:
        await callback.message.answer("Выберите вопрос:", reply_markup=faq_items_keyboard(items))
    await callback.answer()


@router.callback_query(F.data.startswith("faq_item:"))
async def choose_faq_item(callback: CallbackQuery, faq_service: FAQService) -> None:
    faq_id = callback.data.split(":", 1)[1]
    if not await _send_faq_answer(callback, faq_id, faq_service):
        return
    await callback.answer()


@router.callback_query(F.data.startswith("faq_ok:"))
async def faq_helped(callback: CallbackQuery) -> None:
    await callback.message.answer("Отлично, рад помочь.")
    await callback.answer()


@router.callback_query(F.data.startswith("faq_op:"))
async def faq_need_operator(
    callback: CallbackQuery,
    state: FSMContext,
    faq_service: FAQService,
) -> None:
    faq_id = callback.data.split(":", 1)[1]
    faq = faq_service.get(faq_id)
    topic = faq.category if faq is not None else "FAQ"
    await state.update_data(topic=topic)
    await state.set_state(TicketStates.description)
    await callback.message.answer("Опишите, что осталось непонятным. Я создам тикет для оператора.")
    await callback.answer()


async def _send_faq_answer(
    callback: CallbackQuery,
    faq_id: str,
    faq_service: FAQService,
) -> bool:
    faq = faq_service.get(faq_id)
    if faq is None:
        await callback.answer("FAQ не найден", show_alert=True)
        return False

    await callback.message.answer(
        f"{faq.question}\n\n{faq.answer}",
        reply_markup=faq_feedback_keyboard(faq.id),
    )
    return True
