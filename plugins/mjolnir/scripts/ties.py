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
    ties.py --self-test                                plant each refused shape and assert it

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
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_e2e_register as register  # noqa: E402 -- § 15's node ids and rows, never a second
import config as reader  # noqa: E402 -- the one reader, never a second parser
import ledger  # noqa: E402 -- § 44's binding and criteria, never a second copy
import needs  # noqa: E402 -- § 31's establishment, never a second
import qa  # noqa: E402 -- § 16's counts and what a passing run is, as § 48 reads them
import spend  # noqa: E402 -- the one matcher of what § 19 says spends
import test_plan

CITATION = "§ 55"
FORMAT = 1
SUBDIR = "ties"
END_TO_END = "end_to_end"

PASSING, FAILING = qa.PASSING, qa.FAILING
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
    return (qa.passes(status, count, skipped) and not skipped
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
              if RAN_ON in allowed else qa.passes(status, count, [*skipped]))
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
        count, skipped = qa.counts(output)
        kept: reader.Block = {
            "suite": planned.get("suite"), "tier": tier, "tests": planned.get("tests"),
            "command": command, **before, "status": status, "executed": count,
            "skipped": [*skipped],
            "output": "\n".join(output.rstrip("\n").splitlines()[-ledger.OUTPUT_LINES:]),
            "state": PASSING if qa.passes(status, count, skipped) else FAILING,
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
    parser.add_argument("--self-test", action="store_true")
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
    self_testing: object = args.self_test
    if self_testing:
        return self_test()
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
                _apart(test_plan.tie_disagreements(planned, resolved, root,
                                                   {ident: _args(args, "test")}, ident))
            _print(tie(path, resolved, root, item, item_ledger, _arg(args, "criterion") or "",
                       _args(args, "test"), _arg(args, "reason")))
            return 0
        record = load(path, item)
        if chosen == "plan":
            _print([*plan(record, resolved, root)])
            return 0
        touched = judged(resolved, root, base)
        apart = [] if planned is None else test_plan.tie_disagreements(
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


# --- the suite --------------------------------------------------------------

NAMED_SCRIPT = """\
shift
if [ $# -eq 0 ]; then echo "executed 3"; exit 0; fi
n=$#
case "$*" in *empty*) echo "executed 0"; exit 0;; esac
echo "executed $n"
case "$*" in *broken*) exit 1;; esac
exit 0
"""

E2E_REGISTER = """\
# Scenarios

| Scenario | Covers |
|---|---|
| `e2e/test_flow.py::test_sign_in` | `app` |
| `e2e/test_whole.py` | `app` |

## Uncovered

Nothing yet.
"""


def _quiet_main(argv: list[str]) -> int:
    with open(os.devnull, "w", encoding="utf-8") as sink:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            return main(argv)


def _git(root: str, *args: str) -> None:
    subprocess.run(["git", "-C", root, *args], capture_output=True, check=True)


def _write(root: str, relative: str, text: str) -> None:
    full = os.path.join(root, relative)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as handle:
        handle.write(text)


def _a_repository(where: str) -> str:
    root = os.path.join(where, "repo")
    os.makedirs(root)
    for git_args in (("init", "-q", "-b", "main"), ("config", "user.email", "the-suite"),
                     ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false")):
        _git(root, *git_args)
    _write(root, "app/core.py", "VALUE = 1\n")
    _write(root, "tests/test_core.py", "def test_value():\n    pass\n\n\n"
                                       "def test_broken():\n    pass\n\n\n"
                                       "def test_empty():\n    pass\n")
    _write(root, "e2e/test_flow.py", "def test_sign_in():\n    pass\n\n\n"
                                     "def test_sign_out():\n    pass\n")
    _write(root, "e2e/test_whole.py", "def test_all():\n    pass\n")
    _write(root, "docs/e2e.md", E2E_REGISTER)
    _write(root, "named.sh", NAMED_SCRIPT)
    _write(root, "VERSION", "0.9.0\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "checkout", "-q", "-b", "feature")
    return root


def _drop_block(text: str, key: str) -> str:
    """The configuration's text with one top-level key and everything under it taken out."""
    out: list[str] = []
    skipping = False
    for line in text.splitlines(keepends=True):
        if line.startswith(f"{key}:"):
            skipping = True
            continue
        if skipping and line.strip() and not line.startswith((" ", "#")):
            skipping = False
        if not skipping:
            out.append(line)
    return "".join(out)


def _a_project(where: str, code_root: str, store: str, register_carried: bool,
               e2e_needs: str, name: str = "project") -> str:
    """A skills root whose configuration states a unit and an end-to-end suite, each `named`."""
    example = os.path.join(HERE, "..", "config", "examples", "none.yaml")
    with open(example, encoding="utf-8") as handle:
        text = handle.read()
    for key in ("context", "roots", "checks_local", "test_tiers", "e2e_register"):
        text = _drop_block(text, key)
    register_text = (
        "e2e_register:\n  carrier: file\n  suite: e2e\n  cases: \"*.py\"\n"
        "  register: docs/e2e.md\n  heading: Scenarios\n  exemptions: Uncovered\n"
        "  judged: [app]\n  covers: Covers\n"
        if register_carried else
        "e2e_register:\n  carrier: none\n  absent_reason: planted\n")
    text += (
        f"\nroots:\n  code: {json.dumps(code_root)}\n"
        f"context:\n  artifacts:\n    carrier: file\n    dir: {json.dumps(store)}\n"
        "checks_local:\n"
        "  - command: \"sh named.sh unit\"\n    proves: the unit cases pass\n"
        "  - command: \"sh named.sh e2e\"\n    proves: the scenarios pass\n"
        "test_tiers:\n  carrier: list\n  tiers:\n"
        "    - tier: unit\n      needs: []\n      started: automatic\n"
        "      selects: every case under tests\n      command: \"sh named.sh unit\"\n"
        "      named:\n        cases: \"tests/*.py\"\n        command: \"sh named.sh unit\"\n"
        f"    - tier: end_to_end\n      needs: [deploy]\n      started: automatic\n"
        "      selects: the register's rows\n      command: \"sh named.sh e2e\"\n"
        "      named:\n        cases: \"e2e/*.py\"\n        command: \"sh named.sh e2e\"\n"
        + register_text)
    if e2e_needs:
        text = text.replace("needs: [deploy]", f"needs: [{e2e_needs}]")
        text = text.replace("      selects: the register's rows\n",
                            "      stood_up_by: run\n      selects: the register's rows\n"
                            "      establish:\n        dependency: \"true\"\n")
        text = text.replace("tier: end_to_end", "tier: integration")
    project = os.path.join(where, name)
    os.makedirs(os.path.join(project, ".claude"), exist_ok=True)
    with open(os.path.join(project, ".claude", "mjolnir.yaml"), "w", encoding="utf-8") as handle:
        handle.write(text)
    return project


def _with_a_target(project: str, serves: str, at_release: str = "",
                   establish: bool = True) -> str:
    path = os.path.join(project, ".claude", "mjolnir.yaml")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    for key in ("deploy", "verify"):
        text = _drop_block(text, key)
    text = text.replace("test_tiers:\n  carrier: list\n",
                        f"test_tiers:\n  carrier: list\n{at_release}", 1)
    if establish:
        text = text.replace(
            "      selects: the register's rows\n",
            "      selects: the register's rows\n      establish:\n        deploy: here\n")
    text += (
        "\ndeploy:\n  - name: here\n    not_live: true\n    invoke: command\n"
        "    command: \"true\"\n    requires_role: none\n    advances: none\n"
        "    batch: none\n    grouping: none\n    publishes: false\n"
        f"verify:\n  carrier: list\n  identity:\n    here: {json.dumps(serves)}\n"
        f"  baseline:\n    ref: main\n    harness: {json.dumps(project)}\n"
        "  breakpoints: [640]\n")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return project


def _a_scenario_run(resolved: reader.Config, root: str, tests: list[str],
                    **over: reader.Value) -> reader.Block:
    now = ledger.binding(root, ledger.config_digest(resolved))
    taken: reader.Block = {
        "suite": 1, "tier": END_TO_END, "tests": [*tests], "command": "sh named.sh e2e", **now,
        "status": 0, "executed": len(tests), "skipped": [], "output": "", "state": PASSING,
        "taken": "2099-01-01T00:00:00Z", "where": HERE_RUN,
        RAN_ON: {"copy": {"tree": os.path.realpath(root), "head": now["head"]}}}
    taken.update(over)
    return taken


def _keep_scenario_runs(resolved: reader.Config, root: str, item: str,
                        *runs: reader.Block) -> None:
    path = scenario_path(resolved, root, item)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    kept: reader.Block = {"format": FORMAT, "item": item, "runs": [*runs], "refused": []}
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(kept, handle)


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
            apart = test_plan.tie_disagreements(beside, resolved, root, tied_as)
            check_that(f"⛔ {name} is refused beside the test plan",
                       len(apart) == 1 and fragment in apart[0], repr(apart))
        check_that("and ties that say what the test plan says are not",
                   test_plan.tie_disagreements(beside, resolved, root,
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
        body = qa.into("## Summary\n\nx\n", rendered)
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

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
