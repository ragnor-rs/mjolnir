#!/usr/bin/env python3
"""Hold this repository's single-authority claim to its own statement.

The configuration surface declares itself the single statement of every rule and
flow of the shared procedure, and the documents beside it explain or record
without being a second authority. This script is what makes that claim a
property of the gate rather than of whoever happens to read the diff.

It derives every expectation from the surface at run time: the section list from
its headings, the key vocabulary from its fenced blocks, the citation targets
from its anchors. It hardcodes grammar only -- heading syntax, the anchor rule,
the binding marker, and which document plays which role. Adding a section to the
surface therefore changes what this script expects without changing this script,
which is the whole point: a check that restated the principles would be one more
copy of them, and a copy that has to be kept in sync is the defect rather than
the maintenance burden.

What it cannot check is fidelity -- whether a document's paraphrase still matches
the section it cites. That is the *quoting* kind of check, which goes red on an
innocent reword and green when a claim is reworded into its opposite. The checks
here are all of the *computed* and *forbidding* kinds.

Two things it reports rather than holds, for the same reason: resolving a
citation costs the whole document it points into, so the run prints what each
file costs a reader, and how many citations name a section where a subsection
may be the smaller home. Which subsection states a given fact is the *quoting*
kind again, so that half is a count and not a verdict.

Usage:
    check_single_source.py              hold the tree to the surface
    check_single_source.py --self-test  assert every check reddens on each of its
                                        planted violations, then hold the tree
"""

from __future__ import annotations

import fnmatch
import glob
import os
import re
import sys
import textwrap
from dataclasses import dataclass, field
from typing import Callable, Iterator, Optional, Protocol, Sequence, TypeVar, Union
from unittest import mock

# --- what plays which role -------------------------------------------------
#
# Grammar, not content. A markdown document at the repository root or anywhere
# under docs/ that is absent from this map fails rather than being skipped: a new
# store of prose is exactly the thing that quietly becomes a second authority.

SURFACE = "plugins/mjolnir/config/schema.md"
SURFACE_NAME = os.path.basename(SURFACE)
# ⛔ The surface is the index above and the parts in this directory beside it, read as one text in
# the order their names sort -- `config.read_surface`'s reading, which every script shares. A
# citation names a part and a heading within it: the code host slugs a repeated heading per file.
PARTS = os.path.splitext(SURFACE)[0]
PARTS_NAME = os.path.basename(PARTS)
READER = "README.md"
RULINGS = "docs/divergences-and-rulings.md"
# The document that records what each gate checks, this one included.
RECORD = "docs/single-source-of-truth/02-the-three-kinds-and-why-one-of-them-is.md"
SPLIT_DOCUMENTS = "docs"
PARTS_HEADING = "## The parts"
# Where a carrier of the loop lives, stated once: the classification rule below
# reads it, and so do both halves of check 11. ⛔ Written a second time it would
# be the restated fact this file's own review lens names, one directory over.
CARRIERS = "plugins/mjolnir/skills"

# A document either explains the surface, records how a divergence was settled, or
# carries procedure for one role. The first two may not state a rule; procedure
# may, by the surface's own boundary rule, so check 4 leaves it alone -- but its
# citations are still held, because a dead citation in a skill is a dead citation.
EXPLAINS, RECORDS, PROCEDURE = "explains", "records", "procedure"

# ⛔ **Rules and not an enumeration**, which is this file's own first-class
# finding applied to itself: a list of the documents would be a second edit for
# each new one, and the second being forgotten is a document outside it. Which
# documents are governed is `documents.files` in the configuration, read by
# `documents.py` against `schema.md § 38`; what is here is the *kind*, which is this project's
# own taxonomy of its prose and is no adopter's to inherit.
#
# ⚠️ Ordered, and the first match wins: the skills pattern is narrower than the
# fallback below it, and a rule matching no file at all is reported rather than
# left to rot.
ROLE_RULES = [
    # ⛔ Every role carrier as one rule, which is where the enumeration genuinely
    # was a copy: each of them is a carrier because of where it sits, and one
    # more would have had to be written down twice.
    (f"{CARRIERS}/*/SKILL.md", PROCEDURE),
    # A reference a carrier names with the condition a run reads it on is that carrier's own
    # procedure, by schema.md § 38, so its citations are held like the carrier's. ⛔ One level:
    # `classifies` keeps every `*` inside one path segment, so a file under a reference
    # directory's own subdirectory is classified by nothing and check 0 reports it.
    (f"{CARRIERS}/*/references/*.md", PROCEDURE),
    # A subagent a role dispatches is procedure for that dispatch, by the same boundary rule.
    ("plugins/mjolnir/agents/*.md", PROCEDURE),
    (RULINGS, RECORDS),
    ("docs/divergences-and-rulings/*.md", RECORDS),
    ("docs/building-itself.md", RECORDS),
    ("docs/test-first-for-a-model-writer.md", RECORDS),
    ("docs/test-first-for-a-model-writer/*.md", RECORDS),
    ("CHANGELOG.md", RECORDS),
    (READER, EXPLAINS),
    ("docs/artifacts.md", EXPLAINS),
    ("docs/build-surface.md", EXPLAINS),
    ("docs/build-surface/*.md", EXPLAINS),
    ("docs/configuration-surface.md", EXPLAINS),
    ("docs/configuration-surface/*.md", EXPLAINS),
    ("docs/single-source-of-truth.md", EXPLAINS),
    ("docs/single-source-of-truth/*.md", EXPLAINS),
    ("docs/working-on-the-toolkit.md", EXPLAINS),
    # ⛔ **And no catch-all.** One was written here and it silently retired this
    # file's own first check: with every `*.md` falling under a default, a new
    # store of prose could never be *unclassified*, and the two plants asserting
    # that a new document fails rather than being skipped both stayed green. The
    # names above are each a statement of a **kind**, which lives nowhere
    # else -- not a second copy of `documents.graph`, which states what a
    # restricted document may name.
]

MAY_NOT_STATE_A_RULE = (EXPLAINS, RECORDS)


def classifies(pattern: str, path: str) -> bool:
    """Whether a rule of `ROLE_RULES` names this path.

    ⛔ Segment by segment, because `fnmatch`'s `*` crosses a `/`: matched whole, the
    reference rule would classify a file any depth below a reference directory, and the
    one-level layout schema.md § 38 states would be held by nothing.
    """
    if path == pattern:
        return True
    parts, globs = path.split("/"), pattern.split("/")
    return len(parts) == len(globs) and all(
        fnmatch.fnmatchcase(part, glob) for part, glob in zip(parts, globs)
    )


def role_of(path: str) -> str | None:
    """The kind a document plays, by the first rule that matches it."""
    for pattern, kind in ROLE_RULES:
        if classifies(pattern, path):
            return kind
    return None

PROSE_GLOBS = ["*.md", "docs/**/*.md", "plugins/**/*.md"]
OWN_CONFIG = ".claude/mjolnir.yaml"
WORKFLOWS = ".github/workflows/*.yml"
CONFIG_GLOBS = [OWN_CONFIG, "plugins/mjolnir/config/examples/*.y*ml"]

# The column through which the decision record names each ruling's home. The
# table is found by this header rather than by a section heading, so renumbering
# a section is not a change this script has to be edited for.
OUTCOME_COLUMN = "Outcome lives in"
# What a ruling's ordinal cell holds: the number every `(N)` in the table cites it by.
RULING_ORDINAL = re.compile(r"[1-9][0-9]*")

# The marker a binding statement carries in this repository. A statement opens a
# line, optionally as a list item; the marker inside a table cell is prose about
# a rule rather than a statement of one.
BINDING = "⛔"
STATEMENT = re.compile(r"^\s*(?:[-*]\s+)?" + BINDING)

# How the front page names a carrier: as the command an adopter types, and as a
# link to the carrier's own directory in the inventory below it. A carrier is
# claimed in both places or in neither, which is what check 11 holds.
CARRIER_IN_PROSE = re.compile(rf"^{re.escape(CARRIERS)}/([^/]+)/SKILL\.md$")
FRONT_PAGE_COMMAND = re.compile(r"`/mjolnir:([a-z0-9][a-z0-9-]*)`")
FRONT_PAGE_INVENTORY = re.compile(rf"\]\({re.escape(CARRIERS)}/([^/)]+)/\)")

# The markers that direct a reader rather than inform one. The footprint counts
# both, because what a citation costs is not the file's length alone: a document
# of directives is read differently from a document of the same size that
# explains, and the count is the only part of that a machine can report.
#
# ⚠️ The advisory marker is its emoji form, variation selector included. The bare
# codepoint would also match it, and would then count the one bare instance in
# this tree -- a script's output quoted inside a code span, which is a marker
# being shown rather than a marker directing anybody.
DIRECTIVE = (BINDING, "⚠️")

# A citation of the surface: a link whose target is the surface and whose
# fragment names a section of it. The path is checked, not only the fragment --
# a fragment that resolves against a path that does not is a dead link with a
# green gate.
SURFACE_PATH = (r"[^)\s#]*?(?:" + re.escape(SURFACE_NAME) + r"|" + re.escape(PARTS_NAME)
                + r"/[^)\s#/]+\.md)")
CITATION = re.compile(r"\]\((?P<path>" + SURFACE_PATH + r")#(?P<anchor>[^)\s]+)\)")
# Any citation into a markdown heading, which is the form above widened off the
# surface's own name: a document citing another document resolves the same way
# and was held by nothing. ⛔ The path is **optional**, because the same rename
# kills `](#a-heading)` in the citing document itself and that form matches
# neither pattern -- the citing document is the target where it is absent.
DOCUMENT_CITATION = re.compile(r"\]\((?P<path>[^)\s#]*\.md)?#(?P<anchor>[^)\s]+)\)")

# The two homes a ruling's outcome may have. `the skill` is permitted only
# alongside one of them, for a role whose outcome is split between the surface
# and the skill that carries it.
OUTCOME_IN_SURFACE = re.compile(
    r"\[schema § (?P<section>[^\]]+)\]\((?P<path>" + SURFACE_PATH + r")#(?P<anchor>[^)]+)\)"
)
OUTCOME_IN_WORK_ITEM = re.compile(r"#(?P<number>\d+), until extracted")
# The ordinal a section label opens with, where it has one: `6`, `4.1`, and the
# `10 → Where a tree is created` form the documents already use in prose. What
# is cross-checked is the top-level number, which is what an anchor resolves to.
# ⛔ Without this, `4.1` and the arrow form fall into the branch for sections
# that carry no number at all and are refused as not existing, which is false of
# the surface and points a reader at renaming a correctly-named section.
LEADING_ORDINAL = re.compile(r"^(?P<number>\d+)(?:\.\d+)*(?:\s*(?:→|->)\s*.*)?$")
OUTCOME_ALSO_IN_SKILL = "the skill"


def anchor(heading: str) -> str:
    """Slug a heading the way the code host does.

    Note the per-space replacement: collapsing whitespace instead produces a
    single hyphen where the host produces two, which is a false red waiting to
    happen on any heading containing a dash surrounded by spaces.
    """
    text = heading.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


FENCE_DELIMITER = re.compile(r"^[ \t]*(?P<delim>`{3,}|~{3,})(?P<info>[^\n]*)$")

# ⛔ Every reader below is a pure function of one document's text and every one of
# them is asked the same question many times over -- the heading scan alone once
# per citation. ⚠️ Cached because it was measured: uncached, one gate's run walked
# the same documents often enough to take ten times as long as the scan itself
# costs, which reads as a slow machine rather than as a reading repeated.
_Read = TypeVar("_Read")


def _named(match: re.Match[str], group: Union[str, int]) -> str:
    """The text a group the pattern always fills matched."""
    found: str = match.group(group)
    return found


def _cache(reader: Callable[[str], _Read]) -> Callable[[str], _Read]:
    """`reader`, remembering its answer for each text it has been asked about."""
    memo: dict[str, _Read] = {}

    def cached(text: str) -> _Read:
        if text not in memo:
            memo[text] = reader(text)
        return memo[text]

    return cached


@_cache
def fences(text: str) -> tuple[tuple[int, int | None], ...]:
    """(opening line index, closing line index or `None`) for every fenced block.

    ⛔ **One fence walker, read by the heading scan, by `shown_spans` and by the
    unclosed-fence check.** Each of those carried a grammar of its own and the
    three disagreed, which is the defect this file exists against with the copies
    inside the file that holds it: the heading scan toggled on any ```` ``` ````
    line, the shown-region scan knew ```` ~~~ ```` as well, and the check counted
    delimiters. ⚠️ Measured, all three at once: one stray ```` ~~~ ```` line took
    a document's citations from sixty-four to nought with every check green,
    because the scan that stopped reading and the check that would have said so
    were looking for different characters.

    ⛔ **A closer is the opener's own character, at least as long, and alone on
    its line** -- the markdown rule, and the reason a four-backtick block showing
    a bare ```` ``` ```` delimiter is one fence rather than three. A parity count
    reads that correct document as unbalanced, which is a refusal of the exact
    prose somebody documenting this check would write.
    """
    out: list[tuple[int, int | None]] = []
    opened: tuple[int, str] | None = None
    for index, line in enumerate(text.splitlines()):
        match = FENCE_DELIMITER.match(line)
        if not match:
            continue
        delim: str = match.group("delim")
        info: str = match.group("info")
        if opened is None:
            # ⚠️ A backtick fence's info string may not carry a backtick, which
            # is what makes ```` ```` ```` an opener and not an info string.
            if delim[0] == "`" and "`" in info:
                continue
            opened = (index, delim)
            continue
        at, open_delim = opened
        if delim[0] == open_delim[0] and len(delim) >= len(open_delim) \
                and not info.strip():
            out.append((at, index))
            opened = None
    if opened is not None:
        out.append((opened[0], None))
    return tuple(out)


@_cache
def fenced_lines(text: str) -> frozenset[int]:
    """Every line index inside a fenced block, the delimiters included."""
    lines = text.splitlines()
    covered: set[int] = set()
    for at, closed in fences(text):
        covered.update(range(at, (closed if closed is not None else len(lines) - 1) + 1))
    return frozenset(covered)


@_cache
def outline(text: str) -> tuple[tuple[int, int, str, str], ...]:
    """(line index, level, title, anchor) in document order, outside fenced blocks.

    Repeats carry the host's `-1`, `-2` suffixes, so a citation of the second
    section with a given title resolves and the first does not stand in for it.

    The line index is here so that a section's own extent is read from the same
    scan its anchor is: a second walk looking the headings up again would be a
    second reading of the document, free to disagree with this one about which
    `## Title` inside a fenced block is a heading.
    """
    out: list[tuple[int, int, str, str]] = []
    seen: dict[str, int] = {}
    fenced = fenced_lines(text)
    for index, line in enumerate(text.splitlines()):
        if index in fenced:
            continue
        match = re.match(r"^(#{1,6})\s+(.*)", line)
        if not match:
            continue
        title_text: str = match.group(2)
        hashes: str = match.group(1)
        title = title_text.strip()
        base = anchor(title)
        nth = seen.get(base, 0)
        seen[base] = nth + 1
        out.append((index, len(hashes), title, base if nth == 0 else f"{base}-{nth}"))
    return tuple(out)


@_cache
def headings(text: str) -> tuple[tuple[int, str, str], ...]:
    """(level, title, anchor) in document order, outside fenced blocks."""
    return tuple((level, title, slug) for _at, level, title, slug in outline(text))


SHOWN_RATHER_THAN_WRITTEN = re.compile(
    # An HTML comment, and a code span. ⚠️ **The fenced block is not an arm
    # here**: it is `fences` above, which every reader of a fence shares.
    # ⛔ **The comment arm runs to the end of the document where nothing closes
    # it**, which is not tidiness: a comment somebody left open shows nothing in
    # the rendered document, so a citation inside it is a citation no reader can
    # follow, and reading it as live refuses a link that is not there.
    # ⛔ **The code-span arm is held to one line**, which is the one place this
    # must not be greedy: a span may cross a wrap in markdown, but an odd
    # backtick anywhere then pairs with the next one a paragraph away and
    # swallows every citation between them -- measured, a citation in ordinary
    # prose going unread and its subsection reported as motivated by nothing.
    # ⛔ **And an indented block is deliberately not an arm.** Four spaces is a
    # code block only where it is not a list continuation, which needs a list
    # parser -- and without one the arm dropped five live citations written as
    # continuation lines, which is the silent direction. A citation inside a
    # four-space block is read as live; the record states that residue.
    r"<!--.*?(?:-->|\Z)"
    r"|(?P<ticks>`+)(?:(?!(?P=ticks))[^\n])*(?P=ticks)",
    re.S | re.M,
)
# A fragment the host resolves that names no heading: a line range.
A_LINE_RANGE = re.compile(r"^L\d+(?:C\d+)?(?:-L?\d+(?:C\d+)?)?$")
# A link that leaves this repository's own tree: an absolute address.
# ⛔ **Not resolvable here, and refusing it is wrong rather than strict.** Such a
# link names a **ref** -- `blob/main/…` is a claim about the integration branch,
# not about this tree -- so a reader holding it against this tree's headings
# would refuse a working link on a branch and admit a dead one after a rename
# somewhere else. ⚠️ Measured as a refusal of a link whose path *and* fragment
# both resolve: joined onto a document's own directory it became `https:/…`, one
# slash eaten by the path normaliser, and the message then said the path was
# dead. The sibling reader answered green on the same line, which is two readers
# disagreeing about one citation.
AN_ABSOLUTE_LINK = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)


@_cache
def line_offsets(text: str) -> tuple[int, ...]:
    """The start offset of every line, so a line reader and an offset reader agree."""
    offsets, at = [], 0
    for line in text.splitlines(keepends=True):
        offsets.append(at)
        at += len(line)
    return tuple(offsets)


@_cache
def shown_spans(text: str) -> tuple[tuple[int, int], ...]:
    """(start, end) offsets of every region that **shows** markdown rather than being it.

    ⛔ So that a link quoted as an example is not read as a live citation, the way
    `outline` already refuses a `## Title` inside a fence. ⛔ **Both citation
    readers use it**, the surface's own included.

    ⛔ **The fenced regions come from `fences`, which `outline` reads too**, so a
    heading the one scan skips and a citation the other skips are the same bytes
    by construction rather than by two groups of characters staying in step.
    """
    offsets = line_offsets(text)
    lines = text.splitlines()
    spans = []
    for at, closed in fences(text):
        stop = (offsets[closed] + len(lines[closed])
                if closed is not None else len(text))
        spans.append((offsets[at], stop))
    for match in SHOWN_RATHER_THAN_WRITTEN.finditer(text):
        if not any(start <= match.start() < stop for start, stop in spans):
            spans.append(match.span())
    return tuple(sorted(spans))


@_cache
def shown_lines(text: str) -> frozenset[int]:
    """Every line index a shown region covers, for a reader that walks lines.

    ⛔ Derived from `shown_spans` rather than from a scan of its own, for the
    reason `fences` states: a second reading is a second grammar.

    ⛔ **The spans are read once**, not per line. ⚠️ Measured: asked inside the
    loop it is a scan of the whole document for every line of it, which took this
    gate's run from three seconds to over five minutes -- the shape that looks
    like a hang rather than a cost.
    """
    offsets = line_offsets(text)
    lines = text.splitlines()
    spans = shown_spans(text)
    return frozenset({
        index for index, start in enumerate(offsets)
        if any(begin < start + max(len(lines[index]), 1) and start < end
               for begin, end in spans)
    })


def split_row(line: str) -> list[str]:
    """Split a table row on its unescaped pipes."""
    cells: list[str] = re.split(r"(?<!\\)\|", line.strip().strip("|"))
    return [cell.strip() for cell in cells]


