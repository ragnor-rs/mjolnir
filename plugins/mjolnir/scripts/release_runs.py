#!/usr/bin/env python3
"""Run the project's full test suite at the head being released, and refuse a release without it.

The rule is `plugins/mjolnir/config/schema.md § 56`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module launches what the project states and judges only counts and
exits.** The full suite is `test_tiers.at_release.full_suite`, taken suite by
suite in `release_suites.py`: the smoke tier first, then every other suite that
costs nothing, then the paid ones on one answer from the person. Each carried
item's named tests (§ 55) are run beside them, to say which item a failing test
belongs to. Every result is kept with the commit it is of, in § 11's store, and
a release is refused while any suite failed, did not run, executed nothing, or
could not be established.

Usage:
    release_runs.py [--skills-root S] run --version V [--item N]... [--root R]
                                [--against-target T] [--timeout S]
                                [--spends SUITE]... [--go TEXT] [--refused]
                                                 take every run at R's head and keep them
    release_runs.py [--skills-root S] read --version V [--item N]... [--root R] [--at COMMIT]
                                                 whether the kept runs hold at R's head, or at COMMIT
    release_runs.py [--skills-root S] path --version V [--root R]
    release_runs.py --self-test

Exit status: 0 the runs hold, or the project states it has no tests, 1 refused:
a suite did not pass, no record holds, or the project states neither its full
suite nor that it has no tests, 2 the configuration, the tree or a record could
not be read, 3 (`run` and `read`) the project cuts no release and states no
`test_tiers.at_release`, so nothing is owed, 5 (`run`) the person is asked, the
question printed under `question`. Only on 0 and 3 does a release go on.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader
import ledger  # noqa: E402 -- § 44's binding and store, never a second
import performance  # noqa: E402
import qa  # noqa: E402 -- § 16's counts and what a passing run is
import release_suites  # noqa: E402
import scenarios  # noqa: E402
import ties  # noqa: E402 -- § 55's ties and their run, never a second

CITATION = "§ 56"
FORMAT = 2
SUBDIR = "releases"
NOT_STATED = 3
ASKED = 5
UNSTATED = (f"`{reader.AT_RELEASE}` states neither this project's full test suite nor that it has "
            f"no tests, and no release is cut without one of the two ({CITATION}). State "
            f"`{reader.FULL_SUITE}`, the list of every suite, or `{reader.NO_TESTS}`, the reason "
            "there are none")
PASSING, FAILING = qa.PASSING, qa.FAILING
CLEAN = ledger.CLEAN_WORKTREE


class ReleaseRunError(Exception):
    """A request § 56 refuses."""


class Unreadable(Exception):
    """The configuration, the tree or a record could not be read."""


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


def _item(resolved: reader.Config, root: str, item: str, against_target: str | None,
          timeout: float | None, suites: list[reader.Block]) -> reader.Block:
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
    outcomes = [_by_the_suite(one, suites) for one in reader.as_blocks(answer.get("suites"))]
    return {"item": item, "tests": [*named], "suites": [*outcomes],
            "state": PASSING if all(one.get("state") == PASSING for one in outcomes) else FAILING}


def _by_the_suite(outcome: reader.Block, suites: list[reader.Block]) -> reader.Block:
    if outcome.get("ran") is True:
        return outcome
    whole = [one for one in suites if one.get("suite") == outcome.get("suite")
             and one.get("suite") is not None]
    if whole and all(one.get("state") == release_suites.PASSED for one in whole):
        return {**{key: value for key, value in outcome.items() if key != "why"},
                "state": PASSING, "read_from": "the release's own run of the whole suite"}
    if whole:
        return {**outcome, "why": "the whole suite that holds them did not pass"}
    return outcome


def _named(record: reader.Block) -> list[str]:
    return [f"`{reader.as_text(one.get('name'))}`" for one in reader.as_blocks(record.get("suites"))]


def refusals(record: reader.Block) -> list[str]:
    """Every run that did not pass, naming the suite or the item and each test."""
    out: list[str] = []
    for one in reader.as_blocks(record.get("suites")):
        state = reader.as_text(one.get("state"))
        if state == release_suites.PASSED and one.get("head") == record.get("head"):
            continue
        said = (f"passed at another commit, {reader.as_text(one.get('head'))[:12]}"
                if state == release_suites.PASSED else state.replace("_", " "))
        out.append(f"suite `{reader.as_text(one.get('name'))}` {said}: "
                   f"{reader.as_text(one.get('why')) or 'its result is of other code'}"
                   f"{_remedy(one)}")
    for one in reader.as_blocks(record.get("items")):
        if one.get("state") == PASSING:
            continue
        item = reader.as_text(one.get("item"))
        outcomes = reader.as_blocks(one.get("suites"))
        if not outcomes:
            out.append(f"item {item}: {reader.as_text(one.get('why'))}; its tests "
                       f"{', '.join(reader.as_texts(one.get('tests'))) or 'none read'}")
        for outcome in outcomes:
            if outcome.get("state") == PASSING:
                continue
            why = reader.as_text(outcome.get("why")) or (
                f"exited {outcome.get('status')} having executed {outcome.get('executed')}")
            out.append(f"item {item}: {why}; its tests "
                       f"{', '.join(reader.as_texts(outcome.get('tests')))}")
    if not reader.as_blocks(record.get("suites")):
        elsewhere = ", ".join(f"`{one}`" for one in reader.as_texts(record.get("elsewhere")))
        out.append(f"no suite of `{reader.FULL_SUITE}` runs in this code root; the list names "
                   f"{elsewhere or 'none'}, of another one. List a suite of this root")
    return out


def _remedy(one: reader.Block) -> str:
    state, here = one.get("state"), one.get("taken_on") == release_suites.HERE_TAKEN
    if state in (release_suites.FAILED, release_suites.NOTHING):
        return (". Fix it in a new commit and take the runs again there"
                + (": this result is kept for this commit and not taken twice" if here else ""))
    if state == release_suites.UNESTABLISHED:
        return ". Take the runs again once it can be read"
    return ""


def says(record: reader.Block) -> str:
    head = reader.as_text(record.get("head"))[:12]
    refused = refusals(record)
    if refused and not refusals({**record, "items": []}):
        return (f"The full test suite passed at {head}, and a test a carried item names did not, "
                "so nothing is released.")
    if refused:
        return f"The full test suite did not pass at {head}, so nothing is released."
    elsewhere = [f"`{one}`" for one in reader.as_texts(record.get("elsewhere"))]
    return (f"The full test suite passed at {head}: {', '.join(_named(record))}."
            + (f" Not run here, being of another code root: {', '.join(elsewhere)}."
               if elsewhere else ""))


def _no_tests(version: str, why: str) -> reader.Block:
    return {"version": version, "holds": True, "refused": [], "no_tests": why,
            "says": f"This project has no tests: {why}"}


def _write(path: str, record: reader.Block) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scratch = f"{path}.tmp"
    with open(scratch, "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(scratch, path)


def _loaded(path: str, version: str) -> reader.Block | None:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise Unreadable(f"the record at {path} could not be read: {error}") from error
    record = reader.as_block(reader.as_value(loaded))
    if record.get("version") != version:
        raise Unreadable(f"the record at {path} is {record.get('version')!r}'s, read as "
                         f"{version!r}'s ({CITATION}).")
    return record


def run(resolved: reader.Config, root: str, version: str, items: list[str],
        against_target: str | None, timeout: float | None,
        host: performance.HostRead | None = None, asked: release_suites.Asked | None = None,
        go: str | None = None, clock: scenarios.Clock | None = None) -> reader.Block:
    """Every run § 56 owes the release, taken at the tree's head and kept."""
    owed = resolved.release_suites()
    if owed["stated"] is not True:
        raise ReleaseRunError(f"{UNSTATED}.")
    if isinstance(owed["no_tests"], str):
        return _no_tests(version, owed["no_tests"])
    config = ledger.config_digest(resolved)
    before = ledger.binding(root, config)
    if before.get("worktree") != CLEAN:
        raise ReleaseRunError(f"the tree carries changes beyond its head, so a run here is not of "
                              f"the head being released ({CITATION}).")
    head = reader.as_text(before.get("head"))
    path = path_for(resolved, root, version)
    earlier = _loaded(path, version) or {}
    standing = reader.as_blocks(earlier.get("suites")) if earlier.get("format") == FORMAT else []
    record: reader.Block = {"format": FORMAT, "version": version, **before,
                            "elsewhere": owed["elsewhere"], "suites": [], "items": []}

    def keep(results: list[reader.Block]) -> None:
        shown = [*results, *(one for one in standing
                             if not any(release_suites.same(one, fresh) for fresh in results))]
        _write(path, {**record, "suites": [*shown], "holds": False, "unfinished": True,
                      "refused": ["the runs were not finished; take them again"]})

    given = asked or release_suites.Asked()
    this = scenarios.Pass(resolved, root, "", None, host or performance._through_the_port("."),
                          scenarios.Asked(go=go, timeout=timeout or scenarios.SECONDS),
                          clock or scenarios.Clock())
    results, question = release_suites.take(
        release_suites.Taking(this, head, given, standing), reader.as_blocks(owed["suites"]), keep)
    record["suites"] = [*results]
    if resolved.get(f"{reader.AT_RELEASE}.item_tests") is True and question is None:
        record["items"] = [_item(resolved, root, item, against_target, timeout, results)
                           for item in items]
    after = ledger.binding(root, config)
    moved = ledger.stale_by(before, after)
    if moved:
        os.remove(path)
        raise ReleaseRunError(f"the tree's {', '.join(moved)} moved while the runs were taken, so "
                              f"they are of no head; nothing was kept ({CITATION}).")
    refused = refusals(record)
    record["refused"] = [*refused]
    record["holds"] = not refused
    record["says"] = says(record)
    record["taken"] = ledger._now()  # noqa: SLF001 -- the ledger's own clock format
    _write(path, record)
    return record if question is None else {**record, "question": question}


