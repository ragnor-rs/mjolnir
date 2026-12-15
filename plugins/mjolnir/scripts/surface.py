#!/usr/bin/env python3
"""Print the unit of the surface a citation names, or an index of its units with their sizes.

A role cites `plugins/mjolnir/config/schema.md` by anchor, and the rule that it follows a citation
through this reader, and what it prints for each spelling it is handed, are `schema.md § 11 -> A
citation of this surface is read through its reader`; § 22 names it as the bounded form of a
surface read. None of that is restated here.

The surface read is the one `config.surface_for` resolves for the skills root, so a tree under work
reads its own copy. The heading parse and the anchor rule are the single-source gate's
(`tools/check_single_source.py`), which ships in this repository and not in the plugin: they are
carried here because an installed plugin has no `tools/`, and the self-test holds the two to the
same answer on every heading of the surface, so they cannot part unseen.

Usage:
    surface.py [--root DIR]
    surface.py ANCHOR [--root DIR]
    surface.py --self-test

ANCHOR is a bare anchor, `#` and an anchor, or a whole link target ending in `schema.md#` and one.

Exit status: 0 printed; 1 the anchor names no heading of the surface, or a path that is not the
surface, and nothing is printed but the refusal; 2 the command line was refused.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Callable, NamedTuple, Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402 -- which copy of the surface rules, read once there

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "reading"

PRINTED = 0
UNRESOLVED = 1
USAGE = 2

SURFACE_NAME = os.path.basename(config.SURFACE)
# The gate this reader must agree with, where the plugin sits in the repository that ships it.
GATE = os.path.join(config.REPO_ROOT, "tools", "check_single_source.py")

# A heading at or above this level that has headings under it prints as its own text and a list of
# what is under it: a `##` section of the surface runs to thousands of lines, and its subsections
# are the units a citation names.
SUMMARISED = 2

HEADING = re.compile(r"^(#{1,6})\s+(.*)")
FENCE_DELIMITER = re.compile(r"^[ \t]*(?P<delim>`{3,}|~{3,})(?P<info>[^\n]*)$")


# --- the parse, which is the gate's ------------------------------------------------------------


def anchor(heading: str) -> str:
    """Slug a heading the way the code host does, and the way the gate's `anchor` does."""
    text = heading.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


def fenced_lines(lines: list[str]) -> frozenset[int]:
    """Every line index inside a fenced block, the delimiters included -- the gate's `fences`.

    A closer is the opener's own character, at least as long, and alone on its line; an unclosed
    fence runs to the end of the document.
    """
    covered: set[int] = set()
    opened: Optional[tuple[int, str]] = None
    for index, line in enumerate(lines):
        match = FENCE_DELIMITER.match(line)
        if not match:
            continue
        delim: str = match.group("delim")
        info: str = match.group("info")
        if opened is None:
            if delim[0] == "`" and "`" in info:
                continue
            opened = (index, delim)
            continue
        at, open_delim = opened
        if delim[0] == open_delim[0] and len(delim) >= len(open_delim) and not info.strip():
            covered.update(range(at, index + 1))
            opened = None
    if opened is not None:
        covered.update(range(opened[0], len(lines)))
    return frozenset(covered)


class Heading(NamedTuple):
    """One heading: where it is, how deep, what it says and the anchor it answers to."""

    at: int
    level: int
    title: str
    anchor: str


def outline(text: str, slug: Callable[[str], str] = anchor) -> list[Heading]:
    """Every heading outside a fenced block, in document order, repeats suffixed `-1`, `-2`."""
    lines = text.splitlines()
    fenced = fenced_lines(lines)
    seen: dict[str, int] = {}
    out: list[Heading] = []
    for index, line in enumerate(lines):
        if index in fenced:
            continue
        match = HEADING.match(line)
        if not match:
            continue
        hashes: str = match.group(1)
        title_text: str = match.group(2)
        title = title_text.strip()
        base = slug(title)
        nth = seen.get(base, 0)
        seen[base] = nth + 1
        out.append(Heading(index, len(hashes), title, base if nth == 0 else f"{base}-{nth}"))
    return out


# --- the units ---------------------------------------------------------------------------------


class Unit(NamedTuple):
    """A heading's extent: its first line and the line after its last."""

    heading: Heading
    end: int


