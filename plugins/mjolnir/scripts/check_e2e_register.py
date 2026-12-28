#!/usr/bin/env python3
"""Hold a project's end-to-end register to its suite, and its change to both.

The rule is `plugins/mjolnir/config/schema.md § 15`, which states it and carries
the measurement behind it. Neither is restated here. ⛔ The two comparisons are:

  the register against the suite -- a case with no row is coverage nobody
  recorded, and a row naming no case that is there is a record of coverage that
  is gone, both directions held because neither shows from the output of the
  other;

  the change against both -- a change touching a judged tree carries a new
  case, a new row, or a written exemption, and one carrying none of the three
  fails naming which is missing. ⛔ Its rule, which is the whole idea: an
  uncovered change is allowed; an uncovered change nobody wrote down is not.

⛔ Every value is **read from the configuration**: the suite root, the glob a
case matches, the register and the heading its table sits under, the heading the
written-down gaps sit under, the trees a change is judged over, and the column
naming the trees a row covers where one is stated. Nothing of
any project is written in this file, and a project that carries no
`e2e_register` has no subject here -- which is reported as *no subject* rather
than as a verdict, because a check that holds nothing reports green.

⚠️ It needs no stack, no credential, no indexed material and no spend. That is
why it can run as a host check where the suite it describes cannot, and it is
the whole of what this file claims: **it never runs a case and never asks
whether one passes.**

What is deliberately not held is stated once, with the rule, in
docs/single-source-of-truth/21-the-end-to-end-register-against-the-suite.md#the-end-to-end-register-against-the-suite-and-the-change-against-both.

Usage:
    check_e2e_register.py                 hold the register and this change
    check_e2e_register.py --reaches [--base <branch>]
                                          print the scenarios this change reaches
                                          through the rows' covered trees, and
                                          every touched file reaching none
    check_e2e_register.py --self-test     assert each check reddens on each
                                          planted violation and stays green on
                                          each planted exemption, then stop
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import re
import subprocess
import sys
from datetime import date
from typing import Callable, Dict, List, Optional, Union

# The shape of a facet as a rendered literal carries it, which is the shape the
# configuration reader's own `Value` and `Block` name. ⛔ Restated here rather
# than imported, because this half is the one a host runs in a checkout holding
# nothing of the toolkit: an import of the reader would be a gate that fails to
# start. The same union, so the reader's block is this half's facet.
FacetValue = Union[None, bool, int, float, str, date, List["FacetValue"], Dict[str, "FacetValue"]]
Facet = Dict[str, FacetValue]

# The facet this copy holds a change to. ⛔ `None` in the toolkit's own copy and
# rendered by the install step, which is what lets a host run this file in a
# checkout holding neither the toolkit nor the configuration.
STATED: Optional[Facet] = None

# Where the base comes from when the run states none: the claim carrier's
# derivation, set below the sentinel here and written in by `render`.
DERIVE_BASE: Optional[Callable[[str], str]] = None

FACET = "e2e_register"

# A markdown heading, and a table row. ⚠️ A row whose cells are all dashes and
# colons is the separator the format requires rather than a record of anything.
HEADING = re.compile(r"^(?P<hashes>#{1,6})\s+(?P<title>.*?)\s*$")
SEPARATOR = re.compile(r"^\|[\s:|-]*\|?$")

# How a row names its case: a code span, or a link target. ⛔ Lexical, and the
# narrowness is the point -- a bare word read as a path turns every *Yes* in a
# cell into a file that is missing, so the contract § 15 states is that the row
# names its case the way a register already writes one. The run prints this
# limit in its own output rather than leaving a green to imply more.
CODE_SPAN = re.compile(r"`([^`\n]+)`")
LINK_TARGET = re.compile(r"\]\(([^)\s#]+)")

# How a row names one scenario rather than a whole case: a runner's node id, the
# case's path and the scenario's name joined by `::` (`path::name`, or
# `path::Class::name`). A parametrised id's `[…]` suffix names an instance of a
# scenario the source states once, so it is dropped before the comparison.
NODE_SEPARATOR = "::"
PARAMETERS = re.compile(r"\[.*\]$")


class Unreadable(RuntimeError):
    """Something this check needs could not be established.

    ⛔ Never a pass. A base it cannot find and a register it cannot open each
    leave both comparisons holding nothing, which is the one state a check may
    not report as green.
    """


# --- the subject -----------------------------------------------------------


def git(root: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", root, *args], capture_output=True, text=True, check=False
    )


def integration(root: str) -> str:
    """The branch this change is against.

    ⛔ The change's own base first, where the run states it: a host sending a
    pull-request event names the base branch in the environment, free and with
    no credential, so a change stacked on a sibling is held to its own base
    rather than to the default one. Where nothing states it, the claim carrier
    answers -- the one derivation of which branch that is, this surface carrying
    no key for it.
    """
    stated = os.environ.get("GITHUB_BASE_REF")
    if stated:
        return stated[len("refs/heads/"):] if stated.startswith("refs/heads/") else stated
    if DERIVE_BASE is None:
        raise Unreadable(
            "this run states no base branch and this copy carries no derivation of one. "
            "Run the install step again, which writes one into the copy."
        )
    try:
        return DERIVE_BASE(root)
    except Exception as exc:  # the carrier names what it could not derive
        raise Unreadable(f"the integration branch could not be derived: {exc}") from exc


def merge_base(root: str, branch: str) -> str:
    """The merge base with that branch, or a refusal naming what it could not read."""
    head = git(root, "rev-parse", "HEAD").stdout.strip()
    for ref in (f"origin/{branch}", branch):
        if git(root, "rev-parse", "--verify", "--quiet", ref).returncode != 0:
            continue
        found = git(root, "merge-base", ref, "HEAD")
        base = found.stdout.strip()
        if found.returncode != 0 or not base:
            continue
        # ⛔ A base that **is** the head establishes no change at all, and the
        # change arm would then report green having read nothing. The reachable
        # way in is a checkout with no remote, where the carrier's last fallback
        # is this branch's own name.
        if base == head:
            raise Unreadable(
                f"the merge base with `{branch}` is this change's own head, so this change "
                "touches nothing and the rule would hold nothing. Name the base branch, or "
                "fetch one this branch actually diverges from."
            )
        return base
    raise Unreadable(
        f"no merge base against `{branch}` could be found, so what this change touches "
        "cannot be established. In a run, fetch the base branch with depth 0; by hand, "
        "fetch the remote."
    )


def under(path: str, root: str) -> bool:
    """Whether `path` is `root` itself or sits inside it."""
    root = root.strip().strip("/")
    return bool(root) and (path == root or path.startswith(f"{root}/"))


def matches(path: str, suite: str, glob: str) -> bool:
    """Whether a path is a case: inside the suite, and matching the glob under it.

    ⚠️ The glob is matched against the path **relative to the suite root**, with
    the shell's own wildcards -- where `*` crosses a directory separator, so
    `*.case` reaches a case in a subdirectory and the default `*` is every file
    the suite holds.
    """
    if not under(path, suite):
        return False
    relative = path[len(suite.strip().strip("/")) + 1:]
    return fnmatch.fnmatch(relative, glob)


class Subject:
    """The file lists, the register at both ends of the change, and what it touched.

    In memory, so the plants below mutate a copy rather than a checkout: a
    self-test that wrote into the tree it ran in would leave the break behind on
    the first failure.
    """

    def __init__(
        self,
        facet: Facet,
        cases_before: set[str],
        cases_now: set[str],
        register_before: str | None,
        register_now: str | None,
        touched: set[str],
        suite_tracked: bool,
        root: Optional[str] = None,
        texts: Optional[Dict[str, Optional[str]]] = None,
        tracked: Optional[set[str]] = None,
    ):
        self.facet = facet
        self.cases_before = cases_before
        self.cases_now = cases_now
        self.register_before = register_before
        self.register_now = register_now
        self.touched = touched
        self.suite_tracked = suite_tracked
        # Where a case's source is read from, and what was already read. ⚠️ Read
        # only for a case a node-id row names, so a register of file rows reads
        # no case's text at all, as before.
        self.root = root
        self.texts: Dict[str, Optional[str]] = dict(texts or {})
        # Every tracked file now, which a covered tree is held against. `None`
        # where nothing read it, and then no covered tree is held.
        self.tracked = tracked

    def copy(self) -> "Subject":
        return Subject(
            dict(self.facet),
            set(self.cases_before),
            set(self.cases_now),
            self.register_before,
            self.register_now,
            set(self.touched),
            self.suite_tracked,
            self.root,
            dict(self.texts),
            None if self.tracked is None else set(self.tracked),
        )

    def source(self, case: str) -> Optional[str]:
        """The case's text, or None where it could not be read as text."""
        if case not in self.texts:
            text: Optional[str] = None
            if self.root is not None:
                try:
                    with open(os.path.join(self.root, case), encoding="utf-8") as handle:
                        text = handle.read()
                except (OSError, UnicodeDecodeError):
                    text = None
            self.texts[case] = text
        return self.texts[case]

    def scenarios(self, case: str) -> Optional[set[str]]:
        """The scenarios the case's source states, or None where it states none readably."""
        text = self.source(case)
        return None if text is None else scenarios_in(text)

    # -- what the configuration named ------------------------------------

    @property
    def suite(self) -> str:
        return str(self.facet["suite"]).strip().strip("/")

    @property
    def glob(self) -> str:
        return str(self.facet.get("cases") or "*")

    @property
    def register(self) -> str:
        return str(self.facet["register"])

    @property
    def heading(self) -> str:
        return str(self.facet["heading"])

    @property
    def exemptions(self) -> str:
        return str(self.facet["exemptions"])

    @property
    def judged(self) -> list[str]:
        trees = self.facet["judged"]
        return [str(tree) for tree in (trees if isinstance(trees, list) else [])]

    @property
    def covers(self) -> Optional[str]:
        """The header of the column naming the trees a row's scenario covers, where stated."""
        stated = self.facet.get("covers")
        return str(stated) if isinstance(stated, str) and stated.strip() else None

    # -- what the change touched -----------------------------------------

    def touched_judged(self) -> list[str]:
        return sorted(p for p in self.touched if any(under(p, t) for t in self.judged))

    def touched_unjudged(self) -> list[str]:
        return sorted(p for p in self.touched if not any(under(p, t) for t in self.judged))


