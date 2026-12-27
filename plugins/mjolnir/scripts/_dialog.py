from __future__ import annotations

DIALOG_CHARS = 1900


def dialog_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def whole_or(text: str, line: str, room: int) -> str:
    return text if dialog_length(text) <= room else line
