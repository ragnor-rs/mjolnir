from __future__ import annotations

import json
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

MONTH_FILE = re.compile(r"^\d{4}-\d{2}\.jsonl$")
OUTCOMES = ("tool", "text", "nothing", "unread", "pending")

# Every reason an arm can give, by arm. The grammar arm's are its pattern's own group names, and
# `check_reply_defers_nothing.py --self-test` holds the two lists to each other.
REASONS: dict[str, tuple[str, ...]] = {
    "goal": ("open_goal",),
    "entry": ("no_next_leg",),
    # No arm gives `claim_held`: records written while a held claim was itself asked for a save
    # carry it, and a name left out of this list is printed as unnamed.
    "save": ("uncommitted_changes", "landed_unsaved", "claim_held", "tree_unread", "store_unread",
             "claims_unread"),
    "window": ("past_threshold", "window_unread"),
    "grammar": (
        "open_item", "deliberately", "stated_plainly", "left_later", "left_undone", "left_out",
        "left_open", "what_is_left", "left_unfixed", "next_step", "follow_up", "yet_to",
        "remains_to", "out_of_scope", "later_pass", "later_session", "say_the_word", "tell_me",
        "if_you_want", "have_not", "which_have_not", "work_still_open", "you_could",
        "would_run_again", "would_fix", "source_marker", "open_items_section",
        "still_open_section", "leftover_handed", "leftover_asked"),
}
ARMS: tuple[str, ...] = tuple(REASONS)
# The model a harness writes on a record that is no request, carrying zero usage.
SYNTHETIC = "<synthetic>"
Event = dict[str, object]


@dataclass
class HandBack:
    """One hand-back, folded out of every line written about it."""

    id: str
    at: datetime
    session: str
    turn: str
    transcript: str
    arms: dict[str, list[str]]
    outcome: str | None = None
    # By arm: whether it was judged right, and by whom. The last verdict written stands.
    verdicts: dict[str, tuple[bool, str]] = field(default_factory=dict)


def _object(loaded: object) -> Event | None:
    if isinstance(loaded, dict):
        pairs: Event = loaded
        return pairs
    return None


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _list(value: object) -> list[object]:
    if isinstance(value, list):
        items: list[object] = value
        return items
    return []


def _moment(value: object) -> datetime | None:
    """The time `value` states with its zone, or None. ⚠️ A trailing Z is spelled out, because the
    interpreter a hook runs on may be one whose parser refuses it."""
    text = _text(value)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        at = datetime.fromisoformat(text)
    except ValueError:
        return None
    return at if at.tzinfo is not None else None


def _months(where: Path) -> list[Path]:
    return sorted(path for path in where.iterdir() if MONTH_FILE.match(path.name))


def events(where: Path) -> tuple[list[Event], int]:
    """Every event the store holds in order, and how many lines did not parse. Raises OSError.

    A store that does not exist holds none; one that cannot be read is never an empty one.
    """
    if not os.path.lexists(where):
        return [], 0
    found: list[Event] = []
    torn = 0
    for path in _months(where):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                loaded: object = json.loads(line)
            except ValueError:
                torn += 1
                continue
            event = _object(loaded)
            if event is None:
                torn += 1
            else:
                found.append(event)
    return found, torn


def _when(back: HandBack) -> datetime:
    return back.at


def fold(read: Sequence[Event]) -> list[HandBack]:
    """The hand-backs `read` holds, oldest first, each with its outcome and its verdicts."""
    kept: dict[str, HandBack] = {}
    for event in read:
        name, kind = _text(event.get("id")), event.get("event")
        back = kept.get(name)
        if kind == "handed":
            at = _moment(event.get("at"))
            arms = {arm: [_text(one) for one in _list(reasons)]
                    for arm, reasons in (_object(event.get("arms")) or {}).items()}
            if not name or at is None:
                continue
            if back is None:
                kept[name] = HandBack(name, at, _text(event.get("session")),
                                      _text(event.get("turn")), _text(event.get("transcript")),
                                      arms)
            else:
                back.arms.update(arms)
        elif back is not None and kind == "outcome" and event.get("outcome") in OUTCOMES:
            back.outcome = _text(event.get("outcome"))
        elif back is not None and kind == "judged" and isinstance(event.get("right"), bool):
            back.verdicts[_text(event.get("arm"))] = (event.get("right") is True,
                                                      _text(event.get("by")))
    return sorted(kept.values(), key=_when)
