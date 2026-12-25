#!/usr/bin/env python3
"""Measure the figures a project holds a change to, and say whether one holds the merge.

The rule is `plugins/mjolnir/config/schema.md § 60`, which states it. It is not
restated here. The command and the limit are the project's: this module runs the
one, holds its figure to the other, and knows neither.

Usage:
    performance.py decide  --root DIR --base REF
                            which targets the change concerns, which spend, and what
                            the change loosens; nothing is run
    performance.py measure --root DIR --base REF [--target NAME]
                           [--spends NAME [--side head|base]] [--refused NAME]
                            run each concerned target not yet measured at this head,
                            and the starting commit on a miss; `--refused` runs nothing and
                            keeps the person's no to a target's cost
    performance.py read    --root DIR --base REF
                            the verdict from the record at this head
    performance.py comment --root DIR --base REF
                            the comment the merge is held to
    performance.py --self-test

`--skills-root` names where the configuration is read, the working directory by default.

Exit status: 0 nothing holds the merge, or `decide` and `comment` answered; 1 a
target holds it; 2 a reading could not be taken; 3 neither the head nor the
commit it started from states a target.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Callable, Iterator

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader of the surface
import figures  # noqa: E402 -- § 33's figure line and its bounds, never a second

CITATION = "§ 60"
SUBDIR = "performance"
CHECK = reader.PERFORMANCE_DONE
MARKER = "<!-- mjolnir:performance {head} {state} -->"
MARKER_LINE = re.compile(
    r"^<!-- mjolnir:performance (?P<head>[0-9a-f]{40}) (?P<state>clear|held) -->$")
CLEAR = "clear"
HELD = "held"
HEAD_SIDE = "head"
BASE_SIDE = "base"
MERGED = "merged"
RUNS_PORT = "host.runs.kind"
WHOLE_LOG = "10000000"
TEARDOWN_SECONDS = 600.0

MET = "met"
MISSED = "missed"
MISSED_BEFORE = "missed before the change too"
UNREAD = "unread"
NOT_TAKEN = "not yet taken"

# What the host's client puts before a line of a job's log: the job, the step and a
# time. The byte-order mark opens a step's first line.
LOG_PREFIX = re.compile(r"^[^\t]*\t[^\t]*\t\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ?")


class PerformanceError(Exception):
    """A reading this module could not take, so nothing is said about any target."""


class Unread(Exception):
    """One run that gave no figure: why, for the change, and the detail, for the session."""

    def __init__(self, why: str, detail: str = "") -> None:
        super().__init__(why)
        self.why = why
        self.detail = detail


HostRead = Callable[[str, list[str], "str | None"], reader.Block]


# --- the change ---------------------------------------------------------------


def _git(root: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", root, *args], capture_output=True, encoding="utf-8",
                          errors="surrogateescape", check=False)
    if done.returncode != 0:
        raise PerformanceError(
            f"`git {' '.join(args)}` failed in {root}: "
            f"{done.stderr.strip() or done.returncode} ({CITATION}).")
    return done.stdout


@dataclass(frozen=True)
class Change:
    """The change a target is read against: its head, where it started and what it touches."""

    root: str
    head: str
    base: str
    files: tuple[str, ...]


def one_tree(skills_root: str, change: Change) -> None:
    """Refuse a configuration read from another checkout of the change's own repository.

    Its targets would be that checkout's, and what the change loosens would go unnamed.
    """
    import ledger  # noqa: PLC0415 -- the guard imports this module on every shell call

    try:
        same = ledger.repository_key(skills_root) == ledger.repository_key(change.root)
    except (ledger.LedgerError, ledger.Unreadable):
        return
    if not same:
        return
    mine, its = (os.path.realpath(_git(one, "rev-parse", "--show-toplevel").strip())
                 for one in (skills_root, change.root))
    if mine != its:
        raise PerformanceError(
            f"the configuration is read in {mine} and the change is in {its}, two checkouts of "
            f"one repository: run this from the change's tree, or name it in --skills-root "
            f"({CITATION}).")


def change_at(root: str, base: str) -> Change:
    """The change checked out at `root`, against the ref it merges into."""
    head = _git(root, "rev-parse", "HEAD").strip()
    start = _git(root, "merge-base", base, "HEAD").strip()
    # ⛔ Without rename detection, so a file moved out of a target's paths is still named.
    listed = _git(root, "diff", "--name-only", "--no-renames", "--relative", "-z", start, head)
    return Change(os.path.abspath(root), head, start,
                  tuple(one for one in listed.split("\0") if one))


def targets(data: reader.Block) -> list[reader.Block]:
    """The targets a configuration states, in its order."""
    return reader.as_blocks(reader.as_block(data.get(reader.PERFORMANCE_KEY)).get("targets"))


def holds_the_merge(done: reader.Value) -> bool:
    """Whether a `done:` list carries the check before `merged`."""
    for entry in reader.as_blocks(done):
        if entry.get("check") == MERGED:
            return False
        if entry.get("check") == reader.PERFORMANCE_DONE:
            return True
    return False


def _base_data(resolved: reader.Config, change: Change) -> reader.Block:
    """The configuration at the commit the change started from, empty where there was none.

    A configuration in another repository than the change is one the change cannot
    alter, so it answers for both sides.
    """
    import ledger  # noqa: PLC0415 -- the guard imports this module on every shell call

    where = os.path.abspath(resolved.skills_root)
    try:
        same = ledger.repository_key(where) == ledger.repository_key(change.root)
    except (ledger.LedgerError, ledger.Unreadable):
        same = False
    if not same:
        return resolved.data
    path = f"./{reader.CONFIG_PATH}"
    if not _git(where, "ls-tree", "--name-only", change.base, "--", path).strip():
        return {}
    text = _git(where, "show", f"{change.base}:{path}")
    try:
        return reader.as_block(reader._load_yaml(text, f"{reader.CONFIG_PATH} at {change.base}"))
    except reader.ConfigError as error:
        raise PerformanceError(
            f"{error}; what the change loosens is unread ({CITATION}).") from None


# --- what a change loosens ------------------------------------------------------


def _limit(target: reader.Block, key: str) -> float | None:
    stated = target.get(key)
    return stated if isinstance(stated, (int, float)) and not isinstance(stated, bool) else None


def _shown(value: float) -> str:
    """A number whole, never rounded: a limit and a figure are read against each other."""
    return str(int(value)) if value == int(value) else repr(value)


def loosened(before: reader.Block, after: reader.Block) -> list[str]:
    """Every way the configuration `after` holds a change to less than `before` did."""
    lines: list[str] = []
    now = {reader.as_text(one.get("name")): one for one in targets(after)}
    for old in targets(before):
        name = reader.as_text(old.get("name"))
        new = now.get(name)
        if new is None:
            lines.append(f"`{name}` is no longer a target")
            continue
        for key, looser in (("max", 1), ("min", -1)):
            was, stands = _limit(old, key), _limit(new, key)
            if was is None:
                continue
            if stands is None:
                lines.append(f"`{name}` no longer has a `{key}`; it had {_shown(was)}")
            elif (stands - was) * looser > 0:
                lines.append(f"`{name}` has its `{key}` moved from {_shown(was)} to "
                             f"{_shown(stands)}")
        paths, narrower = reader.as_texts(old.get("paths")), reader.as_texts(new.get("paths"))
        if narrower and not paths:
            lines.append(f"`{name}` concerned every change and now concerns "
                         f"{', '.join(narrower)} alone")
        elif narrower and set(paths) - set(narrower):
            lines.append(f"`{name}` no longer concerns "
                         f"{', '.join(sorted(set(paths) - set(narrower)))}")
        if _blocks(old) and not _blocks(new):
            lines.append(f"`{name}` reported a miss as a block and now only reports it")
        moved = [key for key in ("command", "figure", "workflow", "against", "code_root")
                 if old.get(key) != new.get(key)]
        if moved:
            lines.append(f"`{name}` is measured another way: its "
                         f"{', '.join(f'`{key}`' for key in moved)} changed")
    if holds_the_merge(before.get("done")) and not holds_the_merge(after.get("done")):
        lines.append(f"the `{reader.PERFORMANCE_DONE}` check no longer stands before `{MERGED}`")
    return lines


def _blocks(target: reader.Block) -> bool:
    return target.get("on_miss") == reader.PERFORMANCE_BLOCK


# --- which targets the change concerns -------------------------------------------


def unconcerned(resolved: reader.Config, target: reader.Block, change: Change) -> str:
    """Why a target is not this change's business; empty where it is."""
    import ledger  # noqa: PLC0415 -- as above
    import merge_policy  # noqa: PLC0415 -- the one glob matcher

    named = target.get("code_root")
    if isinstance(named, str):
        own = resolved.root(named).code_root
        if ledger.repository_key(own) != ledger.repository_key(change.root):
            return f"it is measured in the `{named}` repository"
    globs = reader.as_texts(target.get("paths"))
    if globs and not any(merge_policy.glob(one).fullmatch(path)
                         for one in globs for path in change.files):
        return f"the change touches nothing under {', '.join(globs)}"
    return ""


