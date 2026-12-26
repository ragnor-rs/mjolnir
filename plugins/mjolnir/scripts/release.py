#!/usr/bin/env python3
"""The files a version is written in, read and edited without knowing the stack.

`release` (§ 34) is one fact with one reader, and ⛔ **the reader is this module
rather than the role**: a role that knew a build file's syntax would be a role
per stack, which is the thing this toolkit is not. So the skill carries no
version pattern, no file path and no build-file syntax at all, and asks here
instead.

⛔ **What this role states nothing about is `../config/schema.md § 34`'s own list,
cited and not copied here** -- a list restated in a third place is a list free to
disagree with the two that already hold it, which is a class the reviewing role
reads a diff for. What this module owns is the part none of its readers should
perform twice:

  * **Reading** the version each file currently carries, out of the `version`
    capture of that file's own pattern -- which is the only thing either this
    module or the role ever learns about a project's scheme.
  * **The plan**: what every edit would do, with no file written. A file that is
    missing and marked optional, a file that is missing and is not, a pattern
    that matches nothing, a pattern that matches twice: each is answered here.
  * **Applying** the plan, ⛔ **all of it or none of it**. A release with half
    its files bumped is worse than a release not cut, because the half that
    moved is what every later reader believes -- so nothing is written until
    every edit the plan holds has been established against the file on disk.
  * **The changelog's refusal**, where the project states CI owns it: reported
    as a refusal naming the file, never as a file quietly skipped.

⚠️ **What it does not decide is the version being cut.** The increment a release
takes depends on what landed, which is a judgement this module has no input for.
The version is handed in, and what this module answers is what is written now --
so a caller can say which version it is replacing rather than only which one it
wrote. ⚠️ The one version it can produce is the *development* version a cut is
followed by, and only by a rule the project states (`release.development.next`,
§ 34) -- never by a rule of its own, and the report names which produced it.

⛔ **And it writes nothing outside the files the facet names.** No tag, no
commit, no push, no publish: each is an act somebody else performs, and two of
them are irreversible in a way this module has no standing to be.

Usage:
    release.py [--skills-root DIR]        what this project states, and the
                                          version each of its files carries now
    release.py plan --version X.Y.Z       every edit, with nothing written
    release.py apply --version X.Y.Z      the same edits, performed together
    release.py develop [--next X.Y.Z]     after the tag: every pattern file at
                                          the next development version, where
                                          the project states the step
    release.py develop --branched X.Y.Z   on the default, once X.Y.Z's branch is
                                          created: X.Y.Z-dev to the next one
    release.py --self-test               assert every answer against planted
                                          trees, then report this project's own

Exit status, and ⛔ **four values rather than two**: 0 the answer was produced,
1 the plan cannot be carried out and names why, 2 the configuration could not be
read, 3 this project states that no file carries a version -- or, for `develop`,
that no development step follows a cut. ⚠️ The last is
§ 11's rule at a command line -- *no answer* collapsed into 0 reads as a release
that was cut, and into 1 as a project whose files are all wrong.

⚠️ **A project stating no configuration at all reaches 3 as well**, and that is a
deliberate collapse rather than an oversight: what a consumer asks is whether
there is a file to edit, and there is not either way. What separates them is the
report, which names which of the two it met -- and the unconfigured arm names the
file to write, by § 7's rule that whoever invokes a role by name is owed that
answer.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from typing import Callable, Optional, Protocol, TextIO, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402 -- the one reader of the surface

# ⛔ The exit status this module reserves for the project's stated absence, named
# for the reason `title_form.py` names its own: a reader that compared against a
# literal would be comparing against a number, and the number is the least
# readable part of the contract it carries.
NO_FILES = 3

# What a `replace` writes the version in as, and ⛔ **the only placeholder this
# module knows**. A project's replacement states it literally, which is what
# makes one form serve `version = "{version}"` and `Latest: **v{version}` alike.
#
# ⚠️ Substituted by a plain replacement rather than through a format call: the
# replacement is a project's own string and may legitimately carry a brace --
# every build file that declares a map does -- and a format call would read those
# as fields of its own and fail on a correct configuration.
PLACEHOLDER = "{version}"

# § 34's capture, read through the reader rather than spelled again here: the
# configuration is refused at the load for a pattern that carries no such
# capture, so what this module does with the name is read a match group by it.
VERSION_CAPTURE = config.VERSION_CAPTURE

# The heading level a changelog's own entries sit at, and ⛔ **the one shape this
# module imposes on a file rather than reading off the facet.** It is stated here
# because § 34 declares no key for it and the reason is measured: the copy this
# facet came from keeps its entries as `## <version>` sections in document order,
# newest first, and a facet key for the level would be a facet invented from one
# observation rather than found in several.
#
# ⚠️ So the insert is positional and not structural: the entry goes above the
# first line that looks like an entry of the same level, or at the head of the
# file where there is none. ⛔ What that cannot do is merge into an entry that is
# already there, which is reported rather than attempted -- a changelog already
# carrying the version being cut is a release somebody started and this module
# has no standing to finish.
ENTRY_LEVEL = "## "


# What the report hands the walk where there is no version being cut. ⚠️ It is a
# stand-in and never a default: the report's own mode drops every arm that would
# compare against it, so nothing here depends on the string -- which is why it
# says what it is rather than looking like a version somebody might have meant.
_NO_VERSION = "<no version is being cut>"


class _Releasing(Protocol):
    """The accessors this module reads off a configuration."""

    def release(self) -> config.Block | None: ...

    @property
    def code_root(self) -> str: ...

    def unavailable(self) -> list[str]: ...

    def grouping_ref(self, value: str, name: str | None = None) -> str | None: ...


class _FileRecord(TypedDict):
    path: str
    kind: str
    optional: bool
    holds: bool
    current: Optional[str]
    because: Optional[str]


class FilePlan(_FileRecord, total=False):
    """One file's edit, as `_plan_entry` answers it."""

    skipped: bool
    matches: int


class _PlanRecord(TypedDict):
    version: str
    code_root: str
    publishes_packages: config.Value
    changelog_ci_owned: config.Value
    files: list[FilePlan]
    holds: bool
    report: list[str]


class Plan(_PlanRecord, total=False):
    """Every edit a release would make; `written` once it is applied."""

    written: list[str]


class FileReading(TypedDict):
    path: str
    kind: str
    optional: bool
    current: Optional[str]
    readable: bool
    because: Optional[str]


class ReleaseReading(TypedDict):
    publishes_packages: config.Value
    changelog_ci_owned: config.Value
    development: config.Value
    files: list[FileReading]


class Report(TypedDict):
    release: Optional[ReleaseReading]
    report: list[str]


def _entry_heading(version: str) -> str:
    return f"{ENTRY_LEVEL}{version}"


