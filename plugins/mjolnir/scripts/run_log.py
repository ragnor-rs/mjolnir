#!/usr/bin/env python3
"""Keep a record of every skill, hook, script and agent call, and print one issue's timeline.

The rule is `plugins/mjolnir/config/schema.md § 11 -> The store, and when an in-tree store is safe`.
Every shipped script ends in `run`, which records the call and hands its answer on unchanged; `note`
is the hook arm for what is no script: agents, skills, questions put to the person, and turns.

⛔ **No text of anybody's is ever in it.** Names, results and reasons come out of the shipped tree
or out of the lists below, and anything else is written as `unnamed`. No prompt, command, output,
path or error message is kept.

⛔ **It changes no call's answer.** Whatever goes wrong with the log is swallowed here, and the
wait for its lock ends after `LOCK_SECONDS`.

The store is a directory a month under the clone's common git directory, a file per session in it,
kept six months. A call with no session, or in a project stating no configuration, keeps nothing.

Usage:
    run_log.py show --item N [--root DIR]    the issue's timeline over every session that held it
    run_log.py note                          the hook arm; prints nothing
    run_log.py --self-test

Exit status: 0 answered, 1 the store could not be read, 2 the call was not one of the above.
"""

from __future__ import annotations

import io
import json
import os
import re
import sys
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TextIO, TypeVar

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
PLUGIN_ROOT = HERE.parent
CARRIER = PLUGIN_ROOT / "hooks" / "hooks.json"
SURFACE = PLUGIN_ROOT / "config" / "schema.md"

CARRIER_CLASS = "utility"

SUITE = "MJOLNIR_SUITE"
KIND = "runs"
KEEP_MONTHS = 6
# The longest a call may wait for the log. `save_owed.py` budgets 9.5 s of a 10 s timeout.
LOCK_SECONDS = 0.1
LOCK_STEP = 0.005
# How much of an answer is held in memory to read its result from. None of it is written.
HELD_CHARS = 200_000
LONGEST = 5
SILENCE = timedelta(minutes=10)
# Past this a started call whose process number is in use is another process's number.
RUNNING_FOR = timedelta(days=1)

UNNAMED = "unnamed"
PLUGIN = "mjolnir:"
FIELDS = ("n", "at", "ms", "kind", "name", "session", "item", "result", "status", "reason",
          "agent", "call", "event")
STOPS = ("Stop", "SubagentStop")
TROUBLE = ("refused", "failed", "handed-back")
# The one flag whose value is a name of the shipped tree: a port's operation.
FOLLOWED = ("--invoke",)

MONTH = re.compile(r"^\d{4}-\d{2}$")
IDENTIFIER = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
ITEM = re.compile(r"^(?:[A-Z][A-Z0-9_]*-)?[1-9]\d*$")
WORD = re.compile(r"^(?:--)?[a-z][a-z0-9_-]*$")
SECTION = re.compile(r"§ (\d+)")

Record = dict[str, object]
Answer = TypeVar("Answer")


def _block(value: object) -> Record:
    if isinstance(value, dict):
        pairs: Record = value
        return pairs
    return {}


