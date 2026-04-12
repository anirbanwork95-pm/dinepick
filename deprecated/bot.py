from telegram.ext import Application, CommandHandler

from config import TELEGRAM_BOT_TOKEN
from handlers import get_conversation_handler, cancel


if __name__ == "__main__":
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    application.add_handler(get_conversation_handler())
    application.add_handler(CommandHandler("cancel", cancel))
    application.run_polling()