def _read(path: str) -> str | None:
    """A file's text, or `None` where it is not there.

    ⛔ `None` for absence alone. A file that is there and cannot be read is an
    error this module does not catch: a release that treated an unreadable file
    as a missing one would skip whichever file a permission happens to be wrong
    on, which is § 2's absence-of-signal rule arriving at a filesystem.
    """
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _plan_entry(root: str, entry: config.Block, version: str, reading: bool = False) -> FilePlan:
    """What one file's edit would do, with nothing written.

    ⛔ Every field of the answer is stated whether or not the edit can be made,
    which is § 11's rule inside one record: a caller reading `"holds": false`
    needs to know *which* file and *why* in the same breath, and a record that
    dropped its own path on the failing arm would name the problem and not the
    subject.

    ⛔ **`reading` drops the arms that are about the version being cut**, which
    is the one thing the report in this module needs and a plan must never have:
    asked what a file carries *now*, there is no version being cut, so a
    changelog already holding whatever version the caller passed is not a
    finding about the file. ⚠️ Measured as a defect in this module rather than
    argued: the report read a version out through a plan taken against a stand-in
    version, and a project whose changelog happened to carry that version read
    back as unreadable.
    """
    optional = bool(entry.get("optional", False))
    path = config.as_text(entry["path"])
    answer: FilePlan = {
        "path": path,
        "kind": config.as_text(entry["kind"]),
        "optional": optional,
        "holds": False,
        "current": None,
        "because": None,
    }
    full = os.path.join(root, path)
    text = _read(full)
    if text is None:
        # ⛔ The flag's whole purpose, and the direction § 34 states: a file
        # marked optional and missing is **not** an error, and one that is not
        # marked stops the release with the file named.
        answer["holds"] = optional
        answer["because"] = (
            "not in this tree, and the entry marks it optional, so it is skipped"
            if optional
            else "not in this tree, and the entry does not mark it optional"
        )
        answer["skipped"] = optional
        return answer

    if entry["kind"] == "changelog":
        heading = _entry_heading(version)
        if heading in text and not reading:
            answer["because"] = (
                f"already carries an entry for {version}, which is a release "
                "somebody started; nothing here merges into it"
            )
            return answer
        answer["holds"] = True
        answer["because"] = f"a {heading!r} section is inserted at the head of the entries"
        answer["current"] = _newest_entry(text)
        return answer

    # ⚠️ Compiled here rather than carried from the load: the reader has already
    # refused a pattern that will not compile, so this is the same expression
    # read again rather than a second rule about it.
    pattern = re.compile(config.as_text(entry["pattern"]))
    found = list(pattern.finditer(text))
    if not found:
        answer["because"] = (
            "the pattern this entry states matches nothing in it, so there is no "
            "span to replace"
        )
        return answer
    # ⛔ Every match, and a disagreement between them is a stop. Two spans
    # carrying two different versions is a file this module cannot say the
    # current version of, and picking the first would report a version the file
    # does not have.
    carried: list[str] = sorted({match.group(VERSION_CAPTURE) for match in found})
    if len(carried) > 1:
        answer["because"] = (
            f"carries {', '.join(carried)} in {len(found)} places, so there is no "
            "one version this file is at"
        )
        return answer
    answer["holds"] = True
    answer["current"] = carried[0]
    answer["matches"] = len(found)
    answer["because"] = (
        f"{len(found)} span(s) carrying {carried[0]} become the stated replacement"
    )
    return answer


def _newest_entry(text: str) -> str | None:
    """The version of a changelog's first entry, or `None` where it has none."""
    for line in text.splitlines():
        if line.startswith(ENTRY_LEVEL):
            return line[len(ENTRY_LEVEL):].strip() or None
    return None


def _applied(entry: config.Block, text: str, version: str) -> str:
    """One file's new text. Only ever called for an entry whose plan holds."""
    if entry["kind"] == "changelog":
        heading = _entry_heading(version)
        lines = text.splitlines(keepends=True)
        at = next(
            (i for i, line in enumerate(lines) if line.startswith(ENTRY_LEVEL)),
            len(lines),
        )
        before = lines[:at]
        # ⛔ **Whatever precedes the insert is made to end in a blank line**, and
        # both halves of that are measured rather than tidiness. A file with no
        # final newline had the heading run straight into the line above it --
        # `# Changelog## 1.0.0` -- and a preamble ending in a single newline left
        # the heading abutting it, which markdown does not render as a heading at
        # all. ⚠️ Where there is nothing before the insert -- an empty file, or a
        # file whose first line is already an entry -- neither arm fires and no
        # leading blank line is added.
        if before and not before[-1].endswith("\n"):
            before[-1] += "\n"
        if before and before[-1].strip():
            before.append("\n")
        # ⚠️ A trailing newline on the inserted block and a blank line after it:
        # inserted above an entry that is already there, the heading would
        # otherwise run into it.
        return "".join(before + [f"{heading}\n\n"] + lines[at:])
    pattern = re.compile(config.as_text(entry["pattern"]))
    replacement = config.as_text(entry["replace"]).replace(PLACEHOLDER, version)
    # ⛔ A plain string and never a template: `re.sub` reads a backslash in its
    # replacement as a group reference, and a project's own replacement may
    # legitimately carry one. Measured on the surface's own example, whose
    # replacement is `version = "{version}"` and whose pattern carries two.
    def literal(_match: re.Match[str]) -> str:
        return replacement

    return pattern.sub(literal, text)


def plan(configuration: _Releasing, version: str, items: list[str] | None = None) -> Plan | None:
    """Every edit this release would make, with nothing written, or `None`.

    `None` is the project's stated absence (§ 34) and never an empty plan: no
    file here carries a version, so there is nothing to edit rather than nothing
    to do.
    """
    stated = configuration.release()
    if stated is None:
        return None
    root = configuration.code_root
    files = [_plan_entry(root, entry, version) for entry in config.as_blocks(stated["files"])]
    report: list[str] = []
    # ⛔ Said rather than skipped, which § 34 makes the rule rather than a
    # courtesy: a release whose report does not mention the changelog reads as a
    # release that wrote one.
    if stated["changelog_ci_owned"]:
        report.append(
            "This project states that CI owns the changelog, so this role writes "
            "no changelog entry. ⛔ Not a file skipped: a role that wrote it "
            "anyway would produce a conflict on every release (§ 34)."
        )
    if stated["publishes_packages"]:
        report.append(
            "This project publishes packages, so the version is spent for ever "
            "once it is published and the go is the person's, asked for this "
            "release and no earlier one (§ 34)."
        )
    blocked = [entry for entry in files if not entry["holds"]]
    for entry in blocked:
        report.append(f"{entry['path']}: {entry['because']}")
    # ⛔ § 56: where the project states runs owed at the head being released, a
    # version whose runs do not hold there is refused before anything is
    # written, naming each suite, item and test.
    at_head = _runs_at_head(configuration, version, items)
    report.extend(f"Not run or not passing at the head being released (§ 56): {why}"
                  for why in at_head)
    # ⛔ § 34: a version kept on a branch of its own is cut there and nowhere else.
    off_branch = _off_branch(configuration, version)
    if off_branch:
        report.append(f"Refused, nothing to be written: {off_branch}")
    return {
        "version": version,
        "code_root": root,
        "publishes_packages": stated["publishes_packages"],
        "changelog_ci_owned": stated["changelog_ci_owned"],
        "files": files,
        # ⛔ The whole plan holds or it does not, and the field says which before
        # a caller reads a single entry: an apply that wrote the files it could
        # is the half-bumped tree this module exists against.
        "holds": not blocked and not at_head and not off_branch,
        "report": report,
    }


def _off_branch(configuration: _Releasing, version: str) -> str | None:
    """Why this tree is not where `version` is cut (§ 34), or None.

    A configuration whose grouping composes no ref -- a planted facet in this module's own suite
    among them -- has no branch to be held to.
    """
    import release_branch  # noqa: PLC0415 -- it imports this module for the file composition

    return release_branch.cut_refusal(configuration, version, configuration.code_root)


