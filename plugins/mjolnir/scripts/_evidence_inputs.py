from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Iterable, Iterator, NamedTuple, TypeVar

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402
from _record_store import (  # noqa: E402
    CLEAN_WORKTREE, DIGEST, LedgerError, Unreadable, _git, common_dir, top,
)

CITATION = "§ 44"
CARRIER_KEYS = ("environment.inherits", "deploy", "live_guard.session_tools",
                "live_guard.local_names")
FILE_LIMIT = 50_000
SET_BACK_NS = 3_600_000_000_000
CACHE_PREFIX = "PYTHONPYCACHEPREFIX"
PYTEST_CACHE = ".pytest_cache"
PYTEST_SELECTS = re.compile(
    rb"(?<![\w-])--(?:lf|last-failed|ff|failed-first|nf|new-first|sw|stepwise|sw-skip|"
    rb"stepwise-skip|lfnf|last-failed-no-failures)(?![\w-])")
LINK, SUBMODULE = "120000", "160000"

NO_INPUTS = "the record keeps no inputs"
NO_STATEMENT = ("nobody stated that the command starts everything it drives and builds it from the "
                "tree (`--self-contained`)")
DIRTY = "the evidence was taken over uncommitted changes"
LOCKED = "another observed run was going on in the same tree"
UNRECORDED = "this file system does not record that a file was read"

INPUTS_FORM: reader.Block = {
    "unknown": "why the inputs are not known, which leaves the evidence stale at any other state; "
               "absent where they are known",
    "files": "[{path, digest}]: each file the run read, relative to the tree's top, or absolute "
             "where it lies outside it",
    "listing": "a digest of the tree's tracked paths, their modes and each link's target",
    "platform": "the platform the command ran on",
    "programs": "[{name, path, digest}]: each word of the command that names a program",
    "keys": "[{key, digest}]: each configuration key the run depends on",
}
INPUT_KEYS = set(INPUTS_FORM)
OBSERVED_KEYS = INPUT_KEYS - {"unknown"}

Answer = TypeVar("Answer")


class Stated(NamedTuple):
    self_contained: bool = False
    paths: tuple[str, ...] = ()
    keys: tuple[str, ...] = ()


class Standing(NamedTuple):
    changed: tuple[str, ...] = ()
    unknown: str = ""

    @property
    def holds(self) -> bool:
        return not self.changed and not self.unknown


class _Unknown(Exception):
    pass


def _bytes_digest(held: bytes) -> str:
    return hashlib.sha256(held).hexdigest()


def _file_digest(path: str) -> str | None:
    try:
        with open(path, "rb") as handle:
            return _bytes_digest(handle.read())
    except OSError:
        return None


def _decoded(name: bytes) -> str:
    return name.decode("utf-8", "surrogateescape")


def _tracked(tree: str) -> dict[str, str]:
    held: dict[str, str] = {}
    for line in _git(tree, "ls-files", "-s", "-z").split(b"\0"):
        if line:
            meta, _, name = line.partition(b"\t")
            mode, blob = meta.decode("ascii").split()[:2]
            held[_decoded(name)] = f"{mode} {blob}" if mode == LINK else mode
    return held


def _tracked_at(tree: str, commit: str) -> dict[str, str]:
    held: dict[str, str] = {}
    for line in _git(tree, "ls-tree", "-r", "-z", commit).split(b"\0"):
        if line:
            meta, _, name = line.partition(b"\t")
            mode, _kind, blob = meta.decode("ascii").split()[:3]
            held[_decoded(name)] = f"{mode} {blob}" if mode == LINK else mode
    return held


def _listing_digest(listing: dict[str, str]) -> str:
    named: list[list[str]] = [[name, held] for name, held in sorted(listing.items())]
    return _bytes_digest(json.dumps(named).encode("utf-8"))


def _once(values: Iterable[str]) -> list[str]:
    held: list[str] = []
    for value in values:
        if value not in held:
            held.append(value)
    return held


def _ignored(tree: str) -> list[str]:
    listed = _git(tree, "ls-files", "--others", "--ignored", "--exclude-standard", "-z")
    return [_decoded(name) for name in listed.split(b"\0") if name]