def units(text: str) -> list[Unit]:
    """Every heading with the extent it owns: down to the next heading of its level or higher."""
    marks = outline(text)
    total = len(text.splitlines())
    out: list[Unit] = []
    for i, mark in enumerate(marks):
        end = next((m.at for m in marks[i + 1:] if m.level <= mark.level), total)
        out.append(Unit(mark, end))
    return out


def size(raw: list[str]) -> tuple[int, int]:
    """(lines, bytes) of a run of lines kept with their own endings, as the file holds them.

    ⚠️ Handed `splitlines(keepends=True)`, the split the outline's line indices come from, so a
    separator other than a newline is counted as the bytes it is and a last line with none as none.
    """
    return len(raw), sum(len(line.encode("utf-8")) for line in raw)


def children(found: list[Unit], unit: Unit) -> list[Unit]:
    """The units directly under `unit`: each heading inside it that no earlier child contains.

    ⚠️ Not the shallowest level inside it: a `####` standing before the first `###` of a section
    is a unit of its own, and reading only `###` would print its body as the section's own text.
    """
    out: list[Unit] = []
    reached = unit.heading.at + 1
    for u in found:
        if reached <= u.heading.at < unit.end:
            out.append(u)
            reached = u.end
    return out


def wanted(given: str) -> tuple[Optional[str], str]:
    """(the anchor a citation names, or None, and why not) from any spelling a citation uses."""
    spelled = given.strip()
    path, hashed, fragment = spelled.rpartition("#")
    if not hashed:
        return spelled, ""
    if path and os.path.basename(path) != SURFACE_NAME:
        return None, f"`{given}` names `{path}`, which is not the surface ({SURFACE_NAME})"
    return fragment, ""


def unit_text(text: str, name: str) -> tuple[Optional[str], str]:
    """(what the unit named `name` prints as, or None, and why not).

    The text is printed as the file holds it, line endings included, and ends at a newline.
    """
    raw = text.splitlines(keepends=True)
    found = units(text)
    unit = next((u for u in found if u.heading.anchor == name), None)
    if unit is None:
        return None, (f"`#{name}` names no heading of the surface. No nearer heading is read in "
                      f"its place; `surface.py` with no anchor prints every one.")
    whole = size(raw[unit.heading.at:unit.end])
    under = children(found, unit) if unit.heading.level <= SUMMARISED else []
    if not under:
        head = f"#{name} -- {whole[0]} lines, {whole[1]} bytes"
        return f"{head}\n\n{_ended(raw[unit.heading.at:unit.end])}", ""
    own = _ended(raw[unit.heading.at:under[0].heading.at])
    printed = size(raw[unit.heading.at:under[0].heading.at])
    head = (f"#{name} -- its own text, {printed[0]} lines, {printed[1]} bytes, of a section of "
            f"{whole[0]} lines, {whole[1]} bytes; what is under it is listed, not printed")
    listing = [index_line(raw, u) for u in under]
    return f"{head}\n\n{own}\nUnder it:\n" + "\n".join(listing) + "\n", ""


def _ended(raw: list[str]) -> str:
    """Lines kept with their endings, joined, with a newline after the last where it has none."""
    joined = "".join(raw)
    return joined if joined.endswith("\n") else joined + "\n"


def index_line(raw: list[str], unit: Unit) -> str:
    """One unit as the index and a section's listing print it, from lines with their endings."""
    count, octets = size(raw[unit.heading.at:unit.end])
    return f"{'#' * unit.heading.level} #{unit.heading.anchor} -- {count} lines, {octets} bytes"


def index_text(text: str) -> str:
    """Every `##` and `###` heading, in surface order, with its anchor and its unit's size."""
    raw = text.splitlines(keepends=True)
    return "\n".join(index_line(raw, u) for u in units(text) if u.heading.level in (2, 3))


def read_surface(root: str) -> tuple[str, str]:
    """(the path `config.surface_for` resolves for `root`, its text)."""
    path = config.surface_for(root)
    with open(path, encoding="utf-8") as handle:
        return path, handle.read()