class Tree:
    """The files the claim spans, in memory, so a violation can be planted."""

    def __init__(self, root: str):
        self.root = root
        self.text: dict[str, str] = {}
        self.parts = sorted(
            os.path.relpath(path, self.root).replace(os.sep, "/")
            for path in glob.glob(self._abs(f"{PARTS}/*.md"))
        )
        self.prose = self._glob(PROSE_GLOBS)
        self.configs = self._glob(CONFIG_GLOBS)
        self.empty_globs = [p for p in PROSE_GLOBS + CONFIG_GLOBS if not glob.glob(self._abs(p), recursive=True)]
        self.workflows = self._glob([WORKFLOWS])
        for path in [SURFACE] + self.parts + self.prose + self.configs + self.workflows:
            self.text[path] = self._read(path)

    def _glob(self, patterns: list[str]) -> list[str]:
        found: set[str] = set()
        for pattern in patterns:
            for path in glob.glob(self._abs(pattern), recursive=True):
                rel = os.path.relpath(path, self.root).replace(os.sep, "/")
                if rel != SURFACE and rel not in self.parts:
                    found.add(rel)
        return sorted(found)

    def _abs(self, rel: str) -> str:
        return os.path.join(self.root, rel)

    def _read(self, rel: str) -> str:
        with open(self._abs(rel), encoding="utf-8") as handle:
            return handle.read()

    def copy(self) -> "Tree":
        clone = Tree.__new__(Tree)
        clone.root = self.root
        clone.text = dict(self.text)
        clone.parts = list(self.parts)
        clone.prose = list(self.prose)
        clone.configs = list(self.configs)
        clone.workflows = list(self.workflows)
        clone.empty_globs = list(self.empty_globs)
        return clone

    # --- what the surface itself says ------------------------------------

    @property
    def surface(self) -> str:
        """The surface's whole text: every part in order, the first carrying the title."""
        return "\n".join(self.text[part] for part in self.parts)

    def whole(self, target: str, local: str) -> Optional[str]:
        """The anchor of the whole surface a citation of `target#local` lands on, or None.

        ⛔ Resolved against the headings of the file named and nowhere else, as the host resolves
        it: an anchor that some other part holds is not a heading of this one, and the index is
        no part at all -- it lists the parts and states no rule, so an anchor into it cites none.
        """
        if target not in self.parts:
            return None
        return self._part_anchors().get((target, local))

    def _part_anchors(self) -> dict[tuple[str, str], str]:
        """(part, anchor within it) -> the same heading's anchor in the whole text."""
        names: list[tuple[str, str]] = []
        for part in self.parts:
            names.extend((part, a) for _, _, a in headings(self.text[part]))
        found = [a for _, _, a in headings(self.surface)]
        return dict(zip(names, found)) if len(names) == len(found) else {}

    def headings(self, level: int | None = None) -> Sequence[tuple[int, str, str]]:
        found = headings(self.surface)
        return found if level is None else [h for h in found if h[0] == level]

    def anchors(self) -> set[str]:
        return {a for _, _, a in self.headings()}

    def sections(self) -> dict[str, str]:
        """Numbered `##` sections of the surface, by their number."""
        out = {}
        for _, title, _ in self.headings(2):
            match = re.match(r"(\d+)\.\s", title)
            if match:
                out[match.group(1)] = title
        return out

    def section_of(self) -> dict[str, str]:
        """Anchor -> the number of the `##` section it belongs to, if any."""
        out: dict[str, str] = {}
        current = None
        for level, title, slug in self.headings():
            if level <= 2:
                match = re.match(r"(\d+)\.\s", title)
                current = match.group(1) if match else None
            if current:
                out[slug] = current
        return out

    def unnumbered_of(self) -> dict[str, str]:
        """Anchor -> the title of the unnumbered `##` section it belongs to.

        The counterpart of `section_of` for the sections carrying no number, and
        ⛔ **deep anchors included for the same reason that one includes them**:
        an outcome may live in a `###` subsection, as ruling 11's does inside a
        numbered section. A map of each `##` heading's own anchor alone would be
        narrower than the branch it mirrors, and would refuse the one case the
        numbered-home limit was recorded against -- a procedure rule under the
        loop, which is a `###` beneath an unnumbered `##`.
        """
        out: dict[str, str] = {}
        current = None
        for level, title, slug in self.headings():
            if level <= 2:
                current = None if re.match(r"(\d+)\.\s", title) else title
            if current:
                out[slug] = current
        return out

    def outline(self) -> Sequence[tuple[int, int, str, str]]:
        return outline(self.surface)

    def section_shape(self) -> dict[str, tuple[str, list[str]]]:
        """`##` anchor -> (the section's own text, the titles of its subsections).

        The own text is what a citation of the section resolves to: everything
        between its heading and its first subsection. ⛔ Where that is empty the
        section is a *container* — it states nothing itself, so a citation of it
        names a heading and a list of subsections rather than a fact, and the
        motivation check reads it through its subsections rather than directly.
        """
        lines = self.surface.splitlines()
        marks = self.outline()
        shape: dict[str, tuple[str, list[str]]] = {}
        for i, (at, level, _title, slug) in enumerate(marks):
            if level != 2:
                continue
            ends = next((m[0] for m in marks[i + 1:]), len(lines))
            subs = []
            for _at, deeper, title, _slug in marks[i + 1:]:
                if deeper <= 2:
                    break
                if deeper == 3:
                    subs.append(title)
            shape[slug] = ("\n".join(lines[at + 1:ends]).strip(), subs)
        return shape

    def declared_keys(self) -> set[str]:
        keys = set()
        blocks: list[str] = re.findall(r"```yaml\n(.*?)```", self.surface, re.S)
        for block in blocks:
            for line in block.splitlines():
                match = re.match(r"^([a-z_][a-z0-9_]*):", line)
                if match:
                    keys.add(_named(match, 1))
        return keys

    def citations(self) -> list[tuple[str, str, str]]:
        """(citing document, link target resolved from it, anchor).

        ⛔ Skipping what is **shown** rather than written, the same scan the
        reader below uses: a citation of the surface quoted as an example is not
        a citation, and this reader refused one for as long as it has existed.
        """
        out = []
        for path in self.prose:
            text = self.text.get(path, "")
            shown = shown_spans(text)
            for match in CITATION.finditer(text):
                if any(start <= match.start() < end for start, end in shown):
                    continue
                if A_LINE_RANGE.match(match.group("anchor")):
                    continue
                if AN_ABSOLUTE_LINK.match(match.group("path")):
                    continue
                target = os.path.normpath(
                    os.path.join(os.path.dirname(path), match.group("path"))
                ).replace(os.sep, "/")
                out.append((path, target, match.group("anchor")))
        return out

    def cited(self) -> list[tuple[str, str, Optional[str]]]:
        """(citing document, target, the anchor of the whole surface it lands on, or None)."""
        return [(path, target, self.whole(target, found))
                for path, target, found in self.citations()]

    def _document_citations(self) -> Iterator[tuple[str, str, str, re.Match[str]]]:
        """(citing document, target, anchor, the match) for every one it holds.

        ⛔ The match is carried so a plant mutates the citation this reader
        selected rather than the first text that looks like it: an anchor's own
        spelling occurs more than once in these documents, and a replacement
        keyed on the anchor alone can land on another citation or on a line that
        is not one.
        """
        for path in [SURFACE] + self.parts + list(self.prose):
            text = self.text.get(path, "")
            shown = shown_spans(text)
            for match in DOCUMENT_CITATION.finditer(text):
                if any(start <= match.start() < end for start, end in shown):
                    continue
                if A_LINE_RANGE.match(match.group("anchor")):
                    continue
                named = match.group("path")
                # ⚠️ For the reason stated beside the pattern. This reader was
                # green on the shape its sibling refused, the path group not
                # matching an address with a scheme in it -- so the carve-out is
                # written here too rather than left as an accident of two
                # patterns, which is what let the two disagree.
                if named and AN_ABSOLUTE_LINK.match(named):
                    continue
                # ⛔ The citing document itself where no path is named, which is
                # the `](#a-heading)` form, and the resolved path otherwise.
                target = path if not named else os.path.normpath(
                    os.path.join(os.path.dirname(path), named)
                ).replace(os.sep, "/")
                # ⚠️ A citation **of** the surface is held one check up, by the
                # pattern scoped to its file name; what is excluded here is that
                # one and not the surface as a citer, whose own outbound
                # citations were held by neither reader. ⛔ A part citing another
                # part is held here, against that part's own headings.
                if (target == SURFACE or target in self.parts) and named \
                        and path not in self.parts:
                    continue
                if target in self.text:
                    yield path, target, match.group("anchor"), match

    def document_citations(self) -> list[tuple[str, str, str]]:
        """A citation into a markdown heading that `CITATION` does not hold.

        ⛔ A separate reader because that pattern is scoped to the surface's own
        file name. Which links that leaves to this one is the record's row.
        ⚠️ Measured: a ruling's link to the measurement it rests on went dead
        when the heading it named was renamed, and no run saw it.
        """
        out = []
        for path, target, found, _match in self._document_citations():
            out.append((path, target, found))
        return out


# --- the checks ------------------------------------------------------------
#
# Each returns a list of problems, and each has at least one planted violation
# below that it is asserted to go red on -- including one per branch that does
# real work, because an assertion written before its break tends to match only
# the break its author imagined.


def check_every_document_has_a_role(tree: Tree) -> list[str]:
    problems = []
    for path in tree.prose:
        if role_of(path) is None:
            problems.append(
                f"{path}: no rule of `ROLE_RULES` classifies it. A markdown document at the "
                "root or under docs/ must fall under one, so that a new store of prose cannot "
                "become a second authority by being skipped."
            )
    # ⛔ A rule that matches nothing, which is the direction the enumeration this
    # replaced could not go wrong in and a pattern can: a rule left behind by a
    # document that moved reads as covering it for ever.
    for pattern, kind in ROLE_RULES:
        if not any(classifies(pattern, path) for path in tree.prose):
            problems.append(
                f"{pattern}: classifies nothing as {kind!r}, so whatever it was written for "
                "is either gone or now covered by an earlier rule. A rule that matches no "
                "document reads as covering one."
            )
    for pattern in tree.empty_globs:
        problems.append(
            f"{pattern}: matched no file, so whatever it was meant to cover is unchecked. "
            "A check that holds nothing reports green."
        )
    return problems


def check_citations_resolve(tree: Tree) -> list[str]:
    found = tree.citations()
    problems = []
    if not found:
        problems.append(
            "No document cites the surface at all, so this check holds nothing. Either the "
            "citation form changed or the documents stopped citing."
        )
    for path, target, cited in found:
        if target == SURFACE:
            problems.append(
                f"{path}: cites `{target}#{cited}`, an anchor in the surface's index, which lists "
                f"the parts and states no rule. Cite the part under {PARTS}/ that holds the heading."
            )
        elif target not in tree.parts:
            problems.append(
                f"{path}: cites `{target}#{cited}`, which is none of the surface's parts "
                f"({PARTS}/). The path does not resolve — a dead link."
            )
        elif tree.whole(target, cited) is None:
            problems.append(
                f"{path}: cites `{target}#{cited}`, which is not a heading of that file."
            )
    return problems


INDEX_WIDTH = 100
INDEX_LEAD = (
    "The surface is the parts below, read in this order. Each entry names the part's heading, its "
    "file and the subsections it holds; a citation names the part's file and a heading within it."
)
# What an entry names a part with no `##` heading of its own: the first, which opens the surface.
INDEX_OPENING = "The configuration surface, read first"


def index_of(tree: Tree) -> str:
    """The index the parts render to: what `schema.md` must hold, byte for byte.

    ⛔ The index restates the parts -- each one's heading, file and `###` headings -- so it is
    rendered from them rather than written, and held to the render: a restated list nothing reads
    back goes stale with every gate green. ⛔ No size: a figure computed from a part moves with
    every edit to it, which check 15 refuses (schema § The loop).
    """
    title = tree.text[SURFACE].split("\n", 1)[0] if tree.text.get(SURFACE) else "#"
    out = [title, "", *textwrap.wrap(INDEX_LEAD, INDEX_WIDTH), ""]
    for part in tree.parts:
        marks = outline(tree.text[part])
        top = next((m[2] for m in marks if m[1] == 2), INDEX_OPENING)
        name = os.path.basename(part)
        out.extend(textwrap.wrap(top, INDEX_WIDTH, initial_indent="- ", subsequent_indent="  "))
        out.append(f"  [{name}]({PARTS_NAME}/{name})")
        out.extend(_subsections(marks))
    return "\n".join(out) + "\n"


def _subsections(marks: tuple[tuple[int, int, str, str], ...]) -> list[str]:
    return [line for mark in marks if mark[1] == 3
            for line in textwrap.wrap(mark[2], INDEX_WIDTH, initial_indent="  - ",
                                      subsequent_indent="    ")]


def split_documents(tree: Tree) -> dict[str, list[str]]:
    held: dict[str, list[str]] = {}
    for path in tree.prose:
        directory = os.path.dirname(path)
        if os.path.dirname(directory) == SPLIT_DOCUMENTS:
            held.setdefault(f"{directory}.md", []).append(path)
    return {index: sorted(parts) for index, parts in held.items()}


def document_index_of(tree: Tree, index: str, parts: list[str]) -> str | None:
    opening, heading, _ = tree.text.get(index, "").partition(f"\n{PARTS_HEADING}\n")
    if not heading:
        return None
    directory = os.path.basename(index).removesuffix(".md")
    out = [f"{opening}\n{PARTS_HEADING}", ""]
    for part in parts:
        name = os.path.basename(part)
        marks = outline(tree.text[part])
        top = next((mark[2] for mark in marks if mark[1] == 2), name)
        out.append(f"- [{top}]({directory}/{name})")
        out.extend(_subsections(marks))
    return "\n".join(out) + "\n"


def check_every_split_documents_index_lists_its_parts(tree: Tree) -> list[str]:
    problems = []
    for index, parts in split_documents(tree).items():
        if index not in tree.text:
            problems.append(f"{index}: is not there, and {len(parts)} part(s) of it are, so nothing "
                            "lists them. A split document keeps its index at its own path.")
            continue
        wanted = document_index_of(tree, index, parts)
        if wanted is None:
            problems.append(f"{index}: has parts and no `{PARTS_HEADING}` heading, so it lists "
                            "none of them.")
        elif tree.text[index] != wanted:
            problems.append(f"{index}: its list is not what its parts render to: a part was added, "
                            "removed or given another heading. `python3 "
                            "tools/check_single_source.py --write-index` writes it.")
    return problems


def check_the_index_lists_every_part_as_it_stands(tree: Tree) -> list[str]:
    """The index is the render of the parts: every part, its heading and subsections.

    ⛔ Here because the index is a restated fact by construction, and the parts are what every
    reader reads: a part added, dropped, retitled or given a subsection leaves an index nothing else
    reads describing a surface that is not there, and a file in the directory the index does not
    list is read as surface all the same. The refusal names the first line that differs and the
    command that writes the render.
    """
    if not tree.parts:
        return [f"{PARTS}/: holds no part, so the surface is empty and the index lists nothing."]
    wanted = index_of(tree).splitlines()
    held = tree.text.get(SURFACE, "").splitlines()
    if held == wanted:
        return []
    at = next((i for i, (a, b) in enumerate(zip(held, wanted)) if a != b), min(len(held), len(wanted)))
    return [
        f"{SURFACE}: line {at + 1} reads {held[at] if at < len(held) else '(nothing)'!r} where the "
        f"parts render {wanted[at] if at < len(wanted) else '(nothing)'!r}. The index lists every "
        "part as it stands, and `python3 tools/check_single_source.py --write-index` writes it."
    ]


def check_no_orphan_section(tree: Tree) -> list[str]:
    """Every heading below the title is motivated by a document that cites it.

    The depth is the surface's own rather than a level written down here: a
    `####` added tomorrow is held the moment it exists. ⛔ The one exemption is
    a **container** — a `##` section whose whole content is in its subsections
    states nothing of its own, so what a document would be motivating is the
    subsections, and each of those is held here in its own right.
    """
    cited = {c for _, _, c in tree.cited() if c}
    shape = tree.section_shape()
    problems = []
    for level, title, slug in tree.headings():
        if level < 2 or slug in cited:
            continue
        own, subs = shape.get(slug, ("", []))
        if subs and not own:
            continue
        kind = "section" if level == 2 else "subsection"
        problems.append(
            f"{SURFACE}: {kind} \"{title}\" is cited by no document. A rule stated "
            "here with nothing recording why it has this shape is either unmotivated or "
            "the documents have gone stale."
        )
    return problems


def check_no_citation_names_a_container(tree: Tree) -> list[str]:
    """A citation of a container resolves to a heading and a list, never a fact.

    The rule behind it is that a citation names the section stating the fact
    rather than the one above it, and ⛔ **this check holds only the decidable
    end of that**: which subsection states a given fact is the *quoting* kind
    this gate rules out everywhere else. A `##` section whose own text is empty
    states nothing anywhere, so a citation of it is wrong without anything
    needing to be read. The refusal names its subsections, because the remedy
    is choosing one.

    Every other coarse citation — a section that has subsections *and* states
    something itself — is counted by `coarse_citations` and held by nobody. That
    limit is stated in
    `docs/single-source-of-truth/03-what-the-run-reports-rather-than-holds.md` rather than left to be
    inferred from a green run.
    """
    shape = tree.section_shape()
    problems = []
    for path, _target, cited in tree.cited():
        own, subs = shape.get(cited or "", ("", []))
        if subs and not own:
            problems.append(
                f"{path}: cites `{cited}`, whose whole content is in its subsections, so the "
                "citation resolves to a heading and nothing else. One of these states the "
                f"fact: {' · '.join(subs)}."
            )
    return problems


def check_citations_between_documents_resolve(tree: Tree) -> list[str]:
    """Every citation into a markdown heading that `citations resolve` misses.

    ⛔ Which links those are is the record's own row. A document here records a
    measurement and the records beside it cite that section rather than
    restating it, which is the discipline that keeps one statement of a fact —
    and a citation to a heading that no longer exists turns that discipline into
    a fact stated nowhere a reader can reach.
    """
    found = tree.document_citations()
    problems = []
    if not found:
        problems.append(
            "No document cites another document's heading, so this check holds nothing. "
            "Either the citation form changed or the records stopped citing."
        )
    for path, target, cited in found:
        if cited not in {a for _, _, a in headings(tree.text[target])}:
            problems.append(
                f"{path}: cites `{target}#{cited}`, which is not a heading of that "
                "document. The link renders and resolves to nothing, so the fact it "
                "stands in for is stated nowhere a reader reaches."
            )
    return problems


def ruling_files(tree: Tree) -> list[str]:
    return [RULINGS, *split_documents(tree).get(RULINGS, [])]


def ruling_rows(tree: Tree) -> tuple[list[str], list[tuple[str, int, str]]]:
    """Every rulings table's rows, each with its file and 1-based line, or why there are none.

    ⛔ The one reading of those tables, shared by every check that holds them: a table is
    found by its column header and runs to the first line that is not a row, and a second
    reader of the same shape is a second answer to where a table ends. ⛔ Every table
    carrying the header is read, not the first: a ruling landing in a `###` unit of its own,
    beside a table at its size ceiling (schema § 38), is a ruling checks 3 and 12 hold too,
    and an ordinal read from one table only would be handed out twice.
    """
    headed = False
    rows: list[tuple[str, int, str]] = []
    for path in ruling_files(tree):
        lines = tree.text[path].splitlines()
        # A table shown inside a fence is an example of the form, never a ruling.
        shown = fenced_lines(tree.text[path])
        for header, opening in enumerate(lines):
            if header in shown or not opening.strip().startswith("|") \
                    or OUTCOME_COLUMN not in opening:
                continue
            headed = True
            for index, line in enumerate(lines[header + 2:], start=header + 3):
                if not line.strip().startswith("|"):
                    break
                rows.append((path, index, line))
    if not headed:
        return [
            f"{RULINGS}: no table has a `{OUTCOME_COLUMN}` column, so no ruling's outcome "
            "is held to anything."
        ], []
    if not rows:
        return [f"{RULINGS}: the rulings table has no rows."], []
    return [], rows


