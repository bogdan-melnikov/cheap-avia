from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.keyboards import main_menu, back_menu
from bot.states import BuyFlow
from bot.texts import GREETING, CANCELLED, ASK_DESTINATION

router = Router()

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(GREETING, reply_markup=main_menu())

@router.message(Command("cancel"))
@router.message(F.text == "❌ Отмена")
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(CANCELLED, reply_markup=main_menu())

@router.message(F.text == "✈️ Найти билет")
async def start_search(message: Message, state: FSMContext) -> None:
    await state.set_state(BuyFlow.waiting_destination)
    await message.answer(ASK_DESTINATION, reply_markup=back_menu())