def spends(resolved: reader.Config, target: reader.Block) -> list[str]:
    """What the project states a target's command costs, empty where it spends nothing."""
    import spend  # noqa: PLC0415 -- as above

    if target.get("workflow") is not None:
        return []
    found = spend.matches(reader.as_text(target.get("command")), spend.entries(resolved),
                          spend.launchers_of(resolved))
    return [reader.as_text(one["entry"].get("reason")) for one in found]


# --- one run ---------------------------------------------------------------------


def _end(group: int) -> None:
    """End what a command started and left; a group already gone, or only a zombie, is ended."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(group, signal.SIGKILL)


def run_command(command: str, cwd: str, seconds: float) -> str:
    """What the command printed on standard output, or `Unread` with why there is no figure.

    ⛔ A session of its own, ended whole: a time limit that stopped the shell alone
    would leave what it started running under the next measurement.
    """
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            process = subprocess.Popen(command, shell=True, cwd=cwd, stdin=subprocess.DEVNULL,
                                       stdout=out, stderr=err, start_new_session=True)
        except OSError as error:
            raise Unread("the command could not be started", str(error)) from None
        code: int | None = None
        try:
            code = process.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            pass
        finally:
            _end(process.pid)
            process.wait()
        out.seek(0)
        err.seek(0)
        printed = out.read().decode("utf-8", "replace")
        tail = "\n".join(err.read().decode("utf-8", "replace").splitlines()[-20:])
    if code is None:
        raise Unread(f"the command was stopped after {_shown(seconds / 60)} minutes", tail)
    if code != 0:
        raise Unread(f"the command exited {code}", tail)
    return printed


def figure_in(printed: str, name: str) -> float:
    """The named figure off a command's output, in § 33's form."""
    try:
        found = figures.parse(printed)
    except figures.Unreadable as error:
        raise Unread("the command printed something other than `<figure> <number>` lines",
                     str(error)) from None
    if name not in found:
        raise Unread(f"the command did not print `{name}`")
    return found[name]


def figure_in_log(text: str, name: str) -> float:
    """The named figure off a host log: the one line that is exactly the figure's."""
    found: list[str] = []
    for line in text.splitlines():
        match = reader.FIGURE_LINE.fullmatch(LOG_PREFIX.sub("", line).strip())
        if match is not None and match.group(1) == name:
            found.append(match.group(0))
    if len(found) != 1:
        raise Unread(f"the run's log prints `{name}` {len(found)} times, and once is a figure")
    return figure_in(found[0], name)


