import os
import logging
import asyncio
from flask import Flask
from threading import Thread
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

TOKEN = os.environ.get("TOKEN")
MY_ID = os.environ.get("MY_ID")

active_chats = {}

# --- Flask сервер для Render (чтобы не убивал за отсутствие порта) ---
app_flask = Flask(__name__)

@app_flask.route('/')
def health():
    return "Bot is running", 200

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app_flask.run(host='0.0.0.0', port=port)

# --- Telegram Бот ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    
    if str(chat_id) == str(MY_ID):
        await update.message.reply_text("Привет, хозяин! Ты в режиме управления. Отвечай на сообщения, которые я пересылаю.")
        return

    active_chats[chat_id] = True
    await update.message.reply_text("Привет! Ты можешь написать мне, и я передам твое сообщение. Просто отправь текст.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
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

    if chat_id in active_chats:
        await context.bot.send_message(chat_id=int(MY_ID), text=f"{chat_id}: {text}")
        await update.message.reply_text("Сообщение отправлено! Жди ответа.")

def main():
    if not TOKEN or not MY_ID:
        print("Ошибка: не заданы TOKEN или MY_ID")
        return
    
    # Запускаем Flask в отдельном потоке
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()

    # Запускаем бота
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()
