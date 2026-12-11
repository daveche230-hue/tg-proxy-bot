import os
import logging
import threading
import asyncio
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

TOKEN = os.environ.get("TOKEN")
MY_ID = os.environ.get("MY_ID")

active_chats = {}
last_message_time = {}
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
def main_menu():
    keyboard = [
        [InlineKeyboardButton("📩 Связаться со мной", callback_data='contact')],
        [InlineKeyboardButton("🚀 Мои проекты", callback_data='projects')],
        [InlineKeyboardButton("🛠 Мои услуги", callback_data='services')],
        [InlineKeyboardButton("ℹ️ О боте", callback_data='about')]
    ]
    return InlineKeyboardMarkup(keyboard)

def back_menu():
    keyboard = [[InlineKeyboardButton("⬅️ Назад", callback_data='back')]]
    return InlineKeyboardMarkup(keyboard)

# --- Обработчики ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if str(chat_id) == str(MY_ID):
        await update.message.reply_text("Привет, хозяин! Ты в режиме управления. Отвечай на сообщения, которые я пересылаю.")
        return
    
    await update.message.reply_text(
        "👋 Привет! Я бот-анонимайзер.\n\nВыбери действие:",
        reply_markup=main_menu()
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == 'back':
        await query.edit_message_text("👋 Главное меню:", reply_markup=main_menu())
    elif query.data == 'contact':
        active_chats[query.from_user.id] = True
        await query.edit_message_text(
            "✍️ Напиши своё сообщение, и я передам его владельцу. Он ответит тебе здесь же.",
            reply_markup=back_menu()
        )
    elif query.data == 'projects':
        await query.edit_message_text(
            "🚀 <b>Мои проекты:</b>\n\n"
            "1. <a href='https://osint-hub-515.pages.dev/'>OSINT Hub</a> - инструменты для поиска информации\n"
            "2. <a href='https://t.me/vosducx'>Мой Telegram канал</a> - новости и обновления\n"
            "3. <a href='https://example.com'>Проект 3</a> - описание\n\n"
            "(Замени ссылки на свои)",
            parse_mode="HTML",
            reply_markup=back_menu()
        )
    elif query.data == 'services':
        await query.edit_message_text(
            "🛠 <b>Мои услуги:</b>\n\n"
            "• Настройка Telegram-ботов\n"
            "• Разработка сайтов\n"
            "• Консультации по OSINT\n\n"
            "По вопросам пиши через кнопку «Связаться со мной».",
            parse_mode="HTML",
            reply_markup=back_menu()
        )
    elif query.data == 'about':
        await query.edit_message_text(
            "ℹ️ <b>О боте</b>\n\n"
            "Этот бот создан для связи со мной и моими проектами.\n"
            "Написан на Python (python-telegram-bot) и работает на Render.",
            parse_mode="HTML",
            reply_markup=back_menu()
        )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global bot_is_running
    chat_id = update.effective_chat.id
    text = update.message.text

    # Если пишет владелец
    if str(chat_id) == str(MY_ID):
        if not update.message.reply_to_message:
            await update.message.reply_text("Чтобы ответить человеку, сделай свайп вправо (или Reply) на пересланное сообщение.")
            return
        
        reply_text = update.message.reply_to_message.text
        if ":" not in reply_text:
            await update.message.reply_text("Пожалуйста, отвечай на сообщение вида 'ID: текст'.")
            return
        
        try:
            user_id = int(reply_text.split(":")[0].strip())
            await context.bot.send_message(chat_id=user_id, text=f"Ответ от владельца:\n{text}")
            await update.message.reply_text("Отправлено!")
        except Exception as e:
            await update.message.reply_text(f"Ошибка: {e}")
        return

    # Защита от спама
    now = time.time()
    if chat_id in last_message_time and now - last_message_time[chat_id] < 3:
        return
    last_message_time[chat_id] = now

    # Пересылаем сообщение владельцу
    try:
        await context.bot.send_message(chat_id=int(MY_ID), text=f"{chat_id}: {text}")
        await update.message.reply_text("✅ Сообщение отправлено! Жди ответа.")
    except Exception as e:
        logging.error(f"Ошибка пересылки: {e}")
        await update.message.reply_text("Произошла ошибка. Попробуй позже.")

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
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    bot_is_running = True
    print("Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()
