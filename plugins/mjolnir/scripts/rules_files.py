#!/usr/bin/env python3
"""Hold each rules file to its ceiling, and a split of one to losing no text.

The rule is `schema.md § 38 -> A rules file over its ceiling, and the split that brings it back`:
the two figures, the refused start, the route and what a split is held to. A rules file is one
the harness hands every session whole. This script is the rule's carrier:

    hook    a `SessionStart` payload on stdin: read each rules file of the checkout and say which
            is over the ceiling, or went unread
    check   what a merge of this tree's change would be held to: every unit of text the rules
            files held at the base is found again, and where a session is handed it or told to
            read it
    size    the reading alone, as JSON, for a person or a probe

`claim.py take` reads the size at the base's tip before it publishes a claim, and `enforce.py`
reads `landing` before a merge and before the merge ask.

⛔ **No size is written below.** Both figures are the surface's defaults or the project's own
values, read through the shared reader; the self-test reddens on a numeric literal of four digits
or more outside the suite.

⛔ **What could not be read is said as unread, never as within the ceiling**, file by file: one
file nobody could read hides no other. At a session start and at a start of an item it refuses
nothing, since no split cures it. Before a merge it refuses, as every reading there does.

Usage:
    rules_files.py hook
    rules_files.py check --root DIR --base BRANCH [--skills-root DIR] [--remote NAME]
                         [--uncommitted]
    rules_files.py size --root DIR [--skills-root DIR]
    rules_files.py --self-test
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import io
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, TYPE_CHECKING, TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parent))

import documents  # noqa: E402 -- the path is set one line up

if TYPE_CHECKING:
    from _values import Block, Value
    from config import Config

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

CITATION = ("schema § 38 → A rules file over its ceiling, and the split that brings it back")
CEILING_KEY = "documents.rules_files.ceiling"
ON_DEMAND_KEY = "documents.rules_files.on_demand"
STATED_RULES_KEY = "documents.budget.always_loaded.rules"
EVENT = "SessionStart"
SPLIT_FLAG = "--rules-split"
# The mark a claim taken for a split leaves beside the branch, in the clone's own configuration.
MARK_KEY = "mjolnir-rules-split"
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"
# What each git call is held to where a hook waits on it, and each fetch: the merge guard's own
# budget is spent on the host's answers too.
GIT_SECONDS = 10
FETCH_SECONDS = 8
# What one landing's reads share. ⛔ The merge guard's own timeout holds it beside the host's
# reads, which that guard's suite asserts: a hook killed at its limit lets the merge through.
LANDING_BUDGET = 20

ROUTE = (
    "Split it: move whole `##` or `###` sections word for word into files read on demand, each "
    "named by a line of the rules file saying when to read it. The split is an ordinary item: "
    f"find or file one for it and take it with `{SPLIT_FLAG}`"
)


# ---- One state of the code root. ----


_ENDS: list[float] = []


@contextlib.contextmanager
def _sharing(seconds: float) -> Iterator[None]:
    """Hold every git call made inside to one budget they share."""
    _ENDS.append(time.monotonic() + seconds)
    try:
        yield
    finally:
        _ENDS.pop()


def _git(root: str | Path, *args: str, timeout: float = GIT_SECONDS,
         given: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    """One git call at the root. A call past its bound is unread, never an empty answer."""
    if _ENDS:
        timeout = min(timeout, _ENDS[-1] - time.monotonic())
        if timeout <= 0:
            raise documents.Unreadable(f"the reads did not end within {LANDING_BUDGET} s")
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                              input=given, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as late:
        raise documents.Unreadable(
            f"`git {args[0]}` did not answer within {timeout:.0f} s") from late
    except OSError as missing:
        raise documents.Unreadable(f"git could not be run: {missing}") from missing


def _said(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace").strip()


class Tree:
    """The files of a code root and their text: on disk, or at a revision.

    ⛔ A listing git could not give raises rather than reading as a tree tracking nothing.
    """

    def __init__(self, root: str | Path, revision: str | None = None, *,
                 untracked: bool = False) -> None:
        self.root, self.revision = str(root), revision
        self.modes: dict[str, str] = {}
        self._text: dict[str, str | Exception] = {}
        self._units: dict[str, Counter[Unit]] = {}
        listing = (["ls-tree", "-r", "-z", revision] if revision is not None
                   else ["ls-files", "-s", "-z"])
        self._list(listing)
        if untracked and revision is None:
            self._list(["ls-files", "--others", "--exclude-standard", "-z"])

    def _list(self, args: list[str]) -> None:
        listed = _git(self.root, *args)
        if listed.returncode != 0:
            at = f" at {self.revision}" if self.revision else ""
            raise documents.Unreadable(
                f"the files of {self.root}{at} could not be listed: {_said(listed.stderr)}")
        for entry in listed.stdout.decode("utf-8", errors="surrogateescape").split("\0"):
            facts, tab, path = entry.partition("\t")
            if tab:
                self.modes[path] = facts.split(" ")[0]
            elif entry:
                self.modes[entry] = ""

    @property
    def paths(self) -> list[str]:
        return sorted(self.modes)

    def _raw(self, path: str) -> bytes:
        if self.revision is None:
            return Path(self.root, path).read_bytes()
        shown = _git(self.root, "cat-file", "blob", f"{self.revision}:./{path}")
        if shown.returncode != 0:
            raise OSError(_said(shown.stderr))
        return shown.stdout

    def fill(self, paths: Iterable[str]) -> None:
        """Read many files of a revision through one process, so a repository's size is no cost
        in processes. What this leaves unread is read, or found unreadable, one by one."""
        wanted = [path for path in paths if path not in self._text and "\n" not in path
                  and self.modes.get(path) in ("100644", "100755")]
        if self.revision is None or not wanted:
            return
        asked = "".join(f"{self.revision}:./{path}\n" for path in wanted)
        answer = _git(self.root, "cat-file", "--batch",
                      given=asked.encode("utf-8", errors="surrogateescape")).stdout
        at = 0
        for path in wanted:
            end = answer.find(b"\n", at)
            facts = answer[at:end].split(b" ") if end >= 0 else []
            if len(facts) != 3 or facts[1] != b"blob":  # noqa: PLR2004 -- name, type and size
                return
            size = int(facts[2])
            raw = answer[end + 1:end + 1 + size]
            at = end + 1 + size + 1
            try:
                self._text[path] = raw.decode("utf-8").replace("\r\n", "\n")
            except UnicodeDecodeError as error:
                self._text[path] = error

    def real(self, path: str) -> str:
        """The file a tracked symlink names, one step, or the path itself."""
        if self.modes.get(path) != "120000":
            return path
        try:
            target = (os.readlink(os.path.join(self.root, path)) if self.revision is None
                      else self._raw(path).decode("utf-8"))
        except (OSError, UnicodeDecodeError):
            return path
        return posixpath.normpath(posixpath.join(posixpath.dirname(path), target))

    def read(self, path: str) -> str | Exception:
        """A file's text, or what stopped it being read. Line endings are read as one form."""
        if path not in self._text:
            named = self.real(path)
            try:
                if named not in self.modes:
                    raise FileNotFoundError(f"{named} is not in the index")
                self._text[path] = self._raw(named).decode("utf-8").replace("\r\n", "\n")
            except (OSError, UnicodeDecodeError, documents.Unreadable) as error:
                self._text[path] = error
        return self._text[path]


class _Counted(documents.Subject):
    """The subject `documents._rule` counts over, its text read off one tree."""

    def __init__(self, tree: Tree) -> None:
        super().__init__(tree.root, {}, tree.modes, {})
        self.tree = tree

    def read_target(self, path: str) -> str | Exception:
        return self.tree.read(path)


# ---- The size of each rules file. ----


@dataclass(frozen=True)
class Settings:
    """The two figures and the globs, and whether the ceiling was stated or defaulted."""

    ceiling: int
    on_demand: int
    defaulted: bool
    globs: tuple[str, ...]


@dataclass(frozen=True)
class Size:
    """One rules file: its characters with its imports, or why it went unread."""

    path: str
    characters: int | None
    counted: tuple[str, ...] = ()
    why: str = ""

    def over(self, limit: int) -> bool:
        return self.characters is not None and self.characters > limit


def settings_of(config: Config) -> Settings:
    """What the project is held to. ⛔ The harness's set and the stated one together: a stated
    list leaving `CLAUDE.md` out does not stop the harness loading it."""
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    def figure(key: str) -> int:
        value = config.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            raise reader.ConfigError(key, f"is {value!r}, not a size in characters ({CITATION})")
        return value

    stated = reader.as_texts(config.get(STATED_RULES_KEY))
    proposed = reader.as_texts(documents.PROPOSED_ALWAYS_LOADED["rules"])
    return Settings(figure(CEILING_KEY), figure(ON_DEMAND_KEY),
                    CEILING_KEY in config.defaulted, tuple(sorted({*proposed, *stated})))


def _whole(tree: Tree, path: str) -> tuple[int, tuple[str, ...]]:
    """A file's characters with every file its imports reach, and those files, itself first."""
    # ⛔ A fresh `seen` for each file: a file two rules files import is carried by both.
    size, counted = documents._rule(_Counted(tree), path, [])
    return size, tuple(counted)


def is_rules_file(tree: Tree, path: str, globs: Iterable[str]) -> bool:
    """Whether the harness loads this file whole into every session."""
    # ⛔ The globs first: at a revision each read is a process, and most files are no rules file.
    if not documents.governed(path, globs):
        return False
    text = tree.read(path)
    return not (isinstance(text, str) and documents._on_a_match(text))


def measure(tree: Tree, globs: Iterable[str]) -> list[Size]:
    """Each rules file of the tree with its size. One that cannot be read hides no other."""
    held = tuple(globs)
    found: list[Size] = []
    for path in tree.paths:
        if not is_rules_file(tree, path, held):
            continue
        text = tree.read(path)
        if isinstance(text, Exception):
            found.append(Size(path, None, why=str(text)))
            continue
        try:
            characters, counted = _whole(tree, path)
        except documents.Unreadable as unread:
            found.append(Size(path, None, why=str(unread)))
            continue
        found.append(Size(path, characters, counted))
    return found