def _branch_held(configuration: _Releasing, version: str) -> str | None:
    """`version`'s own branch where the remote holds it, or None (§ 34)."""
    import release_branch  # noqa: PLC0415 -- it imports this module for the file composition

    return release_branch.held_ref(configuration, version, configuration.code_root)


def _runs_at_head(configuration: _Releasing, version: str,
                  items: list[str] | None) -> list[str]:
    """Why § 56 refuses this version at the code root's head; empty where it holds or none is owed."""
    import release_runs  # noqa: E402 -- imported here, as the runs carrier reads the reader

    resolved = configuration if isinstance(configuration, config.Config) else None
    if resolved is None:
        return []
    try:
        refused = release_runs.gate(resolved, resolved.code_root, version, items)
    except (release_runs.Unreadable, release_runs.ReleaseRunError) as error:
        return [str(error)]
    return [] if refused is None else refused


def apply(configuration: _Releasing, version: str,
          items: list[str] | None = None) -> Plan | None:
    """The plan, performed together. `None` where no file carries a version.

    ⛔ **Nothing is written unless every edit holds**, and the ordering is the
    rule rather than an implementation detail: the whole plan is established
    against the files on disk, each file's new text is composed in memory, and
    only then is anything written.

    ⚠️ **What this does not promise is atomicity against a crash.** The write
    loop can be interrupted between two files, and a report saying so is the
    honest answer rather than a claim a filesystem does not support: what is
    closed is the case this module can close -- a plan that was never going to
    work being carried out part of the way.
    """
    answer = plan(configuration, version, items)
    if answer is None:
        return None
    answer["written"] = []
    if not answer["holds"]:
        answer["report"].insert(
            0,
            "Nothing was written: the plan does not hold, and a release with half "
            "its files bumped is worse than one not cut (§ 34).",
        )
        return answer
    root = answer["code_root"]
    stated = {
        config.as_text(entry["path"]): entry
        for entry in config.as_blocks((configuration.release() or {})["files"])
    }
    composed: list[tuple[str, str]] = []
    for entry in answer["files"]:
        if entry.get("skipped"):
            continue
        full = os.path.join(root, entry["path"])
        text = _read(full)
        if text is None:
            # ⚠️ Reachable only where the tree moved under this run, between the
            # plan and the write. Reported as that rather than silently skipped.
            answer["holds"] = False
            answer["report"].insert(
                0,
                f"{entry['path']} was there when the plan was taken and is not "
                "there now, so nothing was written.",
            )
            return answer
        composed.append((full, _applied(stated[entry["path"]], text, version)))
    written = answer["written"]
    for full, text in composed:
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
        written.append(os.path.relpath(full, root))
    return answer


# The increment rules § 34's `development.next` states beside `given`, each
# naming the dotted part it increments; the parts after it are zeroed.
INCREMENTS = {"major": 0, "minor": 1, "patch": 2}


def _numbers(version: str) -> tuple[int, int, int] | None:
    """A version of three dotted numbers, or `None` for any other scheme."""
    parts = version.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        return None
    return int(parts[0]), int(parts[1]), int(parts[2])


def _incremented(version: str, rule: str) -> str | None:
    """The version with the rule's part incremented, or `None` off-scheme."""
    numbers = _numbers(version)
    if numbers is None:
        return None
    at = INCREMENTS[rule]
    moved = [
        part + 1 if index == at else (0 if index > at else part)
        for index, part in enumerate(numbers)
    ]
    return ".".join(str(part) for part in moved)


def develop(configuration: _Releasing, given: str | None,
            branched: str | None = None) -> Plan | None:
    """The post-cut step (§ 34): every `regex` file at the next development version.

    With `branched`, the step § 34 runs on the default after a version's branch is
    created: the files carry that version's development version, and the next one
    is produced from the branched version rather than refused as already taken.

    `None` where no file carries a version. Where the project states no
    `development` block the answer holds nothing and writes nothing, which is
    the key's absent reading: a cut writes the version cut and nothing after it.

    ⛔ **The next version is never derived silently**: the one handed in is
    written whatever `next` states, otherwise the stated increment rule
    produces it, and `source` names which. ⛔ **All files or none**, as `apply`:
    every file's new text is composed and read back through its own pattern,
    and every file opened for writing, before anything is written, so a capture
    that would not read the suffix back, or a file that cannot be written, stops
    the step instead of leaving a file the next cut refuses.

    ⚠️ Not atomic against a crash, for `apply`'s reason: the write loop can be
    interrupted between two files.
    """
    stated = configuration.release()
    if stated is None:
        return None
    root = configuration.code_root
    answer: Plan = {
        "version": "",
        "code_root": root,
        "publishes_packages": stated["publishes_packages"],
        "changelog_ci_owned": stated["changelog_ci_owned"],
        "files": [],
        "holds": False,
        "report": [],
        "written": [],
    }
    development = stated.get("development")
    if not isinstance(development, dict):
        answer["report"].append(
            "This project states no development step (`release.development` is "
            "absent), so a cut writes the version cut and nothing after it, and "
            "nothing was written (§ 34)."
        )
        return answer
    suffix = config.as_text(development["suffix"])
    rule = config.as_text(development["next"])
    entries = [
        entry for entry in config.as_blocks(stated["files"]) if entry["kind"] == "regex"
    ]
    for entry in config.as_blocks(stated["files"]):
        if entry["kind"] != "regex":
            answer["report"].append(
                f"{config.as_text(entry['path'])}: a {config.as_text(entry['kind'])} "
                "file, so it is not written; nothing was released, so the "
                "changelog gains no entry (§ 34)."
            )
    readings = [_plan_entry(root, entry, _NO_VERSION, reading=True) for entry in entries]
    answer["files"] = readings
    blocked = [reading for reading in readings if not reading["holds"]]
    for reading in blocked:
        answer["report"].append(f"{reading['path']}: {reading['because']}")
    if blocked:
        answer["report"].insert(0, "Nothing was written: a file could not be read (§ 34).")
        return answer
    carried = sorted({
        reading["current"] for reading in readings
        if not reading.get("skipped") and reading["current"] is not None
    })
    if len(carried) != 1:
        answer["report"].insert(0, (
            "Nothing was written: the files carry "
            + (", ".join(carried) if carried else "no version")
            + ", so there is no one released version to follow (§ 34)."
        ))
        return answer
    current = carried[0]
    released = current
    if branched is not None:
        if current != f"{branched}{suffix}":
            answer["report"].insert(0, (
                f"Nothing was written: the files carry {current}, not {branched}{suffix}, so "
                f"this tree is not the default {branched} was branched from (§ 34)."
            ))
            return answer
        released = branched
    elif current.endswith(suffix):
        answer["report"].insert(0, (
            f"Nothing was written: the files already carry {current}, a development "
            "version. The step follows a cut, and this tree has had it (§ 34)."
        ))
        return answer
    # ⛔ § 34: after a cut on a version's own branch, the step runs on that branch and moves it
    # by a patch, so it never takes the next version's development version the default carries.
    on_branch: str | None = None
    if branched is None:
        off_branch = _off_branch(configuration, current)
        if off_branch:
            answer["report"].insert(0, f"Nothing was written: {off_branch}")
            return answer
        on_branch = _branch_held(configuration, current)
    if given and given.endswith(suffix):
        answer["report"].insert(0, (
            f"Nothing was written: {given} already ends in the suffix {suffix!r}, which "
            "the step appends itself; hand in the version without it (§ 34)."
        ))
        return answer
    if given:
        following, source = given, "handed in on the invocation"
    elif rule == "given":
        answer["report"].insert(0, (
            "Nothing was written: this project states `next: given`, so the next "
            f"version is handed in with --next; the files carry {current} (§ 34)."
        ))
        return answer
    else:
        increment = "patch" if on_branch else rule
        produced = _incremented(released, increment)
        if produced is None:
            answer["report"].insert(0, (
                f"Nothing was written: {released} is not three dotted numbers, so "
                f"the rule `next: {increment}` cannot produce the next version; hand "
                "it in with --next (§ 34)."
            ))
            return answer
        following, source = produced, (
            f"`{on_branch}`, the version's own branch, which moves by a patch" if on_branch
            else f"the project's rule `next: {rule}`")
    before, after = _numbers(released), _numbers(following)
    if before is not None and after is not None and after <= before:
        answer["report"].insert(0, (
            f"Nothing was written: {following} is not after {released}, the version "
            "the files carry (§ 34)."
        ))
        return answer
    written_version = f"{following}{suffix}"
    answer["version"] = written_version
    answer["report"].append(
        f"The next version is {following}, from {source}; the files are written "
        f"at {written_version}, replacing {current}."
    )
    if before is None or after is None:
        # ⚠️ Said rather than passed over (§ 11): only three dotted numbers are
        # ordered here, so for any other scheme the check is unanswered.
        answer["report"].append(
            f"Whether {following} is after {released} is not established: only "
            "versions of three dotted numbers are compared (§ 34)."
        )
    composed: list[tuple[str, str]] = []
    for entry, reading in zip(entries, readings):
        if reading.get("skipped"):
            continue
        full = os.path.join(root, reading["path"])
        text = _read(full)
        if text is None:
            answer["report"].insert(0, (
                f"Nothing was written: {reading['path']} was there when it was read "
                "and is not there now."
            ))
            return answer
        new_text = _applied(entry, text, written_version)
        pattern = re.compile(config.as_text(entry["pattern"]))
        read_back = {match.group(VERSION_CAPTURE) for match in pattern.finditer(new_text)}
        if read_back != {written_version}:
            answer["report"].insert(0, (
                f"Nothing was written: {reading['path']}'s pattern would read "
                f"{', '.join(sorted(read_back)) or 'nothing'} back rather than "
                f"{written_version}, so the next cut could not read the file. Its "
                f"`version` capture must accept the suffix {suffix!r} (§ 34)."
            ))
            return answer
        composed.append((full, new_text))
    # ⛔ Every file is opened for writing before any is written, so a file that
    # can be read and not written stops the step with nothing moved, rather than
    # after the files before it were rewritten.
    handles: list[tuple[str, str, TextIO]] = []
    try:
        for full, text in composed:
            try:
                handles.append((full, text, open(full, "r+", encoding="utf-8")))
            except OSError as refused:
                answer["report"].insert(0, (
                    f"Nothing was written: {os.path.relpath(full, root)} cannot be "
                    f"opened for writing ({refused.strerror}) (§ 34)."
                ))
                return answer
        for full, text, handle in handles:
            handle.seek(0)
            handle.write(text)
            handle.truncate()
            answer["written"].append(os.path.relpath(full, root))
    finally:
        for _, _, handle in handles:
            handle.close()
    answer["holds"] = True
    return answer