def _seconds(target: reader.Block) -> float:
    minutes = _limit(target, "timeout_minutes")
    return 60.0 * (minutes if minutes is not None else reader.PERFORMANCE_MINUTES)


def _refuse_live(resolved: reader.Config, target: reader.Block, command: str) -> None:
    """Refuse a run that would reach a live environment, before anything is sent."""
    import qa  # noqa: PLC0415 -- as above

    against = target.get("against")
    if against is not None:
        entry = next((one for one in reader.as_blocks(resolved.get("deploy"))
                      if one.get("name") == against), {})
        if entry.get("not_live") is not True:
            raise Unread(f"`{against}` is not stated `not_live: true`, so it is never measured")
    try:
        qa.refuse_live(resolved, command)
    except qa.QAError as error:
        raise Unread("the command would reach a live environment, so it was not run",
                     str(error)) from None


def _dirt(root: str) -> str:
    return _git(root, "status", "--porcelain", "--untracked-files=normal").strip()


@dataclass
class Copies:
    """The running copies one pass starts, each once, and what it could not stop."""

    resolved: reader.Config
    started: dict[str, list[reader.Block]]
    left: list[str]

    def services(self, tree: str, commit: str) -> list[reader.Block]:
        """The addresses the copy of `commit` answers on, started from `tree` where it is not up."""
        import try_it  # noqa: PLC0415 -- as above

        if tree not in self.started:
            try:
                answer = try_it.start(self.resolved, tree, commit)
            except try_it.TryItError as error:
                raise Unread("the running copy could not be started", str(error)) from None
            if answer["started"] is not True:
                raise Unread("the running copy did not come up",
                             "\n".join(reader.as_texts(answer.get("tail"))))
            self.started[tree] = reader.as_blocks(answer.get("services"))
        return self.started[tree]


