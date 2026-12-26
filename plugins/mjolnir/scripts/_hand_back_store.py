"""Where this clone's hand-backs are kept, and the write a `Stop` hook makes there."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _hand_backs import (  # noqa: E402
    Event, REASONS, _months, _text, events as events, fold as fold,
)

KIND = "stops"
KEEP_MONTHS = 6
# What a record may cost the hook that writes it: one git call, and the wait for the lock.
GIT_SECONDS = 1.0
LOCK_SECONDS = 0.5
LOCK_STEP = 0.02
RECORD_SECONDS = GIT_SECONDS + LOCK_SECONDS
LOCK = ".lock"
UNNAMED = "unnamed"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def store(cwd: str | None) -> Path | None:
    """Where this clone's hand-backs are kept, or None where `cwd` is in no repository."""
    import config  # noqa: PLC0415 -- the path is set at import time
    import ledger  # noqa: PLC0415

    if not cwd:
        return None
    common = config.common_directory(cwd, GIT_SECONDS)
    return Path(common) / ledger.RECORDS / KIND if common else None


def _append(where: Path, lines: Callable[[list[Event]], Sequence[Event]]) -> bool:
    """Append what `lines` answers over the events already kept; False where the lock was not taken.

    ⛔ Under one exclusive lock, because two `Stop` scripts write at once and a system promises no
    whole lines from appends that overlap. The wait is bounded, so a held lock loses a record and
    delays no stop. Raises OSError where the store cannot be written.
    """
    import fcntl  # noqa: PLC0415 -- a platform without it keeps no log, and says so to no hook

    where.mkdir(mode=0o700, parents=True, exist_ok=True)
    held = os.open(where / LOCK, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        deadline = time.monotonic() + LOCK_SECONDS
        while True:
            try:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    return False
                time.sleep(LOCK_STEP)
        added = lines(events(where)[0])
        if not added:
            return True
        path = where / f"{_now():%Y-%m}.jsonl"
        opened = not path.exists()
        text = "".join(json.dumps(event, sort_keys=True) + "\n" for event in added)
        if not opened and not path.read_bytes().endswith(b"\n"):
            text = "\n" + text
        handle = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        try:
            os.write(handle, text.encode("utf-8"))
        finally:
            os.close(handle)
        if opened:
            for old in _months(where)[:-KEEP_MONTHS]:
                with contextlib.suppress(OSError):
                    old.unlink()
        return True
    finally:
        os.close(held)


def record(payload: Mapping[str, object], script: str, arms: Mapping[str, Sequence[str]],
           answer: str) -> None:
    """Write one hand-back `script` is about to make. ⛔ Raises nothing and answers nothing.

    `answer` is `block`, or `context` where the hook only added text the session goes on for. Two
    scripts answering one stop share an identifier, taken over the session, the turn and the reply,
    so what they wrote folds into one hand-back naming both arms. An arm the latest one under it
    already names is handing back again, and opens the next.
    """
    try:
        cwd = _text(payload.get("cwd"))
        where = store(cwd)
        if where is None or not arms:
            return
        session = _text(payload.get("session_id"))
        turn = _text(payload.get("prompt_id"))
        reply = _text(payload.get("last_assistant_message"))
        digest = hashlib.sha256("\0".join((session, turn, reply)).encode("utf-8")).hexdigest()[:24]
        named = {arm if arm in REASONS else UNNAMED:
                 [one if one in REASONS.get(arm, ()) else UNNAMED
                  for one in dict.fromkeys(reasons, True)]
                 for arm, reasons in arms.items()}
        event: Event = {"event": "handed", "at": _now().isoformat(timespec="microseconds"),
                        "session": session, "turn": turn,
                        "transcript": _text(payload.get("transcript_path")),
                        "script": script, "arms": named, "answer": answer}

        def numbered(read: list[Event]) -> list[Event]:
            under = {one.id: one for one in fold(read) if one.id.startswith(digest + "-")}
            number = max(len(under), 1)
            latest = under.get(f"{digest}-{number}")
            if latest is not None and set(latest.arms) & set(named):
                number += 1
            return [{**event, "id": f"{digest}-{number}"}]

        _append(where, numbered)
    except Exception:  # noqa: BLE001 -- a log is never why a stop is answered otherwise
        return