def tracked_at(root: str, commit: str) -> set[str]:
    out = git(root, "ls-tree", "-r", "-z", "--name-only", commit)
    if out.returncode != 0:
        raise Unreadable(f"the file list at `{commit[:12]}` could not be read: {out.stderr.strip()}")
    return {path for path in out.stdout.split("\0") if path}


def tracked_now(root: str) -> set[str]:
    out = git(root, "ls-files", "-z")
    if out.returncode != 0:
        raise Unreadable(f"the tracked file list could not be read: {out.stderr.strip()}")
    return {path for path in out.stdout.split("\0") if path}


def text_at(root: str, commit: str, path: str) -> str | None:
    """The file's text at that commit, or None where it was not there."""
    out = git(root, "show", f"{commit}:{path}")
    return out.stdout if out.returncode == 0 else None


def read_subject(root: str, facet: Facet, base: str | None = None,
                 at: str | None = None) -> Subject:
    """Everything the two comparisons read, from git and the working tree.

    ⚠️ `base` is a parameter so the suite below can exercise this derivation
    against a repository it built itself: the plants are in memory and prove
    nothing about the plumbing, which is where a convincing false green lives.
    """
    base = base or merge_base(root, integration(root))
    suite = str(facet["suite"]).strip().strip("/")
    glob = str(facet.get("cases") or "*")

    at_base = tracked_at(root, base)
    now = tracked_now(root) if at is None else tracked_at(root, at)

    diff = git(root, "-c", "core.quotePath=false", "diff", "--name-only",
               "--diff-filter=ACMRD", base, *([] if at is None else [at]))
    if diff.returncode != 0:
        raise Unreadable(f"the diff against `{base[:12]}` could not be read: {diff.stderr.strip()}")

    register = str(facet["register"])
    register_now: str | None
    try:
        if at is None:
            with open(os.path.join(root, register), encoding="utf-8") as handle:
                register_now = handle.read()
        else:
            register_now = text_at(root, at, register)
    except FileNotFoundError:
        register_now = None
    except (OSError, UnicodeDecodeError) as exc:
        raise Unreadable(f"the register `{register}` could not be read: {exc}") from exc

    return Subject(
        facet=facet,
        cases_before={p for p in at_base if matches(p, suite, glob)},
        cases_now={p for p in now if matches(p, suite, glob)},
        register_before=text_at(root, base, register),
        register_now=register_now,
        touched={line for line in diff.stdout.splitlines() if line},
        suite_tracked=any(under(p, suite) for p in now),
        root=root,
        tracked=now,
    )


# --- reading the register ---------------------------------------------------


def section(text: str, title: str) -> list[str] | None:
    """The lines under that heading, or None where the document carries no such heading.

    The extent runs to the next heading of the same level or higher, which is
    the document's own structure rather than a depth written down here.
    """
    wanted = " ".join(title.replace("`", "").split()).casefold()
    lines = text.splitlines()
    start, level = None, 0
    for index, line in enumerate(lines):
        found = HEADING.match(line)
        if not found:
            continue
        titled: str = found.group("title")
        hashes: str = found.group("hashes")
        here = " ".join(titled.replace("`", "").split()).casefold()
        if start is None:
            if here == wanted:
                start, level = index + 1, len(hashes)
            continue
        if len(hashes) <= level:
            return lines[start:index]
    return None if start is None else lines[start:]


def rows(lines: list[str]) -> list[str]:
    """The register's own rows: every table row under the heading, less the header.

    ⚠️ The first row is the table's header by the format's own rule, and a row
    of dashes is its separator. Everything else under that heading is a record
    of coverage, including the header of a second table written there -- which
    reddens as a row naming no case rather than being guessed at.
    """
    return table(lines)[1]


def table(lines: list[str]) -> tuple[list[str], list[str]]:
    """The table's header cells, and its rows less the header."""
    found = [l.strip() for l in lines if l.strip().startswith("|") and not SEPARATOR.match(l.strip())]
    return (cells(found[0]) if found else []), found[1:]


def cells(row: str) -> list[str]:
    """A table row's cells. ⚠️ A `|` inside a code span is the span's, not a cell boundary."""
    out: list[str] = []
    current: list[str] = []
    in_code = False
    for char in row.strip():
        if char == "`":
            in_code = not in_code
        if char == "|" and not in_code:
            out.append("".join(current))
            current = []
            continue
        current.append(char)
    out.append("".join(current))
    if out and not out[0].strip():
        out = out[1:]
    if out and not out[-1].strip():
        out = out[:-1]
    return out


def normalised(text: str) -> str:
    return " ".join(text.replace("`", "").split()).casefold()


def column(header: list[str], title: Optional[str]) -> Optional[int]:
    """Where the header carries that title, or None."""
    if title is None:
        return None
    wanted = normalised(title)
    for index, cell in enumerate(header):
        if normalised(cell) == wanted:
            return index
    return None


def case_names(row: str, covers_at: Optional[int]) -> list[str]:
    """What a row names as its case or scenario: every name outside the covered-trees cell.

    Where no covered-trees column is read, that is every name in the row, which
    is the reading a register of file rows has always had.
    """
    if covers_at is None:
        return named_in(row)
    return [
        name
        for index, cell in enumerate(cells(row))
        if index != covers_at
        for name in named_in(cell)
    ]


def covered_trees(row: str, covers_at: Optional[int]) -> list[str]:
    """The trees a row's covered-trees cell names, in the same two forms a case is named in."""
    if covers_at is None:
        return []
    found = cells(row)
    if covers_at >= len(found):
        return []
    return [tree.strip().strip("/") for tree in named_in(found[covers_at]) if tree.strip().strip("/")]


