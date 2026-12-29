#!/usr/bin/env python3
from __future__ import annotations

import ast
import contextlib
import hashlib
import json
import os
import platform
import re
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALLED = ("site-packages", "dist-packages")
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _evidence_inputs as evidence  # noqa: E402
import _reads as reads  # noqa: E402
import _record_store as record_store  # noqa: E402
import _selection as selecting  # noqa: E402
import config as reader  # noqa: E402

KEPT = 5
IDENTITY_SECONDS = 30
SHELL = re.compile(r"[;&|<>$`(){}*?\[\]~#\n]")
UNREAD = ("the Python that ran it does not record what it opens (`_reads.py --install` puts that "
          "into it)")
NAMES_ONLY = {"--show-toplevel", "--git-dir", "--git-common-dir", "--is-inside-work-tree",
              "--show-prefix", "--absolute-git-dir", "--show-cdup", "--path-format=absolute"}
LISTING = {"-z", "-c", "--cached", "--others", "--exclude-standard", "--full-name", "--"}
ASKS_THE_MACHINE = {"ps", "uname", "sleep", "true", "false", "id", "kill", "hostname", "sw_vers"}


def _within(path: str, tree: str) -> str | None:
    beneath = os.path.relpath(path, tree)
    return None if beneath == os.pardir or beneath.startswith(os.pardir + os.sep) else beneath


def _source_of(path: str) -> str:
    directory, name = os.path.split(path)
    if os.path.basename(directory) == "__pycache__" and name.endswith(".pyc"):
        return os.path.join(os.path.dirname(directory), f"{name.split('.')[0]}.py")
    return path


class Places:
    def __init__(self, tree: str, own: str) -> None:
        self.tree = os.path.realpath(tree)
        beside = os.path.dirname(own) if os.path.basename(own) == ".git" else own
        self.own = os.path.realpath(own)
        self.roots = [os.path.realpath(one) for one in (tree, own, beside)]
        self.spelled = {tree, own, *self.roots}

    def inside(self, path: str) -> bool:
        real = os.path.realpath(path)
        return any(_within(real, root) is not None for root in self.roots)

    def named(self, words: list[str], at: str) -> bool:
        for word in words:
            path = os.path.join(at, word)
            if any(root in word for root in self.spelled) or (
                    not word.startswith("-") and os.path.lexists(path) and self.inside(path)):
                return True
        return False

    def _git(self, words: list[str], at: str) -> str | None:
        rest = words[1:]
        whole, began = rest, at
        while rest:
            if rest[0] == "-C" and len(rest) > 1:
                at, rest = os.path.realpath(os.path.join(at, rest[1])), rest[2:]
            elif rest[0] == "-c" and len(rest) > 1:
                rest = rest[2:]
            elif rest[0] in ("--no-pager", "--no-optional-locks", "--bare"):
                rest = rest[1:]
            else:
                break
        if not rest or rest[0] in ("--version", "version"):
            return None
        verb, given = rest[0], rest[1:]
        before = whole[:len(whole) - len(rest) + verb.startswith("-")]
        named = self.named(given, at) or self.named(before, began)
        if not self.inside(at) and not named:
            return None
        if verb in ("init", "clone") and not self.named(given, at):
            return None
        if verb == "rev-parse" and given and set(given) <= NAMES_ONLY:
            return None
        if verb == "ls-files" and _within(at, self.tree) is not None and {
                one for one in given if one.startswith("-")} <= LISTING:
            return None
        return f"`git {verb}` read the tree"

    def doubt(self, program: str, words: list[str], at: str, added: list[str]) -> str | None:
        name = os.path.basename(program)
        if any(root in one for one in added for root in self.spelled):
            return f"`{name}` was handed a path of the tree"
        if name == "git":
            return self._git(words, at)
        if name in ASKS_THE_MACHINE and not self.named(words[1:], at):
            return None
        if self.inside(at) or self.named(words, at):
            return f"`{name}` ran in the tree, and what it read is not recorded"
        return None


def _python_word(command: str) -> str | None:
    if SHELL.search(command):
        return None
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    return words[0] if words and reads.is_python(words[0]) else None


def _standard(path: str, libraries: list[str]) -> bool:
    beneath = next((one for one in (_within(path, library) for library in libraries)
                    if one is not None), None)
    return beneath is not None and not set(INSTALLED) & set(beneath.split(os.sep))


def _clock(fact: tuple[int, str, list[reader.Value]]) -> int:
    return fact[0]


