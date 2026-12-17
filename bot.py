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
user_expenses = {}

# --- 30 СОВЕТОВ ДНЯ ---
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
    "🎁 Перед покупкой подожди 24 часа — часто желание проходит.",
    "🍳 Готовь яичницу или омлет на завтрак — дешевле кафе.",
    "🥦 Замороженные овощи часто дешевле свежих и не портятся.",
    "🍞 Хлеб бери в нарезке только если съешь за 2 дня.",
    "🚌 Купи проездной, если ездишь больше 20 раз в месяц.",
    "📚 Пользуйся библиотекой вместо покупки книг.",
    "👕 Смотри скидки на одежду в конце сезона.",
    "💊 Не покупай БАДы без назначения врача.",
    "🎮 Играй в бесплатные игры или по скидкам.",
    "🐾 Корм для животных покупай большими упаковками.",
    "💳 Не бери кредитку, если не уверен, что вернёшь в срок.",
    "🧹 Убирайся дома сам — клининг дорого.",
    "🍕 Пицца на заказ дороже домашней в 2–3 раза.",
    "🎧 Музыка и фильмы — есть бесплатные приложения.",
    "🚬 Отказ от сигарет экономит до 3 000 ₽ в месяц.",
    "🍫 Сладкое бери по акции, но не больше одной штуки.",
    "🧃 Соки замени на воду или чай — дешевле и полезнее.",
    "📦 Покупки на маркетплейсах — только по списку.",
    "🎓 Студенческие скидки есть во многих сервисах.",
    "🧺 Стирай при 30°C — экономишь электричество.",
    "💰 Откладывай 10% сразу в день получения денег."
]

# --- 3 ВАРИАНТА СПИСКА ПОКУПОК ---
SHOPPING_LISTS = {
    "econom": (
        "📋 Экономный закуп на неделю:\n\n"
        "Гречка 1 кг — 120 ₽\n"
        "Рис 1 кг — 110 ₽\n"
        "Макароны 900 г — 90 ₽\n"
        "Овсяные хлопья 500 г — 70 ₽\n"
        "Картофель 2 кг — 120 ₽\n"
        "Морковь и лук по 0,5 кг — 70 ₽\n"
        "Яйца 10 шт. — 120 ₽\n"
        "Хлеб 2 шт. — 110 ₽\n"
        "Капуста 1 кг — 60 ₽\n"
        "Масло, соль, чай — 100 ₽\n\n"
        "Итого: ~970 ₽\n"
        "Подходит, если денег совсем мало."
    ),
    "balanced": (
        "📋 Сбалансированный закуп на неделю:\n\n"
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
    ),
    "plus": (
        "📋 Закуп с запасом на неделю:\n\n"
        "Гречка 1 кг — 120 ₽\n"
        "Рис 1 кг — 110 ₽\n"
        "Макароны 1 кг — 100 ₽\n"
        "Овсяные хлопья 1 кг — 130 ₽\n"
        "Картофель 3 кг — 180 ₽\n"
        "Морковь и лук по 1 кг — 140 ₽\n"
        "Курица (бёдра) 2 кг — 760 ₽\n"
        "Фарш 500 г — 350 ₽\n"
        "Яйца 20 шт. — 240 ₽\n"
        "Молоко 3 л — 220 ₽\n"
        "Кефир/творог 2 шт. — 200 ₽\n"
        "Хлеб 3 шт. — 165 ₽\n"
        "Овощи 2 кг — 280 ₽\n"
        "Фрукты 2 кг — 260 ₽\n"
        "Масло, соль, специи, чай — 150 ₽\n"
        "Заморозка (овощи, пельмени) — 400 ₽\n\n"
        "Итого: ~3 800 ₽\n"
        "Хватит на 1,5–2 недели."
    )
}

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

CATEGORIES = [
    ("🍔 Еда", "cat_Еда"),
    ("🚌 Проезд", "cat_Проезд"),
    ("🏠 Жильё", "cat_Жильё"),
    ("📱 Связь", "cat_Связь"),
    ("🧴 Быт", "cat_Быт"),
    ("🎮 Развлечения", "cat_Развлечения"),
    ("👕 Одежда", "cat_Одежда"),
    ("💊 Здоровье", "cat_Здоровье"),
    ("📚 Учёба", "cat_Учёба"),
    ("🎁 Подарки", "cat_Подарки"),
    ("☕ Кафе", "cat_Кафе"),
    ("🚬 Вредное", "cat_Вредное"),
    ("🐾 Животные", "cat_Животные"),
    ("💳 Долги", "cat_Долги"),
    ("✈️ Путешествия", "cat_Путешествия"),
    ("💰 Другое", "cat_Другое"),
]