def _by_size(unit: tuple[str, int]) -> int:
    return -unit[1]


def to_move(tree: Tree, size: Size, limit: int) -> list[str]:
    """The fewest `##` sections, largest first, whose move covers the excess."""
    if size.characters is None:
        return []
    sections: list[tuple[str, int]] = []
    for path in size.counted:
        text = tree.read(path)
        for anchor, characters in documents._sections(text if isinstance(text, str) else ""):
            sections.append((f"{path}#{anchor}", characters))
    named: list[str] = []
    covered = 0
    for anchor, characters in sorted(sections, key=_by_size):
        if covered >= size.characters - limit:
            break
        named.append(f"`{anchor}` ({characters})")
        covered += characters
    return named


def _origin(settings: Settings) -> str:
    return f"`{CEILING_KEY}`, {'defaulted' if settings.defaulted else 'stated'}"


def over_line(size: Size, settings: Settings) -> str:
    """A file over the ceiling, in one sentence: its name, its size and the ceiling."""
    imports = f", with {', '.join(size.counted[1:])}" if len(size.counted) > 1 else ""
    return (f"`{size.path}` holds {size.characters} characters{imports}, over the ceiling of "
            f"{settings.ceiling} for one rules file ({_origin(settings)})")


def unread_line(size: Size) -> str:
    return (f"`{size.path}` went unread ({size.why}), so whether it is within its ceiling is "
            "unknown")


# ---- The session start. ----


def _outside(root: str, tree: Tree, settings: Settings) -> list[str]:
    """Each rules file over the ceiling, or unread, that no change to this repository can split:
    one the index does not hold, and one in a directory above the root."""
    said: list[str] = []
    found = [(str(entry.get("file")), entry.get("tokens"), entry.get("unread"))
             for entry in documents._parent_rules(root, 1, tree.paths)]
    # ⛔ Ignored files too, which the harness loads like any other.
    listed = _git(root, "ls-files", "--others", "-z", "--",
                  *(f":(glob){one}" for one in settings.globs))
    if listed.returncode != 0:
        raise documents.Unreadable(f"the untracked rules files could not be listed: "
                                   f"{_said(listed.stderr)}")
    named = {path for path, _size, _why in found}
    for one in listed.stdout.decode("utf-8", errors="surrogateescape").split("\0"):
        at = os.path.join(os.path.abspath(root), one)
        if not one or at in named:
            continue
        try:
            text = Path(at).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            found.append((at, None, str(error)))
            continue
        if not documents._on_a_match(text):
            found.append((at, len(text), None))
    for path, characters, unread in found:
        if characters is None:
            said.append(f"`{path}` went unread ({unread}); it is outside the index, "
                        "so it stops no start.")
        elif isinstance(characters, int) and characters > settings.ceiling:
            said.append(f"`{path}` holds {characters} characters, over the ceiling of "
                        f"{settings.ceiling} ({_origin(settings)}); it is outside the index, so "
                        "it stops no start.")
    return said


def opening_lines(root: str, settings: Settings) -> tuple[list[str], list[str]]:
    """What a session opening on this root is told, and what the person is told."""
    tree = Tree(root)
    session: list[str] = []
    person: list[str] = []
    for size in measure(tree, settings.globs):
        if size.characters is None:
            session.append(f"{unread_line(size)}.")
            person.append(f"{unread_line(size)}.")
        elif size.over(settings.ceiling):
            named = ", ".join(to_move(tree, size, settings.ceiling)) or "none"
            session.append(
                f"⛔ {over_line(size, settings)}. Every request of every session carries it, and "
                f"the next start of an item is refused until it is split. {ROUTE}. The fewest "
                f"sections that bring it back: {named}.")
            person.append(f"{over_line(size, settings)}. The next start of an item is refused "
                          "until it is split into files read on demand.")
        elif settings.defaulted and size.over(settings.on_demand):
            line = (f"`{size.path}` holds {size.characters} characters, within the default "
                    f"ceiling of {settings.ceiling}. A harness names a lower limit for a model "
                    f"with a smaller context window, so state `{CEILING_KEY}` where this "
                    "project's sessions run on one.")
            session.append(line)
            person.append(line)
    outside = _outside(root, tree, settings)
    return [*session, *outside], [*person, *outside]


def opening_answer(payload: Block) -> Block:
    """The answer for one `SessionStart` payload, empty where nothing is to be said."""
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    if payload.get("hook_event_name") != EVENT:
        return {}
    cwd = payload.get("cwd")
    config, stop = reader.read_or_why(reader.hook_root(cwd if isinstance(cwd, str) else None))
    if config is None:
        if not stop:
            return {}
        return reader.inert_report(str(payload.get("session_id") or ""),
                                   f" {reader.REFUSAL_PREFACE} {stop}")
    session: list[str] = []
    person: list[str] = []
    for root in sorted({view.code_root for view in config.views.values()}):
        try:
            to_session, to_person = opening_lines(root, settings_of(config))
        except (documents.Unreadable, reader.ConfigError) as unread:
            line = f"The rules files of {root} went unread: {unread}."
            to_session, to_person = [line], [line]
        session.extend(to_session)
        person.extend(to_person)
    if not session:
        return {}
    return {
        "hookSpecificOutput": {
            "hookEventName": EVENT,
            "additionalContext": "The rules files every session is handed whole "
                                 f"({CITATION}):\n" + "\n".join(f"- {one}" for one in session)},
        "systemMessage": "\n".join(person),
    }


def hook(stream: IO[str], out: IO[str] | None = None) -> int:
    """Answer one payload. ⛔ Fails open with the reason said: a session is never stopped here."""
    try:
        import config as reader  # noqa: PLC0415

        payload: object = json.load(stream)
        answered = opening_answer(reader.as_block(reader.as_value(payload)))
    except Exception as error:  # noqa: BLE001 -- a session must not be interrupted by this
        answered = {"systemMessage": "The rules files went unread at this session's start "
                                     f"({type(error).__name__}: {error}). ({CITATION})"}
    if answered:
        print(json.dumps(answered), file=out if out is not None else sys.stdout)
    return 0


# ---- The start of an item. ----


def start_reading(config: Config, root: str | Path, revision: str,
                  splitting: bool) -> tuple[str, list[str]]:
    """`(why the start is refused, or nothing; the lines its success output carries)`.

    ⛔ An unread file refuses nothing, since no split would cure it and a refusal would have no way
    out. A start taking the split is refused where nothing is over, so the flag cannot be left on.
    """
    settings = settings_of(config)
    try:
        tree = Tree(root, revision)
        sizes = measure(tree, settings.globs)
    except documents.Unreadable as unread:
        if splitting:
            return (f"refused: `{SPLIT_FLAG}` takes the item that splits a rules file, and the "
                    f"rules files went unread: {unread} ({CITATION})."), []
        return "", [f"rules files: unread: {unread} ({CITATION})."]
    lines = [f"rules files: {unread_line(size)} ({CITATION})." for size in sizes
             if size.characters is None]
    over = [size for size in sizes if size.over(settings.ceiling)]
    if splitting:
        if not over:
            read = f" {' '.join(lines)}" if lines else ""
            return (f"refused: `{SPLIT_FLAG}` takes the item that splits a rules file, and none "
                    f"is over the ceiling of {settings.ceiling} ({_origin(settings)}).{read} Take "
                    f"the item without the flag ({CITATION})."), []
        return "", [*lines, *(f"rules files: this claim splits a file: {over_line(size, settings)}."
                              for size in over)]
    if not over:
        return "", lines
    said = " ".join(
        f"{over_line(size, settings)}. The fewest sections that bring it back: "
        f"{', '.join(to_move(tree, size, settings.ceiling)) or 'none, it carries no `##`'}."
        for size in over)
    return (f"refused before any claim: {said} {ROUTE}. No other item is started until it has "
            f"landed, so do not go on to the next candidate ({CITATION})."), lines


# ---- The text, unit by unit. ----


@dataclass(frozen=True)
class Unit:
    """One piece of text a split may move and may not change."""

    kind: str
    text: str
    within: str = ""

    def shown(self) -> str:
        said = f"{self.kind}: {self.text}"
        return f"{said}\n      (under the table header {self.within})" if self.within else said


@dataclass
class Place:
    """The section each unit first stood in, for the report."""

    counts: Counter[Unit] = field(default_factory=Counter)
    section: dict[Unit, str] = field(default_factory=dict)


ITEM = re.compile(r"^\s*(?:[-+*]|\d{1,9}[.)])(?:\s+|$)")
QUOTE = re.compile(r"^\s{0,3}(?:>\s?)+")
THEMATIC = re.compile(r"^ {0,3}([-*_])[ \t]*(?:\1[ \t]*){2,}$")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
PIPE = re.compile(r"(?<!\\)\|")
LINKED = re.compile(documents.CODE_SPAN.pattern + "|" + documents.INLINE_LINK.pattern)
IMPORTED = re.compile(documents.CODE_SPAN.pattern + "|" + documents.IMPORT.pattern)
AN_IMPORT = re.compile(r"^\s*(?:[-+*]\s+)?@\S+\s*$")


COMMENTED = re.compile(documents.CODE_SPAN.pattern + r"|(?P<comment><!--.*?-->)", re.S)
# How far a line is indented past what holds it for a renderer to show it as code.
CODE_INDENT = 4


def _uncommented(text: str) -> tuple[str, list[str]]:
    """The text with each HTML comment outside code blanked, and those comments.

    ⛔ The harness strips a comment before a session is handed the file, so a line naming a
    document inside one tells nobody, and a rule put inside one is lost.
    """
    inside, _open = documents.fences(text)
    said: list[str] = []

    def blanked(match: re.Match[str]) -> str:
        whole = documents._group(match, 0)
        if _span(match, "comment") is None or text.count("\n", 0, match.start()) + 1 in inside:
            return whole
        said.append(whole)
        return re.sub(r"[^\n]", " ", whole)

    return COMMENTED.sub(blanked, text), said


