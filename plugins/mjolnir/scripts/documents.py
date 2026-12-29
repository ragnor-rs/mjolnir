#!/usr/bin/env python3
"""Hold a project's prose documents to the properties its configuration states.

The rule is `plugins/mjolnir/config/schema.md § 38`, which states it and carries
the measurement behind it. Neither is restated here.

⛔ Every value is **read from the configuration**: the governed set, the entry
points, the rows that restrict what a document may name, the forbidden names,
anything quoted and the link targets exempted. The links of a document with no
row are read from its own text. Nothing of
any project is written in this file, and a project whose `documents.carrier` is
`none` has no subject here -- which is reported as *no subject* rather than as a
verdict, because a check that holds nothing reports green.

⛔ **The three kinds are the whole of what a check's green is worth**, and each
check below declares which it is:

  COMPUTED   the property is derived -- a cell counted, a link resolved, a
             document walked to -- so no reword reaches it;
  FORBIDDING a name must not appear, which is sound exactly where the forbidden
             thing is stable, and the entry states what makes it so;
  QUOTING    a sentence quoted back at the file it came from. ⛔ It is performed
             as the project configured it **and warned about on every run**: it
             goes red on an innocent reword and green when the claim is reworded
             into its opposite, so neither of its verdicts says what a reader
             takes it to say.

⚠️ It needs no stack, no credential and no network: it reads the index and the
files in it. ⚠️ Where a project states a budget, it also reads the history at
the merge base and runs the always-loaded commands the budget names; the
toolkit's own copy then derives the base branch through the claim carrier,
which may ask the remote which branch is its default. ⛔ And it runs no project's own domain checks -- whether a project's
request shapes each have a home in its layout is a property of that project's
subject matter, which § 38 leaves in that project's own script.

What is deliberately not held is stated once, with the rule, in
docs/single-source-of-truth/53-the-documents-against-the-graph-the.md#the-documents-against-the-graph-the-forbidden-list-and-their-own-blocks.

Usage:
    documents.py                  hold this project's documents
    documents.py --self-test      assert each check reddens on each planted
                                  violation and stays green on each planted
                                  exemption, then stop
"""

from __future__ import annotations

import argparse
import ast
import copy
import os
import posixpath
import re
import shlex
import subprocess
import sys
import unicodedata
from datetime import date
from typing import Callable, Iterable, Mapping, Optional, TypedDict, Union
from urllib.parse import unquote

# What a facet is made of, whether read through the configuration reader or
# rendered into this copy as a literal. ⛔ Stated here rather than imported from
# `config.py`, whose `Value` and `Block` these are, because this half imports
# nothing of the toolkit's (see `vendored_main`); the narrowing helpers below
# are that module's `as_block`, `as_list`, `as_text`, `as_texts` and
# `as_blocks` for the same reason.
Value = Union[None, bool, int, float, str, date, "list[Value]", "dict[str, Value]"]
Block = dict[str, Value]


def _block(value: Value) -> Block:
    return value if isinstance(value, dict) else {}


def _items(value: Value) -> list[Value]:
    return value if isinstance(value, list) else []


def _text(value: Value) -> str:
    return value if isinstance(value, str) else ""


def _texts(value: Value) -> list[str]:
    return [item for item in _items(value) if isinstance(item, str)]


def _blocks(value: Value) -> list[Block]:
    return [item for item in _items(value) if isinstance(item, dict)]


def _group(match: re.Match[str], group: int | str = 0) -> str:
    """The text a group of `match` caught, empty where it took no part."""
    caught: str | None = match.group(group)
    return caught or ""


def _findall(pattern: re.Pattern[str], text: str) -> list[str]:
    """Every match of a pattern with at most one group, as the text it caught."""
    caught: list[str] = pattern.findall(text)
    return caught


def _blank(found: re.Match[str]) -> str:
    """What a match shows, blanked character for character so lines keep their numbers."""
    return re.sub(r"[^\n]", " ", _group(found, 0))

# The facet this copy holds a tree to, and where that tree's documents are read
# from relative to the repository this copy sits in. ⛔ `None` in the toolkit's
# own copy and rendered by the install step, which is what lets a host run this
# file in a checkout holding neither the toolkit nor the configuration -- and
# what keeps one project's graph out of every other project's gate.
STATED: Block | None
STATED = None

FACET = "documents"
LIST = "list"

COMPUTED, FORBIDDING, QUOTING = "computed", "forbidding", "quoting"

# An `@` import in a rules file, and a code span it is never read inside (§ 38): the harness
# resolves the path relative to the importing file and skips spans and fenced blocks.
IMPORT = re.compile(r"(?<![\w`@])@((?:\.{1,2}/)?[\w\-]+(?:[./][\w\-]+)*)")
CODE_SPAN = re.compile(r"`[^`\n]*`")

# A markdown inline link or image destination. The fragment is dropped: an
# anchor is a position inside the target and the edge is to the file.
LINK = re.compile(r"\]\(([^)\s]+)\)")
ABSOLUTE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)
FENCE = re.compile(r"^[ \t]*(?P<delim>`{3,}|~{3,})(?P<info>[^\n]*)$")
# A delimiter row: pipes, dashes, colons and space, with at least one dash. The
# dash is required, so `|   |   |` is a row with nothing in it rather than the
# shape that makes the rows above it a table.
DELIMITER = re.compile(r"^[ \t]*\|[-|: \t]*$")

# --- what the link check reads ---------------------------------------------
#
# A link's destination, in each of the forms a renderer follows: inline, with or
# without angle brackets and a title, and a reference definition on a line of
# its own. ⛔ A footnote definition (`[^1]: …`) is prose and not a destination.
# ⚠️ A bare destination may carry balanced parentheses, which the host follows:
# `a_(b).png` cut at its first `)` is a working link reported missing.
INLINE_LINK = re.compile(
    r"\]\(\s*(?:<(?P<angled>[^>\n]*)>|(?P<bare>(?:[^()\s]|\([^()\s]*\))+))"
    r"(?:\s+[^)\n]*)?\)"
)
DEFINITION = re.compile(
    r"^ {0,3}\[(?!\^)[^\]\n]+\]:[ \t]*(?:<(?P<angled>[^>\n]*)>|(?P<bare>\S+))"
)
# What a renderer shows rather than follows: an HTML comment, and a code span
# held to one line -- an odd backtick otherwise pairs with one a paragraph away
# and hides every link between them.
SHOWN = re.compile(
    r"<!--.*?(?:-->|\Z)|(?P<ticks>`+)(?:(?!(?P=ticks))[^\n])*(?P=ticks)", re.S
)
# A fragment the host answers that names no heading: a line range.
A_LINE_RANGE = re.compile(r"^L\d+(?:C\d+)?(?:-L?\d+(?:C\d+)?)?$")
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")
# The underline of a setext heading, which makes the line above it a heading.
UNDERLINE = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
# The opening of a block a setext underline cannot turn into a heading: a list
# item, a table row or a quote, under which the line is a thematic break.
NOT_A_PARAGRAPH = re.compile(r"^ {0,3}(?:[-+*]|\d{1,9}[.)])(?:[ \t]|$)|^ {0,3}[|>]")
EXPLICIT_ANCHOR = re.compile(r"""<a\s[^>]*?\b(?:id|name)\s*=\s*["']([^"']+)["']""", re.I)
MARKDOWN = (".md", ".markdown")


def flat(text: str) -> str:
    """The text with every run of whitespace collapsed to one space.

    ⛔ Here because a document is **wrapped**: a sentence quoted against one
    spans a line break, and a comparison that did not flatten both sides would
    report a sentence that is there as gone.
    """
    return " ".join(text.split())


def glob_regex(glob: str) -> re.Pattern[str]:
    """A governed-set glob, where `*` stops at a separator and `**` crosses one.

    ⛔ **Deliberately not the end-to-end register's semantics** -- § 15's
    consumer matches a case glob with the shell's own wildcards, where `*`
    crosses a separator -- and the difference is stated rather than left to be
    discovered: a
    governed set is a statement about *where* a project's documents live, so a
    wildcard that crossed a separator could not say *the root's own markdown and
    not a nested directory's* at all -- and a project writing `*.md` would
    silently govern every markdown file in its tree, the skills and the vendored
    ones among them.
    """
    out: list[str] = []
    index = 0
    while index < len(glob):
        char = glob[index]
        if glob.startswith("**/", index):
            out.append(r"(?:[^/]+/)*")
            index += 3
        elif glob.startswith("**", index):
            out.append(r".*")
            index += 2
        elif char == "*":
            out.append(r"[^/]*")
            index += 1
        elif char == "?":
            out.append(r"[^/]")
            index += 1
        else:
            out.append(re.escape(char))
            index += 1
    return re.compile("^" + "".join(out) + "$")


def governed(path: str, globs: Iterable[str]) -> bool:
    return any(glob_regex(glob).match(path) for glob in globs)


def fences(text: str) -> tuple[frozenset[int], tuple[int, str] | None]:
    """The line numbers inside a fenced block, and whether one was left open.

    Returned as the pair, because an unclosed fence is one of the checks and the
    scan that finds it is the scan every other check needs anyway.
    """
    inside: set[int] = set()
    open_at: tuple[int, str] | None = None
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        found = FENCE.match(line)
        if found and open_at is None:
            open_at = (number, _group(found, "delim"))
            continue
        if found and open_at is not None:
            # ⛔ A closing delimiter is at least as long as the opening one and
            # of the same character, which is the format's own rule: a ``` line
            # inside a ~~~ block is content, and treating it as a close would
            # make every nested example read as prose.
            delim = _group(found, "delim")
            if delim[0] == open_at[1][0] and len(delim) >= len(open_at[1]):
                open_at = None
                continue
        if open_at is not None:
            inside.add(number)
    return frozenset(inside), open_at


def mentioned(text: str, path: str, named_as: str | None = None) -> bool:
    """Whether the text names this document, by its own spelling or by its path.

    ⛔ **`named_as` is the project's own spelling and the path is only the
    default.** ⚠️ A project may refer to a role carrier by its **slug** and
    never by its filename, and matching on the path alone then reports each of
    those declared edges as one the text dropped.

    The rest of this docstring is about the default form.

    ⛔ **The boundary is the whole of what makes a bare path usable as an edge**,
    and a plain substring test is wrong in exactly the case it is needed for. ⚠️
    A tree can carry a root file, a file of the same name under a directory and
    a third whose name ends in that one, and a substring test reports an edge to
    the root file from every document that names either of the others.

    ⛔ **So the boundary refuses a leading path character and the facet declares
    no key for it**: a lookbehind written per document for each of the longer
    names is then never needed.

    ⚠️ **A trailing `.` is admitted on purpose**: a mention at the end of a
    sentence is the commonest form of all, and refusing it would cost far more
    than the longer-path-with-the-same-prefix case it would catch.
    """
    if named_as:
        return re.search(named_as, text) is not None
    return re.search(
        r"(?<![\w/.\-])" + re.escape(path) + r"(?![\w/\-])", text
    ) is not None


def names(text: str, here: str, documents: Mapping[str, str | None]) -> set[str]:
    """Every governed document this text names, by link target or by its spelling.

    ⛔ Both forms, because either alone is half the edge: a project writes most
    of its references as links and some as a bare name in prose or in a listing,
    and a reader of one form reports the other as an edge the row invented.

    ⚠️ `documents` maps each document to its `named_as`, or to `None` where the
    row states none and the path is the spelling.
    """
    found: set[str] = set()
    for target in _findall(LINK, text):
        path = target.split("#", 1)[0]
        if not path or ABSOLUTE.match(path):
            continue
        resolved = os.path.normpath(os.path.join(os.path.dirname(here), path))
        if resolved in documents:
            found.add(resolved)
    for other, named_as in documents.items():
        if mentioned(text, other, named_as):
            found.add(other)
    found.discard(here)
    return found


def links(text: str) -> list[tuple[int, str]]:
    """Every link destination a renderer would follow, as (line number, destination).

    ⛔ **What a document shows is not what it links**: a destination inside a
    fence, a code span or an HTML comment is an example, and reading it as live
    refuses the prose that documents a link's own syntax. The shown spans are
    blanked character for character, so every line keeps its number.
    """
    inside, _open = fences(text)
    blanked = SHOWN.sub(_blank, text)
    out: list[tuple[int, str]] = []
    for number, line in enumerate(blanked.splitlines(), 1):
        if number in inside:
            continue
        for found in INLINE_LINK.finditer(line):
            out.append((number, _group(found, "angled") or _group(found, "bare")))
        definition = DEFINITION.match(line)
        if definition:
            out.append(
                (number, _group(definition, "angled") or _group(definition, "bare"))
            )
    return out


def resolved_link(path: str, destination: str) -> tuple[str, str]:
    target, _hash, fragment = destination.partition("#")
    target, fragment = unquote(target), unquote(fragment)
    if not target:
        return path, fragment
    if target.startswith("/"):
        return os.path.normpath(target.lstrip("/") or "."), fragment
    return os.path.normpath(os.path.join(os.path.dirname(path), target)), fragment


def _without_a_comment(shown: re.Match[str]) -> str:
    whole = _group(shown, 0)
    return "" if whole.startswith("<!--") else whole


def arrived_at(text: str, here: str, documents: Mapping[str, str | None]) -> set[str]:
    found: set[str] = set()
    for _number, destination in links(text):
        if not ABSOLUTE.match(destination) and not destination.startswith("//"):
            found.add(resolved_link(here, destination)[0])
    inside, _open = fences(text)
    prose = "\n".join(
        "" if number in inside else line for number, line in enumerate(text.splitlines(), 1)
    )
    visible = SHOWN.sub(_without_a_comment, prose)
    found.update(
        other for other, named_as in documents.items() if mentioned(visible, other, named_as)
    )
    found.discard(here)
    return found & documents.keys()


def slug(heading: str) -> str:
    """A heading's anchor, the way the code host derives it.

    ⛔ **One hyphen per space and no collapsing**: a heading carrying a dash
    between two spaces is answered with two hyphens, so a collapsing slug
    refuses a working link. A link inside a heading contributes its text, which
    is what the host renders.
    """
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    text = re.sub(r"<[^>]+>", "", text).strip().lower().replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


_ANCHORS: dict[str, frozenset[str]] = {}


def anchors(text: str) -> frozenset[str]:
    """Every fragment a document answers: its headings, and the anchors it writes.

    ⚠️ A repeated heading carries the host's `-1`, `-2` suffix, so a link to the
    second section of a title resolves and the first does not stand in for it.
    ⚠️ Both heading forms are read -- a `#` line, and a line underlined with `=`
    or `-` -- since a link into either is a link the host follows. A line inside
    the opening frontmatter is no heading, whatever follows it.

    ⛔ Cached, because one target is asked about once per link into it: uncached,
    this repository's own run spent 24 seconds slugging one surface again for
    each of its two thousand fragments. The cache is a plain mapping rather than
    `functools.lru_cache`, whose decorator the strict-typing gate cannot type.
    """
    cached = _ANCHORS.get(text)
    if cached is None:
        cached = _ANCHORS[text] = _anchors_of(text)
    return cached


def headings(text: str) -> list[tuple[int, int, str]]:
    """Every heading of a document: the line it starts on, its level, and its anchor.

    The line is counted from zero, and a heading underlined with `=` or `-`
    starts on the line above its underline. ⛔ **One derivation for the anchors
    a link is resolved against and the units a budget measures**, so a unit a
    baseline names by its anchor is the section a link to that anchor lands in.
    """
    inside, _open = fences(text)
    lines = text.splitlines()
    front: set[int] = set()
    if lines and lines[0].strip() == "---":
        for number, line in enumerate(lines[1:], 2):
            if line.strip() == "---":
                front.update(range(1, number + 1))
                break
    found: list[tuple[int, int, str]] = []
    seen: dict[str, int] = {}

    def add(start: int, level: int, title: str) -> None:
        base = slug(title)
        nth = seen.get(base, 0)
        seen[base] = nth + 1
        found.append((start, level, base if nth == 0 else f"{base}-{nth}"))

    for number, line in enumerate(lines, 1):
        if number in inside or number in front:
            continue
        heading = HEADING.match(line)
        if heading:
            add(number - 1, len(_group(heading, 1)), _group(heading, 2))
            continue
        above = lines[number - 2] if number > 1 else ""
        if UNDERLINE.match(line) and above.strip() and number - 1 not in inside \
                and number - 1 not in front and not HEADING.match(above) \
                and not UNDERLINE.match(above) \
                and not above.lstrip().startswith(("|", ">", "- ", "* ", "+ ")):
            add(number - 2, 1 if line.strip().startswith("=") else 2, above)
    return found


def _anchors_of(text: str) -> frozenset[str]:
    """`anchors`, uncached."""
    found = {anchor for _start, _level, anchor in headings(text)}
    blanked = SHOWN.sub(_blank, text)
    found.update(anchor.lower() for anchor in _findall(EXPLICIT_ANCHOR, blanked))
    return frozenset(found)


class _Row(TypedDict):
    may_name: list[str] | None
    derived_from: list[str]


class Row(_Row, total=False):
    """One document's row of the graph, as the checks read it."""

    named_as: str | None


class Diagrams(TypedDict):
    """The `box_diagrams` block, as the checks read it."""

    held: bool
    exempt: list[Block]


class Base(TypedDict):
    """What the budget is compared with, read at the ref the change merges into."""

    name: str
    # The budget the configuration at the base states, `None` where it states
    # none -- which makes this change's budget a seed (§ 38).
    budget: Block | None
    # Each baselined file's text at the base, `None` where it is not there.
    texts: dict[str, str | None]
    # What stopped the base being read. ⛔ Never read as a base stating no
    # budget: that would admit any seed against a base nobody looked at.
    unread: str | None


class Subject:
    """The governed documents, the graph and the lists, in memory.

    A copy is a copy: the plants below mutate it rather than the working tree, so
    a self-test leaves no file behind in the checkout it ran in.
    """

    def __init__(self, root: str, facet: Block, tracked: Iterable[str],
                 text: Mapping[str, str | Exception]) -> None:
        self.root = root
        self.files = _texts(facet.get("files"))
        self.entry_points = _texts(facet.get("entry_points"))
        self.rows: dict[str, Row] = {
            _text(row["document"]): {
                # ⛔ `None` is kept as `None`: it is a third state, the edge
                # this project does not enforce for that document, and a reader
                # that coerced it to `[]` would turn the strictest rule in the
                # facet on for a project that declared no graph at all.
                "may_name": (
                    None if row.get("may_name") is None
                    else _texts(row.get("may_name"))
                ),
                "derived_from": _texts(row.get("derived_from")),
                "named_as": _named_as(row.get("named_as")),
            }
            for row in _blocks(facet.get("graph"))
        }
        self.forbidden = [dict(entry) for entry in _blocks(facet.get("forbidden"))]
        self.quoted = [dict(entry) for entry in _blocks(facet.get("quoted"))]
        # ⛔ `None` where the project states no run length: the copy report is
        # then off, and no length is defaulted here (§ 38).
        copied = facet.get("copied_words")
        self.copied_words: int | None = (
            copied if isinstance(copied, int) and not isinstance(copied, bool) else None
        )
        # ⛔ Absent is `[]`: omitting the key exempts nothing, which is the
        # strict direction and the only one a default may take here (§ 38).
        self.exempt = _texts(facet.get("exempt_targets"))
        # ⛔ `None` where the project states no block, kept apart from a block
        # reading `held: false` only so a run can say which; both hold nothing.
        diagrams = _block(facet.get("box_diagrams"))
        self.box_diagrams: Diagrams | None = (
            None if facet.get("box_diagrams") is None
            else {
                "held": bool(diagrams.get("held")),
                "exempt": [dict(e) for e in _blocks(diagrams.get("exempt"))],
            }
        )
        # ⛔ `None` where the project states no budget: the run prints the
        # footprint and refuses no size (§ 38).
        self.budget: Block | None = (
            None if facet.get("budget") is None else _block(facet.get("budget"))
        )
        self.base: Base = {"name": "", "budget": None, "texts": {}, "unread": None}
        # What each always-loaded command printed, or what stopped it.
        self.printed: dict[str, str | Exception] = {}
        self.tracked = sorted(tracked)
        self.text = dict(text)

    @property
    def diagrams_held(self) -> bool:
        return bool(self.box_diagrams and self.box_diagrams["held"])

    @property
    def set_now(self) -> list[str]:
        """The tracked files the globs govern, which is the set every check is over."""
        return [path for path in self.tracked if governed(path, self.files)]

    def is_entry(self, path: str) -> bool:
        return any(glob_regex(glob).match(path) for glob in self.entry_points)

    @property
    def spellings(self) -> dict[str, str | None]:
        """Each document in the graph or the governed set, to how prose names it."""
        found: dict[str, str | None] = {path: None for path in self.set_now}
        for path, row in self.rows.items():
            found[path] = row.get("named_as")
        return found

    @property
    def enforced(self) -> list[str]:
        """The governed documents whose row states an enforced edge.

        ⛔ The two edge checks are over these and no others. Where there are none
        they return nothing, and the run says that no row restricts what a
        document may name -- a project that restricts none is a legitimate
        configuration, so what it is owed is the disclosure rather than a red.
        """
        return [
            path for path in self.set_now
            if path in self.rows and self.rows[path]["may_name"] is not None
        ]

    @property
    def unenforced(self) -> list[str]:
        """The governed documents whose row states `may_name: null`.

        ⛔ **A document with no row at all is not one of these**: its links are
        read from its text, and a run that called it unenforced would report a
        choice this project never stated.
        """
        return [
            path for path in self.set_now
            if path in self.rows and self.rows[path]["may_name"] is None
        ]

    @property
    def rowless(self) -> list[str]:
        return [path for path in self.set_now if path not in self.rows]

    @property
    def indexed(self) -> set[str]:
        """Every path a link may resolve to: each tracked file and each directory above one.

        ⛔ **The index and not the disk**, for the reason the governed set is read
        from it: a file nobody added is a link target the host does not serve.
        """
        found = set(self.tracked)
        for path in self.tracked:
            parts = path.split("/")[:-1]
            for depth in range(1, len(parts) + 1):
                found.add("/".join(parts[:depth]))
        return found

    def read(self, path: str) -> str | Exception:
        return self.text.get(path, FileNotFoundError("not in the index"))

    def read_target(self, path: str) -> str | Exception:
        """A link target's text: the governed set's copy, or the file itself.

        A markdown target the globs do not govern is still a target whose
        headings a fragment names, so it is read from the tree rather than held
        to nothing.
        """
        if path in self.text:
            return self.text[path]
        try:
            with open(os.path.join(self.root, path), encoding="utf-8") as handle:
                return handle.read()
        except (OSError, UnicodeDecodeError) as exc:
            return exc

    def copy(self) -> "Subject":
        clone = Subject.__new__(Subject)
        clone.root, clone.files = self.root, list(self.files)
        clone.entry_points = list(self.entry_points)
        clone.rows = {doc: row.copy() for doc, row in self.rows.items()}
        clone.forbidden = [dict(entry) for entry in self.forbidden]
        clone.quoted = [dict(entry) for entry in self.quoted]
        clone.copied_words = self.copied_words
        clone.exempt = list(self.exempt)
        clone.box_diagrams = (
            None if self.box_diagrams is None
            else {
                "held": self.box_diagrams["held"],
                "exempt": [dict(e) for e in self.box_diagrams["exempt"]],
            }
        )
        clone.budget = copy.deepcopy(self.budget)
        clone.base = copy.deepcopy(self.base)
        clone.printed = dict(self.printed)
        clone.tracked, clone.text = list(self.tracked), dict(self.text)
        return clone


def _named_as(value: Value) -> str | None:
    """A row's own spelling, `None` where it states none and the path is the spelling."""
    return value if isinstance(value, str) else None


def read_subject(root: str, facet: Block) -> Subject:
    """The subject read off one tree: the index, and each governed file's text."""
    out = subprocess.run(
        ["git", "-C", root, "ls-files"], capture_output=True, text=True,
    )
    tracked = sorted(path for path in out.stdout.split("\n") if path)
    files = _texts(facet.get("files"))
    text: dict[str, str | Exception] = {}
    for path in tracked:
        if not governed(path, files):
            continue
        try:
            with open(os.path.join(root, path), encoding="utf-8") as handle:
                text[path] = handle.read()
        except (OSError, UnicodeDecodeError) as exc:
            # ⛔ A tracked file missing from the tree, or one that is not text, is
            # a problem this check reports -- never a traceback out of the command
            # a workflow runs. A file deleted without `git rm` is the common one.
            text[path] = exc
    subject = Subject(root, facet, tracked, text)
    if subject.budget is not None:
        read_budget(subject, root)
    return subject


# --- the checks -------------------------------------------------------------