class BudgetForm(StatesGroup):
    income = State()
    rent = State()
    utilities = State()
    transport = State()
    waiting_for_amount = State()
    waiting_for_category = State()

def back_to_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Вернуться в меню", callback_data="back_menu")
    return kb.as_markup()

def main_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="📋 Список покупок", callback_data="shopping")
    kb.button(text="🚫 Чёрный список", callback_data="blacklist")
    kb.button(text="📊 Записать трату", callback_data="add_expense")
    kb.button(text="📈 Мой отчет", callback_data="show_report")
    kb.button(text="💡 Совет дня", callback_data="daily_tip")
    kb.button(text="🆘 Деньги кончаются", callback_data="emergency")
    kb.button(text="🔄 Пересчитать бюджет", callback_data="recalc")
    kb.adjust(1)
    return kb.as_markup()

def shopping_variants_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="💰 Экономный", callback_data="shop_econom")
    kb.button(text="⚖️ Сбалансированный", callback_data="shop_balanced")
    kb.button(text="📦 С запасом", callback_data="shop_plus")
    kb.button(text="⬅️ Вернуться в меню", callback_data="back_menu")
    kb.adjust(1)
    return kb.as_markup()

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
        reply_markup=main_menu_kb()
    )

@router.callback_query(F.data == "back_menu")
async def cb_back_menu(call: CallbackQuery, state: FSMContext):
    await state.set_state(None)
    await call.message.answer("Главное меню:", reply_markup=main_menu_kb())
    await call.answer()

@router.callback_query(F.data == "shopping")
async def cb_shopping(call: CallbackQuery):
    await call.message.answer(
        "Выбери вариант закупа:",
        reply_markup=shopping_variants_kb()
    )
    await call.answer()

@router.callback_query(F.data.startswith("shop_"))
async def cb_shop_variant(call: CallbackQuery):
    variant = call.data.split("_")[1]
    text = SHOPPING_LISTS.get(variant, "Ошибка выбора")
    await call.message.answer(text, reply_markup=back_to_menu_kb())
    await call.answer()

@router.callback_query(F.data == "blacklist")
async def cb_blacklist(call: CallbackQuery):
    await call.message.answer(BLACKLIST, reply_markup=back_to_menu_kb())
    await call.answer()

@router.callback_query(F.data == "emergency")
async def cb_emergency(call: CallbackQuery):
    await call.message.answer(
        "🆘 Если деньги кончаются раньше срока:\n\n"
        "1. Посмотри, на что ушли деньги. Проверь чёрный список.\n"
        "2. Убери «желаемое» до конца недели.\n"
        "3. Перейди на простое меню: крупы, яйца, овощи.\n"
        "4. Только после этого используй резерв и запиши, сколько взял.",
        reply_markup=back_to_menu_kb()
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
    await call.message.answer(
        "Введи сумму траты (только цифры, например: 500):",
        reply_markup=back_to_menu_kb()
    )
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
    for text, data in CATEGORIES:
        kb.button(text=text, callback_data=data)
    kb.button(text="⬅️ Вернуться в меню", callback_data="back_menu")
    kb.adjust(2)

    await message.answer(
        f"Сумма {amount} ₽. Выбери категорию:",
        reply_markup=kb.as_markup()
    )

@router.callback_query(F.data.startswith("cat_"))
async def process_category(call: CallbackQuery, state: FSMContext):
    category = call.data.split("_", 1)[1]
    data = await state.get_data()
    amount = data.get("current_amount")
    user_id = call.from_user.id

    if user_id not in user_expenses:
        user_expenses[user_id] = []

    user_expenses[user_id].append({"amount": amount, "category": category})
    total = sum(item["amount"] for item in user_expenses[user_id])

    await call.message.answer(
        f"✅ Трата {amount} ₽ на «{category}» записана!\nВсего потрачено: {total} ₽",
        reply_markup=back_to_menu_kb()
    )
    await state.clear()
    await call.answer()

@router.callback_query(F.data == "show_report")
async def show_report(call: CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_expenses or not user_expenses[user_id]:
        await call.message.answer(
            "Пока нет записанных трат. Нажми «📊 Записать трату».",
            reply_markup=back_to_menu_kb()
        )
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

    await call.message.answer(report, reply_markup=back_to_menu_kb())
    await call.answer()

@router.callback_query(F.data == "daily_tip")
async def daily_tip(call: CallbackQuery):
    tip = random.choice(TIPS)
    await call.message.answer(f"💡 Совет дня:\n\n{tip}", reply_markup=back_to_menu_kb())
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