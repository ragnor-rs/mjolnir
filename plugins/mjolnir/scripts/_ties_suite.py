from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402
import ledger  # noqa: E402
import qa  # noqa: E402
import test_plan  # noqa: E402
from _planted_ledgers import (  # noqa: E402
    _a_project, _a_repository, _a_scenario_run, _git, _keep_scenario_runs, _write,
)
from ties import (  # noqa: E402
    CITATION, END_TO_END, FAILING, HERE_RUN, PASSING, RAN_ON, STALE, TieError, Unreadable,
    _place, _tracked, cell, check, current, holder, judged, load, main, path_for, plan, read,
    run, scenario_path, suites, tie, tie_disagreements, validate,
)


def _quiet_main(argv: list[str]) -> int:
    with open(os.devnull, "w", encoding="utf-8") as sink:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            return main(argv)


def self_test() -> int:
    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except TieError as error:
            return fragment in str(error), str(error)
        return False, f"not refused: {answer!r}"

    print(f"Holding the ties ({CITATION}) to each shape they refuse:")
    with tempfile.TemporaryDirectory() as scratch:
        root = _a_repository(scratch)
        store = os.path.join(scratch, "store")
        project = _a_project(scratch, root, store, register_carried=True, e2e_needs="")
        resolved = reader.load(project)
        item = "7"
        ledger_path = ledger.path_for(resolved, root, item)
        item_ledger = ledger.init(ledger_path, item, ["signing in works", "the value is one"])
        path = path_for(resolved, root, item)

        def tie_it(ident: str, tests: list[str], reason: str | None = None) -> reader.Block:
            return tie(path, resolved, root, item, item_ledger, ident, tests, reason)

        # A test the suites do not hold, each way it can fail to be held.
        for name, tests, fragment in (
            ("a scenario its case does not state", ["e2e/test_flow.py::test_gone"],
             "does not state"),
            ("a file the repository does not track", ["e2e/test_new.py::test_x"],
             "does not track"),
            ("a file no suite's glob matches", ["app/core.py"], "is in no suite"),
            ("an end-to-end scenario the register holds no row for",
             ["e2e/test_flow.py::test_sign_out"], "no row of the register"),
            ("a path reaching out of the repository", ["../elsewhere.py"],
             "repository-relative"),
        ):
            ok, detail = refused(lambda: tie_it("c1", tests), fragment)
            check_that(f"{name} is refused", ok, detail)
        ok, detail = refused(lambda: tie_it("c1", []), "states nothing")
        check_that("a criterion tied to nothing and given no reason is refused", ok, detail)
        ok, detail = refused(lambda: tie_it("c1", [], "   "), "blank")
        check_that("a reason written blank is refused", ok, detail)
        ok, detail = refused(lambda: tie_it("c9", ["tests/test_core.py::test_value"]),
                             "no criterion")
        check_that("a criterion the ledger does not hold is refused", ok, detail)

        # What the suites do hold.
        tied = tie_it("c1", ["e2e/test_flow.py::test_sign_in", "tests/test_core.py::test_value"])
        check_that("a scenario a row names and a unit test its source states are tied",
                   reader.as_texts(tied.get("tests")) == ["e2e/test_flow.py::test_sign_in",
                                                          "tests/test_core.py::test_value"])
        tied = tie_it("c1", ["e2e/test_whole.py::test_all", "e2e/test_flow.py::test_sign_in"])
        check_that("a scenario of a case the register lists whole is tied",
                   "e2e/test_whole.py::test_all" in reader.as_texts(tied.get("tests")))

        # The requirement over a change § 15 judges.
        _write(root, "app/core.py", "VALUE = 2\n")
        _git(root, "commit", "-qam", "touch the judged tree")
        touched = judged(resolved, root, "main")
        check_that("a change touching the judged tree is read as judged",
                   touched == ["app/core.py"], repr(touched))
        refusals = check(load(path, item), item_ledger, resolved, root, touched)
        check_that("a criterion with neither a scenario nor a reason on a judged change is "
                   "refused", any("criterion c2 names no scenario" in one for one in refusals),
                   repr(refusals))
        check_that("and a criterion naming a scenario is not",
                   not any("criterion c1" in one for one in refusals), repr(refusals))
        tie_it("c2", ["tests/test_core.py::test_value"])
        refusals = check(load(path, item), item_ledger, resolved, root, touched)
        check_that("a criterion naming only a unit test on a judged change is still refused",
                   any("criterion c2 names no scenario" in one for one in refusals),
                   repr(refusals))
        tie_it("c2", ["tests/test_core.py::test_value"], "a value no interface shows")
        refusals = check(load(path, item), item_ledger, resolved, root, touched)
        check_that("and one given a reason holds", refusals == [], repr(refusals))
        check_that("a change touching no judged tree requires nothing",
                   check(load(path, item), item_ledger, resolved, root, []) == [])

        unit, flow = "tests/test_core.py::test_value", "e2e/test_flow.py::test_sign_in"
        whole = "e2e/test_whole.py::test_all"
        with_plan: list[reader.Value] = [
            {"id": "c1", "text": "signing in works", "scenarios": [
                {"does": "signs in", "expects": "is in", "path": "e2e/test_flow.py"}]},
            {"id": "c2", "text": "the value is one", "no_scenario": "no interface shows it",
             "units": [{"checks": "the value", "critical": "it moves money"}]}]
        beside: reader.Block = {"format": 1, "item": item, "criteria": with_plan}
        for name, tied_as, fragment in (
            ("a criterion planned with a scenario and tied to a unit test alone",
             {"c1": [unit], "c2": [unit]}, "planned with a scenario"),
            ("a criterion tied to an end-to-end scenario nobody planned",
             {"c1": [flow], "c2": [unit, whole]}, "the test plan names none"),
            ("an end-to-end scenario nobody planned, beside the planned one",
             {"c1": [flow, whole], "c2": [unit]}, "e2e/test_whole.py, and the test plan"),
            ("a criterion planned with a unit test and tied to none",
             {"c1": [flow], "c2": []}, "planned with a unit test"),
        ):
            apart = tie_disagreements(beside, resolved, root, tied_as)
            check_that(f"⛔ {name} is refused beside the test plan",
                       len(apart) == 1 and fragment in apart[0], repr(apart))
        check_that("and ties that say what the test plan says are not",
                   tie_disagreements(beside, resolved, root,
                                               {"c1": [flow], "c2": [unit]}) == [])
        cli = ["--skills-root", project]
        at = ["--item", item, "--root", root]
        wrong = [*cli, "tie", *at, "--criterion", "c1", "--test", unit, "--reason", "planted"]
        based = [*at, "--base", "main"]
        check_that("with no test plan kept, a tie is compared with nothing",
                   [_quiet_main(wrong), _quiet_main([*cli, "check", *based]),
                    _quiet_main([*cli, "run", *based])] == [0, 0, 0])
        plan_file = os.path.join(ledger.record_store(resolved, root), test_plan.SUBDIR,
                                 ledger.repository_key(root), item, test_plan.TESTS)
        os.makedirs(os.path.dirname(plan_file), exist_ok=True)
        with open(plan_file, "w", encoding="utf-8") as handle:
            json.dump(beside, handle)
        check_that("⛔ with one kept, `tie`, `check` and `run` each refuse the same tie",
                   _quiet_main(wrong) == 1
                   and _quiet_main([*cli, "check", *based]) == 1
                   and _quiet_main([*cli, "run", *based]) == 1)
        check_that("and `tie` takes the scenario the plan names",
                   _quiet_main([*cli, "tie", *at, "--criterion", "c1", "--test", flow]) == 0
                   and _quiet_main([*cli, "check", *at, "--base", "main"]) == 0)
        os.remove(plan_file)
        tie_it("c1", [whole, flow])

        # A tie re-held at every reading.
        _write(root, "e2e/test_whole.py", "def test_other():\n    pass\n")
        _git(root, "commit", "-qam", "rename a scenario")
        refusals = check(load(path, item), item_ledger, resolved, root, touched)
        check_that("a scenario deleted since it was tied is refused at the next reading",
                   any("test_whole.py::test_all" in one for one in refusals), repr(refusals))
        tie_it("c1", ["e2e/test_flow.py::test_sign_in", "tests/test_core.py::test_value"])
        reworded = ledger.load(ledger_path, item)
        for entry in reader.as_blocks(reworded.get("criteria")):
            if entry.get("id") == "c2":
                entry["text"] = "the value is two"
        refusals = check(load(path, item), reworded, resolved, root, touched)
        check_that("a criterion reworded in the ledger since it was tied is refused",
                   any("reworded" in one for one in refusals), repr(refusals))

        # The run: exactly the named tests, once per suite.
        planned = plan(load(path, item), resolved, root)
        commands = [reader.as_text(one.get("command")) for one in planned]
        check_that("each suite runs exactly the tests the item names in it",
                   commands == ["sh named.sh unit tests/test_core.py::test_value",
                                "sh named.sh e2e e2e/test_flow.py::test_sign_in"],
                   repr(commands))
        answer = run(path, resolved, root, item, item_ledger, None, None, touched)
        outcomes = reader.as_blocks(answer.get("suites"))
        check_that("the unit suite ran and passed, its count kept",
                   outcomes[0].get("state") == PASSING and outcomes[0].get("executed") == 1,
                   repr(outcomes[0]))
        check_that("a change's end-to-end suite is not launched here, and what runs it is named",
                   outcomes[1].get("ran") is False
                   and "scenarios.py run" in reader.as_text(outcomes[1].get("why")),
                   repr(outcomes[1]))
        released = reader.as_blocks(run(path, resolved, root, item, item_ledger, None, None,
                                        touched, release=True).get("suites"))
        check_that("a release does not launch it either, its full suite running that suite whole",
                   released[1].get("ran") is False
                   and "full suite" in reader.as_text(released[1].get("why")),
                   repr(released[1]))
        check_that("and the run as a whole does not read as passed", answer["passed"] is False)
        now = ledger.binding(root, ledger.config_digest(resolved))
        reading = read(load(path, item), item_ledger, now, [])
        cells = {reader.as_text(entry.get("id")): cell(entry)
                 for entry in reader.as_blocks(reading.get("criteria"))}
        check_that("the run is shown per criterion, with its count and head",
                   "tests/test_core.py::test_value: passing, executed 1 at" in cells["c1"]
                   and "e2e/test_flow.py::test_sign_in: not run" in cells["c1"], repr(cells))
        check_that("and a criterion given a reason shows it",
                   "uncovered: a value no interface shows" in cells["c2"], repr(cells))
        flow_file = "e2e/test_flow.py"
        fits: dict[str, reader.Block] = {
            "the scenario itself": _a_scenario_run(resolved, root, [flow]),
            "the whole file that holds it": _a_scenario_run(resolved, root, [flow_file]),
        }

        def of_flow() -> reader.Block:
            held = reader.as_block(current(resolved, root, item, "main"))
            return next(one for one in reader.as_blocks(
                reader.as_blocks(held.get("criteria"))[0].get("tests")) if one["test"] == flow)

        for name, taken in fits.items():
            _keep_scenario_runs(resolved, root, item, taken)
            outcome = reader.as_blocks(run(path, resolved, root, item, item_ledger, None, None,
                                           touched).get("suites"))[1]
            check_that(f"a kept run of {name} at this commit is the test's result",
                       of_flow().get("reading") == PASSING and outcome.get("state") == PASSING,
                       repr((of_flow(), outcome)))
        other = "0" * 40
        for name, place in (
            ("a copy started from another tree",
             {"copy": {"tree": scratch, "head": ledger.head(root)}}),
            ("a copy started at another commit",
             {"copy": {"tree": os.path.realpath(root), "head": other}}),
            ("a target that served another commit", {"target": "here", "served": other}),
            ("a host run of another commit",
             {"workflow": "A workflow", "run": "1", "commit": other}),
        ):
            planted_place = reader.as_block(reader.as_value(place))
            _keep_scenario_runs(resolved, root, item,
                                _a_scenario_run(resolved, root, [flow], **{RAN_ON: planted_place}))
            outcome = reader.as_blocks(run(path, resolved, root, item, item_ledger, None, None,
                                           touched).get("suites"))[1]
            check_that(f"⛔ a kept run on {name} is refused, never a pass",
                       of_flow().get("reading") == STALE and outcome.get("ran") is False,
                       repr((of_flow(), outcome)))
        _keep_scenario_runs(resolved, root, item, _a_scenario_run(
            resolved, root, [flow], status=1, state=PASSING))
        try:
            current(resolved, root, item, "main")
            edited = False
        except Unreadable:
            edited = True
        check_that("a kept scenario run edited to pass over its exit status is unreadable", edited)
        os.remove(scenario_path(resolved, root, item))
        _write(root, "app/core.py", "VALUE = 3\n")
        _git(root, "commit", "-qam", "move the head")
        now = ledger.binding(root, ledger.config_digest(resolved))
        reading = read(load(path, item), item_ledger, now, [])
        check_that("a run taken at another head reads stale, never passing",
                   bool(reader.as_list(reading.get("stale"))) and reading["holds"] is False
                   and "stale" in cell(reader.as_blocks(reading.get("criteria"))[0]),
                   repr(reading.get("stale")))

        # A run's count, held as § 16 holds it.
        tie_it("c1", ["tests/test_core.py::test_empty"])
        answer = run(path, resolved, root, item, item_ledger, None, None, None)
        first = reader.as_blocks(answer.get("suites"))[0]
        check_that("a run that executed nothing reads failing, never passing",
                   first.get("state") == FAILING and first.get("executed") == 0, repr(first))
        tie_it("c1", ["tests/test_core.py::test_broken"])
        answer = run(path, resolved, root, item, item_ledger, None, None, None)
        first = reader.as_blocks(answer.get("suites"))[0]
        check_that("a run that exits non-zero reads failing", first.get("state") == FAILING,
                   repr(first))
        hand = load(path, item)
        last = reader.as_blocks(hand.get("runs"))[-1]
        last["state"] = PASSING
        ok, detail = refused(lambda: validate(hand), "do not give")
        check_that("a run edited to read passing over its own exit status is refused", ok, detail)

        placed = load(path, item)
        last = reader.as_blocks(placed.get("runs"))[-1]
        check_that("a run says it was made on the session machine",
                   last.get("where") == "the session machine", repr(last.get("where")))
        last["where"] = "  "
        ok, detail = refused(lambda: validate(placed), ".where")
        check_that("a run whose place is written blank is refused", ok, detail)
        del last["where"]
        check_that("and a run kept with no place still loads", validate(placed) is placed)
        tie_it("c1", ["e2e/test_flow.py::test_sign_in", "tests/test_core.py::test_value"])
        run(path, resolved, root, item, item_ledger, None, None, None)
        check_that("a run aimed at a target names it beside the machine",
                   _place("staging") == "the session machine, against the target staging",
                   _place("staging"))
        held_now = reader.as_block(current(resolved, root, item, "main"))
        tests_now = reader.as_blocks(reader.as_blocks(held_now.get("criteria"))[0].get("tests"))
        check_that("each test reads with the tier of the suite that holds it, and its run's place",
                   {reader.as_text(one.get("test")): one.get("tier") for one in tests_now}
                   == {"e2e/test_flow.py::test_sign_in": END_TO_END,
                       "tests/test_core.py::test_value": "unit"}
                   and reader.as_block(tests_now[1].get("run")).get("where") == HERE_RUN,
                   repr(tests_now))
        tie_it("c1", ["e2e/test_whole.py::test_other"])
        _git(root, "rm", "-q", "e2e/test_whole.py")
        _git(root, "commit", "-qm", "remove a case")
        ok, detail = refused(
            lambda: run(path, resolved, root, item, item_ledger, None, None, touched),
            "do not hold")
        check_that("no run is taken over ties that do not hold", ok, detail)

        # The section § 48 renders, where the item ties something and where it does not.
        tie_it("c1", ["tests/test_core.py::test_value"])
        tie_it("c2", [], "a value no interface shows")
        run(path, resolved, root, item, item_ledger, None, None, None)
        # ⚠️ The section derives the change's base itself, and a scratch repository has no
        # remote to derive it from, so the base is stated the way a pull-request run states it.
        os.environ["GITHUB_BASE_REF"] = "main"
        rendered = qa.section(*qa.proven_at(resolved, [item], root, False))
        check_that("the evidence section carries each criterion's tests and latest run",
                   "| Tests |" in rendered
                   and "tests/test_core.py::test_value: passing, executed 1" in rendered,
                   rendered)
        os.remove(path)
        rendered = qa.section(*qa.proven_at(resolved, [item], root, False))
        check_that("and an item tying nothing on a judged change shows each criterion the "
                   "requirement refuses",
                   "criterion c1 names no scenario and no reason" in rendered, rendered)
        body = qa.write_into("## Summary\n\nx\n",
                            qa.sections(*qa.proven_at(resolved, [item], root, False)))
        head = ledger.head(root)
        verdict = qa.ask(*qa.proven_at(resolved, [item], root, False), body, head, head, True)
        check_that("and the merge ask is withdrawn while a tie does not hold",
                   any("a tie does not hold" in one
                       for one in reader.as_texts(verdict.get("withdrawn"))),
                   repr(verdict.get("withdrawn")))
        os.environ.pop("GITHUB_BASE_REF", None)

    with tempfile.TemporaryDirectory() as scratch:
        root = _a_repository(scratch)
        store = os.path.join(scratch, "store")
        resolved = reader.load(_a_project(scratch, root, store, register_carried=False,
                                          e2e_needs=""))
        item = "8"
        item_ledger = ledger.init(ledger.path_for(resolved, root, item), item, ["it works"])
        path = path_for(resolved, root, item)
        tied = tie(path, resolved, root, item, item_ledger, "c1",
                   ["e2e/test_flow.py::test_sign_out"], None)
        check_that("with no register carried, an end-to-end scenario its source states is held",
                   holder(resolved, root, "e2e/test_flow.py::test_sign_out",
                          _tracked(root)).get("tier") == END_TO_END
                   and reader.as_texts(tied.get("tests")) == ["e2e/test_flow.py::test_sign_out"])
        os.remove(path)

        # A register carried beside suites none of which states `named`: nothing is required.
        bare = _a_project(scratch, root, store, register_carried=True, e2e_needs="",
                          name="bare")
        bare_config = os.path.join(bare, ".claude", "mjolnir.yaml")
        with open(bare_config, encoding="utf-8") as handle:
            text = handle.read()
        for suite_name in ("unit", "e2e"):
            text = text.replace(f"      named:\n        cases: \"{'tests' if suite_name == 'unit' else 'e2e'}/*.py\"\n"
                                f"        command: \"sh named.sh {suite_name}\"\n", "")
        with open(bare_config, "w", encoding="utf-8") as handle:
            handle.write(text)
        bare_resolved = reader.load(bare)
        _write(root, "app/core.py", "VALUE = 5\n")
        _git(root, "commit", "-qam", "touch the judged tree")
        os.environ["GITHUB_BASE_REF"] = "main"
        rendered = qa.section(*qa.proven_at(bare_resolved, [item], root, False))
        check_that("a register carried beside no suite stating `named` requires nothing, and "
                   "renders the section as it did before",
                   not suites(bare_resolved) and "| Tests |" not in rendered
                   and "§ 55" not in rendered, rendered)

        # The base read from its merge base, so a base branch that moved is not this change.
        _git(root, "checkout", "-q", "main")
        _write(root, "app/other.py", "OTHER = 1\n")
        _git(root, "add", "-A")
        _git(root, "commit", "-qm", "main moves")
        _git(root, "checkout", "-q", "feature")
        reloaded = reader.load(_a_project(scratch, root, store, register_carried=True,
                                          e2e_needs="", name="moved"))
        touched = judged(reloaded, root, "main") or []
        check_that("a path the base branch changed since is not read as this change's",
                   "app/other.py" not in touched and "app/core.py" in touched, repr(touched))

        # What the change touches, unread, is a refusal shown, never a section that cannot render.
        _git(root, "checkout", "-q", "-b", "detached-base", "main")
        os.environ["GITHUB_BASE_REF"] = "detached-base"
        reloaded_ledger = ledger.init(ledger.path_for(reloaded, root, "9"), "9", ["x"])
        rendered = qa.section(*qa.proven_at(reloaded, ["9"], root, False))
        check_that("a change whose base cannot be read shows that as a refusal",
                   reloaded_ledger is not None and "could not be read" in rendered, rendered)
        os.environ.pop("GITHUB_BASE_REF", None)
        _git(root, "checkout", "-q", "feature")

        # An opt-in suite is never started by the carrier.
        asked = _a_project(scratch, root, store, register_carried=False, e2e_needs="",
                           name="asked")
        asked_config = os.path.join(asked, ".claude", "mjolnir.yaml")
        with open(asked_config, encoding="utf-8") as handle:
            text = handle.read()
        text = text.replace("  deny: []", "  deny:\n    - command: \"paid-thing\"\n"
                            "      reason: \"costs money\"", 1)
        text = text.replace("started: automatic", "started: asked", 1)
        with open(asked_config, "w", encoding="utf-8") as handle:
            handle.write(text)
        asked_resolved = reader.load(asked)
        asked_ledger = ledger.init(ledger.path_for(asked_resolved, root, "10"), "10", ["x"])
        asked_path = path_for(asked_resolved, root, "10")
        tie(asked_path, asked_resolved, root, "10", asked_ledger, "c1",
            ["tests/test_core.py::test_value"], None)
        answer = run(asked_path, asked_resolved, root, "10", asked_ledger, None, None, None)
        first = reader.as_blocks(answer.get("suites"))[0]
        check_that("an opt-in suite is not started by the carrier, whatever the deny list says",
                   first.get("ran") is False and "opt-in" in reader.as_text(first.get("why")),
                   repr(first))

    with tempfile.TemporaryDirectory() as scratch:
        root = _a_repository(scratch)
        store = os.path.join(scratch, "store")
        project = _a_project(scratch, root, store, register_carried=False,
                             e2e_needs="dependency")
        resolved = reader.load(project)
        item = "8"
        item_ledger = ledger.init(ledger.path_for(resolved, root, item), item, ["it works"])
        path = path_for(resolved, root, item)
        tie(path, resolved, root, item, item_ledger, "c1",
            ["e2e/test_flow.py::test_sign_out"], None)
        answer = run(path, resolved, root, item, item_ledger, None, None, None)
        first = reader.as_blocks(answer.get("suites"))[0]
        check_that("a suite whose dependency is established is run, through its own command",
                   first.get("state") == PASSING and answer["passed"] is True, repr(first))
        os.remove(path)
        rendered = qa.section(*qa.proven_at(resolved, [item], root, False))
        check_that("an item tying nothing, with no register carried, renders the section as it "
                   "did before", "| Tests |" not in rendered and "§ 55" not in rendered, rendered)

    print()
    if failures:
        print(f"{failures} assertion(s) did not hold.")
        return 1
    print("Every assertion held.")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
