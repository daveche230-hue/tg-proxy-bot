import os
import logging
import threading
import asyncio
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

TOKEN = os.environ.get("TOKEN")
MY_ID = os.environ.get("MY_ID")

active_chats = {}
last_message_time = {}
bot_is_running = False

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

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if str(chat_id) == str(MY_ID):
        await update.message.reply_text("Привет, хозяин! Ты в режиме управления. Отвечай на сообщения, которые я пересылаю.")
        return
    await update.message.reply_text("Привет! Ты можешь написать мне, и я передам твое сообщение владельцу. Просто отправь текст.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global bot_is_running
    chat_id = update.effective_chat.id
    text = update.message.text

    if str(chat_id) == str(MY_ID):
        if not update.message.reply_to_message:
            await update.message.reply_text("Чтобы ответить человеку, сделай свайп вправо (или Reply) на пересланное сообщение.")
            return
        try:
            reply_text = update.message.reply_to_message.text
            user_id = int(reply_text.split(":")[0].strip())
            await context.bot.send_message(chat_id=user_id, text=f"Ответ от владельца:\n{text}")
            await update.message.reply_text("Отправлено!")
        except Exception as e:
            await update.message.reply_text(f"Ошибка: {e}")
        return

    now = time.time()
    if chat_id in last_message_time and now - last_message_time[chat_id] < 3:
        return
    last_message_time[chat_id] = now

    try:
        await context.bot.send_message(chat_id=int(MY_ID), text=f"{chat_id}: {text}")
        await update.message.reply_text("Сообщение отправлено! Жди ответа.")
    except Exception as e:
        logging.error(f"Ошибка пересылки: {e}")
        await update.message.reply_text("Произошла ошибка. Попробуй позже.")

def main():
    global bot_is_running
    
    if not TOKEN or not MY_ID:
        print("Ошибка: не заданы TOKEN или MY_ID")
        return

    # --- ИСПРАВЛЕНИЕ: Создаем event loop вручную ---
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    # ----------------------------------------------

    # Запускаем HTTP-сервер в фоне
    server_thread = threading.Thread(target=run_server)
    server_thread.daemon = True
    server_thread.start()
    
    time.sleep(1)
    
    # Запускаем бота в главном потоке
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    bot_is_running = True
    print("Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()
