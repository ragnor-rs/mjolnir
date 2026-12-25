#!/usr/bin/env python3
"""The sweep that removes a working tree whose branch has landed.

The rule is stated once, in `config/schema.md` § 10 -> *Pruning a tree whose branch has landed*,
and this module performs the second of the two carriers that section states: the one on the event
that opens a session, for every landing the pass that merged could not reach. ⛔ Nothing here
restates the rule, and ⛔ **nothing here is a second reading of *has this landed*** -- that reading
is the claim's, performed by `claim.py`, and this module imports it rather than asking git itself.
A second oracle for the same question is two answers allowed to disagree, and the disagreement
would be resolved by deleting a tree.

What this module is for is the part the claim's own carrier has no business holding: which trees a
sweep may look at, what makes a tree too precious to remove however clean it reads, and what a
bounded run owes a reader about the trees it never got to.

⛔ **The destructive half is what the suite is written against.** A sweep that removes nothing
passes every red-side check there is, so each arm below has a **must-remove** plant beside its
must-keep one, and the preciousness oracle's exemptions were each verified by disabling the
exemption and watching the plant redden.

⚠️ No network in the suite. The landed reading's content arm answers from two local repositories,
which is the whole of what a landed branch is from a sweep's point of view; what a bare repository
cannot supply is the host's record of a merged pull request, which is the arm § 10 already requires
be named as unestablished rather than guessed.

Usage:
    prune.py hook                      answer a SessionStart payload on stdin
    prune.py merged                    answer a PostToolUse payload on stdin
    prune.py sweep --skills-root .     sweep this project's trees and report
    prune.py sweep --list              say what a sweep would remove, and remove nothing
    prune.py host-merged stop|forward --change <owner>/<repo>#<number>
                                       what the finishing role runs around a release
    prune.py --self-test               plant a violation per rule, then hold the rule
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import (
    IO,
    TYPE_CHECKING,
    Callable,
    Mapping,
    NoReturn,
    Optional,
    Protocol,
    runtime_checkable,
)

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import claim  # noqa: E402
import throttle  # noqa: E402

if TYPE_CHECKING:
    from config import Block, Config, Value

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. ⛔ The class is the hook's own and not
# the role's: a role's carrier declares itself in its own file, and one script can be both.
CARRIER_CLASS = "guard"

SURFACE = Path(__file__).resolve().parent.parent / "config" / "schema.md"


def _surface_text() -> str:
    """The surface's whole text, read through the one reader of its parts (`config.read_surface`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config  # noqa: PLC0415 -- the path is set one line up

    return config.read_surface(str(SURFACE))
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"
CARRIER_EVENT = "SessionStart"
# The event after a call, where the carrier on a merge the session made itself is registered.
MERGE_EVENT = "PostToolUse"
MERGE_ARM = "merged"

# The subsection this script is the carrier for, by the anchor the code host would give its
# heading -- the same bargain every citation of the surface makes: a reword that keeps the anchor
# costs this file nothing, and one that does not reddens here.
ANCHOR = "pruning-a-tree-whose-branch-has-landed"

# ⛔ The wall-clock bound, and it is **procedure rather than configuration**: what it exists to
# stay inside is the timeout on the hook entry in `hooks.json`, which is this plugin's value and
# not a project's. A per-tree cost is one host lookup, so a machine carrying nine trees outruns
# anything a project would have picked anyway.
#
# ⚠️ **The hazard it covers is not slowness.** A carrier killed on the harness's timeout emits
# nothing at all, so a half-finished sweep reads as a finished one -- which is the shape § 7 names
# as irreducible from inside a guard. Stopping early and *saying* so is the only form of that a
# carrier can hold, and the suite asserts this value is under the timeout the carrier registers.
BUDGET_SECONDS = 40

# ⛔ What one tree is allowed to cost, held back from the budget so the bound is real rather than
# checked between trees alone. A tree's own work is two host lookups, a fetch, a read of the
# machine's open-file table and then the release, which repeats the reading — so this is the
# measured worst case rounded up, not a guess at a typical one. What a landed tree adds, the host's
# confirmation and the base its branch landed on, is not in it: each is bounded on its own and is
# started only where the budget still holds that bound.
#
# ⚠️ **What it does not close is stated with it**: none of those calls carries a timeout of its
# own, so a tree whose lookups hang still outruns the event's limit. The reserve makes that the
# rare case instead of the ordinary one, and nothing outside those calls can close it.
RESERVE_SECONDS = 15

# The subsection the resource pass below performs, held to the surface the same way as `ANCHOR`.
RESOURCE_ANCHOR = "a-resource-whose-tree-is-gone"

# The subsection the stop after a merge performs, held to the surface the same way.
STOP_ANCHOR = "the-resource-a-merged-changes-tree-holds"

# The subsection the pass over what `tree_dir` holds performs, held to the surface like `ANCHOR`.
LEFTOVER_ANCHOR = "a-directory-under-tree_dir-that-is-no-longer-a-tree"

# What a removed or listed leftover is said with, in every report form.
LEFTOVER_REASON = "under tree_dir, not a registered tree, and holding no file"

# How many of a kept leftover's files its line names before it counts the rest.
LEFTOVER_SHOWN = 5

# ⛔ What the host's confirmation of a merge may cost, taken off the sweep's budget on that event
# rather than added past it: the two run under one registered timeout.
CONFIRM_TIMEOUT_SECONDS = 10

# Where `delete_branch` puts the published ref's deletion. ⛔ Read from § 2 and never defaulted:
# the other two values are a project saying the ref is somebody else's, and asking for a deletion
# under either is the refused second deletion § 2 measured.
PROCEDURE_DELETES = "procedure"

# ⛔ The value of `branch_model.prune_on_open` that makes the opening event's sweep list-only. The
# reader holds the key to `remove` or this; the default is removal.
OPEN_LISTS = "list"

# § 46's setting under which a person merges on the host and the sweep stops what that merge's
# tree holds, and the subsection stating the rule, held to the surface the same way as `ANCHOR`.
MERGE_MODE_KEY = "merge.mode"
MERGE_MODE_PERSON = "person_on_host"
PERSON_ANCHOR = "a-merge-a-person-makes-on-the-host"
# The subsection the fast-forward performs, whoever merged and whatever the setting holds.
SHARED_ANCHOR = "the-shared-checkout-after-a-merge"
# The arm the finishing role runs on a change the host reports merged.
HOST_MERGED_ARM = "host-merged"
HOST_MERGED_STEPS = ("stop", "forward")

# The injected readings the sweep is handed, each defaulting to the thing it stands in for.
Read = Callable[[str], Optional[claim.Status]]
Occupants = Callable[[str], Optional["list[tuple[int, str]]"]]
Standing = Callable[[str], bool]
Remove = Callable[[str, str], "tuple[str, Optional[str]]"]
Ahead = Callable[[str], "tuple[str, str]"]
Seconds = Callable[[], float]
Confirm = Callable[[Optional[str], Optional[str], str], "tuple[Optional[str], str]"]
HostRun = Callable[["list[str]", str], "tuple[int, str]"]
MainCheckout = Callable[[str], str]
# Asked of a tree whose branch has landed, ahead of its removal: the sentences it has to say.
Landed = Callable[[str, str], "list[str]"]
# Whether the host records a merged change for a branch: `(True, "")`, or `(False|None, why)`.
Confirmed = Callable[[str], "tuple[Optional[bool], str]"]
# Whether § 7 routes the item a branch names to the person: True, False, or None where unread.
Person = Callable[[str], Optional[bool]]
Stopper = Callable[
    [str, str, Optional[str], str, str, Optional[Path], Seconds], "list[str]"
]


@dataclass
class Registered:
    """One entry of `git worktree list`, as the sweep has to tell them apart."""

    path: str
    branch: str | None
    main: bool = False
    outside: bool = False
    prunable: bool = False
    locked: bool = False


@dataclass
class Verdict:
    """What the sweep decided about one tree, and why.

    ⛔ **`reason` is not optional and has no default.** § 10 requires a kept tree to be named with
    what kept it: a reader cannot rescue a file the report does not mention, and a sweep that keeps
    trees for reasons it does not state is indistinguishable from one that has stopped working.
    """

    path: str
    branch: str | None
    removed: bool
    reason: str
    paths: list[str] = field(default_factory=list)
    unestablished: list[str] = field(default_factory=list)
    # ⛔ Whether a person has something to do about this tree, and a field rather than a reading
    # of `reason`: the arms worth waking somebody for are a path they may want to rescue, a
    # question nothing could answer, and a removal that was refused -- and a carrier that found
    # those by matching its own prose would stop finding one the first time it was reworded.
    attention: bool = False
    # ⛔ A tree a list-only run reached the removal for and did not remove. It is the verdict a
    # sweep would have acted on, so it is neither `removed` nor kept by anything, and a report that
    # filed it under either would misstate what a removing run does with the same tree.
    listed: bool = False


@dataclass
class Orphan:
    """A resource the project's listing says is up, for a tree that is not one of this repository's.

    ⛔ **`outcome` has no default**, for `Verdict.reason`'s reason: a resource named with nothing
    said about what became of it reads as one somebody already dealt with.
    """

    tree: str
    resource: str
    outcome: str
    stopped: bool = False

    def line(self) -> str:
        return f"{self.resource} is up for `{self.tree}`, which is not a tree here — {self.outcome}"


@dataclass
class Leftover:
    """An entry directly under `tree_dir` that no registered worktree is at or under (§ 10).

    ⛔ **`holds` is what keeps it, and a non-empty one is never removed.** A directory holding no
    file is the shell a build tool recreates after its tree is gone; one holding a file may be the
    only copy of something, and nothing here can tell those apart.
    """

    path: str
    removed: bool = False
    listed: bool = False
    holds: list[str] = field(default_factory=list)
    why: str = ""

    def line(self) -> str:
        if self.removed:
            return f"removed {self.path} — {LEFTOVER_REASON}"
        if self.listed:
            return f"would remove {self.path} — {LEFTOVER_REASON}"
        if self.why:
            return f"kept {self.path} — not a registered tree, and {self.why}"
        shown = ", ".join(self.holds[:LEFTOVER_SHOWN])
        more = len(self.holds) - LEFTOVER_SHOWN
        shown += f", and {more} more" if more > 0 else ""
        return (
            f"kept {self.path} — not a registered tree, and it holds a file, so it is a "
            f"person's to remove ({shown})"
        )


@dataclass
class Report:
    """What one sweep did, including what it did not reach.

    ⛔ **`unreached` is part of the answer rather than a diagnostic** (§ 11): a sweep that looked at
    two of nine trees and said nothing has reported that nine trees are in order.
    """

    verdicts: list[Verdict] = field(default_factory=list)
    unreached: list[str] = field(default_factory=list)
    unestablished: list[str] = field(default_factory=list)
    orphans: list[Orphan] = field(default_factory=list)
    # What `tree_dir` holds that is not a registered tree (§ 10). ⛔ Every one is said, removed or
    # kept: a removal is an act on the machine, and a kept one is a person's to act on.
    leftovers: list[Leftover] = field(default_factory=list)
    # What a merge the host reports released beside the trees: a resource stopped ahead of a
    # removal (§ The loop → A merge a person makes on the host), and what became of the shared
    # checkout (§ The loop → The shared checkout after a merge). ⛔ Said wherever it is
    # not the ordinary no-op, since each is an act on the machine.
    after: list[str] = field(default_factory=list)

    @property
    def removed(self) -> list[Verdict]:
        return [v for v in self.verdicts if v.removed]

    @property
    def listed(self) -> list[Verdict]:
        return [v for v in self.verdicts if v.listed]

    @property
    def kept(self) -> list[Verdict]:
        return [v for v in self.verdicts if not v.removed and not v.listed]

    def lines(self) -> list[str]:
        out: list[str] = []
        for verdict in self.removed:
            out.append(f"removed {verdict.path} — {verdict.reason}")
        for verdict in self.listed:
            out.append(f"would remove {verdict.path} — {verdict.reason}")
        for verdict in self.kept:
            named = f" ({', '.join(verdict.paths)})" if verdict.paths else ""
            out.append(f"kept {verdict.path} — {verdict.reason}{named}")
        for verdict in self.verdicts:
            for item in verdict.unestablished:
                out.append(f"  unestablished: {item}")
        if self.unreached:
            # ⛔ The paths and not only the count. A count says a sweep stopped; the paths say
            # which trees a reader is still owed an answer about, and the next sweep is the only
            # thing that will give it.
            out.append(
                f"not looked at ({len(self.unreached)}, the budget of {BUDGET_SECONDS}s "
                f"ran out): {', '.join(self.unreached)}"
            )
        out += [orphan.line() for orphan in self.orphans]
        out += [leftover.line() for leftover in self.leftovers]
        out += self.after
        for item in self.unestablished:
            out.append(f"unestablished: {item}")
        return out

    def report(self) -> str:
        if not self.lines():
            return "no tree of this project has a landed branch to remove."
        return "\n".join(self.lines())

    def message(self) -> str:
        """The one-paragraph form a session's opening event carries, or empty for nothing to say.

        ⚠️ Empty where the sweep removed nothing and had nothing it could not establish: an event
        that fires on every session open may not narrate a no-op, and a tree kept because its
        branch has not landed is the ordinary state of a tree being worked in.
        """
        said = [f"removed {v.path} ({v.reason})" for v in self.removed]
        # ⛔ A tree a list-only sweep would remove is said on every open: nothing else will remove
        # it, so it is a person's to act on, and silence would be the accumulation the sweep ends.
        said += [f"would remove {v.path} ({v.reason})" for v in self.listed]
        # ⛔ The paths **and** what could not be established, because § 11's rule has no quiet
        # form: an unestablished half that reached only the full report is one a person never saw,
        # and the full report is reachable from the person-run arm alone.
        said += [
            f"kept {v.path} — {v.reason}"
            + (f" ({', '.join(v.paths)})" if v.paths else "")
            + (f" [not established: {'; '.join(v.unestablished)}]" if v.unestablished else "")
            for v in self.kept
            if v.attention
        ]
        said += [f"not looked at: {', '.join(self.unreached)}"] if self.unreached else []
        # ⛔ Every one, stopped or not: a stop the sweep ran on its own is an act a person is owed
        # a sentence about, and one it did not run is a resource still up with nobody watching it.
        said += [orphan.line() for orphan in self.orphans]
        said += self.after
        said += [f"not established: {i}" for i in self.unestablished]
        # ⛔ Its own paragraph under its own subsection: a reader told an entry was removed is
        # pointed at the rule that removed it, not at the landed-tree one.
        left = [leftover.line() for leftover in self.leftovers]
        paragraphs = ["Landed trees: " + "; ".join(said) + f". ({ANCHOR})"] if said else []
        if left:
            paragraphs.append("Tree directory: " + "; ".join(left) + f". ({LEFTOVER_ANCHOR})")
        return " ".join(paragraphs)

    def told(self) -> str:
        """Every tree this sweep examined, removed or kept, for the event after a merge.

        ⛔ **No attention filter.** That event answers an act the person has just taken, so a tree
        kept because the session stands in it is exactly what they need to hear -- the opening
        event's table keeps it quiet only because it would be said on every session open.
        """
        said = [f"removed {v.path} ({v.reason})" for v in self.removed]
        said += [f"would remove {v.path} ({v.reason})" for v in self.listed]
        said += [
            f"kept {v.path} — {v.reason}"
            + (f" ({', '.join(v.paths)})" if v.paths else "")
            + (f" [not established: {'; '.join(v.unestablished)}]" if v.unestablished else "")
            for v in self.kept
        ]
        said += [f"not looked at: {', '.join(self.unreached)}"] if self.unreached else []
        said += self.after
        said += [f"not established: {i}" for i in self.unestablished]
        return "; ".join(said) + "." if said else ""


# --------------------------------------------------------------------------------------------
# Which trees there are
# --------------------------------------------------------------------------------------------


def registered(root: str | Path, tree_dir: str | Path | None = None) -> list[Registered]:
    """Every worktree this repository has, each marked with what the sweep needs to tell it apart.

    ⛔ **Nothing is filtered out here.** A tree the sweep may not touch is still a tree the report
    names, by § 10's rule that a kept tree is named with what kept it -- and a tree dropped at this
    layer is a tree nothing ever mentions, which is how three helper trees outlived a merge on this
    repository with nothing reaping them.

    ⛔ **`outside` is read against the project's own `tree_dir` and not against the checkout.**
    Measured from both directions in one review: reading *nesting below the main checkout* instead
    makes a project whose `tree_dir` is **inside** its checkout -- which § 10 now makes the
    placement every project configures -- have every one of its work trees read as a helper's and
    prune nothing, while a worktree somebody cut by hand outside every tree directory is read as a
    candidate and has its branch and published ref deleted on a landed verdict.
    ⚠️ **The configured directory answers both**: a tree one level under it is this project's,
    whether or not that directory is inside the checkout, and a tree anywhere else is nobody's
    business here. ⛔ **`claim.a_work_tree` is where that comparison lives**, this carrier holding
    no second copy of it -- the release's single lookup and this enumeration ask one question.

    ⛔ **`-z`, because a newline in a path is otherwise a record boundary.** Git's own
    documentation recommends it for exactly that, and the consequence was not cosmetic: a truncated
    path reaches the release as the tree to remove, where the ref deletion happens regardless and
    the removal silently fails.

    `prunable` and `locked` are read rather than ignored: the first is a registration whose
    directory is already gone, and the second is a tree git refuses to remove with one `--force`.
    """
    proc = claim.git(root, "worktree", "list", "--porcelain", "-z")
    found: list[Registered] = []
    main_tree: str | None = None
    path: str | None = None
    branch: str | None = None
    prunable = locked = False

    def flush() -> None:
        nonlocal path, branch, prunable, locked
        if path is not None:
            found.append(_entry(path, branch, main_tree, tree_dir, prunable, locked))
        path, branch, prunable, locked = None, None, False, False

    for field in proc.stdout.split("\0"):
        if field.startswith("worktree "):
            flush()
            path = field[len("worktree ") :]
            if main_tree is None:
                main_tree = path
        elif field.startswith("branch "):
            ref = field[len("branch ") :]
            if ref.startswith(claim.REFS_PREFIX):
                branch = ref[len(claim.REFS_PREFIX) :]
        elif field == "prunable" or field.startswith("prunable "):
            prunable = True
        elif field == "locked" or field.startswith("locked "):
            locked = True
    flush()
    return found


def _entry(
    path: str,
    branch: str | None,
    main_tree: str | None,
    tree_dir: str | Path | None,
    prunable: bool,
    locked: bool,
) -> Registered:
    main = main_tree is not None and os.path.realpath(path) == os.path.realpath(main_tree)
    if main:
        outside = False
    else:
        # ⛔ **One reading, asked here by an enumeration and one subsection up by a single
        # lookup** — § 10's scope is the configured directory at exactly one level, and holding it
        # in two places is holding two answers. ⚠️ **The fallback is inside that reading rather
        # than beside it**: handed no directory, it answers *not nested below the checkout*, which
        # is weaker in both directions and is what a caller with no configuration gets. Neither
        # the hook nor the person-run arm is such a caller.
        outside = main_tree is not None and not claim.a_work_tree(path, main_tree, tree_dir)
    return Registered(
        path=path,
        branch=branch,
        main=main,
        outside=outside,
        prunable=prunable,
        locked=locked,
    )


# ⛔ **The anchoring and the containment both live in `claim`**, which is where the work-tree
# reading they serve lives: this carrier held its own copy of each, and a copy of a rule is a
# second answer allowed to drift from the first. `claim.tree_root` carries the anchor and the
# measurement behind it; the comparison is inside `claim.a_work_tree`.


# --------------------------------------------------------------------------------------------
# Clean is not disposability
# --------------------------------------------------------------------------------------------


def covered(path: str, patterns: list[str]) -> str | None:
    """The `regenerable` entry that covers this ignored path, or None.

    § 10 states the matching: each entry is a path matched with the shell's own glob rules, from
    the right, against the ignored path **and against each directory above it** -- so a bare name
    matches wherever it appears and an entry naming a directory covers everything beneath it.

    ⛔ A pattern this language cannot compare declines rather than raising, and declining means
    *not covered*, which keeps the tree. The direction is the whole point: an entry that fails to
    match exempts nothing, and the tree it was written to protect survives.
    """
    here = PurePosixPath(path.strip("/"))
    candidates = [here, *here.parents]
    for pattern in patterns:
        # ⛔ **A leading separator anchors the entry at the tree's own root**, which is the one
        # shape a project writes from habit and the one a right-anchored match silently ignores:
        # every ignore file in the world spells a root-relative directory `/build`, and an entry
        # that matched nothing at all would leave a project's stated value inert with the tree
        # kept forever and no sentence saying why.
        anchored = pattern.startswith("/")
        wanted = pattern.lstrip("/") if anchored else pattern
        for candidate in candidates:
            if str(candidate) in ("", "."):
                continue
            try:
                if candidate.match(wanted) and not (anchored and str(candidate) != wanted):
                    return pattern
            except ValueError:
                continue
    return None


def only_links(where: Path) -> bool:
    """Whether everything at `where` is a symlink, however deep.

    ⛔ **A symlink is never precious, however it is ignored** (§ 10). A tree preparation step that
    plants ignored symlinks into every tree it prepares makes every correctly prepared tree
    permanently precious under a literal reading of the oracle, and then nothing is ever pruned --
    while removing the tree unlinks them and loses not a byte.

    ⚠️ **The symlink test comes before the directory test**, which is the ordering the rule needs: a
    symlink *to* a directory answers `is_dir()` and would otherwise be walked through into whatever
    it points at -- material outside the tree, which no removal of the tree would touch and which a
    walk would nonetheless read as a reason to keep it.
    """
    if where.is_symlink():
        return True
    if where.is_dir():
        try:
            return all(only_links(child) for child in where.iterdir())
        except OSError:
            # Unreadable is not empty: the caller reads False as *something is in there*, which
            # keeps the tree.
            return False
    return False


def precious(tree: str, regenerable: list[str]) -> tuple[list[str], list[str]]:
    """`(the paths that make this tree precious, what could not be established)`.

    ⛔ **A porcelain status is not the oracle.** It does not report ignored files and a removal
    deletes them anyway: measured in one project, where a tree holding a session credential for an
    external service and a pulled-back output directory reported clean and lost both, and the
    credential could only be re-minted by an interactive login. So the oracle is
    tracked-or-untracked changes **plus** any ignored path that `regenerable` does not cover.

    ⛔ **A reading that fails is a reason to keep the tree and is returned as one.** A status that
    could not be taken and a tree with nothing in it are the same answer otherwise, and the wrong
    one of the two deletes data.
    """
    # ⛔ **`--untracked-files=all` is the load-bearing flag and the measurement says so.** Without
    # it a directory whose whole content is ignored collapses into the *topmost* untracked
    # directory above it, so a tree holding `a/b/cache/` is reported as holding `a/` -- and then a
    # `regenerable` entry naming the cache matches nothing, the tree is kept forever, and the
    # project's own statement is silently inert. Measured here as a fixture that declared its cache
    # regenerable and was kept anyway. ⚠️ **`--ignored=matching` is the cheaper of two correct
    # choices rather than the fix**: with the flag above in place, `traditional` reports
    # `a/b/cache/object` and `matching` reports `a/b/cache/`, and the parents walk in `covered`
    # resolves both -- what `matching` buys is a report naming the directory rather than every file
    # under it. Re-measured on this change, the first wording of this comment having credited the
    # wrong flag.
    #
    # ⛔ **`-z`, which is the only way these paths arrive unmangled.** Without it git quotes any
    # path outside ASCII as octal escapes, so a `regenerable` entry naming such a directory never
    # matches its own paths; and a newline in a path is a record boundary. With `-z` every record
    # is NUL-terminated and nothing is quoted.
    proc = claim.git(
        tree,
        "status",
        "--porcelain",
        "--ignored=matching",
        "--untracked-files=all",
        "-z",
        check=False,
    )
    if proc.returncode != 0:
        return [], [f"what `{tree}` holds could not be read: {proc.stderr.strip()}"]
    keeping: list[str] = []
    # ⛔ A rename or a copy carries **two** NUL-terminated paths and every other code carries one,
    # so the second is consumed here rather than being read as a record of its own. ⚠️ And the
    # split on ` -> ` this replaces was applied to every line, including ignored ones: an ignored
    # path whose own name contained that sequence was tested under a name that was not its own, so
    # the file the oracle exists for was neither matched nor named.
    records = [field for field in proc.stdout.split("\0") if field]
    index = 0
    while index < len(records):
        record = records[index]
        index += 1
        if len(record) < 4:
            continue
        code, named = record[:2], record[3:]
        if code and code[0] in ("R", "C"):
            # The original path, which is not what is in the tree now.
            index += 1
        if code != "!!":
            # Tracked or untracked: git already knows the path and nothing else does. This is the
            # half a porcelain status does answer, and it is kept whole rather than judged.
            keeping.append(named)
            continue
        if covered(named, regenerable):
            continue
        if only_links(Path(tree) / named):
            continue
        keeping.append(named)
    return keeping, []


def unpushed(tree: str, ref_sha: str | None) -> tuple[list[str], list[str]]:
    """`(the tree's commits the landed reading never saw, what could not be established)`.

    ⛔ **The oracle above reads files and a commit is not a file, which is how the worst defect of
    this carrier's first draft got past it.** Measured: a branch pushed, squash-merged, and then
    committed to once more without pushing reads **landed** -- the landed test is taken against the
    *published* ref, which is diff-equal to the integration branch -- while `git status` is empty,
    because the work is committed. The tree was removed and the local branch force-deleted, so the
    follow-up fix survived only as a dangling object.

    ⚠️ **Divergence in either direction keeps the tree**, not only being ahead: a tree whose branch
    somebody else has advanced is a tree whose content this reading did not answer about.

    ⛔ **An unreadable comparison keeps it too**, which is the same direction every other arm of
    this oracle fails in.
    """
    if not ref_sha:
        return [], ["which commit the landed reading was taken on"]
    head = claim.git(tree, "rev-parse", "HEAD", check=False)
    if head.returncode != 0:
        return [], [f"what `{tree}` has committed could not be read: {head.stderr.strip()}"]
    if head.stdout.strip() == ref_sha:
        return [], []
    carried = claim.git(tree, "log", "--oneline", f"{ref_sha}..HEAD", check=False)
    if carried.returncode != 0:
        return [], [
            f"whether `{tree}` carries commits the landed reading did not see "
            f"({carried.stderr.strip()})"
        ]
    lines = [line for line in carried.stdout.splitlines() if line.strip()]
    if lines:
        return lines, []
    # The tree is behind rather than ahead: no commit of its own, and still not the state the
    # reading answered about.
    return [], [
        f"`{tree}` is not at the commit the landed reading was taken on, and carries no commit "
        "of its own"
    ]


# --------------------------------------------------------------------------------------------
# The sweep
# --------------------------------------------------------------------------------------------


