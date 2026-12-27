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

⛔ **The destructive half is what `_prune_suite.py` is written against.** A sweep that removes nothing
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
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import IO, TYPE_CHECKING, Callable, Mapping, Optional, Protocol, runtime_checkable

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import claim  # noqa: E402
import throttle  # noqa: E402

if TYPE_CHECKING:
    from _values import Block, Value
    from config import Config

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. ⛔ The class is the hook's own and not
# the role's: a role's carrier declares itself in its own file, and one script can be both.
CARRIER_CLASS = "guard"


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
    deletes them anyway: a tree holding an ignored credential or output nothing can rebuild reports
    clean and loses it. So the oracle is tracked-or-untracked changes **plus** any ignored path that
    `regenerable` does not cover.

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

    withheld = " and ".join(
        (["nothing its tree holds was stopped"] if on_landed is not None else [])
        + (["the shared checkout was left where it is"] if forward is not None else [])
    )

    def in_time(what: str) -> bool:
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
        # Without it a session refused by a newly required key searches this plugin's source to
        # recover a string the hook had been handed and discarded. ⚠️ **And it is the only thing
        # this event says about that state**, which is why the cause belongs in it rather than only
        # in the CLI arm: this answer is a line to the person by the docstring's own channel rule,
        # so nothing else carries the key to whoever opened the session.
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
        from _values import as_value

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
    from _values import as_block, as_value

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
    import _leases as leases  # noqa: PLC0415 -- the lease store's one implementation
    return leases.release_tree_places(store, tree, time.time() if now is None else now)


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
        import _leases as leases  # noqa: PLC0415 -- the lease store's one implementation
        return leases.store_for(skills_root)
    except Exception:  # noqa: BLE001 -- an unnamed store releases nothing
        return None


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    arm: str | None
    skills_root: str
    listing: bool
    step: str
    change: str


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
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
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
