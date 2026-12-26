#!/usr/bin/env python3

from __future__ import annotations

import json
import os
import re
import statistics
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import stop_log  # noqa: E402
from _run_timeline import _read_store, _Session  # noqa: E402
from run_log import Record, _block, _list, _moment, _number, _text  # noqa: E402

FAILURES, REFUSALS, HANDBACKS = "failures", "refusals", "handbacks"
LENGTH, TOKENS, PERFORMANCE, DEPLOY = "length", "tokens", "performance", "deploy"
GUARDS = (REFUSALS, HANDBACKS)
COUNTED = (LENGTH, TOKENS)
WAITS = ("port.py --invoke settle", "port.py --invoke conclusion", "port.py --invoke await_merge",
         "deploy_run.py wait")
UNKNOWN_OPERATION = "port.py --port"
STORED_ISSUE = re.compile(r"^[^|]*\|[^|]*\|")


@dataclass(frozen=True)
class Case:
    session: str
    number: str
    at: datetime
    script: str = ""
    call: str = ""
    agent: str = ""
    handback: str = ""
    transcript: str = ""


@dataclass
class Reading:
    kind: str
    name: str
    reason: str = ""
    calls: int = 0
    hits: int = 0
    value: float | None = None
    no_issue: int | None = None
    spent_ms: int = 0
    models: list[str] = field(default_factory=list)
    lower_is_worse: bool = False
    statement: str = ""

    @property
    def key(self) -> str:
        return "|".join(one for one in (self.kind, self.name, self.reason, self.statement) if one)


@dataclass
class Period:
    readings: dict[str, Reading] = field(default_factory=dict)
    cases: dict[str, list[Case]] = field(default_factory=dict)
    waits: dict[str, int] = field(default_factory=dict)
    unread: list[str] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)
    unknown_operation: int = 0


def _chosen(held: Mapping[str, _Session], since: datetime, until: datetime,
            not_version: str) -> list[_Session]:
    found: list[_Session] = []
    for one in held.values():
        first = _moment(one.records[0].get("at")) if one.records else None
        if first is None or not since <= first < until:
            continue
        versions = {_text(each.get("version")) for each in one.records}
        if not_version and ("" in versions or not_version in versions):
            continue
        found.append(one)
    return found


def _add(period: Period, reading: Reading) -> None:
    period.readings[reading.key] = reading


def _calls(period: Period, sessions: Iterable[_Session]) -> None:
    scripts: dict[str, list[Record]] = defaultdict(list)
    hooks: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    passed: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    refused: dict[tuple[str, str], list[Record]] = defaultdict(list)
    for session in sessions:
        for key, (count, took, _longest) in session.counts.items():
            name = STORED_ISSUE.sub("", key)
            hooks[name][0] += count
            hooks[name][1] += 0 if not key.startswith("|") else count
            passed[name][0] += count
            passed[name][1] += took
        for one in session.records:
            kind, name = _text(one.get("kind")), _text(one.get("name"))
            if kind in ("wait", "agent", "turn"):
                waited = "agent" if kind == "agent" else name
                period.waits[waited] = period.waits.get(waited, 0) + 1
                continue
            if kind == "hook":
                hooks[name][0] += 1
                hooks[name][1] += not one.get("item")
            elif kind == "script" and name == UNKNOWN_OPERATION:
                period.unknown_operation += 1
                continue
            elif kind == "script" and name in WAITS:
                period.waits[name] = period.waits.get(name, 0) + 1
            elif kind == "script":
                scripts[name].append(one)
            if kind in ("hook", "script") and one.get("result") == "refused":
                refused[(name, _text(one.get("reason")))].append(one)
    for name, records in scripts.items():
        no_issue = sum(not one.get("item") for one in records)
        failed = [one for one in records if one.get("result") == "failed"]
        _add(period, Reading(FAILURES, name, calls=len(records), hits=len(failed),
                             value=len(failed) / len(records), no_issue=no_issue,
                             spent_ms=sum(_number(one.get("ms")) for one in failed)))
        lengths = [_number(one.get("ms")) for one in records if one.get("ms") is not None]
        if lengths:
            _add(period, Reading(LENGTH, name, calls=len(lengths), no_issue=no_issue,
                                 value=statistics.median(lengths), spent_ms=sum(lengths)))
    for name, (count, took) in passed.items():
        if count:
            _add(period, Reading(LENGTH, name, calls=count, value=round(took / count, 1),
                                 no_issue=hooks[name][1], spent_ms=took, statement="hook"))
    for (name, reason), records in refused.items():
        calls = len(scripts[name]) if name in scripts else hooks[name][0] or len(records)
        reading = Reading(REFUSALS, name, reason, calls=calls, hits=len(records),
                          no_issue=sum(not one.get("item") for one in records))
        _add(period, reading)
        period.cases[reading.key] = [
            Case(_text(one.get("session")), str(_number(one.get("n"))), at,
                 name.split(" ", 1)[0], _text(one.get("call")), _text(one.get("agent")))
            for one in records if (at := _moment(one.get("at"))) is not None]
    for name in set(scripts) | set(hooks):
        calls = len(scripts[name]) if name in scripts else hooks[name][0]
        reading = Reading(REFUSALS, name, calls=calls)
        period.readings.setdefault(reading.key, reading)


