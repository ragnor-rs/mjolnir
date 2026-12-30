from __future__ import annotations

import contextlib
import dataclasses
import fcntl
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import FrameType
from typing import Callable, Iterator, Mapping

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _exclusive as exclusive  # noqa: E402
import _git_refs as git_refs  # noqa: E402
import _undisturbed as undisturbed  # noqa: E402
import _values as values  # noqa: E402
import config as reader  # noqa: E402

CITATION = "schema § 2 → A branch in conflict with its base, and what its session does"
CLEAN = "clean"
CONFLICTING = "conflicting"
UNREAD = "unread"
NOT_READ = "not_read"
REMOTE = "origin"
EVERY = 30.0
SHARED_FOR = 15.0
BOUND = 60.0
KEPT_FOR = 86400.0
FILES_NAMED = 20
ENDED = 4
READINGS = os.path.join("mjolnir", "base")
UNFINISHED = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
IDENTITY = {"GIT_AUTHOR_NAME": "a reading", "GIT_AUTHOR_EMAIL": "a-reading@localhost",
            "GIT_COMMITTER_NAME": "a reading", "GIT_COMMITTER_EMAIL": "a-reading@localhost"}
SIGNAL = signal.SIGUSR2


@dataclasses.dataclass(frozen=True)
class Reading:
    state: str
    why: str = ""
    branch: str = ""
    base: str = ""
    base_commit: str = ""
    commit: str = ""
    files: tuple[str, ...] = ()
    landed: bool = False
    base_read_at: float = 0.0

    @property
    def conflicting(self) -> bool:
        return self.state == CONFLICTING


class Conflicts(BaseException):
    def __init__(self, reading: Reading) -> None:
        super().__init__(said(reading))
        self.reading = reading


class _Unread(Exception):
    pass


class _NotRead(Exception):
    pass


class _HasLanded(_NotRead):
    pass


def named_files(reading: Reading) -> str:
    more = len(reading.files) - FILES_NAMED
    return ", ".join(reading.files[:FILES_NAMED]) + (
        f" and {more} more, which `git merge` lists" if more > 0 else "")


def said(reading: Reading, ended: str = "", first: str = "") -> str:
    if reading.state == CONFLICTING:
        opening = f"{ended} was ended: `" if ended else "`"
        return (f"{opening}{reading.branch}` conflicts with `{reading.base}` at "
                f"{reading.base_commit[:12]}, in {named_files(reading)}. Nothing failed, and "
                f"nothing was counted as a failure. {first}{' ' if first else ''}Merge "
                f"`{reading.base}` in, resolve the conflict, commit, and take the checks again on "
                f"that commit ({CITATION}).")
    if reading.state == UNREAD:
        base = f"`{reading.base}`" if reading.base else "its base"
        return (f"Whether this branch conflicts with {base} could not be read: {reading.why}. "
                f"Nothing was stopped for it ({CITATION}).")
    if reading.state == NOT_READ:
        return f"The branch was not held against its base: {reading.why} ({CITATION})."
    return f"`{reading.branch}` merges into `{reading.base}` with no conflict."


class _Budget:
    def __init__(self, seconds: float) -> None:
        self.until = time.monotonic() + seconds

    def left(self) -> float:
        left = self.until - time.monotonic()
        if left <= 0:
            raise _Unread("the time given for the reading ran out")
        return left


def _git(root: str | Path, budget: _Budget, *args: str,
         told: Mapping[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0", **(told or {})}
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                              errors="replace", stdin=subprocess.DEVNULL, env=env,
                              timeout=budget.left(), check=False)
    except subprocess.TimeoutExpired as error:
        raise _Unread(f"`git {args[0]}` did not answer in time") from error
    except OSError as error:
        raise _Unread(f"git could not be run ({type(error).__name__})") from error


def _line(done: subprocess.CompletedProcess[str]) -> str:
    return done.stdout.strip() if done.returncode == 0 else ""


def _why(done: subprocess.CompletedProcess[str]) -> str:
    told = (done.stderr.strip() or done.stdout.strip()).splitlines()
    named = [line for line in told if line.startswith(("fatal:", "error:"))] or told[-1:]
    return named[0][:200].rstrip(".") if named else f"exit {done.returncode}"


@contextlib.contextmanager
def locked(path: str, left: Callable[[], float]) -> Iterator[None]:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".lock", "a", encoding="utf-8") as handle:
        os.utime(handle.fileno())
        while True:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(min(0.1, left()))
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def locked_within(path: str, seconds: float) -> contextlib.AbstractContextManager[None]:
    until = time.monotonic() + seconds

    def left() -> float:
        more = until - time.monotonic()
        if more <= 0:
            raise TimeoutError(f"{path} is held by another process")
        return more

    return locked(path, left)


def _kept(path: str) -> reader.Block:
    try:
        with open(path, encoding="utf-8") as handle:
            kept: values.Value = json.load(handle)
    except (OSError, ValueError):
        return {}
    return reader.as_block(kept)


