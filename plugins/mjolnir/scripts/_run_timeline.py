#!/usr/bin/env python3
"""One issue's timeline, read from the run log. `run_log.py show` prints what `timeline` answers.

It stands apart from `run_log.py` because every hook loads that module and none loads this one.
What the log holds and who writes it is stated there and in `schema.md § 11`.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from run_log import (  # noqa: E402
    MONTH,
    Record,
    STOPS,
    UNNAMED,
    _block,
    _list,
    _moment,
    _now,
    _number,
    _places,
    _text,
)

LONGEST = 5
SILENCE = timedelta(minutes=10)
# Past this a started call whose process number is in use is another process's number.
RUNNING_FOR = timedelta(days=1)
TROUBLE = ("refused", "failed", "handed-back")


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
    # A hook's answer on `Stop`, which the `Stop` log says more of.
    stop: bool = False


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
    missing = max(_number(counts.get("lines")), max(seen, default=0)) - len(seen) - torn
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
            # A second end with no prompt between says the first was handed back, not waited on.
            idle = None if result == "started" else at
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
    # A question a guard refused was never put, and the guard's own step says so.
    refused = {_text(one.get("call")) for one in records
               if one.get("kind") == "hook" and one.get("result") == "refused"}
    unput = [step for key, step in begun.items() if key and key in refused]
    return steps, [one for one in waits if not any(one is step for step in unput)]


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
    return _Step(at, at + took, kind, name, said + before, result in TROUBLE, True,
                 one.get("event") == "Stop" and result in ("handed-back", "message"))


def _handed_back(stops: Path, leaf: str, steps: Sequence[_Step], since: datetime,
                 until: datetime) -> tuple[list[_Step], int]:
    """What the `Stop` log adds: why, on each stop a step here says was handed back, and a step for
    each hand-back none here says. And how many of its lines did not parse."""
    import stop_log  # noqa: PLC0415 -- read here alone, never on a call's path

    found: list[_Step] = []
    events, torn = stop_log.events(stops)
    for back in stop_log.fold(events):
        if re.sub(r"[^A-Za-z0-9_-]", "_", back.session) != leaf:
            continue
        if not since <= back.at <= until + timedelta(seconds=10):
            continue
        why = "; ".join(
            f"{arm if arm in stop_log.REASONS else UNNAMED}: " + ", ".join(
                one if one in stop_log.REASONS.get(arm, ()) else UNNAMED for one in reasons)
            for arm, reasons in back.arms.items())
        own = [one for one in steps if one.stop and one.at <= back.at <= one.until]
        for one in own:
            one.said += f" ({why})"
        if not own:
            found.append(_Step(back.at, back.at, "hook", "Stop", f"handed-back, by: {why}", True))
    return found, torn


def _silences(steps: Iterable[_Step], others: Sequence[Record]) -> list[str]:
    """Each stretch over ten minutes that no call, agent or wait covers. `others` are the session's
    records of no issue or of another, which such a stretch may hold."""
    found: list[str] = []
    end: datetime | None = None
    for step in sorted((one for one in steps if one.kind != "skill"), key=_starts):
        if end is not None and step.at - end > SILENCE:
            between = [one for one in others if end < _when(one) < step.at]
            trouble = sum(one.get("result") in TROUBLE for one in between)
            held = (f"{len(between)} record(s) that name no issue or another one, {trouble} of "
                    "them a refusal or a failure, and hooks that passed, if any" if between
                    else "nothing but passing hooks, if anything")
            found.append(f"{held}, from {end:%Y-%m-%d %H:%M:%S} to {step.at:%Y-%m-%d %H:%M:%S}")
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
    damaged: set[str] = set()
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
                added, torn = _handed_back(runs.parent / "stops", leaf, own, _when(records[0]),
                                           ends)
                own += added
                if torn:
                    damaged.add(f"{torn} damaged line(s) in the `Stop` log, whose hand-backs are "
                                "not shown")
            except OSError:
                damaged.add("the `Stop` log could not be read, so why a stop was handed back is "
                            "not shown")
        mine = {id(one) for one in records}
        others = [one for one in session.records if id(one) not in mine]
        unknown += [f"session {leaf[:8]}: {one}" for one in _silences(own + idle, others)]
        steps += [(one, leaf) for one in own]
        waits += [(one, leaf) for one in idle]
        passes += [(leaf, key.split("|", 1)[1], figures) for key, figures in counted.items()]
    unknown += [f"session {leaf[:8]} claimed the issue and no record of it is kept"
                for leaf in sorted(claimed - inside)]
    unknown += sorted(damaged)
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