def _span(match: re.Match[str], group: str) -> str | None:
    caught: str | None = match.group(group)
    return caught


def _cells(line: str) -> tuple[str, ...]:
    row = line.strip()
    row = row[1:] if row.startswith("|") else row
    row = row[:-1] if row.endswith("|") and not row.endswith("\\|") else row
    split: list[str] = PIPE.split(row)
    return tuple(documents.flat(cell) for cell in split)


def _row(cells: tuple[str, ...]) -> str:
    return "| " + " | ".join(cells) + " |"


class Reading:
    """One file's units, its relative links compared by what they reach.

    `moved` is every file a heading of a rules file may stand in, so a link to a section that
    moved compares equal to one naming the section where it now is. No other change to a link's
    target is read as the same text.
    """

    def __init__(self, tree: Tree, path: str, text: str, moved: frozenset[str]) -> None:
        self.tree, self.path, self.text, self.moved = tree, path, text, moved
        self.place = Place()
        self._section = "(before the first heading)"
        self._read()

    def _add(self, kind: str, text: str, within: str = "") -> None:
        if not text:
            return
        unit = Unit(kind, text, within)
        self.place.counts[unit] += 1
        self.place.section.setdefault(unit, self._section)

    def _target(self, target: str) -> str:
        """A link's target as the file and heading it reaches, whatever directory names it."""
        if documents.ABSOLUTE.match(target) or target.startswith("//"):
            return target
        named, mark, fragment = target.partition("#")
        reached = self.path
        if named.startswith("/"):
            reached = posixpath.normpath(named.lstrip("/"))
        elif named:
            reached = posixpath.normpath(posixpath.join(posixpath.dirname(self.path), named))
        if not mark:
            return reached
        if reached in self.moved:
            titled = self._title(reached, fragment)
            if titled is not None:
                return f"#{titled}"
        return f"{reached}#{fragment}"

    def _title(self, path: str, fragment: str) -> str | None:
        """The heading a fragment names, without the suffix a repeat of it carries in one file."""
        text = self.tree.read(path)
        if not isinstance(text, str):
            return None
        lines = text.splitlines()
        for start, _level, anchor in documents.headings(text):
            if anchor == fragment.lower():
                found = documents.HEADING.match(lines[start])
                return documents.slug(documents._group(found, 2) if found else lines[start])
        # An anchor written by hand moves with its text as a heading does.
        return f"an anchor {fragment}" if fragment in documents.anchors(text) else None

    def _normal(self, text: str) -> str:
        """The text with each link target and each import written as what it reaches."""

        def linked(match: re.Match[str]) -> str:
            whole = documents._group(match, 0)
            for name in ("angled", "bare"):
                target = _span(match, name)
                if target is not None:
                    return whole.replace(target, self._target(target), 1)
            return whole

        def imported(match: re.Match[str]) -> str:
            whole = documents._group(match, 0)
            named = _span_at(match, 1)
            if named is None:
                return whole
            path = posixpath.normpath(
                posixpath.join(posixpath.dirname(self.path), named.rstrip(".")))
            # ⛔ Only a file the tree holds: `@name` is also how a person or a package is written,
            # and that text is compared as it stands.
            return whole[1:].replace(named.rstrip("."), path, 1) if path in self.tree.modes \
                else whole

        return IMPORTED.sub(imported, LINKED.sub(linked, text))

    def _prose(self, lines: list[str]) -> None:
        text = documents.flat(" ".join(lines))
        if text:
            sentences: list[str] = SENTENCE_END.split(self._normal(text))
            for sentence in sentences:
                self._add("sentence", sentence)

    def _table(self, rows: list[str]) -> None:
        header = ""
        body = [self._normal(_row(_cells(row))) for row in rows]
        if len(rows) > 1 and documents.DELIMITER.match(rows[1]):
            header = body[0]
            self._add("table header", header)
            body = body[2:]
        for row in body:
            self._add("table row", row, header)

    def _block(self, kind: str, lines: list[str], opening: str = "", closing: str = "") -> None:
        """Code, line by line exactly, a common indentation removed."""
        indents = [len(line) - len(line.lstrip()) for line in lines if line.strip()]
        cut = min(indents, default=0)
        self._add(kind, "\n".join([*([opening] if opening else []),
                                   *(line[cut:].rstrip("\n") for line in lines),
                                   *([closing] if closing else [])]))

    def _fence(self, info: str, lines: list[str]) -> None:
        self._block("fenced block", lines, f"```{info.strip()}", "```")

    def _read(self) -> None:  # noqa: PLR0912, PLR0915 -- one arm per block a document is made of
        front, body = documents.split_front(self.text)
        for line in front.splitlines():
            if line.strip() and line.strip() != "---":
                self._add("frontmatter line", documents.flat(line))
        body, comments = _uncommented(body)
        for comment in comments:
            self._add("HTML comment", documents.flat(comment))
        lines = body.splitlines()
        inside, _open = documents.fences(body)
        titles = {start: level for start, level, _anchor in documents.headings(body)}
        prose: list[str] = []
        item: list[str] = []
        table: list[str] = []

        def flush() -> None:
            if item:
                self._add("list item", self._normal(documents.flat(" ".join(item))))
            if table:
                self._table(table)
            self._prose(prose)
            for held in (item, table, prose):
                held.clear()

        at = 0
        # Where the text of the list item that is open starts; 0 outside a list.
        within = 0
        while at < len(lines):
            line = lines[at]
            indent = len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip())
            if line.strip() and not (item or table or prose):
                within = min(within, indent)
                if indent >= within + CODE_INDENT:
                    end = at
                    while end < len(lines) and (not lines[end].strip() or len(
                            lines[end].expandtabs(4)) - len(lines[end].expandtabs(4).lstrip())
                            >= within + CODE_INDENT):
                        end += 1
                    shown = "\n".join(lines[at:end]).rstrip().expandtabs(4).splitlines()
                    self._block("indented block", shown)
                    at = end
                    continue
            opened = documents.FENCE.match(line)
            if opened and at + 1 not in inside:
                flush()
                end = at + 1
                while end < len(lines) and end + 1 in inside:
                    end += 1
                self._fence(documents._group(opened, "info"), lines[at + 1:end])
                at = end + 1
                continue
            if at in titles:
                flush()
                found = documents.HEADING.match(line)
                title = documents.flat(documents._group(found, 2) if found else line)
                self._section = title
                self._add("heading", self._normal(title))
                at += 1 if found else 2
                continue
            definition = documents.DEFINITION.match(line)
            if not line.strip() or THEMATIC.match(line):
                flush()
            elif line.lstrip().startswith("|"):
                if not table:
                    flush()
                table.append(line)
            elif definition:
                flush()
                for name in ("angled", "bare"):
                    target = _span(definition, name)
                    if target is not None:
                        self._add("link definition", documents.flat(
                            line.replace(target, self._target(target), 1)))
                        break
            elif AN_IMPORT.match(line) and documents._imports(self.path, line) \
                    and documents._imports(self.path, line)[0] in self.tree.modes:
                # ⛔ No unit of its own: the file it named is compared whole, so a file the split
                # stops importing has to be reached another way or every unit of it is missing.
                flush()
            elif ITEM.match(line):
                flush()
                marked = ITEM.match(line.expandtabs(4))
                within = marked.end() if marked else 0
                item.append(ITEM.sub("", line, count=1))
            elif item:
                item.append(line)
            else:
                if table:
                    flush()
                prose.append(QUOTE.sub("", line))
            at += 1
        flush()


def _span_at(match: re.Match[str], group: int) -> str | None:
    caught: str | None = match.group(group)
    return caught


def read_units(tree: Tree, path: str, moved: frozenset[str]) -> Place:
    """The units of one file. An unreadable one raises: a comparison over it answers nothing."""
    text = tree.read(path)
    if isinstance(text, Exception):
        raise documents.Unreadable(f"{path} could not be read: {text}")
    return Reading(tree, tree.real(path), text, moved).place


# ---- What a session is handed, and where a moved unit may stand. ----


def loaded_whole(tree: Tree, globs: Iterable[str]) -> dict[str, str]:
    """Every file every session is handed whole, by its real path: `rules` or `import`."""
    held = tuple(globs)
    rules = [path for path in tree.paths if is_rules_file(tree, path, held)]
    found: dict[str, str] = {}
    for path in rules:
        found[tree.real(path)] = "rules"
    for path in rules:
        try:
            imported = _whole(tree, path)[1][1:]
        except documents.Unreadable:
            # ⛔ Still a rules file, its imports unknown. `measure` says it is unread, and a
            # comparison that needs its text raises there: a change over other files goes on.
            continue
        for one in imported:
            found.setdefault(tree.real(one), "import")
    return found


def _globs_of(tree: Tree, path: str) -> list[str]:
    """A path-scoped rule's `paths`, each brace alternation written out."""
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    text = tree.read(path)
    front = documents.split_front(text)[0] if isinstance(text, str) else ""
    inner = "\n".join(line for line in front.splitlines() if line.strip() != "---")
    try:
        stated = reader.as_block(reader._load_yaml(inner, path)).get("paths")
    except reader.ConfigError:
        return []
    named = reader.as_texts(stated)
    if isinstance(stated, str):
        apart: list[str] = re.split(r",(?![^{]*\})\s*", stated)
        named = apart
    return [one for glob in named for one in _braces(glob.strip()) if one]


def _braces(glob: str) -> list[str]:
    found = re.search(r"\{([^{}]*)\}", glob)
    if found is None:
        return [glob]
    before, after = glob[:found.start()], glob[found.end():]
    return [one for part in documents._group(found, 1).split(",")
            for one in _braces(f"{before}{part.strip()}{after}")]


def scoped_rule(tree: Tree, path: str) -> bool:
    text = tree.read(path)
    return (path.startswith(".claude/rules/") and isinstance(text, str)
            and documents._on_a_match(text))


