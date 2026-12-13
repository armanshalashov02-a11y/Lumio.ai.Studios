"""Telegram-бот с кнопками: напоминания, список задач и кубик."""

import logging
import os
import random

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import keyboards as kb
from utils import TodoStorage, format_duration, parse_duration

load_dotenv()

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger(__name__)

todos = TodoStorage(os.getenv("TODO_FILE", "todos.json"))

# Чего бот ждёт от пользователя следующим сообщением (хранится в user_data["state"])
STATE_REMIND_TEXT = "remind_text"  # текст напоминания
STATE_REMIND_TIME = "remind_time"  # своё время для напоминания
STATE_TODO = "todo"  # текст новой задачи

REMINDER_PREFIX = "⏰ Напоминание: "
SNOOZE_SECONDS = 10 * 60

HELP_TEXT = (
    "Пользуйся кнопками внизу экрана 👇\n\n"
    f"{kb.BTN_REMIND} — напомню о чём угодно через нужное время\n"
    f"{kb.BTN_TODO_ADD} — запишу задачу в список\n"
    f"{kb.BTN_TODO_LIST} — покажу задачи, отмечай выполненные кнопками\n"
    f"{kb.BTN_ROLL} — брошу кубик\n\n"
    "Текстовые команды тоже работают: /remind 10m текст, /todo текст, /list, /roll"
)


# ---------- общие действия ----------


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.clear()
    name = update.effective_user.first_name if update.effective_user else "друг"
    await update.message.reply_text(
        f"Привет, {name}! 👋\n\n{HELP_TEXT}", reply_markup=kb.main_menu()
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT, reply_markup=kb.main_menu())


def _schedule_reminder(
    context: ContextTypes.DEFAULT_TYPE, chat_id: int, seconds: int, text: str
) -> None:
    context.job_queue.run_once(_send_reminder, seconds, chat_id=chat_id, data=text)


async def _send_reminder(context: ContextTypes.DEFAULT_TYPE) -> None:
    job = context.job
    markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton("😴 Отложить на 10 мин", callback_data="snooze")]]
    )
    await context.bot.send_message(
        job.chat_id, REMINDER_PREFIX + job.data, reply_markup=markup
    )


# ---------- напоминания ----------


async def ask_reminder_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.clear()
    context.user_data["state"] = STATE_REMIND_TEXT
    await update.message.reply_text(
        "О чём напомнить? Напиши текст.", reply_markup=kb.cancel_keyboard()
    )


