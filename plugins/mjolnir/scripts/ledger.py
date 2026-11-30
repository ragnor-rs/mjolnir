#!/usr/bin/env python3
"""Keep an item's acceptance criteria as a ledger a loop, a critic and a merge can read.

The rule is `plugins/mjolnir/config/schema.md § 44`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never decides whether a criterion is met.** A criterion moves
to `failing` or `passing` only through `record`, which runs the commands it is
handed in the tree and takes the state from how they exited. No subcommand
writes `passing` from a word somebody typed. What it holds is the part a
carrier can: the ledger's shape, the binding every piece of evidence carries,
the reading that turns evidence taken at another state of the tree into
`stale`, the written reason an uncovered criterion cannot stand without, and an
iteration count kept outside every window.

Usage:
    ledger.py [--skills-root S] form               the ledger's format and readings
    ledger.py [--skills-root S] path --item N [--root R]
                                                   where the item's ledger is kept
    ledger.py [--skills-root S] init --item N --criterion TEXT... [--root R]
                                                   open the ledger, every criterion `stated`
    ledger.py [--skills-root S] record --item N --criterion ID --command CMD... [--root R]
                                                   run the commands in R and record the evidence
    ledger.py [--skills-root S] uncover --item N --criterion ID --reason TEXT [--root R]
                                                   stand a criterion with no test form as uncovered
    ledger.py [--skills-root S] iterate --item N [--root R]
                                                   count one more iteration spent on the goal
    ledger.py [--skills-root S] read --item N [--root R]
                                                   every criterion's reading at the tree's state now
    ledger.py --self-test                          plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `read`: every criterion passing on
fresh evidence or uncovered with a reason; for `record`: every command exited
zero), 1 a request was refused, or `read` or `record` found a criterion open,
2 the configuration, the tree or the ledger could not be read, or the ledger
on disk does not hold to the format.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from typing import Callable, Iterator

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser

CITATION = "§ 44"
FORMAT = 1
SUBDIR = "ledger"

# The states a ledger stores. ⛔ Each one's meaning is § 44's; what is written
# here is only the spelling the file carries.
STATED, FAILING, PASSING, UNCOVERED = "stated", "failing", "passing", "uncovered"
STATES = (STATED, FAILING, PASSING, UNCOVERED)
# The one reading `read` adds and the file never stores: evidence taken at a
# state of the tree other than the one the reading is taken at.
STALE = "stale"
# A criterion that holds: what lets `read` exit zero.
HOLDING = (PASSING, UNCOVERED)
BOUND = ("head", "worktree", "config")

OUTPUT_LINES = 20
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
CRITERION_ID = re.compile(r"^c[1-9][0-9]*$")

FORM: reader.Block = {
    "format": f"JSON, one file per item, `format: {FORMAT}`",
    "fields": {
        "format": f"{FORMAT}",
        "item": "the item, by identifier; a ledger read for another item is refused",
        "iterations": "how many iterations the goal has spent, counted by `iterate`",
        "last_iteration": "when `iterate` last counted, UTC; absent before the first",
        "criteria": "one entry per criterion, in the order the item states them",
    },
    "criterion": {
        "id": "c1, c2, ... by position, assigned when the ledger is opened",
        "text": "the criterion as the item states it",
        "state": " | ".join(STATES),
        "reason": "why no test form exists; required where the state is uncovered, absent otherwise",
        "evidence": "required where the state is failing or passing, absent otherwise",
    },
    "evidence": {
        "criterion": "the id of the criterion it was recorded against",
        "text": "a digest of that criterion's text when it was recorded",
        "head": "the commit the tree stood at",
        "worktree": "a digest of what the tree held beyond that commit",
        "config": "a digest of the configuration file the commands ran under",
        "commands": "the commands run, verbatim, each with its exit status and its output's tail",
        "taken": "when, UTC",
    },
    "readings": {
        STATED: "opened and never recorded",
        FAILING: "the latest evidence is fresh and a command exited non-zero",
        PASSING: "the latest evidence is fresh and every command exited zero",
        STALE: "evidence bound to a state other than the one the reading is taken at",
        UNCOVERED: "no test form, with the written reason",
    },
}

LEDGER_KEYS = {"format", "item", "iterations", "last_iteration", "criteria"}
CRITERION_KEYS = {"id", "text", "state", "reason", "evidence"}
EVIDENCE_KEYS = {"criterion", "text", *BOUND, "commands", "taken"}
COMMAND_KEYS = {"command", "status", "output"}


class LedgerError(Exception):
    """A request § 44 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """The tree, the configuration or the ledger file could not be read."""


class Malformed(Unreadable):
    """A ledger on disk that does not hold to the format, or is another item's."""


# --- the binding ------------------------------------------------------------