def nested_rules(path: str) -> bool:
    """A `CLAUDE.md` below the root, which the harness loads once a file beside it is read."""
    return posixpath.basename(path) == "CLAUDE.md" and path not in ("CLAUDE.md",
                                                                    ".claude/CLAUDE.md")


def naming_lines(tree: Tree, path: str, whole: Iterable[str]) -> list[str]:
    """Each line of a file every session is handed whole that names this document."""
    said: list[str] = []
    for source in sorted(whole):
        text = tree.read(source)
        shown = _uncommented(text)[0] if isinstance(text, str) else ""
        for number, line in enumerate(shown.splitlines(), 1):
            reached = {posixpath.normpath(posixpath.join(posixpath.dirname(source),
                                                         target.partition("#")[0]))
                       for _line, target in documents.links(line)}
            if path in reached or documents.mentioned(line, path):
                said.append(f"{source}:{number}: {line.strip()}")
    return said


def unreached(tree: Tree, path: str, whole: dict[str, str], globs: Iterable[str]) -> str:
    """Why no session is handed this file or told to read it, or nothing where one is."""
    if whole.get(path) == "import":
        return "it is reached by an `@` import, which every session still carries whole"
    if whole.get(path) == "rules" or (documents.governed(path, globs)
                                      and not scoped_rule(tree, path)):
        return "it is a rules file with no `paths`, which every session still carries whole"
    if scoped_rule(tree, path):
        named = _globs_of(tree, path)
        if any(documents.governed(other, named) for other in tree.modes if other != path):
            return ""
        return f"its `paths` ({', '.join(named) or 'none read'}) match no tracked file"
    if nested_rules(path):
        beside = posixpath.dirname(path) + "/"
        if any(other.startswith(beside) and other != path for other in tree.modes):
            return ""
        return "its directory holds no other tracked file, so no read there loads it"
    if naming_lines(tree, path, whole):
        return ""
    sources = ", ".join(sorted(one for one, how in whole.items() if how == "rules"))
    return f"no line of {sources or 'a rules file'} names it"


# ---- The split, held. ----


@dataclass
class Verdict:
    """What a change over the rules files is held to, and what is left to its reviewer."""

    held: list[str] = field(default_factory=list)
    naming: list[str] = field(default_factory=list)
    compared: list[str] = field(default_factory=list)


def compare(base: Tree, head: Tree, settings: Settings, *,
            cut_from: Tree | None = None) -> Verdict:
    """Hold every unit the base's rules files carried to standing in the head, where it is read.

    ⛔ Against the base's tip and not the commit the change was cut from, since text the base
    gained in between would otherwise be dropped unseen. Text the change adds never fails.
    ⛔ Counted: a unit that stood twice and stands once is missing once.
    """
    verdict = Verdict()
    was, now = loaded_whole(base, settings.globs), loaded_whole(head, settings.globs)
    changed = _changed(base, head)
    compared = [path for path in sorted(was) if path not in now or path in changed]
    verdict.compared = compared
    if not compared:
        return verdict
    candidates = sorted({*(path for path in compared if path in head.modes),
                         *(head.real(path) for path in changed if path in head.modes)})
    head.fill(candidates)
    base.fill(changed)
    moved = frozenset({*was, *now, *candidates})

    needed: Counter[Unit] = Counter()
    sections: dict[Unit, str] = {}
    for path in compared:
        place = read_units(base, path, moved)
        needed.update(place.counts)
        for unit, section in place.section.items():
            sections.setdefault(unit, f"{path}, under \"{section}\"")

    # ⛔ What the other documents of the change gave up: text one of them held, renamed or moved
    # to another, is no copy of what a rules file lost.
    given_up: Counter[Unit] = Counter()
    for path in changed:
        if path in compared or path in was or not isinstance(base.read(path), str):
            continue
        kept = (read_units(head, path, moved).counts
                if isinstance(head.read(path), str) else Counter[Unit]())
        given_up.update(read_units(base, path, moved).counts - kept)

    found: Counter[Unit] = Counter()
    elsewhere: dict[Unit, list[str]] = {}
    for path in candidates:
        if isinstance(head.read(path), Exception):
            if path in compared:
                raise documents.Unreadable(f"{path} could not be read: {head.read(path)}")
            continue
        gained = read_units(head, path, moved).counts
        if path not in compared and path in base.modes and isinstance(base.read(path), str):
            # ⛔ Only what the change put there: text a document already held is no moved copy.
            gained = gained - read_units(base, path, moved).counts
        if path not in compared:
            held_before = gained & given_up
            gained, given_up = gained - held_before, given_up - held_before
        in_place = path in compared and path in now and (now[path] == "rules"
                                                         or was[path] == "import")
        why = "" if in_place else unreached(head, path, now, settings.globs)
        if not why:
            found.update(gained)
        carries = sum((gained & needed).values())
        if not carries and path not in compared:
            continue
        for unit in gained if why else ():
            elsewhere.setdefault(unit, []).append(f"{path}: {why}")
        if not in_place and not why and (scoped_rule(head, path) or nested_rules(path)):
            size = len(str(head.read(path)))
            if size > settings.on_demand:
                verdict.held.append(
                    f"`{path}` holds {size} characters, over the {settings.on_demand} a file "
                    f"loaded on demand holds (`{ON_DEMAND_KEY}`): the harness cuts it there, so "
                    "the session gets its start alone.")
        elif not in_place and not why:
            verdict.naming.extend(line for line in naming_lines(head, path, now)
                                  if line not in verdict.naming)

    gained_since: Counter[Unit] = Counter()
    if cut_from is not None:
        for path in compared:
            if isinstance(cut_from.read(path), str):
                gained_since.update(read_units(cut_from, path, moved).counts)
    for unit, count in needed.items():
        short = count - found[unit]
        if short < 1:
            continue
        counts = f" ({count} times before, {found[unit]} now)" if count > 1 else ""
        line = f"missing{counts}, from {sections[unit]}:\n    {unit.shown()}"
        if unit in elsewhere:
            line += "\n    It stands in " + "; in ".join(elsewhere[unit]) + "."
        elif cut_from is not None and gained_since[unit] < count:
            line += ("\n    The base gained it after this change was cut: merge the base in, and "
                     "move the new text too.")
        verdict.held.append(line)
    return verdict


def _changed(base: Tree, head: Tree) -> list[str]:
    """The paths two states differ in, relative to the root, the untracked ones included where
    the later one is the disk."""
    revisions = [str(base.revision), *([head.revision] if head.revision is not None else [])]
    listed = _git(head.root, "diff", "--name-only", "--no-renames", "--relative", "-z",
                  *revisions)
    if listed.returncode != 0:
        raise documents.Unreadable(f"the change could not be read: {_said(listed.stderr)}")
    named = [path for path in
             listed.stdout.decode("utf-8", errors="surrogateescape").split("\0") if path]
    fresh = [path for path in head.paths if path not in base.modes] if head.revision is None else []
    return sorted({*named, *fresh})


def held_reasons(base: Tree, head: Tree, settings: Settings, marked: bool,
                 cut_from: Tree | None = None) -> Verdict:
    """Why a change does not land over its rules files; empty where it is no split, or passes.

    ⛔ The content decides first: any change that takes a rules file from over the ceiling to
    within it is a split, however it was claimed. The claim's mark decides second: a change taken
    as the split also ends with no rules file over.
    """
    was = {size.path: size for size in measure(base, settings.globs)}
    now = {size.path: size for size in measure(head, settings.globs)}
    unread = [size for size in now.values() if size.characters is None]
    if unread and (marked or any(size.over(settings.ceiling) for size in was.values())):
        raise documents.Unreadable("; ".join(unread_line(size) for size in unread))
    # ⛔ Over where the change was cut, too: a file the base took over the ceiling since is
    # brought back by nothing this change did, and the merge keeps what the base gained.
    then = was if cut_from is None else {
        size.path: size for size in measure(cut_from, settings.globs)}
    shrunk = [path for path, size in was.items() if size.over(settings.ceiling)
              and path in then and (then[path].characters is None
                                    or then[path].over(settings.ceiling))
              and not (path in now and now[path].over(settings.ceiling))]
    if not shrunk and not marked:
        return Verdict()
    verdict = compare(base, head, settings, cut_from=cut_from)
    if marked:
        verdict.held.extend(
            f"{over_line(size, settings)}, and this change was claimed as the split "
            f"(`{SPLIT_FLAG}`), which ends with no rules file over."
            for size in now.values() if size.over(settings.ceiling))
    return verdict


# ---- The landing. ----


def marked_at(root: str | Path, remote: str, head: str) -> bool:
    """Whether a branch of this clone standing at `head` was claimed as the split."""
    listed = _git(root, "config", "--get-regexp", rf"^branch\..*\.{MARK_KEY}$")
    for line in _said(listed.stdout).splitlines():
        key = line.split(" ")[0]
        branch = key[len("branch."):-len(f".{MARK_KEY}")]
        for ref in (f"refs/heads/{branch}", f"refs/remotes/{remote}/{branch}"):
            at = _git(root, "rev-parse", "--verify", "--quiet", ref)
            if at.returncode == 0 and _said(at.stdout) == head:
                return True
    return False


def _commit(root: str | Path, ref: str) -> str | None:
    at = _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return _said(at.stdout) if at.returncode == 0 else None


def _merge_base(root: str | Path, one: str, other: str) -> str | None:
    found = _git(root, "merge-base", one, other)
    return _said(found.stdout) or None if found.returncode == 0 else None


def fetch(root: str | Path, remote: str, what: str) -> None:
    """One bounded fetch, named so a suite counts it. A refused one is unread."""
    fetched = _git(root, "fetch", "--quiet", "--no-tags", remote, what, timeout=FETCH_SECONDS)
    if fetched.returncode != 0:
        raise documents.Unreadable(
            f"`{what}` could not be fetched from `{remote}`: {_said(fetched.stderr)}")


