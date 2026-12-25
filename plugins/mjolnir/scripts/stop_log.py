#!/usr/bin/env python3
"""Keep a record of every hand-back a `Stop` hook makes: which arm, on what ground, what followed.

A `Stop` script that blocks, or that adds context the session goes on for, buys one more request
over the whole window. This is where each one is written down, so an arm that is usually wrong can
be seen and a wanted one can be shown to work. What each arm's figures say, and who judges them, is
stated in `docs/single-source-of-truth.md` § The reply defers nothing.

⛔ **No reply is ever in it.** A record carries the time, the session, the turn, the transcript's
path, the script, and the arm with its reason as a name out of `REASONS`. A name outside that list
is written as `unnamed`, so no caller can pass a person's text through.

⛔ **It changes no hook's answer.** `record` and `fill` raise nothing, wait no longer than their
bounds and return nothing: a log that cannot be written is a record lost, never a stop decided
otherwise.

⛔ **An outcome is what happened next, not a verdict.** A session that answered in text alone may
have been right to. Whether a hand-back was right is judged by whoever reads the reply, and written
with `judge`.

The store is one append-only file a month under the clone's common git directory, kept six months.
No configuration is resolved to find it, and a directory in no repository keeps none.

Usage:
    stop_log.py read [--root DIR]                    counts by arm, reason and outcome, and no more
    stop_log.py list --unjudged [--arm ARM] [--root DIR]
                                                     what is still to be judged, and its transcript
    stop_log.py judge --id ID --arm ARM (--right | --wrong) --by (session | person) [--root DIR]
    stop_log.py --self-test

Exit status: 0 answered, 1 the log could not be read or the verdict could not be written, 2 the
call was not one of the above.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import stat
import sys
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

KIND = "stops"
KEEP_MONTHS = 6
# What a record may cost the hook that writes it: one git call, and the wait for the lock.
GIT_SECONDS = 1.0
LOCK_SECONDS = 0.5
LOCK_STEP = 0.02
RECORD_SECONDS = GIT_SECONDS + LOCK_SECONDS
# How old a hand-back is before a transcript that simply ends is read as a session that is over.
SETTLED_AFTER = timedelta(days=1)
# How many judged hand-backs an arm, and one form of the grammar arm, needs before it is judged.
ARM_FLOOR = 20
FORM_FLOOR = 10
MONTH_FILE = re.compile(r"^\d{4}-\d{2}\.jsonl$")
LOCK = ".lock"
UNNAMED = "unnamed"

OUTCOMES = ("tool", "text", "nothing", "unread", "pending")
JUDGES = ("session", "person")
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


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --- the store -----------------------------------------------------------------


def store(cwd: str | None) -> Path | None:
    """Where this clone's hand-backs are kept, or None where `cwd` is in no repository."""
    import config  # noqa: PLC0415 -- the path is set at import time
    import ledger  # noqa: PLC0415

    if not cwd:
        return None
    common = config.common_directory(cwd, GIT_SECONDS)
    return Path(common) / ledger.RECORDS / KIND if common else None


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


# --- what the hooks call -------------------------------------------------------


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


def outcome_of(back: HandBack, until: datetime | None, stopped: bool, now: datetime) -> str:
    """What the session did after `back`: one of `OUTCOMES`.

    Read off the transcript from the hand-back to the next one, or to the next prompt a person
    sent. `stopped` says the session has reached a later stop, so an answer in text is complete. A
    transcript that is gone, or states no time, is `unread` and never `nothing`; one that ends
    before anything followed is `pending` until it is a day old.
    """
    import entering  # noqa: PLC0415
    import window  # noqa: PLC0415

    try:
        read = entering.records(Path(back.transcript).read_text(
            encoding="utf-8", errors="replace").splitlines())
    except (OSError, ValueError):
        return "unread"
    timed = [(at, one) for one in read if (at := _moment(one.get("timestamp"))) is not None]
    if not timed:
        return "unread"
    said = bounded = False
    for at, one in timed:
        if at <= back.at:
            continue
        if (until is not None and at >= until) or entering.is_person_prompt(one):
            bounded = True
            break
        message = _object(one.get("message")) or {}
        if (one.get("type") != "assistant" or one.get("isSidechain")
                or message.get("model") == window.SYNTHETIC):
            continue
        for part in (_object(item) or {} for item in _list(message.get("content"))):
            if part.get("type") == "tool_use":
                return "tool"
            if part.get("type") == "text" and _text(part.get("text")).strip():
                said = True
    old = now - back.at > SETTLED_AFTER
    if said:
        return "text" if bounded or stopped or old else "pending"
    return "nothing" if bounded or old else "pending"


