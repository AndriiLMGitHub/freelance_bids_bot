import aiohttp
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from dotenv import load_dotenv
import asyncio
import logging
import os
import sys
from aiogram import Bot, Dispatcher, html
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

from client.http_client import client
from utils.send_projects import send_projects_periodically
from utils.utils import safe_get, total_minutes, send_long_message
from client.ai_client import client_mistral, client_gemini
from core import state, settings

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
dp = Dispatcher()

class BidForm(StatesGroup):
    comment = State()
    days = State()
    amount = State()


@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    state.ACTIVE_USER_ID = message.from_user.id
    await message.answer(f"👋 Привіт, {html.bold(message.from_user.full_name)}! "
                         f"Я буду надсилати оновлення з Freelancehunt кожні {total_minutes(settings.TIMEOUT)} хвилин 💼"
                        )
    # Запускаємо завдання лише один раз
    if not state.TASK_RUNNING:
        asyncio.create_task(send_projects_periodically(message.bot))


@dp.callback_query(lambda c: c.data == "back_to_projects")
async def back_to_projects_handler(callback: CallbackQuery):
    """Повертає користувача до списку 10 коротких проєктів."""
    await callback.answer("↩️ Повертаємось до списку...")

    # Видаляємо повідомлення з деталями
    try:
        await callback.message.delete()
    except (TelegramBadRequest, asyncio.CancelledError):
        pass

    # Отримуємо список проєктів
    data = await client.get_short_info_from_project("/projects", 1)
    if not (data and data.get("success")):
        await callback.message.answer("⚠️ Не вдалося отримати список проєктів.")
        return

    await callback.message.answer("<b>🔹 Останні 10 проєктів:</b>\n")

    # Відображаємо 10 коротких карток
    for project in data["data"][:10]:
        text = (
            f"🆔 <b>{project['id']}</b>\n"
            f"📦 {project['name']}\n"
            f"📝 {project['description'][:256]}...\n\n"
        )

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔍 Детальніше",
                    callback_data=f"project_{project['id']}"
                )
            ]
        ])

        await callback.message.answer(text, reply_markup=keyboard)


@dp.callback_query(lambda c: c.data.startswith("ai_"))
async def answer_with_ai_handler(callback: CallbackQuery) -> Message | None:
    await callback.answer()

    # Розбираємо callback_data
    parts = callback.data.split("_")
    ai_model = parts[1]  # "gemini" або "mistral"
    project_id = int(parts[2])

    print(f"📌 AI натиснуто, project_id = {project_id}, модель = {ai_model}")

    # ➤ Отримуємо деталі проєкта
    data = await client.get_single_project("/projects", project_id=project_id)

    if not data:
        return await callback.message.answer("❌ Не вдалося отримати дані проєкта.")

    project = data["data"]["attributes"]

    budget_text = (
        f"💰 Бюджет: {project.get('budget', {}).get('amount')} {project.get('budget', {}).get('currency')}"
        if project.get('budget') else "💰 Бюджет: на розсуд фрілансера"
    )

    project_text = (
        f"📦 Назва: {project.get('name')}\n\n"
        f"📝 Опис: {project.get('description') or '—'}\n"
        f"{budget_text}\n"
    )
    print(budget_text)

    # Показуємо, що AI працює
    wait_msg = await callback.message.answer(f"⏳ Аналізую проєкт за допомогою {ai_model.title()}...")

    # ------------------------------
    # 🤖 Отримуємо відповідь від вибраного AI
    # ------------------------------
    answer = ""
    try:
        if ai_model == "gemini":
            gemini_prompt = (
                f"{settings.GEMINI_PROMPT} Проєкт:\n{project_text}\n\n"
            )
            answer = await client_gemini.get_answer_from_gemini(
                "/v1beta/models/gemini-2.5-flash:generateContent",
                gemini_prompt
            )
        elif ai_model == "mistral":
            mistral_prompt = (
                f"{settings.MISTRAL_PROMPT} Проєкт:\n{project_text}\n\n"
            )
            answer = await client_mistral.get_answer_from_mistral(
                "/v1/chat/completions",
                mistral_prompt
            )
        else:
            answer = "❌ Невідома модель AI"
    except Exception as e:
        answer = f"❌ Помилка {ai_model.title()}: {e}"

    # ------------------------------
    # 📌 Виводимо результат
    # ------------------------------
    text = f"<b>🤖 Аналіз {ai_model.title()}</b>\n\n{answer}"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⬅️ Назад до списку проєктів", callback_data="back_to_projects")
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад до проєкту", callback_data=f"project_{project_id}")
        ]
    ])

    await wait_msg.edit_text(text, reply_markup=keyboard)
    return None