def run(root: str, given: Optional[str], out: io.TextIOBase | None = None) -> int:
    """Print the index or one unit of `root`'s surface; the exit status."""
    stream = out if out is not None else sys.stdout
    path, text = read_surface(root)
    if given is None:
        print(f"surface: {path}", file=stream)
        print(index_text(text), file=stream)
        return PRINTED
    name, why = wanted(given)
    printed, missing = unit_text(text, name) if name is not None else (None, why)
    if printed is None:
        print(f"surface: {path}", file=sys.stderr)
        print(missing, file=sys.stderr)
        return UNRESOLVED
    print(f"surface: {path}", file=stream)
    print(printed, file=stream, end="")
    return PRINTED


# --- the self-test -----------------------------------------------------------------------------


def _gate_outline(text: str) -> Optional[list[tuple[int, int, str, str]]]:
    """The single-source gate's own outline of `text`, or None where the gate is not here.

    ⚠️ Imported by name rather than loaded from a path, so the strict typing gate reads the
    outline's own signature: a module loaded by path is untyped, and every call into it an `Any`.
    """
    if not os.path.isfile(GATE):
        return None
    tools = os.path.dirname(GATE)
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import check_single_source  # noqa: PLC0415 -- present only where the plugin is shipped from
    return list(check_single_source.outline(text))


def disagreements(gate_marks: list[tuple[int, int, str, str]], ours: list[Heading]) -> list[str]:
    """Every heading where the gate's outline and this reader's differ."""
    theirs = gate_marks
    mine = [(h.at, h.level, h.title, h.anchor) for h in ours]
    out = [f"line {a[0] + 1}: the gate reads {a!r}, the reader {b!r}"
           for a, b in zip(theirs, mine) if a != b]
    if len(theirs) != len(mine):
        out.append(f"the gate reads {len(theirs)} headings, the reader {len(mine)}")
    return out


def cited_anchors(skills: Path) -> list[str]:
    """Every distinct anchor a role carrier cites the surface at, from the tree now.

    ⛔ A role's references are its procedure as much as its skill file (`config.role_text`), so
    an anchor cited only from a reference is one a role follows and is collected with the rest.
    """
    pattern = re.compile(re.escape(SURFACE_NAME) + r"#([^)\s`]+)")
    found: set[str] = set()
    for skill in sorted(skills.glob(f"*/{config.SKILL_FILE}")):
        for match in pattern.finditer(config.role_text(str(skill.parent))):
            name: str = match.group(1)
            found.add(name)
    return sorted(found)


def _gate_unit(gate_marks: list[tuple[int, int, str, str]], total: int, name: str
               ) -> Optional[tuple[int, int, list[int]]]:
    """(first line, end, first lines of the units printed as a list) per the gate's outline.

    ⚠️ The level summarised is the item's own statement -- a `##` lists, a `###` prints whole --
    written here as a literal and not read from `SUMMARISED`: an expectation reading the reader's
    constant agrees with any value of it, measured as a plant raising it staying green.
    """
    for i, (at, level, _title, slug) in enumerate(gate_marks):
        if slug != name:
            continue
        end = next((m[0] for m in gate_marks[i + 1:] if m[1] <= level), total)
        inside = [m for m in gate_marks[i + 1:] if m[0] < end]
        if level > 2 or not inside:
            return at, end, []
        # A heading is directly under the section where nothing inside before it is shallower.
        listed: list[int] = []
        shallowest = inside[0][1]
        for mark in inside:
            if mark[1] <= shallowest:
                listed.append(mark[0])
                shallowest = mark[1]
        return at, end, listed
    return None


