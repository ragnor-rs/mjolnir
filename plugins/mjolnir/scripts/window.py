#!/usr/bin/env python3
"""Read how full a session's window is, and say so once it passes the size a project states.

The rule is `schema.md § 11 -> The window a session spends, read while it fills`: the key, its
absent case, the reading and what is said past the threshold. This script is its carrier, run on
`PostToolUse`, on `Stop` and on `SessionStart`:

    hook    a hook payload on stdin. After a tool call and at a stop: read the transcript it names,
            and past the threshold tell the session that a save is owed at the compaction boundary
            (§ 23) and that its work goes on in the same turn, and tell the person that nothing is
            needed of them -- once per crossing.
            As a session opens: where the project neither states a threshold nor declines one, tell
            both that no window is read here and how to answer it -- once per session

⛔ **No size is written below.** The threshold is the project's `context.window.save_at`, read
through the shared reader; the self-test reddens on any numeric literal of four digits or more
outside the suite, compared, bound to a name or written as a fallback.

⛔ **A reading that could not be taken is said as unread, never as a small window**: a missing,
unreadable or undecodable transcript, a line after the latest request that does not parse, a usage
that is no object or lacks a part, a transcript with no real request. It is said once per session,
so a broken path does not repeat on every call. A configuration that does not resolve is said once
per session too, in the reader's own sentence (§ 19), never read as one stating no threshold.

⛔ **A subagent's call is answered with nothing.** Its payload carries the parent's session, so a
crossing told there would land in an agent that cannot save, and take the parent's once-per-crossing
marker; the parent is told on its own next call or stop.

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
    from _values import Block, Value

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

CITATION = "schema § 11 → The window a session spends, read while it fills"
KEY = "context.window.save_at"
EVENTS = ("PostToolUse", "Stop")
# Where a project that decided no threshold is told so, no reading being taken there.
OPENING = "SessionStart"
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


def is_request(record: Block) -> bool:
    """Whether a transcript record is one of a real request's, carrying its usage.

    ⛔ A synthetic record carries zero and is no request. One request is written as several such
    records, each repeating its usage, so a reader that totals groups them by the message's id.
    """
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    message = reader.as_block(record.get("message"))
    return (record.get("type") == "assistant" and message.get("model") != SYNTHETIC
            and "usage" in message)


def window_of(usage: Block) -> int | str:
    """The window a request was sent with, or the name of the part that is no token count.

    ⛔ The part is named and its value is not: a caller that prints nothing a transcript holds
    can say why it stopped.
    """
    total = 0
    for part in USAGE_PARTS:
        value = usage.get(part)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return part
        total += value
    return total


def read_transcript(path: str | None) -> Reading:
    """The latest real request's window in the transcript at `path`.

    ⛔ The latest assistant record whose model is not `<synthetic>` and that carries usage: a
    synthetic record carries zero and is no request, so reading it would report an empty window.
    A usage that is no object, or lacks one of its parts, is unread, never zero. A line after
    that record that does not parse may be a later request, so it makes the reading unread; one
    before it is superseded by it.
    """
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    if not path:
        return _unread("the event named no transcript")
    latest: Value = None
    found = False
    torn = 0
    try:
        with open(path, encoding="utf-8") as handle:
            for number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    loaded: object = json.loads(line)
                except ValueError:
                    torn = number
                    continue
                record = reader.as_block(reader.as_value(loaded))
                if is_request(record):
                    latest = reader.as_block(record.get("message")).get("usage")
                    found, torn = True, 0
    except (OSError, UnicodeDecodeError) as error:
        return _unread(f"the transcript at {path} could not be read ({type(error).__name__})")
    if torn:
        return _unread(f"line {torn} of the transcript at {path}, after its latest request, "
                       "does not parse")
    if not found:
        return _unread(f"the transcript at {path} carries no real request yet")
    if not isinstance(latest, dict):
        return _unread(f"the latest request's usage is {latest!r}, not an object")
    usage = reader.as_block(latest)
    total = window_of(usage)
    if isinstance(total, str):
        return _unread(f"the latest request's `{total}` is {usage.get(total)!r}, not a token count")
    return {"tokens": total, "why": None}


def threshold_of(cwd: str | None) -> tuple[int | None, str]:
    """The project's `context.window.save_at`, and the reader's stop where none resolved.

    ⛔ Through the shared reader, which refuses a value that is no positive count, and through
    `read_or_why`, as every guard reads it: absent and unreadable are two answers (§ 7). An
    unconfigured project, or one stating no threshold, answers `(None, "")`; a configuration that
    does not resolve answers `(None, <the reader's stop>)`, which the hook says once.
    """
    try:
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        loaded, stop = reader.read_or_why(reader.hook_root(cwd))
    except Exception:  # noqa: BLE001 -- an unreachable reader explains nothing
        return None, ""
    if loaded is None:
        return None, (f" {reader.REFUSAL_PREFACE} {stop}" if stop else "")
    stated = loaded.get(KEY)
    return (stated if isinstance(stated, int) and not isinstance(stated, bool) else None), ""


def crossed(session: str, above: bool) -> bool:
    """Whether this reading is a crossing to report: the first reading above since one below.

    ⛔ The shared once-per-condition claim (`config.said_while`), so concurrent hooks on one event
    report a crossing once and a reading below clears it, so the next crossing is reported again.
    A session or a store this cannot use answers yes for a reading above -- saying it twice is the
    direction to fail in.
    """
    import config as reader  # noqa: PLC0415 -- the one store of per-session state

    return reader.said_while(session, "window-above", above)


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


def _inert(session: str, stop: str) -> Block:
    """The reader's own once-per-session answer where the configuration did not resolve (§ 19)."""
    try:
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        return reader.inert_report(session, stop)
    except Exception:  # noqa: BLE001 -- an unreachable reader answers nothing
        return {}


