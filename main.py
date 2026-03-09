import os
import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    ConversationHandler,
    filters,
)
from dotenv import load_dotenv

# Состояния
WAIT_TIME, WAIT_POST = range(2)

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.environ.get("BOT_TOKEN")

def get_main_keyboard():
    return ReplyKeyboardMarkup([
        [KeyboardButton("📝 Создать пост")],
        [KeyboardButton("📢 Указать канал")]
    ], resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Нажми кнопку **📝 Создать пост**",
        reply_markup=get_main_keyboard(),
        parse_mode='Markdown'
    )

async def set_channel_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Отправь ID канала (например, @my_channel):")
    context.user_data['setting_channel'] = True

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get('setting_channel'):
        channel_id = update.message.text
        context.user_data['channel_id'] = channel_id
        context.user_data['setting_channel'] = False
        await update.message.reply_text(f"✅ Канал установлен: {channel_id}", reply_markup=get_main_keyboard())

async def post_flow_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('channel_id'):
        await update.message.reply_text("⚠️ Сначала укажи канал!")
        return ConversationHandler.END
    await update.message.reply_text("⏱ Через сколько минут отправить?")
    return WAIT_TIME

async def post_flow_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data['post_minutes'] = int(update.message.text)
        await update.message.reply_text("Присылай пост:")
        return WAIT_POST
    except:
        await update.message.reply_text("Введи число:")
        return WAIT_TIME

async def post_flow_content(update: Update, context: ContextTypes.DEFAULT_TYPE):
    minutes = context.user_data['post_minutes']
    context.job_queue.run_once(send_scheduled_post, when=minutes * 60, 
        data={'post': update.message, 'chat_id': context.user_data['channel_id']},
        user_id=update.effective_user.id)
    await update.message.reply_text(f"✅ Готово! Отправлю через {minutes} мин.", reply_markup=get_main_keyboard())
    return ConversationHandler.END

async def send_scheduled_post(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    try:
        await job.data['post'].copy(chat_id=job.data['chat_id'])
        await context.bot.send_message(chat_id=job.user_id, text="✅ Опубликовано!")
    except Exception as e:
        await context.bot.send_message(chat_id=job.user_id, text=f"❌ Ошибка: {e}")

if __name__ == '__main__':
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^📝 Создать пост$"), post_flow_start)],
        states={
            WAIT_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, post_flow_time)],
            WAIT_POST: [MessageHandler(filters.ALL & ~filters.COMMAND, post_flow_content)],
        },
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
    ))
    app.add_handler(MessageHandler(filters.Regex("^📢 Указать канал$"), set_channel_start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.run_polling()
