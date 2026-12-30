#!/usr/bin/env python3
"""Run the checks a push would start on the session's own machine, and keep what they showed.

The rule is `plugins/mjolnir/config/schema.md § 18 → The checks a push starts, run here before
it`, which states it and the argument behind it. Neither is restated here.

Usage:
    local_checks.py plan [--root R] [--skills-root S]
                        what a push of R's branch starts, and what of it runs here
    local_checks.py run [--root R] [--skills-root S] [--check CHECK]... [--in-a-clean-tree]
                        run them side by side and keep each result; one check is run on an
                        edited tree too, the whole pass on a committed one
    local_checks.py read [--root R] [--skills-root S]
                        whether the kept results let R's commit be pushed
    local_checks.py report [--root R] [--skills-root S]
                        the lines the reply and the change's own plan carry
    local_checks.py excuse --check CHECK [--root R] [--skills-root S]
                        whether a check that fails here fails for the machine and not the change
    local_checks.py figures [--root R] [--skills-root S]
                        the checks and seconds of each pass kept here, by radius, and the checks
                        first seen red on the base
    local_checks.py --self-test

`--branch B` on all but `plan` and `figures` names the branch the push updates, where the tree is on another one
or on none.

Exit status: 0 the push may go (for `plan`, `report` and `figures`: the answer was produced), 1 a check
failed or the call was refused, 2 the configuration, the tree, a record or the host could not be
read, 3 a check has not run, did not finish or is waiting for a place, 4 the branch conflicts with
its base, so the pass was ended or not begun and counts for nothing. `run --check` exits by the
checks it names alone.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import io
import json
import os
import pathlib
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from types import FrameType
from typing import IO, Callable, Iterator, Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _base_conflict as base_conflict  # noqa: E402
import _git_refs as git_refs  # noqa: E402
import _undisturbed as undisturbed  # noqa: E402
import config as reader  # noqa: E402
import host_checks  # noqa: E402
import _record_store as record_store  # noqa: E402
import _test_results as test_results  # noqa: E402
import spend  # noqa: E402
import _leases as leases  # noqa: E402
import _exclusive as exclusive  # noqa: E402
import _host_reads as host_reads  # noqa: E402
import _reads as reads  # noqa: E402
import _reuse as reusing  # noqa: E402
import _selection as selecting  # noqa: E402

CITATION = "§ 18"
FORMAT = 1
SUBDIR = "checks"
BREAKS = "base-breaks.jsonl"
REMOTE = "origin"
COMMAND = "local_checks.py"

RUNS = "run"
NOT_STARTED = "not started by this change"
NOT_HERE = "not run here"
LEFT_OUT = "not run, left out of this change"
SELECTION = "selection"

PASSED = "passed"
FAILED = "failed"
STARTED = "started"
WAITING = "waiting"
MISSING = "not run yet"

ASKED_TIERS = ("end_to_end", "acceptance")
DEFAULT_MINUTES = 30
PREPARE_SECONDS = 1200
STORE_VARIABLE = "MJOLNIR_LOCAL_STORE"
UNFINISHED = 124
POLL_SECONDS = 0.05
PLACE_SECONDS = 1.0
FAILING_PASSES = 3
KEPT_DAYS = 30
RECORD = re.compile(r"[0-9a-f]{40,64}-[0-9a-f]{12}[.]json")
CLEAN = hashlib.sha256(b"").hexdigest()
EACH_IS_THERE = ('for each; do command -v -- "$each" >/dev/null 2>&1 || '
                 '{ printf %s "$each"; exit 1; }; done')
GIT_LOCATION = ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX", "GIT_COMMON_DIR")
SESSION_NAMES = ("AI_AGENT", "CLAUDECODE", "CLAUDE_EFFORT", "CLAUDE_PID", "CLAUDE_PLUGIN_ROOT",
                 "CLAUDE_PROJECT_DIR")
SESSION_PREFIX = "CLAUDE_CODE_"


class LocalCheckError(Exception):
    pass


class Unreadable(Exception):
    pass


def _git(root: str, *args: str) -> str:
    ran = git_refs.git(root, *args, check=False)
    if ran.returncode != 0:
        raise Unreadable(f"`git {' '.join(args[:3])}` did not answer in {root}: "
                         f"{ran.stderr.strip()} ({CITATION}).")
    return ran.stdout


def branch_of(root: str) -> str:
    named = git_refs.git(root, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    branch = named.stdout.strip() if named.returncode == 0 else ""
    if not branch or branch == "HEAD":
        raise Unreadable(f"{root} is on no branch, so what a push of it starts is not known "
                         f"({CITATION}).")
    return branch


def base_of(resolved: reader.Config, root: str, branch: str, remote: str,
            timeout: float | None = None) -> str:
    published = git_refs.git(root, "rev-parse", "--verify", "-q", f"refs/remotes/{remote}/{branch}",
                          check=False, timeout=timeout)
    if published.returncode == 0 and exclusive.held_name(root, branch,
                                                         resolved.get(exclusive.PROTECTED)):
        return branch
    return git_refs.base_branch(root, remote, branch, timeout=timeout)[0]


def change_at(resolved: reader.Config, root: str, commit: str, branch: str, remote: str,
              timeout: float | None = None) -> tuple[str, list[str]]:
    try:
        base = base_of(resolved, root, branch, remote, timeout)
        listed = git_refs.git(root, "diff", "--name-only", "--no-renames", "-z",
                           f"{remote}/{base}...{commit}", check=False, timeout=timeout)
    except Exception as error:  # noqa: BLE001
        raise Unreadable(f"{type(error).__name__} while reading what `{branch}` changes "
                         f"({CITATION}).") from error
    if listed.returncode != 0:
        raise Unreadable(f"what {commit[:12]} changes against `{remote}/{base}` could not be read: "
                         f"{listed.stderr.strip()} ({CITATION}).")
    return base, sorted({path for path in listed.stdout.split("\0") if path})


def _key(root: str | None, command: str) -> str:
    return f"{root or ''}|{command}"


def key_of(record: reader.Block) -> str:
    named = record.get(reader.COMMAND_ROOT_REF)
    return _key(named if isinstance(named, str) else None, reader.as_text(record["runs_normalised"]))


def _tier_reason(resolved: reader.Config, record: reader.Block) -> str | None:
    if resolved.get("test_tiers.carrier") != "list":
        return None
    for tier in reader.as_blocks(resolved.get("test_tiers.tiers")):
        if tier.get("workflow") != record["workflow"]:
            continue
        if tier.get("tier") in ASKED_TIERS:
            return f"it is the `{tier.get('tier')}` suite, which this pass never starts (§ 31)"
        if tier.get("started") == "asked":
            return "its suite is started only when a person asks for it (§ 31)"
    return None


def _spending_reason(resolved: reader.Config, command: str) -> str | None:
    found = spend.matches(command, spend.entries(resolved), spend.launchers_of(resolved))
    if not found:
        return None
    named = ", ".join(sorted({reader.as_text(match["entry"].get("command")) for match in found}))
    return f"it runs {named}, which this project states costs money (§ 19)"


def _place_reason(resolved: reader.Config, record: reader.Block) -> str | None:
    named = record.get(reader.COMMAND_ROOT_REF)
    try:
        where = resolved.command(reader.as_text(record["command"]),
                                 named if isinstance(named, str) else None)
    except reader.ConfigError as error:
        return f"where it runs could not be resolved: {reader.refusal_text(error)}"
    if where.get("invoke"):
        return ("its command root is reached through a form, so which code it would read is not "
                "known here (§ 1)")
    if where.get("reachable") is False:
        return f"the directory it runs in, {where.get('runs_at')}, is not on this machine"
    return None


def left_out(resolved: reader.Config, record: reader.Block) -> str | None:
    stated = record.get(reader.NOT_LOCALLY)
    if isinstance(stated, str) and stated:
        return stated
    return (_tier_reason(resolved, record)
            or _spending_reason(resolved, reader.as_text(record["runs"]))
            or _place_reason(resolved, record))


def _on_the_pull_request(record: reader.Block, paths: list[str]) -> str:
    return ("its pull request does not start it either"
            if host_checks.filtered_out(record[reader.CHANGE_PATHS], paths)
            else "its pull request starts it")


def _apart(selection: selecting.Selection, records: list[reader.Block], branch: str,
           paths: list[str]) -> tuple[list[reader.Block], str | None]:
    kept: list[reader.Block] = []
    why = None
    for record in records:
        started = host_checks.reaches(record, host_checks.PUSH_EVENT, branch, (None,), paths)
        said = selection.left_out(record[reader.WATCHES])
        if said is None or started["answer"] == host_checks.REACHED:
            kept.append(record)
        else:
            why = f"{said}; {_on_the_pull_request(record, paths)}"
    return kept, why


def planned(resolved: reader.Config, branch: str, base: str, paths: list[str],
            reading: reader.Block | None = None) -> list[reader.Block]:
    selection = selecting.Selection(resolved, base, paths, reading)
    grouped: dict[str, list[reader.Block]] = {}
    for record in resolved.mirrors():
        grouped.setdefault(key_of(record), []).append(record)
    out: list[reader.Block] = []
    for key, records in grouped.items():
        answers = [(record, host_checks.pushed({**record, reader.CHANGE_PATHS: None}, branch, base,
                                               paths)) for record in records]
        reached = [record for record, answer in answers
                   if answer["answer"] == host_checks.REACHED]
        unknown = [answer for _record, answer in answers
                   if answer["answer"] in (host_checks.NO_ANSWER, host_checks.UNREADABLE)]
        apart = None
        if reached:
            picked, apart = _apart(selection, reached, branch, paths)
            reached, apart = (picked, None) if picked else (reached, apart)
        first = (reached or records)[0]
        named_by = sorted({reader.as_text(record["workflow"]) for record in reached or records})
        called = sorted({reader.as_text(record["check"]) for record in reached or records})
        check: reader.Block = {
            "key": key, "workflows": [*named_by], "names": [*called],
            "command": first["command"],
            reader.COMMAND_ROOT_REF: first.get(reader.COMMAND_ROOT_REF), "runs": first["runs"],
            "answer": RUNS, "why": None,
            "not_reached": [*sorted({reader.as_text(record["workflow"]) for record, answer in answers
                                     if answer["answer"] == host_checks.OUT_OF_SCOPE}
                                    - {*named_by})],
        }
        if apart is not None:
            check.update({"answer": LEFT_OUT, "why": apart})
        elif reached:
            why = next((reason for record in reached
                        if (reason := left_out(resolved, record)) is not None), None)
            if why is not None:
                check.update({"answer": NOT_HERE, "why": why})
        elif unknown:
            check.update({"answer": NOT_HERE,
                          "why": f"whether this push starts it is not known: {unknown[0]['because']}"})
        else:
            check.update({"answer": NOT_STARTED, "why": answers[0][1]["because"]})
        out.append(check)
    away = host_checks.workflows_kept_off(resolved, base, paths)
    for run_ in resolved.defined_runs():
        if reader.as_list(run_["commands"]):
            continue
        workflow = reader.as_text(run_["workflow"])
        answer = host_checks.pushed(
            {"mirrored_by": f"the `{workflow}` workflow", "workflow": workflow,
             "triggers": run_["triggers"], reader.CHANGE_PATHS: run_[reader.CHANGE_PATHS],
             "paths": {"workflow": run_["paths"], "job": None}},
            branch, base, paths)
        started = answer["answer"] != host_checks.OUT_OF_SCOPE
        if not started and workflow in away:
            out.append({
                "key": _key(None, f"workflow {workflow}"), "workflows": [workflow],
                "names": [workflow], "command": None, reader.COMMAND_ROOT_REF: None, "runs": None,
                "answer": LEFT_OUT,
                "why": f"the change's radius is {selection.radius or 'not read'}, and it touches no "
                       "file this check watches, so its pull request does not start it"})
            continue
        stated = run_.get(reader.NOT_LOCALLY)
        out.append({
            "key": _key(None, f"workflow {workflow}"), "workflows": [workflow],
            "names": [workflow], "command": None,
            reader.COMMAND_ROOT_REF: None, "runs": None,
            "answer": NOT_HERE if started else NOT_STARTED,
            "why": (stated or "the project states no local command for it") if started
            else answer["because"],
        })
    return out


def _store(resolved: reader.Config, root: str) -> str:
    return os.path.join(record_store.record_store(resolved, root), SUBDIR,
                        record_store.repository_key(root))


def record_path(resolved: reader.Config, root: str, binding: reader.Block) -> str:
    return os.path.join(_store(resolved, root),
                        f"{binding['head']}-{reader.as_text(binding['worktree'])[:12]}.json")


@contextlib.contextmanager
def _locked(directory: str) -> Iterator[None]:
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, ".lock"), "a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _written_whole(path: str, record: reader.Block) -> None:
    number, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(number, "w", encoding="utf-8") as out:
        json.dump(record, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(scratch, path)


def load_record(path: str, binding: reader.Block) -> reader.Block:
    fresh: reader.Block = {"format": FORMAT, **binding, "checks": {}, "passes": []}
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError:
        return fresh
    except (OSError, ValueError) as error:
        raise Unreadable(f"the record at {path} could not be read: {error}") from error
    record = reader.as_block(reader.as_value(loaded))
    if record.get("format") != FORMAT or record_store.stale_by(record, binding):
        return fresh
    return record


def _over(kept: reader.Block, result: reader.Block) -> reader.Block:
    failed = kept if kept.get("state") == FAILED else reader.as_block(kept.get("failed"))
    if result.get("excused") or result.get("state") in (PASSED, FAILED) or not failed:
        return result
    return failed if result.get("state") == NOT_HERE else {**result, "failed": failed}


def _keep(path: str, binding: reader.Block, key: str, result: reader.Block | None) -> None:
    with _locked(os.path.dirname(path)):
        record = load_record(path, binding)
        checks = {**reader.as_block(record.get("checks"))}
        if result is None:
            checks.pop(key, None)
        else:
            checks[key] = _over(reader.as_block(checks.get(key)), result)
        _written_whole(path, {**record, "checks": checks})


def _keep_reading(path: str, binding: reader.Block, reading: reader.Block | None) -> None:
    with _locked(os.path.dirname(path)):
        record = load_record(path, binding)
        if reading is not None or SELECTION in record:
            _written_whole(path, {**record, SELECTION: reading})


def _reading(resolved: reader.Config, root: str, branch: str, base: str,
             commit: str) -> reader.Block | None:
    if host_checks.selection_for(resolved, base)["holds"] is not True:
        return None
    return selecting.reading_at(resolved, root, branch, f"{REMOTE}/{base}", commit)


def _forget_old(directory: str) -> None:
    before = time.time() - KEPT_DAYS * 86400
    with contextlib.suppress(OSError):
        for name in os.listdir(directory):
            path = os.path.join(directory, name)
            if name.endswith((".json", ".log")) and os.path.getmtime(path) < before:
                os.unlink(path)


def _rounds_path(directory: str, branch: str) -> str:
    return os.path.join(directory,
                        f"rounds-{hashlib.sha256(branch.encode('utf-8')).hexdigest()[:12]}.json")


def failing_passes(directory: str, branch: str) -> int:
    try:
        with open(_rounds_path(directory, branch), encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except (OSError, ValueError):
        return 0
    counted = reader.as_block(reader.as_value(loaded)).get("failing")
    return counted if isinstance(counted, int) else 0


def _count_pass(directory: str, branch: str, failed: bool) -> None:
    with _locked(directory):
        _written_whole(_rounds_path(directory, branch), {
            "branch": branch, "failing": failing_passes(directory, branch) + 1 if failed else 0})


def environment() -> dict[str, str]:
    return {name: value for name, value in os.environ.items()
            if name not in GIT_LOCATION and name not in SESSION_NAMES
            and not name.startswith(SESSION_PREFIX)}


def _end_group(process: subprocess.Popen[str] | subprocess.Popen[bytes]) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)


def _in_its_own_group(command: str, at: str,
                      told: dict[str, str]) -> subprocess.CompletedProcess[str]:
    process: subprocess.Popen[str] | None = None
    try:
        with undisturbed.undisturbed():
            process = subprocess.Popen(
                command, shell=True, cwd=at, env=told, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        printed, said = process.communicate(timeout=PREPARE_SECONDS)
    finally:
        if process is not None:
            _end_group(process)
            process.wait()
    return subprocess.CompletedProcess(command, process.returncode, printed, said)


def prepare(resolved: reader.Config, root: str, clone: str) -> tuple[dict[str, str], str | None]:
    held = {**environment(),
            STORE_VARIABLE: os.path.join(record_store.common_dir(clone), "mjolnir", "local")}
    command = resolved.local_environment()
    if command is None:
        return held, None
    named = f"what the checks run with could not be prepared: `{command}`"
    try:
        ran = _in_its_own_group(command, _within(resolved, root, resolved.code_root), held)
    except (OSError, subprocess.TimeoutExpired) as error:
        return held, f"{named} did not finish ({type(error).__name__})"
    if ran.returncode != 0:
        said = " ".join((ran.stderr.strip() or ran.stdout.strip()).split())
        return held, f"{named} exited {ran.returncode}: {said[-400:]}"
    lines = [line.strip() for line in ran.stdout.splitlines() if line.strip()]
    if not lines or not os.path.isdir(lines[-1]):
        return held, f"{named} printed no directory"
    return {**held, "PATH": lines[-1] + os.pathsep + held.get("PATH", "")}, None


def missing_tool(command: str, told: dict[str, str], at: str) -> str | None:
    words: list[str] = []
    for segment in spend.segments(command):
        chain = spend.command_chain(segment)
        if chain:
            words.append(chain[0][0])
        if not chain or chain[0][0] != "cd":
            break
    named = [word for word in words
             if word and "/" not in word and not word.startswith(("(", "{", "$", "!"))]
    if not named:
        return None
    try:
        found = subprocess.run(["sh", "-c", EACH_IS_THERE, "sh", *named], cwd=at, env=told,
                               capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return f"`{found.stdout}` is not installed on this machine" if found.stdout else None


def _within(resolved: reader.Config, root: str, directory: str) -> str:
    return os.path.normpath(os.path.join(root, os.path.relpath(
        os.path.realpath(directory), os.path.realpath(record_store.top(resolved.code_root)))))


def _runs_at(resolved: reader.Config, root: str, check: reader.Block) -> str:
    named = check.get(reader.COMMAND_ROOT_REF)
    where = resolved.command(reader.as_text(check["command"]),
                             named if isinstance(named, str) else None)
    return _within(resolved, root, reader.as_text(where["runs_at"]))


class Places:
    def __init__(self, resolved: reader.Config, tree: str) -> None:
        self.config = resolved
        self.tree = tree
        self.session = f"local-checks-{os.getpid()}-{time.time_ns()}"
        self.resources = exclusive.resources_here(resolved)
        self.launchers = spend.launchers_of(resolved)
        self.store = leases.store_for(resolved.skills_root) if self.resources else None

    def claimed(self, command: str) -> list[reader.Block]:
        return [entry for entry in self.resources
                if exclusive.claims(entry, command, self.launchers)]

    def bound(self, command: str) -> float:
        waits = [entry.get("wait_up_to") for entry in self.claimed(command)]
        return max([float(wait) for wait in waits if isinstance(wait, (int, float))], default=0.0)

    def shares(self, command: str, others: list[str]) -> bool:
        mine = {reader.as_text(entry.get("name")) for entry in self.claimed(command)}
        return any(mine & {reader.as_text(entry.get("name")) for entry in self.claimed(other)}
                   for other in others)

    def take(self, command: str, key: str) -> str | None:
        if not self.claimed(command):
            return None
        answered = exclusive.capacity_guard(self.config, command, self.session, self.tree, False,
                                            now=time.time(), store=self.store, call=key)
        refused = reader.as_block(answered.get("hookSpecificOutput"))
        return reader.as_text(refused.get("permissionDecisionReason")) if refused else None

    def give_back(self, command: str, key: str, others: list[str]) -> None:
        if self.store is None:
            return
        keeps_tree = self.shares(command, others)
        for store in [self.store, *leases.shared_stores()]:
            for path, lease in leases.live_leases(store, time.time()):
                if lease.get("session") != self.session:
                    continue
                if lease.get("subject") == "tree":
                    if not keeps_tree:
                        path.unlink(missing_ok=True)
                elif lease.get("call") == key:
                    path.unlink(missing_ok=True)

    def give_all_back(self) -> None:
        if self.store is None:
            return
        for store in [self.store, *leases.shared_stores()]:
            exclusive.release(store, self.session, "session", "", time.time())


class Launched:
    def __init__(self, check: reader.Block, command: str, at: str, told: dict[str, str],
                 beside: bool, seen: str | None = None) -> None:
        self.check = check
        self.command = command
        self.at = at
        self.seen = seen
        self.beside = beside
        self.began = time.monotonic()
        self.printed: IO[bytes] = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            command, shell=True, cwd=at, stdin=subprocess.DEVNULL, stdout=self.printed,
            stderr=subprocess.STDOUT, start_new_session=True,
            env=told if seen is None else {**told, reads.FOLDER: seen})

    def end(self) -> None:
        _end_group(self.process)
        self.process.wait()

    def output(self) -> str:
        self.printed.seek(0)
        text = self.printed.read().decode("utf-8", "replace")
        self.printed.close()
        return text


def tail(output: str) -> str:
    return "\n".join(output.rstrip("\n").splitlines()[-record_store.OUTPUT_LINES:])


def _ended(signum: int, _frame: FrameType | None) -> None:
    raise SystemExit(128 + signum)


@contextlib.contextmanager
def ended_by_a_signal() -> Iterator[None]:
    before = {number: signal.signal(number, _ended) for number in (signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


class Sweep:
    def __init__(self, resolved: reader.Config, tree: str, told: dict[str, str], timeout: float,
                 keep: Callable[[str, reader.Block | None], None], places: Places,
                 unmoved: Callable[[], None], directory: str) -> None:
        self.directory = directory
        self.resolved = resolved
        self.tree = tree
        self.told = told
        self.timeout = timeout
        self.keep = keep
        self.places = places
        self.unmoved = unmoved
        self.running: list[Launched] = []
        self.reuse: reusing.Reuse | None = None
        self.stands_later = True

    def _commands(self, besides: Launched | None = None) -> list[str]:
        return [one.command for one in self.running if one is not besides]

    def _launch(self, check: reader.Block) -> reader.Block | None:
        command, key = reader.as_text(check["runs"]), reader.as_text(check["key"])
        at = _runs_at(self.resolved, self.tree, check)
        absent = missing_tool(command, self.told, at)
        if absent is not None:
            self.places.give_back(command, key, self._commands())
            return {"state": NOT_HERE, "why": absent}
        self.keep(key, {
            "state": STARTED, "workflows": check["workflows"], "command": check["command"],
            "pid": os.getpid()})
        try:
            one = Launched(check, command, at, self.told, bool(self.running),
                           self.reuse.folder() if self.reuse is not None else None)
        except OSError as error:
            self.places.give_back(command, key, self._commands())
            return {"state": NOT_HERE, "why": f"it could not be started: {error}"}
        for other in self.running:
            other.beside = True
        self.running.append(one)
        return None

    def _reaped(self) -> list[tuple[Launched, reader.Block]]:
        done: list[tuple[Launched, reader.Block]] = []
        for one in list(self.running):
            status = one.process.poll()
            spent = time.monotonic() - one.began
            over = status is None and spent > self.timeout
            if status is None and not over:
                continue
            one.end()
            output = one.output()
            self.running.remove(one)
            self.places.give_back(one.command, reader.as_text(one.check["key"]), self._commands())
            result: reader.Block = {
                "state": STARTED if over else PASSED if status == 0 else FAILED,
                "status": UNFINISHED if over else status, "seconds": round(spent, 1)}
            if not over:
                count, skipped = test_results.counts(output)
                result.update({"executed": count, "skipped": [*skipped]})
            if over:
                result["why"] = f"it did not finish in {self.timeout:g} seconds"
            if result["state"] != PASSED:
                result.update({"output": tail(output), "whole": output})
            done.append((one, result))
        return done

    def _for_later(self, one: Launched, result: reader.Block) -> reader.Block:
        if result["state"] != PASSED:
            reusing.give_up(self.directory, one.check)
            return result
        if self.reuse is None or one.seen is None:
            return result
        seen = self.reuse.seen(one.check, one.seen, one.process.pid)
        if isinstance(seen, str):
            return {**result, "unwatched": seen}
        outside = self.reuse.outside(one.check, seen)
        if outside:
            reusing.give_up(self.directory, one.check)
            return {**result, "state": FAILED, "outside": [*outside]}
        if not self.stands_later:
            return result
        why = self.reuse.keep(one.check, one.at, seen, result)
        return {**result, "unwatched": why} if why is not None else result

    def take(self, checks: list[reader.Block], at_once: int) -> dict[str, tuple[bool, reader.Block]]:
        answers: dict[str, tuple[bool, reader.Block]] = {}
        todo = list(checks)
        waited: dict[str, float] = {}
        asked: dict[str, float] = {}

        def answered(check: reader.Block, beside: bool, result: reader.Block,
                     one: Launched | None = None) -> None:
            self.unmoved()
            if one is not None:
                result = self._for_later(one, result)
            key = reader.as_text(check["key"])
            answers[key] = (beside, result)
            self.keep(key, {**result, "workflows": check["workflows"],
                            "command": check["command"]})

        while todo or self.running:
            for one, result in self._reaped():
                answered(one.check, one.beside, result, one)
            for check in list(todo):
                if len(self.running) >= at_once:
                    break
                key, command = reader.as_text(check["key"]), reader.as_text(check["runs"])
                now = time.monotonic()
                if now - asked.get(key, -PLACE_SECONDS) < PLACE_SECONDS:
                    continue
                asked[key] = now
                unlaunched: reader.Block | None = None
                with undisturbed.undisturbed():
                    refused = self.places.take(command, key)
                    if refused is None:
                        todo.remove(check)
                        unlaunched = self._launch(check)
                if refused is None:
                    if unlaunched is not None:
                        answered(check, False, unlaunched)
                    continue
                if self.places.shares(command, self._commands()):
                    waited.pop(key, None)
                    continue
                if now - waited.setdefault(key, now) >= self.places.bound(command):
                    todo.remove(check)
                    answered(check, False, {"state": WAITING, "why": refused})
            time.sleep(POLL_SECONDS)
        return answers

    def end(self) -> None:
        for one in self.running:
            one.end()
            one.printed.close()
        self.running.clear()
        self.places.give_all_back()


@contextlib.contextmanager
def clean_tree(resolved: reader.Config, root: str, commit: str, branch: str) -> Iterator[str]:
    top = record_store.top(root)
    default = git_refs.git(top, "symbolic-ref", "-q", f"refs/remotes/{REMOTE}/HEAD", check=False)
    address = git_refs.git(top, "config", "--get", f"remote.{REMOTE}.url", check=False)
    with tempfile.TemporaryDirectory() as beside:
        at = os.path.join(beside, os.path.basename(top) or "tree")
        _git(beside, "clone", "--quiet", "--shared", "--no-checkout", "--origin", REMOTE, top, at)
        git_refs.git(at, "symbolic-ref", "--delete", f"refs/remotes/{REMOTE}/HEAD", check=False)
        if default.returncode == 0:
            _git(at, "symbolic-ref", f"refs/remotes/{REMOTE}/HEAD", default.stdout.strip())
        _git(at, "fetch", "--quiet", "--no-tags", REMOTE,
             f"+refs/remotes/{REMOTE}/*:refs/remotes/{REMOTE}/*")
        if address.returncode == 0:
            _git(at, "config", f"remote.{REMOTE}.url", address.stdout.strip())
        _git(at, "checkout", "--quiet", "--no-track", "-B", branch, commit)
        recorded = git_refs.recorded_base(top, branch)
        if recorded:
            git_refs.record_base(at, branch, recorded)
        stated = resolved.config_path
        if stated:
            beneath = os.path.relpath(os.path.realpath(stated), os.path.realpath(top))
            copied = os.path.join(at, beneath)
            if not beneath.startswith(os.pardir) and not os.path.exists(copied):
                os.makedirs(os.path.dirname(copied), exist_ok=True)
                with open(stated, "rb") as source, open(copied, "wb") as target:
                    target.write(source.read())
        yield at


def _uncommitted(root: str) -> list[str]:
    return [line[3:] for line in _git(root, "status", "--porcelain").splitlines() if line.strip()]


def _at_once() -> int:
    return max(1, (os.cpu_count() or 1) // 2)


def _minutes(resolved: reader.Config) -> float:
    stated = resolved.runner()
    budget = stated.get("budget_minutes") if stated else None
    return float(budget) if isinstance(budget, int) else float(DEFAULT_MINUTES)


def _settled(kept: reader.Block) -> bool:
    return (kept.get("state") == PASSED and "executed" in kept) or kept.get("excused") is True


def _started_by_its_push(resolved: reader.Config, branch: str, paths: list[str]) -> set[str]:
    return {key_of(record) for record in resolved.mirrors()
            if host_checks.reaches(record, host_checks.PUSH_EVENT, branch, (None,),
                                   paths)["answer"] == host_checks.REACHED}


def _wanted(checks: list[reader.Block], names: list[str]) -> list[reader.Block]:
    if not names:
        return checks
    known = {name for check in checks for name in _answers_to(check)}
    unknown = [name for name in names if name not in known]
    if unknown:
        raise LocalCheckError(f"no check of this project is named {', '.join(unknown)}; "
                              f"`{COMMAND} plan` lists them ({CITATION}).")
    return [check for check in checks if set(names) & _answers_to(check)]


def _answers_to(check: reader.Block) -> set[str]:
    return {*reader.as_texts(check.get("names")), *reader.as_texts(check.get("workflows"))}


def run(resolved: reader.Config, root: str, names: list[str], in_a_clean_tree: bool = False,
        timeout: float | None = None, at_once: int | None = None,
        onto: str | None = None) -> reader.Block:
    branch = onto or branch_of(root)
    digest = record_store.config_digest(resolved)
    binding = record_store.binding(root, digest)
    if in_a_clean_tree:
        binding = {**binding, "worktree": CLEAN}
    elif not names and binding["worktree"] != CLEAN:
        raise LocalCheckError(
            f"the tree carries {', '.join(_uncommitted(root)[:10])} uncommitted, and a push carries "
            f"the commit without it. Commit it, or take the pass with `--in-a-clean-tree` "
            f"({CITATION}).")
    if binding["worktree"] == CLEAN:
        base, paths = change_at(resolved, root, reader.as_text(binding["head"]), branch, REMOTE)
    else:
        _branch, base, paths, unread = git_refs.change_in(
            root, REMOTE, onto=onto, onto_base=onto and base_of(resolved, root, onto, REMOTE))
        if unread is not None:
            raise Unreadable(f"{unread} ({CITATION}).")
    path = record_path(resolved, root, binding)
    reading = (_reading(resolved, root, branch, base, reader.as_text(binding["head"]))
               if binding["worktree"] == CLEAN else None)
    _keep_reading(path, binding, reading)
    checks = _wanted(planned(resolved, branch, base, paths, reading), names)
    held = reader.as_block(load_record(path, binding).get("checks"))
    todo = [check for check in checks
            if (check["answer"] == RUNS or names and check["answer"] == LEFT_OUT
                and check["command"] is not None)
            and (not _settled(kept := reader.as_block(held.get(reader.as_text(check["key"]))))
                 or bool(names) and "reused" in kept)]
    began = time.monotonic()
    each: list[reader.Value] = []
    width = at_once or _at_once()

    def keep(key: str, result: reader.Block | None) -> None:
        if result is not None and "again" not in result:
            each.append(result.get("seconds"))
        if result is not None and "whole" in result:
            log = f"{path[:-len('.json')]}-{hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]}.log"
            with open(log, "w", encoding="utf-8", errors="replace") as out:
                out.write(reader.as_text(result["whole"]))
            result = {**{name: value for name, value in result.items() if name != "whole"},
                      "log": log}
        _keep(path, binding, key, result)

    def unmoved() -> None:
        if in_a_clean_tree:
            return
        moved = record_store.stale_by(binding, record_store.binding(root, digest))
        if moved:
            raise LocalCheckError(
                f"the tree's {', '.join(moved)} moved while the checks ran, so what they show is "
                f"of no commit. Edit nothing during a pass; where a check itself writes files, "
                f"take it with `--in-a-clean-tree` ({CITATION}).")

    with ended_by_a_signal():
        with contextlib.ExitStack() as stack:
            disarm = stack.enter_context(base_conflict.watching(
                base_conflict.of(resolved, root, onto or ""), told=base_conflict.on_error))
            tree = root
            if in_a_clean_tree:
                tree = stack.enter_context(
                    clean_tree(resolved, root, reader.as_text(binding["head"]), branch))
            stack.callback(disarm)
            told, unprepared = prepare(resolved, tree, root) if todo else ({}, None)
            if unprepared is not None:
                for check in todo:
                    keep(reader.as_text(check["key"]), {
                        "state": NOT_HERE, "why": unprepared, "workflows": check["workflows"],
                        "command": check["command"]})
                todo = []
            sweep = Sweep(resolved, tree, told, timeout or _minutes(resolved) * 60, keep,
                          Places(resolved, root), unmoved, os.path.dirname(path))
            if reading is not None and todo:
                sweep.reuse = stack.enter_context(contextlib.closing(reusing.Reuse(
                    resolved, tree, root, os.path.dirname(path), reader.as_text(binding["head"]),
                    told)))
                stack.callback(disarm)
                away = {*held, *_started_by_its_push(resolved, branch, paths)}
                for check in [] if names else list(todo):
                    key = reader.as_text(check["key"])
                    stands = (sweep.reuse.standing(check, _runs_at(resolved, tree, check))
                              if key not in away else None)
                    if stands is not None:
                        _keep(path, binding, key, {**stands, "workflows": check["workflows"],
                                                   "command": check["command"]})
                        todo.remove(check)
                unmoved()
            try:
                first = sweep.take(todo, width)
                beside = [check for check in todo
                          if first[reader.as_text(check["key"])][0]
                          and first[reader.as_text(check["key"])][1].get("state") == FAILED
                          and "outside" not in first[reader.as_text(check["key"])][1]]
                sweep.stands_later = False
                for check in beside:
                    key = reader.as_text(check["key"])
                    _beside, second = sweep.take([check], 1)[key]
                    keep(key, {**second, "workflows": check["workflows"],
                               "command": check["command"], "again": True})
            finally:
                try:
                    disarm()
                finally:
                    sweep.end()
    answer = evaluated(resolved, root, binding, branch, base, paths)
    if not names:
        spent: reader.Block = {
            "seconds": round(time.monotonic() - began, 1), "ran": len(todo), "at_once": width,
            "processors": os.cpu_count(),
            "check_seconds": round(sum(one for one in each if isinstance(one, (int, float))), 1),
            **_counted(answer, reading),
            "taken": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        with _locked(os.path.dirname(path)):
            record = load_record(path, binding)
            _written_whole(path, {**record, "passes": [*reader.as_list(record.get("passes")), spent]})
        _count_pass(os.path.dirname(path), branch, status_of(answer) == 1)
        answer = {**evaluated(resolved, root, binding, branch, base, paths), "pass": spent}
    _forget_old(os.path.dirname(path))
    return answer


def _counted(answer: reader.Block, reading: reader.Block | None) -> reader.Block:
    if reading is None:
        return {}
    checks = reader.as_blocks(answer.get("checks"))
    return {"radius": reading.get(selecting.RADIUS),
            "selected": sum(check["answer"] == RUNS for check in checks),
            "left_out": sum(check["answer"] == LEFT_OUT for check in checks),
            "reused": sum("reused" in check for check in checks)}


def evaluated(resolved: reader.Config, root: str, binding: reader.Block, branch: str, base: str,
              paths: list[str]) -> reader.Block:
    path = record_path(resolved, root, binding)
    record = load_record(path, binding)
    held = reader.as_block(record.get("checks"))
    out: list[reader.Value] = []
    stated = record.get(SELECTION)
    reading = reader.as_block(stated) if stated is not None else None
    selection = selecting.Selection(resolved, base, paths, reading)
    for check in planned(resolved, branch, base, paths, reading):
        kept = reader.as_block(held.get(reader.as_text(check["key"])))
        if check["answer"] == RUNS or check["answer"] == LEFT_OUT and kept:
            state = reader.as_text(kept.get("state")) if kept else MISSING
            out.append({**check, **kept, "state": state,
                        "workflows": check["workflows"], "names": check["names"],
                        "command": check["command"]})
        else:
            out.append({**check, "state": check["answer"]})
    return {"branch": branch, "base": base, **binding, "checks": out, "record": path,
            "changes": len(paths),
            "everything": selection.whole if selection.stated else None,
            "failing_passes": failing_passes(os.path.dirname(path), branch)}


def in_state(answer: reader.Block, *states: str) -> list[reader.Block]:
    return [check for check in reader.as_blocks(answer.get("checks"))
            if check.get("state") in states]


def status_of(answer: reader.Block) -> int:
    if in_state(answer, FAILED):
        return 1
    return 3 if in_state(answer, STARTED, WAITING, MISSING) else 0


def _names(check: reader.Block) -> str:
    return ", ".join(reader.as_texts(check.get("names")) or reader.as_texts(check.get("workflows")))


def of_the_named(answer: reader.Block, names: list[str]) -> reader.Block:
    return {**answer, "checks": [*_wanted(reader.as_blocks(answer.get("checks")), names)]}


def report(answer: reader.Block) -> list[str]:
    at = reader.as_text(answer.get("head"))[:12]
    if answer.get("worktree") != CLEAN:
        at += " with this tree's uncommitted edits"
    passed = in_state(answer, PASSED)
    earlier: dict[str, list[str]] = {}
    for check in passed:
        if "reused" in check:
            earlier.setdefault(reader.as_text(check["reused"]), []).append(_names(check))
    ran = len(passed) - sum(len(names) for names in earlier.values())
    lines = [f"Checks passed on this machine at {at}: {ran}. The code host's own runs "
             "still decide the merge."]
    for commit, names in earlier.items():
        lines.append(f"Passed at {commit[:12]} and not run again, since nothing they read has "
                     f"changed ({len(names)}): {'; '.join(names)}.")
    again = [_names(check) for check in passed if check.get("again")]
    if again:
        lines.append(f"Passed only when run alone, after failing beside others: {'; '.join(again)}.")
    for check in in_state(answer, FAILED):
        if "outside" in check:
            lines.append(f"Failed here: {_names(check)} opened files its list lacks, so a change to "
                         "one would not start it: "
                         f"{', '.join(reader.as_texts(check['outside']))}. Add each to its "
                         f"`{reader.WATCHED_PATHS}` ({CITATION}).")
            continue
        lines.append(f"Failed here: {_names(check)}, `{check.get('command')}` exited "
                     f"{check.get('status')} (whole output: {check.get('log')}):\n"
                     f"{check.get('output')}")
    for check in in_state(answer, STARTED):
        lines.append(f"Did not finish here: {_names(check)}, `{check.get('command')}`"
                     + (f": {check.get('why')}." if check.get("why") else "."))
    for check in in_state(answer, WAITING):
        lines.append(f"Still waiting for a place, and not failed: {_names(check)}: "
                     f"{check.get('why')}")
    everything = answer.get("everything")
    if everything:
        lines.append(("Every check with a command here was selected"
                      if in_state(answer, LEFT_OUT) else "No check was left out")
                     + f": {everything}.")
    apart: dict[str, list[str]] = {}
    for check in in_state(answer, LEFT_OUT):
        apart.setdefault(reader.as_text(check.get("why")), []).append(_names(check))
    for why, names in apart.items():
        lines.append(f"Not run, and not counted as passed ({len(names)}): {'; '.join(names)}. Why: "
                     f"{why}.")
    missing = in_state(answer, MISSING)
    if missing:
        lines.append("Not run here yet: " + "; ".join(_names(check) for check in missing) + ".")
    for check in in_state(answer, NOT_HERE):
        lines.append(f"Not run on this machine, and answered by the code host's run: "
                     f"{_names(check)}: {check.get('why')}.")
    failing = answer.get("failing_passes")
    if isinstance(failing, int) and failing >= FAILING_PASSES:
        lines.append(f"{failing} whole passes in a row on `{answer.get('branch')}` ended with a "
                     f"check failing: stop here, and put the failure to the person ({CITATION}).")
    return lines


def read_at(resolved: reader.Config, root: str, commit: str, branch: str,
            remote: str = REMOTE, timeout: float | None = None) -> reader.Block:
    base, paths = change_at(resolved, root, commit, branch, remote, timeout)
    binding: reader.Block = {"head": commit, "worktree": CLEAN,
                             "config": record_store.config_digest(resolved)}
    return evaluated(resolved, root, binding, branch, base, paths)


def _now(resolved: reader.Config, root: str, onto: str | None = None) -> reader.Block:
    return read_at(resolved, root, record_store.head(root), onto or branch_of(root))


def _on_the_host(resolved: reader.Config, root: str, name: str, base: str,
                 host: Callable[[str, str, str], tuple[list[reader.Block], str | None]],
                 jobs: Callable[[str, str, str], tuple[list[reader.Block], str | None]],
                 ) -> tuple[str, str]:
    slug = str(resolved.get("host.repo") or "")
    listed, unread = host(slug, base, root)
    if unread is not None:
        return "", unread
    grouped = next((record for record in resolved.mirrors()
                    if record[reader.STEP] == name), None)
    if grouped is not None:
        run_ = next((one for one in listed if one.get("workflowName") == grouped["workflow"]), None)
        if run_ is not None:
            found, unread = jobs(slug, str(run_.get("databaseId")), root)
            if unread is not None:
                return "", unread
            steps = host_reads.steps_of(found)
            if any(step["name"] == name for listed_steps in steps for step in listed_steps):
                read = host_reads.step_reading(
                    name, host_checks.checks_in(resolved, grouped["workflow"]), steps)
                if read["reading"] in (host_checks.GREEN, host_checks.FAILED):
                    return ("success" if read["reading"] == host_checks.GREEN else "failure"), ""
                return "", reader.as_text(read["because"])
    mine = [one for one in listed if one.get("workflowName") == name]
    concluded = str(mine[0].get("conclusion") or "").lower() if mine else ""
    if concluded in ("success", "failure"):
        return concluded, ""
    return "", (f"its run there is {concluded or 'not over'}" if mine
                else "the host lists no run of it for that commit")


def excuse(resolved: reader.Config, root: str, workflow: str,
           host: Callable[[str, str, str], tuple[list[reader.Block], str | None]] | None = None,
           onto: str | None = None,
           jobs: Callable[[str, str, str], tuple[list[reader.Block], str | None]] | None = None,
           ) -> tuple[reader.Block, int]:
    branch = onto or branch_of(root)
    binding = {**record_store.binding(root, record_store.config_digest(resolved)),
               "worktree": CLEAN}
    answer = _now(resolved, root, onto)
    failed = [check for check in in_state(answer, FAILED)
              if workflow in _answers_to(check)]
    if len({_names(check) for check in failed}) > 1:
        raise LocalCheckError(f"`{workflow}` runs several checks that failed: "
                              f"{'; '.join(_names(check) for check in failed)}. Name one of them "
                              f"({CITATION}).")
    if failed and workflow not in reader.as_texts(failed[0].get("names")):
        workflow = reader.as_texts(failed[0].get("names"))[0]
    if not failed:
        raise LocalCheckError(f"no failure of `{workflow}` is kept for this commit ({CITATION}).")
    check = failed[0]
    base = _git(root, "merge-base", f"{REMOTE}/{answer['base']}", "HEAD").strip()
    said: reader.Block = {"check": workflow, "base": base}
    with ended_by_a_signal(), clean_tree(resolved, root, base, branch) as at:
        told, unprepared = prepare(resolved, at, root)
        if unprepared is not None:
            raise Unreadable(unprepared)
        sweep = Sweep(resolved, at, told, _minutes(resolved) * 60, lambda _key_of, _result: None,
                      Places(resolved, root), lambda: None, _store(resolved, root))
        try:
            _beside, there = sweep.take([check], 1)[reader.as_text(check["key"])]
        finally:
            sweep.end()
    if there.get("state") == PASSED:
        return {**said, "excused": False,
                "reply": [f"`{workflow}` passes at the base commit {base[:12]}, so this change "
                          f"broke it: fix it ({CITATION})."]}, 1
    if there.get("state") != FAILED:
        raise Unreadable(f"`{workflow}` gave no verdict at the base commit {base[:12]}: "
                         f"{there.get('why')} ({CITATION}).")
    concluded, because = _on_the_host(resolved, root, workflow, base,
                                      host or host_reads.runs_for_commit,
                                      jobs or host_reads.jobs_of_run)
    if not concluded:
        raise Unreadable(f"`{workflow}` fails at the base commit {base[:12]} too, and what the "
                         f"code host's run of it there showed is not known: {because} ({CITATION}).")
    if concluded == "failure":
        return {**said, "excused": False,
                "reply": [f"`{workflow}` fails at the base commit {base[:12]} on the code host too, "
                          f"so it is a real defect: fix it in this change ({CITATION})."]}, 1
    why = (f"it fails on this machine at the base commit {base[:12]} as well, where the code "
           f"host's run passed, so the machine causes it. It printed: "
           + " ".join(reader.as_text(there.get("output")).split())[-300:])
    _keep(record_path(resolved, root, binding), binding, reader.as_text(check["key"]),
          {"state": NOT_HERE, "excused": True, "why": why, "workflows": check["workflows"],
           "command": check["command"], "here": check.get("output"), "there": there.get("output")})
    return {**said, "excused": True, "reply": [f"Not run on this machine: `{workflow}`: {why}"]}, 0


def _loaded(path: str) -> reader.Block | None:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: reader.Value = json.load(handle)
    except (OSError, ValueError):
        return None
    return reader.as_block(loaded)


def _passes_of(record: reader.Block) -> list[reader.Block]:
    taken = reader.as_blocks(record.get("passes"))
    checks = [reader.as_block(one) for one in reader.as_block(record.get("checks")).values()]
    spent = [one["seconds"] for one in checks if "reused" not in one and "seconds" in one]
    summed = (None if any("again" in one for one in checks) else
              round(sum(one for one in spent if isinstance(one, (int, float))), 1))
    return [{"head": record.get("head"), "taken": one.get("taken"), "ran": one.get("ran"),
             "reused": one.get("reused", 0), "left_out": one.get("left_out", 0),
             "check_seconds": one.get("check_seconds", summed if len(taken) == 1 else None),
             "seconds": one.get("seconds"), "selection": "left_out" in one,
             selecting.RADIUS: one.get(selecting.RADIUS)} for one in taken]


def _middle(passes: list[reader.Block], key: str) -> float | None:
    held = [float(one) for one in (each[key] for each in passes) if isinstance(one, (int, float))]
    return round(statistics.median(held), 1) if held else None


def _when(one: reader.Block) -> str:
    return reader.as_text(one.get("taken"))


def figures(resolved: reader.Config, root: str) -> reader.Block:
    directory = _store(resolved, root)
    names = sorted(os.listdir(directory)) if os.path.isdir(directory) else []
    records = [_loaded(os.path.join(directory, name)) for name in names if RECORD.fullmatch(name)]
    passes = sorted((one for record in records if record for one in _passes_of(record)), key=_when)
    unread = sorted({reader.as_text(one["head"]) for one in passes if not one["selection"]})

    worked_out = selecting.at_today(resolved, root, f"{REMOTE}/HEAD")
    with ThreadPoolExecutor(_at_once()) as pool:
        radii = dict(zip(unread, pool.map(worked_out, unread)))
    each: list[reader.Block] = [
        one if one["selection"] else {
            **one, selecting.RADIUS: radii[reader.as_text(one["head"])]} for one in passes]
    groups: dict[tuple[bool, str], list[reader.Block]] = {}
    for one in each:
        groups.setdefault((one["selection"] is True,
                           reader.as_text(one[selecting.RADIUS] or "not read")), []).append(one)
    by_radius: list[reader.Value] = [
        {"selection": on, selecting.RADIUS: radius, "passes": len(held),
         "commits": len({reader.as_text(one["head"]) for one in held}),
         **{f"median_{key}": _middle(held, key) for key in (
             "ran", "reused", "left_out", "check_seconds", "seconds")}}
        for (on, radius), held in sorted(groups.items())]
    breaks: list[reader.Value] = []
    with contextlib.suppress(FileNotFoundError):
        with open(os.path.join(directory, BREAKS), encoding="utf-8") as handle:
            for line in handle:
                with contextlib.suppress(ValueError):
                    said: reader.Value = json.loads(line)
                    breaks.append(said)
    return {"kept_days": KEPT_DAYS, "by_radius": by_radius, "passes": [*each],
            "unread_records": sum(record is None for record in records),
            "first_red_on_the_base": breaks}


def _print(answer: reader.Block) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    no_checks: list[str] = []
    for name in ("plan", "run", "read", "report", "excuse", "figures"):
        command = sub.add_parser(name)
        command.add_argument("--root", default=None, help="the tree the change is in")
        command.add_argument("--skills-root", default=argparse.SUPPRESS)
        if name not in ("plan", "figures"):
            command.add_argument("--branch", default=None, metavar="B",
                                 help="the branch the push updates, where it is another one than "
                                      "the tree is on")
        if name == "run":
            command.add_argument("--check", action="append", default=no_checks, metavar="CHECK")
            command.add_argument("--in-a-clean-tree", action="store_true")
            command.add_argument("--timeout", type=float, default=None)
        if name == "excuse":
            command.add_argument("--check", required=True, metavar="CHECK")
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
        root = record_store.top(os.path.abspath(given or resolved.code_root))
        if chosen == "plan":
            branch, base, paths, unread = git_refs.change_in(root, REMOTE)
            if unread is not None:
                raise Unreadable(f"{unread} ({CITATION}).")
            reading = (_reading(resolved, root, branch, base, "HEAD")
                       if record_store.binding(root, record_store.config_digest(resolved))["worktree"]
                       == CLEAN else None)
            _print({"runs_here": resolved.run_checks_locally(), "branch": branch, "base": base,
                    "checks": [*planned(resolved, branch, base, paths, reading)]})
            return 0
        if chosen == "figures":
            _print(figures(resolved, root))
            return 0
        if not resolved.run_checks_locally():
            off = (f"This project runs no check on this machine before a push "
                   f"(`{reader.RUN_CHECKS_LOCALLY}: false`, {CITATION}); the code host's runs answer.")
            print(off) if chosen == "report" else _print({"reply": [off]})
            return 0
        onto = _arg(args, "branch")
        if chosen == "excuse":
            answer, status = excuse(resolved, root, _arg(args, "check") or "", onto=onto)
            _print(answer)
            return status
        names: list[str] = []
        if chosen == "run":
            listed: object = args.check
            names = [str(name) for name in listed] if isinstance(listed, list) else []
            limit: object = args.timeout
            clean: object = args.in_a_clean_tree
            answer = run(resolved, root, names, clean is True,
                         limit if isinstance(limit, float) else None, onto=onto)
        else:
            answer = _now(resolved, root, onto)
        if chosen == "report":
            print("\n".join(report(answer)))
            return 0
        whole = status_of(answer)
        lines: list[reader.Value] = []
        if chosen == "run" and names:
            answer = of_the_named(answer, names)
            lines = [f"Not started by this push: {_names(check)}: {check.get('why')}."
                     for check in in_state(answer, NOT_STARTED)]
            if status_of(answer) == 0 and whole != 0:
                lines.append(f"Only the checks named were read. The push still waits for the "
                             f"others: `{COMMAND} run` without `--check` ({CITATION}).")
        _print({"branch": answer["branch"], "head": answer["head"], "record": answer["record"],
                "pass": answer.get("pass"), "reply": [*report(answer), *lines]})
        return status_of(answer)
    except base_conflict.Conflicts as error:
        _print({"conflicts": [*error.reading.files],
                "reply": [base_conflict.said(error.reading, "The local pass")]})
        return base_conflict.ENDED
    except LocalCheckError as error:
        _print({"reply": [str(error)]})
        return 1
    except (reader.ConfigError, git_refs.ClaimError, Unreadable, record_store.Unreadable,
            OSError) as error:
        print(str(error), file=sys.stderr)
        return 2


ON_EVERY_CHANGE: list[reader.Value] = ["pull_request -> *", "push -> main"]


def a_check(workflow: str, command: str | None, **more: reader.Value) -> reader.Block:
    entry: reader.Block = {"workflow": workflow, "triggers": ON_EVERY_CHANGE, **more}
    if command is not None:
        entry["mirrors"] = command
    return entry


def in_repository(root: str, *args: str) -> str:
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def write_in(root: str, name: str, text: str) -> None:
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def commit_in(root: str, name: str, text: str) -> str:
    write_in(root, name, text)
    in_repository(root, "add", "-A")
    in_repository(root, "commit", "-qm", name)
    return in_repository(root, "rev-parse", "HEAD")


def a_project(where: str, checks: list[reader.Block], host: reader.Block | None = None,
              more: reader.Block | None = None, files: dict[str, str] | None = None) -> str:
    os.makedirs(where, exist_ok=True)
    published = os.path.join(where, "published.git")
    root = os.path.join(where, "project")
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", published], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", root], check=True)
    for name, value in (("user.email", "suite"), ("user.name", "suite"),
                        ("commit.gpgsign", "false"), ("remote.origin.url", published),
                        ("remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")):
        in_repository(root, "config", name, value)
    example = os.path.join(HERE, "..", "config", "examples", "none.yaml")
    with open(example, encoding="utf-8") as handle:
        loaded = {**reader.load_text(handle.read(), root).data}
    loaded["host"] = {**reader.as_block(loaded.get("host")), "repo": "OWNER/REPO",
                      "checks": [*checks], **(host or {})}
    loaded.update(more or {})
    write_in(root, ".claude/mjolnir.yaml", json.dumps(loaded, indent=2))
    for name, text in (files or {}).items():
        write_in(root, name, text)
    commit_in(root, "app/core.txt", "sound\n")
    in_repository(root, "push", "-q", "origin", "main")
    in_repository(root, "remote", "set-head", "origin", "main")
    in_repository(root, "checkout", "-q", "--no-track", "-b", "feature/1-a-change")
    return root


REGISTER = "suite/register.md"
A_ROW = "- `judged/thing.src`: moved, and nothing drives it end to end."


def a_project_with_the_installed_checks(where: str) -> str:
    import yaml  # noqa: PLC0415

    root = a_project(where, [], more={
        "e2e_register": {
            "carrier": "file", "suite": "suite", "cases": "*.case", "register": REGISTER,
            "heading": "Coverage", "exemptions": "Not covered", "judged": ["judged"]},
        "documents": {
            "carrier": "list", "files": ["docs/**/*.md"], "entry_points": ["docs/a.md"],
            "graph": [{"document": "docs/a.md", "may_name": [], "derived_from": []}],
            "forbidden": [], "quoted": [],
            "budget": {"chars_per_token": 4, "baseline": [], "classes": [
                {"name": "document", "files": ["docs/**/*.md"], "lines": 9, "tokens": 90}]}},
    }, files={
        "docs/a.md": "# A document\n",
        "suite/first.case": "the first case\n",
        REGISTER: "# Register\n\n## Coverage\n\n| group | case |\n|---|---|\n"
                  "| the first | `suite/first.case` |\n\n## Not covered\n\n- nothing yet.\n",
        "judged/thing.src": "the behaviour\n"})
    in_repository(root, "checkout", "-q", "main")
    write_in(root, ".claude/mjolnir.yaml",
             yaml.safe_dump(reader.load(root).data, sort_keys=False, allow_unicode=True))
    subprocess.run([sys.executable, os.path.join(HERE, "install.py"), "install",
                    "--skills-root", root], capture_output=True, text=True, check=True)
    commit_in(root, "app/installed.txt", "the checks\n")
    in_repository(root, "push", "-q", "origin", "main")
    in_repository(root, "checkout", "-q", "-B", "feature/1-a-change", "main")
    return root


def write_the_row(root: str) -> None:
    with open(os.path.join(root, REGISTER), encoding="utf-8") as handle:
        text = handle.read()
    commit_in(root, REGISTER, text.replace("- nothing yet.", A_ROW))


class Check(Protocol):
    def __call__(self, name: str, ok: bool, detail: object = "", /) -> None: ...


FENCED = re.compile(r"^ *```[^\n]*\n(.*?)^ *```", re.M | re.S)


def figures_cases(check_that: Check, scratch: str) -> None:
    root = a_project(os.path.join(scratch, "figures"), [a_check("Sound", "true")], more={
        "levels": {"radius": {"mode": "read", "guarded": ["guard.txt"], "irreversible": [],
                              "uncounted": [".claude/**"], "dependents": {"small": 1, "large": 9}}}},
        files={"guard.txt": "", "one.txt": "", "two.txt": "one.txt\n", "three.txt": "one.txt\n"})
    resolved = reader.load(root)
    directory = _store(resolved, root)
    os.makedirs(directory)

    def keep(name: str, checks: dict[str, float], *passes: reader.Block) -> str:
        in_repository(root, "checkout", "-q", "-B", "feature/1-a-change", "main")
        head = commit_in(root, name, "a change\n")
        _written_whole(os.path.join(directory, f"{head}-{CLEAN[:12]}.json"), {
            "head": head, "checks": {key: {"seconds": spent} for key, spent in checks.items()},
            "passes": [*passes]})
        return head

    before: reader.Block = {"ran": 2, "seconds": 9.0, "taken": "2001-01-01T00:00:00Z"}
    keep("guard.txt", {"a": 1.5, "b": 2.0}, before)
    keep("one.txt", {"a": 4.0}, {**before, "check_seconds": 5.0})
    keep("app/lone.txt", {"a": 4.0}, before, before)
    for radius in ("small", "medium", "large"):
        keep(f"app/{radius}.txt", {}, {**before, "check_seconds": 3.0, "radius": radius,
                                       "left_out": 7, "reused": 1, "ran": 1})
    repeated: reader.Block = {"checks": {"a": {"seconds": 1.0, "again": True}},
                              "passes": [before]}
    check_that("a pass kept without its seconds, one check of which ran twice, gives none",
               _passes_of(repeated)[0]["check_seconds"] is None, _passes_of(repeated))
    broke: reader.Block = {"check": "Sound", "commit": "c"}
    write_in(directory, BREAKS, json.dumps(broke) + "\ncut short")
    write_in(directory, f"{'0' * 40}-{'0' * 12}.json", "not a record")
    found = figures(resolved, root)
    read = {(one["selection"], one["radius"]): (one["passes"], one["median_ran"],
                                                one["median_check_seconds"])
            for one in reader.as_blocks(found["by_radius"])}
    check_that("the figures give checks and seconds by radius, before the setting and with it",
               read == {(False, "large"): (1, 2.0, 3.5), (False, "medium"): (1, 2.0, 5.0),
                        (False, "small"): (2, 2.0, None), (True, "small"): (1, 1.0, 3.0),
                        (True, "medium"): (1, 1.0, 3.0), (True, "large"): (1, 1.0, 3.0)}, read)
    check_that("with the checks first seen red on the base, and the records not read counted",
               found["first_red_on_the_base"] == [broke]
               and found["unread_records"] == 1, found)


def queued_here(repository: str, check_that: Check) -> None:
    config = reader.load(repository)
    entry = next((one for one in exclusive.resources_here(config)
                  if one.get("shared_as") == "local-checks"), None)
    check_that("this repository keeps one line for the full pass", entry is not None)
    if entry is None:
        return
    launchers = spend.launchers_of(config)
    plugin = os.path.dirname(HERE)
    written = [
        line.strip()
        for beneath in ("skills", os.path.join("config", "schema"))
        for at, _directories, names in os.walk(os.path.join(plugin, beneath))
        for name in names if name.endswith(".md")
        for block in FENCED.finditer(pathlib.Path(at, name).read_text(encoding="utf-8"))
        for line in str(block[1]).replace("\\\n", " ").splitlines()
        if COMMAND in line and "run" in line.split() and "--check" not in line]
    check_that("the command lines the roles write for the pass are found", bool(written))
    pinned = pathlib.Path(repository, ".python-version").read_text(encoding="utf-8").strip()
    script = f"/a/plugin/scripts/{COMMAND}"
    for command in [*written,
                    *(f"{python} {script} run"
                      for python in ("python3", "/a/shims/python3", f"python{pinned}")),
                    f"python3 {script} --skills-root /a/tree run",
                    f"python3 {script} run --root . > /a/log 2>&1",
                    f"cd /a/tree && python3 {script} run --root .",
                    f'python3 "$(git rev-parse --show-toplevel)/scripts/{COMMAND}" run',
                    f'python3 {script} --skills-root "$(pwd)" run',
                    f"python3 {script} --skills-root=$(pwd) run"]:
        check_that(f"a full pass takes a place in the line: {command}",
                   exclusive.claims(entry, command, launchers))
    for command in [f"python3 {script} run --check Sound",
                    f"python{pinned} {script} run --root . --check=Sound",
                    f"python3 {script} --skills-root /a/tree run --check Sound",
                    f'python3 "$(pwd)/scripts/{COMMAND}" run --check Sound',
                    *(f"python3 {script} {word}"
                      for word in ("plan", "read", "report", "--self-test")),
                    f'python3 {script} excuse --check "Deploy background run"',
                    f"grep -rn '{COMMAND} run' docs",
                    f"python3 /a/plugin/scripts/save.py keep --note '{COMMAND} run was green'"]:
        check_that(f"and this takes none: {command}",
                   not exclusive.claims(entry, command, launchers))


def of_one_place(pattern: str, ttl: int) -> reader.Block:
    return {
        "kind": "in_place", "work_in_shared_checkout": None, "parallel_trees": False,
        "tree_dir": None, "mechanics": None, "regenerable": None,
        "exclusive_resources": [{
            "name": "the one place", "cap": 1, "subject": "call",
            "claimed_by": [{"command": "sh", "args_match": pattern}], "ttl": ttl,
            "wait_up_to": 2}]}


def conflict_cases(check_that: Check, scratch: str) -> None:
    import _planted_bases as planted  # noqa: PLC0415

    def ended(name: str, command: str, prepared: str | None = None,
              landing: str = "app/core.txt") -> tuple[str, str, str]:
        where = os.path.join(scratch, name)
        pid = os.path.join(where, "pid")
        lands = os.path.join(where, "lands.sh")
        root = a_project(where, [a_check("Sound", command.format(lands=lands))],
                         host={"local_environment": f"sh {lands}"} if prepared else None,
                         more={"branch_model": of_one_place("lands\\.sh", 600)})
        commit_in(root, "app/core.txt", "sound, and mine\n")
        push = planted.ready_to_land(root, os.path.join(where, "other"), landing, "theirs\n")
        write_in(where, "lands.sh", f"echo $$ > {pid}\n{push}\nsleep 30\n")
        return root, pid, where

    def told(root: str, *more: str) -> tuple[int, reader.Block]:
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            status = main(["--skills-root", root, "run", *more])
        answer: reader.Value = json.loads(printed.getvalue())
        return status, reader.as_block(answer)

    with planted.read_at_once():
        for name, when, command, prepared, more in (
                ("conflict-in-a-check", "during a check", "sh {lands}", None, ()),
                ("conflict-in-a-clone", "during a check in a clean tree", "sh {lands}", None,
                 ("--in-a-clean-tree",)),
                ("conflict-in-prepare", "while it was prepared", "true", "sh {lands}", ())):
            root, pid, _where = ended(name, command, prepared)
            resolved = reader.load(root)
            directory, on = _store(resolved, root), in_repository(root, "branch", "--show-current")
            os.makedirs(directory, exist_ok=True)
            _count_pass(directory, on, True)
            began = time.monotonic()
            status, answer = told(root, *more)
            said = " ".join(reader.as_texts(answer.get("reply")))
            check_that(f"a conflict that arrives {when} ends the pass with its own exit",
                       status == base_conflict.ENDED and answer.get("conflicts") == ["app/core.txt"]
                       and "app/core.txt" in said and time.monotonic() - began < 25, (status, said))
            check_that(f"with no process left {when}", not planted.is_running(pid))
            places = Places(resolved, root)
            check_that(f"its place is free again {when}", places.store is not None
                       and not leases.live_leases(places.store, time.time()))
            now = _now(resolved, root)
            kept = load_record(reader.as_text(now["record"]), now)
            check_that(f"no pass is kept, and the failing passes are counted as before {when}",
                       not kept.get("passes") and not in_state(now, FAILED, PASSED)
                       and on == now["branch"] and failing_passes(directory, on) == 1, kept)
            status, _answer = told(root)
            check_that(f"a pass on a branch in conflict is not begun, after one ended {when}",
                       status == base_conflict.ENDED)

        root, _pid, where = ended("a-clean-merge", "sh {lands}", landing="app/beside.txt")
        lands = os.path.join(where, "lands.sh")
        write_in(where, "lands.sh", pathlib.Path(lands).read_text(encoding="utf-8").replace(
            "sleep 30", "sleep 1"))
        status, answer = told(root)
        check_that("a base that moved with no conflict ends nothing", status == 0, answer)

        root, _pid, where = ended("in-an-edit", "sh {lands}")
        in_repository(root, "reset", "-q", "--hard", "HEAD~1")
        write_in(root, "app/core.txt", "sound, and edited\n")
        status, answer = told(root, "--check", "Sound")
        check_that("a pass over work not committed ends on a conflict that is in that work alone",
                   status == base_conflict.ENDED and answer.get("conflicts") == ["app/core.txt"]
                   and _uncommitted(root) == ["app/core.txt"], answer)

        root, _pid, where = ended("with-no-remote", "true")
        in_repository(root, "config", "remote.origin.url", os.path.join(where, "not-there"))
        with contextlib.redirect_stderr(io.StringIO()) as unread:
            status, answer = told(root)
        check_that("a pass whose base cannot be read goes on, and says so",
                   status == 0 and "could not be read" in unread.getvalue(),
                   (status, answer, unread.getvalue()))

        root, _pid, where = ended("in-a-merge", "sleep 1")
        subprocess.run(["sh", "-c", pathlib.Path(where, "lands.sh").read_text(encoding="utf-8")
                        .replace("sleep 30", "")], check=True)
        in_repository(root, "fetch", "-q", "origin")
        merging = subprocess.run(["git", "-C", root, "merge", "origin/main"], capture_output=True,
                                 check=False)
        write_in(root, "app/core.txt", "sound, mine and theirs\n")
        status, answer = told(root, "--check", "Sound")
        check_that("one check taken while a merge is in progress runs to its end",
                   merging.returncode != 0 and status == 0, answer)


def self_test() -> int:
    failures = 0

    def check_that(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def states(answer: reader.Block) -> dict[str, str]:
        return {_names(check): reader.as_text(check.get("state"))
                for check in reader.as_blocks(answer.get("checks"))}

    def why(answer: reader.Block, workflow: str) -> str:
        return next((str(check.get("why")) for check in reader.as_blocks(answer.get("checks"))
                     if _names(check) == workflow), "")

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answered = call()
        except (LocalCheckError, Unreadable) as error:
            return fragment in str(error), str(error)
        return False, f"not refused: {answered!r}"

    print(f"Holding the checks a push starts, run here before it ({CITATION}):")
    repository = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    if os.path.exists(os.path.join(repository, reader.CONFIG_PATH)):
        queued_here(repository, check_that)
    with tempfile.TemporaryDirectory() as made:
        scratch = os.path.realpath(made)
        figures_cases(check_that, scratch)
        conflict_cases(check_that, scratch)
        marker = os.path.join(scratch, "started")
        root = a_project(os.path.join(scratch, "one"), [
            a_check("Sound", "grep -q sound app/core.txt"),
            a_check("Same command", "grep -q sound app/core.txt"),
            a_check("Documents", "false", paths=["docs/**"]),
            a_check("Reads the change", f"touch {marker}", not_locally="it reads the open change"),
            a_check("Scenarios", f"echo every scenario > {marker}"),
            a_check("Paid", f"spend-money {marker}"),
            a_check("Absent tool", "a-tool-nobody-has --version"),
            a_check("Deploy", None),
        ], more={
            "test_tiers": {"carrier": "list", "tiers": [
                {"tier": "end_to_end", "needs": ["deploy"], "started": "automatic",
                 "selects": "every scenario", "workflow": "Scenarios"}]},
            "spend_guard": {"approval": "per_invocation", "deny": [
                {"command": "spend-money", "reason": "it bills an account"}]},
        })
        commit_in(root, "app/more.txt", "more\n")
        resolved = reader.load(root)
        check_that("the pass is on where the project states nothing",
                   resolved.run_checks_locally() is True)
        first = _now(resolved, root)
        check_that("before a pass, a check this push starts is not run yet and holds the push",
                   states(first)["Same command, Sound"] == MISSING and status_of(first) == 3,
                   states(first))
        taken = run(resolved, root, [])
        read = states(taken)
        check_that("a command two workflows mirror is run once and answers both",
                   read.get("Same command, Sound") == PASSED, read)
        check_that("a check whose path filter leaves the change out is not run and not missing",
                   read["Documents"] == NOT_STARTED
                   and not any("Documents" in line for line in report(taken)), read)
        check_that("an end-to-end suite and one that costs money are named and never started",
                   read["Scenarios"] == NOT_HERE and read["Paid"] == NOT_HERE
                   and not os.path.exists(marker), read)
        check_that("a check that reads the change is named with the reason the project states",
                   read["Reads the change"] == NOT_HERE
                   and any("Reads the change: it reads the open change" in line
                           for line in report(taken)), report(taken))
        check_that("a missing tool is named, and is no failure",
                   read["Absent tool"] == NOT_HERE
                   and "`a-tool-nobody-has` is not installed" in why(taken, "Absent tool"),
                   why(taken, "Absent tool"))
        check_that("a run with no local command is named",
                   read["Deploy"] == NOT_HERE and "no local command" in why(taken, "Deploy"))
        check_that("nothing not run here is reported as passed",
                   report(taken)[0].split(": ")[1].startswith("1."), report(taken)[0])
        check_that("and the push may go", status_of(taken) == 0)
        again = run(resolved, root, [])
        check_that("a result already green for this content is not taken again",
                   reader.as_block(again.get("pass")).get("ran") == 1, again.get("pass"))

        write_in(root, "app/core.txt", "broken\n")
        check_that("a whole pass over uncommitted edits is refused, naming them",
                   *refused(lambda: run(resolved, root, []), "app/core.txt"))
        edited = run(resolved, root, ["Sound"])
        check_that("one check is run on the edited tree and fails there",
                   states(edited)["Same command, Sound"] == FAILED, states(edited))
        check_that("and that answers for the edit alone, not for the commit",
                   states(_now(resolved, root))["Same command, Sound"] == PASSED)
        commit_in(root, "app/core.txt", "broken\n")
        moved = _now(resolved, root)
        check_that("an edit after a green pass makes it out of date",
                   states(moved)["Same command, Sound"] == MISSING and status_of(moved) == 3)
        write_in(root, "app/core.txt", "sound\n")
        behind = run(resolved, root, [], in_a_clean_tree=True)
        check_that("a pass in a clean tree reads the commit and not the edits",
                   states(behind)["Same command, Sound"] == FAILED, report(behind))
        in_repository(root, "checkout", "-q", "--", "app/core.txt")
        failed = run(resolved, root, [])
        check_that("a failure holds the push and is named with its command",
                   status_of(failed) == 1
                   and any("Failed here: Same command, Sound, `grep -q sound app/core.txt` exited 1"
                           in line for line in report(failed)), report(failed))
        run(resolved, root, [])
        third = run(resolved, root, [])
        check_that("three whole passes failing in a row are put to the person",
                   any("put the failure to the person" in line for line in report(third)),
                   report(third))
        check_that("an unknown check is refused by name",
                   *refused(lambda: run(resolved, root, ["No such"]), "No such"))

        def host(conclusion: str | None) -> Callable[[str, str, str],
                                                     tuple[list[reader.Block], str | None]]:
            listed: list[reader.Block] = [] if conclusion is None else [
                {"workflowName": "Sound", "status": "completed", "conclusion": conclusion}]
            return lambda _slug, _head, _root: (listed, None)

        answer, status = excuse(resolved, root, "Sound", host("success"))
        check_that("a check that passes at the base was broken by this change",
                   status == 1 and "this change broke it" in str(answer["reply"]), answer)

        shared: reader.Block = {"workflow": "A group", "triggers": ON_EVERY_CHANGE, "jobs": [
            {"job": "checks", reader.STEP: name, "mirrors": f"sh check.sh {name}"}
            for name in ("one", "two", "three")]}
        together = a_project(os.path.join(scratch, "together"), [shared], files={
            "check.sh": "test $1 = two && exit 0; echo $1 is broken; exit 1\n"})
        commit_in(together, "app/more.txt", "more\n")
        grouped = reader.load(together)
        both = run(grouped, together, [])
        check_that("two failures of one group are two failures, each under its own name",
                   states(both) == {"one": FAILED, "two": PASSED, "three": FAILED}
                   and [line.split(",")[0] for line in report(both) if "Failed here" in line]
                   == ["Failed here: one", "Failed here: three"], report(both))
        check_that("one check of a group is picked by its own name, and all by the group's",
                   [_names(one) for one in _wanted(reader.as_blocks(both["checks"]), ["three"])]
                   == ["three"]
                   and len(_wanted(reader.as_blocks(both["checks"]), ["A group"])) == 3)
        check_that("a failure is not excused for a group whose failed checks are several",
                   *refused(lambda: excuse(grouped, together, "A group", host("success")),
                            "Name one of them"))

        selected: list[reader.Value] = [
            {"trigger": "pull_request -> *", "paths": ["app/core.txt"]}, "push -> main"]
        by_radius = a_project(
            os.path.join(scratch, "selecting"),
            [a_check("Unmirrored", None, triggers=selected),
             a_check("Mirrored", "true", triggers=selected)],
            {"selection": {"mode": "radius", "watched_by_all": ["all.txt"],
                           "read_by_none": ["app/read-by-none.txt"]}},
            {"levels": {"radius": {"mode": reader.RADIUS_READ, "guarded": ["all.txt"],
                                  "irreversible": ["all.txt"]}}})
        resolved_there = reader.load(by_radius)
        for path, wanted in (("app/core.txt", [RUNS, NOT_HERE]), ("all.txt", [RUNS, NOT_HERE]),
                             ("app/read-by-none.txt", [LEFT_OUT, LEFT_OUT])):
            found = [one["answer"] for one in planned(
                resolved_there, "feature/1-a-change", "main", [path],
                {selecting.RADIUS: selecting.SMALL, selecting.BECAUSE: "planted"})]
            check_that(f"a change to {path} starts what watches it, with a local command or none",
                       found == wanted, found)

        by_jobs: reader.Block = {"workflow": "Jobs", "triggers": ON_EVERY_CHANGE, "jobs": [
            {"job": name, "mirrors": f"sh check.sh {name}"} for name in ("one", "three")]}
        unnamed_jobs = a_project(os.path.join(scratch, "by-jobs"), [by_jobs], files={
            "check.sh": "echo $1 is broken; exit 1\n"})
        commit_in(unnamed_jobs, "app/more.txt", "more\n")
        of_jobs = reader.load(unnamed_jobs)
        run(of_jobs, unnamed_jobs, [])
        def passed_there(_slug: str, _head: str,
                         _root: str) -> tuple[list[reader.Block], str | None]:
            return [{"workflowName": "Jobs", "conclusion": "success"}], None

        excused = [excuse(of_jobs, unnamed_jobs, "Jobs", passed_there)[1] for _each in range(2)]
        check_that("two failed jobs under one workflow's name are excused one after the other",
                   excused == [0, 0] and not in_state(_now(of_jobs, unnamed_jobs), FAILED), excused)

        def of_the_group(ended: str) -> Callable[[str, str, str],
                                                 tuple[list[reader.Block], str | None]]:
            return lambda _slug, _run, _root: ([{"name": "checks", "steps": [
                {"name": "one", "conclusion": ended}, {"name": "two", "conclusion": "failure"}]}],
                None)

        def in_the_group(_slug: str, _head: str, _root: str) -> tuple[list[reader.Block], str | None]:
            return [{"workflowName": "A group", "databaseId": 7, "conclusion": "failure"}], None

        answer, status = excuse(grouped, together, "one", in_the_group,
                                jobs=of_the_group("failure"))
        check_that("one red on the host at the base is read off its own step",
                   status == 1 and "real defect" in str(answer["reply"]), answer)
        check_that("and one skipped there excuses nothing",
                   *refused(lambda: excuse(grouped, together, "one", in_the_group,
                                           jobs=of_the_group("skipped")), "not known"))
        answer, status = excuse(grouped, together, "one", in_the_group,
                                jobs=of_the_group("success"))
        check_that("one green there is the machine's, though its group is red",
                   status == 0 and states(_now(grouped, together))["one"] == NOT_HERE, answer)
        def before_the_grouping(_slug: str, _head: str,
                                _root: str) -> tuple[list[reader.Block], str | None]:
            return [{"workflowName": "three", "conclusion": "success"}], None

        answer, status = excuse(grouped, together, "three", before_the_grouping)
        check_that("a base from before the grouping is read by the check's own workflow",
                   status == 0, answer)

        machine = a_project(os.path.join(scratch, "machine"), [
            a_check("Sound", "sh check.sh")], files={"check.sh": "echo wrong version; exit 1\n"})
        commit_in(machine, "app/more.txt", "more\n")
        ill = reader.load(machine)
        run(ill, machine, [])
        answer, status = excuse(ill, machine, "Sound", host("failure"))
        check_that("one red at the base on the host too is a defect to fix",
                   status == 1 and "real defect" in str(answer["reply"]), answer)
        check_that("one the host has no run of at the base is not excused",
                   *refused(lambda: excuse(ill, machine, "Sound", host(None)), "not known"))
        write_in(machine, "note.txt", "not part of the push\n")
        answer, status = excuse(ill, machine, "Sound", host("success"))
        os.unlink(os.path.join(machine, "note.txt"))
        after = _now(ill, machine)
        check_that("one red here at the base and green on the host is the machine's, edits or none",
                   status == 0 and states(after)["Sound"] == NOT_HERE and status_of(after) == 0
                   and "wrong version" in why(after, "Sound"), report(after))
        check_that("and the next pass over that commit leaves it excused",
                   states(run(ill, machine, []))["Sound"] == NOT_HERE, report(_now(ill, machine)))

        for name, command, said in (
                ("a wrong language version", "echo needs version 9 >&2; exit 2", "needs version 9"),
                ("a preparation that prints no directory", "echo nowhere", "printed no directory")):
            unready = a_project(os.path.join(scratch, name.replace(" ", "-")),
                                [a_check("Sound", "true")], host={"local_environment": command})
            commit_in(unready, "app/more.txt", "more\n")
            told = run(reader.load(unready), unready, [])
            check_that(f"{name} names every check as not run, with what it printed",
                       states(told)["Sound"] == NOT_HERE and said in why(told, "Sound")
                       and status_of(told) == 0, report(told))
        compound = a_project(os.path.join(scratch, "compound"), [
            a_check("Compound", "cd app && a-tool-nobody-has --version")])
        commit_in(compound, "app/more.txt", "more\n")
        told = run(reader.load(compound), compound, [])
        check_that("a tool missing behind another command is named as missing, not as a failure",
                   states(told)["Compound"] == NOT_HERE
                   and "a-tool-nobody-has" in why(told, "Compound"), report(told))

        made_there = a_project(os.path.join(scratch, "made-there"), [
            a_check("Its own tool", ". ./env.sh && set_up_there")],
            files={"env.sh": "set_up_there() { return 1; }\n"})
        commit_in(made_there, "app/more.txt", "more\n")
        told = run(reader.load(made_there), made_there, [])
        check_that("a tool the command itself sets up is not missing, and its failure holds the push",
                   states(told)["Its own tool"] == FAILED and status_of(told) == 1, report(told))

        flag = os.path.join(scratch, "nothing-can-be-prepared")
        kept_red = a_project(os.path.join(scratch, "kept-red"), [
            a_check("Sound", "grep -q sound app/core.txt")],
            host={"local_environment": f"test ! -e {flag} && echo {scratch}"})
        commit_in(kept_red, "app/core.txt", "broken\n")
        reads_red = reader.load(kept_red)
        first_red = in_state(run(reads_red, kept_red, []), FAILED)[0]
        bound = record_store.binding(kept_red, record_store.config_digest(reads_red))
        for state in (STARTED, WAITING):
            _keep(record_path(reads_red, kept_red, bound), bound, reader.as_text(first_red["key"]),
                  {"state": state, "workflows": first_red["workflows"],
                   "command": first_red["command"]})
        check_that("a failed check started again and never ended holds the push as unfinished",
                   status_of(_now(reads_red, kept_red)) == 3, report(_now(reads_red, kept_red)))
        write_in(scratch, "nothing-can-be-prepared", "")
        told = run(reader.load(kept_red), kept_red, [])
        check_that("a failure kept for a commit outlives a later pass that could prepare nothing",
                   states(told)["Sound"] == FAILED and status_of(told) == 1, report(told))

        elsewhere = a_project(os.path.join(scratch, "elsewhere"), [
            a_check("Main only", "true", triggers=["push -> main"])])
        commit_in(elsewhere, "app/more.txt", "more\n")
        in_repository(elsewhere, "checkout", "-q", "--detach")
        check_that("a tree on no branch is told which branch the push updates",
                   *refused(lambda: run(reader.load(elsewhere), elsewhere, []), "is on no branch"))
        check_that("and the checks that push starts are the named branch's",
                   states(run(reader.load(elsewhere), elsewhere, [], onto="main"))
                   == {"Main only": PASSED})
        write_in(elsewhere, "app/more.txt", "an edit\n")
        check_that("one check is run for the named branch on an edited tree too",
                   states(run(reader.load(elsewhere), elsewhere, ["Main only"], onto="main"))
                   == {"Main only": PASSED})

        counted = a_project(os.path.join(scratch, "counted"), [
            a_check("Counted", "echo executed 4"), a_check("Uncounted", "echo done"),
            a_check("None ran", "echo executed 0")])
        commit_in(counted, "app/more.txt", "more\n")
        counts_kept = reader.load(counted)
        run(counts_kept, counted, [])
        path = record_path(counts_kept, counted, record_store.binding(
            counted, record_store.config_digest(counts_kept)))

        def recorded() -> dict[str, reader.Block]:
            with open(path, encoding="utf-8") as handle:
                kept: object = json.load(handle)
            entries = reader.as_block(reader.as_block(reader.as_value(kept)).get("checks"))
            return {_names(entry): entry for entry in map(reader.as_block, entries.values())}

        check_that("a pass keeps the count each check printed, none and zero apart",
                   {name: entry.get("executed") for name, entry in recorded().items()}
                   == {"Counted": 4, "Uncounted": None, "None ran": 0}, recorded())
        with open(path, encoding="utf-8") as handle:
            was_kept: object = json.load(handle)
        older = reader.as_block(reader.as_value(was_kept))
        for entry in reader.as_block(older["checks"]).values():
            reader.as_block(entry).pop("executed", None)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(older, handle)
        once = reader.as_block(run(counts_kept, counted, []).get("pass")).get("ran")
        check_that("a record kept before counts were is taken again once, and then stands",
                   (once, reader.as_block(run(counts_kept, counted, []).get("pass")).get("ran"))
                   == (3, 0) and recorded()["Counted"].get("executed") == 4, once)

        def still_running(noted: str) -> bool:
            until = time.monotonic() + 5
            with open(noted, encoding="utf-8") as handle:
                number = int(handle.read())
            while time.monotonic() < until:
                try:
                    os.kill(number, 0)
                except ProcessLookupError:
                    return False
                time.sleep(0.05)
            os.kill(number, signal.SIGKILL)
            return True

        noted = os.path.join(scratch, "left-behind")
        leaves = a_project(os.path.join(scratch, "leaves"), [a_check("Leaves one", "sh leaves.sh")],
                           files={"leaves.sh": f"sleep 60 >/dev/null 2>&1 &\necho $! > {noted}\n"})
        commit_in(leaves, "app/more.txt", "more\n")
        check_that("what a check started in the background ends with it",
                   states(run(reader.load(leaves), leaves, []))["Leaves one"] == PASSED
                   and not still_running(noted))
        hangs = a_project(os.path.join(scratch, "hangs"), [a_check("Sound", "true")],
                          host={"local_environment": "sh hangs.sh; echo done"},
                          files={"hangs.sh": f"echo $$ > {noted}\nexec sleep 60\n"})
        bound_seconds = PREPARE_SECONDS
        setattr(sys.modules[__name__], "PREPARE_SECONDS", 1)
        try:
            _told, unprepared = prepare(reader.load(hangs), hangs, hangs)
        finally:
            setattr(sys.modules[__name__], "PREPARE_SECONDS", bound_seconds)
        check_that("a preparation that does not finish is ended with all it started",
                   "did not finish" in (unprepared or "") and not still_running(noted), unprepared)

        tools = os.path.join(scratch, "tools")
        write_in(tools, "a-prepared-tool", "#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(tools, "a-prepared-tool"), 0o755)
        ready = a_project(os.path.join(scratch, "ready"), [a_check("Sound", "a-prepared-tool")],
                          host={"local_environment": f"echo installing; echo {tools}"})
        commit_in(ready, "app/more.txt", "more\n")
        check_that("a prepared directory is where a check finds its tool",
                   states(run(reader.load(ready), ready, []))["Sound"] == PASSED)

        apart = a_project(os.path.join(scratch, "apart"), [
            a_check("Apart", 'test -z "$CLAUDE_CODE_SESSION_ID$CLAUDE_PROJECT_DIR"')])
        commit_in(apart, "app/more.txt", "more\n")
        session_said = {"CLAUDE_CODE_SESSION_ID": "a-session", "CLAUDE_PROJECT_DIR": apart}
        before = {name: os.environ.get(name) for name in session_said}
        os.environ.update(session_said)
        try:
            unnamed = run(reader.load(apart), apart, [])
        finally:
            for name, value in before.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
        check_that("a check is started without the variables that name this session",
                   states(unnamed)["Apart"] == PASSED, report(unnamed))

        slow = a_project(os.path.join(scratch, "slow"), [
            a_check("Slow", "sleep 30"),
            a_check("Quick", "true")])
        commit_in(slow, "app/more.txt", "more\n")
        timed = run(reader.load(slow), slow, [], timeout=4)
        check_that("a check that did not finish is not passed and holds the push",
                   states(timed) == {"Slow": STARTED, "Quick": PASSED} and status_of(timed) == 3,
                   states(timed))
        caller = subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), "--skills-root", slow, "run"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=slow)
        held = record_path(reader.load(slow), slow,
                           {"head": record_store.head(slow), "worktree": CLEAN})

        def slow_is_held() -> bool:
            with contextlib.suppress(OSError, ValueError):
                with open(held, encoding="utf-8") as handle:
                    kept: object = json.load(handle)
                checks = reader.as_block(reader.as_block(reader.as_value(kept)).get("checks"))
                return reader.as_block(checks.get("|sleep 30")).get("pid") == caller.pid
            return False

        until = time.monotonic() + 120
        while time.monotonic() < until and not slow_is_held():
            time.sleep(0.05)
        caller.terminate()
        caller.wait(timeout=20)
        check_that("a stopped pass leaves its check read as not finished",
                   states(_now(reader.load(slow), slow))["Slow"] == STARTED)

        alone, met = os.path.join(scratch, "alone"), os.path.join(scratch, "met")
        crowded = a_project(os.path.join(scratch, "crowded"), [
            a_check("Holds it", f"mkdir {alone}; until [ -e {met} ]; do sleep 0.05; done; "
                                f"rmdir {alone}"),
            a_check("Needs it", f"if [ -e {met} ]; then sleep 1; exit 0; fi; "
                                f"until [ -e {alone} ]; do sleep 0.05; done; "
                                f"touch {met}; exit 1")])
        commit_in(crowded, "app/more.txt", "more\n")
        beside = run(reader.load(crowded), crowded, [], at_once=2, timeout=120)
        check_that("a check red only beside another is run alone and reported as such",
                   states(beside) == {"Holds it": PASSED, "Needs it": PASSED}
                   and any("only when run alone" in line and "Needs it" in line
                           for line in report(beside)), report(beside))
        took = {name: one["seconds"] for one in reader.as_blocks(beside["checks"])
                for name in reader.as_texts(one["names"])}
        summed = reader.as_block(beside["pass"])["check_seconds"]
        check_that("and its second run is counted once among the seconds of the checks",
                   all(isinstance(one, float) for one in (summed, *took.values()))
                   and float(str(summed)) <= (
                       float(str(took["Needs it"])) + 2 * float(str(took["Holds it"])) + 0.4),
                   (summed, took))

        times = os.path.join(scratch, "times")
        os.makedirs(times)
        one_place = of_one_place("hold\\.sh", 600)
        limited = a_project(os.path.join(scratch, "limited"), [
            a_check(f"Check {letter}", f"sh hold.sh {letter}") for letter in "abc"],
            more={"branch_model": one_place},
            files={"hold.sh": "date +%s.%N > " + times + "/$1.in\nmkdir " + times
                              + "/held || exit 1\nsleep 0.3\nrmdir " + times + "/held\n"})
        commit_in(limited, "app/more.txt", "more\n")
        bounded = reader.load(limited)
        orderly = run(bounded, limited, [], at_once=3)
        check_that("checks sharing a resource of one place never overlap, and all pass",
                   set(states(orderly).values()) == {PASSED}
                   and not any(check.get("again") for check in in_state(orderly, PASSED)),
                   report(orderly))
        places = Places(bounded, limited)
        check_that("and the pass gives its place back",
                   places.store is not None
                   and not leases.live_leases(places.store, time.time()))
        commit_in(limited, "app/more.txt", "still more\n")
        places.take("sh hold.sh elsewhere", "another check")
        waiting = run(bounded, limited, ["Check a"])
        places.give_all_back()
        check_that("a check that got no place is waiting, holds the push, and is not failed",
                   states(waiting)["Check a"] == WAITING and status_of(waiting) == 3
                   and any("not failed: Check a" in line for line in report(waiting)),
                   report(waiting))

        two_places: reader.Block = {**one_place, "exclusive_resources": [{
            "name": "two places", "cap": 2, "subject": "call",
            "claimed_by": [{"command": "sh", "args_match": "hold\\.sh"}], "ttl": 600,
            "wait_up_to": 2}]}
        alike = a_project(os.path.join(scratch, "alike"), [a_check("Check", "sh hold.sh")],
                          more={"branch_model": two_places})
        twice = Places(reader.load(alike), alike)
        both_held = [twice.take("sh hold.sh", root) for root in ("one root", "another root")]
        over = twice.take("sh hold.sh", "a third root")
        twice.give_back("sh hold.sh", "one root", ["sh hold.sh"])
        left = [] if twice.store is None else leases.live_leases(twice.store, time.time())
        twice.give_all_back()
        check_that("one command run in two roots holds a place for each, and ends giving back its own",
                   both_held == [None, None] and over is not None
                   and [lease.get("call") for _path, lease in left] == ["another root"],
                   (both_held, over, left))

        ran = os.path.join(scratch, "ran-with-the-setting-off")
        off = a_project(os.path.join(scratch, "off"), [a_check("Sound", f"touch {ran}")],
                        host={"run_checks_locally": False})
        commit_in(off, "app/more.txt", "more\n")
        declined = [subprocess.run(
            [sys.executable, os.path.abspath(__file__), *words, "--root", off, "--skills-root", off],
            capture_output=True, text=True, check=False)
            for words in (["run"], ["run", "--check", "Sound"], ["report"])]
        check_that("with the setting off nothing is run, whole or alone, and the answer says so",
                   [one.returncode for one in declined] == [0, 0, 0]
                   and all("before a push" in one.stdout for one in declined)
                   and not os.path.exists(ran), [one.stdout + one.stderr for one in declined])

        pair_of = a_project(os.path.join(scratch, "pair"), [
            a_check("Sound", "grep -q sound app/core.txt"), a_check("Other", "false")])
        commit_in(pair_of, "app/more.txt", "more\n")

        def exits(*words: str) -> tuple[int, str]:
            ended = subprocess.run(
                [sys.executable, os.path.abspath(__file__), "run", *words, "--root", pair_of,
                 "--skills-root", pair_of], capture_output=True, text=True, check=False)
            return ended.returncode, ended.stdout

        one_named = exits("--check", "Sound")
        check_that("one check run by name exits by its own result, and says the push still waits",
                   one_named[0] == 0 and "still waits for the others" in one_named[1], one_named)
        check_that("and one that fails exits as a failure", exits("--check", "Other")[0] == 1)

        two = a_project(os.path.join(scratch, "two"), [
            a_check(f"Check {number}", f"sleep 0.{number}") for number in range(1, 7)])
        commit_in(two, "app/more.txt", "more\n")
        pair = [subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), "--skills-root", two, "run"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=two) for _ in range(2)]
        for one in pair:
            one.wait(timeout=60)
        both = _now(reader.load(two), two)
        check_that("two passes at once leave one whole record",
                   set(states(both).values()) == {PASSED} and [one.returncode for one in pair]
                   == [0, 0], states(both))

        stated_base = os.environ.pop("GITHUB_BASE_REF", None)
        try:
            installed = a_project_with_the_installed_checks(os.path.join(scratch, "installed"))
            register, governed = "End-to-end coverage recorded", "Governed documents"
            commit_in(installed, "judged/thing.src", "moved\n")
            unwritten = run(reader.load(installed), installed, [])
            check_that("the installed register check fails here on a change nobody wrote down",
                       states(unwritten).get(register) == FAILED and status_of(unwritten) == 1
                       and any("judged/thing.src" in line for line in report(unwritten)),
                       report(unwritten))
            write_the_row(installed)
            sound = run(reader.load(installed), installed, [])
            check_that("with no base stated both installed checks pass here on a sound change",
                       states(sound) == {register: PASSED, governed: PASSED}
                       and status_of(sound) == 0, report(sound))

            in_repository(installed, "checkout", "-q", "-b", "release/x", "main")
            write_the_row(installed)
            in_repository(installed, "push", "-q", "origin", "release/x")
            in_repository(installed, "checkout", "-q", "--no-track", "-b", "feature/2-on-x")
            git_refs.record_base(installed, "feature/2-on-x", "release/x")
            commit_in(installed, "judged/thing.src", "moved on the release\n")
            for in_a_clone, tree in ((False, "the tree"), (True, "a clean tree")):
                on_x = run(reader.load(installed), installed, [register], in_a_clean_tree=in_a_clone)
                check_that(f"in {tree} the check reads the base the claim recorded",
                           states(on_x).get(register) == FAILED
                           and any("judged/thing.src" in line for line in report(on_x)),
                           report(on_x))
                commit_in(installed, "app/more.txt", f"after {tree}\n")

            with open(os.path.join(installed, ".claude/mjolnir.yaml"), encoding="utf-8") as handle:
                kept_config = handle.read()
            told_not_to: reader.Block = {**reader.load_text(kept_config, installed).data}
            for entry in reader.as_blocks(reader.as_block(told_not_to["host"])["checks"]):
                if entry["workflow"] == register:
                    entry[reader.NOT_LOCALLY] = "the project's own reason"
            commit_in(installed, ".claude/mjolnir.yaml", json.dumps(told_not_to, indent=2))
            named = run(reader.load(installed), installed, [])
            check_that("a register check the project says is not run here is named with the reason",
                       states(named) == {register: NOT_HERE, governed: PASSED}
                       and report(named)[0].split(": ")[1].startswith("1.")
                       and any("the project's own reason" in line for line in report(named)),
                       report(named))
        finally:
            if stated_base is not None:
                os.environ["GITHUB_BASE_REF"] = stated_base
    print(f"{failures} failed" if failures else "every case holds")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
