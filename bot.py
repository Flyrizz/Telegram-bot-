
import logging
import sqlite3
import os

from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.client.default import DefaultBotProperties

BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)

conn = sqlite3.connect("accounts.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    password TEXT,
    username TEXT,
    auth TEXT
)
""")

conn.commit()

class SelectAccounts(StatesGroup):
    waiting_for_accounts = State()

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN)
)

dp = Dispatcher(storage=MemoryStorage())
router = Router()
dp.include_router(router)

def get_user_accounts(user_id: int):
    cursor.execute(
        "SELECT password, username, auth FROM accounts WHERE user_id = ?",
        (user_id,)
    )
    return cursor.fetchall()

def build_account_groups(user_id: int):
    accounts = get_user_accounts(user_id)
    groups = []
    for i in range(0, len(accounts), 10):
        idx = i // 10 + 1
        groups.append((f"📁 Группа {idx} ({i+1}-{min(i+10, len(accounts))})", f"group:{idx}"))
    return groups

@router.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "👋 Привет!\n\n"
        "/select — загрузить аккаунты\n"
        "/accounts — посмотреть аккаунты"
    )

@router.message(Command("select"))
async def select_accounts(message: Message, state: FSMContext):
    await message.answer(
        "📥 Отправь аккаунты в формате:\n"
        "`email|password|username|country|authenticator`"
    )
    await state.set_state(SelectAccounts.waiting_for_accounts)

@router.message(SelectAccounts.waiting_for_accounts)
async def save_accounts(message: Message, state: FSMContext):
    lines = [l.strip() for l in message.text.splitlines() if "|" in l]
    saved = 0

    for line in lines:
        parts = line.split("|")
        if len(parts) == 5:
            _, password, username, _, auth = parts
            cursor.execute(
                "INSERT INTO accounts (user_id, password, username, auth) VALUES (?, ?, ?, ?)",
                (message.from_user.id, password, username, auth)
            )
            saved += 1

    conn.commit()
    await state.clear()
    await message.answer(f"✅ Сохранено аккаунтов: {saved}")

@router.message(Command("accounts"))
async def show_accounts(message: Message):
    groups = build_account_groups(message.from_user.id)
    if not groups:
        await message.answer("❌ Аккаунтов нет.")
        return

    kb = InlineKeyboardBuilder()
    for text, cb in groups:
        kb.button(text=text, callback_data=cb)

    await message.answer("📂 Выбери группу:", reply_markup=kb.as_markup())

@router.callback_query(F.data.startswith("group:"))
async def open_group(call: CallbackQuery):
    group = int(call.data.split(":")[1]) - 1
    accounts = get_user_accounts(call.from_user.id)

    start = group * 10
    end = start + 10
    selected = accounts[start:end]

    text = "📋 Аккаунты:\n\n"
    for i, acc in enumerate(selected, start=start + 1):
        text += f"#{i}\n👤 {acc[1]}\n🔑 {acc[0]}\n🔐 {acc[2]}\n\n"

    await call.message.answer(text)
    await call.answer()

if __name__ == "__main__":
    dp.run_polling(bot)
