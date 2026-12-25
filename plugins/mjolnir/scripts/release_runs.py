#!/usr/bin/env python3
"""Run the smoke tier and every carried item's tests at the head being released.

The rule is `plugins/mjolnir/config/schema.md § 56`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module launches what the project states and judges only counts and
exits.** The smoke tier is § 31's `test_tiers.at_release.smoke`, launched
suite by suite through the reviewing leg's own launch: each need established
by `needs.py`, then the suite's own command. Each carried item's tests are the
ones § 55 ties to it, run through `ties.py`. Every run is kept with its
executed count (§ 16) and the head it ran at, in § 11's store, and a release is
refused while any run failed, could not run, or executed nothing.

Usage:
    release_runs.py [--skills-root S] run --version V [--item N]... [--root R]
                                [--against-target T] [--timeout S]
                                                 take every run at R's head and keep them
    release_runs.py [--skills-root S] read --version V [--item N]... [--root R]
                                                 whether the kept runs hold at R's head
    release_runs.py [--skills-root S] path --version V [--root R]
    release_runs.py --self-test

Exit status: 0 the runs hold (for `run`: every run passed; for `read`: a kept
record holds at this head for the batch handed over), 1 refused, a run failed
or could not run, or no record holds, 2 the configuration, the tree or a record
could not be read, 3 (`run` and `read`) the project states no
`test_tiers.at_release`, so a release runs nothing at its head, as before § 56.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader
import ledger  # noqa: E402 -- § 44's binding and store, never a second
import needs  # noqa: E402 -- § 31's establishment, never a second
import qa  # noqa: E402 -- § 16's counts and what a passing run is
import ties  # noqa: E402 -- § 55's ties and their run, never a second

CITATION = "§ 56"
FORMAT = 1
SUBDIR = "releases"
NOT_STATED = 3
PASSING, FAILING = qa.PASSING, qa.FAILING
CLEAN = ledger.CLEAN_WORKTREE


class ReleaseRunError(Exception):
    """A request § 56 refuses."""


class Unreadable(Exception):
    """The configuration, the tree or a record could not be read."""


def stated(resolved: reader.Config) -> reader.Block | None:
    """§ 56's block, or None where the project states none."""
    if resolved.get("test_tiers.carrier") != "list":
        return None
    block = resolved.get("test_tiers.at_release")
    return reader.as_block(block) if isinstance(block, dict) else None


def path_for(resolved: reader.Config, root: str, version: str) -> str:
    """The version's record: the ledger's store and repository name, under `releases/`.

    The file is named for the version through a digest, so a grouping's own value
    -- spaces, slashes and all -- is a version a record can be kept under.
    """
    if not version.strip():
        raise ReleaseRunError(f"the version is blank ({CITATION}).")
    readable = re.sub(r"[^A-Za-z0-9._+-]", "_", version)[:40]
    name = f"{readable}-{hashlib.sha256(version.encode('utf-8')).hexdigest()[:12]}"
    held = ledger.path_for(resolved, root, "0")
    repository_dir = os.path.dirname(held)
    store = os.path.dirname(os.path.dirname(repository_dir))
    return os.path.join(store, SUBDIR, os.path.basename(repository_dir), f"{name}.json")


def _tail(output: str) -> str:
    return "\n".join(output.rstrip("\n").splitlines()[-ledger.OUTPUT_LINES:])


