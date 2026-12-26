#!/usr/bin/env python3

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol, runtime_checkable
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _retro_readings as readings  # noqa: E402
import config  # noqa: E402
import handback  # noqa: E402
import performance  # noqa: E402
import run_log  # noqa: E402
import session_figures  # noqa: E402
import stop_log  # noqa: E402
from _retro_readings import Period, Reading, Store  # noqa: E402
from run_log import Record, _block, _list, _text  # noqa: E402

NOW = datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc)
MARKER = "MARKER-7f3a"
PROJECT_SCRIPT = f"{MARKER}-tool.py"
GUARD, OTHER_GUARD = "context.py guard", "boundary.py hook"
RULE = "The session holding a claim"
SCRIPT, SLOWED, WAIT = "claim.py take", "claim.py status", "port.py --invoke settle"
PROJECTS_OWN = "local_checks.py run"
SESSION = "asking"
Votes = dict[str, list[tuple[str, str]]]


@runtime_checkable
class Carrier(Protocol):
    def main(self, argv: Sequence[str]) -> int: ...

    def _judge(self, state: Record, period: Period, votes: Votes, base: Record
               ) -> list[Record]: ...


def loaded(source: Path) -> Carrier:
    spec = importlib.util.spec_from_file_location(source.stem, source)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"{source} does not load")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    setattr(module, "HERE", HERE)
    carrier: object = module
    if not isinstance(carrier, Carrier):
        raise RuntimeError(f"{source} is not the review")
    return carrier


def dumped(value: Mapping[str, object]) -> str:
    return json.dumps(value)


def configured(review: Mapping[str, object]) -> str:
    import yaml  # noqa: PLC0415

    stated: object = yaml.safe_load(
        (HERE.parent / "config" / "examples" / "none.yaml").read_text(encoding="utf-8"))
    whole = _block(stated)
    bases = review.get("bases")
    if bases is not None:
        whole["host"] = {**_block(whole.get("host")), "landing": {
            "method": "squash", "delete_branch": "never", "bases": bases}}
    whole["context"] = {**_block(whole.get("context")), "review": {
        key: value for key, value in review.items() if key != "bases"}}
    text: str = yaml.safe_dump(whole, sort_keys=False)
    return text


def call(name: str, result: str = "passed", ms: int = 100, item: str = "7",
         kind: str = "script", reason: str = "", mark: str = "") -> Record:
    return {"kind": kind, "name": name, "result": result, "ms": ms, "item": item,
            "reason": reason, "call": mark, "version": "0.2.1"}


class Stated:
    def __init__(self, targets: Sequence[Record]) -> None:
        self.targets = config.as_value(targets)

    def get(self, _key: str) -> config.Value:
        return self.targets


class World:
    def __init__(self, base: Path, name: str, carrier: Carrier, own: bool = False,
                 settings: Mapping[str, object] | None = None) -> None:
        self.base = Path(os.path.realpath(base)) / name
        self.root, self.home = self.base / f"{MARKER}-repo", self.base / "home"
        self.store = self.home / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.fspath(self.root))
        self.root.mkdir(parents=True)
        self.carrier, self.now, self.session = carrier, NOW, SESSION
        subprocess.run(["git", "init", "-q", "-b", "main", os.fspath(self.root)], check=True)
        self.git = self.root / ".git"
        self.records = self.git / "mjolnir" / "records"
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "mjolnir.yaml").write_text(
            configured(settings or {}), encoding="utf-8")
        if own:
            (self.root / ".claude-plugin").mkdir()
            (self.root / ".claude-plugin" / "marketplace.json").write_text(dumped(
                {"plugins": [{"name": "mjolnir", "source": "./plugins/mjolnir"}]}),
                encoding="utf-8")
        self.requests = self.base / "requests"
        self.tools = self.base / "bin"
        self.tools.mkdir()
        for tool in ("gh", "curl", "wget"):
            (self.tools / tool).write_text(f"#!/bin/sh\necho {tool} >> '{self.requests}'\n",
                                           encoding="utf-8")
            (self.tools / tool).chmod(0o755)
        self.said = ""
        self.landed: list[tuple[datetime, str]] = []
        self.transcript(SESSION, [{"type": "user", "origin": {"kind": "human"},
                                   "message": {"role": "user", "content": f"start {MARKER}"}}])

    def environment(self) -> dict[str, str]:
        return {**os.environ, "CLAUDE_CONFIG_DIR": os.fspath(self.home),
                "CLAUDE_CODE_SESSION_ID": self.session, run_log.SUITE: "1",
                "PATH": f"{self.tools}{os.pathsep}{os.environ.get('PATH', '')}"}

    @contextlib.contextmanager
    def on(self) -> Iterator[None]:
        def refused(*_given: object) -> None:
            with self.requests.open("a", encoding="utf-8") as out:
                out.write("socket\n")
            raise OSError("no connection leaves a review")

        with (mock.patch.dict(os.environ, self.environment()),
              mock.patch.object(run_log, "_now", lambda: self.now),
              mock.patch.object(socket.socket, "connect", refused)):
            yield

    def run(self, *argv: str) -> tuple[int, Record]:
        out, err = io.StringIO(), io.StringIO()
        with self.on(), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.carrier.main([*argv, "--root", os.fspath(self.root)])
        self.said += out.getvalue() + err.getvalue()
        try:
            value: object = json.loads(out.getvalue())
        except ValueError:
            value = {"text": out.getvalue(), "error": err.getvalue()}
        return code, _block(value) if isinstance(value, dict) else {"list": value}

    def land(self, *landings: tuple[datetime, str]) -> None:
        self.landed += landings
        stream = ""
        for number, (at, text) in enumerate(sorted(self.landed), 1):
            said = f"{text}\n"
            stream += (f"commit refs/remotes/origin/main\nmark :{number}\n"
                       f"committer A <> {int(at.timestamp())} +0000\n"
                       f"data {len(said.encode())}\n{said}"
                       + (f"from :{number - 1}\n" if number > 1 else "") + "\n")
        subprocess.run(["git", "fast-import", "--quiet", "--force"], cwd=self.root, input=stream,
                       text=True, check=True)
        (self.git / "refs" / "remotes" / "origin").mkdir(parents=True, exist_ok=True)
        (self.git / "refs" / "remotes" / "origin" / "HEAD").write_text(
            "ref: refs/remotes/origin/main\n", encoding="utf-8")

    def due(self) -> None:
        self.land(*((self.now - timedelta(hours=one + 1), f"a landing (#{900 + one})")
                    for one in range(10)))

    def log(self, session: str, at: datetime, rows: Sequence[Record],
            hooks: Mapping[str, Sequence[int]] | None = None) -> Path:
        month = self.records / "runs" / at.strftime("%Y-%m")
        month.mkdir(parents=True, exist_ok=True)
        path = month / f"{session}.jsonl"
        path.write_text("".join(dumped({
            **row, "session": session, "n": number,
            "at": run_log._stamp(at + timedelta(seconds=number))}) + "\n"
            for number, row in enumerate(rows, 1)), encoding="utf-8")
        (month / f"{session}.counts.json").write_text(dumped(
            {"lines": len(rows), "hooks": hooks or {}}), encoding="utf-8")
        return path

    def transcript(self, session: str, lines: Sequence[Mapping[str, object]]) -> None:
        path = self.store / f"{session}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(dumped(one) + "\n" for one in lines), encoding="utf-8")

    def guarded(self, session: str, at: datetime, refused: int, passed: int = 80,
                name: str = GUARD, item: str = "7") -> None:
        marks = [f"toolu_{session}_{one}" for one in range(refused)]
        self.log(session, at, [call(name, "refused", kind="hook", reason=RULE, mark=one, item=item)
                               for one in marks],
                 {f"{item}|PreToolUse|{name}": [passed, passed * 50, 60]} if passed else {})
        self.transcript(session, [
            {"type": "assistant", "timestamp": run_log._stamp(at), "message": {"content": [
                {"type": "tool_use", "id": one, "input": {"command": f"cat /{MARKER}"}}]}}
            for one in marks])

    def report(self, wrong: Callable[[str, int], str], **more: object) -> str:
        loaded_sample: object = json.loads(
            (self.records / "retro" / "sample.json").read_text(encoding="utf-8"))
        found: list[Record] = []
        seen: dict[str, int] = {}
        for one in (_block(each) for each in _list(_block(loaded_sample).get("cases"))):
            guard = _text(one.get("guard"))
            seen[guard] = seen.get(guard, 0) + 1
            cause = wrong(guard, seen[guard])
            found.append({"id": one.get("id"), "verdict": "wrong" if cause else "right",
                          **({"cause": cause} if cause else {}), **more})
        given = json_of(dumped({"worker": "critic", "findings": found}))
        path, _digest = handback.keep(os.fspath(self.records), "here", "c1", "mjolnir:critic",
                                      handback_document(given))
        return path

    def state(self) -> Record:
        found: object = json.loads(
            (self.records / "retro" / "state.json").read_text(encoding="utf-8"))
        return _block(found)

    def keep_state(self, value: Record) -> None:
        (self.records / "retro").mkdir(parents=True, exist_ok=True)
        (self.records / "retro" / "state.json").write_text(dumped(value), encoding="utf-8")

    def questions(self, said: Record) -> list[str]:
        return [_text(_block(one).get("question")) for one in _list(said.get("questions"))]

    def finding(self, said: Record, at: int = 0) -> str:
        asked = _list(said.get("questions"))
        return _text(_block(asked[at]).get("finding")) if len(asked) > at else ""


