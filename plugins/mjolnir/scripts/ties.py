#!/usr/bin/env python3
"""Tie an item's criteria to the tests that exercise them, and run exactly those.

The rule is `plugins/mjolnir/config/schema.md § 55`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never decides whether a test exercises its criterion.** That
is the reading of whoever ties it and of the reviewer after them. What the
carrier holds is what it can: a named test is one the suites hold (a tracked
file one suite's `named.cases` matches, a scenario its source states, and, for
an end-to-end suite, a row of the register), a criterion of a change § 15
judges names a scenario or a written reason, and a run of the named tests is
one exact command per suite, kept with the count it printed in § 16's form and
the state of the tree it ran at.

The criteria are the item's ledger's (§ 44), by id, so an item keeping no
ledger has nothing here.

Usage:
    ties.py [--skills-root S] form                     the record's format and readings
    ties.py [--skills-root S] path --item N [--root R] where the item's record is kept
    ties.py [--skills-root S] tie --item N --criterion ID [--test NODE]... [--reason TEXT]
                                    [--root R]           name what exercises one criterion
    ties.py [--skills-root S] check --item N [--base B] [--root R]
                                                       every tie held to the tree now
    ties.py [--skills-root S] plan --item N [--root R] the command each suite runs
    ties.py [--skills-root S] run --item N [--against-target T] [--timeout S] [--root R]
                                                       run exactly the named tests, kept; an
                                                       end-to-end suite's result is read from the
                                                       record `scenarios.py` keeps
    ties.py [--skills-root S] read --item N [--root R] every criterion's tests and latest runs

Exit status: 0 the answer was produced (for `check`: every tie holds; for
`run`: every suite ran and passed; for `read`: every tie holds and no run is
stale), 1 a request was refused or the answer is no, 2 the configuration, the
tree, the ledger or the record could not be read.
"""

from __future__ import annotations

import argparse
import contextlib
import fnmatch
import json
import os
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_e2e_register as register  # noqa: E402 -- § 15's node ids and rows, never a second
import config as reader  # noqa: E402 -- the one reader, never a second parser
import ledger  # noqa: E402 -- § 44's binding and criteria, never a second copy
import needs  # noqa: E402 -- § 31's establishment, never a second
import _test_results as test_results  # noqa: E402
import spend  # noqa: E402 -- the one matcher of what § 19 says spends
import test_plan

CITATION = "§ 55"
FORMAT = 1
SUBDIR = "ties"
END_TO_END = "end_to_end"

PASSING, FAILING = test_results.PASSING, test_results.FAILING
STALE, NOT_RUN, UNCOVERED = "stale", "not run", "uncovered"

FORM: reader.Block = {
    "format": f"JSON, one file per item, `format: {FORMAT}`, kept beside the item's ledger",
    "fields": {
        "format": FORMAT,
        "item": "the item, by identifier; a record read for another item is refused",
        "criteria": "one entry per criterion something was tied to, by the ledger's id",
        "runs": "every run of the named tests, oldest first, one per suite per run",
    },
    "criterion": {
        "id": "the ledger's id for it, c1, c2, ...",
        "text": "a digest of the criterion's wording in the ledger when it was tied",
        "tests": "the node ids that exercise it, `path` or `path::name`, § 15's form",
        "reason": "why no scenario covers it; present only where one was written",
    },
    "run": {
        "suite": "the § 31 entry it ran, by its place in `test_tiers.tiers`",
        "tier": "that entry's tier",
        "tests": "the node ids it was handed, every one the item names in that suite",
        "command": "the command, verbatim: the suite's `named.command` and those ids",
        "head": "the commit the tree stood at",
        "worktree": "a digest of what the tree held beyond that commit",
        "config": "a digest of the configuration file the command ran under",
        "status": "its exit status",
        "executed": "the count it printed as `executed N` (§ 16); null where it printed none",
        "skipped": "[{count, wanted}] for each `skipped N <what it wanted>` it printed",
        "output": "the tail of its output",
        "state": "passing only where it exited zero, executed one case or more and every skip "
                 "says what it wanted; failing otherwise",
        "taken": "when, UTC",
        "where": "where it was made, as text; a run kept without it says nothing about its place",
    },
    "readings": {
        PASSING: "the latest run holding the test is at the tree's state now, and passed",
        FAILING: "the latest run holding the test is at the tree's state now, and failed",
        STALE: "the latest run holding the test was taken at another head, tree or "
               "configuration: never passing",
        NOT_RUN: "no run held the test",
        UNCOVERED: "no scenario covers the criterion, with the written reason",
    },
}

