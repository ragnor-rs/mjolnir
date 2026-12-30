from __future__ import annotations

import re
from typing import Iterable, Optional, Sequence, TypedDict

CITATION = "schema.md § 41 → A criterion only a deploy target can answer"
HOLD_MARK = "<!-- mjolnir:held-criteria -->"
READING_MARK = "<!-- mjolnir:held-reading -->"
PASS, FAIL = "pass", "fail"
SESSIONS = "sessions"
VERDICTS = (PASS, FAIL)
HOLD_COLUMNS = ("id", "criterion", "read on", "read by")
READING_COLUMNS = ("id", "verdict", "reading", "by")
PIPE, PIPE_ESCAPED = "|", "\\|"


class Held(TypedDict):
    """One criterion a hold names, and who wrote the hold."""

    id: str
    criterion: str
    target: str
    reader: str
    author: str


class Reading(TypedDict):
    """One reading of a held criterion, from a comment its hold's author wrote."""

    id: str
    verdict: str
    reading: str
    by: str


class Record(TypedDict):
    """What the item's comments hold: every held criterion, the readings, what is unread, and the
    old rows for a figure over later sessions, which hold nothing."""

    held: list[Held]
    retired: list[Held]
    readings: list[Reading]
    unread: list[Held]


def _cell(text: str) -> str:
    return " ".join(text.split()).replace(PIPE, PIPE_ESCAPED)


def _rows(body: str, columns: Sequence[str]) -> list[dict[str, str]]:
    """The rows of the one table under `columns`, unescaped; a short row is kept empty."""
    found: list[dict[str, str]] = []
    reading = False
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped.startswith(PIPE):
            reading = False
            continue
        split: list[str] = re.split(r"(?<!\\)\|", stripped.strip(PIPE))
        cells = [one.strip().replace(PIPE_ESCAPED, PIPE) for one in split]
        if tuple(cells) == tuple(columns):
            reading = True
            continue
        if not reading or set("".join(cells)) <= set("-: "):
            continue
        found.append(dict(zip(columns, cells + [""] * (len(columns) - len(cells)))))
    return found


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _mapping(value: object) -> dict[str, object]:
    """`value` where it is a mapping, else an empty one."""
    if isinstance(value, dict):
        mapping: dict[str, object] = value
        return mapping
    return {}


def _members(value: object) -> list[object]:
    """`value` where it is a list, else an empty one."""
    if isinstance(value, list):
        members: list[object] = value
        return members
    return []


def any_reading(comments: Iterable[object]) -> bool:
    return any(_text(_mapping(one).get("body")).strip().startswith(READING_MARK)
               for one in comments)


def parse(comments: Iterable[object], trusted: Optional[str] = None) -> Record:
    """Every held criterion and every counted reading, in the order the comments were written.

    ⛔ **A comment counts only from `trusted`**, the identity the tracker authenticates as — the
    procedure's own credential, which wrote every hold and reading this carrier wrote. A look-alike
    from anyone else neither holds nor clears. Where the identity could not be read (`None`), a
    hold from anyone is kept and no reading counts: the direction that fails safe is the item held.
    A row held on later sessions goes to `retired`, where no reading counts and nothing is unread.
    """
    held: list[Held] = []
    retired: list[Held] = []
    readings: list[Reading] = []
    entries = [_mapping(one) for one in comments]
    for entry in entries:
        body = _text(entry.get("body")).strip()
        author = _text(entry.get("author"))
        if not body.startswith(HOLD_MARK) or (trusted is not None and author != trusted):
            continue
        for row in _rows(body, HOLD_COLUMNS):
            if row["id"] and row["criterion"]:
                kept = retired if row["read on"] == SESSIONS else held
                kept.append({"id": row["id"], "criterion": row["criterion"],
                             "target": row["read on"], "reader": row["read by"],
                             "author": author})
    for entry in entries:
        body = _text(entry.get("body")).strip()
        author = _text(entry.get("author"))
        if trusted is None or author != trusted or not body.startswith(READING_MARK):
            continue
        for row in _rows(body, READING_COLUMNS):
            if row["verdict"] in VERDICTS and any(h["id"] == row["id"] for h in held):
                readings.append({"id": row["id"], "verdict": row["verdict"],
                                 "reading": row["reading"], "by": row["by"]})
    latest = {one["id"]: one["verdict"] for one in readings}
    unread = [h for h in held if latest.get(h["id"]) != PASS]
    return {"held": held, "retired": retired, "readings": readings, "unread": unread}
