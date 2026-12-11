import os
import logging
import threading
import asyncio
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

TOKEN = os.environ.get("TOKEN")
MY_ID = os.environ.get("MY_ID")

active_chats = {}
last_message_time = {}
last_bot_message = {}
bot_is_running = False

# --- HTTP-сервер ---
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if bot_is_running:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        else:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"Bot is down")
    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

def run_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(('0.0.0.0', port), HealthHandler)
    print(f"HTTP server running on port {port}")
    server.serve_forever()

# --- Клавиатуры ---
def get_main_keyboard():
    keyboard = [
        [KeyboardButton("📩 Связаться со мной")],
        [KeyboardButton("📋 Портфолио"), KeyboardButton("💼 Услуги")],
        [KeyboardButton("🆘 Поддержка")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_projects_keyboard():
    keyboard = [
        [InlineKeyboardButton("🚀 Мои проекты", callback_data='my_projects')],
        [InlineKeyboardButton("🤝 Партнеры", callback_data='partners')],
        [InlineKeyboardButton("⬅️ Назад", callback_data='back_to_main')]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_services_keyboard():
    keyboard = [
        [InlineKeyboardButton("🟢 Легкий проект — 100 ⭐", callback_data='buy_light')],
        [InlineKeyboardButton("🟡 Средний проект — 250 ⭐", callback_data='buy_medium')],
        [InlineKeyboardButton("🔴 Сложный проект — 500 ⭐", callback_data='buy_hard')],
        [InlineKeyboardButton("⬅️ Назад", callback_data='back_to_main')]
    ]
    return InlineKeyboardMarkup(keyboard)

# --- Обработчики ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if str(chat_id) == str(MY_ID):
        await update.message.reply_text("Привет, хозяин. Режим управления.")
        return
    
    await update.message.reply_text(
        "👋 Привет! Я разработчик.\n"
        "Делаю сайты, Telegram-ботов и автоматизацию бизнеса.\n"
        "Выбери, что тебя интересует:",
        reply_markup=get_main_keyboard()
    )

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == 'my_projects':
        keyboard = [
            [InlineKeyboardButton("🤖 VioSpyBot", url="https://t.me/VioSpybot")],
            [InlineKeyboardButton("💻 NXcodeN", url="https://t.me/NXcodeN")],
            [InlineKeyboardButton("⬅️ Назад", callback_data='back_to_main')]
        ]
        await query.edit_message_text(
            "🚀 Портфолио:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    elif query.data == 'partners':
        keyboard = [
            [InlineKeyboardButton("🤝 Primekma", url="https://t.me/primekma")],
            [InlineKeyboardButton("⬅️ Назад", callback_data='back_to_main')]
        ]
        await query.edit_message_text(
            "🤝 Партнеры:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    elif query.data == 'back_to_main':
        await query.edit_message_text(
            "👋 Главное меню:",
            reply_markup=get_projects_keyboard()
        )
    
    elif query.data in ['buy_light', 'buy_medium', 'buy_hard']:
        services = {
            'buy_light': {"name": "Легкий проект", "price": 100, "desc": "Простой сайт или бот"},
            'buy_medium': {"name": "Средний проект", "price": 250, "desc": "Лендинг, магазин, бот с базой"},
            'buy_hard': {"name": "Сложный проект", "price": 500, "desc": "Многостраничник или сложная автоматизация"}
        }
        service = services[query.data]
        price = service["price"]
        name = service["name"]
        desc = service["desc"]
        
        gram_price = round(price * 0.05, 2)
        
        await query.edit_message_text(
            f"{name}\n"
            f"{desc}\n\n"
            f"Стоимость: {price} ⭐ / ~{gram_price} GRAM\n\n"
            f"Выбери способ оплаты:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⭐ Оплатить звездами", url="https://t.me/vosducx")],
                [InlineKeyboardButton("💎 Оплатить GRAM", url="https://t.me/vosducx")],
                [InlineKeyboardButton("⬅️ Назад", callback_data='back_to_services')]
            ])
        )
    elif query.data == 'back_to_services':
        await query.edit_message_text(
            "💼 Услуги:\n"
            "Я делаю сайты, ботов и автоматизацию.\n"
            "Цена зависит от сложности:",
            parse_mode="HTML",
            reply_markup=get_services_keyboard()
        )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global bot_is_running
    chat_id = update.effective_chat.id
    text = update.message.text

    if str(chat_id) == str(MY_ID):
        if not update.message.reply_to_message:
            await update.message.reply_text("Свайп вправо на сообщение для ответа.")
            return
        
        reply_text = update.message.reply_to_message.text
        try:
            if "ID: " in reply_text:
                user_id = int(reply_text.split("ID: ")[1].split(")")[0])
            else:
                raise ValueError("Не найден ID")
            await context.bot.send_message(chat_id=user_id, text=f"Ответ:\n{text}")
            await update.message.reply_text("Отправлено!")
        except Exception:
            await update.message.reply_text("Ответь на сообщение с ID.")
        return

    if text == "📩 Связаться со мной":
        active_chats[chat_id] = True
        await update.message.reply_text("Напиши сообщение, я отвечу лично.")
        return
    elif text == "📋 Портфолио":
        await update.message.reply_text("Выбери:", reply_markup=get_projects_keyboard())
        return
    elif text == "💼 Услуги":
        await update.message.reply_text(
            "💼 Услуги:\n"
            "Я делаю сайты, ботов и автоматизацию.\n"
            "Цена зависит от сложности:",
            parse_mode="HTML",
            reply_markup=get_services_keyboard()
        )
        return
    elif text == "🆘 Поддержка":
        active_chats[chat_id] = True
        await update.message.reply_text("Напиши свой вопрос, я помогу.")
        return

    now = time.time()
    if chat_id in last_message_time and now - last_message_time[chat_id] < 3:
        return
    last_message_time[chat_id] = now

    try:
        user = update.effective_user
        username = f"@{user.username}" if user.username else "Без username"
        notify_text = f"📩 {username} ID: {user.id}:\n\n{text}"
        
        if user.id in last_bot_message:
            try:
                await context.bot.delete_message(chat_id=int(MY_ID), message_id=last_bot_message[user.id])
            except Exception:
                pass
        
        msg = await context.bot.send_message(chat_id=int(MY_ID), text=notify_text)
        last_bot_message[user.id] = msg.message_id
        
        await update.message.reply_text("Отправлено!", reply_markup=get_main_keyboard())
    except Exception as e:
        logging.error(f"Ошибка: {e}")
        await update.message.reply_text("Ошибка.", reply_markup=get_main_keyboard())

def main():
    global bot_is_running
    
    if not TOKEN or not MY_ID:
        print("Ошибка: не заданы TOKEN или MY_ID")
        return

    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    server_thread = threading.Thread(target=run_server)
    server_thread.daemon = True
    server_thread.start()
    
    time.sleep(1)
    
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(handle_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    bot_is_running = True
    print("Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()
