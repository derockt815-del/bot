import asyncio
import logging
import os
import random
from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

# --- НАСТРОЙКИ ---
TOKEN = os.getenv("BOT_TOKEN")
WEBHOOK_URL = os.getenv("RENDER_EXTERNAL_URL")
PORT = int(os.getenv("PORT", 10000))

router = Router()
user_data = {}
TIPS = [
    "☕ Не покупай кофе с собой — сэкономишь 200 ₽ в день.",
    "📱 Проверь подписки на телефоне, может, что-то лишнее.",
    "🛒 Ходи в магазин только со списком и сытым.",
    "🍲 Готовь сразу на 2 дня — это экономит и время, и деньги.",
    "🚶‍♂️ Пройди одну остановку пешком — сэкономишь на проезде."
]

class BudgetForm(StatesGroup):
    income = State()
    waiting_for_amount = State()
    waiting_for_category = State()

# --- КОМАНДЫ ---
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.set_state(BudgetForm.income)
    await message.answer("Привет! Введи свой доход в месяц (например: 30000):")

@router.message(BudgetForm.income)
async def process_income(message: Message, state: FSMContext):
    try:
        income = int(message.text.replace(" ", "").replace("₽", ""))
    except ValueError:
        return await message.answer("Ошибка! Введи только число.")
    await state.update_data(income=income)
    await state.set_state(None)
    await message.answer("Бюджет рассчитан! Выбери действие:", reply_markup=menu_kb())

def menu_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="📊 Записать трату", callback_data="add_expense")
    kb.button(text="📈 Мой отчет", callback_data="show_report")
    kb.button(text="💡 Совет дня", callback_data="daily_tip")
    kb.adjust(1)
    return kb.as_markup()

@router.callback_query(F.data == "add_expense")
async def add_expense_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(BudgetForm.waiting_for_amount)
    await call.message.answer("Введи сумму траты (только цифры):")
    await call.answer()

@router.message(BudgetForm.waiting_for_amount)
async def process_amount(message: Message, state: FSMContext):
    try:
        amount = int(message.text.replace(" ", "").replace("₽", ""))
    except ValueError:
        return await message.answer("Ошибка! Введи только число.")
    await state.update_data(current_amount=amount)
    await state.set_state(BudgetForm.waiting_for_category)
    kb = InlineKeyboardBuilder()
    kb.button(text="🍔 Еда", callback_data="cat_Еда")
    kb.button(text="🚌 Проезд", callback_data="cat_Проезд")
    await message.answer(f"Сумма {amount} ₽. Выбери категорию:", reply_markup=kb.as_markup())

@router.callback_query(F.data.startswith("cat_"))
async def process_category(call: CallbackQuery, state: FSMContext):
    category = call.data.split("_")[1]
    data = await state.get_data()
    amount = data.get("current_amount")
    user_id = call.from_user.id
    if user_id not in user_data:
        user_data[user_id] = {"expenses": []}
    user_data[user_id]["expenses"].append({"amount": amount, "category": category})
    total = sum(item["amount"] for item in user_data[user_id]["expenses"])
    await call.message.answer(f"✅ Трата {amount} ₽ на «{category}» записана!\nВсего: {total} ₽")
    await state.clear()
    await call.answer()

@router.callback_query(F.data == "show_report")
async def show_report(call: CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_data or not user_data[user_id]["expenses"]:
        return await call.message.answer("Пока нет записанных трат.")
    expenses = user_data[user_id]["expenses"]
    total = sum(item["amount"] for item in expenses)
    await call.message.answer(f"📈 Всего потрачено: {total} ₽")
    await call.answer()

@router.callback_query(F.data == "daily_tip")
async def daily_tip(call: CallbackQuery):
    tip = random.choice(TIPS)
    await call.message.answer(f"💡 Совет дня:\n\n{tip}")
    await call.answer()

# --- ЗАПУСК ---
async def on_startup(bot: Bot):
    if WEBHOOK_URL:
        await bot.set_webhook(f"{WEBHOOK_URL}/webhook", drop_pending_updates=True)
        logging.info(f"Webhook установлен на {WEBHOOK_URL}/webhook")

async def main():
    logging.basicConfig(level=logging.INFO)
    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    dp.startup.register(on_startup)

    if WEBHOOK_URL:
        # Работа на Render
        app = web.Application()
        webhook_requests_handler = SimpleRequestHandler(dispatcher=dp, bot=bot)
        webhook_requests_handler.register(app, path="/webhook")
        setup_application(app, dp, bot=bot)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", PORT)
        await site.start()
        logging.info(f"Сервер запущен на порту {PORT}")
        await asyncio.Event().wait()
    else:
        # Работа на компьютере
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