def _landed(root: str | Path, remote: str, tree_dir: str | Path | None = None,
            held: dict[str, tuple[int, str]] | None = None) -> Read:
    """The default reading: the claim's own, asked per branch.

    ⚠️ **The tree directory goes with it**, so the reading this sweep reports is the same one every
    other route takes: without it the claim's tree arm is blind, and a kept tree's reason loses the
    sentence naming the session working in it. ⛔ Not the sweep's *verdict* -- that is `occupants`
    one arm down, which reads the machine rather than the repository.
    """

    def read(branch: str) -> claim.Status:
        # ⛔ One read of the host's activity listing for every tree's reading, never one per tree:
        # the listing is not filtered by ref (issue 695). Held over the readings alone, so a release
        # between them reads the claim from the host as it stands.
        with claim.one_activity_read(held):
            return claim.status(root, branch, remote, tree_dir=tree_dir)

    return read


def sweep(
    root: str | Path,
    regenerable: list[str],
    delete_branch: str,
    *,
    tree_dir: str | Path | None = None,
    teardown: str | None = None,
    resource_up: str | None = None,
    left_behind: claim.StackLeft | None = None,
    resources_running: str | None = None,
    resource_stop: str | None = None,
    here: str | None = None,
    remote: str = "origin",
    budget: float = BUDGET_SECONDS,
    reserve: float = RESERVE_SECONDS,
    clock: Seconds = time.monotonic,
    read: Read | None = None,
    occupants: Occupants | None = None,
    remove: Remove | None = None,
    standing: Standing | None = None,
    only: str | None = None,
    listing: bool = False,
    on_landed: Landed | None = None,
    forward: Callable[[str], "Forward"] | None = None,
    confirm: Confirmed | None = None,
    person: Person | None = None,
    give_back: Callable[[str], str] | None = None,
) -> Report:
    """Remove every tree whose branch has landed, and report what was kept and why.

    `on_landed` is asked of each landed tree ahead of its removal, for a merge a person made on
    the host (§ The loop → A merge a person makes on the host). `forward` is asked once per base a
    landed tree's branch was cut from, after every tree (§ The loop → The shared checkout after a
    merge). ⛔ A list-only run asks neither, since both act on the machine.

    `listing` takes every reading a removing run takes and stops at the removal: the tree it would
    have removed is a `listed` verdict, no tree, branch, ref or registration is touched, and no
    resource whose tree is gone is stopped. ⛔ The
    decision is `_decide`'s in both runs, so the two cannot disagree about which tree goes.

    `give_back` is `claim.release`'s: what gives a removed tree's places back. `left_behind` is
    its reading of what the tree's stack left, and what became of each goes in the verdict.

    `only` narrows the sweep to the tree holding that one branch, which is what the carrier on a
    merge the session made asks for. ⛔ Every other tree is passed over without a verdict: it is the
    sweep on the event that opens a session that owes a reader those, and a merge carrier that
    named them would narrate every tree on the machine after each merge.

    The injected callables are how the suite plants an arm away and how it asserts the arms are
    reached in the order the rule states; each defaults to the thing it stands in for. ⛔ **`read`
    is `claim.status` and not a reimplementation of it**, which is the whole of this module's
    relationship to *has this landed*.
    """
    read = read if read is not None else _landed(root, remote, tree_dir, {})
    occupants = occupants if occupants is not None else claim.foreign_occupants
    standing = standing if standing is not None else (lambda path: claim.standing_in(path, here))
    report = Report()
    started = clock()
    # ⛔ The budget's remainder, asked when a command is about to start: the reserve past it is
    # what the removal after it still costs.
    remove = remove if remove is not None else _remover(
        root, remote, delete_branch, lambda: budget - (clock() - started), teardown, resource_up,
        give_back, left_behind,
    )
    try:
        trees = registered(root, tree_dir)
    except claim.ClaimError as error:
        # ⛔ The one failure that is the whole sweep's: with no list of trees there is nothing to
        # report per tree, and saying so is the only honest answer.
        report.unestablished.append(
            f"which trees this repository has: {' '.join(str(error).split())}"
        )
        return report
    if only is not None:
        trees = [tree for tree in trees if tree.main or tree.branch == only]
    bases: list[str] = []

    # What an answer nobody could take leaves undone. ⛔ Never *nothing was released*: the tree's
    # own removal is § 10's and goes on without it.
    withheld = " and ".join(
        (["nothing its tree holds was stopped"] if on_landed is not None else [])
        + (["the shared checkout was left where it is"] if forward is not None else [])
    )

    def in_time(what: str) -> bool:
        """Whether one more bounded lookup still fits the run, said where it does not."""
        if budget - (clock() - started) >= CONFIRM_TIMEOUT_SECONDS:
            return True
        report.unestablished.append(f"{what}: the time this run may take ran out first")
        return False

    def landed(branch: str, path: str) -> None:
        # ⛔ Before the removal, which deletes the local branch and the base recorded beside it.
        # ⛔ And only on the host's record of a merged change: the landed reading's content arm
        # asks no host, and a change closed unmerged releases nothing.
        if confirm is not None:
            unread = f"whether `{branch}` was merged on the host, so {withheld}"
            if not in_time(unread):
                return
            merged, why = confirm(branch)
            if merged is None:
                report.unestablished.append(f"{unread}: {why}")
            if not merged:
                return
        if on_landed is not None:
            report.after.extend(on_landed(branch, path))
        if forward is None:
            return
        if not in_time(f"which branch `{branch}` landed on, so the shared checkout was not "
                       "fast-forwarded for it"):
            return
        try:
            base, _recorded = claim.base_branch(root, remote, branch,
                                                timeout=CONFIRM_TIMEOUT_SECONDS)
        except claim.ClaimError as error:
            report.unestablished.append(
                f"which branch `{branch}` landed on, so the shared checkout was not "
                f"fast-forwarded for it: {' '.join(str(error).split())}"
            )
            return
        if base not in bases:
            bases.append(base)

    asking = (on_landed is not None or forward is not None) and not listing
    for index, tree in enumerate(trees):
        if tree.main:
            continue
        # ⛔ **The reserve and not the budget**, because a bound tested only on entry lets a tree
        # start with a second to spare and then spend two host lookups, a fetch and a read of the
        # machine — after which the harness kills the run and it emits nothing, which is the exact
        # outcome the bound exists to convert into a sentence.
        if clock() - started >= budget - reserve:
            # ⛔ Everything from here on is unreached rather than clean, and the remaining entries
            # are named rather than counted alone.
            report.unreached = [t.path for t in trees[index:] if not t.main]
            break
        try:
            report.verdicts.append(
                _decide(
                    tree,
                    regenerable=regenerable,
                    read=read,
                    occupants=occupants,
                    standing=standing,
                    remove=remove,
                    listing=listing,
                    ahead=_ahead(root, teardown, resource_up, lambda: budget - (clock() - started),
                                 left_behind),
                    landed=landed if asking else None,
                    person=person,
                )
            )
        except Exception as error:  # noqa: BLE001 -- one tree's failure is not the sweep's
            # ⛔ **Contained per tree, and the reason is the record rather than the robustness.**
            # Measured: one tree's reading raising — a remote that cannot be reached, which is the
            # ordinary state of this hook on a dead network — unwound past the report and
            # discarded every verdict already produced, **including removals that had already
            # happened**, after which the session was told that nothing was examined and nothing
            # removed. A destructive act whose record is destroyed with the exception is worse
            # than the exception.
            report.verdicts.append(
                Verdict(
                    tree.path,
                    tree.branch,
                    False,
                    f"nothing could be established about it ({type(error).__name__})",
                    unestablished=[" ".join(str(error).split())],
                    attention=True,
                )
            )
    # ⚠️ Registrations whose directories are gone are cleared here rather than reported forever.
    # Nothing is at stake in one — the tree it named does not exist — and a sweep that left them
    # standing would say the same sentence about the same absence at every session open.
    # ⛔ Not on a list-only run, which writes nothing to the repository at all.
    if not listing and any(tree.prunable for tree in trees):
        claim.git(root, "worktree", "prune", check=False)
    # ⛔ The whole sweep's and never one merge's: the carrier after a merge narrows to one tree,
    # and what `tree_dir` holds besides it is the opening event's to say.
    if only is None and tree_dir is not None:
        try:
            _leftovers(report, root, tree_dir, listing=listing)
        except Exception as error:  # noqa: BLE001 -- the verdicts above are already acts
            # ⛔ Contained for the reason one tree's failure is, and said as unread, never empty.
            report.unestablished.append(
                f"what the tree directory holds besides its trees ({type(error).__name__}): "
                f"{' '.join(str(error).split())}"
            )
    for base in bases:
        if forward is None:
            break
        # ⛔ Inside the bound like every other act here: a fetch started with nothing left is one
        # the harness kills, and then the run emits nothing at all.
        if budget - (clock() - started) < CONFIRM_TIMEOUT_SECONDS:
            report.unestablished.append(
                f"the shared checkout's `{base}` was not fast-forwarded: the time this run may "
                "take ran out first"
            )
            continue
        try:
            moved = forward(base)
        except Exception as error:  # noqa: BLE001 -- the verdicts above are already acts
            report.unestablished.append(
                f"the shared checkout's `{base}` was not fast-forwarded ({type(error).__name__})"
            )
            continue
        # ⛔ A reading that failed is no outcome of the checkout, and is said as unestablished.
        if moved.failed:
            report.unestablished.append(moved.said)
        elif not moved.level:
            report.after.append(moved.said)
    if resources_running:
        try:
            _gone_trees(
                report,
                root,
                tree_dir,
                resources_running,
                resource_stop,
                lambda: budget - (clock() - started),
                list_only=listing,
            )
        except claim.ClaimError as error:
            # ⛔ Contained for the reason one tree's failure is: the verdicts above are already
            # acts, and an exception here would discard their record.
            report.unestablished.append(
                "which resources are up for a tree that is gone: "
                f"{' '.join(str(error).split())}"
            )
    return report


def _listed(
    root: str | Path, command: str, left: float
) -> tuple[list[tuple[str, str]], list[str], str | None]:
    """`claim.resources_listed` within what is left of this run's time, never under the floor."""
    bound = min(claim.RESOURCE_UP_SECONDS, left)
    if bound < claim.RESOURCE_UP_FLOOR_SECONDS:
        return [], [], (
            f"it was not asked: {max(bound, 0):.0f}s were left of the time this run may take"
        )
    return claim.resources_listed(root, command, bound)


def _gone_trees(
    report: Report,
    root: str | Path,
    tree_dir: str | Path | None,
    listing: str,
    stop: str | None,
    left: Seconds,
    *,
    list_only: bool = False,
) -> None:
    """Name every listed resource whose tree is gone, and stop it only where `stop` is stated.

    The rule is § 10's *A resource whose tree is gone* and is not restated here. ⛔ Asked after
    the trees, so a tree this sweep just removed reads as gone, and its resource with it.
    `tree_dir` is what decides whether a gone path was a tree this procedure cut.
    """
    pairs, unread, why = _listed(root, listing, left())
    if why is not None:
        report.unestablished.append(
            f"which resources are up for a tree that is gone: the listing went unanswered: {why}"
        )
        return
    report.unestablished += [
        f"a line the resource listing printed names no tree, so it was not read: {line}"
        for line in unread
    ]
    # ⛔ **Gone is a path that is not there**, never a path that is not one of this repository's
    # trees: a listing that reaches the whole machine names another clone's live stack too, and
    # reading that as gone handed it to the stop. Reproduced in this pass's own review.
    gone = [(tree, resource) for tree, resource in pairs if not os.path.lexists(tree)]
    if not stop:
        report.orphans += [
            Orphan(tree, resource, "nothing stops it: this project states no stop command")
            for tree, resource in gone
        ]
        return
    if list_only:
        # ⛔ The stop is an act, and a list-only run performs none: each resource is named with
        # what a removing sweep would do about it.
        report.orphans += [
            Orphan(tree, resource, (
                "a removing sweep runs the stop command on it where the path is under this "
                "project's tree directory; a list runs none, so it is still up"
            ))
            for tree, resource in gone
        ]
        return
    main = claim.main_checkout(root)
    ran: list[Orphan] = []
    for tree, resource in gone:
        if not claim.a_work_tree(tree, main, tree_dir):
            # ⛔ Named and not stopped: a path outside the tree directory is not a tree this
            # procedure cut, so what ran there is not this sweep's to stop.
            report.orphans.append(Orphan(tree, resource, (
                "the stop command was not run: the path is not under this project's tree "
                "directory, so it was not a tree this procedure cut"
            )))
            continue
        bound = min(claim.RESOURCE_UP_SECONDS, left())
        if bound < claim.TEARDOWN_FLOOR_SECONDS:
            report.orphans.append(Orphan(tree, resource, (
                f"the stop command was not run: {max(bound, 0):.0f}s were left of the time this "
                "run may take, and it is not started with less than "
                f"{claim.TEARDOWN_FLOOR_SECONDS}s"
            )))
            continue
        said, _, failed = claim.run_at_checkout(
            root,
            stop,
            bound,
            {claim.TREE_VARIABLE: tree, claim.RESOURCE_VARIABLE: resource},
            stderr=subprocess.STDOUT,
        )
        if failed is not None:
            report.orphans.append(Orphan(
                tree, resource,
                f"the stop command failed, so it is still up: {failed}"
                + claim._ended(said),  # noqa: SLF001 -- the sibling's own cut
            ))
            continue
        ran.append(Orphan(tree, resource, ""))
    if not ran:
        return
    # ⛔ Read back rather than believed: a stop that exited zero is a claim about the resource,
    # and the listing is what answers it.
    after, _, why = _listed(root, listing, left())
    for orphan in ran:
        if why is not None:
            orphan.outcome = (
                "the stop command exited zero, and whether it is gone could not be read back: "
                f"{why}"
            )
        elif (orphan.tree, orphan.resource) in after:
            orphan.outcome = "the stop command exited zero and the listing still names it"
        else:
            orphan.outcome = (
                "stopped by the project's stop command, and the listing no longer names it"
            )
            orphan.stopped = True
        report.orphans.append(orphan)


def holding(where: Path) -> tuple[list[str], str | None]:
    """`(every file at or under `where`, why it could not be read)` -- a symlink is not a file.

    ⛔ **The symlink test comes first**, for `only_links`'s reason: a link to a directory would
    otherwise be walked into material outside the tree. ⛔ **Unreadable is not empty**: a
    directory that could not be listed is returned as a reason, which keeps the entry.
    """
    if where.is_symlink():
        return [], None
    if not where.is_dir():
        return [where.name], None
    found: list[str] = []
    try:
        children = sorted(where.iterdir())
    except OSError as error:
        return [], f"what `{where}` holds could not be read ({type(error).__name__})"
    for child in children:
        files, why = holding(child)
        if why is not None:
            return [], why
        found += [f"{child.name}/{name}" if child.is_dir() and not child.is_symlink() else name
                  for name in files]
    return found, None


def _registered_at(root: str | Path, tree_dir: str | Path) -> tuple[set[str], str | None]:
    """`(each registered tree's real path, why the list could not be read)`.

    ⛔ **A prunable registration is not a tree**: git marks one whose `.git` is gone, and a
    directory recreated at its path is a shell like any other. Counted as a tree, a list-only run
    -- which clears no registration -- passed over an entry the removing run then removed.
    """
    try:
        return {
            os.path.realpath(tree.path) for tree in registered(root, tree_dir) if not tree.prunable
        }, None
    except claim.ClaimError as error:
        return set(), " ".join(str(error).split())


def _identity(path: Path) -> tuple[int, int] | None:
    try:
        held = path.stat()
    except OSError:
        return None
    return held.st_dev, held.st_ino


def _under(entry: str, trees: set[str]) -> bool:
    """Whether a registered tree is this entry or anywhere below it.

    ⛔ **Compared by the file's identity and not by its spelling** where both exist: on a
    case-insensitive filesystem a tree git recorded in another case is the same directory, and a
    string comparison read it as a leftover holding a file and told the person to remove it.
    """
    if any(tree == entry or tree.startswith(entry + os.sep) for tree in trees):
        return True
    mine = _identity(Path(entry))
    if mine is None:
        return False
    for tree in trees:
        for place in (Path(tree), *Path(tree).parents):
            if _identity(place) == mine:
                return True
    return False


def _emptied(where: Path) -> str | None:
    """Remove `where` holding only directories and symlinks, or say what stopped it.

    ⛔ **Bottom-up, with a removal that refuses anything else**: only a symlink is unlinked and
    only an empty directory is removed, so a file written in since the entry was read stops the
    removal instead of going with it. A recursive delete removes whatever is there when it runs.
    """
    if where.is_symlink():
        where.unlink()
        return None
    if not where.is_dir():
        return f"`{where.name}` appeared in it while it was being removed"
    for child in sorted(where.iterdir()):
        stopped = _emptied(child)
        if stopped is not None:
            return stopped
    where.rmdir()
    return None


Registrations = Callable[["str | Path", "str | Path"], "tuple[set[str], Optional[str]]"]


def _leftovers(
    report: Report,
    root: str | Path,
    tree_dir: str | Path,
    *,
    listing: bool = False,
    registrations: Registrations | None = None,
) -> None:
    """Remove each entry under `tree_dir` that is no tree and holds no file; name every other one.

    The rule is § 10's *A directory under `tree_dir` that is no longer a tree* and is not restated
    here. ⛔ Asked after the trees, so a tree this sweep just removed is gone and whatever
    recreated its shell since is what this pass reads.
    """
    where = claim.tree_root(tree_dir, claim.main_checkout(root))
    if where is None:
        return
    base = Path(where)
    if not os.path.lexists(base):
        # No tree was ever cut here: there is nothing to hold and nothing unread.
        return
    try:
        entries = sorted(base.iterdir())
    except OSError as error:
        # ⛔ Unread, never empty: a directory that could not be listed may hold anything.
        report.unestablished.append(
            f"what `{base}` holds besides its trees: it could not be read "
            f"({type(error).__name__})"
        )
        return
    reading = registrations if registrations is not None else _registered_at
    trees, why = reading(root, tree_dir)
    if why is not None:
        report.unestablished.append(f"which entries under `{base}` are trees: {why}")
        return
    for entry in entries:
        real = os.path.realpath(entry)
        if _under(real, trees):
            continue
        files, unread = holding(entry)
        if unread is not None:
            report.leftovers.append(Leftover(str(entry), why=unread))
            continue
        if files:
            report.leftovers.append(Leftover(str(entry), holds=files))
            continue
        if listing:
            report.leftovers.append(Leftover(str(entry), listed=True))
            continue
        # ⛔ **Read the registrations again at the removal**, so a tree registered at this entry
        # since the first read is kept. It narrows the window and does not close it: a tree being
        # cut exists before git lists it, which is what the refusing removal below is for.
        again, why = reading(root, tree_dir)
        if why is not None or _under(real, again):
            report.leftovers.append(Leftover(
                str(entry),
                why=(f"whether it became a tree could not be read again: {why}" if why else
                     "it became a registered tree while this sweep ran"),
            ))
            continue
        try:
            stopped = _emptied(entry)
        except OSError as error:
            report.leftovers.append(Leftover(
                str(entry), why=f"its removal stopped ({type(error).__name__}: {error})"
            ))
            continue
        if stopped is not None:
            report.leftovers.append(Leftover(
                str(entry), why=f"its removal stopped, what remains being kept: {stopped}"
            ))
            continue
        report.leftovers.append(Leftover(str(entry), removed=True))


def _decide(
    tree: Registered,
    *,
    regenerable: list[str],
    read: Read,
    occupants: Occupants,
    standing: Standing,
    remove: Remove,
    listing: bool = False,
    ahead: Ahead | None = None,
    landed: Callable[[str, str], None] | None = None,
    person: Person | None = None,
) -> Verdict:
    """One tree, in the order § 10 states -- and the order is part of the rule.

    The cheap local readings come before the one that reaches a host, and the caller's own tree is
    answered before anything else is asked about it: a tree this process is standing in is a
    **stop** rather than a skip, and nothing a sweep could learn about it changes that.
    """
    def kept(
        reason: str,
        *,
        paths: list[str] | None = None,
        unestablished: list[str] | None = None,
        attention: bool = False,
    ) -> Verdict:
        return Verdict(
            tree.path,
            tree.branch,
            False,
            reason,
            paths=paths if paths is not None else [],
            unestablished=unestablished if unestablished is not None else [],
            attention=attention,
        )

    if tree.outside:
        return kept(
            "it is not under this project's tree directory, so it is not a tree this procedure "
            "cut and not this sweep's to remove"
        )
    if tree.prunable:
        # ⚠️ A registration whose directory is already gone. Bookkeeping rather than data, and
        # saying so every session is how a channel stops being read — so it is reported once in
        # the full report and the sweep's own `git worktree prune` clears it.
        return kept("its directory is already gone; the registration is what is left of it")
    if standing(tree.path):
        # ⛔ Stated as the stop it is, with what clears it: leaving. ⚠️ And where no exit is
        # available -- a session pinned to its tree when it was launched -- the skip is correct and
        # the tree is a later sweep's, which is the one case the wording was always right about.
        return kept(
            "this session is standing in it; leaving is what clears that, and where no exit is "
            "available a later sweep removes it"
        )
    if tree.branch is None:
        return kept(
            "no branch is checked out in it, so whether its work landed cannot be read",
            unestablished=["which branch this tree holds"],
            attention=True,
        )

    held = read(tree.branch)
    if held is None:
        return kept(
            "the claim on its branch could not be read",
            unestablished=[f"whether `{tree.branch}` has landed"],
            attention=True,
        )
    spent = held.liveness is not None and held.liveness.landed
    if not spent:
        # ⛔ Not landed covers every other reading of § 10's table plus a reading that failed, and
        # the report says which. ⚠️ None of them is removable here, and which of them owes a person
        # anything is that section's to say rather than a list kept here.
        reason = (
            held.liveness.reason
            if held.liveness is not None
            else "nothing could be read about its claim"
        )
        missing = list(held.liveness.unestablished) if held.liveness else []
        live = held.liveness is not None and held.liveness.live
        # ⛔ § 7's route to the person, asked only of a claim nothing shows work behind: such a
        # claim is the person's, so it is said to nobody as a question. An unread route keeps the
        # claim's own reading and names what it lost.
        theirs = person(tree.branch) if person is not None and not live else False
        if theirs:
            return kept(
                f"its branch `{tree.branch}` is the person's to write by hand, and nothing is "
                "committed to it yet",
                unestablished=missing,
            )
        if theirs is None:
            missing.append(f"whether `{tree.branch}` is an item the person writes by hand")
        # ⛔ **Live is the reading that owes a person nothing, and the line is § 10's own.** A
        # branch somebody is working is the ordinary state of a tree and narrating it on every
        # session open is how a channel stops being read. An **orphaned candidate** is a person's
        # call by that same table -- the section says the sweep that finds one states both readings
        # and *asks* -- so it is said, and so is a reading that failed. ⚠️ A **provisional** reading
        # is said here too, which is the safe direction for this consumer and not a contradiction of
        # § 10's *read it again*: what a sweep over trees surfaces is a tree, and the remedy for the
        # reading is the reader's, one `status` later.
        # ⚠️ Either way the full report names the unestablished half; what this decides is only
        # whether the event that opens a session says it unprompted.
        return kept(
            f"its branch `{tree.branch}` has not landed: {reason}",
            unestablished=missing,
            attention=held.liveness is None or not held.liveness.live,
        )

    carried, unread = unpushed(tree.path, held.ref_sha)
    if carried or unread:
        # ⛔ Before the file oracle and not after it: this is the arm that answers about work git
        # already has, which is the half a status cannot see at all.
        return kept(
            "its branch has landed and the tree carries commits the landed reading never saw",
            paths=carried,
            unestablished=unread,
            attention=True,
        )

    if landed is not None:
        # ⚠️ Asked of a landed tree whether or not the oracle below keeps it: what the merge
        # released is the merge's, and a tree kept for its files still holds a resource and a base
        # that has moved on. ⛔ Not of one carrying commits the reading never saw, which is work.
        landed(tree.branch, tree.path)

    keeping, unknown = precious(tree.path, regenerable)
    if keeping or unknown:
        # ⛔ Every path, and no cap on how many are listed. A bound here would be a sweep naming
        # twenty files and silently dropping the twenty-first, which reads to a person as the whole
        # of what the tree holds -- and the one file they needed to rescue is as likely to be past
        # the cut as before it.
        return kept(
            "its branch has landed and it holds files no rebuild writes again",
            paths=sorted(keeping),
            unestablished=unknown,
            attention=True,
        )

    there = occupants(tree.path)
    if there is None:
        return kept(
            "whether another session is working in it could not be read, and unreadable is not "
            "idle",
            unestablished=[f"who is working in `{tree.path}`"],
            attention=True,
        )
    if there:
        who = ", ".join(f"{command} ({pid})" for pid, command in there)
        return kept(f"another session is working at or below it: {who}")

    if listing:
        # ⛔ Every reading above was taken. What the removal still asks inside the release -- the
        # teardown, then whether a resource is up -- is `ahead`'s, so a tree the removal would keep
        # on those is kept here too rather than listed.
        kept_for, proviso = ahead(tree.path) if ahead is not None else ("", "")
        if kept_for:
            return kept(kept_for, attention=True)
        return Verdict(
            tree.path,
            tree.branch,
            False,
            "its branch has landed and nothing keeps it; a removing sweep removes it"
            + (f", {proviso}" if proviso else ""),
            listed=True,
        )
    done, failed = remove(tree.branch, tree.path)
    if failed:
        # ⛔ Said on the event that opens a session rather than only to a run nobody reads: a
        # landed tree the removal refused is the one kept state that is neither ordinary nor
        # self-clearing, and a sweep that swallowed it would keep refusing in silence every time.
        return kept(
            f"its branch has landed and the release did not complete: {failed}", attention=True
        )
    # ⛔ **The removal is read back, never inferred from the absence of a refusal.** `claim.release`
    # reads its own removal back and raises, which arrives above as `failed`; this holds the sweep
    # to the disk whatever remover it was handed.
    if Path(tree.path).exists():
        return kept(
            "its branch has landed and the removal reported success while the tree is still "
            f"there — {done}",
            unestablished=[f"why `{tree.path}` could not be removed"],
            attention=True,
        )
    return Verdict(tree.path, tree.branch, True, done)


def _ahead(
    root: str | Path, teardown: str | None, resource_up: str | None, left: Seconds,
    left_behind: claim.StackLeft | None = None,
) -> Ahead:
    """What the release asks before it removes, taken without removing: `(kept for, proviso)`.

    ⛔ **The release runs the teardown and then reads `resource_up`**, and a list-only run may run
    neither the teardown nor anything after it. So where a teardown is stated the verdict rests on
    it, and is said with that proviso; where only `resource_up` is stated the check is read, since
    it writes nothing, and a tree it would keep is kept here with the release's own reason.

    What the stack left is read here only where no teardown runs before it, and is named and never
    removed: whether another tree lists it too is the removing run's to ask.
    """

    def leaving(tree: str) -> tuple[str, str]:
        if left_behind is None:
            return "", ""
        lines, unanswered = claim.lines_for_tree(root, tree, left_behind.listing, left())
        if unanswered is not None:
            return (
                "its branch has landed and what its stack left went unanswered, so a removing "
                f"sweep keeps it: {unanswered}"
            ), ""
        if not lines:
            return "", ""
        return "", (
            f"once what its stack left is removed, or kept with its reason: {'; '.join(lines)}"
        )

    def run(tree: str) -> tuple[str, str]:
        if teardown:
            return "", (
                "once the teardown it runs first succeeds and leaves nothing up; a list runs no "
                "teardown, so that part is not established"
                + (", nor is what its stack left" if left_behind is not None else "")
            )
        if not resource_up:
            return leaving(tree)
        up, unanswered = claim.read_resource_up(root, tree, resource_up, left())
        if unanswered is not None:
            return (
                "its branch has landed and whether a resource started from it is still up went "
                f"unanswered, so a removing sweep keeps it: {unanswered}"
            ), ""
        if up:
            return (
                "its branch has landed and a resource started from it is still up, so a removing "
                f"sweep keeps it: {up}"
            ), ""
        return leaving(tree)

    return run


