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
from collections.abc import Callable, Mapping, Sequence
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

UNNAMED = "unnamed"
PLUGIN = "mjolnir:"
FIELDS = ("n", "at", "ms", "kind", "name", "session", "item", "result", "status", "reason",
          "agent", "call", "event")
STOPS = ("Stop", "SubagentStop")
# The one flag whose value is a name of the shipped tree: a port's operation.
FOLLOWED = ("--invoke",)

MONTH = re.compile(r"^\d{4}-\d{2}$")
IDENTIFIER = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
ITEM = re.compile(r"^(?:[A-Z][A-Z0-9_]*-)?[1-9]\d*$")
WORD = re.compile(r"^(?:--)?[a-z][a-z0-9_-]*$")
SECTION = re.compile(r"§ (\d+)")
REFUSED = re.compile(r"\brefused\b(?!\": false)", re.IGNORECASE)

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
    """The clone's run store and the file of what `session` claimed, or None in no repository.

    ⚠️ The same reading as `holder.sessions_path`, which the suite holds it to. It is made here
    because loading that module costs each hook of each tool call more than its record does.
    """
    here = Path(os.path.realpath(cwd))
    top = next((one for one in (here, *here.parents) if (one / ".git").exists()), None)
    if top is None:
        return None
    gitdir = top / ".git"
    if gitdir.is_file():
        stated = gitdir.read_text(encoding="utf-8").splitlines()[0]
        if not stated.startswith("gitdir:"):
            return None
        gitdir = (top / stated[len("gitdir:"):].strip()).resolve()
    if (gitdir / "commondir").is_file():
        gitdir = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
    leaf = re.sub(r"[^A-Za-z0-9_-]", "_", session)
    kept = gitdir / "mjolnir"
    return kept / "records" / KIND, kept / "sessions" / f"{leaf}.json"


def _issue(cwd: str, claims: Path, month: Path, starting: bool = False) -> str:
    """The issue this session works on from `cwd`, or empty: never one picked between several.

    A claim that landed stays in the session's file with its tree gone, and what follows is still
    that issue's until the session starts another. `starting` says it does so now, and is kept
    beside the session's file until the next claim is taken.
    """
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
    elif held:
        begun = month / f"{claims.stem}.starting"
        if starting:
            begun.write_text(str(len(held)), encoding="utf-8")
        over = begun.is_file() and begun.read_text(encoding="utf-8") == str(len(held))
        found = "" if over else held[-1][0]
    else:
        found = ""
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
    fresh = not month.is_dir()
    if fresh or not (month / "open").is_dir():
        (month / "open").mkdir(mode=0o700, parents=True, exist_ok=True)
    if fresh:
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


class _Open:
    """A call that has started, and the file that says so until its record is written."""

    def __init__(self, record: Record, month: Path, claims: Path, cwd: str, a_hook: bool) -> None:
        self.record, self.month, self.claims = record, month, claims
        self.cwd, self.a_hook, self.leaf = cwd, a_hook, claims.stem
        self.mark = month / "open" / f"{self.leaf}.{os.getpid()}.{time.time_ns()}.json"


def _listen(stream: TextIO | None, held: list[str]) -> None:
    """Hold what is written to `stream`, to read the result from.

    ⛔ The stream stays the one the call was given: only its `write` is stood in front of, so its
    buffer, its descriptor and how the interpreter flushes it at the end are untouched.
    """
    if stream is None:
        return
    through, size = stream.write, 0

    def heard(text: str, /) -> int:
        nonlocal size
        done = through(text)
        if size < HELD_CHARS:
            held.append(text)
            size += len(text)
        return done

    setattr(stream, "write", heard)


def _unheard(stream: TextIO | None) -> None:
    try:
        delattr(stream, "write")
    except AttributeError:
        pass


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
    book = _Open(record, _month_of(runs), claims, cwd, a_hook)
    record["item"] = _issue(cwd, claims, book.month)
    try:
        _replace(book.mark, {**record, "pid": os.getpid()})
    except OSError:
        pass  # the record is still written when the call ends
    return book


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
    item = _issue(book.cwd, book.claims, book.month)
    if item:
        record["item"] = item
    record["ms"], record["status"] = round(took * 1000), status
    event = _text(record.get("event"))
    said = ""
    if raised:
        result = "failed"
    elif book.a_hook:
        result, said = _hook_result(event, status, out)
    else:
        said = out
        # An exit of 1 is a refusal in some scripts and an ordinary answer in others, so it is one
        # only where the script says so.
        refused = status == 1 and REFUSED.search(f"{out}\n{err}") is not None
        result = ("passed" if status == 0 else "refused" if refused
                  else "failed" if status == 2 or status < 0 else "answered")
    record["result"] = result
    if result in ("refused", "asked", "handed-back"):
        record["reason"] = _reason(f"{said}\n{err}")
    counted = book.a_hook and result == "passed"
    kept = False
    try:
        kept = _append(book.month, book.leaf, record, counted)
    finally:
        if kept:
            book.mark.unlink(missing_ok=True)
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
    out: list[str] = []
    err: list[str] = []
    streams = sys.stdout, sys.stderr
    try:
        book = _begin(path, argv, spent)
        if book is not None:
            _listen(streams[0], out)
            _listen(streams[1], err)
    except Exception:  # noqa: BLE001 -- a log is never why a call is answered otherwise
        pass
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
        for stream in streams:
            _unheard(stream)
        if book is not None:
            try:
                _end(book, status, raised, "".join(out), "".join(err),
                     time.monotonic() - began + spent)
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
        month = _month_of(runs)
        starting = record["kind"] == "skill" and record["name"] == "start"
        record["session"] = claims.stem
        record["item"] = _issue(cwd, claims, month, starting)
        if not _append(month, claims.stem, record, False):
            _replace(month / "open" / f"{claims.stem}.{os.getpid()}.{time.time_ns()}.json",
                     {**record, "finished": True, "counted": False})
    except Exception:  # noqa: BLE001 -- as in `run`
        return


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
    import _run_timeline  # noqa: PLC0415 -- likewise

    lines, code = _run_timeline.timeline(asked.root, asked.item)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