def node_id(named: str) -> tuple[str, Optional[str]]:
    """A name split into the case it is in and the scenario it names, None for a whole case."""
    if NODE_SEPARATOR not in named:
        return named, None
    path, scenario = named.split(NODE_SEPARATOR, 1)
    parts = scenario.split(NODE_SEPARATOR)
    parts[-1] = PARAMETERS.sub("", parts[-1])
    return path, NODE_SEPARATOR.join(parts)


def scenarios_in(text: str) -> Optional[set[str]]:
    """The scenarios a case's source states, by the runner's default collection rule.

    ⛔ Read from the source and never from the runner's own collection: a
    collection imports the suite, and an end-to-end suite's imports are where
    the stack, the credential and the spend live. The rule read is pytest's
    default -- a `test`-prefixed function the module binds, and a `test`-prefixed
    method a `Test`-prefixed class defines or inherits, where neither it nor a
    base defines `__init__`, nested classes joined by `::`. A definition under a
    module-level `if`, `try` or `with` is read, both branches, and a
    `test`-prefixed name a `from … import` binds is a scenario.

    None where the text is not Python a parser reads, and where a scenario the
    module states is out of this file's sight: a base class or a `Test` class
    imported from elsewhere. A node-id row naming such a case has nothing it can
    be held against whole, so it is reported unreadable rather than held against
    a list that is short.
    """
    import ast
    try:
        module = ast.parse(text)
    except (SyntaxError, ValueError):
        return None

    class OutOfSight(Exception):
        """A scenario this source states and this file cannot read."""

    def statements(body: list[ast.stmt]) -> list[ast.stmt]:
        """Every statement a body binds names with, through `if`, `try` and `with` blocks."""
        out: list[ast.stmt] = []
        for node in body:
            if isinstance(node, ast.If):
                out += statements(node.body) + statements(node.orelse)
            # ⚠️ `TryStar` exists from 3.11, and a rendered copy runs on whatever
            # interpreter an adopter's runner carries.
            elif isinstance(node, ast.Try) or (
                sys.version_info >= (3, 11) and isinstance(node, ast.TryStar)
            ):
                out += statements(node.body) + statements(node.orelse) + statements(node.finalbody)
                for handler in node.handlers:
                    out += statements(handler.body)
            elif isinstance(node, (ast.With, ast.AsyncWith)):
                out += statements(node.body)
            else:
                out.append(node)
        return out

    top = statements(module.body)
    classes = {node.name: node for node in top if isinstance(node, ast.ClassDef)}

    def defines_init(cls: ast.ClassDef) -> bool:
        return any(
            isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == "__init__"
            for item in statements(cls.body)
        )

    def read_class(cls: ast.ClassDef, seen: frozenset[str]) -> tuple[set[str], bool]:
        """The scenarios a class carries, own and inherited, and whether it has an `__init__`."""
        found: set[str] = set()
        has_init = defines_init(cls)
        for base in cls.bases:
            if isinstance(base, ast.Name) and base.id == "object":
                continue
            if not (isinstance(base, ast.Name) and base.id in classes and base.id not in seen):
                raise OutOfSight
            inherited, base_init = read_class(classes[base.id], seen | {base.id})
            found |= inherited
            has_init = has_init or base_init
        for node in statements(cls.body):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                found.add(node.name)
            elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                nested, nested_init = read_class(node, seen | {node.name})
                if not nested_init:
                    found |= {f"{node.name}{NODE_SEPARATOR}{name}" for name in nested}
        return found, has_init

    found: set[str] = set()
    try:
        for node in top:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                found.add(node.name)
            elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                scenarios, has_init = read_class(node, frozenset({node.name}))
                if not has_init:
                    found |= {f"{node.name}{NODE_SEPARATOR}{name}" for name in scenarios}
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    bound = alias.asname or alias.name
                    if bound.startswith("Test"):
                        raise OutOfSight
                    if bound.startswith("test"):
                        found.add(bound)
    except OutOfSight:
        return None
    return found


def named_in(row: str) -> list[str]:
    """Every path a row names, in the two forms a register writes one."""
    named: list[str] = []
    for pattern in (CODE_SPAN, LINK_TARGET):
        for m in pattern.finditer(row):
            path: str = m.group(1)
            named.append(path.strip())
    return named


def resolved(named: str, suite: str) -> list[str]:
    """The paths a named case could be: repository-relative, or under the suite."""
    cleaned = named.strip().lstrip("./")
    return [cleaned, f"{suite}/{cleaned}"]


def written_down(lines: list[str]) -> set[str]:
    """Each written exemption, as one normalised line.

    A heading inside the section is its own structure rather than an entry, and
    a blank line is nothing. What is left is what somebody wrote down.
    """
    return {
        " ".join(line.split())
        for line in lines
        if line.strip() and not HEADING.match(line)
    }


# --- the checks -------------------------------------------------------------


def check_the_register_and_the_suite_agree(subject: Subject) -> list[str]:
    """Both directions, and each half's absence reported as that half.

    ⛔ The cascade is what this must not do: an absent register makes every case
    rowless and an absent suite makes every row dangling, so a project carrying
    one half would have its whole content reported as broken with the one real
    fact buried in it (§ 15).
    """
    missing: list[str] = []
    if subject.register_now is None:
        missing.append(
            f"the register `{subject.register}` is not in the tree, so what the suite "
            "covers is recorded nowhere. That half is missing — the cases are not held "
            "to anything until it exists."
        )
    if not subject.cases_now:
        where = "holds no tracked file" if not subject.suite_tracked else (
            f"holds no tracked file matching `{subject.glob}`"
        )
        missing.append(
            f"the suite root `{subject.suite}` {where}, so there is no case list to "
            "compare. That half is missing — a register with rows and no suite is held "
            "to nothing."
        )
    if missing:
        return missing

    # ⚠️ Never None here, the absent register having returned above.
    lines = section(subject.register_now or "", subject.heading)
    if lines is None:
        return [
            f"`{subject.register}` carries no heading `{subject.heading}`, so the table "
            "this check reads is not there. The heading is configuration: either write "
            "it in the register, or state the one the register already uses."
        ]

    problems: list[str] = []
    header, body = table(lines)
    covers_at = column(header, subject.covers)
    if subject.covers is not None and covers_at is None:
        problems.append(
            f"{subject.register}: the table under `{subject.heading}` carries no column "
            f"`{subject.covers}`, which `{FACET}.covers` names as the trees a row covers. "
            "Either add the column, or state the header the table already uses."
        )
    # A case listed whole, and the scenarios of a case listed one by one.
    recorded: set[str] = set()
    by_scenario: dict[str, set[str]] = {}
    # A case a node-id row names whose source no parser reads: named, and
    # already reported as unreadable rather than a second time as unnamed.
    unread: set[str] = set()
    for row in body:
        shown = " ".join(row.split())[:70]
        candidates = case_names(row, covers_at)
        if not candidates:
            problems.append(
                f"{subject.register}: a row names no case at all: {shown}. A row names "
                "its case in a code span or a link target (§ 15) — a path written bare is "
                "not read, and a row about nothing is a record nothing can be missing from."
            )
            continue
        hit = False
        for named in candidates:
            path, scenario = node_id(named)
            found = [case for case in resolved(path, subject.suite) if case in subject.cases_now]
            if not found:
                continue
            hit = True
            if scenario is None:
                recorded.update(found)
                continue
            for case in found:
                stated = subject.scenarios(case)
                if stated is None:
                    unread.add(case)
                    problems.append(
                        f"{subject.register}: a row names the scenario `{named}`, and the "
                        f"scenarios of `{case}` cannot be read from its source: {shown}. A "
                        "node-id row is held against the scenarios the source states (§ 15), "
                        "so a case no parser reads, or one whose base class or `Test` class is "
                        "imported from elsewhere, can only be listed whole."
                    )
                elif scenario not in stated:
                    # The case is still named by scenario, so what else it
                    # states is held per scenario below, not as an unnamed case.
                    by_scenario.setdefault(case, set())
                    problems.append(
                        f"{subject.register}: a row names the scenario `{named}`, which "
                        f"`{case}` does not state: {shown}. A row naming a scenario that is "
                        "not there records coverage that is gone."
                    )
                else:
                    by_scenario.setdefault(case, set()).add(scenario)
        if not hit:
            problems.append(
                f"{subject.register}: a row names {', '.join(repr(c) for c in candidates)}, "
                f"which is no case under `{subject.suite}` matching `{subject.glob}`: {shown}. "
                "A row naming a file that is not there records coverage that is gone."
            )
        if subject.tracked is not None:
            for tree in covered_trees(row, covers_at):
                if not any(under(path, tree) for path in subject.tracked):
                    problems.append(
                        f"{subject.register}: a row covers `{tree}`, which holds no tracked "
                        f"file: {shown}. A covered tree that is gone makes every change "
                        "read as reaching no scenario."
                    )
    for case in sorted(subject.cases_now - recorded - set(by_scenario) - unread):
        problems.append(
            f"{case}: is a case and no row of `{subject.register}` under "
            f"`{subject.heading}` names it. Coverage nobody recorded reads as coverage "
            "nobody has."
        )
    # ⛔ A case some row lists by scenario and none lists whole is held per
    # scenario: one listed scenario must not stand for the rest of the file.
    for case in sorted(set(by_scenario) - recorded):
        for scenario in sorted((subject.scenarios(case) or set()) - by_scenario[case]):
            problems.append(
                f"{case}{NODE_SEPARATOR}{scenario}: is a scenario of a case `{subject.register}` "
                "lists by scenario, and no row names it. Coverage nobody recorded reads as "
                "coverage nobody has — name it, or list the case whole."
            )
    return problems


