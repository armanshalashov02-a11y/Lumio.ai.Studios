import pytest

from utils import TodoStorage, format_duration, parse_duration


@pytest.mark.parametrize(
    "text, expected",
    [
        ("30s", 30),
        ("10m", 600),
        ("1h30m", 5400),
        ("2ч", 7200),
        ("1д", 86400),
        ("1H 5M", 3900),
    ],
)
def test_parse_duration_ok(text, expected):
    assert parse_duration(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "10", "10x", "0m", "m10", "5m abc"])
def test_parse_duration_bad(text):
    assert parse_duration(text) is None


def test_format_duration():
    assert format_duration(5400) == "1 ч 30 мин"
    assert format_duration(45) == "45 сек"
    assert format_duration(0) == "0 сек"


def test_todo_storage(tmp_path):
    path = tmp_path / "todos.json"
    store = TodoStorage(path)
    assert store.add(1, "купить молоко") == 1
    assert store.add(1, "позвонить маме") == 2
    assert store.list(1) == ["купить молоко", "позвонить маме"]
    assert store.list(2) == []

    # данные переживают перезапуск
    assert TodoStorage(path).list(1) == ["купить молоко", "позвонить маме"]

    assert store.remove(1, 5) is None
    assert store.remove(1, 1) == "купить молоко"
    assert store.list(1) == ["позвонить маме"]

    store.clear(1)
    assert store.list(1) == []