def check_outcomes_live_in_one_of_two_places(tree: Tree) -> list[str]:
    refusal, numbered = ruling_rows(tree)
    if refusal:
        return refusal
    sections = tree.sections()
    section_of = tree.section_of()
    unnumbered_of = tree.unnumbered_of()
    unnumbered_titles = set(unnumbered_of.values())
    problems = []
    for path, _index, row in numbered:
        cells = split_row(row)
        if len(cells) < 2:
            problems.append(f"{path}: a ruling row has too few cells to read: {row.strip()!r}")
            continue
        ruling, cell = cells[0], cells[-1]
        found = False
        for match in OUTCOME_IN_SURFACE.finditer(cell):
            found = True
            section = match.group("section")
            target, slug = match.group("path"), match.group("anchor")
            resolved = os.path.normpath(
                os.path.join(os.path.dirname(path), target)
            ).replace(os.sep, "/")
            ordinal = LEADING_ORDINAL.match(section)
            if ordinal:
                number = ordinal.group("number")
                if number not in sections:
                    problems.append(
                        f"{path}: ruling {ruling} names schema § {section}, "
                        f"whose § {number} is not a section of the surface."
                    )
                elif resolved in tree.parts and section_of.get(tree.whole(resolved, slug) or "") \
                    != number:
                    problems.append(
                        f"{path}: ruling {ruling} names schema § {section} but links "
                        f"`{slug}`, which belongs to "
                        f"§ {section_of.get(slug) or 'no numbered section'}. "
                        "The number and the link must name the same home."
                    )
            # ⛔ An unnumbered `##` section is a home as well. Every numbered
            # section is a configuration facet, so a ruling whose outcome is
            # procedure -- how the file itself is written, rather than a key in
            # it -- lands in a section with no number, and refusing that would
            # push the outcome into a document instead, which is the one thing
            # this check exists to stop. ⚠️ With no number to cross-check, the
            # heading's own title is what ties the cell to the section.
            elif section not in unnumbered_titles:
                problems.append(
                    f"{path}: ruling {ruling} names schema § {section}, which is "
                    "neither a numbered section of the surface nor one of its "
                    "unnumbered `##` headings."
                )
            elif resolved in tree.parts \
                    and unnumbered_of.get(tree.whole(resolved, slug) or "") != section:
                here = unnumbered_of.get(tree.whole(resolved, slug) or "")
                problems.append(
                    f"{path}: ruling {ruling} names schema § {section} but links "
                    f"`{slug}`, which belongs to "
                    f"§ {here or 'no unnumbered section'}. "
                    "The heading and the link must name the same home."
                )
        if OUTCOME_IN_WORK_ITEM.search(cell):
            found = True
        if not found:
            problems.append(
                f"{path}: ruling {ruling} names no home this check recognises: {cell!r}. "
                "An outcome lives in the surface, or in a numbered work item marked "
                "`until extracted`, and nowhere else."
            )
            continue
        residue = OUTCOME_IN_SURFACE.sub("", cell)
        residue = OUTCOME_IN_WORK_ITEM.sub("", residue)
        residue = residue.replace(OUTCOME_ALSO_IN_SKILL, "")
        residue = re.sub(r"[\s,.]", "", residue)
        if residue:
            problems.append(
                f"{path}: ruling {ruling} names a home outside the surface: {residue!r}. "
                "A document that states a ruling's outcome is a second authority for it."
            )
    return problems


def check_binding_statements_cite_the_surface(tree: Tree) -> list[str]:
    problems = []
    for path in tree.prose:
        if role_of(path) not in MAY_NOT_STATE_A_RULE:
            continue
        text = tree.text.get(path, "")
        # ⛔ **What *shows* markdown is skipped here too**, which this reader was
        # the one statement reader not to do: a rule quoted inside a fence, or
        # left in an HTML comment, is a document showing what a statement looks
        # like, and refusing it refuses the prose somebody writes to explain
        # this very check. ⚠️ Read by line, because a statement is a line.
        shown = shown_lines(text)
        offset = 0
        blocks: list[str] = re.split(r"(\n\s*\n)", text)
        for block in blocks:
            at = text.count("\n", 0, offset)
            offset += len(block)
            if block.strip() == "" and "\n" in block:
                continue
            # ⚠️ A table row is excluded by the marker having to open the line,
            # which every row in these documents does not do: they all carry the
            # leading pipe. ⛔ The residue is the pipe-less row form, which
            # markdown also admits and this reader does refuse -- recorded
            # rather than guarded, a guard for it having been written, been
            # unreachable, and read as covering the case for as long.
            statements = [
                line
                for index, line in enumerate(block.splitlines())
                if STATEMENT.match(line) and at + index not in shown
            ]
            if not statements:
                continue
            cited = [
                os.path.normpath(
                    os.path.join(os.path.dirname(path), _named(m, "path"))
                ).replace(os.sep, "/")
                for m in CITATION.finditer(block)
            ]
            if not any(c == SURFACE or c in tree.parts for c in cited):
                first = " ".join(statements[0].split())[:90]
                problems.append(
                    f"{path}: a binding statement cites no section of the surface: "
                    f"\"{first}…\". Where a document appears to state a rule, the binding "
                    "form is the section of the surface that it cites — a bare mention of "
                    "the file, or a link without a fragment, is not a citation."
                )
    return problems


def check_configurations_match_the_surface(tree: Tree) -> list[str]:
    declared = tree.declared_keys()
    problems = []
    if not declared:
        problems.append(f"{SURFACE}: declares no top-level key, so this check holds nothing.")
    for path in tree.configs:
        top_keys: list[str] = re.findall(r"^([a-z_][a-z0-9_]*):", tree.text[path], re.M)
        present = set(top_keys)
        for key in sorted(present - declared):
            problems.append(
                f"{path}: carries top-level key `{key}`, which the surface does not declare."
            )
        for key in sorted(declared - present):
            problems.append(
                f"{path}: does not carry top-level key `{key}`, which the surface declares."
            )
    return problems


# --- what the run reports rather than holds --------------------------------
#
# Neither of these has a verdict. They exist because resolving a citation costs
# the whole document it points into, and a cost nothing prints is a cost nobody
# reads: a role that doubles in size, or a document that acquires ten more
# coarse citations, is then visible in the diff of a build log. ⛔ No threshold
# is applied to either here — a budget is a judgement, and a judgement hardcoded
# here is the copy-that-must-be-kept-in-sync this script exists not to become.
# Where a project holds a file's size, the number is in its configuration and
# the documents facet's carrier holds it (schema.md § 38 → A document's size,
# held against a budget the configuration states).


def footprint(tree: Tree) -> list[tuple[str, int, int, int]]:
    """(path, lines, characters, directive markers) for every file the checks walk."""
    rows = []
    for path in [SURFACE] + tree.parts + tree.prose:
        text = tree.text.get(path)
        if text is None:
            continue
        rows.append(
            (path, len(text.splitlines()), len(text), sum(text.count(m) for m in DIRECTIVE))
        )
    return rows


def coarse_citations(tree: Tree) -> list[tuple[str, list[str], list[tuple[str, int]]]]:
    """(anchor, its subsections, the documents citing it and how often).

    The sections held by `check_no_citation_names_a_container` are absent:
    those are a verdict rather than a report. What is left is every citation of
    a section that states something itself *and* has subsections — where a
    subsection may be the smaller home and no machine here can tell.
    """
    shape = tree.section_shape()
    by_anchor: dict[str, dict[str, int]] = {}
    for path, _target, whole in tree.cited():
        cited = whole or ""
        own, subs = shape.get(cited, ("", []))
        if subs and own:
            by_anchor.setdefault(cited, {})
            by_anchor[cited][path] = by_anchor[cited].get(path, 0) + 1
    def by_count(entry: tuple[str, int]) -> tuple[int, str]:
        return -entry[1], entry[0]

    def by_total(entry: tuple[str, dict[str, int]]) -> tuple[int, str]:
        return -sum(entry[1].values()), entry[0]

    return [
        (cited, shape[cited][1], sorted(docs.items(), key=by_count))
        for cited, docs in sorted(by_anchor.items(), key=by_total)
    ]


def check_no_document_leaves_a_fence_open(tree: Tree) -> list[str]:
    """No document ends inside a fenced block.

    ⛔ Here because it happened and nothing noticed: a sentence naming a fence got
    hard-wrapped so that the delimiter opened a line, which the heading reader
    reads as a fence being opened -- and every heading after it in that document
    stopped existing. ⚠️ **No check went red.** The checks that read headings read
    the *target's*, so citations into that document still resolved; what the
    collapse broke was a plant, by raising rather than by failing.

    ⛔ The test is the fence scan's own leftover rather than a count of
    delimiters: an unclosed fence is what that scan reports, and a count would
    disagree with it the moment either changes.
    """
    problems = []
    for path in [SURFACE] + tree.parts + list(tree.prose):
        for at, closed in fences(tree.text[path]):
            if closed is not None:
                continue
            problems.append(
                f"{path}: line {at + 1} opens a fence nothing closes, so "
                "every heading below it is read as fenced and stops being a "
                "heading. ⚠️ Most often a wrap that put the delimiter at the "
                "start of a line in ordinary prose."
            )
    return problems


def check_the_record_has_a_row_per_check(tree: Tree) -> list[str]:
    """The record's table is this script's checks, in order and under its names.

    ⛔ Here because nothing held it and a check was **inserted** rather than
    appended: the record numbers its rows by this list's order and refers to them
    by that number throughout, so an insertion renumbered every later reference
    and the run stayed green. ⚠️ **The name is why the row is held and not only
    the ordinal**: keyed on the number alone, an insertion *with* a row appended
    matched the ordinals again and this check went green while every row below
    the insertion described the wrong thing.

    ⚠️ The limits are the record's own residue bullet for this check, which it
    names rather than numbers. ⛔ **Cited by name and not by ordinal**, this
    being the check whose subject is that an ordinal says nothing about which
    check it is: a pointer keyed on *row 9* is the same defect one direction
    over, pointing from the mechanism into the record, and nothing holds it.
    """
    if RECORD not in tree.text:
        return [f"{RECORD}: claimed by no role, so this gate is recorded nowhere."]
    rows: list[tuple[str, str]] = []
    found = False
    text = tree.text[RECORD]
    shown = shown_lines(text)
    for index, line in enumerate(text.splitlines()):
        # ⛔ The header is read by its own first cells rather than by a literal
        # prefix, so a table a formatter padded is still the table; and ⛔ a
        # header inside a fence is a table being **shown**, which a reader that
        # took the first line of the shape read as the record's own.
        cells = split_row(line) if line.lstrip().startswith("|") else []
        if index not in shown and [cell.strip() for cell in cells[:3]] \
                == ["#", "Name", "Check"]:
            if found:
                break
            found = True
            continue
        if not found:
            continue
        # ⛔ **A line that is not a row ends the table, and that test comes
        # first** -- the order is the mechanism here rather than any one arm.
        # ⚠️ Measured: with the delimiter-row skip ahead of it, a blank line
        # passed the skip, the empty set being a subset of every set, and the
        # scan ran on across the blank line and read the next table's rows as
        # this gate's checks. A guard for the blank line specifically was written
        # and was redundant under this order, which is why there is not one.
        if not line.lstrip().startswith("|"):
            break
        # ⚠️ The delimiter row, which is a row and is not a check. ⛔ **A dash is
        # required in it**, so a row whose cells are merely empty is compared and
        # reported rather than skipped: `|   |   |` is a check's row with nothing
        # in it, and skipping it read as a check the record carries.
        if set(line) <= set("|-: \t") and "-" in line:
            continue
        # ⛔ A row with no second cell is refused and never subscripted: a row
        # somebody is part-way through writing is a document to report on, not a
        # traceback where this gate's verdict belongs.
        if len(cells) < 2:
            return [
                f"{RECORD}: line {index + 1} is a row of the check table carrying "
                f"no name cell -- {line.strip()!r}. Every row of that table is a "
                "check's number and its name."
            ]
        # ⚠️ The name's own markup is not part of it: a cell somebody wrote in
        # bold or in italics names the same check, and holding the row to one
        # punctuation makes the record's formatting load-bearing.
        rows.append((cells[0], cells[1].strip("`*_ ")))
    if not found:
        return [f"{RECORD}: carries no check table, so this gate is recorded nowhere."]
    wanted = [(str(index), name) for index, (name, _check) in enumerate(CHECKS)]
    if rows == wanted:
        return []
    missing = [name for _n, name in wanted if name not in {r for _n, r in rows}]
    return [
        f"{RECORD}: the check table reads {rows or 'nothing'} where this script's "
        f"list states {wanted}."
        + (f" Recorded nowhere: {missing}." if missing else "")
        + " ⛔ A check is appended and given a row; inserted, it renumbers every "
        "reference that document makes to the rows after it, and each of those "
        "references goes silently wrong."
    ]


def check_the_footprint_covers_what_is_walked(tree: Tree) -> list[str]:
    """The report shrinking in silence is the one way it can lie.

    A file the checks read and the footprint skips is a cost reported by
    nothing, which is check 0's argument one column over — and the same reason
    a glob matching no file is a problem here rather than a quiet pass.
    """
    measured = {row[0] for row in footprint(tree)}
    problems = [
        f"{path}: is read by the checks and carries no footprint, so what it costs a reader "
        "is reported by nothing."
        for path in [SURFACE] + tree.parts + tree.prose
        if path not in measured
    ]
    if not measured:
        problems.append("the footprint measured no file at all, so the report holds nothing.")
    return problems


def check_the_front_page_names_every_carrier(tree: Tree) -> list[str]:
    """The front page's two carrier lists against the carriers, in both directions.

    ⛔ Here because the page's own honesty bound is that every claim on it is
    checkable by reading the surface it links or running the gate that holds it,
    and these two lists were held by nothing: a carrier ships, neither list gains
    a row, and a page that keeps the shape of a complete inventory while being
    short of one reads to an adopter as a role that does not exist.

    ⚠️ **Both lists and not one.** A carrier can sit in the command table and be
    absent from the inventory below it, which is a state this found rather than
    one reasoned about -- so the two directions are asked separately and a
    carrier named once is still reported.

    ⛔ **`shown_lines` is the wrong reader here and a check written on it holds
    nothing.** That helper counts a **code span** as shown, and a command on this
    page *is* a code span by the page's own form -- so every claim would be
    exempt and the run would stay green over an empty reading. What is exempt is
    a **fenced** region alone, read through `fenced_lines` -- the helper the
    heading reader already shares, rather than a second walk of the same fences
    -- which is the form an example of a command takes.
    """
    if READER not in tree.text:
        return [f"{READER}: claimed by no role, so the page's own carrier lists are held "
                "by nothing."]
    carriers = {
        match.group(1) for path in tree.prose
        for match in [CARRIER_IN_PROSE.match(path)] if match
    }
    text = tree.text[READER]
    fenced = fenced_lines(text)
    commands: set[str] = set()
    inventory: set[str] = set()
    for index, line in enumerate(text.splitlines()):
        if index in fenced:
            continue
        named_commands: list[str] = FRONT_PAGE_COMMAND.findall(line)
        listed: list[str] = FRONT_PAGE_INVENTORY.findall(line)
        commands.update(named_commands)
        inventory.update(listed)
    problems = [
        f"{READER}: `{name}` ships and the page names no `/mjolnir:{name}`, so a role an "
        "adopter can type is one the page does not offer."
        for name in sorted(carriers - commands)
    ] + [
        f"{READER}: `{name}` ships and the page's inventory links no "
        f"`plugins/mjolnir/skills/{name}/`, so the list of what is in it is short of what is."
        for name in sorted(carriers - inventory)
    ] + [
        f"{READER}: the page offers `/mjolnir:{name}` and no carrier of that name ships, so "
        "the claim resolves to nothing an adopter can run."
        for name in sorted(commands - carriers)
    ] + [
        f"{READER}: the page's inventory links `plugins/mjolnir/skills/{name}/` and no carrier "
        "of that name ships."
        for name in sorted(inventory - carriers)
    ]
    if not carriers:
        problems.append(
            f"{READER}: no carrier was found at all, so neither direction of this check holds "
            "anything."
        )
    return problems


def check_ruling_ordinals_are_unique_and_contiguous(tree: Tree) -> list[str]:
    """Every ruling's ordinal names one row, and every ordinal up to the last names one.

    ⛔ Here because the rows cite each other by number in prose -- `(44)` inside another
    row's cell -- and two sibling branches each computed the same next ordinal while one
    item was in review. Git caught both only because the two rows were appended at the
    same offset; rows landing at different offsets merge clean and the duplicate ships.

    ⛔ **Computed from the rows and carrying no count of them**: the sequence expected is
    one to the largest ordinal the table states, so a row appended is held the day it
    lands and nothing here goes stale. ⚠️ The order the rows are written in is not held,
    only the set: a reference resolves by number, not by position.
    """
    refusal, rows = ruling_rows(tree)
    if refusal:
        return refusal
    problems = []
    first_on: dict[int, str] = {}
    for path, index, line in rows:
        cells = split_row(line)
        ordinal = cells[0].strip() if cells else ""
        # ⛔ ASCII digits with no leading zero, and never `str.isdigit`: measured, a
        # superscript passes `isdigit` and then raises in `int`, a traceback where this
        # gate's verdict belongs. A `0` or a `07` is a number no reference is written as.
        if not RULING_ORDINAL.fullmatch(ordinal):
            problems.append(
                f"{path}: line {index} is a row of the rulings table carrying no ordinal "
                f"-- {ordinal!r}. A ruling is cited by its number, so a row without one "
                "is a ruling nothing can cite."
            )
            continue
        number = int(ordinal)
        if number in first_on:
            problems.append(
                f"{path}: ruling {number} is stated twice -- first on "
                f"{first_on[number]}, again on line {index}. Every `({number})` elsewhere "
                "in the table now names two rulings; the row that landed later takes the "
                "next free ordinal."
            )
            continue
        first_on[number] = f"line {index} of {path}"
    if first_on:
        for number in range(1, max(first_on) + 1):
            if number not in first_on:
                problems.append(
                    f"{RULINGS}: no ruling is numbered {number}, though rulings run to "
                    f"{max(first_on)}. A reference to ({number}) resolves to nothing."
                )
    return problems


# The rule this check holds, by its anchor in the loop's part, and the carriers that run from the
# first edit to the merge ask. ⛔ Two of them must cite the rule rather than restate it.
DESIGN_QUESTION_PART = f"{PARTS}/03-the-loop.md"
DESIGN_QUESTION_ANCHOR = "a-design-question-is-asked-before-the-first-edit-and-never-after-it"
MID_LEG_CARRIERS = (
    f"{CARRIERS}/implement/", f"{CARRIERS}/review/",
    f"{CARRIERS}/finish/SKILL.md",
    f"{CARRIERS}/finish/references/open-the-change.md",
)
DESIGN_QUESTION_CITERS = (
    f"{CARRIERS}/implement/SKILL.md",
    f"{CARRIERS}/review/references/fix-and-push.md",
)
# A question put to the person, with its options or through the harness's question tool. ⚠️
# Lexical: a mid-leg ask phrased neither way passes, which is why the two citers are held to the
# rule as well. A bare *to the person* is not matched: the design stage puts its pre-edit asks so.
ASKED_WITH_OPTIONS = re.compile(
    r"\b(?:ask(?:ed|s)?|surfac(?:e|ed|es)|put|puts)\b(?:(?!\.\s).){0,80}?"
    r"(?:\bwith (?:its|the|their) options\b|\bthrough the (?:harness's )?question tool\b)",
    re.I)
# An ask the rule admits names its point in the same sentence: before the first edit, or before
# the edit a changed plan changes (§ 43's go).
BEFORE_THE_FIRST_EDIT = re.compile(r"\bbefore (?:the|its|any) (?:first )?edit\b", re.I)
SENTENCE_END = re.compile(r"(?<=[.;])\s+")
LIST_ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s")