def _log(payload: Block, event: str, reason: str) -> None:
    """Record a reading said on a stop, which the session goes on for. ⛔ Changes no answer.

    A reading said beside a tool result continues nothing, so it is no hand-back.
    """
    if event != "Stop":
        return
    try:
        import _hand_back_store as hand_backs  # noqa: PLC0415 -- the path is set at import time

        hand_backs.record(payload, Path(__file__).name, {"window": [reason]}, "context")
    except Exception:  # noqa: BLE001 -- the answer stands whether or not it could be written down
        return


def window_answer(payload: Block, *,
                  threshold: Callable[[str | None], tuple[int | None, str]] | None = None,
                  transcript: Callable[[str | None], Reading] | None = None) -> Block:
    """The answer for one `PostToolUse` or `Stop` payload, empty where nothing is to be said."""
    event = str(payload.get("hook_event_name") or "")
    if event not in EVENTS:
        return {}
    if event == "Stop" and payload.get("stop_hook_active") is True:
        return {}
    if str(payload.get("agent_id") or "").strip():
        return {}
    session = str(payload.get("session_id") or "")
    cwd = payload.get("cwd")
    limit, stop = (threshold or threshold_of)(cwd if isinstance(cwd, str) else None)
    if limit is None:
        return _inert(session, stop) if stop else {}
    named = payload.get("transcript_path")
    reading = (transcript or read_transcript)(named if isinstance(named, str) else None)
    if reading["tokens"] is None:
        if not said_unread_once(session):
            return {}
        _log(payload, event, "window_unread")
        return _answer(
            event,
            f"Window reading: unread -- {reading['why']}. ⛔ Not a small window: whether this "
            f"session has passed its threshold of {limit} tokens is unknown ({CITATION}).",
            None)
    tokens = reading["tokens"]
    if not crossed(session, tokens > limit):
        return {}
    _log(payload, event, "past_threshold")
    return _answer(
        event,
        f"Window reading: this session's window is {tokens} tokens, past this project's threshold "
        f"of {limit} (`{KEY}`). A save is owed now, at the compaction boundary (§ 23): take it "
        f"through the bookkeeping role, then go on with the work in hand in this same turn. ⛔ The "
        f"crossing never ends a turn and hands the person nothing to run: the harness compacts the "
        f"window by itself and the turn goes on after it ({CITATION}).",
        f"This session's window is {tokens} tokens, past the {limit} this project states. The "
        "session saves and goes on working; nothing is needed from you. `/autocompact` sets the "
        "size the harness compacts at.")