def _until(back: HandBack, backs: Sequence[HandBack]) -> datetime | None:
    """When the same session was next handed back, or None."""
    return min((one.at for one in backs if one.session == back.session and one.at > back.at),
               default=None)


def _outcome_event(back: HandBack, outcome: str) -> Event:
    return {"event": "outcome", "id": back.id, "at": _now().isoformat(timespec="microseconds"),
            "outcome": outcome}


def fill(payload: Mapping[str, object], deadline: float) -> None:
    """Fill the outcome of this session's hand-backs, at its next stop. ⛔ Raises nothing.

    One a sibling hook has just written has nothing after it in the transcript yet, so it stays
    pending until the stop after it.
    """
    try:
        session = _text(payload.get("session_id"))
        if not session or payload.get("agent_id") or time.monotonic() > deadline:
            return
        where = store(_text(payload.get("cwd")))
        if where is None:
            return
        backs = fold(events(where)[0])
        found: list[Event] = []
        for back in backs:
            if back.session != session or back.outcome is not None:
                continue
            if time.monotonic() > deadline:
                break
            outcome = outcome_of(back, _until(back, backs), True, _now())
            if outcome != "pending":
                found.append(_outcome_event(back, outcome))
        if found:
            _append(where, lambda _read: found)
    except Exception:  # noqa: BLE001 -- an outcome not filled here is read by `read`
        return


# --- the commands --------------------------------------------------------------


def reading(right: int, wrong: int, floor: int) -> str:
    """What the verdicts on an arm or a form come to, at the floor it is judged from."""
    judged = right + wrong
    if judged < floor:
        return f"too few to judge ({judged} of {floor})"
    if wrong * 2 > judged:
        return f"usually wrong ({wrong} of {judged})"
    return f"stays ({wrong} of {judged} wrong)"


def _verdict_line(name: str, backs: Sequence[tuple[HandBack, str]], floor: int) -> str:
    """One arm's or form's line: `backs` pairs each hand-back with the arm its verdict is under."""
    verdicts = [back.verdicts[arm] for back, arm in backs if arm in back.verdicts]
    counts = Counter(verdicts)
    right = sum(1 for held, _ in verdicts if held)
    wrong = len(verdicts) - right
    by = ", ".join(f"by {judge} {counts[(True, judge)]} right {counts[(False, judge)]} wrong"
                   for judge in JUDGES)
    return (f"{name}: {len(backs)} hand-back(s), {right} right, {wrong} wrong, "
            f"{len(backs) - len(verdicts)} unjudged; {by}; {reading(right, wrong, floor)}")


def report(where: Path | None, now: datetime) -> tuple[list[str], int]:
    """The counts `read` prints, and its exit. ⛔ Fixed names and counts, nothing else."""
    try:
        read, torn = events(where) if where is not None else ([], 0)
    except OSError as error:
        return [f"the log could not be read ({type(error).__name__}), so nothing is counted"], 1
    backs = fold(read)
    lines: list[str] = []
    settled: list[Event] = []
    rows: Counter[tuple[str, str, str]] = Counter()
    for back in backs:
        outcome = back.outcome
        if outcome is None:
            outcome = outcome_of(back, _until(back, backs), False, now)
            if outcome != "pending" and now - back.at > SETTLED_AFTER:
                settled.append(_outcome_event(back, outcome))
        for arm, reasons in back.arms.items():
            for one in reasons:
                rows[(arm if arm in REASONS else UNNAMED,
                      one if one in REASONS.get(arm, ()) else UNNAMED, outcome)] += 1
    if settled and where is not None:
        with contextlib.suppress(OSError):
            _append(where, lambda _read: settled)
    if not backs:
        lines.append("no hand-back is recorded")
    else:
        lines.append(f"{'arm':<9} {'reason':<20} {'outcome':<8} count")
        lines += [f"{arm:<9} {one:<20} {outcome:<8} {count}"
                  for (arm, one, outcome), count in sorted(rows.items())]
        lines.append("")
        for arm in REASONS:
            held = [(back, arm) for back in backs if arm in back.arms]
            if held:
                lines.append(_verdict_line(arm, held, ARM_FLOOR))
        for form in REASONS["grammar"]:
            held = [(back, "grammar") for back in backs if form in back.arms.get("grammar", [])]
            if held:
                lines.append("  " + _verdict_line(f"grammar {form}", held, FORM_FLOOR))
    if torn:
        lines.append(f"{torn} line(s) of the log did not parse and are in no count")
    return lines, 0