class Seen:
    def __init__(self, folder: str, places: Places, launched: int, prefixes: list[str],
                 libraries: list[str] | None = None, words: list[str] | None = None) -> None:
        self.read: set[str] = set()
        self.made: set[str] = set()
        self.opened: set[str] = set()
        self.ran: set[str] = set()
        self.doubt: str | None = None
        started: dict[str, int] = {}
        children: dict[str, int] = {}
        root = False
        found: set[str] = set()
        for _at, pid, told in self._facts(folder):
            kind, said = reader.as_text(told[0]), reader.as_text(told[1])
            if kind == reads.START:
                children[said] = children.get(said, 0) + 1
                began = reader.as_texts(told[2]) if len(told) > 2 else []
                root = root or pid == str(launched) or (
                    said == str(launched) and began[1:] == (words or [""])[1:])
            elif kind in (reads.READ, reads.LOADED, reads.RAN):
                self.read.add(_source_of(said))
                if kind != reads.LOADED:
                    (self.ran if kind == reads.RAN else self.opened).add(_source_of(said))
                if said not in self.made:
                    found.add(said)
            elif kind == reads.WROTE:
                self.made.add(said)
            elif kind == reads.PYTHON:
                started[pid] = started.get(pid, 0) + 1
            elif kind == reads.DOUBT:
                self._doubt(said)
            elif kind == reads.RUN:
                self._doubt(places.doubt(said, reader.as_texts(told[2]), reader.as_text(told[3]),
                                         reader.as_texts(told[4])))
        if not root:
            self._doubt(UNREAD)
        for pid, count in started.items():
            if children.get(pid, 0) < count:
                self._doubt("a Python it started recorded nothing")
        self.made -= found
        self.read = {path for path in self.read if _within(path, places.tree) is not None
                     or not _standard(path, libraries or [])}
        spared = [one for one in prefixes if _within(places.own, one) is None]
        for path in sorted(self.read):
            beneath = _within(path, places.tree)
            state = (beneath is not None and beneath.startswith(f".git{os.sep}")
                     or _within(path, places.own) is not None)
            if (state and path not in self.made
                    and all(_within(path, one) is None for one in spared)):
                self._doubt("it read the repository's own state, "
                            f"`{os.path.relpath(path, places.own)}`")

    def _facts(self, folder: str) -> list[tuple[int, str, list[reader.Value]]]:
        held: list[tuple[int, str, list[reader.Value]]] = []
        for name in os.listdir(folder):
            pid, apart, _token = name.partition("-")
            if not apart:
                continue
            with open(os.path.join(folder, name), encoding="ascii") as handle:
                for line in handle:
                    told = _fact(line)
                    if len(told) < 3 or not isinstance(told[0], int):
                        self._doubt("what it recorded could not be read")
                        continue
                    held.append((told[0], pid, told[1:]))
        return sorted(held, key=_clock)

    def _doubt(self, why: str | None) -> None:
        self.doubt = self.doubt or why


def _fact(line: str) -> list[reader.Value]:
    try:
        said: object = ast.literal_eval(line)
    except (ValueError, SyntaxError):
        return []
    return _values(said)


def _passing(path: str) -> bool:
    return any(_within(path, os.path.realpath(one)) is not None
               for one in (tempfile.gettempdir(), "/tmp"))


def _values(given: object) -> list[reader.Value]:
    held: list[object] = list(given) if isinstance(given, tuple) else []
    return [reader.as_value(one) for one in held]


def _digest(value: reader.Value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode("utf-8")).hexdigest()


def _kept_at(directory: str, check: reader.Block) -> str:
    named = hashlib.sha256(reader.as_text(check["key"]).encode("utf-8")).hexdigest()[:12]
    return os.path.join(directory, f"reuse-{named}.json")


def give_up(directory: str, check: reader.Block) -> None:
    with contextlib.suppress(FileNotFoundError):
        os.unlink(_kept_at(directory, check))


