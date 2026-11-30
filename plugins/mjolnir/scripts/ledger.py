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
    ledger.py form                                 the ledger's format and readings
    ledger.py path --item N [--root R]             where the item's ledger is kept
    ledger.py init --item N --criterion TEXT...    open the ledger, every criterion `stated`
    ledger.py record --item N --criterion ID --command CMD... [--root R]
                                                   run the commands in R and record the evidence
    ledger.py uncover --item N --criterion ID --reason TEXT
                                                   stand a criterion with no test form as uncovered
    ledger.py iterate --item N                     count one more iteration spent on the goal
    ledger.py read --item N [--root R]             every criterion's reading at the tree's state now
    ledger.py --self-test                          plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `read`: every criterion passing on
fresh evidence or uncovered with a reason; for `record`: every command exited
zero), 1 a request was refused, or `read` or `record` found a criterion open,
2 the configuration, the tree or the ledger could not be read, or the ledger
on disk does not hold to the format.
"""

from __future__ import annotations

import argparse
import datetime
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

OUTPUT_LINES = 20
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
CRITERION_ID = re.compile(r"^c[1-9][0-9]*$")

FORM: reader.Block = {
    "format": f"JSON, one file per item, `format: {FORMAT}`",
    "fields": {
        "item": "the item, by identifier",
        "iterations": "how many iterations the goal has spent, counted by `iterate`",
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
        STALE: "evidence taken at another head, another tree state or another configuration",
        UNCOVERED: "no test form, with the written reason",
    },
}


class LedgerError(Exception):
    """A request or a ledger § 44 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """The tree, the configuration or the ledger file could not be read."""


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


def head(root: str) -> str:
    """The commit `root` stands at."""
    return _git(root, "rev-parse", "HEAD").decode("ascii").strip()


def worktree_digest(root: str) -> str:
    """A digest of what `root` holds beyond its head: the diff, and every untracked file.

    ⚠️ Untracked files are read through `--exclude-standard`, so a file the
    repository ignores is outside the binding, as it is outside every commit.
    """
    digest = hashlib.sha256()
    digest.update(_git(root, "diff", "HEAD", "--binary", "--no-ext-diff", "--no-color"))
    listed = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    top = _git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()
    for name in sorted(entry for entry in listed.split(b"\0") if entry):
        digest.update(b"\0untracked\0" + name + b"\0")
        try:
            with open(os.path.join(top, name.decode("utf-8", "surrogateescape")), "rb") as handle:
                digest.update(handle.read())
        except OSError:
            digest.update(b"\0unreadable\0")
    return digest.hexdigest()


