#!/usr/bin/env python3
"""Read how full a session's window is, and say so once it passes the size a project states.

The rule is `schema.md § 11 -> The window a session spends, read while it fills`: the key, its
absent case, the reading and what is said past the threshold. This script is its carrier, run on
`PostToolUse` and on `Stop`:

    hook    a hook payload on stdin: read the transcript it names, and past the threshold tell the
            session that a save is owed at the compaction boundary (§ 23) and tell the person to
            run `/compact` or open a new session -- once per crossing

⛔ **No size is written below.** The threshold is the project's `context.window.save_at`, read
through the shared reader; the self-test reddens on a numeric literal compared as a size here.

⛔ **A reading that could not be taken is said as unread, never as a small window**: a missing or
unreadable transcript, a record that does not parse, a transcript with no real request. It is said
once per session, so a broken path does not repeat on every call.

Usage:
    window.py hook             a hook payload on stdin
    window.py read --transcript PATH
                               the reading alone, as JSON, for a person or a probe
    window.py --self-test
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import IO, TYPE_CHECKING, TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parent))

if TYPE_CHECKING:
    from config import Block, Value

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

CITATION = "schema § 11 → The window a session spends, read while it fills"
KEY = "context.window.save_at"
EVENTS = ("PostToolUse", "Stop")
# The model a harness writes on a record that is no request, carrying zero usage.
SYNTHETIC = "<synthetic>"
# What the window a request was sent with is the sum of.
USAGE_PARTS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"


class Reading(TypedDict):
    """The window the latest real request was sent with, or why none was read."""

    tokens: int | None
    why: str | None


def _unread(why: str) -> Reading:
    return {"tokens": None, "why": why}


def read_transcript(path: str | None) -> Reading:
    """The latest real request's window in the transcript at `path`.

    ⛔ The latest assistant record whose model is not `<synthetic>` and that carries usage: a
    synthetic record carries zero and is no request, so reading it would report an empty window.
    A record whose usage does not parse is unread, never zero.
    """
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    if not path:
        return _unread("the event named no transcript")
    latest: Block | None = None
    try:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                try:
                    loaded: object = json.loads(line)
                except ValueError:
                    continue
                record = reader.as_block(reader.as_value(loaded))
                message = reader.as_block(record.get("message"))
                if record.get("type") != "assistant" or message.get("model") == SYNTHETIC:
                    continue
                if "usage" in message:
                    latest = reader.as_block(message.get("usage"))
    except OSError as error:
        return _unread(f"the transcript at {path} could not be read ({type(error).__name__})")
    if latest is None:
        return _unread(f"the transcript at {path} carries no real request yet")
    total = 0
    for part in USAGE_PARTS:
        value = latest.get(part, 0)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return _unread(f"the latest request's `{part}` is {value!r}, not a token count")
        total += value
    return {"tokens": total, "why": None}


def threshold_of(cwd: str | None) -> int | None:
    """The project's `context.window.save_at`, or None where it states none or reads nothing.

    ⛔ Through the shared reader, which refuses a value that is no positive count: a configuration
    that does not resolve has agreed to nothing this hook could be saying, so it stays silent.
    """
    try:
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        loaded = reader.load(reader.hook_root(cwd), check_paths=False)
    except Exception:  # noqa: BLE001 -- an unresolved configuration answers nothing
        return None
    stated = loaded.get(KEY)
    return stated if isinstance(stated, int) and not isinstance(stated, bool) else None


def _marker(session: str, name: str) -> Path | None:
    """The per-session marker `name` stands for, or None where the event named no session."""
    import hashlib  # noqa: PLC0415

    import config as reader  # noqa: PLC0415 -- the one store of per-session state

    if not session.strip():
        return None
    digest = hashlib.sha256(session.strip().encode("utf-8")).hexdigest()[:24]
    return Path(reader.session_store("window")) / f"{digest}.{name}"


def crossed(session: str, above: bool) -> bool:
    """Whether this reading is a crossing to report: the first reading above since one below.

    ⛔ A marker created exclusively, so concurrent hooks on one event report a crossing once; a
    reading below removes it, so the next crossing is reported again. A session or a store this
    cannot use answers yes for a reading above -- saying it twice is the direction to fail in.
    """
    marker = _marker(session, "above")
    if marker is None:
        return above
    if not above:
        with contextlib.suppress(OSError):
            marker.unlink(missing_ok=True)
        return False
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return True
    try:
        os.close(os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    except OSError:
        return True
    return True


def said_unread_once(session: str) -> bool:
    """Whether to say this session's reading went unread: once per session."""
    import config as reader  # noqa: PLC0415

    return reader.said_once(session, "window-unread")