def check_the_governed_set_is_read_and_every_row_is_in_it(subject: Subject) -> list[str]:
    """The governed files that can be read, and each row's document among them.

    A governed document with no row is valid: its links are read from its text,
    and the reachability check is what reports one that nothing arrives at.
    """
    if not subject.set_now:
        return [
            "the globs this project states govern no tracked file, so every check "
            "here passes for a reason that has nothing to do with the documents. "
            f"The globs are {subject.files}; the index was read with `git ls-files`, "
            "so a document is governed only once it is indexed."
        ]
    problems: list[str] = []
    governed_now = set(subject.set_now)
    for path in sorted(governed_now):
        text = subject.read(path)
        if isinstance(text, Exception):
            problems.append(
                f"{path}: is governed and could not be read ({text}). A document the "
                "sweep cannot open is unheld, which is the one state this check may not "
                "report as green."
            )
    for document in sorted(subject.rows):
        if document not in governed_now:
            problems.append(
                f"{document}: has a row of `documents.graph` and is not a governed "
                "tracked file. Every assertion over a document that moved otherwise "
                "reports green, which is the same failure from the other side."
            )
        for source in subject.rows[document]["derived_from"]:
            if source not in governed_now and source not in subject.rows:
                problems.append(
                    f"{document}: its `derived_from` states {source!r}, which is not a "
                    "governed tracked file. Correct the path, or take the entry out of the row."
                )
    return problems


def check_a_document_names_only_what_its_row_allows(subject: Subject) -> list[str]:
    """The enforced edge, in the direction a filename appearing is the defect.

    ⛔ An empty row may name nothing at all, and that is where the teeth are: a
    filename in such a document is an edge running the wrong way.
    """
    problems: list[str] = []
    documents = subject.spellings
    for path in subject.enforced:
        text = subject.read(path)
        if isinstance(text, Exception):
            continue
        allowed = set(subject.rows[path]["may_name"] or ())
        for named in sorted(names(text, path, documents) - allowed):
            problems.append(
                f"{path}: names {named!r}, which its `may_name` row does not allow"
                + (
                    " -- and that row is empty, so this document may name no other "
                    "document at all."
                    if not allowed
                    else f". It may name: {sorted(allowed)}."
                )
            )
    return problems


def check_a_row_names_only_edges_the_text_carries(subject: Subject) -> list[str]:
    """The enforced edge, in the direction nothing else reports.

    ⛔ Held because one direction is half a check: without this, a row stating an
    edge the text has dropped stays green for ever, and the graph goes on being
    read as the document's own contents.
    """
    problems: list[str] = []
    documents = subject.spellings
    for path in subject.enforced:
        text = subject.read(path)
        if isinstance(text, Exception):
            continue
        carried = names(text, path, documents)
        for named in subject.rows[path]["may_name"] or ():
            if named not in carried:
                problems.append(
                    f"{path}: its `may_name` row states {named!r} and the text does not "
                    "name it. A row's edge the document dropped is a graph that no longer "
                    "describes the documents -- delete the edge, or restore the reference."
                )
    return problems


def check_every_document_is_reachable(subject: Subject) -> list[str]:
    """Reachability from an entry point, which no per-file check can see.

    ⛔ Entry points are a **list** rather than one root, because a document
    addressed by name from outside the prose is arrived at without any document
    naming it -- a role carrier loaded by a harness, for one.
    """
    rowless = subject.rowless
    held = subject.set_now if subject.enforced else rowless
    if not held:
        return []
    governed_now, documents = subject.set_now, subject.spellings
    reached: set[str] = set()
    frontier: list[str] = []
    for path in governed_now:
        if subject.is_entry(path):
            reached.add(path)
            frontier.append(path)
    while frontier:
        path = frontier.pop()
        row = subject.rows.get(path)
        edges: Iterable[str] = (row["may_name"] if row else None) or ()
        if rowless and (row is None or row["may_name"] is None):
            text = subject.read(path)
            edges = () if isinstance(text, Exception) else arrived_at(text, path, documents)
        for named in edges:
            if named not in reached:
                reached.add(named)
                frontier.append(named)
    problems: list[str] = []
    if not reached:
        problems.append(
            f"no governed document matches an entry point. The entry points are "
            f"{subject.entry_points}, so nothing is a starting place and every document "
            "below is unreachable for that one reason."
        )
    for path in held:
        if path not in reached:
            problems.append(
                f"{path}: is governed and no entry point reaches it by a link or a name a "
                "reader sees. A document nothing names and nothing addresses is a document "
                "no reader arrives at -- have something name it, or state it as an entry "
                "point and "
                "say why it is one."
            )
    return problems


def held_by(entry: Block,
            governed_now: list[str]) -> tuple[list[str], list[tuple[str, str, str]]]:
    """The governed documents one forbidding entry holds, and its globs that match nothing.

    ⛔ An entry stating neither `covers` nor `exempt` holds every governed
    document, which is the only default. ⚠️ An exemption is judged against what
    the entry would otherwise hold rather than against the whole governed set,
    so an exempt glob outside `covers` is reported rather than read as an
    exemption that did its job.
    """
    stale: list[tuple[str, str, str]] = []
    covers = entry.get("covers")
    if covers is None:
        candidates = list(governed_now)
    else:
        candidates = []
        for at, glob in enumerate(_texts(covers)):
            matched = [path for path in governed_now if glob_regex(glob).match(path)]
            if not matched:
                stale.append((f"covers[{at}]", glob, "no governed document"))
            candidates.extend(path for path in matched if path not in candidates)
    held = list(candidates)
    for at, item in enumerate(_blocks(entry.get("exempt"))):
        glob = _text(item.get("glob"))
        matched = [path for path in candidates if glob_regex(glob).match(path)]
        if not matched:
            stale.append((f"exempt[{at}].glob", glob, "no document this entry holds"))
        held = [path for path in held if path not in matched]
    # ⛔ Every glob may match and the entry still hold nothing, where its
    # exemptions take out all it covers -- the same scope holding nothing,
    # reached through globs each of which is live.
    if candidates and not held:
        globs = ", ".join(str(item.get("glob")) for item in _blocks(entry.get("exempt")))
        stale.append(("exempt", globs, "every document this entry would hold"))
    return sorted(held), stale


def check_every_link_resolves(subject: Subject) -> list[str]:
    """Every relative link in a governed document reaching something the index holds.

    ⛔ Computed: the target is resolved against the index and the fragment
    against the target's own headings, so no reword of the link text reaches it.
    ⛔ **An address outside the repository is not fetched** -- it names a host
    this check has no business asking, and a network read would make the verdict
    a fact about the day it ran. ⚠️ Two fragments are accepted unresolved: a line
    range, which the host answers and no heading carries, and one on a file that
    is not markdown, which has no headings to hold it to.
    """
    problems: list[str] = []
    present = subject.indexed
    for path in subject.set_now:
        text = subject.read(path)
        if isinstance(text, Exception):
            continue
        for number, destination in links(text):
            if not destination or ABSOLUTE.match(destination) \
                    or destination.startswith("//"):
                continue
            resolved, fragment = resolved_link(path, destination)
            where = f"{path}:{number}: links to {destination!r}"
            # ⚠️ A link climbing out of the repository needs no arm of its own:
            # it resolves to a `../` path no index holds, and is reported below.
            # ⚠️ A link to an exempt directory itself is exempt: `site/**`
            # covers `site/`, which is the directory a generated index sits in.
            if resolved == "." or governed(resolved, subject.exempt) \
                    or governed(resolved + "/", subject.exempt):
                continue
            if resolved not in present:
                problems.append(
                    f"{where}, which resolves to {resolved!r}, and the index holds no file "
                    "or directory there. Restore the target, correct the link, or -- for a "
                    "file the build generates -- exempt it in `documents.exempt_targets`."
                )
                continue
            if not fragment or A_LINE_RANGE.match(fragment) \
                    or not resolved.lower().endswith(MARKDOWN):
                continue
            body = subject.read_target(resolved)
            if isinstance(body, Exception):
                problems.append(
                    f"{where}, and {resolved!r} could not be read ({body}), so whether it "
                    f"carries {fragment!r} is unanswered rather than passed."
                )
                continue
            if fragment.lower() not in anchors(body):
                problems.append(
                    f"{where}, and {resolved!r} carries no heading or anchor whose slug is "
                    f"{fragment!r}. A heading renamed or removed leaves every link into it "
                    "landing at the top of the document."
                )
    return problems


def check_no_forbidden_name_appears(subject: Subject) -> list[str]:
    """The forbidding kind, over the governed set, each entry as the project wrote it."""
    problems: list[str] = []
    for index, entry in enumerate(subject.forbidden):
        pattern = _text(entry.get("pattern"))
        try:
            compiled = re.compile(pattern)
        except re.error as exc:
            # ⛔ A pattern that cannot be evaluated is reported rather than
            # treated as matching nothing: that is how a typo becomes an
            # assertion that can never fail again.
            problems.append(
                f"documents.forbidden[{index}]: {pattern!r} is not a usable expression "
                f"({exc}), so this check could not be evaluated at all. A pattern that "
                "does not compile is never *no match*."
            )
            continue
        held, stale = held_by(entry, subject.set_now)
        for where, glob, what in stale:
            problems.append(
                f"documents.forbidden[{index}].{where}: {glob!r} matches {what}, so "
                "this scope holds nothing it says it holds. A scope that went stale "
                "when a file moved is never read as the entry having nothing to find."
            )
        for path in held:
            text = subject.read(path)
            if isinstance(text, Exception):
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if compiled.search(line):
                    problems.append(
                        f"{path}:{number}: carries {pattern!r}, which this project "
                        f"forbids: {' '.join(str(entry.get('reason')).split())}"
                    )
    return problems


def delimiters(line: str) -> int:
    """The cell delimiters in a row, which is every `|` the table's own grammar reads.

    ⛔ **An escaped `\\|` is one character of a cell and not a delimiter**, and
    this is the arm the obvious count gets wrong. ⚠️ **Measured on this
    repository's own decision record, on this check's first real run**: a ruling
    whose cell carries `` `high \\| medium \\| low` `` was reported as a row with
    two cells too many, while the document renders exactly as its author wrote
    it. Counting the raw character is the defect.

    ⚠️ A doubled backslash is a literal backslash, so the pipe after it *is* a
    delimiter -- counted by consuming the escape rather than by looking back one
    character, which is what makes that case come out right.
    """
    found, index = 0, 0
    while index < len(line):
        char = line[index]
        if char == "\\":
            index += 2
            continue
        if char == "|":
            found += 1
        index += 1
    return found


def cells(line: str) -> int:
    """The cells a row carries, with the optional closing delimiter discounted.

    ⛔ **The closing `|` is optional in the format and a raw delimiter count
    treats it as a cell.** ⚠️ Measured: a table whose last row is written
    `| one | two` -- two cells, no closing delimiter -- was reported ragged
    against the rows above it, while a renderer reads the two forms
    identically. ⚠️ Whether the last character *is* a delimiter is asked by
    counting rather than by looking at it, so a row ending in an escaped `\\|`
    is not discounted.
    """
    found = delimiters(line)
    if line.endswith("|") and found > delimiters(line[:-1]):
        return found - 1
    return found


def _tables(text: str, inside: frozenset[int]) -> list[list[tuple[int, str]]]:
    """Every run of consecutive pipe lines outside a fence, each as [(number, line)]."""
    runs: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), 1):
        if number in inside:
            continue
        if line.lstrip().startswith("|"):
            current.append((number, line.rstrip()))
            continue
        if current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    return runs


def check_a_table_keeps_its_shape(subject: Subject) -> list[str]:
    """Every row of a table carrying the same number of cells.

    ⛔ Computed, and the kind is the point: a row short of a cell renders with
    every value after the gap under the wrong column, which no forbidding check
    could express -- there is nothing to ban.
    """
    problems: list[str] = []
    for path in subject.set_now:
        text = subject.read(path)
        if isinstance(text, Exception):
            continue
        inside, _open = fences(text)
        for run in _tables(text, inside):
            # ⛔ A run of one line has nothing to compare, so the shape check is
            # silent about it and the **block** check is what reports it: a lone
            # line of pipes carries no delimiter row. ⚠️ Its plant is therefore
            # in that check and not here, which is where the first form of this
            # file put a green-side plant that no mutation of this guard decided.
            if len(run) < 2:
                continue
            widths = {cells(line) for _n, line in run}
            if len(widths) != 1:
                problems.append(
                    f"{path}:{run[0][0]}-{run[-1][0]}: the rows of this table carry "
                    f"{sorted(widths)} cell delimiters. A row short of a cell takes the "
                    "next column's value, and the table reads as consistent."
                )
    return problems


def check_a_table_row_keeps_its_table(subject: Subject) -> list[str]:
    """A line of pipes that is a paragraph, which is the measured hole.

    ⚠️ Measured on this repository: a ruling appended after the blank line that
    ends a table was answered `<p>| 32 | … |</p>` by the host's own renderer
    while every check over that document was green -- each of them holding a
    line, or holding the document against the surface, and none its blocks.

    ⛔ The defect is the **absence** of a delimiter row under a line that begins
    a table, so there is no name and no pattern to forbid: this is the kind a
    forbidding check cannot express.
    """
    problems: list[str] = []
    for path in subject.set_now:
        text = subject.read(path)
        if isinstance(text, Exception):
            continue
        inside, _open = fences(text)
        for run in _tables(text, inside):
            if any(DELIMITER.match(line) for _n, line in run):
                continue
            problems.append(
                f"{path}:{run[0][0]}" + (f"-{run[-1][0]}" if len(run) > 1 else "")
                + ": this run of pipe lines carries no delimiter row, so a renderer "
                "reads it as a paragraph with its pipes showing rather than as a table. "
                "A row separated from its own table by a blank line is the measured case."
            )
    return problems


def check_no_document_leaves_a_fence_open(subject: Subject) -> list[str]:
    """An unclosed fence, which stops every check after it seeing prose at all."""
    problems: list[str] = []
    for path in subject.set_now:
        text = subject.read(path)
        if isinstance(text, Exception):
            continue
        _inside, open_at = fences(text)
        if open_at:
            number, delim = open_at
            problems.append(
                f"{path}:{number}: opens a {delim!r} fence that never closes, so every "
                "line after it is read as code -- by a renderer, and by every check over "
                "this document that skips fenced lines."
            )
    return problems


def check_a_quoted_sentence_is_still_in_its_document(subject: Subject) -> list[str]:
    """The kind that does not work, performed as the project configured it.

    ⛔ Its warning is emitted on every run whatever this returns, by
    `warnings` below: what a project is owed here is the disclosure, not a
    refusal to run the check it asked for.
    """
    problems: list[str] = []
    for index, entry in enumerate(subject.quoted):
        document, sentence = entry.get("document"), _text(entry.get("sentence"))
        text = subject.read(_text(document))
        if isinstance(text, Exception):
            problems.append(
                f"documents.quoted[{index}]: {document!r} could not be read ({text}), so "
                "the sentence quoted against it was compared with nothing."
            )
            continue
        # ⛔ **Both sides flattened, because a document is hard-wrapped.** ⚠️
        # Measured on this very facet: a sentence present in a document that
        # wraps at a stated column spans a line break, so a raw substring test
        # reports it missing -- which this kind then reads as the claim having
        # been reworded away. A quoting check that cannot find a sentence that
        # is there is worse than the kind's own failure modes.
        if flat(sentence) not in flat(text):
            problems.append(
                f"{document}: no longer carries the quoted sentence "
                f"{sentence[:60]!r}. ⚠️ Read this as the kind says: the document may have "
                "been reworded without the claim changing, in which case the entry is "
                "what is wrong."
            )
    return problems


# --- box diagrams ------------------------------------------------------------
#
# ⛔ The arms of a box-drawing character are read off its **Unicode name** and
# never tabulated: the block names every character by the directions it reaches
# -- `BOX DRAWINGS LIGHT DOWN AND RIGHT`, `... VERTICAL AND HORIZONTAL`,
# `... DOWN SINGLE AND RIGHT DOUBLE` -- so the light, heavy, double, arc and
# mixed forms are one rule, and a table here would be a second statement of the
# block free to disagree with it.

ARM_WORDS = {
    "UP": {"up"}, "DOWN": {"down"}, "LEFT": {"left"}, "RIGHT": {"right"},
    "VERTICAL": {"up", "down"}, "HORIZONTAL": {"left", "right"},
}
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}
STEP = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}


def arms(char: str) -> frozenset[str]:
    """The directions a character reaches, empty for anything that is not a line.

    ⚠️ An arrowhead is outside the block and carries no arm, so it reads as text:
    a tip touching a junction and a tail leaving one are each drawn correctly,
    and no direction an arrowhead could be given would tell them apart.
    """
    if not "\u2500" <= char <= "\u257f":
        return frozenset()
    found: set[str] = set()
    for word in unicodedata.name(char, "").split():
        found |= ARM_WORDS.get(word, set())
    return frozenset(found)


def is_junction(char: str) -> bool:
    """A corner, a tee or a cross: a box character reaching both ways at once.

    ⛔ **Only these are held.** A straight run and a half line may end where the
    drawing does -- a tree listing's `├── name` ends every horizontal run in a
    space -- while a corner's arm meeting nothing is the misalignment itself.
    """
    found = arms(char)
    return bool(found & {"up", "down"}) and bool(found & {"left", "right"})


def width(char: str) -> int:
    """A character's display width: two where East Asian wide, none where it marks.

    ⛔ **Display width and not code points**, which is the whole of why a box
    that looks aligned in its author's editor is not: a wide character takes two
    columns, so a row carrying one is one column longer on screen per character
    than its code point count says.

    ⚠️ An ambiguous-width character -- `→`, `▶`, the box characters themselves --
    counts one, as a terminal outside an East Asian locale draws it.
    """
    if unicodedata.combining(char) or unicodedata.category(char) in ("Mn", "Me", "Cf"):
        return 0
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return 2
    return 1


def grid(line: str) -> dict[int, str]:
    """Each display column of a line, to the character drawn there.

    The second column of a wide character maps to `""`, which carries no arm: a
    junction whose arm lands on half of a wide character meets nothing.
    """
    cells: dict[int, str] = {}
    column = 0
    for char in line:
        if char == "\t":
            column += 8 - column % 8
            continue
        size = width(char)
        if size == 0:
            continue
        cells[column] = char
        for extra in range(1, size):
            cells[column + extra] = ""
        column += size
    return cells


def diagram_blocks(text: str) -> list[list[tuple[int, str]]]:
    """Every fenced block carrying a box-drawing character, as [(number, line)].

    ⛔ **Fenced, and carrying one at all**: a block drawn in ASCII is not read,
    and neither is a box character in running prose -- each is outside what the
    rule is about rather than a diagram that passed.

    ⛔ **The blocks are the runs of `fences`'s own lines**, never a second scan:
    which delimiter closes which is that function's rule, and a copy of it here
    would be free to disagree about a nested example. Two blocks are told apart
    by the delimiter lines between them, which `fences` leaves out.
    """
    inside, _open = fences(text)
    lines = text.splitlines()
    blocks: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    for number in sorted(inside):
        if current and number != current[-1][0] + 1:
            blocks.append(current)
            current = []
        current.append((number, lines[number - 1]))
    if current:
        blocks.append(current)
    return [
        block for block in blocks
        if any(arms(char) for _n, line in block for char in line)
    ]


def misalignments(
    block: list[tuple[int, str]],
) -> list[tuple[int, int, str, str, str | None]]:
    """Each junction arm in one block that meets no opposite arm, as (line, column, arm, met)."""
    rows = [grid(line) for _n, line in block]
    found: list[tuple[int, int, str, str, str | None]] = []
    for index, cells in enumerate(rows):
        for column, char in sorted(cells.items()):
            if not char or not is_junction(char):
                continue
            for arm in sorted(arms(char)):
                d_row, d_col = STEP[arm]
                at = index + d_row
                met = rows[at].get(column + d_col, " ") if 0 <= at < len(rows) else None
                if not meets_nothing(met, arm):
                    continue
                found.append((block[index][0], column + 1, char, arm, met))
    return found


def meets_nothing(met: str | None, arm: str) -> bool:
    """Whether what a junction's arm lands on leaves that arm drawn to nothing.

    ⛔ **Text is a label and not a defect.** ⚠️ The measured case is `tree`'s own
    output, which puts each nested `└` under the first letter of its parent's
    name and the first `├` under the root's: read strictly, every listing it
    prints is red. What is a misalignment is the arm landing on a space, past
    the block's edge, on either column of a wide character -- where a box drawn
    by code point count puts its corner -- or on a line that does not reach back.
    """
    if met is None or met == "" or met == " ":
        return True
    # ⛔ **Either column of a wide character, and not only its second.** ⚠️
    # Measured on this check's own plant: a box drawn by code point count around
    # two wide characters puts its corner over the *first* column of the second
    # one, which the text arm below then read as a label -- so the one defect
    # display width exists to find went green. A listing that names a file in
    # wide characters and draws a line to it is the cost, and `exempt` is where
    # such a block is named.
    if width(met) == 2:
        return True
    reached = arms(met)
    if reached:
        return OPPOSITE[arm] not in reached
    return False


def check_a_box_diagram_keeps_its_edges(subject: Subject) -> list[str]:
    """Every junction of a box diagram meeting what it was drawn to, where held.

    ⛔ Computed: the defect is an arm meeting nothing, which has no name to
    forbid. Columns are display columns, and a red names the junction's line.
    """
    diagrams = subject.box_diagrams
    if not subject.diagrams_held or diagrams is None:
        return []
    problems: list[str] = []
    exemptions: list[tuple[int, Block, re.Pattern[str]]] = []
    for index, entry in enumerate(diagrams["exempt"]):
        try:
            exemptions.append((index, entry, re.compile(_text(entry.get("block")))))
        except re.error as exc:
            problems.append(
                f"documents.box_diagrams.exempt[{index}]: {entry.get('block')!r} is not "
                f"a usable expression ({exc}), so this exemption could not be evaluated. "
                "An exemption that does not compile is never *matches nothing*."
            )
    used: set[int] = set()
    for path in subject.set_now:
        text = subject.read(path)
        if isinstance(text, Exception):
            continue
        for block in diagram_blocks(text):
            body = "\n".join(line for _n, line in block)
            exempted = [
                index for index, entry, compiled in exemptions
                if entry.get("document") == path and compiled.search(body)
            ]
            if exempted:
                used.update(exempted)
                continue
            for number, column, char, arm, met in misalignments(block):
                what = (
                    "the edge of the block" if met is None
                    else "half of a wide character" if met == ""
                    else f"{met!r}"
                )
                problems.append(
                    f"{path}:{number}: the {char!r} at display column {column} reaches "
                    f"{arm} and meets {what}, which carries no arm back -- an edge or "
                    "corner of this diagram does not line up."
                )
    for index, entry, _compiled in exemptions:
        if index not in used:
            problems.append(
                f"documents.box_diagrams.exempt[{index}]: matches no diagram in "
                f"{entry.get('document')!r}. An exemption that outlived its diagram "
                "silently covers whatever is drawn there next -- remove it, or correct "
                "the expression."
            )
    return problems



# --- the budget (§ 38 → A document's size, held against a budget) -----------
#
# ⛔ **No size is written below.** Every target, ceiling and estimate is read off
# `documents.budget`, and the suite asserts that none of the functions named in
# `BUDGET_FUNCTIONS` carries a numeric literal: a number here would be a
# judgement copied out of the configuration that states it.


class Unreadable(Exception):
    """A base, a file or a command the budget needed and could not read."""


# Where the base comes from when the run states none: the claim carrier's
# derivation, set below the sentinel here and written in by `render`.
DERIVE_BASE: Optional[Callable[[str], str]] = None

# How the budget at a base is read. `None` in a rendered copy, which reads its
# own text at the base, since its facet is rendered into it; the toolkit's own
# copy reads the configuration at the base below the sentinel.
BUDGET_AT: Optional[Callable[[str, str], Optional[Block]]] = None


def _git(root: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True,
                          check=False)


def integration(root: str) -> str:
    """The branch this change is against: the event's, else the derivation's."""
    stated = os.environ.get("GITHUB_BASE_REF")
    if stated:
        return stated[len("refs/heads/"):] if stated.startswith("refs/heads/") else stated
    if DERIVE_BASE is None:
        raise Unreadable(
            "this run states no base branch (`GITHUB_BASE_REF`) and this copy carries no "
            "derivation of one, so whether the change raises a ceiling is unread; run the "
            "install step again, which writes one into the copy"
        )
    try:
        return DERIVE_BASE(root)
    except Exception as exc:  # the carrier names what it could not derive
        raise Unreadable(f"the integration branch could not be derived: {exc}") from exc


def merge_base(root: str, branch: str) -> str:
    """The merge base with that branch, which may be the head itself after a merge."""
    for ref in (f"origin/{branch}", branch):
        if _git(root, "rev-parse", "--verify", "--quiet", ref).returncode != 0:
            continue
        found = _git(root, "merge-base", ref, "HEAD")
        if found.returncode == 0 and found.stdout.strip():
            return found.stdout.strip()
    raise Unreadable(
        f"no merge base against `{branch}` could be found. In a run, fetch the history "
        "with depth 0; by hand, fetch the remote"
    )