SCENARIOS_SUBDIR = "scenarios"
SCENARIO_KEYS = {"format", "item", "runs", "refused", "started"}
RAN_ON = "ran_on"
RECORD_KEYS = {"format", "item", "criteria", "runs"}
CRITERION_KEYS = {"id", "text", "tests", "reason"}
RUN_KEYS = {"suite", "tier", "tests", "command", *ledger.BOUND, "status", "executed",
            "skipped", "output", "state", "taken", "where"}
HERE_RUN = "the session machine"


class TieError(Exception):
    """A request § 55 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """The tree, the configuration, the ledger or the record could not be read."""


# --- where the record is kept -----------------------------------------------


def path_for(resolved: reader.Config, root: str, item: str) -> str:
    """The item's record: the ledger's store and repository name, under `ties/`."""
    held = ledger.path_for(resolved, root, item)
    repository_dir = os.path.dirname(held)
    store = os.path.dirname(os.path.dirname(repository_dir))
    return os.path.join(store, SUBDIR, os.path.basename(repository_dir), f"{item}.json")


# --- the format -------------------------------------------------------------


def _int(value: reader.Value) -> int:
    return value if type(value) is int else 0


def _keys(value: reader.Block, allowed: set[str], where: str) -> None:
    extra = sorted(set(value) - allowed)
    if extra:
        raise TieError(f"{where} carries {extra}, which the format does not ({CITATION}).")


def _text(value: reader.Value, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TieError(f"{where} is not a non-empty string ({CITATION}).")
    return value


def scenarios_pass(status: int, count: int | None, skipped: list[reader.Value],
                   asked: int) -> bool:
    return (test_results.passes(status, count, skipped) and not skipped
            and count is not None and count >= asked)


def _validate_run(run_value: reader.Value, where: str, allowed: set[str]) -> None:
    if not isinstance(run_value, dict):
        raise TieError(f"{where} is not a mapping ({CITATION}).")
    _keys(run_value, allowed, where)
    if type(run_value.get("suite")) is not int or type(run_value.get("status")) is not int:
        raise TieError(f"{where} names no suite or no exit status ({CITATION}).")
    for part in ledger.BOUND:
        _text(run_value.get(part), f"{where}.{part}")
    if "where" in run_value:
        _text(run_value.get("where"), f"{where}.where")
    counted = run_value.get("executed")
    skipped = reader.as_blocks(run_value.get("skipped"))
    status, count = _int(run_value.get("status")), counted if type(counted) is int else None
    passed = (scenarios_pass(status, count, [*skipped],
                             len(reader.as_texts(run_value.get("tests"))))
              if RAN_ON in allowed else test_results.passes(status, count, [*skipped]))
    if run_value.get("state") != (PASSING if passed else FAILING):
        raise TieError(f"{where} reads {run_value.get('state')!r}, which its exit status and "
                       f"its executed count do not give: a run passes only where it exited "
                       f"zero and executed a case ({CITATION}, § 16).")


def validate(value: reader.Value) -> reader.Block:
    """The record held to its format, or a refusal naming the first thing that is not."""
    if not isinstance(value, dict):
        raise TieError(f"the record is not a mapping ({CITATION}).")
    _keys(value, RECORD_KEYS, "the record")
    if value.get("format") != FORMAT:
        raise TieError(f"the record's format is {value.get('format')!r}, not {FORMAT}.")
    _text(value.get("item"), "the record's item")
    criteria = value.get("criteria")
    if not isinstance(criteria, list):
        raise TieError(f"the record's criteria are not a list ({CITATION}).")
    seen: set[str] = set()
    for index, entry in enumerate(criteria):
        where = f"criteria[{index}]"
        if not isinstance(entry, dict):
            raise TieError(f"{where} is not a mapping ({CITATION}).")
        _keys(entry, CRITERION_KEYS, where)
        ident = _text(entry.get("id"), f"{where}.id")
        if ident in seen:
            raise TieError(f"{where} ties criterion {ident} a second time ({CITATION}).")
        seen.add(ident)
        if not ledger.DIGEST.match(reader.as_text(entry.get("text"))):
            raise TieError(f"{where}.text is not a digest ({CITATION}).")
        tests = entry.get("tests")
        if not isinstance(tests, list):
            raise TieError(f"{where}.tests is not a list ({CITATION}).")
        for test in tests:
            _text(test, f"{where}.tests")
        if "reason" in entry:
            _text(entry.get("reason"), f"{where}.reason")
        elif not tests:
            raise TieError(f"{where} names no test and no reason, which ties nothing "
                           f"({CITATION}).")
    runs = value.get("runs")
    if not isinstance(runs, list):
        raise TieError(f"the record's runs are not a list ({CITATION}).")
    for index, run_value in enumerate(runs):
        _validate_run(run_value, f"runs[{index}]", RUN_KEYS)
    return value


def empty(item: str) -> reader.Block:
    return {"format": FORMAT, "item": item, "criteria": [], "runs": []}


def load(path: str, item: str) -> reader.Block:
    """The record at `path`, held to the format and to being `item`'s; an empty one where none is."""
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError:
        return empty(item)
    except (OSError, ValueError) as error:
        raise Unreadable(f"the record at {path} could not be read: {error}") from error
    try:
        record = validate(reader.as_value(loaded))
    except (ValueError, TieError) as error:
        raise Unreadable(f"the record at {path} does not hold to the format: {error}") from error
    if record.get("item") != item:
        raise Unreadable(f"the record at {path} is item {record.get('item')!r}'s, read as item "
                         f"{item!r}'s ({CITATION}).")
    return record