def unjudged(where: Path | None, arm: str | None) -> tuple[list[str], int]:
    """Each hand-back with an arm nobody has judged, for whoever is to read its reply."""
    try:
        backs = fold(events(where)[0]) if where is not None else []
    except OSError as error:
        return [f"the log could not be read ({type(error).__name__})"], 1
    lines: list[str] = []
    for back in backs:
        waiting = {one: reasons for one, reasons in back.arms.items()
                   if one not in back.verdicts and arm in (None, one)}
        if waiting:
            what = "; ".join(f"{one}: {', '.join(reasons)}" for one, reasons in waiting.items())
            lines.append(f"{back.id}  {back.at.isoformat(timespec='seconds')}  {what}  "
                         f"{back.transcript}")
    return lines or ["nothing is waiting to be judged"], 0


def judge(where: Path | None, name: str, arm: str, right: bool, by: str) -> tuple[str, int]:
    """Write one verdict, or say why none was written."""
    refusal = ["the verdict was not written: another process holds the log"]

    def verdict(read: list[Event]) -> list[Event]:
        back = next((one for one in fold(read) if one.id == name), None)
        if back is None:
            refusal[0] = "no hand-back carries that identifier"
            return []
        if arm not in back.arms:
            refusal[0] = f"that hand-back was not made by the {arm} arm"
            return []
        refusal[0] = ""
        return [{"event": "judged", "id": name, "arm": arm, "right": right, "by": by,
                 "at": _now().isoformat(timespec="microseconds")}]

    if where is None or not where.is_dir():
        return "no hand-back is recorded", 1
    try:
        _append(where, verdict)
    except OSError as error:
        return f"the verdict was not written ({type(error).__name__})", 1
    if refusal[0]:
        return refusal[0], 1
    return f"judged {'right' if right else 'wrong'} by {by}", 0


class _Arguments(argparse.Namespace):
    """What the command line states, typed where it is read."""

    command: str = ""
    root: str = "."
    unjudged: bool = False
    arm: str | None = None
    id: str = ""
    right: bool = False
    wrong: bool = False
    by: str = ""


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    parser = argparse.ArgumentParser(prog="stop_log.py")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("read", "list", "judge"):
        one = commands.add_parser(name)
        one.add_argument("--root", default=".")
        if name == "list":
            one.add_argument("--unjudged", action="store_true", required=True)
            one.add_argument("--arm", choices=ARMS)
        if name == "judge":
            one.add_argument("--id", required=True)
            one.add_argument("--arm", choices=ARMS, required=True)
            answer = one.add_mutually_exclusive_group(required=True)
            answer.add_argument("--right", action="store_true")
            answer.add_argument("--wrong", action="store_true")
            one.add_argument("--by", choices=JUDGES, required=True)
    asked = parser.parse_args(argv, namespace=_Arguments())
    where = store(asked.root)
    if asked.command == "judge":
        said, code = judge(where, asked.id, asked.arm or "", asked.right, asked.by)
        print(said)
        return code
    lines, code = (report(where, _now()) if asked.command == "read"
                   else unjudged(where, asked.arm))
    print("\n".join(lines))
    return code


# ---- The suite. Each group is first shown a planted violation. ----


MARKER = "MARKER-7f3a"


def _repository(where: Path) -> str:
    import subprocess  # noqa: PLC0415 -- the suite alone builds a repository

    where.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(where)], check=True, capture_output=True)
    return str(where)


def _stamped(line: str, at: datetime, **extra: object) -> str:
    """A planted transcript line, stamped as the harness stamps one."""
    loaded: object = json.loads(line)
    stamped: Event = _object(loaded) or {}
    stamped.update(extra)
    stamped["timestamp"] = at.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return json.dumps(stamped)