def _only_the_bump(resolved: reader.Config, root: str, since: str, until: str = "HEAD") -> bool:
    """Whether `until` is `since` with nothing but `release.files` written after it."""
    if subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", since, until],
                      capture_output=True, check=False).returncode != 0:
        return False
    diff = subprocess.run(["git", "-C", root, "diff", "--name-only", since, until],
                          capture_output=True, text=True, check=False)
    if diff.returncode != 0:
        return False
    release = resolved.release() or {}
    allowed = {reader.as_text(entry.get("path")) for entry in reader.as_blocks(release.get("files"))}
    touched = {line for line in diff.stdout.splitlines() if line}
    return bool(allowed) and touched <= allowed


def read(resolved: reader.Config, root: str, version: str,
         items: list[str] | None = None, at: str | None = None) -> reader.Block:
    """Whether the version's kept runs hold at the tree's state now, for the batch `items`.

    ⛔ Where `item_tests` is true the batch is held to the record: runs taken for
    fewer items, or for another batch, are not the release's runs. A batch not
    handed over at all is refused for the same reason.
    """
    owed = resolved.release_suites()
    if owed["stated"] is not True:
        return {"version": version, "holds": False, "refused": [UNSTATED]}
    if isinstance(owed["no_tests"], str):
        return _no_tests(version, owed["no_tests"])
    path = path_for(resolved, root, version)
    record = _loaded(path, version)
    take = "`release_runs.py run` takes them"
    if record is None:
        return {"version": version, "holds": False,
                "refused": [f"no runs are kept for {version}; {take} ({CITATION})"]}
    if record.get("format") != FORMAT or record.get("unfinished") is True:
        return {"version": version, "holds": False, "refused": [
            f"the runs kept for {version} were "
            + ("not finished" if record.get("format") == FORMAT
               else "taken before a release ran its full suite")
            + f"; {take} again ({CITATION})"]}
    now = ledger.binding(root, ledger.config_digest(resolved))
    if at is not None:
        now = {**now, "head": _commit(root, at), "worktree": CLEAN}
    moved = ledger.stale_by(record, now)
    if moved == ["head"] and _only_the_bump(resolved, root, reader.as_text(record.get("head")),
                                            reader.as_text(now.get("head"))):
        moved = []
    refused = refusals(record)
    if refused != reader.as_texts(record.get("refused")) or record.get("holds") is not (not refused):
        raise Unreadable(f"the record at {path} says something its own runs do not ({CITATION}).")
    if resolved.get(f"{reader.AT_RELEASE}.item_tests") is True:
        taken = sorted(reader.as_text(one.get("item"))
                       for one in reader.as_blocks(record.get("items")))
        if items is None:
            refused = ["the batch this release carries was not handed over, so whether the runs "
                       "cover it cannot be read"] + refused
        elif sorted(set(items)) != sorted(set(taken)):
            refused = [f"the runs were taken for items {taken or 'none'} and the release carries "
                       f"{sorted(set(items)) or 'none'}"] + refused
    if moved:
        refused = [f"{', '.join(_named(record))} ran at an earlier {', '.join(moved)} "
                   f"({reader.as_text(record.get('head'))[:12]}), so none is of the head being "
                   f"released; {take} again"] + refused
    return {"version": version, "head": record.get("head"), "holds": not refused,
            "refused": [*refused],
            "says": says(record) if not refused else "The full test suite has not passed at the "
            "commit being released, so nothing is released."}