def save(path: str, record: reader.Block) -> None:
    validate(record)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".json")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(record, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(scratch, path)


def scenario_path(resolved: reader.Config, root: str, item: str) -> str:
    return os.path.join(ledger.record_store(resolved, root), SCENARIOS_SUBDIR,
                        ledger.repository_key(root), f"{item}.json")


def validate_scenarios(value: reader.Value) -> reader.Block:
    if not isinstance(value, dict):
        raise TieError(f"the record is not a mapping ({CITATION}).")
    _keys(value, SCENARIO_KEYS, "the record")
    if value.get("format") != FORMAT:
        raise TieError(f"the record's format is {value.get('format')!r}, not {FORMAT}.")
    _text(value.get("item"), "the record's item")
    for key in ("runs", "refused"):
        if not isinstance(value.get(key), list):
            raise TieError(f"the record's {key} are not a list ({CITATION}).")
    for index, taken in enumerate(reader.as_list(value.get("runs"))):
        _validate_run(taken, f"runs[{index}]", {*RUN_KEYS, RAN_ON})
    for index, refused in enumerate(reader.as_list(value.get("refused"))):
        beyond = refused.get("beyond", []) if isinstance(refused, dict) else None
        if not isinstance(beyond, list) or not all(isinstance(one, str) for one in beyond):
            raise TieError(f"refused[{index}] names no list of scenarios beyond the small row "
                           f"({CITATION}).")
    if not isinstance(value.get("started", []), list):
        raise TieError(f"the record's started are not a list ({CITATION}).")
    return value


def load_scenarios(path: str, item: str) -> reader.Block:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError:
        return {"format": FORMAT, "item": item, "runs": [], "refused": []}
    except (OSError, ValueError) as error:
        raise Unreadable(f"the record at {path} could not be read: {error}") from error
    try:
        record = validate_scenarios(reader.as_value(loaded))
    except (ValueError, TieError) as error:
        raise Unreadable(f"the record at {path} does not hold to the format: {error}") from error
    if record.get("item") != item:
        raise Unreadable(f"the record at {path} is item {record.get('item')!r}'s, read as item "
                         f"{item!r}'s ({CITATION}).")
    return record


def moved_since(taken: reader.Block, now: reader.Block, root: str) -> list[str]:
    moved = ledger.stale_by(taken, now)
    place = reader.as_block(taken.get(RAN_ON))
    head = now.get("head")
    copy = reader.as_block(place.get("copy"))
    if copy and copy.get("tree") != os.path.realpath(ledger.top(root)):
        moved.append("tree the copy was started from")
    if copy and copy.get("head") != head:
        moved.append("commit the copy was started at")
    if "target" in place and place.get("served") != head:
        moved.append("commit the target served")
    if "workflow" in place and place.get("commit") != head:
        moved.append("commit the host ran")
    return moved


def holds_test(taken: reader.Block, test: str) -> bool:
    ran = reader.as_texts(taken.get("tests"))
    return test in ran or register.node_id(test)[0] in ran


# --- which suite holds a named test ------------------------------------------


def suites(resolved: reader.Config) -> list[reader.Block]:
    """Every § 31 entry stating `named`, with its place in the list and its tier."""
    found: list[reader.Block] = []
    for index, entry in enumerate(reader.as_list(resolved.get("test_tiers.tiers"))):
        if isinstance(entry, dict) and isinstance(entry.get("named"), dict):
            named = reader.as_block(entry.get("named"))
            found.append({"suite": index, "tier": reader.as_text(entry.get("tier")),
                          "cases": reader.as_text(named.get("cases")),
                          "command": reader.as_text(named.get("command")),
                          "verdict": entry.get("workflow") or entry.get("command")})
    return found


def _tracked(root: str) -> set[str]:
    try:
        return register.tracked_now(root)
    except register.Unreadable as error:
        raise Unreadable(str(error)) from error


def _register_holds(resolved: reader.Config, root: str, case: str,
                    scenario: str | None) -> str | None:
    """Why the end-to-end register does not hold the test, or None where it does or none is carried."""
    facet = reader.as_block(resolved.get(register.FACET))
    if facet.get("carrier") != "file":
        return None
    suite_root = reader.as_text(facet.get("suite")).strip().strip("/")
    named = f"`{case}{'' if scenario is None else register.NODE_SEPARATOR + scenario}`"
    path = os.path.join(root, reader.as_text(facet.get("register")))
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError):
        return f"{named} is in an end-to-end suite and the register could not be read"
    lines = register.section(text, reader.as_text(facet.get("heading")))
    if lines is None:
        return (f"{named} is in an end-to-end suite and the register carries no "
                f"`{reader.as_text(facet.get('heading'))}` heading")
    header, held_rows = register.table(lines)
    covers = facet.get("covers")
    covers_at = register.column(header, covers if isinstance(covers, str) else None)
    for row in held_rows:
        for name in register.case_names(row, covers_at):
            for candidate in register.resolved(name, suite_root):
                row_case, row_scenario = register.node_id(candidate)
                if row_case == case and (row_scenario is None or row_scenario == scenario):
                    return None
    return (f"{named} is in an end-to-end suite and no row of the register names it or its "
            f"case whole (§ 15)")


