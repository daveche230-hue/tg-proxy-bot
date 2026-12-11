import os
import logging
import threading
import asyncio
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

TOKEN = os.environ.get("TOKEN")
MY_ID = os.environ.get("MY_ID")

active_chats = {}
last_message_time = {}
last_bot_message = {}  # Храним ID последнего сообщения для каждого пользователя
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

# --- Клавиатура ---
def get_main_keyboard():
    keyboard = [
        [KeyboardButton("📩 Связаться со мной (в обход спамблока)")],
        [KeyboardButton("📊 Статистика"), KeyboardButton("📋 Мои проекты")],
        [KeyboardButton("💼 Услуги и цены"), KeyboardButton("🚀 Мой канал")],
        [KeyboardButton("🆘 Поддержка"), KeyboardButton("ℹ️ О боте")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

# --- Обработчики ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if str(chat_id) == str(MY_ID):
        await update.message.reply_text("Привет, хозяин! Ты в режиме управления. Отвечай на сообщения, которые я пересылаю.")
        return
    
    await update.message.reply_text(
        "👋 Привет! Выбери действие на клавиатуре ниже:\n\n"
        "⚠️ Если у тебя спамблок — просто напиши мне, я передам сообщение владельцу.",
        reply_markup=get_main_keyboard()
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global bot_is_running
    chat_id = update.effective_chat.id
    text = update.message.text

    # Если пишет владелец
    if str(chat_id) == str(MY_ID):
        if not update.message.reply_to_message:
            await update.message.reply_text("Чтобы ответить человеку, сделай свайп вправо (Reply) на пересланное сообщение.")
            return
        
        reply_text = update.message.reply_to_message.text
        if ":" not in reply_text:
            await update.message.reply_text("Пожалуйста, отвечай на сообщение вида 'ID: текст'.")
            return
        
        try:
            user_id_str = reply_text.split(":")[0].strip()
            user_id = int(user_id_str)
            await context.bot.send_message(chat_id=user_id, text=f"Ответ от владельца:\n{text}")
            await update.message.reply_text("Отправлено!")
        except Exception as e:
            await update.message.reply_text(f"Ошибка: {e}")
        return

    # --- Обработка кнопок меню ---
    if text == "📩 Связаться со мной (в обход спамблока)":
        active_chats[chat_id] = True
        await update.message.reply_text(
            "✍️ Напиши своё сообщение, и я передам его владельцу. "
            "Он ответит тебе здесь же. Если у тебя спамблок — не переживай, сообщение всё равно дойдёт.",
            reply_markup=get_main_keyboard()
        )
        return
    
    elif text == "📊 Статистика":
        await update.message.reply_text(
            "📊 <b>Статистика бота:</b>\n\n"
            "• Всего пользователей: 1 (ты)\n"
            "• Сообщений отправлено: 0\n"
            "• Бот работает стабильно.\n\n"
            "(Здесь можно выводить реальную статистику из базы данных)",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        return

    elif text == "📋 Мои проекты":
        await update.message.reply_text(
            "📋 <b>Мои проекты:</b>\n\n"
            "1. <a href='https://osint-hub-515.pages.dev/'>OSINT Hub</a> - инструменты для поиска информации\n"
            "2. <a href='https://t.me/vosducx'>Мой Telegram канал</a> - новости и обновления\n"
            "3. <a href='https://example.com'>Проект 3</a> - описание\n\n"
            "(Замени ссылки на свои)",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        return

    elif text == "💼 Услуги и цены":
        await update.message.reply_text(
            "💼 <b>Мои услуги и цены:</b>\n\n"
            "• Настройка Telegram-ботов — от 5000 руб.\n"
            "• Разработка сайтов — от 10000 руб.\n"
            "• Консультации по OSINT — 2000 руб./час.\n\n"
            "По вопросам пиши через кнопку «Связаться со мной».",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        return

    elif text == "🚀 Мой канал":
        await update.message.reply_text(
            "🚀 Подписывайся на мой канал: <a href='https://t.me/vosducx'>@vosducx</a>",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        return

    elif text == "🆘 Поддержка":
        active_chats[chat_id] = True
        await update.message.reply_text(
            "🆘 Напиши свой вопрос или проблему, и я передам владельцу. "
            "Он ответит тебе здесь.",
            reply_markup=get_main_keyboard()
        )
        return

    elif text == "ℹ️ О боте":
        await update.message.reply_text(
            "ℹ️ <b>О боте</b>\n\n"
            "Этот бот создан для связи со мной и моими проектами.\n"
            "Написан на Python (python-telegram-bot) и работает на Render.",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        return

    # --- Если это не кнопка, а просто текст (пересылаем владельцу) ---
    now = time.time()
    if chat_id in last_message_time and now - last_message_time[chat_id] < 3:
        return
    last_message_time[chat_id] = now

    try:
        user = update.effective_user
        username = f"@{user.username}" if user.username else f"ID: {user.id}"
        
        # Формируем текст для владельца
        notify_text = f"📩 Новое сообщение от {username} (ID: {user.id}):\n\n{text}"
        
        # --- УДАЛЯЕМ СТАРОЕ СООБЩЕНИЕ (если есть) ---
        if user.id in last_bot_message:
            try:
                await context.bot.delete_message(chat_id=int(MY_ID), message_id=last_bot_message[user.id])
            except Exception as e:
                logging.warning(f"Не удалось удалить старое сообщение: {e}")
        
        # Отправляем новое сообщение
        msg = await context.bot.send_message(chat_id=int(MY_ID), text=notify_text)
        last_bot_message[user.id] = msg.message_id
        
        await update.message.reply_text("✅ Сообщение отправлено! Жди ответа.", reply_markup=get_main_keyboard())
    except Exception as e:
        logging.error(f"Ошибка пересылки: {e}")
        await update.message.reply_text("Произошла ошибка. Попробуй позже.", reply_markup=get_main_keyboard())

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
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    bot_is_running = True
    print("Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()