def _answer(event: str, to_session: str, to_person: str | None) -> Block:
    """The hook's answer: into the session, and to the person where one is given.

    `additionalContext` reaches the model on both events: beside the tool result on
    `PostToolUse`, and at the end of the turn on `Stop`, where the session goes on and acts on
    it. `systemMessage` is shown to the person.
    """
    answer: Block = {"hookSpecificOutput": {"hookEventName": event,
                                            "additionalContext": to_session}}
    if to_person:
        answer["systemMessage"] = to_person
    return answer


def window_answer(payload: Block, *, threshold: Callable[[str | None], int | None] | None = None,
                  transcript: Callable[[str | None], Reading] | None = None) -> Block:
    """The answer for one `PostToolUse` or `Stop` payload, empty where nothing is to be said."""
    event = str(payload.get("hook_event_name") or "")
    if event not in EVENTS:
        return {}
    if event == "Stop" and payload.get("stop_hook_active") is True:
        return {}
    cwd = payload.get("cwd")
    limit = (threshold or threshold_of)(cwd if isinstance(cwd, str) else None)
    if limit is None:
        return {}
    named = payload.get("transcript_path")
    reading = (transcript or read_transcript)(named if isinstance(named, str) else None)
    session = str(payload.get("session_id") or "")
    if reading["tokens"] is None:
        if not said_unread_once(session):
            return {}
        return _answer(
            event,
            f"Window reading: unread -- {reading['why']}. ⛔ Not a small window: whether this "
            f"session has passed its threshold of {limit} tokens is unknown ({CITATION}).",
            None)
    tokens = reading["tokens"]
    if not crossed(session, tokens > limit):
        return {}
    return _answer(
        event,
        f"Window reading: this session's window is {tokens} tokens, past this project's threshold "
        f"of {limit} (`{KEY}`). A save is owed now, at the compaction boundary (§ 23): take it "
        f"through the bookkeeping role, then tell the person to run `/compact` or to open a new "
        f"session. No hook can compact the window itself ({CITATION}).",
        f"This session's window is {tokens} tokens, past the {limit} this project states. Once "
        "the session has saved, run /compact or open a new session.")


# ---- The suite. Each case is held by a check that is first shown a planted violation. ----


def _record(model: str, **usage: int | str) -> str:
    message: dict[str, object] = {"model": model, "usage": dict(usage)}
    record: dict[str, object] = {"type": "assistant", "message": message}
    return json.dumps(record)


def _transcript(where: Path, *lines: str) -> str:
    path = where / f"t{len(list(where.iterdir()))}.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def _payload(event: str, transcript: str | None, session: str = "s") -> Block:
    payload: Block = {"hook_event_name": event, "session_id": session, "cwd": "/nowhere"}
    if transcript is not None:
        payload["transcript_path"] = transcript
    return payload


def _stated(limit: int | None) -> Callable[[str | None], int | None]:
    return lambda _cwd: limit


def _said(answer: Block) -> str:
    import config as reader  # noqa: PLC0415

    inner = reader.as_block(answer.get("hookSpecificOutput"))
    return " ".join(str(part) for part in (inner.get("additionalContext"),
                                           answer.get("reason"), answer.get("systemMessage"))
                    if part)