### ========= Enter Text =========###
@dp.callback_query(lambda c: c.data.startswith("bid_"))
async def start_bid_form(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    project_id = int(callback.data.replace("bid_", ""))

    await state.update_data(project_id=project_id)
    await callback.message.answer("✏️ Введи текст ставки:")
    await state.set_state(BidForm.comment)

@dp.message(BidForm.comment)
async def bid_comment_handler(message: Message, state: FSMContext):
    if not message.text.strip():
        await message.answer("❌ Текст не може бути порожнім.")
        return

    await state.update_data(comment=message.text)
    await message.answer("⏳ Введи кількість днів виконання (число):")
    await state.set_state(BidForm.days)

### ========= Enter Days =========###
@dp.message(BidForm.days)
async def bid_days_handler(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введи число днів.")
        return

    await state.update_data(days=int(message.text))
    await message.answer("💰 Введи суму ставки (UAH):")
    await state.set_state(BidForm.amount)


### ========= Enter Amount and POST request=========###
@dp.message(BidForm.amount)
async def bid_amount_handler(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введи число.")
        return

    data = await state.get_data()

    try:
        await client.create_bid_to_project(
            project_id=data["project_id"],
            bid_comment=data["comment"],
            days=data["days"],
            amount=int(message.text)
        )
    except aiohttp.ClientResponseError as e:
        if e.status == 410:
            await message.answer("❌ Неможливо зробити ставку: проект більше недоступний.")
        else:
            await message.answer(f"❌ Помилка при створенні ставки: {e}")
        await state.clear()
        return

    await message.answer("✅ Ставку успішно відправлено!")
    await state.clear()




@dp.callback_query(lambda c: c.data.startswith("project_"))
async def project_details_handler(callback: CallbackQuery):
    """
    Обробляє натискання на кнопку "Детальніше"
    """
    project_id = int(callback.data.split("_")[1])

    # Отримуємо деталі проєкту
    data = await client.get_single_project("/projects", project_id=project_id)

    if not data:
        await callback.message.answer("❌ Не вдалося отримати деталі проєкту.")
        return await callback.answer()

    p = data.get("data", {})

    # Формуємо безпечну структуру
    project = {
        "id": safe_get(p, "id"),
        "name": safe_get(p, "attributes.name"),
        "description": safe_get(p, "attributes.description"),
        "description_html": safe_get(p, "attributes.description_html"),
        "bid_count": safe_get(p, "attributes.bid_count"),
        "budget_amount": safe_get(p, "attributes.budget.amount", 0),
        "budget_currency": safe_get(p, "attributes.budget.currency", ""),
        "is_premium": safe_get(p, "attributes.is_premium", False),
        "is_only_for_plus": safe_get(p, "attributes.is_only_for_plus", False),
        "employer_id": safe_get(p, "attributes.employer.id"),
        "employer_first_name": safe_get(p, "attributes.employer.first_name"),
        "employer_last_name": safe_get(p, "attributes.employer.last_name"),
        "published_at": safe_get(p, "attributes.published_at"),
        "expired_at": safe_get(p, "attributes.expired_at"),
        "comments": safe_get(p, "links.comments", ""),
        "bids": safe_get(p, "links.bids", []),
        "link_self": safe_get(p, "links.self.web", []),
    }

    # Формуємо повідомлення
    text = (
        f"\n"
        f"<b>🆔 ID:</b> {project['id']}\n"
        f"\n"
        f"<b>📦 Назва:</b> {project['name']}\n"
        f"\n"
        f"<b>📝 Опис:</b> {project['description'] or '—'}\n"
        f"\n"
        f"<b>💰 Бюджет:</b> {project['budget_amount']} {project['budget_currency']}\n"
        f"\n"
        f"<b>📅 Дата публікації:</b> {project['published_at'] or '—'}\n"
        f"\n"
        f"<b>⌛ Завершення:</b> {project['expired_at'] or '—'}\n"
        f"\n"
        f"<b>💬 Кількість заявок:</b> {project['bid_count']}\n"
        f"\n"
        f"<b>👤 Замовник:</b> {project['employer_first_name']} {project['employer_last_name']} (ID: {project['employer_id']})\n"
        f"\n"
        f"<b>🌐 Посилання:</b> {project['link_self']}\n"
        f"\n"
    )

    # Кнопки
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🔗 Відкрити на сайті",
                url=project["link_self"] or "https://freelancehunt.com"
            )
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад до списку", callback_data="back_to_projects")
        ],
        [
            InlineKeyboardButton(
                text="🤖 Відповісти з AI Gemini",
                callback_data=f"ai_gemini_{project['id']}"
            )
        ],
        [
            InlineKeyboardButton(
                text="🤖 Відповісти з AI Mistral",
                callback_data=f"ai_mistral_{project['id']}"
            )
        ],
        [
            InlineKeyboardButton(
                text="👨🏼‍⚖️ Зробити ставку",
                callback_data=f"bid_{project_id}"
            )
        ],
    ])

    # 🧹 Прибираємо попередні повідомлення користувача (список)
    try:
        await callback.message.delete()
    except TelegramBadRequest:
        print("🚨Bad Request")

    # 🪟 Відправляємо лише ОДНЕ повідомлення з деталями
    await callback.message.answer(text, reply_markup=keyboard)
    await callback.answer()
    return None



async def main():
    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())
