"""Проверка сценариев с кнопками на поддельных объектах Telegram."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import bot
import keyboards as kb
from utils import TodoStorage

CHAT = 42


@pytest.fixture(autouse=True)
def fresh_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(bot, "todos", TodoStorage(tmp_path / "todos.json"))


def make_context(args=None):
    return SimpleNamespace(user_data={}, args=args or [], job_queue=MagicMock())


def text_update(text):
    message = SimpleNamespace(text=text, reply_text=AsyncMock())
    return SimpleNamespace(
        message=message,
        effective_chat=SimpleNamespace(id=CHAT),
        effective_user=SimpleNamespace(first_name="Тест"),
    ), message


def callback_update(data, message_text=""):
    query = SimpleNamespace(
        data=data,
        message=SimpleNamespace(
            chat=SimpleNamespace(id=CHAT), text=message_text, reply_text=AsyncMock()
        ),
        answer=AsyncMock(),
        edit_message_text=AsyncMock(),
    )
    return SimpleNamespace(callback_query=query), query


def run(coro):
    return asyncio.run(coro)


def last_reply(message):
    return message.reply_text.call_args.args[0]


def test_start_shows_menu():
    update, msg = text_update("/start")
    run(bot.start(update, make_context()))
    assert msg.reply_text.call_args.kwargs["reply_markup"].keyboard


def test_reminder_with_preset_button():
    ctx = make_context()

    update, msg = text_update(kb.BTN_REMIND)
    run(bot.on_text(update, ctx))
    assert "О чём напомнить" in last_reply(msg)

    update, msg = text_update("выключить чайник")
    run(bot.on_text(update, ctx))
    assert "Когда напомнить" in last_reply(msg)

    update, query = callback_update("rem:900")
    run(bot.on_callback(update, ctx))
    ctx.job_queue.run_once.assert_called_once()
    _, kwargs = ctx.job_queue.run_once.call_args
    assert ctx.job_queue.run_once.call_args.args[1] == 900
    assert kwargs["data"] == "выключить чайник"
    assert "15 мин" in query.edit_message_text.call_args.args[0]
    assert ctx.user_data == {}


def test_reminder_with_custom_time():
    ctx = make_context()
    run(bot.on_text(text_update(kb.BTN_REMIND)[0], ctx))
    run(bot.on_text(text_update("позвонить")[0], ctx))
    run(bot.on_callback(callback_update("rem:custom")[0], ctx))

    update, msg = text_update("абв")
    run(bot.on_text(update, ctx))
    assert "Не понял" in last_reply(msg)
    ctx.job_queue.run_once.assert_not_called()

    update, msg = text_update("1h30m")
    run(bot.on_text(update, ctx))
    assert ctx.job_queue.run_once.call_args.args[1] == 5400
    assert "1 ч 30 мин" in last_reply(msg)


def test_cancel_resets_state():
    ctx = make_context()
    run(bot.on_text(text_update(kb.BTN_TODO_ADD)[0], ctx))
    run(bot.on_callback(callback_update("cancel")[0], ctx))
    assert ctx.user_data == {}

    update, msg = text_update("просто текст")
    run(bot.on_text(update, ctx))
    assert bot.todos.list(CHAT) == []


def test_todo_add_list_done_clear():
    ctx = make_context()
    for task in ["купить молоко", "позвонить маме"]:
        run(bot.on_text(text_update(kb.BTN_TODO_ADD)[0], ctx))
        run(bot.on_text(text_update(task)[0], ctx))
    assert bot.todos.list(CHAT) == ["купить молоко", "позвонить маме"]

    update, msg = text_update(kb.BTN_TODO_LIST)
    run(bot.on_text(update, ctx))
    markup = msg.reply_text.call_args.kwargs["reply_markup"]
    labels = [b.text for row in markup.inline_keyboard for b in row]
    assert labels == ["✅ 1", "✅ 2", "🧹 Очистить всё"]

    update, query = callback_update("done:1")
    run(bot.on_callback(update, ctx))
    assert bot.todos.list(CHAT) == ["позвонить маме"]
    assert "Выполнено: купить молоко" in query.edit_message_text.call_args.args[0]

    # повторное нажатие по устаревшей кнопке не ломает бота
    update, query = callback_update("done:5")
    run(bot.on_callback(update, ctx))
    assert bot.todos.list(CHAT) == ["позвонить маме"]

    run(bot.on_callback(callback_update("clear:yes")[0], ctx))
    assert bot.todos.list(CHAT) == []


def test_snooze_uses_reminder_text():
    ctx = make_context()
    update, query = callback_update("snooze", bot.REMINDER_PREFIX + "выпить воды")
    run(bot.on_callback(update, ctx))
    assert ctx.job_queue.run_once.call_args.kwargs["data"] == "выпить воды"
    assert ctx.job_queue.run_once.call_args.args[1] == bot.SNOOZE_SECONDS


def test_roll_button():
    update, query = callback_update("roll:20")
    run(bot.on_callback(update, make_context()))
    text = query.edit_message_text.call_args.args[0]
    assert 1 <= int(text.rsplit(" ", 1)[1]) <= 20


def test_all_callback_data_fits_telegram_limit():
    markups = [
        kb.remind_time_keyboard(),
        kb.todo_list_keyboard(50),
        kb.dice_keyboard(),
        kb.clear_confirm_keyboard(),
        kb.cancel_keyboard(),
    ]
    for markup in markups:
        for row in markup.inline_keyboard:
            for button in row:
                assert len(button.callback_data.encode()) <= 64