def check_no_leg_asks_a_design_question_after_the_first_edit(tree: Tree) -> list[str]:
    """No implementing or reviewing text puts a design question mid-leg, and both cite the rule.

    ⛔ Here because a step that tells a pass to surface a two-reading finding with its options stops
    a review mid-fix to ask (issue 705). Read per list item or paragraph, joined, so a wrap between
    the verb and the options is still read. An item that says it is before the first edit is the
    design stage's ask, which the rule admits.
    """
    problems = []
    for path in tree.prose:
        if not path.startswith(MID_LEG_CARRIERS):
            continue
        text = tree.text.get(path, "")
        shown = shown_lines(text)
        items: list[tuple[int, list[str]]] = []
        for index, line in enumerate(text.splitlines()):
            if index in shown or not line.strip():
                items.append((index, []))
                continue
            if LIST_ITEM.match(line) or not items or not items[-1][1]:
                items.append((index, [line]))
            else:
                items[-1][1].append(line)
        for start, lines in items:
            joined = " ".join(" ".join(lines).split())
            # ⛔ Per sentence: an item naming the first edit once does not exempt another
            # sentence of it that asks mid-leg.
            # ⚠️ `str()` because `re.split` is typed `list[str | Any]`, which strict typing refuses.
            for sentence in (str(part) for part in SENTENCE_END.split(joined)):
                if ASKED_WITH_OPTIONS.search(sentence) \
                        and not BEFORE_THE_FIRST_EDIT.search(sentence):
                    problems.append(
                        f"{path}: line {start + 1} puts a question to the person in a leg "
                        f"after the first edit -- \"{sentence[:90]}…\". The decision is "
                        f"settled or carried to the merge ask, by {DESIGN_QUESTION_PART}"
                        f"#{DESIGN_QUESTION_ANCHOR}."
                    )
    for path in DESIGN_QUESTION_CITERS:
        if f"03-the-loop.md#{DESIGN_QUESTION_ANCHOR})" not in tree.text.get(path, ""):
            problems.append(
                f"{path}: does not cite {DESIGN_QUESTION_PART}#{DESIGN_QUESTION_ANCHOR}, the "
                "one statement of when a design question may be put."
            )
    return problems


# The rule check 15 holds, by its anchor in the loop's part. A size figure, and what names a file
# beside it: a markdown link's target, or a backticked path.
FIGURE_PART = f"{PARTS}/03-the-loop.md"
FIGURE_ANCHOR = "a-figure-computed-from-the-repositorys-own-files-is-read-when-wanted-never-kept"
SIZE_FIGURE = re.compile(
    r"\b\d[\d,]*(?:\.\d+)?k?\s?(?:KB|kB|MB|bytes|tokens|lines)\b|\b\d[\d,]*-line\b")
FILE_NAMED = re.compile(r"\]\(([^)\s#]+)|`([A-Za-z0-9_./-]+\.[A-Za-z0-9]+)`")
ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# How far apart a figure and the file it is about may sit, on one line, in one cell and sentence.
FIGURE_REACH = 40


def _figure_units(text: str) -> Iterator[tuple[int, str]]:
    """(first line index, text) for every table row and every paragraph outside a fence.

    A paragraph is joined across its wrap, so a figure and its file a wrap apart are one sentence.
    """
    lines = text.splitlines()
    fenced = {index for begin, end in fences(text)
              for index in range(begin, len(lines) if end is None else end + 1)}
    start, held = 0, list[str]()
    for index, line in enumerate(lines + [""]):
        row = line.lstrip().startswith("|")
        if index in fenced or not line.strip() or row or line.lstrip().startswith("#"):
            if held:
                yield start, " ".join(" ".join(held).split())
                held = []
            if row and index not in fenced:
                yield index, line
            continue
        if not held:
            start = index
        held.append(line)


def _names_a_file_here(tree: Tree, path: str, target: str) -> bool:
    """Whether a link or a backticked path names a file of this repository.

    ⛔ A bare name is read beside the document only: `README.md` in a sentence about another
    project names that project's file, so only a path with a directory in it is read from the root.
    """
    local = os.path.normpath(os.path.join(os.path.dirname(path), target))
    candidates = [local] + ([target] if "/" in target else [])
    return any(t in tree.text or os.path.exists(tree._abs(t)) for t in candidates)


def check_no_artifact_carries_a_figure_computed_from_the_repositorys_files(
        tree: Tree) -> list[str]:
    """No document states a size of a file of this repository beside the file, undated.

    ⛔ Here because the surface's index carried each part's size, so every edit to a part rewrote
    the index and two changes in flight conflicted on it (issue 723). Read per sentence of a
    paragraph joined across its wrap, and per table row, where the figure may sit in the cell
    next to the file's. ⚠️ Lexical: a figure stated without naming its file beside it ("the
    carriers run 69 to 381 lines") passes, which the loop's rule binds and review holds. A
    sentence carrying an ISO date is a recorded measurement.
    """
    problems = []
    for path in [SURFACE] + tree.parts + tree.prose:
        for start, unit in _figure_units(tree.text.get(path, "")):
            # ⚠️ `str()` because `re.split` is typed `list[str | Any]`, which strict typing refuses.
            for sentence in (str(part) for part in SENTENCE_END.split(unit)):
                if ISO_DATE.search(sentence) or not SIZE_FIGURE.search(sentence):
                    continue
                found = _figure_beside_a_file(tree, path, sentence)
                if found:
                    problems.append(
                        f"{path}: line {start + 1} states `{found[0]}` of `{found[1]}`, a figure "
                        f"computed from a file of this repository that moves with every edit to "
                        f"it. Read it when wanted, by {FIGURE_PART}#{FIGURE_ANCHOR}, or date it "
                        "as a measurement."
                    )
    return problems


def _figure_beside_a_file(tree: Tree, path: str, sentence: str) -> tuple[str, str] | None:
    """The first figure within reach of a file of this repository named in the sentence."""
    for named in FILE_NAMED.finditer(sentence):
        target = named.group(1) or named.group(2)
        if not _names_a_file_here(tree, path, target):
            continue
        for figure in SIZE_FIGURE.finditer(sentence):
            start, end = (named.end(), figure.start()) if figure.start() >= named.end() \
                else (figure.end(), named.start())
            gap = sentence[start:end]
            # One cell boundary is the cell beside the file's; two are another column's.
            if len(gap) <= FIGURE_REACH and gap.count("|") <= 1:
                return figure.group(0), target
    return None


# The rule check 16 holds, by its anchor in the loop's part, and the texts that put a design
# question. ⛔ Each cites the rule rather than restating what the rejection option carries.
REJECTION_ANCHOR = "a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none"
REJECTION_CITERS = (
    f"{CARRIERS}/implement/SKILL.md",
    f"{CARRIERS}/implement/references/approach.md",
    f"{CARRIERS}/file-work-item/SKILL.md",
    f"{CARRIERS}/file-work-item/references/fit-check.md",
    f"{CARRIERS}/file-work-item/references/open-questions.md",
    f"{CARRIERS}/implement/references/test-change.md",
)


def check_every_design_question_cites_the_rejection_rule(tree: Tree) -> list[str]:
    """Every text that puts a design question cites the rule giving it a rejection option.

    ⛔ Here because each role offered only its own proposals, so a person who liked none had to
    pick one or write a direction of their own (issue 780). ⚠️ Lexical: it reads the citation and
    not the question as put, which declares its kind in its header.
    """
    return [
        f"{path}: puts a design question and does not cite {DESIGN_QUESTION_PART}"
        f"#{REJECTION_ANCHOR}, the one statement of the option rejecting every proposal."
        for path in REJECTION_CITERS
        if f"03-the-loop.md#{REJECTION_ANCHOR})" not in tree.text.get(path, "")
    ]


CHOICE_ANCHOR = "a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked"
CHOICE_CITERS = (
    "plugins/mjolnir/agents/planner.md",
    f"{CARRIERS}/implement/SKILL.md",
    f"{CARRIERS}/implement/references/design-steps.md",
    f"{CARRIERS}/review/references/diff.md",
    f"{CARRIERS}/review/references/fix-and-push.md",
    f"{CARRIERS}/implement/references/ledger.md",
    f"{CARRIERS}/review/SKILL.md",
    f"{CARRIERS}/finish/SKILL.md",
    f"{CARRIERS}/finish/references/open-the-change.md",
    f"{CARRIERS}/finish/references/merge-ask.md",
    f"{CARRIERS}/finish/references/merge-policy.md",
    f"{CARRIERS}/finish/references/evidence-withdrawn.md",
    f"{CARRIERS}/finish/references/person-on-host.md",
    f"{CARRIERS}/finish/references/reply.md",
    f"{CARRIERS}/file-work-item/references/open-questions.md",
)
CHOICE_LINE = re.compile(r"^\| \*\*([^*|]+)\*\* \|", re.M)


def _choice_lines(tree: Tree) -> list[str]:
    text = tree.text.get(DESIGN_QUESTION_PART, "")
    for unit in f"\n{text}".split("\n### "):
        if anchor(unit.partition("\n")[0]) == CHOICE_ANCHOR:
            return [str(found[1]) for found in CHOICE_LINE.finditer(unit)]
    return []


def check_every_text_that_takes_or_lists_a_choice_cites_the_test(tree: Tree) -> list[str]:
    names = _choice_lines(tree)
    if not names:
        return [f"{DESIGN_QUESTION_PART}: carries no table of lines under #{CHOICE_ANCHOR}, the one "
                "statement of when a role takes a choice without asking."]
    out = [
        f"{path}: takes or lists a choice and does not cite {DESIGN_QUESTION_PART}#{CHOICE_ANCHOR}, "
        "the one statement of when a role takes a choice without asking."
        for path in CHOICE_CITERS
        if not re.search(rf"03-the-loop\.md#{CHOICE_ANCHOR}(?![\w-])", tree.text.get(path, ""))
    ]
    return out + [
        f"{path}: copies the line `{name}` of the test it cites. Cite it and repeat none of its lines."
        for path in CHOICE_CITERS for name in names if name in tree.text.get(path, "")
    ]


# The rule check 17 holds, by its anchor in the loop's part, and the texts that put a question one
# of whose answers ends the work. ⛔ Each cites the rule rather than restating the order.
ENDING_ANCHOR = "a-question-that-can-end-the-work-is-put-alone-and-before-the-rest"
ENDING_CITERS = (
    f"{CARRIERS}/start/SKILL.md",
    f"{CARRIERS}/start/references/claim-refused.md",
    f"{CARRIERS}/start/references/built.md",
    f"{CARRIERS}/start/references/relies.md",
    f"{CARRIERS}/start/references/pipeline.md",
    f"{CARRIERS}/start/references/grouping-run.md",
    f"{CARRIERS}/load/SKILL.md",
    f"{CARRIERS}/implement/SKILL.md",
    f"{CARRIERS}/implement/references/approach.md",
    f"{CARRIERS}/implement/references/built-finding.md",
    f"{CARRIERS}/implement/references/tree-not-entered.md",
    f"{CARRIERS}/file-work-item/SKILL.md",
    f"{CARRIERS}/file-work-item/references/fit-check.md",
    f"{CARRIERS}/file-work-item/references/built-check.md",
    f"{CARRIERS}/file-work-item/references/open-questions.md",
    f"{CARRIERS}/file-work-item/references/exempt.md",
    f"{CARRIERS}/file-work-item/references/contract.md",
    f"{CARRIERS}/gate-work-item/references/failed-gate.md",
    f"{CARRIERS}/deploy/references/the-go.md",
    f"{CARRIERS}/deploy/references/live-data.md",
    f"{CARRIERS}/cut-release/SKILL.md",
    f"{CARRIERS}/adoption/SKILL.md",
    f"{CARRIERS}/setup/SKILL.md",
)


def check_every_ending_question_cites_the_rule(tree: Tree) -> list[str]:
    """Every text that puts a question able to end the work cites the rule putting it alone.

    ⛔ Here because a claim ask shared a call with a question about the work it could end (issue
    876), and each names the mark, since the question hook admits a question put without it. ⚠️
    Lexical, and once per file: a second such ask in a file already citing the rule is not seen.
    """
    unmarked = [
        f"{path}: puts a question that can end the work and does not name its mark, `go?`, "
        f"without which the question hook admits it beside another."
        for path in ENDING_CITERS if "go?" not in tree.text.get(path, "")
    ]
    return unmarked + [
        f"{path}: puts a question that can end the work and does not cite {DESIGN_QUESTION_PART}"
        f"#{ENDING_ANCHOR}, the one statement that it is put alone and first."
        for path in ENDING_CITERS
        if f"03-the-loop.md#{ENDING_ANCHOR})" not in tree.text.get(path, "")
    ]


LEFT_OUT = re.compile(r"""\s+# left out: "([^"]*)":(.*)$""")


@dataclass
class ReleaseList:
    checks: list[str] = field(default_factory=list)
    shared: dict[str, dict[str, str]] = field(default_factory=dict)
    pushed: list[str] = field(default_factory=list)
    suite: list[str] = field(default_factory=list)
    left_out: list[tuple[str, str]] = field(default_factory=list)
    left_out_lines: set[int] = field(default_factory=set)


CONFIG_KEY = re.compile(r"( *)([A-Za-z_][A-Za-z0-9_]*):(?:\s|$)")
CONFIG_ENTRY = re.compile(r"""( *)- (?:workflow|check):\s*["']?([^"'#]+)""")
CHECKS_PATH = ("host", "checks")
SUITE_PATH = ("test_tiers", "at_release", "full_suite")


def the_release_list(text: str) -> ReleaseList:
    read = ReleaseList()
    path: list[tuple[int, str]] = []
    name = step = command = ""
    owned: list[str] = []
    started = False
    for number, line in enumerate(text.splitlines(), 1):
        keys = tuple(key for _indent, key in path)
        indent = len(line) - len(line.lstrip(" "))
        named_out = LEFT_OUT.match(line)
        if named_out and keys[:3] == SUITE_PATH and indent > path[2][0]:
            read.left_out.append((_named(named_out, 1), _named(named_out, 2).strip()))
            read.left_out_lines.add(number)
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key = CONFIG_KEY.match(line)
        an_entry = line.lstrip().startswith("- ")
        while path and (path[-1][0] > indent if an_entry else path[-1][0] >= indent):
            path.pop()
        if key:
            path.append((indent, _named(key, 2)))
        keys = tuple(found for _indent, found in path)
        if keys in (CHECKS_PATH, SUITE_PATH) and key:
            name = ""
        entry = CONFIG_ENTRY.match(line)
        if entry and keys == SUITE_PATH:
            read.suite.append(_named(entry, 2).strip())
        if keys[:2] != CHECKS_PATH:
            continue
        if entry and keys == CHECKS_PATH:
            name, step, command, started = _named(entry, 2).strip(), "", "", False
            owned = [name]
            read.checks.append(name)
            continue
        if re.match(r"\s+- \w+:\s", line):
            step = command = ""
        member = re.match(r"""\s+(?:- )?(step|mirrors):\s*["']?(.*?)["']?\s*$""", line)
        if name and member and _named(member, 1) == "step":
            step = _named(member, 2)
            if name not in read.shared:
                read.shared[name], owned = {}, []
                read.checks.remove(name)
                if started:
                    read.pushed.remove(name)
            read.shared[name][step] = command
            owned.append(step)
            read.checks.append(step)
            if started:
                read.pushed.append(step)
        elif name and member:
            command = _named(member, 2)
            if step:
                read.shared[name][step] = command
        elif name and not started and re.search(r"""[\s"'\[]push\s*(?:\(|->)""", line):
            started = True
            read.pushed.extend(owned)
    return read


def _the_steps(text: str) -> tuple[str, dict[str, str]]:
    title = name = ""
    steps: dict[str, str] = {}
    for line in text.splitlines():
        top = re.match(r"""name:\s*["']?(.*?)["']?\s*$""", line)
        if top:
            title = _named(top, 1)
        if re.match(r"\s+- ", line):
            name = ""
        found = re.match(r"""\s+(?:- )?(name|run):\s*(.*?)\s*$""", line)
        if found and _named(found, 1) == "name":
            name = _named(found, 2).strip("\"'")
        elif found and name:
            steps[name] = _named(found, 2)
    return title, steps


def _the_bounded_steps(text: str) -> tuple[str, set[str]]:
    name = ""
    bounded: set[str] = set()
    for line in text.splitlines():
        if re.match(r"\s+- ", line):
            name = ""
        named = re.match(r"""\s+(?:- )?name:\s*["']?(.*?)["']?\s*$""", line)
        if named:
            name = _named(named, 1)
        elif name and re.match(r"\s+timeout-minutes:\s*[1-9]\d*\s*$", line):
            bounded.add(name)
    return _the_steps(text)[0], bounded


def check_a_shared_jobs_step_states_a_time_limit(tree: Tree) -> list[str]:
    bounded = dict(_the_bounded_steps(tree.text[path]) for path in tree.workflows)
    return [
        f"{OWN_CONFIG}: `{name}` is a step of the `{workflow}` workflow and states no "
        "`timeout-minutes:` there, so where it hangs the checks after it never run."
        for workflow, checks in the_release_list(tree.text.get(OWN_CONFIG, "")).shared.items()
        for name in checks if name not in bounded.get(workflow, set())
    ]


def check_a_shared_jobs_step_runs_its_stated_command(tree: Tree) -> list[str]:
    defined: dict[str, dict[str, str]] = {}
    for path in tree.workflows:
        title, steps = _the_steps(tree.text[path])
        defined[title] = steps
    return [
        f"{OWN_CONFIG}: `{name}` states `{command}`, and its step of the `{workflow}` workflow "
        f"runs {ran!r}, so the check read under that name is another command's."
        for workflow, checks in the_release_list(tree.text.get(OWN_CONFIG, "")).shared.items()
        for name, command in checks.items()
        for ran in [defined.get(workflow, {}).get(name)] if ran != command
    ]


def check_the_release_suite_lists_every_check_a_push_starts(tree: Tree) -> list[str]:
    read = the_release_list(tree.text.get(OWN_CONFIG, ""))
    pushed, suite = read.pushed, read.suite
    named_out = [name for name, _reason in read.left_out]
    if not pushed:
        return [f"{OWN_CONFIG}: no `host.checks` entry a push starts was read, so this check "
                "holds nothing."]
    return [
        f"{OWN_CONFIG}: a push starts `{name}` and `test_tiers.at_release.full_suite` does not "
        "list it, so a release could be cut without it. Add it to the list."
        for name in pushed if name not in suite
    ] + [
        f"{OWN_CONFIG}: `test_tiers.at_release.full_suite` lists `{name}`, which no push starts, "
        "so no run of it exists at the commit a release is cut from. Take it out of the list."
        for name in suite if name not in pushed
    ] + [
        f"{OWN_CONFIG}: no push starts `{name}`, so a release never waits for it, and nothing "
        "beside `test_tiers.at_release.full_suite` says so. Start it on a push and list it, or "
        f'name it there: `# left out: "{name}": <the reason>`.'
        for name in read.checks if name not in pushed and name not in named_out
    ] + [
        f"{OWN_CONFIG}: `{name}` is named as left out of `test_tiers.at_release.full_suite` "
        f"{wrong}." for name, reason in read.left_out
        for wrong, holds in (
            ("with no reason", not reason),
            ("and no `host.checks` entry has that name", name not in read.checks),
            ("and a push starts it, so it belongs in the list", name in pushed)) if holds
    ]


class _Mark(Protocol):
    index: int
    line: int


class _Token(Protocol):
    start_mark: _Mark
    end_mark: _Mark


COMMENT = re.compile(r"#[^\n]*")
NO_PYYAML = "PyYAML is not installed"
BLOCK_SCALAR_HEADER = re.compile(r"[|>][^\n#]*\s(#[^\n]*)")


@dataclass
class Comments:
    lines: list[int] = field(default_factory=list)
    unread: str = ""