def _touches_none(root: str | Path, base: str, head: str, settings: Settings) -> bool:
    """Whether a change edits no file the base hands every session whole, and adds no rules file."""
    before, after = Tree(root, base), Tree(root, head)
    whole = loaded_whole(before, settings.globs)
    changed = _changed(before, after)
    links = {path for path, mode in before.modes.items() if mode == "120000"}
    return not any(path in whole
                   or path in after.modes and is_rules_file(after, path, settings.globs)
                   or path in links and before.real(path) in whole for path in changed)


def landing(root: str | Path, base: str, head: str, settings: Settings, *,
            remote: str = "origin", fetcher: Callable[[str | Path, str, str], None] = fetch,
            ) -> Verdict:
    """What a merge of `head` into `base` is held to. Raises `Unreadable` where it is unknown.

    ⛔ An ordinary change is asked nothing and reaches no network: the first reading is the
    clone's own, and a change that touches no rules file, on a branch taken as no split, ends
    there. Past it the base is fetched, so what is compared is the base as it stands now.
    """
    tracking = f"refs/remotes/{remote}/{base}"
    has_remote = _git(root, "remote", "get-url", remote).returncode == 0
    marked = marked_at(root, remote, head)
    local = _commit(root, tracking if has_remote else f"refs/heads/{base}")
    here = _commit(root, head)
    if not marked and local and here:
        cut = _merge_base(root, local, here)
        if cut and _touches_none(root, cut, here, settings):
            return Verdict()
    if has_remote:
        fetcher(root, remote, f"+refs/heads/{base}:{tracking}")
        if here is None:
            fetcher(root, remote, head)
    tip = _commit(root, tracking if has_remote else f"refs/heads/{base}")
    here = _commit(root, head)
    if tip is None or here is None:
        raise documents.Unreadable(f"`{base if tip is None else head}` names no commit here")
    cut = _merge_base(root, tip, here)
    if cut is None:
        raise documents.Unreadable(f"no merge base between `{base}` and {head} could be found")
    if not marked and _touches_none(root, cut, here, settings):
        return Verdict()
    return held_reasons(Tree(root, tip), Tree(root, here), settings, marked, Tree(root, cut))


def landing_reason(root: str | Path, base: str, head: str, config: Config) -> list[str]:
    """`landing` as the merge guard reads it: each reason, cited."""
    with _sharing(LANDING_BUDGET):
        verdict = landing(root, base, head, settings_of(config))
    if not verdict.held:
        return []
    said = "\n".join(f"- {one}" for one in verdict.held)
    return [f"This change takes a rules file back within its ceiling, and what the file held is "
            f"not all carried over ({CITATION}). ⛔ Text moves word for word, and stands where a "
            f"session is handed it or told to read it:\n{said}\n"
            f"Read the same by hand: python3 {Path(__file__).resolve()} check --root <the item's "
            f"tree> --base {base}"]


# ---- The check a role runs. ----


def dangling(base: Tree, head: Tree, compared: Iterable[str]) -> list[str]:
    """Each link into a heading a rules file no longer carries, for the split to point anew."""
    files = set(compared)
    said: list[str] = []
    head.fill(path for path in head.paths if path.endswith(documents.MARKDOWN))
    for path in head.paths:
        if not path.endswith(documents.MARKDOWN):
            continue
        text = head.read(path)
        for number, target in documents.links(text) if isinstance(text, str) else ():
            named, mark, fragment = target.partition("#")
            if not mark or documents.ABSOLUTE.match(target):
                continue
            reached = posixpath.normpath(
                posixpath.join(posixpath.dirname(path), named)) if named else path
            before, after = base.read(reached), head.read(reached)
            if (reached in files and isinstance(before, str)
                    and fragment.lower() in documents.anchors(before)
                    and not (isinstance(after, str)
                             and fragment.lower() in documents.anchors(after))):
                said.append(f"{path}:{number}: {target}")
    return said


def readers(head: Tree, compared: Iterable[str]) -> list[str]:
    """Each other tracked file whose text names a rules file: a script may parse one."""
    said: list[str] = []
    head.fill(head.paths)
    for path in compared:
        name = posixpath.basename(path)
        for other in head.paths:
            text = head.read(other)
            if other != path and isinstance(text, str) and name in text:
                said.append(f"{other} names {name}")
    return said


def held_here(root: str, base: str, remote: str, uncommitted: bool, out: IO[str],
              skills_root: str = ".") -> int:
    """Print what this tree's change is held to: 0 passed or no split, 1 held, 2 unread."""
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    config, stop = reader.read_or_why(skills_root)
    if config is None:
        print(f"unread: {stop or 'no configuration is stated here'} ({CITATION})", file=out)
        return 2
    try:
        settings = settings_of(config)
        head = _commit(root, "HEAD")
        if head is None:
            raise documents.Unreadable("this tree has no commit checked out")
        if uncommitted:
            tip = _tip(root, base, remote)
            before, after = Tree(root, tip), Tree(root, untracked=True)
            cut = _merge_base(root, tip, head)
            verdict = held_reasons(before, after, settings, marked_at(root, remote, head),
                                   Tree(root, cut) if cut else None)
        else:
            verdict = landing(root, base, head, settings, remote=remote)
            before, after = Tree(root, _tip(root, base, remote, ask=False)), Tree(
                root, head)
        for line in verdict.held:
            print(f"held: {line}", file=out)
        if verdict.compared:
            print(f"compared: {', '.join(verdict.compared)}", file=out)
            for title, lines in (
                    ("Lines naming a moved document. Read whether each says when to read it",
                     verdict.naming),
                    ("Links into a heading that moved. Point each at its new file",
                     dangling(before, after, verdict.compared)),
                    ("Files that name a rules file. Read whether any parses a moved section",
                     readers(after, verdict.compared))):
                print(f"{title}:", file=out)
                for one in lines or ["none"]:
                    print(f"  {one}", file=out)
        if not verdict.held:
            print("passed: every unit of text is carried over." if verdict.compared
                  else "passed: this change is no split of a rules file.", file=out)
        return 1 if verdict.held else 0
    except (documents.Unreadable, reader.ConfigError) as unread:
        print(f"unread: {unread} ({CITATION})", file=out)
        return 2


def _tip(root: str, base: str, remote: str, *, ask: bool = True) -> str:
    """The base's tip, fetched first unless the caller just did."""
    if _git(root, "remote", "get-url", remote).returncode != 0:
        tip = _commit(root, f"refs/heads/{base}")
    else:
        tracking = f"refs/remotes/{remote}/{base}"
        if ask:
            fetch(root, remote, f"+refs/heads/{base}:{tracking}")
        tip = _commit(root, tracking)
    if tip is None:
        raise documents.Unreadable(f"`{base}` names no commit here")
    return tip


def size_report(root: str, out: IO[str], skills_root: str = ".") -> int:
    """Every rules file of the checkout with its size, as JSON; 1 where one is over or unread."""
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    config, stop = reader.read_or_why(skills_root)
    if config is None:
        print(f"unread: {stop or 'no configuration is stated here'} ({CITATION})", file=out)
        return 2
    settings = settings_of(config)
    try:
        sizes = measure(Tree(root), settings.globs)
    except documents.Unreadable as unread:
        print(f"unread: {unread} ({CITATION})", file=out)
        return 2
    listed: list[Value] = [
        {"file": size.path, "characters": size.characters, "over": size.over(settings.ceiling),
         "unread": size.why or None} for size in sizes]
    report: Block = {"ceiling": settings.ceiling, "defaulted": settings.defaulted,
                     "files": listed}
    print(json.dumps(report, indent=2), file=out)
    return 1 if any(size.characters is None or size.over(settings.ceiling)
                    for size in sizes) else 0


class _Arguments(argparse.Namespace):
    root: str
    skills_root: str
    base: str
    remote: str
    uncommitted: bool


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    if argv == ["hook"]:
        return hook(sys.stdin)
    if argv[:1] in (["check"], ["size"]):
        parser = argparse.ArgumentParser(prog=f"rules_files.py {argv[0]}")
        parser.add_argument("--root", required=True, help="the code root's tree")
        parser.add_argument("--skills-root", default=".", help="where the configuration is")
        if argv[0] == "check":
            parser.add_argument("--base", required=True)
            parser.add_argument("--remote", default="origin")
            parser.add_argument("--uncommitted", action="store_true")
        args = parser.parse_args(argv[1:], namespace=_Arguments())
        if argv[0] == "size":
            return size_report(args.root, sys.stdout, args.skills_root)
        return held_here(args.root, args.base, args.remote, args.uncommitted, sys.stdout,
                         args.skills_root)
    print(f"unrecognised argument(s): {' '.join(argv)}\n\n{__doc__}")
    return 2


# ---- The suite. Each case is held by a check that is first shown a planted violation. ----


LIMIT = 900
SECTION_BODY = "A rule every session is handed, and it is never dropped. " * 6


class _Project:
    """A code root in a scratch repository with a bare remote, committed state by state."""

    def __init__(self, where: str, name: str) -> None:
        self.root = os.path.join(where, name)
        self.remote = os.path.join(where, f"{name}.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.remote], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", self.root], check=True)
        self.git("config", "user.email", "suite")
        self.git("config", "user.name", "suite")
        self.git("config", "commit.gpgsign", "false")
        self.git("remote", "add", "origin", self.remote)

    def git(self, *args: str) -> str:
        ran = subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True,
                             check=True)
        return ran.stdout.strip()

    def write(self, files: dict[str, str | None]) -> None:
        for path, text in files.items():
            at = Path(self.root, path)
            if text is None:
                at.unlink()
                continue
            at.parent.mkdir(parents=True, exist_ok=True)
            at.write_text(text, encoding="utf-8")

    def commit(self, files: dict[str, str | None], branch: str | None = None) -> str:
        if branch is not None:
            self.git("checkout", "-q", "-B", branch)
        self.write(files)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "a state")
        return self.git("rev-parse", "HEAD")

    def push(self, branch: str) -> None:
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{branch}")


