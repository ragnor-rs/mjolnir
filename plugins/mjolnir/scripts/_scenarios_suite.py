#!/usr/bin/env python3
from __future__ import annotations

import contextlib
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import _planted_configs as planted_configs  # noqa: E402
import config as reader  # noqa: E402
import host_checks  # noqa: E402
import ledger  # noqa: E402
import performance  # noqa: E402
import scenarios  # noqa: E402
import test_plan  # noqa: E402
import ties  # noqa: E402

ITEM = "7"
FLOW, OTHER = "e2e/test_flow.py", "e2e/test_other.py"
BRANCH = f"feature/{ITEM}-a-change"
WORKFLOW = "A scenario workflow"
STAMP = "2026-01-01T00:00:00.1234567Z"
TARGET = planted_configs.TRY_IT_PLANTED_TARGET
RUNNER = """\
echo "$@" >> "$0.log"
case "$*" in *hang*) sleep 60;; esac
n=$#
[ $n -eq 0 ] && n=3
if [ -f empty ]; then echo "executed 0"; exit 0; fi
echo "executed $n"
[ -f broken ] && exit 1
exit 0
"""
REGISTER = """\
# Scenarios

| Scenario | Covers |
|---|---|
| `e2e/test_flow.py` | `app` |
| `e2e/test_other.py::test_other` | `lib` |

## Uncovered

Nothing yet.
"""


class _Host:
    def __init__(self, printed: str = "executed 1", *, reading: str | None = host_checks.GREEN,
                 commit: str | None = None, part: bool = False, listed: bool = True) -> None:
        self.printed = printed
        self.reading = reading
        self.commit = commit
        self.part = part
        self.listed = listed
        self.asked: list[tuple[str, list[str]]] = []
        self.head = ""
        self.events = {"41": "push"}
        self.readings: dict[str, str] = {}

    def __call__(self, operation: str, arguments: list[str], root: str | None) -> reader.Block:
        self.asked.append((operation, arguments))
        if operation == "runs_for_ref":
            self.head = arguments[0]
            return {"runs": [{"run": run, "workflow": WORKFLOW, "attempt": 1, "event": event,
                              "created_at": f"2026-01-01T00:00:{run}Z"}
                             for run, event in self.events.items()] if self.listed else []}
        if operation == "dispatch":
            if arguments[0] not in arguments[2]:
                raise reader.ConfigError("host.runs", "the go does not name the workflow")
            self.listed = True
            return {"dispatched": True}
        if operation == "conclusion":
            return {"reading": self.readings.get(arguments[0], self.reading), "commit": self.commit or self.head,
                    "because": "it never started", "unanswered": "still going"}
        text = "\n".join(f"a job\ta step\t{STAMP} {line}"
                         for line in ["starting", *self.printed.splitlines(), "done"])
        lines = len(text.splitlines())
        return {"text": text, "lines": lines, "of": lines + (1 if self.part else 0)}

    def did(self, operation: str) -> int:
        return sum(1 for asked, _arguments in self.asked if asked == operation)