def _handbacks(period: Period, stops: Path, sessions: Iterable[_Session], since: datetime,
               until: datetime) -> None:
    chosen = list(sessions)
    named = {one.leaf for one in chosen}
    turns = sum(one.get("kind") == "turn" and one.get("result") == "ended"
                for each in chosen for one in each.records)
    try:
        read, torn = stop_log.events(stops)
    except OSError as error:
        period.unread.append(f"the log of `Stop` hand-backs ({type(error).__name__})")
        return
    if torn:
        period.unread.append(f"{torn} damaged line(s) in the log of `Stop` hand-backs")
    found: dict[str, list[Case]] = {arm: [] for arm in stop_log.ARMS}
    for back in stop_log.fold(read):
        leaf = re.sub(r"[^A-Za-z0-9_-]", "_", back.session)
        if leaf not in named or not since <= back.at < until:
            continue
        for arm in back.arms:
            if arm in found:
                found[arm].append(Case(leaf, back.id, back.at, handback=back.id,
                                       transcript=back.transcript))
    for arm, cases in found.items():
        reading = Reading(HANDBACKS, arm, calls=max(turns, len(cases)), hits=len(cases))
        _add(period, reading)
        period.cases[reading.key] = cases


def _tokens(period: Period, root: str, since: datetime, until: datetime) -> None:
    import session_figures  # noqa: PLC0415 -- a second's work, for a review alone

    try:
        chosen = session_figures.select([root], since, until)
        said = session_figures.figures(chosen, 1, since, until)
    except Exception as error:  # noqa: BLE001 -- a figure that is unread is named, never fatal
        period.unread.append(f"what sessions spent ({type(error).__name__})")
        return
    if chosen.unread:
        period.unread.append(f"{len(chosen.unread)} session transcript(s)")
    models = sorted(str(one) for one in _block(said.get("requests_by_model")))
    first = _block(said.get("first_request_window")).get("median")
    for name, value in (("the window a session starts with", first),
                        ("the average window of a request",
                         said.get("average_window_per_request"))):
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            _add(period, Reading(TOKENS, name, calls=len(chosen.sessions), value=float(value),
                                 models=models))


def _bound_direction(bound: Mapping[str, object]) -> bool | None:
    has = [key for key in ("min", "max") if isinstance(bound.get(key), (int, float))]
    return has[0] == "min" if len(has) == 1 else None


def _kept_lines(paths: Iterable[Path], unread: Callable[[str], None]) -> Iterable[Record]:
    for path in paths:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, ValueError) as error:
            unread(type(error).__name__)
            continue
        for line in lines:
            try:
                loaded: object = json.loads(line)
            except ValueError:
                unread("a damaged line")
                continue
            yield _block(loaded)