def _commit(root: str, named: str) -> str:
    found = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "--quiet",
                            f"{named}^{{commit}}"], capture_output=True, text=True, check=False)
    if found.returncode != 0:
        raise Unreadable(f"`{named}` is no commit this clone holds; fetch it and read again "
                         f"({CITATION}).")
    return found.stdout.strip()


def gate(resolved: reader.Config, root: str, version: str,
         items: list[str] | None = None) -> list[str] | None:
    """Why a release of `version` is refused at the tree now; None where nothing is owed."""
    if resolved.release_suites()["owed"] is not True:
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


def main(argv: list[str], host: performance.HostRead | None = None,
         clock: scenarios.Clock | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0],
                                     allow_abbrev=False)
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    for name in ("run", "read", "path"):
        command = sub.add_parser(name, allow_abbrev=False)
        command.add_argument("--skills-root", default=argparse.SUPPRESS)
        command.add_argument("--version", required=True)
        command.add_argument("--root", default=None, help="the tree whose head is released")
        if name in ("run", "read"):
            command.add_argument("--item", action="append", default=None)
        if name == "read":
            command.add_argument("--at", default=None,
                                 help="the commit to read at, where it is not the tree's head")
        if name == "run":
            command.add_argument("--against-target", default=None)
            command.add_argument("--timeout", type=float, default=None)
            command.add_argument("--spends", action="append", default=None, metavar="SUITE",
                                 help="a paid suite the person agreed to, once for each")
            command.add_argument("--go", default=None,
                                 help="the person's go for a workflow started by hand")
            command.add_argument("--refused", action="store_true",
                                 help="the person declined what the last run asked")
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        import _release_runs_suite  # noqa: PLC0415

        return _release_runs_suite.self_test()
    chosen = _arg(args, "operation")
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    version = _arg(args, "version") or ""
    try:
        skills_root = _arg(args, "skills_root") or "."
        resolved = reader.load(skills_root).standing_in(_arg(args, "root"))
        root = os.path.abspath(_arg(args, "root") or resolved.code_root)
        if chosen == "path":
            at: reader.Block = {"version": version, "path": path_for(resolved, root, version)}
            print(json.dumps(at))
            return 0
        if resolved.release_suites()["owed"] is not True:
            unowed: reader.Block = {"version": version, "stated": False,
                                    "why": f"this project cuts no release and states no "
                                           f"`{reader.AT_RELEASE}`, so nothing is owed "
                                           f"({CITATION})"}
            print(json.dumps(unowed, indent=2))
            return NOT_STATED
        if chosen == "run":
            timeout: object = getattr(args, "timeout", None)
            declined: object = getattr(args, "refused", False)
            answer = run(resolved, root, version, _args(args, "item"),
                         _arg(args, "against_target"),
                         timeout if isinstance(timeout, float) else None,
                         host or performance._through_the_port(skills_root),
                         release_suites.Asked(tuple(_args(args, "spends")),
                                              declined is True),
                         _arg(args, "go"), clock)
        else:
            given: object = getattr(args, "item", None)
            answer = read(resolved, root, version,
                          _args(args, "item") if isinstance(given, list) else None,
                          _arg(args, "at"))
        print(json.dumps(answer, indent=2, ensure_ascii=False))
        return ASKED if "question" in answer else 0 if answer.get("holds") is True else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (Unreadable, ledger.Unreadable, ledger.LedgerError, scenarios.Unread) as error:
        print(str(error), file=sys.stderr)
        return 2
    except ReleaseRunError as error:
        refusal: reader.Block = {"holds": False, "refused": str(error)}
        print(json.dumps(refusal, indent=2, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