class _Repository:
    def __init__(self, where: str, facts: reader.Facts) -> None:
        self.where = os.path.realpath(where)
        self.root = os.path.join(self.where, "repo")
        self.facts = facts
        self.log = os.path.join(self.where, "run.sh.log")
        self.runner = f"sh {shlex.quote(os.path.join(self.where, 'run.sh'))}"
        with open(os.path.join(self.where, "run.sh"), "w", encoding="utf-8") as handle:
            handle.write(RUNNER)
        remote = os.path.join(self.where, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", self.root], check=True)
        for key, value in (("user.email", "the-suite"), ("user.name", "suite"),
                           ("commit.gpgsign", "false")):
            self.git("config", key, value)
        self.git("remote", "add", "origin", remote)
        self.write("app/core.py", "VALUE = 1\n")
        self.write("lib/core.py", "VALUE = 1\n")
        self.write("docs/e2e.md", REGISTER)
        self.write(OTHER, "def test_other():\n    pass\n")
        self.commit("a base")
        self.git("push", "-q", "origin", "main")
        self.git("remote", "set-head", "origin", "main")
        self.git("checkout", "-q", "-b", BRANCH)
        self.write(FLOW, "def test_flow():\n    pass\n")
        self.commit("the change")
        self.plan([FLOW])

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True,
                              check=True)
        return done.stdout.strip()

    def write(self, path: str, text: str) -> None:
        at = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(at), exist_ok=True)
        with open(at, "w", encoding="utf-8") as handle:
            handle.write(text)

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.head()

    def head(self) -> str:
        return self.git("rev-parse", "HEAD")

    def push(self) -> None:
        self.git("push", "-q", "origin", BRANCH)

    def plan(self, paths: list[str] | None) -> None:
        store = os.path.join(self.root, ".git", "mjolnir", "records", test_plan.SUBDIR,
                             ledger.repository_key(self.root), ITEM)
        os.makedirs(store, exist_ok=True)
        at = os.path.join(store, test_plan.TESTS)
        if paths is None:
            os.remove(at)
            return
        planned: list[reader.Value] = [
            {"does": "signs in", "expects": "is in", "path": path} for path in paths]
        criterion: reader.Block = {"id": "c1", "text": "it signs in", "scenarios": planned}
        kept: reader.Block = {"format": 1, "item": ITEM, "criteria": [criterion]}
        with open(at, "w", encoding="utf-8") as handle:
            json.dump(kept, handle)

    def started(self) -> list[str]:
        try:
            with open(self.log, encoding="utf-8") as handle:
                return handle.read().splitlines()
        except FileNotFoundError:
            return []

    def suite(self, **over: reader.Value) -> reader.Block:
        stated: reader.Block = {
            "tier": "end_to_end", "needs": ["deploy"], "started": "automatic",
            "selects": "every scenario", "named": {"cases": "e2e/*.py", "command": self.runner},
            "starts_copy": True}
        stated.update(over)
        return {key: value for key, value in stated.items() if value is not None}

    def resolved(self, *suites: reader.Block, remote: bool | None = None, covers: bool = False,
                 triggers: reader.Value = None, copy: reader.Block | None = None,
                 serves: str | None = None, live: bool = False,
                 guard: reader.Block | None = None) -> reader.Config:
        data = planted_configs._with_try_it(
            target_over={"command": f"echo up >> {shlex.quote(self.log)}"},
            try_it_over=copy or {})(planted_configs._a_valid_example())
        if copy is None:
            data["try_it"] = {"target": "none"}
        tiers: reader.Block = {"carrier": "list", "tiers": [*(suites or (self.suite(),))]}
        if remote is not None:
            tiers["remote_end_to_end"] = remote
        data["test_tiers"] = tiers
        data["executed"] = {"carrier": "none", "absent_reason": "planted"}
        data["e2e_register"] = {
            "carrier": "file", "suite": "e2e", "cases": "*.py", "register": "docs/e2e.md",
            "heading": "Scenarios", "exemptions": "Uncovered", "judged": ["app"],
            "covers": "Covers"} if covers else {"carrier": "none", "absent_reason": "planted"}
        host = reader.as_block(data["host"])
        host["checks"] = [
            *reader.as_list(host.get("checks")),
            {"workflow": WORKFLOW, "mirrors": "a-host-command",
             "triggers": triggers if triggers is not None else ["push -> *"]}]
        for one in suites or (self.suite(),):
            if isinstance(one.get("command"), str):
                data["checks_local"] = [*reader.as_list(data.get("checks_local")),
                                        {"command": one["command"], "proves": "planted"}]
        if serves is not None:
            judged = planted_configs._judging_one_target()
            data["verify"] = {**reader.as_block(judged["verify"]), "identity": {TARGET: serves}}
        if live:
            for entry in reader.as_blocks(data["deploy"]):
                if entry.get("name") == TARGET:
                    entry["not_live"] = False
                    entry["requires_role"] = "none"
        if guard is not None:
            data["spend_guard"] = guard
        return reader._resolve(data, self.root, self.facts, False)

    def passing(self, resolved: reader.Config, host: performance.HostRead,
                asked: scenarios.Asked | None = None) -> scenarios.Pass:
        waited = [0.0]

        def pause(seconds: float) -> None:
            waited[0] += seconds

        return scenarios.Pass(resolved, self.root, ITEM, None, host, asked or scenarios.Asked(),
                              scenarios.Clock(lambda: waited[0], pause))


def _no_host(operation: str, arguments: list[str], root: str | None) -> reader.Block:
    raise AssertionError(f"the host was asked for {operation}")