def check_an_uncovered_change_is_written_down(subject: Subject) -> list[str]:
    """A change in a judged tree carries a case, a row, or a written exemption."""
    touched = subject.touched_judged()
    if not touched:
        return []

    new_cases = subject.cases_now - subject.cases_before
    rows_now = set(map(str.strip, rows(section(subject.register_now or "", subject.heading) or [])))
    rows_before = set(
        map(str.strip, rows(section(subject.register_before or "", subject.heading) or []))
    )
    new_rows = rows_now - rows_before
    exempt_now = written_down(section(subject.register_now or "", subject.exemptions) or [])
    exempt_before = written_down(
        section(subject.register_before or "", subject.exemptions) or []
    )
    new_exemptions = exempt_now - exempt_before

    if new_cases or new_rows or new_exemptions:
        return []
    return [
        f"this change touches {len(touched)} file(s) in a judged tree "
        f"({', '.join(touched[:5])}{', …' if len(touched) > 5 else ''}) and carries none "
        f"of the three: no new case under `{subject.suite}` matching `{subject.glob}`, no "
        f"new row under `{subject.heading}` of `{subject.register}`, and nothing new under "
        f"`{subject.exemptions}` there. An uncovered change is allowed; an uncovered change "
        "nobody wrote down is not (§ 15) — add the case, record the row, or write down what "
        "is not covered and why."
    ]


CHECKS = [
    ("the register and the suite agree", check_the_register_and_the_suite_agree),
    ("an uncovered change is written down", check_an_uncovered_change_is_written_down),
]


def run(subject: Subject) -> dict[str, list[str]]:
    return {name: check(subject) for name, check in CHECKS}


# --- what the run reports rather than holds ---------------------------------
#
# ⛔ Neither of these is a verdict, and both are § 15's: what is deliberately
# uncovered is readable in one place rather than inferred from an absence, and a
# tree the configuration does not judge is named rather than silently skipped.


def reported(subject: Subject) -> list[str]:
    out: list[str] = []
    lines = section(subject.register_now or "", subject.exemptions)
    if lines is None:
        out.append(
            f"no `{subject.exemptions}` heading in `{subject.register}` yet, so a change "
            "that cannot be covered has nowhere compliant to say so."
        )
    else:
        written = sorted(written_down(lines))
        before = written_down(section(subject.register_before or "", subject.exemptions) or [])
        if not written:
            out.append(f"`{subject.exemptions}`: nothing is written down as uncovered.")
        for entry in written:
            mark = " (new in this change)" if entry not in before else ""
            out.append(f"deliberately not covered{mark}: {entry[:110]}")

    judged = ", ".join(f"`{t}`" for t in subject.judged)
    out.append(f"judged: {judged} — a change outside these passes unremarked (§ 15).")
    unjudged = subject.touched_unjudged()
    if unjudged:
        shown = ", ".join(unjudged[:8]) + (", …" if len(unjudged) > 8 else "")
        out.append(
            f"touched and not judged: {len(unjudged)} file(s) — {shown}. A reviewer "
            "stands in for the judgement here."
        )
    out.append(
        "a row is read from a code span or a link target, and a case is a **tracked** "
        "file: an untracked case file is not a case, and a path written bare in a row "
        "names nothing."
    )
    body = rows(section(subject.register_now or "", subject.heading) or [])
    if any(NODE_SEPARATOR in name for row in body for name in named_in(row)):
        out.append(
            "a name holding `::` is one scenario, held against the scenarios the case's "
            "source states by pytest's default collection rule, read without running it: "
            "a scenario a project's own collection settings add is not seen, a "
            "parametrised id is held as the function it instantiates, and a case whose "
            "base class or `Test` class is imported from elsewhere is unreadable."
        )
    return out


class Reach:
    """What a change reaches: each scenario with the touched files that reach it, and the rest."""

    def __init__(self, reached: Dict[str, List[str]], unreached: List[str]):
        self.reached = reached
        self.unreached = unreached


def reaches(subject: Subject) -> Optional[Reach]:
    """The scenarios this change reaches, read off the rows' covered trees.

    A touched file reaches a row when it sits in a tree that row covers, or when
    it is the case that row names. ⛔ A touched file no row reaches is listed as
    reaching no scenario and never dropped: it is a file nobody recorded the
    coverage of, which is not the same as a file nothing needs to run for.
    None where the project names no covered-trees column, which is no subject.
    """
    if subject.covers is None:
        return None
    lines = section(subject.register_now or "", subject.heading)
    if lines is None:
        raise Unreadable(f"`{subject.register}` carries no heading `{subject.heading}`.")
    header, body = table(lines)
    covers_at = column(header, subject.covers)
    if covers_at is None:
        raise Unreadable(
            f"the table under `{subject.heading}` carries no column `{subject.covers}`."
        )
    reached: Dict[str, List[str]] = {}
    seen: set[str] = set()
    for row in body:
        targets: list[str] = []
        named_cases: set[str] = set()
        for named in case_names(row, covers_at):
            path, scenario = node_id(named)
            for case in resolved(path, subject.suite):
                if case in subject.cases_now:
                    named_cases.add(case)
                    targets.append(case if scenario is None else f"{case}{NODE_SEPARATOR}{scenario}")
        trees = covered_trees(row, covers_at)
        hits = sorted(
            path for path in subject.touched
            if path in named_cases or any(under(path, tree) for tree in trees)
        )
        # ⚠️ A row naming no case that is there reaches nothing runnable, so the
        # files it covers stay in the unreached list rather than vanishing.
        if not hits or not targets:
            continue
        seen.update(hits)
        for target in targets:
            reached.setdefault(target, [])
            reached[target] = sorted(set(reached[target]) | set(hits))
    return Reach(reached, sorted(subject.touched - seen))


def hold(root: str, facet: Facet) -> int:
    """Read one subject, run both comparisons, print the verdict, return the status.

    ⛔ One function for both callers -- the toolkit's own `main` below the
    sentinel and the vendored copy's `vendored_main` above it -- so the two
    cannot print different verdicts over the same change.
    """
    try:
        subject = read_subject(root, facet)
    except Unreadable as exc:
        print(f"nothing could be held: {exc}", file=sys.stderr)
        return 1

    results = run(subject)
    for name, found in results.items():
        print(f"  {'FAIL' if found else 'ok  '}  {name}")
    print("\nWhat this run reports rather than refuses:")
    for line in reported(subject):
        print(f"  - {line}")

    problems = [problem for found in results.values() for problem in found]
    if problems:
        print(f"\n{len(problems)} problem(s):\n")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        f"\nEvery case under `{subject.suite}` has a row, every row names a case, and this "
        "change carries a case, a row, or a written exemption."
    )
    return 0