def _remover(
    root: str | Path,
    remote: str,
    delete_branch: str,
    left: Seconds | None = None,
    teardown: str | None = None,
    resource_up: str | None = None,
    give_back: Callable[[str], str] | None = None,
    left_behind: claim.StackLeft | None = None,
) -> Remove:
    """The removal, with `delete_branch` deciding whether the published ref is reached.

    ⛔ **Under `host` and under `never` the ref is not this carrier's**, and the two differ in why
    rather than in what happens here: under `host` it is already gone, and asking again is the
    second deletion § 2 measured as `422` and as a landing that reads unfinished; under `never` the
    project has said nobody deletes it. ⚠️ **A kept ref costs the loop nothing** -- a landed claim
    claims no work item -- so the arm is affordable rather than merely permitted.

    ⛔ **Never forced.** Every refusal `claim.release` can raise here is a tree the sweep has
    already decided it may not remove, or a reading the sweep could not take; forcing past either
    is the automatic claim-breaking § 10 forbids, and there is nobody present to override it.

    ⚠️ **And no tree directory is handed over, which is a statement rather than an omission**: the
    two readings it feeds are both unreachable from here. The tree is always named, so nothing is
    resolved from a branch; and the guard that asks whether a claim is held in a tree here is
    short-circuited by `spent`, every branch this carrier releases having landed.
    """

    def run(branch: str, tree: str) -> tuple[str, str | None]:
        try:
            return (
                claim.release(
                    root,
                    branch,
                    tree,
                    remote,
                    keep_ref=delete_branch != PROCEDURE_DELETES,
                    teardown=teardown,
                    resource_up=resource_up,
                    left_behind=left_behind,
                    seconds_left=left,
                    give_back=give_back,
                ),
                None,
            )
        except claim.ClaimError as error:
            return "", " ".join(str(error).split())

    return run


# --------------------------------------------------------------------------------------------
# The event that opens a session
# --------------------------------------------------------------------------------------------


class Reader(Protocol):
    """What this carrier reads off the configuration reader beside it."""

    @property
    def REFUSAL_PREFACE(self) -> str: ...  # noqa: N802 -- the reader's own constant

    @property
    def STOP_LIMIT(self) -> int: ...  # noqa: N802 -- the reader's own constant

    def read_or_why(self, skills_root: str = ...) -> tuple[Config | None, str]: ...

    def hook_root(self, cwd: str | None, project_dir: str | None = ...) -> str: ...

    def why_refused(self, skills_root: str = ...) -> str: ...

    def load(self, skills_root: str = ..., *, check_paths: bool = ...) -> Config: ...


class RootView(Protocol):
    """One code root's configuration, as the merge event reads it."""

    @property
    def code_root(self) -> str: ...

    def get(self, path: str, default: Value = None) -> Value: ...


@runtime_checkable
class Rooted(Protocol):
    """A configuration carrying a view per code root."""

    @property
    def views(self) -> Mapping[str, RootView]: ...


class Sweeper(Protocol):
    """`sweep`, as the two events call it."""

    def __call__(
        self,
        root: str | Path,
        regenerable: list[str],
        delete_branch: str,
        *,
        tree_dir: str | Path | None = ...,
        teardown: str | None = ...,
        resource_up: str | None = ...,
        left_behind: claim.StackLeft | None = ...,
        resources_running: str | None = ...,
        resource_stop: str | None = ...,
        here: str | None = ...,
        budget: float = ...,
        only: str | None = ...,
        listing: bool = ...,
        on_landed: Landed | None = ...,
        forward: Callable[[str], Forward] | None = ...,
        confirm: Confirmed | None = ...,
        person: Person | None = ...,
        give_back: Callable[[str], str] | None = ...,
    ) -> Report: ...


def _stated(value: Value) -> str | None:
    """A configured text value, or None where the key is unwritten."""
    return value if isinstance(value, str) else None


def _texts(value: Value) -> list[str]:
    """A configured list of texts, or none where the key is unwritten."""
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def shared_reader() -> Reader | None:
    """The configuration reader beside this script, or None where it is gone.

    ⛔ Read through it and never parsed here: a second reader is a second set of defaults, and two
    sets drift apart with nothing noticing.
    """
    try:
        import config  # noqa: PLC0415 -- the path is set at import time above
        return config
    except Exception:  # noqa: BLE001 -- a session must not be interrupted by this
        return None


def answer(payload: Block, *, run: Sweeper | None = None) -> dict[str, str]:
    """The `SessionStart` answer for one payload.

    ⛔ **Silence in a project that states no configuration**, per § 7: this hook is addressed by its
    event and reaches every project the person who installed it opens. The one message such a
    project gets is the invitation, which the sibling hook on this event owns -- a second message
    here would be that exception being broken rather than used.

    ⛔ **And silence under `in_place`**: a project that cuts no tree has none to prune, which is a
    stated configuration rather than a sweep with nothing to do.

    ⚠️ **`systemMessage` and never `additionalContext`.** What the sweep has to say is addressed to
    the person -- a tree removed, or a path they may want to rescue -- and the context channel would
    hand it to a session that cannot act on it and then carry it into every reply.
    """
    reader = shared_reader()
    if reader is None:
        return {}
    cwd = str(payload.get("cwd") or ".")
    try:
        loaded, stop = reader.read_or_why(reader.hook_root(cwd))
    except Exception:  # noqa: BLE001 -- an unreachable reader says nothing, as above
        return {}
    if stop:
        # ⚠️ Absent and unreadable are different answers and only the first is silent (§ 7): a
        # project whose file has a typo in it would otherwise read as a project that wrote none.
        #
        # ⛔ **And the answer carries the reader's own stop whole**, which is § 19's rule at *the
        # answer carries the reader's own stop* and the reason this arm asks `read_or_why` rather
        # than `load`: the class name this arm used to send — `ConfigError` — is the one word a
        # reader cannot act on, while the stop the reader had already composed names the key.
        # Measured on an adopting project refused by a newly required key: about twenty tool calls
        # through this plugin's source to recover a string the hook had been handed and discarded.
        # ⚠️ **And it is the only thing this event says about that state**, which is why the cause
        # belongs in it rather than only in the CLI arm: this answer is a line to the person by the
        # docstring's own channel rule, so nothing else carries the key to whoever opened the
        # session.
        #
        # ⛔ The cut and the class prefix are `refusal_text`'s and are not composed here, by that
        # subsection's own one-implementation rule: copies of a cut disagree the first time one of
        # them is reworded.
        return {"systemMessage": (
            "Landed trees: this project's configuration did not resolve, so no tree was examined. "
            f"{reader.REFUSAL_PREFACE} {stop}"
        )}
    if loaded is None:
        return {}
    if loaded.get("branch_model.kind") != "worktree":
        return {}
    running: Sweeper = run if run is not None else sweep
    stated = _stated(loaded.get("branch_model.tree_dir"))
    try:
        on_landed, forward, confirm = host_merge_carriers(loaded, loaded.code_root,
                                                          loaded.skills_root)
        report = running(
            loaded.code_root,
            _texts(loaded.get("branch_model.regenerable")),
            str(loaded.get("host.landing.delete_branch") or ""),
            # ⛔ The configured value as stated, resolved against the **main checkout** inside
            # the sweep — never joined to the code root here, which is the tree this session
            # happens to be standing in.
            tree_dir=stated,
            teardown=_stated(loaded.get("branch_model.teardown")),
            resource_up=_stated(loaded.get("branch_model.resource_up")),
            left_behind=claim.stack_left(loaded.get),
            give_back=claim.place_giver(loaded.skills_root),
            resources_running=_stated(loaded.get("branch_model.resources_running")),
            resource_stop=_stated(loaded.get("branch_model.resource_stop")),
            # ⛔ **The session's directory and not this process's.** The one stop between a live
            # session and the removal of its own tree is *standing in it*, and a hook runs in a
            # process of its own; every other hook in this plugin reads the session's directory
            # from the payload, and reading `getcwd()` here made that stop depend on an unstated
            # guarantee about where hooks are run.
            here=cwd,
            # ⚠️ Only `list` is read as list-only: the key unwritten, or `remove`, is the removing
            # sweep, and any other value is the reader's to refuse before this is reached.
            listing=loaded.get("branch_model.prune_on_open") == OPEN_LISTS,
            on_landed=on_landed,
            forward=forward,
            confirm=confirm,
            person=persons_of(loaded.skills_root),
        )
    except Exception as error:  # noqa: BLE001 -- nothing here may interrupt a session
        return {"systemMessage": (
            f"Landed trees: the sweep did not run ({type(error).__name__}), so no tree was "
            "examined and none was removed."
        )}
    said = report.message()
    return {"systemMessage": said} if said else {}


def persons_of(skills_root: str) -> Person:
    """Whether § 7 routes the item a branch names to the person, read off the item.

    ⚠️ A tracker read on the event that opens a session, made only for a tree whose claim
    nothing shows work behind and only where the project states a route to the person; it is
    bounded by `claim.ROUTE_TIMEOUT_SECONDS`, and a read cut short is unread rather than either
    answer. A branch naming no item readably is unread too, never *not the person's*.
    """

    def theirs(branch: str) -> bool | None:
        return claim.route_of(claim.item_in_branch(branch), skills_root=skills_root,
                              timeout=claim.ROUTE_TIMEOUT_SECONDS).person

    return theirs


def person_merges(view: RootView) -> bool:
    """Whether the project states that a person merges on the host (§ 46's `merge.mode`)."""
    try:
        return view.get(MERGE_MODE_KEY) == MERGE_MODE_PERSON
    except Exception:  # noqa: BLE001 -- an unread setting is the default's
        return False


Carriers = tuple[Optional[Landed], Optional[Callable[[str], "Forward"]], Optional[Confirmed]]


def host_merge_carriers(view: RootView, root: str, skills_root: str | None) -> Carriers:
    """`(the stop ahead of a removal, the fast-forward after the sweep, the host's confirmation)`.

    The fast-forward and the confirmation are handed over whatever `merge.mode` holds
    (§ The loop → The shared checkout after a merge). ⛔ The stop is `person_on_host`'s alone, and
    is there only where `stop_on_merge` is on, the reader having held it beside both commands it
    needs. The confirmation gates both of the others on the host's record of a merged change.
    """
    stop: Landed | None = None
    if person_merges(view) and view.get("branch_model.stop_on_merge") is True:
        tree_dir = _stated(view.get("branch_model.tree_dir"))
        up = str(view.get("branch_model.resource_up"))
        down = str(view.get("branch_model.resource_stop"))
        store = _store(skills_root)
        started = time.monotonic()

        def stop(branch: str, _path: str) -> list[str]:
            def left() -> float:
                return BUDGET_SECONDS - RESERVE_SECONDS - (time.monotonic() - started)

            said = stop_held(root, branch, tree_dir, up, down, store, left, sweeping=True)
            return [f"merged on the host, `{branch}`: {line}" for line in said]

    def forward(base: str) -> Forward:
        return forward_shared(root, base, timeout=CONFIRM_TIMEOUT_SECONDS)

    def confirm(branch: str) -> tuple[bool | None, str]:
        return merged_on_host(root, branch)

    return stop, forward, confirm


def change_view(loaded: RootView, slug: str, skills_root: str) -> tuple[RootView | None, str]:
    """`(the code root the change is in, "")`, or `(None, why)`.

    ⛔ Where the project carries several, the change names its own repository, so the root is the
    one whose `host.repo` that is, and not the one this call was made from: a call made from
    another root would move that root's checkout for a merge it never had. A change in no single
    root the project states is said and acts on none; the call's own root answers only where it
    states no repository to read the change against. ⚠️ A project of one code root is its own
    answer and nothing is compared: there is no second checkout to mistake for it.
    """
    views = list(loaded.views.values()) if isinstance(loaded, Rooted) else []
    if len(views) > 1:
        named = [v for v in views if str(v.get("host.repo") or "").lower() == slug.lower()]
        if len(named) == 1:
            return named[0], ""
        view, why = root_view(loaded, os.path.abspath(skills_root))
        if view is not None and str(view.get("host.repo") or "").lower() not in ("", slug.lower()):
            return None, f"`{slug}` is the repository of no single code root this project states"
        return view, why
    return root_view(loaded, os.path.abspath(skills_root))


def host_merged(
    step: str,
    change: str,
    skills_root: str,
    *,
    run: HostRun | None = None,
    reader: Reader | None = None,
) -> tuple[int, str]:
    """`(exit, what was said)` for the finishing role, on a change the host reports merged.

    `stop` is § The loop's *A merge a person makes on the host* and runs before the tree is
    released. `forward` is its *The shared checkout after a merge* and runs after the release,
    whoever merged. Both run under every merge mode. Each acts only once the host reports the
    change merged. The exits: 0 performed, or a checkout left untouched for a stated case, the
    sentence saying which; 4 the host does not report the change merged, so nothing is done; 1 a
    reading that failed; 2 a configuration or a change that could not be read. ⛔ Each stop of
    `forward` speaks of this command and the checkout, so that none reads as the tree's release
    having failed.
    """
    kept, cited = (
        ("nothing was released", PERSON_ANCHOR) if step == "stop" else
        ("nothing was released by this command and the shared checkout was left untouched",
         SHARED_ANCHOR)
    )
    reader = reader if reader is not None else shared_reader()
    if reader is None:
        return 2, f"⛔ the configuration reader is not reachable, so {kept}."
    try:
        loaded, stop = reader.read_or_why(skills_root)
    except Exception as error:  # noqa: BLE001 -- a verdict rather than a traceback
        return 2, f"⛔ the configuration reader stopped, so {kept}: {error}"
    if stop or loaded is None:
        return 2, (f"⛔ this project's configuration did not resolve, so {kept}. "
                   f"{reader.REFUSAL_PREFACE} {stop}" if stop else
                   "this project states no configuration, so nothing here is this route's.")
    found = re.fullmatch(r"(?P<slug>[\w.-]+/[\w.-]+)#(?P<number>\d+)", change.strip())
    if not found:
        return 2, f"⛔ {change!r} is not a change as `<owner>/<repo>#<number>`."
    view, unplaced = change_view(loaded, found.group("slug"), skills_root)
    if view is None:
        return 2, f"⛔ {kept}: {unplaced}."
    branch, base, why = merged_change(found.group("slug"), found.group("number"),
                                      view.code_root, run=run)
    if branch is None:
        return 4, f"{why}, so {kept} ({cited})."
    if step == "stop":
        if view.get("branch_model.stop_on_merge") is not True:
            return 0, ("`branch_model.stop_on_merge` is not on here, so nothing was stopped "
                       f"for `{branch}`.")
        started = time.monotonic()
        said = stop_held(
            view.code_root, branch, _stated(view.get("branch_model.tree_dir")),
            str(view.get("branch_model.resource_up")),
            str(view.get("branch_model.resource_stop")),
            _store(loaded.skills_root),
            lambda: BUDGET_SECONDS - (time.monotonic() - started),
        )
        if not said:
            return 0, f"no tree here holds `{branch}`, so nothing was stopped."
        return 0, "; ".join(said)
    if not base:
        return 1, (f"the host reports `{branch}` merged and names no base branch, so the shared "
                   "checkout was left untouched.")
    moved = forward_shared(view.code_root, base)
    # ⛔ A checkout left untouched because it holds work is an outcome; one left untouched because
    # a reading failed is not, and exits as the failure it is.
    return (1 if moved.failed else 0), moved.said


def hook(
    stream: IO[str],
    out: IO[str] | None = None,
    answering: Callable[[Block], dict[str, str]] | None = None,
) -> int:
    """Answer one payload. ⛔ Interrupts nothing, whatever happens here."""
    out = out if out is not None else sys.stdout
    answering = answering if answering is not None else answer
    try:
        from config import as_value  # noqa: PLC0415 -- the path is set at import time above

        parsed: object = json.load(stream)
        payload = as_value(parsed)
        answered = answering(payload if isinstance(payload, dict) else {})
    except Exception:  # noqa: BLE001 -- a session must not be interrupted by this
        return 0
    if answered:
        print(json.dumps(answered), file=out)
    return 0


# --------------------------------------------------------------------------------------------
# The event after a merge the session made itself
# --------------------------------------------------------------------------------------------


def confirmed_merge(
    slug: str | None, number: str | None, cwd: str, *, run: HostRun | None = None
) -> tuple[str | None, str]:
    """`(the branch the host reports merged, "")`, or `(None, why nothing is examined)`.

    ⛔ **The host's record and never the call's exit.** A merge queued behind the host's automatic
    merge exits zero having merged nothing, so the change's own state is what licenses the sweep.
    ⚠️ A change the command named by no number is the one open on the branch the call was made
    from, which is why the client is run in the session's directory.
    """
    branch, _base, why = merged_change(slug, number, cwd, run=run)
    return branch, why


def _printed(proc: "subprocess.CompletedProcess[str]") -> str:
    """What the client printed: its body where it answered, both streams where it did not."""
    return proc.stdout if proc.returncode == 0 else throttle.refused_text(proc.stdout, proc.stderr)


def _unread(printed: str, unread: str) -> str:
    """Why a host record went unread, a refusal for a rate limit named with its wait.

    ⛔ Still unread, and still releasing nothing: a throttle is no answer about the
    record. It is named as one so the sweep is run again once the wait has passed,
    rather than at once.
    """
    found = throttle.reading(printed)
    return unread if found is None else throttle.noted(unread, found)


def merged_on_host(
    root: str | Path, branch: str, remote: str = "origin", *, run: HostRun | None = None
) -> tuple[bool | None, str]:
    """`(True, "")` where the host records a merged change for `branch`, else `(False|None, why)`.

    ⛔ The sweep's gate on what a merge releases beside its tree (§ The loop → A merge a person
    makes on the host, and → The shared checkout after a merge): the landed
    reading it removes trees on has a content arm that consults no host, and
    a change closed unmerged releases nothing. `None` is a record that could not be read, which
    releases nothing either and is reported rather than read as merged or unmerged.
    """
    url = claim.remote_url(root, remote)
    slug = claim.host_slug(url) if url else None
    if not slug:
        return None, "the remote is not the code host, so no merged change could be asked about"
    args = ["pr", "list", "--repo", slug, "--head", branch, "--state", "merged",
            "--json", "number"]
    try:
        if run is not None:
            code, out = run(args, str(root))
        else:
            proc = subprocess.run(["gh", *args], cwd=str(root), capture_output=True, text=True,
                                  timeout=CONFIRM_TIMEOUT_SECONDS)
            code, out = proc.returncode, _printed(proc)
    except Exception as error:  # noqa: BLE001 -- an unread record releases nothing
        return None, f"the host's record of `{branch}` could not be read ({type(error).__name__})"
    if code != 0:
        return None, _unread(out, f"the host's record of `{branch}` could not be read")
    try:
        listed: object = json.loads(out or "[]")
    except json.JSONDecodeError:
        return None, f"the host's record of `{branch}` did not parse"
    if isinstance(listed, list) and listed:
        return True, ""
    return False, f"the host records no merged change for `{branch}`"


def merged_change(
    slug: str | None, number: str | None, cwd: str, *, run: HostRun | None = None
) -> tuple[str | None, str, str]:
    """`(the merged change's head branch, its base branch, "")`, or `(None, "", why)`.

    `confirmed_merge`'s reading, with the base the change landed on beside it: what the shared
    checkout is fast-forwarded to (§ The loop → The shared checkout after a merge). ⛔ A change
    the host reports open or closed unmerged comes back as `None`, which releases nothing.
    """
    args = ["pr", "view", *([number] if number else []), "--json",
            "state,headRefName,baseRefName"]
    if slug:
        args += ["--repo", slug]
    named = f"{slug or 'this repository'}#{number}" if number else "the change on this branch"
    try:
        if run is not None:
            code, out = run(args, cwd)
        else:
            proc = subprocess.run(
                ["gh", *args], cwd=cwd, capture_output=True, text=True,
                timeout=CONFIRM_TIMEOUT_SECONDS,
            )
            code, out = proc.returncode, _printed(proc)
    except Exception as error:  # noqa: BLE001 -- an unread record examines nothing
        return None, "", (f"the host's record of {named} could not be read "
                          f"({type(error).__name__})")
    if code != 0:
        return None, "", _unread(out, f"the host's record of {named} could not be read")
    from config import as_block, as_value  # noqa: PLC0415 -- the path is set at import time

    try:
        parsed: object = json.loads(out or "{}")
    except json.JSONDecodeError:
        return None, "", f"the host's record of {named} did not parse"
    record = as_block(as_value(parsed))
    state = str(record.get("state") or "")
    branch = str(record.get("headRefName") or "")
    if state != "MERGED":
        return None, "", f"the host reports {named} as {state or 'nothing'}, not merged"
    if not branch:
        return None, "", f"the host reports {named} merged and names no branch"
    return branch, str(record.get("baseRefName") or ""), ""


def stop_held(
    root: str | Path,
    branch: str,
    tree_dir: str | Path | None,
    resource_up: str,
    resource_stop: str,
    store: Path | None,
    left: Seconds,
    *,
    now: float | None = None,
    sweeping: bool = False,
) -> list[str]:
    """Stop what the merged branch's tree holds, keep the tree, and say what was done.

    The rule is § 10's *The resource a merged change's tree holds* and is not restated here.
    Returns the sentences the merge event carries, empty where no tree holds the branch.
    `left` answers how many seconds this event still has.

    `sweeping` is the same stop asked ahead of a removal, for a merge a person made on the host
    (§ The loop → A merge a person makes on the host): a tree holding nothing says nothing, since
    the sweep runs on every open, and no sentence says the tree is kept, since the removal is next.
    """
    tail = "" if sweeping else "; the tree is kept"
    try:
        tree = claim.tree_for_branch(root, branch, tree_dir)
    except claim.ClaimError as error:
        return [f"which tree holds `{branch}` could not be read, so nothing was stopped: "
                f"{' '.join(str(error).split())}"]
    if tree is None:
        return []
    up, why = claim.resources_up(root, tree, resource_up, left())
    if why is not None:
        return [f"what {tree} holds went unanswered, so nothing was stopped: {why}"]
    if not up:
        # ⛔ Nothing up is what a place waits on, whoever stopped it: the session may have taken
        # its resource down by hand and left the backgrounded place standing.
        given = enforce_release_tree(store, tree, now)
        if given:
            return [f"{tree} holds nothing that is up, so nothing was stopped, and "
                    f"{_places(given)}{tail}"]
        if sweeping:
            return []
        return [f"{tree} holds nothing that is up, so nothing was stopped and the tree is kept"]
    said: list[str] = []
    for resource in up:
        bound = min(claim.RESOURCE_UP_SECONDS, left())
        if bound < claim.TEARDOWN_FLOOR_SECONDS:
            said.append(
                f"{resource} in {tree} was not stopped: {max(bound, 0):.0f}s were left of the "
                f"time this event may take, and a stop is not started with less than "
                f"{claim.TEARDOWN_FLOOR_SECONDS}s"
            )
            continue
        printed, _, failed = claim.run_at_checkout(
            root,
            resource_stop,
            bound,
            {claim.TREE_VARIABLE: os.path.realpath(tree),
             claim.RESOURCE_VARIABLE: resource},
            stderr=subprocess.STDOUT,
        )
        if failed is not None:
            said.append(
                f"{resource} in {tree}: the stop command failed, so it is still up: {failed}"
                + claim._ended(printed)  # noqa: SLF001 -- the sibling's own cut
            )
    # ⛔ Read back rather than believed, and the place released only on a tree read as holding
    # nothing: a place given back while the resource runs lets a second holder past the cap.
    after, why = claim.resources_up(root, tree, resource_up, left())
    if why is not None:
        return said + [
            f"whether {tree} still holds {', '.join(up)} could not be read back, so no place was "
            f"released: {why}"
        ]
    for resource in up:
        if resource in after:
            if not any(line.startswith(f"{resource} in {tree}:") for line in said):
                said.append(f"{resource} in {tree}: the stop command exited zero and the check "
                            "still prints it")
        else:
            said.append(f"stopped {resource} in {tree}")
    if after:
        return said + [f"{tree} still holds {', '.join(after)}, so no place was released and "
                       "the tree is kept"]
    if store is None:
        # ⛔ Unread, never "held nothing": with no store named, whether a place is held is unknown.
        return said + ["no lease store could be named, so whether it held a place is unknown "
                       f"and none was released{tail}"]
    given = enforce_release_tree(store, tree, now)
    return said + [f"{_places(given)}{tail}"]


def _places(given: list[Block]) -> str:
    """What a tree's released places are said as."""
    if not given:
        return "it held no place on an exclusive resource"
    return f"released {len(given)} place(s) it held on " + ", ".join(
        sorted({str(lease.get("resource")) for lease in given})
    )


@dataclass
class Forward:
    """What became of the shared checkout's copy of a base branch after a merge.

    `moved` is a fast-forward made and read back. `level` is a checkout already at the merged
    state, which says nothing on the event that opens a session. Every other outcome left the
    checkout untouched, and `said` names which and why. `failed` marks the untouched outcomes that
    are a reading nothing could take rather than a checkout holding work (§ 11's unestablished).
    """

    said: str
    moved: bool = False
    level: bool = False
    failed: bool = False