def forget_old(directory: str | Path) -> None:
    for one in Path(directory).glob("*"):
        with contextlib.suppress(OSError):
            if one.is_file() and time.time() - one.stat().st_mtime > KEPT_FOR:
                one.unlink()


def _keep(path: str, record: reader.Block) -> None:
    forget_old(os.path.dirname(path))
    beside = f"{path}.{os.getpid()}.{threading.get_ident()}"
    with open(beside, "w", encoding="utf-8") as handle:
        json.dump(record, handle)
    os.replace(beside, path)


def _record_path(root: str | Path, *of: str) -> str:
    common = reader.common_directory(str(root))
    if common is None:
        raise _NotRead(f"{root} is in no git repository")
    name = hashlib.sha256("\n".join(of).encode("utf-8")).hexdigest()[:20]
    return os.path.join(common, READINGS, f"{name}.json")


def _newest(root: str | Path, remote: str, base: str, budget: _Budget) -> tuple[str, float]:
    path = _record_path(root, "newest", remote, base)
    with locked(path, budget.left):
        record = _kept(path)
        at = record.get("at")
        if not (isinstance(at, (int, float)) and 0 <= time.time() - at < SHARED_FOR):
            at = time.time()
            record = {"at": at, "base": base, "commit": "", "why": ""}
            try:
                listed = _git(root, budget, "ls-remote", "--heads", remote,
                              git_refs.REFS_PREFIX + base)
            except _Unread as error:
                record["why"] = f"`{remote}` could not be read: {error}"
            else:
                if listed.returncode != 0:
                    record["why"] = f"`{remote}` could not be read: {_why(listed)}"
                else:
                    record["commit"] = next(
                        (one.split("\t")[0] for one in listed.stdout.splitlines()
                         if one.endswith("\t" + git_refs.REFS_PREFIX + base)), "")
                    if not record["commit"]:
                        record["why"] = f"`{remote}` has no branch `{base}`"
            _keep(path, record)
        commit = reader.as_text(record.get("commit"))
        if not commit:
            raise _Unread(reader.as_text(record.get("why")))
        if _git(root, budget, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
            fetched = _git(root, budget, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head",
                           "--refmap=", remote, git_refs.REFS_PREFIX + base)
            if _git(root, budget, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
                raise _Unread(f"the newest commit of `{base}` could not be fetched: "
                              f"{_why(fetched)}")
    return commit, float(at)


def _unfinished(root: str | Path, budget: _Budget) -> str:
    own = _line(_git(root, budget, "rev-parse", "--absolute-git-dir"))
    return next((name for name in UNFINISHED if own and os.path.exists(os.path.join(own, name))), "")


def in_progress(root: str | Path, seconds: float = 5.0) -> str:
    try:
        return _unfinished(root, _Budget(seconds))
    except _Unread:
        return ""


def _as_a_commit(root: str | Path, head: str, told: dict[str, str], scratch: str,
                 budget: _Budget) -> str:
    index = _line(_git(root, budget, "rev-parse", "--path-format=absolute", "--git-path", "index"))
    copied = os.path.join(scratch, "index")
    if index and os.path.exists(index):
        shutil.copy2(index, copied)
    told = {**told, "GIT_INDEX_FILE": copied}
    top = _line(_git(root, budget, "rev-parse", "--show-toplevel")) or str(root)
    added = _git(top, budget, "add", "--all", "--", ".", told=told)
    if added.returncode != 0:
        raise _Unread(f"the work not committed yet could not be read: {_why(added)}")
    tree = _line(_git(top, budget, "write-tree", told=told))
    if not tree:
        raise _Unread("the work not committed yet could not be written as a tree")
    if tree == _line(_git(top, budget, "rev-parse", f"{head}^{{tree}}", told=told)):
        return head
    made = _line(_git(top, budget, "commit-tree", "-p", head, "-m", "the work in the tree", tree,
                      told={**told, **IDENTITY}))
    if not made:
        raise _Unread("the work not committed yet could not be read as a commit")
    return made


def _merged(root: str | Path, onto: str, head: str, with_the_tree: bool,
            budget: _Budget) -> tuple[str, ...]:
    objects = _line(_git(root, budget, "rev-parse", "--path-format=absolute", "--git-path",
                         "objects"))
    with tempfile.TemporaryDirectory(prefix="mjolnir-base-") as scratch:
        beside = os.path.join(scratch, "objects")
        os.makedirs(beside)
        told = {"GIT_OBJECT_DIRECTORY": beside, "GIT_ALTERNATE_OBJECT_DIRECTORIES": objects}
        ours = _as_a_commit(root, head, told, scratch, budget) if with_the_tree else head
        tried = _git(root, budget, "merge-tree", "--write-tree", "--name-only", "--no-messages",
                     "-z", ours, onto, told=told)
    if tried.returncode == 0:
        return ()
    if tried.returncode != 1:
        raise _Unread(f"git could not try the merge: {_why(tried)}")
    files = tuple(sorted({one for one in tried.stdout.split("\0")[1:] if one}))
    if not files:
        raise _Unread("git reported a conflict and named no file")
    return files


def _landed(root: str | Path, branch: str, head: str, onto: str, remote: str,
            budget: _Budget) -> bool:
    path = _record_path(root, "landed", branch, head, onto)
    known = _kept(path).get("landed")
    if isinstance(known, bool):
        return known
    landed, why = git_refs.merged_with_commit(root, branch, budget.left(), remote, head)
    if landed is None and why:
        raise _Unread(why)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _keep(path, {"landed": bool(landed)})
    return bool(landed)


def read(root: str | Path, *, revision: str = "", branch: str = "", protected: values.Value = None,
         remote: str = REMOTE, seconds: float = BOUND) -> Reading:
    budget = _Budget(seconds)
    base = onto = head = ""
    read_at = 0.0
    try:
        if not git_refs.remote_url(root, remote):
            raise _NotRead(f"this repository has no remote `{remote}`")
        branch = branch or _line(_git(root, budget, "symbolic-ref", "--quiet", "--short", "HEAD"))
        if not branch:
            raise _NotRead("no branch is checked out here")
        if not revision:
            begun = _unfinished(root, budget)
            if begun:
                raise _NotRead(f"a merge or a rebase is in progress here ({begun})")
        try:
            base = git_refs.base_branch(root, remote, branch, timeout=budget.left())[0]
        except (git_refs.ClaimError, subprocess.TimeoutExpired) as error:
            raise _Unread(f"which branch this work merges into is not known ({error})") from error
        if branch == base or exclusive.held_name(str(root), branch, protected):
            raise _NotRead(f"`{branch}` is a branch work merges into")
        head = _line(_git(root, budget, "rev-parse", "--verify", "--quiet",
                          f"{revision or 'HEAD'}^{{commit}}"))
        if not head:
            raise _Unread(f"`{revision or 'HEAD'}` names no commit here")
        onto, read_at = _newest(root, remote, base, budget)
        files = _merged(root, onto, head, not revision, budget)
        if files and _landed(root, branch, head, onto, remote, budget):
            raise _HasLanded(f"`{branch}` has landed already")
    except _NotRead as error:
        return Reading(NOT_READ, str(error), branch, base, onto, head,
                       landed=isinstance(error, _HasLanded))
    except (_Unread, OSError) as error:
        return Reading(UNREAD, str(error), branch, base, onto, head)
    return Reading(CONFLICTING if files else CLEAN, "", branch, base, onto, head, files,
                   base_read_at=read_at)


def nothing_to_merge(root: str | Path, reading: Reading, *, remote: str = REMOTE,
                     seconds: float = BOUND) -> bool:
    if reading.landed or reading.state != CLEAN:
        return reading.landed
    budget = _Budget(seconds)
    try:
        changed = _git(root, budget, "status", "--porcelain")
        if changed.returncode != 0 or changed.stdout.strip():
            return False
        carried = _git(root, budget, "merge-base", "--is-ancestor", reading.commit,
                       reading.base_commit)
        return carried.returncode == 0 or _landed(root, reading.branch, reading.commit,
                                                  reading.base_commit, remote, budget)
    except (_Unread, _NotRead, OSError):
        return False


Reads = Callable[[], Reading]


def _taken(reads: Reads) -> Reading:
    try:
        return reads()
    except Exception as error:  # noqa: BLE001
        return Reading(UNREAD, f"the reading failed ({type(error).__name__})")


def of(resolved: reader.Config, root: str | Path, branch: str = "") -> Reads:
    return lambda: read(root, branch=branch, protected=resolved.get(exclusive.PROTECTED))


def on_error(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


@contextlib.contextmanager
def watching(reads: Reads, *, every: float | None = None,
             told: Callable[[str], None] | None = None) -> Iterator[Callable[[], None]]:
    pause = EVERY if every is None else every
    over = threading.Event()
    settled = threading.Lock()
    found: list[Reading] = []
    unread: list[str] = []

    def heard(one: Reading) -> None:
        if one.state == UNREAD and one.why not in unread:
            unread.append(one.why)
            if told is not None:
                told(said(one))

    def ends() -> None:
        if found and not over.is_set():
            over.set()
            raise Conflicts(found[0])

    def raised(_number: int, _frame: FrameType | None) -> None:
        undisturbed.arrives(ends)

    def look() -> None:
        while not over.wait(pause):
            one = _taken(reads)
            heard(one)
            with settled:
                if one.conflicting and not over.is_set():
                    found.append(one)
                    signal.pthread_kill(caller, SIGNAL)
                    return

    def disarm() -> None:
        with undisturbed.undisturbed(), settled:
            over.set()

    caller = threading.get_ident()
    first = _taken(reads)
    heard(first)
    if first.conflicting:
        raise Conflicts(first)
    if first.state == NOT_READ:
        yield disarm
        return
    before = signal.signal(SIGNAL, raised)
    thread = threading.Thread(target=look, name="base-conflict", daemon=True)
    thread.start()
    try:
        yield disarm
    finally:
        try:
            disarm()
        finally:
            signal.signal(SIGNAL, before)
