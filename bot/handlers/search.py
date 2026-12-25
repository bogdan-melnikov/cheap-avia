import html
import logging
from datetime import date, datetime
from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.states import BuyFlow
from bot.texts import (
    ASK_DESTINATION,
    ASK_ORIGIN,
    ASK_DATE,
    CITY_NOT_FOUND,
    SAME_CITY,
    DATE_INVALID,
    DATE_PAST,
    DB_ERROR,
    NO_DATA,
    CANCELLED,
)
from bot.keyboards import back_menu, main_menu
from bot.utils import get_iata_code
from analytics.predictor import get_best_buy_date

logger = logging.getLogger(__name__)
router = Router()

_FORMATS = ("%d.%m.%y", "%d.%m.%Y")


def _parse_date(text: str) -> date | None:
    text = (text or "").strip()
    for fmt in _FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


# --- Шаг 1: Ждем город прибытия ---
@router.message(BuyFlow.waiting_destination, F.text)
async def process_destination(message: Message, state: FSMContext) -> None:
    if message.text == "⬅️ Назад":
        await state.clear()
        await message.answer(CANCELLED, reply_markup=main_menu())
        return

    code = get_iata_code(message.text)
    if not code:
        await message.answer(CITY_NOT_FOUND)
        return

    await state.update_data(destination=code, dest_name=message.text)
    await state.set_state(BuyFlow.waiting_origin)
    await message.answer(ASK_ORIGIN, reply_markup=back_menu())


# --- Шаг 2: Ждем город отправления ---
@router.message(BuyFlow.waiting_origin, F.text)
async def process_origin(message: Message, state: FSMContext) -> None:
    if message.text == "⬅️ Назад":
        await state.set_state(BuyFlow.waiting_destination)
        await message.answer(ASK_DESTINATION, reply_markup=back_menu())
        return

    code = get_iata_code(message.text)
    if not code:
        await message.answer(CITY_NOT_FOUND)
        return

    data = await state.get_data()
    if code == data.get("destination"):
        await message.answer(SAME_CITY)
        return

    await state.update_data(origin=code, origin_name=message.text)
    await state.set_state(BuyFlow.waiting_date)
    await message.answer(ASK_DATE, reply_markup=back_menu())


# --- Шаг 3: Ждем дату и выдаем результат ---
@router.message(BuyFlow.waiting_date, F.text)
async def process_date(message: Message, state: FSMContext) -> None:
    if message.text == "⬅️ Назад":
        await state.set_state(BuyFlow.waiting_origin)
        await message.answer(ASK_ORIGIN, reply_markup=back_menu())
        return

    d = _parse_date(message.text)
    if d is None:
        await message.answer(DATE_INVALID)
        return
    if d < date.today():
        await message.answer(DATE_PAST)
        return

    data = await state.get_data()
    origin, destination = data["origin"], data["destination"]
    origin_name = html.escape(data["origin_name"])
    dest_name = html.escape(data["dest_name"])

    try:
        rec = await get_best_buy_date(origin, destination, d)
    except Exception:
        logger.exception("Error while fetching buy recommendation for %s -> %s", origin, destination)
        await state.clear()
        await message.answer(DB_ERROR, reply_markup=main_menu())
        return

    await state.clear()

    if rec is None:
        await message.answer(
            NO_DATA.format(
                origin=origin_name,
                destination=dest_name,
                date=d.strftime("%d.%m.%y"),
            ),
            reply_markup=main_menu(),
        )
        return

    if rec.buy_now:
        await message.answer(
            f"✈️ <b>{origin_name} → {dest_name}</b>, вылет {d:%d.%m.%y}\n\n"
            f"⚡ Оптимальная дата покупки уже прошла — лучше покупать <b>сегодня ({rec.buy_date:%d.%m.%Y})</b>, как можно скорее!\n"
            f"⏳ До вылета осталось {rec.days_before} дн.\n"
            f"💰 Исторический ориентир цены: ~{rec.expected_price} ₽",
            reply_markup=main_menu(),
        )
        return

    await message.answer(
        f"✈️ <b>{origin_name} → {dest_name}</b>, вылет {d:%d.%m.%y}\n\n"
        f"🛒 Лучше покупать: <b>{rec.buy_date:%d.%m.%Y}</b>\n"
        f"⏳ Примерно за {rec.days_before} дн. до вылета\n"
        f"💰 Ожидаемая цена: ~{rec.expected_price} ₽",
        reply_markup=main_menu(),
    )