def _report(configuration: _Releasing) -> Report:
    """What this project states, and what each of its files carries now.

    ⚠️ The version read out is every file's own rather than the project's: a
    file that disagrees with its siblings is the fact a caller needs before it
    chooses a version, and a single answer here would hide it.
    """
    stated = configuration.release()
    if stated is None:
        return {
            "release": None,
            "report": [
                line
                for line in configuration.unavailable()
                if "release.carrier" in line
            ]
            or [
                "This project states that no file carries a version "
                "(`release.carrier: none`), so there is nothing to cut (§ 34)."
            ],
        }
    root = configuration.code_root
    files: list[FileReading] = []
    for entry in config.as_blocks(stated["files"]):
        # ⚠️ The same walk the plan takes, in its reading mode: a second reader
        # of the same patterns would be a second rule about them. ⛔ The mode is
        # what keeps the version handed in from becoming a finding -- there is no
        # version being cut here, so the stand-in below must reach no arm that
        # compares against it.
        reading = _plan_entry(root, entry, _NO_VERSION, reading=True)
        files.append({
            "path": reading["path"],
            "kind": reading["kind"],
            "optional": reading["optional"],
            "current": reading["current"],
            "readable": reading["holds"],
            "because": reading["because"],
        })
    return {
        "release": {
            "publishes_packages": stated["publishes_packages"],
            "changelog_ci_owned": stated["changelog_ci_owned"],
            "development": stated.get("development"),
            "files": files,
        },
        "report": _suite_unstated(configuration),
    }


def _suite_unstated(configuration: _Releasing) -> list[str]:
    import release_runs  # noqa: PLC0415

    if not isinstance(configuration, config.Config):
        return []
    if configuration.release_suites()["stated"] is True:
        return []
    return [f"A cut is refused until this is stated: {release_runs.UNSTATED}."]


# --- the suite -------------------------------------------------------------


def _a_tree(files: dict[str, str]) -> str:
    """A tree carrying the files named, for a plant to be taken against."""
    root = tempfile.mkdtemp(prefix="mjolnir-release-")
    for name, text in files.items():
        full = os.path.join(root, name)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
    return root


class _Stated:
    """A project's stated facet and code root, with no configuration file.

    ⛔ A stand-in at the accessor seam rather than at the reader's: what this
    module reads is `release()` and `code_root`, so a fake answering those two
    replaces exactly what it has to and leaves every rule the reader performs --
    the capture, the per-kind keys, the booleans -- where it is. ⚠️ Which is why
    the suite below also loads each planted facet **through the reader**, in the
    arm that asserts a configuration this module accepts is one the reader does,
    and drives `plan` and `apply` against a configuration the reader resolved.
    """

    def __init__(self, root: str, **facet: config.Value) -> None:
        self._root = root
        self._facet: config.Block = facet

    def release(self) -> config.Block | None:
        return dict(self._facet) if self._facet else None

    # ⛔ A property, because the reader's is one: a fake answering a call where
    # the reader answers an attribute let every arm here pass while `plan` and
    # `apply` raised on the first real configuration they were given.
    @property
    def code_root(self) -> str:
        return self._root

    def unavailable(self) -> list[str]:
        return []

    # A grouping with no `ref_prefix`: no version here has a branch of its own (§ 34).
    def grouping_ref(self, value: str, name: str | None = None) -> str | None:
        return None


