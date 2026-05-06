import logging
import sqlite3
import google.generativeai as genai
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

TELEGRAM_TOKEN = "ВСТАВЬ_ТОКЕН_СЮДА"
GEMINI_API_KEY = "ВСТАВЬ_GEMINI_КЛЮЧ_СЮДА"

logging.basicConfig(level=logging.INFO)
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

SYSTEM_PROMPT = """Ты нутрициолог-бот. Считай БЖУ по описанию еды.
Формат ответа:
🍽 Твоё меню:
• Блюдо — X ккал (Б:Xг / Ж:Xг / У:Xг)
📊 Итого:
Калории: X ккал
Белки: Xг | Жиры: Xг | Углеводы: Xг
💬 Короткий совет."""

def init_db():
    conn = sqlite3.connect("users.db")
    conn.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, requests_left INTEGER DEFAULT 0)")
    conn.commit()
    conn.close()

def get_requests(user_id):
    conn = sqlite3.connect("users.db")
    row = conn.execute("SELECT requests_left FROM users WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    return row[0] if row else 0

def add_requests(user_id, count):
    conn = sqlite3.connect("users.db")
    conn.execute("INSERT INTO users (user_id, requests_left) VALUES (?,?) ON CONFLICT(user_id) DO UPDATE SET requests_left=requests_left+?", (user_id, count, count))
    conn.commit()
    conn.close()

def use_request(user_id):
    conn = sqlite3.connect("users.db")
    conn.execute("UPDATE users SET requests_left=requests_left-1 WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()

async def start(update, ctx):
    if get_requests(update.effective_user.id) == 0:
        add_requests(update.effective_user.id, 3)
    await update.message.reply_text(f"Привет! 🥦 Я считаю калории и БЖУ.\n\nНапиши что ел, например: *Овсянка 200г, 2 яйца*\n\nЗапросов: *{get_requests(update.effective_user.id)}*\n\nКупить запросы: /buy", parse_mode="Markdown")

async def balance(update, ctx):
    await update.message.reply_text(f"💳 Запросов: *{get_requests(update.effective_user.id)}*\nКупить: /buy", parse_mode="Markdown")

async def buy(update, ctx):
    await update.message.reply_text("💳 Для покупки 30 запросов за 150₽ напишите администратору.", parse_mode="Markdown")

async def handle_message(update, ctx):
    user_id = update.effective_user.id
    if get_requests(user_id) <= 0:
        await update.message.reply_text("❌ Запросы закончились. Купи пакет: /buy")
        return
    await update.message.chat.send_action("typing")
    use_request(user_id)
    try:
        response = model.generate_content(f"{SYSTEM_PROMPT}\n\nМеню: {update.message.text}")
        await update.message.reply_text(response.text + f"\n\n_Запросов осталось: {get_requests(user_id)}_", parse_mode="Markdown")
    except Exception as e:
        add_requests(user_id, 1)
        await update.message.reply_text("⚠️ Ошибка, попробуй снова.")

def main():
    init_db()
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(CommandHandler("buy", buy))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Бот запущен!")
    app.run_polling()

if __name__ == "__main__":
    main()