def _smoke(resolved: reader.Config, root: str, head: str, tier: str,
           against_target: str | None, timeout: float | None) -> list[reader.Value]:
    """Every suite of the smoke tier, launched as the reviewing leg launches one."""
    established = needs.establish(resolved, tier, head, against_target, release=True)
    reading = resolved.tier(tier, against_target)
    runs: list[reader.Value] = []
    for index, suite in enumerate(reader.as_blocks(reading.get("suites"))):
        command = reader.as_text(reader.as_block(suite.get("verdict")).get("command"))
        kept: reader.Block = {"suite": index, "tier": tier, "command": command, "head": head}
        answer = established["suites"][index] if index < len(established["suites"]) else None
        why: str | None = None
        if answer is None or not command:
            why = "the suite states no command a release can launch"
        elif answer["refused"] is True:
            why = f"refused against {against_target!r} (§ 31)"
        elif not answer["established"]:
            why = "a need is unestablished (§ 31): " + "; ".join(answer["report"])
        elif suite.get("started") == "asked":
            why = ("the suite is opt-in (`started: asked`, § 31), and a command the carrier runs "
                   "is one § 19's guard never sees")
        else:
            why = ties._spends(resolved, command)  # noqa: SLF001 -- § 19's one matcher, as ties reads it
        if why is None:
            try:
                where = resolved.command(command)
            except reader.ConfigError as error:
                where, why = {}, f"its command root could not be resolved: {error}"
            if why is None and where.get("invoke"):
                why = "its command root is reached through a form, which this carrier does not run"
            if why is None:
                relative = os.path.relpath(reader.as_text(where.get("runs_at")),
                                           resolved.code_root)
                at = os.path.normpath(os.path.join(root, relative))
                try:
                    done = subprocess.run(command, shell=True, cwd=at, capture_output=True,
                                          timeout=timeout, check=False)
                    status = done.returncode
                    output = (done.stdout + done.stderr).decode("utf-8", "replace")
                except (subprocess.TimeoutExpired, OSError) as error:
                    status, output = 124, f"it did not finish: {error}"
                count, skipped = qa.counts(output)
                kept.update({"ran": True, "status": status, "executed": count,
                             "skipped": [*skipped], "output": _tail(output),
                             "state": PASSING if qa.passes(status, count, skipped) else FAILING})
        if why is not None:
            kept.update({"ran": False, "why": why, "state": FAILING})
        runs.append(kept)
    return runs


def _item(resolved: reader.Config, root: str, item: str, against_target: str | None,
          timeout: float | None) -> reader.Block:
    """One carried item's named tests, run through § 55's carrier at this head."""
    ledger_path = ledger.path_for(resolved, root, item)
    if not os.path.exists(ledger_path):
        return {"item": item, "tests": [], "state": PASSING,
                "why": "the item keeps no ledger, so it names no tests (§ 55)"}
    try:
        item_ledger = ledger.load(ledger_path, item)
        tie_path = ties.path_for(resolved, root, item)
        record = ties.load(tie_path, item)
    except (ledger.Unreadable, ties.Unreadable) as error:
        return {"item": item, "tests": [], "state": FAILING,
                "why": f"its ledger or ties could not be read: {error}"}
    named = sorted({test for entry in reader.as_blocks(record.get("criteria"))
                    for test in reader.as_texts(entry.get("tests"))})
    if not named:
        return {"item": item, "tests": [], "state": PASSING,
                "why": "the item names no tests (§ 55)"}
    try:
        answer = ties.run(tie_path, resolved, root, item, item_ledger, against_target, timeout,
                          None, release=True)
    except ties.TieError as error:
        return {"item": item, "tests": [*named], "state": FAILING, "why": str(error)}
    return {"item": item, "tests": [*named], "suites": answer.get("suites"),
            "state": PASSING if answer.get("passed") is True else FAILING}


def refusals(record: reader.Block) -> list[str]:
    """Every run that did not pass, naming the suite or the item and each test."""
    out: list[str] = []
    for one in reader.as_blocks(record.get("smoke")):
        if one.get("state") != PASSING:
            why = reader.as_text(one.get("why")) or (
                f"exited {one.get('status')} having executed {one.get('executed')}")
            out.append(f"smoke suite `{reader.as_text(one.get('command'))}`: {why}")
    for one in reader.as_blocks(record.get("items")):
        if one.get("state") == PASSING:
            continue
        item = reader.as_text(one.get("item"))
        suites = reader.as_blocks(one.get("suites"))
        if not suites:
            out.append(f"item {item}: {reader.as_text(one.get('why'))}; its tests "
                       f"{', '.join(reader.as_texts(one.get('tests'))) or 'none read'}")
        for suite in suites:
            if suite.get("state") == PASSING:
                continue
            why = reader.as_text(suite.get("why")) or (
                f"exited {suite.get('status')} having executed {suite.get('executed')}")
            out.append(f"item {item}: {why}; its tests "
                       f"{', '.join(reader.as_texts(suite.get('tests')))}")
    return out