@_cache
def comments_of(text: str) -> Comments:
    if "#" not in text:
        return Comments()
    try:
        import yaml
    except ModuleNotFoundError:
        return Comments(unread=f"{NO_PYYAML}, so its comments could not be read. Install it with: "
                               "python3 -m pip install pyyaml")
    starts: list[int] = []
    reached = 0
    try:
        tokens: Iterator[_Token] = yaml.scan(text)
        for token in tokens:
            opens, closes = token.start_mark.index, token.end_mark.index
            starts.extend(found.start() for found in COMMENT.finditer(text, reached, opens))
            header = BLOCK_SCALAR_HEADER.match(text, opens, closes)
            if header:
                starts.append(header.start(1))
            reached = max(reached, closes)
    except yaml.YAMLError as error:
        return Comments(unread=f"it could not be scanned: {' '.join(str(error).split())}")
    starts.extend(found.start() for found in COMMENT.finditer(text, reached))
    return Comments(lines=[text.count("\n", 0, at) + 1 for at in starts])


def check_the_configuration_carries_no_comment(tree: Tree) -> list[str]:
    text = tree.text.get(OWN_CONFIG, "")
    found = comments_of(text)
    if found.unread:
        return [f"{OWN_CONFIG}: {found.unread}. A file nobody read is not free of comments."]
    accepted = the_release_list(text).left_out_lines
    return [
        f"{OWN_CONFIG}:{line}: the line carries a comment. Take it out: a reason that is still "
        "true goes in the document that covers its subject, or in the change's description. The "
        'one comment accepted is `# left out: "<check>": <the reason>`, on a line of its own '
        "inside `test_tiers.at_release.full_suite`."
        for line in found.lines if line not in accepted
    ]


CHECKS = [
    ("every document has a role", check_every_document_has_a_role),
    ("citations resolve", check_citations_resolve),
    ("no orphan section", check_no_orphan_section),
    ("outcomes live in the surface or a work item", check_outcomes_live_in_one_of_two_places),
    ("binding statements cite the surface", check_binding_statements_cite_the_surface),
    ("configurations match the surface", check_configurations_match_the_surface),
    ("no citation names a container", check_no_citation_names_a_container),
    ("the footprint covers what is walked", check_the_footprint_covers_what_is_walked),
    # ⛔ Appended rather than placed beside the citation check it is the sibling
    # of, for the reason `check_the_record_has_a_row_per_check` states and this
    # does not restate -- the check whose whole subject is that ordinal.
    ("citations between documents resolve", check_citations_between_documents_resolve),
    ("the record has a row per check", check_the_record_has_a_row_per_check),
    ("no document leaves a fence open", check_no_document_leaves_a_fence_open),
    # ⛔ Appended for the reason the record check states, and not placed beside
    # check 0, whose subject is also a document set.
    ("the front page names every carrier", check_the_front_page_names_every_carrier),
    # ⛔ Appended for the record check's reason, and not placed beside check 3, which
    # reads the same table.
    ("ruling ordinals are unique and contiguous", check_ruling_ordinals_are_unique_and_contiguous),
    # ⛔ Appended for the record check's reason: the index restates the parts, and is held to them.
    ("the index lists every part as it stands", check_the_index_lists_every_part_as_it_stands),
    # ⛔ Appended for the record check's reason.
    ("no leg asks a design question after the first edit",
     check_no_leg_asks_a_design_question_after_the_first_edit),
    # ⛔ Appended for the record check's reason.
    ("no artifact carries a figure computed from the repository's files",
     check_no_artifact_carries_a_figure_computed_from_the_repositorys_files),
    # ⛔ Appended for the record check's reason.
    ("every design question cites the rejection rule",
     check_every_design_question_cites_the_rejection_rule),
    # ⛔ Appended for the record check's reason.
    ("every question that can end the work cites the rule",
     check_every_ending_question_cites_the_rule),
    ("the release suite lists every check a push starts",
     check_the_release_suite_lists_every_check_a_push_starts),
    ("every split document's index lists its parts",
     check_every_split_documents_index_lists_its_parts),
    ("a shared job's step runs its stated command",
     check_a_shared_jobs_step_runs_its_stated_command),
    ("the configuration carries no comment", check_the_configuration_carries_no_comment),
    ("every text that takes or lists a choice cites the test",
     check_every_text_that_takes_or_lists_a_choice_cites_the_test),
    ("a shared job's step states a time limit",
     check_a_shared_jobs_step_states_a_time_limit),
]


# --- the planted violations ------------------------------------------------
#
# One per branch that does real work, not one per check: a plant that reddens a
# check by the wrong route proves nothing about the branch it was written for.


def _plant(path: str, mutate: Callable[[str], str]) -> Callable[[Tree], Tree]:
    def apply(tree: Tree) -> Tree:
        tree.text[path] = mutate(tree.text[path])
        return tree

    return apply


def _plant_unroled_document(tree: Tree) -> Tree:
    tree.prose.append("docs/planted.md")
    tree.text["docs/planted.md"] = "# Planted\n"
    return tree


def _plant_unroled_nested_document(tree: Tree) -> Tree:
    tree.prose.append("docs/nested/planted.md")
    tree.text["docs/nested/planted.md"] = "# Planted\n"
    return tree


# A carrier's reference, planted beside whichever carrier the tree has first, so the plants
# below hold whatever carriers ship.
def _planted_reference(tree: Tree, below: str, text: str) -> Tree:
    carrier = next(p for p in tree.prose if CARRIER_IN_PROSE.match(p))
    path = f"{os.path.dirname(carrier)}/references/{below}"
    tree.prose.append(path)
    tree.text[path] = text
    return tree


def _plant_reference_one_level_too_deep(tree: Tree) -> Tree:
    return _planted_reference(tree, "references/planted.md", "# Planted\n")


def _plant_reference_with_a_broken_anchor(tree: Tree) -> Tree:
    return _planted_reference(
        tree, "planted.md",
        f"# Planted\n\nSee [the rule](../../../config/{SURFACE_NAME}#planted-anchor-no-heading-has).\n",
    )


def _plant_reference_citing_at_its_carriers_depth(tree: Tree) -> Tree:
    """A passage moved out of a carrier with its links left as the carrier wrote them."""
    anchor = next(iter(sorted(tree.anchors())))
    return _planted_reference(
        tree, "planted.md", f"# Planted\n\nSee [the rule](../../config/{SURFACE_NAME}#{anchor}).\n",
    )


def _plant_glob_matching_nothing(tree: Tree) -> Tree:
    tree.empty_globs.append("docs/**/*.md")
    return tree


def _plant_a_rule_that_classifies_nothing(tree: Tree) -> Tree:
    """A classification rule left behind by the documents that moved.

    ⛔ The direction the enumeration this replaced could not go wrong in: a rule
    naming a path nothing matches any more reads as covering a document for
    ever. ⚠️ Planted by taking the carriers away rather than by editing the rule
    list, so what it exercises is the comparison and not a literal in it.
    """
    for path in [p for p in tree.prose if p.endswith("/SKILL.md")]:
        tree.prose.remove(path)
        tree.text.pop(path, None)
    return tree


def _plant_broken_anchor(tree: Tree) -> Tree:
    def broken(m: re.Match[str]) -> str:
        return f"]({_named(m, 'path')}#planted-anchor-that-does-not-exist)"

    tree.text[READER] = CITATION.sub(
        broken,
        tree.text[READER],
        count=1,
    )
    return tree


def _break_the_citation(
    tree: Tree, wanted: Callable[[str, str, str, re.Match[str]], object]
) -> Tree:
    """Point the first citation `wanted` accepts at a heading nothing has.

    ⛔ By the match's own span, and ⛔ **refusing rather than passing where the
    form it was written for is not in the tree**: a plant that cannot be built
    says so, where `next` alone would end the run on a traceback.
    """
    found = next(
        (held for held in tree._document_citations() if wanted(*held)), None
    )
    if found is None:
        raise AssertionError(
            "this plant's own citation form is not in the tree, so the plant "
            "could not be built -- which is a plant to rewrite, never a check "
            "that held."
        )
    path, _target, _anchor, match = found
    tree.text[path] = (
        tree.text[path][:match.start()]
        + f"]({match.group('path') or ''}#planted-anchor-no-document-has)"
        + tree.text[path][match.end():]
    )
    return tree


def _plant_broken_anchor_between_documents(tree: Tree) -> Tree:
    """One document's citation of another's heading, pointed at nothing.

    ⛔ Held to a **named path in a document other than the surface**, which is
    the live instance this check was written for: the other two plants select by
    the other two families, and keyed on reader order alone this one selected
    the same citation as the within-document plant and asserted it twice.
    """
    return _break_the_citation(
        tree, lambda path, _t, _a, match: match.group("path") and path != SURFACE
        and path not in tree.parts
    )


def _plant_broken_anchor_out_of_the_surface(tree: Tree) -> Tree:
    """The surface's own citation of a document's heading, pointed at nothing."""
    return _break_the_citation(
        tree, lambda path, target, _a, _match: path in tree.parts
        and target not in tree.parts and target != SURFACE
    )


def _plant_broken_anchor_within_a_document(tree: Tree) -> Tree:
    """A document's link to a heading of its own, pointed at nothing.

    ⛔ A rename kills this form exactly as it kills a cross-file one, and it
    matches neither pattern unless the path is optional.
    """
    return _break_the_citation(tree, lambda _p, _t, _a, match: not match.group("path"))


def _plant_citation_of_a_repeated_heading(tree: Tree) -> Tree:
    """The green side: a citation of the host's `-1` suffix, which resolves.

    ⛔ Written because a false refusal is the failure a reader cannot route
    around, and the repeated heading is the form this check would reject for a
    reason that looks like a rule: a citation of the second heading of a given
    title is correct and resolves only through the suffix. ⚠️ The anchor is read
    off the tree rather than written here, so the plant follows a rename instead
    of asserting a spelling.
    """
    found = next(
        (
            (path, slug)
            for path in tree.prose
            for _level, _title, slug in headings(tree.text[path])
            if slug.endswith("-1")
        ),
        None,
    )
    if found is None:
        raise AssertionError(
            "no document repeats a heading, so this plant could not be built -- "
            "which is a plant to rewrite, never a check that held."
        )
    where, repeated = found
    tree.text[RULINGS] += (
        "\n\n[the second of a repeated heading]"
        f"({os.path.relpath(where, os.path.dirname(RULINGS))}#{repeated})\n"
    )
    return tree


def _record_table(tree: Tree) -> tuple[list[str], list[int]]:
    """The record's own check table: its lines, and the indices of its rows.

    ⛔ **The rows that run on from the header, and no further.** Keyed on the
    whole file instead, a mutation landed in another gate's table and the check
    stayed green -- a plant reddening nothing, which is what it is for.
    ⛔ And refusing rather than raising where the table is not there, so a plant
    that cannot be built says so.
    """
    lines = tree.text[RECORD].splitlines(keepends=True)
    header = next(
        (i for i, line in enumerate(lines)
         if line.startswith("| # | Name | Check |")),
        None,
    )
    rows = []
    if header is not None:
        for index in range(header + 1, len(lines)):
            if not lines[index].startswith("|"):
                break
            if split_row(lines[index])[0].isdigit():
                rows.append(index)
    if len(rows) < 2:
        raise AssertionError(
            "the record carries no check table with rows in it, so a plant over "
            "that table could not be built -- which is a plant to rewrite, never "
            "a check that held."
        )
    return lines, rows


def _plant_a_row_naming_another_check(tree: Tree) -> Tree:
    """The insertion, read from the record's side: rows that slid by one.

    ⛔ The ordinals still run 0..n, which is why keying on them alone left this
    green: what moved is which check each row names.
    """
    lines, rows = _record_table(tree)
    first, second = rows[0], rows[1]
    names = [split_row(lines[at])[1] for at in (first, second)]
    for at, swapped in zip((first, second), reversed(names)):
        cells = split_row(lines[at])
        cells[1] = swapped
        lines[at] = "| " + " | ".join(cells) + " |\n"
    tree.text[RECORD] = "".join(lines)
    return tree


def _plant_a_wrapped_fence_delimiter(tree: Tree) -> Tree:
    """The live instance: prose naming a fence, wrapped so the delimiter opens a line.

    ⛔ Planted into the record rather than the reader, because that is where it
    happened -- a bullet about which scan reads a fence, hard-wrapped.
    """
    tree.text[RECORD] += (
        "\n\nThe heading reader skips only a\n```\nfence, and nothing else.\n"
    )
    return tree


def _plant_a_binding_statement_shown_as_an_example(tree: Tree) -> Tree:
    """The green side: a rule a document is **showing**, in each shown form.

    ⛔ Measured as a refusal of all three before the scan reached this reader,
    which was the one statement reader not to use it: a document explaining what
    a binding statement looks like was refused for containing one.
    """
    tree.text[READER] += (
        "\n\nWhat one of those looks like:\n\n"
        "```\n⛔ **A rule, shown.** It cites nothing, which is the point.\n```\n"
        "\n~~~\n⛔ **The same, under the other delimiter.**\n~~~\n"
        "\n<!--\n⛔ **And one left in a comment nobody renders.**\n-->\n"
    )
    return tree


def _plant_an_absolute_link_to_the_surface(tree: Tree) -> Tree:
    """The green side: an address the host resolves against a ref this has not got.

    ⛔ Measured as a refusal of a link whose path **and** fragment both resolve:
    joined onto the citing document's directory it became `https:/…`, one slash
    eaten by the path normaliser. ⚠️ Both readers are planted from here, because
    the pair disagreed about this one shape and only one of them refused it.
    """
    tree.text[RULINGS] += (
        "\n\nThe section, by its address on the host: "
        "[schema § 2](https://github.com/ragnor-rs/mjolnir/blob/main/"
        f"{SURFACE}#2-code-host).\n"
    )
    return tree


def _plant_an_unclosed_tilde_fence(tree: Tree) -> Tree:
    """The same collapse under the other delimiter, which the count never saw.

    ⛔ Here because the check counted one delimiter and the scan that stops
    reading knows two: one stray ```` ~~~ ```` line took this document's
    citations from forty-seven to nought with every check green.
    """
    tree.text[RECORD] = "~~~\nprose the scan now reads as shown.\n" + tree.text[RECORD]
    return tree


def _plant_a_row_with_no_name_cell(tree: Tree) -> Tree:
    """A row somebody is part-way through writing.

    ⛔ The green side of this is a refusal and not a pass: what it must not be is
    a traceback, which is what subscripting the second cell made it.
    """
    lines, rows = _record_table(tree)
    lines.insert(rows[-1] + 1, "| 99 |\n")
    tree.text[RECORD] = "".join(lines)
    return tree


def _plant_a_shown_fence_delimiter(tree: Tree) -> Tree:
    """The green side of the fence check: a block that *shows* a bare delimiter.

    ⛔ Measured as a refusal of the counting form: a four-backtick block holding
    one ```` ``` ```` line is three delimiter lines and one fence, so parity read
    a correct document as unbalanced -- and the prose it refuses is exactly what
    somebody documenting this check would write.
    """
    tree.text[RECORD] += (
        "\n\nA bare delimiter, shown rather than written:\n\n"
        "````\n```\n````\n"
    )
    return tree


def _plant_a_shown_check_table(tree: Tree) -> Tree:
    """The green side of the record check: the table's own shape, shown.

    ⛔ Measured as a refusal: the reader took the first line of that shape in
    file order, so a document showing its own table was read as the record's.
    """
    tree.text[RECORD] = (
        "How that table is written:\n\n"
        "```\n| # | Name | Check |\n|---|---|---|\n| 0 | a check | what it does |\n```\n\n"
    ) + tree.text[RECORD]
    return tree


def _plant_a_second_table_after_the_record(tree: Tree) -> Tree:
    """The green side of the record check: another table, a blank line below it.

    ⛔ Measured as a refusal: the blank line was tested as a subset of the
    delimiter row's characters, and the empty set is a subset of every set, so
    the scan ran on and read the next table's rows as this gate's checks.
    """
    lines, rows = _record_table(tree)
    lines.insert(rows[-1] + 1, "\n| Column | Another |\n|---|---|\n| a | b |\n")
    tree.text[RECORD] = "".join(lines)
    return tree


def _plant_a_check_with_no_row(tree: Tree) -> Tree:
    """A row taken out of the record, which is a check the record does not carry.

    ⛔ The mutation is to the **record** rather than to `CHECKS`, because the
    list is this module's own and a plant that appended to it would be asserting
    something about the plant. Taking the last row away is the same disagreement
    the live defect was, read from the other side.
    """
    lines, rows = _record_table(tree)
    tree.text[RECORD] = "".join(lines[:rows[-1]] + lines[rows[-1] + 1:])
    return tree


def _plant_citation_shown_as_an_example(tree: Tree) -> Tree:
    """The green side: the form quoted rather than written, which is not a link.

    ⛔ Each of these was measured as a refusal of this reader before the scan was
    widened, and the first is the one that bites: this script's own prose writes
    that spelling, so the record of this gate would have reddened the gate.
    """
    tree.text[RULINGS] += (
        "\n\nWrite `](#an-anchor-nothing-has)` for that.\n"
        "\n~~~\n[x](single-source-of-truth.md#nothing-has-this)\n~~~\n"
        "\n```\n[x](single-source-of-truth.md#nor-inside-a-backtick-fence)\n```\n"
        "\n<!-- [x](single-source-of-truth.md#nor-this-either) -->\n"
    )
    return tree


def _plant_surface_citation_shown_as_an_example(tree: Tree) -> Tree:
    """The green side of the surface reader: the form quoted rather than written."""
    tree.text[RULINGS] += (
        f"\n\nWrite `]({SURFACE_NAME}#an-anchor-nothing-has)` for that.\n"
        f"\n~~~\n[x](../{SURFACE}#nothing-has-this)\n~~~\n"
        f"\n<!-- [x](../{SURFACE}#nor-this-either) -->\n"
    )
    return tree


def _plant_citation_of_a_line_range(tree: Tree) -> Tree:
    """The green side: a fragment the host resolves that names no heading."""
    tree.text[RULINGS] += (
        "\n\n[a line of the reader](single-source-of-truth.md#L12)\n"
        "\n[a span of it](single-source-of-truth.md#L12-L20)\n"
        # ⚠️ The column form too, which the pattern admits and no plant reached.
        "\n[a span within two lines](single-source-of-truth.md#L12C5-L14C3)\n"
    )
    return tree


def _plant_a_line_range_into_the_surface(tree: Tree) -> Tree:
    """The same carve-out in the **other** reader, which had no plant at all.

    ⛔ The carve-out is written at two call sites and only one of them was ever
    asserted: a citation of the surface with a line-range fragment goes through
    the reader scoped to the surface's own name, and the plant beside this one
    makes a *document* citation, which never enters it.
    """
    tree.text[RULINGS] += (
        f"\n\n[a span of the surface](../{SURFACE}#L120-L140)\n"
    )
    return tree


def _plant_broken_path(tree: Tree) -> Tree:
    def broken(m: re.Match[str]) -> str:
        return f"](planted/elsewhere/{SURFACE_NAME}#{_named(m, 'anchor')})"

    tree.text[READER] = CITATION.sub(
        broken,
        tree.text[READER],
        count=1,
    )
    return tree


def _plant_citation_of_a_missing_part(tree: Tree) -> Tree:
    """A citation naming a part the surface does not have, its anchor one the surface holds."""

    def missing(m: re.Match[str]) -> str:
        return f"]({PARTS}/99-planted-no-such-part.md#{_named(m, 'anchor')})"

    tree.text[READER] = CITATION.sub(missing, tree.text[READER], count=1)
    return tree


def _plant_citation_of_another_parts_anchor(tree: Tree) -> Tree:
    """A real anchor under the wrong part: the host resolves it against that part and finds nothing.

    ⛔ The fragment is a heading of the surface, so a check resolving anchors against the whole
    text stays green on it; the citation is dead all the same.
    """
    first = next(CITATION.finditer(tree.text[READER]), None)
    if first is None or len(tree.parts) < 2:
        raise AssertionError(
            "the front page cites no part, or the surface has one part, so this plant could not "
            "be built -- which is a plant to rewrite, never a check that held."
        )
    target = os.path.normpath(os.path.join(os.path.dirname(READER), first.group("path")))
    other = next(p for p in tree.parts if p != target.replace(os.sep, "/"))
    tree.text[READER] = (tree.text[READER][:first.start()]
                         + f"]({other}#{first.group('anchor')})"
                         + tree.text[READER][first.end():])
    return tree