def holder(resolved: reader.Config, root: str, test: str,
           tracked: set[str]) -> reader.Block:
    """The suite holding `test`, or a refusal naming why the suites do not hold it."""
    case, scenario = register.node_id(test.strip())
    if not case or case.startswith(("/", "../")) or "/../" in case:
        raise TieError(f"`{test}` is not a repository-relative node id ({CITATION}).")
    stated = suites(resolved)
    if not stated:
        raise TieError(f"`{test}` names a test, and no § 31 suite states `named`, so no suite "
                       f"could run it ({CITATION}).")
    if case not in tracked:
        raise TieError(f"`{test}` names `{case}`, which the repository does not track "
                       f"({CITATION}).")
    matched = [suite for suite in stated
               if fnmatch.fnmatch(case, reader.as_text(suite.get("cases")))]
    if not matched:
        globs = ", ".join(f"`{reader.as_text(suite.get('cases'))}`" for suite in stated)
        raise TieError(f"`{test}` is in no suite: no `named.cases` matches `{case}` ({globs}) "
                       f"({CITATION}).")
    if len(matched) > 1:
        places = ", ".join(str(suite.get("suite")) for suite in matched)
        raise TieError(f"`{test}` is matched by suites {places}, so which one runs it is "
                       f"undecided ({CITATION}).")
    if scenario is not None:
        try:
            with open(os.path.join(root, case), encoding="utf-8") as handle:
                stated_scenarios = register.scenarios_in(handle.read())
        except (OSError, UnicodeDecodeError):
            stated_scenarios = None
        if stated_scenarios is None:
            raise TieError(f"`{test}` names a scenario of `{case}`, whose scenarios cannot be "
                           f"read from its source; name the case whole ({CITATION}, § 15).")
        if scenario not in stated_scenarios:
            raise TieError(f"`{test}` names a scenario `{case}` does not state ({CITATION}).")
    suite = matched[0]
    if suite.get("tier") == END_TO_END:
        missing = _register_holds(resolved, root, case, scenario)
        if missing is not None:
            raise TieError(f"{missing} ({CITATION}).")
    return suite


# --- tying, and holding the ties to the tree --------------------------------


def _ledger_text(item_ledger: reader.Block, ident: str) -> str:
    for entry in reader.as_blocks(item_ledger.get("criteria")):
        if entry.get("id") == ident:
            return reader.as_text(entry.get("text"))
    held = ", ".join(reader.as_text(entry.get("id"))
                     for entry in reader.as_blocks(item_ledger.get("criteria")))
    raise TieError(f"the ledger carries no criterion {ident!r}; it carries {held} ({CITATION}).")


def tie(path: str, resolved: reader.Config, root: str, item: str, item_ledger: reader.Block,
        ident: str, tests: list[str], reason: str | None) -> reader.Block:
    """Name what exercises one criterion, replacing whatever it was tied to before."""
    text = _ledger_text(item_ledger, ident)
    if reason is not None and not reason.strip():
        raise TieError(f"a reason written blank says nothing about why no scenario covers "
                       f"criterion {ident} ({CITATION}).")
    if not tests and reason is None:
        raise TieError(f"criterion {ident} is tied to no test and given no reason, which states "
                       f"nothing ({CITATION}).")
    tracked = _tracked(root)
    for test in tests:
        holder(resolved, root, test, tracked)
    record = load(path, item)
    entry: reader.Block = {"id": ident, "text": ledger.text_digest(text),
                           "tests": [*sorted(set(tests))]}
    if reason is not None:
        entry["reason"] = reason
    kept = [one for one in reader.as_blocks(record.get("criteria")) if one.get("id") != ident]
    record["criteria"] = [*kept, entry]
    save(path, record)
    return entry


