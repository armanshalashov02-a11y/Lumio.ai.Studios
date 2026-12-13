"""Вспомогательные функции: разбор времени и хранение задач."""

import json
import re
from pathlib import Path

_UNITS = {"s": 1, "с": 1, "m": 60, "м": 60, "h": 3600, "ч": 3600, "d": 86400, "д": 86400}
_DURATION_RE = re.compile(r"(\d+)\s*([smhdсмчд])", re.IGNORECASE)


def parse_duration(text: str) -> int | None:
    """Переводит строку вида '10m', '1h30m', '2ч' в секунды.

    Возвращает None, если строка не похожа на длительность.
    """
    text = re.sub(r"\s+", "", text).lower()
    if not text:
        return None
    pos = 0
    total = 0
    for match in _DURATION_RE.finditer(text):
        if match.start() != pos:
            return None
        total += int(match.group(1)) * _UNITS[match.group(2)]
        pos = match.end()
    if pos != len(text) or total == 0:
        return None
    return total


def format_duration(seconds: int) -> str:
    """Человекочитаемая длительность: 5400 -> '1 ч 30 мин'."""
    parts = []
    for size, name in ((86400, "д"), (3600, "ч"), (60, "мин"), (1, "сек")):
        value, seconds = divmod(seconds, size)
        if value:
            parts.append(f"{value} {name}")
    return " ".join(parts) or "0 сек"


class TodoStorage:
    """Списки задач по чатам, хранятся в JSON-файле."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._data: dict[str, list[str]] = {}
        if self.path.exists():
            self._data = json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self) -> None:
        self.path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def list(self, chat_id: int) -> list[str]:
        return list(self._data.get(str(chat_id), []))

    def add(self, chat_id: int, item: str) -> int:
        items = self._data.setdefault(str(chat_id), [])
        items.append(item)
        self._save()
        return len(items)

    def remove(self, chat_id: int, number: int) -> str | None:
        """Удаляет задачу по номеру (с 1). Возвращает её текст или None."""
        items = self._data.get(str(chat_id), [])
        if not 1 <= number <= len(items):
            return None
        item = items.pop(number - 1)
        self._save()
        return item

    def clear(self, chat_id: int) -> None:
        self._data.pop(str(chat_id), None)
        self._save()