def _links_inside(tree: str, names: list[str]) -> list[tuple[str, str]]:
    top_real = os.path.realpath(tree)
    held: list[tuple[str, str]] = []
    for name in names:
        full = os.path.join(tree, name)
        if os.path.islink(full):
            target = os.path.relpath(os.path.realpath(full), top_real)
            if target.split(os.sep)[0] != os.pardir:
                held.append((name, target))
    return held


def _git_files(tree: str) -> list[str]:
    named = ["HEAD", "index"]
    pointer = os.path.join(tree, ".git")
    if os.path.isdir(pointer):
        named.append("packed-refs")
    with contextlib.suppress(Unreadable):
        named.append(_git(tree, "symbolic-ref", "-q", "HEAD").decode("utf-8").strip())
    paths = [os.path.join(tree, _git(tree, "rev-parse", "--git-path", name)
                          .decode("utf-8").strip()) for name in named]
    if os.path.isfile(pointer):
        paths.append(pointer)
    return [path for path in paths if os.path.isfile(path)]


def _words(command: str) -> list[str]:
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        return _once(lexer)
    except ValueError:
        return _once(command.split())


def _programs(command: str, search: str | None) -> list[reader.Value]:
    held: list[reader.Value] = []
    for word in _words(command):
        found = _program(word, search)
        if found is not None:
            held.append({"name": word, "path": found[0], "digest": found[1]})
    return held


def _program(word: str, search: str | None) -> tuple[str, str] | None:
    if os.sep in word and not os.path.isabs(word):
        return None
    found = shutil.which(word, path=search)
    digest = _file_digest(found) if found else None
    return (os.path.realpath(found), digest) if found and digest else None


def _key_digest(resolved: reader.Config, key: str) -> str:
    if key in resolved.private_keys:
        raise _Unknown(f"the configuration key `{key}` is private")
    try:
        value = resolved.get(key)
    except reader.ConfigError as error:
        raise _Unknown(f"the configuration key `{key}` could not be read: {error}") from error
    return _bytes_digest(json.dumps(value, sort_keys=True, default=str).encode("utf-8"))


class _Watch:
    def __init__(self, tree: str, resolved: reader.Config) -> None:
        self.tree = tree
        self.listing = _tracked(tree)
        submodules = [name for name, mode in self.listing.items() if mode == SUBMODULE]
        if submodules:
            raise _Unknown(f"the tree holds a submodule, {submodules[0]}")
        ignored = _ignored(tree)
        nested = [name for name in ignored if name.endswith("/")]
        if nested:
            raise _Unknown(f"the tree holds another work tree, {nested[0]}")
        if len(self.listing) + len(ignored) > FILE_LIMIT:
            raise _Unknown(f"the tree holds more than {FILE_LIMIT} files to observe")
        self.files = [name for name, mode in self.listing.items() if not mode.startswith(LINK)]
        source = resolved.config_path
        self.config: str | None = None
        if source:
            full = os.path.realpath(source)
            inside = os.path.relpath(full, os.path.realpath(tree))
            self.config = full if inside.split(os.sep)[0] == os.pardir else inside
        self.ignored = [name for name in ignored if name != self.config
                        and not os.path.islink(os.path.join(tree, name))]
        self.links = _links_inside(tree, [name for name in ignored if name not in self.ignored])
        self.git = _git_files(tree)
        self.times: dict[str, int] = {}

    def _paths(self) -> Iterable[str]:
        yield from self.files
        yield from self.ignored
        if self.config is not None and self.config not in self.listing:
            yield self.config
        yield from self.git

    def full(self, name: str) -> str:
        return os.path.join(self.tree, name)

    def _set_back(self, name: str) -> int:
        full = self.full(name)
        try:
            held = os.stat(full)
            if not stat.S_ISREG(held.st_mode):
                raise _Unknown(f"{name} is not a regular file")
            os.utime(full, ns=(max(held.st_mtime_ns - SET_BACK_NS, 0), held.st_mtime_ns))
            now = os.stat(full)
        except OSError as error:
            raise _Unknown(f"the access time of {name} could not be set: {error}") from error
        if now.st_atime_ns >= now.st_mtime_ns or now.st_mtime_ns != held.st_mtime_ns:
            raise _Unknown(f"the access time of {name} could not be set before its change")
        self.times[name] = now.st_atime_ns
        return held.st_dev

    def set_back(self) -> None:
        probes: dict[int, str] = {}
        for name in self._paths():
            device = self._set_back(name)
            probes.setdefault(device, name)
        for name in probes.values():
            with open(self.full(name), "rb") as handle:
                handle.read()
            if not self._moved(name):
                raise _Unknown(UNRECORDED)
            self._set_back(name)

    def _moved(self, name: str) -> bool:
        try:
            return os.stat(self.full(name)).st_atime_ns != self.times[name]
        except OSError:
            return True

    def read(self) -> set[str]:
        return {name for name in self.times if self._moved(name)}