def _placed(command: str, services: list[reader.Block]) -> str:
    import try_it  # noqa: PLC0415 -- as above

    placed = try_it.placed(command, services)
    if reader.TRY_IT_ADDRESS_PLACEHOLDER.search(placed):
        raise Unread("the command places the address of a service the copy does not state")
    return placed


def _served(resolved: reader.Config, name: str, head: str) -> None:
    """Hold an environment measured where it runs to serving exactly the change's head."""
    import verify  # noqa: PLC0415 -- as above

    try:
        served = verify.served_commit(resolved, name)
    except verify.CannotAnswer as error:
        raise Unread(f"which commit `{name}` serves could not be read", str(error)) from None
    if "unestablished" in served:
        raise Unread(f"which commit `{name}` serves could not be read", served["unestablished"])
    commit = served["commit"]
    if commit != head:
        raise Unread(f"`{name}` does not serve this commit", f"it serves {commit}")


def head_run(resolved: reader.Config, target: reader.Block, change: Change,
             copies: Copies) -> float:
    """The target's figure at the change's head, or `Unread`."""
    command, against = reader.as_text(target.get("command")), target.get("against")
    _refuse_live(resolved, target, command)
    dirt = _dirt(change.root)
    if dirt:
        raise Unread("the tree carries changes the commit does not", dirt)
    deployed = isinstance(against, str) and against != resolved.get(reader.TRY_IT_TARGET)
    if isinstance(against, str) and not deployed:
        command = _placed(command, copies.services(change.root, change.head))
        _refuse_live(resolved, target, command)
    if isinstance(against, str) and deployed:
        _served(resolved, against, change.head)
    printed = run_command(command, change.root, _seconds(target))
    if isinstance(against, str) and deployed:
        # ⛔ Read again: another commit put there during the run is what was measured.
        _served(resolved, against, change.head)
    return figure_in(printed, reader.as_text(target.get("figure")))


@contextlib.contextmanager
def _base_tree(change: Change, copies: Copies) -> Iterator[str]:
    """A throwaway checkout of the starting commit, removed however the run ends.

    ⛔ One a copy could not be stopped in is kept and named: removing it would leave
    the copy running with nothing to say which tree it was started from.
    """
    where = os.path.realpath(tempfile.mkdtemp(prefix="mjolnir-performance-"))
    tree = os.path.join(where, "base")
    try:
        try:
            _git(change.root, "worktree", "add", "--detach", tree, change.base)
        except PerformanceError as error:
            raise Unread("the starting commit could not be checked out", str(error)) from None
        yield tree
    finally:
        if not any(tree in one for one in copies.left):
            subprocess.run(["git", "-C", change.root, "worktree", "remove", "--force", tree],
                           capture_output=True, check=False)
            shutil.rmtree(where, ignore_errors=True)
            subprocess.run(["git", "-C", change.root, "worktree", "prune"],
                           capture_output=True, check=False)


def base_run(resolved: reader.Config, target: reader.Block, change: Change,
             copies: Copies) -> float:
    """The target's figure at the commit the change started from, or `Unread`."""
    command, against = reader.as_text(target.get("command")), target.get("against")
    _refuse_live(resolved, target, command)
    if isinstance(against, str) and against != resolved.get(reader.TRY_IT_TARGET):
        raise Unread(f"`{against}` is measured where it runs, so it has no figure before the change")
    with _base_tree(change, copies) as tree:
        prefix = _git(change.root, "rev-parse", "--show-prefix").strip()
        at = os.path.join(tree, prefix) if prefix else tree
        if not os.path.isdir(at):
            raise Unread("the directory the command runs in is not at that commit")
        if not isinstance(against, str):
            return figure_in(run_command(command, at, _seconds(target)),
                             reader.as_text(target.get("figure")))
        with _base_copy(resolved, change, copies, at) as services:
            placed = _placed(command, services)
            _refuse_live(resolved, target, placed)
            return figure_in(run_command(placed, at, _seconds(target)),
                             reader.as_text(target.get("figure")))