def run(resolved: reader.Config, root: str, version: str, items: list[str],
        against_target: str | None, timeout: float | None) -> reader.Block:
    """Every run § 56 owes the release, taken at the tree's head and kept."""
    block = stated(resolved)
    if block is None:
        raise ReleaseRunError(f"the project states no `test_tiers.at_release`, so a release "
                              f"runs nothing at its head ({CITATION}).")
    config = ledger.config_digest(resolved)
    before = ledger.binding(root, config)
    if before.get("worktree") != CLEAN:
        raise ReleaseRunError(f"the tree carries changes beyond its head, so a run here is not of "
                              f"the head being released ({CITATION}).")
    head = reader.as_text(before.get("head"))
    record: reader.Block = {"format": FORMAT, "version": version, **before, "items": [],
                            "smoke": []}
    smoke = block.get("smoke")
    if isinstance(smoke, str):
        record["smoke"] = _smoke(resolved, root, head, smoke, against_target, timeout)
    if block.get("item_tests") is True:
        record["items"] = [_item(resolved, root, item, against_target, timeout)
                           for item in items]
    after = ledger.binding(root, config)
    moved = ledger.stale_by(before, after)
    if moved:
        raise ReleaseRunError(f"the tree's {', '.join(moved)} moved while the runs were taken, so "
                              f"they are of no head; nothing was kept ({CITATION}).")
    refused = refusals(record)
    record["refused"] = [*refused]
    record["holds"] = not refused
    record["taken"] = ledger._now()  # noqa: SLF001 -- the ledger's own clock format
    path = path_for(resolved, root, version)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return record


def _only_the_bump(resolved: reader.Config, root: str, since: str) -> bool:
    """Whether the tree's head is `since` with nothing but `release.files` written after it."""
    if subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", since, "HEAD"],
                      capture_output=True, check=False).returncode != 0:
        return False
    diff = subprocess.run(["git", "-C", root, "diff", "--name-only", since, "HEAD"],
                          capture_output=True, text=True, check=False)
    if diff.returncode != 0:
        return False
    release = resolved.release() or {}
    allowed = {reader.as_text(entry.get("path")) for entry in reader.as_blocks(release.get("files"))}
    touched = {line for line in diff.stdout.splitlines() if line}
    return bool(allowed) and touched <= allowed


def read(resolved: reader.Config, root: str, version: str,
         items: list[str] | None = None) -> reader.Block:
    """Whether the version's kept runs hold at the tree's state now, for the batch `items`.

    ⛔ Where `item_tests` is true the batch is held to the record: runs taken for
    fewer items, or for another batch, are not the release's runs. A batch not
    handed over at all is refused for the same reason.
    """
    path = path_for(resolved, root, version)
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError:
        return {"version": version, "holds": False,
                "refused": [f"no runs are kept for {version}; `release_runs.py run` takes them "
                            f"({CITATION})"]}
    except (OSError, ValueError) as error:
        raise Unreadable(f"the record at {path} could not be read: {error}") from error
    record = reader.as_block(reader.as_value(loaded))
    if record.get("version") != version:
        raise Unreadable(f"the record at {path} is {record.get('version')!r}'s, read as "
                         f"{version!r}'s ({CITATION}).")
    now = ledger.binding(root, ledger.config_digest(resolved))
    moved = ledger.stale_by(record, now)
    if moved == ["head"] and _only_the_bump(resolved, root, reader.as_text(record.get("head"))):
        moved = []
    refused = refusals(record)
    if refused != reader.as_texts(record.get("refused")) or record.get("holds") is not (not refused):
        raise Unreadable(f"the record at {path} says something its own runs do not ({CITATION}).")
    block = stated(resolved) or {}
    if block.get("item_tests") is True:
        taken = sorted(reader.as_text(one.get("item"))
                       for one in reader.as_blocks(record.get("items")))
        if items is None:
            refused = ["the batch this release carries was not handed over, so whether the runs "
                       "cover it cannot be read"] + refused
        elif sorted(set(items)) != sorted(set(taken)):
            refused = [f"the runs were taken for items {taken or 'none'} and the release carries "
                       f"{sorted(set(items)) or 'none'}"] + refused
    if moved:
        refused = [f"the runs were taken at an earlier {', '.join(moved)} "
                   f"({reader.as_text(record.get('head'))[:12]}), so none is of the head being "
                   f"released"] + refused
    return {"version": version, "head": record.get("head"), "holds": not refused,
            "refused": [*refused]}