async def remind_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/remind 10m текст — быстрый вариант; без аргументов — через кнопки."""
    if len(context.args) >= 2 and (seconds := parse_duration(context.args[0])):
        text = " ".join(context.args[1:])
        _schedule_reminder(context, update.effective_chat.id, seconds, text)
        await update.message.reply_text(f"✅ Напомню через {format_duration(seconds)}")
        return
    await ask_reminder_text(update, context)


# ---------- задачи ----------


def _todo_list_view(chat_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    items = todos.list(chat_id)
    if not items:
        return "Список задач пуст 🎉", None
    lines = [f"{i}. {item}" for i, item in enumerate(items, 1)]
    text = "📋 Твои задачи:\n" + "\n".join(lines) + "\n\nНажми ✅ с номером, когда сделаешь."
    return text, kb.todo_list_keyboard(len(items))


async def ask_todo_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.clear()
    context.user_data["state"] = STATE_TODO
    await update.message.reply_text(
        "Что нужно сделать? Напиши задачу.", reply_markup=kb.cancel_keyboard()
    )


async def todo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = " ".join(context.args).strip()
    if not text:
        await ask_todo_text(update, context)
        return
    await _add_todo(update, text)


async def _add_todo(update: Update, text: str) -> None:
    n = todos.add(update.effective_chat.id, text)
    markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton("📋 Показать список", callback_data="list")]]
    )
    await update.message.reply_text(f"📝 Добавил задачу №{n}", reply_markup=markup)


async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text, markup = _todo_list_view(update.effective_chat.id)
    await update.message.reply_text(text, reply_markup=markup)


# ---------- кубик ----------


async def roll_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if context.args and context.args[0].isdigit() and int(context.args[0]) > 0:
        limit = int(context.args[0])
        await update.message.reply_text(
            f"🎲 {random.randint(1, limit)}", reply_markup=kb.dice_keyboard()
        )
        return
    await update.message.reply_text("Какой кубик бросить?", reply_markup=kb.dice_keyboard())


# ---------- обычный текст ----------


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text.strip()

    # Кнопки главного меню работают всегда и сбрасывают незаконченное действие
    if text in kb.MENU_BUTTONS:
        context.user_data.clear()
        if text == kb.BTN_REMIND:
            await ask_reminder_text(update, context)
        elif text == kb.BTN_TODO_ADD:
            await ask_todo_text(update, context)
        elif text == kb.BTN_TODO_LIST:
            await list_cmd(update, context)
        elif text == kb.BTN_ROLL:
            await update.message.reply_text(
                "Какой кубик бросить?", reply_markup=kb.dice_keyboard()
            )
        else:
            await help_cmd(update, context)
        return

    state = context.user_data.get("state")

    if state == STATE_REMIND_TEXT:
        context.user_data["remind_text"] = text
        context.user_data["state"] = None
        await update.message.reply_text(
            "Когда напомнить?", reply_markup=kb.remind_time_keyboard()
        )
    elif state == STATE_REMIND_TIME:
        seconds = parse_duration(text)
        if seconds is None:
            await update.message.reply_text(
                "Не понял время 🤔 Примеры: 30s, 10m, 1h30m, 2ч, 1д",
                reply_markup=kb.cancel_keyboard(),
            )
            return
        reminder = context.user_data.get("remind_text", "")
        context.user_data.clear()
        _schedule_reminder(context, update.effective_chat.id, seconds, reminder)
        await update.message.reply_text(
            f"✅ Напомню через {format_duration(seconds)}: {reminder}",
            reply_markup=kb.main_menu(),
        )
    elif state == STATE_TODO:
        context.user_data.clear()
        await _add_todo(update, text)
    else:
        await update.message.reply_text(
            "Выбери действие кнопками внизу 👇", reply_markup=kb.main_menu()
        )


# ---------- нажатия на кнопки под сообщениями ----------


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    data = query.data or ""
    chat_id = query.message.chat.id

    if data == "cancel":
        context.user_data.clear()
        await query.answer("Отменено")
        await query.edit_message_text("❌ Отменено")

    elif data.startswith("rem:"):
        reminder = context.user_data.get("remind_text")
        if not reminder:
            await query.answer("Начни заново: нажми «⏰ Напоминание»", show_alert=True)
            return
        value = data.split(":", 1)[1]
        if value == "custom":
            context.user_data["state"] = STATE_REMIND_TIME
            await query.answer()
            await query.edit_message_text(
                "Напиши, через сколько напомнить.\nПримеры: 30s, 10m, 1h30m, 2ч, 1д",
                reply_markup=kb.cancel_keyboard(),
            )
            return
        seconds = int(value)
        context.user_data.clear()
        _schedule_reminder(context, chat_id, seconds, reminder)
        await query.answer("Готово!")
        await query.edit_message_text(
            f"✅ Напомню через {format_duration(seconds)}: {reminder}"
        )

    elif data == "snooze":
        text = query.message.text or ""
        reminder = text.removeprefix(REMINDER_PREFIX)
        _schedule_reminder(context, chat_id, SNOOZE_SECONDS, reminder)
        await query.answer("Отложено на 10 минут")
        await query.edit_message_text(
            f"😴 Отложено на {format_duration(SNOOZE_SECONDS)}: {reminder}"
        )

    elif data == "list":
        await query.answer()
        text, markup = _todo_list_view(chat_id)
        await query.message.reply_text(text, reply_markup=markup)

    elif data.startswith("done:"):
        item = todos.remove(chat_id, int(data.split(":", 1)[1]))
        await query.answer(f"✔️ Готово: {item}" if item else "Эта задача уже удалена")
        text, markup = _todo_list_view(chat_id)
        if item:
            text = f"✔️ Выполнено: {item}\n\n{text}"
        await query.edit_message_text(text, reply_markup=markup)

    elif data == "clear:ask":
        await query.answer()
        await query.edit_message_text(
            "Точно удалить все задачи?", reply_markup=kb.clear_confirm_keyboard()
        )

    elif data == "clear:yes":
        todos.clear(chat_id)
        await query.answer("Очищено")
        await query.edit_message_text("🧹 Список задач очищен")

    elif data == "clear:no":
        await query.answer()
        text, markup = _todo_list_view(chat_id)
        await query.edit_message_text(text, reply_markup=markup)

    elif data.startswith("roll:"):
        limit = int(data.split(":", 1)[1])
        result = random.randint(1, limit)
        await query.answer(f"Выпало {result}")
        await query.edit_message_text(
            f"🎲 Кубик 1–{limit}: выпало {result}", reply_markup=kb.dice_keyboard()
        )

    else:
        await query.answer()


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Не знаю такую команду. Пользуйся кнопками 👇", reply_markup=kb.main_menu()
    )


def build_app(token: str) -> Application:
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("remind", remind_cmd))
    app.add_handler(CommandHandler("todo", todo_cmd))
    app.add_handler(CommandHandler("list", list_cmd))
    app.add_handler(CommandHandler("roll", roll_cmd))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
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
