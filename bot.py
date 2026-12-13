"""Telegram-бот: напоминания, список задач и пара полезных мелочей."""

import logging
import os
import random

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from utils import TodoStorage, format_duration, parse_duration

load_dotenv()

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger(__name__)

todos = TodoStorage(os.getenv("TODO_FILE", "todos.json"))

HELP_TEXT = (
    "Вот что я умею:\n\n"
    "/remind <время> <текст> — напомнить. Время: 30s, 10m, 1h30m, 2ч\n"
    "/todo <текст> — добавить задачу\n"
    "/list — показать задачи\n"
    "/done <номер> — отметить задачу выполненной\n"
    "/clear — очистить список задач\n"
    "/roll [N] — случайное число от 1 до N (по умолчанию 6)\n"
    "/help — эта справка"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    name = update.effective_user.first_name if update.effective_user else "друг"
    await update.message.reply_text(f"Привет, {name}! 👋\n\n{HELP_TEXT}")


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT)


async def _send_reminder(context: ContextTypes.DEFAULT_TYPE) -> None:
    job = context.job
    await context.bot.send_message(job.chat_id, f"⏰ Напоминание: {job.data}")


async def remind(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if len(context.args) < 2:
        await update.message.reply_text("Пример: /remind 10m выключить чайник")
        return
    seconds = parse_duration(context.args[0])
    if seconds is None:
        await update.message.reply_text(
            "Не понял время. Примеры: 30s, 10m, 1h30m, 2ч"
        )
        return
    text = " ".join(context.args[1:])
    context.job_queue.run_once(
        _send_reminder, seconds, chat_id=update.effective_chat.id, data=text
    )
    await update.message.reply_text(f"✅ Напомню через {format_duration(seconds)}")


async def todo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text("Пример: /todo купить молоко")
        return
    n = todos.add(update.effective_chat.id, text)
    await update.message.reply_text(f"📝 Добавил задачу №{n}")


async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    items = todos.list(update.effective_chat.id)
    if not items:
        await update.message.reply_text("Список задач пуст 🎉")
        return
    lines = [f"{i}. {item}" for i, item in enumerate(items, 1)]
    await update.message.reply_text("📋 Твои задачи:\n" + "\n".join(lines))


async def done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Пример: /done 2")
        return
    item = todos.remove(update.effective_chat.id, int(context.args[0]))
    if item is None:
        await update.message.reply_text("Нет задачи с таким номером")
        return
    await update.message.reply_text(f"✔️ Готово: {item}")


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    todos.clear(update.effective_chat.id)
    await update.message.reply_text("🧹 Список задач очищен")


async def roll(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    limit = 6
    if context.args and context.args[0].isdigit() and int(context.args[0]) > 0:
        limit = int(context.args[0])
    await update.message.reply_text(f"🎲 {random.randint(1, limit)}")


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Не знаю такую команду. Напиши /help")


def build_app(token: str) -> Application:
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("remind", remind))
    app.add_handler(CommandHandler("todo", todo))
    app.add_handler(CommandHandler("list", list_cmd))
    app.add_handler(CommandHandler("done", done))
    app.add_handler(CommandHandler("clear", clear))
    app.add_handler(CommandHandler("roll", roll))
    app.add_handler(MessageHandler(filters.COMMAND, unknown))
    return app


def main() -> None:
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("Не задан BOT_TOKEN. Скопируй .env.example в .env и впиши токен.")
    log.info("Бот запускается...")
    build_app(token).run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
