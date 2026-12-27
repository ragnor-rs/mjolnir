from __future__ import annotations

import json
import os
import subprocess
import tempfile
from typing import Callable, Protocol

import config as reader
import critic
import _record_store as record_store
import research
import test_plan
import _planted_ledgers as plants

ITEM = "7"
FIRST, SECOND = "signing in works", "the amount is rounded down"


class Check(Protocol):
    def __call__(self, name: str, ok: bool, detail: str = "") -> None: ...


def _refused(call: Callable[[], object], *fragments: str) -> tuple[bool, str]:
    try:
        answer = call()
    except (test_plan.PlanError, research.ResearchError) as error:
        return all(fragment in str(error) for fragment in fragments), str(error)
    return False, f"not refused: {answer!r}"


def _git(root: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _put(root: str, relative: str, text: str) -> None:
    full = os.path.join(root, relative)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as handle:
        handle.write(text)


def _scenario(path: str = "e2e/test_new.py") -> reader.Block:
    return {"does": "signs in", "expects": "the home page opens", "path": path}


def _first(**lines: reader.Value) -> reader.Block:
    return {"id": "c1", "text": FIRST, **lines}


def _second(**lines: reader.Value) -> reader.Block:
    return {"id": "c2", "text": SECOND, **lines}


def _plan(*entries: reader.Block, **more: reader.Value) -> reader.Block:
    criteria: list[reader.Value] = [*entries]
    return {"format": test_plan.FORMAT, "item": ITEM, "criteria": criteria, **more}


def _good() -> reader.Block:
    return _plan(_first(scenarios=[_scenario()]),
                 _second(units=[{"checks": "a half is rounded down", "critical": "it moves money"}],
                         no_scenario="no page shows the amount before it is rounded"))


def _implementation_plan() -> str:
    return "1. edit app/core.py — Files: app/core.py — Check: the unit suite"


def cases(check_that: Check) -> None:
    print("\nThe item's test plan (§ 47):")
    with tempfile.TemporaryDirectory() as scratch:
        root = plants._a_repository(scratch)
        store = os.path.join(scratch, "store")
        with_suite = reader.load(plants._a_project(scratch, root, store, register_carried=True,
                                                   e2e_needs=""))
        without = reader.load(plants._a_project(scratch, root, store, register_carried=False,
                                                e2e_needs="dependency", name="without"))
        suite, none = test_plan.suite_of(with_suite), test_plan.suite_of(without)
        check_that("a project carrying a register and an end-to-end tier has a suite, and where",
                   suite.get("stated") is True and suite.get("roots") == ["e2e"]
                   and suite.get("globs") == ["e2e/*.py"], repr(suite))
        check_that("a project with neither has none, with the reason it states",
                   none.get("stated") is False and none.get("reason") == "planted", repr(none))
        check_that("the scenario files a suite already had are found by the register's pattern, by "
                   "a tier's, and by neither where neither is stated",
                   test_plan.suite_files(root, "main", {**suite, "globs": []})
                   == ["e2e/test_flow.py", "e2e/test_whole.py"]
                   == test_plan.suite_files(root, "main", {**suite, "cases": None})
                   and test_plan.suite_files(root, "main", {**suite, "cases": None, "globs": []})
                   == [] and none.get("cases") is None, repr(suite))
        condition = test_plan.condition_of(ITEM, "acceptance", [FIRST, SECOND])
        _the_form(check_that, condition, suite, none)
        _the_condition(check_that, scratch, root)
        _the_order(check_that, scratch, root, none)
        _the_scenarios(check_that, scratch, root, suite)


def _the_form(check_that: Check, condition: reader.Block, suite: reader.Block,
              none: reader.Block) -> None:
    def held(plan: reader.Block, by: reader.Block) -> Callable[[], object]:
        return lambda: test_plan.validate(plan, condition, by)

    unit: reader.Block = {"checks": "a half is rounded down"}
    covered = _first(scenarios=[_scenario()])
    refusals: list[tuple[str, reader.Block, reader.Block, tuple[str, ...]]] = [
        ("a criterion left out", _plan(covered), suite, ("c2", SECOND, "has no line")),
        ("an entry with no line", _plan(covered, _second()), suite, ("c2", "has no line")),
        ("an entry saying only why no scenario covers it",
         _plan(covered, _second(no_scenario="no page")), suite, ("c2", "has no line")),
        ("a blank reason", _plan(covered, _second(reason="  ")), suite,
         ("c2", "blank `reason`")),
        ("an empty list of lines", _plan(covered, _second(readings=[])), suite,
         ("c2", "lists nothing")),
        ("a reading naming nobody",
         _plan(covered, _second(readings=[{"who": "", "at": "the page"}], no_scenario="taste")),
         suite, ("c2", "no who")),
        ("a changed text", _plan(covered, {"id": "c2", "text": "it rounds",
                                           "reason": "nothing can"}), suite,
         ("c2", "another text")),
        ("an unknown criterion", _plan(covered, _second(reason="nothing can"),
                                       {"id": "c3", "text": "more", "reason": "x"}), suite,
         ("c3", "no criterion of the item")),
        ("with a suite, a criterion with no scenario and no why",
         _plan(covered, _second(checks=[{"command": "make lint", "source": "ci.yml"}])), suite,
         ("c2", "no scenario and does not say why")),
        ("with a suite, a unit test that does not say what is critical",
         _plan(covered, _second(units=[unit], no_scenario="no page")), suite,
         ("c2", "critical")),
        ("a scenario outside the suite",
         _plan(_first(scenarios=[_scenario("tests/test_new.py")]),
               _second(reason="nothing can")), suite, ("c1", "outside the project's")),
        ("a scenario whose path only starts inside the suite",
         _plan(_first(scenarios=[_scenario("e2e/../app/core.py")]),
               _second(reason="nothing can")), suite, ("c1", "outside the project's")),
        ("a scenario leaving the tree",
         _plan(_first(scenarios=[_scenario("../e2e/test_new.py")]),
               _second(reason="nothing can")), suite, ("c1", "leaves the tree")),
        ("`no_suite` where there is a suite",
         _plan(covered, _second(reason="nothing can"), no_suite="planted"), suite,
         ("has an end-to-end suite",)),
        ("a scenario where there is no suite",
         _plan(covered, _second(units=[unit]), no_suite="planted"), none,
         ("c1", "no end-to-end suite")),
        ("no `no_suite` where there is no suite",
         _plan(_first(units=[unit]), _second(units=[unit])), none, ("no_suite", "planted")),
        ("`no_suite` worded otherwise than the project's reason",
         _plan(_first(units=[unit]), _second(units=[unit]), no_suite="another"), none,
         ("no_suite", "planted")),
    ]
    for path, why in (("/srv/e2e", "is absolute"), ("../e2e", "leaves the tree"),
                      ("app/*", "holds a wildcard"), (".", "is the tree's top")):
        refusals.append((f"a `support` path that {why}",
                         _plan(covered, _second(reason="nothing can"),
                               support=[{"path": path, "what": "helpers"}]), suite,
                         ("support", why)))
    for name, plan, by, fragments in refusals:
        ok, detail = _refused(held(plan, by), *fragments)
        check_that(f"⛔ {name} is refused", ok, detail)
    check_that("a plan answering every criterion in the form is held, with a suite",
               test_plan.validate(_good(), condition, suite) == _good())
    bare = _plan(_first(units=[unit]), _second(units=[unit]), no_suite="planted")
    check_that("with no suite, the same unit test needs no critical reason and no scenario",
               test_plan.validate(bare, condition, none) == bare)


def _the_condition(check_that: Check, scratch: str, root: str) -> None:
    directory = os.path.join(scratch, "condition")

    def keep(texts: list[str], condition: str = "acceptance", scope: str = "none",
             held: reader.Block | None = None,
             contract: str | None = None) -> Callable[[], object]:
        return lambda: research.keep_condition(directory, root, ITEM, condition, texts, scope,
                                               held, contract)

    ok, detail = _refused(keep([FIRST, SECOND], "outcome"), "one criterion")
    check_that("⛔ an outcome kept as two criteria is refused", ok, detail)
    ok, detail = _refused(keep([FIRST, " "]), "blank")
    check_that("⛔ a blank criterion is refused", ok, detail)
    keep([FIRST], "outcome")()
    check_that("an item stating no acceptance condition is kept against its outcome",
               reader.as_block(research._document(directory, "condition")).get("condition")
               == "outcome")
    ok, detail = _refused(keep([FIRST], scope="item"), "--contract")
    check_that("⛔ where a ledger is due, criteria the contract critic never read are refused", ok,
               detail)
    head, digest = record_store.head(root), record_store.worktree_digest(root)
    ran: reader.Block = {"exit": 1, "head": head, "worktree": digest}
    counted: reader.Block = {"use": "contract", "counted": [{"claim": "c1 cannot be read"}],
                             "stale": []}
    moved: reader.Block = {"use": "contract", "counted": [], "stale": [{"id": "f1", **ran}]}
    unrun: reader.Block = {"use": "contract", "counted": [], "stale": [],
                           "unreproduced": [{"id": "f1", "why": "probe not run"}]}
    clean: reader.Block = {"use": "contract", "counted": [], "stale": [],
                           "unreproduced": [{"id": "f1", "why": "no probe"}]}
    other: reader.Block = {**clean, "use": "diff"}
    given: list[reader.Block] = []

    def loaded(_path: str) -> reader.Block:
        return given[-1]

    def tallied(document: reader.Block, _root: str) -> reader.Block:
        return document

    from unittest import mock

    with mock.patch.object(critic, "load", loaded), mock.patch.object(critic, "tally", tallied):
        for name, findings, fragment in (("findings of another use", other, "`contract` use"),
                                         ("a counted finding", counted, "c1 cannot be read"),
                                         ("a probe never run", unrun, "never run"),
                                         ("a probe run at another state of the tree", moved,
                                          "another state")):
            given.append(findings)
            ok, detail = _refused(keep([FIRST], scope="item", contract="findings.json"), fragment)
            check_that(f"⛔ {name} refuses the criteria", ok, detail)
        given.append(clean)
        keep([FIRST, SECOND], scope="item", contract="findings.json")()
        check_that("criteria the contract critic read with nothing counted are kept",
                   len(reader.as_blocks(reader.as_block(
                       research._document(directory, "condition")).get("criteria"))) == 2)
    kept_ledger: reader.Block = {"criteria": [{"id": "c1", "text": FIRST}]}
    ok, detail = _refused(keep([FIRST, SECOND], scope="item", held=kept_ledger), "a ledger is kept",
                          "c2")
    check_that("⛔ criteria a kept ledger states otherwise are refused", ok, detail)
    keep([FIRST], scope="item", held=kept_ledger)()
    check_that("and the kept ledger's own are taken with no findings asked for",
               len(reader.as_blocks(reader.as_block(
                   research._document(directory, "condition")).get("criteria"))) == 1)


def _the_order(check_that: Check, scratch: str, root: str, none: reader.Block) -> None:
    directory = os.path.join(scratch, "order")
    plan: dict[str, object] = {
        "format": research.FORMAT, "item": ITEM, "mode": "none", "scripts": research.HERE,
        "skills_root": scratch, "tree": root, "workers": []}
    bare = _plan(_first(reason="nothing can"), no_suite="planted")

    def tests(person: bool | None = False) -> Callable[[], object]:
        return lambda: research.write(directory, root, ITEM, "tests", json.dumps(bare),
                                      person=person, suite=none)

    ok, detail = _refused(tests(person=True), "routed to the person", "no test plan")
    check_that("⛔ a test plan for an item the person writes is refused", ok, detail)
    ok, detail = _refused(tests(person=None), "went unread")
    check_that("⛔ and so is one whose route went unread", ok, detail)
    ok, detail = _refused(tests(), "no plan is kept")
    check_that("⛔ a test plan before the plan is refused", ok, detail)
    research.write(directory, root, ITEM, "plan", json.dumps(plan))
    research.write(directory, root, ITEM, "research", "read app/core.py")
    ok, detail = _refused(tests(), "no implementation plan")
    check_that("⛔ a test plan before the implementation plan is refused", ok, detail)
    research.write(directory, root, ITEM, "implementation", _implementation_plan())
    ok, detail = _refused(tests(), "no condition is kept")
    check_that("⛔ a test plan before the condition is refused", ok, detail)
    before = {name: research._read_text(os.path.join(directory, research.FILES[name]))
              for name in ("plan", "research", "implementation")}
    old = research.read(directory, root, ITEM)
    check_that("⛔ an item designed before the test plan existed reads what is missing, and holds "
               "only once it is kept",
               old.get("holds") is False and old.get("missing") == ["condition", "tests"]
               and old.get("stale") is False, str(old))
    research.keep_condition(directory, root, ITEM, "outcome", [FIRST], "none", None, None)
    _put(root, "app/core.py", "VALUE = 3\n")
    tests()()
    now = research.read(directory, root, ITEM)
    check_that("its test plan alone is kept over a tree the work moved, and nothing is removed",
               now.get("holds") is True and before == {
                   name: research._read_text(os.path.join(directory, research.FILES[name]))
                   for name in before}, str(now))
    _git(root, "checkout", "--", "app/core.py")
    research.keep_condition(directory, root, ITEM, "acceptance", [FIRST, SECOND], "none", None,
                            None)
    apart = research.read(directory, root, ITEM)
    check_that("⛔ a condition the test plan no longer answers is named, and the documents do not "
               "hold", apart.get("holds") is False and SECOND in str(apart.get("disagrees")),
               str(apart))
    for name in ("condition", "scenarios"):
        command = (f"python3 {os.path.join(research.HERE, 'research.py')} {name} --item {ITEM}")
        check_that(f"⛔ the planner may not run `research.py {name}`",
                   research.refusal(command, root, agent=research.PLANNER) is not None)
    command = (f"python3 {os.path.join(research.HERE, 'research.py')} write --item {ITEM} "
               "--kind tests --file /x/tests.json")
    refused = research.refusal(command, root, agent=research.PLANNER)
    check_that("and it may keep the test plan", refused is None, str(refused))


def _the_scenarios(check_that: Check, scratch: str, root: str, suite: reader.Block) -> None:
    directory = os.path.join(scratch, "scenarios")
    os.makedirs(directory)
    plan: reader.Block = {**_good(), "support": [{"path": "testlib/browser",
                                                  "what": "the page helpers"}]}
    with open(os.path.join(directory, research.FILES["condition"]), "w",
              encoding="utf-8") as handle:
        json.dump(test_plan.condition_of(ITEM, "acceptance", [FIRST, SECOND]), handle)

    def planned(document: reader.Block) -> None:
        with open(os.path.join(directory, research.FILES["tests"]), "w",
                  encoding="utf-8") as handle:
            json.dump(document, handle)

    def record(branch: str = "main") -> dict[str, object]:
        return research.record_scenarios(directory, root, ITEM, branch, suite)

    def state() -> reader.Block:
        return test_plan.scenario_state(root, plan, research._document(directory, "scenarios"))

    ok, detail = _refused(record, "no test plan is kept")
    check_that("⛔ scenarios are not recorded before a test plan is kept", ok, detail)
    unplanned = _plan(_first(reason="nothing can"))
    planned(unplanned)
    ok, detail = _refused(record, "names no scenario")
    check_that("⛔ and not where the plan names none", ok, detail)
    check_that("a plan with no scenario reads `none`",
               test_plan.scenario_state(root, unplanned, None).get("state") == "none")
    planned(plan)
    check_that("planned scenarios nobody recorded read `unrecorded`, naming the file",
               state() == {"state": "unrecorded", "files": ["e2e/test_new.py"]}, repr(state()))
    ok, detail = _refused(record, "test_new.py", "not a file")
    check_that("⛔ a planned scenario nobody wrote is refused, naming the file", ok, detail)
    _put(root, "e2e/test_new.py", "def test_new():\n    pass\n")
    _put(root, "e2e/pages/home.py", "HOME = '/'\n")
    _put(root, "docs/e2e.md", plants.E2E_REGISTER + "\n| `e2e/test_new.py` | `app` |\n")
    _put(root, "testlib/browser/open.py", "OPEN = True\n")
    _put(root, "app/new.py", "NEW = 1\n")
    ok, detail = _refused(record, "app/new.py")
    check_that("⛔ an untracked implementation file refuses the record, named, and the suite's own "
               "files are not", ok and "e2e/" not in detail and "testlib" not in detail
               and "docs/e2e.md" not in detail, detail)
    os.remove(os.path.join(root, "app/new.py"))
    _put(root, "app/core.py", "VALUE = 2\n")
    ok, detail = _refused(record, "app/core.py")
    check_that("⛔ an uncommitted implementation change refuses the record, named", ok, detail)
    was = _git(root, "show", "HEAD:app/core.py")
    _git(root, "add", "app/core.py")
    _put(root, "app/core.py", was if was.endswith("\n") else was + "\n")
    ok, detail = _refused(record, "app/core.py")
    check_that("⛔ one staged and taken back out of the work tree refuses it too", ok, detail)
    _put(root, "app/core.py", "VALUE = 2\n")
    _git(root, "commit", "-qm", "the work", "--", "app/core.py")
    ok, detail = _refused(record, "app/core.py")
    check_that("⛔ a committed one refuses it too", ok, detail)
    _git(root, "reset", "-q", "--hard", "HEAD~1")
    check_that("the branch is as it was cut, its base its own head",
               _git(root, "rev-parse", "main") == _git(root, "rev-parse", "HEAD"))
    _put(root, "docs/e2e.md", plants.E2E_REGISTER + "\n| `e2e/test_new.py` | `app` |\n")
    record()
    check_that("on a branch just cut, with only the suite's files changed, the scenarios are "
               "recorded", state().get("state") == "recorded", repr(state()))
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "the scenarios")
    _git(root, "checkout", "-q", "main")
    _put(root, "app/other.py", "OTHER = 1\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "somebody else's work")
    _git(root, "checkout", "-q", "feature")
    _git(root, "merge", "-q", "--no-edit", "main")
    record()
    check_that("and with main merged in, what main brought is not the branch's change",
               state().get("state") == "recorded", repr(state()))
    unread = None
    try:
        record("nowhere")
    except research.Unreadable as error:
        unread = str(error)
    check_that("⛔ a base that cannot be read is unread, never taken as nothing changed",
               unread is not None and "no merge base" in unread, repr(unread))
    _put(root, "e2e/test_new.py", "def test_new():\n    assert True\n")
    check_that("a scenario edited since it was recorded reads `changed`, naming it",
               state() == {"state": "changed", "files": ["e2e/test_new.py"]}, repr(state()))
    _git(root, "checkout", "--", "e2e/test_new.py")
    os.symlink("test_new.py", os.path.join(root, "e2e", "test_link.py"))
    linked = _plan(_first(scenarios=[_scenario("e2e/test_link.py")]),
                   support=[{"path": "testlib/browser", "what": "the page helpers"}])
    check_that("a scenario that is a link is recorded under the name the plan gives it",
               test_plan.scenario_state(root, linked, test_plan.record_of(
                   root, ITEM, "main", linked, suite)).get("state") == "recorded")
    os.remove(os.path.join(root, "e2e", "test_link.py"))
    held = reader.as_block(research._document(directory, "scenarios"))
    check_that("a record over a head the branch does not descend from reads `stale`",
               test_plan.scenario_state(root, plan, {**held, "head": "0" * 40}).get("state")
               == "stale")