def _git(root: str, *args: str) -> bytes:
    try:
        done = subprocess.run(["git", "-C", root, *args], capture_output=True, check=False)
    except OSError as error:
        raise Unreadable(f"git could not be run: {error}") from error
    if done.returncode != 0:
        said = done.stderr.decode("utf-8", "replace").strip()
        raise Unreadable(f"`git {' '.join(args)}` in {root} failed: {said}")
    return done.stdout


def top(root: str) -> str:
    """The top of the work tree `root` is in, which every reading of the binding is taken at."""
    return _git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()


def head(root: str) -> str:
    """The commit `root` stands at."""
    return _git(root, "rev-parse", "HEAD").decode("ascii").strip()


def worktree_digest(root: str) -> str:
    """A digest of what the work tree holds beyond its head: the diff, and every untracked file.

    Read at the tree's top whatever directory `root` names, so a subdirectory
    sees the whole tree. ⚠️ Untracked files are read through
    `--exclude-standard`, so a file the repository ignores is outside the
    binding, as it is outside every commit. An untracked path that cannot be
    read as a file -- a nested repository, a dangling link -- is bound by what
    `lstat` and `readlink` say of it, so its appearing or changing type moves
    the digest and a change inside a nested repository does not.
    """
    tree = top(root)
    digest = hashlib.sha256()
    digest.update(_git(tree, "diff", "HEAD", "--binary", "--no-ext-diff", "--no-color"))
    listed = _git(tree, "ls-files", "--others", "--exclude-standard", "-z")
    for name in sorted(entry for entry in listed.split(b"\0") if entry):
        digest.update(b"\0untracked\0" + name + b"\0")
        path = os.path.join(tree, name.decode("utf-8", "surrogateescape"))
        try:
            with open(path, "rb") as handle:
                digest.update(handle.read())
        except OSError:
            try:
                held = os.lstat(path)
                digest.update(f"\0unreadable\0{held.st_mode}\0{held.st_size}\0{held.st_mtime_ns}"
                              .encode("ascii"))
                if os.path.islink(path):
                    digest.update(os.readlink(path).encode("utf-8", "surrogateescape"))
            except OSError:
                digest.update(b"\0absent\0")
    return digest.hexdigest()