def forward_shared(
    root: str | Path, base: str, remote: str = "origin", timeout: float | None = None
) -> Forward:
    """Fast-forward the shared checkout's `base` to the remote's, where nothing there is work.

    The rule is § The loop's *The shared checkout after a merge* and is not restated here. ⛔
    Every arm that is not a clean fast-forward of the branch the shared checkout has checked out
    leaves it untouched: another branch, local changes, a base carrying commits the remote does
    not, and a read or a fetch that failed.
    """
    try:
        main = claim.main_checkout(root)
    except claim.ClaimError as error:
        return Forward(f"the shared checkout could not be found, so nothing was fast-forwarded: "
                       f"{' '.join(str(error).split())}", failed=True)
    where = f"the shared checkout at {main}"
    on = claim.git(main, "symbolic-ref", "--short", "-q", "HEAD", check=False)
    branch = on.stdout.strip()
    # ⚠️ `-q` answers 1 for a detached head; any other failure is git's own and no answer.
    if on.returncode not in (0, 1):
        return Forward(f"which branch {where} has checked out could not be read, so it was left "
                       f"untouched: {on.stderr.strip() or 'no output'}", failed=True)
    if on.returncode != 0 or not branch:
        return Forward(f"{where} has no branch checked out, so `{base}` was left untouched")
    if branch != base:
        return Forward(f"{where} stands on `{branch}`, not on `{base}`, so it was left untouched")
    status = claim.git(main, "status", "--porcelain", "--untracked-files=all", check=False)
    if status.returncode != 0:
        return Forward(f"what {where} holds could not be read, so it was left untouched: "
                       f"{status.stderr.strip() or 'no output'}", failed=True)
    if status.stdout.strip():
        return Forward(f"{where} has local changes on `{base}`, so it was left untouched")
    if not claim.remote_url(main, remote):
        return Forward(f"{where} has no remote `{remote}` to read the merged `{base}` from, so it "
                       "was left untouched")
    tracking = f"refs/remotes/{remote}/{base}"
    fetched = claim.git(main, "fetch", "--quiet", remote,
                        f"+{claim.REFS_PREFIX}{base}:{tracking}", check=False, timeout=timeout)
    if fetched.returncode != 0:
        return Forward(f"the merged `{base}` could not be fetched from `{remote}`, so {where} was "
                       f"left untouched: {fetched.stderr.strip() or 'no output'}", failed=True)
    before = claim.git(main, "rev-parse", "HEAD", check=False).stdout.strip()
    target = claim.git(main, "rev-parse", tracking, check=False).stdout.strip()
    if not before or not target:
        return Forward(f"which commits {where} and `{remote}/{base}` stand at could not be read, "
                       "so it was left untouched", failed=True)
    if before == target:
        return Forward(f"{where} is already at the merged `{base}` ({target[:12]})", level=True)
    ancestor = claim.git(main, "merge-base", "--is-ancestor", before, target, check=False)
    # ⛔ Only 1 says *not an ancestor*; any other failure is an error, never work held here.
    if ancestor.returncode not in (0, 1):
        return Forward(f"whether {where} can be fast-forwarded to `{remote}/{base}` could not be "
                       f"read, so it was left untouched: {ancestor.stderr.strip() or 'no output'}",
                       failed=True)
    if ancestor.returncode != 0:
        return Forward(f"{where} carries commits on `{base}` that `{remote}/{base}` does not, so "
                       "it cannot be fast-forwarded and was left untouched")
    merged = claim.git(main, "merge", "--ff-only", "--quiet", target, check=False)
    after = claim.git(main, "rev-parse", "HEAD", check=False).stdout.strip()
    if merged.returncode != 0 or after != target:
        return Forward(f"the fast-forward of {where} did not complete, and it stands at "
                       f"{(after or 'an unread commit')[:12]}: "
                       f"{merged.stderr.strip() or 'no output'}", failed=True)
    return Forward(f"fast-forwarded `{base}` in {where} from {before[:12]} to {target[:12]}",
                   moved=True)


def enforce_release_tree(store: Path | None, tree: str, now: float | None) -> list[Block]:
    """The lease store's own release for one tree, or nothing where no store is stated.

    ⛔ The stores several projects share as well: a shared place is held by the tree alike.
    """
    if store is None:
        return []
    import enforce  # noqa: PLC0415 -- the lease store's one implementation
    return enforce.release_tree_places(store, tree, time.time() if now is None else now)


def root_view(
    loaded: RootView, cwd: str, *, main: MainCheckout | None = None
) -> tuple[RootView | None, str]:
    """`(the configuration of the code root this call ran in, "")`, or `(None, why)`.

    ⛔ **Read per root, never at project level, where the project carries several.** § 1 has the
    reader refuse a project-level read of a key a root states for itself, so a project-level read
    of `branch_model` there raises -- and a hook that swallows the raise says nothing on a merge
    the project asked to be told about. The root is the one whose main checkout is the session's.
    """
    views = list(loaded.views.values()) if isinstance(loaded, Rooted) else []
    if len(views) <= 1:
        return loaded, ""
    main = main if main is not None else claim.main_checkout
    try:
        here = os.path.realpath(main(cwd))
    except Exception as error:  # noqa: BLE001 -- an unplaced call examines nothing
        return None, f"which code root `{cwd}` is in could not be read ({type(error).__name__})"
    for view in views:
        try:
            if os.path.realpath(main(view.code_root)) == here:
                return view, ""
        except Exception:  # noqa: BLE001 -- a root that cannot be read is not this one
            continue
    return None, f"`{cwd}` is in no code root this project states"


def merged_answer(
    payload: Block,
    *,
    run: Sweeper | None = None,
    confirm: Confirm | None = None,
    main: MainCheckout | None = None,
    stopper: Stopper | None = None,
) -> dict[str, str]:
    """The answer to one finished call: silence unless it merged and the project turned this on.

    ⛔ **Which call is a merge is the merge guard's grammar, imported and not restated.** A second
    grammar here would see a merge that guard does not, or miss one it holds.

    ⛔ **The cheap reading comes first**: this fires after every shell call, so a call that is not a
    merge costs a parse and nothing else -- no configuration, no host.
    """
    if payload.get("tool_name") != "Bash":
        return {}
    tool_input = payload.get("tool_input")
    command = str((tool_input.get("command") if isinstance(tool_input, dict) else None) or "")
    if not command.strip():
        return {}
    try:
        import enforce  # noqa: PLC0415 -- only a call worth asking about pays for it
    except Exception:  # noqa: BLE001 -- a session must not be interrupted by this
        return {}
    target = enforce.merge_target(command, None)
    if target is None:
        return {}
    reader = shared_reader()
    if reader is None:
        return {}
    cwd = str(payload.get("cwd") or ".")
    try:
        # ⛔ Resolved under the event's project and not its directory (§ 7), while the
        # directory itself is still what places the merge below: a merge typed after a
        # `cd` is the same project's merge.
        loaded, stop = reader.read_or_why(reader.hook_root(cwd))
    except Exception:  # noqa: BLE001 -- an unreachable reader says nothing
        return {}
    # ⛔ A configuration that does not resolve is the opening event's to report, every session: a
    # carrier the project may never have turned on says nothing about a file it cannot read.
    if stop or loaded is None:
        return {}
    view, unplaced = root_view(loaded, cwd, main=main)
    if view is None:
        # ⚠️ Said only where some root turned a carrier on: a project that never did gets the
        # silence it has today, wherever its merge ran.
        wanted = any(
            v.get(key) is True
            for v in loaded.views.values()
            for key in ("branch_model.prune_on_merge", "branch_model.stop_on_merge")
        )
        return {"systemMessage": f"Merged tree: no tree was examined — {unplaced}. ({ANCHOR})"} \
            if wanted else {}
    if view.get("branch_model.kind") != "worktree":
        return {}
    pruning = view.get("branch_model.prune_on_merge") is True
    stopping = view.get("branch_model.stop_on_merge") is True
    if not (pruning or stopping):
        return {}
    skills_root = loaded.skills_root
    # ⚠️ A merge naming no repository is asked about from the session's directory, where the
    # client resolves the repository itself -- no project-level `host.repo` is read for it.
    slug, number, _named = target
    branch, why = (confirm or confirmed_merge)(slug, number, cwd)
    if branch is None:
        return {"systemMessage": f"Merged tree: no tree was examined — {why}. ({ANCHOR})"}
    # ⛔ One budget for both carriers, the confirmation having been taken off it already: the stop
    # spends first and the sweep is given what is left.
    total = BUDGET_SECONDS - CONFIRM_TIMEOUT_SECONDS
    started = time.monotonic()

    def left() -> float:
        return total - (time.monotonic() - started)

    stopped: list[str] = []
    if stopping:
        try:
            stopped = (stopper if stopper is not None else stop_held)(
                view.code_root,
                branch,
                _stated(view.get("branch_model.tree_dir")),
                str(view.get("branch_model.resource_up")),
                str(view.get("branch_model.resource_stop")),
                _store(skills_root),
                left,
            )
        except Exception as error:  # noqa: BLE001 -- nothing here may interrupt a session
            stopped = [f"the stop for `{branch}` did not run ({type(error).__name__}), so nothing "
                       "was stopped"]
    told = f"Merged tree `{branch}`: {'; '.join(stopped)}. ({STOP_ANCHOR})" if stopped else ""
    if not pruning:
        return {"systemMessage": told} if told else {}
    try:
        running: Sweeper = run if run is not None else sweep
        report = running(
            view.code_root,
            _texts(view.get("branch_model.regenerable")),
            str(view.get("host.landing.delete_branch") or ""),
            tree_dir=_stated(view.get("branch_model.tree_dir")),
            teardown=_stated(view.get("branch_model.teardown")),
            resource_up=_stated(view.get("branch_model.resource_up")),
            left_behind=claim.stack_left(view.get),
            give_back=claim.place_giver(skills_root),
            here=cwd,
            # Exactly the remainder the stop left, and the whole share where nothing stopped.
            budget=max(left(), 0) if stopping else total,
            only=branch,
        )
    except Exception as error:  # noqa: BLE001 -- nothing here may interrupt a session
        swept = (
            f"Merged tree: the sweep for `{branch}` did not run ({type(error).__name__}), so no "
            f"tree was examined and none was removed. ({ANCHOR})"
        )
        return {"systemMessage": " ".join(part for part in (told, swept) if part)}
    said = report.told()
    swept = f"Merged tree `{branch}`: {said} ({ANCHOR})" if said else ""
    joined = " ".join(part for part in (told, swept) if part)
    return {"systemMessage": joined} if joined else {}


def _store(skills_root: str | None) -> Path | None:
    """The lease store for this project, or None where it cannot be named."""
    if not skills_root:
        return None
    try:
        import enforce  # noqa: PLC0415 -- the lease store's one implementation
        return enforce.store_for(skills_root)
    except Exception:  # noqa: BLE001 -- an unnamed store releases nothing
        return None


# --------------------------------------------------------------------------------------------
# The two checks that keep this carrier connected
# --------------------------------------------------------------------------------------------


def _anchor(heading: str) -> str:
    text = heading.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


def check_the_surface_still_states_this(text: str) -> list[str]:
    """The subsection this script is the carrier for is still there, by anchor."""
    anchors = {
        _anchor(line.lstrip("#").strip()) for line in text.splitlines() if line.startswith("#")
    }
    return [
        f"this carrier cites `{cited}`, which is not a heading of the surface. Either the "
        "subsection was reworded or the rule it performs is gone."
        for cited in (ANCHOR, RESOURCE_ANCHOR, STOP_ANCHOR, PERSON_ANCHOR, SHARED_ANCHOR,
                      LEFTOVER_ANCHOR)
        if cited not in anchors
    ]


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """`hooks.json` still registers this file on both events it answers.

    The event that opens a session runs the `hook` arm, and the event after a call runs the
    `merged` arm. ⛔ **And the timeout each registers is still longer than the budget this module
    stops on.** The two are one mechanism: a budget at or above the timeout means the harness kills
    the run first, and a killed run emits nothing -- so the half-finished sweep reads as a finished
    one, which is the failure the budget exists to convert into a sentence. ⚠️ The merge arm's
    budget is the same total, its host confirmation being taken off the sweep's share.
    """
    from config import as_block, as_blocks, as_list, as_value  # noqa: PLC0415 -- set above

    try:
        parsed: object = json.loads(text)
    except json.JSONDecodeError as error:
        return [f"{CARRIER.name} is not readable as JSON ({error}), so nothing calls this."]
    carrier = as_block(as_value(parsed))
    mine = Path(__file__).name
    problems: list[str] = []
    for event, arm, missing in (
        (CARRIER_EVENT, "hook",
         "so every tree a merge outside this session left behind is reaped by nothing"),
        (MERGE_EVENT, MERGE_ARM,
         "so a project that turned `prune_on_merge` or `stop_on_merge` on has it performed by "
         "nothing"),
    ):
        timeouts: list[Value] = []
        for group in as_blocks(as_block(carrier.get("hooks")).get(event)):
            for item in as_blocks(group.get("hooks")):
                args = [str(a) for a in as_list(item.get("args"))]
                named = " ".join([str(item.get("command") or "")] + args)
                if mine not in named or arm not in args:
                    continue
                timeouts.append(item.get("timeout"))
                if "${CLAUDE_PLUGIN_ROOT}" not in named:
                    problems.append(
                        f"a `{event}` handler names {mine} by a path the plugin root does "
                        "not expand — it must be addressed through `${CLAUDE_PLUGIN_ROOT}`"
                    )
        if not timeouts:
            problems.append(
                f"{CARRIER.name} registers no {event} hook calling {mine} {arm}, {missing}."
            )
        for timeout in timeouts:
            # ⛔ **A margin and not an inequality.** `timeout > budget` is satisfied by one second,
            # which leaves the last tree's own work -- two host lookups, a fetch and a read of the
            # machine -- outside the limit, and a run killed there emits nothing. What has to fit
            # inside the timeout is the budget *plus* what one tree is allowed to cost.
            if not isinstance(timeout, int) or timeout < BUDGET_SECONDS + RESERVE_SECONDS:
                problems.append(
                    f"a `{event}` handler calling {mine} {arm} states a timeout of {timeout!r}, "
                    f"which does not cover this module's budget of {BUDGET_SECONDS}s plus the "
                    f"{RESERVE_SECONDS}s it holds back for one tree. The harness would kill the "
                    "run before it could say what it did not reach."
                )
    return problems


# --------------------------------------------------------------------------------------------
# --self-test
# --------------------------------------------------------------------------------------------


class Suite:
    def __init__(self) -> None:
        self.failures = 0

    def ok(self, label: str, condition: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if condition else 'FAIL'}  {label}")
        if not condition:
            self.failures += 1
            if detail:
                print(f"          {detail}")


class _Place:
    """A directory with the one attribute `claim._bare_world` reads off its argument.

    ⚠️ Not a `TemporaryDirectory`, deliberately: one created inside a helper is finalised when the
    helper returns, which deletes the bare repository and every clone of it the moment the fixture
    is handed back. Measured here, as a claim whose integration branch could not be derived.
    """

    def __init__(self, name: str) -> None:
        self.name = name


def _world(tmp: str, named: str = "world") -> tuple[str, str]:
    """`(the bare origin, a clone of it)`, both living as long as `tmp` does."""
    where = Path(tmp) / named
    where.mkdir(parents=True, exist_ok=True)
    origin, one, _two = claim._bare_world(_Place(str(where)))  # noqa: SLF001 -- the sibling's own
    return origin, one


def _trees(tmp: str) -> str:
    """The directory this fixture's project states as `branch_model.tree_dir`."""
    where = Path(tmp) / "trees"
    where.mkdir(parents=True, exist_ok=True)
    return str(where)


def _landed_status(tree: str, landed: bool = True, live: bool = False) -> claim.Status:
    """A reading stubbed at the tree's **own** commit.

    ⛔ **The sha is the tree's HEAD and never a placeholder.** A stub carrying a sha the repository
    does not have cannot be compared against the tree, so the arm that keeps a tree carrying
    commits the landed reading never saw fires on every such fixture -- which is the guard working
    and the fixture lying. Measured on this change, where three fixtures stubbed `"0" * 40`.
    """
    head = claim.git(tree, "rev-parse", "HEAD", check=False).stdout.strip() or None
    return claim.Status(
        True,
        head,
        claim.Holder(),
        claim.Liveness(live, "fixture", landed=landed),
        False,
    )


def _landed_world(tmp: str) -> tuple[str, str, str]:
    """A clone holding one tree whose branch has **landed** by the content arm.

    The shape a squash leaves: the branch carries commits of its own and differs from the
    integration branch in nothing. ⚠️ Built without a host, deliberately -- that is the arm § 10
    makes the primary one, and the one a bare repository can supply.

    Returns `(root, branch, tree)`.
    """
    _origin, work = _world(tmp)
    branch, tree = "feature/1-landed", str(Path(_trees(tmp)) / "1-landed")
    claim.take(work, branch, tree)
    for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
        claim.git(tree, "config", key, value)
        claim.git(work, "config", key, value)
    (Path(tree) / "landed.txt").write_text("the work\n")
    claim.git(tree, "add", "landed.txt")
    claim.git(tree, "commit", "--quiet", "-m", "the work")
    claim.git(tree, "push", "--quiet", "--force", "origin", f"HEAD:{claim.REFS_PREFIX}{branch}")
    # The same content arriving on the integration branch as a different commit, which is what a
    # squash does and what makes ancestry useless here.
    (Path(work) / "landed.txt").write_text("the work\n")
    claim.git(work, "add", "landed.txt")
    claim.git(work, "commit", "--quiet", "-m", "the work, squashed")
    claim.git(work, "push", "--quiet", "origin", "main")
    return work, branch, tree


def _activity_once(suite: Suite) -> None:
    """Issue 695: nine trees on the remote, and the host's activity listing asked once a sweep.

    ⛔ The host is a counting `gh` first on `PATH` and the remote reads as the code host, so the
    calls counted are the ones `claim.status` makes for real. The readings each tree gets inside
    the sweep's extent are held against the ones it gets outside it, read one tree at a time.
    """
    print("\nthe sweep reads the host's activity listing once, however many trees it holds:")
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        branches = [f"feature/{number}-open" for number in range(1, 10)]
        for number, branch in enumerate(branches, 1):
            claim.take(work, branch, str(Path(_trees(tmp)) / f"{number}-open"))
        events = [
            {"ref": claim.REFS_PREFIX + branch, "activity_type": "branch_creation",
             "actor": {"login": "a-worker"}, "timestamp": "2026-12-15T10:00:00Z"}
            for branch in branches
        ]
        bin_dir, log = Path(tmp) / "bin", Path(tmp) / "gh.log"
        bin_dir.mkdir()
        listing = Path(tmp) / "activity.json"
        listing.write_text(json.dumps(events))
        fake = bin_dir / "gh"
        fake.write_text(
            "#!/bin/sh\n"
            f"printf '%s\\n' \"$*\" >> '{log}'\n"
            "case \"$*\" in\n"
            f"  *activity*) cat '{listing}' ;;\n"
            "  *) printf '[]' ;;\n"
            "esac\n"
        )
        fake.chmod(0o755)

        def asked() -> int:
            text = log.read_text() if log.exists() else ""
            log.write_text("")
            return sum("/activity" in line for line in text.splitlines())

        def on_the_host(root: str | Path, remote: str) -> str | None:  # noqa: ARG001 -- its shape
            # This repository's own address, which `claim.host_slug` reads as the code host; the
            # host itself is the counting stand-in above, so nothing reaches it. ⚠️ Named as the
            # function it replaces names its parameters, which the strict check holds it to.
            return "https://github.com/ragnor-rs/mjolnir"

        was_url, was_path = claim.remote_url, os.environ.get("PATH", "")
        claim.remote_url = on_the_host
        os.environ["PATH"] = f"{bin_dir}{os.pathsep}{was_path}"
        try:
            alone = [claim.status(work, b, "origin", tree_dir=_trees(tmp)).report()
                     for b in branches]
            asked_alone = asked()
            with claim.one_activity_read():
                held = [claim.status(work, b, "origin", tree_dir=_trees(tmp)).report()
                        for b in branches]
            asked_held = asked()
            report = sweep(work, [], "never", tree_dir=_trees(tmp),
                           occupants=lambda _p: [], listing=True)
            asked_sweep = asked()
            after = claim.status(work, branches[0], "origin", tree_dir=_trees(tmp)).report()
            asked_after = asked()
        finally:
            claim.remote_url = was_url
            os.environ["PATH"] = was_path
        suite.ok(
            "⛔ read one tree at a time, each tree asks the host's activity listing again",
            asked_alone == len(branches),
            f"asked {asked_alone} times",
        )
        suite.ok(
            "a sweep over nine trees on the remote asks the activity listing once",
            asked_sweep == 1 and len(report.verdicts) == len(branches),
            f"asked {asked_sweep} times over {len(report.verdicts)} verdicts",
        )
        suite.ok(
            "and every tree's reading inside the held extent is the one it gets alone",
            asked_held == 1 and held == alone and all("a-worker" in text for text in held),
            f"asked {asked_held} times",
        )
        suite.ok(
            "and the listing is held only inside the extent: a later reading asks again",
            asked_after == 1 and after == alone[0],
            f"asked {asked_after} times",
        )
        suite.ok(
            "and nothing is held once the sweep has returned, so a release after it reads afresh",
            claim._ACTIVITY_HELD is None,  # noqa: SLF001 -- the sibling's own extent
            f"held {claim._ACTIVITY_HELD!r}",  # noqa: SLF001
        )


class _NeverRemoves:
    """A remover that records rather than removes, for the arms about ordering."""

    def __init__(self) -> None:
        self.seen: list[str] = []

    def __call__(self, branch: str, tree: str) -> tuple[str, str | None]:
        self.seen.append(tree)
        return f"released `{branch}`", None


def _never_removes() -> _NeverRemoves:
    """A remover that records rather than removes, for the arms about ordering."""
    return _NeverRemoves()


class _Handed:
    """A sweep that records what it was handed, and answers with one report."""

    def __init__(self, report: Report | None = None) -> None:
        self.report = report if report is not None else Report()
        self.args: tuple[object, ...] = ()
        self.kwargs: dict[str, object] = {}
        self.calls: list[dict[str, object]] = []

    def clear(self) -> None:
        self.args, self.kwargs = (), {}

    def __call__(self, *args: object, **kwargs: object) -> Report:
        self.args, self.kwargs = args, kwargs
        self.calls.append(kwargs)
        return self.report


class _Host:
    """The code host's client, answering one record and keeping what it was asked."""

    def __init__(self, state: str, branch: str, code: int, base: str = "") -> None:
        self.state, self.branch, self.code, self.base = state, branch, code, base
        self.asked: list[list[str]] = []

    def __call__(self, args: list[str], _cwd: str) -> tuple[int, str]:
        self.asked.append(args)
        record: dict[str, str] = {"state": self.state, "headRefName": self.branch}
        if self.base:
            record["baseRefName"] = self.base
        return self.code, json.dumps(record)


def _no_sweep(*_args: object, **_kwargs: object) -> Report:
    return Report()


def _confirm_open(*_args: object) -> tuple[str | None, str]:
    return None, "the host reports o/r#9 as OPEN"


def _confirm_landed(*_args: object) -> tuple[str | None, str]:
    return "feature/9-x", ""


def _number(value: object) -> float:
    return value if isinstance(value, (int, float)) else 0.0


def _commit(where: str, name: str) -> None:
    """One commit of one new file, in `where`."""
    (Path(where) / name).write_text(f"{name}\n")
    claim.git(where, "add", name)
    claim.git(where, "commit", "--quiet", "-m", name)


def _head(where: str, ref: str = "HEAD") -> str:
    return claim.git(where, "rev-parse", ref, check=False).stdout.strip()