def _settings(ceiling: int = LIMIT, on_demand: int = LIMIT, defaulted: bool = False) -> Settings:
    import config as reader  # noqa: PLC0415

    return Settings(ceiling, on_demand, defaulted,
                    tuple(reader.as_texts(documents.PROPOSED_ALWAYS_LOADED["rules"])))


def _configured(root: str, ceiling: int | None) -> None:
    """A configuration governing no document and stating no budget, the ceiling stated or not."""
    import config as reader  # noqa: PLC0415

    example = Path(reader.EXAMPLES, "none.yaml").read_text(encoding="utf-8")
    stated = reader.as_block(reader._load_yaml(example, "none.yaml"))
    held: Block = {"carrier": "none", "absent_reason": "no prose is governed"}
    if ceiling is not None:
        held["rules_files"] = {"ceiling": ceiling}
    stated["documents"] = held
    stated["roots"] = {"code": "."}
    at = Path(root, reader.CONFIG_PATH)
    at.parent.mkdir(parents=True, exist_ok=True)
    at.write_text(reader._dump_yaml(stated), encoding="utf-8")


def _opened(root: str) -> tuple[str, str]:
    """What a session opening on `root` puts in its context, and shows the person."""
    import config as reader  # noqa: PLC0415

    out = io.StringIO()
    event: dict[str, object] = {"hook_event_name": EVENT, "session_id": root, "cwd": root}
    hook(io.StringIO(json.dumps(event)), out)
    if not out.getvalue():
        return "", ""
    loaded: object = json.loads(out.getvalue())
    answer = reader.as_block(reader.as_value(loaded))
    inner = reader.as_block(answer.get("hookSpecificOutput"))
    return str(inner.get("additionalContext") or ""), str(answer.get("systemMessage") or "")


def sizes_written(source: str) -> list[str]:
    """Every numeric literal of four digits or more outside the suite, by line."""
    start, end = source.find("\n# ---- The suite."), source.rfind("\n# ---- End of the suite.")
    outside = source[:start] + source[end:] if 0 <= start < end else source
    return [f"line {node.lineno}: {node.value}" for node in ast.walk(ast.parse(outside))
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool) and abs(node.value) >= 1000]


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """The hook file registers `rules_files.py hook` on a session's start."""
    import config as reader  # noqa: PLC0415

    loaded: object = json.loads(text)
    registered = reader.as_block(reader.as_block(reader.as_value(loaded)).get("hooks"))
    calls = [reader.as_texts(arm.get("args"))
             for entry in reader.as_blocks(registered.get(EVENT))
             for arm in reader.as_blocks(entry.get("hooks"))]
    held = any("hook" in args and any(part.endswith("/rules_files.py") for part in args)
               for args in calls)
    return [] if held else [f"no `{EVENT}` handler calls `rules_files.py hook`"]


Check = Callable[[str, bool, str], None]

OLD = f"""# Project rules

Read this first. Keep every change small unless the person says otherwise. See [the build](#build).

## Build

{SECTION_BODY}

Run the linter before the build. It is quick.

| command | when |
|---|---|
| make lint | before every commit |
| make all | before a release |

## Deploy

{SECTION_BODY}

- Never deploy on a Friday
  without the person's word.
- Read the [runbook](docs/runbook.md) first.

```bash
make deploy
make verify
```

## Style

Short sentences. Names say what a thing is.
"""


def _cut(text: str, start: str, end: str) -> tuple[str, str]:
    """The text without the part from `start` up to `end`, and that part."""
    a, b = text.index(start), text.index(end)
    return text[:a] + text[b:], text[a:b]


def _split_of(old: str) -> dict[str, str | None]:
    """A whole split of `OLD`: two sections into documents a line of the rules file names."""
    rest, build = _cut(old, "## Build", "## Deploy")
    rest, deploy = _cut(rest, "## Deploy", "## Style")
    named = ("Read docs/build.md before running a build, and "
             "[the deploy rules](docs/deploy.md) before a deploy.\n\n## Style")
    return {
        "CLAUDE.md": rest.replace("## Style", named).replace("(#build)", "(docs/build.md#build)"),
        "docs/build.md": "# Build and check\n\n" + build,
        "docs/deploy.md": "# Deploying\n\n" + deploy.replace("(docs/runbook.md)", "(runbook.md)"),
    }


def _size_cases(check: Check, where: str) -> None:
    print("\nthe size of each rules file:")
    project = _Project(where, "sizes")
    project.commit({
        "CLAUDE.md": "x" * LIMIT, "AGENTS.md": "x" * (LIMIT + 1),
        ".claude/CLAUDE.md": "@notes/a.md\n" + "y" * 500, ".claude/notes/a.md": "z" * 500,
        ".claude/rules/whole.md": "w" * (LIMIT - 1),
        ".claude/rules/scoped.md": "---\npaths: ['**/*.py']\n---\n" + "s" * (LIMIT * 2),
        "docs/long.md": "d" * (LIMIT * 3)})
    held = {size.path: size for size in measure(Tree(project.root), _settings().globs)}
    over = [path for path, size in held.items() if size.over(LIMIT)]
    check("a file over the ceiling is over, and one exactly at it or under it is not",
          over == [".claude/CLAUDE.md", "AGENTS.md"], repr(over))
    check("an import counts toward the file importing it",
          held[".claude/CLAUDE.md"].characters == 1012, repr(held[".claude/CLAUDE.md"]))
    check("a rule with `paths` and a plain document are no rules files",
          set(held) == {"CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md", ".claude/rules/whole.md"},
          repr(sorted(held)))
    check("the same is read at a revision as on disk",
          measure(Tree(project.root, "HEAD"), _settings().globs) == list(held.values()), "")
    Path(project.root, "CLAUDE.md").write_bytes(b"\xff\xfe\xff")
    torn = {size.path: size for size in measure(Tree(project.root), _settings().globs)}
    check("⛔ a file that does not decode is unread, and hides no other file's size",
          torn["CLAUDE.md"].characters is None and torn["AGENTS.md"].over(LIMIT), repr(torn))
    text = "# T\n" + "".join(f"## S{n}\n{'t' * size}\n" for n, size in
                             enumerate((100, 700, 300, 600)))
    project.commit({"CLAUDE.md": text, "AGENTS.md": "a"})
    tree = Tree(project.root)
    size = next(one for one in measure(tree, _settings().globs) if one.path == "CLAUDE.md")
    named = to_move(tree, size, LIMIT)
    check("the sections named are the fewest, largest first, that cover the excess",
          [one.split("`")[1] for one in named] == ["CLAUDE.md#s1", "CLAUDE.md#s3"], repr(named))
    Path(project.root, "link").mkdir()
    os.symlink("../AGENTS.md", os.path.join(project.root, "link", "CLAUDE.md"))
    project.git("add", "-A")
    check("a symlink reads as the file it names, on disk",
          Tree(project.root).read("link/CLAUDE.md") == "a", "")


def _opening_cases(check: Check, where: str) -> None:
    print("\na session's start, `documents.carrier: none` and no budget:")
    project = _Project(where, "opening")
    _configured(project.root, LIMIT)
    project.commit({"CLAUDE.md": OLD})
    said, shown = _opened(project.root)
    size = str(len(OLD))
    check("⛔ over the ceiling, the session and the person are told the file, its size and the "
          "ceiling that applied",
          all(part in said and part in shown for part in
              ("`CLAUDE.md`", size, str(LIMIT), CEILING_KEY, "stated")), f"{said} || {shown}")
    check("and the session is told the route and the sections", SPLIT_FLAG in said
          and "CLAUDE.md#build" in said, said)
    project.commit({"CLAUDE.md": "short\n"})
    check("under it, neither is told anything", _opened(project.root) == ("", ""),
          repr(_opened(project.root)))
    _configured(project.root, None)
    config_default = _default_ceiling()
    project.commit({"CLAUDE.md": "x" * (config_default + 1)})
    said, shown = _opened(project.root)
    check("⛔ a project stating no ceiling is told against the default, and told it is one",
          str(config_default) in said and "defaulted" in said and "over the ceiling" in shown,
          said)
    project.commit({"CLAUDE.md": "x" * (config_default - 1)})
    said, shown = _opened(project.root)
    check("under the default, one line names the key to state for a smaller window and never "
          "says the file is over",
          CEILING_KEY in said and "over the ceiling" not in said + shown
          and "refused" not in said + shown, f"{said} || {shown}")
    _configured(project.root, config_default)
    check("and stating the key ends that line", _opened(project.root) == ("", ""),
          repr(_opened(project.root)))
    Path(project.root, "CLAUDE.md").write_bytes(b"\xff\xfe\xff")
    said, shown = _opened(project.root)
    check("⛔ a rules file that does not decode is said unread, to both",
          "unread" in said and "unread" in shown and "`CLAUDE.md`" in said, f"{said} || {shown}")
    _configured(project.root, LIMIT)
    project.commit({"CLAUDE.md": "short\n"})
    project.write({"CLAUDE.local.md": "l" * (LIMIT + 1)})
    said, _shown = _opened(project.root)
    check("a file the index does not hold is named over, and said to stop no start",
          "CLAUDE.local.md" in said and "stops no start" in said, said)
    project.write({".claude/mjolnir.yaml": "roots: ["})
    first, again = _opened(project.root), _opened(project.root)
    check("a configuration that does not resolve is said once, in the reader's sentence",
          "could not be read" in first[1] and again == ("", ""), repr((first, again)))
    bare = tempfile.mkdtemp(dir=where)
    check("a project with no configuration is told nothing", _opened(bare) == ("", ""), "")


def _default_ceiling() -> int:
    import config as reader  # noqa: PLC0415

    with reader.open_surface(reader.SURFACE) as handle:
        value = reader.surface_facts(handle.read())["defaults"][CEILING_KEY]
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{CEILING_KEY} has no default on the surface")
    return value


def _verdict(project: _Project, base: dict[str, str | None], head: dict[str, str | None],
             settings: Settings | None = None, marked: bool = False) -> Verdict:
    """The verdict on one change, from a fresh pair of commits."""
    project.git("checkout", "-q", "--orphan", "fresh")
    project.git("rm", "-rfq", "--ignore-unmatch", ".")
    project.commit(base, "one")
    project.commit(head, "two")
    return held_reasons(Tree(project.root, "one"), Tree(project.root, "two"),
                        settings or _settings(), marked)