def _plant_a_part_the_index_omits(tree: Tree) -> Tree:
    """A file in the parts' directory the index does not list, which every reader reads as surface."""
    part = f"{PARTS}/99-planted-unlisted.md"
    tree.parts.append(part)
    tree.text[part] = "## A planted part nobody listed\n\nIts own text.\n"
    return tree


def _plant_a_subsection_the_index_omits(tree: Tree) -> Tree:
    """A part given a `###` the index does not list."""
    part = tree.parts[1]
    tree.text[part] += "\n### Planted\n"
    return tree


def _plant_orphan_section(tree: Tree) -> Tree:
    tree.text[tree.parts[-1]] += "\n## 99. A planted section nothing motivates\n\nIts own text.\n"
    return tree


def _plant_orphan_subsection(tree: Tree) -> Tree:
    """The level the check used to stop one short of.

    ⚠️ The section above it is given own text and a citation, so what reddens is
    the subsection being unmotivated rather than its parent being so. A plant
    that reddens the branch next door proves nothing about this one.
    """
    tree.text[tree.parts[-1]] += (
        "\n## 98. A planted section a document motivates\n\nIts own text.\n"
        "\n### A planted subsection nothing motivates\n\nIts own text.\n"
    )
    tree.text[READER] += (
        f"\n\n[the planted section]({tree.parts[-1]}"
        "#98-a-planted-section-a-document-motivates)\n"
    )
    return tree


def _plant_citation_of_a_container(tree: Tree) -> Tree:
    """A section with no text of its own, cited.

    ⚠️ Planted on the surface *and* in a document, because the check reads a
    citation against the section's shape and a plant touching either one alone
    exercises nothing: a container nobody cites is permitted, and a citation of
    a section that states something is permitted too.
    """
    tree.text[tree.parts[-1]] += (
        "\n## 97. A planted container\n\n### A planted subsection that states the fact\n"
        "\nIts own text.\n"
    )
    tree.text[READER] += (
        f"\n\n[the planted container]({tree.parts[-1]}"
        "#97-a-planted-container)\n"
    )
    return tree


def _plant_file_the_footprint_cannot_measure(tree: Tree) -> Tree:
    """A document the checks walk and the report skips."""
    tree.prose.append("docs/unmeasurable.md")
    return tree


def _plant_uncited_container(tree: Tree) -> Tree:
    """The exemption, on the green side: a container cited through its subsection.

    ⛔ An exemption nothing can fail is an exemption nobody checked, and the
    motivation check's is the only place it can quietly stop holding: read
    without the carve-out, every container is an orphan; read with the carve-out
    written one level too wide, so is nothing. This was verified by disabling
    the exemption and watching the plant redden.
    """
    tree.text[tree.parts[-1]] += (
        "\n## 96. A planted container\n\n### A planted subsection a document motivates\n"
        "\nIts own text.\n"
    )
    tree.text[READER] += (
        f"\n\n[the planted subsection]({tree.parts[-1]}"
        "#a-planted-subsection-a-document-motivates)\n"
    )
    return tree


def _outcome_files(tree: Tree) -> list[str]:
    held = {path for path, _index, _line in ruling_rows(tree)[1]}
    return [path for path in ruling_files(tree) if path in held]


def _outcome_table(tree: Tree, path: str) -> tuple[str, str]:
    """The rulings document split at its outcome table, so a plant breaks a cell.

    ⚠️ The plants below substituted into the whole document, on the unstated
    assumption that the outcome form `[schema § <N or heading>](…#a)` occurs
    nowhere but a cell. ⛔ No count of them is written here: one was added the
    moment the cell grammar admitted a section named by its heading, and a
    number in this sentence would have been wrong by that change, green.
    It is an ordinary citation shape, and the first one written in prose *above*
    § 4 took all three plants: each mutated a sentence, every cell stayed valid,
    and three checks reported STAYED GREEN. A plant that reddens nothing is the
    cheaper failure; a plant that silently stops reaching its branch is the one
    that leaves a check believed and unexercised.

    The split is derived the same way the check derives it -- the header carrying
    the outcome column -- so a renumbered or moved table needs no edit here.
    """
    lines = tree.text[path].splitlines(keepends=True)
    header = next(
        i for i, line in enumerate(lines)
        if line.strip().startswith("|") and OUTCOME_COLUMN in line
    )
    return "".join(lines[:header]), "".join(lines[header:])


def _outcome_cell(row: str) -> tuple[int, int] | None:
    """The slice of a table row that is its last cell, or None where it has none.

    ⛔ The plants below mutate this span rather than the table's text at large,
    because the check reads this span and nothing else. The outcome form
    `[schema § <N or heading>](…#a)` is an ordinary citation shape: it occurs in
    prose above the table, which the split already handles, and it occurs in a
    **description** cell of the table itself, which the split cannot. A
    substitution landing there changes nothing the check reads, and the branch
    then reports STAYED GREEN -- believed and unexercised. Measured: a boundary
    section cited from two description cells took this plant, and the run said
    green with the one branch it names never entered.

    ⛔ The pipe is found by the grammar `split_row` uses and not by `rfind`,
    because an **escaped** pipe is a cell's content rather than its edge. A
    naive search returns whatever follows the last `\\|` in the row -- `b`, for a
    cell ending `a \\| b` -- so the plant mutates a slice the check never reads
    as a cell, and the row is skipped for carrying no outcome. Reproduced on a
    synthesised row; no cell in the table carries one today, which is why the
    span and the check have to agree by construction rather than by inspection.
    """
    stripped = row.rstrip()
    bars = [m.start() for m in re.finditer(r"(?<!\\)\|", stripped)]
    if len(bars) < 2 or bars[-1] != len(stripped) - 1:
        return None
    return bars[-2] + 1, bars[-1]


def _plant_in_an_outcome_cell(tree: Tree, mutate: Callable[[str], Optional[str]]) -> bool:
    """Apply `mutate` to the first outcome cell it changes. True where one did.

    A callback returning the cell unchanged, or None, means the cell is not the
    one this plant is about -- so a plant filtered to a numbered or a named cell
    skips the rest rather than landing on whichever row comes first.
    """
    for path in _outcome_files(tree):
        above, table = _outcome_table(tree, path)
        lines = table.splitlines(keepends=True)
        for i, line in enumerate(lines[2:], start=2):
            if not line.strip().startswith("|"):
                break
            span = _outcome_cell(line)
            if span is None:
                continue
            start, end = span
            planted = mutate(line[start:end])
            if planted is not None and planted != line[start:end]:
                lines[i] = line[:start] + planted + line[end:]
                tree.text[path] = above + "".join(lines)
                return True
    return False


def _plant_an_outcome_in_a_work_item(tree: Tree) -> Tree:
    """The green side: the second home an outcome is allowed, on its own.

    ⛔ Live in the table today and therefore covered **incidentally**, which is
    not a plant: a carve-out nothing can fail is a carve-out nobody checked, and
    this one is the arm that lets a ruling land before its facet is extracted.
    """
    _plant_in_an_outcome_cell(
        tree,
        lambda cell: "#4242, until extracted",
    )
    return tree


def _plant_an_outcome_also_in_a_skill(tree: Tree) -> Tree:
    """The green side: the surface, *and* the skill that carries the role.

    ⛔ The one phrase permitted beside a home rather than instead of one, and
    the residue reader is what makes that true — so it is planted beside a
    surface citation rather than alone.
    """
    _plant_in_an_outcome_cell(
        tree,
        # ⚠️ Written the way the table writes it, which is the comma form and not
        # a conjunction: the residue reader strips the phrase and punctuation,
        # so an `and` between them is a home this check does not recognise —
        # measured, by planting it.
        lambda cell: (cell + ", " + OUTCOME_ALSO_IN_SKILL
                      if OUTCOME_IN_SURFACE.search(cell)
                      and OUTCOME_ALSO_IN_SKILL not in cell else None),
    )
    return tree


def _plant_outcome_with_no_home(tree: Tree) -> Tree:
    _plant_in_an_outcome_cell(
        tree,
        lambda cell: OUTCOME_IN_SURFACE.sub("A planted document § Somewhere", cell, count=1),
    )
    return tree


def _plant_outcome_with_a_second_home(tree: Tree) -> Tree:
    """Keep a valid home and add a document beside it -- the residue branch."""

    def mutate(cell: str) -> str | None:
        match = OUTCOME_IN_SURFACE.search(cell)
        if match is None:
            return None
        return cell.replace(match.group(0), match.group(0) + ", README § Somewhere", 1)

    _plant_in_an_outcome_cell(tree, mutate)
    return tree


def _plant_outcome_number_against_wrong_anchor(tree: Tree) -> Tree:
    """⛔ Filtered to a *numbered* cell, which the first match is not by rule.

    Once the cell grammar admitted a section named by its heading, a bare first
    match made this plant exercise whichever branch happened to come first in
    the table -- numeric today only because the one named cell sits eleven rows
    in. The plant names the numeric branch, so it selects for it.
    """

    def mutate(cell: str) -> str | None:
        match = next(
            (m for m in OUTCOME_IN_SURFACE.finditer(cell) if _named(m, "section").isdigit()),
            None,
        )
        if match is None:
            return None
        other = next(
            a for _, _, a in headings(tree.surface) if a != match.group("anchor")
        )
        return cell.replace(
            match.group(0),
            f"[schema § {match.group('section')}]({match.group('path')}#{other})",
            1,
        )

    _plant_in_an_outcome_cell(tree, mutate)
    return tree


def _plant_outcome_named_section_against_wrong_anchor(tree: Tree) -> Tree:
    """The unnumbered branch: a named section whose link goes elsewhere.

    ⛔ Planted on a cell naming an unnumbered section, and **synthesised** where
    the table has none. A plant that stopped on a missing cell would exit the
    whole run on a traceback where a verdict belongs -- the failure this gate
    has already paid for three times -- and one that fell through to a numeric
    cell would assert about the branch beside the one it names.
    """
    named = next(
        (title for _, title, slug in tree.headings(2) if not re.match(r"\d+\.\s", title)),
        None,
    )
    if named is None:
        # The surface carries no unnumbered `##` section at all, so the branch
        # has nothing to be wrong about. Said, not skipped in silence.
        path = _outcome_files(tree)[0]
        above, table = _outcome_table(tree, path)
        tree.text[path] = above + table + (
            "\n<!-- the surface has no unnumbered `##` section, so this plant "
            "synthesised nothing -->\n"
        )
        return tree
    elsewhere = tree.unnumbered_of()

    def mutate(cell: str) -> str | None:
        match = next(
            (m for m in OUTCOME_IN_SURFACE.finditer(cell)
             if not _named(m, "section").isdigit()),
            None,
        )
        if match is None:
            return None
        # ⛔ An anchor belonging to a *different* unnumbered section, so the
        # plant lands on the title-agreement arm rather than on the one that
        # reports an anchor belonging to no unnumbered section at all. Those are
        # different failures and the realistic one is this.
        #
        # ⛔ *Different* is measured against the section **this cell** names,
        # never against the first unnumbered section on the surface. The two
        # coincided only while that first section was also the one a cell named:
        # with a second one added ahead of it, the anchor computed differs from
        # the first section and replaces the cell's own anchor with itself.
        subject = match.group("section")
        other = next(
            (slug for slug, title in elsewhere.items() if title != subject),
            next(a for _, _, a in headings(tree.surface) if a != anchor(subject)),
        )
        return cell.replace(
            match.group(0),
            f"[schema § {subject}]({match.group('path')}#{other})",
            1,
        )

    if _plant_in_an_outcome_cell(tree, mutate):
        return tree
    # No ruling names one today. Synthesise the row rather than stopping: what is
    # under test is the branch, not the table's present contents.
    path = _outcome_files(tree)[0]
    above, table = _outcome_table(tree, path)
    other = next(
        (slug for slug, title in elsewhere.items() if title != named),
        next(a for _, _, a in headings(tree.surface) if a != anchor(named)),
    )
    row = (
        f"| planted | A synthesised divergence | Planted "
        f"| [schema § {named}]({SURFACE_NAME}#{other}) |\n"
    )
    tree.text[path] = above + table.rstrip("\n") + "\n" + row
    return tree


def _plant_uncited_binding_statement(tree: Tree) -> Tree:
    path = "docs/configuration-surface.md"
    tree.text[path] += f"\n\n{BINDING} **A planted rule stated with no citation.**\n"
    return tree


def _plant_binding_statement_citing_no_section(tree: Tree) -> Tree:
    """The realistic break: the file is named, but no section is."""
    path = "docs/configuration-surface.md"
    tree.text[path] += (
        f"\n\n{BINDING} **A planted rule.** It merely mentions "
        f"[{SURFACE_NAME}](../{SURFACE}) with no fragment.\n"
    )
    return tree


def _plant_undeclared_key(tree: Tree) -> Tree:
    tree.text[tree.configs[0]] += "\nplanted_key: 1\n"
    return tree


def _plant_undeclared_key_in_an_example(tree: Tree) -> Tree:
    tree.text[tree.configs[-1]] += "\nplanted_key: 1\n"
    return tree


def _plant_a_carrier_the_command_table_does_not_offer(tree: Tree) -> Tree:
    """A carrier the inventory lists and no command offers.

    ⛔ The inventory row is planted beside the carrier, so this selects the
    command direction alone: a plant that left both lists short would redden two
    branches and assert neither.
    """
    path = f"{CARRIERS}/planted-untyped/SKILL.md"
    tree.prose.append(path)
    tree.text[path] = "# Planted\n"
    tree.text[READER] += (
        f"\n| [`{CARRIERS}/planted-untyped/`]({CARRIERS}/planted-untyped/) | Planted |\n"
    )
    return tree


def _plant_a_carrier_the_inventory_does_not_list(tree: Tree) -> Tree:
    """A carrier the command table offers and the inventory below it omits.

    ⚠️ The state the page was actually in for one of its carriers, which is why
    the two directions are separate branches rather than one membership test.
    """
    path = f"{CARRIERS}/planted-unlisted/SKILL.md"
    tree.prose.append(path)
    tree.text[path] = "# Planted\n"
    tree.text[READER] += "\n| `/mjolnir:planted-unlisted` | Planted |\n"
    return tree


def _plant_a_command_no_carrier_ships(tree: Tree) -> Tree:
    """The page offering a role an adopter cannot run."""
    tree.text[READER] += "\n| `/mjolnir:planted-absent` | Planted |\n"
    return tree


def _plant_an_inventory_row_no_carrier_ships(tree: Tree) -> Tree:
    """The inventory listing a directory the plugin does not carry."""
    tree.text[READER] += (
        f"\n| [`{CARRIERS}/planted-gone/`]({CARRIERS}/planted-gone/) | Planted |\n"
    )
    return tree


def _plant_no_carrier_at_all(tree: Tree) -> Tree:
    """A tree the carrier reading finds nothing in.

    ⛔ The arm that keeps an empty reading from printing green, which is the
    defect the check's own docstring names in the other direction -- so it is
    asserted rather than left as the one branch nothing exercises. The carriers
    are dropped from the document set rather than from disk, which is where this
    check reads them.

    ⚠️ **The page's own claims go with them, and that is what makes this plant
    assert the arm it names.** Measured: dropping the carriers alone leaves every
    `/mjolnir:` command on the page naming nothing, so the check reddened through
    the offers-nothing branch and went on reddening with this arm switched off --
    a plant certifying nothing. With both sides emptied the degenerate line is
    the only one that can fire.
    """
    tree.prose = [path for path in tree.prose if not CARRIER_IN_PROSE.match(path)]
    tree.text[READER] = "\n".join(
        line for line in tree.text[READER].splitlines()
        if not FRONT_PAGE_COMMAND.search(line) and not FRONT_PAGE_INVENTORY.search(line)
    ) + "\n"
    return tree


def _plant_a_command_shown_inside_a_fence(tree: Tree) -> Tree:
    """A command written as an example, which is not the page claiming it.

    ⛔ The green side of the one exemption check 11 carries, and the arm that
    makes the exemption a fence's rather than a code span's: the command is
    written in backticks **inside** a fence, which is how an example of the form
    reads, and the page's own live claims are code spans with no fence around
    them.
    """
    tree.text[READER] += "\n```\nType `/mjolnir:planted-shown` to start.\n```\n"
    return tree


def _renumber_a_ruling(
    tree: Tree, which: int, to: Callable[[list[tuple[str, int, str]]], Union[str, int]]
) -> Tree:
    """Rewrite the ordinal cell of the rulings table's row `which` (0-based, negative
    from the end) to `to(rows)`, the rows read through the check's own reader.

    ⛔ Refuses rather than guessing where the table cannot be read, so a plant that
    could not be built is reported as that and never as a mechanism holding.
    """
    refusal, rows = ruling_rows(tree)
    assert not refusal, refusal
    path, index, line = rows[which]
    first = line.index("|")
    second = line.index("|", first + 1)
    lines = tree.text[path].split("\n")
    assert lines[index - 1] == line, "the reader's line numbers do not address the text"
    lines[index - 1] = f"{line[:first + 1]} {to(rows)} {line[second:]}"
    tree.text[path] = "\n".join(lines)
    return tree


def _ordinal_of(line: str) -> str:
    return split_row(line)[0].strip()


def _plant_a_repeated_ruling_ordinal(tree: Tree) -> Tree:
    """The last row takes the ordinal of the one before it.

    ⚠️ Its own old ordinal is then nobody's, and that is not a gap by this check's
    reading -- the sequence runs to the largest ordinal stated -- so the duplicate is
    the only arm that fires, which is the arm this plant is for.
    """
    return _renumber_a_ruling(tree, -1, lambda rows: _ordinal_of(rows[-2][2]))


def _plant_a_skipped_ruling_ordinal(tree: Tree) -> Tree:
    """The last row skips one ordinal, which is what a branch computing its number from
    a stale base does when the row it was counting on is withdrawn."""
    return _renumber_a_ruling(tree, -1, lambda rows: int(_ordinal_of(rows[-1][2])) + 1)


def _plant_a_ruling_with_no_ordinal(tree: Tree) -> Tree:
    """A row whose first cell is not a number, which nothing could cite."""
    return _renumber_a_ruling(tree, -1, lambda rows: "n")


def _plant_a_ruling_in_its_own_unit(tree: Tree, ordinal: str, outcome: str) -> Tree:
    """A ruling written as a `###` unit of its own, with a one-row table under the header."""
    tree.text[RULINGS] += (
        f"\n### {ordinal}. A planted ruling\n\n| # | Divergence | Ruling | {OUTCOME_COLUMN} |\n"
        f"|---|---|---|---|\n| {ordinal} | planted | planted | {outcome} |\n"
    )
    return tree


def _plant_a_unit_ruling_repeating_a_table_ordinal(tree: Tree) -> Tree:
    """A ruling in its own unit numbered as the table's first row: read from both, a duplicate."""
    refusal, rows = ruling_rows(tree)
    assert not refusal, refusal
    return _plant_a_ruling_in_its_own_unit(tree, _ordinal_of(rows[0][2]), "nowhere")


def _plant_a_ruling_shown_inside_a_fence(tree: Tree) -> Tree:
    """The green side: a rulings table shown as an example, its ordinal one the table holds and
    its outcome cell naming no home, which a reader of every table would read as a ruling."""
    refusal, rows = ruling_rows(tree)
    assert not refusal, refusal
    tree.text[RULINGS] += (
        f"\n```\n| # | Divergence | Ruling | {OUTCOME_COLUMN} |\n|---|---|---|---|\n"
        f"| {_ordinal_of(rows[0][2])} | shown | shown | nowhere |\n```\n"
    )
    return tree


