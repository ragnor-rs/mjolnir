#!/usr/bin/env python3
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import shlex
import sys
import tempfile
from typing import Callable, Protocol
from unittest import mock

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import _scenarios_suite as planted_world  # noqa: E402
import config as reader  # noqa: E402
import host_checks  # noqa: E402
import _planted_ledgers as plants  # noqa: E402
import ledger  # noqa: E402
import performance  # noqa: E402
import release  # noqa: E402
import release_runs  # noqa: E402
import release_suites  # noqa: E402
import scenarios  # noqa: E402
import ties  # noqa: E402

FIRST, SECOND, THIRD = "sh first.sh", "sh second.sh", "sh third.sh"
WORKFLOW = planted_world.WORKFLOW
VERSION = "1.0.0"
SCRIPT = """\
echo ran >> "$(dirname "$0")/../$(basename "$0").log"
echo "executed 2"
"""


def a_suite_script(body: str) -> str:
    return SCRIPT.replace('echo "executed 2"\n', body)


class _World:

    def __init__(self, where: str, facts: reader.Facts) -> None:
        self.repository = planted_world._Repository(where, facts)
        self.facts = facts
        self.root = self.repository.root
        for name in ("first.sh", "second.sh", "third.sh"):
            self.repository.write(name, SCRIPT)
        self.repository.write("VERSION", "0.9.0\n")
        self.repository.commit("the code being released")

    def project(self, at_release: reader.Block | None, *commands: str,
                tiers: list[reader.Block] | None = None, denied: list[str] | None = None,
                approval: str = "per_invocation", remote: bool | None = None,
                triggers: reader.Value = None,
                local: list[reader.Block] | None = None, cuts: bool = True) -> reader.Config:
        stated = self.repository.resolved(*(tiers or ()), remote=remote, triggers=triggers)
        data = reader.as_block(reader.as_value(copy.deepcopy(stated.data)))
        planted: list[reader.Value] = [{"command": one, "proves": "planted"} for one in commands]
        data["checks_local"] = [*planted, *(local or [])]
        if tiers is None:
            data["test_tiers"] = {"carrier": "none", "absent_reason": "planted"}
        if at_release is not None:
            reader.as_block(data["test_tiers"])["at_release"] = at_release
        data["release"] = {
            "carrier": "list", "publishes_packages": False, "changelog_ci_owned": False,
            "files": [{"path": "VERSION", "kind": "regex",
                       "pattern": r"(?P<version>\d+\.\d+\.\d+)", "replace": "{version}"}],
        } if cuts else {"carrier": "none", "absent_reason": "planted"}
        data["spend_guard"] = {"approval": approval, "deny": [
            {"command": "sh", "args_match": one, "reason": "it costs money"}
            for one in denied or []]}
        return reader._resolve(data, self.root, self.facts, False)

    def ran(self, name: str) -> int:
        try:
            with open(os.path.join(self.repository.where, f"{name}.log"), encoding="utf-8") as held:
                return len(held.read().splitlines())
        except FileNotFoundError:
            return 0

    def run(self, project: reader.Config, host: performance.HostRead = planted_world._no_host,
            spends: tuple[str, ...] = (), refused: bool = False, go: str | None = None,
            timeout: float | None = None) -> reader.Block:
        waited = [0.0]

        def pause(seconds: float) -> None:
            waited[0] += seconds

        return release_runs.run(project, self.root, VERSION, [], None, timeout, host,
                                release_suites.Asked(spends, refused), go,
                                scenarios.Clock(lambda: waited[0], pause))

    def whole(self) -> dict[str, bytes]:
        found: dict[str, bytes] = {}
        for at, directories, files in os.walk(self.root):
            directories[:] = [one for one in directories if one != ".git"]
            for name in files:
                with open(os.path.join(at, name), "rb") as held:
                    found[os.path.relpath(os.path.join(at, name), self.root)] = held.read()
        tags = self.repository.git("tag").encode()
        return {**found, "the tags": tags}


def listing(*commands: str, **more: reader.Value) -> reader.Block:
    return {"full_suite": [{"command": one} for one in commands], **more}


def refused_by(answer: reader.Block) -> str:
    return "; ".join(reader.as_texts(answer.get("refused")))


def state_of(answer: reader.Block, name: str) -> reader.Value:
    return next((one.get("state") for one in reader.as_blocks(answer.get("suites"))
                 if one.get("name") == name), None)


def why_of(answer: reader.Block, name: str) -> str:
    return next((reader.as_text(one.get("why")) for one in reader.as_blocks(answer.get("suites"))
                 if one.get("name") == name), "")