def judged(resolved: reader.Config, root: str, base: str | None) -> list[str] | None:
    """The paths this change touches in a tree § 15 judges; None where nothing is required.

    ⛔ Nothing is required where no register is carried, or where no suite states
    `named`: such a project has stated nothing § 55 reads, and no criterion of
    it could name a scenario if one were asked for. `base` is a branch, and the
    diff is taken from its merge base with the tree, as § 15's own reading takes
    it, so a base branch that moved since does not count as this change.
    """
    facet = register.from_config(resolved)
    if not isinstance(facet, dict) or facet.get("carrier") != "file" or not suites(resolved):
        return None
    try:
        commit = None if base is None else register.merge_base(root, base)
        subject = register.read_subject(root, facet, commit)
    except register.Unreadable as error:
        raise Unreadable(f"what this change touches could not be read: {error}") from error
    return subject.touched_judged()


def check(record: reader.Block, item_ledger: reader.Block, resolved: reader.Config, root: str,
          touched: list[str] | None) -> list[str]:
    """Every refusal the ties stand under at the tree now; empty where they hold.

    ⛔ Re-held whole at every reading rather than trusted from when they were
    tied: a case deleted or a register row dropped since leaves a tie naming a
    test nothing runs, which reads as coverage until something holds it.
    """
    refusals: list[str] = []
    known = {reader.as_text(entry.get("id")): reader.as_text(entry.get("text"))
             for entry in reader.as_blocks(item_ledger.get("criteria"))}
    tracked = _tracked(root)
    tied: dict[str, reader.Block] = {}
    for entry in reader.as_blocks(record.get("criteria")):
        ident = reader.as_text(entry.get("id"))
        tied[ident] = entry
        if ident not in known:
            refusals.append(f"criterion {ident} is tied, and the ledger holds no such criterion")
            continue
        if entry.get("text") != ledger.text_digest(known[ident]):
            refusals.append(f"criterion {ident} was reworded in the ledger since it was tied; "
                            f"tie it again")
        for test in reader.as_texts(entry.get("tests")):
            try:
                holder(resolved, root, test, tracked)
            except TieError as error:
                refusals.append(f"criterion {ident}: {error}")
    if touched:
        scenario_suites = {_int(suite.get("suite")) for suite in suites(resolved)
                           if suite.get("tier") == END_TO_END}
        for ident in known:
            entry = tied.get(ident, {})
            if "reason" in entry:
                continue
            named = False
            for test in reader.as_texts(entry.get("tests")):
                with contextlib.suppress(TieError):
                    if _int(holder(resolved, root, test, tracked).get("suite")) \
                            in scenario_suites:
                        named = True
            if not named:
                refusals.append(
                    f"criterion {ident} names no scenario and no reason, and this change touches "
                    f"{len(touched)} path(s) in a tree § 15 judges ({touched[0]} first)")
    return refusals


def tie_disagreements(plan: reader.Block, resolved: reader.Config, root: str,
                      tied: dict[str, list[str]], only: str | None = None) -> list[str]:
    stated = suites(resolved)
    end_to_end = any(suite.get("tier") == END_TO_END for suite in stated)
    others = any(suite.get("tier") != END_TO_END for suite in stated)
    try:
        tracked = _tracked(root)
    except Unreadable as error:
        raise test_plan.Unreadable(str(error)) from error
    apart: list[str] = []
    for entry in reader.as_blocks(plan.get("criteria")):
        ident = reader.as_text(entry.get("id"))
        if only is not None and ident != only:
            continue
        scenario_files: set[str] = set()
        unit_tests = 0
        for test in tied.get(ident, []):
            try:
                suite = holder(resolved, root, test, tracked)
            except TieError:
                continue
            if suite.get("tier") == END_TO_END:
                scenario_files.add(test.split("::")[0])
            else:
                unit_tests += 1
        paths = {os.path.normpath(test_plan._said(line.get("path")))
                 for line in reader.as_blocks(entry.get("scenarios"))}
        untied, unplanned = sorted(paths - scenario_files), sorted(scenario_files - paths)
        if end_to_end and untied:
            apart.append(f"{test_plan._named(entry)} is planned with a scenario in "
                         f"{', '.join(untied)} and is tied to none there")
        if unplanned:
            apart.append(f"{test_plan._named(entry)} is tied to an end-to-end scenario in "
                         f"{', '.join(unplanned)}, and the test plan names none there")
        if "units" in entry and others and not unit_tests:
            apart.append(f"{test_plan._named(entry)} is planned with a unit test and is "
                         "tied to none")
    return apart


# --- running exactly the named tests ----------------------------------------


