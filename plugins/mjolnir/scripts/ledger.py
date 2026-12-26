#!/usr/bin/env python3
"""Keep an item's acceptance criteria as a ledger a loop, a critic and a merge can read.

The rule is `plugins/mjolnir/config/schema.md § 44`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never decides whether a criterion is met.** A criterion moves
to `failing` or `passing` only through `record`, which runs the criterion's own
test in the tree and takes the state from how it exited. No subcommand writes
`passing` from a word somebody typed. ⛔ **`record` runs only a test whose red
was observed and which a test critic confirmed**: `test` registers the test and
observes its red, and `confirm` reads the critic's pass over it. What this
module holds is the part a carrier can: the ledger's shape, the binding every
piece of evidence carries, the reading that turns evidence taken at another
state of the tree into `stale`, the test each state is read from, the written
reason an uncovered criterion cannot stand without, and an iteration count kept
outside every window.

Usage:
    ledger.py [--skills-root S] form               the ledger's format and readings
    ledger.py [--skills-root S] path --item N [--root R]
                                                   where the item's ledger is kept
    ledger.py [--skills-root S] init --item N --criterion TEXT... [--root R]
                                                   open the ledger, every criterion `stated`
    ledger.py [--skills-root S] classify --item N --criterion ID --form test|check|reading
                                        [--command CMD --source WHERE] [--reason TEXT] [--root R]
                                                   say which form the criterion is read in
    ledger.py [--skills-root S] brief --item N --criterion ID [--findings F]
                                     --interface FILE --path P... [--comment-asked TEXT]...
                                     [--root R]
                                                   what the test writer is handed for one criterion,
                                                   the rule on comments in code included,
                                                   with what a refused test's critic reproduced
                                                   firing; the criterion's own earlier paths given back
    ledger.py [--skills-root S] test --item N --criterion ID --file P... --command CMD
                                    [--base REF] [--root R]
                                                   register the criterion's test and observe its red
    ledger.py [--skills-root S] confirm --item N --criterion ID --findings F [--root R]
                                                   record the test critic's pass over that test
    ledger.py [--skills-root S] record --item N --criterion ID [--root R]
                                                   run the confirmed test, or the check, in R and
                                                   record the evidence
    ledger.py [--skills-root S] uncover --item N --criterion ID --reason TEXT [--root R]
                                                   stand a criterion with no test form as uncovered
    ledger.py [--skills-root S] iterate --item N [--root R]
                                                   count one more iteration spent on the goal
    ledger.py [--skills-root S] read --item N [--root R]
                                                   every criterion's reading at the tree's state now
    ledger.py [--skills-root S] grade --item N [--root R]
                                                   run every confirmed test in R, recording nothing
    ledger.py writer [--file F]                    hold the test writer's tool list: no tool that reads
    ledger.py --self-test                          plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `read`: every criterion passing on
fresh evidence or uncovered with a reason; for `record`: the test exited zero;
for `test`: a red was observed; for `writer`: the tool list holds; for `grade`:
every criterion holds in the tree), 1 a request
was refused, or `read` or `record` found a criterion open, 2 the configuration,
the tree, the ledger, a findings file or an agent definition could not be read,
or the ledger on disk does not hold to the format.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import fcntl
import hashlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
from typing import Callable, Iterator

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser
import surface

CITATION = "§ 44"
FORMAT = 2
SUBDIR = "ledger"
WRITER = os.path.join(HERE, "..", "agents", "test-writer.md")
COMMENT_RULE = "a-comment-in-code-is-written-where-somebody-asked-for-it-or-a-tool-reads-it"

# The tools the test writer may hold: it writes a new file and reads nothing,
# so nothing of the implementation can reach the context the test is written
# in. ⛔ Anything else is refused, `Edit` included, since an edit reads first.
WRITER_TOOLS = ("Write",)
# Where a test's red may be observed: the tree as it stands, or the base the
# item's branch was cut from with the test laid over it.
RED_AT = ("head", "base")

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
CLEAN_WORKTREE = hashlib.sha256(b"").hexdigest()
# The form a criterion is read in. ⛔ Only a `test` criterion is handed to a
# test writer: a `check` is read by a check the repository already runs, and a
# `reading` is a person's, standing uncovered with the reason.
TEST_FORM, CHECK_FORM, READING_FORM = "test", "check", "reading"
FORMS = (TEST_FORM, CHECK_FORM, READING_FORM)

OUTPUT_LINES = 20
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
CRITERION_ID = re.compile(r"^c[1-9][0-9]*$")

FORM: reader.Block = {
    "format": f"JSON, one file per item, `format: {FORMAT}`",
    "fields": {
        "format": FORMAT,
        "item": "the item, by identifier; a ledger read for another item is refused",
        "iterations": "how many iterations the goal has spent, counted by `iterate`",
        "last_iteration": "when `iterate` last counted, UTC; absent before the first",
        "criteria": "one entry per criterion, in the order the item states them",
    },
    "criterion": {
        "id": "c1, c2, ... by position, assigned when the ledger is opened",
        "text": "the criterion as the item states it",
        "state": " | ".join(STATES),
        "form": f"{' | '.join(FORMS)}, written by `classify`; absent before the criterion is "
                "classified, and only a `test` criterion is briefed to a writer",
        "reason": "why no test form exists; required where the state is uncovered, absent otherwise",
        "test": "the test the criterion is read by, registered by `test`; absent before one is",
        "check": "{command, source}: where the form is `check`, the check the repository already "
                 "runs and where it runs it; absent otherwise",
        "briefed": "every path a brief handed a writer for this criterion, which a later brief "
                   "gives back so the writer can write it again",
        "evidence": "required where the state is failing or passing, absent otherwise",
    },
    "test": {
        "files": "each file of the test, {path, digest}, the path relative to the tree's top",
        "command": "the one command that runs the test",
        "red": "{at, commit, status, output, taken}: the run that observed it fail, at the head "
               "or at the base with the test laid over it; its status is never zero",
        "confirmed": "{findings, head, worktree, taken[, dormant]}: the test critic's pass that "
                     "counted no firing finding, written by `confirm`; `dormant` lists each "
                     "reproduced finding the critic stated dormant, {id, claim, dormancy}; absent "
                     "until then, and dropped when the test is registered again",
    },
    "evidence": {
        "criterion": "the id of the criterion it was recorded against",
        "text": "a digest of that criterion's text when it was recorded",
        "head": "the commit the tree stood at",
        "worktree": "a digest of what the tree held beyond that commit",
        "config": "a digest of the configuration file the commands ran under",
        "files": "the test's files as they were when it ran; the confirmed test's, or refused; "
                 "`[]` for a check",
        "commands": "the test's or the check's command, verbatim, with its exit status and its "
                    "output's tail",
        "taken": "when, UTC",
    },
    "readings": {
        STATED: "opened, or a test registered and not yet run under its confirmation",
        FAILING: "the latest evidence is fresh and the confirmed test, or the check, exited "
                 "non-zero",
        PASSING: "the latest evidence is fresh and the confirmed test, or the check, exited zero",
        STALE: "evidence bound to a state other than the one the reading is taken at",
        UNCOVERED: "no test form, with the written reason",
    },
}

LEDGER_KEYS = {"format", "item", "iterations", "last_iteration", "criteria"}
CRITERION_KEYS = {"id", "text", "state", "form", "reason", "test", "check", "briefed",
                  "evidence"}
CHECK_KEYS = {"command", "source"}
DORMANT_KEYS = {"id", "claim", "dormancy"}
EVIDENCE_KEYS = {"criterion", "text", *BOUND, "files", "commands", "taken"}
COMMAND_KEYS = {"command", "status", "output"}
TEST_KEYS = {"files", "command", "red", "confirmed"}
FILE_KEYS = {"path", "digest"}
RED_KEYS = {"at", "commit", "status", "output", "taken"}
CONFIRMED_KEYS = {"findings", "head", "worktree", "taken", "dormant"}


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


# The record kinds that cross windows and that a merge, a review or a later leg is held to. Each
# is a carrier's own `SUBDIR`, and every one of them resolves through `record_store` (§ 11).
HELD = ("ledger", "qa", "ties", "releases", "research", "practices", "critics", "handbacks",
        "milestone", "checks", "performance", "tests", "scenarios", "announcements",
        "product-documents")
RECORDS = os.path.join("mjolnir", "records")
ADOPT_LOCK = ".adopt.lock"


def common_dir(root: str) -> str:
    """The repository's common git directory, which every work tree of one clone shares.

    The reader's `common_directory` resolves it, so the record store and the save store beside it
    are read off one resolution; this only turns its None into the refusal a record read raises.
    """
    common = reader.common_directory(root)
    if common is None:
        raise Unreadable(f"{root} is in no git repository, so it has no common git directory")
    return common


def record_store(resolved: reader.Config, root: str) -> str:
    """Where the records an item's work is held to are kept: inside the clone, outside every tree.

    ⛔ **The one resolution of the store for every kind `HELD` names** (§ 11). It is the clone's
    common git directory, beside the plans the save keeps there, and never `context.artifacts.dir`:

    - that key commonly names the system temporary directory, which macOS empties on a reboot and
      cleans of files untouched for three days, so a ledger, a bundle or a research document kept
      there was lost between a QA pass and the merge it was confirmed for (issue 846);
    - every tree of one clone reaches the same directory, so the ledger a start opened is the one
      the review reads, whichever tree each runs in;
    - it is inside no work tree, so nothing kept there enters the digest the evidence is bound to
      (`worktree_digest`) or a commit;
    - it names no environment variable, so no shell resolves it differently.

    What an earlier version kept under `context.artifacts.dir` is moved here the first time the
    store is resolved, by `_adopt`; an old store that cannot be resolved adopts nothing and never
    fails the caller. Each old store is listed in `ADOPTED_FROM` and adopted from on every later
    resolve as well, so a record left there is still moved once the configuration no longer names
    that directory (issue 850). A run's own process records (a deploy run, a live data step) stay
    under `config.run_record_store`.
    """
    new = os.path.join(common_dir(root), RECORDS)
    try:
        old: str | None = reader.run_record_store(resolved)
    except (reader.ConfigError, OSError):
        old = None
    olds = _adopted_from(new)
    if old is not None and os.path.realpath(old) != os.path.realpath(new):
        if old not in olds:
            _remember(new, old)
            olds.append(old)
    repository = repository_key(root)
    for each in olds:
        if os.path.realpath(each) != os.path.realpath(new):
            _adopt(each, new, repository)
    return new


# The old stores `record_store` has adopted from, one absolute path a line, under `RECORDS`.
ADOPTED_FROM = "adopted-from"


def _adopted_from(new: str) -> list[str]:
    """Every old store `new` has adopted from, in the order first seen; empty where none."""
    try:
        with open(os.path.join(new, ADOPTED_FROM), encoding="utf-8") as handle:
            return [line.strip() for line in handle if line.strip()]
    except OSError:
        return []


def _remember(new: str, old: str) -> None:
    """List `old` under `new`, once, under the adoption lock; a failure lists nothing."""
    try:
        os.makedirs(new, exist_ok=True)
        with open(os.path.join(new, ADOPT_LOCK), "a", encoding="utf-8") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                if old not in _adopted_from(new):
                    with open(os.path.join(new, ADOPTED_FROM), "a", encoding="utf-8") as listed:
                        listed.write(old + "\n")
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        return


def _holds_files(path: str) -> bool:
    """Whether `path` holds anything but lock files, at any depth."""
    if not os.path.isdir(path) or os.path.islink(path):
        return os.path.lexists(path) and not path.endswith(".lock")
    try:
        names = os.listdir(path)
    except OSError:
        return False
    return any(not name.endswith(".lock") and _holds_files(os.path.join(path, name))
               for name in names)


def _pending(old: str, repository: str) -> list[tuple[str, str]]:
    """Each kind with an entry left at `old` for `repository`, lock files aside."""
    return [(sub, os.path.join(old, sub, repository)) for sub in HELD
            if _holds_files(os.path.join(old, sub, repository))]


def _move(source: str, target: str) -> None:
    """Move one entry, a file or a directory, renaming where it can and copying where it cannot.

    A copy keeps each file's modification time (`copy2`), so a record moved across filesystems
    reads as written when it was, as a renamed one does.
    """
    try:
        os.rename(source, target)
        return
    except OSError as error:
        import errno  # noqa: PLC0415

        if error.errno != errno.EXDEV:
            raise
    import shutil  # noqa: PLC0415

    scratch = target + ".adopting"
    if os.path.isdir(scratch) and not os.path.islink(scratch):
        shutil.rmtree(scratch)
    elif os.path.lexists(scratch):
        os.unlink(scratch)
    if os.path.isdir(source) and not os.path.islink(source):
        shutil.copytree(source, scratch, symlinks=True)
        os.rename(scratch, target)
        shutil.rmtree(source)
    else:
        shutil.copy2(source, scratch, follow_symlinks=False)
        os.rename(scratch, target)
        os.unlink(source)


def _beside(target: str) -> str:
    """A name beside `target` that nothing holds, for a copy kept rather than lost."""
    n = 1
    while os.path.lexists(f"{target}.superseded-{n}"):
        n += 1
    return f"{target}.superseded-{n}"


def _same(one: str, other: str) -> bool:
    """Whether two files hold the same bytes."""
    import filecmp  # noqa: PLC0415

    if not (os.path.isfile(one) and os.path.isfile(other)):
        return False
    return filecmp.cmp(one, other, shallow=False)


@contextlib.contextmanager
def _entry_lock(entry: str) -> Iterator[None]:
    """Hold the lock a writer takes on `entry` (`_locked`), so no write in progress is moved."""
    with open(entry + ".lock", "a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _merge(source: str, target: str) -> None:
    """Move `source` to `target`, losing nothing either side holds.

    - Nothing at `target` ⇒ moved.
    - Two directories ⇒ merged entry by entry, by this same rule.
    - Two files with the same bytes ⇒ the old copy is dropped.
    - Two files that differ ⇒ the one written later keeps the name, and the other is kept beside
      it as `<name>.superseded-<n>`: a session still on the old code may have written after the
      move, so which one is current is the times' to say and nothing is deleted on a guess.
    """
    if not os.path.lexists(target):
        if os.path.isdir(source) and not os.path.islink(source):
            _move(source, target)
            return
        with _entry_lock(source):
            if os.path.lexists(source):
                _move(source, target)
        return
    source_dir = os.path.isdir(source) and not os.path.islink(source)
    target_dir = os.path.isdir(target) and not os.path.islink(target)
    if source_dir and target_dir:
        for name in sorted(os.listdir(source)):
            if not name.endswith(".lock"):
                _merge(os.path.join(source, name), os.path.join(target, name))
        with contextlib.suppress(OSError):
            os.rmdir(source)
        return
    with _entry_lock(source):
        if not os.path.lexists(source):
            return
        if _same(source, target):
            os.unlink(source)
        elif not source_dir and not target_dir \
                and os.lstat(source).st_mtime_ns > os.lstat(target).st_mtime_ns:
            os.rename(target, _beside(target))
            _move(source, target)
        else:
            _move(source, _beside(target))


def _adopt(old: str, new: str, repository: str) -> None:
    """Move what `old` keeps for `repository` under `new`, once, under an exclusive lock.

    Each entry is re-read under the lock, so two sessions resolving the store at once move each
    entry once, and each file is moved under the lock its writers take, so a write in progress is
    finished before it moves. Where an entry is at both places nothing is deleted on a guess, by
    `_merge`. A lock file is left where it is: a session still on the old code may hold it. ⚠️ Any
    failure moves what it could and is swallowed, since a store that could not adopt is still the
    store, and what it could not move is moved on a later resolve.
    """
    if not _pending(old, repository):
        return
    try:
        os.makedirs(new, exist_ok=True)
        with open(os.path.join(new, ADOPT_LOCK), "a", encoding="utf-8") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                for sub, source in _pending(old, repository):
                    target_dir = os.path.join(new, sub, repository)
                    os.makedirs(target_dir, exist_ok=True)
                    for name in sorted(os.listdir(source)):
                        if not name.endswith(".lock"):
                            _merge(os.path.join(source, name), os.path.join(target_dir, name))
                    for emptied in (source, os.path.dirname(source)):
                        with contextlib.suppress(OSError):
                            os.rmdir(emptied)
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        return


def path_for(resolved: reader.Config, root: str, item: str) -> str:
    """Where the item's ledger is kept: the clone's record store (`record_store`, § 11)."""
    return item_file(record_store(resolved, root), repository_key(root), item)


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
    # A check's evidence runs no test file, so it names none; a test's is held to its
    # registered files by `validate`, which refuses an empty list there.
    if value.get("files") != []:
        _files(value.get("files"), f"{where}'s evidence")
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


def _files(value: reader.Value, where: str) -> list[reader.Block]:
    if not isinstance(value, list) or not value:
        raise LedgerError(f"{where} names no file ({CITATION}).")
    held: list[reader.Block] = []
    for index, entry in enumerate(value):
        if not isinstance(entry, dict):
            raise LedgerError(f"{where}'s file {index + 1} is not a mapping ({CITATION}).")
        _keys(entry, FILE_KEYS, f"{where}'s file {index + 1}")
        _text(entry.get("path"), f"{where}'s file {index + 1} `path`")
        digest = entry.get("digest")
        if not isinstance(digest, str) or not DIGEST.match(digest):
            raise LedgerError(f"{where}'s file {index + 1} carries no digest ({CITATION}).")
        held.append(entry)
    return held


def _test(value: reader.Value, where: str) -> reader.Block:
    """The criterion's test where it holds to the format; a refusal naming what does not."""
    if not isinstance(value, dict):
        raise LedgerError(f"{where}'s test is not a mapping ({CITATION}).")
    _keys(value, TEST_KEYS, f"{where}'s test")
    _files(value.get("files"), f"{where}'s test")
    _text(value.get("command"), f"{where}'s test `command`")
    red = value.get("red")
    if not isinstance(red, dict):
        raise LedgerError(
            f"{where}'s test carries no observed red; a test is registered only on a red it was "
            f"seen to give ({CITATION})."
        )
    _keys(red, RED_KEYS, f"{where}'s red")
    if red.get("at") not in RED_AT:
        raise LedgerError(f"{where}'s red was taken at {red.get('at')!r}, not one of "
                          f"{', '.join(RED_AT)} ({CITATION}).")
    commit = red.get("commit")
    if not isinstance(commit, str) or not SHA.match(commit):
        raise LedgerError(f"{where}'s red carries no commit it ran at ({CITATION}).")
    status = red.get("status")
    if not _count(status) or status == 0:
        raise LedgerError(
            f"{where}'s red exited {status!r}; a red is a run that exited non-zero, never one "
            f"written over a pass ({CITATION})."
        )
    _text(red.get("taken"), f"{where}'s red `taken`")
    confirmed = value.get("confirmed")
    if confirmed is not None:
        if not isinstance(confirmed, dict):
            raise LedgerError(f"{where}'s confirmation is not a mapping ({CITATION}).")
        _keys(confirmed, CONFIRMED_KEYS, f"{where}'s confirmation")
        for part, shape in (("findings", DIGEST), ("head", SHA), ("worktree", DIGEST)):
            held = confirmed.get(part)
            if not isinstance(held, str) or not shape.match(held):
                raise LedgerError(f"{where}'s confirmation carries no `{part}` ({CITATION}).")
        _text(confirmed.get("taken"), f"{where}'s confirmation `taken`")
        if "dormant" in confirmed:
            dormant = confirmed.get("dormant")
            if not isinstance(dormant, list):
                raise LedgerError(f"{where}'s confirmation `dormant` is not a list ({CITATION}).")
            for index, held in enumerate(dormant):
                if not isinstance(held, dict):
                    raise LedgerError(f"{where}'s dormant finding {index + 1} is not a mapping "
                                      f"({CITATION}).")
                _keys(held, DORMANT_KEYS, f"{where}'s dormant finding {index + 1}")
                for part in sorted(DORMANT_KEYS):
                    _text(held.get(part), f"{where}'s dormant finding {index + 1} `{part}`")
    return value