def config_digest(resolved: reader.Config) -> str:
    """A digest of the configuration the commands ran under.

    The file's own bytes where the configuration was read from one, so every
    tree of the project holding the same file answers the same digest; the
    resolved data where it was handed over as text, which is the suite.
    ⚠️ § 28's private file is not in it: a value moved there changes no digest.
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
    return [part for part in ("head", "worktree", "config") if evidence.get(part) != now.get(part)]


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


# --- the format -------------------------------------------------------------


def _text(value: reader.Value, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LedgerError(f"{where} is not a non-empty string ({CITATION}).")
    return value


def _evidence(value: reader.Value, where: str) -> reader.Block:
    if not isinstance(value, dict):
        raise LedgerError(f"{where} carries no evidence; a recorded state is bound to one ({CITATION}).")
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
        _text(entry.get("command"), f"{where}'s command {index + 1}")
        status = entry.get("status")
        if isinstance(status, bool) or not isinstance(status, int):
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
    if value.get("format") != FORMAT:
        raise LedgerError(f"the ledger's format is {value.get('format')!r}, not {FORMAT} ({CITATION}).")
    _text(value.get("item"), "the ledger's `item`")
    iterations = value.get("iterations")
    if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations < 0:
        raise LedgerError(f"the ledger's `iterations` is {iterations!r}, not a count ({CITATION}).")
    criteria = value.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        raise LedgerError(f"the ledger carries no criterion ({CITATION}).")
    seen: set[str] = set()
    for index, entry in enumerate(criteria):
        where = f"criterion {index + 1}"
        if not isinstance(entry, dict):
            raise LedgerError(f"{where} is not a mapping ({CITATION}).")
        ident = entry.get("id")
        if not isinstance(ident, str) or not CRITERION_ID.match(ident) or ident in seen:
            raise LedgerError(f"{where}'s id {ident!r} is not a fresh c<n> ({CITATION}).")
        seen.add(ident)
        where = f"criterion {ident}"
        _text(entry.get("text"), f"{where}'s text")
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
            evidence = _evidence(entry.get("evidence"), where)
            statuses = _statuses(evidence)
            if (state == PASSING) != all(status == 0 for status in statuses):
                raise LedgerError(
                    f"{where} reads {state} over evidence whose commands exited {statuses}; the "
                    f"state is the evidence's, never written over it ({CITATION})."
                )
        elif "evidence" in entry:
            raise LedgerError(f"{where} carries evidence but is {state} ({CITATION}).")
    return value


def load(path: str) -> reader.Block:
    """The ledger at `path`, held to the format."""
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError as error:
        raise Unreadable(f"no ledger is kept at {path}; `init` opens one ({CITATION}).") from error
    except (OSError, ValueError) as error:
        raise Unreadable(f"the ledger at {path} could not be read: {error}") from error
    try:
        value = reader.as_value(loaded)
    except ValueError as error:
        raise Unreadable(f"the ledger at {path} carries a value JSON does not: {error}") from error
    return validate(value)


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
    if os.path.exists(path):
        raise LedgerError(
            f"a ledger is already kept for item {item} at {path}; it is never reopened, since "
            f"reopening resets the iteration count ({CITATION})."
        )
    criteria: list[reader.Value] = []
    for index, text in enumerate(texts):
        criteria.append({"id": f"c{index + 1}", "text": _text(text, f"criterion {index + 1}"),
                         "state": STATED})
    ledger: reader.Block = {"format": FORMAT, "item": item, "iterations": 0, "criteria": criteria}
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


def record(path: str, ident: str, evidence: reader.Block) -> reader.Block:
    """Record evidence against one criterion; its state is what the commands exited."""
    ledger = load(path)
    entry = _criterion(ledger, ident)
    entry.pop("reason", None)
    entry["evidence"] = evidence
    entry["state"] = PASSING if all(status == 0 for status in _statuses(evidence)) else FAILING
    save(path, ledger)
    return entry


def uncover(path: str, ident: str, reason: str) -> reader.Block:
    """Stand a criterion with no test form as uncovered, with the reason it has none."""
    if not reason.strip():
        raise LedgerError(
            f"criterion {ident} cannot stand as uncovered with no written reason ({CITATION})."
        )
    ledger = load(path)
    entry = _criterion(ledger, ident)
    entry.pop("evidence", None)
    entry["state"] = UNCOVERED
    entry["reason"] = reason
    save(path, ledger)
    return entry


def iterate(path: str) -> int:
    """Count one more iteration spent on the item's goal, and return the count."""
    ledger = load(path)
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
            _print(uncover(path, _arg(args, "criterion") or "", _arg(args, "reason") or ""))
            return 0
        if chosen == "iterate":
            _print({"item": item, "iterations": iterate(path)})
            return 0
        config = config_digest(resolved)
        if chosen == "record":
            ident = _arg(args, "criterion") or ""
            _criterion(load(path), ident)
            timeout: object = getattr(args, "timeout", None)
            evidence = run_evidence(root, config, _args(args, "command"),
                                    timeout if isinstance(timeout, float) else None)
            entry = record(path, ident, evidence)
            _print(entry)
            return 0 if entry["state"] == PASSING else 1
        answer = read(load(path), binding(root, config))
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
    for args in (("init", "-q"), ("config", "user.email", "suite@example.invalid"),
                 ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false")):
        _git(root, *args)
    with open(os.path.join(root, "a.txt"), "w", encoding="utf-8") as handle:
        handle.write("one\n")
    _git(root, "add", "a.txt")
    _git(root, "commit", "-q", "-m", "one")
    return root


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
        first = read(load(path), binding(root, config))
        check_that("⛔ a ledger with every criterion stated does not hold",
                   first["holds"] is False and first["open"] == ["c1", "c2"], f"{first}")
        ok, said = refused(lambda: init(path, "7", ["again"]), "never reopened")
        check_that("⛔ an existing ledger is never reopened", ok, said)
        ok, said = refused(lambda: item_file(store, "r", "../7"), "not an identifier")
        check_that("an item that is no identifier names no file", ok, said)
        check_that("a second tree of the repository keys the same ledger",
                   repository_key(os.path.join(root, ".")) == repository_key(root))

        print("\nEvidence, and the head it is bound to:")
        failing = record(path, "c1", run_evidence(root, config, ["true", "exit 3"]))
        check_that("a command exiting non-zero records `failing`",
                   failing["state"] == FAILING, f"{failing}")
        passing = record(path, "c1", run_evidence(root, config, ["grep -q one a.txt"]))
        check_that("every command exiting zero records `passing`",
                   passing["state"] == PASSING, f"{passing}")
        fresh = read(load(path), binding(root, config))
        check_that("evidence taken at the head the reading is taken at reads passing",
                   reader.as_blocks(fresh["criteria"])[0]["reading"] == PASSING, f"{fresh}")

        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("two\n")
        dirty = read(load(path), binding(root, config))
        check_that("⛔ an uncommitted change after the evidence reads it stale",
                   reader.as_blocks(dirty["criteria"])[0]["reading"] == STALE, f"{dirty}")
        _git(root, "commit", "-q", "-am", "two")
        later = read(load(path), binding(root, config))
        c1 = reader.as_blocks(later["criteria"])[0]
        check_that("⛔ evidence taken at an earlier head reads stale, not passing",
                   c1["reading"] == STALE and "head" in reader.as_texts(c1.get("moved"))
                   and later["holds"] is False, f"{later}")
        record(path, "c1", run_evidence(root, config, ["grep -q two a.txt"]))
        check_that("evidence taken again at the new head reads passing",
                   reader.as_blocks(read(load(path), binding(root, config))["criteria"])[0]["reading"]
                   == PASSING)
        reconfigured = read(load(path), binding(root, other_config))
        check_that("⛔ evidence taken under another configuration reads stale",
                   reader.as_blocks(reconfigured["criteria"])[0]["reading"] == STALE,
                   f"{reconfigured}")
        with open(os.path.join(root, "new.txt"), "w", encoding="utf-8") as handle:
            handle.write("untracked\n")
        untracked = read(load(path), binding(root, config))
        check_that("⛔ an untracked file added after the evidence reads it stale",
                   reader.as_blocks(untracked["criteria"])[0]["reading"] == STALE)
        os.remove(os.path.join(root, "new.txt"))
        ok, said = refused(
            lambda: run_evidence(root, config, ["echo moved >> a.txt"]), "changed while")
        check_that("⛔ evidence over a tree that changed while the commands ran is refused",
                   ok, said)
        _git(root, "checkout", "-q", "--", "a.txt")
        ok, said = refused(lambda: record(path, "c9", run_evidence(root, config, ["true"])),
                           "no criterion")
        check_that("evidence for a criterion the ledger does not carry is refused", ok, said)

        print("\nA criterion with no test form:")
        ok, said = refused(lambda: uncover(path, "c2", "  "), "no written reason")
        check_that("⛔ uncovered with no written reason is refused", ok, said)
        check_that("and the refused request wrote nothing",
                   reader.as_blocks(load(path).get("criteria"))[1]["state"] == STATED)
        uncover(path, "c2", "prose for a person; no command reads whether a guide is clear")
        held = read(load(path), binding(root, config))
        check_that("uncovered with a reason stands, and with c1 passing the ledger holds",
                   held["holds"] is True and held["open"] == [], f"{held}")
        with open(path, encoding="utf-8") as handle:
            planted: object = json.load(handle)
        planted_ledger = reader.as_block(reader.as_value(planted))
        reader.as_blocks(planted_ledger.get("criteria"))[1].pop("reason")
        ok, said = refused(lambda: validate(planted_ledger), "no written reason")
        check_that("⛔ a ledger edited to drop the reason is refused when read", ok, said)

        print("\nA ledger edited by hand:")
        good = reader.as_block(reader.as_value(planted))
        reader.as_blocks(good.get("criteria"))[1]["reason"] = "restored"
        hand_passing = _copy(good)
        hand_entry = reader.as_blocks(hand_passing.get("criteria"))[0]
        hand_entry["state"] = PASSING
        reader.as_blocks(reader.as_block(hand_entry["evidence"]).get("commands"))[0]["status"] = 1
        ok, said = refused(lambda: validate(hand_passing), "never written over it")
        check_that("⛔ `passing` written over a command that exited non-zero is refused", ok, said)
        no_evidence = _copy(good)
        reader.as_blocks(no_evidence.get("criteria"))[0].pop("evidence")
        ok, said = refused(lambda: validate(no_evidence), "carries no evidence")
        check_that("⛔ `passing` with no evidence is refused", ok, said)
        unbound = _copy(good)
        reader.as_block(reader.as_blocks(unbound.get("criteria"))[0]["evidence"]).pop("head")
        ok, said = refused(lambda: validate(unbound), "no `head`")
        check_that("⛔ evidence bound to no head is refused", ok, said)
        odd_state = _copy(good)
        reader.as_blocks(odd_state.get("criteria"))[0]["state"] = "done"
        ok, said = refused(lambda: validate(odd_state), "is not one of")
        check_that("a state outside the four is refused", ok, said)

        print("\nThe iteration count, across windows:")
        check_that("the first iteration counts one", iterate(path) == 1)
        check_that("the second counts two", iterate(path) == 2)
        script = (
            "import sys; sys.path.insert(0, sys.argv[1]); import ledger; "
            "print(ledger.iterate(sys.argv[2]))"
        )
        fresh_window = subprocess.run([sys.executable, "-c", script, HERE, path],
                                      capture_output=True, text=True, check=False)
        said_count = fresh_window.stdout.strip()
        check_that("⛔ a fresh process — a new window — counts on from two, not from zero",
                   said_count == "3", f"{said_count!r} {fresh_window.stderr.strip()}")
        ok, said = refused(lambda: init(path, "7", ["a reset"]), "never reopened")
        check_that("⛔ and no reopening resets it", ok and load(path).get("iterations") == 3, said)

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

        print("\nWhere the ledger is kept:")
        example = os.path.join(HERE, "..", "config", "examples", "none.yaml")
        with open(example, encoding="utf-8") as handle:
            text = re.sub(r"(?m)^context:\n(?:  .*\n)*", "", handle.read())
        text += f"\ncontext:\n  artifacts:\n    carrier: file\n    dir: {json.dumps(store)}\n"
        resolved = reader.load_text(text, os.path.dirname(example), check_paths=False)
        check_that("the store is § 11's, resolved through the one resolver",
                   path_for(resolved, root, "7") == path, path_for(resolved, root, "7"))
        check_that("the configuration digest is stable for one configuration",
                   config_digest(resolved) == config_digest(resolved))

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