def vendored_main(argv: list[str]) -> int:
    """The rendered copy's entry point: the facet rendered in, the checkout read.

    ⛔ **It reads no configuration and imports nothing of the toolkit's**: the
    checkout holds this file, the suite and the register, and the base comes from
    the event, or from the checkout's own git record where no event states one.
    """
    parser = argparse.ArgumentParser(
        description="Hold this repository's end-to-end register and this change to both.",
    )
    # ⛔ Strict: an argument this copy does not take is refused rather than
    # ignored, so a flag meant for the toolkit's copy is never read as a run.
    parser.parse_args(argv)
    if not STATED:
        print(
            "This copy holds no facet, so there is no register to hold. The facet is "
            "the project's own and is rendered in by the install step.",
            file=sys.stderr,
        )
        return 2
    return hold(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), STATED)


# ---- the vendored half ends here ------------------------------------------
#
# ⛔ The line above is the sentinel `render` splits on, and everything below it
# is the toolkit's own entry point, the renderer and the suite. Nothing below
# states a rule about a register or a change: a rule down here would be one the
# host's own run of the rendered copy never executes.

import tempfile  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _git_refs as git_refs  # noqa: E402 -- the one derivation of the integration branch
import config as reader  # noqa: E402 -- the one reader of the surface


def _from_the_claim_carrier(root: str) -> str:
    return git_refs.tree_base(root, "origin")


DERIVE_BASE = _from_the_claim_carrier

RENDER_SENTINEL = "# ---- the vendored half ends here "

# What the rendered copy ends with, in place of everything below the sentinel.
# ⛔ Nothing in it moves between runs, which is the install step's own
# byte-identical property reaching an artifact whose body is generated.
RENDER_TAIL = 'if __name__ == "__main__":\n    sys.exit(vendored_main(sys.argv[1:]))\n'

# The line the facet is rendered over, matched whole.
PLACEHOLDER = "STATED: Optional[Facet] = None"


def render(stated: reader.Value) -> str:
    """This file's vendored half, with one project's facet rendered in.

    ⛔ The half above the sentinel and not the whole file: the suite below plants
    a register and cases of its own, and a whole-file copy would carry them into
    an adopting repository.
    """
    import ast
    import pprint
    with open(os.path.abspath(__file__), encoding="utf-8") as handle:
        source = handle.read()
    head = source.split(RENDER_SENTINEL)[0]
    if head.count(PLACEHOLDER) != 1:
        raise ValueError(
            f"the vendored half states {head.count(PLACEHOLDER)} {PLACEHOLDER!r} lines "
            "where a render needs exactly one to substitute"
        )
    literal = pprint.pformat(stated, width=88, sort_dicts=False)
    # ⛔ Read back before it is written: a value the literal does not reproduce
    # would be a gate holding a facet the project does not state.
    revived: object = ast.literal_eval(literal)
    if revived != stated:
        raise ValueError("the facet does not survive as a Python literal")
    head = git_refs.with_standalone_base(head)
    return head.replace(PLACEHOLDER, f"STATED: Optional[Facet] = {literal}", 1) + RENDER_TAIL


