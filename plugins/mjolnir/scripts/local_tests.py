#!/usr/bin/env python3
"""Run the tests a change affects on the session's own machine, and keep what they showed.

Usage:
    local_tests.py [--skills-root S] plan [--root R]
                                                 what each suite would run, running nothing
    local_tests.py [--skills-root S] run [--root R] [--timeout SECONDS]
                                                 run every covered suite and keep the record
    local_tests.py [--skills-root S] read [--root R]
                                                 whether the kept record holds for R now
    local_tests.py [--skills-root S] path [--root R]
                                                 where the branch's record is kept
    local_tests.py --self-test

Exit status: 0 every covered suite passed or affects no test (for `plan` and `path`: the
answer was produced), 1 a suite failed or executed nothing, the tree moved under the run,
or no kept record holds, 2 the configuration, the tree or a record could not be read,
3 nothing failed, and a suite is not established, its count is unread, it has no way to
run locally, or no suite is covered at all, 4 the branch conflicts with its base, so the run
was ended or not begun and keeps no record.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from typing import TYPE_CHECKING, Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _base_conflict as base_conflict  # noqa: E402 -- § 2's one reading of the base
import _git_refs as git_refs  # noqa: E402 -- § 10's one derivation of the change a tree is pushed as
import _undisturbed as undisturbed  # noqa: E402
import config as reader  # noqa: E402 -- the one reader
import executed  # noqa: E402 -- § 16's grammar of a count
import _record_store as record_store  # noqa: E402 -- § 44's binding and store, never a second
import local_checks  # noqa: E402 -- § 18's pass, whose launch rules this one shares
import _selection as selecting  # noqa: E402 -- how far the change reaches, as § 18 reads it
import needs  # noqa: E402 -- § 31's establishment, never a second
import _test_results as test_results  # noqa: E402 -- § 16's counts and what a passing run is
import ties  # noqa: E402 -- § 19's one matcher, as the ties carrier reads it

if TYPE_CHECKING:
    from _planted_bases import Check

CITATION = "§ 31"
FORMAT = 1
SUBDIR = "tests"
REMOTE = "origin"
BASE_VARIABLE = "MJOLNIR_BASE"
FILES_VARIABLE = "MJOLNIR_CHANGED_FILES"
RADIUS_VARIABLE = "MJOLNIR_RADIUS"

PASSING = "passing"
FAILING = "failing"
EXECUTED_NOTHING = "executed nothing"
AFFECTS_NO_TEST = "affects no test"
COUNT_UNREAD = "count unread"
NO_WAY = "no way to run locally"
NOT_ESTABLISHED = "not established"
NOT_COVERED = "not covered"
BEFORE_PUSH = "run before the push"

RANKED = (FAILING, EXECUTED_NOTHING, NOT_ESTABLISHED, NO_WAY, COUNT_UNREAD, PASSING,
          AFFECTS_NO_TEST)
FAILS = (FAILING, EXECUTED_NOTHING)
UNANSWERED = (NOT_ESTABLISHED, NO_WAY, COUNT_UNREAD)

UNFINISHED = 124


class LocalTestError(Exception):
    pass


class Unreadable(Exception):
    pass


def branch_of(root: str) -> str:
    named = git_refs.git(root, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    branch = named.stdout.strip() if named.returncode == 0 else ""
    if not branch or branch == "HEAD":
        raise Unreadable(f"{root} is on no branch, so its tests belong to no change ({CITATION}).")
    return branch


def path_for(resolved: reader.Config, root: str, branch: str) -> str:
    readable = re.sub(r"[^A-Za-z0-9._+-]", "_", branch)[:40]
    name = f"{readable}-{hashlib.sha256(branch.encode('utf-8')).hexdigest()[:12]}"
    return os.path.join(record_store.record_store(resolved, root), SUBDIR,
                        record_store.repository_key(root), f"{name}.json")


def _launch(command: str, at: str, told: dict[str, str],
            timeout: float | None) -> tuple[int, str]:
    with local_checks.ended_by_a_signal():
        return _launch_held(command, at, told, timeout)


def _launch_held(command: str, at: str, told: dict[str, str],
                 timeout: float | None) -> tuple[int, str]:
    with tempfile.TemporaryFile() as printed:
        started: subprocess.Popen[bytes] | None = None
        try:
            with undisturbed.undisturbed():
                started = subprocess.Popen(
                    command, shell=True, cwd=at, stdin=subprocess.DEVNULL, stdout=printed,
                    stderr=subprocess.STDOUT, start_new_session=True,
                    env={**local_checks.environment(), **told})
            status = started.wait(timeout=timeout)
            unfinished = ""
        except BaseException as error:
            if started is None:
                if isinstance(error, OSError):
                    return UNFINISHED, f"it could not be started: {error}"
                raise
            try:
                os.killpg(started.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            started.wait()
            if not isinstance(error, subprocess.TimeoutExpired):
                raise
            status, unfinished = UNFINISHED, f"\nit did not finish in {timeout} seconds"
        printed.seek(0)
        return status, printed.read().decode("utf-8", "replace") + unfinished


def reading_of(status: int, count: int | None, skipped: list[reader.Value], said_none: bool,
               basis: str) -> str:
    if status != 0:
        return FAILING
    if test_results.passes(status, count, skipped):
        return PASSING
    if said_none and basis == reader.LOCAL_AFFECTED and not count:
        return AFFECTS_NO_TEST
    return EXECUTED_NOTHING if count == 0 else COUNT_UNREAD


def says_none(output: str, count: int | None) -> bool:
    lines = [line.strip() for line in output.splitlines()]
    counted = any(executed.EXECUTED_LINE.match(line) for line in lines)
    return AFFECTS_NO_TEST in lines and (count == 0 or not counted)


def _unrun(resolved: reader.Config, one: reader.Block, suite: reader.Block,
           head: str) -> tuple[str, str]:
    if suite.get("started") == "asked":
        return "", ("the suite is opt-in (`started: asked`), and a command run here is one § 19's "
                    "guard never sees")
    if one.get("invoke"):
        return "", "its command root is reached through a form, which this carrier does not run"
    try:
        root = one.get(reader.COMMAND_ROOT_REF)
        where = resolved.command(reader.as_text(one.get("command")),
                                 root if isinstance(root, str) else None)
    except reader.ConfigError as error:
        return "", f"its command root could not be resolved: {error}"
    spends = ties._spends(resolved, reader.as_text(one.get("runs")))  # noqa: SLF001 -- § 19's one matcher
    if spends is not None:
        return "", spends
    if reader.as_list(suite.get("needs")):
        tier = reader.as_text(suite.get("tier"))
        answer = needs.establish(resolved, tier, head)
        place = [index for index, entry in
                 enumerate(reader.as_blocks(resolved.get("test_tiers.tiers")))
                 if entry.get("tier") == tier].index(int(str(suite.get("suite"))))
        held = answer["suites"][place]
        if not held["established"]:
            return "", "a need is unestablished: " + "; ".join(held["report"])
    return reader.as_text(where.get("runs_at")), ""


class Prepared:
    def __init__(self, resolved: reader.Config, root: str) -> None:
        self.config = resolved
        self.root = root
        self.taken: tuple[dict[str, str], str | None] | None = None

    def answer(self) -> tuple[dict[str, str], str | None]:
        if self.taken is None:
            self.taken = local_checks.prepare(self.config, self.root, self.root)
        return self.taken


def _suite(resolved: reader.Config, root: str, suite: reader.Block, head: str,
           told: dict[str, str], unread: str | None, timeout: float | None,
           prepared: Prepared) -> reader.Block:
    basis = reader.as_text(suite.get("basis"))
    out: reader.Block = {"suite": suite.get("suite"), "tier": suite.get("tier"), "basis": basis,
                         "says": suite.get("says"), "key": suite.get("key"), "runs": []}
    if basis == reader.LOCAL_NOT_COVERED:
        return {**out, "reading": NOT_COVERED}
    if basis == reader.LOCAL_BEFORE_PUSH:
        return {**out, "reading": BEFORE_PUSH}
    if basis == reader.LOCAL_NO_WAY:
        return {**out, "reading": NO_WAY}
    runs: list[reader.Value] = []
    for one in reader.as_blocks(suite.get("runs")):
        kept: reader.Block = {"command": one.get("runs"), "head": head}
        if basis == reader.LOCAL_AFFECTED and unread is not None:
            at, why = "", (f"the change could not be read, so the command has none to be told: "
                           f"{unread}. Fetch the base and run again")
        else:
            at, why = _unrun(resolved, one, suite, head)
        held: dict[str, str] = {}
        if not why:
            held, unprepared = prepared.answer()
            why = unprepared or ""
        if why:
            kept.update({"ran": False, "why": why, "reading": NOT_ESTABLISHED})
        else:
            within = os.path.normpath(os.path.join(root, os.path.relpath(
                os.path.realpath(at), os.path.realpath(record_store.top(resolved.code_root)))))
            status, output = _launch(reader.as_text(one.get("runs")), within,
                                     {**held, **told}, timeout)
            count, skipped = test_results.counts(output)
            said_none = says_none(output, count)
            kept.update({"ran": True, "status": status, "executed": count,
                         "skipped": [*skipped], "said_none": said_none,
                         "output": local_checks.tail(output),
                         "reading": reading_of(status, count, skipped, said_none, basis)})
        runs.append(kept)
    return {**out, "runs": runs, "reading": _together(runs)}


def _together(runs: list[reader.Value]) -> str:
    readings = {reader.as_text(one.get("reading")) for one in reader.as_blocks(runs)}
    return next((rank for rank in RANKED if rank in readings), NOT_ESTABLISHED)


def _said(suite: reader.Block) -> str:
    line = reader.as_text(suite.get("says"))
    for one in reader.as_blocks(suite.get("runs")):
        command, at = one.get("command"), reader.as_text(one.get("head"))[:12]
        if one.get("ran") is not True:
            line += f" `{command}` was not run, {NOT_ESTABLISHED}: {one.get('why')}."
            continue
        counted = one.get("executed")
        line += (f" `{command}` at {at}: {one.get('reading')}, exit {one.get('status')}, "
                 + (f"{counted} executed." if counted is not None else "no count printed."))
    return line


def status_of(record: reader.Block) -> int:
    readings = [reader.as_text(suite.get("reading"))
                for suite in reader.as_blocks(record.get("suites"))
                if suite.get("reading") not in (NOT_COVERED, BEFORE_PUSH)]
    if any(reading in FAILS for reading in readings):
        return 1
    if not readings or any(reading in UNANSWERED for reading in readings):
        return 3
    return 0


def plan(resolved: reader.Config) -> reader.Block:
    return resolved.local_tests()


def run(resolved: reader.Config, root: str, timeout: float | None = None) -> reader.Block:
    local = plan(resolved)
    branch = branch_of(root)
    config = record_store.config_digest(resolved)
    before = record_store.binding(root, config)
    head = reader.as_text(before.get("head"))
    _branch, base, paths, unread = git_refs.change_in(root, REMOTE)
    if unread is None and any("\n" in name or "\r" in name for name in paths):
        unread = "a changed path holds a line break, which a file of one path to a line cannot carry"
    suites: list[reader.Value] = []
    prepared = Prepared(resolved, root)
    with base_conflict.watching(base_conflict.of(resolved, root),
                                told=base_conflict.on_error) as disarm, \
            tempfile.TemporaryDirectory() as beside:
        told: dict[str, str] = {}
        if unread is None:
            listed = os.path.join(beside, "changed-files")
            with open(listed, "w", encoding="utf-8", errors="surrogateescape") as handle:
                handle.writelines(f"{name}\n" for name in paths)
            told = {BASE_VARIABLE: f"{REMOTE}/{base}", FILES_VARIABLE: listed}
            radius = (selecting.told(resolved, root, branch, base, f"{REMOTE}/{base}", head, paths)
                      if before.get("worktree") == record_store.CLEAN_WORKTREE else None)
            if radius is not None:
                told[RADIUS_VARIABLE] = radius
        for suite in reader.as_blocks(local.get("suites")):
            suites.append(_suite(resolved, root, suite, head, told, unread, timeout,
                                 prepared))
        disarm()
    after = record_store.binding(root, config)
    moved = record_store.stale_by(before, after)
    if moved:
        raise LocalTestError(f"the tree's {', '.join(moved)} moved while the tests ran, so what "
                             f"they showed is of no state of it; nothing was kept ({CITATION}).")
    record: reader.Block = {
        "format": FORMAT, "branch": branch, "base": f"{REMOTE}/{base}" if base else None,
        **before, "full_suite_locally": local.get("full_suite_locally"),
        "carried": local.get("carried"), "says": local.get("says"),
        "taken": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "suites": suites,
    }
    path = path_for(resolved, root, branch)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle_number, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(handle_number, "w", encoding="utf-8") as out:
        json.dump(record, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(scratch, path)
    return record


def report(record: reader.Block) -> list[str]:
    facet = record.get("says")
    lines = [facet] if isinstance(facet, str) and facet else []
    return lines + [_said(suite) for suite in reader.as_blocks(record.get("suites"))]


def _held_to_itself(record: reader.Block, path: str) -> None:
    for suite in reader.as_blocks(record.get("suites")):
        basis = reader.as_text(suite.get("basis"))
        runs = reader.as_blocks(suite.get("runs"))
        for one in runs:
            if one.get("ran") is not True:
                given = NOT_ESTABLISHED
            else:
                status, count = one.get("status"), one.get("executed")
                given = reading_of(
                    status if isinstance(status, int) else UNFINISHED,
                    count if isinstance(count, int) else None,
                    reader.as_list(one.get("skipped")), one.get("said_none") is True, basis)
            if one.get("reading") != given:
                raise Unreadable(f"the record at {path} reads a run as {one.get('reading')!r}, "
                                 f"and its own status and count give {given!r} ({CITATION}).")
        together = {reader.LOCAL_NOT_COVERED: NOT_COVERED,
                    reader.LOCAL_BEFORE_PUSH: BEFORE_PUSH,
                    reader.LOCAL_NO_WAY: NO_WAY}.get(basis, _together([*runs]))
        if suite.get("reading") != together:
            raise Unreadable(f"the record at {path} reads a suite as {suite.get('reading')!r}, "
                             f"and its runs give {together!r} ({CITATION}).")


def read(resolved: reader.Config, root: str) -> tuple[reader.Block, int]:
    return read_at(resolved, root, branch_of(root),
                   record_store.binding(root, record_store.config_digest(resolved)))


def read_at(resolved: reader.Config, root: str, branch: str,
            binding: reader.Block) -> tuple[reader.Block, int]:
    path = path_for(resolved, root, branch)
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError:
        return {"branch": branch, "holds": False, "moved": [],
                "reply": [f"No local run is kept for {branch}; `local_tests.py run` takes one "
                          f"({CITATION})."]}, 1
    except (OSError, ValueError) as error:
        raise Unreadable(f"the record at {path} could not be read: {error}") from error
    record = reader.as_block(reader.as_value(loaded))
    if record.get("format") != FORMAT or record.get("branch") != branch:
        raise Unreadable(f"the record at {path} is not {branch}'s in this format ({CITATION}).")
    _held_to_itself(record, path)
    moved = record_store.stale_by(record, binding)
    lines = report(record)
    if moved:
        lines = [f"The kept run was taken at another {', '.join(moved)} "
                 f"({reader.as_text(record.get('head'))[:12]}), so it says nothing about this "
                 "tree."] + lines
    status = 1 if moved else status_of(record)
    return {**record, "holds": status == 0, "moved": [*moved], "reply": [*lines]}, status


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _print(answer: reader.Block) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    for name in ("plan", "run", "read", "path"):
        command = sub.add_parser(name)
        command.add_argument("--root", default=None, help="the tree the change is in")
        if name == "run":
            command.add_argument("--timeout", type=float, default=None)
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        return self_test()
    chosen = _arg(args, "operation")
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    try:
        given = _arg(args, "root")
        resolved = reader.load(_arg(args, "skills_root") or ".").standing_in(given)
        if chosen == "plan":
            _print(plan(resolved))
            return 0
        root = record_store.top(os.path.abspath(given or resolved.code_root))
        if chosen == "path":
            branch = branch_of(root)
            _print({"branch": branch, "path": path_for(resolved, root, branch)})
            return 0
        if chosen == "read":
            answer, status = read(resolved, root)
            _print(answer)
            return status
        timeout: object = getattr(args, "timeout", None)
        record = run(resolved, root, timeout if isinstance(timeout, float) else None)
        _print({**record, "reply": [*report(record)]})
        return status_of(record)
    except base_conflict.Conflicts as error:
        _print({"holds": False, "conflicts": [*error.reading.files],
                "reply": [base_conflict.said(error.reading, "The run of the affected tests")]})
        return base_conflict.ENDED
    except LocalTestError as error:
        _print({"holds": False, "reply": [str(error)]})
        return 1
    except (reader.ConfigError, Unreadable, record_store.Unreadable, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2


AFFECTED = "sh affected.sh"
WHOLE = "sh whole.sh"
TELLS = ('printf "%s\\n" "$MJOLNIR_BASE" > "$SEEN"\n'
         'cat "$MJOLNIR_CHANGED_FILES" >> "$SEEN"\n')


def _a_change(where: str) -> str:
    import _planted_ledgers as plants  # noqa: PLC0415

    root = plants._a_repository(where)  # noqa: SLF001 -- § 55's own scratch repository
    plants._write(root, "affected.sh", "echo executed 2\n")  # noqa: SLF001
    plants._write(root, "whole.sh", "echo executed 9\n")  # noqa: SLF001
    plants._git(root, "add", "-A")  # noqa: SLF001
    plants._git(root, "commit", "-qm", "the runners")  # noqa: SLF001
    plants._git(root, "update-ref", "refs/remotes/origin/main", "HEAD")  # noqa: SLF001
    plants._git(root, "symbolic-ref", "refs/remotes/origin/HEAD",  # noqa: SLF001
                "refs/remotes/origin/main")
    return root


def _a_stated(where: str, root: str, tiers: str) -> reader.Config:
    import _planted_ledgers as plants  # noqa: PLC0415

    project = plants._a_project(where, root, os.path.join(where, "store"),  # noqa: SLF001
                                register_carried=False, e2e_needs="", name="local")
    path = os.path.join(project, ".claude", "mjolnir.yaml")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    for key in ("checks_local", "test_tiers"):
        text = plants._drop_block(text, key)  # noqa: SLF001
    text += f"\nchecks_local:\n  - command: \"{WHOLE}\"\n    proves: every case passes\n{tiers}"
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return reader.load(project)


def _preparing(where: str, root: str, tiers: str, command: str) -> reader.Config:
    path = os.path.join(_a_stated(where, root, tiers).skills_root, ".claude", "mjolnir.yaml")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text.replace("\nhost:\n", f"\nhost:\n  local_environment: \"{command}\"\n", 1))
    return reader.load(os.path.dirname(os.path.dirname(path)))


def _tiers(affected: str | None = AFFECTED, whole: bool = True, setting: bool = False,
           started: str = "automatic") -> str:
    return ("test_tiers:\n  carrier: list\n"
            + ("  full_suite_locally: true\n" if setting else "")
            + f"  tiers:\n    - tier: unit\n      needs: []\n      started: {started}\n"
              "      selects: every case under tests\n"
            + (f"      command: \"{WHOLE}\"\n" if whole else "")
            + (f"      affected:\n        command: \"{affected}\"\n" if affected else ""))


def _the_process_in(path: str) -> int | None:
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return int(handle.read())


def _is_gone(process: int) -> bool:
    waited = time.monotonic()
    while time.monotonic() - waited < 60:
        try:
            os.kill(process, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    os.kill(process, signal.SIGKILL)
    return False


def _conflict_cases(check_that: Check, scratch: str) -> None:
    import _planted_bases as planted  # noqa: PLC0415

    where = os.path.join(scratch, "in-conflict")
    os.makedirs(where)
    root = _a_change(where)
    published = os.path.join(where, "published.git")
    planted.git(where, "init", "-q", "--bare", "--initial-branch=main", published)
    planted.git(root, "remote", "add", REMOTE, published)
    planted.git(root, "push", "-q", REMOTE, "HEAD:main")
    planted.committed(root, "app/core.py", "MINE = 1\n")
    pid = os.path.join(where, "pid")
    resolved = _a_stated(where, root, _tiers(affected=f"sh {where}/lands.sh"))
    kept = path_for(resolved, root, branch_of(root))
    with planted.read_at_once():
        for name, ends in (("app/beside.py", False), ("app/core.py", True)):
            push = planted.ready_to_land(root, os.path.join(where, os.path.basename(name)), name,
                                         "THEIRS = 1\n")
            planted.written(where, "lands.sh", f"echo $$ > {pid}\n{push}\n"
                            f"sleep {60 if ends else 1}\necho executed 2\n")
            with contextlib.redirect_stdout(io.StringIO()) as printed:
                status = main(["--skills-root", resolved.skills_root, "run", "--root", root])
            loaded: reader.Value = json.loads(printed.getvalue())
            answer = reader.as_block(loaded)
            if not ends:
                check_that("a base that moved with no conflict ends no run",
                           status == 0 and os.path.exists(kept), repr(answer))
                os.remove(kept)
                continue
            check_that("a conflict ends the run with its own exit, naming the file",
                       status == base_conflict.ENDED and answer.get("conflicts") == [name],
                       repr(answer))
            check_that("and keeps no record and leaves no process",
                       not os.path.exists(kept) and not planted.is_running(pid))


def self_test() -> int:
    import _planted_ledgers as plants  # noqa: PLC0415

    failures = 0

    def check_that(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def stopped_by(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except (LocalTestError, Unreadable) as error:
            return fragment in str(error), str(error)
        return False, f"not refused: {answer!r}"

    def only(record: reader.Block) -> reader.Block:
        return reader.as_blocks(record.get("suites"))[0]

    print(f"Holding the tests a session runs on its own machine ({CITATION}):")
    with tempfile.TemporaryDirectory() as scratch:
        _conflict_cases(check_that, scratch)
        root = _a_change(scratch)

        def write(name: str, text: str) -> None:
            plants._write(root, name, text)  # noqa: SLF001

        def git(*args: str) -> None:
            plants._git(root, *args)  # noqa: SLF001

        def stated(name: str, tiers: str) -> reader.Config:
            return _a_stated(os.path.join(scratch, name), root, tiers)

        reaching = stated("reaching", _tiers())
        seen = os.path.join(scratch, "seen")
        os.environ["SEEN"] = seen

        write("affected.sh", TELLS + "echo executed 2\n")
        write("a file.txt", "new\n")
        git("mv", "app/core.py", "app/moved.py")
        git("rm", "-q", "tests/test_core.py")
        record = run(reaching, root)
        with open(seen, encoding="utf-8") as handle:
            told = handle.read().splitlines()
        check_that("the command is told the base", told[:1] == ["origin/main"], repr(told))
        check_that("and every touched path, one to a line: a space in it, both names of a rename "
                   "and a deleted one",
                   told[1:] == ["a file.txt", "affected.sh", "app/core.py", "app/moved.py",
                                "tests/test_core.py"], repr(told))
        suite = only(record)
        ran = reader.as_blocks(suite.get("runs"))
        check_that("an affected-tests command that executed a case passes, and is what ran",
                   suite.get("reading") == PASSING and status_of(record) == 0
                   and [one.get("command") for one in ran] == [AFFECTED], repr(suite))
        check_that("the record carries the command, its exit status, the commit and the count",
                   ran[0].get("status") == 0 and ran[0].get("executed") == 2
                   and ran[0].get("head") == record_store.head(root), repr(ran))
        answer, status = read(reaching, root)
        check_that("the kept record holds for the same tree",
                   answer.get("holds") is True and status == 0, repr(answer))

        for label, script, reading, exits in (
            ("exits non-zero", "echo executed 2\nexit 1\n", FAILING, 1),
            ("executes nothing and says nothing", "echo executed 0\n", EXECUTED_NOTHING, 1),
            ("says the change affects no test", "echo affects no test\n", AFFECTS_NO_TEST, 0),
            ("says so beside a count of zero", "echo executed 0\necho affects no test\n",
             AFFECTS_NO_TEST, 0),
            ("says so and fails", "echo affects no test\nexit 1\n", FAILING, 1),
            ("only carries those words in a longer line", "echo it affects no test here\n",
             COUNT_UNREAD, 3),
            ("prints no count", "echo done\n", COUNT_UNREAD, 3),
        ):
            write("affected.sh", script)
            record = run(reaching, root)
            check_that(f"a command that {label} reads as `{reading}`",
                       only(record).get("reading") == reading and status_of(record) == exits,
                       repr(only(record)))
            check_that("and the reply says so in those words",
                       any(f": {reading}, exit" in line for line in report(record)),
                       repr(report(record)))
            check_that("and the kept record answers with the same exit",
                       read(reaching, root)[1] == exits)

        def preparing(name: str, tiers: str, command: str) -> reader.Config:
            return _preparing(os.path.join(scratch, name), root, tiers, command)

        tools, asked_of = os.path.join(scratch, "tools"), os.path.join(scratch, "asked-of")
        os.makedirs(tools)
        with open(os.path.join(tools, "a-runner"), "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\necho executed 4\n")
        os.chmod(os.path.join(tools, "a-runner"), 0o755)
        write("affected.sh", "a-runner\n")
        found = only(run(preparing("prepared", _tiers(), f"echo {tools}"), root))
        check_that("a command finds its tool in the directory `host.local_environment` prepares",
                   found.get("reading") == PASSING, repr(found))
        write("affected.sh", f"touch {asked_of}.ran\necho executed 2\n")
        record = run(preparing("unprepared", _tiers(),
                               "echo Python 3.999 is not installed >&2; exit 2"), root)
        check_that("a preparation that cannot find the stated version is not established, naming "
                   "it, and starts nothing",
                   only(record).get("reading") == NOT_ESTABLISHED and status_of(record) == 3
                   and "Python 3.999" in report(record)[0]
                   and not os.path.exists(f"{asked_of}.ran"), repr(record))
        run(preparing("idle", _tiers(affected=None, whole=False), f"touch {asked_of}; echo /"),
            root)
        check_that("nothing is prepared where no suite has a command to run",
                   not os.path.exists(asked_of))

        write("affected.sh", "echo executed 2\n")
        unstated = stated("unstated", _tiers(affected=None))
        record = run(unstated, root)
        check_that("no affected command stated: the whole suite runs",
                   [one.get("command") for one in reader.as_blocks(only(record).get("runs"))]
                   == [WHOLE] and status_of(record) == 0, repr(record))
        check_that("and the reply says that none is stated",
                   any("no affected-tests command is stated" in line for line in report(record)),
                   repr(report(record)))
        setting = run(stated("setting", _tiers(setting=True)), root)
        check_that("the setting on: the whole suite runs in the affected command's place",
                   [one.get("command") for one in reader.as_blocks(only(setting).get("runs"))]
                   == [WHOLE], repr(setting))
        no_way = run(stated("no-way", _tiers(affected=None, whole=False)), root)
        check_that("a suite with neither has no way to run locally, naming the key, and does not "
                   "pass",
                   only(no_way).get("reading") == NO_WAY and status_of(no_way) == 3
                   and "test_tiers.tiers[0].affected.command" in report(no_way)[0],
                   repr(no_way))
        write("whole.sh", "echo affects no test\necho executed 0\n")
        check_that("a whole suite that executed nothing cannot say the change affects no test",
                   only(run(unstated, root)).get("reading") == EXECUTED_NOTHING)
        absent = stated("absent", "test_tiers:\n  carrier: none\n  absent_reason: planted\n")
        record = run(absent, root)
        check_that("a project stating no tier runs nothing and says so, and does not pass",
                   record.get("suites") == [] and status_of(record) == 3
                   and "carrier: none" in report(record)[0], repr(record))
        opt_in = _tiers(affected=AFFECTED, started="asked") + (
            "spend_guard:\n  deny:\n    - command: \"sh\"\n      reason: planted\n")
        project_text = os.path.join(scratch, "asked")
        try:
            asked: reader.Config | None = stated("asked", opt_in)
        except reader.ConfigError as error:
            asked = None
            check_that("the opt-in project loads", False, f"{project_text}: {error}")
        if asked is not None:
            check_that("an opt-in suite is not started here",
                       "opt-in" in repr(only(run(asked, root)).get("runs")))
            suite = {**reader.as_blocks(asked.local_tests().get("suites"))[0],
                     "started": "automatic"}
            command = reader.as_blocks(suite.get("runs"))[0]
            check_that("and a command § 19 says spends is not started, whatever starts its suite",
                       "spends" in _unrun(asked, command, suite, "")[1],
                       repr(_unrun(asked, command, suite, "")))
        check_that("a suite of several commands reads as the worst of them",
                   _together([{"reading": PASSING}, {"reading": COUNT_UNREAD},
                              {"reading": FAILING}]) == FAILING
                   and _together([{"reading": AFFECTS_NO_TEST}, {"reading": PASSING}]) == PASSING)

        for name, printed, wanted in (
                ("a count beside a skip giving no reason is no run that executed nothing",
                 "echo executed 5\necho skipped 2\n", COUNT_UNREAD),
                ("two counts beside `affects no test` are a run that executed something",
                 "echo executed 2\necho executed 3\necho affects no test\n", COUNT_UNREAD)):
            write("affected.sh", printed)
            answered = only(run(reaching, root)).get("reading")
            check_that(name, answered == wanted, repr(answered))

        os.makedirs(os.path.join(root, "below"))
        write(os.path.join("below", "affected.sh"), "echo executed 7\n")
        write("affected.sh", "echo executed 2\n")
        below = _a_stated(os.path.join(scratch, "below"), os.path.join(root, "below"), _tiers())
        in_place = reader.as_blocks(only(run(below, root)).get("runs"))[0]
        check_that("a code root below the repository's top runs its suite in that directory",
                   in_place.get("executed") == 7, repr(in_place))
        os.remove(os.path.join(root, "below", "affected.sh"))
        os.rmdir(os.path.join(root, "below"))

        write("affected.sh", "echo executed 2\necho x > written-by-the-run\n")
        ok, detail = stopped_by(lambda: run(reaching, root), "moved while the tests ran")
        check_that("a command that writes into the tree keeps nothing", ok, detail)
        os.remove(os.path.join(root, "written-by-the-run"))
        write("affected.sh", "echo executed 2\n")
        run(reaching, root)
        git("add", "-A")
        git("commit", "-qm", "the change")
        answer, status = read(reaching, root)
        check_that("a record read at another commit does not hold, naming what moved",
                   status == 1 and answer.get("holds") is False
                   and "head" in reader.as_texts(answer.get("moved")), repr(answer))
        run(reaching, root)
        kept = path_for(reaching, root, "feature")
        with open(kept, encoding="utf-8") as handle:
            text = handle.read()
        with open(kept, "w", encoding="utf-8") as handle:
            handle.write(text.replace('"executed": 2', '"executed": 0'))
        ok, detail = stopped_by(lambda: read(reaching, root), "its own status and count")
        check_that("a record whose reading its own count does not give is unreadable", ok, detail)
        os.remove(kept)
        check_that("a branch with no record kept does not hold", read(reaching, root)[1] == 1)

        sleeper = f"{seen}.sleeper"
        write("affected.sh", "sleep 600 &\n"
              "echo $! > \"$SEEN.part\"; mv \"$SEEN.part\" \"$SEEN.sleeper\"\nwait\n")
        took = 0.0
        for limit in (0.5, 5.0, 60.0):
            begun = time.monotonic()
            record = run(reaching, root, limit)
            took = time.monotonic() - begun
            if os.path.exists(sleeper):
                break
        check_that("a command that does not finish is ended at its limit and reads as failing",
                   only(record).get("reading") == FAILING and took < 300, repr(only(record)))
        behind = _the_process_in(sleeper)
        check_that("and what it started is ended with it",
                   behind is not None and _is_gone(behind),
                   f"process {behind} still runs" if behind is not None else "it never started")
        started_at = os.path.join(scratch, "started")
        carrier = subprocess.Popen([sys.executable, "-c", (
            "import sys; sys.path.insert(0, sys.argv[1]); import local_tests; "
            "local_tests._launch(sys.argv[2], sys.argv[3], {}, None)"), HERE,
            f"echo $$ > '{started_at}.part'; mv '{started_at}.part' '{started_at}'; exec sleep 600",
            scratch])
        waited = time.monotonic()
        while not os.path.exists(started_at) and time.monotonic() - waited < 120:
            time.sleep(0.05)
        carrier.terminate()
        carrier.wait()
        left = _the_process_in(started_at)
        gone = left is not None and _is_gone(left)
        check_that("a carrier ended from outside ends the suite it started", gone,
                   f"process {left} still runs" if left is not None else "the suite never started")
        write("affected.sh", "echo executed 2\n")

        write("a\nbroken name", "x\n")
        check_that("a path holding a line break is not established rather than told as two",
                   only(run(reaching, root)).get("reading") == NOT_ESTABLISHED)
        os.remove(os.path.join(root, "a\nbroken name"))
        write("whole.sh", "echo executed 9\n")
        git("update-ref", "-d", "refs/remotes/origin/main")
        record = run(reaching, root)
        check_that("a base that was never fetched is not established, naming the remedy",
                   only(record).get("reading") == NOT_ESTABLISHED
                   and "Fetch the base" in report(record)[0], repr(record))
        check_that("while a whole suite, which is told nothing, still runs",
                   only(run(unstated, root)).get("reading") == PASSING)
        git("checkout", "-q", "--detach")
        ok, detail = stopped_by(lambda: run(reaching, root), "on no branch")
        check_that("a tree on no branch is refused", ok, detail)
        os.environ.pop("SEEN", None)

    print()
    if failures:
        print(f"{failures} assertion(s) did not hold.")
        return 1
    print("Every assertion held.")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