def _check(value: reader.Value, where: str) -> reader.Block:
    """The criterion's check where it holds to the format; a refusal naming what does not."""
    if not isinstance(value, dict):
        raise LedgerError(f"{where}'s check is not a mapping ({CITATION}).")
    _keys(value, CHECK_KEYS, f"{where}'s check")
    _text(value.get("command"), f"{where}'s check `command`")
    _text(value.get("source"), f"{where}'s check `source`")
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
        form = entry.get("form")
        if "form" in entry and form not in FORMS:
            raise LedgerError(f"{where}'s form {form!r} is not one of {', '.join(FORMS)} "
                              f"({CITATION}).")
        if form == READING_FORM and state != UNCOVERED:
            raise LedgerError(
                f"{where} is a person's reading and stands {state}; a reading stands uncovered, "
                f"with the reason naming who reads it and where ({CITATION})."
            )
        check = _check(entry["check"], where) if "check" in entry else None
        if (check is not None) != (form == CHECK_FORM):
            raise LedgerError(
                f"{where} is of form {form!r} and {'carries' if check else 'carries no'} check; "
                f"a check is carried exactly where the form is `check` ({CITATION})."
            )
        if "test" in entry and form in (CHECK_FORM, READING_FORM):
            raise LedgerError(f"{where} is of form {form!r} and carries a test; only a `test` "
                              f"criterion is read by a test ({CITATION}).")
        briefed = entry.get("briefed")
        if "briefed" in entry and (not isinstance(briefed, list) or not all(
                isinstance(path, str) and path.strip() for path in briefed)):
            raise LedgerError(f"{where}'s `briefed` is not a list of paths ({CITATION}).")
        test = _test(entry["test"], where) if "test" in entry else None
        if state in (FAILING, PASSING) and check is not None:
            evidence = _evidence(entry.get("evidence"), where, f"c{index + 1}", text)
            ran = [reader.as_text(command.get("command"))
                   for command in reader.as_blocks(evidence.get("commands"))]
            if ran != [check.get("command")] or evidence.get("files") != []:
                raise LedgerError(
                    f"{where}'s evidence ran {ran}, not its check; a check's state is read off "
                    f"that check and nothing else ({CITATION})."
                )
            statuses = _statuses(evidence)
            if (state == PASSING) != all(status == 0 for status in statuses):
                raise LedgerError(
                    f"{where} reads {state} over evidence whose commands exited {statuses}; the "
                    f"state is the evidence's, never written over it ({CITATION})."
                )
        elif state in (FAILING, PASSING):
            evidence = _evidence(entry.get("evidence"), where, f"c{index + 1}", text)
            if test is None or not isinstance(test.get("confirmed"), dict):
                raise LedgerError(
                    f"{where} reads {state} with no confirmed test; a criterion moves to failing "
                    f"or passing only on a test whose red was observed and which a test critic "
                    f"confirmed ({CITATION})."
                )
            ran = [reader.as_text(command.get("command"))
                   for command in reader.as_blocks(evidence.get("commands"))]
            if ran != [test.get("command")] or evidence.get("files") != test.get("files"):
                raise LedgerError(
                    f"{where}'s evidence ran {ran} over other files than its confirmed test; "
                    f"a state is read off that same test and nothing else ({CITATION})."
                )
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


def _inside(root: str, given: str) -> str:
    """`given` as a path relative to the tree's top, refused where it leaves the tree."""
    tree = os.path.realpath(top(root))
    full = os.path.realpath(given if os.path.isabs(given) else os.path.join(root, given))
    relative = os.path.relpath(full, tree)
    if relative == os.curdir or relative.split(os.sep)[0] == os.pardir:
        raise LedgerError(f"{given} is outside the tree {tree}; a test is a file of the item's "
                          f"tree ({CITATION}).")
    return relative


def file_digests(root: str, paths: list[str]) -> list[reader.Value]:
    """Each test file, by its path from the tree's top, with a digest of what it holds now.

    ⛔ A file the repository ignores is refused: the binding reads no ignored
    file, so an ignored test could change under a passing reading unseen.
    """
    if not paths:
        raise LedgerError(f"a test names one file or more ({CITATION}).")
    tree = top(root)
    held: list[reader.Value] = []
    for given in paths:
        relative = _inside(root, given)
        full = os.path.join(tree, relative)
        if not os.path.isfile(full):
            raise LedgerError(f"the test file {relative} is not a file in the tree ({CITATION}).")
        ignored = subprocess.run(["git", "-C", tree, "check-ignore", "-q", "--", relative],
                                 capture_output=True, check=False)
        if ignored.returncode == 0:
            raise LedgerError(
                f"the test file {relative} is one the repository ignores, which the binding does "
                f"not read, so it could change under a reading unseen ({CITATION})."
            )
        with open(full, "rb") as handle:
            held.append({"path": relative, "digest": hashlib.sha256(handle.read()).hexdigest()})
    return held