@contextlib.contextmanager
def _base_copy(resolved: reader.Config, change: Change, copies: Copies,
               tree: str) -> Iterator[list[reader.Block]]:
    """The starting commit's own running copy, started only where it cannot meet the head's."""
    import claim  # noqa: PLC0415 -- as above
    import try_it  # noqa: PLC0415 -- as above

    teardown = resolved.get("branch_model.teardown")
    if resolved.get(reader.TRY_IT_ADDRESSES) is None or not isinstance(teardown, str):
        raise Unread("the project states no addresses per tree, so a second copy would meet "
                     "the change's own")
    try:
        mine = try_it.tree_services(try_it.decide(resolved), tree)
    except try_it.TryItError as error:
        raise Unread("the addresses of a second copy could not be read", str(error)) from None
    heads = {reader.as_text(one.get("address"))
             for one in copies.services(change.root, change.head)}
    if heads & {reader.as_text(one.get("address")) for one in mine}:
        raise Unread("a second copy would answer where the change's own does")
    try:
        yield copies.services(tree, change.base)
    finally:
        why = claim.tear_down(try_it.main_checkout(change.root), tree, teardown, TEARDOWN_SECONDS)
        if why is not None:
            copies.left.append(f"the copy started from {tree} could not be stopped: {why}")


def host_run(target: reader.Block, commit: str, host: HostRead, *,
             settled: bool = False) -> reader.Block | None:
    """The host's run at `commit` as a record entry, or None where it has not concluded.

    ⛔ A run not listed is one not concluded: the host lists it some time after the push. Only
    `settled` reads its absence as an answer, where nothing is left to wait for.
    """
    workflow = reader.as_text(target.get("workflow"))
    root = target.get("code_root")
    named = root if isinstance(root, str) else None
    listed = [one for one in reader.as_blocks(host("runs_for_ref", [commit], named).get("runs"))
              if one.get("workflow") == workflow]
    if not listed:
        if not settled:
            return None
        return {"unread": f"the host made no run of `{workflow}` at this commit"}
    newest = max(listed, key=lambda one: (reader.as_text(one.get("created_at")),
                                          reader.as_text(one.get("run")).zfill(24)))
    run = reader.as_text(newest.get("run"))
    entry: reader.Block = {"run": run, "attempt": newest.get("attempt")}
    ended = host("conclusion", [run], named)
    if not ended.get("conclusion"):
        return None
    if ended.get("conclusion") != "success":
        return {**entry, "unread": f"run {run} of `{workflow}` did not conclude green"}
    log = host("log", [run, WHOLE_LOG], named)
    try:
        if log.get("lines") != log.get("of"):
            raise Unread(f"the log of run {run} came back in part")
        return {**entry, "figure": figure_in_log(reader.as_text(log.get("text")),
                                                 reader.as_text(target.get("figure")))}
    except Unread as unread:
        return {**entry, "unread": unread.why}


def _through_the_port(skills_root: str) -> HostRead:
    """§ 29's run operations, a call that did not go through raised rather than read as none."""
    def read(operation: str, arguments: list[str], root: str | None) -> reader.Block:
        import port  # noqa: PLC0415 -- only a host-measured target needs the host

        outcome = port.load(skills_root, RUNS_PORT, root=root).invoke(operation, *arguments)
        if not outcome.performed:
            raise PerformanceError(f"{outcome.detail} ({CITATION})")
        return reader.as_block(reader.as_value(outcome.result))

    return read


# --- the record --------------------------------------------------------------------


def statement(target: reader.Block) -> str:
    """A digest of the target as stated, so a run is no answer to one stated otherwise."""
    return hashlib.sha256(json.dumps(target, sort_keys=True, ensure_ascii=False,
                                     default=str).encode("utf-8")).hexdigest()


def record_path(resolved: reader.Config, change: Change) -> str:
    import ledger  # noqa: PLC0415 -- as above

    return os.path.join(ledger.record_store(resolved, change.root), SUBDIR,
                        ledger.repository_key(change.root), f"{change.head}.json")