def from_config(configuration: reader.Config) -> reader.Value:
    """The facet as the plain types a rendered copy's literal carries."""
    def plain(value: reader.Value) -> reader.Value:
        if isinstance(value, dict):
            return {str(key): plain(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [plain(item) for item in value]
        return value
    return plain(configuration.get(FACET))


# --- the planted violations -------------------------------------------------
#
# ⛔ One per branch that does real work, against a subject this file builds
# itself. No plant names a project, and no plant writes into the checkout it
# runs in.


def _a_subject() -> Subject:
    """A register and a suite that agree, and a change that is covered.

    The baseline every plant below is measured against. ⚠️ Its own premise is
    asserted before any plant runs: a fixture that was already failing would
    make every red below prove nothing.
    """
    facet: Facet = {
        "carrier": "file",
        "suite": "a-suite",
        "cases": "*.case",
        "register": "a-suite/a-register.md",
        "heading": "Coverage",
        "exemptions": "What is not covered, and why",
        "judged": ["a-judged-tree"],
    }
    register = (
        "# A register\n\n"
        "## Coverage\n\n"
        "| group | case |\n|---|---|\n"
        "| the first group | `a-suite/first.case` |\n"
        "| the second group | `second.case` |\n\n"
        "## What is not covered, and why\n\n"
        "- the third group: it needs a card reader nothing in the run has.\n"
    )
    return Subject(
        facet=facet,
        cases_before={"a-suite/first.case"},
        cases_now={"a-suite/first.case", "a-suite/second.case"},
        register_before=register.replace("| the second group | `second.case` |\n", ""),
        register_now=register,
        touched={"a-judged-tree/thing.src", "a-suite/second.case"},
        suite_tracked=True,
    )


def _without_the_new_case(subject: Subject) -> Subject:
    """A change in a judged tree that records nothing: the rule's own violation."""
    subject.cases_before = set(subject.cases_now)
    subject.register_before = subject.register_now
    subject.touched = {"a-judged-tree/thing.src"}
    return subject


def _a_case_with_no_row(subject: Subject) -> Subject:
    subject.cases_now = set(subject.cases_now) | {"a-suite/unlisted.case"}
    return subject


def _a_row_with_no_case(subject: Subject) -> Subject:
    subject.register_now = (subject.register_now or "").replace(
        "| the second group | `second.case` |",
        "| the second group | `second.case` |\n| a group whose file went | `gone.case` |",
    )
    return subject


def _a_row_naming_nothing(subject: Subject) -> Subject:
    """A row that writes its path bare, which this check does not read as a path."""
    subject.register_now = (subject.register_now or "").replace(
        "| the second group | `second.case` |",
        "| the second group | `second.case` |\n| a third group | second.case |",
    )
    return subject


def _no_register(subject: Subject) -> Subject:
    subject.register_now = None
    return subject


def _no_heading(subject: Subject) -> Subject:
    subject.register_now = (subject.register_now or "").replace("## Coverage", "## Scenarios")
    return subject


def _no_cases(subject: Subject) -> Subject:
    subject.cases_now = set()
    return subject


def _a_suite_holding_other_files(subject: Subject) -> Subject:
    """The other spelling of the missing half: files there, none of them a case."""
    subject.cases_now = set()
    subject.suite_tracked = True
    return subject


_FLOWS = (
    "import pytest\n\n"
    "def test_login():\n    pass\n\n"
    "@pytest.mark.parametrize('who', ['a', 'b'])\n"
    "async def test_reply(who):\n    pass\n\n"
    "def helper():\n    pass\n\n"
    "class TestBilling:\n"
    "    def test_invoice(self):\n        pass\n"
    "    def setup_method(self):\n        pass\n\n"
    "class TestSkipped:\n"
    "    def __init__(self):\n        pass\n"
    "    def test_never_collected(self):\n        pass\n"
)

_FLOW_ROWS = (
    "| the login flow | `flows.case::test_login` |\n"
    "| the reply flow | `a-suite/flows.case::test_reply[a]` |\n"
    "| the billing flow | [the case](flows.case::TestBilling::test_invoice) |\n"
)


def _scenario_rows(subject: Subject) -> Subject:
    """A case of three scenarios listed one row each, beside the file rows."""
    subject.cases_now = set(subject.cases_now) | {"a-suite/flows.case"}
    subject.texts["a-suite/flows.case"] = _FLOWS
    subject.register_now = (subject.register_now or "").replace(
        "| the second group | `second.case` |\n",
        "| the second group | `second.case` |\n" + _FLOW_ROWS,
    )
    return subject


def _a_scenario_removed(subject: Subject) -> Subject:
    subject = _scenario_rows(subject)
    subject.texts["a-suite/flows.case"] = _FLOWS.replace("def test_login():", "def login():")
    return subject


def _a_scenario_unlisted(subject: Subject) -> Subject:
    subject = _scenario_rows(subject)
    subject.texts["a-suite/flows.case"] = _FLOWS + "\ndef test_logout():\n    pass\n"
    return subject


def _a_scenario_in_an_unreadable_case(subject: Subject) -> Subject:
    subject = _scenario_rows(subject)
    subject.texts["a-suite/flows.case"] = "Feature: login\n  Scenario: (not python {\n"
    return subject


def _a_case_listed_whole_beside_its_scenarios(subject: Subject) -> Subject:
    """An unlisted scenario in a case some row also lists whole, which is listed."""
    subject = _a_scenario_unlisted(subject)
    subject.register_now = (subject.register_now or "").replace(
        _FLOW_ROWS, _FLOW_ROWS + "| every flow | `flows.case` |\n"
    )
    return subject


_COVERED_REGISTER = (
    "# A register\n\n"
    "## Coverage\n\n"
    "| group | case | `covers` |\n|---|---|---|\n"
    "| the first group | `a-suite/first.case` | `a-judged-tree` |\n"
    "| the second group | `second.case` | `another-tree/`, `a-judged-tree/thing.src` |\n\n"
    "## What is not covered, and why\n\n"
    "- the third group: it needs a card reader nothing in the run has.\n"
)


def _covered_trees(subject: Subject) -> Subject:
    """The same register with a column naming the trees each row covers."""
    subject.facet["covers"] = "covers"
    subject.register_now = _COVERED_REGISTER
    subject.tracked = set(subject.cases_now) | {
        "a-judged-tree/thing.src", "another-tree/x.src", "a-suite/a-register.md",
    }
    return subject


def _a_covered_tree_that_is_gone(subject: Subject) -> Subject:
    subject = _covered_trees(subject)
    subject.tracked = (subject.tracked or set()) - {"another-tree/x.src"}
    return subject


def _a_covers_column_missing(subject: Subject) -> Subject:
    subject = _covered_trees(subject)
    subject.facet["covers"] = "the trees it reaches"
    return subject


VIOLATIONS = [
    ("the register and the suite agree", "a scenario a node-id row names, removed",
     _a_scenario_removed),
    ("the register and the suite agree", "a scenario of a case listed by scenario, unlisted",
     _a_scenario_unlisted),
    ("the register and the suite agree", "a node-id row in a case no parser reads",
     _a_scenario_in_an_unreadable_case),
    ("the register and the suite agree", "a covered tree holding no tracked file",
     _a_covered_tree_that_is_gone),
    ("the register and the suite agree", "the covered-trees column absent",
     _a_covers_column_missing),
    ("the register and the suite agree", "a case no row names", _a_case_with_no_row),
    ("the register and the suite agree", "a row naming a case that is gone", _a_row_with_no_case),
    ("the register and the suite agree", "a row naming no case at all", _a_row_naming_nothing),
    ("the register and the suite agree", "the register absent", _no_register),
    ("the register and the suite agree", "the register's heading absent", _no_heading),
    ("the register and the suite agree", "a suite with no case in it", _no_cases),
    ("the register and the suite agree", "a suite whose files are none of them cases",
     _a_suite_holding_other_files),
    ("an uncovered change is written down", "a judged change recording none of the three",
     _without_the_new_case),
]


# --- the planted exemptions -------------------------------------------------
#
# The green side of the scope. ⛔ Each of these is a hole somebody wrote on
# purpose, and each was verified by switching its own arm off and watching the
# plant redden -- an exemption nothing can fail is an exemption nobody checked.


def _a_written_exemption(subject: Subject) -> Subject:
    """The escape: a change that records nothing but writes down why."""
    subject = _without_the_new_case(subject)
    subject.register_now = (subject.register_now or "") + (
        "- the judged change in this plant: the behaviour it moves is not reachable "
        "through the interface.\n"
    )
    return subject


def _a_new_row_only(subject: Subject) -> Subject:
    """A change that adds no case and records one: the second of the three."""
    subject = _without_the_new_case(subject)
    subject.cases_now = set(subject.cases_now) | {"a-suite/third.case"}
    subject.cases_before = set(subject.cases_now)
    subject.register_now = (subject.register_now or "").replace(
        "| the second group | `second.case` |",
        "| the second group | `second.case` |\n| the third group | `third.case` |",
    )
    return subject


def _a_change_outside_every_judged_tree(subject: Subject) -> Subject:
    subject = _without_the_new_case(subject)
    subject.touched = {"a-container-tree/an-image-recipe", "a-document.md"}
    return subject


def _a_row_naming_its_case_under_the_suite(subject: Subject) -> Subject:
    """A row naming its case relative to the suite root, a directory down.

    ⚠️ What this exercises is the **resolution**, not the glob: the subject here
    is in memory, so no plant on it reaches the matching that decides what a
    case is. That arm is exercised against the repository the suite builds.
    """
    subject.cases_now = set(subject.cases_now) | {"a-suite/deeper/fourth.case"}
    subject.register_now = (subject.register_now or "").replace(
        "| the second group | `second.case` |",
        "| the second group | `second.case` |\n| the fourth group | `deeper/fourth.case` |",
    )
    return subject


def _a_row_naming_its_case_as_a_link(subject: Subject) -> Subject:
    subject.cases_now = set(subject.cases_now) | {"a-suite/fifth.case"}
    subject.register_now = (subject.register_now or "").replace(
        "| the second group | `second.case` |",
        "| the second group | `second.case` |\n| the fifth group | [the case](fifth.case) |",
    )
    return subject


def _a_second_heading_after_the_table(subject: Subject) -> Subject:
    """The section ends at the next heading, so a later table is not read as rows."""
    subject.register_now = (subject.register_now or "") + (
        "\n## Something else\n\n| a | b |\n|---|---|\n| not a row of the register | x |\n"
    )
    return subject


EXEMPTIONS = [
    ("a judged change that writes down why it is uncovered", _a_written_exemption),
    ("a judged change that records a row rather than adding a case", _a_new_row_only),
    ("a change outside every judged tree", _a_change_outside_every_judged_tree),
    ("a row naming its case relative to the suite root, a directory down",
     _a_row_naming_its_case_under_the_suite),
    ("a row naming its case as a link target", _a_row_naming_its_case_as_a_link),
    ("a table under a later heading of the same document", _a_second_heading_after_the_table),
    ("file rows and node-id rows mixed, every scenario listed — plain, parametrised, "
     "in a class, as a link", _scenario_rows),
    ("a case listed whole beside node-id rows of it, a scenario unlisted",
     _a_case_listed_whole_beside_its_scenarios),
    ("a column naming the trees each row covers, every tree there", _covered_trees),
]


# --- the suite --------------------------------------------------------------


def _a_repository(where: str) -> tuple[str, str]:
    """A repository with a base commit and a change on top. Returns (root, base).

    ⚠️ The plants above are in memory and prove nothing about the plumbing: the
    base, the two file lists and the diff are where a convincing false green
    lives, so one arm reads a repository this function builds.
    """
    root = os.path.join(where, "tree")
    os.makedirs(os.path.join(root, "a-suite"))
    os.makedirs(os.path.join(root, "a-judged-tree"))
    git(root, "init", "--quiet")
    # ⛔ An identity that is not address-shaped, which is this repository's own
    # gate rather than taste: the sweep forbidding a person or an account to be
    # named reads every tracked file and not only the carrier roots, so the
    # conventional placeholder address a fixture would use is a red here — and
    # so is writing one into the comment that explains why. Git commits under
    # any string.
    git(root, "config", "user.email", "the-suite")
    git(root, "config", "user.name", "the-suite")

    def write(relative: str, text: str) -> None:
        full = os.path.join(root, relative)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)

    write("a-suite/first.case", "def test_first():\n    pass\n")
    # A case a directory down, and a file in the suite that is not a case: the
    # glob is what tells them apart, and it is reached only from here.
    write("a-suite/deeper/second.case", "the second case\n")
    write("a-suite/a-fixture.json", "{}\n")
    write(
        "a-suite/a-register.md",
        "# A register\n\n## Coverage\n\n| group | case |\n|---|---|\n"
        "| the first group | `a-suite/first.case` |\n"
        "| the second group | `deeper/second.case` |\n\n"
        "## What is not covered, and why\n\n- nothing yet.\n",
    )
    write("a-judged-tree/thing.src", "the behaviour\n")
    git(root, "add", "-A")
    git(root, "commit", "--quiet", "-m", "the base")
    base = git(root, "rev-parse", "HEAD").stdout.strip()
    git(root, "branch", "a-base-branch")

    write("a-judged-tree/thing.src", "the behaviour, moved\n")
    git(root, "add", "-A")
    git(root, "commit", "--quiet", "-m", "the change")
    return root, base


def _hold_a_rendered_copy(check: Callable[[str, bool, str], None]) -> None:
    with tempfile.TemporaryDirectory() as where:
        root, base = _a_repository(where)
        published = os.path.join(where, "published.git")
        git(where, "init", "--quiet", "--bare", "-b", "main", published)
        git(root, "remote", "add", "origin", published)
        git(root, "push", "--quiet", "origin", f"{base}:refs/heads/main")
        git(root, "remote", "set-head", "origin", "main")
        rendered = render({**_a_subject().facet})
        copy = os.path.join(root, "a-tool-directory", "the-check.py")
        os.makedirs(os.path.dirname(copy))

        def ran(text: str, stated: Optional[str] = None) -> subprocess.CompletedProcess[str]:
            with open(copy, "w", encoding="utf-8") as handle:
                handle.write(text)
            told = {name: value for name, value in os.environ.items() if name != "GITHUB_BASE_REF"}
            if stated is not None:
                told["GITHUB_BASE_REF"] = stated
            return subprocess.run([sys.executable, "-I", copy], cwd=where, env=told,
                                  capture_output=True, text=True, check=False)

        unwritten = ran(rendered)
        check(
            "a rendered copy told no base finds it, and is red on a change nobody wrote down",
            unwritten.returncode == 1 and "a-judged-tree/thing.src" in unwritten.stdout,
            unwritten.stdout + unwritten.stderr,
        )
        planted = ran(rendered.replace("= _derived_base", "= None"))
        check(
            "with its derivation taken out the same copy fails for the base alone",
            planted.returncode == 1 and "states no base branch" in planted.stderr,
            planted.stdout + planted.stderr,
        )
        git(root, "checkout", "--quiet", "-b", "another-base", base)
        the_register = os.path.join(root, "a-suite", "a-register.md")
        with open(the_register, encoding="utf-8") as handle:
            text = handle.read()
        with open(the_register, "w", encoding="utf-8") as handle:
            handle.write(text.replace("- nothing yet.", "- `a-judged-tree/thing.src`: moved, "
                                      "and nothing drives it end to end."))
        git(root, "commit", "--quiet", "-am", "a row on the other base")
        git(root, "push", "--quiet", "origin", "another-base")
        git(root, "checkout", "--quiet", "-b", "a-change")
        with open(os.path.join(root, "a-judged-tree", "thing.src"), "w", encoding="utf-8") as handle:
            handle.write("the behaviour, moved again\n")
        git(root, "commit", "--quiet", "-am", "a change on the other base")
        written = ran(rendered)
        check(
            "told no base, it is green where the change against the default is written down",
            written.returncode == 0,
            written.stdout + written.stderr,
        )
        against = ran(rendered, "another-base")
        check(
            "told a base other than the default, it compares with that one",
            against.returncode == 1 and "a-judged-tree/thing.src" in against.stdout,
            against.stdout + against.stderr,
        )
        git_refs.record_base(root, "a-change", "another-base")
        recorded = ran(rendered)
        check(
            "told none on a branch whose claim recorded its base, it compares with that one",
            recorded.returncode == 1 and "a-judged-tree/thing.src" in recorded.stdout,
            recorded.stdout + recorded.stderr,
        )


def self_test() -> int:
    subject = _a_subject()
    by_name = dict(CHECKS)
    failures = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal failures
        if condition:
            print(f"  ok                     {label}")
        else:
            failures += 1
            print(f"  FAIL                   {label}{': ' + detail if detail else ''}")

    # ⛔ The fixture's own premise first. A plant measured against a baseline
    # that is already red proves nothing, and a fixture whose change touches no
    # judged tree would make every exemption below pass vacuously.
    baseline = {name: set(found) for name, found in run(subject).items()}
    check("the fixture starts green", not any(baseline.values()), f"{baseline}")
    check("the fixture's change touches a judged tree", bool(subject.touched_judged()))
    check(
        "the fixture's register names every case it has",
        bool(subject.cases_now) and subject.register_now is not None,
    )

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

    # What the source states, by the default collection rule, in both directions:
    # a helper, a setup method and a class with `__init__` are not scenarios.
    check(
        "the scenarios a source states are read without running it",
        scenarios_in(_FLOWS) == {"test_login", "test_reply", "TestBilling::test_invoice"},
        f"read {sorted(scenarios_in(_FLOWS) or [])}",
    )
    check("a source no parser reads states no scenarios", scenarios_in("not python {") is None)
    inherited = scenarios_in(
        "class Base:\n    def test_a(self):\n        pass\n\n"
        "class TestB(Base):\n    def test_b(self):\n        pass\n\n"
        "class WithInit:\n    def __init__(self):\n        pass\n\n"
        "class TestC(WithInit):\n    def test_c(self):\n        pass\n"
    )
    check(
        "a method a Test class inherits from a class the module defines is a scenario, and a "
        "class inheriting an `__init__` is not collected",
        inherited == {"TestB::test_a", "TestB::test_b"},
        f"read {sorted(inherited or [])}",
    )
    guarded = scenarios_in(
        "import sys\nfrom helpers import test_shared, helper\n"
        "if sys.platform:\n    def test_x():\n        pass\nelse:\n    def test_y():\n        pass\n"
        "try:\n    def test_z():\n        pass\nexcept ImportError:\n    pass\n"
    )
    check(
        "a definition under a module-level `if` or `try`, and an imported test, are scenarios",
        guarded == {"test_shared", "test_x", "test_y", "test_z"},
        f"read {sorted(guarded or [])}",
    )
    check(
        "a base class or a Test class imported from elsewhere leaves the scenarios out of sight",
        scenarios_in("from base import Base\nclass TestB(Base):\n    pass\n") is None
        and scenarios_in("from other import TestShared\n") is None,
    )
    check(
        "a node id splits into its case and its scenario, the parameters dropped",
        node_id("a/b.py::TestX::test_y[1-2]") == ("a/b.py", "TestX::test_y")
        and node_id("a/b.py") == ("a/b.py", None),
    )

    # A case whose every node-id row names a scenario that is gone is still named
    # by scenario: no message calls it unnamed, and what it does state is held one
    # scenario at a time.
    all_gone = _scenario_rows(subject.copy())
    all_gone.texts["a-suite/flows.case"] = "def test_other():\n    pass\n"
    gone_problems = check_the_register_and_the_suite_agree(all_gone)
    check(
        "a case named only by scenarios that are gone is never reported as unnamed",
        not any(p.startswith("a-suite/flows.case: is a case") for p in gone_problems)
        and any(p.startswith("a-suite/flows.case::test_other:") for p in gone_problems),
        f"{gone_problems}",
    )

    # The report says how a scenario is read wherever a node-id row is there.
    check(
        "a register carrying node-id rows reports how a scenario is read",
        any("`::`" in line for line in reported(_scenario_rows(subject.copy()))),
    )

    # A register of file rows reads no case's source and reports nothing new.
    plain = subject.copy()
    run(plain)
    check("a register of file rows reads no case's source", not plain.texts, f"{plain.texts}")
    check(
        "and its report carries no scenario line",
        not any("`::`" in line for line in reported(plain)),
    )
    check("nor does it name covered trees, so nothing reaches", reaches(plain) is None)

    # What a change reaches, read off the covered trees.
    covered = _covered_trees(subject.copy())
    covered.touched = {"a-judged-tree/thing.src", "a-suite/second.case", "elsewhere/new.src"}
    reach = reaches(covered)
    check(
        "a touched file in a covered tree reaches the rows covering it",
        reach is not None and reach.reached.get("a-suite/first.case") == ["a-judged-tree/thing.src"]
        and "a-judged-tree/thing.src" in reach.reached.get("a-suite/second.case", []),
        f"{reach.reached if reach else None}",
    )
    check(
        "a touched case reaches the row naming it",
        reach is not None and "a-suite/second.case" in reach.reached.get("a-suite/second.case", []),
    )
    check(
        "a touched file no row covers is listed as reaching no scenario, never dropped",
        reach is not None and reach.unreached == ["elsewhere/new.src"],
        f"{reach.unreached if reach else None}",
    )
    scenario_reach = _covered_trees(subject.copy())
    scenario_reach.register_now = (scenario_reach.register_now or "").replace(
        "| the first group | `a-suite/first.case` | `a-judged-tree` |",
        "| the first group | `a-suite/first.case::test_one[x]` | `a-judged-tree` |",
    )
    scenario_reach.touched = {"a-judged-tree/thing.src"}
    found_reach = reaches(scenario_reach)
    check(
        "a node-id row reaches as the node id a runner is handed",
        found_reach is not None and "a-suite/first.case::test_one" in found_reach.reached,
        f"{found_reach.reached if found_reach else None}",
    )
    dangling = _covered_trees(subject.copy())
    dangling.register_now = (dangling.register_now or "").replace(
        "`a-suite/first.case`", "`gone.case`"
    ).replace("`second.case` | `another-tree/`, `a-judged-tree/thing.src`", "`second.case` | `another-tree/`")
    dangling.touched = {"a-judged-tree/thing.src"}
    found_dangling = reaches(dangling)
    check(
        "a row naming no case that is there reaches nothing, and its tree stays unreached",
        found_dangling is not None and found_dangling.unreached == ["a-judged-tree/thing.src"]
        and not found_dangling.reached,
        f"{(found_dangling.reached, found_dangling.unreached) if found_dangling else None}",
    )

    # The plumbing, against a repository built for it: the base derivation, the
    # two file lists and the diff, each in both directions.
    with tempfile.TemporaryDirectory() as where:
        root, base = _a_repository(where)
        facet = dict(_a_subject().facet)
        live = read_subject(root, facet, base=base)
        check(
            "a real tree's change is read from the diff",
            live.touched == {"a-judged-tree/thing.src"},
            f"read {sorted(live.touched)}",
        )
        check(
            "a real tree's cases are read from the index, the glob crossing a separator "
            "and the fixture beside them left out",
            live.cases_now == {"a-suite/first.case", "a-suite/deeper/second.case"},
            f"read {sorted(live.cases_now)}",
        )
        # ⛔ And the glob held from the other end: with every file in the suite a
        # case, the fixture that is not one is in the list — so the arm above is
        # the glob doing work rather than the suite happening to hold cases only.
        every = read_subject(root, {**facet, "cases": "*"}, base=base)
        check(
            "with the glob widened, the file that is not a case is in the list",
            "a-suite/a-fixture.json" in every.cases_now,
            f"read {sorted(every.cases_now)}",
        )
        check(
            "a real tree's register is read at both ends",
            live.register_now is not None and live.register_before is not None,
        )
        check(
            "a real tree's case source is read from the checkout for a node-id row",
            live.copy().scenarios("a-suite/first.case") == {"test_first"},
        )
        found = run(live)
        check(
            "that change reddens the rule, the register being untouched",
            bool(found["an uncovered change is written down"]),
            f"{found}",
        )
        check(
            "and the register still agrees with the suite",
            not found["the register and the suite agree"],
            f"{found['the register and the suite agree']}",
        )

        # The base derived rather than handed over, which is what a run does.
        was = os.environ.get("GITHUB_BASE_REF")
        os.environ["GITHUB_BASE_REF"] = "a-base-branch"
        try:
            derived = read_subject(root, facet)
        finally:
            if was is None:
                os.environ.pop("GITHUB_BASE_REF", None)
            else:
                os.environ["GITHUB_BASE_REF"] = was
        check(
            "the base the host states is the base read",
            derived.touched == live.touched,
            f"read {sorted(derived.touched)}",
        )

        # And the one state this check may not report as green.
        os.environ["GITHUB_BASE_REF"] = git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        try:
            read_subject(root, facet)
            refused = None
        except Unreadable as exc:
            refused = str(exc)
        finally:
            if was is None:
                os.environ.pop("GITHUB_BASE_REF", None)
            else:
                os.environ["GITHUB_BASE_REF"] = was
        check(
            "a base that is this change's own head is refused, not read as nothing to hold",
            refused is not None and "hold nothing" in refused,
            f"reported {refused!r}",
        )

    _hold_a_rendered_copy(check)

    if failures:
        print(
            f"\n{failures} assertion(s) did not hold. A check that cannot fail is not a "
            "check, and an exemption that cannot pass is not an exemption."
        )
    return 1 if failures else 0


# --- entry point ------------------------------------------------------------


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    skills_root: str
    self_test: bool
    reaches: bool
    base: Optional[str]


def print_reach(root: str, facet: Facet, branch: Optional[str]) -> int:
    """Print the scenarios this change reaches, and every touched file reaching none."""
    try:
        base = merge_base(root, branch) if branch else None
        subject = read_subject(root, facet, base=base)
        found = reaches(subject)
    except Unreadable as exc:
        print(f"nothing could be read: {exc}", file=sys.stderr)
        return 1
    if found is None:
        print(
            f"`{FACET}.covers` is not stated, so no row names the trees it covers and what "
            "a change reaches is **unavailable** here -- not nothing to run (§ 15).",
            file=sys.stderr,
        )
        return 2
    print(f"Scenarios this change reaches ({len(found.reached)}):")
    for target, paths in sorted(found.reached.items()):
        shown = ", ".join(paths[:5]) + (", …" if len(paths) > 5 else "")
        print(f"  {target}    <- {shown}")
    if not found.reached:
        print("  (none)")
    print(f"\nTouched and reaching no scenario ({len(found.unreached)}):")
    for path in found.unreached:
        print(f"  {path}")
    if found.unreached:
        print(
            "\n⛔ A file here is one no row records the coverage of. It is not a file "
            "nothing needs to run for (§ 15)."
        )
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Hold a project's end-to-end register to its suite, and its change to both.",
    )
    parser.add_argument(
        "--skills-root",
        default=".",
        help="the root the configuration is resolved relative to (§ 1)",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="assert each check reddens on its planted violations and stays green on each "
        "planted exemption, then stop",
    )
    parser.add_argument(
        "--reaches",
        action="store_true",
        help="print the scenarios this change reaches through the rows' covered trees, "
        "and every touched file reaching none, then stop",
    )
    parser.add_argument(
        "--base",
        default=None,
        help="with --reaches, the branch the change is against; derived where absent",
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

    facet = reader.as_block(config.get(FACET) or {})
    if facet.get("carrier") != "file":
        # ⛔ Not a verdict. A project that carries no register has no subject
        # here, and a run that printed green would be a check holding nothing
        # (§ 15) — so this says what is absent and exits neither green nor red.
        print(
            f"`{FACET}.carrier` is {facet.get('carrier')!r}, so this project states no "
            "end-to-end suite and no register, and this check has no subject. A project "
            "in that position runs no such check: a `host.checks` entry mirroring "
            "*this* command is refused by the configuration reader, so delete it or "
            "state the facet -- while one mirroring `--self-test` answers about this "
            "carrier rather than about this tree and is permitted beside the absence "
            f"(§ 15). What it decided instead: "
            f"{' '.join(str(facet.get('absent_reason')).split())}",
            file=sys.stderr,
        )
        return 2

    if args.reaches:
        return print_reach(config.code_root, facet, args.base)
    return hold(config.code_root, facet)


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