def _captured(root: str, given: Optional[str]) -> tuple[int, str, str]:
    """(exit, stdout, stderr) of one run."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(err):
        code = run(root, given, out)
    return code, out.getvalue(), err.getvalue()


def self_test() -> int:
    """Assert each acceptance reading on the real surface, and that each reddens when planted."""
    failures: list[str] = []
    passed = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal passed
        if ok:
            passed += 1
        else:
            failures.append(f"{name}: {detail}")

    root = config.REPO_ROOT
    path, text = read_surface(root)
    lines = text.splitlines()
    raw = text.splitlines(keepends=True)
    read = _gate_outline(text)
    check("the gate is here to be agreed with", read is not None, f"no {GATE}")
    gate_marks = read or []
    check("the gate's outline is read", bool(gate_marks), "the gate printed no outline")

    # The reader and the gate agree on every heading of the surface, anchors included.
    parted = disagreements(gate_marks, outline(text))
    check("the reader and the gate agree on every anchor", not parted, "; ".join(parted[:5]))

    # ... and the agreement reddens where the slug rules part: whitespace collapsed rather than
    # replaced per space, the one way the gate records the host's rule being got wrong.
    def collapsed(heading: str) -> str:
        bare = re.sub(r"[^\w\s-]", "", heading.strip().lower().replace("`", ""))
        return re.sub(r"\s+", "-", bare)
    planted = disagreements(gate_marks, outline(text, collapsed))
    check("a parted slug rule reddens the agreement", bool(planted),
          "a reader collapsing whitespace agreed with the gate")

    # Every anchor the skills cite prints exactly the unit the gate's outline bounds.
    cited = cited_anchors(Path(config.PLUGIN_ROOT) / "skills")
    check("the skills cite the surface", bool(cited), "no citation found under skills/")

    # ... the references included: an anchor cited only from a reference is collected, and one
    # cited from neither file is not.
    with tempfile.TemporaryDirectory() as scratch:
        role = Path(scratch, "a-role")
        (role / config.SKILL_REFERENCES).mkdir(parents=True)
        (role / config.SKILL_FILE).write_text(f"[a]({SURFACE_NAME}#in-the-skill)\n",
                                              encoding="utf-8")
        reference = role / config.SKILL_REFERENCES / "moved.md"
        reference.write_text(f"[b](../{SURFACE_NAME}#in-a-reference)\n", encoding="utf-8")
        check("an anchor cited only from a reference is collected",
              cited_anchors(Path(scratch)) == ["in-a-reference", "in-the-skill"],
              repr(cited_anchors(Path(scratch))))
        reference.write_text("nothing cited\n", encoding="utf-8")
        check("and one cited from neither file is not",
              cited_anchors(Path(scratch)) == ["in-the-skill"], repr(cited_anchors(Path(scratch))))
    wrong: list[str] = []
    for name in cited:
        code, out, err = _captured(root, f"../../config/{SURFACE_NAME}#{name}")
        bounds = _gate_unit(gate_marks, len(lines), name)
        if code != PRINTED or bounds is None:
            wrong.append(f"#{name}: exit {code} {err.strip()!r}")
            continue
        at, end, listed = bounds
        body = out.split("\n", 3)[3] if out.count("\n") >= 3 else ""
        head = out.split("\n", 2)[1]
        if not listed:
            expected = "".join(raw[at:end])
            whole = size(raw[at:end])
            if body != expected or f"{whole[0]} lines, {whole[1]} bytes" not in head:
                wrong.append(f"#{name}: printed other than lines {at + 1}-{end}")
            continue
        own = "".join(raw[at:listed[0]])
        if not body.startswith(own + "\nUnder it:\n") or f"{size(raw[at:listed[0]])[0]} lines" \
                not in head:
            wrong.append(f"#{name}: own text printed other than lines {at + 1}-{listed[0]}")
            continue
        rows = body.split("\n\nUnder it:\n", 1)[1].splitlines()
        anchors_listed = [r.split(" ", 2)[1].lstrip("#") for r in rows]
        expect_listed = [m[3] for m in gate_marks if m[0] in listed]
        if anchors_listed != expect_listed:
            wrong.append(f"#{name}: listed {anchors_listed[:3]}…, the gate {expect_listed[:3]}…")
    check(f"every cited anchor ({len(cited)}) prints its unit and its size", not wrong,
          "; ".join(wrong[:5]))

    # A `##` with subsections prints its own text and a sized list, never their bodies.
    sectioned = next((u for u in units(text) if u.heading.level == 2
                      and children(units(text), u)), None)
    if sectioned is None:
        check("a `##` with subsections exists to read", False, "none on the surface")
    else:
        code, out, _err = _captured(root, sectioned.heading.anchor)
        first_child = children(units(text), sectioned)[0]
        child_body = lines[first_child.heading.at + 1:first_child.end]
        leaked = any(line.strip() and line in out.splitlines()[3:]
                     for line in child_body if line.strip() and not line.startswith("#"))
        check("a `##` section lists its subsections with sizes, not their bodies",
              code == PRINTED and f"#{first_child.heading.anchor} -- " in out and not leaked,
              f"#{sectioned.heading.anchor} printed a subsection's body or no listing")

    # An anchor matching no heading is refused by name, a planted misspelling included.
    # A suffix rather than a changed letter, lengthened until no heading answers to it, so the
    # plant is never a real anchor however the cited ones are spelt.
    known = {h.anchor for h in outline(text)}
    misspelt = (cited[0] if cited else "no-such-heading") + "-misspelt"
    while misspelt in known:
        misspelt += "-x"
    code, out, err = _captured(root, f"{SURFACE_NAME}#{misspelt}")
    check("a misspelt anchor exits non-zero naming it",
          code == UNRESOLVED and f"#{misspelt}" in err and not out, f"exit {code}, {err!r}")
    code, out, err = _captured(root, f"other.md#{cited[0] if cited else 'x'}")
    check("a path that is not the surface is refused by name",
          code == UNRESOLVED and "other.md" in err and not out, f"exit {code}, {err!r}")

    # The index: every `##` and `###`, in surface order, with anchor, lines and bytes.
    code, out, _err = _captured(root, None)
    rows = out.splitlines()[1:]
    expect = [m[3] for m in gate_marks if m[1] in (2, 3)]
    got = [r.split(" ", 2)[1].lstrip("#") for r in rows if r.startswith("#")]
    shaped = all(re.fullmatch(r"#{2,3} #\S+ -- \d+ lines, \d+ bytes", r) for r in rows)
    check("the index prints every `##` and `###` in order with its sizes",
          code == PRINTED and got == expect and shaped, f"{len(got)} rows, {len(expect)} headings")

    # A `####` before a section's first `###` is listed as a unit of its own, never printed as the
    # section's own text.
    deep = "# T\n\n## A\n\nown\n\n#### Deep\n\ndeep body\n\n### B\n\nb body\n"
    printed, _why = unit_text(deep, "a")
    check("a deeper heading before the first subsection is listed, not printed",
          printed is not None and "deep body" not in printed and "#deep -- " in printed
          and "#b -- " in printed, f"{printed!r}")

    # A unit's size is the bytes the file holds: a separator other than a newline counted as what
    # it is, and a last line with no newline counted without one.
    odd = "## A\n\nx\u2028y\nlast"
    printed, _why = unit_text(odd, "a")
    expected = f"{len(odd.splitlines())} lines, {len(odd.encode('utf-8'))} bytes"
    check("a unit's size and text are the file's own bytes",
          printed is not None and expected in printed and printed.endswith(odd + "\n"),
          f"wanted {expected!r} and the text whole in {printed!r}")

    # The copy read is the one `surface_for` resolves: a skills root carrying its own surface.
    with tempfile.TemporaryDirectory() as scratch:
        own_copy = Path(scratch) / config.PLUGIN_IN_REPO / "config" / SURFACE_NAME
        own_copy.parent.mkdir(parents=True)
        own_copy.write_text("# Planted\n\n## 1. Only here\n\nplanted text\n", encoding="utf-8")
        code, out, _err = _captured(scratch, "1-only-here")
        check("a skills root's own copy is the one read",
              code == PRINTED and "planted text" in out and str(own_copy) in out,
              f"exit {code}, {out!r}")
        code, _out, _err = _captured(scratch, cited[0] if cited else "x")
        check("the installed copy is not read in its place", code == UNRESOLVED, f"exit {code}")

    for failure in failures:
        print(f"FAIL {failure}")
    print(f"surface.py self-test: {passed} passed, {len(failures)} failed, over {path}")
    return 1 if failures else 0


class _Arguments(argparse.Namespace):
    """What the parser hands back."""

    anchor: Optional[str]
    root: str
    self_test: bool


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("anchor", nargs="?", default=None,
                        help="the anchor a citation names; absent, the index is printed")
    parser.add_argument("--root", default=".",
                        help="the skills root, whose own copy of the surface is read where it "
                        "carries one")
    parser.add_argument("--self-test", action="store_true",
                        help="hold the reader to the gate and to every cited anchor")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    return run(args.root, args.anchor)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