def sizes_written(source: str) -> list[str]:
    """Every numeric literal of four digits or more compared in `source`, by line: a size."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Compare):
            for side in (node.left, *node.comparators):
                if (isinstance(side, ast.Constant) and isinstance(side.value, int)
                        and not isinstance(side.value, bool) and abs(side.value) >= 1000):
                    found.append(f"line {node.lineno}: {side.value}")
    return found


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """The hook file registers `window.py hook` on both events this reads."""
    import config as reader  # noqa: PLC0415

    loaded: object = json.loads(text)
    registered = reader.as_block(reader.as_block(reader.as_value(loaded)).get("hooks"))
    problems: list[str] = []
    for event in EVENTS:
        calls = [reader.as_texts(arm.get("args"))
                 for entry in reader.as_blocks(registered.get(event))
                 for arm in reader.as_blocks(entry.get("hooks"))]
        if not any(any(part.endswith("/window.py") for part in args) and "hook" in args
                   for args in calls):
            problems.append(f"no `{event}` handler calls `window.py hook`")
    return problems


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        if not held:
            failures += 1

    store = tempfile.mkdtemp()
    os.environ["CLAUDE_PLUGIN_DATA"] = store
    where = Path(tempfile.mkdtemp())
    above = _transcript(where, _record("m", input_tokens=2, cache_read_input_tokens=450000,
                                        cache_creation_input_tokens=700, output_tokens=9))
    below = _transcript(where, _record("m", input_tokens=2, cache_read_input_tokens=1000,
                                        cache_creation_input_tokens=7))
    synthetic_last = _transcript(
        where, _record("m", input_tokens=1, cache_read_input_tokens=450000,
                       cache_creation_input_tokens=0),
        _record(SYNTHETIC, input_tokens=0, cache_read_input_tokens=0,
                cache_creation_input_tokens=0))
    only_synthetic = _transcript(where, _record(SYNTHETIC, input_tokens=0))
    torn = _transcript(where, "{ not json", _record("m", input_tokens="many"))
    limit = _stated(400000)

    print("planted violations:")

    def reads_any_record(path: str | None) -> Reading:
        # The planted reader takes the last assistant record, synthetic or not.
        import config as reader  # noqa: PLC0415

        latest: Block | None = None
        for line in Path(str(path)).read_text(encoding="utf-8").splitlines():
            with contextlib.suppress(ValueError):
                parsed: object = json.loads(line)
                record = reader.as_block(reader.as_value(parsed))
                if record.get("type") == "assistant":
                    latest = reader.as_block(reader.as_block(record.get("message")).get("usage"))
        if latest is None:
            return {"tokens": 0, "why": None}
        return {"tokens": sum(int(str(latest.get(one, 0))) for one in USAGE_PARTS), "why": None}

    check("a reader that takes the synthetic record last is caught",
          reads_any_record(synthetic_last)["tokens"] != 450001,
          "the synthetic check held a reader reading zero")
    check("a reader that reads a missing transcript as an empty window is caught",
          {"tokens": 0, "why": None} != read_transcript(str(where / "gone.jsonl")))
    planted = "def f(tokens):\n    return tokens > 400000\n"
    check("⛔ a numeric literal compared as the threshold inside the script is caught",
          sizes_written(planted) == ["line 2: 400000"], repr(sizes_written(planted)))
    arm: dict[str, object] = {"args": ["x/window.py", "hook"]}
    entry: dict[str, object] = {"hooks": [arm]}
    only_post: dict[str, object] = {"hooks": {"PostToolUse": [entry]}}
    check("a hook file with no `Stop` handler for this script is caught",
          check_the_carrier_still_calls_this(json.dumps(only_post)) != [])

    print("\nthe rule, held:")
    told = window_answer(_payload("PostToolUse", above, "a"), threshold=limit)
    said = _said(told)
    check("⛔ above the threshold, the session is told a save is owed at the compaction boundary "
          "and the person is told to run /compact or open a new session",
          "450702 tokens" in said and "save is owed" in said and "compaction boundary" in said
          and "/compact" in str(told.get("systemMessage")) and "new session" in said, said)
    check("and only once per crossing",
          window_answer(_payload("PostToolUse", above, "a"), threshold=limit) == {})
    check("below the threshold the hook is silent",
          window_answer(_payload("PostToolUse", below, "a"), threshold=limit) == {})
    again = window_answer(_payload("PostToolUse", above, "a"), threshold=limit)
    check("a reading below clears the crossing, so the next one is told again",
          "save is owed" in _said(again), repr(again))
    stopped = window_answer(_payload("Stop", above, "b"), threshold=limit)
    check("on a stop the crossing goes into the session and tells the person, blocking nothing",
          "decision" not in stopped and "save is owed" in _said(stopped)
          and "/compact" in str(stopped.get("systemMessage")), repr(stopped))
    check("a stop already continued by a stop hook is not blocked again",
          window_answer({**_payload("Stop", above, "c"), "stop_hook_active": True},
                        threshold=limit) == {})
    check("a synthetic last record is read at the real record before it",
          read_transcript(synthetic_last) == {"tokens": 450001, "why": None},
          repr(read_transcript(synthetic_last)))
    check("a transcript whose only records are synthetic is unread",
          read_transcript(only_synthetic)["tokens"] is None)
    check("a usage that is no count is unread, never zero",
          read_transcript(torn)["tokens"] is None, repr(read_transcript(torn)))
    gone = window_answer(_payload("PostToolUse", str(where / "gone.jsonl"), "d"), threshold=limit)
    check("⛔ a missing transcript is said unread, never below the threshold",
          "unread" in _said(gone) and "Not a small window" in _said(gone), repr(gone))
    check("and the unread reading is said once per session",
          window_answer(_payload("PostToolUse", str(where / "gone.jsonl"), "d"),
                        threshold=limit) == {})
    check("an event naming no transcript is unread too",
          "unread" in _said(window_answer(_payload("PostToolUse", None, "e"), threshold=limit)))
    check("a configuration stating no threshold gets no reading and is told nothing",
          window_answer(_payload("PostToolUse", above, "f"), threshold=_stated(None)) == {})
    check("an event that is neither is answered with nothing",
          window_answer(_payload("SessionStart", above, "g"), threshold=limit) == {})
    own = Path(__file__).read_text(encoding="utf-8")
    check("⛔ the script compares no size of its own", sizes_written(
        own.split("# ---- The suite.")[0]) == [], repr(sizes_written(own)))
    problems = check_the_carrier_still_calls_this(CARRIER.read_text(encoding="utf-8"))
    check("the hook file registers `window.py hook` on PostToolUse and on Stop", not problems,
          "; ".join(problems))
    out = io.StringIO()
    hook(io.StringIO(json.dumps(_payload("PostToolUse", above, "h"))), lambda payload:
         window_answer(payload, threshold=limit), out)
    check("the hook prints one JSON answer", "additionalContext" in out.getvalue(),
          out.getvalue())
    print()
    if failures:
        print(f"{failures} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


def hook(stream: IO[str], answer: Callable[[Block], Block], out: IO[str] | None = None) -> int:
    """Answer one payload. ⛔ Fails open and says nothing: a session is never interrupted here."""
    out = out if out is not None else sys.stdout
    try:
        import config as reader  # noqa: PLC0415

        payload: object = json.load(stream)
        answered = answer(reader.as_block(reader.as_value(payload)))
    except Exception:  # noqa: BLE001 -- a session must not be interrupted by this
        return 0
    if answered:
        print(json.dumps(answered), file=out)
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    if argv == ["hook"]:
        return hook(sys.stdin, window_answer)
    if len(argv) == 3 and argv[:2] == ["read", "--transcript"]:
        reading = read_transcript(argv[2])
        print(json.dumps(reading))
        return 0 if reading["tokens"] is not None else 1
    print(f"unrecognised argument(s): {' '.join(argv)}\n\n{__doc__}")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