def missed(findings: reader.Block) -> list[reader.Value]:
    """What a refused test failed to encode: each firing finding whose probe reproduced.

    Read off the exit status each run gave and never off the binding, since the
    test it was about is gone by the time its successor is briefed. ⛔ A dormant
    finding is not handed on: it names a defect the tree does not have, and a
    writer briefed with every mutation a critic can think of writes a test
    hardened against code nobody wrote, round after round.
    """
    import critic  # noqa: E402 -- imported here, since the critic's carrier imports this one

    return [{"claim": finding.get("claim"), "where": finding.get("where")}
            for finding in reader.as_blocks(findings.get("findings"))
            if critic.reproduced(finding) and finding.get("firing") is not False]


def _own_paths(entry: reader.Block) -> set[str]:
    """Every path this criterion's briefs handed out or its registered test holds."""
    held = {reader.as_text(path) for path in reader.as_texts(entry.get("briefed") or [])}
    test = reader.as_block(entry.get("test"))
    held |= {reader.as_text(file.get("path")) for file in reader.as_blocks(test.get("files"))}
    return {path for path in held if path}


def _form_is_test(entry: reader.Block, ident: str, act: str, unclassified: bool = False) -> None:
    """Refuse `act` over a criterion not classified as read by a test.

    `unclassified` admits a criterion nobody classified: the brief is where
    classification is required, since it is what dispatches a writer, and a test
    registered without one was written by no writer this carrier briefed.
    """
    form = entry.get("form")
    if form == TEST_FORM or (form is None and unclassified):
        return
    if form is None:
        raise LedgerError(
            f"criterion {ident} is not classified; `classify` says first whether it is read by a "
            f"test, by a check the repository already runs, or by a person, and only a test "
            f"criterion {act} ({CITATION})."
        )
    raise LedgerError(f"criterion {ident} is of form {form!r}; only a test criterion {act} "
                      f"({CITATION}).")


def comment_rule(skills_root: str) -> str:
    try:
        return surface.whole_unit(COMMENT_RULE, skills_root)
    except LookupError as error:
        raise LedgerError(f"the rule on comments in code cannot be handed over: {error} "
                          f"({CITATION}).") from error


def brief(ledger: reader.Block, ident: str, interface: str, root: str,
          paths: list[str], previous: list[reader.Value] | None = None, *,
          asked: list[str] | None = None, skills_root: str = ".") -> reader.Block:
    """What the test writer is handed for one criterion, and nothing of the implementation.

    The criterion is the ledger's own text, verbatim. ⛔ Each path is a file the
    tree does not hold yet, or one this criterion's own earlier brief or test
    holds, which `hand_out` gives back before the writer runs: the writer holds no
    tool that reads, so it can only create a file. Where a test was refused, what
    its critic reproduced firing goes with the brief, so the next test is written
    against what the last one missed. The surface's rule on comments in code goes
    with every brief, beside each comment somebody asked for.
    """
    entry = _criterion(ledger, ident)
    _form_is_test(entry, ident, "is briefed to a test writer")
    _text(interface, "the interface statement")
    if not paths:
        raise LedgerError(f"the writer is handed one path or more to write ({CITATION}).")
    tree = top(root)
    own = _own_paths(entry)
    others: set[str] = set()
    for other in reader.as_blocks(ledger.get("criteria")):
        if other.get("id") != ident:
            others |= _own_paths(other)
    write: list[reader.Value] = []
    for given in paths:
        relative = _inside(root, given)
        if relative in others:
            raise LedgerError(
                f"{relative} is a path another criterion's brief or test holds; a path is one "
                f"criterion's, so giving it back never removes another's test ({CITATION})."
            )
        if os.path.lexists(os.path.join(tree, relative)) and relative not in own:
            raise LedgerError(
                f"{relative} already exists and is not a path this criterion's own brief or test "
                f"holds; the test writer reads nothing, so it writes only a file the tree does "
                f"not hold yet or one the carrier gives back ({CITATION})."
            )
        write.append(relative)
    handed: reader.Block = {"item": ledger.get("item"), "criterion": ident,
                            "text": entry.get("text"), "interface": interface, "write": write,
                            "comments": {"rule": comment_rule(skills_root),
                                         "asked": [*(asked or [])]}}
    if previous:
        handed["missed"] = [*previous]
    return handed


def hand_out(path: str, item: str, ident: str, interface: str, root: str,
             paths: list[str], previous: list[reader.Value] | None = None, *,
             asked: list[str] | None = None, skills_root: str = ".") -> reader.Block:
    """Brief the writer, giving back the criterion's own paths it is to write again.

    ⛔ Only a path this criterion's earlier brief handed out, or its registered
    test holds, is removed, and only once every path of the brief is admitted.
    Removing a registered test's file drops the registration with its evidence:
    a test written again is a new test, read only off its own red.
    """
    tree = top(root)
    with _locked(path):
        ledger = load(path, item)
        handed = brief(ledger, ident, interface, root, paths, previous,
                       asked=asked, skills_root=skills_root)
        entry = _criterion(ledger, ident)
        test_files = {reader.as_text(file.get("path"))
                      for file in reader.as_blocks(reader.as_block(entry.get("test")).get("files"))}
        write = [reader.as_text(relative) for relative in reader.as_texts(handed.get("write") or [])]
        replaced: list[reader.Value] = []
        for relative in write:
            full = os.path.join(tree, relative)
            if os.path.lexists(full):
                os.remove(full)
                replaced.append(relative)
        if test_files & set(write) and "test" in entry:
            for dropped in ("test", "evidence"):
                entry.pop(dropped, None)
            if entry.get("state") in (FAILING, PASSING):
                entry["state"] = STATED
        held = [reader.as_text(given) for given in reader.as_texts(entry.get("briefed") or [])]
        entry["briefed"] = [*held, *[relative for relative in write if relative not in held]]
        save(path, ledger)
    if replaced:
        handed["replaced"] = replaced
    return handed


def _export(root: str, commit: str, where: str) -> None:
    """The tree at `commit`, written out under `where` without registering a work tree."""
    archive = _git(top(root), "archive", "--format=tar", commit)
    with tarfile.open(fileobj=io.BytesIO(archive)) as held:
        if hasattr(tarfile, "data_filter"):
            held.extractall(where, filter="data")
        else:  # pragma: no cover -- a Python older than the filter
            held.extractall(where)


def observe_red(root: str, config: str, files: list[reader.Value], command: str,
                base: str | None = None, timeout: float | None = None) -> reader.Block:
    """Run the test where its behaviour is absent, and return the red it gave.

    Without `base`, at the tree as it stands, which is where a test written
    before the work reddens. With it, at the commit the item's branch shares with
    `base`, the test's files laid over it, which is where a test written after
    the work reddens: the order a test is written in is the implementing leg's,
    and either one has a place its red is observed. ⛔ A run that exited zero, or
    timed out, observed no red, and nothing is registered.
    """
    _text(command, "the test's command")
    tree = top(root)
    offset = os.path.relpath(os.path.realpath(root), os.path.realpath(tree))
    with tempfile.TemporaryDirectory() as scratch:
        if base is None:
            at, commit, cwd = "head", head(root), root
            before = binding(root, config)
        else:
            at = "base"
            commit = _git(tree, "merge-base", "HEAD", base).decode("ascii").strip()
            _export(root, commit, scratch)
            for entry in reader.as_blocks(files):
                relative = reader.as_text(entry.get("path"))
                target = os.path.join(scratch, relative)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(os.path.join(tree, relative), "rb") as source, \
                        open(target, "wb") as out:
                    out.write(source.read())
            cwd = os.path.join(scratch, offset) if offset != os.curdir else scratch
            before = None
        try:
            done = subprocess.run(command, shell=True, cwd=cwd, capture_output=True,
                                  timeout=timeout, check=False)
        except subprocess.TimeoutExpired as expired:
            raise LedgerError(
                f"the test timed out at the {at} after {expired.timeout}s; a run that settled "
                f"nothing observed no red, and nothing was registered ({CITATION})."
            ) from expired
    if before is not None and stale_by(before, binding(root, config)):
        raise LedgerError(f"the tree changed while the test ran, so its red is about no one "
                          f"state of it; nothing was registered ({CITATION}).")
    if done.returncode == 0:
        raise LedgerError(
            f"the test exited 0 at the {at} ({commit[:12]}), so no red was observed; a test is "
            f"registered only on a red, taken where its behaviour is absent -- at the head "
            f"before the work, or at the base after it ({CITATION})."
        )
    return {"at": at, "commit": commit, "status": done.returncode,
            "output": _tail(done.stdout + done.stderr), "taken": _now()}


def command_names(root: str, command: str, files: list[reader.Value]) -> None:
    """Refuse a command that is not bound to the test's files.

    ⛔ The command has to name one of the files, and every untracked file it
    names has to be one of them. An untracked file is where a test lives, and
    one the command runs without registering could be edited after the red and
    the confirmation while `record` still read the result as that same test. A
    tracked file it names is bound by the head instead.
    """
    registered = {reader.as_text(reader.as_block(held).get("path")) for held in files}
    tree = top(root)
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    named: set[str] = set()
    for word in words:
        full = os.path.realpath(word if os.path.isabs(word) else os.path.join(root, word))
        relative = os.path.relpath(full, os.path.realpath(tree))
        if relative.split(os.sep)[0] == os.pardir or not os.path.isfile(full):
            continue
        tracked = subprocess.run(["git", "-C", tree, "ls-files", "--error-unmatch", "--", relative],
                                 capture_output=True, check=False).returncode == 0
        if relative in registered:
            named.add(relative)
        elif not tracked:
            raise LedgerError(
                f"the command runs {relative}, an untracked file the test does not register; it "
                f"could change after the red unseen, so it is registered with `--file` or not run "
                f"({CITATION})."
            )
    if not named:
        raise LedgerError(f"the command names none of the test's files {sorted(registered)}; a "
                          f"test's command runs the test ({CITATION}).")


def register_test(path: str, item: str, ident: str, root: str, files: list[reader.Value],
                  command: str, red: reader.Block) -> reader.Block:
    """Register the criterion's test over the red it gave.

    ⛔ The files are read again under the lock and refused where they moved
    since the red, and registering drops any earlier confirmation and evidence:
    they were about another test, and a state is read only off this one.
    """
    command_names(root, command, files)
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        _form_is_test(entry, ident, "registers a test", unclassified=True)
        now = file_digests(root, [reader.as_text(reader.as_block(held).get("path"))
                                  for held in files])
        if now != files:
            raise LedgerError(f"the test's files changed after its red was observed; nothing was "
                              f"registered ({CITATION}).")
        for dropped in ("reason", "evidence"):
            entry.pop(dropped, None)
        entry["state"] = STATED
        entry["test"] = {"files": files, "command": command, "red": red}
        save(path, ledger)
    return entry


def _registered(entry: reader.Block, root: str, ident: str) -> reader.Block:
    """The criterion's test, refused where none is registered or its files moved since."""
    test = entry.get("test")
    if not isinstance(test, dict):
        raise LedgerError(
            f"criterion {ident} has no registered test; `test` registers one on its observed red "
            f"({CITATION})."
        )
    held = reader.as_block(test)
    files = reader.as_blocks(held.get("files"))
    now = file_digests(root, [reader.as_text(entry.get("path")) for entry in files])
    if now != held.get("files"):
        raise LedgerError(
            f"criterion {ident}'s test files changed since its red was observed; a changed test "
            f"is a new test, registered again on its own red ({CITATION})."
        )
    return held