def config_digest(resolved: reader.Config) -> str:
    """A digest of the configuration the commands ran under.

    The file's own bytes where the configuration was read from one, so every
    tree of the project holding the same file answers the same digest; the
    resolved data where it was handed over as text. ⚠️ § 28's private file is
    not in it: a value moved there changes no digest.
    """
    source = resolved.config_path
    if source:
        try:
            with open(source, "rb") as handle:
                return hashlib.sha256(handle.read()).hexdigest()
        except OSError as error:
            raise Unreadable(f"the configuration file {source} could not be read: {error}") from error
    text = json.dumps(resolved.data, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def binding(root: str, config: str) -> reader.Block:
    """The state of the tree and the configuration a piece of evidence is bound to."""
    return {"head": head(root), "worktree": worktree_digest(root), "config": config}


def stale_by(evidence: reader.Block, now: reader.Block) -> list[str]:
    """Which halves of the binding moved since the evidence was taken; empty where none."""
    return [part for part in BOUND if evidence.get(part) != now.get(part)]


def text_digest(text: str) -> str:
    """The digest a piece of evidence carries of the criterion it was recorded against."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- where the ledger is kept -----------------------------------------------


def repository_key(root: str) -> str:
    """One name for the repository `root` is a tree of, the same from every tree of it.

    Keyed on the repository's common directory, which every work tree of one
    checkout shares, so the ledger a start opened is the one the review reads.
    ⚠️ A second clone of the same remote is a second repository here.
    """
    common = _git(root, "rev-parse", "--git-common-dir").decode("utf-8").strip()
    real = os.path.realpath(os.path.join(root, common))
    name = os.path.basename(os.path.dirname(real)) or "repository"
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return f"{safe}-{hashlib.sha256(real.encode('utf-8')).hexdigest()[:12]}"


def item_file(store: str, repository: str, item: str) -> str:
    """The ledger's path for `item` under `store`."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", item):
        raise LedgerError(
            f"the item {item!r} is not an identifier a file can be named for ({CITATION})."
        )
    return os.path.join(store, SUBDIR, repository, f"{item}.json")


def path_for(resolved: reader.Config, root: str, item: str) -> str:
    """Where the item's ledger is kept: the store § 11 resolves, outside every tree."""
    return item_file(reader.run_record_store(resolved), repository_key(root), item)


@contextlib.contextmanager
def _locked(path: str) -> Iterator[None]:
    """Hold the ledger's lock from the read to the replace, so no write is lost to another."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".lock", "a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


# --- the format -------------------------------------------------------------


def _text(value: reader.Value, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LedgerError(f"{where} is not a non-empty string ({CITATION}).")
    return value


def _count(value: reader.Value) -> bool:
    return type(value) is int


def _keys(value: reader.Block, allowed: set[str], where: str) -> None:
    extra = sorted(set(value) - allowed)
    if extra:
        raise LedgerError(f"{where} carries {extra}, which the format does not ({CITATION}).")


def _evidence(value: reader.Value, where: str, ident: str, text: str) -> reader.Block:
    if not isinstance(value, dict):
        raise LedgerError(f"{where} carries no evidence; a recorded state is bound to one ({CITATION}).")
    _keys(value, EVIDENCE_KEYS, f"{where}'s evidence")
    if value.get("criterion") != ident or value.get("text") != text_digest(text):
        raise LedgerError(
            f"{where}'s evidence was recorded against another criterion or another wording of "
            f"this one; evidence answers the criterion it was taken for ({CITATION})."
        )
    for part, shape in (("head", SHA), ("worktree", DIGEST), ("config", DIGEST)):
        held = value.get(part)
        if not isinstance(held, str) or not shape.match(held):
            raise LedgerError(f"{where}'s evidence carries no `{part}` it is bound to ({CITATION}).")
    _text(value.get("taken"), f"{where}'s evidence `taken`")
    commands = value.get("commands")
    if not isinstance(commands, list) or not commands:
        raise LedgerError(f"{where}'s evidence ran no command ({CITATION}).")
    for index, entry in enumerate(commands):
        if not isinstance(entry, dict):
            raise LedgerError(f"{where}'s command {index + 1} is not a mapping ({CITATION}).")
        _keys(entry, COMMAND_KEYS, f"{where}'s command {index + 1}")
        _text(entry.get("command"), f"{where}'s command {index + 1}")
        if not _count(entry.get("status")):
            raise LedgerError(f"{where}'s command {index + 1} carries no exit status ({CITATION}).")
    return value


def _statuses(evidence: reader.Block) -> list[int]:
    held: list[int] = []
    for entry in reader.as_blocks(evidence.get("commands")):
        status = entry.get("status")
        if isinstance(status, int) and not isinstance(status, bool):
            held.append(status)
    return held


def validate(value: reader.Value) -> reader.Block:
    """The ledger where it holds to the format; a refusal naming the first thing that does not."""
    if not isinstance(value, dict):
        raise LedgerError(f"the ledger is not a mapping ({CITATION}).")
    _keys(value, LEDGER_KEYS, "the ledger")
    if not _count(value.get("format")) or value.get("format") != FORMAT:
        raise LedgerError(f"the ledger's format is {value.get('format')!r}, not {FORMAT} ({CITATION}).")
    _text(value.get("item"), "the ledger's `item`")
    iterations = value.get("iterations")
    if not isinstance(iterations, int) or not _count(iterations) or iterations < 0:
        raise LedgerError(f"the ledger's `iterations` is {iterations!r}, not a count ({CITATION}).")
    if "last_iteration" in value:
        _text(value.get("last_iteration"), "the ledger's `last_iteration`")
    criteria = value.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        raise LedgerError(f"the ledger carries no criterion ({CITATION}).")
    for index, entry in enumerate(criteria):
        where = f"criterion {index + 1}"
        if not isinstance(entry, dict):
            raise LedgerError(f"{where} is not a mapping ({CITATION}).")
        _keys(entry, CRITERION_KEYS, where)
        ident = entry.get("id")
        if ident != f"c{index + 1}":
            raise LedgerError(f"{where}'s id {ident!r} is not c{index + 1}, its position ({CITATION}).")
        where = f"criterion {ident}"
        text = _text(entry.get("text"), f"{where}'s text")
        state = entry.get("state")
        if state not in STATES:
            raise LedgerError(f"{where}'s state {state!r} is not one of {', '.join(STATES)} ({CITATION}).")
        if state == UNCOVERED:
            reason = entry.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                raise LedgerError(
                    f"{where} stands as uncovered with no written reason; a criterion with no "
                    f"test form stands only with the reason it has none ({CITATION})."
                )
        elif "reason" in entry:
            raise LedgerError(f"{where} carries a reason but is {state}, not uncovered ({CITATION}).")
        if state in (FAILING, PASSING):
            evidence = _evidence(entry.get("evidence"), where, f"c{index + 1}", text)
            statuses = _statuses(evidence)
            if (state == PASSING) != all(status == 0 for status in statuses):
                raise LedgerError(
                    f"{where} reads {state} over evidence whose commands exited {statuses}; the "
                    f"state is the evidence's, never written over it ({CITATION})."
                )
        elif "evidence" in entry:
            raise LedgerError(f"{where} carries evidence but is {state} ({CITATION}).")
    return value


def load(path: str, item: str) -> reader.Block:
    """The ledger at `path`, held to the format and to being `item`'s."""
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError as error:
        raise Unreadable(f"no ledger is kept at {path}; `init` opens one ({CITATION}).") from error
    except (OSError, ValueError) as error:
        raise Unreadable(f"the ledger at {path} could not be read: {error}") from error
    try:
        ledger = validate(reader.as_value(loaded))
    except (ValueError, LedgerError) as error:
        raise Malformed(f"the ledger at {path} does not hold to the format: {error}") from error
    if ledger.get("item") != item:
        raise Malformed(
            f"the ledger at {path} is item {ledger.get('item')!r}'s, read as item {item!r}'s "
            f"({CITATION})."
        )
    return ledger


def save(path: str, ledger: reader.Block) -> None:
    """Write the ledger whole, held to the format first, replacing the file in one step."""
    validate(ledger)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".json")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(ledger, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(scratch, path)


def _criterion(ledger: reader.Block, ident: str) -> reader.Block:
    for entry in reader.as_blocks(ledger.get("criteria")):
        if entry.get("id") == ident:
            return entry
    held = ", ".join(reader.as_text(entry.get("id")) for entry in reader.as_blocks(ledger.get("criteria")))
    raise LedgerError(f"the ledger carries no criterion {ident!r}; it carries {held} ({CITATION}).")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- the operations ---------------------------------------------------------


def init(path: str, item: str, texts: list[str]) -> reader.Block:
    """Open the item's ledger with every criterion `stated`.

    ⛔ An existing ledger is never reopened: reopening is what would reset the
    iteration count and drop the evidence, which is the window boundary
    resetting a budget by another route.
    """
    criteria: list[reader.Value] = []
    for index, text in enumerate(texts):
        criteria.append({"id": f"c{index + 1}", "text": _text(text, f"criterion {index + 1}"),
                         "state": STATED})
    ledger: reader.Block = {"format": FORMAT, "item": item, "iterations": 0, "criteria": criteria}
    with _locked(path):
        if os.path.exists(path):
            raise LedgerError(
                f"a ledger is already kept for item {item} at {path}; it is never reopened, since "
                f"reopening resets the iteration count ({CITATION})."
            )
        save(path, ledger)
    return ledger


def _tail(output: bytes) -> str:
    lines = output.decode("utf-8", "replace").rstrip("\n").splitlines()
    return "\n".join(lines[-OUTPUT_LINES:])


def run_evidence(root: str, config: str, commands: list[str],
                 timeout: float | None = None) -> reader.Block:
    """Run each command in `root` and bind what came back to the tree it ran against.

    ⛔ The binding is read before and after the run, and evidence over a tree
    that changed under it is refused: it would be evidence about no one state.
    """
    if not commands:
        raise LedgerError(f"evidence runs one command or more ({CITATION}).")
    before = binding(root, config)
    ran: list[reader.Value] = []
    for command in commands:
        _text(command, "a command")
        try:
            done = subprocess.run(command, shell=True, cwd=root, capture_output=True,
                                  timeout=timeout, check=False)
            status, output = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired as expired:
            status = 124
            output = (expired.stdout or b"") + (expired.stderr or b"") + b"\n(timed out)"
        ran.append({"command": command, "status": status, "output": _tail(output)})
    after = binding(root, config)
    moved = stale_by(before, after)
    if moved:
        raise LedgerError(
            f"the tree's {', '.join(moved)} changed while the commands ran, so the evidence is "
            f"about no one state of it; nothing was recorded ({CITATION})."
        )
    return {**before, "commands": ran, "taken": _now()}


def record(path: str, item: str, ident: str, evidence: reader.Block) -> reader.Block:
    """Record evidence against one criterion; its state is what the commands exited."""
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        entry.pop("reason", None)
        entry["evidence"] = {"criterion": ident,
                             "text": text_digest(reader.as_text(entry.get("text"))), **evidence}
        entry["state"] = PASSING if all(status == 0 for status in _statuses(evidence)) else FAILING
        save(path, ledger)
    return entry


def uncover(path: str, item: str, ident: str, reason: str) -> reader.Block:
    """Stand a criterion with no test form as uncovered, with the reason it has none."""
    if not reason.strip():
        raise LedgerError(
            f"criterion {ident} cannot stand as uncovered with no written reason ({CITATION})."
        )
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        entry.pop("evidence", None)
        entry["state"] = UNCOVERED
        entry["reason"] = reason
        save(path, ledger)
    return entry


def iterate(path: str, item: str) -> int:
    """Count one more iteration spent on the item's goal, and return the count."""
    with _locked(path):
        ledger = load(path, item)
        held = ledger.get("iterations")
        count = (held if isinstance(held, int) else 0) + 1
        ledger["iterations"] = count
        ledger["last_iteration"] = _now()
        save(path, ledger)
    return count


def read(ledger: reader.Block, now: reader.Block) -> reader.Block:
    """Every criterion's reading at the binding `now`, and whether the ledger holds."""
    readings: list[reader.Value] = []
    open_ids: list[reader.Value] = []
    for entry in reader.as_blocks(ledger.get("criteria")):
        state = reader.as_text(entry.get("state"))
        reading: reader.Block = {"id": entry.get("id"), "text": entry.get("text"), "stored": state}
        evidence = reader.as_block(entry.get("evidence"))
        if state in (FAILING, PASSING):
            moved = stale_by(evidence, now)
            reading["reading"] = STALE if moved else state
            reading["taken_at"] = evidence.get("head")
            if moved:
                reading["moved"] = [*moved]
        else:
            reading["reading"] = state
        if state == UNCOVERED:
            reading["reason"] = entry.get("reason")
        if reading["reading"] not in HOLDING:
            open_ids.append(entry.get("id"))
        readings.append(reading)
    return {
        "item": ledger.get("item"),
        "iterations": ledger.get("iterations"),
        "at": {**now},
        "criteria": readings,
        "open": open_ids,
        "holds": not open_ids,
    }


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    """One text argument of the command line, None where it was not given."""
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _args(args: argparse.Namespace, name: str) -> list[str]:
    """A repeated text argument of the command line, empty where it was not given."""
    given: object = getattr(args, name, None)
    if not isinstance(given, list):
        return []
    held: list[object] = given
    return [entry for entry in held if isinstance(entry, str)]


def _print(answer: reader.Block) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    """The command line. ⚠️ The subcommand's dest is `operation`, never `command`, which
    `record --command` writes."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("form")
    for name in ("path", "init", "record", "uncover", "iterate", "read"):
        command = sub.add_parser(name)
        command.add_argument("--item", required=True)
        command.add_argument("--root", default=".", help="the tree the item's work is in")
        if name == "init":
            command.add_argument("--criterion", action="append", required=True,
                                 help="a criterion as the item states it, once per criterion")
        if name in ("record", "uncover"):
            command.add_argument("--criterion", required=True, help="the criterion's id")
        if name == "record":
            command.add_argument("--command", action="append", required=True,
                                 help="a command to run in the tree, once per command")
            command.add_argument("--timeout", type=float, default=None)
        if name == "uncover":
            command.add_argument("--reason", required=True)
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
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        path = path_for(resolved, root, item)
        if chosen == "path":
            _print({"item": item, "path": path, "kept": os.path.exists(path)})
            return 0
        if chosen == "init":
            _print({"path": path, **init(path, item, _args(args, "criterion"))})
            return 0
        if chosen == "uncover":
            _print(uncover(path, item, _arg(args, "criterion") or "", _arg(args, "reason") or ""))
            return 0
        if chosen == "iterate":
            _print({"item": item, "iterations": iterate(path, item)})
            return 0
        config = config_digest(resolved)
        if chosen == "record":
            ident = _arg(args, "criterion") or ""
            _criterion(load(path, item), ident)
            timeout: object = getattr(args, "timeout", None)
            evidence = run_evidence(root, config, _args(args, "command"),
                                    timeout if isinstance(timeout, float) else None)
            entry = record(path, item, ident, evidence)
            _print(entry)
            return 0 if entry["state"] == PASSING else 1
        answer = read(load(path, item), binding(root, config))
        _print(answer)
        return 0 if answer["holds"] else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except Unreadable as error:
        print(str(error), file=sys.stderr)
        return 2
    except LedgerError as error:
        _print({"holds": False, "refused": str(error)})
        return 1


# --- the suite --------------------------------------------------------------


def _copy(ledger: reader.Block) -> reader.Block:
    """A deep copy of `ledger`, for a suite arm to edit by hand."""
    loaded: object = json.loads(json.dumps(ledger))
    return reader.as_block(reader.as_value(loaded))


def _scratch_repository(where: str) -> str:
    root = os.path.join(where, "repo")
    os.makedirs(root)
    for args in (("init", "-q"), ("config", "user.email", "the-suite"),
                 ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false")):
        _git(root, *args)
    with open(os.path.join(root, "a.txt"), "w", encoding="utf-8") as handle:
        handle.write("one\n")
    _git(root, "add", "a.txt")
    _git(root, "commit", "-q", "-m", "one")
    return root


def _scratch_project(where: str, code_root: str, store: str) -> str:
    """A skills root holding a configuration whose code root is `code_root` and store `store`."""
    example = os.path.join(HERE, "..", "config", "examples", "none.yaml")
    with open(example, encoding="utf-8") as handle:
        text = handle.read()
    text = re.sub(r"(?m)^context:\n(?:  .*\n)*", "", text)
    text = re.sub(r"(?m)^roots:\n(?:  .*\n)*", "", text)
    text += (f"\nroots:\n  code: {json.dumps(code_root)}\n"
             f"context:\n  artifacts:\n    carrier: file\n    dir: {json.dumps(store)}\n")
    project = os.path.join(where, "project")
    os.makedirs(os.path.join(project, ".claude"))
    with open(os.path.join(project, ".claude", "mjolnir.yaml"), "w", encoding="utf-8") as handle:
        handle.write(text)
    return project


def _quiet_main(argv: list[str]) -> int:
    """`main` with what it prints kept off the suite's own output."""
    with open(os.devnull, "w", encoding="utf-8") as sink:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            return main(argv)


def _write(path: str, ledger: reader.Block) -> None:
    """Plant a ledger by hand, past `save`'s validation, as an editor would."""
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(ledger, handle)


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
        except LedgerError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    def malformed(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except Malformed as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    def reading_of(ledger: reader.Block, now: reader.Block, index: int = 0) -> reader.Value:
        return reader.as_blocks(read(ledger, now)["criteria"])[index]["reading"]

    config = hashlib.sha256(b"a configuration").hexdigest()
    other_config = hashlib.sha256(b"another configuration").hexdigest()

    with tempfile.TemporaryDirectory() as scratch:
        root = _scratch_repository(scratch)
        store = os.path.join(scratch, "store")
        path = item_file(store, repository_key(root), "7")

        print("Opening the ledger:")
        opened = init(path, "7", ["the export carries the field", "the guide says so"])
        check_that("every criterion opens `stated`",
                   [reader.as_text(entry.get("state")) for entry in reader.as_blocks(opened.get("criteria"))]
                   == [STATED, STATED], f"{opened}")
        first = read(load(path, "7"), binding(root, config))
        check_that("⛔ a ledger with every criterion stated does not hold",
                   first["holds"] is False and first["open"] == ["c1", "c2"], f"{first}")
        ok, said = refused(lambda: init(path, "7", ["again"]), "never reopened")
        check_that("⛔ an existing ledger is never reopened", ok, said)
        ok, said = refused(lambda: item_file(store, "r", "../7"), "not an identifier")
        check_that("an item that is no identifier names no file", ok, said)
        second_tree = os.path.join(scratch, "second-tree")
        _git(root, "worktree", "add", "-q", "-b", "second", second_tree)
        check_that("a second work tree of the repository keys the same ledger",
                   repository_key(second_tree) == repository_key(root),
                   f"{repository_key(second_tree)} against {repository_key(root)}")

        print("\nEvidence, and the head it is bound to:")
        failing = record(path, "7", "c1", run_evidence(root, config, ["true", "exit 3"]))
        check_that("a command exiting non-zero records `failing`",
                   failing["state"] == FAILING, f"{failing}")
        passing = record(path, "7", "c1", run_evidence(root, config, ["grep -q one a.txt"]))
        check_that("every command exiting zero records `passing`",
                   passing["state"] == PASSING, f"{passing}")
        check_that("evidence taken at the head the reading is taken at reads passing",
                   reading_of(load(path, "7"), binding(root, config)) == PASSING)

        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("two\n")
        check_that("⛔ an uncommitted change after the evidence reads it stale",
                   reading_of(load(path, "7"), binding(root, config)) == STALE)
        _git(root, "commit", "-q", "-am", "two")
        later = read(load(path, "7"), binding(root, config))
        c1 = reader.as_blocks(later["criteria"])[0]
        check_that("⛔ evidence taken at an earlier head reads stale, not passing",
                   c1["reading"] == STALE and "head" in reader.as_texts(c1.get("moved"))
                   and later["holds"] is False, f"{later}")
        record(path, "7", "c1", run_evidence(root, config, ["grep -q two a.txt"]))
        check_that("evidence taken again at the new head reads passing",
                   reading_of(load(path, "7"), binding(root, config)) == PASSING)
        check_that("⛔ evidence taken under another configuration reads stale",
                   reading_of(load(path, "7"), binding(root, other_config)) == STALE)
        with open(os.path.join(root, "new.txt"), "w", encoding="utf-8") as handle:
            handle.write("untracked\n")
        check_that("⛔ an untracked file added after the evidence reads it stale",
                   reading_of(load(path, "7"), binding(root, config)) == STALE)
        os.remove(os.path.join(root, "new.txt"))

        sub = os.path.join(root, "sub")
        os.makedirs(sub)
        with open(os.path.join(sub, "kept.txt"), "w", encoding="utf-8") as handle:
            handle.write("kept\n")
        _git(root, "add", "sub")
        _git(root, "commit", "-q", "-m", "sub")
        with open(os.path.join(sub, "loose.txt"), "w", encoding="utf-8") as handle:
            handle.write("first\n")
        from_sub = worktree_digest(sub)
        with open(os.path.join(sub, "loose.txt"), "w", encoding="utf-8") as handle:
            handle.write("second\n")
        check_that("⛔ read from a subdirectory, an untracked file's content still binds",
                   worktree_digest(sub) != from_sub)
        before_outside = worktree_digest(sub)
        with open(os.path.join(root, "outside.txt"), "w", encoding="utf-8") as handle:
            handle.write("outside\n")
        check_that("⛔ read from a subdirectory, an untracked file outside it still binds",
                   worktree_digest(sub) != before_outside)
        check_that("a subdirectory and the tree's top read one binding",
                   worktree_digest(sub) == worktree_digest(root))
        os.remove(os.path.join(root, "outside.txt"))
        os.remove(os.path.join(sub, "loose.txt"))

        ok, said = refused(
            lambda: run_evidence(root, config, ["echo moved >> a.txt"]), "changed while")
        check_that("⛔ evidence over a tree that changed while the commands ran is refused",
                   ok, said)
        _git(root, "checkout", "-q", "--", "a.txt")
        ok, said = refused(lambda: record(path, "7", "c9", run_evidence(root, config, ["true"])),
                           "no criterion")
        check_that("evidence for a criterion the ledger does not carry is refused", ok, said)
        record(path, "7", "c1", run_evidence(root, config, ["grep -q two a.txt"]))

        print("\nA criterion with no test form:")
        ok, said = refused(lambda: uncover(path, "7", "c2", "  "), "no written reason")
        check_that("⛔ uncovered with no written reason is refused", ok, said)
        check_that("and the refused request wrote nothing",
                   reader.as_blocks(load(path, "7").get("criteria"))[1]["state"] == STATED)
        uncover(path, "7", "c2", "prose for a person; no command reads whether a guide is clear")
        held = read(load(path, "7"), binding(root, config))
        check_that("uncovered with a reason stands, and with c1 passing the ledger holds",
                   held["holds"] is True and held["open"] == [], f"{held}")

        print("\nA ledger edited by hand, read back off the file:")
        good = load(path, "7")
        planted_path = item_file(store, repository_key(root), "8")

        def planted(edit: Callable[[reader.Block], object], fragment: str, name: str) -> None:
            ledger = _copy(good)
            ledger["item"] = "8"
            edit(ledger)
            _write(planted_path, ledger)
            ok, said = malformed(lambda: load(planted_path, "8"), fragment)
            check_that(f"⛔ {name} is refused when read", ok, said)

        def entry(ledger: reader.Block, index: int) -> reader.Block:
            return reader.as_blocks(ledger.get("criteria"))[index]

        def evidence_of(ledger: reader.Block) -> reader.Block:
            return reader.as_block(entry(ledger, 0).get("evidence"))

        planted(lambda ledger: entry(ledger, 1).pop("reason"), "no written reason",
                "an uncovered criterion whose reason was deleted")

        def failing_written_passing(ledger: reader.Block) -> None:
            reader.as_blocks(evidence_of(ledger).get("commands"))[0]["status"] = 1

        planted(failing_written_passing, "never written over it",
                "`passing` written over a command that exited non-zero")
        planted(lambda ledger: entry(ledger, 0).pop("evidence"), "carries no evidence",
                "`passing` with no evidence")
        planted(lambda ledger: evidence_of(ledger).pop("head"), "no `head`",
                "evidence bound to no head")

        def moved_evidence(ledger: reader.Block) -> None:
            moved = _copy(evidence_of(ledger))
            entry(ledger, 1).pop("reason")
            entry(ledger, 1)["state"] = PASSING
            entry(ledger, 1)["evidence"] = moved

        planted(moved_evidence, "another criterion",
                "one criterion's evidence copied onto another")

        def reworded(ledger: reader.Block) -> None:
            entry(ledger, 0)["text"] = "an easier criterion"

        planted(reworded, "another wording", "a criterion reworded over its evidence")
        planted(lambda ledger: entry(ledger, 0).update({"state": "done"}), "is not one of",
                "a state outside the four")
        planted(lambda ledger: ledger.update({"format": True}), "format",
                "a format written as `true`")
        planted(lambda ledger: ledger.update({"verdict": "fine"}), "the format does not",
                "a key the format does not carry")
        ok, said = malformed(lambda: load(path, "8"), "read as item")
        check_that("⛔ a ledger read for another item is refused", ok, said)
        os.remove(planted_path)

        print("\nThe iteration count, across windows:")
        check_that("the first iteration counts one", iterate(path, "7") == 1)
        check_that("the second counts two", iterate(path, "7") == 2)
        # A second process loads this very file rather than a module found by
        # name, so what it runs is the code under test and never a sibling copy.
        loading = (
            "import importlib.util, sys\n"
            "spec = importlib.util.spec_from_file_location('ledger_under_test', sys.argv[1])\n"
            "ledger = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(ledger)\n"
        )
        this_file = os.path.abspath(__file__)
        script = loading + "print(ledger.iterate(sys.argv[2], '7'))\n"
        fresh_window = subprocess.run([sys.executable, "-c", script, this_file, path],
                                      capture_output=True, text=True, check=False)
        said_count = fresh_window.stdout.strip()
        check_that("⛔ a fresh process — a new window — counts on from two, not from zero",
                   said_count == "3", f"{said_count!r} {fresh_window.stderr.strip()}")
        ok, said = refused(lambda: init(path, "7", ["a reset"]), "never reopened")
        check_that("⛔ and no reopening resets it",
                   ok and load(path, "7").get("iterations") == 3, said)
        # Every racer waits for one shared start, so the four overlap rather than
        # finishing one after another while the next interpreter is still starting.
        racing = loading + (
            "import time\n"
            "time.sleep(max(0.0, float(sys.argv[3]) - time.time()))\n"
            "for _ in range(100): ledger.iterate(sys.argv[2], '7')\n"
        )
        start = f"{datetime.datetime.now().timestamp() + 1.5:.3f}"
        racers = [subprocess.Popen([sys.executable, "-c", racing, this_file, path, start])
                  for _ in range(4)]
        for racer in racers:
            racer.wait()
        check_that("⛔ four windows counting at once lose no iteration",
                   load(path, "7").get("iterations") == 403,
                   f"{load(path, '7').get('iterations')}")

        print("\nThe command line:")
        for argv, operation in (
            (["record", "--item", "7", "--criterion", "c1", "--command", "true"], "record"),
            (["init", "--item", "7", "--criterion", "a", "--criterion", "b"], "init"),
            (["uncover", "--item", "7", "--criterion", "c1", "--reason", "r"], "uncover"),
            (["read", "--item", "7"], "read"),
            (["iterate", "--item", "7"], "iterate"),
        ):
            parsed = build_parser().parse_args(argv)
            check_that(f"`{argv[0]}` is read as the `{operation}` operation",
                       _arg(parsed, "operation") == operation, f"{parsed}")
        recording = build_parser().parse_args(
            ["record", "--item", "7", "--criterion", "c1", "--command", "a", "--command", "b"])
        check_that("`record`'s commands are kept apart from the operation's name",
                   _args(recording, "command") == ["a", "b"], f"{recording}")

        project = _scratch_project(scratch, root, os.path.join(scratch, "cli-store"))
        common = ["--skills-root", project]
        at = ["--item", "9", "--root", root]
        check_that("`init` exits 0",
                   _quiet_main([*common, "init", *at, "--criterion", "a.txt holds two"]) == 0)
        check_that("`read` over a stated criterion exits 1",
                   _quiet_main([*common, "read", *at]) == 1)
        check_that("`record` over a failing command exits 1",
                   _quiet_main([*common, "record", *at, "--criterion", "c1",
                                "--command", "grep -q three a.txt"]) == 1)
        check_that("`record` over a passing command exits 0",
                   _quiet_main([*common, "record", *at, "--criterion", "c1",
                                "--command", "grep -q two a.txt"]) == 0)
        check_that("`read` over fresh passing evidence exits 0",
                   _quiet_main([*common, "read", *at]) == 0)
        check_that("`uncover` with a blank reason exits 1",
                   _quiet_main([*common, "uncover", *at, "--criterion", "c1",
                                "--reason", " "]) == 1)
        resolved = reader.load(project)
        cli_path = path_for(resolved, root, "9")
        before_edit = config_digest(resolved)
        with open(os.path.join(project, ".claude", "mjolnir.yaml"), "a", encoding="utf-8") as handle:
            handle.write("# one more line\n")
        check_that("⛔ a configuration file changed by one line moves its digest",
                   config_digest(reader.load(project)) != before_edit)
        check_that("⛔ and the evidence recorded under the old file reads stale through `read`",
                   _quiet_main([*common, "read", *at]) == 1
                   and reading_of(load(cli_path, "9"),
                                  binding(root, config_digest(reader.load(project)))) == STALE)
        with open(cli_path, encoding="utf-8") as handle:
            on_disk: object = json.load(handle)
        broken = _copy(reader.as_block(reader.as_value(on_disk)))
        reader.as_blocks(broken.get("criteria"))[0]["state"] = UNCOVERED
        _write(cli_path, broken)
        check_that("⛔ `read` over a ledger that does not hold to the format exits 2",
                   _quiet_main([*common, "read", *at]) == 2)
        check_that("`read` with no ledger kept exits 2",
                   _quiet_main([*common, "read", "--item", "10", "--root", root]) == 2)

        print("\nWhere the ledger is kept:")
        check_that("the store is § 11's, resolved through the one resolver",
                   cli_path.startswith(os.path.join(scratch, "cli-store", SUBDIR) + os.sep),
                   cli_path)

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