@contextlib.contextmanager
def _tree_lock(tree: str) -> Iterator[bool]:
    where = os.path.join(common_dir(tree), "mjolnir", "observed")
    os.makedirs(where, exist_ok=True)
    name = _bytes_digest(os.path.realpath(tree).encode("utf-8", "surrogateescape"))[:16]
    with open(os.path.join(where, f"{name}.lock"), "a", encoding="utf-8") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def observe(root: str, resolved: reader.Config, command: str, tests: list[str], clean: bool,
            stated: Stated, search: str | None, run: Callable[[dict[str, str]], Answer]
            ) -> tuple[Answer, reader.Block]:
    tree = top(root)
    stated_keys(resolved, stated.keys)
    stated_files(tree, root, stated.paths)
    if not clean:
        return run({}), {"unknown": DIRTY}
    with _tree_lock(tree) as alone:
        if not alone:
            return run({}), {"unknown": LOCKED}
        try:
            watch = _Watch(tree, resolved)
            watch.set_back()
        except _Unknown as why:
            return run({}), {"unknown": str(why)}
        with tempfile.TemporaryDirectory() as cache:
            answer = run({CACHE_PREFIX: cache})
        seen = watch.read()
    return answer, _inputs(watch, seen, root, resolved, command, tests, stated, search)


def _inputs(watch: _Watch, seen: set[str], root: str, resolved: reader.Config, command: str,
            tests: list[str], stated: Stated, search: str | None) -> reader.Block:
    try:
        keys: list[reader.Value] = [{"key": key, "digest": _key_digest(resolved, key)}
                                    for key in _once([*CARRIER_KEYS, *stated.keys])]
    except _Unknown as why:
        return {"unknown": str(why)}
    of_tree = {name for name in watch.files if name in seen}
    empty = {name for name in watch.files if _is_empty(watch.full(name))}
    top_real = os.path.realpath(watch.tree)
    spoken = {os.path.relpath(os.path.realpath(os.path.join(root, word)), top_real)
              for word in _words(command)}
    named = of_tree | empty | set(tests) | (spoken & set(watch.files))
    if watch.config is not None and watch.config in seen:
        named.add(watch.config)
    files: list[reader.Value] = [{"path": name, "digest": _file_digest(watch.full(name)) or ""}
                                 for name in sorted(named)]
    files += [held for held in stated_files(watch.tree, root, stated.paths)
              if held["path"] not in named]
    held: reader.Block = {
        "files": files, "listing": _listing_digest(watch.listing),
        "platform": platform.platform(), "programs": _programs(command, search), "keys": keys}
    doubt = _doubt(watch, seen, of_tree, command, tests)
    if not doubt and not stated.self_contained:
        doubt = NO_STATEMENT
    return {"unknown": doubt, **held} if doubt else held


def _is_empty(path: str) -> bool:
    try:
        return os.path.getsize(path) == 0
    except OSError:
        return False