def shown_at(root: str, base: str, path: str) -> str | None:
    """A file's text at the base, `None` where the base does not carry it."""
    # ⛔ `./`, so the path is read relative to `root` as `git ls-files` listed
    # it there, and not relative to the top of the repository.
    if _git(root, "cat-file", "-e", f"{base}:./{path}").returncode != 0:
        return None
    shown = _git(root, "show", f"{base}:./{path}")
    if shown.returncode != 0:
        raise Unreadable(f"{path} at {base} could not be read: {shown.stderr.strip()}")
    return shown.stdout


def rendered_budget_at(root: str, base: str) -> Optional[Block]:
    """The budget a rendered copy held at the base: its own `STATED`, read there.

    ⛔ The copy and not the configuration, since the checkout of an adopting
    repository holds this file and the documents and nothing else. A base that
    does not carry the copy states no budget.
    """
    here = os.path.realpath(__file__)
    top = _git(os.path.dirname(here), "rev-parse", "--show-toplevel").stdout.strip()
    if not top:
        raise Unreadable("this copy is not inside a repository, so its base is unread")
    text = shown_at(top, base, os.path.relpath(here, top).replace(os.sep, "/"))
    if text is None:
        return None
    for node in ast.parse(text).body:
        target = node.targets[0] if isinstance(node, ast.Assign) else (
            node.target if isinstance(node, ast.AnnAssign) else None)
        value = node.value if isinstance(node, (ast.Assign, ast.AnnAssign)) else None
        if isinstance(target, ast.Name) and target.id == "STATED" and value is not None:
            stated: object = ast.literal_eval(value)
            if isinstance(stated, dict):
                facet = _block(_block(stated).get("facet"))
                return None if facet.get("budget") is None else _block(facet.get("budget"))
    return None


def split_front(text: str) -> tuple[str, str]:
    """A file's leading frontmatter block and the body after it."""
    lines = text.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        for number, line in enumerate(lines[1:], 1):
            if line.strip() == "---":
                return "".join(lines[:number + 1]), "".join(lines[number + 1:])
    return "", text


def size_of(text: str, per_token: int) -> tuple[int, int]:
    """Lines, and characters divided by the configured estimate, rounded down."""
    return len(text.splitlines()), len(text) // per_token


# The heading levels a unit is cut at: `##` and `###`.
UNIT_LEVELS = frozenset({2, 3})
# The level a rules file's units are named at, where a move to a file read on demand is proposed.
UNIT_LEVELS_TOP = min(UNIT_LEVELS)


def units(body: str) -> dict[str, str]:
    """Each `##` and `###` unit of a body, by its anchor, to its own text.

    A unit's own text runs from its heading to the next heading at level three
    or above, so a `####` below it is its own and a `###` below a `##` is not.
    """
    lines = body.splitlines(keepends=True)
    found = headings(body)
    out: dict[str, str] = {}
    for index, (start, level, anchor) in enumerate(found):
        if level not in UNIT_LEVELS:
            continue
        end = next((later for later, depth, _a in found[index + 1:]
                    if depth <= max(UNIT_LEVELS)), len(lines))
        out[anchor] = "".join(lines[start:end])
    return out


def _sizes(entry: Block, lines_key: str, tokens_key: str) -> tuple[int | None, int | None]:
    def one(key: str) -> int | None:
        value = entry.get(key)
        return value if isinstance(value, int) and not isinstance(value, bool) else None
    return one(lines_key), one(tokens_key)


def _over(size: tuple[int, int], limit: tuple[int | None, int | None]) -> bool:
    return any(bound is not None and measured > bound
               for measured, bound in zip(size, limit))


def _shown(limit: tuple[int | None, int | None]) -> str:
    lines, tokens = limit
    return (f"{'-' if lines is None else lines} lines / "
            f"{'-' if tokens is None else tokens} tokens")


def _named(path: str, unit: str | None) -> str:
    return path if unit is None else f"{path}#{unit}"


def _in_order(named: tuple[str, str | None]) -> tuple[str, str]:
    return named[0], named[1] or ""


def _entries(budget: Block | None) -> dict[tuple[str, str | None], Block]:
    found: dict[tuple[str, str | None], Block] = {}
    for entry in _blocks((budget or {}).get("baseline")):
        unit = entry.get("unit")
        found[(_text(entry.get("file")), unit if isinstance(unit, str) else None)] = entry
    return found


def _budgeted(subject: Subject) -> list[tuple[str, str | None, tuple[int, int],
                                              tuple[int | None, int | None]]]:
    """Every file and unit a class holds: its name, its size and its target."""
    budget = _block(subject.budget)
    per_token = budget.get("chars_per_token")
    if not isinstance(per_token, int) or isinstance(per_token, bool) or per_token < 1:
        raise Unreadable("`chars_per_token` is not a whole number above zero")
    measured: list[tuple[str, str | None, tuple[int, int], tuple[int | None, int | None]]] = []
    for held in _blocks(budget.get("classes")):
        whole = _sizes(held, "lines", "tokens")
        part = _sizes(held, "unit_lines", "unit_tokens")
        for path in subject.tracked:
            if not governed(path, _texts(held.get("files"))):
                continue
            text = subject.read(path)
            if isinstance(text, Exception):
                raise Unreadable(f"{path} could not be read: {text}")
            body = split_front(text)[1]
            if whole != (None, None):
                measured.append((path, None, size_of(body, per_token), whole))
            if part != (None, None):
                for anchor, own in units(body).items():
                    measured.append((path, anchor, size_of(own, per_token), part))
    return measured


def _on_a_match(text: str) -> bool:
    """Whether a rules file's frontmatter states `paths`, so the harness loads it on a match."""
    return any(line.split(":")[0].strip() == "paths" for line in split_front(text)[0].splitlines()
               if line[:1] not in (" ", "\t", "-"))


def _imports(path: str, text: str) -> list[str]:
    """Each file an `@` import of a rules file names, outside fences and code spans.

    Resolved relative to the importing file, as the harness resolves it (§ 38).
    """
    inside, _open = fences(text)
    found: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        if number in inside:
            continue
        for match in IMPORT.finditer(CODE_SPAN.sub("", line)):
            named = _group(match, 1).rstrip(".")
            found.append(posixpath.normpath(posixpath.join(posixpath.dirname(path), named)))
    return found


def _rule(subject: Subject, path: str, seen: list[str]) -> tuple[int, list[str]]:
    """A rules file's characters with every tracked file its imports reach, and those files.

    ⛔ An import is counted toward the file that imports it, once in the whole total, whatever
    the depth: the harness loads it with that file and loads no file twice. A file already in
    `seen`, another rules file's import or a rules file of its own, is not counted again. An
    import naming no tracked file is not counted.
    """
    total, queue = 0, [path]
    counted: list[str] = []
    while queue:
        one = queue.pop(0)
        if one in seen or one not in subject.tracked:
            continue
        seen.append(one)
        text = subject.read_target(one)
        if isinstance(text, Exception):
            raise Unreadable(f"{one} could not be read: {text}")
        counted.append(one)
        total += len(text)
        queue.extend(_imports(one, text))
    return total, counted


def _rules(subject: Subject) -> list[tuple[str, int, list[str]]]:
    """Each rules file the harness loads whole: its path, characters and the imports counted."""
    loaded = _block(_block(subject.budget).get("always_loaded"))
    found: list[tuple[str, int, list[str]]] = []
    seen: list[str] = []
    for path in subject.tracked:
        if not governed(path, _texts(loaded.get("rules"))):
            continue
        text = subject.read_target(path)
        if isinstance(text, Exception):
            raise Unreadable(f"{path} could not be read: {text}")
        if _on_a_match(text) or path in seen:
            continue
        size, counted = _rule(subject, path, seen)
        found.append((path, size, counted[1:]))
    return found


def _largest_first(unit: tuple[str, int]) -> int:
    return -unit[1]


def _largest_rule_first(rule: tuple[str, int, list[str]]) -> int:
    return -rule[1]


def _sections(text: str) -> list[tuple[str, int]]:
    """Each `##` unit of a rules file with its characters, the largest first."""
    body = split_front(text)[1]
    lines = body.splitlines(keepends=True)
    found = headings(body)
    out: list[tuple[str, int]] = []
    for index, (start, level, anchor) in enumerate(found):
        if level != UNIT_LEVELS_TOP:
            continue
        end = next((later for later, depth, _a in found[index + 1:]
                    if depth <= UNIT_LEVELS_TOP), len(lines))
        out.append((anchor, len("".join(lines[start:end]))))
    return sorted(out, key=_largest_first)


def _to_move(subject: Subject, excess: int) -> list[str]:
    """Each rules file's size and the largest `##` units whose move covers an excess in tokens.

    ⛔ The units named are the fewest, largest first, that bring the total back by the excess,
    so no count of them is written here (§ 38).
    """
    per_token = _block(subject.budget).get("chars_per_token")
    per = per_token if isinstance(per_token, int) and per_token > 0 else 1
    said: list[str] = []
    try:
        rules = _rules(subject)
    except Unreadable:
        return said
    for path, size, _counted in sorted(rules, key=_largest_rule_first):
        text = subject.read_target(path)
        units_named: list[str] = []
        covered = 0
        for anchor, chars in _sections(text if isinstance(text, str) else ""):
            if covered // per >= excess:
                break
            units_named.append(f"{anchor} {chars // per}")
            covered += chars
        said.append(f"{path} is {size // per} tokens; its largest `##` units: "
                    + (", ".join(units_named) or "none")
                    + f". Move them into files read on demand, each with a line in {path} "
                    "saying when to read it")
    return said


def _loaded(subject: Subject) -> tuple[int, list[str]]:
    """The always-loaded total in characters, and each part making it up."""
    loaded = _block(_block(subject.budget).get("always_loaded"))
    total, parts = 0, []
    for path, size, counted in _rules(subject):
        total += size
        parts.append(f"{path} {size}" + (f" (with {', '.join(counted)})" if counted else ""))
    for path in subject.tracked:
        if governed(path, _texts(loaded.get("frontmatter"))):
            text = subject.read(path)
            if isinstance(text, Exception):
                raise Unreadable(f"{path} could not be read: {text}")
            front = split_front(text)[0]
            total += len(front)
            parts.append(f"{path} {len(front)}")
    for entry in _blocks(loaded.get("commands")):
        command = _text(entry.get("command"))
        printed = subject.printed.get(command, Unreadable("it was never run"))
        if isinstance(printed, Exception):
            raise Unreadable(f"`{command}` could not be read: {printed}")
        total += len(printed)
        parts.append(f"`{command}` {len(printed)}")
    return total, parts


def _sizes_read(subject: Subject) -> list[tuple[bool, str]]:
    """Each budget finding, `True` where it is a red and `False` where it is a recommendation.

    ⛔ A size above a target or a ceiling is recommended and never refused, so a target can
    never force an instruction out of a document (§ 38). What stays red is not a size: input
    that could not be read, a file two classes match, a governed document no class holds.
    """
    if subject.budget is None:
        return []
    try:
        measured = _budgeted(subject)
    except Unreadable as exc:
        return [(True, f"the budget could not be read: {exc}. ⛔ Never read as within "
                       "budget (§ 38).")]
    problems: list[tuple[bool, str]] = []
    entries = _entries(subject.budget)
    claimed: dict[tuple[str, str | None], int] = {}
    for path, unit, _size, _target in measured:
        claimed[(path, unit)] = claimed.get((path, unit), 0) + 1
    for path in sorted({path for (path, _unit), count in claimed.items() if count > 1}):
        problems.append((True, f"{path} is matched by more than one class, so which target "
                         "holds it is the order they are written in. Narrow a class's "
                         "`files`."))
    for path, unit, size, target in measured:
        entry = entries.get((path, unit))
        name = _named(path, unit)
        if entry is None:
            if _over(size, target):
                problems.append((False, f"{name} is {_shown(size)}, above its target of "
                                 f"{_shown(target)}, and the baseline names no ceiling for "
                                 "it."))
            continue
        ceiling = _sizes(entry, "lines", "tokens")
        if _over(size, ceiling):
            problems.append((False, f"{name} is {_shown(size)}, above its ceiling of "
                             f"{_shown(ceiling)} (target {_shown(target)})."))
        elif not _over(size, target):
            problems.append((False, f"{name} is {_shown(size)}, within its target of "
                             f"{_shown(target)}, so its entry can come off the baseline."))
    held = {(path, unit) for path, unit, _size, _target in measured}
    globs = [_texts(one.get("files")) for one in _blocks(_block(subject.budget).get("classes"))]
    # ⛔ A budget stating no class holds the always-loaded total alone, so no document is
    # reported for want of one (§ 38).
    for path in (subject.set_now if "classes" in _block(subject.budget) else []):
        if not any(governed(path, files) for files in globs):
            problems.append((True, f"{path} is a governed document and no class of the budget "
                             "holds it, so it has no target. Add it to a class's `files`."))
    for key in sorted(entries, key=_in_order):
        if key not in held:
            problems.append((False, f"the baseline names {_named(*key)}, which no class holds "
                             "to a target: the file or the heading is gone, or its class "
                             "states no target of that kind. The entry can be removed."))
    loaded = _block(subject.budget).get("always_loaded")
    if loaded is not None:
        try:
            total, parts = _loaded(subject)
        except Unreadable as exc:
            return problems + [(True, f"the always-loaded total could not be read: {exc}. "
                                "⛔ Never read as within budget (§ 38).")]
        per_token = _block(subject.budget).get("chars_per_token")
        tokens = total // per_token if isinstance(per_token, int) else total
        loaded_ceiling = _block(loaded).get("tokens")
        if isinstance(loaded_ceiling, int) and tokens > loaded_ceiling:
            problems.append((False, f"the always-loaded total is {tokens} tokens, above its "
                             f"ceiling of {loaded_ceiling}; it is made up of "
                             + ", ".join(parts) + " characters." + "".join(
                                 f" {said}." for said in _to_move(subject,
                                                                  tokens - loaded_ceiling))))
    return problems



def check_a_document_keeps_its_budget(subject: Subject) -> list[str]:
    """The budget's reds, none of them a size: unreadable input, a file two classes match,
    a governed document no class holds (§ 38)."""
    return [said for red, said in _sizes_read(subject) if red]


def _base_read(subject: Subject) -> list[tuple[bool, str]]:
    """The budget against the base: `True` for a base that could not be read, the one red,
    and `False` for each value raised, entry added or glob narrowed, which is recommended.

    ⛔ A budget is a recommendation (§ 38), so growing it against the base refuses nothing;
    the run says what grew, so a reviewer reads it in the change.
    """
    if subject.budget is None:
        return []
    base = subject.base
    if base["unread"] is not None:
        return [(True, f"the base could not be read: {base['unread']}. ⛔ So what this "
                       "change does to the budget is unread, which is never read as it "
                       "changing nothing (§ 38).")]
    now = _block(subject.budget)
    then = base["budget"]
    found: list[str] = []
    if then is None:
        for path, unit in _entries(now):
            before = base["texts"].get(path)
            text = subject.read(path)
            if before is None or isinstance(text, Exception):
                found.append(f"the seed names {_named(path, unit)}, which is not at the "
                             f"base {base['name']}, so its size could be this change's.")
                continue
            if unit is None:
                same = split_front(before)[1] == split_front(text)[1]
            else:
                same = units(split_front(before)[1]).get(unit) == \
                    units(split_front(text)[1]).get(unit)
            if not same:
                found.append(f"the seed names {_named(path, unit)}, which this change edits, "
                             "so its size could be this change's.")
        return [(False, said) for said in found]

    def raised(key: str, was: Value, is_: Value) -> None:
        if isinstance(was, int) and (not isinstance(is_, int) or is_ > was):
            found.append(f"`{key}` is {is_!r} where the base {base['name']} states {was!r}.")

    def narrowed(key: str, was: list[str], is_: list[str]) -> None:
        for gone in [one for one in was if one not in is_]:
            found.append(f"`{key}` no longer carries {gone!r}, which the base {base['name']} "
                         "states: what it held is taken off the budget.")

    raised("documents.budget.chars_per_token", then.get("chars_per_token"),
           now.get("chars_per_token"))
    at_base = _entries(then)
    for key, entry in _entries(now).items():
        was = at_base.get(key)
        if was is None:
            found.append(f"the baseline adds {_named(*key)}, which the base {base['name']} "
                         "does not carry.")
            continue
        for size in ("lines", "tokens"):
            raised(f"documents.budget.baseline {_named(*key)} {size}", was.get(size),
                   entry.get(size))
    classes = {_text(held.get("name")): held for held in _blocks(now.get("classes"))}
    for held in _blocks(then.get("classes")):
        name = _text(held.get("name"))
        if name not in classes:
            found.append(f"the class {name!r} the base {base['name']} states is gone, which "
                         "takes its files off every target.")
            continue
        for size in ("lines", "tokens", "unit_lines", "unit_tokens"):
            raised(f"documents.budget.classes {name!r} {size}", held.get(size),
                   classes[name].get(size))
        narrowed(f"documents.budget.classes {name!r} files", _texts(held.get("files")),
                 _texts(classes[name].get("files")))
    if then.get("always_loaded") is not None:
        was_loaded, is_loaded = _block(then.get("always_loaded")), _block(now.get("always_loaded"))
        for size in ("tokens", "target"):
            raised(f"documents.budget.always_loaded.{size}", was_loaded.get(size),
                   is_loaded.get(size))
        narrowed("documents.budget.always_loaded.frontmatter",
                 _texts(was_loaded.get("frontmatter")), _texts(is_loaded.get("frontmatter")))
        narrowed("documents.budget.always_loaded.rules",
                 _texts(was_loaded.get("rules")), _texts(is_loaded.get("rules")))
        narrowed("documents.budget.always_loaded.commands",
                 [_text(entry.get("command")) for entry in _blocks(was_loaded.get("commands"))],
                 [_text(entry.get("command")) for entry in _blocks(is_loaded.get("commands"))])
    return [(False, said) for said in found]


def check_the_budgets_base_is_read(subject: Subject) -> list[str]:
    """The budget at the base read, so what a change does to it is never read as nothing
    (§ 38)."""
    return [said for red, said in _base_read(subject) if red]


def budget_recommendations(subject: Subject) -> list[str]:
    """Every size above its target or ceiling, every entry that can come off, and what the
    change grew against the base: printed, and never a problem (§ 38)."""
    return [said for red, said in _sizes_read(subject) + _base_read(subject) if not red]


def budget_report(subject: Subject) -> list[str]:
    """How far each baselined size is from its target, and each lower ceiling to write."""
    if subject.budget is None:
        return []
    try:
        measured = _budgeted(subject)
    except Unreadable:
        return []
    said: list[str] = []
    entries = _entries(subject.budget)
    for path, unit, size, target in measured:
        entry = entries.get((path, unit))
        if entry is None:
            continue
        ceiling = _sizes(entry, "lines", "tokens")
        line = (f"{_named(path, unit)}: {_shown(size)}, ceiling {_shown(ceiling)}, "
                f"target {_shown(target)}")
        lower = (min(size[0], ceiling[0] if ceiling[0] is not None else size[0]),
                 min(size[1], ceiling[1] if ceiling[1] is not None else size[1]))
        if lower != ceiling:
            line += f"; write the ceiling as {_shown(lower)}"
        said.append(line)
    loaded = _block(subject.budget).get("always_loaded")
    if loaded is not None:
        try:
            total, _parts = _loaded(subject)
        except Unreadable:
            return said
        per_token = _block(subject.budget).get("chars_per_token")
        tokens = total // per_token if isinstance(per_token, int) else total
        said.append(f"the always-loaded total: {tokens} tokens, ceiling "
                    f"{_block(loaded).get('tokens')}, target {_block(loaded).get('target')}")
        aimed = _block(loaded).get("target")
        # ⛔ Reported and never refused: a total above its target names what to move (§ 38).
        if isinstance(aimed, int) and tokens > aimed:
            said.extend(f"above the target: {line}" for line in _to_move(subject,
                                                                          tokens - aimed))
    return said


def footprint(subject: Subject) -> list[str]:
    """Each governed document's lines and characters, where no budget is stated."""
    found: list[str] = []
    for path in subject.set_now:
        text = subject.read(path)
        if not isinstance(text, Exception):
            found.append(f"{path}: {len(text.splitlines())} lines, {len(text)} characters")
    return found


# The functions on the budget's path, which carry no numeric literal and read
# no module-level name bound to one (§ 38). ⚠️ `headings` is the link check's
# as much as the budget's, and its numbers are line offsets rather than sizes,
# so it is named in `NOT_SIZES` rather than listed here; `UNIT_LEVELS` is the
# heading depth a unit is cut at, never a size.
BUDGET_FUNCTIONS = (
    "split_front", "size_of", "units", "_sizes", "_over", "_shown", "_named", "_in_order",
    "_entries", "_budgeted", "_on_a_match", "_imports", "_rule", "_rules", "_sections",
    "_to_move", "_loaded", "_sizes_read", "_base_read", "check_a_document_keeps_its_budget",
    "check_the_budgets_base_is_read", "budget_recommendations", "budget_report", "footprint",
    "read_budget",
    "read_budget_inputs", "hold_budget", "budget_only",
)
NOT_SIZES = frozenset({"UNIT_LEVELS", "UNIT_LEVELS_TOP", "headings"})


def read_budget(subject: Subject, root: str) -> None:
    """What the budget reads beyond the governed set: its files, its commands, its base."""
    read_budget_inputs(subject, root)
    try:
        name = merge_base(root, integration(root))
        then = (BUDGET_AT or rendered_budget_at)(root, name)
        named = {_text(entry.get("file"))
                 for entry in _blocks(_block(subject.budget).get("baseline"))}
        texts = {path: shown_at(root, name, path) for path in sorted(named)}
    except Unreadable as exc:
        subject.base = {"name": "", "budget": None, "texts": {}, "unread": str(exc)}
        return
    subject.base = {"name": name, "budget": then, "texts": texts, "unread": None}


def read_budget_inputs(subject: Subject, root: str) -> None:
    """The files the budget's globs match and what its commands print, without the base."""
    budget = _block(subject.budget)
    globs = [glob for held in _blocks(budget.get("classes")) for glob in _texts(held.get("files"))]
    loaded = _block(budget.get("always_loaded"))
    globs += _texts(loaded.get("frontmatter")) + _texts(loaded.get("rules"))
    named = {_text(entry.get("file")) for entry in _blocks(budget.get("baseline"))}
    for path in subject.tracked:
        if path in subject.text or not (governed(path, globs) or path in named):
            continue
        try:
            with open(os.path.join(root, path), encoding="utf-8") as handle:
                subject.text[path] = handle.read()
        except (OSError, UnicodeDecodeError) as exc:
            subject.text[path] = exc
    for entry in _blocks(loaded.get("commands")):
        command = _text(entry.get("command"))
        try:
            ran = subprocess.run(shlex.split(command), cwd=root, input=_text(entry.get("input")),
                                 capture_output=True, text=True, check=False)
        except (OSError, ValueError) as exc:
            subject.printed[command] = exc
            continue
        subject.printed[command] = (
            ran.stdout if ran.returncode == 0
            else Unreadable(f"it exited {ran.returncode}: {ran.stderr.strip()}")
        )


CHECKS: list[tuple[str, str, Callable[[Subject], list[str]]]] = [
    ("the governed set is read, and every row is in it", COMPUTED,
     check_the_governed_set_is_read_and_every_row_is_in_it),
    ("a document names only what its row allows", COMPUTED,
     check_a_document_names_only_what_its_row_allows),
    ("a row names only edges the text carries", COMPUTED,
     check_a_row_names_only_edges_the_text_carries),
    ("every document is reachable from an entry point", COMPUTED,
     check_every_document_is_reachable),
    ("every link resolves", COMPUTED, check_every_link_resolves),
    ("no forbidden name appears", FORBIDDING, check_no_forbidden_name_appears),
    ("a table keeps its shape", COMPUTED, check_a_table_keeps_its_shape),
    ("a table row keeps its table", COMPUTED, check_a_table_row_keeps_its_table),
    ("no document leaves a fence open", COMPUTED, check_no_document_leaves_a_fence_open),
    ("a box diagram keeps its edges", COMPUTED, check_a_box_diagram_keeps_its_edges),
    ("a quoted sentence is still in its document", QUOTING,
     check_a_quoted_sentence_is_still_in_its_document),
    ("a document keeps its budget", COMPUTED, check_a_document_keeps_its_budget),
    ("the budget's base is read", COMPUTED, check_the_budgets_base_is_read),
]


def run(subject: Subject) -> dict[str, list[str]]:
    return {name: check(subject) for name, _kind, check in CHECKS}


