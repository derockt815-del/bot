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
user_expenses = {}

TIPS = [
    "☕ Не покупай кофе с собой — сэкономишь 200 ₽ в день.",
    "📱 Проверь подписки на телефоне, может, что-то лишнее.",
    "🛒 Ходи в магазин только со списком и сытым.",
    "🍲 Готовь сразу на 2 дня — это экономит и время, и деньги.",
    "🚶‍♂️ Пройди одну остановку пешком — сэкономишь на проезде.",
    "🥪 Бери обед с собой в контейнере, а не покупай в столовой.",
    "🧴 Покупай бытовую химию на распродажах большими упаковками.",
    "💧 Пей воду из фильтра, а не покупай бутылочную.",
    "📺 Откажись от платной подписки на кино, если есть бесплатные.",
    "🎁 Перед покупкой подожди 24 часа — часто желание проходит."
]

SHOPPING_LIST = (
    "📋 Список покупок на неделю:\n\n"
    "Гречка 1 кг — 120 ₽\n"
    "Рис 1 кг — 110 ₽\n"
    "Макароны 900 г — 90 ₽\n"
    "Овсяные хлопья 500 г — 70 ₽\n"
    "Картофель 2 кг — 120 ₽\n"
    "Морковь и лук по 0,5 кг — 70 ₽\n"
    "Курица (бёдра) 1 кг — 380 ₽\n"
    "Яйца 10 шт. — 120 ₽\n"
    "Молоко 2 л — 150 ₽\n"
    "Кефир или творог — 100 ₽\n"
    "Хлеб 2 шт. — 110 ₽\n"
    "Овощи около 1,5 кг — 200 ₽\n"
    "Фрукты 1 кг — 130 ₽\n"
    "Масло, соль, специи, чай — 100 ₽\n\n"
    "Итого: 1 870 ₽\n"
    "С запасом на рост цен: 2 000 ₽"
)

BLACKLIST = (
    "🚫 Чёрный список трат:\n\n"
    "• Доставка еды и кафе — только из денег «желаемого»\n"
    "• Подписки и автосписания — раз в месяц проверять и отключать\n"
    "• Спонтанные покупки — правило 24 часов\n"
    "• Маркетплейсы и скидки — только то, что нужно и записано заранее\n"
    "• Такси и самокаты — только в крайнем случае\n\n"
    "Если деньги кончаются раньше срока:\n"
    "1. Проверь чёрный список\n"
    "2. Убери «желаемое» до конца недели\n"
    "3. Перейди на простое меню: крупы, яйца, овощи\n"
    "4. Только потом бери резерв"
)

class BudgetForm(StatesGroup):
    income = State()
    rent = State()
    utilities = State()
    transport = State()
    waiting_for_amount = State()
    waiting_for_category = State()

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.set_state(BudgetForm.income)
    await message.answer(
        "Привет! 👋 Я помогу разобраться с деньгами на новом месте.\n\n"
        "Задам несколько простых вопросов, а потом посчитаю бюджет по правилу 80/10/10:\n"
        "• 80% — обязательные траты 🏠\n"
        "• 10% — желаемое 🎁\n"
        "• 10% — резерв 💰\n\n"
        "Сколько денег ты получаешь в месяц? (напиши числом, например: 30000)"
    )

@router.message(BudgetForm.income)
async def process_income(message: Message, state: FSMContext):
    try:
        income = int(message.text.replace(" ", "").replace("₽", ""))
    except ValueError:
        return await message.answer("Ошибка! Введи только число, например: 30000")
    await state.update_data(income=income)
    await state.set_state(BudgetForm.rent)
    await message.answer("Сколько уходит на аренду жилья в месяц?")

@router.message(BudgetForm.rent)
async def process_rent(message: Message, state: FSMContext):
    try:
        rent = int(message.text.replace(" ", "").replace("₽", ""))
    except ValueError:
        return await message.answer("Ошибка! Введи только число.")
    await state.update_data(rent=rent)
    await state.set_state(BudgetForm.utilities)
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Да, входят", callback_data="util_yes")
    kb.button(text="❌ Нет, отдельно", callback_data="util_no")
    kb.adjust(2)
    await message.answer(
        "Входят ли коммунальные услуги и интернет в аренду?",
        reply_markup=kb.as_markup()
    )

@router.callback_query(F.data == "util_yes")
async def process_util_yes(call: CallbackQuery, state: FSMContext):
    await state.update_data(utilities=0)
    await state.set_state(BudgetForm.transport)
    await call.message.answer("Сколько тратишь на проезд в месяц? (например: 2200)")
    await call.answer()

@router.callback_query(F.data == "util_no")
async def process_util_no(call: CallbackQuery, state: FSMContext):
    await call.message.answer("Сколько уходит на коммуналку и интернет в месяц?")
    await call.answer()

@router.message(BudgetForm.utilities)
async def process_utilities(message: Message, state: FSMContext):
    try:
        utilities = int(message.text.replace(" ", "").replace("₽", ""))
    except ValueError:
        return await message.answer("Ошибка! Введи только число.")
    await state.update_data(utilities=utilities)
    await state.set_state(BudgetForm.transport)
    await message.answer("Сколько тратишь на проезд в месяц? (например: 2200)")