def _doubt(watch: _Watch, seen: set[str], of_tree: set[str], command: str,
           tests: list[str]) -> str:
    asked = [name for name in watch.git if name in seen]
    if asked:
        return f"the run read git's own {os.path.basename(asked[0])}"
    for name in watch.ignored:
        if name in seen and PYTEST_CACHE not in name.split("/"):
            return f"the run read {name}, which git ignores"
    for name, target in watch.links:
        reached = [one for one in of_tree
                   if target in (os.curdir, one) or one.startswith(target + os.sep)]
        if reached:
            return f"the run read {min(reached)}, which {name}, a link git ignores, leads to"
    if any(name in seen for name in watch.ignored) and _selects(watch, of_tree, command):
        return f"the run chose its cases by {PYTEST_CACHE}, which an earlier run wrote"
    compiled = sorted(name for name in of_tree if name.endswith((".pyc", ".pyo")))
    if compiled:
        return f"the run read {compiled[0]}, which stands in for a source it did not read"
    unopened = sorted(set(tests) - seen)
    if unopened:
        return f"the run did not open its own test file {unopened[0]}"
    if not of_tree - set(tests):
        return "the run read no file of the tree" + (" beyond its test" if tests else "")
    return ""


def _selects(watch: _Watch, of_tree: set[str], command: str) -> bool:
    texts = [command.encode("utf-8", "replace"),
             os.environ.get("PYTEST_ADDOPTS", "").encode("utf-8", "replace")]
    if any(PYTEST_SELECTS.search(text) for text in texts):
        return True
    for name in of_tree:
        with contextlib.suppress(OSError), open(watch.full(name), "rb") as handle:
            if PYTEST_SELECTS.search(handle.read()):
                return True
    return False


def stated_keys(resolved: reader.Config, keys: Iterable[str]) -> list[reader.Value]:
    held: list[reader.Value] = []
    for key in keys:
        try:
            held.append({"key": key, "digest": _key_digest(resolved, key)})
        except _Unknown as why:
            raise LedgerError(f"`--key {key}` names no input: {why} ({CITATION}).") from why
        if resolved.get(key) is None:
            raise LedgerError(f"`--key {key}` names a key the configuration does not state, so "
                              f"nothing would be bound by it ({CITATION}).")
    return held


def stated_files(tree: str, root: str, paths: Iterable[str]) -> list[dict[str, reader.Value]]:
    held: list[dict[str, reader.Value]] = []
    for given in paths:
        full = os.path.realpath(os.path.join(root, given))
        digest = _file_digest(full)
        if digest is None:
            raise LedgerError(f"`--input {given}` is not a file that can be read ({CITATION}).")
        inside = os.path.relpath(full, os.path.realpath(tree))
        held.append({"path": full if inside.split(os.sep)[0] == os.pardir else inside,
                     "digest": digest})
    return held


def extended(inputs: reader.Block, root: str, resolved: reader.Config, stated: Stated
             ) -> reader.Block | None:
    tree = top(root)
    keys = stated_keys(resolved, stated.keys)
    files = stated_files(tree, root, stated.paths)
    if set(inputs) & OBSERVED_KEYS != OBSERVED_KEYS:
        return inputs
    bound = [(entry.get("path"), entry.get("digest"))
             for entry in reader.as_blocks(inputs.get("files"))]
    tracked = _tracked(tree) if files else {}
    if any(entry["path"] not in tracked and (entry["path"], entry["digest"]) not in bound
           for entry in files):
        return None
    held = {**inputs}
    for part, name, added in (("files", "path", [*files]), ("keys", "key", keys)):
        kept = reader.as_blocks(held.get(part))
        known = {entry.get(name) for entry in kept}
        held[part] = [*kept, *[entry for entry in reader.as_blocks([*added])
                               if entry.get(name) not in known]]
    if stated.self_contained and held.get("unknown") == NO_STATEMENT:
        held.pop("unknown")
    return held


def malformed(inputs: reader.Value) -> str:
    if not isinstance(inputs, dict):
        return "are not a mapping"
    extra = sorted(set(inputs) - INPUT_KEYS)
    if extra:
        return f"carry {extra}, which the format does not"
    why = inputs.get("unknown")
    if "unknown" in inputs and (not isinstance(why, str) or not why.strip()):
        return "are not known and carry no reason"
    observed = set(inputs) & OBSERVED_KEYS
    if not observed and "unknown" in inputs:
        return ""
    if observed != OBSERVED_KEYS:
        return f"carry no {sorted(OBSERVED_KEYS - observed)}"
    if not isinstance(inputs.get("platform"), str) or not _is_digest(inputs.get("listing")):
        return "carry no `platform` or no `listing`"
    for part, names in (("files", ("path",)), ("programs", ("name", "path")), ("keys", ("key",))):
        held = inputs.get(part)
        if not isinstance(held, list):
            return f"carry no list of `{part}`"
        expected: list[str] = [*names, "digest"]
        for entry in held:
            if not isinstance(entry, dict) or sorted(entry) != sorted(expected) \
                    or not _is_digest(entry.get("digest")) \
                    or not all(isinstance(entry.get(name), str) and entry.get(name)
                               for name in names):
                return f"carry a `{part}` entry without {expected}"
    if "unknown" not in inputs and not inputs.get("files"):
        return "name no file, so what the run read is not known"
    return ""