def handback_document(value: object) -> config.Block:
    return config.as_block(config.as_value(value))


def wrong_of(number: int, guard: str = GUARD, cause: str = "mjolnir") -> Callable[[str, int], str]:
    return lambda name, at: cause if name.startswith(guard) and at <= number else ""


class Suite:
    def __init__(self, base: Path, carrier: Carrier) -> None:
        self.base, self.carrier = base, carrier
        self.failures = 0
        self.stopped = ""
        self.said: list[str] = []

    def check(self, label: str, held: bool, why: object = "") -> None:
        self.said.append(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        self.failures += 0 if held else 1

    def world(self, name: str, own: bool = False, settings: Mapping[str, object] | None = None) -> World:
        return World(self.base, name, self.carrier, own, settings)

    def reads(self) -> None:
        self.said.append("what the records say:")
        world = self.world("reads")
        week = NOW - timedelta(days=6)
        rows = [call(SLOWED, ms=ms) for ms in (100, 300, 200)]
        rows += [call(SCRIPT, "failed", item=""), call(SCRIPT, "answered"), call(WAIT, ms=9_000_000),
                 call("port.py --port"), call("question", kind="wait", result="started"),
                 call("question", kind="wait", result="ended")]
        world.log("one", week, rows, {"|PreToolUse|" + GUARD: [30, 900, 90],
                                      "7|PreToolUse|" + GUARD: [10, 300, 90]})
        world.log("before", NOW - timedelta(days=9), [call(SLOWED, ms=50_000)])
        period = Store(world.records, os.fspath(world.root)).period(
            NOW - timedelta(days=7), NOW, kinds=[readings.LENGTH])
        by = period.readings
        length, failed = by.get(f"length|{SLOWED}"), by.get(f"failures|{SCRIPT}")
        hook = by.get(f"length|{GUARD}|hook")
        self.check("a script's length is the median of its calls in the period",
                   length is not None and (length.value, length.calls) == (200, 3), length)
        self.check("a passing hook's is its mean, with the calls under no issue counted",
                   hook is not None and (hook.value, hook.calls, hook.no_issue) == (30, 40, 30),
                   hook)
        self.check("⛔ an exit status that is an answer is no failure",
                   failed is not None and (failed.calls, failed.hits, failed.no_issue) == (2, 1, 1),
                   failed)
        self.check("⛔ a wait is listed apart and is no reading",
                   period.waits == {WAIT: 1, "question": 1}
                   and not any(WAIT in key for key in by), period.waits)
        self.check("a call kept with no operation is counted and compared with nothing",
                   period.unknown_operation == 1 and not any("--port" in key for key in by))
        damaged = world.log("torn", week, [call(SCRIPT)])
        damaged.write_text(damaged.read_text(encoding="utf-8") + "{torn\n", encoding="utf-8")
        uncounted = world.log("uncounted", week, [call(SCRIPT)])
        uncounted.with_name("uncounted.counts.json").unlink()
        world.log("gone", week, [call(SCRIPT)]).unlink()
        shut = world.log("shut", week, [])
        shut.unlink()
        shut.mkdir()
        unread = Store(world.records, os.fspath(world.root)).period(
            NOW - timedelta(days=7), NOW, kinds=[readings.LENGTH]).unread
        for name, why in (("torn", "damaged"), ("uncounte", "counts"), ("gone", "gone"),
                          ("shut", "could not be read")):
            self.check(f"⛔ what is {why} is named", any(name in one and why in one
                                                       for one in unread), unread)
        lines = [{"at": run_log._stamp(NOW - timedelta(days=day)), "target": "smoke", "check": "one",
                  "figure": figure, "value": value, "bound": bound}
                 for day, figure, value, bound in (
                     (3, "cases", 9, {"min": 5}), (2, "cases", 8, {"min": 5}),
                     (2, "either", 3, {"min": 1, "max": 9}), (2, "lost", None, {"max": 9}))]
        kept = world.records / "figures" / "2026-06.jsonl"
        kept.parent.mkdir(parents=True)
        kept.write_text("".join(dumped(one) + "\n" for one in lines), encoding="utf-8")
        found = {key: (one.value, one.lower_is_worse) for key, one in Store(
            world.records, os.fspath(world.root)).period(NOW - timedelta(days=7), NOW, kinds=[
                readings.DEPLOY]).readings.items() if one.kind == readings.DEPLOY}
        self.check("a deploy figure is read where one bound says which way is worse",
                   found == {"deploy|smoke one cases": (8, True)}, found)

    def _found(self, one: Reading, base: float | None = None, base_calls: int = 20,
               votes: Sequence[str] = (), models: Sequence[str] = ()) -> int:
        period = Period(readings={one.key: one})
        was: Record = {} if base is None else {
            one.key: {"value": base, "calls": base_calls, "models": list(models)}}
        given: Votes = {one.key: [("wrong", vote) if vote else ("right", "") for vote in votes]}
        return len(self.carrier._judge({}, period, given, was))

    def limits(self) -> None:
        self.said.append("each limit, one below it and at it:")

        def failures(calls: int, hits: int) -> int:
            return self._found(Reading(readings.FAILURES, SCRIPT, calls=calls, hits=hits,
                                       value=hits / calls))

        def refusals(hits: int, wrong: int, judged: int = 10) -> int:
            return self._found(Reading(readings.REFUSALS, GUARD, RULE, calls=100, hits=hits),
                               votes=["mjolnir"] * wrong + [""] * (judged - wrong))

        def length(value: float, calls: int = 20, base: float | None = 100) -> int:
            return self._found(Reading(readings.LENGTH, SLOWED, calls=calls, value=value), base)

        self.check("⛔ 19 calls with half of them failed is none, and 20 is one",
                   (failures(19, 10), failures(20, 10)) == (0, 1))
        self.check("⛔ one failure in 20 calls is none, and two is one",
                   (failures(20, 1), failures(20, 2)) == (0, 1))
        self.check("⛔ 19 refusals all wrong is none, and 20 is one",
                   (refusals(19, 10), refusals(20, 10)) == (0, 1))
        self.check("⛔ five wrong of ten is none, and six is one",
                   (refusals(20, 5), refusals(20, 6)) == (0, 1))
        self.check("⛔ nine cases judged is none", refusals(20, 9, 9) == 0)
        self.check("⛔ a length just under a quarter worse is none, and a quarter is one",
                   (length(124.9), length(125)) == (0, 1))
        self.check("⛔ a doubled length over 19 calls is none",
                   (length(200, 19), length(200, 20)) == (0, 1))
        self.check("⛔ nor is one over 19 calls at the last review", self._found(Reading(
            readings.LENGTH, SLOWED, calls=20, value=200), 100, base_calls=19) == 0)
        self.check("⛔ and none at the first review", length(200, base=None) == 0)

        def tokens(*models: str) -> int:
            return self._found(Reading(readings.TOKENS, "the first window", calls=20, value=200,
                                       models=list(models)), 100, models=["a"])

        self.check("⛔ tokens are compared only on the same models", (tokens("a", "b"), tokens("a"))
                   == (0, 1))
        self.check("a figure whose bound is a minimum is worse when it falls", [
            self._found(Reading(readings.DEPLOY, "smoke", calls=1, value=value,
                                lower_is_worse=True), 100) for value in (76, 75, 200)] == [0, 1, 0])

    def due(self) -> None:
        self.said.append("when a review is due:")

        def answers(name: str, days: float, landings: int, settings: Mapping[str, object] | None = None,
                    change: Callable[[World], None] | None = None) -> tuple[int, Record]:
            world = self.world(name, settings=settings)
            world.log("one", NOW - timedelta(days=days), [call(SCRIPT)])
            world.land(*((NOW - timedelta(hours=one + 1), f"a landing (#{900 + one})")
                         for one in range(landings)))
            if change is not None:
                change(world)
            answer = world.run("decide")
            self.check(f"{name}: no request is made", not world.requests.exists())
            return answer

        def holds(world: World) -> None:
            path = world.git / "mjolnir" / "sessions" / f"{SESSION}.json"
            path.parent.mkdir(parents=True)
            path.write_text(dumped({"session": SESSION, "claims": [
                {"item": "7", "tree": os.fspath(world.base / "gone"), "branch": "feature/7-a"}]}),
                encoding="utf-8")

        def silent(world: World) -> None:
            world.transcript(SESSION, [{"type": "assistant", "message": {"content": "hello"}}])

        self.check("⛔ seven days with ten landings is due",
                   answers("due", 7.01, 10)[0] == 0)
        for name, days, landings, settings, change in (
                ("six-days", 6.0, 10, None, None), ("nine-landings", 7.01, 9, None, None),
                ("turned-off", 7.01, 10,
                 {"absent_reason": "nobody reads it"}, None),
                ("holds-an-issue", 7.01, 10, None, holds), ("nobody-typed", 7.01, 10, None, silent)):
            answer = answers(name, days, landings, settings, change)
            self.check(f"⛔ {name}: the start says nothing", answer == (3, {"due": False}), answer)
        def elsewhere(world: World) -> None:
            subprocess.run(["git", "update-ref", "refs/remotes/origin/release/1.0",
                            "refs/remotes/origin/main"], cwd=world.root, check=True)
            subprocess.run(["git", "update-ref", "refs/remotes/origin/main",
                            "refs/remotes/origin/main~9"], cwd=world.root, check=True)

        self.check("a landing on a branch the project names is counted", (
            answers("on-main-alone", 7.01, 10, change=elsewhere)[0],
            answers("on-a-release", 7.01, 10, {"bases": ["release/*"]}, elsewhere)[0]) == (3, 0))
        self.check("a project's own numbers are read", answers(
            "own-numbers", 2.01, 3,
            {"every_days": 2, "every_landings": 3})[0] == 0)

        def lost(world: World) -> None:
            world.keep_state({"done": {"until": run_log._stamp(NOW - timedelta(days=1)),
                                       "logs": {"one": {}, "two": {}}, "figures": {}}})

        code, said = answers("a-log-gone", 9, 10, change=lost)
        self.check("⛔ a log that was read and is gone is named", code == 4
                   and "1 session file" in str(said.get("unread")), said)

        def torn(world: World) -> None:
            world.keep_state({})
            (world.records / "retro" / "state.json").write_text("{torn", encoding="utf-8")

        code, said = answers("torn-state", 9, 10, change=torn)
        self.check("⛔ and so is the review's own state, damaged", code == 4 and bool(
            said.get("unread")), said)

        world = self.world("lease")
        world.log("one", NOW - timedelta(days=8), [call(SCRIPT)])
        world.due()
        world.transcript("second", [{"type": "user", "message": {"role": "user", "content": "go"}}])
        codes = [world.run("decide")[0]]
        codes.append(world.run("decide")[0])
        world.session = "second"
        codes.append(world.run("decide")[0])
        world.now = NOW + timedelta(minutes=61)
        codes.append(world.run("decide")[0])
        self.check("⛔ one session has it, again at once, and another once an hour has passed",
                   codes == [0, 0, 3, 0], codes)

    def together(self) -> None:
        self.said.append("two sessions starting together:")
        world = self.world("together")
        now = datetime.now(timezone.utc)
        world.now = now
        world.log("one", now - timedelta(days=8), [call(SCRIPT)])
        world.due()
        world.transcript("second", [{"type": "user", "message": {"role": "user", "content": "go"}}])
        rounds: list[list[int]] = []
        for _round in range(4):
            (world.records / "retro" / "open.json").unlink(missing_ok=True)
            pair = [subprocess.Popen(
                [sys.executable, os.fspath(HERE / "retro.py"), "decide", "--root",
                 os.fspath(world.root)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env={**world.environment(), "CLAUDE_CODE_SESSION_ID": session})
                for session in (SESSION, "second")]
            rounds.append(sorted(one.wait() for one in pair))
        self.check("⛔ one is told to ask and the other says nothing, each time",
                   rounds == [[0, 3]] * 4, rounds)

    def _planted(self, name: str, own: bool = False) -> World:
        world = self.world(name, own)
        old = NOW - timedelta(days=12)
        world.log("old", old, [call(SLOWED, ms=100, item="") for _one in range(20)]
                  + [call(WAIT, ms=1000)])
        world.now = old + timedelta(days=1)
        world.land(*((old + timedelta(hours=one), "before") for one in range(10)))
        with world.on():
            (world.records / "retro").mkdir(parents=True)
            (world.records / "retro" / "open.json").write_text(dumped(
                {"session": SESSION, "at": run_log._stamp(world.now)}), encoding="utf-8")
        first = world.run("collect")
        self.check(f"{name}: the first review compares no length and is done",
                   first == (3, {}) and "until" in _block(world.state().get("done")), first)
        world.now = NOW
        world.due()
        world.guarded("wrong", NOW - timedelta(days=3), 25)
        world.guarded("right", NOW - timedelta(days=3), 30, name=OTHER_GUARD, item="")
        world.log("calls", NOW - timedelta(days=2),
                  [call(SCRIPT, "failed" if one < 2 else "answered", item="") for one in range(20)]
                  + [call(SLOWED, ms=140) for _one in range(20)] + [call(WAIT, ms=9_000_000)])
        return world

    def sample(self) -> None:
        self.said.append("a planted review, from its start to its answers:")
        world = self._planted("whole")
        self.check("it is due", world.run("decide")[0] == 0)
        code, said = world.run("collect")
        self.check("a sample is drawn, ten cases to a guard", code == 0 and [
            _block(one).get("cases") for one in _list(said.get("guards"))] == [10, 10], said)
        path = world.records / "retro" / "sample.json"
        drawn = path.read_text(encoding="utf-8")
        world.run("collect")
        self.check("⛔ the same records at the same time draw the same cases",
                   path.read_text(encoding="utf-8") == drawn)
        cases = [_block(one) for one in _list(_block(json_of(drawn)).get("cases"))]
        lines = {_text(one.get("transcript")): Path(_text(one.get("transcript"))).read_text(
            encoding="utf-8").splitlines() for one in cases}
        self.check("each case names the line its call is at", all(
            "toolu_" in lines[_text(one.get("transcript"))][run_log._number(one.get("line")) - 1]
            for one in cases) and len({(str(one.get("transcript")), str(one.get("line")))
                                       for one in cases}) == 20)
        brief = _text(world.run("form")[1].get("text"))
        self.check("the critic's brief names the sample and the report's shape",
                   os.fspath(path) in brief and '"worker": "critic"' in brief, brief)
        extra = world.report(wrong_of(6), note=MARKER)
        code, _said = world.run("judged", "--file", extra)
        self.check("⛔ a report holding more than an id, a verdict and a cause is refused", code == 1)
        report = Path(world.report(wrong_of(6)))
        whole = report.read_text(encoding="utf-8")
        report.write_text(whole.replace("wrong", "right", 1), encoding="utf-8")
        self.check("⛔ and so is one edited since it was handed back",
                   world.run("judged", "--file", os.fspath(report))[0] == 1)
        report.write_text(whole, encoding="utf-8")
        code, said = world.run("judged", "--file", os.fspath(report))
        asked = world.questions(said)
        self.check("⛔ the wrong guard, the failing script and the slowed one are found, in order",
                   code == 0 and len(asked) == 3 and GUARD in asked[0] and SCRIPT in asked[1]
                   and SLOWED in asked[2], asked)
        self.check("⛔ the guard that was right and the long wait are not",
                   not any(OTHER_GUARD in one or WAIT in one for one in asked)
                   and _block(said.get("waits, never compared")) == {WAIT: 1}, said)
        if len(asked) == 3:
            self.check("each states its figures", all(
                part in one for one, parts in zip(asked, (
                    ("25 refusals", "105 calls", "6 of 10"), ("2 of 20 calls failed",),
                    ("0.10 s", "0.14 s")), strict=True) for part in parts), asked)
            self.check("⛔ calls made for no issue are counted, and named so",
                       "20 of the calls were for no issue" in asked[1], asked[1])
        self.check("⛔ a review with an answer owed is still due", world.run("decide")[0] == 0)
        first = world.finding(said)
        world.run("answer", "--finding", first, "--declined")
        self.check("and with one of them answered", world.run("decide")[0] == 0)
        for at in (1, 2):
            world.run("answer", "--finding", world.finding(said, at), "--declined")
        self.check("⛔ and is not once all are", world.run("decide")[0] == 3)
        self.check("⛔ no output holds a word of a log or a transcript",
                   MARKER not in world.said.replace(os.fspath(world.root), ""), world.said)
        self.check("⛔ and no request was made", not world.requests.exists())

        few = self.world("few")
        few.guarded("few", NOW - timedelta(days=2), 25)
        few.transcript("few", [{"id": f"toolu_few_{one}"} for one in range(9)])
        few.keep_state({})
        self._have(few)
        code, said = few.run("collect")
        self.check("⛔ nine cases left to read is no finding, and the guard is named unread",
                   code == 4 and "9 of 10" in str(said.get("unread")), said)

        many = self.world("many")
        for one in range(40):
            many.log(f"s{one}", NOW - timedelta(days=2), [
                call(f"{name}.py", "failed") for name in ("a", "b", "c", "d", "e")])
        self._have(many)
        code, said = many.run("collect")
        self.check("⛔ three are shown, and the rest are counted", len(many.questions(said)) == 3
                   and _text(said.get("left over")).startswith("2 more"), said)
        self.check("what is printed does not grow with the records", len(many.said) < 4000,
                   len(many.said))

        stops = self.world("stops")
        self._stops(stops)
        self._have(stops)
        code, said = stops.run("collect")
        code, said = stops.run("judged", "--file", stops.report(wrong_of(10, stop_log.ARMS[0])))
        verdicts = [one.verdicts for one in stop_log.fold(stop_log.events(
            stops.records / "stops")[0]) if one.verdicts]
        self.check("a hand-back's verdict is written to the log it came from",
                   len(verdicts) == 10 and len(stops.questions(said)) == 1, (verdicts, said))

    def _stops(self, world: World) -> None:
        at = NOW - timedelta(days=2)
        world.log("ended", at, [call("turn", "ended", kind="turn") for _one in range(30)])
        world.transcript("ended", [{"type": "user", "timestamp": run_log._stamp(at)}])
        path = world.records / "stops" / "2026-06.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text("".join(dumped(
            {"event": "handed", "id": f"h{one}", "at": run_log._stamp(at + timedelta(minutes=one + 1)),
             "session": "ended", "turn": str(one), "arms": {stop_log.ARMS[0]: [MARKER]},
             "transcript": os.fspath(world.store / "ended.jsonl")}) + "\n"
            for one in range(20)), encoding="utf-8")

    def _have(self, world: World) -> None:
        (world.records / "retro").mkdir(parents=True, exist_ok=True)
        (world.records / "retro" / "open.json").write_text(dumped(
            {"session": world.session, "at": run_log._stamp(world.now)}), encoding="utf-8")

    def quiet(self) -> None:
        self.said.append("a review with nothing to say:")
        world = self.world("quiet")
        world.log("one", NOW - timedelta(days=8), [call(SCRIPT) for _one in range(30)])
        world.due()
        codes = [world.run("decide")[0]]
        answer = world.run("collect")
        codes.append(world.run("decide")[0])
        self.check("⛔ it prints no question and is done", answer == (3, {}) and codes == [0, 3],
                   (answer, codes))
        world.now = NOW + timedelta(days=8)
        world.log("two", NOW + timedelta(days=2), [call(SCRIPT)]).unlink()
        world.log("three", NOW + timedelta(days=2), [call(SCRIPT)])
        self._have(world)
        code, said = world.run("collect")
        self.check("⛔ over a record that is unread, it names the record",
                   code == 4 and "gone" in str(said.get("unread")), said)

    def answers(self) -> None:
        self.said.append("where an accepted finding goes:")
        for name, own in (("elsewhere", False), ("own", True)):
            world = self._planted(name, own)
            world.run("decide")
            world.run("collect")
            said = world.run("judged", "--file", world.report(wrong_of(6)))[1]
            given = world.run("answer", "--finding", world.finding(said), "--accepted")[1]
            kept = world.run("findings", "--mjolnir")[1].get("list")
            if own:
                self.check("⛔ in Mjolnir's own repository it is filed at that root", given.get(
                    "file at") == os.fspath(world.root) and kept == []
                           and not world.requests.exists(), given)
                continue
            self.check("⛔ in another project a finding about Mjolnir has no place to file",
                       "file at" not in given and "text" not in given and "kept" in given, given)
            text = json.dumps(kept)
            self.check("⛔ what is kept holds nothing of the project", bool(kept) and not any(
                one in text for one in (MARKER, "wrong_", "toolu", "\"7\"", SESSION,
                                        os.fspath(world.base))), text)
            one = _block(_list(kept)[0]) if _list(kept) else {}
            self.check("and its name, rule, counts and version", (
                one.get("name"), one.get("reason"), one.get("hits"), one.get("calls"))
                == (GUARD, RULE, 25, 105) and one.get("versions") == ["0.2.1"], one)
            self.check("⛔ no request was made", not world.requests.exists())
            self.check("a finding kept here takes no issue", world.run(
                "filed", "--finding", world.finding(said), "--item", "31")[0] == 1)

        world = self.world("own-names")
        world.log("one", NOW - timedelta(days=2),
                  [call(PROJECT_SCRIPT, "failed") for _one in range(20)]
                  + [call(PROJECTS_OWN, "failed") for _one in range(20)])
        self._have(world)
        said = world.run("collect")[1]
        ids = {name: world.finding(said, at) for at, one in enumerate(world.questions(said))
               for name in (PROJECT_SCRIPT, PROJECTS_OWN) if name in one}
        code, _given = world.run("answer", "--finding", ids.get(PROJECT_SCRIPT, ""), "--accepted")
        self.check("⛔ a finding naming no script Mjolnir ships is refused whole", code == 1
                   and world.run("findings", "--mjolnir")[1].get("list") == [])
        given = world.run("answer", "--finding", ids.get(PROJECTS_OWN, ""), "--accepted")[1]
        self.check("a finding of the project's own is filed at the root the review ran in",
                   given.get("file at") == os.fspath(world.root) and world.run(
                       "filed", "--finding", ids.get(PROJECTS_OWN, ""), "--item", "31")[0] == 0
                   and not world.requests.exists(), given)

        world = self._planted("settings")
        world.run("decide")
        world.run("collect")
        said = world.run("judged", "--file", world.report(wrong_of(6, cause="configuration")))[1]
        given = world.run("answer", "--finding", world.finding(said), "--accepted")[1]
        self.check("and so is one of its configuration, naming the setting",
                   given.get("file at") == os.fspath(world.root)
                   and "context_guard" in _text(given.get("text")), given)

        world = self.world("proposed")
        world.guarded("again", NOW - timedelta(days=2), 25)
        path = next((world.records / "runs").glob("*/again.jsonl"))
        path.write_text(path.read_text(encoding="utf-8").replace(
            RULE, "A read this session has already made"), encoding="utf-8")
        world.guarded("odd", NOW - timedelta(days=2), 25, name="holder.py guard")
        self._have(world)
        world.run("collect")
        said = world.run("judged", "--file", world.report(lambda _name, _at: "configuration"))[1]
        texts = sorted(_text(world.run("answer", "--finding", world.finding(said, at), "--accepted")[1]
                             .get("text")) for at in (0, 1))
        self.check("the lines are proposed where the records say them, and no setting is guessed",
                   any("reread: allow" in one for one in texts)
                   and any("do not say which setting" in one for one in texts), texts)

    def _fixed(self, name: str, calls: int, ms: int, landed: str = "A fix (#31)") -> str:
        world = self.world(name)
        at = NOW - timedelta(days=5)
        key = f"{readings.LENGTH}|{PROJECTS_OWN}"
        world.keep_state({
            "done": {"until": run_log._stamp(NOW - timedelta(days=9)), "figures": {}, "logs": []},
            "decided": [{"id": "f1", "key": key, "kind": readings.LENGTH, "models": [], "name": PROJECTS_OWN,
                         "figure": 1000, "calls": 20, "decision": "accepted", "cause": "project",
                         "at": run_log._stamp(at - timedelta(hours=1))}]})
        world.run("filed", "--finding", "f1", "--item", "31")
        world.land((at, landed))
        world.log("before-it", at - timedelta(hours=2), [call(PROJECTS_OWN, ms=9000)] * 30)
        world.log("since", at + timedelta(days=1), [call(PROJECTS_OWN, ms=ms)] * calls)
        self._have(world)
        return " ".join(str(one) for one in _list(world.run("collect")[1].get("earlier fixes")))

    def fixes(self) -> None:
        self.said.append("whether a fix worked:")
        for name, ms, verdict in (("faster", 750, "better"), ("alike", 751, "unchanged"),
                                  ("still", 1249, "unchanged"), ("slower", 1250, "worse")):
            said = self._fixed(name, 20, ms)
            self.check(f"⛔ {ms} ms after 1000 is {verdict}, with both figures",
                       f": {verdict}. Before 1.00 s, after {ms / 1000:.2f} s" in said, said)
        said = self._fixed("too-few", 19, 500)
        self.check("⛔ 19 calls after it are too few, and no verdict is given",
                   "too few calls yet" in said and "better" not in said, said)
        said = self._fixed("unlanded", 20, 500, "Another change (#30)")
        self.check("a fix that has not landed is said to be waiting", "no landing" in said, said)
        said = self._fixed("mentions", 20, 500, "Another change (#30)\n\nIt follows (#31) closely")
        self.check("⛔ nor has one another change only mentions", "no landing" in said, said)
        said = self._fixed("closes", 20, 500, "A change (#40)\n\nCloses #31")
        self.check("a landing that closes the issue is its landing", ": better" in said, said)
        said = self._fixed("squashed", 20, 500,
                           "A change (#40)\n\n* Its first part\n\n* Its second part (#31)")
        self.check("and so is one whose squashed commit carries the issue's number",
                   ": better" in said, said)

        world = self.world("quieter")
        guard: Record = {"id": "g1", "key": f"{readings.REFUSALS}|{GUARD}|{RULE}",
                         "kind": readings.REFUSALS, "name": GUARD, "reason": RULE, "figure": 15.0,
                         "decision": "accepted", "cause": "mjolnir", "versions": ["0.2.0"],
                         "kept": True, "at": run_log._stamp(NOW - timedelta(days=5))}
        world.keep_state({"decided": [guard]})
        world.log("since", NOW - timedelta(days=2), [call(SCRIPT)],
                  {f"7|PreToolUse|{GUARD}": [20, 100, 9]})
        self._have(world)
        said = str(world.run("collect")[1].get("earlier fixes"))
        self.check("⛔ a guard that refused nothing in 20 calls since reads better",
                   "better" in said and "after 0 wrong" in said, said)
        world = self.world("same-version")
        world.keep_state({"decided": [{**guard, "versions": ["0.2.1"]}]})
        world.log("since", NOW - timedelta(days=2), [call(SCRIPT)],
                  {f"7|PreToolUse|{GUARD}": [20, 100, 9]})
        self._have(world)
        said = str(world.run("collect")[1].get("earlier fixes"))
        self.check("⛔ a kept finding is read over another version's calls alone",
                   "too few calls yet to say, 0 of 20" in said, said)

    def declined(self) -> None:
        self.said.append("a finding the person declined:")
        for name, failed, asked in (("holds", 40, False), ("just-under", 49, False),
                                    ("a-quarter-worse", 50, True)):
            world = self.world(name)
            world.keep_state({"decided": [{
                "id": "d1", "key": f"{readings.FAILURES}|{SCRIPT}", "kind": readings.FAILURES,
                "name": SCRIPT, "figure": 0.4, "decision": "declined"}]})
            world.log("one", NOW - timedelta(days=2), [
                call(SCRIPT, "failed" if one < failed else "passed") for one in range(100)])
            self._have(world)
            found = world.questions(world.run("collect")[1])
            self.check(f"⛔ {failed} % after 40 % is {'' if asked else 'not '}asked again",
                       bool(found) == asked and (not asked or (
                           "declined it at 40 %" in found[0] and "it is 50 %" in found[0])), found)


    def cut(self) -> None:
        self.said.append("what a review leaves for the next one:")
        world = self.world("fix-then-cut")
        at = NOW - timedelta(days=5)
        world.keep_state({
            "done": {"until": run_log._stamp(NOW - timedelta(days=9)), "figures": {}, "logs": {}},
            "decided": [{"id": "f1", "key": f"{readings.FAILURES}|{PROJECTS_OWN}", "item": "31",
                         "kind": readings.FAILURES, "name": PROJECTS_OWN, "figure": 0.5,
                         "calls": 20, "decision": "accepted", "cause": "project",
                         "at": run_log._stamp(at - timedelta(hours=1))}]})
        world.land((at, "A fix (#31)"))
        world.log("before", at - timedelta(hours=9), [call(PROJECTS_OWN, "failed")] * 20)
        world.log("since", at + timedelta(days=1), [call(PROJECTS_OWN)] * 20
                  + [call(SCRIPT, "failed")] * 20)
        self._have(world)
        first, second = world.run("collect")[1], world.run("collect")[1]
        self.check("⛔ a review cut short says again whether a fix worked, and asks the same",
                   ": better" in str(first.get("earlier fixes")) and first == second
                   and [SCRIPT in one for one in world.questions(second)] == [True], second)

        world = self.world("left-over")
        for one in range(40):
            world.log(f"s{one}", NOW - timedelta(days=2), [
                call(f"{name}.py", "failed") for name in ("a", "b", "c", "d", "e")])
        self._have(world)
        said = world.run("collect")[1]
        names = set(world.questions(said))
        for one in range(3):
            world.run("answer", "--finding", world.finding(said, one), "--declined")
        world.now = NOW + timedelta(days=8)
        world.log("later", NOW + timedelta(days=2), [call(SCRIPT)])
        self._have(world)
        again = world.questions(world.run("collect")[1])
        self.check("⛔ a finding left over is put at the next review, with its figures",
                   len(again) == 2 and not names & set(again) and all(
                       "40 of 40 calls failed" in one and "left over" in one for one in again), again)

        world = self.world("declined-then-left")
        failing: Record = {"id": "d1", "key": f"{readings.FAILURES}|{SCRIPT}", "name": SCRIPT,
                           "kind": readings.FAILURES, "cause": "mjolnir", "calls": 40, "hits": 40}
        closed = NOW - timedelta(days=9)
        world.keep_state({
            "done": {"until": run_log._stamp(closed), "figures": {}, "logs": {}},
            "decided": [{**failing, "figure": 0.4, "decision": "declined",
                         "at": run_log._stamp(closed - timedelta(days=9))}],
            "left": [{**failing, "figure": 1.0, "declined_at": 0.4}]})
        world.log("one", NOW - timedelta(days=2), [call(SCRIPT)])
        self._have(world)
        again = world.questions(world.run("collect")[1])
        self.check("⛔ and so is one that was declined before it got worse and was left over",
                   len(again) == 1 and "declined it at 40 %" in again[0], again)

        world = self.world("not-filed")
        world.log("one", NOW - timedelta(days=8), [call(PROJECTS_OWN, "failed")] * 20)
        world.due()
        world.run("decide")
        said = world.run("collect")[1]
        world.run("answer", "--finding", world.finding(said), "--accepted")
        due = world.run("decide")[0]
        owed = _list(world.run("collect")[1].get("still to file"))
        self.check("⛔ an accepted finding nobody filed yet keeps the review due, and is printed again",
                   due == 0 and len(owed) == 1 and bool(_block(owed[0]).get("text")), (due, owed))
        world.run("filed", "--finding", world.finding(said), "--nowhere")
        self.check("and one said to be filed nowhere ends it", world.run("decide")[0] == 3)
        world.now = NOW + timedelta(days=8)
        world.log("two", NOW + timedelta(days=2), [call(PROJECTS_OWN, "failed")] * 20)
        self._have(world)
        self.check("and is asked about again", len(world.questions(world.run("collect")[1])) == 1)

        world = self.world("no-log")
        until = run_log._stamp(NOW - timedelta(days=9))
        world.keep_state({"done": {"until": until, "figures": {}, "logs": {}}})
        (world.records / "runs").write_text("", encoding="utf-8")
        self._have(world)
        code, said = world.run("collect")
        self.check("⛔ a run log that does not read is named, and its period is reviewed later",
                   code == 4 and "run log" in str(said.get("unread"))
                   and _block(world.state().get("done")).get("until") == until, said)

        world = self.world("turns")
        names_of = ("a.py x", "b.py x", "c.py x", "d.py x")
        for one, name in enumerate(names_of):
            world.guarded(f"g{one}", NOW - timedelta(days=2), 40 - one, name=name)
        self._have(world)
        said = world.run("collect")[1]
        answer = world.run("judged", "--file", world.report(lambda _name, _at: ""))[1]
        self.check("⛔ a guard with no place in the sample is named", len(_list(said.get("guards")))
                   == 3 and "d.py x" in str(answer.get("unread")), answer)
        world.now = NOW + timedelta(days=8)
        for one, name in enumerate(names_of):
            world.guarded(f"h{one}", NOW + timedelta(days=2), 40 - one, name=name)
        self._have(world)
        said = world.run("collect")[1]
        self.check("⛔ and has the first place at the next review", _text(_block(_list(
            said.get("guards"))[0]).get("guard")).startswith("d.py x"), said)

        world = self.world("goes-on")
        rows = [call(SCRIPT)] * 5
        world.log("long", NOW - timedelta(days=1), rows, {f"7|PreToolUse|{GUARD}": [5, 50, 10]})
        self._have(world)
        world.run("collect")
        world.log("long", NOW - timedelta(days=1), [*rows, *[call(SCRIPT, "failed")] * 20],
                  {f"7|PreToolUse|{GUARD}": [25, 450, 30]})
        world.now = NOW + timedelta(days=8)
        self._have(world)
        said = world.run("collect")[1]
        figures = _block(_block(_block(world.state().get("pending")).get("figures")).get(
            f"{readings.LENGTH}|{GUARD}|hook"))
        self.check("⛔ what a session did after a review is in the next one, and nothing twice",
                   "20 of 20 calls failed" in str(world.questions(said))
                   and (figures.get("value"), figures.get("calls")) == (20, 20), (said, figures))

        world = self.world("models")
        for one in range(20):
            world.log(f"m{one}", NOW - timedelta(days=2), [call(SCRIPT)])
            world.transcript(f"m{one}", [
                {"type": "assistant", "cwd": os.fspath(world.root), "version": "2.1.0",
                 "timestamp": run_log._stamp(NOW - timedelta(days=2)), "message": {
                     "id": f"msg_{one}", "model": "claude-opus-5-6",
                     "usage": {"input_tokens": 50_000, "output_tokens": 5,
                               "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0},
                     "content": [{"type": "text", "text": MARKER}]}}])
        name = "the window a session starts with"
        fix: Record = {"id": "t1", "key": f"{readings.TOKENS}|{name}", "kind": readings.TOKENS,
                       "name": name, "figure": 100_000, "item": "31", "decision": "accepted",
                       "cause": "configuration", "at": run_log._stamp(NOW - timedelta(days=6))}
        world.land((NOW - timedelta(days=5), "A fix (#31)"))
        told: list[str] = []
        for models in (["claude-opus-5-6"], ["another"]):
            world.keep_state({"decided": [{**fix, "models": models}]})
            self._have(world)
            told.append(str(world.run("collect")[1].get("earlier fixes")))
        self.check("⛔ what sessions spent is read, and compared on the same models alone",
                   "better. Before 100000 tokens, after 50000 tokens" in told[0]
                   and "other models" in told[1] and "better" not in told[1], told)

    def placed(self) -> None:
        self.said.append("which call is judged, and which kept figure is read:")
        world = self.world("placed")
        at = NOW - timedelta(days=1)
        stamp = run_log._stamp(at)
        world.transcript("s", [{"type": "assistant", "timestamp": stamp, "message": {"content": [
            {"type": "tool_use", "id": f"t{number}", "input": given}]}} for number, given in enumerate((
                {"command": "python3 /x/scripts/claim.py take --item 7"},
                {"command": "python3 /x/scripts/claim.py in-flight; echo take"},
                {"file_path": "/x/scripts/claim.py take"}))])
        with world.on():
            found = readings.place(readings.Case("s", "1", at + timedelta(seconds=9), SCRIPT))
        self.check("⛔ a script's refusal is placed at the call that made it, not at one beside it",
                   found is not None and found[1] == 1, found)
        targets: list[Record] = [
            {"name": "speed", "command": "python3 speed.py", "figure": "ms=(\\d+)", "max": 90},
            {"name": "rate", "command": "python3 rate.py", "figure": "n=(\\d+)", "min": 5}]
        stated = _block(json_of(json.dumps(targets[0])))
        runs = [{"target": one["name"], "statement": performance.statement(
            config.as_block(config.as_value(one))), "side": side, "figure": figure, "at": stamp}
            for one, side, figure in ((targets[0], "head", 40), (targets[0], "base", 70),
                                      ({**stated, "max": 80}, "head", 60),
                                      (targets[1], "head", 7))]
        path = world.records / "performance" / "repository" / "7.json"
        path.parent.mkdir(parents=True)
        path.write_text(dumped({"runs": runs}), encoding="utf-8")

        def stating(_root: str) -> Stated:
            return Stated(targets)

        with mock.patch.object(config, "load", stating):
            read = Store(world.records, os.fspath(world.root)).period(
                NOW - timedelta(days=7), NOW, kinds=[readings.PERFORMANCE]).readings.values()
        kept = sorted((one.name, one.value, one.lower_is_worse) for one in read
                      if one.kind == readings.PERFORMANCE)
        self.check("⛔ a performance figure is read under the statement in force and its bound",
                   kept == [("rate", 7, True), ("speed", 40, False)], kept)
        with mock.patch.object(session_figures, "select", _unread):
            unread = Store(world.records, os.fspath(world.root)).period(
                NOW - timedelta(days=7), NOW, kinds=[readings.TOKENS]).unread
        self.check("⛔ and what sessions spent, where it does not read, is named",
                   unread == ["what sessions spent (ValueError)"], unread)


def _unread(*_given: object) -> None:
    raise ValueError(MARKER)


def json_of(text: str) -> object:
    value: object = json.loads(text)
    return value


Group = Callable[[Suite], None]
BROKEN: tuple[tuple[str, Group, str, str], ...] = (
    ("the smallest sample", Suite.limits, "SMALLEST = 20", "SMALLEST = 19"),
    ("the share of failures", Suite.limits, "FAILED_SHARE = 0.1", "FAILED_SHARE = 0.05"),
    ("the share of wrong cases", Suite.limits, "len(wrong) <= WRONG_SHARE", "len(wrong) < WRONG_SHARE"),
    ("a quarter worse", Suite.limits, "WORSE = 0.25", "WORSE = 0.2"),
    ("the same models", Suite.limits, "return one.kind != readings.TOKENS or", "return True or"),
    ("how many days", Suite.due, "now() - since < timedelta(days=days)", "False"),
    ("how many landings", Suite.due, "if (landed < landings or", "if ("),
    ("a session holding an issue", Suite.due, "_holds_an_item(session, kept) or", ""),
    ("a session nobody typed in", Suite.due, "not _somebody_answers(session)", "False"),
    ("one session at a time", Suite.due, 'held.get("session") != session and', "False and"),
    ("the hold's end", Suite.due, "HELD_FOR = timedelta(hours=1)", "HELD_FOR = timedelta(hours=9)"),
    ("a damaged state named", Suite.due, 'so the next review starts afresh"]}, UNREAD',
     'so the next review starts afresh"]}, NOTHING'),
    ("a review cut short", Suite.sample,
     '_list(_block(state.get("pending")).get("findings")) or _to_file', "_to_file"),
    ("the cases drawn by rule", Suite.sample, "sorted(cases, key=order)",
     "sorted(cases, key=lambda _one: os.urandom(8))"),
    ("ten cases to a guard", Suite.sample, "len(drawn) < SAMPLE", "len(drawn) < 9"),
    ("the report's fields", Suite.sample, 'or set(one) - {"id", "verdict", "cause"}', ""),
    ("three shown", Suite.sample, "SHOWN = 3", "SHOWN = 4"),
    ("the order they are shown in", Suite.sample, "found.append((min(rank, 3), -cost, finding))",
     "found.append((-min(rank, 3), -cost, finding))"),
    ("an unread record named", Suite.quiet, "UNREAD if period.unread else NOTHING", "NOTHING"),
    ("no route elsewhere", Suite.answers,
     'return one.get("cause") == MJOLNIR and not run_log.own_repository(kept.top)', "return False"),
    ("shipped names only", Suite.answers, "return leads.entry(one)", "return one"),
    ("the landing", Suite.fixes, "when is not None and names.search(body)", "when is not None"),
    ("the other version", Suite.fixes, "until, versions, kinds)", "until, (), kinds)"),
    ("a declined finding", Suite.declined, "return worse(before, figure, lower), before",
     "return True, before"),
    ("a fix read once, in the review that ends", Suite.cut, "settled.append(one[\"key\"])",
     "one.update(read=\"now\")"),
    ("one left over", Suite.cut, "found = [*_carried(state, judged_now), *judged_now]",
     "found = [*judged_now]"),
    ("one declined, then left over", Suite.cut, 'if _text(one.get("at")) > closed}', "}"),
    ("an issue still to file", Suite.cut, 'or _to_file(kept, state)\n', "\n"),
    ("the run log unread", Suite.cut, "if period.log_unread:", "if False:"),
    ("the guards' turns", Suite.cut, "return _text(turns.get(one.key)),",
     "return str(),"),
    ("what a session did after a review", Suite.cut,
     'store.period(since, until, read=_block(done.get("logs")))', "store.period(since, until)"),
    ("the models a fix is read on", Suite.cut, "if not _models_agree(now_read, one):", "if False:"),
    ("every branch a change lands on", Suite.due, "    if not globs:", "    if True:"),
)


GROUPS: tuple[Group, ...] = (
    Suite.reads, Suite.limits, Suite.due, Suite.together, Suite.sample, Suite.quiet,
    Suite.answers, Suite.fixes, Suite.declined, Suite.cut, Suite.placed)


def _ran(base: Path, group: Group, source: Path) -> Suite:
    base.mkdir()
    suite = Suite(base, loaded(source))
    try:
        group(suite)
    except Exception as error:  # noqa: BLE001 -- a group that stops has not held
        suite.stopped = f"{type(error).__name__}: {error}"
    return suite


def _whole(scratch: str, number: int) -> tuple[str, int]:
    suite = _ran(Path(scratch, f"group-{number}"), GROUPS[number], HERE / "retro.py")
    if suite.stopped:
        suite.check("the group ran to its end", False, suite.stopped)
    return "\n".join(suite.said) + "\n", suite.failures


def _broken(scratch: str, number: int) -> tuple[str, int]:
    label, group, old, new = BROKEN[number]
    source = (HERE / "retro.py").read_text(encoding="utf-8")
    copy = Path(scratch, f"retro_broken_{number}.py")
    copy.write_text(source.replace(old, new), encoding="utf-8")
    held = source.count(old) == 1 and _ran(
        Path(scratch, f"broken-{number}"), group, copy).failures > 0
    return f"  {'ok  ' if held else 'FAIL'} {label}", not held


def self_test() -> int:
    failures = 0
    with (tempfile.TemporaryDirectory(prefix="retro-") as scratch,
          ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool):
        whole = [pool.submit(_whole, scratch, one) for one in range(len(GROUPS))]
        broken = [pool.submit(_broken, scratch, one) for one in range(len(BROKEN))]
        for one in whole:
            said, failed = one.result()
            print(said)
            failures += failed
        print("each rule broken in a copy, which its group must redden on:")
        for one in broken:
            said, failed = one.result()
            print(said)
            failures += failed
    if failures:
        print(f"\n{failures} check(s) failed.")
        return 1
    print("\nAll checks held.")
    return 0


if __name__ == "__main__":
    sys.exit(run_log.run(__file__, self_test))