def confirm(path: str, item: str, ident: str, root: str, findings: reader.Block) -> reader.Block:
    """Record the test critic's pass over the criterion's test, where that pass counted nothing.

    ⛔ Refused unless the pass is the critic's `test` use, read at the head the
    tree stands at, with every probe run at the tree's state now and none of
    them counted firing. A probe left unrun is no confirmation: an unrun probe
    counts nothing, and a pass that never ran its probes would confirm by omission.
    A reproduced finding the critic states dormant -- a mutation the test would
    miss, where the tree has no such defect -- is kept on the confirmation and
    does not refuse it: a critic can always name one more, so a confirmation
    waiting on none never comes.
    """
    import critic  # noqa: E402 -- imported here, since the critic's carrier imports this one

    if findings.get("use") != "test":
        raise LedgerError(f"the findings are the critic's {findings.get('use')!r} use; a test is "
                          f"confirmed only by the `test` use (§ 45, {CITATION}).")
    if findings.get("criterion") != ident:
        raise LedgerError(
            f"the critic's pass judged criterion {findings.get('criterion')!r}, not {ident}; one "
            f"pass confirms the one criterion's test it names ({CITATION})."
        )
    tally = critic.tally(findings, root)
    if not tally.get("read_at_this_head"):
        raise LedgerError(
            f"the critic read at {findings.get('head')!r}, not at the head the tree stands at; "
            f"it confirmed another state of the test ({CITATION})."
        )
    unrun = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("unreproduced"))
             if entry.get("why") == "probe not run"]
    stale = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("stale"))]
    if unrun or stale:
        raise LedgerError(
            f"the critic's probes {unrun + stale} were not run at the tree's state now; "
            f"`critic.py reproduce` runs them before a pass can confirm anything ({CITATION})."
        )
    counted = reader.as_blocks(tally.get("counted"))
    firing = [reader.as_text(entry.get("id")) for entry in counted
              if entry.get("firing") is not False]
    if firing:
        raise LedgerError(
            f"the test critic's firing findings {firing} reproduced against this test, so it is "
            f"not confirmed: write it again from the criterion ({CITATION})."
        )
    dormant: list[reader.Value] = [
        {"id": reader.as_text(entry.get("id")), "claim": reader.as_text(entry.get("claim")),
         "dormancy": reader.as_text(entry.get("dormancy"))} for entry in counted]
    digest = hashlib.sha256(json.dumps(findings, sort_keys=True).encode("utf-8")).hexdigest()
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        _form_is_test(entry, ident, "is confirmed", unclassified=True)
        test = _registered(entry, root, ident)
        confirmation: reader.Block = {"findings": digest, "head": head(root),
                                      "worktree": worktree_digest(root), "taken": _now()}
        if dormant:
            confirmation["dormant"] = dormant
        test["confirmed"] = confirmation
        save(path, ledger)
    return entry


def record(path: str, item: str, ident: str, root: str, config: str,
           timeout: float | None = None) -> reader.Block:
    """Run the criterion's confirmed test, and record what it exited as the criterion's state.

    ⛔ Refused where the criterion has no test, where its test was never
    confirmed, and where the test's files moved since: `failing` is reached only
    over a confirmed test, and `passing` only over that same test green at the
    head the evidence is bound to. A criterion of form `check` is read by the
    check the repository already runs instead, with no red and no critic: the
    check was not written from this item's implementation, so there is nothing
    for a red or a critic to tell apart.
    """
    held = _criterion(load(path, item), ident)
    if held.get("form") == CHECK_FORM:
        return _record_check(path, item, ident, root, config, held, timeout)
    test = _registered(held, root, ident)
    if not isinstance(test.get("confirmed"), dict):
        raise LedgerError(
            f"criterion {ident}'s test was never confirmed; a criterion moves to failing or "
            f"passing only on a test a test critic confirmed (`confirm`, {CITATION})."
        )
    evidence = run_evidence(root, config, [reader.as_text(test.get("command"))], timeout)
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        if entry.get("test") != test:
            raise LedgerError(f"criterion {ident}'s test was registered again while it ran; "
                              f"nothing was recorded ({CITATION}).")
        entry.pop("reason", None)
        entry["evidence"] = {"criterion": ident,
                             "text": text_digest(reader.as_text(entry.get("text"))),
                             **evidence, "files": test.get("files")}
        entry["state"] = PASSING if all(status == 0 for status in _statuses(evidence)) else FAILING
        save(path, ledger)
    return entry


def _record_check(path: str, item: str, ident: str, root: str, config: str,
                  held: reader.Block, timeout: float | None) -> reader.Block:
    """Run the criterion's check and record what it exited as the criterion's state."""
    check = reader.as_block(held.get("check"))
    command = reader.as_text(check.get("command"))
    evidence = run_evidence(root, config, [command], timeout)
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        if entry.get("check") != check:
            raise LedgerError(f"criterion {ident}'s check was classified again while it ran; "
                              f"nothing was recorded ({CITATION}).")
        entry["evidence"] = {"criterion": ident,
                             "text": text_digest(reader.as_text(entry.get("text"))),
                             **evidence, "files": []}
        entry["state"] = PASSING if all(status == 0 for status in _statuses(evidence)) else FAILING
        save(path, ledger)
    return entry


def classify(path: str, item: str, ident: str, form: str, command: str | None = None,
             source: str | None = None, reason: str | None = None) -> reader.Block:
    """Say which form the criterion is read in, before any writer is briefed for it.

    ⛔ A `check` names the command the repository already runs and where it runs
    it; a `reading` names, as its reason, who reads it and where, and stands
    uncovered. Classifying again drops what the earlier form left -- its test,
    its check and its evidence -- since none of it reads the criterion any more.
    """
    if form not in FORMS:
        raise LedgerError(f"the form {form!r} is not one of {', '.join(FORMS)} ({CITATION}).")
    if form == CHECK_FORM and not ((command or "").strip() and (source or "").strip()):
        raise LedgerError(
            f"a check names the command the repository already runs and where it runs it "
            f"(`--command`, `--source`); criterion {ident} carries no check without both "
            f"({CITATION})."
        )
    if form == READING_FORM and not (reason or "").strip():
        raise LedgerError(
            f"a person's reading stands uncovered with a reason naming who reads it and where; "
            f"criterion {ident} carries none ({CITATION})."
        )
    if form != CHECK_FORM and (command or source):
        raise LedgerError(f"`--command` and `--source` name a check, and criterion {ident} is "
                          f"classified {form!r} ({CITATION}).")
    if form != READING_FORM and reason:
        raise LedgerError(f"`--reason` is a reading's, and criterion {ident} is classified "
                          f"{form!r}; `uncover` stands a test criterion with no test form "
                          f"({CITATION}).")
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        previous = entry.get("form")
        # ⛔ A first classification as `test` keeps what the criterion already holds: a test
        # registered before it was classified is still the test that reads it.
        if form != TEST_FORM or previous not in (None, TEST_FORM):
            for dropped in ("test", "check", "evidence", "reason"):
                entry.pop(dropped, None)
            entry["state"] = STATED
        entry["form"] = form
        if form == CHECK_FORM:
            entry["check"] = {"command": (command or "").strip(), "source": (source or "").strip()}
        elif form == READING_FORM:
            entry["state"] = UNCOVERED
            entry["reason"] = (reason or "").strip()
        save(path, ledger)
    return entry


def check_writer(text: str) -> list[str]:
    """Every reason the test writer's definition is refused; empty where it holds."""
    import critic  # noqa: E402 -- imported here, since the critic's carrier imports this one

    return critic.check_agent(text, WRITER_TOOLS, "the test writer", "writing", CITATION)


def uncover(path: str, item: str, ident: str, reason: str) -> reader.Block:
    """Stand a criterion with no test form as uncovered, with the reason it has none."""
    if not reason.strip():
        raise LedgerError(
            f"criterion {ident} cannot stand as uncovered with no written reason ({CITATION})."
        )
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        if entry.get("form") == CHECK_FORM:
            raise LedgerError(
                f"criterion {ident} is read by the check {reader.as_block(entry.get('check'))}; "
                f"`classify` it again before standing it uncovered ({CITATION})."
            )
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


GRADED_FAILING, UNGRADED = "failing", "ungraded"


def test_paths(ledger: reader.Block) -> list[str]:
    """Every file of every registered test, relative to the tree's top, each once."""
    paths: set[str] = set()
    for entry in reader.as_blocks(ledger.get("criteria")):
        test = reader.as_block(entry.get("test"))
        for held in reader.as_blocks(test.get("files")):
            paths.add(reader.as_text(held.get("path")))
    return sorted(path for path in paths if path)


def grade(ledger: reader.Block, root: str, config: str,
          timeout: float | None = None) -> reader.Block:
    """Run every confirmed test in `root` and count the criteria the tree holds, writing nothing.

    ⛔ What § 50 grades an attempt by: the ledger's own checks, run in the attempt's tree, and
    never a judgement of its work. ⛔ Nothing is recorded -- the ledger is one file for every tree
    of the repository, and evidence taken in a tree the pipeline then removes is evidence about no
    state anything reads. A criterion standing uncovered holds in every tree alike; one whose test
    files the tree changed grades as failing, since a changed test is a new test; one with no
    confirmed test is ungraded and named.
    """
    rows: list[reader.Value] = []
    held = 0
    ungraded: list[reader.Value] = []
    for entry in reader.as_blocks(ledger.get("criteria")):
        ident = reader.as_text(entry.get("id"))
        if entry.get("state") == UNCOVERED:
            rows.append({"id": ident, "reading": UNCOVERED})
            held += 1
            continue
        if entry.get("form") == CHECK_FORM:
            command = reader.as_text(reader.as_block(entry.get("check")).get("command"))
            statuses = _statuses(run_evidence(root, config, [command], timeout))
            passed = all(status == 0 for status in statuses)
            held += 1 if passed else 0
            rows.append({"id": ident, "reading": PASSING if passed else GRADED_FAILING,
                         "status": statuses[0] if statuses else None})
            continue
        test = reader.as_block(entry.get("test"))
        if not isinstance(test.get("confirmed"), dict):
            ungraded.append(ident)
            rows.append({"id": ident, "reading": UNGRADED,
                         "why": "no confirmed test is registered for it"})
            continue
        try:
            registered = _registered(entry, root, ident)
            evidence = run_evidence(root, config, [reader.as_text(registered.get("command"))],
                                    timeout)
        except LedgerError as error:
            rows.append({"id": ident, "reading": GRADED_FAILING, "why": str(error)})
            continue
        passed = all(status == 0 for status in _statuses(evidence))
        held += 1 if passed else 0
        rows.append({"id": ident, "reading": PASSING if passed else GRADED_FAILING,
                     "status": _statuses(evidence)[0] if _statuses(evidence) else None})
    return {"item": ledger.get("item"), "at": head(root), "criteria": rows, "held": held,
            "of": len(rows), "ungraded": ungraded}


def read(ledger: reader.Block, now: reader.Block) -> reader.Block:
    """Every criterion's reading at the binding `now`, and whether the ledger holds."""
    readings: list[reader.Value] = []
    open_ids: list[reader.Value] = []
    for entry in reader.as_blocks(ledger.get("criteria")):
        state = reader.as_text(entry.get("state"))
        reading: reader.Block = {"id": entry.get("id"), "text": entry.get("text"), "stored": state}
        if "form" in entry:
            reading["form"] = entry.get("form")
        if "check" in entry:
            reading["check"] = entry.get("check")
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


# The subcommands that write the ledger, each refused to a session not holding the item's claim.
WRITES = ("init", "classify", "brief", "test", "confirm", "record", "uncover", "iterate")