@router.message(BudgetForm.transport)
async def process_transport(message: Message, state: FSMContext):
    try:
        transport = int(message.text.replace(" ", "").replace("₽", ""))
    except ValueError:
        return await message.answer("Ошибка! Введи только число.")
    await state.update_data(transport=transport)
    data = await state.get_data()
    income = data.get("income", 0)
    rent = data.get("rent", 0)
    utilities = data.get("utilities", 0)
    transport = data.get("transport", 0)

    obligatory = int(income * 0.8)
    desired = int(income * 0.1)
    reserve = int(income * 0.1)
    weekly = max(0, (income - rent - utilities - reserve - transport) // 4)

    kb = InlineKeyboardBuilder()
    kb.button(text="📋 Список покупок", callback_data="shopping")
    kb.button(text="🚫 Чёрный список", callback_data="blacklist")
    kb.button(text="📊 Записать трату", callback_data="add_expense")
    kb.button(text="📈 Мой отчет", callback_data="show_report")
    kb.button(text="💡 Совет дня", callback_data="daily_tip")
    kb.button(text="🆘 Деньги кончаются", callback_data="emergency")
    kb.button(text="🔄 Пересчитать бюджет", callback_data="recalc")
    kb.adjust(1)

    await state.set_state(None)
    await message.answer(
        f"📊 Твой бюджет на месяц:\n\n"
        f"Доход: {income} ₽\n"
        f"Аренда: {rent} ₽\n"
        f"Коммуналка/интернет: {utilities} ₽\n"
        f"Проезд: {transport} ₽\n\n"
        f"Обязательные (80%): {obligatory} ₽\n"
        f"Желаемое (10%): {desired} ₽\n"
        f"Резерв (10%): {reserve} ₽\n\n"
        f"Недельный лимит: {weekly} ₽\n\n"
        f"Выбери действие:",
        reply_markup=kb.as_markup()
    )

@router.callback_query(F.data == "shopping")
async def cb_shopping(call: CallbackQuery):
    await call.message.answer(SHOPPING_LIST)
    await call.answer()

@router.callback_query(F.data == "blacklist")
async def cb_blacklist(call: CallbackQuery):
    await call.message.answer(BLACKLIST)
    await call.answer()

@router.callback_query(F.data == "emergency")
async def cb_emergency(call: CallbackQuery):
    await call.message.answer(
        "🆘 Если деньги кончаются раньше срока:\n\n"
        "1. Посмотри, на что ушли деньги. Проверь чёрный список.\n"
        "2. Убери «желаемое» до конца недели.\n"
        "3. Перейди на простое меню: крупы, яйца, овощи.\n"
        "4. Только после этого используй резерв и запиши, сколько взял."
    )
    await call.answer()

@router.callback_query(F.data == "recalc")
async def cb_recalc(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(BudgetForm.income)
    await call.message.answer("Начнём заново! Сколько денег ты получаешь в месяц?")
    await call.answer()

@router.callback_query(F.data == "add_expense")
async def add_expense_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(BudgetForm.waiting_for_amount)
    await call.message.answer("Введи сумму траты (только цифры, например: 500):")
    await call.answer()

@router.message(BudgetForm.waiting_for_amount)
async def process_amount(message: Message, state: FSMContext):
    try:
        amount = int(message.text.replace(" ", "").replace("₽", ""))
    except ValueError:
        return await message.answer("Ошибка! Введи только число, например: 500")
    await state.update_data(current_amount=amount)
    await state.set_state(BudgetForm.waiting_for_category)
    kb = InlineKeyboardBuilder()
    kb.button(text="🍔 Еда", callback_data="cat_Еда")
    kb.button(text="🚌 Проезд", callback_data="cat_Проезд")
    kb.button(text="🎮 Развлечения", callback_data="cat_Развлечения")
    kb.button(text="🧴 Быт", callback_data="cat_Быт")
    kb.adjust(2)
    await message.answer(f"Сумма {amount} ₽. Выбери категорию:", reply_markup=kb.as_markup())

@router.callback_query(F.data.startswith("cat_"))
async def process_category(call: CallbackQuery, state: FSMContext):
    category = call.data.split("_")[1]
    data = await state.get_data()
    amount = data.get("current_amount")
    user_id = call.from_user.id
    if user_id not in user_expenses:
        user_expenses[user_id] = []
    user_expenses[user_id].append({"amount": amount, "category": category})
    total = sum(item["amount"] for item in user_expenses[user_id])
    await call.message.answer(
        f"✅ Трата {amount} ₽ на «{category}» записана!\nВсего потрачено: {total} ₽"
    )
    await state.clear()
    await call.answer()

@router.callback_query(F.data == "show_report")
async def show_report(call: CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_expenses or not user_expenses[user_id]:
        await call.message.answer("Пока нет записанных трат. Нажми «📊 Записать трату».")
        await call.answer()
        return
    expenses = user_expenses[user_id]
    total = sum(item["amount"] for item in expenses)
    categories = {}
    for item in expenses:
        cat = item["category"]
        categories[cat] = categories.get(cat, 0) + item["amount"]
    report = "📈 Твой отчет по тратам:\n\n"
    for cat, amount in categories.items():
        report += f"• {cat}: {amount} ₽\n"
    report += f"\n💰 Всего потрачено: {total} ₽"
    await call.message.answer(report)
    await call.answer()

@router.callback_query(F.data == "daily_tip")
async def daily_tip(call: CallbackQuery):
    tip = random.choice(TIPS)
    await call.message.answer(f"💡 Совет дня:\n\n{tip}")
    await call.answer()

@router.message()
async def fallback(message: Message):
    await message.answer(
        "Я пока умею только считать бюджет 😊\nНажми /start, и начнём!"
    )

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
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())