def plan(record: reader.Block, resolved: reader.Config, root: str) -> list[reader.Block]:
    """One command per suite: its `named.command` with every test the item names in it."""
    tracked = _tracked(root)
    held: dict[int, reader.Block] = {}
    wanted: dict[int, set[str]] = {}
    for entry in reader.as_blocks(record.get("criteria")):
        for test in reader.as_texts(entry.get("tests")):
            suite = holder(resolved, root, test, tracked)
            place = _int(suite.get("suite"))
            held[place] = suite
            wanted.setdefault(place, set()).add(test)
    planned: list[reader.Block] = []
    for place in sorted(held):
        tests = sorted(wanted[place])
        command = " ".join([reader.as_text(held[place].get("command")),
                            *(shlex.quote(test) for test in tests)])
        planned.append({"suite": place, "tier": held[place].get("tier"),
                        "verdict": held[place].get("verdict"), "tests": [*tests],
                        "command": command})
    return planned


def _spends(resolved: reader.Config, command: str) -> str | None:
    found = spend.matches(command, spend.entries(resolved), spend.launchers_of(resolved))
    if not found:
        return None
    named = ", ".join(sorted({reader.as_text(match["entry"].get("command")) for match in found}))
    return (f"runs {named}, which this project states spends (§ 19); a command run here is one "
            f"the spend guard never sees, so it is not run")


RUN_WHOLE = "a release runs its end-to-end suites whole, with its full suite (§ 56)"


def _place(against_target: str | None) -> str:
    return HERE_RUN + (f", against the target {against_target}" if against_target else "")


def _kept_scenarios(tests: list[str], runs: list[reader.Block], now: reader.Block,
                    root: str) -> reader.Block:
    unmet: list[str] = []
    for test in tests:
        latest = [taken for taken in runs if holds_test(taken, test)]
        if not latest:
            unmet.append(f"{test}: {NOT_RUN}")
            continue
        moved = moved_since(latest[-1], now, root)
        state = STALE if moved else reader.as_text(latest[-1].get("state"))
        if state != PASSING:
            unmet.append(f"{test}: {state}" + (f", at an earlier {', '.join(moved)}"
                                               if moved else ""))
    if not unmet:
        return {"ran": True, "state": PASSING, "read_from": "the record `scenarios.py` keeps"}
    return {"ran": False, "why": "a change's end-to-end scenarios are run by `scenarios.py run` "
            "(§ 31), and its record holds no pass of each at this state: " + "; ".join(unmet)}


def run(path: str, resolved: reader.Config, root: str, item: str, item_ledger: reader.Block,
        against_target: str | None, timeout: float | None,
        touched: list[str] | None, *, release: bool = False) -> reader.Block:
    """Run each suite's named tests once, keeping every run with its count and binding."""
    record = load(path, item)
    refusals = check(record, item_ledger, resolved, root, touched)
    if refusals:
        raise TieError("the ties do not hold, so no run is taken over them: "
                       + "; ".join(refusals) + f" ({CITATION}).")
    config = ledger.config_digest(resolved)
    outcomes: list[reader.Value] = []
    for planned in plan(record, resolved, root):
        tier = reader.as_text(planned.get("tier"))
        command = reader.as_text(planned.get("command"))
        outcome: reader.Block = {"suite": planned.get("suite"), "tier": tier,
                                 "tests": planned.get("tests"), "command": command}
        before = ledger.binding(root, config)
        if tier == END_TO_END and not release:
            kept_runs = reader.as_blocks(
                load_scenarios(scenario_path(resolved, root, item), item).get("runs"))
            outcome.update(_kept_scenarios(reader.as_texts(planned.get("tests")), kept_runs,
                                           before, root))
            outcomes.append(outcome)
            continue
        if tier == END_TO_END:
            outcome.update({"ran": False, "why": RUN_WHOLE})
            outcomes.append(outcome)
            continue
        established = needs.establish(resolved, tier, reader.as_text(before.get("head")),
                                      against_target, release=release)
        this = [suite for suite in established["suites"]
                if suite["verdict"] == reader.as_value(
                    {"from": "host.checks", "workflow": planned.get("verdict")})
                or suite["verdict"] == reader.as_value(
                    {"from": "checks_local", "command": planned.get("verdict")})]
        held_back: str | None = None
        if established["nothing_to_establish"] is None and this:
            if this[0]["refused"] is True:
                held_back = f"refused against {against_target!r} (§ 31)"
            elif not this[0]["established"]:
                held_back = "a need is unestablished (§ 31): " + "; ".join(this[0]["report"])
        if held_back is None and this and this[0]["started"] == "asked":
            held_back = ("the suite is opt-in (`started: asked`, § 31), and § 19's guard asks "
                         "before it starts; a command the carrier runs is one the guard never "
                         "sees, so it is not run")
        held_back = held_back or _spends(resolved, command)
        if held_back is not None:
            outcome["ran"] = False
            outcome["why"] = held_back
            outcomes.append(outcome)
            continue
        try:
            done = subprocess.run(command, shell=True, cwd=root, capture_output=True,
                                  timeout=timeout, check=False)
            status, output = done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")
        except subprocess.TimeoutExpired as expired:
            status = 124
            out = expired.stdout if isinstance(expired.stdout, bytes) else b""
            output = out.decode("utf-8", "replace") + f"\ntimed out after {timeout}s"
        after = ledger.binding(root, config)
        moved = ledger.stale_by(before, after)
        if moved:
            outcome["ran"] = False
            outcome["why"] = (f"the tree's {', '.join(moved)} moved while it ran, so what it "
                              f"measured is no state of the tree; nothing was kept")
            outcomes.append(outcome)
            continue
        count, skipped = test_results.counts(output)
        kept: reader.Block = {
            "suite": planned.get("suite"), "tier": tier, "tests": planned.get("tests"),
            "command": command, **before, "status": status, "executed": count,
            "skipped": [*skipped],
            "output": "\n".join(output.rstrip("\n").splitlines()[-ledger.OUTPUT_LINES:]),
            "state": PASSING if test_results.passes(status, count, skipped) else FAILING,
            "taken": ledger._now(),  # noqa: SLF001 -- the ledger's own clock format
            "where": _place(against_target),
        }
        record["runs"] = [*reader.as_list(record.get("runs")), kept]
        save(path, record)
        outcome.update({"ran": True, "status": status, "executed": count,
                        "state": kept["state"]})
        outcomes.append(outcome)
    every = [reader.as_block(one) for one in outcomes]
    return {"item": item, "suites": [*outcomes],
            "passed": bool(every) and all(one.get("state") == PASSING for one in every)}