def _person_on_host(suite: Suite, shipped: Path) -> None:  # noqa: PLR0915 -- read top to bottom
    """§ The loop → A merge a person makes on the host, each arm shown what it reddens on."""
    print("\nwhere a person merges on the host, what the merge landed is released and the shared "
          "checkout is fast-forwarded:")

    with tempfile.TemporaryDirectory() as tmp:
        place = Path(tmp) / "forward"
        place.mkdir()
        _origin, one, two = claim._bare_world(_Place(str(place)))  # noqa: SLF001 -- the sibling's
        for where in (one, two):
            for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
                claim.git(where, "config", key, value)

        def advance(name: str) -> str:
            """A merge landing on the remote's base, from the other clone."""
            claim.git(two, "pull", "--quiet", "--ff-only", "origin", "main")
            _commit(two, name)
            claim.git(two, "push", "--quiet", "origin", "main")
            return _head(two)

        tip = advance("merged-a")
        moved = forward_shared(one, "main")
        suite.ok(
            "a clean shared checkout on the base is fast-forwarded to the merged state",
            moved.moved and _head(one) == tip,
            moved.said,
        )
        suite.ok(
            "and one already there is level, which the opening event does not narrate",
            forward_shared(one, "main").level,
        )

        claim.git(one, "checkout", "--quiet", "-b", "elsewhere")
        standing, base_before = _head(one), _head(one, "main")
        advance("merged-b")
        left = forward_shared(one, "main")
        suite.ok(
            "⛔ a shared checkout standing on another branch is left untouched, and says so",
            not left.moved and "`elsewhere`" in left.said and _head(one) == standing
            and _head(one, "main") == base_before,
            left.said,
        )
        claim.git(one, "checkout", "--quiet", "main")

        (Path(one) / "local.txt").write_text("somebody's work\n")
        before = _head(one)
        dirty = forward_shared(one, "main")
        suite.ok(
            "⛔ a shared checkout with local changes is left untouched, and says so",
            not dirty.moved and "local changes" in dirty.said and _head(one) == before
            and (Path(one) / "local.txt").exists(),
            dirty.said,
        )
        (Path(one) / "local.txt").unlink()

        _commit(one, "own-commit")
        advance("merged-c")
        before = _head(one)
        diverged = forward_shared(one, "main")
        suite.ok(
            "⛔ a base carrying commits the remote does not is not moved",
            not diverged.moved and "cannot be fast-forwarded" in diverged.said
            and _head(one) == before and not diverged.failed,
            diverged.said,
        )
        claim.git(one, "reset", "--quiet", "--hard", "origin/main")
        claim.git(one, "remote", "set-url", "origin", str(place / "gone.git"))
        unfetched = forward_shared(one, "main")
        suite.ok(
            "⛔ a fetch that fails moves nothing and is marked as the failure it is",
            not unfetched.moved and unfetched.failed and "could not be fetched" in unfetched.said,
            unfetched.said,
        )

        hosted = place / "hosted"
        claim.git(str(place), "init", "--quiet", str(hosted))
        # ⚠️ This repository's own slug, the one a test may name; the host is the stand-in below.
        claim.git(str(hosted), "remote", "add", "origin",
                  "https://github.com/ragnor-rs/mjolnir")

        def listing(code: int, out: str) -> HostRun:
            def run(_args: list[str], _cwd: str) -> tuple[int, str]:
                return code, out
            return run

        suite.ok(
            "the host's record of a merged change for the branch is read as merged",
            merged_on_host(str(hosted), "feature/9-x", run=listing(0, '[{"number": 9}]'))[0]
            is True,
        )
        suite.ok(
            "⛔ no merged change for it is not merged",
            merged_on_host(str(hosted), "feature/9-x", run=listing(0, "[]"))[0] is False,
        )
        suite.ok(
            "⛔ and a record that could not be read is neither",
            merged_on_host(str(hosted), "feature/9-x", run=listing(1, ""))[0] is None,
        )
        for label, limit in (
            ("the primary limit's line", "gh: API rate limit exceeded for user ID 1. (HTTP 403)"),
            ("the secondary limit's line under a 429",
             "gh: You have exceeded a secondary rate limit. (HTTP 429)"),
        ):
            limited_merged, limited_why = merged_on_host(
                str(hosted), "feature/9-x", run=listing(1, limit))
            suite.ok(
                f"⛔ {label}: a record refused for a rate limit is neither, naming the limit "
                "and its wait",
                limited_merged is None and "rate limit" in limited_why and "60 s" in limited_why,
                limited_why,
            )
            branch_read, _limited_base, limited_why = merged_change(
                "o/r", "9", ".", run=listing(1, limit))
            suite.ok(
                f"⛔ {label}: a change's record refused for a rate limit releases nothing, "
                "naming the limit and its wait",
                branch_read is None and "rate limit" in limited_why and "60 s" in limited_why,
                limited_why,
            )

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        open_tree = str(Path(_trees(tmp)) / "2-open")
        claim.take(work, "feature/2-open", open_tree)
        # The shared checkout last moved before the merge landed on the remote. ⚠️ The reading is
        # stubbed per tree, the content arm reading the local base this fixture has just moved.
        claim.git(work, "reset", "--quiet", "--hard", "HEAD~1")
        behind, merged_tip = _head(work), _head(work, "origin/main")
        asked: list[str] = []

        def read(of: str) -> claim.Status:
            return _landed_status(tree) if of == branch else _landed_status(open_tree, False)

        def on_landed(landed_branch: str, _path: str) -> list[str]:
            # ⛔ Asked ahead of the removal, so the tree is still there when it is asked.
            asked.append(f"{landed_branch} {Path(tree).exists()}")
            return [f"stopped a-resource for `{landed_branch}`"]

        def forward(base: str) -> Forward:
            return forward_shared(work, base)

        listed = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       read=read, listing=True, on_landed=on_landed, forward=forward)
        suite.ok(
            "⛔ a list-only sweep stops nothing and moves no shared checkout",
            not asked and _head(work) == behind and not listed.after,
            listed.report(),
        )
        unasked = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                        read=read, remove=_never_removes())
        suite.ok(
            "⛔ a sweep handed neither carrier moves nothing",
            _head(work) == behind and not unasked.after,
            unasked.report(),
        )
        answers: tuple[tuple[str, tuple[bool | None, str]], ...] = (
            ("records no merged change", (False, "none merged")),
            ("could not be read", (None, "the host did not answer")),
        )
        for label, answered in answers:
            def confirmed(_branch: str, answered: tuple[bool | None, str] = answered
                          ) -> tuple[bool | None, str]:
                return answered

            refused = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                            read=read, remove=_never_removes(), on_landed=on_landed,
                            forward=forward, confirm=confirmed)
            suite.ok(
                f"⛔ a tree landed by content whose host {label} stops nothing and moves nothing",
                not asked and _head(work) == behind and not refused.after
                and (answered[0] is False or any("was merged on the host" in line
                                                  for line in refused.unestablished)),
                refused.report(),
            )
        unread = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       read=read, remove=_never_removes(), forward=forward,
                       confirm=lambda _b: (None, "the host did not answer"))
        suite.ok(
            "⛔ an unread host record says the shared checkout was left, and never that the tree's "
            "release was withheld",
            any("shared checkout was left where it is" in line for line in unread.unestablished)
            and "nothing was released" not in unread.report()
            and "was stopped" not in unread.report(),
            unread.report(),
        )
        unreachable = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                            read=read, remove=_never_removes(),
                            forward=lambda _b: Forward("the fetch failed", failed=True),
                            confirm=lambda _b: (True, ""))
        suite.ok(
            "⛔ a fast-forward whose reading failed is unestablished, no outcome of the checkout",
            "the fetch failed" in unreachable.unestablished and not unreachable.after,
            unreachable.report(),
        )
        now = [0.0]

        def slowly(_branch: str) -> tuple[bool | None, str]:
            now[0] = float(BUDGET_SECONDS - 1)
            return True, ""

        late = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                     read=read, remove=_never_removes(), forward=forward, confirm=slowly,
                     clock=lambda: now[0])
        suite.ok(
            "⛔ a host slow to confirm leaves the base unread and said, inside the run's bound",
            _head(work) == behind
            and any("landed on" in line and "ran out" in line for line in late.unestablished),
            late.report(),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       read=read, on_landed=on_landed, forward=forward,
                       confirm=lambda _b: (True, ""))
        suite.ok(
            "a landed tree is stopped ahead of its removal and then removed",
            asked == [f"{branch} True"] and not Path(tree).exists(),
            f"{asked} / {report.report()}",
        )
        suite.ok(
            "⛔ and a tree whose branch has not landed is not stopped",
            Path(open_tree).exists() and all("2-open" not in entry for entry in asked),
        )
        suite.ok(
            "the shared checkout's base is fast-forwarded to the merged state once, after the trees",
            _head(work) == merged_tip and merged_tip != behind
            and sum("fast-forwarded" in line for line in report.after) == 1,
            report.report(),
        )
        suite.ok(
            "and the opening event says both acts",
            "stopped a-resource" in report.message() and "fast-forwarded" in report.message(),
            report.message(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        place = Path(tmp) / "configured"
        place.mkdir()
        _origin, one, two = claim._bare_world(_Place(str(place)))  # noqa: SLF001 -- the sibling's
        for where in (one, two):
            for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
                claim.git(where, "config", key, value)
        stated = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
        configured = Path(one) / ".claude" / "mjolnir.yaml"
        configured.parent.mkdir(parents=True)

        def state(text: str) -> None:
            configured.write_text(text, encoding="utf-8")
            claim.git(one, "add", ".claude/mjolnir.yaml")
            claim.git(one, "commit", "--quiet", "-m", "configured")
            claim.git(one, "push", "--quiet", "origin", "main")

        state(stated)
        merged_host = _Host("MERGED", "feature/9-x", 0, base="main")

        # ⛔ An ask may be answered that the person merges on the host, so the stop runs under
        # every mode.
        moded = "  mode: auto_when_proven\n"
        stopping = (
            '  kind: worktree\n  resource_up: "a-check"\n  resources_running: "a-listing"\n'
            '  resource_stop: "a-stop"\n  stop_on_merge: true\n'
        )
        for label, asking in (
            ("`ask`", stated.replace(moded, "  mode: ask\n", 1)),
            ("no stated mode", re.sub(r"(?m)^merge:\n(?: .*\n)+", "", stated)),
        ):
            suite.ok(f"the plant states {label}", moded not in asking and asking != stated)
            configured.write_text(asking, encoding="utf-8")
            code, said = host_merged("stop", "o/r#9", one, run=merged_host)
            suite.ok(
                f"under {label} a merged change with `stop_on_merge` off stops nothing, and says so",
                code == 0 and "stop_on_merge" in said,
                f"{code} {said}",
            )
            for host_state in ("OPEN", "CLOSED"):
                code, said = host_merged("stop", "o/r#9", one,
                                         run=_Host(host_state, "feature/9-x", 0, base="main"))
                suite.ok(
                    f"⛔ under {label} a change the host reports {host_state} releases nothing",
                    code == 4 and "nothing was released" in said,
                    f"{code} {said}",
                )
            configured.write_text(asking.replace("  kind: worktree\n", stopping, 1),
                                  encoding="utf-8")
            code, said = host_merged("stop", "o/r#9", one, run=merged_host)
            suite.ok(
                f"and under {label} with `stop_on_merge` on the stop looks for the branch's tree",
                code == 0 and "no tree here holds" in said,
                f"{code} {said}",
            )
        configured.write_text(stated, encoding="utf-8")

        state(stated.replace("  mode: auto_when_proven\n", f"  mode: {MERGE_MODE_PERSON}\n", 1))
        handed = _Handed()
        answer({"cwd": one}, run=handed)
        suite.ok(
            f"under `{MERGE_MODE_PERSON}` the opening sweep is handed the fast-forward gated on "
            "the host's record, and no stop while `stop_on_merge` is off",
            handed.kwargs.get("on_landed") is None and callable(handed.kwargs.get("forward"))
            and callable(handed.kwargs.get("confirm")),
            str(handed.kwargs),
        )
        person = stated.replace("  mode: auto_when_proven\n", f"  mode: {MERGE_MODE_PERSON}\n", 1)
        configured.write_text(person.replace(
            "  kind: worktree\n",
            '  kind: worktree\n  resource_up: "a-check"\n  resources_running: "a-listing"\n'
            '  resource_stop: "a-stop"\n  stop_on_merge: true\n', 1), encoding="utf-8")
        handed = _Handed()
        answer({"cwd": one}, run=handed)
        suite.ok(
            "and handed the stop ahead of a removal once `stop_on_merge` is on",
            callable(handed.kwargs.get("on_landed")) and callable(handed.kwargs.get("forward")),
            str(handed.kwargs),
        )
        configured.write_text(person, encoding="utf-8")
        for label, host_state in (("open", "OPEN"), ("closed unmerged", "CLOSED")):
            code, said = host_merged("forward", "o/r#9", one,
                                     run=_Host(host_state, "feature/9-x", 0, base="main"))
            suite.ok(
                f"⛔ a change the host reports {label} releases nothing",
                code == 4 and "nothing was released" in said,
                f"{code} {said}",
            )
        code, said = host_merged("stop", "o/r#9", one, run=merged_host)
        suite.ok(
            "a merged change with `stop_on_merge` off stops nothing, and says so",
            code == 0 and "stop_on_merge" in said,
            f"{code} {said}",
        )
        code, said = host_merged("forward", "o/r#9", one,
                                 run=_Host("MERGED", "feature/9-x", 0))
        suite.ok(
            "⛔ a merged change whose record names no base moves nothing",
            code == 1 and "untouched" in said,
            f"{code} {said}",
        )
        claim.git(two, "pull", "--quiet", "--ff-only", "origin", "main")
        _commit(two, "merged-on-host")
        claim.git(two, "push", "--quiet", "origin", "main")
        code, said = host_merged("forward", "o/r#9", one, run=merged_host)
        suite.ok(
            "a merged change fast-forwards the shared checkout's base, read back",
            code == 0 and "fast-forwarded" in said and _head(one) == _head(two),
            f"{code} {said}",
        )
        code, said = host_merged("forward", "not-a-change", one, run=merged_host)
        suite.ok("⛔ a change not written as `<owner>/<repo>#<number>` is refused", code == 2,
                 said)
        claim.git(one, "remote", "set-url", "origin", str(place / "gone.git"))
        code, said = host_merged("forward", "o/r#9", one, run=merged_host)
        suite.ok(
            "⛔ a fetch that fails exits as a failure, not as a checkout left untouched by choice",
            code == 1 and "could not be fetched" in said,
            f"{code} {said}",
        )


class _TwoRoots:
    """A project of two code roots, each stating the repository its changes are in."""

    def __init__(self, **roots: str) -> None:
        self.views: dict[str, RootView] = {
            name: _RootAt(where, f"o/{name}") for name, where in roots.items()
        }
        self.code_root = ""

    def get(self, path: str, default: Value = None) -> Value:
        raise RuntimeError(f"{path} is stated per code root here")


class _RootAt:
    """One code root's view: where it is, and its repository on the host."""

    def __init__(self, where: str, repo: str) -> None:
        self.code_root, self.repo = where, repo

    def get(self, path: str, default: Value = None) -> Value:
        return self.repo if path == "host.repo" else default


def _git_failing(word: str) -> Callable[..., "subprocess.CompletedProcess[str]"]:
    """git as it is, with one subcommand answering the error it exits 128 for."""
    real = claim.git

    def run(
        root: str | Path, *args: str, check: bool = True, timeout: float | None = None
    ) -> "subprocess.CompletedProcess[str]":
        if args and args[0] == word:
            return subprocess.CompletedProcess(list(args), 128, "", "fatal: a planted fault")
        return real(root, *args, check=check, timeout=timeout)

    return run


def _shared_after_every_merge(  # noqa: PLR0915 -- read top to bottom
    suite: Suite, shipped: Path
) -> None:
    """§ The loop → The shared checkout after a merge, under each mode a session merges in."""
    from unittest import mock  # noqa: PLC0415 -- the suite's planted git faults

    print("\nafter a merge the host confirms, the shared checkout is fast-forwarded whatever "
          "`merge.mode` holds:")

    stated = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
    moded = "  mode: auto_when_proven\n"
    modes = (
        ("`auto_when_proven`", stated),
        ("`ask`", stated.replace(moded, "  mode: ask\n", 1)),
        ("no stated mode", re.sub(r"(?m)^merge:\n(?: .*\n)+", "", stated)),
    )
    suite.ok(
        "the three configurations differ in the mode they state",
        moded in stated and all(moded not in text for _label, text in modes[1:])
        and "  mode: ask\n" in modes[1][1] and "\nmerge:\n" not in modes[2][1],
    )
    for label, text in modes:
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp) / "configured"
            place.mkdir()
            _origin, one, two = claim._bare_world(_Place(str(place)))  # noqa: SLF001 -- as above
            for where in (one, two):
                for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
                    claim.git(where, "config", key, value)
            configured = Path(one) / ".claude" / "mjolnir.yaml"
            configured.parent.mkdir(parents=True)
            configured.write_text(text, encoding="utf-8")
            claim.git(one, "add", ".claude/mjolnir.yaml")
            claim.git(one, "commit", "--quiet", "-m", "configured")
            claim.git(one, "push", "--quiet", "origin", "main")
            behind = _head(one)
            claim.git(two, "pull", "--quiet", "--ff-only", "origin", "main")
            _commit(two, "merged-by-the-session")
            claim.git(two, "push", "--quiet", "origin", "main")
            tip = _head(two)
            merged = _Host("MERGED", "feature/9-x", 0, base="main")

            def shipped_act(one: str = one, merged: _Host = merged) -> tuple[int, str]:
                return host_merged("forward", "o/r#9", one, run=merged)

            for named, host in (
                ("reports open", _Host("OPEN", "feature/9-x", 0, base="main")),
                ("reports closed unmerged", _Host("CLOSED", "feature/9-x", 0, base="main")),
                ("does not answer for", _Host("MERGED", "feature/9-x", 1, base="main")),
            ):
                code, said = host_merged("forward", "o/r#9", one, run=host)
                suite.ok(
                    f"⛔ under {label} a change the host {named} does not move the checkout",
                    code == 4 and _head(one) == behind and "untouched" in said,
                    f"{code} {said}",
                )

            claim.git(one, "checkout", "--quiet", "-b", "elsewhere")
            code, said = shipped_act()
            suite.ok(
                f"⛔ under {label} a checkout on another branch is not moved, and says so",
                code == 0 and "`elsewhere`" in said and _head(one) == behind
                and _head(one, "main") == behind,
                f"{code} {said}",
            )
            claim.git(one, "checkout", "--quiet", "main")

            configured.write_text(text + "# somebody's edit\n", encoding="utf-8")
            code, said = shipped_act()
            suite.ok(
                f"⛔ under {label} a checkout with a changed tracked file is not moved",
                code == 0 and "local changes" in said and _head(one) == behind
                and "somebody's edit" in configured.read_text(encoding="utf-8"),
                f"{code} {said}",
            )
            configured.write_text(text, encoding="utf-8")

            _commit(one, "own-commit")
            own = _head(one)
            code, said = shipped_act()
            suite.ok(
                f"⛔ under {label} a checkout with a commit of its own is not moved",
                code == 0 and "carries commits" in said and _head(one) == own,
                f"{code} {said}",
            )
            claim.git(one, "reset", "--quiet", "--hard", behind)

            url = claim.remote_url(one, "origin") or ""
            claim.git(one, "remote", "set-url", "origin", str(place / "gone.git"))
            code, said = shipped_act()
            suite.ok(
                f"⛔ under {label} a fetch that fails is a failure, never work held there",
                code == 1 and _head(one) == behind and "local changes" not in said
                and "carries commits" not in said,
                f"{code} {said}",
            )
            claim.git(one, "remote", "set-url", "origin", url)

            for word, reading in (("symbolic-ref", "the branch checked out"),
                                  ("merge-base", "whether it can be fast-forwarded")):
                with mock.patch.object(claim, "git", _git_failing(word)):
                    code, said = shipped_act()
                suite.ok(
                    f"⛔ under {label} a failed read of {reading} is a failure, never an answer",
                    code == 1 and "could not be read" in said and _head(one) == behind
                    and "carries commits" not in said and "no branch" not in said,
                    f"{code} {said}",
                )

            # ⛔ Each rule below is a function of the act, so the shipped act and a planted
            # violation of it are read by the same assertion.
            def brings_up(act: Callable[[], object], one: str = one, behind: str = behind,
                          tip: str = tip) -> bool:
                claim.git(one, "reset", "--quiet", "--hard", behind)
                act()
                return _head(one) == tip

            def spares_work(act: Callable[[], tuple[int, str]], one: str = one,
                            behind: str = behind) -> bool:
                claim.git(one, "reset", "--quiet", "--hard", behind)
                work = Path(one) / "local.txt"
                work.write_text("somebody's work\n")
                code, said = act()
                spared = (_head(one) == behind and work.exists() and code == 0
                          and "local changes" in said)
                work.unlink()
                return spared

            def blind(one: str = one) -> tuple[int, str]:
                # ⛔ It says what the shipped act would, so only the head can give it away.
                claim.git(one, "fetch", "--quiet", "origin", "main")
                claim.git(one, "merge", "--quiet", "--ff-only", "FETCH_HEAD")
                return 0, "the shared checkout has local changes, so it was left untouched"

            suite.ok(
                f"under {label} a clean checkout is brought up to the merge",
                brings_up(shipped_act) and shipped_act()[0] == 0,
            )
            suite.ok(
                f"⛔ and a fast-forward skipped under {label} is caught",
                not brings_up(lambda: (0, "the shared checkout is not fast-forwarded")),
            )
            suite.ok(
                f"⛔ under {label} a checkout holding an untracked file is not moved, and says so",
                spares_work(shipped_act),
            )
            suite.ok(
                f"⛔ and one left alone with no word of why is caught under {label}",
                not spares_work(lambda: (0, "")),
            )
            suite.ok(
                f"⛔ and one moved without its status read is caught under {label}",
                brings_up(blind) and not spares_work(blind),
            )

            handed = _Handed()
            answer({"cwd": one}, run=handed)
            suite.ok(
                f"under {label} the opening sweep is handed the fast-forward and the host's "
                "confirmation, and no stop",
                handed.kwargs.get("on_landed") is None
                and callable(handed.kwargs.get("forward"))
                and callable(handed.kwargs.get("confirm")),
                str(handed.kwargs),
            )

            def opened(forward: object) -> Callable[[], object]:
                return lambda: forward("main") if callable(forward) else None

            suite.ok(
                f"and under {label} what it is handed brings the checkout up to the merge",
                brings_up(opened(handed.kwargs.get("forward"))),
            )
            suite.ok(
                f"⛔ and an opening sweep handed no fast-forward under {label} is caught",
                not brings_up(opened(None)),
            )

    here = str(Path(__file__).resolve().parent)
    project = _TwoRoots(web=here, api="/c/api")
    suite.ok(
        "⛔ with several code roots the change's own repository picks the root, not the call's",
        change_view(project, "O/API", here) == (project.views["api"], ""),
    )
    suite.ok(
        "⛔ and a change in no root the project states is said, never answered from the call's root",
        change_view(project, "o/elsewhere", here)[0] is None
        and "`o/elsewhere`" in change_view(project, "o/elsewhere", here)[1]
        and root_view(project, here)[0] is project.views["web"],
    )


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    suite = Suite()
    print("Each rule is shown a violation it must redden on, then the rule is held.\n")

    print("the landed reading is the claim's, and a landed tree is removed:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        held = claim.status(work, branch, "origin")
        suite.ok(
            "the fixture's branch reads as landed by content, with no host asked",
            held.liveness is not None and held.liveness.landed,
            held.report(),
        )
        # ⛔ The must-remove side first: a sweep that removes nothing passes every keep-side check
        # there is, so this is the plant that makes the rest of the suite mean anything.
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "a landed tree is removed, and the sweep says which",
            [os.path.realpath(v.path) for v in report.removed] == [os.path.realpath(tree)]
            and not Path(tree).exists(),
            report.report(),
        )
        suite.ok(
            "and the local branch goes with it, so the claim is not left held",
            not claim._local_branch(work, branch),  # noqa: SLF001 -- the sibling's own reading
        )

    print("\na list-only sweep says what a sweep would remove, and removes nothing:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        # Beside the landed tree, one whose branch has not landed and one whose directory is gone,
        # so the list is held against a kept verdict and a registration as well as a removal.
        open_tree = str(Path(_trees(tmp)) / "2-open")
        claim.take(work, "feature/2-open", open_tree)
        gone_tree = str(Path(_trees(tmp)) / "3-gone")
        claim.take(work, "feature/3-gone", gone_tree)
        shutil.rmtree(gone_tree)

        def published() -> str:
            return claim.git(work, "ls-remote", "origin", f"refs/heads/{branch}").stdout.strip()

        def verdicts(report: Report) -> dict[str, str]:
            return {
                os.path.realpath(v.path): ("goes" if v.removed or v.listed else v.reason)
                for v in report.verdicts
            }

        before = published()
        listed = sweep(work, [], PROCEDURE_DELETES, tree_dir=_trees(tmp),
                       occupants=lambda _p: [], listing=True)
        suite.ok(
            "⛔ a list-only run names the landed tree as one a sweep would remove",
            [os.path.realpath(v.path) for v in listed.listed] == [os.path.realpath(tree)]
            and not listed.removed and "would remove" in listed.report(),
            listed.report(),
        )
        suite.ok(
            "⛔ and removes no tree, no local branch and no published ref",
            Path(tree).exists()
            and claim._local_branch(work, branch)  # noqa: SLF001 -- the sibling's own reading
            and bool(before) and published() == before,
            listed.report(),
        )
        suite.ok(
            "⛔ and leaves even a registration whose directory is gone",
            gone_tree in claim.git(work, "worktree", "list", "--porcelain").stdout,
        )
        suite.ok(
            "a tree it would remove reaches the person as a session opens",
            "would remove" in listed.message() and os.path.basename(tree) in listed.message(),
            listed.message(),
        )
        removing = sweep(work, [], PROCEDURE_DELETES, tree_dir=_trees(tmp),
                         occupants=lambda _p: [])
        suite.ok(
            "⛔ and every tree gets the verdict the removing run then acts on",
            verdicts(listed) == verdicts(removing) and not Path(tree).exists(),
            f"{verdicts(listed)} vs {verdicts(removing)}",
        )

    print("\na tree whose resource is up is kept:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        ran = Path(tmp) / "ran"

        def asked(
            command: str, *, listing: bool = False, clock: Seconds = time.monotonic
        ) -> Report:
            return sweep(work, [], "procedure", tree_dir=_trees(tmp), resource_up=command,
                         occupants=lambda _p: [], listing=listing, clock=clock)

        report = asked("echo stack-a")
        suite.ok(
            "⛔ what is up keeps the landed tree, and the person is told its name",
            Path(tree).exists() and not report.removed and "stack-a" in report.message(),
            report.report(),
        )
        listed = asked("echo stack-a", listing=True)
        suite.ok(
            "⛔ and a list-only run keeps it on the same reading, rather than listing it",
            Path(tree).exists() and not listed.listed and len(listed.kept) == 1
            and "stack-a" in listed.message(),
            listed.report(),
        )
        listed = sweep(work, [], "procedure", tree_dir=_trees(tmp), teardown=f"touch '{ran}'",
                       resource_up="echo stack-a", occupants=lambda _p: [], listing=True)
        suite.ok(
            "⛔ where a teardown runs first, a list-only run runs neither it nor the check, and "
            "lists the tree with that stated",
            Path(tree).exists() and not ran.exists() and len(listed.listed) == 1
            and "teardown" in listed.report(),
            listed.report(),
        )
        report = asked("echo away >&2; exit 1")
        suite.ok(
            "⛔ a check that fails keeps it, and the person is told it was unanswered",
            Path(tree).exists() and not report.removed
            and "unanswered" in report.message() and "away" in report.message(),
            report.report(),
        )
        # A clock that stands at the budget's end once the tree's own readings are done.
        ticks = iter([0.0, 0.0])
        report = asked(f"touch '{ran}'", clock=lambda: next(ticks, float(BUDGET_SECONDS)))
        suite.ok(
            "⛔ a check the sweep's bound leaves no time for is not asked, and that is reported",
            Path(tree).exists() and not ran.exists() and "was not asked" in report.message(),
            report.report(),
        )
        report = asked(f'echo "$MJOLNIR_TREE" > \'{ran}\'')
        suite.ok(
            "a check that names nothing is told the tree, and the removal follows it",
            not Path(tree).exists() and len(report.removed) == 1
            and ran.read_text().strip() == os.path.realpath(_trees(tmp)) + "/1-landed",
            report.report(),
        )

    print("\nwhat a landed tree's stopped stack left:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        state = Path(tmp) / "left"
        state.write_text("a-volume\n")
        # Answers for the landed tree alone, as a listing that reads its tree does.
        own = f"case \"$MJOLNIR_TREE\" in */{os.path.basename(tree)}) cat '{state}';; esac"
        empties = f": > '{state}'"

        def leaving(
            stated: claim.StackLeft, *, listing: bool = False, teardown: str | None = None,
            clock: Seconds = time.monotonic,
        ) -> Report:
            return sweep(work, [], "procedure", tree_dir=_trees(tmp), left_behind=stated,
                         teardown=teardown, occupants=lambda _p: [], listing=listing, clock=clock)

        listed = leaving(claim.StackLeft(own, empties), listing=True)
        suite.ok(
            "⛔ a list-only run names it and removes nothing",
            state.read_text() == "a-volume\n" and Path(tree).exists() and len(listed.listed) == 1
            and "a-volume" in listed.message(),
            listed.report(),
        )
        listed = leaving(claim.StackLeft(own, empties), listing=True, teardown="true")
        suite.ok(
            "⛔ and where a teardown runs first, says that what is left is not established",
            "nor is what its stack left" in listed.message()
            and "a-volume" not in listed.message(),
            listed.report(),
        )
        listed = leaving(claim.StackLeft("exit 1", empties), listing=True)
        suite.ok(
            "⛔ a list-only run keeps a tree whose listing fails, as the removing run does",
            not listed.listed and "unanswered" in listed.message(),
            listed.report(),
        )
        ticks = iter([0.0, 0.0])
        report = leaving(claim.StackLeft(own, empties),
                         clock=lambda: next(ticks, float(BUDGET_SECONDS)))
        suite.ok(
            "⛔ a sweep out of time removes neither what was left nor the tree, and says so",
            Path(tree).exists() and state.read_text() == "a-volume\n"
            and "was not asked" in report.message(),
            report.report(),
        )
        report = leaving(claim.StackLeft(own, empties))
        suite.ok(
            "⛔ the sweep removes what the stack left with the tree, and tells the person",
            not Path(tree).exists() and state.read_text() == ""
            and all("removed `a-volume`" in said
                    for said in (report.message(), report.told(), report.report())),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        report = sweep(work, [], "procedure", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       left_behind=claim.StackLeft("echo a-volume", "exit 1"))
        suite.ok(
            "⛔ and what it keeps is told with the reason, the tree going all the same",
            not Path(tree).exists() and "kept `a-volume`" in report.message()
            and "as its own too" in report.message(),
            report.report(),
        )

    print("\na resource whose tree is gone is named, and stopped only by a stated command:")

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        live = str(Path(_trees(tmp)) / "2-live")
        claim.take(work, "feature/2-live", live)
        gone = os.path.realpath(_trees(tmp)) + "/9-gone"
        state, log = Path(tmp) / "running", Path(tmp) / "stopped"
        listing = f"cat '{state}'"

        def running(*lines: str) -> None:
            state.write_text("".join(f"{line}\n" for line in lines))

        def swept(
            *,
            resources_running: str | None = None,
            resource_stop: str | None = None,
            listing: bool = False,
            clock: Seconds = time.monotonic,
        ) -> Report:
            return sweep(work, [], "procedure", tree_dir=_trees(tmp),
                         occupants=lambda _p: [], resources_running=resources_running,
                         resource_stop=resource_stop, listing=listing, clock=clock)

        running(f"{gone}\tstack-gone", f"{os.path.realpath(live)}\tstack-live",
                f"{os.path.realpath(work)}\tstack-main")
        report = swept()
        suite.ok(
            "a project stating no listing has nothing listed, and its sweep is what it was",
            not report.orphans and "stack-gone" not in report.report(),
            report.report(),
        )
        report = swept(resources_running=listing)
        suite.ok(
            "⛔ a resource whose tree is gone is named on the event, with the tree it was for",
            [(o.tree, o.resource) for o in report.orphans] == [(gone, "stack-gone")]
            and "stack-gone" in report.message() and gone in report.message(),
            report.report(),
        )
        suite.ok(
            "⛔ and a resource whose tree is still here is not, the main checkout included",
            "stack-live" not in report.report() and "stack-main" not in report.report(),
            report.report(),
        )
        suite.ok(
            "⛔ nothing is stopped where no stop command is stated, and the report says so",
            Path(state).read_text().count("stack-gone") == 1
            and not report.orphans[0].stopped and "no stop command" in report.message(),
            report.report(),
        )
        running("trees/9-gone\tstack-relative")
        report = swept(resources_running=listing)
        suite.ok(
            "a relative tree path is read against the main checkout",
            [o.tree for o in report.orphans]
            == [os.path.join(os.path.realpath(work), "trees", "9-gone")],
            report.report(),
        )
        running("a line with no tree in it")
        report = swept(resources_running=listing)
        suite.ok(
            "⛔ a line naming no tree is named as unread, never guessed at",
            not report.orphans and "names no tree" in report.message()
            and "a line with no tree in it" in report.message(),
            report.report(),
        )
        report = swept(resources_running="echo away >&2; exit 1")
        suite.ok(
            "⛔ a listing that fails is unanswered on the event, never read as nothing running",
            not report.orphans and "went unanswered" in report.message()
            and "away" in report.message(),
            report.report(),
        )
        ticks = iter([0.0])
        report = swept(resources_running=f"touch '{log}'",
                       clock=lambda: next(ticks, float(BUDGET_SECONDS)))
        suite.ok(
            "⛔ a listing the sweep's bound leaves no time for is not asked, and that is reported",
            not log.exists() and "not asked" in report.message(),
            report.report(),
        )

        running(f"{gone}\tstack-gone")
        stop = (f'printf "%s|%s\\n" "$MJOLNIR_TREE" "$MJOLNIR_RESOURCE" >> \'{log}\'; '
                f": > '{state}'")
        report = swept(resources_running=listing, resource_stop=stop, listing=True)
        suite.ok(
            "⛔ a list-only run names the resource and runs no stop, saying a removing sweep would",
            not log.exists() and [(o.resource, o.stopped) for o in report.orphans]
            == [("stack-gone", False)] and "a list runs none" in report.message(),
            report.report(),
        )
        report = swept(resources_running=listing, resource_stop=stop)
        suite.ok(
            "⛔ a stated stop runs once per resource, told the tree and the resource",
            log.read_text() == f"{gone}|stack-gone\n",
            log.read_text() if log.exists() else "it did not run",
        )
        suite.ok(
            "⛔ and a stop the listing no longer names is reported stopped, on the event",
            [o.stopped for o in report.orphans] == [True] and "stopped by" in report.message(),
            report.report(),
        )
        running(f"{gone}\tstack-gone")
        report = swept(resources_running=listing, resource_stop="true")
        suite.ok(
            "⛔ a stop that exits zero is read back, and one still listed is still up",
            [o.stopped for o in report.orphans] == [False]
            and "still names it" in report.message(),
            report.report(),
        )
        other = Path(tmp) / "another-clone"
        other.mkdir()
        outside_path = os.path.realpath(tmp) + "/elsewhere/9-gone"
        running(f"{os.path.realpath(other)}\tsomebody-elses-stack",
                f"{outside_path}\tstack-outside")
        log.unlink()
        report = swept(resources_running=listing, resource_stop=stop)
        suite.ok(
            "⛔ a path still there is not gone, whatever repository it belongs to",
            "somebody-elses-stack" not in report.report(),
            report.report(),
        )
        suite.ok(
            "⛔ and a gone path outside the tree directory is named and never stopped",
            [(o.resource, o.stopped) for o in report.orphans] == [("stack-outside", False)]
            and not log.exists() and "not under this project's tree directory" in report.message(),
            report.report(),
        )
        running(f"{gone}\tstack-gone")
        report = swept(resources_running=listing, resource_stop="echo refused; exit 4")
        suite.ok(
            "⛔ a stop that fails is reported with its exit and what it said",
            [o.stopped for o in report.orphans] == [False]
            and "exited 4" in report.message() and "refused" in report.message(),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        real_checkout = claim.main_checkout

        def unreadable_checkout(root: str | Path) -> str:
            raise claim.ClaimError("the main checkout could not be read")

        claim.main_checkout = unreadable_checkout
        try:
            report = sweep(work, [], "procedure", tree_dir=_trees(tmp),
                           occupants=lambda _p: [], remove=_never_removes(),
                           read=lambda _b: _landed_status(tree),
                           resources_running="true")
        finally:
            claim.main_checkout = real_checkout
        suite.ok(
            "⛔ a pass that cannot run is unestablished, and the tree verdicts are kept",
            len(report.verdicts) == 1 and "the main checkout could not be read" in report.message(),
            report.report(),
        )
        listing = f"printf '%s\\tstack-a\\n' '{os.path.realpath(tree)}'"
        report = sweep(work, [], "procedure", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       resources_running=listing)
        suite.ok(
            "⛔ asked after the removals, so a tree this sweep removed counts as gone",
            len(report.removed) == 1
            and [o.resource for o in report.orphans] == ["stack-a"],
            report.report(),
        )

    print("\nthe project's teardown runs before the removal:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        ran = Path(tmp) / "ran"

        def torn(command: str, *, clock: Seconds = time.monotonic) -> Report:
            return sweep(work, [], "procedure", tree_dir=_trees(tmp), teardown=command,
                         occupants=lambda _p: [], clock=clock)

        report = torn("echo the reason; exit 3")
        suite.ok(
            "⛔ a teardown that fails keeps the landed tree, and the person is told why",
            Path(tree).exists() and not report.removed
            and "exited 3" in report.message() and "the reason" in report.message(),
            report.report(),
        )
        # A clock that reads one second before the budget once the tree's own readings are done.
        ticks = iter([0.0, 0.0])
        report = torn(f"touch '{ran}'", clock=lambda: next(ticks, BUDGET_SECONDS - 1.0))
        suite.ok(
            "⛔ a teardown the sweep's bound leaves no time for does not run, and is reported",
            Path(tree).exists() and not ran.exists() and "did not run" in report.message(),
            report.report(),
        )
        # Five seconds of the same budget left, and a command longer than that.
        ticks = iter([0.0, 0.0])
        report = torn("sleep 20", clock=lambda: next(ticks, BUDGET_SECONDS - 5.0))
        suite.ok(
            "⛔ and one that outlasts what is left is stopped, and is reported",
            Path(tree).exists() and "did not finish in 5s" in report.message(),
            report.report(),
        )
        report = torn(f'echo "$MJOLNIR_TREE" > \'{ran}\'')
        suite.ok(
            "a teardown that succeeds is told the tree, and the removal follows it",
            not Path(tree).exists() and len(report.removed) == 1
            and ran.read_text().strip() == os.path.realpath(_trees(tmp)) + "/1-landed"
            and "teardown ran" in report.message(),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        tree, ran = str(Path(_trees(tmp)) / "2-in-flight"), Path(tmp) / "ran"
        claim.take(work, "feature/2-in-flight", tree)
        sweep(work, [], "never", tree_dir=_trees(tmp), teardown=f"touch '{ran}'",
              occupants=lambda _p: [])
        suite.ok(
            "⛔ a tree the sweep keeps is never torn down",
            Path(tree).exists() and not ran.exists(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        tree = str(Path(_trees(tmp)) / "2-in-flight")
        claim.take(work, "feature/2-in-flight", tree)
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "a branch that has not landed is never removed by the sweep",
            Path(tree).exists() and not report.removed,
            report.report(),
        )
        suite.ok(
            "and the report says which reading kept it, rather than that it was skipped",
            any("has not landed" in v.reason for v in report.kept),
            report.report(),
        )
        # ⛔ § 7's route to the person: the same claim, with nothing behind it, is the person's
        # and is put to nobody, where the same tree read as nobody's is said unprompted.
        asked_first = [v for v in report.kept if v.attention]
        person_report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       person=lambda _branch: True)
        suite.ok(
            "⛔ a claim with nothing behind it on an item the person writes by hand is kept as "
            "theirs, and said to nobody unprompted",
            bool(asked_first) and Path(tree).exists()
            and any("by hand" in v.reason and not v.attention for v in person_report.kept)
            and "2-in-flight" not in person_report.message(),
            person_report.report(),
        )
        unread_report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       person=lambda _branch: None)
        suite.ok(
            "⛔ a route that went unread keeps the claim's own reading and names what it lost",
            any(v.attention and any("by hand" in u for u in v.unestablished)
                for v in unread_report.kept),
            unread_report.report(),
        )
        # ⛔ The arm § 10 cares about most: a branch whose landing could not be *established* reads
        # exactly like one that has not landed, and only one of the two is a sentence a reader can
        # act on. What the host could not answer is carried through rather than collapsed.
        half = claim.Status(
            True,
            "0" * 40,
            claim.Holder(),
            claim.Liveness(
                True,
                "the ref carries commits beyond the integration branch",
                unestablished=["what the host records about this branch's pull requests"],
            ),
            False,
        )
        unreadable = sweep(work, [], "never", tree_dir=_trees(tmp), read=lambda _b: half, occupants=lambda _p: [])
        suite.ok(
            "⛔ a branch whose landing the host could not answer for is kept, not removed",
            Path(tree).exists() and not unreadable.removed,
            unreadable.report(),
        )
        suite.ok(
            "and the report says which answer was missing rather than only that it was kept",
            "what the host records" in unreadable.report(),
            unreadable.report(),
        )

    print("\nclean is not disposability:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / ".gitignore").write_text("secret.env\nbuild/\nlink\n")
        claim.git(tree, "add", ".gitignore")
        claim.git(tree, "commit", "--quiet", "-m", "ignore some things")
        (Path(tree) / "secret.env").write_text("a credential minted by hand\n")
        # ⛔ The committed `.gitignore` moves the branch off the integration tip, so the landed
        # reading is taken again rather than assumed: this fixture is about the oracle and must
        # not pass because the branch stopped reading as landed.
        read: Read = lambda _b: _landed_status(tree)  # noqa: E731
        report = sweep(work, [], "never", tree_dir=_trees(tmp), read=read, occupants=lambda _p: [])
        suite.ok(
            "a tree holding an ignored file no rebuild writes again is kept",
            Path(tree).exists() and not report.removed,
            report.report(),
        )
        suite.ok(
            "and the file is named, so the reader can rescue it",
            any("secret.env" in p for v in report.kept for p in v.paths),
            report.report(),
        )
        # The planted exemption: with the same path declared regenerable the tree goes. This is
        # what makes the assertion above an assertion about the oracle rather than about `kept`
        # being the default.
        gone_report = sweep(work, ["secret.env"], "never", tree_dir=_trees(tmp), read=read,
                            occupants=lambda _p: [])
        suite.ok(
            "⛔ and with that path declared regenerable the same tree is removed",
            not Path(tree).exists() and len(gone_report.removed) == 1,
            gone_report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / ".gitignore").write_text("link\nlinks/\n")
        claim.git(tree, "add", ".gitignore")
        claim.git(tree, "commit", "--quiet", "-m", "ignore the links")
        outside = Path(tmp) / "outside"
        outside.mkdir()
        (outside / "material.txt").write_text("not in any tree\n")
        os.symlink(str(outside / "material.txt"), str(Path(tree) / "link"))
        (Path(tree) / "links").mkdir()
        os.symlink(str(outside), str(Path(tree) / "links" / "whole"))
        read = lambda _b: _landed_status(tree)  # noqa: E731
        keeping, _unknown = precious(tree, [])
        suite.ok(
            "an ignored symlink is not precious, however it is ignored",
            keeping == [],
            str(keeping),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), read=read, occupants=lambda _p: [])
        suite.ok(
            "so a tree holding only ignored symlinks is removed",
            not Path(tree).exists() and len(report.removed) == 1,
            report.report(),
        )
        suite.ok(
            "and what the symlink pointed at is untouched, which is why the exemption is safe",
            (outside / "material.txt").exists(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / ".gitignore").write_text("cache/\n")
        claim.git(tree, "add", ".gitignore")
        claim.git(tree, "commit", "--quiet", "-m", "ignore the cache")
        deep = Path(tree) / "a" / "b" / "cache"
        deep.mkdir(parents=True)
        (deep / "object").write_text("rebuilt on demand\n")
        suite.ok(
            "a bare name covers the path wherever it appears, per § 10's matching rule",
            covered("a/b/cache/object", ["cache"]) == "cache",
        )
        suite.ok(
            "and an entry naming a directory covers everything beneath it",
            covered("build/out/thing.o", ["build"]) == "build",
        )
        suite.ok(
            "while a name that matches nothing in the path covers nothing",
            covered("a/b/cache/object", ["dist"]) is None,
        )
        keeping, _unknown = precious(tree, ["cache"])
        suite.ok("so the tree reads as holding nothing precious", keeping == [], str(keeping))

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / "uncommitted.txt").write_text("work nobody has committed\n")
        read = lambda _b: _landed_status(tree)  # noqa: E731
        report = sweep(work, ["*"], "never", tree_dir=_trees(tmp), read=read, occupants=lambda _p: [])
        suite.ok(
            "⛔ an untracked change keeps the tree even with everything declared regenerable",
            Path(tree).exists() and not report.removed,
            report.report(),
        )
        suite.ok(
            "and it is named, the regenerable list reaching ignored paths only",
            any("uncommitted.txt" in p for v in report.kept for p in v.paths),
            report.report(),
        )

    print("\nthe trees that are never touched:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        remover = _never_removes()
        report = sweep(
            work, [], "never", read=lambda _b: None, remove=remover, occupants=lambda _p: []
        )
        suite.ok(
            "the main checkout is not a tree the sweep looks at at all",
            all(os.path.realpath(v.path) != os.path.realpath(work) for v in report.verdicts),
            report.report(),
        )
        suite.ok(
            "a claim that could not be read removes nothing, and says what was missing",
            not remover.seen and any(v.unestablished for v in report.kept),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        remover = _never_removes()
        report = sweep(
            work,
            [],
            "never",
            remove=remover,
            occupants=lambda _p: [(4242, "another-session")],
        )
        suite.ok(
            "a tree another live session occupies is kept, and nothing is asked to remove it",
            not remover.seen and Path(tree).exists(),
            report.report(),
        )
        suite.ok(
            "and the occupant is named, so the reader need not look it up",
            any("4242" in v.reason for v in report.kept),
            report.report(),
        )
        unreadable = sweep(work, [], "never", tree_dir=_trees(tmp), remove=remover, occupants=lambda _p: None)
        suite.ok(
            "⛔ an unreadable open-file table is unestablished and not idle, so the tree stays",
            not remover.seen and any(v.unestablished for v in unreadable.kept),
            unreadable.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        remover = _never_removes()
        # ⛔ The shipped reading and not a stub for it, and this process's own working directory
        # rather than an argument: a session pinned to its tree is a session whose cwd *is* the
        # tree, which is the whole of what `claim.standing_in` asks. A lambda here would assert
        # the sweep honours a verdict and say nothing about how that verdict is reached.
        here = os.getcwd()
        try:
            os.chdir(tree)
            report = sweep(work, [], "never", tree_dir=_trees(tmp), remove=remover, occupants=lambda _p: [])
        finally:
            os.chdir(here)
        suite.ok(
            "⛔ the caller's own tree is stopped on rather than removed, even though it landed",
            not remover.seen and Path(tree).exists(),
            report.report(),
        )
        suite.ok(
            "and the stop says what clears it — leaving, and a later sweep where there is no exit",
            any("standing in it" in v.reason and "later sweep" in v.reason for v in report.kept),
            report.report(),
        )
        # ⛔ The other end of the same proof, which is what makes it end to end rather than an
        # assertion about one call: the later session is this process once it has left, running
        # the identical sweep with nothing injected into the reading, and the tree goes.
        gone_report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ and a later session, standing outside it, removes the tree the pinned one left",
            not Path(tree).exists() and len(gone_report.removed) == 1,
            gone_report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, _tree = _landed_world(tmp)
        helper = Path(work) / ".helpers" / "one"
        claim.git(work, "worktree", "add", "--quiet", "--detach", str(helper))
        outside = Path(tmp) / "by-hand"
        claim.git(work, "worktree", "add", "--quiet", "--detach", str(outside))
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        named = {os.path.realpath(v.path): v for v in report.kept}
        suite.ok(
            "⛔ a tree outside the stated tree directory is named and not removed, whether the "
            "harness cut it inside the checkout or a person cut it beside the checkout",
            helper.exists()
            and outside.exists()
            and all(
                os.path.realpath(p) in named
                and "not under this project's tree directory" in named[os.path.realpath(p)].reason
                for p in (helper, outside)
            ),
            report.report(),
        )
        suite.ok(
            "and neither prompts anybody, a tree nobody cut for an item being nobody's to act on",
            all(not named[os.path.realpath(p)].attention for p in (helper, outside)),
            report.message(),
        )

    # ⛔ **The anchor, which every fixture above misses by stating an absolute directory.** Found
    # by running the shipped sweep on this repository rather than by reading: a relative `tree_dir`
    # joined to the caller's own tree resolves one level too deep, every real tree reads as
    # outside, and the carrier becomes the no-op it exists to end.
    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        here = os.getcwd()
        try:
            # Standing in the tree, which is where this carrier's own session usually is.
            os.chdir(tree)
            resolved = claim.tree_root(
                "../../trees", claim.git(work, "rev-parse", "--show-toplevel").stdout.strip()
            )
            suite.ok(
                "⛔ a relative tree directory resolves against the main checkout, not the caller",
                os.path.realpath(str(resolved)) == os.path.realpath(_trees(tmp)),
                f"{resolved} vs {_trees(tmp)}",
            )
            found = registered(work, "../../trees")
            suite.ok(
                "so the project's own trees read as inside it, from a session standing in one",
                any(
                    os.path.realpath(t.path) == os.path.realpath(tree) and not t.outside
                    for t in found
                ),
                str([(t.path, t.outside) for t in found]),
            )
        finally:
            os.chdir(here)
        suite.ok(
            "and an absolute directory is taken as stated, which is what the fixtures above pass",
            claim.tree_root(_trees(tmp), work) == _trees(tmp),
        )

    # ⛔ The other direction of the same scope, and the one a review found as a silent no-op: § 10
    # names a project that nests its trees **inside** its checkout, and the helper-tree reading
    # answers *not a work tree* for every one of them — so the sweep pruned nothing there and
    # reported each landed tree as a helper's, which is the one reason the surface keeps quiet.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        inside = Path(work) / ".worktrees"
        inside.mkdir()
        branch, tree = "feature/6-nested", str(inside / "6-nested")
        claim.take(work, branch, tree)
        for key, value in (("user.email", "n"), ("user.name", "N")):
            claim.git(tree, "config", key, value)
            claim.git(work, "config", key, value)
        (Path(tree) / "nested.txt").write_text("the work\n")
        claim.git(tree, "add", "nested.txt")
        claim.git(tree, "commit", "--quiet", "-m", "the work")
        claim.git(tree, "push", "--quiet", "--force", "origin", f"HEAD:{claim.REFS_PREFIX}{branch}")
        (Path(work) / "nested.txt").write_text("the work\n")
        claim.git(work, "add", "nested.txt")
        claim.git(work, "commit", "--quiet", "-m", "squashed")
        claim.git(work, "push", "--quiet", "origin", "main")
        under = sweep(work, [], "never", tree_dir=str(inside), occupants=lambda _p: [])
        suite.ok(
            "⛔ a tree under a tree directory that is itself inside the checkout is pruned, not "
            "read as a helper's",
            not Path(tree).exists() and len(under.removed) == 1,
            under.report(),
        )

    # ⛔ The depth half of the same scope, in a world of its own because the arm above asserts a
    # removal and this one plants something inside the tree that would be removed. ⚠️ The tree is
    # placed rather than measured: what a harness was observed doing is cutting helpers' trees at
    # its managed root, and this is the other direction the same comparison has to answer -- a
    # worktree registered under the configured directory at a depth no leaf has.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        inside = Path(work) / ".worktrees"
        inside.mkdir()
        branch, tree = "feature/9-deep", str(inside / "9-deep")
        claim.take(work, branch, tree)
        helper = Path(tree) / ".claude" / "worktrees" / "helper"
        helper.parent.mkdir(parents=True, exist_ok=True)
        claim.git(work, "worktree", "add", str(helper), "-b", "chore/helper", "HEAD")
        seen = registered(work, str(inside))
        mine = [t for t in seen if os.path.realpath(t.path) == os.path.realpath(tree)]
        theirs = [t for t in seen if os.path.realpath(t.path) == os.path.realpath(str(helper))]
        suite.ok(
            "⛔ a worktree registered inside a work tree reads as outside the scope, being a "
            "level deeper than the leaf",
            len(theirs) == 1 and theirs[0].outside,
            str([(t.path, t.outside) for t in seen]),
        )
        suite.ok(
            "while the work tree holding it is still this project's",
            len(mine) == 1 and not mine[0].outside,
            str([(t.path, t.outside) for t in seen]),
        )
        # ⚠️ And the consequence this project's own `regenerable` comment states: a tree still
        # holding one is kept and the path reported, rather than removed with it inside. Measured
        # here rather than asserted of the oracle -- the helper's directory is untracked content
        # no rebuild writes again, which is the oracle's own reading and not a second rule.
        held_report = sweep(work, [], "never", tree_dir=str(inside), occupants=lambda _p: [])
        suite.ok(
            "⛔ so the work tree is kept rather than removed with a helper's tree inside it",
            Path(tree).exists() and not held_report.removed and helper.exists(),
            held_report.report(),
        )
        suite.ok(
            "and the report names the path a reader would want to rescue",
            ".claude/worktrees/helper" in held_report.report(),
            held_report.report(),
        )
        # And the fallback, which is what the sweep had before the directory was passed in: with
        # no directory stated the same tree reads as a helper's and is kept. Stated as the weaker
        # reading rather than left to look like a bug.
        _origin2, work2 = _world(tmp, "second")
        inside2 = Path(work2) / ".worktrees"
        inside2.mkdir()
        claim.take(work2, "feature/7-nested", str(inside2 / "7-nested"))
        blind = sweep(work2, [], "never", occupants=lambda _p: [])
        suite.ok(
            "while with no tree directory stated the helper-tree reading answers instead",
            any("not under this project's tree directory" in v.reason for v in blind.kept),
            blind.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        report = sweep(
            work,
            [],
            "never",
            remove=lambda _b, _t: ("", "refused: the tree holds something git does not track"),
            occupants=lambda _p: [],
        )
        suite.ok(
            "a landed tree whose release was refused is kept, and the refusal is carried through",
            Path(tree).exists() and any("refused" in v.reason for v in report.kept),
            report.report(),
        )
        suite.ok(
            "⛔ and it reaches the person, rather than being swallowed as an ordinary kept tree",
            "refused" in report.message(),
            report.message(),
        )

    # Plant: a locked tree through the remover that ships, which git refuses to remove.
    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        claim.git(work, "worktree", "lock", tree)
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ a locked tree is kept and the person is told it was not removed",
            Path(tree).exists()
            and not report.removed
            and "**not** removed" in report.message(),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        claim.take(work, "feature/5-quiet", str(Path(_trees(tmp)) / "5-quiet"))
        live_status = claim.Status(
            True,
            "0" * 40,
            claim.Holder(),
            claim.Liveness(True, "an open pull request references the ref"),
            False,
        )
        ordinary = sweep(
            work, [], "never", tree_dir=_trees(tmp), read=lambda _b: live_status,
            occupants=lambda _p: []
        )
        suite.ok(
            "⚠️ while a tree whose branch is live says nothing at all, that being every tree "
            "somebody is working in",
            bool(ordinary.kept) and ordinary.message() == "",
            ordinary.message() or ordinary.report(),
        )
        # ⛔ The other half of the same table, and the one the quiet arm must not swallow: § 10
        # makes an orphaned candidate a person's call, so the sweep that finds one says so.
        orphaned = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ but an orphaned candidate is said, that being the reading § 10 asks about",
            "has not landed" in orphaned.message(),
            orphaned.message() or orphaned.report(),
        )

    print("\nthe published ref is `delete_branch`'s and nobody else's:")

    for stated, expected in (("procedure", False), ("host", True), ("never", True)):
        with tempfile.TemporaryDirectory() as tmp:
            work, branch, tree = _landed_world(tmp)
            report = sweep(work, [], stated, tree_dir=_trees(tmp), occupants=lambda _p: [])
            standing_ref = claim.remote_ref_sha(work, "origin", branch)
            suite.ok(
                f"under `{stated}` the published ref "
                + ("stands" if expected else "is deleted by this carrier"),
                (standing_ref is not None) == expected and len(report.removed) == 1,
                f"ref {'present' if standing_ref else 'gone'}; {report.report()}",
            )
            suite.ok(
                f"and under `{stated}` the tree and the local branch go either way",
                not Path(tree).exists()
                and not claim._local_branch(work, branch),  # noqa: SLF001
                report.report(),
            )

    print("\nbounded, and it says what it did not reach:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, _tree = _landed_world(tmp)
        for index in (2, 3):
            claim.take(work, f"feature/{index}-more", str(Path(_trees(tmp)) / f"{index}-more"))
        ticks = iter([0.0] + [100.0] * 20)
        remover = _never_removes()
        report = sweep(
            work,
            [],
            "never",
            budget=10,
            clock=lambda: next(ticks),
            remove=remover,
            occupants=lambda _p: [],
        )
        suite.ok(
            "a budget that runs out stops the sweep rather than overrunning the hook's timeout",
            not report.verdicts and not remover.seen,
            report.report(),
        )
        suite.ok(
            "and names every tree it did not look at, rather than reporting them in order",
            len(report.unreached) == 3,
            report.report(),
        )
        suite.ok(
            "and the count is in the report a reader sees",
            "not looked at" in report.report(),
            report.report(),
        )

    print("\na kept tree is re-examined, never remembered:")

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        tree = str(Path(_trees(tmp)) / "4-kept")
        claim.take(work, "feature/4-kept", tree)
        reads_asked: list[str] = []

        def read_counted(branch: str) -> claim.Status:
            reads_asked.append(branch)
            return claim.Status(
                True, "0" * 40, claim.Holder(), claim.Liveness(True, "a helper holds it"), False
            )

        first = sweep(work, [], "never", tree_dir=_trees(tmp), read=read_counted,
                      occupants=lambda _p: [])
        second = sweep(work, [], "never", tree_dir=_trees(tmp), read=read_counted,
                       occupants=lambda _p: [])
        suite.ok(
            "⛔ the second sweep reads the same tree again rather than recalling a verdict",
            len(reads_asked) == 2,
            f"the reading was taken {len(reads_asked)} time(s)",
        )
        suite.ok(
            "and reaches the same answer, there being no store for either run to disagree with",
            [v.reason for v in first.kept] == [v.reason for v in second.kept],
        )
        suite.ok(
            "and no sweep wrote anything into the tree it kept",
            sorted(p.name for p in Path(tree).iterdir()) == [".git", "README.md"],
            str(sorted(p.name for p in Path(tree).iterdir())),
        )

    print("\nthe event that opens a session:")

    with tempfile.TemporaryDirectory() as tmp:
        bare = Path(tmp) / "states-nothing"
        bare.mkdir()
        swept_runs: list[str] = []

        def record_ran(*_a: object, **_k: object) -> Report:
            swept_runs.append("ran")
            return Report()

        said = answer({"cwd": str(bare)}, run=record_ran)
        suite.ok(
            "⛔ a project that states no configuration is answered with silence and not a report",
            said == {} and not swept_runs,
            str(said),
        )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "in-place"
        (where / ".claude").mkdir(parents=True)
        shutil.copy(
            Path(__file__).resolve().parent.parent / "config" / "examples" / "none.yaml",
            where / ".claude" / "mjolnir.yaml",
        )
        swept_runs = []
        said = answer({"cwd": str(where)}, run=record_ran)
        suite.ok(
            "⛔ and a project that cuts no tree is answered with silence, its key being null",
            said == {} and not swept_runs,
            str(said),
        )

    # ⛔ What a configuration that is stated and does not resolve is answered with, held against
    # **the reader's own answer for that root** and never against a substring of this arm's fixed
    # prefix. The assertion these replace matched `did not resolve`, which is the arm's own text:
    # it was green with the reason absent, which is the state #257 was filed on, and green with
    # the exception absent too.
    shipped = Path(__file__).resolve().parent.parent / "config" / "examples"
    reader = shared_reader()
    assert reader is not None, "the configuration reader beside this script is not reachable"

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "one-key-short"
        (where / ".claude").mkdir(parents=True)
        # A configuration one **required** key short, which is the state § 1 says a change making
        # a key required creates on purpose: the stop names the key and the repair is one line.
        whole = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
        kept: list[str] = []
        dropping = False
        for line in whole.splitlines(keepends=True):
            if line.startswith("deploy:"):
                dropping = True
                continue
            if dropping and (not line.strip() or line.startswith((" ", "#"))):
                continue
            dropping = False
            kept.append(line)
        (where / ".claude" / "mjolnir.yaml").write_text("".join(kept), encoding="utf-8")

        stop = reader.why_refused(str(where))
        said = answer({"cwd": str(where)})
        message = str(said.get("systemMessage", ""))
        suite.ok(
            "⚠️ while a configuration that is stated and does not resolve is reported",
            bool(message),
            str(said),
        )
        suite.ok(
            "⛔ and the message carries the reader's own first stop, not the exception's class",
            bool(stop) and stop in message,
            f"the reader said {stop!r}; the arm said {message!r}",
        )
        suite.ok(
            "⛔ and a configuration stopped on by a required key is answered with that key",
            "deploy" in message and "ConfigError" not in message,
            message,
        )
        suite.ok(
            "and the arm interrupts nothing: one message to the person and no decision",
            set(said) == {"systemMessage"} and "hookSpecificOutput" not in json.dumps(said),
            str(said),
        )
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["sweep", "--skills-root", str(where)])
        suite.ok(
            "⛔ and the CLI arm answers with the same reason for the same configuration",
            code == 1 and stop in out.getvalue(),
            out.getvalue(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "long-stop"
        (where / ".claude").mkdir(parents=True)
        # ⚠️ A refusal that interpolates the project's own stated value, which is the case
        # `refusal_text`'s cut exists for: sixty thousand characters of it here.
        (where / ".claude" / "mjolnir.yaml").write_text(
            (shipped / "github-issues.yaml")
            .read_text(encoding="utf-8")
            .replace("kind: worktree", 'kind: "' + "x" * 60000 + '"', 1),
            encoding="utf-8",
        )
        stop = reader.why_refused(str(where))
        message = str(answer({"cwd": str(where)}).get("systemMessage", ""))
        suite.ok(
            "⛔ and a long stop is cut by the one implementation rather than by a copy here",
            len(stop) <= reader.STOP_LIMIT + len(" […]") and stop.endswith("[…]"),
            f"{len(stop)} characters, ending {stop[-8:]!r}",
        )
        suite.ok(
            "and the arm appends that stop whole, cutting nothing of its own",
            message.endswith(stop),
            message[-80:],
        )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "configured"
        (where / ".claude").mkdir(parents=True)
        shutil.copy(shipped / "github-issues.yaml", where / ".claude" / "mjolnir.yaml")
        quiet = answer({"cwd": str(where)}, run=_no_sweep)
        suite.ok(
            "⚠️ a sweep with nothing to say says nothing, this event firing on every session",
            quiet == {},
            str(quiet),
        )
        def loud_sweep(*_a: object, **_k: object) -> Report:
            return Report(
                verdicts=[Verdict("/a/tree", "feature/9-x", True, "its branch landed")]
            )

        loud = answer({"cwd": str(where)}, run=loud_sweep)
        suite.ok(
            "⛔ and a sweep that removed a tree says so, to the person rather than into context",
            "systemMessage" in loud and "additionalContext" not in json.dumps(loud),
            str(loud),
        )
        failed = answer({"cwd": str(where)}, run=_raises)
        suite.ok(
            "a sweep that could not run reports that it examined nothing, and interrupts nothing",
            "did not run" in str(failed.get("systemMessage", "")),
            str(failed),
        )

    out = io.StringIO()
    code = hook(io.StringIO("not json at all"), out=out)
    suite.ok(
        "a payload that is not readable at all interrupts nothing and says nothing",
        code == 0 and out.getvalue() == "",
        out.getvalue(),
    )

    print("\nwork git already has, which a status cannot see:")

    # ⛔ The worst defect of this carrier's first draft, planted both ways. A branch pushed,
    # squash-merged and then committed to once more without pushing reads **landed** — the landed
    # test is taken against the published ref — while `git status` is empty, because the work is
    # committed. The tree was removed and the local branch force-deleted.
    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        (Path(tree) / "followup.txt").write_text("a fix nobody pushed\n")
        claim.git(tree, "add", "followup.txt")
        claim.git(tree, "commit", "--quiet", "-m", "the follow-up fix")
        held = claim.status(work, branch, "origin")
        suite.ok(
            "the fixture is the dangerous shape: landed, clean, and carrying an unpushed commit",
            bool(held.liveness and held.liveness.landed)
            and claim.git(tree, "status", "--porcelain").stdout.strip() == ""
            and prune_precious_is_empty(tree),
            held.report(),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ a landed tree carrying a commit the reading never saw is kept, not removed",
            Path(tree).exists() and not report.removed,
            report.report(),
        )
        suite.ok(
            "and the commit is named, so a reader can see what would have been lost",
            any("the follow-up fix" in p for v in report.kept for p in v.paths),
            report.report(),
        )
        suite.ok(
            "and it reaches the person rather than sitting in the full report alone",
            "never saw" in report.message(),
            report.message(),
        )

    # The must-remove counterpart: the identical fixture with nothing unpushed goes.
    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        carried, unread = unpushed(tree, claim.remote_ref_sha(work, "origin", branch))
        suite.ok(
            "⛔ and with nothing unpushed the same reading finds no commit to keep it for",
            carried == [] and unread == [],
            f"{carried} {unread}",
        )
        gone_report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "so the tree is removed, which is what makes the arm above an assertion",
            not Path(tree).exists() and len(gone_report.removed) == 1,
            gone_report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        behind = claim.git(tree, "rev-parse", "HEAD").stdout.strip()
        carried, unread = unpushed(tree, "0" * 40)
        suite.ok(
            "a comparison that cannot be made keeps the tree and says so",
            carried == [] and bool(unread),
            f"{carried} {unread}",
        )
        suite.ok(
            "and a reading taken on no commit at all is unestablished rather than clean",
            unpushed(tree, None) == ([], ["which commit the landed reading was taken on"]),
            str(unpushed(tree, None)),
        )
        suite.ok("the fixture's head was readable, so the arm above is the one asserted",
                 bool(behind))

    print("\nthe ref the host deleted on merge:")

    # ⛔ The second firing defect: under § 2's `delete_branch: host` the ref is gone by the time
    # any sweep runs, and a reading that answered *nothing could be established* made this carrier
    # a no-op on exactly the projects whose refs are tidied up for them.
    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        claim.git(work, "push", "--quiet", "origin", "--delete", branch)
        held = claim.status(work, branch, "origin")
        suite.ok(
            "a ref the host deleted still answers *landed*, read from the branch on this machine",
            held.taken is False and bool(held.liveness and held.liveness.landed),
            held.report(),
        )
        suite.ok(
            "and the claim is still free, which is what every other caller keys on",
            not claim.claim_free(work, branch)[0] is False,
        )
        report = sweep(work, [], "host", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ so the sweep prunes under `host` rather than doing nothing forever",
            not Path(tree).exists() and len(report.removed) == 1,
            report.report(),
        )

    print("\nthe oracle's own failure directions:")

    with tempfile.TemporaryDirectory() as tmp:
        keeping, unknown = precious(tmp, [])
        suite.ok(
            "⛔ a tree whose contents could not be read is unestablished, never empty",
            keeping == [] and len(unknown) == 1,
            f"{keeping} {unknown}",
        )
        work, _branch, tree = _landed_world(tmp)
        report = sweep(
            work,
            [],
            "never",
            tree_dir=_trees(tmp),
            read=lambda _b: _landed_status(tree),
            occupants=lambda _p: [],
            remove=lambda _b, _t: ("", None),
        )
        suite.ok(
            "and a removal that reported success while the tree is still there is not a removal",
            any("still there" in v.reason for v in report.kept) and not report.removed,
            report.report(),
        )
        suite.ok(
            "which reaches the person, a destructive act misreported being worse than a refusal",
            "still there" in report.message(),
            report.message(),
        )

    suite.ok(
        "an entry naming nothing exempts nothing, so the tree is kept",
        prune_covered_declines(),
    )
    suite.ok(
        "⛔ an entry anchored at the root matches there and nowhere else",
        covered("build/out", ["/build"]) == "/build"
        and covered("a/build/out", ["/build"]) is None
        and covered("a/build/out", ["build"]) == "build",
    )

    with tempfile.TemporaryDirectory() as tmp:
        shut = Path(tmp) / "shut"
        shut.mkdir()
        (shut / "f").write_text("x")
        os.chmod(shut, 0o000)
        try:
            readable = os.access(shut, os.R_OK)
            if readable:
                suite.ok(
                    "a directory this run cannot be stopped from reading, so the arm is unheld",
                    True,
                    "running with rights that ignore the mode",
                )
            else:
                suite.ok(
                    "⛔ an unreadable directory is not an empty one, so it is not all symlinks",
                    only_links(shut) is False,
                )
        finally:
            os.chmod(shut, 0o755)

    print("\nthe parse, where a path is not a plain word:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / ".gitignore").write_text("*.keep\n")
        claim.git(tree, "add", ".gitignore")
        claim.git(tree, "commit", "--quiet", "-m", "ignore the keeps")
        # A path carrying the sequence the rename parse used to split on, and one outside ASCII
        # that git would quote without `-z`.
        (Path(tree) / "secret -> cache.keep").write_text("a credential\n")
        (Path(tree) / "café.keep").write_text("a credential\n")
        keeping, unknown = precious(tree, ["cache"])
        suite.ok(
            "⛔ an ignored path whose own name contains the rename separator is read whole",
            any("secret -> cache.keep" in p for p in keeping),
            f"{keeping} {unknown}",
        )
        suite.ok(
            "⛔ and a path outside ASCII arrives unquoted, so an entry naming it can match it",
            any("café" in p for p in keeping),
            f"{keeping} {unknown}",
        )
        suite.ok(
            "while the entry that names neither exempts neither",
            len(keeping) == 2,
            str(keeping),
        )
        exempt = precious(tree, ["*.keep"])
        suite.ok(
            "and an entry that does name them exempts both",
            exempt == ([], []),
            str(exempt),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        spaced = str(Path(_trees(tmp)) / "8 a tree with spaces")
        claim.take(work, "feature/8-spaces", spaced)
        found_paths = {os.path.realpath(t.path) for t in registered(work, _trees(tmp))}
        suite.ok(
            "a tree whose path carries spaces is one entry, not several",
            os.path.realpath(spaced) in found_paths,
            str(sorted(found_paths)),
        )
        shutil.rmtree(spaced)
        stale = [t for t in registered(work, _trees(tmp)) if t.prunable]
        suite.ok(
            "a registration whose directory is gone is read as prunable",
            len(stale) == 1,
            str([(t.path, t.prunable) for t in registered(work, _trees(tmp))]),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ and the sweep clears the registration rather than saying the same sentence at "
            "every session open",
            not any(t.prunable for t in registered(work, _trees(tmp)))
            and not any(v.attention for v in report.kept),
            report.report(),
        )

    print("\none tree's failure is not the sweep's:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        second_tree = str(Path(_trees(tmp)) / "9-second")
        claim.take(work, "feature/9-second", second_tree)
        reads_asked = []

        def flaky(named: str) -> claim.Status:
            reads_asked.append(named)
            if named == "feature/9-second":
                raise claim.ClaimError("could not read `origin`: the network is gone")
            return _landed_status(tree)

        report = sweep(work, [], "never", tree_dir=_trees(tmp), read=flaky, occupants=lambda _p: [])
        suite.ok(
            "⛔ a reading that raises for one tree leaves the other tree's verdict standing",
            len(report.verdicts) == 2 and len(reads_asked) == 2,
            report.report(),
        )
        suite.ok(
            "and the removal that did happen is still reported, not discarded with the exception",
            not Path(tree).exists() and len(report.removed) == 1,
            report.report(),
        )
        suite.ok(
            "while the tree that raised is kept, named, and carries what could not be read",
            any("ClaimError" in v.reason and v.unestablished for v in report.kept),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        broken = sweep(str(Path(tmp) / "not-a-repository"), [], "never", tree_dir=_trees(tmp))
        suite.ok(
            "and a repository whose trees could not be listed at all says that and nothing else",
            not broken.verdicts and len(broken.unestablished) == 1,
            broken.report(),
        )

    print("\nthe session's own directory, and not this process's:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        suite.ok(
            "⛔ the stop reads the directory it is handed, which is the session's",
            claim.standing_in(tree, here=tree) is True
            and claim.standing_in(tree, here=str(Path(tmp))) is False,
        )
        remover = _never_removes()
        held_back = sweep(
            work,
            [],
            "never",
            tree_dir=_trees(tmp),
            here=tree,
            remove=remover,
            occupants=lambda _p: [],
        )
        suite.ok(
            "so a session standing in its own tree holds it, whatever this process's cwd is",
            not remover.seen and Path(tree).exists(),
            held_back.report(),
        )
        elsewhere = sweep(
            work, [], "never", tree_dir=_trees(tmp), here=str(Path(tmp)), occupants=lambda _p: []
        )
        suite.ok(
            "⛔ and a session standing elsewhere removes the same tree",
            not Path(tree).exists() and len(elsewhere.removed) == 1,
            elsewhere.report(),
        )

    print("\nwhat the event hands the sweep, and what it emits:")

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "configured"
        (where / ".claude").mkdir(parents=True)
        shutil.copy(shipped / "github-issues.yaml", where / ".claude" / "mjolnir.yaml")
        # A repository, because the arm below runs the real sweep and a directory that is not one
        # answers *which trees this repository has* rather than answering about trees.
        claim.git(".", "init", "--quiet", str(where), check=False)
        handed = _Handed()
        record = handed

        answer({"cwd": str(where)}, run=record)
        suite.ok(
            "⛔ the configured regenerable list reaches the sweep, rather than a default",
            handed.args[1] == [],
            str(handed.args),
        )
        suite.ok(
            "⛔ and so does `delete_branch`, which decides whether a published ref is deleted",
            handed.args[2] == "host",
            str(handed.args),
        )
        # ⛔ **Against what the reader answers and never against a literal.** The fixture copies a
        # shipped example, so a literal here is a second copy of that example's value -- which
        # went stale the first time the shipped placement moved, reddening this check on a change
        # that had not touched the plumbing it holds. ⚠️ Not tautological: what is captured is
        # what the carrier *handed over*, and a default or a path joined here would differ from
        # the stated value however that value is spelled.
        reader = shared_reader()
        assert reader is not None, "the configuration reader beside this script is not reachable"
        stated_dir = reader.load(str(where), check_paths=False).get("branch_model.tree_dir")
        suite.ok(
            "⛔ and the tree directory as the project states it, for the sweep to anchor on the "
            "main checkout rather than on whichever tree this session is standing in",
            handed.kwargs["tree_dir"] == stated_dir and bool(stated_dir),
            f"{handed.kwargs} vs {stated_dir}",
        )
        suite.ok(
            "a project that states neither command hands the sweep none",
            handed.kwargs["teardown"] is None
            and handed.kwargs["resource_up"] is None
            and handed.kwargs["resources_running"] is None
            and handed.kwargs["resource_stop"] is None,
            str(handed.kwargs),
        )
        configured = where / ".claude" / "mjolnir.yaml"
        as_shipped = configured.read_text()
        configured.write_text(
            as_shipped.replace("branch_model:\n", "branch_model:\n  teardown: a-command\n"
                               "  resource_up: a-check\n  resources_running: a-listing\n"
                               "  resource_stop: a-stop\n", 1)
        )
        answer({"cwd": str(where)}, run=record)
        suite.ok(
            "⛔ and a stated one reaches it",
            handed.kwargs["teardown"] == "a-command"
            and handed.kwargs["resource_up"] == "a-check",
            str(handed.kwargs),
        )
        suite.ok(
            "⛔ and so do a stated resource listing and its stop",
            handed.kwargs["resources_running"] == "a-listing"
            and handed.kwargs["resource_stop"] == "a-stop",
            str(handed.kwargs),
        )
        configured.write_text(as_shipped)
        answer({"cwd": str(where)}, run=record)
        suite.ok(
            "⛔ and the session's own directory, which is the one stop that protects a live tree",
            handed.kwargs["here"] == str(where),
            str(handed.kwargs),
        )
        suite.ok(
            "⛔ a project that states nothing new has the opening event remove, as it does today",
            handed.kwargs["listing"] is False,
            str(handed.kwargs),
        )
        for value, lists in (("list", True), ("remove", False)):
            configured.write_text(
                as_shipped.replace("branch_model:\n", f"branch_model:\n  prune_on_open: {value}\n", 1)
            )
            handed.clear()
            answer({"cwd": str(where)}, run=record)
            suite.ok(
                f"⛔ `prune_on_open: {value}` has the opening event "
                f"{'list rather than remove' if lists else 'remove'}",
                handed.kwargs.get("listing") is lists,
                str(handed.kwargs),
            )
        configured.write_text(
            as_shipped.replace("branch_model:\n", "branch_model:\n  prune_on_open: lists\n", 1)
        )
        refused = reader.why_refused(str(where))
        suite.ok(
            "⛔ and any other value is refused with the key named, never read as either",
            bool(refused) and "prune_on_open" in refused,
            str(refused),
        )
        in_place = (
            as_shipped.replace("  kind: worktree\n  work_in_shared_checkout: never\n",
                               "  kind: in_place\n  work_in_shared_checkout: null\n", 1)
            .replace('  tree_dir: ".claude/worktrees/items"\n', "  tree_dir: null\n", 1)
            .replace("  regenerable: []\n", "", 1)
        )
        readings: list[str] = []
        for value in ("remove", "list"):
            configured.write_text(
                in_place.replace("branch_model:\n", f"branch_model:\n  prune_on_open: {value}\n", 1)
            )
            readings.append(reader.why_refused(str(where)))
        suite.ok(
            "⛔ and `list` is refused where no tree is ever cut, while `remove` is read clean",
            not readings[0] and "prune_on_open" in str(readings[1]),
            str(readings),
        )
        configured.write_text(as_shipped)
        out = io.StringIO()
        event: dict[str, str] = {"hook_event_name": CARRIER_EVENT, "cwd": str(where)}
        code = hook(io.StringIO(json.dumps(event)), out=out)
        suite.ok(
            "a payload in a project that states no tree to prune emits nothing and interrupts "
            "nothing",
            code == 0 and out.getvalue() == "",
            out.getvalue(),
        )

    said_report = Report(
        verdicts=[
            Verdict(
                "/a/tree",
                "feature/9-x",
                False,
                "its branch has landed and it holds files no rebuild writes again",
                paths=["a.env"],
                unestablished=["what the host records"],
                attention=True,
            )
        ]
    )
    suite.ok(
        "⛔ the paths a reader may want to rescue are in the message, not the full report alone",
        "a.env" in said_report.message(),
        said_report.message(),
    )
    suite.ok(
        "⛔ and so is what could not be established, § 11 having no quiet form",
        "what the host records" in said_report.message(),
        said_report.message(),
    )
    quiet_arms = Report(
        verdicts=[
            Verdict("/t1", "b1", False, "another session is working at or below it: x (1)"),
            Verdict("/t2", None, False, "it is not under this project's tree directory"),
        ]
    )
    suite.ok(
        "while the arms the surface's own table keeps out of the event stay out of it",
        quiet_arms.message() == "" and len(quiet_arms.lines()) == 2,
        quiet_arms.message() or str(quiet_arms.lines()),
    )

    print("\nthe event after a merge the session made itself:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        other_branch, other_tree = "feature/2-other", str(Path(_trees(tmp)) / "2-other")
        claim.take(work, other_branch, other_tree)
        for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
            claim.git(other_tree, "config", key, value)
        (Path(other_tree) / "other.txt").write_text("more work\n")
        claim.git(other_tree, "add", "other.txt")
        claim.git(other_tree, "commit", "--quiet", "-m", "more work")
        claim.git(other_tree, "push", "--quiet", "--force", "origin",
                  f"HEAD:{claim.REFS_PREFIX}{other_branch}")
        (Path(work) / "other.txt").write_text("more work\n")
        claim.git(work, "add", "other.txt")
        claim.git(work, "commit", "--quiet", "-m", "more work, squashed")
        claim.git(work, "push", "--quiet", "origin", "main")
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       only=other_branch)
        suite.ok(
            "⛔ a sweep narrowed to one branch removes that branch's landed tree",
            not Path(other_tree).exists() and len(report.removed) == 1,
            report.report(),
        )
        suite.ok(
            "⛔ and passes over another landed tree without a verdict, leaving it standing",
            Path(tree).exists() and len(report.verdicts) == 1,
            report.report(),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       only=branch, here=tree)
        suite.ok(
            "⛔ the tree the session stands in is kept, and what is told names it and why",
            Path(tree).exists() and not report.removed
            and tree in report.told() and "standing in it" in report.told(),
            report.told(),
        )

    quiet_kept = Report(verdicts=[
        Verdict("/t1", "b1", False, "another session is working at or below it: x (1)"),
    ])
    suite.ok(
        "⛔ what the merge event tells carries a kept tree the opening event keeps quiet",
        quiet_kept.message() == "" and "/t1" in quiet_kept.told(),
        quiet_kept.told(),
    )

    def _host(state: str, branch: str = "feature/9-x", code: int = 0) -> _Host:
        return _Host(state, branch, code)

    merged = _host("MERGED")
    suite.ok(
        "a change the host reports merged is confirmed, with its branch",
        confirmed_merge("o/r", "9", ".", run=merged) == ("feature/9-x", "")
        and merged.asked[0][:3] == ["pr", "view", "9"],
        str(merged.asked),
    )
    suite.ok(
        "⛔ a change the host reports open is not, whatever the call exited with",
        confirmed_merge("o/r", "9", ".", run=_host("OPEN"))[0] is None
        and "OPEN" in confirmed_merge("o/r", "9", ".", run=_host("OPEN"))[1],
    )
    suite.ok(
        "⛔ an unreadable record is not a merge either",
        confirmed_merge("o/r", "9", ".", run=_host("MERGED", code=1))[0] is None,
    )
    suite.ok(
        "⛔ nor is a merge that names no branch",
        confirmed_merge("o/r", "9", ".", run=_host("MERGED", branch=""))[0] is None,
    )
    bare_merge = _host("MERGED")
    confirmed_merge(None, None, ".", run=bare_merge)
    suite.ok(
        "a merge naming no change asks about the change on the session's own branch",
        bare_merge.asked[0] == ["pr", "view", "--json", "state,headRefName,baseRefName"],
        str(bare_merge.asked),
    )
    based = _host("MERGED")
    based.base = "main"
    suite.ok(
        "a merged change is read with the base it landed on",
        merged_change("o/r", "9", ".", run=based) == ("feature/9-x", "main", ""),
        str(merged_change("o/r", "9", ".", run=based)),
    )
    for host_state in ("OPEN", "CLOSED"):
        suite.ok(
            f"⛔ a change the host reports {host_state} releases nothing",
            merged_change("o/r", "9", ".", run=_host(host_state))[0] is None,
        )

    _person_on_host(suite, shipped)
    _shared_after_every_merge(suite, shipped)

    class _View:
        def __init__(self, root: str, on: bool) -> None:
            self.code_root, self.on = root, on

        def get(self, path: str, default: Value = None) -> Value:
            return {"branch_model.prune_on_merge": self.on}.get(path, default)

    class _Project:
        def __init__(self, *views: RootView) -> None:
            self.views = {f"r{i}": v for i, v in enumerate(views)}
            # Never read: a project carrying several roots is answered from the one it is in.
            self.code_root = ""

        def get(self, path: str, default: Value = None) -> Value:
            raise RuntimeError(f"{path} is stated per code root here")

    web, api = _View("/c/web", True), _View("/c/api", False)
    checkouts = {"/c/web": "/c/web", "/c/web-tree": "/c/web", "/c/api": "/c/api"}

    def _main(where: str) -> str:
        return checkouts[where]

    suite.ok(
        "⛔ where the project carries several roots, the call's own root answers, read per root",
        root_view(_Project(web, api), "/c/web-tree", main=_main) == (web, "")
        and root_view(_Project(web, api), "/c/api", main=_main) == (api, ""),
    )
    suite.ok(
        "⛔ and a call in no root this project states is said, not answered from the first root",
        root_view(_Project(web, api), "/elsewhere", main=_main)[0] is None,
    )
    suite.ok(
        "a project whose code is one root is its own answer, with nothing read about checkouts",
        root_view(web, "/anywhere", main=_raises) == (web, ""),
    )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "configured"
        (where / ".claude").mkdir(parents=True)
        stated = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
        (where / ".claude" / "mjolnir.yaml").write_text(stated, encoding="utf-8")
        record_run = _Handed(
            Report(verdicts=[Verdict("/a/tree", "feature/9-x", True, "its branch landed")])
        )
        merge_runs = record_run.calls
        confirmed: list[tuple[str | None, str | None, str]] = []

        def confirm_merged(
            slug: str | None, number: str | None, cwd: str
        ) -> tuple[str | None, str]:
            confirmed.append((slug, number, cwd))
            return "feature/9-x", ""

        def merge_call(command: str) -> Block:
            return {"tool_name": "Bash", "cwd": str(where), "tool_input": {"command": command}}

        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_run,
                             confirm=confirm_merged)
        suite.ok(
            "⛔ a project that states nothing new is answered with silence, as it is today",
            said == {} and not merge_runs and not confirmed,
            str(said),
        )
        (where / ".claude" / "mjolnir.yaml").write_text(
            stated.replace("  kind: worktree\n", "  kind: worktree\n  prune_on_merge: true\n", 1),
            encoding="utf-8",
        )
        said = merged_answer(merge_call("gh pr view 9"), run=record_run, confirm=confirm_merged)
        suite.ok(
            "⛔ a call that is not a merge asks the host nothing and says nothing",
            said == {} and not merge_runs and not confirmed,
            str(said),
        )
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_run,
                             confirm=_confirm_open)
        suite.ok(
            "⛔ a merge the host has not confirmed examines no tree, and says so",
            not merge_runs and "no tree was examined" in str(said.get("systemMessage", ""))
            and "OPEN" in str(said.get("systemMessage", "")),
            str(said),
        )
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_run,
                             confirm=confirm_merged)
        suite.ok(
            "⛔ a confirmed merge sweeps the one branch it landed, from the session's directory",
            len(merge_runs) == 1 and merge_runs[0].get("only") == "feature/9-x"
            and merge_runs[0].get("here") == str(where)
            and bool(confirmed) and confirmed[0][1] == "9",
            str(merge_runs),
        )
        suite.ok(
            "and what it removed reaches the person, not the session's context",
            "/a/tree" in str(said.get("systemMessage", ""))
            and "additionalContext" not in json.dumps(said),
            str(said),
        )
        suite.ok(
            "⛔ and the sweep's budget leaves room for the confirmation under one timeout",
            merge_runs[0].get("budget") == BUDGET_SECONDS - CONFIRM_TIMEOUT_SECONDS,
            str(merge_runs[0].get("budget")),
        )
        failed = merged_answer(merge_call("gh pr merge 9"), run=_raises, confirm=confirm_merged)
        suite.ok(
            "a sweep that could not run says it removed nothing, and interrupts nothing",
            "did not run" in str(failed.get("systemMessage", ""))
            and "hookSpecificOutput" not in json.dumps(failed),
            str(failed),
        )
        refused = reader.why_refused(str(where)) if reader else "no reader"
        suite.ok("the key is read clean when it is a boolean", not refused, str(refused))
        (where / ".claude" / "mjolnir.yaml").write_text(
            stated.replace("  kind: worktree\n", '  kind: worktree\n  prune_on_merge: "no"\n', 1),
            encoding="utf-8",
        )
        refused = reader.why_refused(str(where)) if reader else ""
        suite.ok(
            "⛔ and refused with the key named when it is a string that would read as true",
            bool(refused) and "prune_on_merge" in refused,
            str(refused),
        )

    print("\nthe resource a merged change's tree holds:")

    import enforce  # noqa: PLC0415 -- the lease store this carrier releases into

    def _plenty() -> float:
        return 60.0

    with tempfile.TemporaryDirectory() as tmp:
        root, branch, tree = _landed_world(tmp)
        trees = _trees(tmp)
        other_held = str(Path(trees) / "2-other")
        claim.take(root, "feature/2-other", other_held)
        state = Path(tmp) / "running"
        state.mkdir()
        # One resource per tree, kept outside every tree so a stop that reached the wrong tree
        # would show: the check prints the tree's own file, and the stop removes it.
        up = f'cat "{state}/$(basename "$MJOLNIR_TREE")" 2>/dev/null; true'
        stop_cmd = f'rm "{state}/$(basename "$MJOLNIR_TREE")"'
        stuck = "true"
        failing = "echo it would not go; exit 4"

        def _start() -> None:
            for name in ("1-landed", "2-other"):
                (state / name).write_text(f"dev app {name}\n", encoding="utf-8")

        store = Path(tmp) / "leases"
        enforce.SHARED_BASE = Path(tmp) / "shared-base"
        enforce.SHARED_BASE.mkdir()
        shared_at, shared_why = enforce.shared_store("a-daemon")
        assert shared_at is not None, shared_why
        entry: Block = {"name": "dev app", "cap": 5, "subject": "tree", "ttl": 600}
        call_entry: Block = {"name": "build slot", "cap": 5, "subject": "call", "ttl": 600}

        def _lease() -> None:
            now = time.time()
            enforce.take(entry, store, os.path.realpath(tree), "s1", "run app", True, 0, now)
            enforce.take(entry, store, os.path.realpath(str(Path(tree) / "sub")), "s2", "app",
                         False, 0, now)
            enforce.take(entry, store, os.path.realpath(other_held), "s3", "run app", True, 0, now)
            # A call place whose key happens to read as the tree's path still names no tree.
            enforce.take(call_entry, store, os.path.realpath(tree), "s1", "build", False, 0, now)

        def _held() -> list[tuple[str, str]]:
            return sorted(
                (str(lease.get("resource")), str(lease.get("key")))
                for _p, lease in enforce.live_leases(store, time.time())
            )

        _start()
        _lease()
        stop_said = stop_held(root, branch, trees, up, stop_cmd, store, _plenty)
        suite.ok(
            "⛔ the merged change's tree has its resource stopped, read back, and the tree kept",
            not (state / "1-landed").exists() and Path(tree).exists()
            and any(line.startswith("stopped dev app 1-landed in ") for line in stop_said),
            "; ".join(stop_said),
        )
        suite.ok(
            "⛔ another tree's instance is never touched",
            (state / "2-other").exists(),
        )
        suite.ok(
            "⛔ every tree place at or below that tree is released, backgrounded or not, and "
            "only those",
            _held() == sorted([
                ("build slot", os.path.realpath(tree)), ("dev app", os.path.realpath(other_held)),
            ]) and any("released 2 place(s)" in line for line in stop_said),
            f"{_held()} / {stop_said}",
        )

        def _share() -> None:
            for held_tree in (tree, other_held):
                enforce.take({**entry, "name": "a-daemon"}, shared_at, os.path.realpath(held_tree),
                             "s1", "run app", True, 0, time.time())

        def _shared_held() -> list[str]:
            return [str(lease.get("key"))
                    for _p, lease in enforce.live_leases(shared_at, time.time())]

        _start()
        _share()
        stop_said = stop_held(root, branch, trees, up, stop_cmd, store, _plenty)
        suite.ok(
            "⛔ a place on a resource several projects share is released with it, and no other "
            "tree's",
            _shared_held() == [os.path.realpath(other_held)]
            and any("released 1 place(s)" in line and "a-daemon" in line for line in stop_said),
            f"{_shared_held()} / {stop_said}",
        )
        for sweeping in (False, True):
            _share()
            stop_said = stop_held(root, branch, trees, "true", stop_cmd, store, _plenty,
                                  sweeping=sweeping)
            suite.ok(
                "⛔ and where nothing was up to stop" + (", ahead of a removal" if sweeping else ""),
                _shared_held() == [os.path.realpath(other_held)] and len(stop_said) == 1
                and "released 1 place(s)" in stop_said[0], f"{_shared_held()} / {stop_said}",
            )
        suite.ok("which a removal of a tree holding none says nothing of",
                 stop_held(root, branch, trees, "true", stop_cmd, store, _plenty,
                           sweeping=True) == [])

        _start()
        _lease()
        stop_said = stop_held(root, branch, trees, up, stuck, store, _plenty)
        suite.ok(
            "⛔ a stop that exits zero and leaves the resource up is reported, and releases "
            "nothing",
            (state / "1-landed").exists()
            and any("still prints it" in line for line in stop_said)
            and any("no place was released" in line for line in stop_said)
            and ("dev app", os.path.realpath(tree)) in _held(),
            "; ".join(stop_said),
        )
        stop_said = stop_held(root, branch, trees, up, failing, store, _plenty)
        suite.ok(
            "⛔ a stop that fails is reported with its exit and what it printed",
            any("exited 4" in line and "it would not go" in line for line in stop_said)
            and ("dev app", os.path.realpath(tree)) in _held(),
            "; ".join(stop_said),
        )
        stop_said = stop_held(root, branch, trees, "exit 3", stop_cmd, store, _plenty)
        suite.ok(
            "⛔ a check that goes unanswered stops nothing, and says so",
            (state / "1-landed").exists() and len(stop_said) == 1 and "unanswered" in stop_said[0],
            "; ".join(stop_said),
        )
        stop_said = stop_held(root, branch, trees, up, stop_cmd, store, lambda: 0.0)
        suite.ok(
            "a stop there is no time left for is not started, and is named",
            (state / "1-landed").exists() and any("not asked" in line for line in stop_said),
            "; ".join(stop_said),
        )
        _start()
        stop_said = stop_held(root, branch, trees, up, stop_cmd, None, _plenty)
        suite.ok(
            "⛔ a store that could not be named is said as unknown, never as no place held",
            any("whether it held a place is unknown" in line for line in stop_said)
            and not any("held no place" in line for line in stop_said),
            "; ".join(stop_said),
        )
        _start()
        suite.ok(
            "a merge whose branch no tree holds stops nothing and says nothing",
            stop_held(root, "feature/9-elsewhere", trees, up, stop_cmd, store, _plenty) == []
            and (state / "1-landed").exists(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "configured"
        (where / ".claude").mkdir(parents=True)
        stated = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
        commands = (
            '  resource_up: "a-check"\n  resources_running: "a-listing"\n'
            '  resource_stop: "a-stop"\n'
        )

        def _state(extra: str) -> None:
            (where / ".claude" / "mjolnir.yaml").write_text(
                stated.replace("  kind: worktree\n", "  kind: worktree\n" + extra, 1),
                encoding="utf-8",
            )

        stops: list[tuple[object, ...]] = []
        record_sweep = _Handed()
        sweeps = record_sweep.calls

        def record_stop(*args: object) -> list[str]:
            stops.append(args)
            return [f"stopped dev app in {args[0]}/tree"]

        _state(commands)
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_sweep,
                             confirm=_confirm_landed, stopper=record_stop)
        suite.ok(
            "⛔ a project stating the commands and not the key stops nothing, as it does today",
            said == {} and not stops and not sweeps,
            str(said),
        )
        _state(commands + "  stop_on_merge: true\n")
        said = merged_answer(merge_call("gh pr merge 9 --squash --auto"), run=record_sweep,
                             confirm=_confirm_open,
                             stopper=record_stop)
        suite.ok(
            "⛔ a merge still open on the host — `--auto` queued it — stops nothing",
            not stops and "OPEN" in str(said.get("systemMessage", "")),
            str(said),
        )
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_sweep,
                             confirm=_confirm_landed, stopper=record_stop)
        suite.ok(
            "⛔ a confirmed merge stops the merged branch's tree's resource, and runs no sweep "
            "where pruning is not stated",
            len(stops) == 1 and stops[0][1] == "feature/9-x"
            and stops[0][3:5] == ("a-check", "a-stop") and not sweeps
            and "stopped dev app" in str(said.get("systemMessage", ""))
            and STOP_ANCHOR in str(said.get("systemMessage", "")),
            str(said),
        )
        stops.clear()
        _state(commands + "  stop_on_merge: true\n  prune_on_merge: true\n")
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_sweep,
                             confirm=_confirm_landed, stopper=record_stop)
        suite.ok(
            "where both are stated the stop runs first and the sweep is given what is left",
            len(stops) == 1 and len(sweeps) == 1
            and 0 < _number(sweeps[0].get("budget", 0))
            <= BUDGET_SECONDS - CONFIRM_TIMEOUT_SECONDS,
            f"{stops} / {sweeps}",
        )
        refused = reader.why_refused(str(where)) if reader else "no reader"
        suite.ok("the key is read clean beside both commands", not refused, str(refused))
        for label, extra, wanted in (
            ("a string that would read as true", commands + '  stop_on_merge: "no"\n',
             "true` or `false"),
            ("no stop command", '  resource_up: "a-check"\n  stop_on_merge: true\n',
             "resource_stop"),
            ("no resource check",
             '  resources_running: "a-listing"\n  resource_stop: "a-stop"\n'
             "  stop_on_merge: true\n",
             "resource_up"),
        ):
            _state(extra)
            refused = reader.why_refused(str(where)) if reader else ""
            suite.ok(
                f"⛔ and refused with the key named beside {label}",
                bool(refused) and "stop_on_merge" in refused and wanted in refused,
                str(refused),
            )

    print("\nwhat the tree directory holds that is not a tree:")

    # The measured shape: a build daemon recreating empty cache directories at a lo_removed tree's
    # path, beside an entry holding a file, an entry of symlinks only, a symlink to a live tree,
    # and the live tree itself. ⛔ Each must-remove plant has a must-keep one beside it.
    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        lo_trees = Path(_trees(tmp))
        lo_shell = lo_trees / "2-released"
        (lo_shell / ".gradle").mkdir(parents=True)
        (lo_shell / "build-logic" / ".gradle").mkdir(parents=True)
        lo_holder = lo_trees / "3-holds"
        (lo_holder / "deep").mkdir(parents=True)
        (lo_holder / "deep" / "notes.txt").write_text("the only copy\n")
        lo_links = lo_trees / "4-links"
        lo_links.mkdir()
        (lo_links / "to-elsewhere").symlink_to(tmp)
        (lo_trees / "5-alias").symlink_to(tree)
        lo_stray = lo_trees / "stray.txt"
        lo_stray.write_text("a file beside the lo_trees\n")
        lo_unlanded: Read = lambda _b: _landed_status(tree, landed=False)  # noqa: E731

        lo_listed = sweep(work, [], "never", tree_dir=str(lo_trees), read=lo_unlanded,
                       occupants=lambda _p: [], listing=True)
        suite.ok(
            "a list-only sweep shows each empty entry as one it would remove, and removes none",
            {Path(lo.path).name for lo in lo_listed.leftovers if lo.listed}
            == {"2-released", "4-links"}
            and lo_shell.exists() and lo_links.exists(),
            lo_listed.report(),
        )
        suite.ok(
            "and the list reaches the person on the opening event",
            "would remove" in lo_listed.message() and "2-released" in lo_listed.message(),
            lo_listed.message(),
        )

        lo_report = sweep(work, [], "never", tree_dir=str(lo_trees), read=lo_unlanded,
                       occupants=lambda _p: [])
        lo_removed = {Path(lo.path).name for lo in lo_report.leftovers if lo.removed}
        suite.ok(
            "⛔ an entry that is no tree and holds no file however deep is lo_removed, and named",
            not lo_shell.exists() and "2-released" in lo_removed
            and any("2-released" in line for line in lo_report.lines()),
            lo_report.report(),
        )
        suite.ok(
            "and so is one holding only symlinks, the link lo_removed and not what it points at",
            not lo_links.exists() and "4-links" in lo_removed and Path(tmp).exists(),
            lo_report.report(),
        )
        suite.ok(
            "⛔ an entry holding a file is kept, and named with what it holds",
            (lo_holder / "deep" / "notes.txt").exists()
            and any(Path(lo.path).name == "3-holds" and not lo.removed
                    and lo.holds == ["deep/notes.txt"] for lo in lo_report.leftovers),
            lo_report.report(),
        )
        suite.ok(
            "and a file standing directly in the directory is kept the same way",
            lo_stray.exists() and any(Path(lo.path).name == "stray.txt" and lo.holds == ["stray.txt"]
                                   for lo in lo_report.leftovers),
            lo_report.report(),
        )
        suite.ok(
            "and a kept one reaches the person, as a path they may want to rescue",
            "3-holds" in lo_report.message() and "notes.txt" in lo_report.message(),
            lo_report.message(),
        )
        suite.ok(
            "⛔ a registered tree is untouched by this pass, and a symlink resolving to it too",
            Path(tree).exists() and (lo_trees / "5-alias").is_symlink()
            and not any(Path(lo.path).name in ("1-landed", "5-alias")
                        for lo in lo_report.leftovers),
            lo_report.report(),
        )

        # The daemon again, after the landed tree is lo_released by the ordinary arm.
        lo_released = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [])
        (Path(tree) / ".gradle").mkdir(parents=True)
        lo_swept = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [])
        suite.ok(
            "a tree's lo_shell recreated after the tree was lo_removed is lo_removed by the next sweep",
            bool(lo_released.removed) and not Path(tree).exists()
            and any(Path(lo.path).name == "1-landed" and lo.removed for lo in lo_swept.leftovers),
            lo_swept.report(),
        )
        lo_merged = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [],
                       only="feature/none")
        suite.ok(
            "and the carrier after a merge, which answers for one tree, does not run this pass",
            not lo_merged.leftovers and lo_stray.exists(),
            lo_merged.report(),
        )

    # A directory that becomes a tree between the first reading and the removal is kept.
    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        lo_trees = Path(_trees(tmp))
        lo_racing = lo_trees / "6-racing"
        lo_racing.mkdir()
        lo_readings: list[int] = []

        def lo_late(root: str | Path, tree_dir: str | Path) -> tuple[set[str], str | None]:
            lo_readings.append(1)
            found, why = _registered_at(root, tree_dir)
            if len(lo_readings) > 1:
                found = found | {os.path.realpath(lo_racing)}
            return found, why

        lo_raced = Report()
        _leftovers(lo_raced, work, str(lo_trees), registrations=lo_late)
        suite.ok(
            "⛔ an entry registered as a tree since the first reading is kept, not removed",
            lo_racing.exists() and any("became a registered tree" in lo.line()
                                    for lo in lo_raced.leftovers),
            "; ".join(lo.line() for lo in lo_raced.leftovers),
        )

    # Unread is not empty, and lo_absent is not lo_unread.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        lo_trees = Path(tmp) / "locked"
        (lo_trees / "inside").mkdir(parents=True)
        lo_trees.chmod(0)
        try:
            lo_unread = Report()
            _leftovers(lo_unread, work, str(lo_trees))
        finally:
            lo_trees.chmod(0o755)
        suite.ok(
            "⛔ a tree directory that cannot be read is reported lo_unread, never as empty",
            not lo_unread.leftovers and any("could not be read" in item
                                         for item in lo_unread.unestablished)
            and (lo_trees / "inside").exists(),
            "; ".join(lo_unread.unestablished),
        )
        lo_absent = Report()
        _leftovers(lo_absent, work, str(Path(tmp) / "never-made"))
        suite.ok(
            "and one that does not exist holds nothing, and says nothing",
            not lo_absent.leftovers and not lo_absent.unestablished,
            "; ".join(lo_absent.unestablished),
        )

    # A file written in after the entry was read stops the removal instead of going with it.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        lo_trees = Path(_trees(tmp))
        (lo_trees / "7-written" / "deep").mkdir(parents=True)
        lo_writes: list[int] = []

        def lo_writer(root: str | Path, tree_dir: str | Path) -> tuple[set[str], str | None]:
            lo_writes.append(1)
            if len(lo_writes) == 2:
                (lo_trees / "7-written" / "deep" / ".git").write_text("gitdir: elsewhere\n")
            return _registered_at(root, tree_dir)

        lo_written = Report()
        _leftovers(lo_written, work, str(lo_trees), registrations=lo_writer)
        suite.ok(
            "⛔ a file written into an entry after it was read is not removed with it",
            (lo_trees / "7-written" / "deep" / ".git").exists()
            and any("removal stopped" in lo.line() for lo in lo_written.leftovers),
            "; ".join(lo.line() for lo in lo_written.leftovers),
        )

    # A registration whose directory went outside git, then came back as a shell.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        lo_trees = Path(_trees(tmp))
        lo_gone = lo_trees / "8-gone"
        claim.git(work, "worktree", "add", "--quiet", "-b", "feature/8-gone", str(lo_gone))
        shutil.rmtree(lo_gone)
        (lo_gone / "cache").mkdir(parents=True)
        lo_listed = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [],
                          listing=True)
        lo_report = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [])
        suite.ok(
            "⛔ a shell at a registration git reports gone is listed by the list, then removed",
            any(Path(lo.path).name == "8-gone" and lo.listed for lo in lo_listed.leftovers)
            and any(Path(lo.path).name == "8-gone" and lo.removed for lo in lo_report.leftovers),
            lo_listed.report() + " | " + lo_report.report(),
        )

    # Identity and not spelling, where the filesystem ignores case.
    with tempfile.TemporaryDirectory() as tmp:
        lo_trees = Path(_trees(tmp))
        (lo_trees / "a").mkdir()
        lo_spelt = str(Path(tmp) / "TREES" / "a")
        lo_ignores = os.path.exists(lo_spelt)
        suite.ok(
            "a tree recorded in another case is still the tree, where the filesystem ignores case",
            not lo_ignores or _under(os.path.realpath(lo_trees / "a"), {lo_spelt}),
            f"case ignored: {lo_ignores}",
        )

    lo_said = Report(leftovers=[Leftover("/x/2-released", removed=True)]).message()
    suite.ok(
        "the opening event cites the rule a leftover acts under, apart from the landed trees",
        LEFTOVER_ANCHOR in lo_said and "Landed trees" not in lo_said,
        lo_said,
    )

    print("\nthe carrier and the surface:")

    surface = _surface_text()
    suite.ok(
        "the surface still states the subsection this carrier performs",
        not check_the_surface_still_states_this(surface),
        "; ".join(check_the_surface_still_states_this(surface)),
    )
    suite.ok(
        "⛔ and it reddens when the heading it cites is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("### Pruning a tree whose branch has landed", "### Something else")
        )),
    )
    suite.ok(
        "⛔ and when the heading of the pass over what the tree directory holds is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("### A directory under `tree_dir` that is no longer a tree",
                            "### Something else")
        )),
    )
    suite.ok(
        "⛔ and when the heading of the resource pass is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("### A resource whose tree is gone", "### Something else")
        )),
    )
    suite.ok(
        "⛔ and when the heading of a merge a person makes on the host is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("#### A merge a person makes on the host", "#### Something else")
        )),
    )
    suite.ok(
        "⛔ and when the heading of the shared checkout after a merge is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("#### The shared checkout after a merge", "#### Something else")
        )),
    )
    carrier = CARRIER.read_text(encoding="utf-8")
    suite.ok(
        "the carrier still registers this script on the event that opens a session",
        not check_the_carrier_still_calls_this(carrier),
        "; ".join(check_the_carrier_still_calls_this(carrier)),
    )
    suite.ok(
        "⛔ and it reddens when the registration is gone",
        bool(check_the_carrier_still_calls_this(
            carrier.replace(Path(__file__).name, "something-else.py")
        )),
    )
    suite.ok(
        "⛔ and it reddens when the merge event's registration is gone",
        bool(check_the_carrier_still_calls_this(carrier.replace('"merged"', '"something"'))),
    )
    suite.ok(
        "⛔ and it reddens when the timeout stops covering this module's own budget",
        bool(check_the_carrier_still_calls_this(carrier.replace('"timeout": 60', '"timeout": 10'))),
    )

    _activity_once(suite)

    print()
    if suite.failures:
        print(f"{suite.failures} check(s) failed.")
        return 1
    print("every check passed, each having been shown it can fail.")
    return 0