def _bytes_under(where: Path) -> bytes:
    return b"".join(path.read_bytes() for path in sorted(where.rglob("*")) if path.is_file())


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    import fcntl  # noqa: PLC0415

    import entering  # noqa: PLC0415
    import window  # noqa: PLC0415

    failures = 0

    def check(label: str, held: bool, why: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        failures += 0 if held else 1

    planted = Path(tempfile.mkdtemp(prefix="stop-log-"))
    now = _now()

    def project(name: str) -> tuple[str, Path]:
        root = _repository(planted / name)
        where = store(root)
        if where is None:
            raise AssertionError("a planted repository has no store")
        return root, where

    def transcript(name: str, *lines: str) -> str:
        path = planted / f"{name}.jsonl"
        path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
        return str(path)

    def payload(root: str, session: str, path: str = "", reply: str = MARKER) -> Event:
        return {"cwd": root, "session_id": session, "prompt_id": "t", "transcript_path": path,
                "last_assistant_message": reply}

    def backs_of(where: Path) -> list[HandBack]:
        return fold(events(where)[0])

    print("what a record holds:")
    root, where = project("one")
    given = payload(root, "s", "/private/" + MARKER.lower())
    record(given, "check_reply_defers_nothing.py", {"grammar": ["next_step", "next_step"]}, "block")
    record(given, "save_owed.py", {"save": ["claim_held"]}, "block")
    folded = backs_of(where)
    check("⛔ one stop two scripts answered is one hand-back naming both arms",
          [one.arms for one in folded] == [{"grammar": ["next_step"], "save": ["claim_held"]}],
          folded)
    record(given, "save_owed.py", {"save": ["claim_held"]}, "block")
    check("the same arm again over the same reply is a second hand-back", len(backs_of(where)) == 2,
          backs_of(where))
    record(given, "window.py", {"window": ["past_threshold"]}, "context")
    check("⛔ an arm joining it is named on the second, never on the first",
          ["window" in one.arms for one in backs_of(where)] == [False, True], backs_of(where))
    check("⛔ a store carrying the reply is caught by the reading the next line makes",
          MARKER.encode() in json.dumps(given).encode())
    check("⛔ the reply is in no byte of the store", MARKER.encode() not in _bytes_under(where))
    record(payload(root, "s2"), "x.py", {"grammar": [f"a {MARKER} of text"], MARKER: ["y"]},
           "block")
    check("⛔ a reason or an arm outside the vocabulary is written as `unnamed`",
          MARKER.encode() not in _bytes_under(where)
          and backs_of(where)[-1].arms == {"grammar": [UNNAMED], UNNAMED: [UNNAMED]},
          backs_of(where)[-1])
    month = _months(where)[0]
    check("a month's file is its owner's alone", stat.S_IMODE(month.stat().st_mode) == 0o600)
    nowhere = planted / "no-repository"
    nowhere.mkdir()
    record(payload(str(nowhere), "s"), "x.py", {"save": ["claim_held"]}, "block")
    check("a directory in no repository keeps nothing",
          store(str(nowhere)) is None and list(nowhere.iterdir()) == [])
    record(payload(root, "s3"), "x.py", {}, "block")
    check("a call naming no arm writes nothing", len(backs_of(where)) == 3)

    print("\nwhat followed:")
    # Whole seconds, because a transcript states its times to the millisecond and no closer.
    at = now.replace(microsecond=0) - timedelta(minutes=5)

    def later(seconds: int) -> datetime:
        return at + timedelta(seconds=seconds)

    said = _stamped(entering._record("assistant", [{"type": "text", "text": "Nothing is owed."}]),
                    later(3))
    used = _stamped(entering._use("u1", "Bash", {"command": "true"}), later(4))
    typed = _stamped(entering._prompt("go on"), later(9))
    before = _stamped(entering._use("u0", "Bash", {"command": "true"}), at - timedelta(seconds=2))
    # The shape a live hand-back is written in, measured: a user record the harness marks `isMeta`.
    feedback = _stamped(entering._meta("Stop hook feedback:\nA save is owed"), later(1))
    synthetic: Event = {"type": "assistant", "message": {
        "model": window.SYNTHETIC, "content": [{"type": "text", "text": "no request"}]}}
    aside = _stamped(entering._use("u2", "Bash", {}), later(2), isSidechain=True)

    def outcome(name: str, *lines: str, stopped: bool = False, until: datetime | None = None,
                asked: datetime = now) -> str:
        path = transcript(name, *lines)
        return outcome_of(HandBack("i", at, "s", "t", path, {}), until, stopped, asked)

    check("⛔ a reading that takes a call made before the hand-back is caught",
          outcome("before", before, feedback, said, typed) == "text",
          outcome("before", before, feedback, said, typed))
    check("a tool call after it is `tool`", outcome("tool", before, feedback, said, used) == "tool")
    check("an answer and no call is `text`, once the session has stopped or a person has written",
          outcome("text", feedback, said, stopped=True) == "text"
          and outcome("text", feedback, said, typed, used) == "text")
    check("neither, before the next prompt, is `nothing`",
          outcome("nothing", before, feedback, typed, used) == "nothing",
          outcome("nothing", before, feedback, typed, used))
    check("an answer the session is still writing is `pending`",
          outcome("young", feedback, said) == "pending")
    check("⛔ a transcript that ends at the hand-back is `pending`, at the next stop too",
          outcome("end", before, feedback) == "pending"
          and outcome("end", before, feedback, stopped=True) == "pending")
    check("and `nothing` once it is older than a day",
          outcome("end", before, feedback, asked=now + timedelta(days=2)) == "nothing")
    check("⛔ a transcript that is gone is `unread`, never `nothing`",
          outcome_of(HandBack("i", at, "s", "t", str(planted / "gone.jsonl"), {}), None, True,
                     now + timedelta(days=2)) == "unread")
    check("⛔ and so is one whose records state no time",
          outcome("timeless", entering._use("u1", "Bash", {}),
                  asked=now + timedelta(days=2)) == "unread")
    check("a synthetic record and an agent's own call are no answer",
          outcome("aside", feedback, _stamped(json.dumps(synthetic), later(2)), aside, typed)
          == "nothing")
    check("the session's next hand-back bounds this one",
          outcome("bounded", feedback, said, used, until=later(4)) == "text")

    print("\nwhat the next stop fills:")
    root, where = project("fill")
    path = transcript("live", before)
    live = payload(root, "s", path)
    record(live, "x.py", {"save": ["claim_held"]}, "block")
    fill(live, time.monotonic() + 5)
    check("⛔ a hand-back just written stays pending", backs_of(where)[0].outcome is None,
          backs_of(where))
    soon = _now() + timedelta(seconds=1)
    transcript("live", before, _stamped(entering._use("u1", "Bash", {}), soon))
    fill(live, time.monotonic() - 1)
    check("a stop with no time left fills nothing", backs_of(where)[0].outcome is None)
    fill({**live, "agent_id": "a1"}, time.monotonic() + 5)
    check("nor does an agent's stop", backs_of(where)[0].outcome is None)
    fill(payload(root, "another", path), time.monotonic() + 5)
    check("nor another session's", backs_of(where)[0].outcome is None)
    fill(live, time.monotonic() + 5)
    check("the session's next stop fills it", backs_of(where)[0].outcome == "tool", backs_of(where))

    print("\na log that cannot be written:")
    root, where = project("unwritable")
    where.parent.mkdir(parents=True)
    where.write_text("a file where the store would be\n", encoding="utf-8")
    raised: list[str] = []
    try:
        record(payload(root, "s"), "x.py", {"save": ["claim_held"]}, "block")
        fill(payload(root, "s"), time.monotonic() + 5)
    except Exception as error:  # noqa: BLE001 -- what this asserts never happens
        raised.append(type(error).__name__)
    check("⛔ neither call raises", raised == [], raised)
    check("⛔ and `read` says it could not be read, never that nothing is recorded",
          report(where, now)[1] == 1 and "could not be read" in report(where, now)[0][0],
          report(where, now))
    root, where = project("locked")
    where.mkdir(parents=True)
    held = os.open(where / LOCK, os.O_CREAT | os.O_RDWR, 0o600)
    fcntl.flock(held, fcntl.LOCK_EX)
    began = time.monotonic()
    record(payload(root, "s"), "x.py", {"save": ["claim_held"]}, "block")
    took = time.monotonic() - began
    os.close(held)
    check("⛔ a held lock loses the record inside the bound a hook is given",
          _months(where) == [] and took < RECORD_SECONDS + 1, took)
    record(payload(root, "s"), "x.py", {"save": ["claim_held"]}, "block")
    check("and the next one is written", len(backs_of(where)) == 1)

    print("\nthe file:")
    root, where = project("threads")

    def one_line(line: Event) -> Callable[[list[Event]], Sequence[Event]]:
        return lambda _read: [line]

    def writes(name: str) -> None:
        for turn in range(20):
            line: Event = {"event": "x", "id": f"{name}-{turn}"}
            _append(where, one_line(line))

    workers = [threading.Thread(target=writes, args=(name,)) for name in ("a", "b")]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    read, torn = events(where)
    check("two writers at once leave every line whole", (len(read), torn) == (40, 0),
          (len(read), torn))
    current = _months(where)[-1]
    with current.open("a", encoding="utf-8") as handle:
        handle.write('{"event": "cut sh')
    _append(where, one_line({"event": "x", "id": "after"}))
    read, torn = events(where)
    check("a line cut short costs itself and not the next one", (len(read), torn) == (41, 1),
          (len(read), torn))
    root, where = project("months")
    where.mkdir(parents=True)
    for number in range(1, KEEP_MONTHS + 1):
        (where / f"2001-{number:02d}.jsonl").write_text("{}\n", encoding="utf-8")
    (where / "notes.txt").write_text("not a month\n", encoding="utf-8")
    _append(where, one_line({"event": "x"}))
    check("a new month drops the oldest file and nothing of another name",
          len(_months(where)) == KEEP_MONTHS and not (where / "2001-01.jsonl").exists()
          and (where / "2001-02.jsonl").exists() and (where / "notes.txt").exists(),
          sorted(one.name for one in where.iterdir()))

    print("\nthe commands:")
    root, where = project("commands")
    check("a store nothing was written to reads as none recorded",
          report(where, now) == (["no hand-back is recorded"], 0), report(where, now))
    path = transcript(f"seen-{MARKER}")
    record(payload(root, f"session-{MARKER}", path), "x.py",
           {"grammar": ["next_step", "left_out"], "save": ["claim_held"]}, "block")
    back = backs_of(where)[0]
    listed = unjudged(where, None)[0]
    check("`list` names the hand-back and its transcript for the judge",
          len(listed) == 1 and back.id in listed[0] and path in listed[0], listed)
    check("a verdict on an arm that did not hand back is refused",
          judge(where, back.id, "goal", True, "person")[1] == 1
          and judge(where, "nothing-1", "save", True, "person")[1] == 1)
    check("a verdict is written, and the last one stands",
          judge(where, back.id, "grammar", True, "session")[1] == 0
          and judge(where, back.id, "grammar", False, "person")[1] == 0
          and backs_of(where)[0].verdicts == {"grammar": (False, "person")},
          backs_of(where)[0].verdicts)
    check("and `list` then names only the arm still waiting",
          "grammar" not in unjudged(where, None)[0][0] and "save" in unjudged(where, None)[0][0]
          and unjudged(where, "grammar")[0] == ["nothing is waiting to be judged"],
          unjudged(where, None))
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = main(["read", "--root", root])
    shown = printed.getvalue()
    check("⛔ `read` prints no identifier, session, path or time",
          code == 0 and MARKER not in shown and back.id not in shown and str(planted) not in shown
          and f"{back.at:%Y-%m-%d}" not in shown, shown)
    check("and counts each reason, its outcome and its verdicts",
          re.search(r"(?m)^grammar +next_step +unread +1$", shown) is not None
          and re.search(r"(?m)^save +claim_held +unread +1$", shown) is not None
          and "grammar: 1 hand-back(s), 0 right, 1 wrong, 0 unjudged" in shown
          and "by person 0 right 1 wrong" in shown, shown)
    check("under its floor an arm is too few to judge",
          reading(0, 19, ARM_FLOOR) == "too few to judge (19 of 20)", reading(0, 19, ARM_FLOOR))
    check("half wrong is not usually wrong, and more than half is",
          reading(10, 10, ARM_FLOOR) == "stays (10 of 20 wrong)"
          and reading(9, 11, ARM_FLOOR) == "usually wrong (11 of 20)")
    print()
    if failures:
        print(f"{failures} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
