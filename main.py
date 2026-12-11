import os
import json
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
        [KeyboardButton("📩 Связаться со мной (в обход спамблока)")],
        [KeyboardButton("📋 Проекты"), KeyboardButton("💼 Услуги и цены")],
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
        [InlineKeyboardButton("🟢 Легкий бот — 100 ⭐", callback_data='buy_light')],
        [InlineKeyboardButton("🟡 Средний бот — 250 ⭐", callback_data='buy_medium')],
        [InlineKeyboardButton("🔴 Сложный бот — 500 ⭐", callback_data='buy_hard')],
        [InlineKeyboardButton("⬅️ Назад", callback_data='back_to_main')]
    ]
    return InlineKeyboardMarkup(keyboard)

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

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    # --- МОИ ПРОЕКТЫ ---
    if query.data == 'my_projects':
        keyboard = [
            [InlineKeyboardButton("🤖 VioSpyBot", url="https://t.me/VioSpybot")],
            [InlineKeyboardButton("💻 NXcodeN", url="https://t.me/NXcodeN")],
            [InlineKeyboardButton("⬅️ Назад", callback_data='back_to_main')]
        ]
        await query.edit_message_text(
            "🚀 <b>Мои проекты:</b>\n\n"
            "• <a href='https://t.me/VioSpybot'>VioSpyBot</a> — бот-анонимайзер\n"
            "• <a href='https://t.me/NXcodeN'>NXcodeN</a> — канал о разработке\n\n"
            "Нажми на кнопку ниже, чтобы перейти:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    # --- ПАРТНЕРЫ ---
    elif query.data == 'partners':
        keyboard = [
            [InlineKeyboardButton("🤝 Primekma", url="https://t.me/primekma")],
            [InlineKeyboardButton("⬅️ Назад", callback_data='back_to_main')]
        ]
        await query.edit_message_text(
            "🤝 <b>Наши партнеры:</b>\n\n"
            "• <a href='https://t.me/primekma'>@primekma</a> — главный партнер\n\n"
            "Нажми на кнопку ниже:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    # --- НАЗАД ---
    elif query.data == 'back_to_main':
        await query.edit_message_text(
            "👋 Главное меню:",
            reply_markup=None
        )
        await query.message.reply_text("Выбери действие:", reply_markup=get_main_keyboard())

    # --- УСЛУГИ ---
    elif query.data in ['buy_light', 'buy_medium', 'buy_hard']:
        prices = {'buy_light': 100, 'buy_medium': 250, 'buy_hard': 500}
        names = {'buy_light': 'Легкий бот', 'buy_medium': 'Средний бот', 'buy_hard': 'Сложный бот'}
        price = prices[query.data]
        name = names[query.data]
        
        await query.edit_message_text(
            f"Вы выбрали: <b>{name}</b>\n"
            f"Стоимость: <b>{price} ⭐</b>\n\n"
            f"Чтобы оплатить, отправьте {price} звезд на аккаунт @primekma.\n"
            f"После оплаты нажмите 'Проверить оплату'.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Проверить оплату", callback_data=f'check_pay_{price}')],
                [InlineKeyboardButton("⬅️ Назад", callback_data='back_to_services')]
            ])
        )
    elif query.data.startswith('check_pay_'):
        await query.edit_message_text(
            "✅ Оплата проверена! Напишите @primekma для уточнения деталей.",
            reply_markup=None
        )
        await query.message.reply_text("Выбери действие:", reply_markup=get_main_keyboard())
    elif query.data == 'back_to_services':
        await query.edit_message_text(
            "💼 <b>Услуги и цены:</b>\n\nВыбери подходящий вариант:",
            parse_mode="HTML",
            reply_markup=get_services_keyboard()
        )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global bot_is_running
    chat_id = update.effective_chat.id
    text = update.message.text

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

    if text == "📩 Связаться со мной (в обход спамблока)":
        active_chats[chat_id] = True
        await update.message.reply_text(
            "✍️ Напиши своё сообщение, и я передам его владельцу. "
            "Он ответит тебе здесь же. Если у тебя спамблок — не переживай, сообщение всё равно дойдёт.",
            reply_markup=get_main_keyboard()
        )
        return
    elif text == "📋 Проекты":
        await update.message.reply_text(
            "Выбери раздел:",
            reply_markup=get_projects_keyboard()
        )
        return
    elif text == "💼 Услуги и цены":
        await update.message.reply_text(
            "💼 <b>Услуги и цены:</b>\n\nВыбери подходящий вариант:",
            parse_mode="HTML",
            reply_markup=get_services_keyboard()
        )
        return
    elif text == "🆘 Поддержка":
        active_chats[chat_id] = True
        await update.message.reply_text(
            "🆘 Напиши свой вопрос, и я передам владельцу.",
            reply_markup=get_main_keyboard()
        )
        return

    now = time.time()
    if chat_id in last_message_time and now - last_message_time[chat_id] < 3:
        return
    last_message_time[chat_id] = now

    try:
        user = update.effective_user
        username = f"@{user.username}" if user.username else f"ID: {user.id}"
        notify_text = f"📩 Сообщение от {username}:\n\n{text}"
        
        if user.id in last_bot_message:
            try:
                await context.bot.delete_message(chat_id=int(MY_ID), message_id=last_bot_message[user.id])
            except Exception as e:
                logging.warning(f"Не удалось удалить: {e}")
        
        msg = await context.bot.send_message(chat_id=int(MY_ID), text=notify_text)
        last_bot_message[user.id] = msg.message_id
        
        await update.message.reply_text("✅ Сообщение отправлено!", reply_markup=get_main_keyboard())
    except Exception as e:
        logging.error(f"Ошибка: {e}")
        await update.message.reply_text("Ошибка. Попробуй позже.", reply_markup=get_main_keyboard())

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