def _an_item_project(where: str, code_root: str, store: str, at_release: str) -> str:
    project = plants._a_project(where, code_root, store, register_carried=False,
                                e2e_needs="dependency", name="release")
    config_path = os.path.join(project, ".claude", "mjolnir.yaml")
    with open(config_path, encoding="utf-8") as handle:
        text = handle.read()
    text = text.replace("test_tiers:\n  carrier: list\n",
                        f"test_tiers:\n  carrier: list\n  at_release:\n{at_release}", 1)
    text = plants._drop_block(text, "release")
    text += ("release:\n  carrier: list\n  publishes_packages: false\n"
             "  changelog_ci_owned: false\n  files:\n    - path: VERSION\n      kind: regex\n"
             "      pattern: '(?P<version>\\d+\\.\\d+\\.\\d+)'\n"
             "      replace: '{version}'\n")
    with open(config_path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return project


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

        def world() -> _World:
            made[0] += 1
            at = os.path.join(scratch, str(made[0]))
            os.makedirs(at)
            return _World(at, facts)

        refuses_the_cut = _refusing(check)
        hold_the_cut(check)
        _hold_what_is_stated(world, check, refuses_the_cut)
        _hold_the_results(world, check, refuses_the_cut)
        _hold_the_host(world, check, refuses_the_cut)
        _hold_the_paid(world, check, refuses_the_cut)
        _hold_the_scenarios(world, check)
        _hold_the_commit(world, check)
        _hold_the_items(scratch, check)
        _hold_the_command_line(world, check)

    print()
    if failures:
        print(f"{len(failures)} assertion(s) did not hold.")
        return 1
    print("Every assertion held.")
    return 0


class Check(Protocol):
    def __call__(self, name: str, ok: bool, detail: object = "", /) -> None: ...


class Refuses(Protocol):
    def __call__(self, one: _World, project: reader.Config, label: str, /, *said: str) -> None: ...


Made = Callable[[], _World]


def _refusing(check: Check) -> Refuses:
    def refuses_the_cut(one: _World, project: reader.Config, label: str, /, *said: str) -> None:
        before = one.whole()
        planned = release.plan(project, VERSION, [])
        applied = release.apply(project, VERSION, [])
        shown = " ".join([*(planned["report"] if planned else []),
                          *(applied["report"] if applied else [])])
        check(f"{label}: the plan and the apply are refused, and nothing is written or tagged",
              planned is not None and planned["holds"] is False
              and applied is not None and applied["holds"] is False
              and applied.get("written") == [] and one.whole() == before, shown)
        check(f"{label}: the refusal says why", all(part in shown for part in said), shown)
        marked = release_runs.read(project, one.root, VERSION, [])
        check(f"{label}: the reading before a grouping is marked released is refused the same",
              marked["holds"] is False and all(part in refused_by(marked) for part in said),
              marked)

    return refuses_the_cut


def hold_the_cut(check: Check) -> None:
    with reader.open_surface(reader.SURFACE) as handle:
        facts = reader.surface_facts(handle.read())
    refuses_the_cut = _refusing(check)
    with tempfile.TemporaryDirectory() as scratch:
        one = _World(scratch, facts)
        silent = one.project(None)
        refuses_the_cut(one, silent, "neither key stated", reader.FULL_SUITE, reader.NO_TESTS)
        check("the reading taken before a version is chosen says a cut is refused, and the key",
              any(reader.FULL_SUITE in said for said in release._report(silent)["report"]))
        listed = one.project(listing(FIRST), FIRST)
        check("and says nothing of it where the suite is stated",
              release._report(listed)["report"] == [], release._report(listed)["report"])
        check("with the suite passed at this commit, the plan holds",
              one.run(listed)["holds"] is True and _holds(listed))
        path = release_runs.path_for(listed, one.root, VERSION)
        with open(path, encoding="utf-8") as handle:
            kept = handle.read()
        loaded: object = json.loads(kept)
        record = reader.as_block(reader.as_value(loaded))
        reader.as_blocks(record["suites"])[0]["head"] = "0" * 40
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(record, handle)
        check("a kept suite whose own result is of another commit does not let the plan hold",
              not _holds(listed))
        both = one.project(listing(FIRST, SECOND), FIRST, SECOND)
        one.run(both)
        with open(path, encoding="utf-8") as handle:
            of_two: object = json.load(handle)
        record = reader.as_block(reader.as_value(of_two))
        reader.as_blocks(record["suites"])[1]["head"] = "0" * 40
        said = release_runs.refusals(record)
        check("where one suite of two ran at another commit, the refusal names that one alone",
              len(said) == 1 and SECOND in said[0] and FIRST not in said[0], said)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(kept)
        one.repository.write("app/core.py", "VALUE = 5\n")
        one.repository.commit("one commit further")
        refuses_the_cut(one, listed, "the suite passed one commit earlier", FIRST, "earlier head")


def _holds(project: reader.Config) -> bool:
    planned = release.plan(project, VERSION, [])
    return planned is not None and planned["holds"] is True


def _hold_what_is_stated(world: Made, check: Check, refuses_the_cut: Refuses) -> None:
    print("What a project states:")
    one = world()
    ways = (reader.AT_RELEASE, reader.FULL_SUITE, reader.NO_TESTS)
    refuses_the_cut(one, one.project(None), "neither key stated", *ways)
    named = one.project({"smoke": "unit", "item_tests": True}, FIRST, tiers=[
        {"tier": "unit", "needs": [], "started": "automatic", "selects": "every case",
         "command": FIRST}])
    refuses_the_cut(one, named, "a smoke tier and item tests, and neither key", *ways)
    try:
        one.run(named)
        ran = "it ran"
    except release_runs.ReleaseRunError as error:
        ran = str(error)
    check("and no run is taken for it", all(part in ran for part in ways) and not one.ran("first.sh"),
          ran)
    none = one.project({"no_tests": "it is a set of documents"})
    answer = one.run(none)
    check("a project with no tests releases, and the sentence says it has none and why",
          answer["holds"] is True
          and answer["says"] == "This project has no tests: it is a set of documents"
          and release_runs.gate(none, one.root, VERSION) == [], answer)
    check("and never that a suite passed", "passed" not in reader.as_text(answer["says"]), answer)
    planned = release.plan(none, VERSION, [])
    check("and its plan holds", planned is not None and planned["holds"] is True,
          planned and planned["report"])
    uncut = one.project(None, cuts=False)
    check("a project that cuts no release and states nothing owes nothing",
          release_runs.gate(uncut, one.root, VERSION) is None)


def _hold_the_results(world: Made, check: Check, refuses_the_cut: Refuses) -> None:
    print("Each result of a local suite:")
    one = world()
    project = one.project(listing(FIRST, SECOND), FIRST, SECOND)
    answer = one.run(project)
    head = one.repository.head()
    check("a list whose every suite passes holds, and the sentence names each and the commit",
          answer["holds"] is True and all(
              part in reader.as_text(answer["says"]) for part in (FIRST, SECOND, head[:12])),
          answer)
    planned = release.plan(project, VERSION, [])
    check("and the plan and the reading before the mark both hold",
          planned is not None and planned["holds"] is True
          and release_runs.read(project, one.root, VERSION)["holds"] is True,
          planned and planned["report"])

    for label, body, state, said in (
        ("a failing suite", 'echo "executed 2"\nexit 1\n', "failed", "failed"),
        ("a suite that executed nothing", 'echo "executed 0"\n', "executed_nothing",
         "executed nothing"),
        ("a suite that prints no count", "echo fine\n", "not_established", "could not be read"),
        ("a suite that does not finish", "sleep 30\n", "not_run", "did not finish"),
    ):
        one = world()
        one.repository.write("second.sh", a_suite_script(body))
        one.repository.commit("a second suite of its own")
        project = one.project(listing(FIRST, SECOND), FIRST, SECOND)
        answer = one.run(project, timeout=1.0)
        check(f"{label} reads as {state}, and the other passed",
              state_of(answer, SECOND) == state and state_of(answer, FIRST) == "passed", answer)
        check(f"{label}: the refusal names it and not the one that passed",
              FIRST not in refused_by(answer), refused_by(answer))
        refuses_the_cut(one, project, label, SECOND, said)

    one = world()
    cleaning: list[reader.Block] = [{"command": SECOND, "proves": "planted", "invalidate": "sh third.sh"}]
    answer = one.run(one.project(listing(SECOND), local=cleaning))
    check("what defeats a cached pass runs before the suite",
          answer["holds"] is True and one.ran("third.sh") == 1, answer)
    broken: list[reader.Block] = [{"command": SECOND, "proves": "planted", "invalidate": "exit 3"}]
    one = world()
    answer = one.run(one.project(listing(SECOND), local=broken))
    check("and where it fails, no result of the suite counts",
          state_of(answer, SECOND) == "not_established" and not one.ran("second.sh"), answer)

    def tier(name: str, command: str, **more: reader.Value) -> reader.Block:
        needing: reader.Block = {
            "needs": ["dependency"], "stood_up_by": "run", "establish": {"dependency": "true"},
        } if name == "integration" else {"needs": []}
        return {"tier": name, "started": "automatic", "selects": "every case",
                "command": command, **needing, **more}

    one = world()
    unmet = one.project({"full_suite": [{"tier": "integration"}]}, FIRST, tiers=[
        tier("integration", FIRST, establish={"dependency": "false"})])
    answer = one.run(unmet)
    check("a suite whose need is unestablished is not run, and is named",
          state_of(answer, FIRST) == "not_run" and FIRST in refused_by(answer)
          and not one.ran("first.sh"), answer)

    print("The smoke tier runs first:")
    for label, body, wanted in (("passes", 'echo "executed 1"\n', (1, 1)),
                                ("fails", "exit 1\n", (1, 0))):
        one = world()
        one.repository.write("second.sh", a_suite_script(body))
        one.repository.commit("a smoke suite")
        ordered = one.project(
            {"full_suite": [{"tier": "integration"}, {"tier": "unit"}], "smoke": "unit"},
            FIRST, SECOND, tiers=[tier("integration", FIRST), tier("unit", SECOND)])
        answer = one.run(ordered)
        check(f"where it {label}, the later suite is {'run' if wanted[1] else 'not started'}",
              (one.ran("second.sh"), one.ran("first.sh")) == wanted, answer)
    check("and the later one's refusal names the smoke suite",
          SECOND in why_of(answer, FIRST) and answer["holds"] is False, answer)
    one = world()
    one.repository.write("first.sh", a_suite_script("exit 1\n"))
    one.repository.commit("a full suite that fails")
    ordered = one.project({"full_suite": [{"tier": "integration"}, {"tier": "unit"}],
                           "smoke": "unit"}, FIRST, SECOND,
                          tiers=[tier("integration", FIRST), tier("unit", SECOND)])
    answer = one.run(ordered)
    check("a smoke suite that passes does not stand for a full suite that fails",
          state_of(answer, SECOND) == "passed" and answer["holds"] is False
          and SECOND not in refused_by(answer), answer)
    refuses_the_cut(one, ordered, "a passing smoke suite beside a failing one", FIRST)

    one = world()
    one.repository.write("second.sh", a_suite_script("[ $# -eq 0 ] || exit 1\necho executed 2\n"))
    one.repository.commit("one command that two suites state")
    shared = one.project({"full_suite": [{"tier": "unit"}, {"tier": "end_to_end"}]}, SECOND, tiers=[
        tier("unit", SECOND),
        one.repository.suite(named={"cases": "e2e/*.py", "command": SECOND})])
    check("a suite's kept result is never read as another's that runs the same command",
          [one.run(shared)["holds"], one.run(shared)["holds"]] == [False, False])


ONE, TWO = "One check", "Two check"


class _SharedHost(planted_world._Host):
    def __init__(self, one: str | None = host_checks.GREEN, two: str | None = host_checks.GREEN,
                 run: str = host_checks.GREEN, lines: list[tuple[str, str]] | None = None) -> None:
        super().__init__(reading=run)
        self.checks = {ONE: one, TWO: two}
        self.lines = lines if lines is not None else [(ONE, "executed 3"), (TWO, "executed 5")]

    def __call__(self, operation: str, arguments: list[str], root: str | None) -> reader.Block:
        answer = super().__call__(operation, arguments, root)
        if operation == "conclusion":
            return {**answer, "checks": [
                {"check": name, "reading": reading, "because": f"{name} was skipped"}
                for name, reading in self.checks.items()]}
        if operation == "log":
            text = "\n".join(f"a job\t{step}\t{planted_world.STAMP} {line}"
                             for step, line in self.lines)
            return {"text": text, "lines": len(self.lines), "of": len(self.lines)}
        return answer


def _hold_the_shared_job(pushed: Callable[[], _World], check: Check,
                         refuses_the_cut: Refuses) -> None:
    print("Checks that share one job of a workflow:")
    listed: reader.Block = {"full_suite": [{"check": ONE}, {"check": TWO}]}

    def shared(one: _World) -> reader.Config:
        stated = one.project(None)
        data = reader.as_block(reader.as_value(copy.deepcopy(stated.data)))
        reader.as_block(data["test_tiers"])["at_release"] = listed
        for entry in reader.as_blocks(reader.as_block(data["host"])["checks"]):
            if entry.get("workflow") == WORKFLOW:
                entry.pop("mirrors")
                entry["jobs"] = [{"job": "a-job", "step": name, "mirrors": f"run {name}"}
                                 for name in (ONE, TWO)]
        return reader._resolve(data, one.root, one.facts, False)

    def counted(answer: reader.Block) -> list[reader.Value]:
        return [suite.get("executed") for suite in reader.as_blocks(answer.get("suites"))]

    one, host = pushed(), _SharedHost()
    answer = one.run(shared(one), host)
    check("each check passes by its own name and count, the run and its log read once",
          answer["holds"] is True and counted(answer) == [3, 5]
          and (host.did("runs_for_ref"), host.did("conclusion"), host.did("log")) == (1, 1, 1),
          (answer, host.asked))
    for label, host, state, said in (
        ("a check skipped in a green run", _SharedHost(two=host_checks.NEVER_STARTED),
         "not_run", "was skipped"),
        ("a check that failed", _SharedHost(two=host_checks.FAILED, run=host_checks.FAILED),
         "failed", "it failed"),
        ("a check that executed nothing",
         _SharedHost(lines=[(ONE, "executed 3"), (TWO, "executed 0")]),
         "executed_nothing", "executed nothing"),
        ("a check with no reading", _SharedHost(two=None), "not_established", "no result"),
    ):
        one = pushed()
        project = shared(one)
        answer = one.run(project, host)
        check(f"{label} reads as {state}, the other as passed",
              state_of(answer, TWO) == state and state_of(answer, ONE) == "passed", answer)
        refuses_the_cut(one, project, label, TWO, said)
    one = pushed()
    answer = one.run(shared(one), _SharedHost(
        lines=[(ONE, "executed 3"), (TWO, "executed 5"), ("UNKNOWN STEP", "a stray line")]))
    check("a line the log gives to no step leaves every count unread, and says so",
          answer["holds"] is True and counted(answer) == [None, None]
          and all("to no step" in reader.as_text(suite.get("uncounted"))
                  for suite in reader.as_blocks(answer["suites"])), answer)
    one = pushed()
    answer = one.run(shared(one), _SharedHost(
        lines=[(ONE, "executed 3"), ("UNKNOWN STEP", "executed 0")]))
    check("and `executed 0` on such a line establishes no check",
          [state_of(answer, name) for name in (ONE, TWO)] == ["not_established"] * 2, answer)
    one = pushed()
    answer = one.run(shared(one), _SharedHost(
        lines=[(ONE, "executed 3"), (TWO, "executed 0"), ("UNKNOWN STEP", "a stray line")]))
    check("nor does a stray line hide a check's own `executed 0`",
          state_of(answer, TWO) == "executed_nothing" and answer["holds"] is False, answer)
    one = pushed()
    unlisted = _SharedHost()
    unlisted.listed = False
    unstarted = one.run(shared(one), unlisted)
    after_two = unlisted.did("runs_for_ref")
    one, alone = pushed(), _SharedHost()
    alone.listed = False
    only = shared(one)
    reader.as_block(reader.as_block(only.data["test_tiers"])["at_release"])["full_suite"] = [
        {"check": ONE}]
    one.run(only, alone)
    check("a run the host never makes is waited for once, and no check of it passes",
          "passed" not in [state_of(unstarted, name) for name in (ONE, TWO)]
          and unstarted["holds"] is False and after_two == alone.did("runs_for_ref") > 0,
          (unstarted, after_two, alone.did("runs_for_ref")))


def _hold_the_host(world: Made, check: Check, refuses_the_cut: Refuses) -> None:
    print("A suite that is a host workflow:")
    listed: reader.Block = {"full_suite": [{"workflow": WORKFLOW}]}

    def pushed() -> _World:
        one = world()
        one.repository.push()
        return one

    one = pushed()
    host = planted_world._Host("executed 4")
    answer = one.run(one.project(listed), host)
    check("a green run at the commit passes, its count kept",
          answer["holds"] is True
          and reader.as_blocks(answer["suites"])[0].get("executed") == 4, answer)
    check("and it is read afresh on the next attempt",
          one.run(one.project(listed), host)["holds"] is True and host.did("conclusion") == 2)
    one = pushed()
    answer = one.run(one.project(listed), planted_world._Host("no count at all"))
    check("a green run printing no count passes, and says the count was not read",
          answer["holds"] is True
          and bool(reader.as_blocks(answer["suites"])[0].get("uncounted")), answer)
    for label, host, state, said in (
        ("a run that failed", planted_world._Host(reading=host_checks.FAILED), "failed", "failed"),
        ("a green run that executed nothing", planted_world._Host("executed 0"),
         "executed_nothing", "executed nothing"),
        ("a run of another commit", planted_world._Host(commit="0" * 40), "not_established",
         "ran at"),
        ("a run with no result", planted_world._Host(reading=host_checks.NEVER_STARTED),
         "not_established", "no result"),
    ):
        one = pushed()
        project = one.project(listed)
        answer = one.run(project, host)
        check(f"{label} reads as {state}", state_of(answer, WORKFLOW) == state, answer)
        refuses_the_cut(one, project, label, WORKFLOW, said)

    _hold_the_shared_job(pushed, check, refuses_the_cut)

    class _AtOneCommit(planted_world._Host):
        green_at = ""

        def __call__(self, operation: str, arguments: list[str], root: str | None) -> reader.Block:
            if operation == "runs_for_ref" and arguments[0] != self.green_at:
                self.asked.append((operation, arguments))
                return {"runs": []}
            return super().__call__(operation, arguments, root)

    one = pushed()
    earlier = _AtOneCommit()
    earlier.green_at = one.repository.head()
    project = one.project(listed)
    check("a green run at the commit being released lets the release go on",
          one.run(project, earlier)["holds"] is True)
    one.repository.write("app/core.py", "VALUE = 2\n")
    one.repository.commit("one commit further")
    one.repository.push()
    answer = one.run(project, earlier)
    check("and the same run, one commit later, does not count: none exists at this commit",
          answer["holds"] is False and WORKFLOW in refused_by(answer)
          and earlier.did("conclusion") == 1, answer)
    refuses_the_cut(one, project, "a green run on the previous commit alone", WORKFLOW)

    one = pushed()
    of_a_change = planted_world._Host()
    of_a_change.events = {"41": "pull_request"}
    answer = one.run(one.project(listed), of_a_change)
    check("a green run a pull request started does not count",
          answer["holds"] is False and of_a_change.did("conclusion") == 0, answer)
    one = world()
    answer = one.run(one.project(listed), planted_world._Host(listed=False))
    check("a commit the host does not have is not run, and pushing it is the way on",
          state_of(answer, WORKFLOW) == "not_run" and "Push it" in refused_by(answer), answer)

    class _Late(planted_world._Host):
        def __call__(self, operation: str, arguments: list[str], root: str | None) -> reader.Block:
            self.listed = self.did("runs_for_ref") >= 3
            return super().__call__(operation, arguments, root)

    one = pushed()
    late = _Late()
    check("a run a push started and the host does not show yet is waited for",
          one.run(one.project(listed), late)["holds"] is True and late.did("runs_for_ref") > 3)

    by_hand: reader.Value = ["workflow_dispatch -> *"]
    one = pushed()
    host = planted_world._Host(listed=False)
    project = one.project(listed, triggers=by_hand)
    answer = one.run(project, host)
    check("a workflow only a person starts, with no run here, is asked about and not started",
          WORKFLOW in reader.as_text(answer.get("question")) and answer["holds"] is False
          and host.did("dispatch") == 0, answer)
    answer = one.run(project, host, refused=True)
    check("a no is kept as the reason",
          "question" not in answer and "declined" in refused_by(answer)
          and "declined" in refused_by(release_runs.read(project, one.root, VERSION)), answer)
    answer = one.run(project, host, go=f"yes, start {WORKFLOW} on {planted_world.BRANCH}")
    check("and a go naming the workflow and the branch starts it once",
          answer["holds"] is True and host.did("dispatch") == 1, answer)

    for printed in ("executed 0\nexecuted 0", "executed 3\nexecuted 0"):
        one = pushed()
        answer = one.run(one.project(listed), planted_world._Host(printed))
        check(f"a green run whose jobs printed {printed.split()[1::2]} executed nothing in one",
              state_of(answer, WORKFLOW) == "executed_nothing", answer)

    def filtered(one: _World, paths: list[str]) -> reader.Config:
        data = one.project(listed).data
        for entry in reader.as_blocks(reader.as_block(data["host"])["checks"]):
            if entry.get("workflow") == WORKFLOW:
                entry["paths"] = [*paths]
        return reader._resolve(data, one.root, one.facts, False)

    one = pushed()
    late = _Late()
    check("a run a push starts on the paths this commit changed is waited for",
          one.run(filtered(one, ["*.sh"]), late)["holds"] is True and late.did("runs_for_ref") > 3)
    one = pushed()
    answer = one.run(filtered(one, ["app/**"]), planted_world._Host(listed=False))
    check("one whose paths this commit does not touch is refused, naming the paths and a way on",
          "paths" in why_of(answer, WORKFLOW) and "start by hand" in why_of(answer, WORKFLOW),
          answer)

    def deployed(one: _World, serves: str) -> reader.Config:
        needing: reader.Block = {
            "tier": "integration", "needs": ["dependency", "deploy"],
            "stood_up_by": "run", "started": "automatic",
            "establish": {"dependency": "true", "deploy": planted_world.TARGET},
            "selects": "every case", "workflow": WORKFLOW}
        data = one.repository.resolved(needing, serves=serves).data
        reader.as_block(data["test_tiers"])["at_release"] = {"full_suite": [{"tier": "integration"}]}
        return reader._resolve(data, one.root, one.facts, False)

    one = pushed()
    answer = one.run(deployed(one, "git rev-parse HEAD"), planted_world._Host())
    check("a host suite run against a target passes where the target serves this commit",
          state_of(answer, WORKFLOW) == "passed", answer)
    answer = one.run(deployed(one, "git rev-parse HEAD~1"), planted_world._Host())
    check("and does not where it serves another", state_of(answer, WORKFLOW) == "not_run", answer)


def _hold_the_paid(world: Made, check: Check, refuses_the_cut: Refuses) -> None:
    print("The paid suites:")

    def paying(one: _World, approval: str = "per_invocation") -> reader.Config:
        return one.project(listing(FIRST, SECOND, THIRD), FIRST, SECOND, THIRD,
                           denied=["second.sh", "third.sh"], approval=approval)

    one = world()
    project = paying(one)
    answer = one.run(project)
    asked = reader.as_text(answer.get("question"))
    check("with every free suite passed, one question names both paid ones and starts neither",
          asked.count(f"`{SECOND}`") == 1 and asked.count(f"`{THIRD}`") == 1
          and (one.ran("first.sh"), one.ran("second.sh"), one.ran("third.sh")) == (1, 0, 0), answer)
    answer = one.run(project, spends=(SECOND,))
    check("a yes to one of the two starts neither, and the question is put again",
          "question" in answer and SECOND in reader.as_text(answer["question"])
          and THIRD in reader.as_text(answer["question"])
          and (one.ran("second.sh"), one.ran("third.sh")) == (0, 0), answer)
    answer = one.run(project, refused=True)
    check("a decline refuses the release and starts neither",
          answer["holds"] is False and "question" not in answer
          and (one.ran("second.sh"), one.ran("third.sh")) == (0, 0), answer)
    check("and the kept record gives the decline as the reason, for each",
          refused_by(answer).count("declined") == 2, refused_by(answer))
    refuses_the_cut(one, project, "a declined paid suite", SECOND, THIRD, "declined")
    answer = one.run(project)
    check("the next attempt asks again", "question" in answer, answer)
    answer = one.run(project, spends=(THIRD, SECOND))
    check("a yes naming both runs both, the free suite's result standing from before",
          answer["holds"] is True
          and (one.ran("first.sh"), one.ran("second.sh"), one.ran("third.sh")) == (1, 1, 1), answer)

    one = world()
    one.repository.write("first.sh", a_suite_script("exit 1\n"))
    one.repository.commit("a free suite that fails")
    answer = one.run(paying(one), spends=(SECOND, THIRD))
    check("a failing free suite stops before a paid one is asked about or started",
          "question" not in answer and one.ran("second.sh") == 0
          and FIRST in why_of(answer, SECOND), answer)
    one = world()
    answer = one.run(paying(one, "denied"), spends=(SECOND, THIRD))
    check("where the project denies spending, no answer starts one, and the release is refused",
          one.ran("second.sh") == 0 and "approval: denied" in refused_by(answer), answer)
    check("and the way on is not a run the release never reads",
          "List a workflow" in refused_by(answer) and "A person starts it" not in refused_by(answer),
          refused_by(answer))

    def needing(**more: reader.Value) -> reader.Block:
        return {"tier": "integration", "needs": ["dependency", "money"], "stood_up_by": "run",
                "establish": {"dependency": "true"}, "started": "automatic",
                "selects": "every case", **more}

    whole: reader.Block = {"full_suite": [{"tier": "integration"}]}
    one = world()
    answer = one.run(one.project(whole, SECOND, tiers=[
        needing(command=SECOND, establish={"dependency": "false"})]))
    check("a paid suite whose need is unestablished is refused with no question",
          "question" not in answer and state_of(answer, SECOND) == "not_run"
          and "`dependency`" in why_of(answer, SECOND), answer)

    one = world()
    one.repository.push()
    host = planted_world._Host(listed=False)
    project = one.project(whole, tiers=[needing(workflow=WORKFLOW)],
                          triggers=["workflow_dispatch -> *"])
    go = f"yes, start {WORKFLOW} on {planted_world.BRANCH}"
    agreed = f"--spends {shlex.quote(WORKFLOW)}"
    first = reader.as_text(one.run(project, host).get("question"))
    second = reader.as_text(one.run(project, host, spends=(WORKFLOW,)).get("question"))
    check("a paid workflow started by hand asks for the go and keeps the yes already given",
          agreed in first and "--go" in second and agreed in second
          and host.did("dispatch") == 0, (first, second))
    check("and the two answers together start it once",
          one.run(project, host, spends=(WORKFLOW,), go=go)["holds"] is True
          and host.did("dispatch") == 1)


def _hold_the_scenarios(world: Made, check: Check) -> None:
    print("The end-to-end suites:")
    whole: reader.Block = {"full_suite": [{"tier": "end_to_end"}]}
    one = world()
    suite = one.repository.suite()
    name = one.repository.runner
    answer = one.run(one.project(whole, tiers=[suite]))
    check("it runs here on every file its cases name, where remote runs are off",
          state_of(answer, name) == "passed"
          and one.repository.started() == [f"{planted_world.FLOW} {planted_world.OTHER}"],
          (answer, one.repository.started()))
    one.repository.write("empty", "")
    one.repository.commit("a suite with nothing in it")
    answer = one.run(one.project(whole, tiers=[suite]))
    check("a run that executed nothing refuses the release",
          state_of(answer, name) == "executed_nothing", answer)
    one = world()
    hosted = one.repository.suite(named=None, workflow=WORKFLOW, starts_copy=None)
    answer = one.run(one.project(whole, tiers=[hosted]))
    check("a host workflow is not used while remote runs are off, and the setting is named",
          state_of(answer, WORKFLOW) == "not_run"
          and reader.REMOTE_END_TO_END in refused_by(answer), answer)
    one.repository.push()
    answer = one.run(one.project(whole, tiers=[hosted], remote=True), planted_world._Host())
    check("with them on, its run at the commit is what counts", answer["holds"] is True, answer)
    answer = one.run(one.project(whole, tiers=[hosted], remote=True), planted_world._Host("fine"))
    check("and a green one with no count does not",
          state_of(answer, WORKFLOW) == "not_established", answer)
    one = world()
    started = one.repository.suite(starts_copy=None)
    answer = one.run(one.project(whole, tiers=[started]))
    check("with nothing that starts a copy it is not run, and the key is named",
          state_of(answer, one.repository.runner) == "not_run"
          and reader.TRY_IT_TARGET in refused_by(answer), answer)


def _hold_the_commit(world: Made, check: Check) -> None:
    print("The commit the results are of:")
    one = world()
    project = one.project(listing(FIRST), FIRST)
    one.run(project)
    one.run(project)
    check("a second attempt at one commit reads the finished result and launches nothing",
          one.ran("first.sh") == 1, one.ran("first.sh"))
    one.repository.write("VERSION", "1.0.0\n")
    one.repository.commit("release 1.0.0")
    check("the commit that writes the version leaves the results standing",
          release_runs.gate(project, one.root, VERSION) == [],
          release_runs.gate(project, one.root, VERSION))
    released = one.repository.head()
    one.repository.write("app/core.py", "VALUE = 3\n")
    one.repository.commit("anything else")
    check("read at the commit that carries the version, the record holds, wherever the tree stands",
          release_runs.read(project, one.root, VERSION, at=released)["holds"] is True)
    later = release_runs.read(project, one.root, VERSION, at=one.repository.head())
    check("and read at a commit another change reached first, it does not",
          later["holds"] is False and "earlier head" in refused_by(later), later)
    try:
        release_runs.read(project, one.root, VERSION, at="f" * 40)
        unknown = False
    except release_runs.Unreadable:
        unknown = True
    check("a commit this clone does not hold is unreadable", unknown)
    stale = release_runs.gate(project, one.root, VERSION) or []
    check("any other commit makes them out of date, and the suite is named",
          any("earlier head" in said and FIRST in said for said in stale), stale)
    one.run(project)
    check("and the suite is launched again at the new one", one.ran("first.sh") == 2)
    one.repository.write("app/core.py", "VALUE = 4\n")
    try:
        one.run(project)
        dirty = "it ran"
    except release_runs.ReleaseRunError as error:
        dirty = str(error)
    check("a tree carrying changes is not the commit being released",
          "changes beyond its head" in dirty, dirty)
    one.repository.git("checkout", "-q", "--", ".")

    failing = world()
    failing.repository.write("first.sh", a_suite_script('echo "executed 1"\nexit 1\n'))
    failing.repository.commit("it fails")
    project = failing.project(listing(FIRST), FIRST)
    failing.run(project)
    check("a failed result is not run again at the same commit",
          failing.run(project)["holds"] is False and failing.ran("first.sh") == 1)

    path = release_runs.path_for(project, failing.root, VERSION)
    with open(path, encoding="utf-8") as handle:
        kept = handle.read()
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(kept.replace('"holds": false', '"holds": true', 1))
    try:
        release_runs.read(project, failing.root, VERSION)
        edited = False
    except release_runs.Unreadable:
        edited = True
    check("a record whose verdict disagrees with its own runs is unreadable", edited)
    with open(path, "w", encoding="utf-8") as handle:
        earlier: reader.Block = {"format": 1, "version": VERSION, "holds": True, "smoke": [],
                                 "items": []}
        json.dump(earlier, handle)
    old = release_runs.read(project, failing.root, VERSION)
    check("a record of the earlier form does not hold, and says to take the runs again",
          old["holds"] is False and "again" in refused_by(old), old)
    check("a version with no runs kept is refused",
          bool(release_runs.gate(project, failing.root, "9.9.9")))


def _hold_the_items(scratch: str, check: Check) -> None:
    print("The carried items' named tests:")
    at = os.path.join(scratch, "items")
    os.makedirs(at)
    root = plants._a_repository(at)
    listed = "    full_suite:\n      - tier: unit\n      - tier: integration\n    item_tests: true\n"
    resolved = reader.load(_an_item_project(at, root, os.path.join(at, "store"), listed))
    for item, test in (("21", "tests/test_core.py::test_value"),
                       ("22", "tests/test_core.py::test_broken"),
                       ("24", "tests/test_core.py::test_empty")):
        item_ledger = ledger.init(ledger.path_for(resolved, root, item), item, ["it works"])
        ties.tie(ties.path_for(resolved, root, item), resolved, root, item, item_ledger,
                 "c1", [test], None)

    def taken(version: str, items: list[str]) -> reader.Block:
        return release_runs.run(resolved, root, version, items, None, None, planted_world._no_host)

    record = taken("1.0.0", ["21", "23"])
    check("a carried item's named tests run and pass, and one with no ledger refuses nothing",
          record["holds"] is True
          and reader.as_blocks(record["items"])[0].get("state") == release_runs.PASSING, record)
    check("and the record holds for that batch",
          release_runs.gate(resolved, root, "1.0.0", ["21", "23"]) == [])
    check("a batch the runs were not taken for is refused, naming both",
          any("taken for items" in one
              for one in release_runs.gate(resolved, root, "1.0.0", ["21", "22", "23"]) or []))
    check("and a batch not handed over at all is refused",
          any("not handed over" in one for one in release_runs.gate(resolved, root, "1.0.0") or []))
    record = taken("1.0.1", ["21", "22"])
    check("a failing named test refuses the release, naming the item and the test",
          record["holds"] is False and "item 22" in refused_by(record)
          and "test_broken" in refused_by(record), record)
    check("and the sentence says the suite passed and the named test did not",
          reader.as_text(record["says"]).startswith("The full test suite passed at"), record["says"])
    record = taken("1.0.2", ["24"])
    check("a named test whose run executed nothing does not pass",
          record["holds"] is False and "test_empty" in refused_by(record), record)
    check("a grouping value with a space is a version runs are kept under",
          taken("October 2026", ["21"])["holds"] is True
          and release_runs.gate(resolved, root, "October 2026", ["21"]) == [])
    bumped = release.apply(resolved, "1.0.0", ["21", "23"])
    plants._git(root, "commit", "-qam", "release 1.0.0")
    check("the release writes its version over runs that hold, and they stand at that commit",
          bumped is not None and bumped["holds"] is True
          and release_runs.gate(resolved, root, "1.0.0", ["21", "23"]) == [],
          bumped and bumped["report"])
    outcome: reader.Block = {"suite": 1, "ran": False, "why": ties.RUN_WHOLE, "tests": ["a.py"]}
    for state, wanted in (("passed", release_runs.PASSING), ("failed", None)):
        answered = release_runs._by_the_suite(outcome, [{"suite": 1, "state": state}])
        check(f"a named test its whole suite answers for {'passes' if wanted else 'does not pass'} "
              f"where that suite {state}", answered.get("state") == wanted, answered)


def _hold_the_command_line(world: Made, check: Check) -> None:
    print("The command line:")
    one = world()

    def exits(project: reader.Config, *words: str) -> tuple[int, str]:
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed), \
                mock.patch.object(reader, "load", return_value=project):
            code = release_runs.main([words[0], "--version", VERSION, "--root", one.root,
                                      *words[1:]], planted_world._no_host)
        return code, printed.getvalue()

    plain = one.project(listing(FIRST), FIRST)
    paid = one.project(listing(SECOND), SECOND, denied=["second.sh"])
    for label, project, words, wanted in (
        ("no runs kept", plain, ("read",), 1),
        ("every suite passed", plain, ("run",), 0),
        ("the record holds", plain, ("read",), 0),
        ("a paid suite waits for the answer", paid, ("run",), 5),
        ("the answer was no", paid, ("run", "--refused"), 1),
        ("the answer was yes", paid, ("run", "--spends", SECOND), 0),
        ("neither key is stated", one.project(None), ("run",), 1),
        ("neither key is stated, on a read", one.project(None), ("read",), 1),
        ("the project has no tests", one.project({"no_tests": "a reason"}), ("read",), 0),
        ("no release is cut and nothing is stated", one.project(None, cuts=False), ("read",), 3),
    ):
        code, printed = exits(project, *words)
        check(f"{label}: exit {wanted}", code == wanted, (code, printed))
    for words, wanted in ((("read", "--skills-root", "."), 1), (("read", "--at", "HEAD"), 1)):
        code, printed = exits(one.project(listing(THIRD), THIRD), *words)
        check(f"{' '.join(words)} is taken", code == wanted, (code, printed))
    try:
        exits(paid, "run", "--spend", SECOND)
        shortened = "taken"
    except SystemExit:
        shortened = "refused"
    check("a shortened `--spends`, which the question's hook does not read, is refused",
          shortened == "refused")
    elsewhere: reader.Block = {
        "head": "a" * 40, "elsewhere": ["a-client-suite"], "items": [],
        "suites": [{"name": "s", "state": "passed", "head": "a" * 40}]}
    check("the sentence names a suite of another code root as not run",
          "a-client-suite" in release_runs.says(elsewhere)
          and "Not run here" in release_runs.says(elsewhere), release_runs.says(elsewhere))
    failed: reader.Block = {"head": "a" * 40, "suites": [
        {"name": "s", "state": "failed", "why": "it exited 1", "head": "a" * 40,
         "taken_on": "here"}]}
    check("a failed suite's refusal says what to do and that its result is kept",
          "new commit" in release_runs.refusals(failed)[0]
          and "kept" in release_runs.refusals(failed)[0], release_runs.refusals(failed))


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