def warnings(subject: Subject) -> list[str]:
    """What the quoting kind obliges, said on every run rather than at the load.

    ⛔ **Both failure modes, in both directions**, because the one that matters is
    invisible: a project told only that quoting is fragile hears *this may go red
    on a reword* and not *this stays green when the claim is reversed*.
    """
    said: list[str] = []
    # ⛔ The rows this project declines to enforce, counted on every run. Where
    # that is every governed document, the three graph checks hold nothing and
    # this is the only place that says so -- a project reading their green as its
    # documents agreeing is the one misread the third state invites.
    unenforced = subject.unenforced
    if subject.rowless and not subject.enforced:
        said.append(
            "no row restricts what a document may name, so the two edge checks HOLD "
            "NOTHING and a link nobody intended is not reported. ⛔ What is still held is "
            "that every document with no row is reached from an entry point, every link's "
            "target, the forbidden names and each document's own blocks."
        )
    if unenforced and len(unenforced) == len(subject.set_now):
        said.append(
            f"every one of the {len(unenforced)} governed document(s) states "
            "`may_name: null`, so no edge is enforced: the two edge checks and the "
            "reachability check HOLD NOTHING and their green says nothing about whether "
            "these documents agree. ⛔ What is still held is the governed set, every "
            "link's target, the forbidden names and each document's own blocks."
        )
    elif unenforced:
        said.append(
            f"{len(unenforced)} of {len(subject.set_now)} governed document(s) state "
            "`may_name: null`, so the enforced edge is not held for them: "
            + ", ".join(sorted(unenforced)[:6])
            + (f" and {len(unenforced) - 6} more" if len(unenforced) > 6 else "")
            + ". ⚠️ `null` is not `[]` -- these documents may name anything"
            + ("." if subject.enforced else ", and one that nothing reaches is not reported.")
        )
    if not subject.quoted:
        return said
    return said + [
        f"documents.quoted[{index}] quotes {str(entry.get('sentence'))[:50]!r} at "
        f"{entry.get('document')!r}. ⛔ This is the kind that does not work (§ 38): it "
        "goes RED on an innocent reword of a claim that is still true, and it stays "
        "GREEN when the sentence is reworded into its opposite. Its green says nothing "
        "about the claim. Derive the property instead, or forbid a stable name."
        for index, entry in enumerate(subject.quoted)
    ]


# --- copies: a run of words two governed documents share ----------------------
#
# ⛔ A report and never a check: it is not in `CHECKS`, it sets no exit status,
# and nothing a copy turns out to be can turn a run red. The run length is the
# project's (`documents.copied_words`) and no default is written here: absent,
# the report does not run, and the run says so.


class Copy(TypedDict):
    """One run of words two governed documents carry verbatim."""

    first: str
    first_line: int
    second: str
    second_line: int
    words: int
    text: str


def prose_words(text: str) -> list[tuple[int, str, int]]:
    """Every word of a document's prose, as (segment, word, line).

    ⛔ **A fenced line, a fence delimiter and a heading are not prose, and each
    one ends a segment**, so a run can neither include one nor span one: a
    command shown in two documents is an example rather than a copied rule, and
    a heading repeated where it is cited is how a citation reads. A word is what
    whitespace separates, compared exactly: the report is of verbatim copies.
    """
    inside, _open = fences(text)
    lines = text.splitlines()
    # ⛔ Frontmatter is the file's metadata, never its prose.
    skipped: set[int] = set()
    if lines and lines[0].strip() == "---":
        for number, line in enumerate(lines[1:], 2):
            if line.strip() in ("---", "..."):
                skipped.update(range(1, number + 1))
                break
    found: list[tuple[int, str, int]] = []
    segment = 0
    paragraph: list[tuple[int, str]] = []

    def flush(heading: bool) -> None:
        if not heading:
            found.extend(
                (segment, word, number) for number, line in paragraph for word in line.split()
            )
        paragraph.clear()

    for number, line in enumerate(lines, 1):
        if number in skipped or number in inside or FENCE.match(line) or HEADING.match(line):
            flush(False)
            segment += 1
        elif UNDERLINE.match(line):
            # ⚠️ A setext underline makes the **whole paragraph** above it a
            # heading, however many lines it wraps over; under a list item, a
            # table row or a quote the same line is a thematic break instead.
            flush(bool(paragraph) and not NOT_A_PARAGRAPH.match(paragraph[0][1]))
            segment += 1
        elif line.strip():
            paragraph.append((number, line))
        else:
            flush(False)
    flush(False)
    return found


def copies(subject: Subject) -> list[Copy]:
    """Every maximal run of at least `copied_words` words two governed documents share.

    Each window of that many words is keyed exactly. For each pair of documents,
    the first one's windows the second also carries are walked in order, and
    each is extended forward against the **first** place the second document
    carries it, while the next word agrees, so one copy is one run however many
    windows it spans. The words a run covers are not matched again.

    ⚠️ Matched against one place and never against every pair of places: a
    window repeated through two documents would otherwise be paired every way,
    and the measured cost grew fourfold with each doubling of the repetition.
    A run is reported once per pair, in the order the first document carries
    it. ⛔ A run whose words lie inside a sentence a `quoted` entry declares is
    left out: that copy is one the project already stated.
    """
    size = subject.copied_words
    if size is None:
        return []
    streams: dict[str, list[tuple[int, str, int]]] = {}
    for path in sorted(subject.set_now):
        text = subject.read(path)
        if not isinstance(text, Exception):
            streams[path] = prose_words(text)
    # Each window, to the places each document carries it, in order.
    where: dict[tuple[str, ...], dict[str, list[int]]] = {}
    for path, stream in streams.items():
        for start in range(len(stream) - size + 1):
            if stream[start][0] != stream[start + size - 1][0]:
                continue
            key = tuple(word for _segment, word, _line in stream[start:start + size])
            where.setdefault(key, {}).setdefault(path, []).append(start)
    starts: dict[tuple[str, str], set[int]] = {}
    for places in where.values():
        holders = sorted(places)
        for index, first in enumerate(holders):
            for second in holders[index + 1:]:
                starts.setdefault((first, second), set()).update(places[first])
    # Padded with a space each side, so a run lies inside a sentence word for
    # word: a sentence carrying the run's first word as the end of a longer one
    # does not exempt it.
    quoted = [f" {flat(_text(entry.get('sentence')))} " for entry in subject.quoted]
    found: list[Copy] = []
    for (first, second), positions in sorted(starts.items()):
        one, other = streams[first], streams[second]
        covered = -1
        for at in sorted(positions):
            if at <= covered:
                continue
            key = tuple(word for _segment, word, _line in one[at:at + size])
            there = where[key][second][0]
            length = size
            while (
                at + length < len(one) and there + length < len(other)
                and one[at + length][0] == one[at][0]
                and other[there + length][0] == other[there][0]
                and one[at + length][1] == other[there + length][1]
            ):
                length += 1
            covered = at + length - 1
            text = " ".join(word for _segment, word, _line in one[at:at + length])
            if any(f" {text} " in sentence for sentence in quoted):
                continue
            found.append({
                "first": first, "first_line": one[at][2],
                "second": second, "second_line": other[there][2],
                "words": length, "text": text,
            })
    return found


def copy_report(subject: Subject) -> list[str]:
    """The copies, grouped by pair of documents, the pair carrying most words first."""
    if subject.copied_words is None:
        return [
            "copies: off -- `documents.copied_words` is not stated, so no run of words "
            "two documents share is looked for. ⛔ Not a statement that nothing is copied."
        ]
    found = copies(subject)
    pairs: dict[tuple[str, str], list[Copy]] = {}
    for copy in found:
        pairs.setdefault((copy["first"], copy["second"]), []).append(copy)
    lines = [
        f"copies: {len(found)} run(s) of {subject.copied_words} or more words carried "
        f"verbatim by two governed documents, over {len(pairs)} pair(s). ⚠️ Reported and "
        "never held: a copy may be a stock phrase or a citation's own wording, and only a "
        "reader can tell a rule copied away from where it is stated."
    ]
    def most_words_first(
        item: tuple[tuple[str, str], list[Copy]],
    ) -> tuple[int, tuple[str, str]]:
        return (-sum(copy["words"] for copy in item[1]), item[0])

    def longest_first(copy: Copy) -> tuple[int, int, int]:
        return (-copy["words"], copy["first_line"], copy["second_line"])

    for (first, second), runs in sorted(pairs.items(), key=most_words_first):
        lines.append(
            f"  {first} <-> {second}: {len(runs)} run(s), "
            f"{sum(c['words'] for c in runs)} words"
        )
        for copy in sorted(runs, key=longest_first):
            lines.append(
                f"    {copy['words']:>4} words  {first}:{copy['first_line']}  "
                f"{second}:{copy['second_line']}  {copy['text'][:70]!r}"
            )
    return lines


def hold(subject: Subject) -> int:
    """Run every check over one subject, print the verdict, and return the status.

    ⛔ One function for both callers -- the toolkit's own `main` below the
    sentinel and the vendored copy's `vendored_main` above it -- so the two
    cannot print different verdicts over the same tree.
    """
    results = run(subject)
    for name, kind, _check in CHECKS:
        found = results[name]
        print(f"  {'FAIL' if found else 'ok  '}  [{kind:<10}] {name}")
    said = warnings(subject)
    if said:
        print()
        for warning in said:
            print(f"  warn  {warning}")
    # ⛔ The footprint where no budget is stated, and the distance to each target
    # where one is: a report, and never a verdict of its own (§ 38).
    if subject.budget is None:
        print("\n  size  no budget is stated (`documents.budget`), so no size is refused. "
              "The footprint:")
        for line in footprint(subject):
            print(f"          {line}")
    else:
        print(f"\n  size  read against the base {subject.base['name'] or '(unread)'}:")
        for line in budget_report(subject):
            print(f"          {line}")
        recommended = budget_recommendations(subject)
        if recommended:
            print("\n  size  recommended, and never refused: a size is not worth an "
                  "instruction (§ 38):")
            for line in recommended:
                print(f"  warn  {line}")
        # A budget stating no class holds no document to a size, so their footprint is
        # printed as with no budget (§ 38).
        if "classes" not in _block(subject.budget):
            print("\n  size  the budget states no class, so no document's size is refused. "
                  "The footprint:")
            for line in footprint(subject):
                print(f"          {line}")
    # ⛔ Before the verdict and outside it: the copies are printed on the red
    # path and the green one alike, and nothing here reads them to decide the
    # status, which comes from `results` alone. The verdict is printed last, so
    # a long report never pushes it out of the end of the log.
    print()
    for line in copy_report(subject):
        print(f"  {line}")
    problems = [problem for found in results.values() for problem in found]
    if problems:
        print(f"\n{len(problems)} problem(s):\n")
        for problem in problems:
            print(f"  - {problem}")
        print(
            "\n⚠️ When one of these goes red, the assertion is as likely to be wrong as "
            "the document (§ 38). Read the row and the text against each other before "
            "editing either."
        )
        return 1
    # ⛔ The summary names what was **held** and nothing more. ⚠️ Measured on
    # this file's own first form: it said every document names what its row
    # allows and is reached from an entry point, which is false of a project
    # whose rows state `may_name: null` -- the three graph checks held nothing
    # there, and the sentence asserted they had passed.
    total, with_no_row = len(subject.set_now), len(subject.rowless)
    held = [
        f"{total - with_no_row} of {total} governed document(s) have a row"
        if with_no_row else f"all {total} governed document(s) have a row",
        "every relative link reaches a file and a heading the index holds"
        + (f" or {len(subject.exempt)} exempt glob(s) cover" if subject.exempt else ""),
        "no forbidden name appears",
        ("no size is refused, and every size above a target is printed as recommended"
         if subject.budget is not None else "no size is held"),
        "and every one keeps its own blocks"
        + (
            ", its box diagrams' edges included" if subject.diagrams_held
            else " -- no box diagram is held, `documents.box_diagrams` "
            + ("stating `held: false`" if subject.box_diagrams else "being unstated")
        ),
    ]
    if subject.enforced and not with_no_row:
        held.insert(1, (
            f"{len(subject.enforced)} of them name only what their row allows and all "
            "of it, and are reached from an entry point"
        ))
    elif subject.enforced:
        held.insert(1, (
            f"{len(subject.enforced)} of them name only what their row allows and all "
            "of it, and every governed document is reached from an entry point"
        ))
    elif with_no_row:
        held.insert(1, (
            f"the {with_no_row} with no row are reached from an entry point, and no row "
            "restricts what a document may name, so a link nobody intended is not reported"
        ))
    print("\n" + "; ".join(held) + ".")
    return 0


# The checks a project governing no document still runs where it states a budget (§ 38).
BUDGET_CHECKS = ("a document keeps its budget", "the budget's base is read")


def budget_only(facet: Block) -> bool:
    """Whether a facet governs no document and still states a budget, held alone (§ 38)."""
    return facet.get("carrier") != LIST and facet.get("budget") is not None


def hold_budget(subject: Subject) -> int:
    """The budget's checks alone, for a project whose `documents.carrier` is `none` (§ 38).

    ⛔ The same functions `hold` runs, over a subject with no governed document, so the
    always-loaded total reads the same under either carrier.
    """
    problems: list[str] = []
    for name, kind, check in CHECKS:
        if name not in BUDGET_CHECKS:
            continue
        found = check(subject)
        print(f"  {'FAIL' if found else 'ok  '}  [{kind:<10}] {name}")
        problems.extend(found)
    print(f"\n  size  read against the base {subject.base['name'] or '(unread)'}:")
    for line in budget_report(subject):
        print(f"          {line}")
    for line in budget_recommendations(subject):
        print(f"  warn  {line}")
    if problems:
        print(f"\n{len(problems)} problem(s):\n")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("\nno document is governed (`documents.carrier: none`); the always-loaded total "
          "was read, and a size above its ceiling is recommended, never refused.")
    return 0


def vendored_main(argv: list[str]) -> int:
    """The rendered copy's entry point: the facet rendered in, the checkout read.

    ⛔ **It reads no configuration and imports nothing of the toolkit's**, which
    is the whole of what makes it runnable on a host: the checkout holds this
    file and the documents, and nothing else is assumed to be there.
    """
    parser = argparse.ArgumentParser(
        description="Hold this repository's documents to the facet rendered into this copy.",
    )
    # ⛔ Strict: an argument this copy does not take is refused rather than
    # ignored, so a flag meant for the toolkit's copy is never read as a run.
    parser.parse_args(argv)
    if not STATED:
        # ⛔ Not a verdict, and not green: a copy holding no facet holds nothing,
        # which the install step never writes -- so meeting one is a copy taken
        # by hand, and saying so is the answer.
        print(
            "This copy holds no facet, so there is nothing to hold a document to. The "
            "facet is the project's own and is rendered in by the install step.",
            file=sys.stderr,
        )
        return 2
    repository = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root = os.path.normpath(os.path.join(repository, _text(STATED["root"])))
    facet = _block(STATED["facet"])
    if budget_only(facet):
        return hold_budget(read_subject(root, facet))
    return hold(read_subject(root, facet))


# ---- the vendored half ends here ------------------------------------------
#
# ⛔ The line above is the sentinel `render` splits on, and everything below it
# is the toolkit's own entry point, the renderer and the suite. Nothing below
# states a rule about a document: a rule down here would be one the host's own
# run of the rendered copy never executes.

import contextlib  # noqa: E402
import io  # noqa: E402
import tempfile  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as reader  # noqa: E402  -- the one reader, never a second parser
import _git_refs as git_refs  # noqa: E402 -- the one derivation of the integration branch


def _from_the_claim_carrier(root: str) -> str:
    return git_refs.tree_base(root, "origin")


def _budget_from_the_configuration(root: str, base: str) -> Block | None:
    """The budget the configuration at the base states, `None` where it states none.

    ⛔ A configuration at the base that could not be parsed is unread, never a
    base stating no budget -- the reading `type_check.py` gives its baseline.
    """
    text = shown_at(root, base, reader.CONFIG_PATH)
    if text is None:
        return None
    try:
        data = reader._load_yaml(text, f"{reader.CONFIG_PATH} at {base}")
    except reader.ConfigError as error:
        raise Unreadable(str(error)) from None
    budget = reader.as_block(reader.as_block(data).get(FACET)).get("budget")
    plain = _plain(reader.as_block(budget)) if budget is not None else None
    return plain if isinstance(plain, dict) else None


DERIVE_BASE = _from_the_claim_carrier
BUDGET_AT = _budget_from_the_configuration

RENDER_SENTINEL = "# ---- the vendored half ends here "

# What the rendered copy ends with, in place of everything below the sentinel.
# ⛔ Nothing in it moves between runs, which is the install step's own
# byte-identical property reaching an artifact whose body is generated.
RENDER_TAIL = 'if __name__ == "__main__":\n    sys.exit(vendored_main(sys.argv[1:]))\n'

# The line the facet is rendered over. ⛔ Matched whole, so a render is a
# substitution of one line and never a search through the source.
PLACEHOLDER = "STATED = None"


def render(stated: Block) -> str:
    """This file's vendored half, with one project's facet rendered in.

    ⛔ The half above the sentinel and not the whole file: the suite below plants
    documents and names of its own, and a whole-file copy would carry every one
    of them into an adopting repository.
    """
    with open(os.path.abspath(__file__), encoding="utf-8") as handle:
        source = handle.read()
    head = source.split(RENDER_SENTINEL)[0]
    if head.count(PLACEHOLDER) != 1:
        raise ValueError(
            f"the vendored half states {head.count(PLACEHOLDER)} {PLACEHOLDER!r} lines "
            "where a render needs exactly one to substitute"
        )
    head = git_refs.with_standalone_base(head)
    return head.replace(PLACEHOLDER, rendered_stated(stated), 1) + RENDER_TAIL


def rendered_stated(stated: Block) -> str:
    """The `STATED` line one project's facet renders to, as a Python literal.

    ⛔ Read back before it is returned: a value the literal does not reproduce
    exactly would be a gate holding a different facet from the one the project
    states, with nothing reporting the difference.
    """
    import ast
    import pprint
    text = "STATED = " + pprint.pformat(stated, width=88, sort_dicts=False)
    read_back: object = ast.literal_eval(text[len("STATED = "):])
    if read_back != stated:
        raise ValueError("the facet does not survive as a Python literal")
    return text


def from_config(configuration: reader.Config) -> Block | None:
    """What a rendered copy holds for this project, or None where it cannot be held.

    ⛔ `None` where the documents are read from outside the repository the copy
    sits in: a checkout holds that repository and nothing above it, so a gate
    rendered for such a root would read a tree the host never has.
    """
    facet = configuration.get(FACET)
    relative = os.path.relpath(
        os.path.abspath(configuration.skills_root), os.path.abspath(configuration.code_root)
    )
    if relative == os.pardir or relative.startswith(os.pardir + os.sep):
        return None
    # ⛔ Without `rules_files`: no check of the copy reads it, and rendering its defaults would
    # make every installed gate drift from its render with nothing about the project changed.
    held = {key: value for key, value in _block(_plain(facet)).items() if key != "rules_files"}
    return {"root": relative.replace(os.sep, "/"), "facet": held}


# --- the always-loaded total, measured on a machine (§ 38) ------------------
#
# ⛔ What setup proposes and the adoption check reports, read by the same `_loaded` the run
# holds. Below the sentinel because it reads the machine, not the checkout: a `CLAUDE.md` in a
# directory above the code root is loaded by the harness and is no file a host's run holds, so
# it is reported beside the total and never held.

# The globs a measurement reads where a project states no always-loaded block: the rules files
# the harness loads whole, and the project's own skills, agents and commands, whose frontmatter
# every session is handed. ⚠️ A proposal, which setup puts to the person.
PROPOSED_ALWAYS_LOADED: Block = {
    "frontmatter": [".claude/skills/*/SKILL.md", ".claude/agents/*.md", ".claude/commands/*.md"],
    "rules": ["CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md", ".claude/rules/**/*.md"],
    "commands": [],
}
# The estimate a measurement uses where a project states none, setup's own usual answer.
PROPOSED_CHARS_PER_TOKEN = 4
# The files the harness reads in every directory above the one a session starts in.
PARENT_RULES = ("CLAUDE.md", "CLAUDE.local.md", os.path.join(".claude", "CLAUDE.md"))