class Reuse:
    def __init__(self, resolved: reader.Config, tree: str, root: str, directory: str, head: str,
                 told: dict[str, str]) -> None:
        self.tree = os.path.realpath(tree)
        self.places = Places(tree, record_store.common_dir(root))
        self.directory = directory
        self.head = head
        self.told = told
        self.tracked = evidence._tracked(self.tree)  # noqa: SLF001 -- § 44's one listing of a tree
        self.listing = evidence._listing_digest(self.tracked)  # noqa: SLF001
        self.lists = {reader.as_text(record["check"]): reader.as_block(record[reader.WATCHES])
                      for record in resolved.mirrors() if record[reader.WATCHES] is not None}
        self.watched_by_all = resolved.selection()[reader.WATCHED_BY_ALL]
        self.digests: dict[str, str | None] = {}
        self.pythons: dict[str, tuple[str, list[str], list[str]] | None] = {}
        self.folders = tempfile.TemporaryDirectory()

    def close(self) -> None:
        self.folders.cleanup()

    def folder(self) -> str:
        return tempfile.mkdtemp(dir=self.folders.name)

    def _python(self, command: str) -> tuple[str, list[str], list[str]] | None:
        word = _python_word(command)
        if word is None:
            return None
        if word not in self.pythons:
            self.pythons[word] = self._identity(word)
        return self.pythons[word]

    def _identity(self, word: str) -> tuple[str, list[str], list[str]] | None:
        asks = f"import {reads.MODULE} as one; print(one.identity())"
        try:
            ran = subprocess.run([word, "-c", asks], cwd=self.tree, env=self.told, text=True,
                                 capture_output=True, timeout=IDENTITY_SECONDS)
            named: object = ast.literal_eval(ran.stdout if ran.returncode == 0 else "()")
            said = _values(named)
        except (OSError, ValueError, SyntaxError, subprocess.TimeoutExpired):
            return None
        if not said:
            return None
        places = [os.path.realpath(str(one)) for one in said[2:6]]
        return ran.stdout, places[:2], places[2:]

    def _path(self, check: reader.Block) -> str:
        return _kept_at(self.directory, check)

    def _entries(self, check: reader.Block) -> list[reader.Block]:
        try:
            with open(self._path(check), encoding="utf-8") as handle:
                loaded: reader.Value = json.load(handle)
        except (OSError, ValueError):
            return []
        return reader.as_blocks(loaded)

    def _state(self, name: str) -> str | None:
        if name not in self.digests:
            self.digests[name] = evidence._file_digest(  # noqa: SLF001
                os.path.join(self.tree, name))
        return self.digests[name]

    def _stated(self, check: reader.Block) -> str:
        held = [self.lists[name] for name in reader.as_texts(check["names"]) if name in self.lists]
        named = [path for path in sorted(self.tracked) if any(
            selecting._held(one[key], path)  # noqa: SLF001 -- § 2's one reading of a list
            for one in held for key in (reader.WATCHED_PATHS, reader.WATCHED_IMPORTS))]
        return _digest([[path, self._state(path)] for path in named])

    def _under(self, check: reader.Block, at: str) -> reader.Block | None:
        python = self._python(reader.as_text(check["runs"]))
        if python is None:
            return None
        return {"command": check["runs"], "folder": _within(os.path.realpath(at), self.tree),
                "platform": platform.platform(), "python": _digest(python[0]),
                "listing": self.listing, "stated": self._stated(check)}

    def standing(self, check: reader.Block, at: str) -> reader.Block | None:
        entries = self._entries(check)
        under = self._under(check, at) if entries else None
        if under is None:
            return None
        for entry in reversed(entries):
            if entry.get("under") == under and all(
                    self._state(name) == digest
                    for name, digest in reader.as_block(entry.get("files")).items()):
                return reader.as_block(entry.get("result"))
        return None

    def seen(self, check: reader.Block, folder: str, launched: int) -> Seen | str:
        command = reader.as_text(check["runs"])
        python = self._python(command)
        if python is None:
            return UNREAD if _python_word(command) else "it is no single Python command"
        return Seen(folder, self.places, launched, python[1], python[2], shlex.split(command))

    def used(self, paths: set[str]) -> list[str]:
        beneath = (_within(path, self.tree) for path in paths)
        return sorted(name for name in beneath if name is not None and name in self.tracked)

    def outside(self, check: reader.Block, seen: Seen) -> list[str]:
        held = [self.lists[name] for name in reader.as_texts(check["names"]) if name in self.lists]
        if not held:
            return []
        globs = [self.watched_by_all, *(one[key] for one in held for key in (
            reader.WATCHED_PATHS, reader.WATCHED_IMPORTS))]
        return [name for name in self.used(seen.opened | seen.ran) if not any(
            selecting._held(one, name) for one in globs)]  # noqa: SLF001

    def keep(self, check: reader.Block, at: str, seen: Seen, result: reader.Block) -> str | None:
        if seen.doubt is not None:
            return seen.doubt
        files: reader.Block = {}
        for path in sorted(seen.read):
            beneath = _within(path, self.tree)
            name = path if beneath is None else beneath
            if name in self.tracked:
                files[name] = self._state(name)
            elif path not in seen.made:
                digest = self._state(name)
                if digest is not None or beneath is not None or not _passing(path):
                    files[name] = digest
        entry: reader.Block = {
            "under": self._under(check, at), "files": files,
            "result": {"reused": self.head, **result}}
        self._write(check, [*self._entries(check), entry][-KEPT:])
        return None

    def _write(self, check: reader.Block, entries: list[reader.Block]) -> None:
        number, scratch = tempfile.mkstemp(dir=self.directory, suffix=".tmp")
        with os.fdopen(number, "w", encoding="utf-8") as out:
            json.dump(entries, out)
        os.replace(scratch, self._path(check))