def recorded(path: str) -> list[reader.Block]:
    """Every run kept for one head, oldest first."""
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
        return reader.as_blocks(reader.as_block(reader.as_value(loaded)).get("runs"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as error:
        raise PerformanceError(f"the record at {path} could not be read: {error} "
                               f"({CITATION}).") from None


def keep(path: str, run: reader.Block) -> None:
    """Append one run. ⛔ Never replaced: a miss stays beside whatever is taken after it."""
    import ledger  # noqa: PLC0415 -- as above

    with ledger._locked(path):
        runs: list[reader.Value] = [*recorded(path), run]
        document: reader.Block = {"runs": runs}
        with open(path + ".new", "w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2, ensure_ascii=False)
        os.replace(path + ".new", path)


def _of(runs: list[reader.Block], target: reader.Block, side: str,
        commit: str) -> list[reader.Block]:
    """The runs that answer for one target as it is stated now, at one commit."""
    stated = statement(target)
    return [one for one in runs if one.get("target") == target.get("name")
            and one.get("statement") == stated and one.get("side") == side
            and one.get("commit") == commit]


# --- the verdict ----------------------------------------------------------------------


def _figures(runs: list[reader.Block]) -> list[float]:
    return [value for value in (_limit(one, "figure") for one in runs) if value is not None]


def _crossed(value: float, target: reader.Block) -> str:
    """Which limit a figure is past, empty where it meets both."""
    if not figures.outside(value, target):
        return ""
    low = _limit(target, "min")
    return "min" if low is not None and value < low else "max"


def _state(target: reader.Block, heads: list[reader.Block], bases: list[reader.Block]) -> str:
    """§ 60's reading of one concerned target.

    ⛔ Any miss at the head stands, whatever was taken after it. It was there before the
    change only where every figure read at the base is past the same limit.
    """
    if not heads:
        return NOT_TAKEN
    missed = {_crossed(one, target) for one in _figures(heads)} - {""}
    if missed:
        before = {_crossed(one, target) for one in _figures(bases)}
        return MISSED_BEFORE if before == missed and len(missed) == 1 else MISSED
    return MET if _figures(heads) else UNREAD


def _limits(target: reader.Block) -> str:
    low, high = _limit(target, "min"), _limit(target, "max")
    return " and ".join(part for part in (
        f"at least {_shown(low)}" if low is not None else "",
        f"at most {_shown(high)}" if high is not None else "") if part)


def _taken(run: reader.Block) -> str:
    value = _limit(run, "figure")
    said = _shown(value) if value is not None else f"unread, {reader.as_text(run.get('unread'))}"
    attempt = run.get("attempt")
    again = (f", attempt {attempt}, whose earlier attempts were not read"
             if isinstance(attempt, int) and attempt > 1 else "")
    return f"{said} ({reader.as_text(run.get('where'))}{again})"


def judge(target: reader.Block, runs: list[reader.Block], change: Change) -> reader.Block:
    """One concerned target's state, whether it holds the merge, and its line for the ask."""
    heads = _of(runs, target, HEAD_SIDE, change.head)
    bases = _of(runs, target, BASE_SIDE, change.base)
    state = _state(target, heads, bases)
    said = [_taken(one) for one in heads]
    holds = state == NOT_TAKEN or (_blocks(target) and state in (MISSED, UNREAD))
    line = (f"- `{reader.as_text(target.get('name'))}`, {_limits(target)}: **{state}**"
            + (f". At this commit: {'; then '.join(said)}" if said else "")
            + (f". Before the change: {'; then '.join(_taken(one) for one in bases)}"
               if bases else "")
            + (". ⛔ This holds the merge." if holds else "."))
    return {"target": target.get("name"), "state": state, "holds": holds, "line": line}


def verdict(resolved: reader.Config, change: Change) -> reader.Block:
    """Every target's reading at this head, and the lines the merge ask carries."""
    runs = recorded(record_path(resolved, change))
    judged: list[reader.Value] = []
    aside: list[reader.Value] = []
    for target in targets(resolved.data):
        why = unconcerned(resolved, target, change)
        if why:
            aside.append(f"- `{reader.as_text(target.get('name'))}` was not measured: {why}.")
        else:
            judged.append(judge(target, runs, change))
    moved: list[reader.Value] = [
        f"- {one}." for one in loosened(_base_data(resolved, change), resolved.data)]
    held = any(reader.as_block(one).get("holds") is True for one in judged)
    return {"head": change.head, "base": change.base, "state": HELD if held else CLEAR,
            "targets": judged, "not_measured": aside, "loosened": moved}


def comment(answer: reader.Block) -> str:
    """The comment the guard reads, its marker first."""
    head = reader.as_text(answer.get("head"))
    out = [MARKER.format(head=head, state=answer["state"]),
           f"### Performance at {head[:12]}", ""]
    lines = [reader.as_text(one.get("line")) for one in reader.as_blocks(answer.get("targets"))]
    out.extend(lines or ["No target concerns this change."])
    for title, key in (("Not measured", "not_measured"),
                       ("Loosened by this change", "loosened")):
        found = reader.as_texts(answer.get(key))
        if found:
            out.extend(["", f"**{title}**", "", *found])
    return "\n".join(out)


def marked(comments: list[str]) -> tuple[str, str] | None:
    """The head and state the newest measuring comment names, or None where there is none.

    ⛔ Only a comment whose first line is the marker counts, as § 53's run marker does.
    """
    for body in reversed(comments):
        found = MARKER_LINE.match(body.lstrip().split("\n", 1)[0].strip())
        if found:
            return found.group("head"), found.group("state")
    return None


# --- the commands ------------------------------------------------------------------------


def states_any(resolved: reader.Config, change: Change) -> bool:
    return bool(targets(resolved.data) or targets(_base_data(resolved, change)))


def decide(resolved: reader.Config, change: Change) -> reader.Block:
    """What a measuring pass would do, with nothing run."""
    concerned: list[reader.Value] = []
    aside: list[reader.Value] = []
    for target in targets(resolved.data):
        why = unconcerned(resolved, target, change)
        if why:
            aside.append({"target": target.get("name"), "because": why})
            continue
        cost: list[reader.Value] = [*spends(resolved, target)]
        concerned.append({
            "target": target.get("name"), "on_miss": target.get("on_miss")
            or reader.PERFORMANCE_REPORT, "limit": _limits(target),
            "workflow": target.get("workflow"), "against": target.get("against"),
            "spends": cost})
    moved: list[reader.Value] = [*loosened(_base_data(resolved, change), resolved.data)]
    return {"head": change.head, "base": change.base, "concerned": concerned,
            "not_measured": aside, "loosened": moved}


def _here() -> str:
    # ⛔ The kind of machine and never its name: this line goes on the change.
    return f"this machine, {platform.system()} {platform.machine()}"


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def measure(resolved: reader.Config, change: Change, host: HostRead, *,
            only: str | None = None, agreed: str | None = None, refused: str | None = None,
            side: str = HEAD_SIDE) -> reader.Block:
    """Run what § 60 has run at this head, keep each run, and answer the verdict."""
    stated = {reader.as_text(one.get("name")): one for one in targets(resolved.data)}
    wanted = agreed or refused or only
    if wanted is not None:
        if wanted not in stated:
            raise PerformanceError(f"no target is named {wanted!r}; the project states "
                                   f"{', '.join(repr(one) for one in stated) or 'none'} "
                                   f"({CITATION}).")
        why = unconcerned(resolved, stated[wanted], change)
        if why:
            raise PerformanceError(f"{wanted!r} is not this change's business: {why} "
                                   f"({CITATION}).")
    path = record_path(resolved, change)
    copies = Copies(resolved, {}, [])
    details: list[reader.Value] = []
    waiting: list[reader.Value] = []
    unpaid: list[reader.Value] = []

    if refused is not None:
        if not spends(resolved, stated[refused]):
            raise PerformanceError(f"{refused!r} spends nothing, so there is no cost to refuse "
                                   f"({CITATION}).")
        keep(path, {"target": refused, "statement": statement(stated[refused]),
                    "side": HEAD_SIDE, "commit": change.head, "at": _now(), "where": "not run",
                    "unread": "it spends, and the person did not agree to this run"})
        return {**verdict(resolved, change), "details": details, "waiting_on_the_host": waiting,
                "asked_first": unpaid, "left_running": []}

    def take(target: reader.Block, at: str) -> None:
        commit = change.head if at == HEAD_SIDE else change.base
        entry: reader.Block
        if target.get("workflow") is not None:
            read = host_run(target, commit, host,
                            settled=at == BASE_SIDE or only is not None)
            if read is None:
                waiting.append(f"{target.get('name')}: the host has not concluded a run of "
                               f"`{target.get('workflow')}` at {commit}")
                return
            entry = {**read, "where": f"the host's run of `{target.get('workflow')}`"}
            same = ("run", "attempt", "figure", "unread")
            if any(all(old.get(key) == entry.get(key) for key in same)
                   for old in _of(recorded(path), target, at, commit)):
                return
        else:
            entry = {"where": _here()}
            try:
                entry["figure"] = (head_run if at == HEAD_SIDE else base_run)(
                    resolved, target, change, copies)
            except Unread as unread:
                entry["unread"] = unread.why
                if unread.detail:
                    details.append(f"{target.get('name')} at {commit[:12]}: {unread.detail}")
        keep(path, {"target": target.get("name"), "statement": statement(target), "side": at,
                    "commit": commit, "at": _now(), **entry})

    for name, target in stated.items():
        if (wanted is not None and name != wanted) or unconcerned(resolved, target, change):
            continue
        cost = spends(resolved, target)
        heads = _of(recorded(path), target, HEAD_SIDE, change.head)
        if cost and name != agreed:
            if not heads or wanted is not None:
                unpaid.append(f"{name}: {'; '.join(cost)}. Put the cost to the person. On a yes "
                              f"run `measure --spends {shlex.quote(name)}`, and on a no "
                              f"`measure --refused {shlex.quote(name)}`")
            continue
        if side == HEAD_SIDE and (wanted is not None or not heads):
            take(target, HEAD_SIDE)
        runs = recorded(path)
        bases = _of(runs, target, BASE_SIDE, change.base)
        if (_state(target, _of(runs, target, HEAD_SIDE, change.head), bases) == MISSED
                and not _figures(bases)):
            if cost and side != BASE_SIDE:
                unpaid.append(f"{name}: the same command at the commit the change started from. "
                              f"Ask again, and on a yes run `measure --spends "
                              f"{shlex.quote(name)} --side base`")
            else:
                take(target, BASE_SIDE)
    left: list[reader.Value] = [*copies.left]
    return {**verdict(resolved, change), "details": details, "waiting_on_the_host": waiting,
            "asked_first": unpaid, "left_running": left}


def policy_reading(resolved: reader.Config, root: str, base: str, host: HostRead) -> str:
    """Why § 49 may not admit a change past this check; empty where the host answers it whole."""
    change = change_at(root, base)
    one_tree(resolved.skills_root, change)
    if loosened(_base_data(resolved, change), resolved.data):
        return "the change loosens a performance target"
    if not holds_the_merge(resolved.get("done")):
        return ""
    for target in targets(resolved.data):
        if unconcerned(resolved, target, change):
            continue
        name = reader.as_text(target.get("name"))
        if target.get("workflow") is None:
            return f"the performance target {name!r} is measured by a session and not by the host"
        entry = host_run(target, change.head, host)
        value = _limit(entry or {}, "figure")
        if entry is None or value is None:
            return f"the performance target {name!r} is unread at the head"
        if figures.outside(value, target):
            return f"the performance target {name!r} is missed at the head"
        if entry.get("attempt") != 1:
            return f"the performance target {name!r} was met on a repeated run"
    return ""


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    operation: str | None
    root: str
    base: str | None
    skills_root: str
    target: str | None
    spends: str | None
    refused: str | None
    side: str
    self_test: bool


def _print(answer: reader.Value) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def main(argv: list[str]) -> int:
    # ⛔ No abbreviation: § 19's guard reads `--spends` off the call as it is written.
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0],
                                     allow_abbrev=False)
    parser.add_argument("operation", nargs="?", choices=("decide", "measure", "read", "comment"))
    parser.add_argument("--root", default=".", help="the tree the change is in")
    parser.add_argument("--base", help="the ref the change merges into")
    parser.add_argument("--skills-root", default=".", help="where the configuration is read")
    parser.add_argument("--target", help="measure this target again, or alone")
    parser.add_argument("--spends", metavar="NAME",
                        help="measure this target, whose cost the person has agreed to")
    parser.add_argument("--refused", metavar="NAME",
                        help="run nothing, and keep the person's no to this target's cost")
    parser.add_argument("--side", choices=(HEAD_SIDE, BASE_SIDE), default=HEAD_SIDE,
                        help="with --spends: the change's head, or the commit it started from")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.operation is None or args.base is None:
        parser.error("name `decide`, `measure`, `read` or `comment`, with --base")
    if args.side == BASE_SIDE and args.spends is None:
        parser.error("--side base goes with --spends; every other base run is made on a miss")
    if len([one for one in (args.spends, args.refused, args.target) if one is not None]) > 1:
        parser.error("--spends, --refused and --target each name their own target: give one")
    import ledger  # noqa: PLC0415 -- as above

    try:
        resolved = reader.load(args.skills_root)
        change = change_at(args.root, args.base)
        one_tree(resolved.skills_root, change)
        if not states_any(resolved, change):
            _print({"reason": f"neither the change nor the commit it started from states a "
                              f"performance target, so nothing is measured ({CITATION})."})
            return 3
        if args.operation == "decide":
            _print(decide(resolved, change))
            return 0
        if args.operation == "measure":
            answer = measure(resolved, change, _through_the_port(args.skills_root),
                             only=args.target, agreed=args.spends, refused=args.refused,
                             side=args.side)
        else:
            answer = verdict(resolved, change)
    except (reader.ConfigError, PerformanceError, ledger.LedgerError,
            ledger.Unreadable) as error:
        _print({"refused": str(error)})
        return 2
    if args.operation == "comment":
        print(comment(answer))
        return 0
    _print(answer)
    return 1 if answer["state"] == HELD else 0


def self_test() -> int:
    """The suite, kept beside this module and imported only when it is asked for."""
    from _performance_suite import self_test as suite  # noqa: PLC0415 -- imported where run

    return suite()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