def _numeric(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _latest(period: Period, latest: dict[str, tuple[datetime, Reading]], reading: Reading,
            at: datetime) -> None:
    held = latest.get(reading.key)
    if held is None or at > held[0]:
        latest[reading.key] = (at, reading)
        _add(period, reading)


def _deploys(period: Period, where: Path, since: datetime, until: datetime) -> None:
    latest: dict[str, tuple[datetime, Reading]] = {}

    def unread(why: str) -> None:
        period.unread.append(f"the kept deploy figures ({why})")

    for one in _kept_lines(sorted(where.glob("*.jsonl")), unread):
        at, value = _moment(one.get("at")), _numeric(one.get("value"))
        lower = _bound_direction(_block(one.get("bound")))
        if at is None or value is None or lower is None or not since <= at < until:
            continue
        name = " ".join(_text(one.get(each)) for each in ("target", "check", "figure"))
        _latest(period, latest, Reading(DEPLOY, name, calls=1, value=value, lower_is_worse=lower),
                at)


def _performance(period: Period, where: Path, root: str, since: datetime,
                 until: datetime) -> None:
    paths = sorted(where.glob("*/*.json"))
    if not paths:
        return
    import config  # noqa: PLC0415 -- only where a performance figure is kept
    import performance  # noqa: PLC0415

    directions: dict[str, bool] = {}
    try:
        for target in config.as_blocks(config.load(root).get("performance.targets")):
            lower = _bound_direction(target)
            if lower is not None:
                directions[performance.statement(target)] = lower
    except config.ConfigError:
        period.unread.append("the performance targets of the configuration")
        return
    latest: dict[str, tuple[datetime, Reading]] = {}
    for path in paths:
        try:
            loaded: object = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            period.unread.append(f"the kept performance figures ({type(error).__name__})")
            continue
        for one in (_block(each) for each in _list(_block(loaded).get("runs"))):
            at, value = _moment(one.get("at")), _numeric(one.get("figure"))
            stated = _text(one.get("statement"))
            if (at is None or value is None or stated not in directions
                    or one.get("side") != performance.HEAD_SIDE or not since <= at < until):
                continue
            _latest(period, latest, Reading(
                PERFORMANCE, _text(one.get("target")), calls=1, value=value,
                lower_is_worse=directions[stated], statement=stated[:16]), at)


class Store:
    def __init__(self, records: Path, root: str) -> None:
        self.records, self.root = records, root
        self.held: dict[str, _Session] = {}
        self.unread: list[str] = []
        try:
            self.held = _read_store(records / "runs")
        except OSError as error:
            self.unread.append(f"the run log ({type(error).__name__})")

    def first(self) -> datetime | None:
        return min((at for one in self.held.values() if one.records
                    if (at := _moment(one.records[0].get("at"))) is not None), default=None)

    def landed(self, item: str) -> datetime | None:
        return min((at for one in self.held.values() for each in one.records
                    if _text(each.get("name")).startswith("land.py") and each.get("item") == item
                    and each.get("result") == "passed"
                    if (at := _moment(each.get("at"))) is not None), default=None)

    def period(self, since: datetime, until: datetime, not_version: str = "",
               kinds: Iterable[str] = ()) -> Period:
        wanted = set(kinds) or {TOKENS, PERFORMANCE, DEPLOY, *GUARDS, FAILURES, LENGTH}
        period = Period(unread=list(self.unread))
        chosen = _chosen(self.held, since, until, not_version)
        period.logs = sorted(one.leaf for one in chosen)
        damaged = [one for one in chosen if one.lost] + [
            one for one in self.held.values() if one.lost and not one.records]
        for one in damaged:
            period.unread += [f"run log of session {one.leaf[:8]}: {why}" for why in one.lost]
        _calls(period, chosen)
        _handbacks(period, self.records / "stops", chosen, since, until)
        if TOKENS in wanted:
            _tokens(period, self.root, since, until)
        if PERFORMANCE in wanted:
            _performance(period, self.records / "performance", self.root, since, until)
        if DEPLOY in wanted:
            _deploys(period, self.records / "figures", since, until)
        return period


def _transcript(case: Case) -> Path | None:
    import found_work  # noqa: PLC0415 -- the one reading of where a transcript is

    if case.transcript:
        return Path(case.transcript)
    main = found_work.transcript_of(case.session)
    if main is None or not case.agent:
        return main
    return main.with_suffix("") / "subagents" / f"agent-{case.agent}.jsonl"


def place(case: Case) -> tuple[str, int] | None:
    path = _transcript(case)
    if path is None:
        return None
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    if case.call:
        at = next((number for number, line in enumerate(lines, 1) if case.call in line), None)
        return (os.fspath(path), at) if at else None
    last: int | None = None
    for number, line in enumerate(lines, 1):
        if case.script and (case.script not in line or '"tool_use"' not in line):
            continue
        try:
            loaded: object = json.loads(line)
        except ValueError:
            continue
        stated = _text(_block(loaded).get("timestamp"))
        when = _moment(stated[:-1] + "+00:00" if stated.endswith("Z") else stated)
        if when is not None and when <= case.at:
            last = number
    return (os.fspath(path), last) if last else None