def build_parser() -> argparse.ArgumentParser:
    """The command line. ⚠️ The subcommand's dest is `operation`, never `command`, which
    `record --command` writes."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("form")
    writer = sub.add_parser("writer")
    writer.add_argument("--file", default=WRITER, help="the test writer's definition to hold")
    for name in ("path", "init", "classify", "brief", "test", "confirm", "record", "uncover",
                 "iterate", "read", "grade"):
        command = sub.add_parser(name)
        command.add_argument("--item", required=True)
        command.add_argument("--root", default=".", help="the tree the item's work is in")
        if name == "init":
            command.add_argument("--criterion", action="append", required=True,
                                 help="a criterion as the item states it, once per criterion")
        if name in ("classify", "brief", "test", "confirm", "record", "uncover"):
            command.add_argument("--criterion", required=True, help="the criterion's id")
        if name == "classify":
            command.add_argument("--form", required=True, choices=FORMS,
                                 help="test: a writer writes its test; check: a check the "
                                      "repository already runs; reading: a person's")
            command.add_argument("--command", default=None,
                                 help="for a check: the command the repository already runs")
            command.add_argument("--source", default=None,
                                 help="for a check: where the repository runs it")
            command.add_argument("--reason", default=None,
                                 help="for a reading: who reads it, and where")
        if name == "brief":
            command.add_argument("--interface", required=True,
                                 help="a file stating how the behaviour is called, and no more")
            command.add_argument("--path", action="append", required=True,
                                 help="a file the writer is to create, once per file")
            command.add_argument("--findings", default=None,
                                 help="the test critic's findings over the test this one replaces")
            command.add_argument("--comment-asked", action="append", default=None,
                                 help="a comment the person, the item or a stated practice asks "
                                      "for, in its own words, once per ask")
        if name == "test":
            command.add_argument("--file", action="append", required=True,
                                 help="a file of the test, once per file")
            command.add_argument("--command", required=True, help="the command that runs it")
            command.add_argument("--base", default=None,
                                 help="observe the red at the commit shared with this ref")
        if name == "confirm":
            command.add_argument("--findings", required=True,
                                 help="the test critic's findings file, its probes run")
        if name in ("test", "record", "grade"):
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
    import critic  # noqa: E402 -- imported here, since the critic's carrier imports this one
    # The copy of this module the critic's carrier imported, whose refusals reach `main` from
    # inside `critic.tally` under that copy's classes when this file runs as a script.
    import ledger as imported  # noqa: E402

    if chosen == "writer":
        definition = _arg(args, "file") or WRITER
        try:
            with open(definition, encoding="utf-8") as handle:
                reasons = check_writer(handle.read())
        except (OSError, critic.Unreadable) as error:
            print(f"{definition}: {error}", file=sys.stderr)
            return 2
        _print({"file": definition, "holds": not reasons, "refused": [*reasons]})
        return 0 if not reasons else 1
    item, root = _arg(args, "item") or "", os.path.abspath(_arg(args, "root") or ".")
    timeout: object = getattr(args, "timeout", None)
    limit = timeout if isinstance(timeout, float) else None
    import test_plan

    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        path = path_for(resolved, root, item)
        ident = _arg(args, "criterion") or ""
        if chosen in WRITES:
            # ⛔ The ledger is one file for every tree of the repository, so a second session on a
            # claimed item is refused here rather than writing over the holder's (§ 10 → The
            # session holding a claim).
            import holder  # noqa: PLC0415 -- the one reader of the holder record

            try:
                holder.guard_write(root, item, f"`ledger.py {chosen}`")
            except holder.HolderError as error:
                raise LedgerError(str(error)) from error
        if chosen == "path":
            _print({"item": item, "path": path, "kept": os.path.exists(path)})
            return 0
        planned = test_plan.kept(resolved, root, item) \
            if chosen in ("init", "classify", "uncover", "read") else None
        if chosen == "init":
            texts = _args(args, "criterion")
            if planned is not None:
                stated_as: list[reader.Value] = [{"id": f"c{index}", "text": text}
                                                 for index, text in enumerate(texts, 1)]
                apart = test_plan.differs(planned, {"criteria": stated_as})
                if apart:
                    raise LedgerError(f"the test plan states other criteria: {'; '.join(apart)} "
                                      f"({CITATION}; § 47).")
            _print({"path": path, **init(path, item, texts)})
            return 0
        if chosen == "brief":
            interface = _arg(args, "interface") or ""
            try:
                with open(interface, encoding="utf-8") as handle:
                    stated = handle.read()
            except OSError as error:
                raise Unreadable(f"the interface statement {interface} could not be read: "
                                 f"{error}") from error
            refused_by = _arg(args, "findings")
            previous = missed(critic.load(refused_by)) if refused_by else None
            _print(hand_out(path, item, ident, stated, root, _args(args, "path"), previous,
                            asked=_args(args, "comment_asked"),
                            skills_root=resolved.skills_root))
            return 0
        if chosen == "classify":
            test_plan.hold_entry(planned, ident, {
                "id": ident, "state": STATED, "form": _arg(args, "form"),
                "check": {"command": _arg(args, "command"), "source": _arg(args, "source")},
                "reason": _arg(args, "reason")})
            _print(classify(path, item, ident, _arg(args, "form") or "", _arg(args, "command"),
                            _arg(args, "source"), _arg(args, "reason")))
            return 0
        if chosen == "uncover":
            test_plan.hold_entry(planned, ident, {"id": ident, "state": UNCOVERED})
            _print(uncover(path, item, ident, _arg(args, "reason") or ""))
            return 0
        if chosen == "iterate":
            _print({"item": item, "iterations": iterate(path, item)})
            return 0
        if chosen == "confirm":
            _criterion(load(path, item), ident)
            findings = critic.load(_arg(args, "findings") or "")
            _print(confirm(path, item, ident, root, findings))
            return 0
        config = config_digest(resolved)
        if chosen == "test":
            _criterion(load(path, item), ident)
            files = file_digests(root, _args(args, "file"))
            command = _arg(args, "command") or ""
            command_names(root, command, files)
            red = observe_red(root, config, files, command, _arg(args, "base"), limit)
            _print(register_test(path, item, ident, root, files, command, red))
            return 0
        if chosen == "record":
            entry = record(path, item, ident, root, config, limit)
            _print(entry)
            return 0 if entry["state"] == PASSING else 1
        if chosen == "grade":
            graded = grade(load(path, item), root, config, limit)
            _print(graded)
            return 0 if graded["held"] == graded["of"] else 1
        held = load(path, item)
        answer = read(held, binding(root, config))
        if planned is not None:
            disagrees = test_plan.ledger_disagreements(planned, held)
            answer["disagrees"] = [*disagrees]
            answer["holds"] = answer["holds"] is True and not disagrees
        _print(answer)
        return 0 if answer["holds"] else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (Unreadable, critic.Unreadable, imported.Unreadable, test_plan.Unreadable) as error:
        print(str(error), file=sys.stderr)
        return 2
    except (LedgerError, imported.LedgerError, test_plan.PlanError) as error:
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


def _scratch_project(where: str, code_root: str, store: str | None) -> str:
    """A skills root holding a configuration whose code root is `code_root` and store `store`.

    A `store` of None states no directory, so the save store is the default (§ 11).
    """
    example = os.path.join(HERE, "..", "config", "examples", "none.yaml")
    with open(example, encoding="utf-8") as handle:
        text = handle.read()
    text = re.sub(r"(?m)^context:\n(?:  .*\n)*", "", text)
    text = re.sub(r"(?m)^roots:\n(?:  .*\n)*", "", text)
    text += (f"\nroots:\n  code: {json.dumps(code_root)}\n"
             "context:\n  artifacts:\n    carrier: file\n")
    if store is not None:
        text += f"    dir: {json.dumps(store)}\n"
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
    import critic  # noqa: E402 -- imported here, since the critic's carrier imports this one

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

    def state_of(index: int = 0) -> reader.Value:
        return reader.as_blocks(load(path, "7").get("criteria"))[index].get("state")

    def test_of(index: int = 0) -> reader.Block:
        return reader.as_block(reader.as_blocks(load(path, "7").get("criteria"))[index].get("test"))

    def plant(relative: str, text: str) -> None:
        with open(os.path.join(root, relative), "w", encoding="utf-8") as handle:
            handle.write(text)

    def a_pass(findings: list[reader.Value] | None = None, at: str | None = None) -> reader.Block:
        """The test critic's pass, read at the head now unless `at` names another."""
        return {"format": critic.FORMAT, "use": "test", "head": at or head(root),
                "criterion": "c1", "findings": findings or []}

    def register(ident: str, files: list[str], command: str, base: str | None = None) -> None:
        held = file_digests(root, files)
        register_test(path, "7", ident, root, held,
                      command, observe_red(root, config, held, command, base))

    config = hashlib.sha256(b"a configuration").hexdigest()
    other_config = hashlib.sha256(b"another configuration").hexdigest()

    print("The test writer's tool list:")
    with open(WRITER, encoding="utf-8") as handle:
        shipped = check_writer(handle.read())
    check_that("the shipped test writer holds a writer and nothing that reads",
               shipped == [], f"{shipped}")
    for name, frontmatter_text, fragment in (
        ("a definition naming no tools, which inherits every tool", "name: w\n", "inherits"),
        ("an empty tool list", "name: w\ntools: []\n", "is empty"),
        ("a reader beside the writer", "name: w\ntools: Write, Read\n", "`Read` is not"),
        ("an editor, which reads before it writes", "name: w\ntools: Edit\n", "`Edit` is not"),
        ("a shell hidden on a continuation line", "name: w\ntools: Write,\n  Bash\n",
         "`Bash` is not"),
        ("a search tool in a block list", "name: w\ntools:\n- Write\n- Grep\n", "`Grep` is not"),
    ):
        reasons = check_writer(f"---\n{frontmatter_text}---\nbody\n")
        check_that(f"⛔ {name} is refused", any(fragment in reason for reason in reasons),
                   f"{reasons}")

    with tempfile.TemporaryDirectory() as scratch:
        root = _scratch_repository(scratch)
        first_commit = head(root)
        store = os.path.join(scratch, "store")
        path = item_file(store, repository_key(root), "7")

        print("\nOpening the ledger:")
        opened = init(path, "7", ["a.txt says two", "the guide says so"])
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

        print("\nThe form a criterion is read in, said before any writer is briefed:")
        ok, said = refused(lambda: brief(load(path, "7"), "c1", "x", root, ["checks/c1.sh"]),
                           "not classified")
        check_that("⛔ a criterion nobody classified is briefed to no writer", ok, said)
        classify(path, "7", "c1", TEST_FORM)
        classify(path, "7", "c2", TEST_FORM)
        check_that("a criterion classified `test` keeps its state and carries the form",
                   state_of() == STATED and reader.as_blocks(load(path, "7").get("criteria"))[0]
                   .get("form") == TEST_FORM)

        print("\nWhat the test writer is handed:")
        handed = brief(load(path, "7"), "c1", "a.txt is read with grep", root, ["checks/c1.sh"])
        check_that("the brief carries the criterion as the ledger holds it, and the path to write",
                   handed.get("text") == "a.txt says two" and handed.get("write") == ["checks/c1.sh"],
                   f"{handed}")
        ok, said = refused(lambda: brief(load(path, "7"), "c1", "x", root, ["a.txt"]),
                           "already exists")
        check_that("⛔ a path the tree holds is refused, since the writer cannot read to replace it",
                   ok, said)
        ok, said = refused(lambda: brief(load(path, "7"), "c1", "x", root, ["../out.sh"]),
                           "outside the tree")
        check_that("⛔ a path outside the tree is refused", ok, said)

        def carries_rule(given: reader.Block) -> bool:
            stated = surface.whole_unit(COMMENT_RULE)
            return reader.as_block(given.get("comments")).get("rule") == stated

        check_that("the brief carries the rule on comments in code as the surface states it",
                   carries_rule(handed), f"{handed}")
        check_that("⛔ a brief with the rule left out does not carry it",
                   not carries_rule({key: value for key, value in handed.items()
                                     if key != "comments"}))
        check_that("⛔ a brief whose rule was reworded does not carry it",
                   not carries_rule({**handed, "comments": {
                       "rule": "Comment every function.\n", "asked": []}}))
        check_that("with nothing asked for, the brief says so",
                   reader.as_block(handed.get("comments")).get("asked") == [], f"{handed}")
        asked_for = brief(load(path, "7"), "c1", "x", root, ["checks/c1.sh"],
                          asked=["the unit beside each timeout"])
        check_that("and what somebody asked for goes with it in its own words",
                   reader.as_block(asked_for.get("comments")).get("asked")
                   == ["the unit beside each timeout"], f"{asked_for}")
        surface_project = os.path.join(scratch, "own-surface")
        own_copy = os.path.join(surface_project, reader.PLUGIN_IN_REPO, "config",
                                os.path.basename(reader.SURFACE))
        os.makedirs(os.path.dirname(own_copy))
        planted_rule = ("### A comment in code is written where somebody asked for it or a tool "
                        "reads it\n\nplanted\n")
        with open(own_copy, "w", encoding="utf-8") as handle:
            handle.write(f"# Planted\n\n{planted_rule}")
        from_own = brief(load(path, "7"), "c1", "x", root, ["checks/c1.sh"],
                         skills_root=surface_project)
        check_that("the rule is read from the skills root's own surface, never from a copy here",
                   reader.as_block(from_own.get("comments")).get("rule") == planted_rule,
                   f"{from_own}")

        print("\nThe red a test is registered on:")
        plant("check1.sh", "grep -q two a.txt\n")
        plant("check0.sh", "grep -q one a.txt\n")
        ok, said = refused(lambda: record(path, "7", "c1", root, config), "no registered test")
        check_that("⛔ a criterion with no test cannot be recorded", ok, said)
        ok, said = refused(lambda: register("c1", ["check0.sh"], "sh check0.sh"),
                           "no red was observed")
        check_that("⛔ a test that passes where its behaviour is absent is never registered",
                   ok and "test" not in reader.as_blocks(load(path, "7").get("criteria"))[0], said)
        ok, said = refused(lambda: observe_red(root, config, file_digests(root, ["check1.sh"]),
                                               "sleep 5", None, 0.5), "timed out")
        check_that("⛔ a test that timed out observed no red", ok, said)
        ok, said = refused(lambda: file_digests(root, ["absent.sh"]), "not a file")
        check_that("a test file the tree does not hold is refused", ok, said)
        with open(os.path.join(root, ".git", "info", "exclude"), "a", encoding="utf-8") as handle:
            handle.write("ignored.sh\n")
        plant("ignored.sh", "true\n")
        ok, said = refused(lambda: file_digests(root, ["ignored.sh"]), "ignores")
        check_that("⛔ a test file the repository ignores is refused, the binding not reading it",
                   ok, said)
        os.remove(os.path.join(root, "ignored.sh"))
        plant("helper.sh", "exit 1\n")
        ok, said = refused(lambda: register("c1", ["check1.sh"], "sh check1.sh && sh helper.sh"),
                           "does not register")
        check_that("⛔ a command running an untracked file the test does not register is refused",
                   ok, said)
        ok, said = refused(lambda: register("c1", ["check1.sh"], "false"), "names none")
        check_that("⛔ a command that runs none of the test's files is refused", ok, said)
        os.remove(os.path.join(root, "helper.sh"))
        register("c1", ["check1.sh"], "sh check1.sh")
        test = test_of()
        check_that("a test red at the head is registered with its red, and the criterion stays stated",
                   state_of() == STATED and reader.as_block(test.get("red")).get("at") == "head"
                   and reader.as_block(test.get("red")).get("status") == 1
                   and "confirmed" not in test, f"{test}")
        ok, said = refused(lambda: record(path, "7", "c1", root, config), "never confirmed")
        check_that("⛔ a criterion cannot reach failing on a test no critic confirmed",
                   ok and state_of() == STATED, said)

        print("\nThe test critic's confirmation:")
        ok, said = refused(lambda: confirm(path, "7", "c1", root, {**a_pass(), "use": "diff"}),
                           "only by the `test` use")
        check_that("⛔ a pass of another use confirms nothing", ok, said)
        ok, said = refused(
            lambda: confirm(path, "7", "c1", root, {**a_pass(), "criterion": "c2"}), "not c1")
        check_that("⛔ a pass over another criterion's test confirms nothing here", ok, said)
        ok, said = refused(lambda: confirm(path, "7", "c1", root, a_pass(at="0" * 40)),
                           "not at the head")
        check_that("⛔ a pass read at another head confirms nothing", ok, said)
        derived: reader.Block = {"id": "f1", "claim": "the test asserts what the code prints, not the criterion",
                   "where": "check1.sh:1", "firing": True,
                   "probe": {"command": "true", "expect_exit": 0}}
        ok, said = refused(lambda: confirm(path, "7", "c1", root, a_pass([derived])),
                           "were not run")
        check_that("⛔ a pass whose probe was never run confirms nothing", ok, said)
        caught = critic.reproduce(a_pass([derived]), root)
        ok, said = refused(lambda: confirm(path, "7", "c1", root, caught),
                           "reproduced against this test")
        check_that("⛔ a test the critic caught -- its finding reproduced -- is not confirmed",
                   ok and "confirmed" not in test_of(), said)
        hardening: reader.Block = {
            "id": "f2", "claim": "a mutation reading `twox` would pass the test",
            "where": "check1.sh:1", "firing": False,
            "dormancy": "a.txt holds no such word, so no defect of that shape is in the tree",
            "probe": {"command": "true", "expect_exit": 0}}
        caught_both = critic.reproduce(a_pass([derived, hardening]), root)
        ok, said = refused(lambda: confirm(path, "7", "c1", root, caught_both), "['f1']")
        check_that("⛔ beside a dormant one, a firing finding still refuses, and only it is named",
                   ok and "f2" not in said, said)
        check_that("only the firing finding goes to the next writer, never a dormant one",
                   missed(caught_both) == [{"claim": derived["claim"], "where": derived["where"]}],
                   f"{missed(caught_both)}")
        confirm(path, "7", "c1", root, critic.reproduce(a_pass([hardening]), root))
        kept = reader.as_block(test_of().get("confirmed"))
        check_that("a dormant finding that reproduced confirms the test, and is kept on the "
                   "confirmation with why it is dormant",
                   kept.get("dormant") == [{"id": "f2", "claim": hardening["claim"],
                                            "dormancy": hardening["dormancy"]}], f"{kept}")
        plant("check1.sh", "grep -q two a.txt # edited\n")
        ok, said = refused(lambda: confirm(path, "7", "c1", root, a_pass()), "changed since")
        check_that("⛔ a test edited since its red cannot be confirmed", ok, said)
        plant("check1.sh", "grep -q two a.txt\n")
        cleared = critic.reproduce(
            a_pass([{**derived, "probe": {"command": "false", "expect_exit": 0}}]), root)
        check_that("what a refused test missed is each finding that reproduced, and no other",
                   missed(caught) == [{"claim": derived["claim"], "where": derived["where"]}]
                   and missed(cleared) == [], f"{missed(caught)} {missed(cleared)}")
        again = brief(load(path, "7"), "c1", "x", root, ["checks/c1.sh"], missed(caught))
        check_that("and it goes with the brief for the test written in its place",
                   again.get("missed") == missed(caught) and "missed" not in handed, f"{again}")
        confirm(path, "7", "c1", root, cleared)
        check_that("a pass whose every probe ran and none reproduced confirms the test",
                   isinstance(test_of().get("confirmed"), dict), f"{test_of()}")

        print("\nEvidence, read off the confirmed test, and the head it is bound to:")
        failing = record(path, "7", "c1", root, config)
        check_that("the confirmed test exiting non-zero records `failing`",
                   failing["state"] == FAILING, f"{failing}")
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("two\n")
        check_that("⛔ an uncommitted change after the evidence reads it stale",
                   reading_of(load(path, "7"), binding(root, config)) == STALE)
        passing = record(path, "7", "c1", root, config)
        check_that("the same test exiting zero records `passing`",
                   passing["state"] == PASSING
                   and reader.as_block(passing.get("evidence")).get("files") == test_of().get("files"),
                   f"{passing}")
        _git(root, "commit", "-q", "-am", "two")
        later = read(load(path, "7"), binding(root, config))
        c1 = reader.as_blocks(later["criteria"])[0]
        check_that("⛔ evidence taken at an earlier head reads stale, not passing",
                   c1["reading"] == STALE and "head" in reader.as_texts(c1.get("moved"))
                   and later["holds"] is False, f"{later}")
        record(path, "7", "c1", root, config)
        check_that("the same test run again at the new head reads passing",
                   reading_of(load(path, "7"), binding(root, config)) == PASSING)
        check_that("⛔ evidence taken under another configuration reads stale",
                   reading_of(load(path, "7"), binding(root, other_config)) == STALE)
        plant("new.txt", "untracked\n")
        check_that("⛔ an untracked file added after the evidence reads it stale",
                   reading_of(load(path, "7"), binding(root, config)) == STALE)
        os.remove(os.path.join(root, "new.txt"))
        plant("check1.sh", "grep -q . a.txt\n")
        ok, said = refused(lambda: record(path, "7", "c1", root, config), "changed since")
        check_that("⛔ a test edited after its confirmation is not run: passing is read off that "
                   "same test", ok, said)
        check_that("and the edit reads the passing evidence stale",
                   reading_of(load(path, "7"), binding(root, config)) == STALE)
        plant("check1.sh", "grep -q two a.txt\n")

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
        plant("outside.txt", "outside\n")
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
        ok, said = refused(lambda: record(path, "7", "c9", root, config), "no criterion")
        check_that("evidence for a criterion the ledger does not carry is refused", ok, said)

        print("\nA test written after the work, its red observed at the base:")
        ok, said = refused(lambda: register("c1", ["check1.sh"], "sh check1.sh"),
                           "no red was observed")
        check_that("⛔ once the work is in, the test gives no red at the head", ok, said)
        register("c1", ["check1.sh"], "sh check1.sh", first_commit)
        test = test_of()
        red = reader.as_block(test.get("red"))
        check_that("its red is observed at the base it shares with the work, the test laid over it",
                   red.get("at") == "base" and red.get("commit") == first_commit
                   and red.get("status") == 1, f"{red}")
        check_that("⛔ registering a test again drops its confirmation and its evidence",
                   state_of() == STATED and "confirmed" not in test
                   and "evidence" not in reader.as_blocks(load(path, "7").get("criteria"))[0],
                   f"{load(path, '7')}")
        confirm(path, "7", "c1", root, a_pass())
        check_that("confirmed again, the same test green at the head records passing",
                   record(path, "7", "c1", root, config)["state"] == PASSING)

        print("\nA criterion with no test form:")
        ok, said = refused(lambda: uncover(path, "7", "c2", "  "), "no written reason")
        check_that("⛔ uncovered with no written reason is refused", ok, said)
        check_that("and the refused request wrote nothing", state_of(1) == STATED)
        uncover(path, "7", "c2", "prose for a person; no command reads whether a guide is clear")
        held = read(load(path, "7"), binding(root, config))
        check_that("uncovered with a reason stands, and with c1 passing the ledger holds",
                   held["holds"] is True and held["open"] == [], f"{held}")

        print("\nGrading a tree by the ledger's checks (§ 50):")
        with open(path, "rb") as raw:
            before_grade = raw.read()
        graded = grade(load(path, "7"), root, config)
        check_that("the tree the confirmed test passes in holds every criterion",
                   graded["held"] == 2 and graded["of"] == 2 and graded["ungraded"] == [],
                   f"{graded}")
        elsewhere = grade(load(path, "7"), second_tree, config)
        readings = [reader.as_block(row).get("reading")
                    for row in reader.as_list(elsewhere.get("criteria"))]
        check_that("⛔ a tree lacking the registered test file grades that criterion failing, "
                   "the uncovered one holding alike", readings == [GRADED_FAILING, UNCOVERED]
                   and elsewhere["held"] == 1, f"{elsewhere}")
        with open(path, "rb") as raw:
            check_that("⛔ and grading wrote nothing to the ledger", raw.read() == before_grade)
        check_that("every registered test file is named once",
                   test_paths(load(path, "7")) == sorted(
                       {reader.as_text(f.get("path")) for f in reader.as_blocks(test_of().get("files"))}),
                   f"{test_paths(load(path, '7'))}")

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

        def test_in(ledger: reader.Block) -> reader.Block:
            return reader.as_block(entry(ledger, 0).get("test"))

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
        planted(lambda ledger: test_in(ledger).pop("confirmed"), "no confirmed test",
                "`passing` over a test no critic confirmed")
        planted(lambda ledger: entry(ledger, 0).pop("test"), "no confirmed test",
                "`passing` with no test at all")

        def another_command(ledger: reader.Block) -> None:
            reader.as_blocks(evidence_of(ledger).get("commands"))[0]["command"] = "true"

        planted(another_command, "that same test", "`passing` read off a command other than the test")

        def another_file(ledger: reader.Block) -> None:
            reader.as_blocks(evidence_of(ledger).get("files"))[0]["digest"] = "0" * 64

        planted(another_file, "that same test", "`passing` read off files other than the test's")

        def green_red(ledger: reader.Block) -> None:
            reader.as_block(test_in(ledger).get("red"))["status"] = 0

        planted(green_red, "never one written over a pass", "a red written as exit 0")
        planted(lambda ledger: test_in(ledger).pop("red"), "no observed red",
                "a test with no observed red")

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
        planted(lambda ledger: ledger.update({"format": f"{FORMAT}"}), "format",
                "a format written as text")
        check_that("⛔ the format `form` prints is the one a ledger is held to",
                   reader.as_block(FORM["fields"]).get("format") == FORMAT,
                   f"{reader.as_block(FORM['fields']).get('format')!r}")
        planted(lambda ledger: ledger.update({"format": 1}), "format",
                "a ledger of the format before tests were registered")
        planted(lambda ledger: ledger.update({"verdict": "fine"}), "the format does not",
                "a key the format does not carry")
        planted(lambda ledger: reader.as_block(test_in(ledger).get("confirmed")).update(
            {"dormant": "f2"}), "is not a list", "a confirmation's dormant findings not a list")
        planted(lambda ledger: reader.as_block(test_in(ledger).get("confirmed")).update(
            {"dormant": [{"id": "f2", "claim": "c"}]}), "`dormancy`",
                "a dormant finding kept with no dormancy")
        planted(lambda ledger: entry(ledger, 0).update({"form": "lint"}), "is not one of",
                "a form outside the three")
        planted(lambda ledger: entry(ledger, 0).update({"form": READING_FORM}),
                "stands uncovered", "a person's reading standing passing")
        planted(lambda ledger: entry(ledger, 0).update({"form": CHECK_FORM}), "carries no check",
                "a check criterion carrying no check")
        planted(lambda ledger: entry(ledger, 0).update(
            {"check": {"command": "true", "source": "ci"}}), "exactly where the form is `check`",
                "a test criterion carrying a check")
        planted(lambda ledger: entry(ledger, 0).update({"briefed": "checks/c1.sh"}),
                "not a list of paths", "briefed paths not a list")
        ok, said = malformed(lambda: load(path, "8"), "read as item")
        check_that("⛔ a ledger read for another item is refused", ok, said)
        os.remove(planted_path)

        print("\nA check the repository already runs, and a person's reading:")
        forms = item_file(store, repository_key(root), "9")
        init(forms, "9", ["the test says so", "the lint says so", "it looks like the mock-up"])
        ok, said = refused(lambda: classify(forms, "9", "c2", CHECK_FORM, "test -f a.txt"),
                           "where it runs it")
        check_that("⛔ a check naming no place the repository runs it is refused", ok, said)
        classify(forms, "9", "c2", CHECK_FORM, "test -f a.txt", "the lint workflow")
        ok, said = refused(lambda: brief(load(forms, "9"), "c2", "x", root, ["checks/n2.sh"]),
                           "only a test criterion")
        check_that("⛔ a check criterion is briefed to no writer", ok, said)
        plant("n2.sh", "exit 1\n")
        ok, said = refused(lambda: register_test(
            forms, "9", "c2", root, file_digests(root, ["n2.sh"]), "sh n2.sh",
            observe_red(root, config, file_digests(root, ["n2.sh"]), "sh n2.sh")),
            "only a test criterion")
        check_that("⛔ and registers no test", ok, said)
        os.remove(os.path.join(root, "n2.sh"))
        checked = record(forms, "9", "c2", root, config)
        check_that("a check is recorded by running it, with no red and no critic",
                   checked.get("state") == PASSING
                   and reader.as_block(checked.get("evidence")).get("files") == [], f"{checked}")
        ok, said = refused(lambda: uncover(forms, "9", "c2", "a reason"), "classify")
        check_that("⛔ a check criterion is not stood uncovered behind its check", ok, said)
        ok, said = refused(lambda: classify(forms, "9", "c3", READING_FORM), "who reads it")
        check_that("⛔ a person's reading with no reason is refused", ok, said)
        classify(forms, "9", "c3", READING_FORM, reason="the person, on the deploy target")
        read_forms = read(load(forms, "9"), binding(root, config))
        rows = reader.as_blocks(read_forms["criteria"])
        check_that("a reading stands uncovered with its reason; the check reads passing",
                   [row.get("reading") for row in rows] == [STATED, PASSING, UNCOVERED]
                   and rows[1].get("form") == CHECK_FORM and read_forms["open"] == ["c1"],
                   f"{read_forms}")
        graded_forms = grade(load(forms, "9"), root, config)
        check_that("grading runs the check too", [reader.as_block(row).get("reading") for row in
                   reader.as_list(graded_forms.get("criteria"))][1] == PASSING, f"{graded_forms}")

        print("\nA test written again over the criterion's own path:")
        classify(forms, "9", "c1", TEST_FORM)
        hand_out(forms, "9", "c1", "x", root, ["n1.sh"])
        plant("n1.sh", "exit 1\n")
        ok, said = refused(lambda: hand_out(forms, "9", "c1", "x", root, ["n1.sh", "a.txt"]),
                           "a.txt already exists")
        check_that("⛔ a path the tree holds that is not the criterion's own is refused, and "
                   "nothing is given back", ok and os.path.isfile(os.path.join(root, "n1.sh")),
                   said)
        with open(own_copy, "w", encoding="utf-8") as handle:
            handle.write("# Planted\n\n### Another rule\n\nplanted\n")
        ok, said = refused(lambda: hand_out(forms, "9", "c1", "x", root, ["n1.sh"],
                                            skills_root=surface_project), COMMENT_RULE)
        check_that("⛔ a surface stating no rule on comments is refused by name, and nothing is "
                   "given back", ok and os.path.isfile(os.path.join(root, "n1.sh")), said)
        again_out = hand_out(forms, "9", "c1", "x", root, ["n1.sh"])
        check_that("a path an earlier brief handed out is given back for the writer to write",
                   again_out.get("replaced") == ["n1.sh"]
                   and not os.path.exists(os.path.join(root, "n1.sh")), f"{again_out}")
        plant("n1.sh", "exit 1\n")
        n1 = file_digests(root, ["n1.sh"])
        register_test(forms, "9", "c1", root, n1, "sh n1.sh",
                      observe_red(root, config, n1, "sh n1.sh"))
        hand_out(forms, "9", "c1", "x", root, ["n1.sh"])
        check_that("giving back a registered test's file drops the registration",
                   "test" not in reader.as_blocks(load(forms, "9").get("criteria"))[0]
                   and not os.path.exists(os.path.join(root, "n1.sh")))
        classify(forms, "9", "c3", TEST_FORM)
        ok, said = refused(lambda: hand_out(forms, "9", "c3", "x", root, ["n1.sh"]),
                           "another criterion's")
        check_that("⛔ a path another criterion's brief holds is briefed to no second criterion, "
                   "so giving it back never removes another's test", ok, said)
        os.remove(forms)
        early = item_file(store, repository_key(root), "10")
        init(early, "10", ["registered before it was classified"])
        plant("n3.sh", "exit 1\n")
        n3 = file_digests(root, ["n3.sh"])
        register_test(early, "10", "c1", root, n3, "sh n3.sh",
                      observe_red(root, config, n3, "sh n3.sh"))
        classify(early, "10", "c1", TEST_FORM)
        check_that("a first classification as `test` keeps a test registered before it",
                   "test" in reader.as_blocks(load(early, "10").get("criteria"))[0])
        os.remove(early)
        os.remove(os.path.join(root, "n3.sh"))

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
            (["record", "--item", "7", "--criterion", "c1"], "record"),
            (["init", "--item", "7", "--criterion", "a", "--criterion", "b"], "init"),
            (["test", "--item", "7", "--criterion", "c1", "--file", "t", "--command", "c"], "test"),
            (["confirm", "--item", "7", "--criterion", "c1", "--findings", "f"], "confirm"),
            (["brief", "--item", "7", "--criterion", "c1", "--interface", "i", "--path", "p"],
             "brief"),
            (["uncover", "--item", "7", "--criterion", "c1", "--reason", "r"], "uncover"),
            (["read", "--item", "7"], "read"),
            (["iterate", "--item", "7"], "iterate"),
            (["writer"], "writer"),
        ):
            parsed = build_parser().parse_args(argv)
            check_that(f"`{argv[0]}` is read as the `{operation}` operation",
                       _arg(parsed, "operation") == operation, f"{parsed}")
        testing = build_parser().parse_args(
            ["test", "--item", "7", "--criterion", "c1", "--file", "a", "--file", "b",
             "--command", "c"])
        check_that("`test`'s command is kept apart from the operation's name",
                   _args(testing, "file") == ["a", "b"] and _arg(testing, "command") == "c",
                   f"{testing}")

        check_that("`writer` over the shipped definition exits 0", _quiet_main(["writer"]) == 0)
        reader_agent = os.path.join(scratch, "reader.md")
        with open(reader_agent, "w", encoding="utf-8") as handle:
            handle.write("---\nname: w\ntools: Write, Read\n---\n")
        check_that("`writer` over a definition holding a reader exits 1",
                   _quiet_main(["writer", "--file", reader_agent]) == 1)
        check_that("`writer` over no definition exits 2",
                   _quiet_main(["writer", "--file", os.path.join(scratch, "absent.md")]) == 2)

        project = _scratch_project(scratch, root, os.path.join(scratch, "cli-store"))
        common = ["--skills-root", project]
        at = ["--item", "9", "--root", root]
        check_that("`init` exits 0",
                   _quiet_main([*common, "init", *at, "--criterion", "a.txt holds three"]) == 0)
        check_that("`read` over a stated criterion exits 1",
                   _quiet_main([*common, "read", *at]) == 1)
        interface = os.path.join(scratch, "interface.txt")
        with open(interface, "w", encoding="utf-8") as handle:
            handle.write("a.txt is a text file at the tree's top\n")
        check_that("`brief` over a criterion nobody classified exits 1",
                   _quiet_main([*common, "brief", *at, "--criterion", "c1", "--interface",
                                interface, "--path", "cli.sh"]) == 1)
        check_that("`classify` naming a check with no place it runs exits 1",
                   _quiet_main([*common, "classify", *at, "--criterion", "c1", "--form",
                                "check", "--command", "true"]) == 1)
        check_that("`classify` as a test exits 0",
                   _quiet_main([*common, "classify", *at, "--criterion", "c1", "--form",
                                "test"]) == 0)
        check_that("`brief` exits 0",
                   _quiet_main([*common, "brief", *at, "--criterion", "c1", "--interface",
                                interface, "--path", "cli.sh"]) == 0)
        refusal = os.path.join(scratch, "refusal.json")
        _write(refusal, caught)
        check_that("`brief` handed the findings a refused test drew exits 0",
                   _quiet_main([*common, "brief", *at, "--criterion", "c1", "--interface",
                                interface, "--path", "cli.sh", "--findings", refusal]) == 0)
        check_that("`brief` naming a path the tree holds exits 1",
                   _quiet_main([*common, "brief", *at, "--criterion", "c1", "--interface",
                                interface, "--path", "a.txt"]) == 1)
        plant("cli.sh", "grep -q three a.txt\n")
        plant("cli0.sh", "true\n")
        check_that("`test` over a test that passes already exits 1",
                   _quiet_main([*common, "test", *at, "--criterion", "c1", "--file", "cli0.sh",
                                "--command", "sh cli0.sh"]) == 1)
        os.remove(os.path.join(root, "cli0.sh"))
        check_that("`test` over a test red at the head exits 0",
                   _quiet_main([*common, "test", *at, "--criterion", "c1", "--file", "cli.sh",
                                "--command", "sh cli.sh"]) == 0)
        check_that("`record` before any confirmation exits 1",
                   _quiet_main([*common, "record", *at, "--criterion", "c1"]) == 1)
        findings = os.path.join(scratch, "findings.json")
        _write(findings, a_pass())
        check_that("`confirm` over a pass that counted nothing exits 0",
                   _quiet_main([*common, "confirm", *at, "--criterion", "c1",
                                "--findings", findings]) == 0)
        _write(findings, {"format": critic.FORMAT, "use": "test"})
        check_that("`confirm` over a findings file that does not hold to its format exits 2",
                   _quiet_main([*common, "confirm", *at, "--criterion", "c1",
                                "--findings", findings]) == 2)
        check_that("`record` over the confirmed test failing exits 1",
                   _quiet_main([*common, "record", *at, "--criterion", "c1"]) == 1)
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("three\n")
        check_that("`record` over the confirmed test passing exits 0",
                   _quiet_main([*common, "record", *at, "--criterion", "c1"]) == 0)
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

        print("\nThe ledger beside the item's test plan (§ 47):")
        import test_plan

        planned_for: reader.Block = {"format": 1, "item": "20", "criteria": [
            {"id": "c1", "text": "one", "units": [{"checks": "the parse"}]},
            {"id": "c2", "text": "two", "checks": [{"command": "make lint", "source": "ci.yml"}]},
            {"id": "c3", "text": "three", "readings": [{"who": "The owner", "at": "the page"}]},
            {"id": "c4", "text": "four", "reason": "nothing can show it"}]}
        plan_file = os.path.join(record_store(resolved, root), test_plan.SUBDIR,
                                 repository_key(root), "20", test_plan.TESTS)
        os.makedirs(os.path.dirname(plan_file), exist_ok=True)

        def keep_plan(document: reader.Block) -> None:
            with open(plan_file, "w", encoding="utf-8") as handle:
                json.dump(document, handle)

        keep_plan(planned_for)
        beside = ["--item", "20", "--root", root]

        def started(*texts: str) -> int:
            return _quiet_main([*common, "init", *beside,
                                *(part for text in texts for part in ("--criterion", text))])

        def classed(ident: str, form: str, *more: str) -> int:
            return _quiet_main([*common, "classify", *beside, "--criterion", ident, "--form", form,
                                *more])

        def stood(ident: str) -> int:
            return _quiet_main([*common, "uncover", *beside, "--criterion", ident, "--reason",
                                "no form fits"])

        def apart() -> list[str]:
            return test_plan.ledger_disagreements(planned_for,
                                                  load(path_for(resolved, root, "20"), "20"))

        check_that("⛔ `init` over criteria the test plan states otherwise is refused",
                   started("one", "two", "another", "four") == 1
                   and started("one", "two", "three") == 1)
        check_that("and over the plan's own criteria it opens the ledger",
                   started("one", "two", "three", "four") == 0)
        check_that("⛔ a form other than the test plan's is refused",
                   classed("c1", "check", "--command", "make lint", "--source", "ci.yml") == 1)
        check_that("⛔ a check the test plan does not name is refused",
                   classed("c2", "check", "--command", "make other", "--source", "ci.yml") == 1)
        check_that("⛔ a reading naming another person than the test plan is refused",
                   classed("c3", "reading", "--reason", "a tester reads the page") == 1)
        check_that("⛔ `uncover` of a criterion the test plan shows by a test is refused",
                   stood("c1") == 1)
        check_that("each criterion classified as the test plan reads it is taken",
                   classed("c1", "test") == 0 and classed("c4", "test") == 0 and stood("c4") == 0
                   and classed("c2", "check", "--command", "make lint", "--source", "ci.yml") == 0
                   and classed("c3", "reading", "--reason", "The owner reads the page") == 0
                   and apart() == [], repr(apart()))
        reader.as_blocks(planned_for.get("criteria"))[1].update(
            {"checks": [{"command": "make types", "source": "ci.yml"}]})
        keep_plan(planned_for)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            exited = main([*common, "read", *beside])
        answered: object = json.loads(printed.getvalue())
        disagrees = reader.as_texts(reader.as_block(reader.as_value(answered)).get("disagrees"))
        check_that("⛔ a test plan changed after classification is named by `read`, which exits 1",
                   exited == 1 and len(disagrees) == 1 and "make lint" in disagrees[0],
                   repr(disagrees))
        os.remove(plan_file)
        check_that("⛔ a test held for a criterion the plan says nothing can show disagrees",
                   any("says nothing can show it" in one for one in test_plan.ledger_disagreements(
                       {"criteria": [{"id": "c1", "text": "x", "reason": "nothing can"}]},
                       {"criteria": [{"id": "c1", "text": "x", "form": "test", "state": PASSING,
                                      "test": {}}]})))
        check_that("with no test plan kept, a form is compared with nothing",
                   classed("c1", "check", "--command", "make lint", "--source", "ci.yml") == 0)

        print("\nWhere the ledger is kept:")
        records = os.path.join(common_dir(root), RECORDS)
        old_store = os.path.join(scratch, "cli-store")
        key = repository_key(root)
        check_that("⛔ the store is the clone's common git directory, never the configured one",
                   cli_path.startswith(os.path.join(records, SUBDIR) + os.sep)
                   and not cli_path.startswith(old_store + os.sep), cli_path)
        check_that("a linked tree and the main checkout reach one ledger",
                   path_for(resolved, second_tree, "9") == cli_path,
                   path_for(resolved, second_tree, "9"))
        before_keep = worktree_digest(root)
        init(path_for(resolved, root, "11"), "11", ["kept outside the tree"])
        check_that("⛔ keeping a record moves no binding: the store is outside the work tree",
                   worktree_digest(root) == before_keep)

        print("\nWhat an earlier version kept in the configured store:")
        left_behind = init(item_file(old_store, key, "12"), "12", ["one", "two", "three"])
        old_ledger = item_file(old_store, key, "12")
        os.utime(old_ledger, (1_000_000_000, 1_000_000_000))
        old_research = os.path.join(old_store, "research", key, "12")
        os.makedirs(old_research)
        with open(os.path.join(old_research, "research.md"), "w", encoding="utf-8") as handle:
            handle.write("# research\n")
        with open(cli_path, encoding="utf-8") as handle:
            kept_text = handle.read()
        stale_copy = item_file(old_store, key, "9")
        os.makedirs(os.path.dirname(stale_copy), exist_ok=True)
        with open(stale_copy, "w", encoding="utf-8") as handle:
            handle.write("{}")
        os.utime(stale_copy, (1_000_000_000, 1_000_000_000))
        adopted = path_for(resolved, root, "12")
        check_that("⛔ a ledger left in the old store is moved, with its criteria and its time",
                   os.path.isfile(adopted) and not os.path.exists(old_ledger)
                   and len(reader.as_blocks(load(adopted, "12").get("criteria")))
                   == len(reader.as_blocks(left_behind.get("criteria")))
                   and int(os.stat(adopted).st_mtime) == 1_000_000_000, adopted)
        check_that("a research directory is moved whole",
                   os.path.isfile(os.path.join(records, "research", key, "12", "research.md"))
                   and not os.path.exists(old_research))
        superseded = cli_path + ".superseded-1"
        with open(cli_path, encoding="utf-8") as handle:
            check_that("⛔ an older old copy that differs leaves the new one named, and is kept "
                       "beside it rather than deleted",
                       handle.read() == kept_text and not os.path.exists(stale_copy)
                       and os.path.isfile(superseded), superseded)
        later_copy = item_file(old_store, key, "11")
        new_eleven = path_for(resolved, root, "11")
        with open(new_eleven, encoding="utf-8") as handle:
            eleven_text = handle.read()
        os.utime(new_eleven, (1_000_000_000, 1_000_000_000))
        with open(later_copy, "w", encoding="utf-8") as handle:
            handle.write("{\"written\": \"after the move, by the old code\"}")
        record_store(resolved, root)
        with open(new_eleven, encoding="utf-8") as handle:
            took_name = handle.read()
        with open(new_eleven + ".superseded-1", encoding="utf-8") as handle:
            kept_beside = handle.read()
        check_that("⛔ an old copy written after the move takes the name, the new one kept beside "
                   "it: nothing a session on the old code wrote is lost",
                   "after the move" in took_name and kept_beside == eleven_text, took_name)
        os.makedirs(os.path.dirname(stale_copy), exist_ok=True)
        with open(stale_copy, "w", encoding="utf-8") as handle:
            handle.write(kept_text)
        record_store(resolved, root)
        check_that("an old copy with the same bytes is dropped, nothing kept beside it",
                   not os.path.exists(stale_copy) and not os.path.exists(cli_path
                                                                         + ".superseded-2"))
        both_research = os.path.join(old_store, "research", key, "12")
        os.makedirs(both_research)
        with open(os.path.join(both_research, "implementation.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("1. a step\n")
        record_store(resolved, root)
        merged = os.path.join(records, "research", key, "12")
        check_that("⛔ an item directory at both places is merged, every document kept",
                   os.path.isfile(os.path.join(merged, "research.md"))
                   and os.path.isfile(os.path.join(merged, "implementation.md"))
                   and not os.path.exists(os.path.join(both_research, "implementation.md")))
        crossing = os.path.join(old_store, "ties", key)
        os.makedirs(crossing)
        with open(os.path.join(crossing, "13.json"), "w", encoding="utf-8") as handle:
            handle.write("{\"crossed\": true}")
        os.utime(os.path.join(crossing, "13.json"), (1_000_000_000, 1_000_000_000))
        crossing_dir = os.path.join(old_store, "research", key, "14")
        os.makedirs(crossing_dir)
        with open(os.path.join(crossing_dir, "research.md"), "w", encoding="utf-8") as handle:
            handle.write("# crossed\n")
        os.utime(os.path.join(crossing_dir, "research.md"), (1_000_000_000, 1_000_000_000))
        real_rename = os.rename
        crossed: list[str] = []

        def across_filesystems(source: str, target: str) -> None:
            if source.startswith(old_store + os.sep):
                crossed.append(source)
                import errno  # noqa: PLC0415

                raise OSError(errno.EXDEV, "Invalid cross-device link")
            real_rename(source, target)

        from unittest import mock  # noqa: PLC0415 -- the suite's one planted cross-device rename

        with mock.patch.object(os, "rename", across_filesystems):
            record_store(resolved, root)
        crossed_file = os.path.join(records, "ties", key, "13.json")
        crossed_dir_file = os.path.join(records, "research", key, "14", "research.md")
        check_that("⛔ a file on another filesystem is copied with its time, then removed from "
                   "the old store",
                   bool(crossed) and os.path.isfile(crossed_file)
                   and int(os.stat(crossed_file).st_mtime) == 1_000_000_000
                   and not os.path.exists(os.path.join(crossing, "13.json")), crossed_file)
        check_that("⛔ a directory on another filesystem is copied whole with its files' times, "
                   "then removed",
                   os.path.isfile(crossed_dir_file)
                   and int(os.stat(crossed_dir_file).st_mtime) == 1_000_000_000
                   and not os.path.exists(crossing_dir), crossed_dir_file)
        unset_at = os.path.join(scratch, "unset")
        os.makedirs(unset_at)
        unset = reader.load(_scratch_project(unset_at, root, "$MJOLNIR_846_UNSET/store"))
        os.environ.pop("MJOLNIR_846_UNSET", None)
        check_that("an old store that cannot be resolved adopts nothing and the path still answers",
                   path_for(unset, root, "9") == cli_path, path_for(unset, root, "9"))

        # ⛔ Issue 850: once the configuration drops the directory, the store it named is still
        # adopted from, since `run_record_store` then answers the system temporary directory.
        check_that("the configured store is listed among the stores adopted from",
                   old_store in _adopted_from(records), repr(_adopted_from(records)))
        dropped_at = os.path.join(scratch, "dropped")
        os.makedirs(dropped_at)
        dropped = reader.load(_scratch_project(dropped_at, root, None))
        late_critic = os.path.join(old_store, "critics", key, "15.json")
        late_handback = os.path.join(old_store, "handbacks", key, "16.json")
        for late in (late_critic, late_handback):
            os.makedirs(os.path.dirname(late), exist_ok=True)
            with open(late, "w", encoding="utf-8") as handle:
                handle.write("{\"left\": \"by an earlier version\"}")
        check_that("with the directory dropped, run records no longer name the old store",
                   reader.run_record_store(dropped) != old_store,
                   reader.run_record_store(dropped))
        record_store(dropped, root)
        check_that("⛔ and a critic and a hand-back left there are still moved into the records",
                   os.path.isfile(os.path.join(records, "critics", key, "15.json"))
                   and os.path.isfile(os.path.join(records, "handbacks", key, "16.json"))
                   and not os.path.exists(late_critic) and not os.path.exists(late_handback))
        listed_once = _adopted_from(records)
        record_store(dropped, root)
        check_that("and each old store is listed once, however often the store resolves",
                   _adopted_from(records) == listed_once
                   and len(listed_once) == len(set(listed_once)), repr(listed_once))
        import announce  # noqa: PLC0415
        import local_checks  # noqa: PLC0415
        import handback  # noqa: PLC0415 -- each carrier keeping a record that crosses windows
        import local_tests  # noqa: PLC0415
        import merge_policy  # noqa: PLC0415
        import milestone  # noqa: PLC0415
        import performance  # noqa: PLC0415
        import practices  # noqa: PLC0415
        import product_documents  # noqa: PLC0415
        import qa  # noqa: PLC0415
        import release_runs  # noqa: PLC0415
        import research  # noqa: PLC0415
        import ties  # noqa: PLC0415

        subdirs = {SUBDIR, announce.SUBDIR, handback.SUBDIR, local_checks.SUBDIR, local_tests.SUBDIR,
                   merge_policy.SUBDIR, milestone.SUBDIR, performance.SUBDIR, practices.SUBDIR,
                   product_documents.SUBDIR, qa.SUBDIR, release_runs.SUBDIR, research.SUBDIR, ties.SUBDIR, ties.SCENARIOS_SUBDIR}
        check_that("⛔ every carrier's record kind is one the store adopts",
                   subdirs == set(HELD), f"{sorted(subdirs ^ set(HELD))}")

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