def self_test() -> int:
    failures: list[str] = []

    def check(label: str, held: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + (
            "" if held else f": {detail}"))
        if not held:
            failures.append(label)

    def planned(configuration: _Releasing, version: str) -> Plan:
        answered = plan(configuration, version)
        if answered is None:
            raise AssertionError("no plan came back for a stated facet")
        return answered

    def applied_to(configuration: _Releasing, version: str) -> Plan:
        answered = apply(configuration, version)
        if answered is None:
            raise AssertionError("no plan came back for a stated facet")
        return answered

    def a_facet(**overrides: config.Value) -> config.Block:
        facet: config.Block = {
            "files": [{
                "path": "build.txt",
                "kind": "regex",
                "pattern": f'version = "(?P<{VERSION_CAPTURE}>[0-9.]+)"',
                "replace": 'version = "{version}"',
            }],
            "publishes_packages": False,
            "changelog_ci_owned": False,
        }
        facet.update(overrides)
        return facet

    print("What a version is read out of, and the one thing this module learns:")
    root = _a_tree({"build.txt": 'name = "a"\nversion = "1.2.3"\n'})
    answer = planned(_Stated(root, **a_facet()), "1.3.0")
    check("the plan holds for a file the pattern matches", answer["holds"],
          f"reported {answer['report']!r}")
    check("and it reads the version the file carries now",
          answer["files"][0]["current"] == "1.2.3",
          f"read {answer['files'][0]['current']!r}")
    check("nothing is written by a plan",
          _read(os.path.join(root, "build.txt")) == 'name = "a"\nversion = "1.2.3"\n',
          "the plan wrote the file")

    applied = applied_to(_Stated(root, **a_facet()), "1.3.0")
    check("applying it writes the version handed in", applied["holds"]
          and _read(os.path.join(root, "build.txt")) == 'name = "a"\nversion = "1.3.0"\n',
          f"left {_read(os.path.join(root, 'build.txt'))!r}")
    check("and the report names every file it wrote",
          applied["written"] == ["build.txt"], f"named {applied['written']!r}")

    # ⛔ The replacement is a project's own string and may carry a brace or a
    # backslash. Both are planted, each having a mechanism that would eat it: a
    # format call reads the first as a field, and `re.sub` reads the second as a
    # group reference.
    root = _a_tree({"build.txt": 'v = "1.0.0"\n'})
    applied = applied_to(_Stated(root, **a_facet(files=[{
        "path": "build.txt",
        "kind": "regex",
        "pattern": f'v = "(?P<{VERSION_CAPTURE}>[0-9.]+)"',
        "replace": 'v = "{version}" # {"a": 1} \\1',
    }])), "2.0.0")
    check("a replacement carrying a brace and a backslash is written literally",
          _read(os.path.join(root, "build.txt")) == 'v = "2.0.0" # {"a": 1} \\1\n',
          f"left {_read(os.path.join(root, 'build.txt'))!r}")

    print("\nThe file marked optional, which is the arm the flag exists for:")
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    optional_file: list[config.Value] = [
        {"path": "README.md", "kind": "regex",
         "pattern": f"v(?P<{VERSION_CAPTURE}>[0-9.]+)",
         "replace": "v{version}", "optional": True},
    ]
    facet = a_facet(files=config.as_list(a_facet()["files"]) + optional_file)
    answer = planned(_Stated(root, **facet), "1.1.0")
    check("a file marked optional and missing does not stop the plan",
          answer["holds"], f"reported {answer['report']!r}")
    check("and it is reported as skipped rather than as written",
          answer["files"][1].get("skipped") is True,
          f"reported {answer['files'][1]!r}")
    applied = applied_to(_Stated(root, **facet), "1.1.0")
    check("applying writes the files that are there and no others",
          applied["written"] == ["build.txt"], f"named {applied['written']!r}")

    # ⛔ The other direction, which is what makes the flag a decision rather than
    # a tolerance: a file that is not marked and is not there is a stop.
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    unmarked_file: list[config.Value] = [
        {"path": "README.md", "kind": "regex",
         "pattern": f"v(?P<{VERSION_CAPTURE}>[0-9.]+)", "replace": "v{version}"},
    ]
    strict = a_facet(files=config.as_list(a_facet()["files"]) + unmarked_file)
    answer = planned(_Stated(root, **strict), "1.1.0")
    check("a file not marked optional and missing stops the plan",
          not answer["holds"], "the plan held")
    check("and the refusal names the file rather than the facet",
          any("README.md" in line for line in answer["report"]),
          f"said {answer['report']!r}")

    print("\nNothing is written unless every edit holds:")
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    before = _read(os.path.join(root, "build.txt"))
    applied = applied_to(_Stated(root, **strict), "1.1.0")
    check("a plan that does not hold writes no file at all",
          _read(os.path.join(root, "build.txt")) == before,
          f"left {_read(os.path.join(root, 'build.txt'))!r}")
    check("and the report says so first, before the file that blocked it",
          applied["written"] == [] and "Nothing was written" in applied["report"][0],
          f"said {applied['report']!r}")

    # ⛔ The same arm with the *first* file blocking and the second writable,
    # which is the ordering a loop that wrote as it went would get wrong in the
    # other direction.
    root = _a_tree({"second.txt": 'version = "1.0.0"\n'})
    answer = applied_to(_Stated(root, **a_facet(files=[
        {"path": "first.txt", "kind": "regex",
         "pattern": f"v(?P<{VERSION_CAPTURE}>[0-9.]+)", "replace": "v{version}"},
        {"path": "second.txt", "kind": "regex",
         "pattern": f'version = "(?P<{VERSION_CAPTURE}>[0-9.]+)"',
         "replace": 'version = "{version}"'},
    ])), "1.1.0")
    check("a writable file after a blocked one is still not written",
          _read(os.path.join(root, "second.txt")) == 'version = "1.0.0"\n',
          f"left {_read(os.path.join(root, 'second.txt'))!r}")

    print("\nA pattern that does not answer, in each of the two ways:")
    root = _a_tree({"build.txt": "nothing like a version here\n"})
    answer = planned(_Stated(root, **a_facet()), "1.1.0")
    check("a pattern matching nothing stops the plan", not answer["holds"],
          "the plan held")
    check("and says the pattern matched nothing rather than the file was missing",
          "matches nothing" in (answer["files"][0]["because"] or ""),
          f"said {answer['files'][0]['because']!r}")

    root = _a_tree({"build.txt": 'version = "1.0.0"\nversion = "2.0.0"\n'})
    answer = planned(_Stated(root, **a_facet()), "3.0.0")
    check("one file carrying two different versions stops the plan",
          not answer["holds"], "the plan held")
    check("and the refusal names both, there being no one version to replace",
          "1.0.0" in (answer["files"][0]["because"] or "")
          and "2.0.0" in (answer["files"][0]["because"] or ""),
          f"said {answer['files'][0]['because']!r}")

    # ⚠️ Two spans carrying the *same* version is the green side of that arm, and
    # it has to load: a build file naming its own version twice is ordinary.
    root = _a_tree({"build.txt": 'version = "1.0.0"\nversion = "1.0.0"\n'})
    applied = applied_to(_Stated(root, **a_facet()), "1.1.0")
    check("one version written twice is one version, and both spans move",
          _read(os.path.join(root, "build.txt"))
          == 'version = "1.1.0"\nversion = "1.1.0"\n',
          f"left {_read(os.path.join(root, 'build.txt'))!r}")

    print("\nThe changelog, and the project whose CI owns it:")
    root = _a_tree({"CHANGELOG.md": "# Changelog\n\n## 1.0.0\n\nthe first one\n"})
    log = a_facet(files=[{"path": "CHANGELOG.md", "kind": "changelog"}])
    answer = planned(_Stated(root, **log), "1.1.0")
    check("a changelog plan holds and reads the newest entry it carries",
          answer["holds"] and answer["files"][0]["current"] == "1.0.0",
          f"read {answer['files'][0]!r}")
    apply(_Stated(root, **log), "1.1.0")
    check("the entry is inserted above the entries and below what precedes them",
          _read(os.path.join(root, "CHANGELOG.md"))
          == "# Changelog\n\n## 1.1.0\n\n## 1.0.0\n\nthe first one\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    # ⛔ A changelog with no entry yet, which is where the positional insert has
    # no line to go above: the entry goes after the preamble, with a blank line
    # between. ⚠️ The blank line is the rule and not tidiness -- a heading
    # abutting the line above it is a heading markdown does not render as one.
    root = _a_tree({"CHANGELOG.md": "# Changelog\n"})
    apply(_Stated(root, **log), "1.0.0")
    check("a changelog with no entries yet gets one after its preamble",
          _read(os.path.join(root, "CHANGELOG.md")) == "# Changelog\n\n## 1.0.0\n\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    # ⛔ The same file with no trailing newline, which is the measured defect this
    # arm exists for: the inserted heading ran into the line above it and the
    # file came out carrying `# Changelog## 1.0.0`. ⚠️ A file with no final
    # newline is ordinary rather than exotic, and nothing in the facet lets a
    # project say which kind it has.
    root = _a_tree({"CHANGELOG.md": "# Changelog"})
    apply(_Stated(root, **log), "1.0.0")
    check("a changelog with no final newline is not run into by the new entry",
          _read(os.path.join(root, "CHANGELOG.md")) == "# Changelog\n\n## 1.0.0\n\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    # ⚠️ And the two edges where there is no preamble to separate from: an empty
    # file, and a file whose very first line is already an entry.
    root = _a_tree({"CHANGELOG.md": ""})
    apply(_Stated(root, **log), "1.0.0")
    check("an empty changelog gets the entry and no leading blank line",
          _read(os.path.join(root, "CHANGELOG.md")) == "## 1.0.0\n\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    root = _a_tree({"CHANGELOG.md": "## 1.0.0\n\nthe first one\n"})
    apply(_Stated(root, **log), "1.1.0")
    check("a changelog opening on an entry gets the new one above it",
          _read(os.path.join(root, "CHANGELOG.md"))
          == "## 1.1.0\n\n## 1.0.0\n\nthe first one\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    root = _a_tree({"CHANGELOG.md": "# Changelog\n\n## 1.1.0\n\nalready here\n"})
    answer = planned(_Stated(root, **log), "1.1.0")
    check("a changelog already carrying this version stops rather than merging",
          not answer["holds"], "the plan held")
    check("and says a release was started rather than that the file was wrong",
          "somebody started" in (answer["files"][0]["because"] or ""),
          f"said {answer['files'][0]['because']!r}")

    # ⛔ The inversion: where CI owns the changelog the role writes none, and the
    # report **says so**. A run whose report did not mention it would read as a
    # run that wrote one.
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    answer = planned(_Stated(root, **a_facet(changelog_ci_owned=True)), "1.1.0")
    check("a project whose CI owns the changelog is told so in the report",
          any("CI owns the changelog" in line for line in answer["report"]),
          f"said {answer['report']!r}")
    check("and the plan still holds for the files that are not the changelog",
          answer["holds"], f"reported {answer['report']!r}")

    print("\nWhat the report reads, and the version it must not treat as a finding:")
    # ⛔ The arm against this module's own measured defect: the report walks the
    # same patterns the plan does, and asked what a file carries *now* there is
    # no version being cut -- so a changelog already holding whatever string the
    # report hands the walk must not read back as unreadable. ⚠️ Planted on a
    # changelog carrying the stand-in itself, which is the only value that can
    # reach the arm at all.
    root = _a_tree({
        "CHANGELOG.md": f"# Changelog\n\n{_entry_heading(_NO_VERSION)}\n\nodd but legal\n",
    })
    read_back = _report(_Stated(root, **log))["release"]
    first = read_back["files"][0] if read_back is not None else None
    check("a changelog carrying the report's own stand-in still reads back",
          first is not None and first["readable"],
          f"read {first!r}")
    check("and the version it reads back is the entry the file carries",
          first is not None and first["current"] == _NO_VERSION,
          f"read {first['current'] if first is not None else None!r}")
    # ⚠️ The other direction, which is what keeps the mode from being a blanket
    # exemption: a *plan* against a version the changelog already carries is
    # still the stop it was.
    check("while a plan against a version already there is still refused",
          not planned(_Stated(root, **log), _NO_VERSION)["holds"], "the plan held")

    print("\nThe development version a cut is followed by (§ 34's `development`):")
    # A pattern whose capture accepts the suffix, which is the form § 34 states,
    # and the facet's files: two pattern files and a changelog.
    suffixed = f'version = "(?P<{VERSION_CAPTURE}>[0-9]+\\.[0-9]+\\.[0-9]+(?:-dev)?)"'
    dev_files: list[config.Value] = [
        {"path": "build.txt", "kind": "regex", "pattern": suffixed,
         "replace": 'version = "{version}"'},
        {"path": "manifest.txt", "kind": "regex", "pattern": suffixed,
         "replace": 'version = "{version}"'},
        {"path": "CHANGELOG.md", "kind": "changelog"},
    ]
    minor = a_facet(files=dev_files, development={"suffix": "-dev", "next": "minor"})

    def dev_tree(version: str) -> str:
        return _a_tree({
            "build.txt": f'version = "{version}"\n',
            "manifest.txt": f'name = "m"\nversion = "{version}"\n',
            "CHANGELOG.md": "# Changelog\n\n## 0.1.0\n",
        })

    def carried(root: str) -> tuple[str | None, str | None, str | None]:
        return (_read(os.path.join(root, "build.txt")),
                _read(os.path.join(root, "manifest.txt")),
                _read(os.path.join(root, "CHANGELOG.md")))

    # ⛔ The absent key first: a cut does exactly what it did before the key, and
    # the step writes nothing.
    root = dev_tree("0.1.0")
    plain = a_facet(files=dev_files)
    applied_to(_Stated(root, **plain), "0.2.0")
    check("with no development step a cut writes the version cut and nothing else",
          carried(root) == ('version = "0.2.0"\n', 'name = "m"\nversion = "0.2.0"\n',
                            "# Changelog\n\n## 0.2.0\n\n## 0.1.0\n"),
          f"left {carried(root)!r}")
    before_step = carried(root)
    developed = develop(_Stated(root, **plain), None)
    check("and the step, asked anyway, holds nothing and writes nothing",
          developed is not None and not developed["holds"]
          and carried(root) == before_step
          and any("states no development step" in line for line in developed["report"]),
          f"answered {developed!r}")

    # ⛔ The cut read off a tree between two releases: the current version is the
    # development one, and the cut writes the release with no suffix left.
    root = dev_tree("0.2.0-dev")
    answer = planned(_Stated(root, **minor), "0.2.0")
    check("a plan over files carrying 0.2.0-dev reports that as the current version",
          answer["holds"] and [entry["current"] for entry in answer["files"][:2]]
          == ["0.2.0-dev", "0.2.0-dev"], f"read {answer['files']!r}")
    applied_to(_Stated(root, **minor), "0.2.0")
    build, manifest, logged = carried(root)
    check("and the cut writes 0.2.0 over it, the suffix dropped",
          build == 'version = "0.2.0"\n' and manifest == 'name = "m"\nversion = "0.2.0"\n',
          f"left {carried(root)!r}")
    developed = develop(_Stated(root, **minor), None)
    build, manifest, _ = carried(root)
    check("the step after the cut writes 0.3.0-dev in every pattern file",
          developed is not None and developed["holds"]
          and build == 'version = "0.3.0-dev"\n'
          and manifest == 'name = "m"\nversion = "0.3.0-dev"\n'
          and developed["written"] == ["build.txt", "manifest.txt"],
          f"left {carried(root)!r}, answered {developed!r}")
    check("and the changelog gains no entry for it",
          carried(root)[2] == logged, f"left {carried(root)[2]!r}")
    check("and the report names the rule that produced the version",
          developed is not None
          and any("the project's rule `next: minor`" in line for line in developed["report"]),
          f"said {developed['report'] if developed else None!r}")

    root = dev_tree("0.2.0")
    developed = develop(_Stated(root, **minor), "1.0.0")
    check("a version handed in is written whatever the rule states, and named as handed in",
          developed is not None and developed["holds"]
          and carried(root)[0] == 'version = "1.0.0-dev"\n'
          and any("handed in on the invocation" in line for line in developed["report"]),
          f"left {carried(root)!r}, answered {developed!r}")

    # ⛔ The step on the default after a version is branched (§ 34): the files carry the branched
    # version's development version, and the next one is produced from the branched version.
    root = dev_tree("0.2.0-dev")
    developed = develop(_Stated(root, **minor), None, branched="0.2.0")
    check("after branching 0.2.0 the default's files move from 0.2.0-dev to 0.3.0-dev",
          developed is not None and developed["holds"]
          and carried(root)[0] == 'version = "0.3.0-dev"\n'
          and carried(root)[1] == 'name = "m"\nversion = "0.3.0-dev"\n',
          f"left {carried(root)!r}, answered {developed!r}")
    before_step = carried(root)
    developed = develop(_Stated(root, **minor), None, branched="0.2.0")
    check("and asked again over 0.3.0-dev it stops and writes nothing",
          developed is not None and not developed["holds"] and carried(root) == before_step
          and any("not 0.2.0-dev" in line for line in developed["report"]),
          f"answered {developed!r}")

    # The stops, each writing nothing.
    for label, facet_used, version, given in (
        ("a `next: given` project handing in no version",
         a_facet(files=dev_files, development={"suffix": "-dev", "next": "given"}),
         "0.2.0", None),
        ("a version handed in that is not after the one the files carry",
         minor, "0.2.0", "0.1.9"),
        ("files already carrying a development version", minor, "0.2.0-dev", None),
        ("a version handed in that already carries the suffix", minor, "0.2.0", "0.3.0-dev"),
        ("an increment rule over a version that is not three dotted numbers",
         a_facet(files=[{"path": "build.txt", "kind": "regex",
                         "pattern": f'version = "(?P<{VERSION_CAPTURE}>[^"]+)"',
                         "replace": 'version = "{version}"'}],
                 development={"suffix": "-dev", "next": "patch"}),
         "2026.12", None),
    ):
        root = dev_tree(version)
        before_step = carried(root)
        developed = develop(_Stated(root, **facet_used), given)
        check(f"{label} stops and writes nothing",
              developed is not None and not developed["holds"]
              and carried(root) == before_step
              and developed["report"][0].startswith("Nothing was written"),
              f"answered {developed!r}")

    # ⛔ A post-cut write that fails on one file leaves every file unchanged, in
    # both ways it can fail: the second file's capture would not read the suffix
    # back, or the second file is not there.
    narrow: list[config.Value] = [
        dict(config.as_block(dev_files[0])),
        {"path": "manifest.txt", "kind": "regex",
         "pattern": f'version = "(?P<{VERSION_CAPTURE}>[0-9.]+)"',
         "replace": 'version = "{version}"'},
    ]
    root = dev_tree("0.2.0")
    before_step = carried(root)
    developed = develop(_Stated(root, **a_facet(
        files=narrow, development={"suffix": "-dev", "next": "minor"})), None)
    check("a capture that would not read the suffix back stops before any file is written",
          developed is not None and not developed["holds"]
          and carried(root) == before_step
          and "manifest.txt" in developed["report"][0],
          f"answered {developed!r}")
    root = dev_tree("0.2.0")
    os.remove(os.path.join(root, "manifest.txt"))
    before_step = carried(root)
    developed = develop(_Stated(root, **minor), None)
    check("a pattern file missing stops the step with the first file unwritten",
          developed is not None and not developed["holds"]
          and carried(root) == before_step,
          f"answered {developed!r}")
    # ⛔ The third way: a file that reads and cannot be written, which only the
    # write loop meets. ⚠️ A user that writes read-only files anyway has no such
    # file to plant, which the arm reports as a failure rather than a pass.
    root = dev_tree("0.2.0")
    locked = os.path.join(root, "manifest.txt")
    os.chmod(locked, 0o444)
    before_step = carried(root)
    developed = develop(_Stated(root, **minor), None)
    os.chmod(locked, 0o644)
    check("a pattern file that cannot be written stops the step with no file rewritten",
          developed is not None and not developed["holds"]
          and carried(root) == before_step
          and "manifest.txt" in developed["report"][0],
          f"answered {developed!r}")

    # ⚠️ An ordering nothing here can read is said, never passed over: a scheme
    # other than three dotted numbers is written, and the report names the
    # unanswered comparison.
    root = _a_tree({"build.txt": 'version = "2026.12"\n'})
    calendar = a_facet(files=[{"path": "build.txt", "kind": "regex",
                               "pattern": f'version = "(?P<{VERSION_CAPTURE}>[^"]+)"',
                               "replace": 'version = "{version}"'}],
                       development={"suffix": "-dev", "next": "given"})
    developed = develop(_Stated(root, **calendar), "2025.01")
    check("an ordering of another scheme is reported as not established",
          developed is not None
          and any("is not established" in line for line in developed["report"]),
          f"answered {developed!r}")

    print("\nWhat a publishing project is told, and what the facet's absence is:")
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    answer = planned(_Stated(root, **a_facet(publishes_packages=True)), "1.1.0")
    check("a publishing project is told the go is the person's, for this release",
          any("spent for ever" in line for line in answer["report"]),
          f"said {answer['report']!r}")

    # ⛔ The stated absence, and it is `None` rather than an empty plan: a caller
    # reading an empty plan would see a release that had nothing to do, where
    # what the project said is that it is not versioned at all.
    check("a project stating no file reads back as no plan rather than an empty one",
          plan(_Stated(_a_tree({})), "1.0.0") is None, "an empty plan came back")
    check("and apply answers the same way rather than writing nothing quietly",
          apply(_Stated(_a_tree({})), "1.0.0") is None, "an empty answer came back")

    print("\nEvery planted facet, through the reader this module reads the surface with:")
    # ⛔ The arm that keeps the fake above honest: a facet this module accepts
    # must be one the reader accepts, or the suite is asserting against a shape
    # no configuration can have. ⚠️ Each is loaded whole rather than validated in
    # part, which is the only reading the reader offers.
    for label, facet in (
        ("the regex facet the arms above use", a_facet()),
        ("the changelog facet", log),
        ("a facet with an optional file", facet_with_optional := a_facet(files=[
            {"path": "README.md", "kind": "regex",
             "pattern": f"v(?P<{VERSION_CAPTURE}>[0-9.]+)",
             "replace": "v{version}", "optional": True},
        ])),
        ("a facet whose CI owns the changelog", a_facet(changelog_ci_owned=True)),
        ("a facet that publishes packages", a_facet(publishes_packages=True)),
        ("a facet stating a development step",
         a_facet(development={"suffix": "-dev", "next": "minor"})),
    ):
        refusal = None
        try:
            config.load_text(
                _a_configuration_stating(facet), config.EXAMPLES, check_paths=False
            )
        except config.ConfigError as refused:
            refusal = str(refused)
        check(f"{label} loads through the reader", refusal is None,
              f"refused with {refusal!r}")
    del facet_with_optional

    print("\nA shipped example, resolved by the reader and driven through this module:")
    # ⛔ The arm that keeps the stand-in's *seam* honest, where the loop above
    # keeps its facet honest: every accessor this module reads is read here off
    # the reader's own `Config`, so a call the reader would refuse reddens it.
    for name in sorted(os.listdir(config.EXAMPLES)):
        if not name.endswith((".yaml", ".yml")):
            continue
        with open(os.path.join(config.EXAMPLES, name), encoding="utf-8") as handle:
            text = handle.read()
        resolved = config.load_text(text, config.EXAMPLES, check_paths=False)
        if resolved.release() is None:
            continue
        acts: tuple[tuple[str, Callable[[_Releasing, str], Optional[Plan]]], ...] = (
            ("plan", plan), ("apply", apply),
        )
        for label, act in acts:
            acted: Plan | None
            raised: str | None
            try:
                acted, raised = act(resolved, "9.9.9"), None
            except Exception as exc:  # noqa: BLE001 -- the arm reports any raise
                acted, raised = None, f"{type(exc).__name__}: {exc}"
            check(f"{name}: `{label}` runs against the reader's configuration",
                  raised is None and acted is not None, f"raised {raised!r}")
            if acted is not None:
                check(f"{name}: `{label}` reads the code root the reader states",
                      acted["code_root"] == resolved.code_root,
                      f"read {acted['code_root']!r}")
                # ⚠️ The example's paths are placeholders, so its files are
                # absent: what is asserted is that the plan was read rather than
                # raised, and that it refuses to write rather than writing half.
                check(f"{name}: `{label}` holds nothing for files that are not there",
                      not acted["holds"] and not acted.get("written"),
                      f"answered {acted!r}")
        break
    else:
        check("a shipped example states a file that carries a version", False,
              "no example states `release.carrier: list`, so nothing was driven")

    print("\nThis project's own answer:")
    # ⚠️ This repository's own root rather than the directory this module sits
    # in, which is the reader's own constant: a skills root is where a project
    # states its facts, and `scripts/` is not one.
    try:
        configuration = config.load(config.REPO_ROOT)
    except (config.ConfigError, OSError) as exc:
        check("this project's configuration loads", False, str(exc))
    else:
        own = _report(configuration)
        check("this project states whether any file carries a version",
              own["release"] is not None or bool(own["report"]),
              f"answered {own!r}")
        for line in own["report"]:
            print(f"        {line}")

    print()
    if failures:
        print(f"{len(failures)} failed: " + "; ".join(failures))
        return 1
    print("\nA release without its full test suite (§ 56):")
    import _release_runs_suite  # noqa: PLC0415

    def held_there(label: str, held: bool, detail: object = "", /) -> None:
        check(label, held, repr(detail))

    _release_runs_suite.hold_the_cut(held_there)
    if failures:
        print(f"{len(failures)} did not hold: {'; '.join(failures)}")
        return 1
    print("all held")
    return 0


def _a_configuration_stating(facet: config.Block) -> str:
    """An example's text with its `release` block replaced by this facet.

    ⛔ Composed off a shipped example rather than written here, for the reason
    every fixture in the reader beside this module is composed that way: a
    configuration written out in full would stop asserting the moment a key
    became required elsewhere, and the half of it that is a *fixture* would be
    invisible.
    """
    import yaml

    for name in sorted(os.listdir(config.EXAMPLES)):
        if not name.endswith((".yaml", ".yml")):
            continue
        with open(os.path.join(config.EXAMPLES, name), encoding="utf-8") as handle:
            loaded: object = yaml.safe_load(handle.read())
        data = config.as_block(config.as_value(loaded))
        if config.as_block(data.get("release")).get("carrier") == "list":
            placed: config.Block = {"carrier": "list"}
            placed.update(facet)
            data["release"] = placed
            written: str = yaml.safe_dump(data, allow_unicode=True)
            return written
    raise config.ConfigError(
        "release.carrier",
        "no example states a file that carries a version, so this suite has no "
        "configuration to place a planted facet into and would assert nothing.",
    )


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    what: str | None
    skills_root: str | None
    version: str | None
    next: str | None
    branched: str | None
    items: list[str] | None
    self_test: bool


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("what", nargs="?", choices=("plan", "apply", "develop"))
    parser.add_argument("--skills-root", default=None)
    parser.add_argument("--version", dest="version")
    parser.add_argument("--next", dest="next")
    parser.add_argument("--branched", dest="branched",
                        help="for `develop`: the version just branched, which the files carry "
                        "as its development version (§ 34)")
    parser.add_argument("--item", dest="items", action="append", default=None,
                        help="each item the release carries, where § 56 runs item tests")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv, namespace=_Arguments())

    if args.self_test:
        return self_test()

    root = args.skills_root or os.getcwd()
    if not config.configured(root):
        unconfigured: Report = {
            "release": None,
            "report": [
                "This project states no configuration, so nothing is known about "
                "whether any of its files carries a version. Write "
                "`.claude/mjolnir.yaml`; the keys are stated in the configuration "
                "surface shipped with the toolkit."
            ],
        }
        print(json.dumps(unconfigured, indent=2, ensure_ascii=False))
        return NO_FILES

    try:
        configuration = config.load(root)
    except (config.ConfigError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2

    if args.what is None:
        reported = _report(configuration)
        print(json.dumps(reported, indent=2, ensure_ascii=False))
        return 0 if reported["release"] is not None else NO_FILES

    if args.what == "develop":
        if args.version:
            parser.error("`develop` takes the next version as --next, never --version")
        developed = develop(configuration, args.next, args.branched)
        if developed is None:
            print(json.dumps(_report(configuration), indent=2, ensure_ascii=False))
            return NO_FILES
        print(json.dumps(developed, indent=2, ensure_ascii=False))
        if developed["holds"]:
            return 0
        stated = configuration.release() or {}
        return NO_FILES if stated.get("development") is None else 1

    if args.next or args.branched:
        parser.error(f"`{args.what}` takes --version; --next and --branched belong to `develop`")
    if not args.version:
        parser.error(f"`{args.what}` needs the version to cut: --version X.Y.Z")

    answer = (plan if args.what == "plan" else apply)(configuration, args.version, args.items)
    if answer is None:
        print(json.dumps(_report(configuration), indent=2, ensure_ascii=False))
        return NO_FILES
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return 0 if answer["holds"] else 1


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