def gate(resolved: reader.Config, root: str, version: str,
         items: list[str] | None = None) -> list[str] | None:
    """Why a release of `version` is refused at the tree now; None where § 56 states nothing."""
    if stated(resolved) is None:
        return None
    return reader.as_texts(read(resolved, root, version, items).get("refused"))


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


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    for name in ("run", "read", "path"):
        command = sub.add_parser(name)
        command.add_argument("--version", required=True)
        command.add_argument("--root", default=None, help="the tree whose head is released")
        if name in ("run", "read"):
            command.add_argument("--item", action="append", default=None)
        if name == "run":
            command.add_argument("--against-target", default=None)
            command.add_argument("--timeout", type=float, default=None)
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        return self_test()
    chosen = _arg(args, "operation")
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    version = _arg(args, "version") or ""
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        root = os.path.abspath(_arg(args, "root") or resolved.code_root)
        if chosen == "path":
            at: reader.Block = {"version": version, "path": path_for(resolved, root, version)}
            print(json.dumps(at))
            return 0
        if stated(resolved) is None:
            unstated: reader.Block = {"version": version, "stated": False,
                                      "why": f"no `test_tiers.at_release` is stated, so a release "
                                             f"runs nothing at its head ({CITATION})"}
            print(json.dumps(unstated, indent=2))
            return NOT_STATED
        if chosen == "run":
            timeout: object = getattr(args, "timeout", None)
            answer = run(resolved, root, version, _args(args, "item"),
                         _arg(args, "against_target"),
                         timeout if isinstance(timeout, float) else None)
        else:
            given: object = getattr(args, "item", None)
            answer = read(resolved, root, version,
                          _args(args, "item") if isinstance(given, list) else None)
        print(json.dumps(answer, indent=2, ensure_ascii=False))
        return 0 if answer.get("holds") is True else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (Unreadable, ledger.Unreadable) as error:
        print(str(error), file=sys.stderr)
        return 2
    except ReleaseRunError as error:
        refusal: reader.Block = {"holds": False, "refused": str(error)}
        print(json.dumps(refusal, indent=2, ensure_ascii=False))
        return 1


# --- the suite --------------------------------------------------------------