def _list(value: object) -> list[object]:
    if isinstance(value, list):
        items: list[object] = value
        return items
    return []


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _number(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(at: datetime) -> str:
    return at.isoformat(timespec="milliseconds")


def _moment(value: object) -> datetime | None:
    try:
        at = datetime.fromisoformat(_text(value))
    except ValueError:
        return None
    return at if at.tzinfo is not None else None


# --- the fixed lists every name comes out of -------------------------------------


def registered(carrier: Path) -> list[tuple[str, str, tuple[str, ...]]]:
    """`(event, script, arguments)` for each hook `carrier` registers."""
    loaded: object = json.loads(carrier.read_text(encoding="utf-8"))
    found: list[tuple[str, str, tuple[str, ...]]] = []
    for event, groups in _block(_block(loaded).get("hooks")).items():
        for group in _list(groups):
            for one in _list(_block(group).get("hooks")):
                words = [_text(word) for word in _list(_block(one).get("args"))]
                if words:
                    found.append((event, words[0].rsplit("/", 1)[-1], tuple(words[1:])))
    return found


def _agent_name(stated: str) -> str:
    leaf = stated[len(PLUGIN):] if stated.startswith(PLUGIN) else ""
    known = {path.stem for path in (PLUGIN_ROOT / "agents").glob("*.md")}
    return leaf if leaf in known else UNNAMED


def _skill_name(stated: str) -> str:
    leaf = stated[len(PLUGIN):] if stated.startswith(PLUGIN) else stated
    known = {path.parent.name for path in (PLUGIN_ROOT / "skills").glob("*/SKILL.md")}
    return leaf if leaf in known else UNNAMED


def _script_name(path: str, argv: Sequence[str]) -> str:
    """The script's file name, and its subcommand where the script's own source states the word."""
    name = os.path.basename(path)
    first = argv[0].split("=", 1)[0] if argv else ""
    words = [first, argv[1]] if first in FOLLOWED and len(argv) > 1 else [first]
    if not first or not WORD.match(first):
        return name
    source = "".join(one.read_text(encoding="utf-8", errors="replace") for one in
                     ([Path(path), SURFACE.parent / "schema" / "06-s3-tracker-port.md"]
                      if len(words) > 1 else [Path(path)]) if one.is_file())
    for word in words:
        if not WORD.match(word) or not re.search(rf"[\"'`]{re.escape(word)}[\"'`]", source):
            break
        name += f" {word}"
    return name


def _headings() -> tuple[list[str], set[str]]:
    """The surface's own headings, longest first, and its section numbers."""
    names: list[str] = []
    numbers: set[str] = set()
    for line in SURFACE.read_text(encoding="utf-8").splitlines():
        found = re.match(r"^\s*- (?:(\d+)(?:\.\d+)?\.? )?(.+)$", line)
        if found:
            names.append(found.group(2).strip())
            if found.group(1):
                numbers.add(found.group(1))
    return sorted(names, key=len, reverse=True), numbers


def _reason(said: str) -> str:
    """The rule a refusal cites, as the surface's heading or its section. Never its words."""
    names, numbers = _headings()
    flat = re.sub(r"\s+", " ", said)
    for after in re.split(r"(?:→|->) ", flat)[1:]:
        for name in names:
            if after.startswith(name):
                return name
    for found in SECTION.finditer(flat):
        if found.group(1) in numbers:
            return f"§ {found.group(1)}"
    return UNNAMED


# --- where a record goes ---------------------------------------------------------


def _configured(cwd: str, project: str | None, a_hook: bool) -> bool:
    """Whether a project states a configuration for `cwd`: a hook looks no higher than the project
    directory the harness names, and a script no higher than its repository."""
    here = Path(os.path.realpath(cwd))
    top = Path(os.path.realpath(project)) if project else here
    if a_hook and top != here and top not in here.parents:
        top = here
    for one in (here, *here.parents):
        if (one / ".claude" / "mjolnir.yaml").is_file():
            return True
        if one == top if a_hook else (one / ".git").exists():
            return False
    return False


def _places(cwd: str, session: str) -> tuple[Path, Path] | None:
    """The clone's run store and the file of what `session` claimed, or None in no repository."""
    import holder  # noqa: PLC0415 -- its cost is a call's own only where a record is kept

    claims = holder.sessions_path(cwd, session)
    if claims is None:
        return None
    return claims.parents[1] / "records" / KIND, claims


def _issue(cwd: str, claims: Path) -> str:
    """The issue this session works on from `cwd`, or empty: never one picked between several."""
    try:
        loaded: object = json.loads(claims.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    held = [(_text(_block(one).get("item")), _text(_block(one).get("tree")))
            for one in _list(_block(loaded).get("claims"))]
    here = os.path.realpath(cwd)
    inside = [item for item, tree in held if tree and (here + os.sep).startswith(tree + os.sep)]
    standing = [item for item, tree in held if tree and os.path.isdir(tree)]
    if inside:
        found = inside[-1]
    elif standing:
        found = standing[0] if len(standing) == 1 else ""
    else:
        found = held[-1][0] if held else ""
    return found if ITEM.match(found) else ""


def _replace(path: Path, value: Mapping[str, object]) -> None:
    scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    handle = os.open(scratch, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(json.dumps(value))
    os.replace(scratch, path)


def _month_of(runs: Path) -> Path:
    """This month's directory. Opening a new one drops what is older than six."""
    month = runs / f"{_now():%Y-%m}"
    if not month.is_dir():
        (month / "open").mkdir(mode=0o700, parents=True, exist_ok=True)
        old = sorted(one for one in runs.iterdir() if MONTH.match(one.name))[:-KEEP_MONTHS]
        if old:
            import shutil  # noqa: PLC0415 -- once a month

            for one in old:
                shutil.rmtree(one, ignore_errors=True)
    return month


def _counts(path: Path, lines: int) -> Record:
    """What is counted beside a session's file. One that does not read is begun again and says so."""
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
        held = _block(loaded)
        if "lines" in held:
            return held
    except FileNotFoundError:
        if lines == 0:
            return {"lines": 0, "hooks": {}}
    except (OSError, ValueError):
        pass
    return {"lines": lines, "hooks": {}, "lost": True}


def _append(month: Path, leaf: str, record: Record, counted: bool) -> bool:
    """Write one record, or raise its hook's count. False where the lock was not taken in time."""
    import fcntl  # noqa: PLC0415 -- a platform without it keeps no log

    path = month / f"{leaf}.jsonl"
    handle = os.open(path, os.O_APPEND | os.O_CREAT | os.O_RDWR, 0o600)
    try:
        deadline = time.monotonic() + LOCK_SECONDS
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    return False
                time.sleep(LOCK_STEP)
        beside = month / f"{leaf}.counts.json"
        size = os.fstat(handle).st_size
        counts = _counts(beside, 0)
        if counts.get("lost") is True or (size and not counts["lines"]):
            counts = _counts(beside, len(path.read_bytes().splitlines()))
        if counted:
            hooks = _block(counts.get("hooks"))
            key = "|".join(_text(record.get(one)) for one in ("item", "event", "name"))
            was = [*_list(hooks.get(key)), 0, 0, 0][:3]
            took = _number(record.get("ms"))
            hooks[key] = [_number(was[0]) + 1, _number(was[1]) + took,
                          max(_number(was[2]), took)]
            counts["hooks"] = hooks
        else:
            number = _number(counts.get("lines")) + 1
            line = json.dumps({**record, "n": number}, sort_keys=True) + "\n"
            if size and os.pread(handle, 1, size - 1) != b"\n":
                line = "\n" + line
            os.write(handle, line.encode("utf-8"))
            counts["lines"] = number
        _replace(beside, counts)
        return True
    finally:
        os.close(handle)


# --- one call, recorded ----------------------------------------------------------


@dataclass
class _Open:
    """A call that has started, and the file that says so until its record is written."""

    record: Record
    month: Path
    leaf: str
    mark: Path
    cwd: str
    claims: Path
    a_hook: bool


class _Copy(io.TextIOWrapper):
    """A stream that writes on through, and holds what was written to read the result from."""

    def __init__(self, through: TextIO) -> None:
        through.flush()
        super().__init__(through.buffer, encoding=through.encoding, errors=through.errors,
                         line_buffering=bool(through.line_buffering), write_through=True)
        self.held: list[str] = []
        self.size = 0

    def write(self, text: str, /) -> int:
        done = super().write(text)
        if self.size < HELD_CHARS:
            self.held.append(text)
            self.size += len(text)
        return done


def _payload() -> Record:
    """The hook's payload, with the stream put back so that the hook reads it whole."""
    given = sys.stdin
    data = given.buffer.read()
    sys.stdin = io.TextIOWrapper(io.BytesIO(data), encoding=given.encoding, errors=given.errors)
    try:
        loaded: object = json.loads(data)
    except ValueError:
        return {}
    return _block(loaded)


def _known(value: object) -> str:
    text = _text(value)
    return text if IDENTIFIER.match(text) else ""


def _entry(kind: str, name: str, payload: Mapping[str, object], at: datetime) -> Record:
    return {"at": _stamp(at), "ms": None, "kind": kind, "name": name, "session": "", "item": "",
            "result": "started", "status": None, "reason": "",
            "agent": _known(payload.get("agent_id")), "call": _known(payload.get("tool_use_id")),
            "event": ""}


def _begin(path: str, argv: Sequence[str], spent: float) -> _Open | None:
    """Open the record of one call, or None where none is kept."""
    script = os.path.basename(path)
    hooks = registered(CARRIER) if CARRIER.is_file() else []
    a_hook = (any(one[1:] == (script, tuple(argv)) for one in hooks)
              and not sys.stdin.isatty())
    payload = _payload() if a_hook else {}
    session = _text(payload.get("session_id"))
    a_hook = bool(session)
    session = session or os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip()
    cwd = (_text(payload.get("cwd")) if a_hook else "") or os.getcwd()
    if not session or not _configured(cwd, os.environ.get("CLAUDE_PROJECT_DIR"), a_hook):
        return None
    places = _places(cwd, session)
    if places is None:
        return None
    runs, claims = places
    name = " ".join((script, *argv)) if a_hook else _script_name(path, argv)
    record = _entry("hook" if a_hook else "script", name, payload,
                    _now() - timedelta(seconds=spent))
    event = _text(payload.get("hook_event_name"))
    record["event"] = event if event in {one[0] for one in hooks} else ""
    record["session"] = claims.stem
    record["item"] = _issue(cwd, claims)
    month = _month_of(runs)
    mark = month / "open" / f"{claims.stem}.{os.getpid()}.{time.time_ns()}.json"
    _replace(mark, {**record, "pid": os.getpid()})
    return _Open(record, month, claims.stem, mark, cwd, claims, a_hook)


def _strings(value: object) -> list[str]:
    if isinstance(value, dict):
        return [text for one in _block(value).values() for text in _strings(one)]
    if isinstance(value, list):
        return [text for one in _list(value) for text in _strings(one)]
    return [value] if isinstance(value, str) else []


def _hook_result(event: str, status: int, said: str) -> tuple[str, str]:
    """`(result, what to read the reason from)` for a hook that ran to its end."""
    try:
        loaded: object = json.loads(said) if said.strip() else {}
    except ValueError:
        loaded = {}
    answer = _block(loaded)
    decision = _text(_block(answer.get("hookSpecificOutput")).get("permissionDecision"))
    blocked = answer.get("decision") == "block" or answer.get("continue") is False
    if status == 2 or blocked or decision == "deny":
        return "handed-back" if event in STOPS else "refused", " ".join(_strings(loaded))
    if status:
        return "failed", ""
    if decision == "ask":
        return "asked", " ".join(_strings(loaded))
    return "message" if said.strip() else "passed", ""


def _end(book: _Open, status: int, raised: bool, out: str, err: str, took: float) -> None:
    record = book.record
    item = _issue(book.cwd, book.claims)
    if item:
        record["item"] = item
    record["ms"], record["status"] = round(took * 1000), status
    event = _text(record.get("event"))
    said = ""
    if raised:
        result = "failed"
    elif book.a_hook:
        result, said = _hook_result(event, status, out)
        # The `Stop` log already holds what was handed back there, and why.
        if event == "Stop" and result != "failed":
            result = "passed"
    else:
        result = {0: "passed", 1: "refused", 2: "failed"}.get(
            status, "answered" if status > 0 else "failed")
        said = out
    record["result"] = result
    if result in ("refused", "asked", "handed-back"):
        record["reason"] = _reason(f"{said}\n{err}")
    counted = book.a_hook and result == "passed"
    kept = False
    try:
        kept = _append(book.month, book.leaf, record, counted)
    finally:
        if kept:
            book.mark.unlink()
        else:
            _replace(book.mark, {**record, "finished": True, "counted": counted})


def run(path: str, call: Callable[[], Answer]) -> Answer:
    """What `call` answers, with the call recorded. ⛔ Nothing the log does reaches the answer."""
    began, spent = time.monotonic(), time.process_time()
    argv = sys.argv[1:]
    if "--self-test" in argv:
        os.environ[SUITE] = "1"
    if os.environ.get(SUITE):
        return call()
    book: _Open | None = None
    out: _Copy | None = None
    err: _Copy | None = None
    streams = sys.stdout, sys.stderr
    try:
        book = _begin(path, argv, spent)
        if book is not None:
            out, err = _Copy(sys.stdout), _Copy(sys.stderr)
            sys.stdout, sys.stderr = out, err
    except Exception:  # noqa: BLE001 -- a log is never why a call is answered otherwise
        sys.stdout, sys.stderr = streams
    status, raised = 0, False
    try:
        answer = call()
        status = answer if isinstance(answer, int) else 1 if isinstance(answer, str) else 0
        return answer
    except SystemExit as error:
        code: object = error.code
        status = code if isinstance(code, int) else 0 if code is None else 1
        raise
    except BaseException:
        raised, status = True, 1
        raise
    finally:
        sys.stdout, sys.stderr = streams
        for copy in (out, err):
            if copy is not None:
                try:
                    copy.detach()
                except (OSError, ValueError):
                    pass
        if book is not None:
            try:
                _end(book, status, raised, "".join(out.held) if out else "",
                     "".join(err.held) if err else "", time.monotonic() - began + spent)
            except Exception:  # noqa: BLE001 -- as above
                pass


# --- the hook arm ----------------------------------------------------------------


def _noted(payload: Mapping[str, object]) -> Record | None:
    """The record one harness event is, or None where it is none the log keeps."""
    event = _text(payload.get("hook_event_name"))
    tool = _text(payload.get("tool_name"))
    kind, name, result = "", "", ""
    if event in ("SubagentStart", "SubagentStop"):
        kind, name = "agent", _agent_name(_text(payload.get("agent_type")))
        result = "started" if event == "SubagentStart" else "ended"
    elif event == "UserPromptExpansion":
        kind, name, result = "skill", _skill_name(_text(payload.get("command_name"))), "entered"
    elif event == "PostToolUse" and tool == "Skill":
        stated = _text(_block(payload.get("tool_input")).get("skill"))
        kind, name, result = "skill", _skill_name(stated), "entered"
    elif event in ("PreToolUse", "PostToolUse") and tool == "AskUserQuestion":
        kind, name = "wait", "question"
        result = "started" if event == "PreToolUse" else "ended"
    elif event in ("Stop", "StopFailure", "UserPromptSubmit") and not payload.get("agent_id"):
        kind, name = "turn", "turn"
        result = {"Stop": "ended", "StopFailure": "failed"}.get(event, "started")
    if not kind:
        return None
    record = _entry(kind, name, payload, _now())
    record["result"], record["event"] = result, event
    return record


def note(source: TextIO) -> None:
    """Record one harness event. ⛔ Prints nothing and raises nothing."""
    if os.environ.get(SUITE):
        return
    try:
        loaded: object = json.loads(source.read())
        payload = _block(loaded)
        record = _noted(payload)
        session, cwd = _text(payload.get("session_id")), _text(payload.get("cwd"))
        if (record is None or not session or not cwd
                or not _configured(cwd, os.environ.get("CLAUDE_PROJECT_DIR"), True)):
            return
        places = _places(cwd, session)
        if places is None:
            return
        runs, claims = places
        record["session"], record["item"] = claims.stem, _issue(cwd, claims)
        month = _month_of(runs)
        if not _append(month, claims.stem, record, False):
            _replace(month / "open" / f"{claims.stem}.{os.getpid()}.{time.time_ns()}.json",
                     {**record, "finished": True, "counted": False})
    except Exception:  # noqa: BLE001 -- as in `run`
        return


# --- the timeline ----------------------------------------------------------------


@dataclass
class _Session:
    """What the store holds of one session, over every month, and what it lost."""

    leaf: str
    records: list[Record] = field(default_factory=list)
    counts: dict[str, list[int]] = field(default_factory=dict)
    lost: list[str] = field(default_factory=list)


@dataclass
class _Step:
    """One line of the timeline."""

    at: datetime
    until: datetime
    kind: str
    name: str
    said: str
    trouble: bool = False
    ranked: bool = False


def _length(took: timedelta) -> str:
    seconds = took.total_seconds()
    if seconds < 60:
        return f"{seconds:.2f} s"
    minutes, rest = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min {rest:02d} s"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except (OSError, OverflowError):
        return False
    return pid > 0


def _read_file(path: Path, session: _Session) -> None:
    """One session's month: its records, its counts, and each thing missing from either."""
    beside = path.with_name(f"{path.stem}.counts.json")
    month = path.parent.name
    counts: Record = {}
    if beside.exists():
        try:
            loaded: object = json.loads(beside.read_text(encoding="utf-8"))
            counts = _block(loaded)
        except (OSError, ValueError):
            pass
    if "lines" not in counts or counts.get("lost") is True:
        session.lost.append(f"its counts of passing hooks for {month} are missing or damaged")
    for key, figures in _block(counts.get("hooks")).items():
        was = session.counts.get(key, [0, 0, 0])
        now = [_number(one) for one in [*_list(figures), 0, 0, 0][:3]]
        session.counts[key] = [was[0] + now[0], was[1] + now[1], max(was[2], now[2])]
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        session.lost.append(f"its file for {month} is gone")
        return
    except OSError:
        session.lost.append(f"its file for {month} could not be read")
        return
    torn, seen = 0, set[int]()
    for line in lines:
        try:
            parsed: object = json.loads(line) if line.strip() else None
        except ValueError:
            torn += 1
            continue
        record = _block(parsed)
        if record and _moment(record.get("at")) is not None:
            session.records.append(record)
            seen.add(_number(record.get("n")))
        elif line.strip():
            torn += 1
    if torn:
        session.lost.append(f"{torn} damaged line(s) for {month}")
    missing = max(_number(counts.get("lines")), max(seen, default=0)) - len(seen)
    if missing > 0:
        session.lost.append(f"{missing} record(s) missing for {month}, by their numbers")


def _read_store(runs: Path) -> dict[str, _Session]:
    """Every session the store holds. Raises OSError where the store cannot be read."""
    found: dict[str, _Session] = {}
    if not os.path.lexists(runs):
        return found
    for month in sorted(one for one in runs.iterdir() if MONTH.match(one.name)):
        leaves = {one.name[:-len(".jsonl")] for one in month.glob("*.jsonl")}
        leaves |= {one.name[:-len(".counts.json")] for one in month.glob("*.counts.json")}
        for leaf in sorted(leaves):
            _read_file(month / f"{leaf}.jsonl", found.setdefault(leaf, _Session(leaf)))
        for mark in sorted((month / "open").glob("*.json")):
            session = found.setdefault(mark.name.split(".", 1)[0], _Session(mark.name.split(".")[0]))
            try:
                loaded: object = json.loads(mark.read_text(encoding="utf-8"))
            except FileNotFoundError:
                continue  # the call ended while this read ran
            except (OSError, ValueError):
                session.lost.append(f"a started call for {month.name} does not read")
                continue
            record = _block(loaded)
            if _moment(record.get("at")) is None:
                session.lost.append(f"a started call for {month.name} does not read")
            elif record.get("counted") is True:
                key = "|".join(_text(record.get(one)) for one in ("item", "event", "name"))
                was, took = session.counts.get(key, [0, 0, 0]), _number(record.get("ms"))
                session.counts[key] = [was[0] + 1, was[1] + took, max(was[2], took)]
            else:
                session.records.append(record)
    for session in found.values():
        session.records.sort(key=_when)
    return found


def _when(record: Record) -> datetime:
    return _moment(record.get("at")) or datetime.min.replace(tzinfo=timezone.utc)


def _of_issue(session: _Session, item: str) -> list[Record]:
    """The session's records of `item`, with those from its last `start` before the claim."""
    first = next((at for at, one in enumerate(session.records) if one.get("item") == item), None)
    if first is None:
        return []
    opened = first
    for at in range(first - 1, -1, -1):
        one = session.records[at]
        if one.get("item"):
            break
        if one.get("kind") == "skill" and one.get("name") == "start":
            opened = at
            break
    return [one for at, one in enumerate(session.records)
            if one.get("item") == item or opened <= at < first]


def _steps(records: Sequence[Record], item: str, kept: set[str]) -> tuple[list[_Step], list[_Step]]:
    """`(the steps, the waits)` one session's records come to."""
    steps: list[_Step] = []
    waits: list[_Step] = []
    begun: dict[str, _Step] = {}
    done: dict[str, _Step] = {}
    skill: _Step | None = None
    idle: datetime | None = None
    last = max((_when(one) + timedelta(milliseconds=_number(one.get("ms"))) for one in records),
               default=_now())
    for one in records:
        at, kind, name = _when(one), _text(one.get("kind")), _text(one.get("name"))
        result = _text(one.get("result"))
        before = "" if one.get("item") == item else " (before the claim)"
        if kind in ("agent", "wait"):
            key = _text(one.get("agent" if kind == "agent" else "call"))
            if result == "started":
                step = _Step(at, at, kind, name, "started, no end recorded" + before, True)
                begun[key] = step
                (steps if kind == "agent" else waits).append(step)
            elif key in begun or key in done:
                step = begun.pop(key, None) or done[key]
                done[key] = step
                step.until, step.trouble, step.ranked = at, False, kind == "agent"
                step.said = f"{_length(at - step.at)}, ended" + before
                if kind == "agent":
                    step.said += ", report kept" if key in kept else ", no kept report"
            else:
                (steps if kind == "agent" else waits).append(
                    _Step(at, at, kind, name, "ended, no start recorded" + before, True))
        elif kind == "turn":
            if result == "started" and idle is not None:
                waits.append(_Step(idle, at, "wait", "between turns",
                                   f"{_length(at - idle)}, for the person or a background agent"))
            if result == "failed":
                steps.append(_Step(at, at, kind, name, "failed" + before, True))
            idle = None if result == "started" else at if idle is None else idle
        elif kind == "skill":
            if skill is not None:
                skill.said = f"{_length(at - skill.at)}, end inferred" + skill.said
            skill = _Step(at, at, kind, name, before)
            steps.append(skill)
        else:
            idle = None if one.get("event") not in (*STOPS, "UserPromptSubmit",
                                                    "SessionEnd") else idle
            steps.append(_call(one, at, kind, name, before))
    if skill is not None:
        skill.said = f"{_length(last - skill.at)}, end inferred" + skill.said
    return steps, waits


def _call(one: Record, at: datetime, kind: str, name: str, before: str) -> _Step:
    """The step one hook's or script's record is."""
    result, reason = _text(one.get("result")), _text(one.get("reason"))
    if result == "started" and not one.get("finished"):
        live = _alive(_number(one.get("pid"))) and _now() - at < RUNNING_FOR
        return _Step(at, at, kind, name,
                     ("running" if live else "started, never ended") + before, not live)
    took = timedelta(milliseconds=_number(one.get("ms")))
    said = f"{_length(took)}, {result}"
    if _number(one.get("status")):
        said += f" (exit {_number(one.get('status'))})"
    if reason:
        said += f", by: {reason}"
    return _Step(at, at + took, kind, name, said + before, result in TROUBLE, True)


def _handed_back(stops: Path, leaf: str, since: datetime, until: datetime) -> list[_Step]:
    """The `Stop` log's hand-backs of one session, inside its time on the issue."""
    import stop_log  # noqa: PLC0415 -- read here alone, never on a call's path

    found: list[_Step] = []
    for back in stop_log.fold(stop_log.events(stops)[0]):
        if re.sub(r"[^A-Za-z0-9_-]", "_", back.session) != leaf:
            continue
        if since <= back.at <= until + timedelta(seconds=10):
            why = "; ".join(
                f"{arm if arm in stop_log.REASONS else UNNAMED}: " + ", ".join(
                    one if one in stop_log.REASONS.get(arm, ()) else UNNAMED for one in reasons)
                for arm, reasons in back.arms.items())
            found.append(_Step(back.at, back.at, "hook", "Stop", f"handed-back, by: {why}", True))
    return found


def _silences(steps: Iterable[_Step]) -> list[str]:
    """Each stretch over ten minutes that no call, agent or wait covers."""
    found: list[str] = []
    end: datetime | None = None
    for step in sorted((one for one in steps if one.kind != "skill"), key=_starts):
        if end is not None and step.at - end > SILENCE:
            found.append(f"nothing but passing hooks, if anything, from {end:%Y-%m-%d %H:%M:%S} "
                         f"to {step.at:%Y-%m-%d %H:%M:%S}")
        end = max(end or step.until, step.until)
    return found


def _starts(step: _Step) -> datetime:
    return step.at


def _took(step: _Step) -> timedelta:
    return step.until - step.at


def _line(step: _Step, leaf: str) -> str:
    return (f"{'!' if step.trouble else ' '} {step.at:%Y-%m-%d %H:%M:%S}  {leaf[:8]}  "
            f"{step.kind:<6}  {step.name:<34}  {step.said}")


def _claimants(sessions: Path, item: str) -> set[str]:
    """Each session whose claims file names the issue."""
    found: set[str] = set()
    for path in sessions.glob("*.json"):
        try:
            loaded: object = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if any(_block(one).get("item") == item for one in _list(_block(loaded).get("claims"))):
            found.add(path.stem)
    return found


def timeline(root: str, item: str) -> tuple[list[str], int]:
    """What `show` prints for one issue, and its exit."""
    places = _places(root, "any")
    if places is None:
        return ["this directory is in no repository, so no log is kept for it"], 1
    runs, claims = places
    try:
        held = _read_store(runs)
    except OSError as error:
        return [f"the log could not be read ({type(error).__name__})"], 1
    kept = {path.name[:-len(".record.json")]
            for path in (runs.parent / "handbacks").glob("*/*.record.json")}
    claimed = _claimants(claims.parent, item)
    steps: list[tuple[_Step, str]] = []
    waits: list[tuple[_Step, str]] = []
    passes: list[tuple[str, str, list[int]]] = []
    unknown: list[str] = []
    inside: set[str] = set()
    for leaf, session in held.items():
        records = _of_issue(session, item)
        counted = {key: figures for key, figures in session.counts.items()
                   if key.startswith(f"{item}|")}
        if not records and not counted and leaf not in claimed:
            if session.lost:
                unknown.append(f"session {leaf[:8]}, which may have held the issue: "
                               + "; ".join(session.lost))
            continue
        inside.add(leaf)
        unknown += [f"session {leaf[:8]}: {one}" for one in session.lost]
        own, idle = _steps(records, item, kept)
        if records:
            ends = max([one.until for one in own + idle] + [_when(records[-1])])
            try:
                own += _handed_back(runs.parent / "stops", leaf, _when(records[0]), ends)
            except OSError:
                unknown.append("the `Stop` log could not be read, so no hand-back is shown")
        unknown += [f"session {leaf[:8]}: {one}" for one in _silences(own + idle)]
        steps += [(one, leaf) for one in own]
        waits += [(one, leaf) for one in idle]
        passes += [(leaf, key.split("|", 1)[1], figures) for key, figures in counted.items()]
    unknown += [f"session {leaf[:8]} claimed the issue and no record of it is kept"
                for leaf in sorted(claimed - inside)]
    lines = [f"Run log of issue {item}, from this clone on this machine alone. Times are UTC."]
    if not steps and not waits and not passes:
        lines.append("No record names this issue.")
    else:
        lines += _printed(steps, waits, passes)
    lines += ["", "Not known:"]
    lines += [f"  {one}" for one in unknown or ["no missing or damaged record was found"]]
    lines.append("  never recorded: a permission prompt's wait, a script stopped while it loads, "
                 "and work in another clone")
    lines.append("  tokens are `session_figures.py`'s to read, and criteria `ledger.py`'s")
    return lines, 0


def _printed(steps: Sequence[tuple[_Step, str]], waits: Sequence[tuple[_Step, str]],
             passes: Sequence[tuple[str, str, list[int]]]) -> list[str]:
    def first(one: tuple[_Step, str]) -> datetime:
        return one[0].at

    def longest(one: tuple[timedelta, str]) -> timedelta:
        return one[0]

    lines = ["", "Steps (! marks a refusal, a failure, a hand-back or a call with no end):"]
    lines += [_line(step, leaf) for step, leaf in sorted(steps, key=first)]
    ranked = [(_took(step), f"{step.kind} {step.name}, {leaf[:8]}, {step.at:%Y-%m-%d %H:%M:%S}")
              for step, leaf in steps if step.ranked]
    if passes:
        lines += ["", "Hooks that passed:"]
    for leaf, key, (calls, total, most) in sorted(passes):
        event, name = key.split("|", 1)
        lines.append(f"  {leaf[:8]}  {name} on {event}: {calls} call(s), "
                     f"{_length(timedelta(milliseconds=total))} in all, longest "
                     f"{_length(timedelta(milliseconds=most))}")
        ranked.append((timedelta(milliseconds=most),
                       f"hook {name} on {event}, {leaf[:8]}, longest of {calls} pass(es)"))
    if ranked:
        lines += ["", "Longest steps:"]
        lines += [f"  {_length(took)}  {what}"
                  for took, what in sorted(ranked, key=longest, reverse=True)[:LONGEST]]
    if waits:
        lines += ["", "Waits, which count as no step's time:"]
        lines += [_line(step, leaf) for step, leaf in sorted(waits, key=first)]
    return lines


def main(argv: list[str]) -> int:
    if argv == ["note"]:
        note(sys.stdin)
        return 0
    if argv == ["--self-test"]:
        os.environ[SUITE] = "1"
        import _run_log_suite  # noqa: PLC0415 -- its plants load on no call's path

        return _run_log_suite.self_test()
    import argparse  # noqa: PLC0415 -- no call's path

    class Asked(argparse.Namespace):
        command: str = ""
        item: str = ""
        root: str = "."

    parser = argparse.ArgumentParser(prog="run_log.py")
    commands = parser.add_subparsers(dest="command", required=True)
    show = commands.add_parser("show")
    show.add_argument("--item", required=True)
    show.add_argument("--root", default=".")
    asked = parser.parse_args(argv, namespace=Asked())
    if not ITEM.match(asked.item):
        parser.error("--item takes an issue's identifier")
    lines, code = timeline(asked.root, asked.item)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