# --- reading ----------------------------------------------------------------


def _taken_at(taken: reader.Block) -> str:
    return reader.as_text(taken.get("taken"))


def read(record: reader.Block, item_ledger: reader.Block, now: reader.Block,
         refusals: list[str], scenarios: reader.Block | None = None,
         root: str = ".") -> reader.Block:
    """Every criterion of the ledger with its tests and each test's latest run at `now`."""
    runs = sorted([*reader.as_blocks(record.get("runs")),
                   *reader.as_blocks((scenarios or {}).get("runs"))], key=_taken_at)
    tied = {reader.as_text(entry.get("id")): entry
            for entry in reader.as_blocks(record.get("criteria"))}
    shown: list[reader.Value] = []
    stale: list[reader.Value] = []
    for criterion in reader.as_blocks(item_ledger.get("criteria")):
        ident = reader.as_text(criterion.get("id"))
        entry = tied.get(ident)
        one: reader.Block = {"id": ident}
        if entry is None:
            shown.append(one)
            continue
        if "reason" in entry:
            one["reason"] = entry.get("reason")
        readings: list[reader.Value] = []
        for test in reader.as_texts(entry.get("tests")):
            latest = [taken for taken in runs if holds_test(taken, test)]
            reading: reader.Block = {"test": test}
            if not latest:
                reading["reading"] = NOT_RUN
            else:
                last = latest[-1]
                reading["run"] = {part: last.get(part) for part in
                                  ("head", "worktree", "executed", "skipped", "status", "command",
                                   "taken", "where")}
                moved = moved_since(last, now, root)
                if moved:
                    reading["reading"] = STALE
                    reading["why"] = (f"run at an earlier {', '.join(moved)}: "
                                      f"{reader.as_text(last.get('head'))[:12]}")
                    stale.append(f"criterion {ident}'s `{test}` was last run at an earlier "
                                 f"{', '.join(moved)}")
                else:
                    reading["reading"] = reader.as_text(last.get("state"))
            readings.append(reading)
        one["tests"] = readings
        shown.append(one)
    return {"item": record.get("item"), "at": {**now}, "criteria": shown,
            "refused": [*refusals], "stale": stale,
            "tied": bool(tied) or bool(refusals),
            "holds": not refusals and not stale}


def current(resolved: reader.Config, root: str, item: str,
            base: str | None = None) -> reader.Block | None:
    """`read`'s answer at the tree's state now; None where the item keeps no ledger."""
    ledger_path = ledger.path_for(resolved, root, item)
    if not os.path.exists(ledger_path):
        return None
    item_ledger = ledger.load(ledger_path, item)
    record = load(path_for(resolved, root, item), item)
    try:
        refusals = check(record, item_ledger, resolved, root, judged(resolved, root, base))
    except Unreadable as error:
        # ⛔ Shown as a refusal, which withdraws the ask, and never read as nothing required.
        refusals = [str(error)]
    now = ledger.binding(root, ledger.config_digest(resolved))
    answer = read(record, item_ledger, now, refusals,
                  load_scenarios(scenario_path(resolved, root, item), item), root)
    tracked = _tracked(root)
    for entry in reader.as_blocks(answer.get("criteria")):
        for reading in reader.as_blocks(entry.get("tests")):
            with contextlib.suppress(TieError):
                reading["tier"] = holder(resolved, root, reader.as_text(reading.get("test")),
                                         tracked).get("tier")
    return answer