def _plant_a_unit_ruling_with_no_home(tree: Tree) -> Tree:
    """A ruling in its own unit, numbered next, whose outcome names no home."""
    refusal, rows = ruling_rows(tree)
    assert not refusal, refusal
    after = max(int(_ordinal_of(line)) for _path, _i, line in rows) + 1
    return _plant_a_ruling_in_its_own_unit(tree, str(after), "nowhere")


def _plant_a_ruling_numbered_in_a_digit_int_cannot_read(tree: Tree) -> Tree:
    """A superscript two, which `str.isdigit` accepts and `int` refuses.

    ⛔ The arm that keeps the refusal a refusal rather than a traceback: under the
    `isdigit` test this was written with first, the check raised on this row.
    """
    return _renumber_a_ruling(tree, -1, lambda rows: "²")


def _plant_a_review_line_asking_mid_fix(tree: Tree) -> Tree:
    """The measured line: the reviewing role's step 5 as it read before issue 705."""
    path = DESIGN_QUESTION_CITERS[1]
    tree.text[path] += ("\n- **A finding with two readings is surfaced before it is coded**, with "
                        "the options.\n")
    return tree


def _plant_an_ask_wrapped_across_lines(tree: Tree) -> Tree:
    path = DESIGN_QUESTION_CITERS[0]
    tree.text[path] += ("\n- **a bullet whose answer is a decision** — asked\n"
                        "  with its options and their costs.\n")
    return tree


def _plant_an_ask_through_the_question_tool(tree: Tree) -> Tree:
    path = DESIGN_QUESTION_CITERS[1]
    tree.text[path] += ("\n- a finding with two readings is put to the person through the "
                        "question tool mid-fix.\n")
    return tree


def _plant_an_ask_beside_an_exempt_sentence(tree: Tree) -> Tree:
    """An item naming the first edit once, then asking mid-leg in its next sentence."""
    path = DESIGN_QUESTION_CITERS[0]
    tree.text[path] += ("\n- met before the first edit, it is asked. After it, it is asked "
                        "with its options mid-fix.\n")
    return tree


def _plant_a_first_pass_reply_asking(tree: Tree) -> Tree:
    path = f"{CARRIERS}/finish/SKILL.md"
    if path not in tree.prose:
        tree.prose.append(path)
    tree.text[path] = tree.text.get(path, "") + (
        "\n- anything needing the person, asked with the options.\n")
    return tree


def _plant_a_citer_that_restates_the_rule(tree: Tree) -> Tree:
    path = DESIGN_QUESTION_CITERS[1]
    tree.text[path] = tree.text[path].replace(
        f"#{DESIGN_QUESTION_ANCHOR})", "#nothing-is-deferred)")
    return tree


def _plant_an_ask_before_the_first_edit(tree: Tree) -> Tree:
    path = DESIGN_QUESTION_CITERS[0]
    tree.text[path] += ("\n- a contradiction met before the first edit is asked with its "
                        "options.\n")
    return tree


def _plant_a_skill_dropping_the_rejection_rule(tree: Tree) -> Tree:
    """A role's own file putting a design question with the citation gone."""
    path = REJECTION_CITERS[0]
    tree.text[path] = tree.text[path].replace(f"#{REJECTION_ANCHOR})", "#nothing-is-deferred)")
    return tree


def _plant_a_reference_dropping_the_rejection_rule(tree: Tree) -> Tree:
    """A reference one level below a role, putting a design question with the citation gone."""
    path = REJECTION_CITERS[3]
    tree.text[path] = tree.text[path].replace(f"#{REJECTION_ANCHOR})", "#nothing-is-deferred)")
    return tree


def _dropping_the_choice_test(path: str) -> Callable[[Tree], Tree]:
    return _plant(path, lambda text: text.replace(CHOICE_ANCHOR, "nothing-is-deferred"))


def _plant_a_role_copying_the_choice_lines(tree: Tree) -> Tree:
    path = CHOICE_CITERS[1]
    tree.text[path] += "\n" + "".join(f"- {name}\n" for name in _choice_lines(tree))
    return tree


def _plant_the_choice_test_with_no_table(tree: Tree) -> Tree:
    tree.text[DESIGN_QUESTION_PART] = CHOICE_LINE.sub("| a line |", tree.text[DESIGN_QUESTION_PART])
    return tree


def _plant_a_skill_dropping_the_ending_rule(tree: Tree) -> Tree:
    """A role's own file putting a question that can end the work with the citation gone."""
    path = ENDING_CITERS[0]
    tree.text[path] = tree.text[path].replace(f"#{ENDING_ANCHOR})", "#nothing-is-deferred)")
    return tree


def _plant_a_reference_dropping_the_ending_rule(tree: Tree) -> Tree:
    """A reference one level below a role, putting such a question with the citation gone."""
    path = ENDING_CITERS[1]
    tree.text[path] = tree.text[path].replace(f"#{ENDING_ANCHOR})", "#nothing-is-deferred)")
    return tree


def _plant_an_ending_ask_naming_no_mark(tree: Tree) -> Tree:
    """An ask that cites the rule and leaves out the mark the question hook reads."""
    path = ENDING_CITERS[3]
    tree.text[path] = tree.text[path].replace("go?", "a mark")
    return tree


def _plant_a_part_of_a_document_its_index_omits(tree: Tree) -> Tree:
    path = f"{RULINGS.removesuffix('.md')}/99-planted.md"
    tree.prose.append(path)
    tree.text[path] = "## A planted part\n\nIt is in the directory and in no list.\n"
    return tree


def _plant_an_index_with_no_list(tree: Tree) -> Tree:
    tree.text[RULINGS] = tree.text[RULINGS].partition(f"\n{PARTS_HEADING}\n")[0]
    return tree


def _plant_parts_with_no_index(tree: Tree) -> Tree:
    index = next(one for one in split_documents(tree) if one != RULINGS)
    del tree.text[index]
    tree.prose.remove(index)
    return tree


def _plant_an_index_entry_carrying_a_size(tree: Tree) -> Tree:
    """The case the check is for: a part's entry in the index naming the part's size."""
    name = os.path.basename(tree.parts[0])
    tree.text[SURFACE] = tree.text[SURFACE].replace(
        f"]({PARTS_NAME}/{name})", f"]({PARTS_NAME}/{name}) · 2.6 KB", 1)
    return tree


def _plant_a_line_count_of_a_tracked_file(tree: Tree) -> Tree:
    path = DESIGN_QUESTION_CITERS[1]
    tree.text[path] += "\nThe checker, `tools/check_single_source.py`, is 2,700 lines long.\n"
    return tree


def _plant_a_line_count_across_a_wrap(tree: Tree) -> Tree:
    """The file and its figure in one sentence, the wrap falling between them."""
    path = DESIGN_QUESTION_CITERS[1]
    tree.text[path] += "\nThe checker, `tools/check_single_source.py`, is\n2,700 lines long.\n"
    return tree


def _plant_a_size_in_the_cell_beside_the_file(tree: Tree) -> Tree:
    path = DESIGN_QUESTION_CITERS[1]
    tree.text[path] += "\n| file | size |\n|---|---|\n| `tools/check_single_source.py` | 412 lines |\n"
    return tree


def _plant_a_bare_name_about_another_project(tree: Tree) -> Tree:
    """A figure about another project's file that shares a name with one here."""
    path = DESIGN_QUESTION_CITERS[1]
    tree.text[path] += "\nThe adopter's own `README.md` ran 800 lines.\n"
    return tree


def _plant_a_dated_measurement(tree: Tree) -> Tree:
    """A size of a file of this repository, recorded with the date it was measured."""
    tree.text[FIGURE_PART] += ("\nMeasured 2026-12-15: [the first part](00-the-configuration-"
                               "surface.md) was 2.6 KB.\n")
    return tree


def _plant_a_suite_the_release_leaves_out(tree: Tree) -> Tree:
    suite = the_release_list(tree.text[OWN_CONFIG]).suite
    assert suite, f"{OWN_CONFIG} states no `test_tiers.at_release.full_suite` to take one out of"
    for kind in ("workflow", "check"):
        tree.text[OWN_CONFIG] = tree.text[OWN_CONFIG].replace(
            f'      - {kind}: "{suite[-1]}"\n', f'      # - {kind}: "{suite[-1]}"\n')
    return tree


def _plant_a_suite_listed_at_another_path(tree: Tree) -> Tree:
    suite = the_release_list(tree.text[OWN_CONFIG]).suite
    tree = _plant_a_suite_the_release_leaves_out(tree)
    tree.text[OWN_CONFIG] += f'planted:\n  full_suite:\n    - workflow: "{suite[-1]}"\n'
    return tree


def _plant_a_check_at_another_path(tree: Tree) -> Tree:
    tree.text[OWN_CONFIG] += ('planted:\n  checks:\n    - workflow: "A planted suite"\n'
                              '      triggers: ["push -> main"]\n')
    return tree


def _plant_a_new_check(tree: Tree, triggers: str) -> Tree:
    tree.text[OWN_CONFIG] = tree.text[OWN_CONFIG].replace(
        '  checks:\n', '  checks:\n    - workflow: "A planted suite"\n'
        f'      mirrors: "a-runner"\n      triggers: {triggers}\n', 1)
    return tree


def _plant_a_new_check_a_push_starts(tree: Tree) -> Tree:
    return _plant_a_new_check(tree, '["pull_request -> *", "push -> main"]')


def _plant_a_new_check_with_an_unquoted_trigger(tree: Tree) -> Tree:
    return _plant_a_new_check(tree, "[push -> main]")


def _plant_a_line_leaving_out(tree: Tree, name: str, reason: str) -> Tree:
    tree.text[OWN_CONFIG] = tree.text[OWN_CONFIG].replace(
        "    full_suite:\n", f'    full_suite:\n      # left out: "{name}": {reason}\n')
    return tree


def _plant_a_new_check_no_push_starts(tree: Tree) -> Tree:
    return _plant_a_new_check(tree, '["pull_request -> *"]')


def _plant_a_check_left_out_with_no_reason(tree: Tree) -> Tree:
    return _plant_a_line_leaving_out(_plant_a_new_check_no_push_starts(tree), "A planted suite", "")


def _plant_a_check_left_out_with_its_reason(tree: Tree) -> Tree:
    return _plant_a_line_leaving_out(_plant_a_new_check_no_push_starts(tree), "A planted suite",
                                     "it reads the pull request alone")


def _plant_a_pushed_check_left_out(tree: Tree) -> Tree:
    name = the_release_list(tree.text[OWN_CONFIG]).pushed[0]
    return _plant_a_line_leaving_out(tree, name, "a planted reason")


def _plant_a_check_nothing_states_left_out(tree: Tree) -> Tree:
    return _plant_a_line_leaving_out(tree, "No such suite", "a planted reason")


def _plant_a_release_suite_no_push_starts(tree: Tree) -> Tree:
    tree.text[OWN_CONFIG] = tree.text[OWN_CONFIG].replace(
        "    full_suite:\n", '    full_suite:\n      - workflow: "A planted suite"\n')
    return tree


def _plant_a_shared_job(tree: Tree, *listed: str, ran: str = "python3 a_second.py",
                        first: bool = False, command_first: bool = False,
                        limit: str = "        timeout-minutes: 5\n") -> Tree:
    def member(name: str, command: str) -> str:
        said = [f'          step: "{name}"\n', f'          mirrors: "{command}"\n']
        return "        - job: a-job\n" + "".join(reversed(said) if command_first else said)

    triggers = '      triggers: ["pull_request -> *", "push -> main"]\n'
    members = (member("A first step", "python3 a_first.py")
               + member("A second step", "python3 a_second.py"))
    entry = [triggers, f"      jobs:\n{members}"]
    config = tree.text[OWN_CONFIG].replace(
        "  checks:\n", '  checks:\n    - workflow: "A planted group"\n'
        + "".join(entry if first else reversed(entry)), 1)
    tree.text[OWN_CONFIG] = config.replace("    full_suite:\n", "    full_suite:\n" + "".join(
        f'      - check: "{name}"\n' for name in listed))
    path = ".github/workflows/a-planted-group.yml"
    tree.workflows.append(path)
    tree.text[path] = (
        "name: A planted group\njobs:\n  a-job:\n    name: A planted group\n    steps:\n"
        "      - uses: a-checkout\n        id: ready\n"
        "      - name: A first step\n        if: a-condition\n        timeout-minutes: 5\n"
        "        run: python3 a_first.py\n"
        f"      - name: A second step\n        if: a-condition\n{limit}        run: {ran}\n")
    return tree


BOTH_STEPS = ("A first step", "A second step")


def _plant_a_listed_shared_job(tree: Tree) -> Tree:
    return _plant_a_shared_job(tree, *BOTH_STEPS)


def _plant_a_listed_shared_job_stating_its_start_first(tree: Tree) -> Tree:
    return _plant_a_shared_job(tree, *BOTH_STEPS, first=True)


def _plant_a_shared_job_stating_its_commands_first(tree: Tree) -> Tree:
    return _plant_a_shared_job(tree, *BOTH_STEPS, command_first=True)


def _plant_a_shared_check_the_release_leaves_out(tree: Tree) -> Tree:
    return _plant_a_shared_job(tree, BOTH_STEPS[0])


def _plant_a_listed_shared_check_no_push_starts(tree: Tree) -> Tree:
    return _plant_a_shared_job(tree, *BOTH_STEPS, "A step of no job")


def _plant_a_shared_step_running_another_command(tree: Tree) -> Tree:
    return _plant_a_shared_job(tree, *BOTH_STEPS, ran="python3 another.py")


def _plant_a_shared_step_with_no_time_limit(tree: Tree) -> Tree:
    return _plant_a_shared_job(tree, *BOTH_STEPS, limit="")


def _plant_no_check_a_push_starts(tree: Tree) -> Tree:
    tree.text[OWN_CONFIG] = tree.text[OWN_CONFIG].replace("push -> ", "tag -> ")
    return tree


NO_COMMENT = "the configuration carries no comment"


def _plant_in_the_configuration(old: str, new: str) -> Callable[[Tree], Tree]:
    def apply(tree: Tree) -> Tree:
        assert old in tree.text[OWN_CONFIG], f"{OWN_CONFIG} holds no {old!r} to plant at"
        tree.text[OWN_CONFIG] = tree.text[OWN_CONFIG].replace(old, new, 1)
        return tree

    return apply


def _plant_a_configuration(*lines: str) -> Callable[[Tree], Tree]:
    def apply(tree: Tree) -> Tree:
        tree.text[OWN_CONFIG] = "\n".join(lines) + "\n"
        return tree

    return apply


PLANTED_LEFT_OUT = '# left out: "A planted suite": a planted reason'
AN_ENTRY = '      - workflow: "A suite"'
A_LIST = ("test_tiers:", "  at_release:", "    full_suite:")


def _plant_a_comment_in_an_example(tree: Tree) -> Tree:
    path = next(path for path in tree.configs if path != OWN_CONFIG)
    tree.text[path] += "# a planted comment\n"
    return tree


