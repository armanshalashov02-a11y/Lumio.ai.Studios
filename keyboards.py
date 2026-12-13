"""Клавиатуры (кнопки) бота."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup

# Тексты кнопок главного меню
BTN_REMIND = "⏰ Напоминание"
BTN_TODO_ADD = "📝 Добавить задачу"
BTN_TODO_LIST = "📋 Мои задачи"
BTN_ROLL = "🎲 Кубик"
BTN_HELP = "❓ Помощь"

MENU_BUTTONS = {BTN_REMIND, BTN_TODO_ADD, BTN_TODO_LIST, BTN_ROLL, BTN_HELP}

# Варианты времени для напоминания: (подпись, секунды)
REMIND_PRESETS = [
    ("5 мин", 5 * 60),
    ("15 мин", 15 * 60),
    ("30 мин", 30 * 60),
    ("1 час", 3600),
    ("3 часа", 3 * 3600),
    ("Завтра", 24 * 3600),
]

DICE = [6, 20, 100]


def main_menu() -> ReplyKeyboardMarkup:
    """Постоянное меню внизу экрана."""
    return ReplyKeyboardMarkup(
        [
            [BTN_REMIND, BTN_TODO_ADD],
            [BTN_TODO_LIST, BTN_ROLL],
            [BTN_HELP],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Выбери действие 👇",
    )


def cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("❌ Отмена", callback_data="cancel")]])


def remind_time_keyboard() -> InlineKeyboardMarkup:
    """Кнопки выбора времени напоминания, по три в ряд."""
    buttons = [
        InlineKeyboardButton(label, callback_data=f"rem:{seconds}")
        for label, seconds in REMIND_PRESETS
    ]
    rows = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    rows.append([InlineKeyboardButton("✏️ Своё время", callback_data="rem:custom")])
    rows.append([InlineKeyboardButton("❌ Отмена", callback_data="cancel")])
    return InlineKeyboardMarkup(rows)


def todo_list_keyboard(count: int) -> InlineKeyboardMarkup | None:
    """Кнопка «✅ N» на каждую задачу + «Очистить всё»."""
    if count == 0:
        return None
    buttons = [
        InlineKeyboardButton(f"✅ {i}", callback_data=f"done:{i}") for i in range(1, count + 1)
    ]
    rows = [buttons[i : i + 5] for i in range(0, len(buttons), 5)]
    rows.append([InlineKeyboardButton("🧹 Очистить всё", callback_data="clear:ask")])
    return InlineKeyboardMarkup(rows)


def clear_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Да, очистить", callback_data="clear:yes"),
                InlineKeyboardButton("Нет", callback_data="clear:no"),
            ]
        ]
    )


def dice_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(f"🎲 1–{n}", callback_data=f"roll:{n}") for n in DICE]]
    )