def _raises(*_args: object, **_kwargs: object) -> NoReturn:
    raise RuntimeError("a sweep that could not run")


def prune_precious_is_empty(tree: str) -> bool:
    """Whether the file oracle finds nothing — the half that cannot see a commit."""
    return precious(tree, []) == ([], [])


def prune_covered_declines() -> bool:
    """An entry this language cannot compare declines, which keeps the tree.

    ⚠️ Asserted through `covered` rather than against `PurePosixPath` directly: what matters is
    that the decline reaches the caller as *not covered*, and a test of the exception alone would
    pass with the `except` arm returning the pattern.
    """
    return covered("a/b", [""]) is None and covered("a/b", ["b"]) == "b"


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    self_test: bool
    arm: str | None
    skills_root: str
    listing: bool
    step: str
    change: str


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--self-test", action="store_true", help="plant a violation per rule, then hold the rule"
    )
    sub = parser.add_subparsers(dest="arm")
    sub.add_parser("hook", help=f"answer a {CARRIER_EVENT} payload on stdin")
    sub.add_parser(MERGE_ARM, help=f"answer a {MERGE_EVENT} payload on stdin")
    sweeping = sub.add_parser("sweep", help="sweep this project's trees and report")
    sweeping.add_argument(
        "--skills-root", default=".", help="the root the configuration is resolved relative to"
    )
    sweeping.add_argument(
        "--list",
        action="store_true",
        dest="listing",
        help="say what a sweep would remove, and remove no tree, branch or ref",
    )
    on_host = sub.add_parser(
        HOST_MERGED_ARM,
        help="after the host reports a change merged, under every merge mode: `stop` before the "
             "tree is released, for a merge a person made there; `forward` after it, which "
             "fast-forwards the shared checkout",
    )
    on_host.add_argument("step", choices=HOST_MERGED_STEPS)
    on_host.add_argument("--change", required=True, help="the change, as <owner>/<repo>#<number>")
    on_host.add_argument(
        "--skills-root", default=".", help="the root the configuration is resolved relative to"
    )

    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.arm == HOST_MERGED_ARM:
        code, said = host_merged(args.step, args.change, args.skills_root)
        print(said)
        return code
    if args.arm == "hook":
        return hook(sys.stdin)
    if args.arm == MERGE_ARM:
        return hook(sys.stdin, answering=merged_answer)
    if args.arm == "sweep":
        reader = shared_reader()
        if reader is None:
            print("⛔ the configuration reader is not reachable, so no tree was examined.")
            return 1
        # ⛔ The same question the hook arm asks, through the same call, so the two arms answer
        # with one reason for one configuration: this arm already carried the cause and that one
        # did not, which is the disagreement #257 was filed on. ⚠️ And the three answers below
        # come off one reading — stated-and-broken, stated-and-resolved, and stated-at-all —
        # rather than off a `configured` question asked before it.
        try:
            loaded, stop = reader.read_or_why(args.skills_root)
        except Exception as error:  # noqa: BLE001 -- a verdict rather than a traceback
            print(f"⛔ the configuration reader stopped, so no tree was examined: {error}")
            return 1
        if stop:
            print(
                "⛔ this project's configuration did not resolve, so no tree was examined. "
                f"{reader.REFUSAL_PREFACE} {stop}"
            )
            return 1
        if loaded is None:
            print(
                "this project states no configuration, so there is nothing to sweep and no tree "
                "this procedure knows about."
            )
            return 0
        if loaded.get("branch_model.kind") != "worktree":
            print("`branch_model.kind` is `in_place` here, so no tree is ever cut or pruned.")
            return 0
        stated = _stated(loaded.get("branch_model.tree_dir"))
        on_landed, forward, confirm = host_merge_carriers(loaded, loaded.code_root,
                                                          loaded.skills_root)
        try:
            report = sweep(
                loaded.code_root,
                _texts(loaded.get("branch_model.regenerable")),
                str(loaded.get("host.landing.delete_branch") or ""),
                tree_dir=stated,
                teardown=_stated(loaded.get("branch_model.teardown")),
                resource_up=_stated(loaded.get("branch_model.resource_up")),
                left_behind=claim.stack_left(loaded.get),
                give_back=claim.place_giver(loaded.skills_root),
                resources_running=_stated(loaded.get("branch_model.resources_running")),
                resource_stop=_stated(loaded.get("branch_model.resource_stop")),
                listing=args.listing,
                on_landed=on_landed,
                forward=forward,
                confirm=confirm,
            )
        except claim.ClaimError as error:
            print(f"⛔ the trees of this project could not be listed, so none was examined: {error}")
            return 1
        print(report.report())
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