VIOLATIONS = [
    ("the release suite lists every check a push starts", "a step of a shared job not listed",
     _plant_a_shared_check_the_release_leaves_out),
    ("the release suite lists every check a push starts", "a listed step no push starts",
     _plant_a_listed_shared_check_no_push_starts),
    ("a shared job's step runs its stated command", "a step running another command",
     _plant_a_shared_step_running_another_command),
    (NO_COMMENT, "a comment on a line of its own",
     _plant_in_the_configuration("  checks:\n", "  checks:\n    # a planted comment\n")),
    (NO_COMMENT, "a comment at the end of a setting",
     _plant_in_the_configuration("carrier_routes: []\n",
                                 "carrier_routes: []  # a planted comment\n")),
    (NO_COMMENT, "the left-out form under the checks",
     _plant_a_configuration("host:", "  checks:", "    " + PLANTED_LEFT_OUT,
                            '    - workflow: "A suite"')),
    (NO_COMMENT, "the left-out form under a list of the same name elsewhere",
     _plant_a_configuration("other:", "  at_release:", "    full_suite:",
                            "      " + PLANTED_LEFT_OUT, '      - workflow: "A suite"')),
    (NO_COMMENT, "the left-out form after the list has ended",
     _plant_a_configuration(*A_LIST, AN_ENTRY, "    " + PLANTED_LEFT_OUT, "  other: true")),
    (NO_COMMENT, "the left-out form below a key after the list",
     _plant_a_configuration(*A_LIST, AN_ENTRY, "    other:", "      " + PLANTED_LEFT_OUT,
                            "      - one")),
    (NO_COMMENT, "the left-out form below a quoted key after the list",
     _plant_a_configuration(*A_LIST, AN_ENTRY, '    "other":', "      " + PLANTED_LEFT_OUT,
                            "      - one")),
    (NO_COMMENT, "the left-out form at the end of an entry",
     _plant_a_configuration(*A_LIST, AN_ENTRY + "  " + PLANTED_LEFT_OUT)),
    (NO_COMMENT, "a comment on a block scalar's header",
     _plant_a_configuration("one: >-  # a planted comment", "  text")),
    (NO_COMMENT, "a comment after a block scalar",
     _plant_a_configuration("one: |", "  text", "# a planted comment", "two: 2")),
    (NO_COMMENT, "a comment inside a list continued over lines",
     _plant_a_configuration("one: [a,  # a planted comment", "      b]")),
    (NO_COMMENT, "a comment after the last setting",
     _plant_a_configuration("one: 1", "# a planted comment")),
    (NO_COMMENT, "a file that cannot be scanned",
     _plant_a_configuration("one: 1", "\ttwo: 2  # a planted comment")),
    ("a shared job's step states a time limit", "a step that states none",
     _plant_a_shared_step_with_no_time_limit),
    ("the release suite lists every check a push starts", "a suite commented out of the list",
     _plant_a_suite_the_release_leaves_out),
    ("the release suite lists every check a push starts", "a suite listed at another path",
     _plant_a_suite_listed_at_another_path),
    ("the release suite lists every check a push starts", "a new check the list does not carry",
     _plant_a_new_check_a_push_starts),
    ("the release suite lists every check a push starts", "a new check whose trigger is unquoted",
     _plant_a_new_check_with_an_unquoted_trigger),
    ("the release suite lists every check a push starts", "a listed check no push starts",
     _plant_a_release_suite_no_push_starts),
    ("the release suite lists every check a push starts", "a list of checks none of them pushed",
     _plant_no_check_a_push_starts),
    ("the release suite lists every check a push starts", "a new check only a pull request starts",
     _plant_a_new_check_no_push_starts),
    ("the release suite lists every check a push starts", "a check left out with no reason",
     _plant_a_check_left_out_with_no_reason),
    ("the release suite lists every check a push starts", "a pushed check named as left out",
     _plant_a_pushed_check_left_out),
    ("the release suite lists every check a push starts", "a left-out line naming no check",
     _plant_a_check_nothing_states_left_out),
    ("every document has a role", "a document with no role", _plant_unroled_document),
    ("every document has a role", "a nested document with no role", _plant_unroled_nested_document),
    ("every document has a role", "a glob that matches nothing", _plant_glob_matching_nothing),
    ("every document has a role", "a classification rule that matches nothing",
     _plant_a_rule_that_classifies_nothing),
    ("citations resolve", "an anchor that does not exist", _plant_broken_anchor),
    ("citations resolve", "a valid anchor on a wrong path", _plant_broken_path),
    ("citations resolve", "a part the surface does not have", _plant_citation_of_a_missing_part),
    ("citations resolve", "an anchor another part holds, cited under this one",
     _plant_citation_of_another_parts_anchor),
    ("every document has a role", "a carrier's reference one level too deep",
     _plant_reference_one_level_too_deep),
    ("citations resolve", "a carrier's reference citing a heading the surface lacks",
     _plant_reference_with_a_broken_anchor),
    ("citations resolve", "a carrier's reference citing at its carrier's depth",
     _plant_reference_citing_at_its_carriers_depth),
    # ⛔ One per citer this check reaches and the one above it does not, each
    # selecting by its own family: keyed on reader order instead, two selected
    # one citation and left a family held by nothing.
    ("citations between documents resolve", "a record citing a heading no document has",
     _plant_broken_anchor_between_documents),
    ("citations between documents resolve", "the surface citing a heading no document has",
     _plant_broken_anchor_out_of_the_surface),
    ("citations between documents resolve", "a document citing a heading of its own that is gone",
     _plant_broken_anchor_within_a_document),
    ("the record has a row per check", "a check appended with no row in the record",
     _plant_a_check_with_no_row),
    ("the record has a row per check", "a row whose name is another check's",
     _plant_a_row_naming_another_check),
    ("no document leaves a fence open", "a wrap that opens a line with a fence delimiter",
     _plant_a_wrapped_fence_delimiter),
    ("no document leaves a fence open", "a tilde fence nothing closes",
     _plant_an_unclosed_tilde_fence),
    ("the record has a row per check", "a row with no name cell",
     _plant_a_row_with_no_name_cell),
    ("no orphan section", "a section nothing motivates", _plant_orphan_section),
    ("no orphan section", "a subsection nothing motivates", _plant_orphan_subsection),
    ("no citation names a container", "a citation of a container section", _plant_citation_of_a_container),
    ("the footprint covers what is walked", "a file the report skips", _plant_file_the_footprint_cannot_measure),
    ("outcomes live in the surface or a work item", "a cell with no home", _plant_outcome_with_no_home),
    ("outcomes live in the surface or a work item", "a cell with a second home", _plant_outcome_with_a_second_home),
    ("outcomes live in the surface or a work item", "a number against the wrong anchor", _plant_outcome_number_against_wrong_anchor),
    ("outcomes live in the surface or a work item", "a named section against the wrong anchor", _plant_outcome_named_section_against_wrong_anchor),
    ("binding statements cite the surface", "a statement citing nothing", _plant_uncited_binding_statement),
    ("binding statements cite the surface", "a statement citing no section", _plant_binding_statement_citing_no_section),
    ("configurations match the surface", "an undeclared key in this project's own config", _plant_undeclared_key),
    ("configurations match the surface", "an undeclared key in an example", _plant_undeclared_key_in_an_example),
    ("the front page names every carrier", "a carrier the command table does not offer",
     _plant_a_carrier_the_command_table_does_not_offer),
    ("the front page names every carrier", "a carrier the inventory does not list",
     _plant_a_carrier_the_inventory_does_not_list),
    ("the front page names every carrier", "a command no carrier ships",
     _plant_a_command_no_carrier_ships),
    ("the front page names every carrier", "an inventory row no carrier ships",
     _plant_an_inventory_row_no_carrier_ships),
    ("the front page names every carrier", "a tree carrying no carrier at all",
     _plant_no_carrier_at_all),
    ("ruling ordinals are unique and contiguous", "an ordinal two rows state",
     _plant_a_repeated_ruling_ordinal),
    ("ruling ordinals are unique and contiguous", "an ordinal the sequence skips",
     _plant_a_skipped_ruling_ordinal),
    ("ruling ordinals are unique and contiguous", "a row carrying no ordinal",
     _plant_a_ruling_with_no_ordinal),
    ("ruling ordinals are unique and contiguous", "a digit `int` cannot read",
     _plant_a_ruling_numbered_in_a_digit_int_cannot_read),
    ("ruling ordinals are unique and contiguous",
     "a ruling in its own unit repeating a table's ordinal",
     _plant_a_unit_ruling_repeating_a_table_ordinal),
    ("outcomes live in the surface or a work item", "a ruling in its own unit with no home",
     _plant_a_unit_ruling_with_no_home),
    ("the index lists every part as it stands", "a part the index does not list",
     _plant_a_part_the_index_omits),
    ("the index lists every part as it stands", "a subsection the index does not list",
     _plant_a_subsection_the_index_omits),
    ("every split document's index lists its parts", "a part of a document its index does not list",
     _plant_a_part_of_a_document_its_index_omits),
    ("every split document's index lists its parts", "an index that lists no part at all",
     _plant_an_index_with_no_list),
    ("every split document's index lists its parts", "parts whose index is gone",
     _plant_parts_with_no_index),
    ("no leg asks a design question after the first edit", "a review line asking mid-fix",
     _plant_a_review_line_asking_mid_fix),
    ("no leg asks a design question after the first edit", "an ask wrapped across two lines",
     _plant_an_ask_wrapped_across_lines),
    ("no leg asks a design question after the first edit", "a citer that drops the rule",
     _plant_a_citer_that_restates_the_rule),
    ("no leg asks a design question after the first edit", "an ask through the question tool",
     _plant_an_ask_through_the_question_tool),
    ("no leg asks a design question after the first edit",
     "an ask beside a sentence naming the first edit", _plant_an_ask_beside_an_exempt_sentence),
    ("no leg asks a design question after the first edit", "a first finishing pass asking",
     _plant_a_first_pass_reply_asking),
    ("no artifact carries a figure computed from the repository's files",
     "an index entry carrying a size", _plant_an_index_entry_carrying_a_size),
    ("no artifact carries a figure computed from the repository's files",
     "a line count beside a tracked file", _plant_a_line_count_of_a_tracked_file),
    ("no artifact carries a figure computed from the repository's files",
     "a line count a wrap away from its file", _plant_a_line_count_across_a_wrap),
    ("no artifact carries a figure computed from the repository's files",
     "a size in the cell beside its file", _plant_a_size_in_the_cell_beside_the_file),
    ("every design question cites the rejection rule", "a role's file dropping the citation",
     _plant_a_skill_dropping_the_rejection_rule),
    ("every design question cites the rejection rule", "a reference dropping the citation",
     _plant_a_reference_dropping_the_rejection_rule),
    ("every question that can end the work cites the rule", "a role's file dropping the citation",
     _plant_a_skill_dropping_the_ending_rule),
    ("every question that can end the work cites the rule", "a reference dropping the citation",
     _plant_a_reference_dropping_the_ending_rule),
    ("every question that can end the work cites the rule", "an ask naming no mark",
     _plant_an_ending_ask_naming_no_mark),
    *(("every text that takes or lists a choice cites the test", f"{path} dropping the citation",
       _dropping_the_choice_test(path)) for path in CHOICE_CITERS),
    ("every text that takes or lists a choice cites the test", "a role copying the lines of the test",
     _plant_a_role_copying_the_choice_lines),
    ("every text that takes or lists a choice cites the test", "the test stated with no lines",
     _plant_the_choice_test_with_no_table),
]


# The other side of the one check that carries an exemption. ⛔ A red-only suite
# says nothing about a carve-out: these must stay green, and each is compared
# against the tree's own result rather than against zero, so a real problem
# elsewhere in the tree does not read as the exemption failing.

EXEMPTIONS = [
    ("the release suite lists every check a push starts", "each step of a shared job listed",
     _plant_a_listed_shared_job),
    ("the release suite lists every check a push starts", "a shared job stating its start first",
     _plant_a_listed_shared_job_stating_its_start_first),
    ("a shared job's step runs its stated command", "each step running its own command",
     _plant_a_listed_shared_job),
    ("a shared job's step states a time limit", "each step stating its own limit",
     _plant_a_listed_shared_job),
    ("a shared job's step runs its stated command", "each command stated before its step",
     _plant_a_shared_job_stating_its_commands_first),
    (NO_COMMENT, "a check left out in its place", _plant_a_check_left_out_with_its_reason),
    (NO_COMMENT, "a hash inside a single-quoted value",
     _plant_a_configuration("one: 'a # b'")),
    (NO_COMMENT, "a hash inside a double-quoted value",
     _plant_a_configuration('one: "a # b"')),
    (NO_COMMENT, "a hash inside a block scalar's text",
     _plant_a_configuration("one: |", "  # a heading", "  text")),
    (NO_COMMENT, "a hash joined to a word", _plant_a_configuration("one: a#b")),
    (NO_COMMENT, "a comment in an example configuration", _plant_a_comment_in_an_example),
    ("the release suite lists every check a push starts", "a check left out with its reason",
     _plant_a_check_left_out_with_its_reason),
    ("the release suite lists every check a push starts", "a check stated at another path",
     _plant_a_check_at_another_path),
    ("no orphan section", "a container cited through its subsection", _plant_uncited_container),
    ("citations between documents resolve", "a citation of the host's repeated-heading suffix",
     _plant_citation_of_a_repeated_heading),
    ("citations between documents resolve", "the form shown as an example rather than written",
     _plant_citation_shown_as_an_example),
    ("citations between documents resolve", "a line range, which the host resolves",
     _plant_citation_of_a_line_range),
    ("citations resolve", "the surface's own citation shown as an example",
     _plant_surface_citation_shown_as_an_example),
    ("binding statements cite the surface", "a statement shown as an example rather than written",
     _plant_a_binding_statement_shown_as_an_example),
    ("outcomes live in the surface or a work item", "the work-item home, on its own",
     _plant_an_outcome_in_a_work_item),
    ("outcomes live in the surface or a work item", "the skill named beside a home, not instead of one",
     _plant_an_outcome_also_in_a_skill),
    ("citations resolve", "a line range into the surface, which the host resolves",
     _plant_a_line_range_into_the_surface),
    ("citations resolve", "an absolute address the host resolves against a ref",
     _plant_an_absolute_link_to_the_surface),
    ("citations between documents resolve", "the same absolute address, read by the sibling",
     _plant_an_absolute_link_to_the_surface),
    ("no document leaves a fence open", "a block showing a bare fence delimiter",
     _plant_a_shown_fence_delimiter),
    ("the record has a row per check", "the table's own shape shown as an example",
     _plant_a_shown_check_table),
    ("the record has a row per check", "a second table below a blank line",
     _plant_a_second_table_after_the_record),
    ("the front page names every carrier", "a command shown as an example inside a fence",
     _plant_a_command_shown_inside_a_fence),
    ("no leg asks a design question after the first edit", "an ask before the first edit",
     _plant_an_ask_before_the_first_edit),
    ("no artifact carries a figure computed from the repository's files", "a dated measurement",
     _plant_a_dated_measurement),
    ("no artifact carries a figure computed from the repository's files",
     "a bare name about another project", _plant_a_bare_name_about_another_project),
    ("ruling ordinals are unique and contiguous", "a ruling's form shown inside a fence",
     _plant_a_ruling_shown_inside_a_fence),
    ("outcomes live in the surface or a work item", "a ruling's form shown inside a fence",
     _plant_a_ruling_shown_inside_a_fence),
]


def _tree_state(tree: Tree) -> tuple[dict[str, str], list[str], list[str], list[str]]:
    """Everything a plant can mutate, so *changed nothing* is answerable.

    ⛔ Every field and not the documents alone: a plant that appends to the list
    of globs matching no file changes no document, and a detector reading the
    documents called it unplanted.
    """
    return (tree.text, tree.prose, tree.configs, tree.empty_globs)


def run(tree: Tree) -> dict[str, list[str]]:
    return {name: check(tree) for name, check in CHECKS}


# The checks whose red must name the file its plant changed, held here rather than read off the
# message: a plant reddening the check through a message that stopped naming the file it is about
# asserts the count and not the finding (issue 780).
RED_NAMES_THE_FILE = frozenset({"every design question cites the rejection rule",
                                "every text that takes or lists a choice cites the test"})
PLANTED_LINE = re.compile(r"#.*\bplanted\b")


def _unnamed_lines(name: str, changed: dict[str, str | None], fresh: list[str]) -> list[str]:
    if name != NO_COMMENT:
        return []
    wanted = [
        (path, number)
        for path, text in changed.items() if text is not None
        for number, line in enumerate(text.splitlines(), 1) if PLANTED_LINE.search(line)
    ]
    if not wanted:
        return ["no planted line was found to look for"]
    return [
        f"{path}:{number}" for path, number in wanted
        if not any(problem.startswith(f"{path}:{number}:")
                   or (problem.startswith(f"{path}: ") and f", line {number}," in problem)
                   for problem in fresh)
    ]


def _unread_without_pyyaml(tree: Tree) -> list[str]:
    planted = _plant_a_configuration("one: 1  # a comment nobody could read")(tree.copy())
    missing: dict[str, None] = {"yaml": None}
    with mock.patch.dict(sys.modules, missing):
        return check_the_configuration_carries_no_comment(planted)


def self_test(tree: Tree) -> int:
    by_name = dict(CHECKS)
    uncovered = [name for name, _ in CHECKS if not any(n == name for n, _, _ in VIOLATIONS)]
    for name in uncovered:
        print(f"  NO PLANTED VIOLATION   {name}")
    failures = len(uncovered)
    # ⛔ What each plant actually changed, kept so two of them cannot be one.
    # ⚠️ Measured: two plants written for two different widenings of one check
    # both selected the first citation in reader order, so they mutated the same
    # bytes -- each reddening the check, the pair asserting one widening twice,
    # and the third left held by nothing while the run printed two red lines.
    mutations: dict[str, list[tuple[str, dict[str, str | None]]]] = {}
    # ⛔ Each check's answer on the tree as it stands, read once: the red side is
    # held to **differing** from it and never to being non-empty. ⚠️ Measured on
    # the exemption half and missing from this one -- once a check is red for any
    # reason, truthiness reports every plant for it as reddening, including a
    # plant that mutated nothing.
    unplanted: dict[str, list[str]] = {}
    for name, label, plant in VIOLATIONS + EXEMPTIONS:
        if name not in unplanted:
            unplanted[name] = by_name[name](tree)
    for name, label, plant in VIOLATIONS:
        # ⛔ A plant that cannot be built is reported, never raised: the helpers
        # refuse rather than guess, and a traceback here ends the run with every
        # assertion after it untaken -- a verdict about nothing, printed as none.
        try:
            planted = plant(tree.copy())
        except AssertionError as refusal:
            print(f"  PLANT COULD NOT BE BUILT {name}: {label} -- {refusal}")
            failures += 1
            continue
        # ⛔ Over the **union** of both path sets and not over the planted one:
        # keyed on the planted tree's own items, a plant that *removes* a
        # document changes no text and registers as having changed nothing, so
        # it was reported as a duplicate of the only other plant that edits no
        # text. ⚠️ Measured on the plant that takes the role carriers away.
        changed = {
            path: planted.text.get(path)
            for path in set(planted.text) | set(tree.text)
            if planted.text.get(path) != tree.text.get(path)
        }
        # ⛔ Before the verdict, because the verdict is about the mutation: a
        # substitution gone stale against an edit in the same pass changes no
        # byte, and the check's unchanged answer then reads as a held mechanism.
        # ⚠️ Compared over the **whole** tree and not its text alone: one plant
        # mutates the list of globs that matched no file, and a detector reading
        # the documents reported that plant as having changed nothing.
        if _tree_state(planted) == _tree_state(tree):
            print(f"  NOT PLANTED            {name}: {label} changed nothing, so "
                  "this asserts the tree rather than the mechanism")
            failures += 1
        elif by_name[name](planted) != unplanted[name]:
            fresh = [p for p in by_name[name](planted) if p not in unplanted[name]]
            named = sorted(path for path in changed if any(path in line for line in fresh))
            unnamed = _unnamed_lines(name, changed, fresh)
            if unnamed:
                print(f"  RED WITHOUT THE LINE   {name}: {label} reddened the check, but no new "
                      f"problem names {', '.join(unnamed)}: {fresh}")
                failures += 1
            elif name in RED_NAMES_THE_FILE and not named:
                print(f"  RED WITHOUT THE FILE   {name}: {label} reddened the check, but no "
                      f"new problem names the file it planted in: {fresh}")
                failures += 1
            elif name in RED_NAMES_THE_FILE:
                print(f"  red on                 {name}: {label}, naming {', '.join(named)}")
            else:
                print(f"  red on                 {name}: {label}")
        else:
            print(f"  STAYED GREEN           {name}: {label}")
            failures += 1
        for other, before in mutations.setdefault(name, []):
            if before == changed:
                print(
                    f"  SAME AS ANOTHER PLANT  {name}: {label} changes exactly what "
                    f"`{other}` changes, so one of the two is asserting nothing of "
                    "its own"
                )
                failures += 1
        mutations[name].append((label, changed))
    for name, label, plant in EXEMPTIONS:
        try:
            planted = plant(tree.copy())
        except AssertionError as refusal:
            print(f"  PLANT COULD NOT BE BUILT {name}: {label} -- {refusal}")
            failures += 1
            continue
        if _tree_state(planted) == _tree_state(tree):
            print(f"  NOT PLANTED            {name}: {label} changed nothing, so "
                  "this asserts the tree rather than the carve-out")
            failures += 1
        elif by_name[name](planted) == unplanted[name]:
            print(f"  green on               {name}: {label}")
        else:
            print(f"  WENT RED               {name}: {label}: "
                  f"{[p for p in by_name[name](planted) if p not in unplanted[name]]}")
            failures += 1
    unread = _unread_without_pyyaml(tree)
    if any(NO_PYYAML in problem and "pip install" in problem for problem in unread):
        print(f"  red on                 {NO_COMMENT}: a comment, with PyYAML missing")
    else:
        print(f"  STAYED GREEN           {NO_COMMENT}: a comment, with PyYAML missing: {unread}")
        failures += 1
    if failures:
        print(
            f"\n{failures} assertion(s) did not hold. A check that cannot fail is not a check, "
            "and an exemption that cannot pass is not an exemption."
        )
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    unknown = [a for a in argv if a not in ("--self-test", "--write-index")]
    if unknown:
        print(f"unrecognised argument(s): {' '.join(unknown)}\n\n{__doc__}")
        return 2

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tree = Tree(root)

    if "--write-index" in argv:
        # The one writer of the index, which is the render of the parts and nothing else.
        with open(os.path.join(root, SURFACE), "w", encoding="utf-8") as handle:
            handle.write(index_of(tree))
        print(f"{SURFACE}: written from the {len(tree.parts)} parts under {PARTS}/.")
        for index, parts in split_documents(tree).items():
            wanted = document_index_of(tree, index, parts)
            if wanted is None:
                print(f"{index}: has no `{PARTS_HEADING}` heading, so its list was not written.")
                continue
            with open(os.path.join(root, index), "w", encoding="utf-8") as handle:
                handle.write(wanted)
            print(f"{index}: its list written from {len(parts)} parts.")
        return 0

    if "--self-test" in argv:
        print(
            f"Asserting each check reddens on its planted violations ({len(VIOLATIONS)}) "
            f"and stays green on each exemption ({len(EXEMPTIONS)}):"
        )
        if self_test(tree):
            return 1
        print()

    results = run(tree)
    problems = [p for found in results.values() for p in found]
    for name, found in results.items():
        print(f"  {'FAIL' if found else 'ok  '}  {name}")

    print("\nWhat each file costs whoever opens it — lines, characters, ⛔/⚠️ markers:")
    def by_characters(row: tuple[str, int, int, int]) -> int:
        return -row[2]

    for path, lines, chars, marks in sorted(footprint(tree), key=by_characters):
        print(f"  {lines:6}  {chars:7}  {marks:4}   {path}")

    coarse = coarse_citations(tree)
    print(
        f"\nCoarse citations — a section cited where a subsection may state the fact "
        f"({sum(n for _, _, docs in coarse for _, n in docs)} into {len(coarse)} sections).\n"
        "Reported and held by nobody: which subsection states it cannot be computed."
    )
    for cited, subs, docs in coarse:
        total = sum(n for _, n in docs)
        print(f"  {total:3}  #{cited} — {len(subs)} subsection{'s' if len(subs) > 1 else ''}")
        print(textwrap.fill(
            ", ".join(f"{path} ×{n}" for path, n in docs),
            width=98, initial_indent=" " * 8, subsequent_indent=" " * 8,
        ))

    if problems:
        print(f"\n{len(problems)} problem(s):\n")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        "\nThe surface is the single statement of every rule and flow, and every document "
        "beside it cites rather than states."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