def cell(entry: reader.Block) -> str:
    """One criterion's tests and latest runs, as the evidence section's cell shows them."""
    parts: list[str] = []
    for reading in reader.as_blocks(entry.get("tests")):
        state = reader.as_text(reading.get("reading"))
        run_part = reader.as_block(reading.get("run"))
        count = run_part.get("executed")
        if state in (PASSING, FAILING):
            state = (f"{state}, executed {count if type(count) is int else 'nothing'} at "
                     f"{reader.as_text(run_part.get('head'))[:12]}")
        elif state == STALE:
            state = f"{STALE}: {reader.as_text(reading.get('why'))}"
        parts.append(f"{reader.as_text(reading.get('test'))}: {state}")
    if "reason" in entry:
        parts.append(f"{UNCOVERED}: {reader.as_text(entry.get('reason'))}")
    return "; ".join(parts)


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _args(args: argparse.Namespace, name: str) -> list[str]:
    given: object = getattr(args, name, None)
    if not isinstance(given, list):
        return []
    held: list[object] = given
    return [entry for entry in held if isinstance(entry, str)]


def _print(answer: reader.Value) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def _apart(disagreements: list[str]) -> None:
    if disagreements:
        raise TieError(f"{'; '.join(disagreements)} ({CITATION}; § 47).")


def build_parser() -> argparse.ArgumentParser:
    """The command line. ⚠️ The subcommand's dest is `operation`, never `command`."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("form")
    for name in ("path", "tie", "check", "plan", "run", "read"):
        command = sub.add_parser(name)
        command.add_argument("--item", required=True)
        command.add_argument("--root", default=".", help="the tree the item's work is in")
        if name in ("check", "run", "read"):
            command.add_argument("--base", default=None,
                                 help="the branch this change is against, where not derived")
        if name == "tie":
            command.add_argument("--criterion", required=True, help="the ledger's id for it")
            command.add_argument("--test", action="append", default=None,
                                 help="a node id, `path` or `path::name`, once per test")
            command.add_argument("--reason", default=None,
                                 help="why no scenario covers the criterion")
        if name == "run":
            command.add_argument("--against-target", default=None)
            command.add_argument("--timeout", type=float, default=None)
    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    chosen = _arg(args, "operation")
    if chosen == "form":
        _print(FORM)
        return 0
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    item, root = _arg(args, "item") or "", os.path.abspath(_arg(args, "root") or ".")
    base = _arg(args, "base")
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        path = path_for(resolved, root, item)
        if chosen == "path":
            _print({"item": item, "path": path, "kept": os.path.exists(path)})
            return 0
        item_ledger = ledger.load(ledger.path_for(resolved, root, item), item)
        planned = test_plan.kept(resolved, root, item) \
            if chosen in ("tie", "check", "run") else None
        if chosen == "tie":
            ident = _arg(args, "criterion") or ""
            if planned is not None:
                _apart(tie_disagreements(planned, resolved, root,
                                                   {ident: _args(args, "test")}, ident))
            _print(tie(path, resolved, root, item, item_ledger, _arg(args, "criterion") or "",
                       _args(args, "test"), _arg(args, "reason")))
            return 0
        record = load(path, item)
        if chosen == "plan":
            _print([*plan(record, resolved, root)])
            return 0
        touched = judged(resolved, root, base)
        apart = [] if planned is None else tie_disagreements(
            planned, resolved, root,
            {reader.as_text(entry.get("id")): reader.as_texts(entry.get("tests"))
             for entry in reader.as_blocks(record.get("criteria"))})
        if chosen == "check":
            refusals = [*check(record, item_ledger, resolved, root, touched), *apart]
            _print({"item": item, "holds": not refusals, "refused": [*refusals]})
            return 0 if not refusals else 1
        if chosen == "run":
            _apart(apart)
            timeout: object = getattr(args, "timeout", None)
            answer = run(path, resolved, root, item, item_ledger, _arg(args, "against_target"),
                         timeout if isinstance(timeout, float) else None, touched)
            _print(answer)
            return 0 if answer["passed"] is True else 1
        refusals = check(record, item_ledger, resolved, root, touched)
        answer = read(record, item_ledger,
                      ledger.binding(root, ledger.config_digest(resolved)), refusals,
                      load_scenarios(scenario_path(resolved, root, item), item), root)
        _print(answer)
        return 0 if answer["holds"] is True else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (Unreadable, ledger.Unreadable, test_plan.Unreadable) as error:
        print(str(error), file=sys.stderr)
        return 2
    except (TieError, ledger.LedgerError) as error:
        _print({"holds": False, "refused": str(error)})
        return 1


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