def _parent_rules(code_root: str, per_token: int, tracked: list[str]) -> list[Block]:
    """Each rules file the harness loads that the tree does not track: one in the code root
    the index does not hold, a `CLAUDE.local.md` the common case, and each in a directory
    above it, the filesystem root skipped."""
    found: list[Block] = []
    here = os.path.abspath(code_root)
    while os.path.dirname(here) != here:
        for name in PARENT_RULES:
            path = os.path.join(here, name)
            in_tree = here == os.path.abspath(code_root) and \
                os.path.relpath(path, here).replace(os.sep, "/") in tracked
            if os.path.isfile(path) and not in_tree:
                try:
                    with open(path, encoding="utf-8") as handle:
                        size = len(handle.read())
                except (OSError, UnicodeDecodeError) as exc:
                    found.append({"file": path, "tokens": None, "unread": str(exc)})
                    continue
                found.append({"file": path, "tokens": size // per_token})
        here = os.path.dirname(here)
    return found


def _end_state(subject: Subject) -> int:
    """The total in characters once every `##` unit of a rules file moves to a file read on
    demand and its heading line stays, the size the over-target proposal arrives at."""
    total = _loaded(subject)[0]
    for path, _size, _counted in _rules(subject):
        text = subject.read_target(path)
        body = split_front(text)[1] if isinstance(text, str) else ""
        lines = body.splitlines(keepends=True)
        for anchor, chars in _sections(text if isinstance(text, str) else ""):
            start = next(line for line, level, name in headings(body)
                         if name == anchor and level == UNIT_LEVELS_TOP)
            total -= chars - len(lines[start])
    return total


def measure_always_loaded(code_root: str, budget: Block | None) -> Block:
    """The always-loaded total a project's tree holds, what lies above it, and a proposal.

    `budget` is the project's stated `documents.budget`, or `None`; where it states no
    always-loaded block the proposed globs are read. ⛔ A part that could not be read is
    reported as unread and no total is given, never a smaller one.
    """
    stated = _block(budget)
    per_token = stated.get("chars_per_token")
    if not isinstance(per_token, int) or isinstance(per_token, bool) or per_token < 1:
        per_token = PROPOSED_CHARS_PER_TOKEN
    loaded = dict(_block(stated.get("always_loaded")) or PROPOSED_ALWAYS_LOADED)
    loaded.setdefault("rules", list(_texts(PROPOSED_ALWAYS_LOADED["rules"])))
    facet: Block = {"carrier": "none",
                    "budget": {"chars_per_token": per_token, "always_loaded": loaded}}
    try:
        out = subprocess.run(["git", "-C", code_root, "ls-files"], capture_output=True,
                             text=True, check=False)
    except OSError as missing:
        return {"held": None, "unread": f"the index could not be listed: {missing}",
                "parents": []}
    tracked = [path for path in out.stdout.split("\n") if path]
    parents = _parent_rules(code_root, per_token, tracked)
    if out.returncode != 0:
        # ⛔ An index git could not list is unread, never a tree tracking nothing.
        unlisted: list[Value] = list(parents)
        return {"held": None, "unread": f"`git ls-files` exited {out.returncode} at "
                                        f"{code_root}: {out.stderr.strip()}",
                "parents": unlisted}
    subject = Subject(code_root, facet, tracked, {})
    read_budget_inputs(subject, code_root)
    try:
        total, parts = _loaded(subject)
        end = _end_state(subject)
    except Unreadable as unread:
        unread_parents: list[Value] = list(parents)
        return {"held": None, "unread": str(unread), "parents": unread_parents}
    held = total // per_token
    target = loaded.get("target")
    proposed_target = end // per_token
    above = (_to_move(subject, held - target) if isinstance(target, int) and held > target
             else [])
    parts_said: list[Value] = list(parts)
    parents_said: list[Value] = list(parents)
    above_said: list[Value] = list(above)
    frontmatter_globs: list[Value] = list(_texts(loaded.get("frontmatter")))
    rules_globs: list[Value] = list(_texts(loaded.get("rules")))
    commands: list[Value] = list(_blocks(loaded.get("commands")))
    return {
        "held": held,
        "parts": parts_said,
        "parents": parents_said,
        "reported": held + sum(tokens for tokens in (one.get("tokens") for one in parents)
                               if isinstance(tokens, int)),
        "above_target": above_said,
        "proposed": {"chars_per_token": per_token, "always_loaded": {
            "frontmatter": frontmatter_globs,
            "rules": rules_globs,
            "commands": commands,
            # ⚠️ At least one token each: a size is a whole number above zero (§ 38), and a tree
            # handing a session nothing yet is held from its first line on.
            "tokens": max(held, 1),
            "target": max(min(held, proposed_target), 1),
        }},
    }


def _plain(value: Value) -> Value:
    """The facet as the plain types a Python literal carries."""
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


# --- the planted violations -------------------------------------------------
#
# ⛔ One per branch that does real work. A branch with no plant is a branch
# nothing asserts can fail. ⚠️ No plant names a file of any project: each takes
# whatever the fixture holds, so a rename cannot turn `--self-test` -- the
# command a workflow runs -- into a traceback instead of a verdict.


def _add(subject: Subject, path: str, more: str) -> None:
    """Append to a planted document's text, which a plant reads as text."""
    subject.text[path] = _written(subject, path) + more


def _written(subject: Subject, path: str) -> str:
    """A planted document's text, raising what was planted where it is a read error."""
    text = subject.text[path]
    if isinstance(text, Exception):
        raise text
    return text


# The fixture's own run length, and a sentence longer than it that no document of
# the fixture carries. ⛔ The suite's and not the report's: the report reads the
# length from the facet, so a value written here reaches only the fixture.
COPY_LENGTH = 6
A_RULE = "every rule is stated once and cited wherever a role applies it"


def _plant_a_copy(subject: Subject, words: int) -> Subject:
    """The first `words` words of `A_RULE` written into two documents, as prose.

    ⛔ The words on either side differ between the two documents, so the run is
    exactly the words copied: a shared word beside it would lengthen the run and
    the N - 1 plant would then assert nothing.
    """
    copied = " ".join(A_RULE.split()[:words])
    _add(subject, "docs/a-document.md", f"\nThe surface says {copied} -- in its words.\n")
    _add(subject, "carriers/a-role/CARRIER.md", f"\nThis role holds that {copied} here.\n")
    return subject


def _a_subject() -> Subject:
    """A project whose documents are governed, held and green.

    Two documents and one carrier: the carrier is the entry point nothing names,
    which is the arm a single-root reading of reachability gets wrong.
    """
    facet: Block = {
        "carrier": LIST,
        "files": ["*.md", "docs/**/*.md", "carriers/*/CARRIER.md"],
        "entry_points": ["README.md", "carriers/*/CARRIER.md"],
        "graph": [
            {"document": "README.md", "may_name": ["docs/a-document.md"],
             "derived_from": []},
            {"document": "docs/a-document.md", "may_name": [], "derived_from": []},
            {"document": "carriers/a-role/CARRIER.md", "may_name": [],
             "derived_from": ["docs/a-document.md"]},
        ],
        "forbidden": [
            {"pattern": "ARetiredName", "reason": "the component was deleted",
             "stable_because": "the name was removed rather than renamed"},
        ],
        "quoted": [],
        "copied_words": COPY_LENGTH,
    }
    text: dict[str, str | Exception] = {
        "README.md": (
            "# A project\n\nThe shape of it is in [the document](docs/a-document.md).\n\n"
            "| what | where |\n|---|---|\n| the shape | the document |\n"
        ),
        "docs/a-document.md": "# The document\n\nIt names nothing.\n",
        "carriers/a-role/CARRIER.md": (
            "---\nname: a-role\n---\n\n# A role\n\nAddressed by name, named by nobody.\n"
        ),
    }
    tracked = sorted(list(text) + ["src/a-module.src", "notes.txt"])
    return Subject("/a-project", facet, tracked, text)


def _govern(subject: Subject, path: str, text: str) -> Subject:
    subject.tracked.append(path)
    subject.text[path] = text
    return subject


def _plant_a_governed_document_with_no_row(subject: Subject) -> Subject:
    return _govern(subject, "docs/undeclared.md", "# Undeclared\n\nA second authority.\n")


def _drop_every_row(subject: Subject) -> Subject:
    subject.rows = {}
    return subject


def _plant_an_unreached_document_and_no_row_anywhere(subject: Subject) -> Subject:
    return _plant_a_governed_document_with_no_row(_drop_every_row(subject))


def _plant_an_unreached_pair_and_no_row_anywhere(subject: Subject) -> Subject:
    _govern(subject, "docs/island.md", "# Island\n\nOn to [the next](undeclared.md).\n")
    return _plant_an_unreached_document_and_no_row_anywhere(subject)


def _plant_the_last_link_gone_and_no_row_anywhere(subject: Subject) -> Subject:
    subject.text["README.md"] = "# A project\n\nIt names nothing.\n"
    return _drop_every_row(subject)


def _plant_an_unreached_document_beside_null_rows(subject: Subject) -> Subject:
    return _plant_a_governed_document_with_no_row(_plant_a_graph_that_enforces_nothing(subject))


def _plant_a_document_only_a_null_row_reaches(subject: Subject) -> Subject:
    subject.rows["docs/a-document.md"]["may_name"] = None
    _add(subject, "docs/a-document.md", "\nOn to [the next](further.md).\n")
    _govern(subject, "docs/further.md", "# Further\n\nIt names nothing.\n")
    subject.rows["docs/further.md"] = {"may_name": [], "derived_from": []}
    return subject


def _plant_an_unreached_null_row_beside_one_with_no_row(subject: Subject) -> Subject:
    _plant_a_graph_that_enforces_nothing(_plant_a_document_nothing_reaches(subject))
    return _plant_a_governed_document_with_no_row(subject)


def _plant_the_only_link_in_a_comment(subject: Subject) -> Subject:
    subject.text["README.md"] = "# A project\n\n<!-- [old](docs/a-document.md) -->\n"
    return _drop_every_row(subject)


def _plant_the_only_link_in_a_fence(subject: Subject) -> Subject:
    subject.text["README.md"] = "# A project\n\n```\n[old](docs/a-document.md)\n```\n"
    return _drop_every_row(subject)


def _plant_a_derivation_from_a_document_that_is_gone(subject: Subject) -> Subject:
    subject.rows["docs/a-document.md"]["derived_from"] = ["docs/gone.md"]
    return subject


def _plant_a_link_in_each_form_with_no_row(subject: Subject) -> Subject:
    written = {
        "titled": '[it](titled.md "The next")',
        "rooted": "[it](/docs/rooted.md)",
        "angled": "[it](<angled.md>)",
        "defined": "[it][n]\n\n[n]: defined.md",
        "encoded a": "[it](encoded%20a.md)",
    }
    for name, link in written.items():
        _govern(subject, f"docs/{name}.md", "# Further\n\nIt names nothing.\n")
        _add(subject, "docs/a-document.md", f"\n{link}\n")
    return _drop_every_row(subject)


def _plant_a_document_named_by_its_path_with_no_row(subject: Subject) -> Subject:
    subject.text["README.md"] = "# A project\n\nIts shape is in `docs/a-document.md`.\n"
    return _drop_every_row(subject)


def _plant_a_missing_file_linked_with_no_row(subject: Subject) -> Subject:
    return _drop_every_row(_plant_a_link_to_a_missing_file(subject))


def _plant_a_missing_heading_linked_with_no_row(subject: Subject) -> Subject:
    return _drop_every_row(_plant_a_missing_fragment(subject))


def _plant_a_restricted_document_naming_one_with_no_row(subject: Subject) -> Subject:
    _govern(subject, "docs/further.md", "# Further\n\nIt names nothing.\n")
    _add(subject, "README.md", "\nAnd [the rest](docs/further.md).\n")
    return subject


def _plant_an_empty_row_alone_naming_one_with_no_row(subject: Subject) -> Subject:
    subject.rows = {"README.md": {"may_name": [], "derived_from": []}}
    return subject


def _plant_a_kept_row_whose_edge_the_text_dropped(subject: Subject) -> Subject:
    _plant_an_edge_the_text_dropped(subject)
    subject.rows = {"README.md": subject.rows["README.md"]}
    return subject


def _plant_a_linked_document_with_no_row(subject: Subject) -> Subject:
    _govern(subject, "docs/further.md", "# Further\n\nIt names nothing.\n")
    _add(subject, "carriers/a-role/CARRIER.md", "\nRead [it](../../docs/further.md).\n")
    del subject.rows["carriers/a-role/CARRIER.md"]
    return subject


def _plant_a_chain_with_no_row_anywhere(subject: Subject) -> Subject:
    _add(subject, "docs/a-document.md", "\nOn to [the next](further.md).\n")
    _govern(subject, "docs/further.md", "# Further\n\nIt names nothing.\n")
    return _drop_every_row(subject)


def _plant_a_chain_through_a_null_row_to_one_with_no_row(subject: Subject) -> Subject:
    _plant_a_document_only_a_null_row_reaches(subject)
    del subject.rows["docs/further.md"]
    return subject


def _plant_a_row_whose_document_is_gone(subject: Subject) -> Subject:
    subject.rows["docs/moved-away.md"] = {"may_name": [], "derived_from": []}
    return subject


def _plant_a_governed_document_that_cannot_be_read(subject: Subject) -> Subject:
    subject.tracked.append("docs/deleted-without-git-rm.md")
    subject.rows["docs/deleted-without-git-rm.md"] = {"may_name": [], "derived_from": []}
    subject.text["docs/deleted-without-git-rm.md"] = FileNotFoundError("no such file")
    return subject


def _plant_nothing_governed(subject: Subject) -> Subject:
    subject.files = ["*.absent"]
    return subject


def _plant_an_edge_the_row_does_not_allow(subject: Subject) -> Subject:
    """A filename in a document whose row is empty, which is the check with teeth."""
    _add(subject, "docs/a-document.md", "\nSee README.md for the rest.\n")
    return subject


def _plant_an_edge_the_text_dropped(subject: Subject) -> Subject:
    subject.rows["README.md"]["may_name"] = [
        "docs/a-document.md", "carriers/a-role/CARRIER.md",
    ]
    return subject


def _plant_a_graph_that_enforces_nothing(subject: Subject) -> Subject:
    """Every row's enforced edge left unstated, which is a check holding nothing.

    ⛔ Red rather than green, and that is the arm the two-state reading could
    not have: a project may govern a document set and declare no reference
    graph, so this is a configuration it reaches rather than a mistake.
    """
    for row in subject.rows.values():
        row["may_name"] = None
    return subject


def _plant_a_document_nothing_reaches(subject: Subject) -> Subject:
    subject.tracked.append("docs/orphan.md")
    subject.rows["docs/orphan.md"] = {"may_name": [], "derived_from": []}
    subject.text["docs/orphan.md"] = "# Orphan\n\nNothing names this.\n"
    return subject


REFERENCE_GLOB = "carriers/*/references/*.md"
PLANTED_REFERENCE = "carriers/a-role/references/a-part.md"


def _plant_a_reference(subject: Subject, named: bool) -> Subject:
    """A carrier's reference, governed, its carrier linking it or not (§ 38)."""
    subject.files.append(REFERENCE_GLOB)
    subject.tracked.append(PLANTED_REFERENCE)
    subject.rows[PLANTED_REFERENCE] = {"may_name": [], "derived_from": []}
    subject.text[PLANTED_REFERENCE] = "# A part\n\nRead only on some runs.\n"
    if named:
        subject.rows["carriers/a-role/CARRIER.md"]["may_name"] = [PLANTED_REFERENCE]
        _add(subject, "carriers/a-role/CARRIER.md",
             "\nRead [`references/a-part.md`](references/a-part.md) when a run needs it.\n")
    return subject


def _plant_a_reference_its_carrier_does_not_name(subject: Subject) -> Subject:
    """A reference is no entry point: one its carrier never names is reached by nothing."""
    return _plant_a_reference(subject, named=False)


def _plant_a_reference_its_carrier_names(subject: Subject) -> Subject:
    return _plant_a_reference(subject, named=True)


def _plant_no_entry_point_matching_anything(subject: Subject) -> Subject:
    subject.entry_points = ["START-HERE.md"]
    return subject


def _plant_a_link_to_a_missing_file(subject: Subject) -> Subject:
    _add(subject, "README.md", "\nThe plan is in [the plan](docs/gone.md).\n")
    return subject


def _plant_a_root_relative_link_to_a_missing_file(subject: Subject) -> Subject:
    """A leading `/` is the repository's root, not the document's directory."""
    _add(subject, "docs/a-document.md", "\nSee [the plan](/docs/gone.md).\n")
    return subject


def _plant_a_titled_link_to_a_missing_file(subject: Subject) -> Subject:
    _add(subject, "README.md", '\nSee [the plan](docs/gone.md "the plan").\n')
    return subject


def _plant_a_definition_of_a_missing_file(subject: Subject) -> Subject:
    _add(subject, "README.md", "\nSee [the plan][plan].\n\n[plan]: docs/gone.md\n")
    return subject


def _plant_a_link_out_of_the_repository(subject: Subject) -> Subject:
    _add(subject, "README.md", "\nSee [a sibling](../a-sibling/README.md).\n")
    return subject


def _plant_a_missing_fragment(subject: Subject) -> Subject:
    _add(subject, "README.md", (
        "\nSee [a section](docs/a-document.md#a-section-that-was-renamed).\n"
    ))
    return subject


def _plant_a_missing_fragment_within_the_document(subject: Subject) -> Subject:
    _add(subject, "README.md", "\nSee [below](#a-section-nowhere).\n")
    return subject


def _plant_a_second_heading_nobody_wrote(subject: Subject) -> Subject:
    """A repeat's suffix where there is no repeat: one `The document`, so no `-1`."""
    _add(subject, "README.md", "\nSee [it](docs/a-document.md#the-document-1).\n")
    return subject


def _plant_a_fragment_on_a_target_that_cannot_be_read(subject: Subject) -> Subject:
    """A markdown target outside the globs, indexed and unreadable here."""
    subject.tracked.append("vendor/notes.md")
    _add(subject, "README.md", "\nSee [the notes](vendor/notes.md#a-heading).\n")
    return subject


def _plant_a_fragment_naming_frontmatter(subject: Subject) -> Subject:
    """A frontmatter field above its closing `---` is no setext heading."""
    _add(subject, "README.md", (
        "\nThe [role](carriers/a-role/CARRIER.md#name-a-role).\n"
    ))
    return subject


def _plant_a_forbidden_name(subject: Subject) -> Subject:
    _add(subject, "docs/a-document.md", "\nThe ARetiredName module does this.\n")
    return subject


def _scoped(subject: Subject, **scope: Value) -> Subject:
    """The fixture's one forbidding entry with a scope stated on it, replaced rather than mutated."""
    subject.forbidden = [dict(subject.forbidden[0], **scope)]
    return subject


def _plant_a_forbidden_name_in_a_covered_document(subject: Subject) -> Subject:
    """The `covers` arm's inclusion: a scoped entry still holds what it covers."""
    return _plant_a_forbidden_name(_scoped(subject, covers=["docs/**/*.md"]))


def _plant_a_forbidden_name_beside_an_exemption(subject: Subject) -> Subject:
    """An exemption takes out what it matches and nothing else."""
    return _plant_a_forbidden_name(_scoped(
        subject, exempt=[{"glob": "README.md", "reason": "it defines the ban"}],
    ))


def _plant_a_scope_matching_no_governed_document(subject: Subject) -> Subject:
    """A `covers` glob over a tracked file the governed set does not hold.

    ⚠️ The glob matches a **tracked** file, so a reading against the index
    rather than against the governed set would see a match and stay green.
    """
    return _scoped(subject, covers=["docs/**/*.md", "src/*.src"])


def _plant_an_exemption_matching_no_governed_document(subject: Subject) -> Subject:
    return _scoped(subject, exempt=[{"glob": "src/*.src", "reason": "it is code"}])


def _plant_an_exemption_outside_what_the_entry_covers(subject: Subject) -> Subject:
    """An exempt glob matching a governed document `covers` already leaves out.

    ⚠️ Read against the whole governed set this exemption matches something, so
    it reddens only where an exemption is judged against what the entry holds.
    """
    return _scoped(
        subject, covers=["docs/**/*.md"],
        exempt=[{"glob": "README.md", "reason": "it defines the ban"}],
    )


def _plant_exemptions_that_take_out_everything_covered(subject: Subject) -> Subject:
    """Every glob live, and the entry holding nothing once its exemptions apply.

    ⚠️ Each glob here matches a document the entry covers, so the per-glob test
    stays green on it; what reddens it is the entry's held set being empty.
    """
    return _scoped(
        subject, covers=["docs/**/*.md"],
        exempt=[{"glob": "docs/*.md", "reason": "it defines the ban"}],
    )


def _plant_a_forbidden_pattern_that_cannot_compile(subject: Subject) -> Subject:
    subject.forbidden = [
        {"pattern": "A(Retired", "reason": "a typo in the pattern",
         "stable_because": "nothing, which is the point"},
    ]
    return subject


def _plant_a_ragged_table(subject: Subject) -> Subject:
    _add(subject, "README.md", "\n| a | b |\n|---|---|\n| one |\n")
    return subject


def _plant_a_row_cut_off_from_its_table(subject: Subject) -> Subject:
    """The measured case: a row appended after the blank line that ends a table."""
    _add(subject, "README.md", "\n| a late row | with no table above it |\n")
    return subject


def _plant_an_unclosed_fence(subject: Subject) -> Subject:
    _add(subject, "docs/a-document.md", "\n```yaml\nkey: value\n")
    return subject


def _plant_a_quoted_sentence_that_is_gone(subject: Subject) -> Subject:
    subject.quoted = [
        {"sentence": "a claim this document no longer makes",
         "document": "docs/a-document.md"},
    ]
    return subject


def _plant_a_quoted_sentence_reworded_away(subject: Subject) -> Subject:
    """The kind's own red: the document says something else now.

    ⚠️ Apart from the plant above, which deletes the sentence outright: this one
    leaves a sentence in place and changes what it claims, which is the shape a
    project writing a quoted check is actually afraid of.
    """
    subject.quoted = [
        {"sentence": "It names nothing", "document": "docs/a-document.md"},
    ]
    subject.text["docs/a-document.md"] = _written(subject, "docs/a-document.md").replace(
        "It names nothing.", "It names everything."
    )
    return subject


def _drop_a_row(subject: Subject) -> Subject:
    """One document's row removed while the rest keep theirs."""
    del subject.rows["docs/a-document.md"]
    return subject


def _plant_a_quoted_document_that_cannot_be_read(subject: Subject) -> Subject:
    subject.quoted = [
        {"sentence": "a claim", "document": "docs/deleted-without-git-rm.md"},
    ]
    return subject


def _diagram(subject: Subject, body: str, held: bool | None = True,
             exempt: list[Block] | None = None) -> Subject:
    """The fixture with one fenced diagram appended and the check stated as asked.

    ⛔ `held=None` leaves the block unstated, which is the configuration every
    project written before this key is in.
    """
    subject.box_diagrams = (
        None if held is None else {"held": held, "exempt": list(exempt or ())}
    )
    _add(subject, "docs/a-document.md", "\n```text\n" + body + "\n```\n")
    return subject


A_BOX_ONE_COLUMN_OFF = "┌────┐\n│ ab  │\n└────┘"


def _plant_a_box_edge_one_column_off(subject: Subject) -> Subject:
    """The defect itself: a right edge one column past the corners above and below."""
    return _diagram(subject, A_BOX_ONE_COLUMN_OFF)


def _plant_a_run_that_stops_short_of_its_corner(subject: Subject) -> Subject:
    """The horizontal arm: a run ending a column before the corner it was drawn to."""
    return _diagram(subject, "┌─── ┐\n│    │\n└────┘")


def _plant_a_box_drawn_by_code_point_count(subject: Subject) -> Subject:
    """A box whose rows agree by code points and not on screen.

    ⛔ **Reddens only by display width**: every row is six code points, so a
    count by code point puts the right edge under the corner and reports green.
    On screen the two wide characters push it two columns out.
    """
    return _diagram(subject, "┌────┐\n│漢字  │\n└────┘")


def _plant_a_corner_on_half_a_wide_character(subject: Subject) -> Subject:
    """A corner's arm landing on the second column of a wide character.

    ⛔ Apart from the space case: the narrower box drawn by code points puts its
    corner over half of `字`, which is not text a line was drawn to.
    """
    return _diagram(subject, "┌──┐\n│漢字│\n└──┘")


def _plant_a_double_box_one_column_short(subject: Subject) -> Subject:
    """A double-line box, read by the same name rule as a light one."""
    return _diagram(subject, "╔═══╗\n║   ║\n╚══╝")


def _plant_a_tee_whose_arm_runs_off_the_block(subject: Subject) -> Subject:
    """A tee on a block's last line, its arm reaching past the fence."""
    return _diagram(subject, "──┬──")


def _plant_a_junction_meeting_a_line_that_does_not_reach_back(subject: Subject) -> Subject:
    """A corner over a horizontal run, which carries no arm up to it."""
    return _diagram(subject, "┌──\n───")


def _plant_an_exemption_matching_no_block(subject: Subject) -> Subject:
    return _diagram(subject, "┌──┐\n│  │\n└──┘", exempt=[
        {"document": "docs/a-document.md", "block": "a block nobody drew",
         "reason": "it was drawn once"},
    ])


def _plant_an_exemption_that_cannot_compile(subject: Subject) -> Subject:
    return _diagram(subject, "┌──┐\n│  │\n└──┘", exempt=[
        {"document": "docs/a-document.md", "block": "(ab", "reason": "a typo"},
    ])


def _plant_an_exemption_naming_another_document(subject: Subject) -> Subject:
    """An exemption whose expression matches, written against the wrong document."""
    return _diagram(subject, A_BOX_ONE_COLUMN_OFF, exempt=[
        {"document": "README.md", "block": "ab", "reason": "drawn this way on purpose"},
    ])



# --- the budget's own suite (§ 38 → A document's size) ----------------------
#
# ⛔ Asserted by the message each red carries rather than by the colour alone:
# a plant that reddens the budget by another route -- a stale entry where a
# grown unit was meant -- certifies nothing, so every assertion below names the
# file or unit and the reading it expects.

_SECTION = "\n## A long section\n\none\ntwo\nthree\n"


def _a_budget() -> Block:
    """A budget the budgeted fixture is within: one file and one unit baselined."""
    return {
        "chars_per_token": 4,
        "classes": [
            {"name": "carrier", "files": ["carriers/*/CARRIER.md"],
             "lines": 4, "tokens": 20, "unit_lines": 3, "unit_tokens": 10},
            {"name": "document", "files": ["*.md", "docs/**/*.md"],
             "lines": 4, "tokens": 100, "unit_lines": 3, "unit_tokens": 10},
        ],
        "baseline": [
            {"file": "README.md", "lines": 7, "tokens": 32},
            {"file": "docs/a-document.md", "lines": 9, "tokens": 30},
            {"file": "docs/a-document.md", "unit": "a-long-section", "lines": 5, "tokens": 30},
        ],
        "always_loaded": {"frontmatter": ["carriers/*/CARRIER.md"], "commands": [],
                          "tokens": 10, "target": 5},
    }


def _with_a_budget(subject: Subject) -> Subject:
    """The fixture under a budget it is within, read against a base stating the same."""
    _add(subject, "docs/a-document.md", _SECTION)
    subject.budget = _a_budget()
    subject.base = {"name": "a-base", "budget": _a_budget(),
                    "texts": {path: _written(subject, path)
                              for path in ("README.md", "docs/a-document.md")},
                    "unread": None}
    return subject


def _plant_a_ceiling_raised_against_the_base(subject: Subject) -> Subject:
    _with_a_budget(subject)
    for entry in _blocks(_block(subject.budget).get("baseline")):
        if entry.get("file") == "docs/a-document.md" and entry.get("unit") is None:
            entry["lines"] = 10
    return subject


def _listed(block: Block | None, key: str) -> list[Value]:
    """A list inside a planted budget, the list itself rather than a copy of it."""
    value = _block(block).get(key)
    if not isinstance(value, list):
        raise TypeError(f"the planted budget carries no list under {key!r}")
    return value


def _budget_reds(subject: Subject) -> list[str]:
    return check_a_document_keeps_its_budget(subject) + check_the_budgets_base_is_read(subject)


def _budget_messages(subject: Subject) -> list[str]:
    """Every budget finding, red or recommended."""
    return _budget_reds(subject) + budget_recommendations(subject)


def _plant_a_file_two_classes_match(subject: Subject) -> Subject:
    _with_a_budget(subject)
    _blocks(_block(subject.budget).get("classes"))[1]["files"] = ["docs/**/*.md", "carriers/**"]
    return subject


def _plant_a_budgeted_file_that_cannot_be_read(subject: Subject) -> Subject:
    _with_a_budget(subject)
    subject.text["docs/a-document.md"] = FileNotFoundError("no such file")
    return subject


def _plant_a_budget_base_unread(subject: Subject) -> Subject:
    _with_a_budget(subject)
    subject.base["unread"] = "no merge base against `main` could be found"
    return subject


def _numbers(node: ast.AST) -> list[str]:
    """Every numeric literal but zero and one under a node."""
    return [repr(inner.value) for inner in ast.walk(node)
            if isinstance(inner, ast.Constant) and not isinstance(inner.value, bool)
            and isinstance(inner.value, (int, float)) and inner.value not in (0, 1)]


def _literals(source: str, names: Iterable[str]) -> list[str]:
    """Every size the named functions of a source carry: written in, or read by name.

    ⛔ Both forms, since a number bound to a module-level name and read inside
    a function is the same number written in the check.
    """
    tree = ast.parse(source)
    bound: dict[str, list[str]] = {}
    for node in tree.body:
        targets: list[ast.expr] = []
        value: ast.expr | None = None
        if isinstance(node, ast.Assign):
            targets, value = list(node.targets), node.value
        elif isinstance(node, ast.AnnAssign):
            targets, value = [node.target], node.value
        for target in targets:
            if isinstance(target, ast.Name) and value is not None and target.id not in NOT_SIZES:
                numbers = _numbers(value)
                if numbers:
                    bound[target.id] = numbers
    found: list[str] = []
    wanted = set(names)
    for walked in ast.walk(tree):
        if isinstance(walked, ast.FunctionDef) and walked.name in wanted:
            found += [f"{walked.name}: {number}" for number in _numbers(walked)]
            found += [f"{walked.name}: {inner.id} = {', '.join(bound[inner.id])}"
                      for inner in ast.walk(walked)
                      if isinstance(inner, ast.Name) and inner.id in bound]
    return found


def _budget_suite(check: Callable[[str, bool, str], None]) -> None:
    print("\nThe budget:")
    green = _with_a_budget(_a_subject())
    check("the budgeted fixture is within every ceiling and target",
          _budget_messages(green) == [], f"{_budget_messages(green)}")
    report = " ".join(budget_report(green))
    check("a ceiling left above the size passes and the run prints the lower one",
          "docs/a-document.md#a-long-section" in report and "write the ceiling as" in report,
          report[:200])
    check("and the distance to the target is printed", "target 3 lines" in report, report[:200])
    check("and the lower ceiling printed is one an entry can state, both sizes written",
          "write the ceiling as 5 lines / 8 tokens" in report, report[:300])

    def reads(label: str, planted: Subject, *wanted: str) -> None:
        """A size finding: printed as recommended, and the run's reds hold none of it."""
        found = budget_recommendations(planted)
        hit = [one for one in found if all(part in one for part in wanted)]
        reds = _budget_reds(planted)
        check(label, bool(hit) and reds == [],
              f"wanted {wanted!r} recommended in {found!r}, reds {reds!r}")

    def reads_red(label: str, planted: Subject, *wanted: str) -> None:
        """A finding that is not a size: a red."""
        found = _budget_reds(planted)
        hit = [one for one in found if all(part in one for part in wanted)]
        check(label, bool(hit), f"wanted {wanted!r} red in {found!r}")

    grown = _with_a_budget(_a_subject())
    _add(grown, "docs/a-document.md", "four\n")
    reads("a budgeted file grown above its ceiling is recommended with its size, ceiling "
          "and target, and refused nowhere",
          grown, "docs/a-document.md is 10 lines", "ceiling of 9 lines", "target 4 lines")
    check("and it asks for no cut: the recommendation names no offset and no re-seed",
          not any("offset" in one.lower() or "seed" in one.lower()
                  for one in _budget_messages(grown)), f"{_budget_messages(grown)}")
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        status = hold(grown)
    warned = [line for line in printed.getvalue().splitlines()
              if line.startswith("  warn  docs/a-document.md is 10 lines")]
    check("a body over its target and over its ceiling leaves the whole run green and "
          "prints the recommendation naming the file, its size and the target",
          status == 0 and any("(target 4 lines" in line for line in warned),
          printed.getvalue()[-1500:])
    unreadable = _plant_a_budgeted_file_that_cannot_be_read(_a_subject())
    reads_red("a budgeted file that could not be read is red, never read as within budget",
              unreadable, "the budget could not be read", "Never read as within budget")

    # A unit of two lines added to a file at its ceiling of 9 lines is recommended, and with two
    # lines taken out of the file's opening nothing is printed, the baseline as it was.
    unoffset = _with_a_budget(_a_subject())
    _add(unoffset, "docs/a-document.md", "### Another\nx\n")
    reads("a growth not offset in the file is recommended", unoffset,
          "docs/a-document.md is 11 lines", "ceiling of 9 lines")
    offset = _with_a_budget(_a_subject())
    offset.text["docs/a-document.md"] = _written(offset, "docs/a-document.md").replace(
        "\nIt names nothing.\n", "") + "### Another\nx\n"
    check("the same growth offset inside the file is green, the baseline unchanged",
          _budget_messages(offset) == [] and offset.budget == _a_budget(),
          f"{_budget_messages(offset)}")

    shrank = _with_a_budget(_a_subject())
    shrank.text["docs/a-document.md"] = (
        "# The document\n" + _SECTION.replace("three\n", "three\nfour\n")
    )
    reads("a unit grown above its ceiling is recommended where the file as a whole shrank",
          shrank, "docs/a-document.md#a-long-section is 6 lines", "ceiling of 5 lines")
    check("and the file itself is not what is recommended",
          not any(one.startswith("docs/a-document.md is") for one in _budget_messages(shrank)),
          f"{_budget_messages(shrank)}")

    unlisted = _with_a_budget(_a_subject())
    unlisted.text["docs/a-document.md"] = (
        "# The document\n### Another\na\nb\nc\n" + _SECTION
    )
    reads("an unlisted unit above its target is recommended", unlisted,
          "docs/a-document.md#another is 5 lines", "names no ceiling")

    new = _with_a_budget(_a_subject())
    new.tracked.append("carriers/b-role/CARRIER.md")
    new.text["carriers/b-role/CARRIER.md"] = "# B\n\none\ntwo\nthree\nfour\n"
    reads("a new file with no entry is held to its class's target", new,
          "carriers/b-role/CARRIER.md is 6 lines", "above its target of 4 lines")

    loaded = _with_a_budget(_a_subject())
    loaded.text["carriers/a-role/CARRIER.md"] = _written(
        loaded, "carriers/a-role/CARRIER.md").replace(
        "name: a-role\n", "name: a-role\ndescription: a summary of the whole procedure\n")
    reads("a longer frontmatter description pushes the always-loaded total over its ceiling",
          loaded, "always-loaded total is", "ceiling of 10", "carriers/a-role/CARRIER.md")

    commanded = _with_a_budget(_a_subject())
    _block(_block(commanded.budget).get("always_loaded"))["commands"] = [{"command": "a-hook"}]
    commanded.printed["a-hook"] = Unreadable("it exited 2")
    reads_red("a command that could not run is unread, never a total of nothing", commanded,
          "always-loaded total could not be read", "a-hook")

    # The rules files the harness loads whole (§ 38): counted by their whole text.
    def ruled(*planted: tuple[str, str]) -> Subject:
        subject = _with_a_budget(_a_subject())
        for path, text in planted:
            subject.text[path] = text
            subject.tracked = sorted(set(subject.tracked) | {path})
        rules: list[Value] = ["CLAUDE.md", "AGENTS.md", ".claude/rules/**/*.md"]
        _block(_block(subject.budget).get("always_loaded"))["rules"] = rules
        _block(_block(subject.base["budget"]).get("always_loaded"))["rules"] = list(rules)
        return subject

    plain = ruled()
    per = _block(plain.budget).get("chars_per_token")
    per_token = per if isinstance(per, int) else 1
    # ⚠️ A whole number of estimated tokens long, so the total's own estimate grows by exactly
    # the text's: the floor of a sum moves by the addend only where the addend divides evenly.
    rules_text = "# Rules\n\nno frontmatter here\n" * 3 * per_token
    with_rules = ruled(("CLAUDE.md", rules_text))
    check("a CLAUDE.md with no frontmatter grows the always-loaded total in estimated tokens "
          "by the planted text's estimated tokens",
          len(rules_text) % per_token == 0
          and _loaded(with_rules)[0] // per_token - _loaded(plain)[0] // per_token
          == len(rules_text) // per_token,
          f"{_loaded(plain)} -> {_loaded(with_rules)}")
    imports_itself = ruled(("AGENTS.md", rules_text), ("CLAUDE.md", "@AGENTS.md\n"))
    check("a rules file another one imports is counted once in the total, not twice",
          _loaded(imports_itself)[0] - _loaded(plain)[0] == len(rules_text) + len("@AGENTS.md\n"),
          f"{_loaded(imports_itself)}")
    not_markdown = ruled((".claude/rules/notes.txt", rules_text))
    check("a file under .claude/rules that is not markdown is not counted",
          _loaded(not_markdown)[0] == _loaded(plain)[0], f"{_loaded(not_markdown)}")
    big_section = "## A big section\n\n" + "a line of rules text\n" * 40
    small_section = "## A small section\n\nshort\n"
    grown_rules = ruled(("CLAUDE.md", "# Rules\n\n" + small_section + big_section))
    reads("a CLAUDE.md grown above the ceiling is recommended, naming the file, its size and "
          "its units",
          grown_rules, "always-loaded total is", "ceiling of 10", "CLAUDE.md is",
          "its largest `##` units: a-big-section", "files read on demand")
    check("and the units it names are the fewest that cover the excess, the largest first",
          any("a-big-section" in one and "a-small-section" not in one
              for one in _budget_messages(grown_rules)), f"{_budget_messages(grown_rules)}")
    reported = budget_report(grown_rules)
    check("a total above its target is reported with the file and its units, never refused",
          any(line.startswith("above the target: CLAUDE.md is") and "a-big-section" in line
              for line in reported), f"{reported}")
    agents = ruled(("AGENTS.md", rules_text))
    check("a planted AGENTS.md is counted",
          _loaded(agents)[0] - _loaded(plain)[0] == len(rules_text), f"{_loaded(agents)}")
    unscoped = ruled((".claude/rules/style.md", rules_text))
    check("a .claude/rules file with no path condition is counted",
          _loaded(unscoped)[0] - _loaded(plain)[0] == len(rules_text), f"{_loaded(unscoped)}")
    scoped = ruled((".claude/rules/api.md", "---\npaths:\n  - \"src/**\"\n---\n" + rules_text))
    check("and one scoped by `paths` frontmatter, loaded only on a match, is not",
          _loaded(scoped)[0] == _loaded(plain)[0], f"{_loaded(scoped)}")
    imported = ruled(("CLAUDE.md", "See @docs/more.md and `@docs/not-this.md`.\n"),
                     ("docs/more.md", rules_text), ("docs/not-this.md", rules_text))
    check("a file an `@` import pulls in counts toward the file importing it, a code span not",
          _loaded(imported)[0] - _loaded(plain)[0]
          == len("See @docs/more.md and `@docs/not-this.md`.\n") + len(rules_text)
          and "CLAUDE.md" in " ".join(_loaded(imported)[1]), f"{_loaded(imported)}")
    dropped = ruled()
    _block(_block(dropped.budget).get("always_loaded"))["rules"] = ["CLAUDE.md"]
    reads("a rules glob dropped against the base is a narrowing", dropped,
          "always_loaded.rules` no longer carries 'AGENTS.md'")

    # A project governing no document still has its always-loaded ceiling held (§ 38).
    def ungoverned(rules_body: str) -> tuple[int, str]:
        budget: Block = {"chars_per_token": 4, "always_loaded": {
            "frontmatter": [], "rules": ["CLAUDE.md"], "commands": [], "tokens": 10}}
        facet: Block = {"carrier": "none", "absent_reason": "no prose is governed",
                        "budget": budget}
        subject = Subject("/a-project", facet, ["CLAUDE.md", "src/a.py"],
                          {"CLAUDE.md": rules_body})
        subject.base = {"name": "a-base", "budget": copy.deepcopy(budget), "texts": {},
                        "unread": None}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            status = hold_budget(subject)
        return status, printed.getvalue()

    held_status, held_said = ungoverned("# Rules\n\nshort\n")
    grown_status, grown_said = ungoverned("# Rules\n\n" + big_section)
    check("under `carrier: none` a stated ceiling is read: within it the run is green",
          held_status == 0 and budget_only({"carrier": "none", "budget": {}}), held_said)
    check("and planted growth of its CLAUDE.md is recommended, naming the file, the run green",
          grown_status == 0 and "warn  the always-loaded total is" in grown_said
          and "CLAUDE.md is" in grown_said
          and "above its ceiling of 10" in grown_said, grown_said)
    check("a facet under `none` stating no budget is not held alone",
          not budget_only({"carrier": "none"}), "budget_only read a facet with no budget")

    fallen = _with_a_budget(_a_subject())
    fallen.text["docs/a-document.md"] = "# The document\n\n## A long section\n\none\n"
    reads("a baselined unit that falls to its target is recommended off the baseline", fallen,
          "docs/a-document.md#a-long-section is", "can come off the baseline")

    gone = _with_a_budget(_a_subject())
    _listed(gone.budget, "baseline").append(
        {"file": "docs/a-document.md", "unit": "a-heading-nobody-wrote", "lines": 9,
         "tokens": 9})
    _listed(gone.base["budget"], "baseline").append(
        {"file": "docs/a-document.md", "unit": "a-heading-nobody-wrote", "lines": 9,
         "tokens": 9})
    reads("an entry naming a heading that is gone is recommended for removal", gone,
          "docs/a-document.md#a-heading-nobody-wrote", "The entry can be removed")

    unheld = _with_a_budget(_a_subject())
    _blocks(_block(unheld.budget).get("classes"))[1]["files"] = ["docs/**/*.md"]
    reads_red("a governed document no class holds is a red, not a size", unheld,
          "README.md is a governed document and no class of the budget holds it")

    twice = _with_a_budget(_a_subject())
    _blocks(_block(twice.budget).get("classes"))[1]["files"] = ["docs/**/*.md", "carriers/**"]
    reads_red("a file two classes match is a red, not a size", twice,
          "carriers/a-role/CARRIER.md is matched by more than one class")

    raised = _plant_a_ceiling_raised_against_the_base(_a_subject())
    reads("a ceiling raised against the base names the key", raised,
          "documents.budget.baseline docs/a-document.md lines", "a-base states 9")

    added = _with_a_budget(_a_subject())
    _listed(added.budget, "baseline").append(
        {"file": "carriers/a-role/CARRIER.md", "lines": 9, "tokens": 99})
    reads("an entry added against the base is reported", added,
          "the baseline adds carriers/a-role/CARRIER.md")

    loosened = _with_a_budget(_a_subject())
    _blocks(_block(loosened.budget).get("classes"))[0]["unit_tokens"] = 11
    reads("a class's target raised against the base is reported", loosened,
          "documents.budget.classes 'carrier' unit_tokens")
    estimate = _with_a_budget(_a_subject())
    _block(estimate.budget)["chars_per_token"] = 5
    reads("and so is the estimate", estimate, "documents.budget.chars_per_token")
    ceiling = _with_a_budget(_a_subject())
    _block(_block(ceiling.budget).get("always_loaded"))["tokens"] = 11
    reads("and the always-loaded ceiling", ceiling, "documents.budget.always_loaded.tokens")
    aimed = _with_a_budget(_a_subject())
    _block(_block(aimed.budget).get("always_loaded"))["target"] = 9
    reads("and the always-loaded target", aimed, "documents.budget.always_loaded.target")
    globbed = _with_a_budget(_a_subject())
    _block(_block(globbed.budget).get("always_loaded"))["frontmatter"] = ["nothing/*.md"]
    reads("a frontmatter glob dropped against the base is a narrowing", globbed,
          "always_loaded.frontmatter` no longer carries 'carriers/*/CARRIER.md'")
    unclassed = _with_a_budget(_a_subject())
    _blocks(_block(unclassed.budget).get("classes"))[0]["files"] = ["nothing/*.md"]
    # ⚠️ A dropped class glob is recommended, and the file it held is then a governed document no
    # class holds, which stays red: both are read, neither in place of the other.
    unclassed_said = budget_recommendations(unclassed)
    check("and so is a class's glob, the file it leaves unheld read as red",
          any("classes 'carrier' files` no longer carries 'carriers/*/CARRIER.md'" in one
              for one in unclassed_said)
          and any("no class of the budget holds it" in one for one in _budget_reds(unclassed)),
          f"{unclassed_said} {_budget_reds(unclassed)}")

    unread = _with_a_budget(_a_subject())
    unread.base["unread"] = "no merge base against `main` could be found"
    reads_red("a base that could not be read is never read as changing nothing", unread,
          "the base could not be read", "no merge base")

    seed = _with_a_budget(_a_subject())
    seed.base["budget"] = None
    check("a seed naming only what the base carries unchanged is green",
          _budget_messages(seed) == [], f"{_budget_messages(seed)}")
    edited = _with_a_budget(_a_subject())
    edited.base["budget"] = None
    edited.base["texts"]["docs/a-document.md"] = _written(
        edited, "docs/a-document.md").replace("one\n", "")
    reads("a seed naming a unit the change edits is recommended", edited,
          "the seed names docs/a-document.md#a-long-section, which this change edits")
    reads("and so is one naming the file", edited,
          "the seed names docs/a-document.md, which this change edits")
    absent = _with_a_budget(_a_subject())
    absent.base["budget"] = None
    absent.base["texts"] = {}
    reads("a seed naming a file the base does not carry is recommended", absent,
          "the seed names docs/a-document.md", "is not at the base")

    plain = _a_subject()
    check("no budget states nothing", _budget_messages(plain) == [],
          f"{_budget_messages(plain)}")
    check("and prints the footprint",
          any(line.startswith("docs/a-document.md: 3 lines") for line in footprint(plain)),
          f"{footprint(plain)}")

    with open(os.path.abspath(__file__), encoding="utf-8") as handle:
        source = handle.read()
    found = _literals(source, BUDGET_FUNCTIONS)
    check("no function reading a size carries a numeric literal", found == [], f"{found}")
    planted = source.replace(
        "    return len(text.splitlines()), len(text) // per_token\n",
        "    return len(text.splitlines()), min(len(text) // per_token, 500)\n", 1)
    check("and a ceiling written into one as a literal reddens that assertion",
          _literals(planted, BUDGET_FUNCTIONS) == ["size_of: 500"],
          f"{_literals(planted, BUDGET_FUNCTIONS)}")
    named = source.replace(
        "    return len(text.splitlines()), len(text) // per_token\n",
        "    return len(text.splitlines()), min(len(text) // per_token, A_CAP)\n", 1
    ) + "\nA_CAP = 500\n"
    check("and so does one bound to a module-level name and read there",
          _literals(named, BUDGET_FUNCTIONS) == ["size_of: A_CAP = 500"],
          f"{_literals(named, BUDGET_FUNCTIONS)}")

    repeated = "# T\n\n## Same\n\na\n\n## Same\n\nb\n\n### Deeper\n\n#### Inside\n\nc\n"
    check("a unit is named by the anchor a link to it resolves against",
          set(units(repeated)) <= anchors(repeated)
          and set(units(repeated)) == {"same", "same-1", "deeper"},
          f"{sorted(units(repeated))}")
    check("and a `####` stays inside the unit above it",
          "#### Inside" in units(repeated)["deeper"], units(repeated)["deeper"])
    fronted = split_front("---\nname: a\n---\n# Body\n")
    check("frontmatter is outside a file's measured body",
          fronted == ("---\nname: a\n---\n", "# Body\n"), f"{fronted}")

    _budget_through_git(check)


def _commit(root: str, message: str) -> None:
    subprocess.run(["git", "-C", root, "add", "-A"], check=True, capture_output=True)
    subprocess.run(["git", "-C", root, "-c", "user.name=suite", "-c", "user.email=suite@invalid",
                    "commit", "-q", "-m", message], check=True, capture_output=True)


def _budget_through_git(check: Callable[[str, bool, str], None]) -> None:
    """The base read through git, in the toolkit's copy and in a rendered one.

    ⛔ Here because every plant above sets the base by hand, and the one thing
    memory cannot assert is that the merge base, the configuration at it and a
    rendered copy's own `STATED` at it are read at all.
    """
    facet: Block = {
        "carrier": LIST, "files": ["docs/**/*.md"], "entry_points": ["docs/a-document.md"],
        "graph": [{"document": "docs/a-document.md", "may_name": [], "derived_from": []}],
        "forbidden": [], "quoted": [],
        "budget": {"chars_per_token": 4,
                   "classes": [{"name": "document", "files": ["docs/**/*.md"],
                                "lines": 2, "tokens": 100}],
                   "baseline": [{"file": "docs/a-document.md", "lines": 3, "tokens": 100}]},
    }
    was = os.environ.get("GITHUB_BASE_REF")
    os.environ["GITHUB_BASE_REF"] = "main"
    try:
        with tempfile.TemporaryDirectory() as where:
            root = os.path.join(where, "a-project")
            os.makedirs(os.path.join(root, "docs"))
            os.makedirs(os.path.join(root, "toolkit"))
            subprocess.run(["git", "init", "-q", "-b", "main", root], check=True,
                           capture_output=True)
            with open(os.path.join(root, "docs", "a-document.md"), "w", encoding="utf-8") as out:
                out.write("# The document\n\none\n")
            _commit(root, "a base stating no budget")
            subprocess.run(["git", "-C", root, "checkout", "-q", "-b", "a-change"], check=True,
                           capture_output=True)

            # The toolkit's copy, reading the configuration at the base.
            seeded = read_subject(root, facet)
            check("a base whose configuration states no budget is read as a seed",
                  seeded.base["unread"] is None and seeded.base["budget"] is None,
                  f"{seeded.base}")
            check("and a seed over a file the change leaves alone is green, nothing recommended",
                  _budget_messages(seeded) == [], f"{_budget_messages(seeded)}")
            os.makedirs(os.path.join(root, ".claude"))
            with open(os.path.join(root, reader.CONFIG_PATH), "w", encoding="utf-8") as out:
                out.write("documents:\n  budget:\n    chars_per_token: 4\n    classes: []\n"
                          "    baseline:\n      - {file: docs/a-document.md, lines: 3, "
                          "tokens: 50}\n")
            subprocess.run(["git", "-C", root, "checkout", "-q", "main"], check=True,
                           capture_output=True)
            _commit(root, "a base stating a budget")
            subprocess.run(["git", "-C", root, "checkout", "-q", "a-change"], check=True,
                           capture_output=True)
            subprocess.run(["git", "-C", root, "merge", "-q", "main"], check=True,
                           capture_output=True)
            stated = read_subject(root, facet)
            check("the configuration at the merge base is what the budget is compared with",
                  _blocks(_block(stated.base["budget"]).get("baseline"))[0].get("tokens") == 50,
                  f"{stated.base}")
            found = budget_recommendations(stated)
            check("and a ceiling above the base's is recommended through git, never refused",
                  any("docs/a-document.md tokens" in one for one in found)
                  and check_the_budgets_base_is_read(stated) == [], f"{found}")

            # A rendered copy, reading its own `STATED` at the base.
            copy_path = os.path.join(root, "toolkit", "documents.py")
            lowered = copy.deepcopy(facet)
            _block(lowered["budget"])["baseline"] = [
                {"file": "docs/a-document.md", "lines": 3, "tokens": 50}]
            with open(copy_path, "w", encoding="utf-8") as out:
                out.write(render({"root": ".", "facet": lowered}))
            subprocess.run(["git", "-C", root, "checkout", "-q", "main"], check=True,
                           capture_output=True)
            _commit(root, "the rendered copy at the base")
            subprocess.run(["git", "-C", root, "checkout", "-q", "a-change"], check=True,
                           capture_output=True)
            subprocess.run(["git", "-C", root, "merge", "-q", "main"], check=True,
                           capture_output=True)
            with open(copy_path, "w", encoding="utf-8") as out:
                out.write(render({"root": ".", "facet": facet}))
            ran = subprocess.run([sys.executable, copy_path], cwd=root, capture_output=True,
                                 text=True, check=False)
            check("a rendered copy reads its own facet at the base and prints the raise as "
                  "recommended, the run green",
                  ran.returncode == 0 and "warn  `documents.budget.baseline docs/a-document.md "
                  "tokens`" in ran.stdout,
                  f"exit {ran.returncode}: {ran.stdout[-400:]}{ran.stderr[-400:]}")

            published = os.path.join(where, "published.git")
            for args in (["init", "-q", "--bare", "-b", "main", published],
                         ["-C", root, "remote", "add", "origin", published],
                         ["-C", root, "push", "-q", "origin", "main"],
                         ["-C", root, "remote", "set-head", "origin", "main"]):
                subprocess.run(["git", *args], check=True, capture_output=True)
            os.environ.pop("GITHUB_BASE_REF", None)

            def told_nothing() -> subprocess.CompletedProcess[str]:
                return subprocess.run([sys.executable, "-I", copy_path], cwd=where,
                                      capture_output=True, text=True, check=False)

            found_it = told_nothing()
            check("told no base, a rendered copy finds it and prints the raise against it",
                  found_it.returncode == 0 and "warn  `documents.budget.baseline "
                  "docs/a-document.md tokens`" in found_it.stdout,
                  f"exit {found_it.returncode}: {found_it.stdout[-400:]}{found_it.stderr[-400:]}")
            stray = os.path.join(root, "docs", "a-stray.md")
            with open(stray, "w", encoding="utf-8") as out:
                out.write("# Declared nowhere\n")
            subprocess.run(["git", "-C", root, "add", "docs/a-stray.md"], check=True,
                           capture_output=True)
            broken = told_nothing()
            check("and is red there on a governed document no row declares",
                  broken.returncode == 1 and "docs/a-stray.md" in broken.stdout,
                  f"exit {broken.returncode}: {broken.stdout[-400:]}{broken.stderr[-400:]}")
            subprocess.run(["git", "-C", root, "rm", "-qf", "docs/a-stray.md"], check=True,
                           capture_output=True)
            with open(copy_path, "w", encoding="utf-8") as out:
                out.write(render({"root": ".", "facet": facet}).replace("= _derived_base", "= None"))
            planted = told_nothing()
            check("with its derivation taken out the same copy fails for the base alone",
                  planted.returncode == 1 and "states no base branch" in planted.stdout,
                  f"exit {planted.returncode}: {planted.stdout[-400:]}{planted.stderr[-400:]}")
    finally:
        if was is None:
            os.environ.pop("GITHUB_BASE_REF", None)
        else:
            os.environ["GITHUB_BASE_REF"] = was


VIOLATIONS: list[tuple[str, str, Callable[[Subject], Subject]]] = [
    ("a document keeps its budget", "a file two classes match",
     _plant_a_file_two_classes_match),
    ("a document keeps its budget", "a budgeted file that could not be read",
     _plant_a_budgeted_file_that_cannot_be_read),
    ("the budget's base is read", "a budget base that could not be read",
     _plant_a_budget_base_unread),
    ("every document is reachable from an entry point",
     "a document with no row that nothing reaches", _plant_a_governed_document_with_no_row),
    ("every document is reachable from an entry point",
     "a document nothing reaches, no document having a row",
     _plant_an_unreached_document_and_no_row_anywhere),
    ("every document is reachable from an entry point",
     "a document linked only from an unreached one, no document having a row",
     _plant_an_unreached_pair_and_no_row_anywhere),
    ("every document is reachable from an entry point",
     "the one link to a document removed, no document having a row",
     _plant_the_last_link_gone_and_no_row_anywhere),
    ("every document is reachable from an entry point",
     "an unreached document with no row, where every row states null",
     _plant_an_unreached_document_beside_null_rows),
    ("every document is reachable from an entry point",
     "a document linked only inside a comment, no document having a row",
     _plant_the_only_link_in_a_comment),
    ("every document is reachable from an entry point",
     "a document linked only inside a fenced example, no document having a row",
     _plant_the_only_link_in_a_fence),
    ("the governed set is read, and every row is in it",
     "a row derived from a document that is gone",
     _plant_a_derivation_from_a_document_that_is_gone),
    ("every document is reachable from an entry point",
     "a document only a null row reaches, every document having a row",
     _plant_a_document_only_a_null_row_reaches),
    ("every link resolves", "a missing file linked from a document with no row",
     _plant_a_missing_file_linked_with_no_row),
    ("every link resolves", "a missing heading linked from a document with no row",
     _plant_a_missing_heading_linked_with_no_row),
    ("a document names only what its row allows",
     "a restricted document naming one that has no row",
     _plant_a_restricted_document_naming_one_with_no_row),
    ("a document names only what its row allows",
     "the only row in the project, empty, over a document that names another",
     _plant_an_empty_row_alone_naming_one_with_no_row),
    ("a row names only edges the text carries",
     "the only row in the project stating an edge the text dropped",
     _plant_a_kept_row_whose_edge_the_text_dropped),
    ("the governed set is read, and every row is in it", "a row whose document is not there",
     _plant_a_row_whose_document_is_gone),
    ("the governed set is read, and every row is in it", "a governed document that cannot be read",
     _plant_a_governed_document_that_cannot_be_read),
    ("the governed set is read, and every row is in it", "globs that govern no tracked file",
     _plant_nothing_governed),
    ("a document names only what its row allows", "a filename in a document that may name none",
     _plant_an_edge_the_row_does_not_allow),
    ("a row names only edges the text carries", "a row stating an edge the text dropped",
     _plant_an_edge_the_text_dropped),
    ("every document is reachable from an entry point", "a document nothing names",
     _plant_a_document_nothing_reaches),
    ("every document is reachable from an entry point", "a carrier's reference it does not name",
     _plant_a_reference_its_carrier_does_not_name),
    ("every document is reachable from an entry point", "entry points matching no document",
     _plant_no_entry_point_matching_anything),
    ("every link resolves", "a relative link to a file the index does not hold",
     _plant_a_link_to_a_missing_file),
    ("every link resolves", "a root-relative link to a file the index does not hold",
     _plant_a_root_relative_link_to_a_missing_file),
    ("every link resolves", "a titled link to a missing file",
     _plant_a_titled_link_to_a_missing_file),
    ("every link resolves", "a reference definition of a missing file",
     _plant_a_definition_of_a_missing_file),
    ("every link resolves", "a relative link climbing out of the repository",
     _plant_a_link_out_of_the_repository),
    ("every link resolves", "a fragment no heading of the target carries",
     _plant_a_missing_fragment),
    ("every link resolves", "a fragment within the document that nothing carries",
     _plant_a_missing_fragment_within_the_document),
    ("every link resolves", "a repeat's suffix on a heading that is not repeated",
     _plant_a_second_heading_nobody_wrote),
    ("every link resolves", "a fragment on a markdown target that cannot be read",
     _plant_a_fragment_on_a_target_that_cannot_be_read),
    ("every link resolves", "a fragment naming a frontmatter field",
     _plant_a_fragment_naming_frontmatter),
    ("no forbidden name appears", "a forbidden name in a governed document",
     _plant_a_forbidden_name),
    ("no forbidden name appears", "a forbidden name in a document the entry covers",
     _plant_a_forbidden_name_in_a_covered_document),
    ("no forbidden name appears", "a forbidden name beside an exemption for another document",
     _plant_a_forbidden_name_beside_an_exemption),
    ("no forbidden name appears", "a covers glob matching no governed document",
     _plant_a_scope_matching_no_governed_document),
    ("no forbidden name appears", "an exempt glob matching no governed document",
     _plant_an_exemption_matching_no_governed_document),
    ("no forbidden name appears", "an exempt glob outside what the entry covers",
     _plant_an_exemption_outside_what_the_entry_covers),
    ("no forbidden name appears", "exemptions taking out every document the entry covers",
     _plant_exemptions_that_take_out_everything_covered),
    ("no forbidden name appears", "a forbidden pattern that cannot be evaluated",
     _plant_a_forbidden_pattern_that_cannot_compile),
    ("a table keeps its shape", "a table row short of a cell", _plant_a_ragged_table),
    ("a table row keeps its table", "a row separated from its table by a blank line",
     _plant_a_row_cut_off_from_its_table),
    ("no document leaves a fence open", "a fence that never closes",
     _plant_an_unclosed_fence),
    ("a quoted sentence is still in its document", "a sentence the document no longer carries",
     _plant_a_quoted_sentence_that_is_gone),
    ("a quoted sentence is still in its document", "a quoted document that cannot be read",
     _plant_a_quoted_document_that_cannot_be_read),
    ("a quoted sentence is still in its document", "a sentence reworded into something else",
     _plant_a_quoted_sentence_reworded_away),
    ("a box diagram keeps its edges", "a box edge one column off its corners",
     _plant_a_box_edge_one_column_off),
    ("a box diagram keeps its edges", "a run stopping short of its corner",
     _plant_a_run_that_stops_short_of_its_corner),
    ("a box diagram keeps its edges", "a box aligned by code points and not on screen",
     _plant_a_box_drawn_by_code_point_count),
    ("a box diagram keeps its edges", "a corner over half of a wide character",
     _plant_a_corner_on_half_a_wide_character),
    ("a box diagram keeps its edges", "a double-line box one column short",
     _plant_a_double_box_one_column_short),
    ("a box diagram keeps its edges", "a tee whose arm runs off the block",
     _plant_a_tee_whose_arm_runs_off_the_block),
    ("a box diagram keeps its edges", "a corner over a line that does not reach back",
     _plant_a_junction_meeting_a_line_that_does_not_reach_back),
    ("a box diagram keeps its edges", "an exemption matching no block",
     _plant_an_exemption_matching_no_block),
    ("a box diagram keeps its edges", "an exemption that cannot be evaluated",
     _plant_an_exemption_that_cannot_compile),
    ("a box diagram keeps its edges", "an exemption written against another document",
     _plant_an_exemption_naming_another_document),
]


# --- the planted exemptions -------------------------------------------------
#
# The green side of the scope, which is the half a problem count cannot show.
# ⛔ Each was verified by disabling the clause that admits it and watching the
# plant redden: an exemption nothing can fail is an exemption nobody checked.


def _plant_an_ungoverned_path_named(subject: Subject) -> Subject:
    """A link to a file the globs do not govern is not an edge.

    ⛔ **A link and not a bare path in backticks**, which is what the first form
    of this plant used: the bare form is reached only by the loop over known
    documents, so no mutation of the edge reader could have reddened it and the
    exemption asserted nothing. A link target is resolved first and then tested
    against the governed set, so this plant is decided by that test.
    """
    _add(subject, "docs/a-document.md", (
        "\nThe code is in [a module](../src/a-module.src).\n"
    ))
    return subject


def _plant_a_carrier_nothing_names(subject: Subject) -> Subject:
    """An entry point needs no document to name it -- the single-root arm."""
    _add(subject, "carriers/a-role/CARRIER.md", "\nStill named by nobody.\n")
    return subject


def _plant_a_fenced_table_of_pipes(subject: Subject) -> Subject:
    """A table shown inside a fence is an example, not this document's own block."""
    _add(subject, "docs/a-document.md", "\n```\n| a | b |\n| one |\n```\n")
    return subject


def _plant_a_tilde_fence_that_closes(subject: Subject) -> Subject:
    """The other fence character, which is its own branch of the delimiter.

    ⛔ **The block carries a ragged table**, for the nested plant's measured
    reason: a tilde block with inert prose in it stays green whether the
    delimiter is recognised or not.
    """
    _add(subject, "docs/a-document.md", "\n~~~\n| a | b |\n| one |\n~~~\n")
    return subject


def _plant_a_nested_fence_delimiter(subject: Subject) -> Subject:
    """A delimiter of the other character inside a fence is content, not a close.

    ⛔ **The nested block carries a ragged table, and that is what makes this a
    plant at all.** ⚠️ Measured: the first form of it held only the two
    delimiters, so with the matching rule disabled the outer fence closed early,
    the inner one opened and closed, nothing was left unclosed and no line was
    read as prose -- the plant stayed green under both implementations and
    certified nothing.
    """
    _add(subject, "docs/a-document.md", (
        "\n~~~\n```\n| a | b |\n| one |\n```\n~~~\n"
    ))
    return subject


def _plant_a_forbidden_name_outside_the_governed_set(subject: Subject) -> Subject:
    """The forbidding kind is over the governed set and not over the tree."""
    subject.tracked.append("src/legacy.src")
    subject.text["src/legacy.src"] = "ARetiredName\n"
    return subject


def _plant_a_forbidden_name_in_an_exempt_document(subject: Subject) -> Subject:
    """The document that defines a ban, carrying the banned name under its exemption."""
    return _plant_a_forbidden_name(_scoped(
        subject, exempt=[{"glob": "docs/*.md", "reason": "it defines the ban"}],
    ))


def _plant_a_forbidden_name_outside_what_the_entry_covers(subject: Subject) -> Subject:
    return _plant_a_forbidden_name(_scoped(subject, covers=["README.md"]))


def _plant_a_row_that_does_not_enforce_its_edge(subject: Subject) -> Subject:
    """A document this project declines to enforce the edge of, naming another.

    ⛔ The green side of the third state: `null` is not `[]`, so the strictest
    rule in the facet must stay off for this row while the rows beside it keep
    it on.
    """
    subject.rows["docs/a-document.md"]["may_name"] = None
    _add(subject, "docs/a-document.md", "\nSee README.md for the rest.\n")
    return subject


def _plant_a_document_named_by_a_spelling_of_its_own(subject: Subject) -> Subject:
    """A row whose `named_as` is what the text uses, and whose path it never writes."""
    subject.rows["README.md"]["may_name"] = ["docs/a-document.md"]
    subject.rows["docs/a-document.md"]["named_as"] = r"the shape document"
    subject.text["README.md"] = (
        "# A project\n\nThe shape of it is in the shape document.\n\n"
        "| what | where |\n|---|---|\n| the shape | the document |\n"
    )
    return subject


def _plant_a_table_of_one_row(subject: Subject) -> Subject:
    """The smallest legitimate table: one row and its delimiter, both intact.

    ⚠️ **What decides this plant is the delimiter count agreeing**, not the
    run-length guard in the shape check -- measured by widening that guard and
    watching this stay green. The guard's own subject is a *lone* line of pipes,
    whose red belongs to the block check and is planted there.
    """
    _add(subject, "docs/a-document.md", "\n| only |\n|---|\n")
    return subject


def _plant_a_cell_carrying_an_escaped_pipe(subject: Subject) -> Subject:
    """An escaped pipe is one character of a cell, not a delimiter.

    ⚠️ The arm this project's own decision record is in: with the raw character
    counted, that row was reported as ragged and renders correctly.
    """
    _add(subject, "docs/a-document.md", (
        "\n| what | which |\n|---|---|\n| a value | `high \\| medium \\| low` |\n"
    ))
    return subject


def _plant_a_row_with_no_closing_delimiter(subject: Subject) -> Subject:
    """The closing pipe is optional, and two rows written each way are one shape.

    ⚠️ Measured: with the raw delimiter count compared, a table whose last row
    omits the closing pipe was reported ragged against the rows above it, and a
    renderer reads the two forms identically.
    """
    _add(subject, "docs/a-document.md", "\n| a | b |\n|---|---|\n| one | two\n")
    return subject


def _plant_a_quoted_sentence_the_document_wraps(subject: Subject) -> Subject:
    """A sentence that is in the document and spans a line break.

    ⛔ The arm this kind would otherwise fail on every wrapped project: a raw
    substring test reports a sentence that is there as gone, which reads as the
    claim having been reworded away.
    """
    _add(subject, "docs/a-document.md", (
        "\nIt states that the claim this document\nstill makes, and nothing else.\n"
    ))
    subject.quoted = [
        {"sentence": "the claim this document still makes",
         "document": "docs/a-document.md"},
    ]
    return subject


def _plant_a_cell_after_a_literal_backslash(subject: Subject) -> Subject:
    """A doubled backslash is a literal, so the pipe straight after it is a delimiter.

    ⚠️ The delimiter has to follow the escape **immediately** for this to assert
    anything: with a character between them, a look-back implementation and a
    consuming one agree, and the plant was measured passing under both.
    """
    _add(subject, "docs/a-document.md", (
        "\n| what | which |\n|---|---|\n| a path C:\\\\| a second cell |\n"
    ))
    return subject


def _plant_a_fragment_the_target_carries(subject: Subject) -> Subject:
    _add(subject, "README.md", (
        "\nSee [the document](docs/a-document.md#the-document) and [this](#a-project).\n"
    ))
    return subject


def _plant_a_heading_slugged_the_hosts_way(subject: Subject) -> Subject:
    """A code span, a dash between spaces and a link, each of which the slug changes.

    ⚠️ The dash is the arm a collapsing slug gets wrong -- two hyphens, not one.
    """
    _add(subject, "docs/a-document.md", (
        "\n## `key` — a rule\n\n## See [a module](../src/a-module.src)\n"
    ))
    _add(subject, "README.md", (
        "\n[one](docs/a-document.md#key--a-rule) and "
        "[two](docs/a-document.md#see-a-module).\n"
    ))
    return subject


def _plant_a_repeated_heading_named_by_its_suffix(subject: Subject) -> Subject:
    _add(subject, "docs/a-document.md", "\n## Twice\n\nOnce.\n\n## Twice\n\nAgain.\n")
    _add(subject, "README.md", "\nThe [second](docs/a-document.md#twice-1).\n")
    return subject


def _plant_an_anchor_written_by_hand(subject: Subject) -> Subject:
    _add(subject, "docs/a-document.md", '\n<a id="a-place"></a>\n\nA place.\n')
    _add(subject, "README.md", "\nThe [place](docs/a-document.md#a-place).\n")
    return subject


def _plant_a_link_to_a_directory(subject: Subject) -> Subject:
    """A directory above a tracked file, and the repository's own root."""
    _add(subject, "README.md", (
        "\nThe [role](carriers/a-role/) is loaded by name, from [the root](./).\n"
    ))
    return subject


def _plant_a_root_relative_link_that_resolves(subject: Subject) -> Subject:
    """From a nested document, `/` is the root and not the document's directory."""
    _add(subject, "docs/a-document.md", "\nThe code is in [it](/src/a-module.src).\n")
    return subject


def _plant_links_outside_the_repository(subject: Subject) -> Subject:
    """Two schemes and a scheme-relative address: none is fetched."""
    _add(subject, "README.md", (
        "\n[a](https://example.invalid/gone.md), [b](ftp://example.invalid/gone.md) "
        "and [c](//example.invalid/gone.md).\n"
    ))
    return subject


def _plant_fragments_no_heading_answers(subject: Subject) -> Subject:
    """A line range, and a fragment on a file that is not markdown."""
    _add(subject, "README.md", (
        "\n[a](README.md#L3-L5) and [b](src/a-module.src#a-symbol).\n"
    ))
    return subject


def _plant_an_exempt_target(subject: Subject) -> Subject:
    subject.exempt = ["build/**"]
    _add(subject, "README.md", "\nThe [report](build/report/index.md) is generated.\n")
    return subject


def _plant_an_angled_destination_with_a_space(subject: Subject) -> Subject:
    """Angle brackets are what let a destination carry a space.

    ⚠️ A plant pointing angle brackets at a missing file certifies nothing: the
    bare form reads `<docs/the` off it and reports that missing instead.
    """
    subject.tracked.append("assets/a picture.png")
    _add(subject, "README.md", "\n![a picture](<assets/a picture.png>)\n")
    return subject


def _plant_a_destination_with_parentheses(subject: Subject) -> Subject:
    subject.tracked.append("assets/a_(b).png")
    _add(subject, "README.md", "\n![a picture](assets/a_(b).png)\n")
    return subject


def _plant_a_setext_heading(subject: Subject) -> Subject:
    """The underlined form of a heading, which the host anchors like a `#` one."""
    _add(subject, "docs/a-document.md", "\nAn underlined heading\n---------------------\n")
    _add(subject, "README.md", (
        "\nThe [heading](docs/a-document.md#an-underlined-heading).\n"
    ))
    return subject


def _plant_a_link_to_an_exempt_directory(subject: Subject) -> Subject:
    subject.exempt = ["site/**"]
    _add(subject, "README.md", "\nThe [site](site/) is generated.\n")
    return subject


def _plant_an_encoded_path(subject: Subject) -> Subject:
    subject.tracked.append("assets/a picture.png")
    _add(subject, "README.md", "\n![a picture](assets/a%20picture.png)\n")
    return subject


def _plant_links_that_are_shown_rather_than_followed(subject: Subject) -> Subject:
    """A fence, a code span, a comment and a footnote: none is a destination."""
    _add(subject, "README.md", (
        "\n```\n[x](docs/gone.md)\n```\n\nWrite `[x](docs/gone.md)` for a link.\n\n"
        "<!-- [x](docs/gone.md) -->\n\nA claim.[^1]\n\n[^1]: docs/gone.md was retired.\n"
    ))
    return subject


def _plant_a_box_aligned_by_display_width(subject: Subject) -> Subject:
    """Two wide characters in a box four columns wide, which is aligned on screen."""
    return _diagram(subject, "┌────┐\n│漢字│\n└────┘")


def _plant_a_box_carrying_a_combining_mark(subject: Subject) -> Subject:
    """A combining mark takes no column, so the edge after it is where it looks."""
    return _diagram(subject, "┌──┐\n│e\u0301 │\n└──┘")


def _plant_a_box_carrying_a_tab(subject: Subject) -> Subject:
    """A tab advances to the next multiple of eight, as a terminal draws it."""
    return _diagram(subject, "┌───────┐\n│\t│\n└───────┘")


def _plant_a_tree_listing(subject: Subject) -> Subject:
    """`tree`'s own shape: a nested `└` under its parent's first letter, runs ending in space."""
    return _diagram(subject, ".\n├── a\n│   └── b\n└── c")


def _plant_a_box_character_in_running_prose(subject: Subject) -> Subject:
    """A corner written in a sentence is not a diagram."""
    subject.box_diagrams = {"held": True, "exempt": []}
    _add(subject, "docs/a-document.md", "\nA corner ┌ written in a sentence.\n")
    return subject


def _plant_an_exempted_misaligned_block(subject: Subject) -> Subject:
    return _diagram(subject, A_BOX_ONE_COLUMN_OFF, exempt=[
        {"document": "docs/a-document.md", "block": "│ ab",
         "reason": "drawn this way on purpose"},
    ])


def _plant_a_misaligned_box_where_the_check_is_off(subject: Subject) -> Subject:
    return _diagram(subject, A_BOX_ONE_COLUMN_OFF, held=False)


def _plant_a_misaligned_box_where_nothing_is_stated(subject: Subject) -> Subject:
    """A project written before this key, which behaves as it did."""
    return _diagram(subject, A_BOX_ONE_COLUMN_OFF, held=None)


EXEMPTIONS: list[tuple[str, Callable[[Subject], Subject]]] = [
    ("a linked document whose row is gone while its siblings keep theirs", _drop_a_row),
    ("a linked document with no row beside documents that have one",
     _plant_a_linked_document_with_no_row),
    ("a project whose documents are linked and have no row at all", _drop_every_row),
    ("a chain of links through documents that have no row",
     _plant_a_chain_with_no_row_anywhere),
    ("documents with no row, each linked in another form a renderer follows",
     _plant_a_link_in_each_form_with_no_row),
    ("a document with no row that prose names by its path",
     _plant_a_document_named_by_its_path_with_no_row),
    ("a document with no row reached through a document whose row states null",
     _plant_a_chain_through_a_null_row_to_one_with_no_row),
    ("a path that is not a governed document", _plant_an_ungoverned_path_named),
    ("a fragment the target carries, in another document and in this one",
     _plant_a_fragment_the_target_carries),
    ("a heading slugged the host's way", _plant_a_heading_slugged_the_hosts_way),
    ("a repeated heading named by its suffix",
     _plant_a_repeated_heading_named_by_its_suffix),
    ("an anchor written by hand", _plant_an_anchor_written_by_hand),
    ("a link to a directory the index holds, and to the root",
     _plant_a_link_to_a_directory),
    ("a root-relative link from a nested document",
     _plant_a_root_relative_link_that_resolves),
    ("links outside the repository, which are not fetched",
     _plant_links_outside_the_repository),
    ("a line range, and a fragment on a file that is not markdown",
     _plant_fragments_no_heading_answers),
    ("a target the project exempts", _plant_an_exempt_target),
    ("a percent-encoded path", _plant_an_encoded_path),
    ("an angle-bracketed destination carrying a space",
     _plant_an_angled_destination_with_a_space),
    ("a destination carrying balanced parentheses",
     _plant_a_destination_with_parentheses),
    ("a setext heading", _plant_a_setext_heading),
    ("a link to an exempt directory itself", _plant_a_link_to_an_exempt_directory),
    ("links shown rather than followed",
     _plant_links_that_are_shown_rather_than_followed),
    ("a carrier that no document names", _plant_a_carrier_nothing_names),
    ("a carrier's reference the carrier names", _plant_a_reference_its_carrier_names),
    ("a table shown inside a fence", _plant_a_fenced_table_of_pipes),
    ("a tilde fence that closes", _plant_a_tilde_fence_that_closes),
    ("a fence delimiter shown inside another fence", _plant_a_nested_fence_delimiter),
    ("a forbidden name in a file the globs do not govern",
     _plant_a_forbidden_name_outside_the_governed_set),
    ("a forbidden name in a document its entry exempts",
     _plant_a_forbidden_name_in_an_exempt_document),
    ("a forbidden name in a governed document its entry does not cover",
     _plant_a_forbidden_name_outside_what_the_entry_covers),
    ("a table carrying one row and its delimiter", _plant_a_table_of_one_row),
    ("a row whose enforced edge this project does not state",
     _plant_a_row_that_does_not_enforce_its_edge),
    ("a graph that enforces no edge at all, which is warned about and not refused",
     _plant_a_graph_that_enforces_nothing),
    ("a document named by a spelling of its own rather than by its path",
     _plant_a_document_named_by_a_spelling_of_its_own),
    ("a row that omits the optional closing delimiter",
     _plant_a_row_with_no_closing_delimiter),
    ("a quoted sentence the document wraps across a line break",
     _plant_a_quoted_sentence_the_document_wraps),
    ("a cell carrying an escaped pipe", _plant_a_cell_carrying_an_escaped_pipe),
    ("a cell whose delimiter follows a literal backslash",
     _plant_a_cell_after_a_literal_backslash),
    ("a box aligned by display width around wide characters",
     _plant_a_box_aligned_by_display_width),
    ("a box carrying a combining mark", _plant_a_box_carrying_a_combining_mark),
    ("a box carrying a tab", _plant_a_box_carrying_a_tab),
    ("a tree listing, its arms meeting labels and its runs ending in space",
     _plant_a_tree_listing),
    ("a box character in running prose", _plant_a_box_character_in_running_prose),
    ("a misaligned block a row of `exempt` names", _plant_an_exempted_misaligned_block),
    ("a misaligned box where `held` is false",
     _plant_a_misaligned_box_where_the_check_is_off),
    ("a misaligned box where no `box_diagrams` block is stated",
     _plant_a_misaligned_box_where_nothing_is_stated),
]


def _a_repository(where: str) -> str:
    """A real git repository with a governed document in its index.

    ⛔ Here because every plant above is in memory, and the one thing memory
    cannot assert is that the index is read at all: the first form of a sibling
    sweep read the working tree and reported a file nobody had added.
    """
    root = os.path.join(where, "a-project")
    os.makedirs(os.path.join(root, "docs"))
    subprocess.run(["git", "init", "-q", root], check=True, capture_output=True)
    with open(os.path.join(root, "README.md"), "w", encoding="utf-8") as handle:
        handle.write("# A project\n\nIn [the document](docs/a-document.md).\n")
    with open(os.path.join(root, "docs", "a-document.md"), "w", encoding="utf-8") as handle:
        handle.write("# The document\n")
    with open(os.path.join(root, "docs", "unindexed.md"), "w", encoding="utf-8") as handle:
        handle.write("# Not added\n")
    subprocess.run(
        ["git", "-C", root, "add", "README.md", "docs/a-document.md"],
        check=True, capture_output=True,
    )
    return root


def self_test() -> int:
    subject = _a_subject()
    by_name = {name: check for name, _kind, check in CHECKS}
    failures = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal failures
        if condition:
            print(f"  ok                     {label}")
        else:
            failures += 1
            print(f"  FAIL                   {label}{': ' + detail if detail else ''}")

    # ⛔ The fixture's own premise first. A plant measured against a baseline that
    # is already red proves nothing, and an exemption measured against one would
    # pass vacuously.
    baseline = {name: set(found) for name, found in run(subject).items()}
    check("the fixture starts green", not any(baseline.values()), f"{baseline}")
    check("the fixture governs more than one document", len(subject.set_now) == 3,
          f"{subject.set_now}")
    check("the fixture tracks files the globs do not govern",
          len(subject.tracked) > len(subject.set_now), f"{subject.tracked}")
    check("every check declares one of the three kinds",
          {kind for _n, kind, _c in CHECKS} <= {COMPUTED, FORBIDDING, QUOTING},
          f"{sorted({kind for _n, kind, _c in CHECKS})}")
    check("the fixture quotes nothing, so it warns about nothing",
          warnings(subject) == [], f"{warnings(subject)}")

    for name, label, plant in VIOLATIONS:
        if set(by_name[name](plant(subject.copy()))) - baseline[name]:
            print(f"  red on                 {name}: {label}")
        else:
            print(f"  STAYED GREEN           {name}: {label}")
            failures += 1

    for label, plant in EXEMPTIONS:
        planted = plant(subject.copy())
        added = {
            problem
            for name, found in run(planted).items()
            for problem in set(found) - baseline[name]
        }
        if added:
            print(f"  WENT RED               exempt: {label} — {sorted(added)[0][:90]}")
            failures += 1
        else:
            print(f"  green on               exempt: {label}")

    # ⛔ The quoting kind's own obligation, which is not a problem count: a
    # project that configured one is warned on every run, and the warning names
    # both directions of the failure.
    quoting = _plant_a_quoted_sentence_that_is_gone(subject.copy())
    said = " ".join(warnings(quoting))
    check("a quoted entry is warned about at all", bool(said))
    check("the warning names the red direction", "RED" in said, said[:120])
    check("the warning names the green direction", "GREEN" in said, said[:120])
    check(
        "and the quoted check is still performed rather than stood down",
        bool(by_name["a quoted sentence is still in its document"](quoting)),
    )

    # ⛔ The copy report, which is a report and not a check: every arm below is
    # asserted on what `copies` returns and on `hold`'s status, never on a
    # problem count, since a copy is never a problem.
    check("the fixture carries no copy", copies(subject) == [], f"{copies(subject)}")
    found = copies(_plant_a_copy(subject.copy(), COPY_LENGTH))
    check(
        "a copy of N words appears, naming both documents and both lines",
        len(found) == 1
        and (found[0]["first"], found[0]["second"])
        == ("carriers/a-role/CARRIER.md", "docs/a-document.md")
        and found[0]["first_line"] == 9 and found[0]["second_line"] == 5
        and found[0]["words"] == COPY_LENGTH,
        f"{found}",
    )
    longer = copies(_plant_a_copy(subject.copy(), COPY_LENGTH + 3))
    check(
        "a copy longer than N is one run of its own length, not one per window",
        [copy["words"] for copy in longer] == [COPY_LENGTH + 3], f"{longer}",
    )
    short = copies(_plant_a_copy(subject.copy(), COPY_LENGTH - 1))
    check("a copy of N - 1 words does not appear", short == [], f"{short}")
    declared = _plant_a_copy(subject.copy(), COPY_LENGTH)
    declared.quoted = [{"sentence": A_RULE, "document": "docs/a-document.md"}]
    check("a copy inside a declared quoted sentence does not appear",
          copies(declared) == [], f"{copies(declared)}")
    undeclared = _plant_a_copy(subject.copy(), COPY_LENGTH)
    undeclared.quoted = [{"sentence": "a sentence sharing nothing with it",
                          "document": "docs/a-document.md"}]
    check("while a quoted sentence the copy is not inside exempts nothing",
          len(copies(undeclared)) == 1, f"{copies(undeclared)}")
    mid_word = _plant_a_copy(subject.copy(), COPY_LENGTH)
    mid_word.quoted = [{"sentence": "x" + " ".join(A_RULE.split()[:COPY_LENGTH]) + "y",
                        "document": "docs/a-document.md"}]
    check("and a sentence carrying the copy only inside longer words exempts nothing",
          len(copies(mid_word)) == 1, f"{copies(mid_word)}")
    fenced = subject.copy()
    _add(fenced, "docs/a-document.md", f"\n```\n{A_RULE}\n```\n")
    _add(fenced, "carriers/a-role/CARRIER.md", f"\n~~~\n{A_RULE}\n~~~\n")
    check("a copy inside fenced blocks does not appear", copies(fenced) == [],
          f"{copies(fenced)}")
    headed = subject.copy()
    _add(headed, "docs/a-document.md", f"\n## {A_RULE}\n")
    _add(headed, "carriers/a-role/CARRIER.md", f"\n{A_RULE}\n{'-' * 8}\n")
    check("a copy in a heading, `#` or underlined, does not appear",
          copies(headed) == [], f"{copies(headed)}")
    setext = subject.copy()
    wrapped_heading = f"\n{A_RULE}\nand its second line\n=====\n"
    _add(setext, "docs/a-document.md", wrapped_heading)
    _add(setext, "carriers/a-role/CARRIER.md", wrapped_heading)
    check("a setext heading wrapped over two lines is a heading on both of them",
          copies(setext) == [], f"{copies(setext)}")
    broken = subject.copy()
    _add(broken, "docs/a-document.md", f"\n- {A_RULE}\n---\n")
    _add(broken, "carriers/a-role/CARRIER.md", f"\n- {A_RULE}\n---\n")
    check("while a list item above a thematic break is still prose",
          [copy["words"] for copy in copies(broken)] == [len(A_RULE.split()) + 1],
          f"{copies(broken)}")
    fronted = subject.copy()
    fronted.text["docs/a-document.md"] = (
        f"---\ndescription: {A_RULE}\n---\n\n" + _written(fronted, "docs/a-document.md")
    )
    _add(fronted, "carriers/a-role/CARRIER.md", f"\ndescription: {A_RULE}\n")
    check("frontmatter is not prose", copies(fronted) == [], f"{copies(fronted)}")
    repeated = subject.copy()
    _add(repeated, "docs/a-document.md", "\n" + "x y z " * 400 + "\n")
    _add(repeated, "carriers/a-role/CARRIER.md", "\n" + "x y z " * 400 + "\n")
    check(
        "a stretch repeated through two documents is one run, not one per pair of places",
        [copy["words"] for copy in copies(repeated)] == [1200], f"{len(copies(repeated))}",
    )
    spanning = subject.copy()
    half = len(A_RULE.split()) // 2
    _add(spanning, "docs/a-document.md", f"\n{A_RULE}\n")
    _add(spanning, "carriers/a-role/CARRIER.md", (
        "\n" + " ".join(A_RULE.split()[:half]) + "\n\n## A heading\n\n"
        + " ".join(A_RULE.split()[half:]) + "\n"
    ))
    check("and a run does not span a heading between its halves",
          sorted(copy["words"] for copy in copies(spanning)) == [half, half],
          f"{copies(spanning)}")
    off = _plant_a_copy(subject.copy(), COPY_LENGTH)
    off.copied_words = None
    report = " ".join(copy_report(off))
    check("with N absent the report says it is off", "off" in report, report[:120])
    check("and looks for nothing", copies(off) == [], f"{copies(off)}")
    with_copy = _plant_a_copy(subject.copy(), COPY_LENGTH)
    shown = " ".join(copy_report(with_copy))
    check(
        "the report prints the copy with both places",
        "docs/a-document.md:5" in shown and "carriers/a-role/CARRIER.md:9" in shown,
        shown[:200],
    )
    for label, planted in (("a copy found", with_copy), ("the report off", off)):
        with contextlib.redirect_stdout(io.StringIO()):
            status = hold(planted)
        check(f"{label} leaves the documents run's status at 0", status == 0, f"{status}")
    red = _plant_an_unclosed_fence(_plant_a_copy(subject.copy(), COPY_LENGTH))
    with contextlib.redirect_stdout(io.StringIO()):
        status = hold(red)
    check("and a red run with a copy in it stays 1, not another status", status == 1,
          f"{status}")

    # ⛔ The third state's own obligation, which is the same shape: the rows a
    # project declines to enforce are counted on every run, and where that is
    # all of them the run says which three checks hold nothing.
    none_enforced = _plant_a_graph_that_enforces_nothing(subject.copy())
    said = " ".join(warnings(none_enforced))
    check("a graph that enforces nothing is warned about", bool(said))
    check("and the warning names the checks it empties", "HOLD NOTHING" in said,
          said[:140])
    check(
        "and the three graph checks come back with nothing rather than a red",
        not any(
            by_name[name](none_enforced)
            for name in ("a document names only what its row allows",
                         "a row names only edges the text carries",
                         "every document is reachable from an entry point")
        ),
    )
    check(
        "while the governed set, the forbidden names and the blocks are still held",
        bool(by_name["no forbidden name appears"](
            _plant_a_forbidden_name(_plant_a_graph_that_enforces_nothing(subject.copy()))
        )),
    )
    some_enforced = _plant_a_row_that_does_not_enforce_its_edge(subject.copy())
    partly = " ".join(warnings(some_enforced))
    check("a partly enforced graph names the rows it does not enforce",
          "docs/a-document.md" in partly, partly[:140])
    check("and does not claim the checks hold nothing", "HOLD NOTHING" not in partly)

    # ⛔ *No row* against `may_name: null`, which are two answers.
    no_row = _drop_a_row(subject.copy())
    check("a document with no row is not reported as one the project left unenforced",
          no_row.unenforced == [], f"{no_row.unenforced}")
    check("and nothing warns about it, its links being read from its text",
          warnings(no_row) == [], f"{warnings(no_row)}")
    check("while a row stating null is reported as unenforced",
          _plant_a_row_that_does_not_enforce_its_edge(subject.copy()).unenforced
          == ["docs/a-document.md"])

    reachable = by_name["every document is reachable from an entry point"]
    pair = reachable(_plant_an_unreached_pair_and_no_row_anywhere(subject.copy()))
    check("an unreached document and the one it links are both named, and nothing else is",
          sorted(problem.split(":")[0] for problem in pair)
          == ["docs/island.md", "docs/undeclared.md"], f"{pair}")
    unreached_null = _plant_an_unreached_null_row_beside_one_with_no_row(subject.copy())
    beside_null = reachable(unreached_null)
    check("beside rows that all state null, only the document with no row is reported",
          [problem.split(":")[0] for problem in beside_null] == ["docs/undeclared.md"],
          f"{beside_null}")
    said_of_null = " ".join(warnings(unreached_null))
    check("and the run says that an unreached document with a null row is not reported",
          "docs/orphan.md" in said_of_null
          and "one that nothing reaches is not reported" in said_of_null, said_of_null)
    red_with_no_row = io.StringIO()
    with contextlib.redirect_stdout(red_with_no_row):
        red_status = hold(_plant_a_missing_file_linked_with_no_row(subject.copy()))
    check("a red run with no row still says that the two edge checks hold nothing",
          red_status == 1 and "the two edge checks HOLD NOTHING" in red_with_no_row.getvalue(),
          red_with_no_row.getvalue()[:400])
    only_null = reachable(_plant_a_document_only_a_null_row_reaches(subject.copy()))
    check("and a full set of rows still reports the document only a null row reaches",
          [problem.split(":")[0] for problem in only_null] == ["docs/further.md"],
          f"{only_null}")
    missing = by_name["every link resolves"](
        _plant_a_missing_file_linked_with_no_row(subject.copy()))
    check("a missing target linked from a document with no row is named with its document",
          len(missing) == 1 and missing[0].startswith("README.md:")
          and "docs/gone.md" in missing[0], f"{missing}")

    def summary_of(held: Subject) -> str:
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            hold(held)
        return printed.getvalue().strip().splitlines()[-1]

    full = summary_of(subject.copy())
    check("the summary over a full set of rows keeps its words",
          full.startswith("all 3 governed document(s) have a row; 3 of them name only what "
                          "their row allows and all of it, and are reached from an entry "
                          "point; every relative link reaches"), full)
    partial = summary_of(_drop_a_row(subject.copy()))
    check("over some rows it counts them, and says every document is reached",
          partial.startswith("2 of 3 governed document(s) have a row; 2 of them ")
          and "every governed document is reached from an entry point" in partial, partial)
    without = summary_of(_drop_every_row(subject.copy()))
    check("and over none it says that no row restricts what a document may name",
          without.startswith("0 of 3 governed document(s) have a row; the 3 with no row are "
                             "reached from an entry point, and no row restricts"), without)

    # ⛔ The two forms of a row, and the sentence a wrapped document carries --
    # each a false refusal this file's own first form produced.
    check("the optional closing delimiter is discounted",
          cells("| a | b |") == cells("| a | b") == 2,
          f"{cells('| a | b |')} vs {cells('| a | b')}")
    escaped_at_the_end = cells(r"| a | b \|")
    check("and an escaped pipe at the end of a row is not discounted",
          escaped_at_the_end == 2, f"{escaped_at_the_end}")
    check("a ragged row is still ragged once both are discounted",
          cells("| one |") != cells("| a | b |"))
    check("a wrapped sentence is found",
          flat("a claim\nacross a break") == "a claim across a break")

    # The glob semantics, which is where this file deliberately differs from
    # § 15's and the difference is asserted rather than described.
    check("a root glob does not cross a separator", not governed("docs/a.md", ["*.md"]))
    check("and matches the root's own file", governed("a.md", ["*.md"]))
    check("a doubled glob crosses one", governed("docs/deep/a.md", ["docs/**/*.md"]))
    check("and matches with nothing between", governed("docs/a.md", ["docs/**/*.md"]))
    check("a named directory glob matches one level",
          governed("carriers/a/CARRIER.md", ["carriers/*/CARRIER.md"]))
    check("and not two", not governed("carriers/a/b/CARRIER.md", ["carriers/*/CARRIER.md"]))

    import globs
    disagree = [
        (path, pattern)
        for path in ("a.md", "docs/a.md", "docs/deep/a.md", "carriers/a/CARRIER.md",
                     "carriers/a/b/CARRIER.md", "xdocs/a.md", "a+md")
        for pattern in ("*.md", "docs/**/*.md", "carriers/*/CARRIER.md", "**/*.md", "docs/**",
                        "?.md")
        if governed(path, [pattern]) != bool(globs.glob(pattern).fullmatch(path))
    ]
    check("the configuration reader's globs govern the same documents these do",
          disagree == [], f"{disagree}")

    # Both forms of naming, each asserted alone: a reader of one reports the
    # other as an edge the row invented.
    documents = {"README.md": None, "docs/a-document.md": None}
    check("a link target is an edge",
          names("[x](docs/a-document.md)", "README.md", documents) == {"docs/a-document.md"})
    check("a relative link is resolved against the naming document",
          names("[x](../README.md)", "docs/a-document.md", documents) == {"README.md"})
    check("a bare path in prose is an edge",
          names("see docs/a-document.md", "README.md", documents) == {"docs/a-document.md"})
    check("an absolute link is not an edge",
          names("[x](https://example.invalid/README.md)", "docs/a-document.md", {}) == set())
    check("a document does not name itself",
          names("README.md names README.md", "README.md", documents) == set())

    # ⛔ A project's own spelling, for a role carrier the text names by its slug:
    # the path form reports each of those declared edges as dropped.
    slugged = {"carriers/a-role/CARRIER.md": r"(?<![\w-])a-role(?![\w-])"}
    check("a document is named by the spelling its row states",
          names("hand it to a-role next", "README.md", slugged)
          == {"carriers/a-role/CARRIER.md"})
    check("and the spelling is held to its own boundary",
          names("hand it to a-role-two next", "README.md", slugged) == set())
    # ⚠️ The first form of this assertion used the slug's own pattern and was
    # wrong rather than failing: `a-role` occurs inside `carriers/a-role/…`, and
    # the slug's leading boundary admits a `/` on purpose. The spelling here
    # therefore shares nothing with the path.
    titled = {"carriers/a-role/CARRIER.md": r"the role's own file"}
    check("a path is not a mention where the row states another spelling",
          names("see carriers/a-role/CARRIER.md", "README.md", titled) == set())
    check("and that spelling is",
          names("stated in the role's own file", "README.md", titled)
          == {"carriers/a-role/CARRIER.md"})
    check("but a link to it resolves whatever the spelling is",
          names("[x](carriers/a-role/CARRIER.md)", "README.md", titled)
          == {"carriers/a-role/CARRIER.md"})

    # ⛔ The boundary, on three names of which each longer one ends in the
    # shortest. Without it a substring test reports an edge to the root file
    # from every document naming either of the others.
    rooted = {"CLAUDE.md": None, "tech/CLAUDE.md": None, "a_site-CLAUDE.md": None}
    check("a bare path at a boundary is a mention",
          names("see CLAUDE.md for the route", "README.md", rooted) == {"CLAUDE.md"})
    check("a path under a directory is not a mention of the root's own file",
          names("see tech/CLAUDE.md", "README.md", rooted) == {"tech/CLAUDE.md"})
    check("and a path prefixed with a hyphenated name is not either",
          names("see a_site-CLAUDE.md", "README.md", rooted)
          == {"a_site-CLAUDE.md"})
    check("a mention ending a sentence is still a mention",
          names("the rest is in CLAUDE.md.", "README.md", rooted) == {"CLAUDE.md"})
    check("a longer name sharing the leading path is not a mention",
          names("see CLAUDE.md-draft", "README.md", rooted) == set())

    # The index, against a repository built for it: the one thing memory cannot
    # assert is that `git ls-files` is what the set comes from.
    with tempfile.TemporaryDirectory() as where:
        root = _a_repository(where)
        facet: Block = {
            "carrier": LIST,
            "files": ["*.md", "docs/**/*.md"],
            "entry_points": ["README.md"],
            "graph": [
                {"document": "README.md", "may_name": ["docs/a-document.md"],
                 "derived_from": []},
                {"document": "docs/a-document.md", "may_name": [], "derived_from": []},
            ],
            "forbidden": [],
            "quoted": [],
        }
        live = read_subject(root, facet)
        check(
            "a real tree's governed set is read from the index, the unindexed file left out",
            live.set_now == ["README.md", "docs/a-document.md"],
            f"read {live.set_now}",
        )
        check("and that tree is green", not any(run(live).values()), f"{run(live)}")

        no_rows: Block = {**facet, "graph": []}
        check("the same tree is green with no row stated",
              not any(run(read_subject(root, no_rows)).values()),
              f"{run(read_subject(root, no_rows))}")
        addition = os.path.join(root, "docs", "added.md")
        with open(addition, "w", encoding="utf-8") as handle:
            handle.write("# Added\n")
        subprocess.run(["git", "-C", root, "add", "docs/added.md"], check=True,
                       capture_output=True)
        unlinked = run(read_subject(root, no_rows))[
            "every document is reachable from an entry point"]
        check("a new document nothing links is red there, and named",
              len(unlinked) == 1 and unlinked[0].startswith("docs/added.md:"), f"{unlinked}")
        with open(os.path.join(root, "README.md"), encoding="utf-8") as handle:
            before = handle.read()
        with open(os.path.join(root, "README.md"), "a", encoding="utf-8") as handle:
            handle.write("\nAnd [an addition](docs/added.md).\n")
        check("and green once a document links it, with no edit of the configuration",
              not any(run(read_subject(root, no_rows)).values()),
              f"{run(read_subject(root, no_rows))}")
        with open(os.path.join(root, "README.md"), "w", encoding="utf-8") as handle:
            handle.write(before)
        subprocess.run(["git", "-C", root, "rm", "-qf", "docs/added.md"], check=True,
                       capture_output=True)

        # ⛔ A link resolves against the index, and a markdown target the globs
        # do not govern is read off the tree for its headings: the two halves
        # memory cannot assert, each asserted here on a real repository.
        os.makedirs(os.path.join(root, "vendor"))
        with open(os.path.join(root, "vendor", "notes.md"), "w", encoding="utf-8") as handle:
            handle.write("# Notes\n\n## A heading\n")
        subprocess.run(
            ["git", "-C", root, "add", "vendor/notes.md"], check=True, capture_output=True,
        )
        with open(os.path.join(root, "README.md"), "a", encoding="utf-8") as handle:
            handle.write("\nThe [notes](vendor/notes.md#a-heading) are vendored.\n")
        linked = run(read_subject(root, facet))["every link resolves"]
        check("an ungoverned markdown target is read off the tree for its headings",
              linked == [], f"{linked}")
        with open(os.path.join(root, "README.md"), "a", encoding="utf-8") as handle:
            handle.write("\nA [draft](docs/unindexed.md) nobody added.\n")
        linked = run(read_subject(root, facet))["every link resolves"]
        check("a link to a file on disk that the index does not hold is reported",
              len(linked) == 1 and "docs/unindexed.md" in linked[0], f"{linked}")

    _budget_suite(check)

    if failures:
        print(
            f"\n{failures} assertion(s) did not hold. A check that cannot fail is not a "
            "check, and an exemption that cannot pass is not an exemption."
        )
    return 1 if failures else 0


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    skills_root: str
    self_test: bool


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Hold a project's prose documents to what its configuration states.",
    )
    parser.add_argument(
        "--skills-root",
        default=".",
        help="the root the configuration is resolved relative to (§ 1)",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="assert each check reddens on its planted violations and stays green on "
        "each planted exemption, then stop",
    )
    args = parser.parse_args(argv, namespace=_Arguments())

    if args.self_test:
        print(
            "Asserting the checks redden on each planted violation "
            f"({len(VIOLATIONS)}), stay green on each planted exemption "
            f"({len(EXEMPTIONS)}), and read a repository built for it:"
        )
        return self_test()

    try:
        config = reader.load(args.skills_root)
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 1

    facet = reader.as_block(config.get(FACET))
    if budget_only(facet):
        return hold_budget(read_subject(os.path.abspath(args.skills_root), facet))
    if facet.get("carrier") != LIST:
        # ⛔ Not a verdict. A project that governs no document has no subject
        # here, and a run that printed green would be a check holding nothing
        # (§ 38) -- so this says what is absent and exits neither green nor red.
        print(
            f"`{FACET}.carrier` is {facet.get('carrier')!r}, so this project governs no "
            "document and this check has no subject. ⛔ That is not a statement that the "
            "documents agree: there is no graph to stand down from. A project in that "
            "position runs no such check -- while an entry mirroring `--self-test` "
            "answers about this carrier rather than about this tree and is permitted "
            "beside the absence. What it decided instead: "
            f"{' '.join(str(facet.get('absent_reason')).split())}",
            file=sys.stderr,
        )
        return 2

    return hold(read_subject(os.path.abspath(args.skills_root), facet))


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
