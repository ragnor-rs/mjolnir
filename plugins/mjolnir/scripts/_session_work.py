from __future__ import annotations

import contextlib
import fcntl
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import holder  # noqa: E402

CITATION = "schema § 11 → A session at work is kept awake, and resumed after a lost connection"
MIN_CHARGE = "context.keep_awake.min_charge"
ATTEMPTS = "context.resume.attempts"
PID_VARIABLE = "CLAUDE_PID"
STATE_DIR = "awake"
KEPT_DAYS = 30
DAY_SECONDS = 86400
PS_SECONDS = 5
UNREAD_QUESTION = "a question that could not be read back"

WORKING, ENDED = "working", "ended"

State = dict[str, object]


class StateUnread(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    min_charge: int | None = None
    attempts: int | None = None

    @property
    def off(self) -> bool:
        return self.min_charge is None and self.attempts is None


@dataclass(frozen=True)
class Claim:
    items: tuple[str, ...]
    lease: float
    unread: bool
    ended: bool = False

    @property
    def held(self) -> bool:
        return bool(self.items)


def text(value: object) -> str:
    return value if isinstance(value, str) else ""


def number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return float(value)


def whole(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def block(value: object) -> dict[str, object]:
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def items(value: object) -> list[object]:
    if isinstance(value, list):
        found: list[object] = value
        return found
    return []


def state_path(root: str | Path, session: str) -> Path | None:
    kept = holder.sessions_path(root, session)
    return kept.parent.parent / STATE_DIR / kept.name if kept is not None else None


def read_state(path: Path) -> State:
    try:
        written = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError) as error:
        raise StateUnread(f"{path}: {error}") from error
    try:
        loaded: object = json.loads(written)
    except ValueError as error:
        raise StateUnread(f"{path}: {error}") from error
    if not isinstance(loaded, dict):
        raise StateUnread(f"{path} holds no mapping")
    return block(loaded)


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{path}.lock", "a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


def change_state(path: Path, edit: Callable[[State], None], *, afresh: bool = False) -> State:
    with _locked(path):
        try:
            state = read_state(path)
        except StateUnread:
            if not afresh:
                raise
            state = {"interrupted_question": UNREAD_QUESTION}
        before = json.dumps(state, sort_keys=True)
        edit(state)
        if json.dumps(state, sort_keys=True) != before:
            scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
            scratch.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
            os.replace(scratch, path)
    return state


def sweep(folder: Path, now: float) -> None:
    for one in folder.glob("*"):
        with contextlib.suppress(OSError):
            if now - one.stat().st_mtime > KEPT_DAYS * DAY_SECONDS:
                one.unlink()


def claim_of(session: str, root: str | Path) -> Claim:
    flight = holder.in_flight(session, root)
    found: list[str] = []
    lease, ended = 0.0, False
    for one in flight.held:
        place = holder.record_path(one.tree) if one.tree else None
        record = (holder.read_record(place) if place is not None else None) or {}
        if text(record.get("ended")):
            ended = True
            continue
        found.append(one.item)
        moment = holder._moment(record.get("lease"))
        lease = max(lease, moment.timestamp() if moment is not None else 0)
    return Claim(tuple(found), lease, bool(flight.unread), ended)


def started_at(pid: int) -> str | None:
    try:
        ran = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True,
                             text=True, timeout=PS_SECONDS, check=False,
                             env={**os.environ, "LC_ALL": "C", "TZ": "UTC"})
    except (OSError, subprocess.SubprocessError):
        return None
    return " ".join(ran.stdout.split())


def there(pid: int) -> bool:
    if pid <= 1:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        pass
    return True


def same_process(pid: int, started: str) -> bool:
    if not there(pid):
        return False
    read = started_at(pid)
    return read is None or read == started


def process(value: object) -> tuple[int, str]:
    kept = block(value)
    return whole(kept.get("pid")) or 0, text(kept.get("started"))


def runs(value: object) -> bool:
    pid, started = process(value)
    return bool(pid) and same_process(pid, started)


def described(pid: int) -> dict[str, object]:
    return {"pid": pid, "started": started_at(pid) or ""}


def client_pid(env: Mapping[str, str] | None = None) -> int:
    stated = (os.environ if env is None else env).get(PID_VARIABLE, "").strip()
    return int(stated) if stated.isdigit() else 0


def _stamp_of(path: str) -> list[int] | None:
    try:
        found = os.stat(path)
    except OSError:
        return None
    return [found.st_mtime_ns, found.st_size]


def read_settings(cwd: str) -> tuple[Settings, str]:
    import config as reader  # noqa: PLC0415

    root = reader.hook_root(cwd)
    loaded, _stop = reader.read_or_why(root)
    path = os.path.join(root, reader.CONFIG_PATH)
    if loaded is None:
        return Settings(), path
    return Settings(whole(loaded.get(MIN_CHARGE)), whole(loaded.get(ATTEMPTS))), path


def settings_for(path: Path, cwd: str,
                 read: Callable[[str], tuple[Settings, str]] = read_settings) -> Settings:
    try:
        kept = block(read_state(path).get("settings"))
    except StateUnread:
        kept = {}
    source = text(kept.get("path"))
    if source and kept.get("cwd") == cwd and kept.get("stamp") == _stamp_of(source):
        return Settings(whole(kept.get("min_charge")), whole(kept.get("attempts")))
    found, source = read(cwd)

    def keep(state: State) -> None:
        state["settings"] = {"cwd": cwd, "path": source, "stamp": _stamp_of(source),
                             "min_charge": found.min_charge, "attempts": found.attempts}

    change_state(path, keep, afresh=True)
    return found


def payload_from(source: str) -> dict[str, object]:
    try:
        loaded: object = json.loads(source or "{}")
    except ValueError:
        return {}
    return block(loaded)


def said_once(path: Path, fact: str) -> bool:
    first: list[str] = []

    def keep(state: State) -> None:
        said = items(state.get("said"))
        if fact not in said:
            first.append(fact)
            state["said"] = [*said, fact]

    change_state(path, keep, afresh=True)
    return bool(first)


def typed_prompts(transcript: str) -> int | None:
    import entering  # noqa: PLC0415
    import found_work  # noqa: PLC0415

    try:
        with open(transcript, encoding="utf-8", errors="replace") as handle:
            lines = handle.readlines()
    except OSError:
        return None
    return len(found_work.typed_prompts(entering.records(lines)))


def another_turn(state: State, payload: dict[str, object]) -> bool:
    now, failed = text(state.get("prompt")), text(payload.get("prompt_id"))
    return bool(now and failed and now != failed)


def still_interrupted(state: State) -> str:
    question = text(state.get("interrupted_question"))
    before = whole(state.get("interrupted_typed"))
    if not question or before is None:
        return question
    typed = typed_prompts(text(state.get("transcript")))
    return "" if typed is not None and typed > before else question


def interrupted_question(session: str, root: str | Path) -> str:
    path = state_path(root, session) if session else None
    if path is None:
        return ""
    try:
        return still_interrupted(read_state(path))
    except StateUnread:
        return UNREAD_QUESTION


def now() -> float:
    return time.time()