def _lossless_cases(check: Check, where: str) -> None:
    print("\na split loses no text:")
    project = _Project(where, "lossless")
    base: dict[str, str | None] = {"CLAUDE.md": OLD, "docs/runbook.md": "# Runbook\n",
                                   "src/a.py": "a = 1\n"}
    whole = _split_of(OLD)
    passed = _verdict(project, base, whole)
    check("⛔ whole sections moved word for word into files a line names pass, their links "
          "rewritten for the new directory", not passed.held, "\n".join(passed.held))
    check("and the lines naming them are given to the reviewer",
          len(passed.naming) == 2 and any("docs/build.md" in one for one in passed.naming),
          repr(passed.naming))
    wrapped = dict(whole)
    wrapped["docs/deploy.md"] = str(whole["docs/deploy.md"]).replace(
        "Never deploy on a Friday\n  without", "Never deploy on\n  a Friday without")
    check("a line wrapped anew is the same text", not _verdict(project, base, wrapped).held, "")

    def loses(label: str, file: str, old: str, new: str, *said: str) -> None:
        planted = dict(whole)
        before = str(planted[file])
        planted[file] = before.replace(old, new, 1)
        held = _verdict(project, base, planted).held
        check(label, planted[file] != before and len(held) == 1
              and all(one in held[0] for one in said), "\n".join(held) or "nothing was held")

    loses("⛔ a plain sentence lost fails, and is named", "docs/build.md",
          "Run the linter before the build. ", "",
          "sentence: Run the linter before the build.", "\"Build\"")
    loses("⛔ a table row lost fails, and is named", "docs/build.md",
          "| make all | before a release |\n", "", "table row: | make all | before a release |")
    loses("⛔ a list item lost fails, and is named", "docs/deploy.md",
          "- Never deploy on a Friday\n  without the person's word.\n", "",
          "list item: Never deploy on a Friday without the person's word.")
    fence = "```bash\nmake deploy\nmake verify\n```\n"
    loses("⛔ a fenced block lost fails, and is named", "docs/deploy.md", fence, "",
          "fenced block", "make deploy\nmake verify")
    loses("a fenced block with one line changed fails", "docs/deploy.md", "make verify",
          "make check", "make verify")
    loses("⛔ one qualifier dropped from a sentence fails, naming the sentence", "CLAUDE.md",
          " unless the person says otherwise", "",
          "Keep every change small unless the person says otherwise.")
    loses("a link pointed at another file fails", "docs/deploy.md", "(runbook.md)", "(other.md)",
          "docs/runbook.md")
    loses("a heading lost fails", "docs/deploy.md", "## Deploy\n", "", "heading: Deploy")

    twice = dict(base)
    twice["CLAUDE.md"] = OLD.replace("Short sentences.", "Short sentences. It is quick.")
    once = _verdict(project, twice, whole).held
    check("a sentence that stood twice and stands once is missing, with both counts",
          len(once) == 1 and "2 times before, 1 now" in once[0], "\n".join(once))
    prior = dict(base)
    prior["docs/kept.md"] = "Run the linter before the build.\n"
    lossy = dict(whole)
    lossy["docs/build.md"] = str(whole["docs/build.md"]).replace(
        "Run the linter before the build. ", "")
    check("a copy a document already held is no moved text",
          len(_verdict(project, prior, lossy).held) == 1, "")
    headless = dict(whole)
    headless["docs/build.md"] = str(whole["docs/build.md"]).replace(
        "| command | when |\n|---|---|\n", "")
    torn = "\n".join(_verdict(project, base, headless).held)
    check("a row moved without its header fails, naming the header",
          "| make lint | before every commit |" in torn and "table header | command | when |"
          in torn, torn)
    imported: dict[str, str | None] = {
        "CLAUDE.md": "# Rules\n\n@docs/long.md\n", "docs/long.md": f"{SECTION_BODY * 4}\n"}
    told: dict[str, str | None] = {
        "CLAUDE.md": "# Rules\n\nRead docs/long.md before a build.\n"}
    check("an import replaced by a line naming the document passes",
          not _verdict(project, imported, told).held, "")
    dropped = "\n".join(_verdict(project, imported, {"CLAUDE.md": "# Rules\n"}).held)
    check("and an import taken out with nothing naming the file fails, naming it",
          "docs/long.md" in dropped and "names it" in dropped, dropped)


def _reach_cases(check: Check, where: str) -> None:
    print("\na moved section stands where a session is handed it or told to read it:")
    project = _Project(where, "reach")
    base: dict[str, str | None] = {"CLAUDE.md": OLD, "docs/runbook.md": "# Runbook\n",
                                   "src/a.ts": "let a = 1\n"}
    rest, build = _cut(OLD, "## Build", "## Deploy")
    rest = rest.replace("(#build)", "({}#build)")

    def moved(path: str, front: str = "", line: str = "") -> dict[str, str | None]:
        return {"CLAUDE.md": rest.format(path) + line, path: front + build}

    def fails(label: str, change: dict[str, str | None], path: str, why: str,
              marked: bool = False) -> None:
        said = "\n".join(_verdict(project, base, change, marked=marked).held)
        check(label, path in said and why in said, said or "nothing was held")

    # ⚠️ The fixture's own link to the section names its file, so each case takes that link out
    # where what it plants is a file no line names.
    def unlinked(change: dict[str, str | None]) -> dict[str, str | None]:
        return {path: (text or "").replace(f"[the build]({path_of(change)}#build)", "the build")
                for path, text in change.items()}

    def path_of(change: dict[str, str | None]) -> str:
        return next(path for path in change if path != "CLAUDE.md")

    fails("⛔ a rule whose `paths` match no tracked file fails",
          moved(".claude/rules/build.md", "---\npaths:\n  - 'gone/**/*.rs'\n---\n"),
          ".claude/rules/build.md", "match no tracked file")
    fails("⛔ a rules file with no `paths` fails", moved(".claude/rules/build.md"),
          ".claude/rules/build.md", "no `paths`")
    fails("⛔ a file reached only by an `@` import fails",
          moved("docs/build.md", line="\n@docs/build.md\n"), "docs/build.md", "`@` import",
          # ⚠️ Claimed as the split: an import still counts, so the file is not back under.
          marked=True)
    fails("⛔ a document no line names fails", unlinked(moved("docs/build.md")),
          "docs/build.md", "no line of CLAUDE.md names it")
    fails("a `CLAUDE.md` alone in its directory fails", moved("empty/CLAUDE.md"),
          "empty/CLAUDE.md", "no other tracked file")

    def passes(label: str, change: dict[str, str | None]) -> None:
        held = _verdict(project, base, change).held
        check(label, not held, "\n".join(held))

    passes("a rule whose `paths` match a tracked file passes, a brace alternation read",
           moved(".claude/rules/build.md", "---\npaths: ['src/**/*.{ts,tsx}']\n---\n"))
    passes("a `CLAUDE.md` beside tracked files passes", moved("src/CLAUDE.md"))
    named = moved("docs/build.md", line="\ndocs/build.md\n")
    passes("a document a line names passes, whether or not the line says when", named)
    check("and that line is printed for the reviewer",
          any(one.endswith(": docs/build.md") for one in
              _verdict(project, base, named).naming), "")
    small = _settings(on_demand=100)
    for path, front in ((".claude/rules/build.md", "---\npaths: ['src/**']\n---\n"),
                        ("src/CLAUDE.md", "")):
        said = "\n".join(_verdict(project, base, moved(path, front), small).held)
        size = str(len(front + build))
        check(f"⛔ `{path}` over the limit for a file loaded on demand fails with both figures",
              path in said and size in said and "100" in said and ON_DEMAND_KEY in said, said)
    held = _verdict(project, base, named, small).held
    check("a plain document is held to no size, being read in parts", not held, "\n".join(held))


