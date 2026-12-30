from __future__ import annotations

import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterator

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402

CITATION = "§ 44"
SUBDIR = "ledger"
BOUND = ("head", "worktree", "config")
CLEAN_WORKTREE = hashlib.sha256(b"").hexdigest()
OUTPUT_LINES = 20
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")


class LedgerError(Exception):
    """A request § 44 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """The tree, the configuration or the ledger file could not be read."""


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
        "product-documents", "deploy-checks")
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


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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