def _a_project(where: str, code_root: str, store: str, at_release: str) -> str:
    """A skills root stating a unit suite with a command, named tests, and `at_release`."""
    project = ties._a_project(where, code_root, store, register_carried=False,  # noqa: SLF001
                              e2e_needs="dependency", name="release")
    config_path = os.path.join(project, ".claude", "mjolnir.yaml")
    with open(config_path, encoding="utf-8") as handle:
        text = handle.read()
    text = text.replace("test_tiers:\n  carrier: list\n",
                        f"test_tiers:\n  carrier: list\n{at_release}", 1)
    text = ties._drop_block(text, "release")  # noqa: SLF001 -- the suite's own text helper
    text += ("release:\n  carrier: list\n  publishes_packages: false\n"
             "  changelog_ci_owned: false\n  files:\n    - path: VERSION\n      kind: regex\n"
             "      pattern: '(?P<version>\\d+\\.\\d+\\.\\d+)'\n"
             "      replace: '{version}'\n")
    with open(config_path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return project


def self_test() -> int:
    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused_with(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except ReleaseRunError as error:
            return fragment in str(error), str(error)
        return False, f"not refused: {answer!r}"

    print(f"Holding the runs a release takes at its head ({CITATION}):")
    with tempfile.TemporaryDirectory() as scratch:
        root = ties._a_repository(scratch)  # noqa: SLF001 -- § 55's own scratch repository
        store = os.path.join(scratch, "store")
        resolved = reader.load(_a_project(
            scratch, root, store, "  at_release:\n    smoke: unit\n    item_tests: true\n"))

        # An item naming a passing test, one naming a failing test, one keeping no ledger.
        for item, test in (("21", "tests/test_core.py::test_value"),
                           ("22", "tests/test_core.py::test_broken")):
            item_ledger = ledger.init(ledger.path_for(resolved, root, item), item, ["it works"])
            ties.tie(ties.path_for(resolved, root, item), resolved, root, item, item_ledger,
                     "c1", [test], None)
        record = run(resolved, root, "1.0.0", ["21", "23"], None, None)
        smoke = reader.as_blocks(record.get("smoke"))
        check_that("the smoke tier's suite is launched whole at the head, its count kept",
                   len(smoke) == 1 and smoke[0].get("state") == PASSING
                   and smoke[0].get("head") == ledger.head(root)
                   and type(smoke[0].get("executed")) is int, repr(smoke))
        check_that("a carried item's named tests are run and pass",
                   reader.as_blocks(record.get("items"))[0].get("state") == PASSING,
                   repr(record.get("items")))
        check_that("an item keeping no ledger names no tests and refuses nothing",
                   record.get("holds") is True, repr(record.get("refused")))
        check_that("and the record holds at this head",
                   gate(resolved, root, "1.0.0", ["21", "23"]) == [],
                   repr(gate(resolved, root, "1.0.0", ["21", "23"])))
        check_that("a batch the runs were not taken for is refused, naming both",
                   any("taken for items" in one
                       for one in gate(resolved, root, "1.0.0", ["21", "22", "23"]) or []))
        check_that("and a batch not handed over at all is refused",
                   any("not handed over" in one for one in gate(resolved, root, "1.0.0") or []))
        import release  # noqa: E402 -- the cut's own plan, which reads this gate

        planned = release.plan(resolved, "1.0.0", ["21", "23"])
        check_that("the release's plan holds over runs that hold at this head",
                   planned is not None and planned["holds"] is True,
                   repr(planned and planned["report"]))
        planned = release.plan(resolved, "4.0.0", [])
        check_that("and refuses a version whose runs were never taken, before anything is written",
                   planned is not None and planned["holds"] is False
                   and any("§ 56" in one for one in planned["report"]),
                   repr(planned and planned["report"]))

        record = run(resolved, root, "1.0.1", ["21", "22"], None, None)
        refused = reader.as_texts(record.get("refused"))
        check_that("a carried item's failing test refuses the release, naming the item and test",
                   record.get("holds") is False
                   and any("item 22" in one and "test_broken" in one for one in refused),
                   repr(refused))
        check_that("and the gate reads the refusal",
                   bool(gate(resolved, root, "1.0.1", ["21", "22"])))

        # A grouping's own value is a version a record is kept under, spaces and all.
        record = run(resolved, root, "October 2026", ["21"], None, None)
        check_that("a grouping value with a space is a version runs are kept and read under",
                   record.get("holds") is True
                   and gate(resolved, root, "October 2026", ["21"]) == [],
                   repr(gate(resolved, root, "October 2026", ["21"])))

        # The version bump is the one move the record stands across.
        bumped = release.apply(resolved, "1.0.0", ["21", "23"])
        ties._git(root, "commit", "-qam", "release 1.0.0")  # noqa: SLF001
        check_that("runs taken before the version bump stand at the bumped head",
                   bumped is not None and bumped["holds"] is True
                   and gate(resolved, root, "1.0.0", ["21", "23"]) == [],
                   repr(gate(resolved, root, "1.0.0", ["21", "23"])))

        ties.tie(ties.path_for(resolved, root, "21"), resolved, root, "21",
                 ledger.load(ledger.path_for(resolved, root, "21"), "21"), "c1",
                 ["tests/test_core.py::test_empty"], None)
        record = run(resolved, root, "1.0.2", ["21"], None, None)
        check_that("a named test whose run executed nothing reads as not passing",
                   record.get("holds") is False
                   and any("test_empty" in one for one in reader.as_texts(record.get("refused"))),
                   repr(record.get("refused")))

        check_that("a version with no runs kept is refused by the gate",
                   bool(gate(resolved, root, "9.9.9", [])))
        ties._write(root, "app/core.py", "VALUE = 7\n")  # noqa: SLF001
        ties._git(root, "commit", "-qam", "the head moves")  # noqa: SLF001
        stale = gate(resolved, root, "1.0.0", ["21", "23"]) or []
        check_that("runs taken at another head, past more than the bump, refuse the release",
                   any("earlier head" in one for one in stale), repr(stale))
        ties._write(root, "app/core.py", "VALUE = 8\n")  # noqa: SLF001
        ok, detail = refused_with(lambda: run(resolved, root, "1.0.3", [], None, None),
                                  "changes beyond its head")
        check_that("a tree carrying changes is not the head being released", ok, detail)
        ties._git(root, "checkout", "-q", "--", "app/core.py")  # noqa: SLF001

        # The smoke tier whose suite cannot run, and whose need is unestablished.
        broken = reader.load(_a_project(
            os.path.join(scratch, "b"), root, store,
            "  at_release:\n    smoke: integration\n"))
        record = run(broken, root, "2.0.0", [], None, None)
        check_that("a smoke suite run with a need established is launched",
                   reader.as_blocks(record.get("smoke"))[0].get("ran") is True,
                   repr(record.get("smoke")))
        path = path_for(broken, root, "2.0.0")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text.replace('"holds": true', '"holds": false', 1))
        try:
            read(broken, root, "2.0.0")
            edited = False
        except Unreadable:
            edited = True
        check_that("a record whose verdict disagrees with its own runs is unreadable", edited)

        unmet = _a_project(os.path.join(scratch, "u"), root, store,
                           "  at_release:\n    smoke: integration\n")
        unmet_config = os.path.join(unmet, ".claude", "mjolnir.yaml")
        with open(unmet_config, encoding="utf-8") as handle:
            text = handle.read()
        with open(unmet_config, "w", encoding="utf-8") as handle:
            handle.write(text.replace('dependency: "true"', 'dependency: "false"', 1))
        record = run(reader.load(unmet), root, "3.0.0", [], None, None)
        refused = reader.as_texts(record.get("refused"))
        check_that("a smoke suite whose need is unestablished is not run, and refuses the release",
                   record.get("holds") is False
                   and any("unestablished" in one and "sh named.sh e2e" in one for one in refused),
                   repr(refused))

        # A release launches its end-to-end tests itself, on a target that contains its head.
        later = os.path.join(scratch, "later")
        driven = reader.load(ties._with_a_target(ties._a_project(  # noqa: SLF001
            os.path.join(scratch, "d"), root, store, register_carried=False, e2e_needs=""),
            f"cat {later}", "  at_release:\n    smoke: end_to_end\n    item_tests: true\n"))
        ties._git(root, "commit", "-q", "--allow-empty", "-m", "past the head")  # noqa: SLF001
        with open(later, "w", encoding="utf-8") as handle:
            handle.write(ledger.head(root) + "\n")
        ties._git(root, "reset", "-q", "--hard", "HEAD~1")  # noqa: SLF001
        driven_ledger = ledger.init(ledger.path_for(driven, root, "31"), "31", ["it signs in"])
        ties.tie(ties.path_for(driven, root, "31"), driven, root, "31", driven_ledger, "c1",
                 ["e2e/test_flow.py::test_sign_in"], None)
        record = run(driven, root, "5.0.0", ["31"], None, None)
        check_that("a release launches its end-to-end tests, on a target serving a later commit "
                   "that contains its head",
                   record.get("holds") is True
                   and reader.as_blocks(record.get("smoke"))[0].get("ran") is True
                   and reader.as_blocks(reader.as_blocks(record.get("items"))[0].get("suites"))[0]
                   .get("ran") is True, repr(record))

        # Nothing stated is a release as before.
        bare = reader.load(ties._a_project(os.path.join(scratch, "c"), root, store,  # noqa: SLF001
                                           register_carried=False, e2e_needs=""))
        check_that("a project stating nothing gates nothing", gate(bare, root, "1.0.0") is None)
        ok, detail = refused_with(lambda: run(bare, root, "1.0.0", [], None, None),
                                  "states no")
        check_that("and runs nothing", ok, detail)

    print()
    if failures:
        print(f"{failures} assertion(s) did not hold.")
        return 1
    print("Every assertion held.")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