def _landing_cases(check: Check, where: str) -> None:
    print("\nwhat a merge is held to:")
    project = _Project(where, "landing")
    start: dict[str, str | None] = {"CLAUDE.md": OLD, "docs/runbook.md": "# Runbook\n",
                                    "src/a.py": "a = 1\n"}
    project.commit(start)
    project.push("main")
    project.git("fetch", "-q", "origin")
    fetches: list[str] = []

    def counted(root: str | Path, remote: str, what: str) -> None:
        fetches.append(what)
        fetch(root, remote, what)

    def read(head: str) -> list[str]:
        return landing(project.root, "main", head, _settings(), fetcher=counted).held

    ordinary = project.commit({"src/a.py": "a = 2\n"}, "ordinary")
    check("⛔ a change touching no rules file is held to nothing over a file past its ceiling, "
          "and fetches nothing", read(ordinary) == [] and fetches == [], repr(fetches))
    scoped: dict[str, str | None] = {
        ".claude/rules/style.md": "---\npaths: [src/**]\n---\nUse tabs.\n"}
    project.git("checkout", "-q", "main")
    edited = project.commit(scoped, "scoped")
    fetches.clear()
    check("an edit to a rule scoped by `paths` is no edit to a rules file, and fetches nothing",
          read(edited) == [] and fetches == [], repr(fetches))
    project.git("checkout", "-q", "main")
    lossy = _split_of(OLD)
    lossy["docs/build.md"] = str(lossy["docs/build.md"]).replace("It is quick.", "")
    shrunk = project.commit(lossy, "lossy")
    held = read(shrunk)
    check("⛔ a change claimed as no split that takes the file under the ceiling and loses a "
          "sentence is held, naming it", len(held) == 1 and "It is quick." in held[0], repr(held))
    project.git("checkout", "-q", "main")
    grown = project.commit({"CLAUDE.md": OLD + "\nOne more rule.\n"}, "grown")
    check("a change that leaves the file over, claimed as no split, is held to nothing",
          read(grown) == [], repr(read(grown)))
    project.git("config", f"branch.grown.{MARK_KEY}", "true")
    held = read(grown)
    check("⛔ and the same change claimed as the split is held, since a file is still over",
          len(held) == 1 and "claimed as the split" in held[0], repr(held))
    project.git("checkout", "-q", "main")
    good = project.commit(_split_of(OLD), "good")
    project.git("config", f"branch.good.{MARK_KEY}", "true")
    check("a whole split claimed as one passes", read(good) == [], repr(read(good)))

    # Another clone lands a line while the split is open.
    other = _Project(where, "other")
    other.git("remote", "set-url", "origin", project.remote)
    other.git("pull", "-q", "origin", "main")
    other.commit({"CLAUDE.md": OLD + "\nA rule that came later.\n"})
    other.push("main")
    held = read(good)
    check("⛔ text the base gained after the split was cut is held, with the merge named",
          len(held) == 1 and "A rule that came later." in held[0]
          and "merge the base in" in held[0], repr(held))
    project.git("checkout", "-q", "good")
    project.git("merge", "-q", "-m", "the base", "origin/main")
    merged = project.git("rev-parse", "HEAD")
    check("and passes once the base is merged in and the text carried", read(merged) == [],
          repr(read(merged)))
    project.git("remote", "set-url", "origin", os.path.join(where, "gone.git"))
    unread = ""
    try:
        read(merged)
    except documents.Unreadable as error:
        unread = str(error)
    check("⛔ a base that cannot be fetched is unread, never passed", "fetched" in unread, unread)

    spent = ""
    try:
        with _sharing(0):
            read(merged)
    except documents.Unreadable as error:
        spent = str(error)
    check("⛔ reads past the budget they share are unread, never passed", "end within" in spent,
          spent)

    project.git("remote", "set-url", "origin", project.remote)
    _configured(project.root, LIMIT)
    out = io.StringIO()
    code = held_here(project.root, "main", "origin", False, out, project.root)
    check("the command answers 0 on a split that passes, and prints what is left to a reader",
          code == 0 and "passed" in out.getvalue() and "docs/build.md" in out.getvalue(),
          out.getvalue())
    project.write({"docs/build.md": "# Build and check\n"})
    out = io.StringIO()
    code = held_here(project.root, "main", "origin", True, out, project.root)
    said = out.getvalue()
    check("and 1 on the tree as it stands uncommitted, with a section gone from it",
          code == 1 and "held:" in said, said)


def _found_in_review(check: Check, where: str) -> None:
    print("\nwhat a review of this reading found:")
    crowd = _Project(where, "crowd")
    crowd.commit({"CLAUDE.md": "short\n", **{f"src/{n}.py": f"a = {n}\n" for n in range(30)}})
    asked: list[str] = []
    real = _git

    def counted(root: str | Path, *args: str, timeout: float = GIT_SECONDS,
                given: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
        asked.append(args[0])
        return real(root, *args, timeout=timeout, given=given)

    setattr(sys.modules[__name__], "_git", counted)
    try:
        measure(Tree(crowd.root, "HEAD"), _settings().globs)
        sized = asked.count("cat-file")
        asked.clear()
        named = readers(Tree(crowd.root, "HEAD"), ["CLAUDE.md"])
    finally:
        setattr(sys.modules[__name__], "_git", real)
    check("the size reading reads the rules files alone, whatever else is tracked", sized == 1,
          f"{sized} reads")
    check("and a search of every file is one process", asked.count("cat-file") == 1
          and named == [], f"{asked}")

    broken = _Project(where, "broken")
    os.symlink("../shared/CLAUDE.md", os.path.join(broken.root, "CLAUDE.md"))
    broken.commit({"src/a.py": "a = 1\n"})
    broken.push("main")
    ordinary = broken.commit({"src/a.py": "a = 2\n"}, "ordinary")
    check("⛔ a rules file unreadable at the base holds no change over other files",
          landing(broken.root, "main", ordinary, _settings()).held == [], "")
    os.unlink(os.path.join(broken.root, "CLAUDE.md"))
    repaired = broken.commit({"CLAUDE.md": "# Rules\n"}, "repaired")
    check("and the change that repairs it lands",
          landing(broken.root, "main", repaired, _settings()).held == [], "")

    late = _Project(where, "late")
    late.commit({"CLAUDE.md": "# T\n\nShort rule.\n"})
    late.push("main")
    mine = late.commit({"CLAUDE.md": "# T\n\nShort rule.\n\nMine.\n"}, "mine")
    late.git("checkout", "-q", "main")
    late.commit({"CLAUDE.md": "# T\n\nShort rule.\n\n" + "A long rule. " * 100 + "\n"})
    late.push("main")
    held = landing(late.root, "main", mine, _settings()).held
    check("⛔ a change cut before the base passed the ceiling is no split", held == [], repr(held))

    project = _Project(where, "found")
    base: dict[str, str | None] = {"docs/runbook.md": "# Runbook\n"}
    anchored = OLD.replace("## Style", '<a id="roll"></a>Roll back first.\n\nSee '
                           "[the steps](#roll) for that.\n\n## Style")
    held = _verdict(project, {"CLAUDE.md": anchored, **base}, _split_of(anchored)).held
    check("a link to an anchor written by hand moves with its section", held == [], repr(held))

    copy = "Run the linter before the build.\n"
    renamed = _split_of(OLD)
    renamed["docs/build.md"] = str(renamed["docs/build.md"]).replace(
        "Run the linter before the build. ", "")
    renamed["CLAUDE.md"] = f"{renamed['CLAUDE.md']}\nRead docs/kept2.md before linting.\n"
    renamed.update({"docs/kept.md": None, "docs/kept2.md": copy})
    held = _verdict(project, {"CLAUDE.md": OLD, "docs/kept.md": copy, **base}, renamed).held
    check("⛔ a copy in a document the change renamed is no moved copy",
          len(held) == 1 and "linter" in held[0], repr(held))

    plain = OLD.replace(" See [the build](#build).", "")
    rest, build = _cut(plain, "## Build", "## Deploy")
    held = _verdict(project, {"CLAUDE.md": plain, **base},
                    {"CLAUDE.md": f"{rest}\n<!-- docs/build.md -->\n",
                     "docs/build.md": build}).held
    check("⛔ a document named in an HTML comment alone is reached by nobody",
          held != [] and "no line of" in held[0], repr(held[:1]))
    held = _verdict(project, {"CLAUDE.md": plain, **base},
                    {"CLAUDE.md": f"{rest}\n<!-- Kept.\n{build}\nKept. -->\n"},
                    marked=True).held
    check("⛔ and a section put inside a comment is lost",
          any("linter" in one and one.startswith("missing") for one in held), repr(held))

    imports = "---\npaths: [src/**]\n---\n" + build + "\nSee @../ref.md\n"
    held = _verdict(project, {"CLAUDE.md": plain, "src/a.py": "a = 1\n",
                              ".claude/ref.md": "z" * 5000, **base},
                    {"CLAUDE.md": rest, ".claude/rules/build.md": imports},
                    _settings(on_demand=2000)).held
    check("the limit of a file loaded on demand counts its own characters alone", held == [],
          repr(held))

    code = OLD.replace("Short sentences.", "Short sentences.\n\n    a:\n      b: 1\n\nMore.\n\n"
                       "- An item.\n\n  Its second paragraph.\n\n      x:\n        y: 1\n\nEnd.")
    whole = _split_of(code)
    held = _verdict(project, {"CLAUDE.md": code, **base}, dict(whole)).held
    check("an indented block carried over passes", held == [], repr(held))
    for label, was, now in (("an indented block", "    a:\n      b: 1", "    a:\n    b: 1"),
                            ("one under a list item", "      x:\n        y: 1",
                             "      x:\n      y: 1")):
        bent = {path: text.replace(was, now) if text else text for path, text in whole.items()}
        held = _verdict(project, {"CLAUDE.md": code, **base}, bent).held
        check(f"⛔ and {label} whose nesting changed is held, line by line",
              bent != whole and len(held) == 1 and "indented block" in held[0], repr(held))

    outside = _Project(where, "outside")
    _configured(outside.root, LIMIT)
    outside.commit({"CLAUDE.md": "short\n"})
    outside.write({"AGENTS.md": "x" * (LIMIT + 1)})
    said = _opened(outside.root)
    check("a rules file the index does not hold is named at a session's start",
          "AGENTS.md" in said[0] and "stops no start" in said[0], repr(said))


def self_test() -> int:
    failures: list[str] = []

    def held(label: str, passed: bool, why: str) -> None:
        print(f"  {'ok  ' if passed else 'FAIL'} {label}" + ("" if passed else f" -- {why}"))
        if not passed:
            failures.append(label)

    os.environ["CLAUDE_PLUGIN_DATA"] = tempfile.mkdtemp()
    os.environ.pop("CLAUDE_PROJECT_DIR", None)
    print("the carrier:")
    planted = "LIMIT = 150000\ndef f(x):\n    return x or 4e4\n"
    held("⛔ a size written in the script is caught, bound to a name or as a fallback",
         sizes_written(planted) == ["line 1: 150000", "line 3: 40000.0"],
         repr(sizes_written(planted)))
    own = sizes_written(Path(__file__).read_text(encoding="utf-8"))
    held("and the script writes none of its own", own == [], repr(own))
    empty: dict[str, object] = {"hooks": {EVENT: []}}
    held("a hook file with no arm for this script is caught",
         check_the_carrier_still_calls_this(json.dumps(empty)) != [], "")
    problems = check_the_carrier_still_calls_this(CARRIER.read_text(encoding="utf-8"))
    held("the hook file registers it on a session's start", not problems, "; ".join(problems))
    with tempfile.TemporaryDirectory() as made:
        where = os.path.realpath(made)
        for cases in (_size_cases, _opening_cases, _lossless_cases, _reach_cases,
                      _landing_cases, _found_in_review):
            cases(held, where)
    print()
    if failures:
        print(f"{len(failures)} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


# ---- End of the suite. ----


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