def undecided_in(cwd: str | None) -> bool:
    """Whether the project at `cwd` neither states a threshold nor declines one.

    ⛔ The shared reader's own answer (`Config.undecided`). An unconfigured project and a
    configuration that does not resolve answer no: the first has not adopted the key, and the
    second is said by the reading events in the reader's own sentence.
    """
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    loaded, _stop = reader.read_or_why(reader.hook_root(cwd))
    return loaded is not None and KEY in loaded.undecided()


def opening_answer(payload: Block) -> Block:
    """The answer as a session opens: once per session, where nobody decided the threshold."""
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    if payload.get("hook_event_name") != OPENING or str(payload.get("agent_id") or "").strip():
        return {}
    cwd = payload.get("cwd")
    if not undecided_in(cwd if isinstance(cwd, str) else None):
        return {}
    if not reader.said_once(str(payload.get("session_id") or ""), "window-undecided"):
        return {}
    declined = reader.declined_by(KEY)
    return _answer(
        OPENING,
        f"This project states no window threshold (`{KEY}`), so nothing reads how full this "
        f"session's window is and nobody is told when a save is owed. The setup role puts the "
        f"question; `{declined}` declines it ({CITATION}).",
        f"mjolnir: this project states no window threshold (`{KEY}`), so no session here is told "
        f"to save as its window fills. Run mjolnir:setup to state one, or state "
        f"`{declined}` to decline it and stop this message.")


def answered(payload: Block) -> Block:
    """The answer for one payload, by its event."""
    if payload.get("hook_event_name") == OPENING:
        return opening_answer(payload)
    return window_answer(payload)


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
        return hook(sys.stdin, answered)
    if len(argv) == 3 and argv[:2] == ["read", "--transcript"]:
        reading = read_transcript(argv[2])
        print(json.dumps(reading))
        return 0 if reading["tokens"] is not None else 1
    print(f"unrecognised argument(s): {' '.join(argv)}\n\n{__doc__}")
    return 2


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


def _stated(limit: int | None, stop: str = "") -> Callable[[str | None], tuple[int | None, str]]:
    return lambda _cwd: (limit, stop)


def _a_project(window: Block) -> str:
    """A configured project whose `context.window` is `window`, or states none where empty."""
    import config as reader  # noqa: PLC0415

    with open(Path(reader.EXAMPLES) / "none.yaml", encoding="utf-8") as handle:
        document = reader.as_block(reader.as_value(reader._load_yaml(handle.read(), "none.yaml")))
    context = reader.as_block(document["context"])
    context.pop("window", None)
    if window:
        context["window"] = window
    root = Path(tempfile.mkdtemp())
    where = root / reader.CONFIG_PATH
    where.parent.mkdir(parents=True)
    where.write_text(reader._dump_yaml(document, sort_keys=False), encoding="utf-8")
    return str(root)


def _said(answer: Block) -> str:
    import config as reader  # noqa: PLC0415

    inner = reader.as_block(answer.get("hookSpecificOutput"))
    return " ".join(str(part) for part in (inner.get("additionalContext"),
                                           answer.get("reason"), answer.get("systemMessage"))
                    if part)


def hands_the_session_back(answer: Block) -> bool:
    """Whether an answer gives the person something to run, so the work waits for them."""
    said = _said(answer).lower()
    return "/compact" in said or "new session" in said


def sizes_written(source: str) -> list[str]:
    """Every numeric literal of four digits or more in `source`, by line: a size, however used.

    ⛔ Not only a compared one: a size bound to a name and compared through it, or written as a
    fallback where the key is absent, is the same hardcoded threshold.
    """
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
                and not isinstance(node.value, bool) and abs(node.value) >= 1000):
            found.append(f"line {node.lineno}: {node.value}")
    return found