def self_test() -> int:  # noqa: PLR0915
    failures: list[str] = []

    def check(name: str, ok: bool, detail: object = "") -> None:
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures.append(name)

    with reader.open_surface(reader.SURFACE) as handle:
        facts = reader.surface_facts(handle.read())

    with tempfile.TemporaryDirectory() as scratch:
        made = [0]

        def planted() -> _Repository:
            made[0] += 1
            at = os.path.join(scratch, str(made[0]))
            os.makedirs(at)
            return _Repository(at, facts)

        def ran(one: _Repository, resolved: reader.Config, host: performance.HostRead = _no_host,
                asked: scenarios.Asked | None = None) -> reader.Block:
            return scenarios.run(one.passing(resolved, host, asked))

        def why(answer: reader.Block) -> str:
            return reader.as_text(answer.get("why"))

        def kept(one: _Repository, resolved: reader.Config) -> list[reader.Block]:
            return reader.as_blocks(one.passing(resolved, _no_host).record().get("runs"))

        print("What is owed:")
        one = planted()
        answer = ran(one, one.resolved())
        check("with every planned file in the commit, none is named as missing and it runs",
              answer["exit"] == 0 and answer["missing"] == [] and one.started() == [FLOW], answer)
        one.plan([FLOW, "e2e/test_new.py"])
        answer = ran(one, one.resolved())
        check("⛔ a planned file absent from the commit is named, and nothing starts",
              answer["exit"] == 1 and answer["missing"] == ["e2e/test_new.py"]
              and "e2e/test_new.py" in why(answer) and len(one.started()) == 1, answer)
        one.write("e2e/test_new.py", "def test_new():\n    pass\n")
        one.git("add", "-N", "e2e/test_new.py")
        answer = ran(one, one.resolved())
        check("⛔ and one that is only in the working tree is as missing",
              answer["exit"] == 1 and answer["missing"] == ["e2e/test_new.py"], answer)

        one = planted()
        unit: reader.Block = {"tier": "unit", "needs": [], "started": "automatic",
                              "selects": "every case"}
        answer = ran(one, one.resolved(unit))
        check("with no end-to-end suite nothing is owed, asked or started, with the reason",
              answer["exit"] == 3 and "no end-to-end suite" in why(answer) and not one.started(),
              answer)
        one.plan(None)
        answer = ran(one, one.resolved())
        check("an item with no test plan owes none", answer["exit"] == 3, answer)
        one.plan([])
        answer = ran(one, one.resolved())
        check("nor one whose plan names none and whose change reaches none",
              answer["exit"] == 3 and not one.started(), answer)

        one = planted()
        one.write("app/core.py", "VALUE = 2\n")
        one.write("lib/core.py", "VALUE = 2\n")
        one.write("loose.py", "VALUE = 2\n")
        one.commit("reach both")
        answer = ran(one, one.resolved(covers=True))
        check("a scenario covering a touched file runs beside the planned one, each once",
              answer["exit"] == 0 and one.started() == [f"{FLOW} {OTHER}::test_other"],
              (answer, one.started()))
        check("and a touched file no scenario covers is named",
              answer["reaches_no_scenario"] == ["loose.py"], answer)
        one.plan(None)
        answer = ran(one, one.resolved(covers=True))
        check("⛔ with no test plan kept, the ones the change reaches are still owed",
              answer["exit"] == 0 and answer["owed"] == [FLOW, f"{OTHER}::test_other"], answer)
        one = planted()
        accented = "e2e/test_\u00e9.py"
        one.git("config", "core.quotePath", "true")
        one.write(accented, "def test_a():\n    pass\n")
        one.commit("a name git quotes")
        one.plan([accented])
        answer = scenarios.owed(one.passing(one.resolved(), _no_host))
        check("a planned file whose name git quotes is found in the commit",
              answer["missing"] == [] and answer["exit"] == 0, answer)
        one = planted()
        one.write("lib/core.py", "VALUE = 2\n")
        one.commit("reach the other")
        answer = ran(one, one.resolved())
        check("where coverage is not recorded only the planned ones run, and it says so",
              one.started() == [FLOW] and "does not record" in str(answer["coverage"]), answer)

        one = planted()
        two = (one.suite(), one.suite(command="a-second-runner", named=None))
        check("a scenario one of two suites holds goes to that one",
              ran(one, one.resolved(*two))["exit"] == 0)
        vague = (one.suite(named=None, command="a-runner"),
                 one.suite(named=None, command="a-second-runner"))
        answer = ran(one, one.resolved(*vague))
        check("one no suite's glob decides is a stop naming `named.cases`",
              answer["exit"] == 6 and "named.cases" in why(answer), answer)

        print("\nA run on this machine:")
        one = planted()
        resolved = one.resolved()
        ran(one, resolved)
        run = kept(one, resolved)[0]
        check("the record names the tree and the commit of the copy",
              reader.as_block(run[ties.RAN_ON])["copy"] == {"tree": one.root, "head": one.head()}
              and run["where"] == ties.HERE_RUN, run)
        answer = ran(one, resolved)
        check("a second run at the same commit starts nothing and gives the kept result",
              answer["exit"] == 0 and len(one.started()) == 1, answer)
        check("and `read` gives it too", scenarios.read(one.passing(resolved, _no_host))["exit"] == 0)
        one.commit("a fix")
        check("⛔ after a new commit the kept run is out of date",
              scenarios.read(one.passing(resolved, _no_host))["exit"] == 1)
        ran(one, resolved)
        check("and the scenarios are started again", len(one.started()) == 2, one.started())
        at_the_commit = one.passing(resolved, _no_host).now()

        def bound() -> reader.Value:
            this = one.passing(resolved, _no_host)
            this.bound = {**at_the_commit, "head": one.head()}
            return scenarios.read(this)["exit"]

        one.write("app/core.py", "VALUE = 5\n")
        check("read at the commit, a tree edited beside it still shows what passed there",
              scenarios.read(one.passing(resolved, _no_host))["exit"] == 1 and bound() == 0)
        one.git("checkout", "-q", "--", "app/core.py")
        moved_from = one.head()
        one.commit("another fix")
        check("⛔ and at a commit that moved it is out of date", bound() == 1)
        one.git("reset", "-q", "--hard", moved_from)
        path = one.passing(resolved, _no_host).path()
        for name, tree, commit in (("another tree", scratch, one.head()),
                                   ("another commit", one.root, "0" * 40)):
            with open(path, encoding="utf-8") as handle:
                loaded: object = json.load(handle)
            record = reader.as_block(reader.as_value(loaded))
            reader.as_blocks(record["runs"])[-1][ties.RAN_ON] = {
                "copy": {"tree": tree, "head": commit}}
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(record, handle)
            check(f"⛔ a kept result whose copy came from {name} is refused",
                  scenarios.read(one.passing(resolved, _no_host))["exit"] == 1)
            ran(one, resolved)

        for name, spoil, said in (
            ("uncommitted changes", lambda: one.write("app/core.py", "VALUE = 9\n"),
             "Commit them first"),
            ("another item's branch", lambda: one.git("checkout", "-q", "-b", "feature/8-b"),
             "item 7's branch"),
        ):
            one = planted()
            spoil()
            answer = ran(one, one.resolved())
            check(f"⛔ a tree on {name} is refused before anything starts",
                  answer["exit"] == 6 and said in why(answer) and not one.started(), answer)

        one = planted()
        one.git("checkout", "-q", "-b", "feature/8-b")
        answer = ran(one, one.resolved(), asked=scenarios.Asked(carried_by="8"))
        check("an item another item's branch carries too runs there, named as carried",
              answer["exit"] == 0 and one.started() == [FLOW], answer)
        answer = ran(one, one.resolved(), asked=scenarios.Asked(carried_by="9"))
        check("⛔ and not where the branch is a third item's",
              answer["exit"] == 6 and "item 9's branch" in why(answer), answer)
        one = planted()
        one.git("checkout", "-q", "-b", "no-number")
        answer = ran(one, one.resolved())
        check("a branch naming no item runs the item it is asked for", answer["exit"] == 0, answer)

        one = planted()
        answer = ran(one, one.resolved(one.suite(starts_copy=None)))
        check("⛔ with no way to start a copy the stop names both keys, and nothing is recorded",
              answer["exit"] == 6 and "try_it.target" in why(answer)
              and "starts_copy" in why(answer) and not kept(one, one.resolved()), answer)
        web: reader.Block = {"name": "web", "address": "http://a-copy"}
        a_copy: reader.Block = {"services": [web], "steps": None}
        placed = one.suite(starts_copy=None, named={
            "cases": "e2e/*.py", "command": f"{one.runner} {{address:web}}"})
        answer = ran(one, one.resolved(placed, copy=a_copy))
        check("the target that starts a copy is started from the tree, and its address is placed",
              answer["exit"] == 0 and one.started() == ["up", f"http://a-copy {FLOW}"],
              (answer, one.started()))
        one = planted()
        unplaced = one.suite(starts_copy=None, named={
            "cases": "e2e/*.py", "command": f"{one.runner} {{address:nowhere}}"})
        answer = ran(one, one.resolved(unplaced, copy=a_copy))
        check("⛔ a command left with an address nobody states is never started",
              answer["exit"] == 6 and one.started() == ["up"], (answer, one.started()))

        one = planted()
        one.plan([FLOW, OTHER])
        for label, prints, said in (
            ("⛔ a run that executed fewer cases than the scenarios it was given is no pass",
             "executed 1", "executed 1 for 2 scenarios"),
            ("⛔ nor is one that skipped a case, which it names",
             "executed 2; echo skipped 1 a second device", "a second device"),
        ):
            one.commit("again")
            short = one.suite(named={"cases": "e2e/*.py", "command": f"echo {prints}; :"})
            answer = ran(one, one.resolved(short))
            check(label, answer["exit"] == 1 and said in why(answer), answer)

        for name, spoiled in (("fails", "broken"), ("executes nothing", "empty")):
            one = planted()
            one.write(spoiled, "x")
            one.commit("spoil it")
            answer = ran(one, one.resolved())
            check(f"⛔ a scenario that {name} sends the work back, naming it",
                  answer["exit"] == 1 and FLOW in why(answer)
                  and "implementing role" in why(answer), answer)
            ran(one, one.resolved())
            check("and the same commit is answered from the record, not run again",
                  len(one.started()) == 1, one.started())
        one = planted()
        slow = one.suite(named={"cases": "e2e/*.py", "command": f"{one.runner} hang"})
        answer = ran(one, one.resolved(slow), asked=scenarios.Asked(timeout=0.5))
        check("a run that does not finish has no result, and is not kept",
              answer["exit"] == 6 and "did not finish" in why(answer)
              and not kept(one, one.resolved(slow)), answer)
        one = planted()
        writes = one.suite(named={"cases": "e2e/*.py",
                                  "command": f"touch left-behind; {one.runner}"})
        answer = ran(one, one.resolved(writes))
        check("a run that changes the tree is of no commit, and is not kept",
              answer["exit"] == 6 and "moved while" in why(answer)
              and not kept(one, one.resolved(writes)), answer)
        one = planted()
        unmet = one.suite(needs=["deploy", "credential"])
        answer = ran(one, one.resolved(unmet))
        check("a suite with another need unestablished is not started",
              answer["exit"] == 6 and "credential" in why(answer) and not one.started(), answer)

        print("\nThe host, with the setting off and on:")
        one = planted()
        one.push()
        hosted = one.suite(workflow=WORKFLOW, starts_copy=None, named=None)
        answer = ran(one, one.resolved(hosted, remote=False))
        check("⛔ with the setting off a green host run at the commit is not read or asked for",
              answer["exit"] == 6 and reader.REMOTE_END_TO_END in why(answer), answer)
        answer = ran(one, one.resolved(one.suite(workflow=WORKFLOW)))
        check("and a workflow suite with a command for named tests runs that here",
              answer["exit"] == 0 and one.started() == [FLOW], answer)

        on = one.resolved(hosted, remote=True)
        host = _Host()
        answer = ran(one, on, host)
        run = kept(one, on)[-1]
        check("with it on, a green run at the exact commit whose count is read is a pass",
              answer["exit"] == 0 and run["executed"] == 1
              and reader.as_block(run[ties.RAN_ON])["commit"] == one.head()
              and "41" in str(run["where"]), (answer, run))
        check("and no log is kept", run["output"] == "", run)
        ran(one, on, _no_host)
        for name, host, said, wanted in (
            ("a run at another commit", _Host(commit="1" * 40), "exactly", 2),
            ("no run at all", _Host(listed=False), "missing run", 2),
            ("a count that is absent", _Host("a line"), "no `executed N` line", 2),
            ("a count printed twice", _Host("executed 1\nexecuted 2"), "2 times", 2),
            ("a log returned in part", _Host(part=True), "in part", 2),
            ("a count of zero", _Host("executed 0"), "executed nothing", 1),
            ("a red run", _Host(reading=host_checks.FAILED), "failed at", 1),
            ("a run that never started", _Host(reading=host_checks.NEVER_STARTED),
             "never started", 2),
            ("a run still going", _Host(reading=None), "has not concluded", 2),
        ):
            one = planted()
            one.push()
            on = one.resolved(hosted, remote=True)
            answer = ran(one, on, host)
            check(f"⛔ {name} is not a pass, with its own reason",
                  answer["exit"] == wanted and said in why(answer), answer)

        one = planted()
        one.plan([FLOW, OTHER])
        one.push()
        answer = ran(one, one.resolved(hosted, remote=True),
                     _Host("executed 1\nskipped 1 a second device"))
        check("⛔ a host run that skipped a case is no pass for the scenarios asked for",
              answer["exit"] == 1 and "a second device" in why(answer), answer)
        one = planted()
        one.push()
        on = one.resolved(hosted, remote=True, triggers=["push -> *", "pull_request -> *"])
        host = _Host()
        host.events = {"41": "push", "42": "pull_request"}
        host.readings = {"41": host_checks.FAILED}
        answer = ran(one, on, host)
        check("⛔ a later pull request's run is not read in place of the commit's own",
              answer["exit"] == 1 and "run 41" in why(answer), answer)
        check("and the record names the event that started the run",
              reader.as_block(kept(one, on)[-1][ties.RAN_ON])["event"] == "push", kept(one, on))
        one = planted()
        one.push()
        calls: list[str] = []

        def limited(operation: str, arguments: list[str], root: str | None) -> reader.Block:
            calls.append(operation)
            if len(calls) == 1:
                return {"runs": []}
            raise performance.Throttled("a rate limit: the wait is 900 s", 900)

        answer = ran(one, one.resolved(hosted, remote=True), limited)
        check("⛔ a rate limit longer than the wait ends it, and is said as it came back",
              answer["exit"] == 2 and len(calls) == 2 and "900 s" in why(answer), (answer, calls))

        def failing(times: int, error: performance.PerformanceError) -> performance.HostRead:
            green, left = _Host(), [times]

            def answered(operation: str, arguments: list[str], root: str | None) -> reader.Block:
                calls.append(operation)
                if len(calls) == 1:
                    return {"runs": []}
                if left[0]:
                    left[0] -= 1
                    raise error
                return green(operation, arguments, root)

            return answered

        limit = performance.Throttled("a rate limit: the wait is 120 s", 120)
        broken = performance.PerformanceError("no answer")
        for label, times, refusal, paused, wanted in (
            ("a rate limit is waited out for as long as the host names", 1, limit, 120.0, 0),
            ("a read that failed is made again at the ordinary pace", 2, broken, 60.0, 0),
            ("⛔ and five that failed in a row end the wait as unread", 9, broken, 120.0, 2),
        ):
            one = planted()
            one.push()
            calls.clear()
            waiting = one.passing(one.resolved(hosted, remote=True), failing(times, refusal))
            answer = scenarios.run(waiting)
            check(label, answer["exit"] == wanted and waiting.clock.now() == paused,
                  (answer, waiting.clock.now(), calls))

        print("\nWhat starts the workflow:")
        starting: tuple[tuple[str, list[reader.Value], int, str], ...] = (
            ("one a push starts waits for the push", ["push -> *", "pull_request -> *"], 4,
             "push the branch"),
            ("one started by hand waits for it too, and says it is asked about",
             ["workflow_dispatch -> *"], 4, "by hand"),
            ("⛔ one only a pull request starts is a stop naming it", ["pull_request -> *"], 6,
             "only on a pull request"),
            ("⛔ one a push starts on another branch alone is the same stop",
             ["push -> main", "pull_request -> *"], 6, "only on a pull request"),
            ("⛔ triggers that cannot be read are a stop of their own", ["gibberish"], 6,
             "could not be read"),
        )
        for name, triggers, wanted, said in starting:
            one = planted()
            host = _Host(listed=False)
            answer = ran(one, one.resolved(hosted, remote=True, triggers=triggers), host)
            check(name, answer["exit"] == wanted and said in why(answer)
                  and not host.did("dispatch"), answer)
            if said == "only on a pull request":
                text = why(answer)
                check("and it names the workflow and the two ways on, and no draft",
                      WORKFLOW in text and "manual trigger" in text and "locally" in text
                      and "draft" not in text, text)
        one = planted()
        one.push()
        by_hand = one.resolved(hosted, remote=True, triggers=["workflow_dispatch -> *"])
        host = _Host(listed=False)
        answer = ran(one, by_hand, host)
        check("⛔ once pushed, a start by hand is asked about, naming the workflow and the branch",
              answer["exit"] == 5 and WORKFLOW in why(answer) and BRANCH in why(answer)
              and not host.did("dispatch"), answer)
        answer = ran(one, by_hand, host, scenarios.Asked(go=f"yes, {WORKFLOW} on {BRANCH}"))
        check("and with the go it is started once and its run is read",
              answer["exit"] == 0 and host.did("dispatch") == 1, answer)
        one = planted()
        one.push()
        by_hand = one.resolved(hosted, remote=True, triggers=["workflow_dispatch -> *"])
        host = _Host(listed=False)
        answer = ran(one, by_hand, host, scenarios.Asked(go=f"yes, another one on {BRANCH}"))
        check("⛔ a go that names another workflow starts nothing, and the question is put",
              answer["exit"] == 5 and "does not name" in why(answer)
              and not host.did("dispatch"), answer)
        answer = ran(one, by_hand, host, scenarios.Asked(refused=WORKFLOW))
        check("a refusal of a start by hand stops, naming the way back and no cost",
              answer["exit"] == 6 and "--go" in why(answer) and "cost" not in why(answer), answer)
        answer = ran(one, by_hand, host, scenarios.Asked(go=f"yes, {WORKFLOW} on {BRANCH}"))
        check("and a later go starts it", answer["exit"] == 0 and host.did("dispatch") == 1, answer)
        one = planted()
        one.push()
        ran(one, by_hand, _Host(listed=False), scenarios.Asked(refused=WORKFLOW))
        answer = ran(one, one.resolved(hosted, remote=True, triggers=["workflow_dispatch -> *"]),
                     _Host())
        check("and a run the person started on the host is read over the refusal",
              answer["exit"] == 0, answer)
        one = planted()
        one.push()
        costs = one.suite(workflow=WORKFLOW, starts_copy=None, named=None,
                          needs=["deploy", "money"])
        by_hand_paid = one.resolved(costs, remote=True, triggers=["workflow_dispatch -> *"])
        answer = ran(one, by_hand_paid, _Host(listed=False))
        check("a paid one started by hand is one question, which names the cost",
              answer["exit"] == 5 and "costs money" in why(answer) and "--go" in why(answer)
              and "--spends" not in why(answer), answer)
        denied = one.resolved(costs, remote=True, triggers=["workflow_dispatch -> *"],
                              guard={"deny": [], "approval": "denied"})
        host = _Host(listed=False)
        answer = ran(one, denied, host, scenarios.Asked(go=f"yes, {WORKFLOW} on {BRANCH}"))
        check("⛔ and where the project denies spending no go starts it",
              answer["exit"] == 6 and not host.did("dispatch"), answer)
        one = planted()
        pushed_paid = one.resolved(costs, remote=True)
        answer = ran(one, pushed_paid, _Host(listed=False))
        check("⛔ a paid one a push starts is asked about before the push",
              answer["exit"] == 5 and "costs money" in why(answer), answer)
        answer = ran(one, pushed_paid, _Host(listed=False),
                     scenarios.Asked(spends=WORKFLOW, scenarios=(FLOW,)))
        check("and with the go it waits for the push", answer["exit"] == 4, answer)
        one.push()
        answer = ran(one, pushed_paid, _Host())
        check("after which its run is read and nobody is asked again", answer["exit"] == 0, answer)
        one.commit("another")
        one.push()
        host = _Host()
        ran(one, by_hand, host)
        check("where a run of the commit is there already, nobody is asked",
              host.did("dispatch") == 0 and host.did("log") == 1, host.asked)

        print("\nA remote environment, and the targets that are never used:")

        def aimed(one: _Repository, *, serves: str, remote: bool = True, live: bool = False,
                  **over: reader.Value) -> reader.Config:
            stated = one.suite(starts_copy=None, establish={"deploy": TARGET}, **over)
            resolved = one.resolved(stated, remote=remote, serves=serves,
                                    copy={"services": [{"name": "web", "address": "x"}],
                                          "steps": None} if not remote else None)
            if live:
                for entry in reader.as_blocks(resolved.data["deploy"]):
                    if entry.get("name") == TARGET:
                        entry["not_live"] = False
            return resolved

        one = planted()
        answer = ran(one, aimed(one, serves="git rev-parse HEAD"))
        check("with the setting on, a target serving exactly the commit is run against",
              answer["exit"] == 0 and one.started() == [FLOW], answer)
        one = planted()
        later = one.git("commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "later")
        answer = ran(one, aimed(one, serves=f"echo {later}"))
        check("⛔ one serving a later commit that contains the change is not",
              answer["exit"] == 6 and "exactly its commit" in why(answer) and not one.started(),
              answer)
        for label, serves, live, wanted, said in (
            ("⛔ a workflow that drives a live target is neither started nor read",
             "git rev-parse HEAD", True, 6, "nothing is run against it"),
            ("⛔ nor is its run a result where the target serves another commit",
             f"echo {later}", False, 6, "exactly its commit"),
            ("and where the target serves the commit, its run is read",
             "git rev-parse HEAD", False, 0, ""),
        ):
            one = planted()
            one.push()
            serving = f"echo {one.git('rev-parse', 'HEAD^')}" if wanted and not live else serves
            driven = aimed(one, serves=serving, live=live, workflow=WORKFLOW, named=None)
            answer = ran(one, driven, _Host())
            check(label, answer["exit"] == wanted and said in why(answer)
                  and len(kept(one, driven)) == (0 if wanted else 1), answer)
        for remote in (False, True):
            one = planted()
            answer = ran(one, aimed(one, serves="git rev-parse HEAD", remote=remote, live=True))
            check(f"⛔ a live target is not used with the setting {'on' if remote else 'off'}",
                  answer["exit"] == 6 and "nothing is run against it" in why(answer)
                  and not one.started(),
                  (answer, one.started()))
            one = planted()
            banned = one.resolved(one.suite(starts_copy=None), remote=remote, copy=a_copy)
            reader.as_blocks(reader.as_block(banned.data["test_tiers"])["tiers"])[0][
                "refused_on"] = [TARGET]
            answer = ran(one, banned)
            check(f"⛔ nor one the suite is refused on, with it {'on' if remote else 'off'}",
                  answer["exit"] == 6 and "refused_on" in why(answer) and not one.started(),
                  (answer, one.started()))

        print("\nA suite that costs money:")
        paid = {"deny": [{"command": "a-paid-command", "reason": "a dollar a run"}],
                "approval": "per_invocation"}
        guard = reader.as_block(reader.as_value(paid))
        one = planted()
        runner = one.suite(command="a-local-command")
        name = "a-local-command"
        for label, over, stated_guard in (
            ("needs money", {"needs": ["deploy", "money"]}, None),
            ("is opt-in", {"started": "asked"}, guard),
            ("runs a command that spends",
             {"named": {"cases": "e2e/*.py", "command": f"a-paid-command; {one.runner}"}}, guard),
        ):
            stated = reader.as_block(reader.as_value({**runner, **over}))
            answer = ran(one, one.resolved(stated, guard=stated_guard))
            check(f"⛔ a suite that {label} is not started, and the question names it and each "
                  "scenario", answer["exit"] == 5 and name in why(answer) and FLOW in why(answer)
                  and not one.started(), answer)
        opens = {"deny": [{"command": "echo", "reason": "a dollar a start"}],
                 "approval": "per_invocation"}
        answer = ran(one, one.resolved(one.suite(starts_copy=None, command=name), copy=a_copy,
                                       guard=reader.as_block(reader.as_value(opens))))
        check("⛔ a copy whose start costs money is asked about, and is not started",
              answer["exit"] == 5 and not one.started(), answer)
        for label, stated, said in (
            ("no way to start a copy",
             one.suite(command=name, needs=["deploy", "money"], starts_copy=None), "starts_copy"),
            ("a need unestablished",
             one.suite(command=name, needs=["deploy", "money", "credential"]), "credential"),
        ):
            answer = ran(one, one.resolved(stated))
            check(f"⛔ with {label} the stop comes before the person is asked for money",
                  answer["exit"] == 6 and said in why(answer), answer)
        costly = one.resolved(one.suite(command=name, needs=["deploy", "money"]))
        answer = ran(one, costly, asked=scenarios.Asked(spends=name, scenarios=(OTHER,)))
        check("⛔ a go naming other scenarios than the ones owed starts nothing",
              answer["exit"] == 5 and OTHER in why(answer) and not one.started(), answer)
        answer = ran(one, costly, asked=scenarios.Asked(refused=name))
        check("⛔ a refusal is kept as not run and stops",
              answer["exit"] == 6 and not kept(one, costly) and not one.started(), answer)
        answer = ran(one, costly)
        check("and nobody is asked again at that commit",
              answer["exit"] == 6 and "refused to have the suite" in why(answer), answer)
        answer = ran(one, costly, asked=scenarios.Asked(spends=name, scenarios=(FLOW,)))
        check("a go naming exactly the owed ones runs them",
              answer["exit"] == 0 and one.started() == [FLOW], answer)
        answer = ran(one, costly, asked=scenarios.Asked(spends="nothing-here"))
        check("a go for a suite nothing is owed in is a stop", answer["exit"] == 6, answer)

        print("\nSeveral suites, and the command line:")
        one = planted()
        one.plan([FLOW, OTHER])
        pair = one.resolved(
            one.suite(named={"cases": "e2e/test_flow.py", "command": one.runner}),
            one.suite(named={"cases": "e2e/test_other.py", "command": one.runner},
                      command=name, needs=["deploy", "money"]))
        answer = ran(one, pair)
        check("one suite passing and another asked about reads as asked",
              answer["exit"] == 5 and one.started() == [FLOW], answer)
        one.write("broken", "x")
        one.commit("break it")
        check("and one failing reads as failed before the question", ran(one, pair)["exit"] == 1)

        one = planted()
        import yaml  # noqa: PLC0415

        one.write(reader.CONFIG_PATH, yaml.safe_dump(one.resolved().data, allow_unicode=True))
        one.commit("configured")

        def called(*argv: str) -> tuple[int, str]:
            with contextlib.redirect_stdout(io.StringIO()) as said, \
                    contextlib.redirect_stderr(io.StringIO()) as complained:
                status = scenarios.main(["--skills-root", one.root, *argv, "--item", ITEM,
                                         "--root", one.root], host=_no_host)
            return status, said.getvalue() + complained.getvalue()

        check("`read` before any run has no pass", called("read")[0] == 1, called("read"))
        check("`plan` names what is owed and starts nothing",
              called("plan")[0] == 0 and FLOW in called("plan")[1] and not one.started())
        check("`run` runs it", called("run")[0] == 0 and one.started() == [FLOW], called("run"))
        check("`read` then holds", called("read")[0] == 0, called("read"))
        status, said = called("read", "--scenario", FLOW)
        check("`read` of one scenario ends on the count a reading of a criterion needs",
              status == 0 and said.splitlines()[-1] == "executed 1", said)
        status, said = called("read", "--scenario", OTHER)
        check("⛔ and of one with no result, on none", status == 1
              and said.splitlines()[-1] == "executed 0", said)
        for flag in ("--spend", "--refuse"):
            try:
                stopped_at = called("run", flag, "a-suite")[0]
            except SystemExit as stopped:
                stopped_at = int(str(stopped.code))
            check(f"⛔ `{flag}`, which the spend guard does not read, is refused", stopped_at == 2)
        printed: object = json.loads(called("path")[1])
        with open(reader.as_text(reader.as_block(reader.as_value(printed))["path"]), "w", encoding="utf-8") as handle:
            handle.write("not a record")
        check("⛔ a record that cannot be read is no pass and no failure",
              called("read")[0] == 2 and called("run")[0] == 2, called("read"))

    print()
    if failures:
        print(f"{len(failures)} assertion(s) did not hold.")
        return 1
    print("Every assertion held.")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