def _is_digest(value: reader.Value) -> bool:
    return isinstance(value, str) and DIGEST.match(value) is not None


_SHELL_PATH: list[str] = []


def _shell_path() -> str:
    if _SHELL_PATH:
        return _SHELL_PATH[0]
    done = subprocess.run(["/bin/sh", "-c", 'printf %s "$PATH"'], env={}, capture_output=True,
                          text=True, check=False)
    _SHELL_PATH.append(done.stdout)
    return _SHELL_PATH[0]


def handed_search(resolved: reader.Config, search: str | None) -> str | None:
    listed = "PATH" in reader.as_texts(resolved.get("environment.inherits"))
    return search if listed and search is not None else _shell_path()


class Later:
    def __init__(self, root: str, resolved: reader.Config, search: str | None = None) -> None:
        self.tree = top(root)
        self.resolved = resolved
        self.search = search
        self._listing: dict[str, str] | None = None
        self._digests: dict[str, str | None] = {}

    def _listed(self) -> dict[str, str]:
        if self._listing is None:
            self._listing = _tracked(self.tree)
        return self._listing

    def _digest(self, path: str) -> str | None:
        if path not in self._digests:
            self._digests[path] = _file_digest(os.path.join(self.tree, path))
        return self._digests[path]

    def standing(self, evidence: reader.Block, now: reader.Block) -> Standing:
        inputs = reader.as_block(evidence.get("inputs"))
        if not inputs:
            return Standing(unknown=NO_INPUTS)
        if "unknown" in inputs:
            return Standing(unknown=reader.as_text(inputs.get("unknown")))
        if evidence.get("worktree") != CLEAN_WORKTREE:
            return Standing(unknown=DIRTY)
        if now.get("worktree") != CLEAN_WORKTREE:
            return Standing(changed=("uncommitted changes in the tree",))
        changed: list[str] = []
        search = (handed_search(self.resolved, self.search)
                  if "run" in evidence or "environment" in evidence else self.search)
        for entry in reader.as_blocks(inputs.get("files")):
            path = reader.as_text(entry.get("path"))
            if self._digest(path) != entry.get("digest"):
                changed.append(path)
        if _listing_digest(self._listed()) != inputs.get("listing"):
            changed += [name for name in self._relisted(reader.as_text(evidence.get("head")))
                        if name not in changed]
        if platform.platform() != inputs.get("platform"):
            changed.append("the platform")
        for entry in reader.as_blocks(inputs.get("programs")):
            word = reader.as_text(entry.get("name"))
            if _program(word, search) != (entry.get("path"), entry.get("digest")):
                changed.append(f"the program {word}")
        for entry in reader.as_blocks(inputs.get("keys")):
            key = reader.as_text(entry.get("key"))
            try:
                same = _key_digest(self.resolved, key) == entry.get("digest")
            except _Unknown:
                same = False
            if not same:
                changed.append(f"the configuration key {key}")
        return Standing(changed=tuple(changed))

    def _relisted(self, commit: str) -> list[str]:
        try:
            before = _tracked_at(self.tree, commit)
        except Unreadable:
            return ["the tree's list of files"]
        now = self._listed()
        names = sorted(name for name in {*before, *now} if before.get(name) != now.get(name))
        told = [f"{name} ({'added' if name not in before else 'removed' if name not in now else 'its mode or target'})"
                for name in names[:5]]
        return [*told, *([f"{len(names) - 5} more paths"] if len(names) > 5 else [])] \
            or ["the tree's list of files"]