def outside_the_suite(source: str) -> str:
    """The script with its suite blanked out, line numbers kept: the code a size is refused in.

    ⛔ The markers are read only where a line starts with them, so the suite's own mention of
    them, inside a string or a call, does not cut the source mid-literal.
    """
    import re  # noqa: PLC0415

    start = re.search(r"^# ---- The suite\.", source, re.MULTILINE)
    end = re.search(r"^# ---- End of the suite\..*$", source, re.MULTILINE)
    if start is None or end is None or end.start() < start.start():
        return source
    cut = source[start.start():end.end()]
    return source[:start.start()] + "\n" * cut.count("\n") + source[end.end():]


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """The hook file registers `window.py hook` on every event this answers."""
    import config as reader  # noqa: PLC0415

    loaded: object = json.loads(text)
    registered = reader.as_block(reader.as_block(reader.as_value(loaded)).get("hooks"))
    problems: list[str] = []
    for event in (*EVENTS, OPENING):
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
    torn_last = _transcript(where, _record("m", input_tokens=5, cache_read_input_tokens=0,
                                           cache_creation_input_tokens=0), '{"type":"assist')
    torn_first = _transcript(where, '{"type":"assist', _record(
        "m", input_tokens=5, cache_read_input_tokens=0, cache_creation_input_tokens=0))
    null_usage: dict[str, object] = {"model": "m", "usage": None}
    null_record: dict[str, object] = {"type": "assistant", "message": null_usage}
    no_usage = _transcript(where, json.dumps(null_record))
    part_missing = _transcript(where, _record("m", input_tokens=5, cache_read_input_tokens=0))
    undecodable = where / "bad.jsonl"
    undecodable.write_bytes(b"\xff\xfe\n")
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
    named_size = "LIMIT = 400000\ndef f(t):\n    return t > LIMIT\n"
    fallback = "def g(x):\n    return x if x else 4e5\n"
    check("⛔ and so is one bound to a name, or written as a float fallback",
          sizes_written(named_size) == ["line 1: 400000"]
          and sizes_written(fallback) == ["line 2: 400000.0"],
          repr((sizes_written(named_size), sizes_written(fallback))))
    late = "x = 1\n# ---- The suite.\ny = 400000\n# ---- End of the suite.\nz = 400000\n"
    check("a literal after the suite, where `hook` and `main` could sit, is scanned",
          sizes_written(outside_the_suite(late)) == ["line 5: 400000"],
          repr(sizes_written(outside_the_suite(late))))
    arm: dict[str, object] = {"args": ["x/window.py", "hook"]}
    entry: dict[str, object] = {"hooks": [arm]}
    only_post: dict[str, object] = {"hooks": {"PostToolUse": [entry]}}
    check("a hook file with no `Stop` handler for this script is caught",
          check_the_carrier_still_calls_this(json.dumps(only_post)) != [])

    unopened: dict[str, object] = {"hooks": {event: [entry] for event in EVENTS}}
    check("and so is one with no `SessionStart` handler for it",
          check_the_carrier_still_calls_this(json.dumps(unopened))
          == ["no `SessionStart` handler calls `window.py hook`"],
          repr(check_the_carrier_still_calls_this(json.dumps(unopened))))

    planted_back = _answer("PostToolUse", "take the save, then tell the person to run `/compact`.",
                           "Once the session has saved, open a new session.")
    check("⛔ an answer that hands the session back to the person is caught, in either half",
          hands_the_session_back(planted_back)
          and hands_the_session_back(_answer("PostToolUse", "saved", "Run /compact now."))
          and hands_the_session_back(_answer("PostToolUse", "Open a new session.", None)))

    print("\nthe rule, held:")
    told = window_answer(_payload("PostToolUse", above, "a"), threshold=limit)
    said = _said(told)
    check("⛔ above the threshold, the session is told a save is owed at the compaction boundary "
          "and that the work goes on in the same turn",
          "450702 tokens" in said and "save is owed" in said and "compaction boundary" in said
          and "in this same turn" in said, said)
    check("⛔ and neither the session nor the person is told that the person has something to run",
          not hands_the_session_back(told)
          and "nothing is needed from you" in str(told.get("systemMessage")), repr(told))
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
          and "450702 tokens" in str(stopped.get("systemMessage"))
          and not hands_the_session_back(stopped), repr(stopped))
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
    check("a usage that is null, or lacks a part, is unread, never zero or a partial sum",
          read_transcript(no_usage)["tokens"] is None
          and read_transcript(part_missing)["tokens"] is None,
          repr((read_transcript(no_usage), read_transcript(part_missing))))
    check("⛔ a part that is no token count is named without its value",
          window_of({"input_tokens": "many"}) == "input_tokens"
          and window_of({"input_tokens": 1, "cache_read_input_tokens": 2,
                         "cache_creation_input_tokens": 3}) == 6)
    check("a line after the latest request that does not parse makes the reading unread",
          read_transcript(torn_last)["tokens"] is None, repr(read_transcript(torn_last)))
    check("and one before it is superseded by it",
          read_transcript(torn_first) == {"tokens": 5, "why": None},
          repr(read_transcript(torn_first)))
    check("a transcript that is not UTF-8 is unread, not an exception",
          read_transcript(str(undecodable))["tokens"] is None)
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
    unresolved = window_answer(_payload("PostToolUse", above, "i"),
                               threshold=_stated(None, " The reader refused: planted."))
    check("⛔ a configuration that does not resolve is said once, in the reader's sentence",
          "could not be read" in str(unresolved.get("systemMessage"))
          and "planted" in str(unresolved.get("systemMessage")), repr(unresolved))
    check("and not again in that session",
          window_answer(_payload("PostToolUse", above, "i"),
                        threshold=_stated(None, " The reader refused: planted.")) == {})
    check("⛔ a subagent's call is answered with nothing, and leaves the crossing to the parent",
          window_answer({**_payload("PostToolUse", above, "j"), "agent_id": "sub1"},
                        threshold=limit) == {}
          and "save is owed" in _said(window_answer(_payload("PostToolUse", above, "j"),
                                                    threshold=limit)))

    print("\nthe log of what a stop is told:")
    import subprocess  # noqa: PLC0415 -- the suite alone builds a repository

    import _hand_back_store as hand_backs  # noqa: PLC0415

    logged = where / "logged"
    subprocess.run(["git", "init", "-q", str(logged)], check=True, capture_output=True)
    log = hand_backs.store(str(logged))

    def there(event: str, transcript: str, session: str) -> Block:
        return window_answer({**_payload(event, transcript, session), "cwd": str(logged)},
                             threshold=limit)

    def kept() -> list[dict[str, list[str]]]:
        return [one.arms for one in hand_backs.fold(hand_backs.events(log)[0])] if log else []

    there("PostToolUse", above, "l1")
    there("Stop", below, "l2")
    check("⛔ a reading said beside a tool result, and a stop below the threshold, leave no record",
          log is not None and kept() == [], repr(kept()))
    crossing = there("Stop", above, "l3")
    there("Stop", str(where / "gone.jsonl"), "l4")
    check("⛔ a stop told of the crossing, and one told the window is unread, leave one record each",
          kept() == [{"window": ["past_threshold"]}, {"window": ["window_unread"]}], repr(kept()))
    if log is not None:
        for path in sorted(log.iterdir()):
            path.unlink()
        log.rmdir()
        log.write_text("a file where the store would be\n", encoding="utf-8")
    check("⛔ a log that cannot be written leaves the answer as it was",
          crossing != {} and there("Stop", above, "l5") == crossing)
    own = outside_the_suite(Path(__file__).read_text(encoding="utf-8"))
    check("⛔ the script writes no size of its own, outside the suite", sizes_written(own) == [],
          repr(sizes_written(own)))
    problems = check_the_carrier_still_calls_this(CARRIER.read_text(encoding="utf-8"))
    check("the hook file registers `window.py hook` on every event it answers", not problems,
          "; ".join(problems))

    print("\nas a session opens:")

    def opened(at: str, session: str, event: str = OPENING) -> Block:
        return answered({"hook_event_name": event, "session_id": session, "cwd": at,
                         "source": "startup"})

    unstated = _a_project({})
    first = opened(unstated, "o1")
    inner = first.get("hookSpecificOutput")
    to_session = inner.get("additionalContext") if isinstance(inner, dict) else None
    check("⛔ a project stating no threshold has the session and the person each told: the key, "
          "what is not read, and how to decline",
          all(KEY in str(one) and "context.window.absent_reason" in str(one)
              for one in (to_session, first.get("systemMessage")))
          and "nothing reads how full" in str(to_session), repr(first))
    check("and not again in that session", opened(unstated, "o1") == {})
    check("but again in the next one", opened(unstated, "o2") != {})
    check("⛔ the same project with the key is told nothing",
          opened(_a_project({"save_at": 1000}), "o3") == {})
    check("⛔ and so is one that declined it",
          opened(_a_project({"absent_reason": "a planted reason"}), "o4") == {})
    check("a directory carrying no configuration is told nothing",
          opened(tempfile.mkdtemp(), "o5") == {})
    check("a tool call in a project stating no threshold is still answered with nothing",
          opened(unstated, "o6", "PostToolUse") == {})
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


# ---- End of the suite. ----


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
