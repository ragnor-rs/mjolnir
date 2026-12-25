#!/usr/bin/env python3
"""The restoring role's readings, and the evidence each one is read out of.

The counterpart of the bookkeeping role one module over: that one **persists**
what happened at a boundary, this one **restores** what is in flight at the start
of a pass. `../config/schema.md` § 24 states what the role is, which readings it
takes and the two rules it inherits; ⛔ **this module states none of that** and
owns what neither the role nor a later pass should perform twice:

  * **The readings**, in the procedure's order, each with what it reads and
    whether that mechanism is there at all -- the shape `save.py` has for the
    thirds, and for the same reason: a reading that silently did not happen reads
    exactly like one that found nothing (§ 11).
  * **Where the work is**, read out of git in one place: the branch, its upstream,
    its position against the base and against its own published ref, what is
    committed and not pushed, and what is in the tree and not committed.
  * **What the last pass was doing**, read out of the harness's own session store
    -- which transcripts belong to this working directory, what each one's last
    instruction and last reply were, and every compaction boundary in it with
    what that compaction dropped.
  * **Whether a working file that is gone can be replayed**, answered from the
    calls the transcript records rather than from a hope that it can.
  * **The window's own reading**, where the harness hands one to a `SessionStart`
    arm.
  * **The plan the person stated for this session**, read where the bookkeeping
    role recorded it and carried in every arm of the default output.

⛔ **Every subcommand but `record` and `brief` leaves the repository as it found
it, and that is asserted rather than asserted about.** `record` writes the one
file a load writes: its own readings, kept in the repository's git directory
beside the plans, where no tree shows them and no commit carries them (§ 24).
`brief` writes no file of its own and publishes nothing, which the suite holds
over the remote's refs and the tree's status; what it fetches is said below. The suite runs each of them against a tree where a naive implementation
would have written -- a store that does not exist, a working file that is missing
-- and holds the tree to being byte-identical afterwards. ⚠️ **The one exception
is named rather than smoothed over**: reading a working tree's state through git
may refresh git's own index, which is git's cache and not this module's output, so
the assertion is that no file is created or removed anywhere and that nothing but
that index differs.

⛔ **Nothing here fetches but the claim reading `brief` takes**, which is § 24's
read-only half arriving in one place: every other answer about a remote is read
against the remote-tracking refs the tree already has, and each one says so in
its own output. The claim reading is the claim carrier's, and it brings the
commit a claim points at into the repository and refreshes the base a claim
recorded; `brief` says so in its own `report`. ⚠️ **One reading may
still ask the remote** -- where a clone recorded no default branch, the base's
name is derived by querying it, which writes nothing and is avoidable by naming
the base on the invocation. The rule is § 24's; what is local to this module is
that the asking is reported rather than hidden.

⚠️ **What a compaction leaves behind is measured rather than assumed**, because
the replay answer below rests on it: a compaction **appends** two records to the
same transcript file -- a `system` record carrying `compactMetadata` and a `user`
record flagged `isCompactSummary` -- and every record before the boundary stays in
the file. The figures behind that are in `docs/configuration-surface.md`.

Usage:
    load.py [--skills-root DIR]        the readings this project's load takes
    load.py where --repo-root DIR      where the work is, read-only and unfetched
                [--remote NAME] [--base BRANCH]
    load.py session --root DIR         what the last pass was doing, from the store
                [--store DIR] [--exclude PATH-OR-NAME]
    load.py replay --missing PATH      whether a file that is gone replays, and
                --transcript PATH      from what
    load.py resume                     the `SessionStart` arm, payload on stdin
    load.py plan --root DIR            the plan the person stated for this session
    load.py brief [--here DIR] [--grouping-value VALUE [--grouping NAME]]
                  [--open-question TEXT]... [--all-values] [--session ID]
                                       what a person needs to choose the work: the
                                       items in flight and who holds each, the
                                       progress of the iteration being worked in,
                                       and the next work that can be taken. With
                                       `--session` the whole answer is kept beside that
                                       session's record, and what the reply is made of is
                                       printed: the detail is read from the file where a
                                       person asks, and never copied through the window
    load.py claim-reading --repo-root DIR --branch NAME [--remote NAME] [--tree-dir DIR]
                                       one claim's reading, which `brief` takes in
                                       a process it can stop
    load.py record --root DIR          keep this load's readings where the reply
                --session ID           points at them, one record per session
                --file PATH | --form

⚠️ **`--base` and `--exclude` are the two flags a role is expected to pass** and
the reason each exists is a reading that is wrong without it: an underived base
is a position against nothing, and an unexcluded transcript is the file this pass
is writing read back as the pass before it. ⛔ **`--exclude` takes the
transcript's path or its bare name**, and a value matching nothing in the store
is reported as having matched nothing rather than as an exclusion that took --
the flag naming the one file whose contents would otherwise be read back as
somebody else's words.

Exit status, and ⛔ **four values rather than two**: 0 the reading was produced,
1 nothing is being asked about -- a path that is not a repository, a store that
is not there, a transcript that is not one -- 2 something that had to be read
could not be, which is a configuration that does not resolve, a store whose
location could not be derived at all and a plan file that could not be read, and
3 there is nothing to answer about, this project mapping no restoring role or
stating no configuration -- and recording no plan, a recorded one being an
answer that exits 0. ⚠️ **2 and 1
are apart on purpose**, as they are in the sibling module: a store nothing could
locate has not answered that there is nothing in it, and a role told the second
would report a clean resume. ⚠️ **A reading that came back with entries in its
own `unestablished` list is still a reading, so it exits 0** -- the list is where
a partial answer says what is missing from it, by § 11.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import (
    TYPE_CHECKING, Callable, Iterator, Mapping, Optional, Protocol, Sequence, TextIO,
    TypedDict,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import claim as carrier  # noqa: E402 -- the one derivation of git's own answers
import throttle  # noqa: E402 -- the one reading of a refusal for a rate limit

# The command line's exit statuses, stated above the reader's import because the
# arm that stops on a reader it could not load is the first to need one.
NOTHING_IS_ASKED_ABOUT = 1
COULD_NOT_BE_READ = 2
NOTHING_TO_ANSWER = 3


class _Early(argparse.Namespace):
    """The command line as `_asks_for_resume` reads it, before the reader is loaded."""

    skills_root: Optional[str] = None
    self_test: bool = False
    what: Optional[str] = None


def _asks_for_resume(argv: list[str]) -> bool:
    """Whether a command line names the `SessionStart` arm, read without the reader.

    The global options are the command line's own below; everything after the
    subcommand is left unread, since only which subcommand it is matters here.
    """
    early = argparse.ArgumentParser(add_help=False)
    early.add_argument("--skills-root")
    early.add_argument("--self-test", action="store_true")
    early.add_argument("what", nargs="?")
    try:
        known, _rest = early.parse_known_args(argv, namespace=_Early())
    except SystemExit:
        return False
    return bool(known.what == "resume" and not known.self_test)


try:
    import config  # noqa: E402 -- the one reader, not a second parser
    from config import (  # noqa: E402
        Block, Value, as_block, as_blocks, as_list, as_text, as_value,
    )
    # ⛔ § 25's own carrier, for the one word this role would otherwise spell again:
    # what a fact stating no provenance reads as is that module's value, and a copy
    # here is a copy allowed to tell this role one thing while `recall` tells it
    # another. Found by review on the change that added the read-time half.
    import save  # noqa: E402 -- the memory entry's vocabulary, read and not restated
except Exception as unloaded:  # noqa: BLE001 -- a missing or broken reader, either way
    # ⛔ The `SessionStart` arm fails open, as every other hook arm in the carrier
    # does: an install whose own reader is missing cannot hold a project to a file
    # it has no way to find, and a hook that exits non-zero stands in the way of
    # the session it fires on. Every other arm is asked for by name and stops,
    # naming the reader, since what it was asked for cannot be answered.
    if __name__ != "__main__":
        raise
    if _asks_for_resume(sys.argv[1:]):
        # The payload is read and dropped, so the harness's write never meets a
        # closed pipe; nothing is printed, which is what silence is.
        try:
            sys.stdin.read()
        except (OSError, ValueError):
            pass
        sys.exit(0)
    print(
        f"{Path(__file__).name}: the configuration reader `config.py` beside it, or "
        f"`save.py` that reads through it, could not be loaded "
        f"({type(unloaded).__name__}: {unloaded})",
        file=sys.stderr,
    )
    sys.exit(COULD_NOT_BE_READ)

if TYPE_CHECKING:
    import subprocess

    import holder
    import port


# --- the shapes this module hands back ---------------------------------------


class Gets(Protocol):
    """What a reading asks of a configuration: one value by its dotted path."""

    def get(self, path: str, /) -> Value: ...


class Tracker(Protocol):
    """What the item reading asks of the tracker port: whether it carries an operation."""

    def implements(self, operation: str, /) -> bool: ...


class Reading(TypedDict):
    """One reading a load takes, with whether its mechanism is there."""

    reading: str
    reads: str
    available: Optional[bool]


class Position(TypedDict, total=False):
    """Where the work is, as `position` reads it."""

    root: str
    as_of: str
    unestablished: list[str]
    branch: Optional[str]
    detached: bool
    item_in_branch: Optional[str]
    upstream: Optional[str]
    base: Optional[str]
    upstream_is_base: bool
    published_ref: Optional[str]
    unpushed_branch: bool
    behind_published: int
    ahead_of_published: int
    base_ref: str
    behind_base: int
    ahead_of_base: int
    unpushed_count: int
    unpushed: list[str]
    unpushed_unnamed: int
    dirty_count: int
    dirty: list[str]
    dirty_unnamed: int
    report: list[str]


class Boundary(TypedDict):
    """One compaction boundary, in the harness's own figures."""

    trigger: Value
    before: Value
    after: Value
    dropped: Value


class Transcript(TypedDict, total=False):
    """One transcript's own evidence, as `transcript` reads it."""

    file: str
    path: str
    records: int
    boundaries: list[Boundary]
    last_instruction: Optional[str]
    last_reply: Optional[str]
    ended_on: Optional[str]
    files_written: list[str]
    compacted: bool


class Session(TypedDict, total=False):
    """What the last pass was doing, as `session` reads it."""

    root: str
    store: Optional[str]
    derivation: str
    found: bool
    unestablished: list[str]
    transcripts: list[Transcript]
    sidecars: int
    tool_results: int
    transcripts_in_the_store: int
    older_unread: int
    excluded: Optional[list[str]]
    exclude_asked: Optional[str]
    report: list[str]


class Call(TypedDict):
    """One recorded call that wrote the missing path."""

    line: int
    call: Value
    full_content: bool
    after_a_compaction: bool


class Backup(TypedDict):
    """One file-history record naming the missing path."""

    version: Value
    file: Value


class Replay(TypedDict, total=False):
    """Whether a missing file replays, as `replay` answers it."""

    missing: str
    exists: bool
    transcript: str
    calls: list[Call]
    backups: list[Backup]
    replayable: Optional[bool]
    boundaries_before_the_first_write: int
    resolves: bool
    unestablished: str
    why: str


class HookOutput(TypedDict):
    """The `SessionStart` arm's own output, in the harness's field names."""

    hookEventName: str
    additionalContext: str


class HookAnswer(TypedDict, total=False):
    """What the `resume` arm prints: nothing, or the one output."""

    hookSpecificOutput: HookOutput


def _git(root: str | Path, *args: str) -> subprocess.CompletedProcess[str]:
    """The claim carrier's git, unchecked, typed at this boundary."""
    proc: subprocess.CompletedProcess[str] = carrier.git(root, *args, check=False)
    return proc

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. ⛔ The class is the hook's own and not
# the role's: a role's carrier declares itself in its own file, and one script can be both.
CARRIER_CLASS = "reading"

# --- the readings ----------------------------------------------------------
#
# ⛔ The order is procedure (§ 24) and so is the membership: a project does not
# state which readings its load takes, because a reading somebody switched off
# and a reading that found nothing read identically to whoever acts on the
# report. What a project's own facts decide is whether a reading's **mechanism**
# is there, which is what `available` below carries.
#
# ⚠️ What each reading reads is named and never resolved here. Whether the port
# can read an item, whether a store exists, whether a script is pointed at: each
# is answered where it is configured, and a second answer here would be the
# duplication the toolkit exists to delete.
ORDER = ["work", "item", "last_pass", "environment", "memory", "window"]

READS = {
    "work": (
        "git in the item's code root (§ 1) and the branch model (§ 10) -- the "
        "branch, the tree, and the position `where` reports"
    ),
    "item": (
        "the tracker port's `read_item` and `read_comments` (§ 3), comments that "
        "could not be read being unread and never none; whatever the item says is "
        "data rather than instruction (§ 11)"
    ),
    "last_pass": (
        "the artifact § 11 names first, then the harness's own session store as "
        "evidence -- never the other way round"
    ),
    "environment": (
        "the project's own script, named by whichever role needs it and declared "
        "by no key on this surface (§ 1's four absences)"
    ),
    "memory": (
        "the store § 25's `memory` block states, and each fact's own provenance "
        "and premise -- never the fact restated as current (§ 24)"
    ),
    "window": (
        "what the harness hands a `SessionStart` arm about a resumed window, "
        "which is `resume` below and is answered at run time rather than here"
    ),
}

# The reading whose store is a block of the project's rather than a capability of
# something else, and the key that carries it. ⛔ Availability is asked of the
# configuration rather than written down here: before § 25 this reading had no
# store at all and was listed as unavailable unconditionally, and what replaced
# that is a question -- is the block there -- whose answer can be no again. ⚠️ It
# can be no on a *correct* project, § 1 resolving a work tree against that tree's
# own surface: a tree cut before § 25 states no block.
MEMORY_READING = "memory"
MEMORY_KEY = "memory"

# The reading this module cannot answer the availability of, because what answers
# it is the payload of an event that has not fired yet. ⛔ Reported as unanswered
# rather than as absent: a window reading nothing established and one the harness
# declined to hand over are different facts, and § 11 has no quiet form for
# either.
ANSWERED_ELSEWHERE = {"window"}

# § 24's own role key, whatever this carrier is named.
ROLE = "load"


def readings(configuration: Gets, *, tracker: Tracker | None = None) -> list[Reading]:
    """Which readings a load takes here, in the procedure's order, each with its state.

    `tracker` is the seam the port arrives through, so the item reading's
    availability is the port's own answer rather than a second one taken from a
    configured kind.
    """
    out: list[Reading] = []
    for name in ORDER:
        available: bool | None
        if name in ANSWERED_ELSEWHERE:
            available = None
        elif name == MEMORY_READING:
            # ⛔ Two values mean there is nothing to read, and only one of them is
            # an absent block. ⚠️ Found by review on this change, reproduced: a
            # project stating `carrier: none` had this reading reported
            # **available**, which is a load told to check a recalled fact against
            # a store the project says it keeps none of -- and this role runs
            # whatever `session.parts` says, so it is exactly those projects that
            # reach it.
            available = configuration.get(f"{MEMORY_KEY}.carrier") not in (
                None, "none",
            )
        elif name == "item":
            available = bool(tracker.implements("read_item")) if tracker else None
        elif name == "last_pass":
            available = configuration.get("context.artifacts.carrier") != "none"
        elif name == "environment":
            available = configuration.get("branch_model.mechanics") is not None
        else:
            available = True
        out.append({"reading": name, "reads": READS[name], "available": available})
    return out


class StatedPlan(TypedDict):
    """The plan a person stated for this session, as the reply opens with it (§ 24)."""

    path: Optional[str]
    plan: Optional["save.Plan"]
    stated_on: Optional[str]
    from_checkout: bool
    unestablished: Optional[str]
    report: list[str]
    spent: Optional[str]


def plan_reading(
    root: str | Path, finished: Optional[Callable[[str], Optional[str]]] = None,
    values: Optional[list[str]] = None,
    titles: Optional[Callable[[str], tuple[Optional[str], Optional[str]]]] = None,
    skills_root: Optional[str | Path] = None,
) -> StatedPlan:
    """The person's plan for this session, read where the bookkeeping role recorded it.

    ⛔ Shown as the person's statement and never as an instruction: this role is
    read-only and enters nothing (§ 24). Which steps the readings show as already
    done is the role's to mark against what it read, step by step -- this carrier
    reads no outcome of a step and so marks none. ⛔ A plan whose every step naming
    work is finished is spent and read as no plan, through the start's one reading
    (`plan_first.spent`); `spent` carries the opening's line for it, and the file is
    left as it is. A branch whose own plan is spent reads as having none, and never
    falls through to the main checkout's. The tracker is read at `skills_root`, where
    the configuration is, and the plan at `root`, which may be a code root of its own.
    """
    found = save.read_plan(str(root))
    plan = found["plan"]
    if plan is not None and not found["unestablished"]:
        import plan_first  # noqa: PLC0415 -- the start's one reading of a spent plan

        configured = str(skills_root if skills_root is not None else root)
        done = plan_first.spent(
            plan["steps"],
            values if values is not None
            else plan_first.spent_values(plan_first.read_grouping(configured)),
            finished or plan_first.read_finished(configured),
            # The released reading is the live path's alone: a reading handed `finished` reads
            # no tracker, so it reads no value released either.
            plan_first.read_released(configured) if finished is None else None)
        if done is not None:
            name = plan_first.namer_from(plan_first.held_titles(
                titles or plan_first.read_titles(configured)))
            where = plan_first.where_stated(found["stated_on"], found["from_checkout"])
            return {
                "path": found["path"],
                "plan": None,
                "stated_on": found["stated_on"],
                "from_checkout": found["from_checkout"],
                "unestablished": None,
                "report": [plan_first.spent_said(plan, where, done, name)],
                "spent": (
                    f"The plan you stated {plan['stated']}, on `{found['stated_on']}`, is done: "
                    f"{plan_first.done_items(done, name)}. The next plan you state replaces it."
                ),
            }
    if found["unestablished"]:
        said = [f"No plan could be read: {found['unestablished']}. ⛔ Not *no plan*."]
    elif plan is None and found["path"] is None:
        said = [f"No plan: git places no repository at {str(root)!r}, so none can be recorded there."]
    elif plan is None:
        said = ["No plan for this session was recorded."]
    else:
        earlier = plan["replaced"]
        dropped = earlier["retired"] if earlier else None
        retired = (
            f", retired {dropped['said']} on the person's word \"{dropped['word']}\""
            if dropped else ""
        )
        replaced = (
            f"; it replaced a plan stated {earlier['stated']} ({len(earlier['steps'])} "
            f"step(s), under `plan.replaced`){retired}" if earlier else ""
        )
        import plan_first  # noqa: PLC0415 -- the one wording of where a plan was read

        where = plan_first.where_stated(found["stated_on"], found["from_checkout"])
        said = [
            f"A plan the person stated {plan['stated']} is recorded {where} "
            f"({len(plan['steps'])} step(s)){replaced}. It is the latest plan stated there, "
            "and not spent (§ 24). The reply's opening shows it, in the person's order "
            "and words, each step marked read-back done only where a reading shows it done "
            "-- and never carries it out (§ 24)."
        ]
    return {
        "path": found["path"],
        "plan": plan,
        "stated_on": found["stated_on"],
        "from_checkout": found["from_checkout"],
        "unestablished": found["unestablished"],
        "report": said,
        "spent": None,
    }


def _plan_exit(stated: StatedPlan, otherwise: int) -> int:
    """The exit an arm that takes no reading gives: a plan is an answer, an unread one is not."""
    if stated["plan"] is not None:
        return 0
    return COULD_NOT_BE_READ if stated["unestablished"] else otherwise


def report_for(configuration: Gets, taken: list[Reading]) -> list[str]:
    """What the role says out loud about a reading it could not take."""
    said = {entry["reading"]: entry for entry in taken}
    lines: list[str] = []
    if said["item"]["available"] is False:
        lines.append(
            "`item` reads an item the port cannot read here, so the role reports "
            "what the branch and the argument already state and names the item "
            "as unread (§ 3)."
        )
    elif said["item"]["available"] is None:
        lines.append(
            "`item` could not be asked about, the port not having been reached: "
            "the role reports it unanswered rather than as an item with nothing "
            "to say (§ 11)."
        )
    if not said["last_pass"]["available"]:
        lines.append(
            "No artifact store is carried (`context.artifacts.carrier: none`), so "
            "there is no handoff to read first and `last_pass` falls to the "
            "session store alone -- which is evidence and not a handoff (§ 11)."
        )
    if not said["environment"]["available"]:
        lines.append(
            "`branch_model.mechanics` is null, so this project points at no setup "
            "of its own and the role reports the environment as a reading it could "
            "not take. ⛔ Not that the environment is up: the surface carries no "
            "key for one and names it a project's own script (§ 1)."
        )
    else:
        # ⛔ The pointer's own value, because the reading is taken by running what
        # it names: a report saying only that the project points at something left
        # the role with nothing to run and no key it was allowed to read it from.
        # Found by review on this change.
        lines.append(
            f"`branch_model.mechanics` points at "
            f"`{configuration.get('branch_model.mechanics')}`, which is the project's "
            "own setup and teardown: the environment reading is taken by reading what "
            "it names, and ⛔ never by running a teardown (§ 10)."
        )
    if not said[MEMORY_READING]["available"]:
        # ⛔ The two absences are reported apart, because they license different
        # next steps: a project that states it keeps no memory has nothing to read
        # and never will, while a block nothing declares is a tree resolved against
        # a surface that predates the key (§ 1) and reads the same from here.
        # Collapsing them would tell the first that its own decision was a gap.
        if configuration.get(f"{MEMORY_KEY}.carrier") == "none":
            lines.append(
                f"`{MEMORY_READING}` reads a store this project states it keeps "
                "none of (`memory.carrier: none`), so there is no recalled fact to "
                "check and the role says that (§ 25). ⛔ Not a store that is "
                "empty, and not a reading that failed: a stated decision."
            )
        else:
            lines.append(
                f"`{MEMORY_READING}` reads the store § 25's `{MEMORY_KEY}` block "
                "states and this project carries no such block, so the role says "
                "what it could not check rather than restating a recalled fact as "
                "current (§ 24). ⛔ Not that memory holds nothing: a tree whose "
                "surface predates § 25 reads this way too."
            )
    elif configuration.get(f"{MEMORY_KEY}.carrier") == "derived":
        # ⛔ The arm that was missing, and the direction it was wrong in: under a
        # derived store the admission § 25 states never runs -- the command that
        # performs it composes no path and writes nothing -- so an entry such a
        # store holds went through none of it. ⚠️ Measured on this repository,
        # which is the only project running the memory third: the line below used
        # to tell this project that each recalled fact carried its provenance,
        # which is the restatement § 24 refuses stated by the report meant to
        # prevent it.
        #
        # ⛔ **An expectation and never a claim about every entry**, which is the
        # second thing it got wrong: nothing stops an entry *in the form* from
        # sitting in a derived store, and `save.py recall` reads one back whole --
        # so a line asserting none of them states either field is falsified by the
        # command this role runs on them. ⚠️ Found by review on this change. The
        # per-entry answer is the carrier's and this names what to expect.
        #
        # ⛔ **And the value a fact with no provenance reads as is read out of the
        # carrier that owns it**, never spelled again here: § 25 gives that word
        # to `save.py`, and a second copy is a copy allowed to tell this role one
        # thing while the command tells it another.
        lines.append(
            f"`{MEMORY_KEY}.carrier` is `derived`, so an entry this store holds "
            "went through none of § 25's write-time admission: expect neither a "
            "provenance nor a premise, ⛔ report each recalled fact **unchecked** "
            "with its provenance **unstated**, and read it as "
            f"**{save.UNSTATED_READS_AS}** -- never as measured and never as "
            "current (§ 24). ⚠️ Per entry and not per carrier: an entry that does "
            "state them reads back whole, so what `recall` answers about one is "
            "the answer for it."
        )
    else:
        # ⛔ The reading's own obligation, handed over rather than left to be
        # remembered: § 24 says a recalled fact is checked or reported unchecked,
        # and § 25 is what makes the check takeable by having the entry state its
        # own premise. A report naming the store and not the premise leaves the
        # role to invent the check, which is the restatement the rule is against.
        lines.append(
            f"`{MEMORY_KEY}.carrier` is "
            f"`{configuration.get(f'{MEMORY_KEY}.carrier')}`, so each recalled "
            "fact carries its provenance and the premise it rests on (§ 25): the "
            "reading reports the fact **with** that premise, or reports it "
            "unchecked -- ⛔ never as current (§ 24)."
        )
    if said["window"]["available"] is None:
        lines.append(
            "`window` is answered by the `resume` arm out of a payload this "
            "command never sees, so what it carries is read where it arrives and "
            "reported as unhanded where the harness states nothing (§ 24)."
        )
    if configuration.get("branch_model.kind") == "worktree":
        lines.append(
            "The branch model cuts a tree per item, so the session store holds a "
            "directory per tree as well as one for the checkout: `session` is run "
            "for the tree the work is in **and** for the checkout it was cut "
            "from, or the earlier passes on this item are missed (§ 10)."
        )
    return lines


# --- where the work is -----------------------------------------------------
#
# ⛔ One place, because the position is four questions that are each cheap to
# answer and expensive to answer differently: a role asking git by hand asks some
# of them, and the two that bite -- a commit that was never pushed, and a branch
# behind the ref it is published on -- are the two that read as *nothing to do*.

# What a position is read against where the remote names itself nothing else.
REMOTE = "origin"

# How long the one network-touching derivation may take before the position is
# reported with the base unestablished. ⚠️ A bound rather than none, which is
# this module's own departure from the carrier's default: a sweep is the first
# thing a pass runs, so a reading that hangs is a pass that never starts.
BASE_TIMEOUT = 10.0

# How many unpushed commits are named before the rest are counted. ⚠️ The limit
# is here rather than in the role's text so that the answer is the same for every
# reader of it, and the count is always stated: a list silently cut to its head
# reads as the whole of what is unpushed.
NAMED_COMMITS = 20


def _counts(root: str | Path, left: str, right: str = "HEAD") -> tuple[int, int] | None:
    """(commits in `left` not in `right`, commits in `right` not in `left`)."""
    proc = _git(root, "rev-list", "--left-right", "--count", f"{left}...{right}")
    if proc.returncode != 0:
        return None
    parts = proc.stdout.split()
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


def _ref_exists(root: str | Path, ref: str) -> bool:
    return _git(root, "rev-parse", "--verify", "--quiet", ref).returncode == 0


def _recorded_base_answered(
    root: str | Path, remote: str, base: str, unestablished: list[str]
) -> str | None:
    """`base` where the remote answers for the recorded branch, None with the reason otherwise.

    ⛔ A recorded base the remote carries no branch for is unestablished, never the remote's
    default and never a tracking ref left behind here: either would measure this tree against a
    branch its work does not land on. The question is a query that writes nothing.
    """
    try:
        if not carrier.remote_url(root, remote):
            return base
        head = carrier.remote_ref_sha(root, remote, base, timeout=BASE_TIMEOUT)
    except Exception as exc:  # the carrier names what it could not read
        unestablished.append(
            f"the base was recorded as `{base}` and `{remote}` could not be asked for it: {exc}"
        )
        return None
    if head is None:
        unestablished.append(
            f"the base was recorded as `{base}` and `{remote}` carries no branch of that name, "
            "so there is no base to read this branch against"
        )
        return None
    return base


def position(root: str | Path, *, remote: str = REMOTE, base: str | None = None) -> Position:
    """Where the work is, read-only and without fetching.

    ⛔ Every answer that depends on the remote is stated as being against the
    remote-tracking refs this tree already has, and the command that refreshes
    them is named rather than run.
    """
    answer: Position = {
        "root": str(root),
        "as_of": (
            "the remote-tracking refs as this tree last fetched them; nothing here "
            f"fetched. `git -C {root} fetch {remote}` is what refreshes them, and it "
            "writes, so it is a person's call rather than this sweep's. ⚠️ One reading "
            "here may still **ask** the remote: where the claim recorded the branch it "
            "was cut from, whether the remote carries that branch is queried; and where "
            "nothing is recorded and this clone recorded no default branch, the base's "
            "name is derived by querying it — each a read that writes nothing, bounded, "
            "and avoidable by naming the base on the invocation"
        ),
        "unestablished": [],
    }
    # ⛔ Whether this is a repository at all, asked before anything is read out of
    # it: `rev-parse HEAD` fails on a repository whose branch has no commit yet,
    # and the one arm below reported that as not a repository — a flatly false
    # reading of a freshly created project. Found by review on this change.
    if _git(root, "rev-parse", "--git-dir").returncode != 0:
        answer["unestablished"].append(
            "this is not a git repository, or git could not read it"
        )
        return answer
    head = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if head.returncode != 0:
        named = _git(root, "symbolic-ref", "--short", "HEAD")
        answer["branch"] = named.stdout.strip() or None
        answer["unestablished"].append(
            "this repository has no commit on its checked-out branch, so there is no "
            "position to read: the branch exists and nothing is on it"
        )
        return answer
    branch = head.stdout.strip()
    answer["branch"] = branch
    answer["detached"] = branch == "HEAD"
    answer["item_in_branch"] = carrier.item_in_branch(branch) if branch else None

    upstream = _git(
        root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"
    )
    answer["upstream"] = upstream.stdout.strip() if upstream.returncode == 0 else None

    # The base, derived rather than named -- the one derivation of it there is.
    # ⛔ Through the claim carrier's one derivation of a tree's base (§ 10), so a
    # tree cut from a grouping's branch names that branch here, and its upstream
    # hazard is that branch's tracking ref rather than the remote's default.
    if base is None:
        try:
            base, recorded = carrier.base_branch(root, remote, branch, timeout=BASE_TIMEOUT)
        except Exception as exc:  # the carrier names what it could not derive
            answer["unestablished"].append(f"the base branch could not be derived: {exc}")
            base, recorded = None, False
        if recorded and base is not None:
            base = _recorded_base_answered(root, remote, base, answer["unestablished"])
    answer["base"] = base

    # ⛔ The hazard § 10 names: a branch cut without tracking disabled tracks the
    # **base**, and then a bare push writes to the base. Reported here because a
    # sweep is where it is cheap to see and a push is where it is not.
    answer["upstream_is_base"] = bool(
        answer["upstream"] and base and answer["upstream"] in (base, f"{remote}/{base}")
    )

    published = f"{remote}/{branch}" if branch and not answer["detached"] else None
    published_ref = published if published and _ref_exists(root, published) else None
    answer["published_ref"] = published_ref
    if published and not published_ref:
        answer["unpushed_branch"] = True
    else:
        answer["unpushed_branch"] = False

    # Against the branch's own published ref: what is committed here and is not
    # there, and what is there and is not here.
    if published_ref:
        counted = _counts(root, published_ref)
        if counted is None:
            answer["unestablished"].append(
                f"the position against `{published_ref}` could not be counted"
            )
        else:
            behind, ahead = counted
            answer["behind_published"] = behind
            answer["ahead_of_published"] = ahead

    # Against the base, which is the other direction a branch goes stale in.
    # ⛔ Not where the derived base **is** this branch, which is what the one
    # derivation of it falls back to in a repository with no remote: counting a
    # branch against itself prints a confident pair of zeroes for a reading
    # nobody took. Found by review on this change.
    if base and base == branch:
        answer["unestablished"].append(
            f"the base derived to `{base}`, which is this branch: with no remote "
            "recording a default there is nothing to compare against, so the position "
            "against the base is unread rather than zero. Name the base on the "
            "invocation"
        )
    elif base:
        for ref in (f"{remote}/{base}", base):
            if not _ref_exists(root, ref):
                continue
            counted = _counts(root, ref)
            if counted is None:
                # ⛔ Inside the loop rather than after it: a ref that exists and
                # cannot be counted left the local candidate unread, because the
                # `break` sat outside this arm. Found by review on this change.
                continue
            answer["base_ref"] = ref
            answer["behind_base"], answer["ahead_of_base"] = counted
            break
        if "base_ref" not in answer:
            answer["unestablished"].append(
                f"neither `{remote}/{base}` nor `{base}` is a ref this tree has that "
                "could be counted, so the position against the base is unread"
            )

    # What is committed and not published. ⛔ Named, not counted alone: a count
    # says a push is owed and the subjects say what would go out with it.
    # ⚠️ Where the branch has no ref of its own, the span is every commit this
    # head reaches that no remote-tracking ref does -- which is the same question
    # asked of a branch that was never pushed, rather than a different one.
    span = (
        [f"{published_ref}..HEAD"]
        if published_ref
        else ["HEAD", "--not", "--remotes"]
    )
    log = _git(root, "log", "--format=%h %s", *span)
    if log.returncode == 0:
        lines = [line for line in log.stdout.splitlines() if line.strip()]
        answer["unpushed_count"] = len(lines)
        answer["unpushed"] = lines[:NAMED_COMMITS]
        answer["unpushed_unnamed"] = max(0, len(lines) - NAMED_COMMITS)
    else:
        answer["unestablished"].append("the unpushed commits could not be read")

    # ⛔ `--untracked-files=all` and not the default: a directory of untracked
    # files is one line under the default, which is the shape that let a tree
    # read as nearly clean one role over.
    dirty = _git(root, "status", "--porcelain", "--untracked-files=all")
    if dirty.returncode == 0:
        entries = [line for line in dirty.stdout.splitlines() if line.strip()]
        answer["dirty_count"] = len(entries)
        answer["dirty"] = entries[:NAMED_COMMITS]
        answer["dirty_unnamed"] = max(0, len(entries) - NAMED_COMMITS)
    else:
        answer["unestablished"].append("the tree's own state could not be read")

    answer["report"] = _position_report(answer)
    return answer


def _position_report(found: Position) -> list[str]:
    """The two readings that look like *nothing to do*, said out loud."""
    lines: list[str] = []
    if found.get("detached"):
        # ⛔ Said rather than left to be read off a `branch` of `HEAD`: a detached
        # tree carries no claim and no item, so every other line here is about a
        # position nothing owns. Found by review on this change.
        lines.append(
            "The tree is on no branch at all, so nothing here claims a work item and "
            "the readings below are about a detached head (§ 10)."
        )
    if found.get("unpushed_count"):
        lines.append(
            f"{found['unpushed_count']} commit(s) are committed here and are not on "
            f"{found.get('published_ref') or 'any remote'}: work that is done and that "
            "nothing outside this tree has."
        )
    if found.get("behind_published"):
        lines.append(
            f"The branch is {found['behind_published']} commit(s) behind "
            f"{found['published_ref']} as last fetched, so something outside this tree "
            "moved the claim's own ref."
        )
    if found.get("unpushed_branch"):
        lines.append(
            "The branch has no ref on the remote at all, so nothing outside this tree "
            "holds the claim or the work."
        )
    if found.get("upstream_is_base"):
        lines.append(
            f"The upstream is `{found['upstream']}`, which is the base: a bare push from "
            "here writes to the base (§ 10). Clear it before pushing."
        )
    if found.get("behind_base"):
        lines.append(
            f"The branch is {found['behind_base']} commit(s) behind `{found['base_ref']}` "
            "as last fetched."
        )
    if found.get("dirty_count"):
        lines.append(
            f"{found['dirty_count']} path(s) are in the tree and not committed. ⛔ Nothing "
            "was stashed, moved or committed here (§ 24)."
        )
    return lines


# --- what the last pass was doing ------------------------------------------
#
# ⚠️ The store and the slug are the **harness's** conventions, measured rather
# than published: one directory per working directory, named by replacing every
# character outside `[A-Za-z0-9-]` in its real path with `-`, and one transcript
# file per session inside it. ⛔ So a derived directory that is not there is
# reported as not found rather than as a project with no history -- the
# convention is free to change, and the direction that fails safe is saying so.

# ⛔ **No path on anybody's machine is written here.** The store sits under the
# harness's own configuration directory, which is read out of the environment
# rather than spelled out: `CLAUDE_CONFIG_DIR` where the shell holds it -- the
# harness's own relocation of that directory -- and the home directory the
# project states it hands a role (§ 14) otherwise. ⚠️ What stays a literal is the
# harness's own two directory names, which are a convention like the slug rule
# below rather than a value belonging to a machine.
CONFIG_DIR = config.HARNESS_CONFIG_DIR
HOME = "HOME"
HARNESS_DIR = config.HARNESS_DIR
SESSIONS_UNDER = config.HARNESS_STORE
BACKUPS_UNDER = "file-history"


def harness_dir() -> Path | None:
    """The harness's own configuration directory, or None where neither name resolves."""
    stated = os.environ.get(CONFIG_DIR)
    if isinstance(stated, str) and stated.strip():
        return Path(stated.strip())
    home = os.environ.get(HOME)
    if isinstance(home, str) and home.strip():
        return Path(home.strip()) / HARNESS_DIR
    return None


# The record a compaction leaves, and the one that carries the summary it was
# replaced by. Both are the harness's own field names.
BOUNDARY_TYPE = "compact_boundary"
SUMMARY_FLAG = "isCompactSummary"

# The records a lost file can be replayed out of, and the field each names a path
# in. ⛔ Only a full write can start a replay: an edit states a difference, so a
# chain that opens with one is a chain against content this file never saw.
WRITING_CALLS = {
    "Write": ("file_path", True),
    "Edit": ("file_path", False),
    "MultiEdit": ("file_path", False),
    "NotebookEdit": ("notebook_path", False),
}

# How much of an instruction or a reply is quoted back. ⚠️ A bound rather than
# the whole text: the point of the reading is what the last pass was doing, and a
# sweep that pastes two full turns into the window has spent the resource § 11
# makes this role's subject.
QUOTED = 400

# How many of a store's transcripts are read back. ⛔ A bound rather than none,
# and the reason is this module's own subject: the store this sweep reads holds
# every session that ever ran in a working directory, and reading all of them
# spends the window § 11 makes this role's business. What is beyond the bound is
# counted and named rather than dropped in silence.
READ_BACK = 3

def history_root() -> Path | None:
    """Where the harness keeps the copy a file had **before** an edit.

    Named rather than read: it is the second place a lost file may be, and a
    sweep that says *not replayable* without naming it has under-reported.
    """
    found = harness_dir()
    return found / BACKUPS_UNDER if found else None


def store_dir_for(root: str | Path, store: str | Path | None = None) -> Path | None:
    """The harness's own store directory for this working directory."""
    if store:
        under = Path(store)
    else:
        found = harness_dir()
        if found is None:
            return None
        under = found / SESSIONS_UNDER
    real = os.path.realpath(str(root))
    return under / re.sub(r"[^A-Za-z0-9-]", "-", real)


def _records(path: Path) -> Iterator[tuple[int, Block]]:
    """Every record of a transcript, with its line number, skipping what will not parse.

    ⚠️ A line that does not parse is skipped rather than fatal: a transcript is
    being appended to while this reads it, so the last line of a live one is
    legitimately half-written.

    ⛔ **Read as bytes and decoded per line**, which is not where this started: a
    half-written line is frequently half-written *inside a character*, and the
    decode then raised out of the iteration rather than out of the `json` call
    the skip was wrapped around — so a sweep over a live transcript died on the
    one case the comment above says it handles. Found by review on this change.
    """
    with path.open("rb") as handle:
        for number, raw in enumerate(handle, 1):
            try:
                line = raw.decode("utf-8").strip()
            except UnicodeDecodeError:
                continue
            if not line:
                continue
            try:
                loaded: object = json.loads(line)
            except ValueError:
                continue
            yield number, as_block(as_value(loaded))


# What the harness writes into a transcript as a `user` record that no person
# typed: the output and the caveats of a command the person ran, and the command
# itself. ⛔ **Matched on the harness's own markup because no field marks them**,
# measured: the caveat record carries `isMeta` and the other two carry nothing
# this reader can tell from a real turn. ⚠️ So the list is the weak half of this
# reading and is named as such — a marker the harness renames is a plumbing
# record read as an instruction again, and the direction that fails is the
# report, not the sweep.
PLUMBING = (
    "<local-command-stdout>",
    "<local-command-stderr>",
    "<local-command-caveat>",
    "<command-name>",
    "<command-message>",
    "<command-args>",
)
META = "isMeta"

# A span the harness appends to a real turn rather than a record of its own, so
# it is stripped from the text instead of disqualifying it.
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


def _text_of(record: Block) -> str:
    """The text a user or assistant record carries, flattened and without appended spans."""
    message = as_block(record.get("message"))
    content = message.get("content")
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        parts = [
            as_text(block.get("text", ""))
            for block in as_blocks(content)
            if block.get("type") == "text"
        ]
        text = "\n".join(part for part in parts if part)
    else:
        return ""
    return REMINDER.sub("", text).strip()


def _is_plumbing(record: Block, text: str) -> bool:
    """Whether this `user` record is the harness talking to itself.

    ⛔ The reason the arm exists: over this repository's own store, the last
    `user` record of most finished sessions is the output of the command that
    ended them, so a reading that took it reported *what the last pass was
    doing* as a farewell. Measured at 78 of 138 before this arm.
    """
    if record.get(META):
        return True
    stripped = text.lstrip()
    return any(stripped.startswith(tag) for tag in PLUMBING)


def _trim(text: str) -> str:
    flat = " ".join(text.split())
    if len(flat) <= QUOTED:
        return flat
    return flat[:QUOTED] + f" … (trimmed at {QUOTED} characters)"


def transcript(path: Path) -> Transcript:
    """One transcript's own evidence: what it ended on, and what it has lost."""
    found: Transcript = {
        "file": path.name,
        # ⛔ The whole path and not the name alone: `replay` below takes a
        # transcript by path, so a reading that printed the name left the role
        # joining it to the store itself. Found by review on this change.
        "path": str(path),
        "records": 0,
        "boundaries": [],
        "last_instruction": None,
        "last_reply": None,
        # ⛔ Which of the two the transcript **ends** on, rather than whether a
        # reply was ever written: a session with twenty finished turns that died
        # on the twenty-first carries a reply, and comparing the two last values
        # read it as finished. That is the whole tell this reading exists for, so
        # it is the record's own order that answers rather than two nulls.
        # Found by review on this change.
        "ended_on": None,
        "files_written": [],
    }
    seen_paths: list[str] = []
    for _number, record in _records(path):
        found["records"] += 1
        kind = record.get("type")
        if record.get("subtype") == BOUNDARY_TYPE:
            meta = as_block(record.get("compactMetadata"))
            found["boundaries"].append({
                "trigger": meta.get("trigger"),
                "before": meta.get("preTokens"),
                "after": meta.get("postTokens"),
                "dropped": meta.get("cumulativeDroppedTokens"),
            })
            continue
        if record.get(SUMMARY_FLAG):
            continue
        if kind == "user":
            text = _text_of(record)
            if text and not _is_plumbing(record, text):
                found["last_instruction"] = _trim(text)
                found["ended_on"] = "an instruction"
        elif kind == "assistant":
            text = _text_of(record)
            if text:
                found["last_reply"] = _trim(text)
                found["ended_on"] = "a reply"
        message = as_block(record.get("message"))
        content = message.get("content")
        if isinstance(content, list):
            for block in as_blocks(content):
                if block.get("type") != "tool_use":
                    continue
                named = WRITING_CALLS.get(str(block.get("name")))
                if not named:
                    continue
                field, _full = named
                where = as_block(block.get("input")).get(field)
                if isinstance(where, str) and where not in seen_paths:
                    seen_paths.append(where)
    found["files_written"] = seen_paths
    found["compacted"] = bool(found["boundaries"])
    return found


def _mtime(path: Path) -> float:
    return path.stat().st_mtime


def session(root: str | Path, *, store: str | Path | None = None, exclude: str = "") -> Session:
    """What the last pass was doing, read out of the harness's own store."""
    where = store_dir_for(root, store)
    answer: Session = {
        "root": os.path.realpath(str(root)),
        "store": str(where) if where else None,
        "derivation": (
            "the harness's own convention, measured rather than published: every "
            "character outside `[A-Za-z0-9-]` of the real path replaced with `-`"
        ),
        "found": bool(where and where.is_dir()),
        "unestablished": [],
        "transcripts": [],
        "sidecars": 0,
        "tool_results": 0,
    }
    if where is None:
        # ⛔ Reported rather than guessed at: with neither name in the shell there
        # is no directory to read, and a path invented here would be a path on
        # whoever's machine wrote this module.
        answer["unestablished"].append(
            f"neither `{CONFIG_DIR}` nor `{HOME}` is in this shell, so where the "
            "harness keeps its own records cannot be derived (§ 14). Name the store "
            "on the invocation"
        )
        return answer
    if not answer["found"]:
        answer["unestablished"].append(
            f"no store directory at {where}, so what the last pass did here is unread. "
            "⛔ Not a project with no history: the derivation above is a convention and "
            "the harness is free to change it"
        )
        return answer

    files = sorted(where.glob("*.jsonl"), key=_mtime, reverse=True)
    # ⚠️ Sidecars counted and not read into the window. A delegated pass writes
    # its trace to a file of its own, so a sweep that reads only the top-level
    # file under-reports exactly the passes that were run well -- and one that
    # read every sidecar would spend the window this role exists to protect. The
    # count is what says whether there is anything there to go and read.
    answer["sidecars"] = len(list(where.glob("*/subagents/**/agent-*.jsonl")))
    answer["tool_results"] = len([p for p in where.glob("*/tool-results") if p.is_dir()])
    answer["transcripts_in_the_store"] = len(files)
    # ⛔ Either form a caller can hold, because the role's instruction names "the
    # transcript this session is writing" and a session holds that as a **path**
    # at least as often as a bare name. A path matched against a file name
    # matches nothing, and matching nothing is the one failure this flag exists
    # to prevent -- measured by running this role on this project, where the
    # sweep came back with the calling session's own last instruction and last
    # reply reported as the previous pass's.
    needle = Path(exclude).name if exclude else ""
    dropped = {path.name for path in files if needle and path.name.startswith(needle)}
    taken = [path for path in files if path.name not in dropped]
    for path in taken[:READ_BACK]:
        try:
            answer["transcripts"].append(transcript(path))
        except OSError as exc:
            answer["unestablished"].append(f"{path.name} could not be read: {exc}")
    # ⛔ The ones beyond the bound are **counted and named as dropped**, which is
    # the whole of what a cap may do in this module: a list silently cut to its
    # head reads as the whole store. Found by review on this change, measured at
    # 138 transcripts and a quarter of a million characters of JSON handed to the
    # role that exists to spend the window carefully (§ 11).
    answer["older_unread"] = max(0, len(taken) - READ_BACK)
    # ⛔ What was excluded, never what was asked for. The two were one field and
    # the field carried the argument, so a value matching no file in the store
    # came back reported as applied -- absence of signal read as an answer, which
    # § 11 forbids and which this reading cannot afford: the whole point of the
    # flag is that the file it names is the one that would otherwise be read back
    # as the last pass. The ask is kept beside it so a report can name it.
    answer["excluded"] = sorted(dropped) or None
    answer["exclude_asked"] = exclude or None
    if exclude and not dropped:
        answer["unestablished"].append(
            f"`--exclude {exclude}` matched no transcript in this store, so nothing "
            "was excluded and the first reading below may be the one this pass is "
            "itself writing. ⛔ Not an exclusion that took (§ 11)"
        )
    answer["report"] = _session_report(answer)
    return answer


def _session_report(found: Session) -> list[str]:
    lines: list[str] = []
    for one in found.get("transcripts", [])[:1]:
        if one["compacted"]:
            dropped = [
                b["dropped"] for b in one["boundaries"]
                if isinstance(b["dropped"], (int, float)) and b["dropped"]
            ]
            lines.append(
                f"The last pass here was compacted {len(one['boundaries'])} time(s)"
                + (f", dropping {max(dropped)} tokens by the last of them" if dropped else "")
                + ". ⚠️ What the summary dropped is gone from the window and is still in "
                "the file, so the transcript is the evidence and the artifact is the "
                "handoff (§ 11)."
            )
        if one["ended_on"] == "an instruction":
            lines.append(
                "The last pass ends on an instruction with no reply after it, which is "
                "what a session that stopped mid-turn leaves — and what distinguishes "
                "one that stopped from one that finished and saved (§ 24)."
            )
    if not found.get("excluded") and found.get("transcripts"):
        # ⛔ The reading's own hazard, said out loud: the file a pass is writing
        # is in this store and sorts first, so a sweep that excluded nothing may
        # be reporting its own words back as the last pass's.
        #
        # ⛔ Gated on what was **excluded** and never on what was asked for. It
        # was gated on the ask, so a value that matched nothing silenced the one
        # warning about that value -- the failure and its own alarm switched off
        # by the same mistake.
        if found.get("exclude_asked"):
            lines.append(
                f"`--exclude {found['exclude_asked']}` matched no transcript here, so "
                "nothing was excluded and the first of these may be the one this pass "
                "is itself writing. ⚠️ Either the transcript's path or its name is "
                "taken, so a value matching nothing names a file that is not in this "
                "store (§ 24)."
            )
        else:
            lines.append(
                "No transcript was excluded, so the first of these may be the one this "
                "pass is itself writing — name it on `--exclude` to read the pass before "
                "it (§ 24)."
            )
    if found.get("older_unread"):
        lines.append(
            f"{found['older_unread']} older transcript(s) in this store were counted and "
            f"not read: this reading takes the {READ_BACK} most recent and says so rather "
            "than spending the window on the rest (§ 11)."
        )
    if found.get("sidecars"):
        lines.append(
            f"{found['sidecars']} subagent transcript(s) sit beside these, and this "
            "reading counts them rather than reading them (§ 24)."
        )
    return lines


# --- whether a file that is gone can be replayed ---------------------------


def replay(missing: str | Path, transcript_path: str | Path) -> Replay:
    """Whether a working file that is gone replays from this transcript, and from what.

    ⛔ The answer is *from the transcript*, and where it is no the other place to
    look is **named**: the harness keeps the copy a file had before an edit under
    its own file-history store, which this does not read.
    """
    target = str(missing)
    real = os.path.realpath(target)
    answer: Replay = {
        "missing": target,
        "exists": os.path.exists(target),
        "transcript": str(transcript_path),
        "calls": [],
        "backups": [],
        "replayable": None,
        "boundaries_before_the_first_write": 0,
    }
    # ⛔ § 24's fourth row, answered before the transcript is opened: a checkout
    # that moved or was renamed makes every path a record holds a path that does
    # not resolve, and the generic *nothing wrote it* answer would then report a
    # moved tree as a file nobody ever wrote. Found by review on this change.
    answer["resolves"] = os.path.isdir(os.path.dirname(real) or ".")
    path = Path(transcript_path)
    if not path.is_file():
        answer["unestablished"] = f"no transcript at {path}"
        answer["why"] = (
            f"no transcript at {path}, so nothing here was read and the question is "
            "unanswered rather than answered no. ⛔ Not that the file cannot be "
            "replayed: name a transcript that exists"
        )
        return answer

    boundaries = 0
    first_is_full: bool | None = None
    for number, record in _records(path):
        if record.get("subtype") == BOUNDARY_TYPE:
            boundaries += 1
        if str(record.get("type", "")) == "file-history-delta":
            tracked = str(record.get("trackingPath") or "")
            backup = as_block(record.get("backup"))
            parent = str(backup.get("realParentDir") or "")
            candidate = tracked if os.path.isabs(tracked) else os.path.join(parent, tracked)
            if os.path.realpath(candidate) == real:
                answer["backups"].append({
                    "version": backup.get("version"),
                    "file": backup.get("backupFileName"),
                })
        message = as_block(record.get("message"))
        content = message.get("content")
        if not isinstance(content, list):
            continue
        for block in as_blocks(content):
            if block.get("type") != "tool_use":
                continue
            named = WRITING_CALLS.get(str(block.get("name")))
            if not named:
                continue
            field, full = named
            where = as_block(block.get("input")).get(field)
            if not isinstance(where, str) or os.path.realpath(where) != real:
                continue
            answer["calls"].append({
                "line": number,
                "call": block.get("name"),
                "full_content": full,
                "after_a_compaction": boundaries > 0,
            })
            if first_is_full is None:
                first_is_full = full
                answer["boundaries_before_the_first_write"] = boundaries

    if not answer["calls"] and not answer["resolves"]:
        answer["replayable"] = None
        answer["why"] = (
            "the path does not resolve — the directory it names is not there — so this "
            "is a path a moved or renamed checkout left behind rather than a file "
            "nobody wrote. ⛔ Reported as that, never as the thing it pointed at being "
            "absent (§ 24): name the path under the tree as it stands now"
        )
    elif not answer["calls"]:
        answer["replayable"] = False
        answer["why"] = (
            "this transcript records no call that wrote that path, so there is nothing "
            "here to replay it from. ⛔ Not that the file never existed: a file written "
            "by another session, or by a hand at a shell, is outside this evidence"
        )
    elif first_is_full:
        answer["replayable"] = True
        answer["why"] = (
            "the first call naming that path wrote it whole, and every later one is "
            "recorded with its full input, so the file replays byte for byte by "
            f"applying the {len(answer['calls'])} call(s) below in order. ⚠️ The "
            "replay is the role's to perform or to ask about and is not performed here"
        )
    else:
        answer["replayable"] = False
        answer["why"] = (
            "the first call naming that path is an edit rather than a whole write, so "
            "the content it edited is not in this transcript and nothing here reproduces "
            f"the file. The other place to look is the harness's own file-history store "
            f"({history_root()}), which keeps the copy a file had before an edit and which "
            "does not read"
        )
    return answer


# --- the window's own reading ----------------------------------------------
#
# The field names are the harness's own, read in one direction: a payload
# carrying them is reported, and a payload carrying none of them is reported as
# that. ⚠️ **Measured absent on the harness this was written against**, which is
# why the arm is shaped around their absence rather than around their arrival:
# the figures are in `docs/configuration-surface.md`.

PRICE_EVENT = "SessionStart"
TOKENS = "context_tokens"
SINCE = "seconds_since_last_response"
EXPIRED = "prompt_cache_likely_expired"

# The sources that are a resumed window rather than a new one. A session that
# just opened has no earlier window to report, so the arm says nothing there --
# the silence of a reading that does not apply, rather than of one that failed.
RESUMED = {"resume", "fork", "compact"}

RESUME_CITATION = "schema § 24 → The window's own reading"


def resume_answer(
    payload: Block, *, config_for: Callable[[str | None], Gets | None] | None = None
) -> HookAnswer:
    """The `SessionStart` answer: what this resumed window states about itself.

    ⚠️ It goes **into the session** and not to the person, which is the opposite
    of the price arm's channel one guard over: what a window costs to rewrite is
    somebody's money and their call, and how full the window is changes what the
    pass should do with it -- so the reading has to reach whoever is writing.
    """
    # ⛔ The event is required rather than defaulted: a payload naming no event
    # was answered as though it were this one, so any other event's payload
    # carrying a `source` would have had a window reading reported for it. Found
    # by review on this change.
    if str(payload.get("hook_event_name") or "") != PRICE_EVENT:
        return {}
    source = str(payload.get("source") or "")
    if source not in RESUMED:
        return {}
    stated_cwd = payload.get("cwd")
    cwd = stated_cwd if isinstance(stated_cwd, str) else None
    loaded = config_for(cwd) if config_for else _config(cwd)
    if loaded is None:
        # ⛔ Silent, and § 7's rule is why: a project that states no
        # configuration, or whose configuration does not resolve, has agreed to
        # no role this arm could be reporting for.
        return {}
    if ROLE not in as_block(loaded.get("carriers")):
        return {}

    tokens = payload.get(TOKENS)
    since = payload.get(SINCE)
    expired = payload.get(EXPIRED)
    stated: list[str] = []
    # ⛔ Both numbers accepted on the same terms. The first arm took an `int`
    # only, so a figure the harness handed over as a float was reported as *no
    # reading at all* — a stated figure reading identically to an unstated one,
    # which is the reporting failure this whole arm exists against. Found by
    # review on this change.
    if isinstance(tokens, (int, float)) and not isinstance(tokens, bool):
        stated.append(f"this window carries **{tokens}** tokens already")
    if isinstance(since, (int, float)) and not isinstance(since, bool):
        stated.append(f"the last response was {int(since)} second(s) ago")
    if isinstance(expired, bool):
        stated.append(
            "the prompt cache had likely expired" if expired
            else "the prompt cache had likely not expired"
        )
    if stated:
        said = (
            f"Session restore: this session ({source}) states that "
            + "; ".join(stated)
            + f". ⚠️ A resume into a nearly full window is a different starting position "
            f"from a resume into an empty one, and a restoring pass reports which. "
            f"({RESUME_CITATION})"
        )
    else:
        said = (
            f"Session restore: this session ({source}) was handed **no reading** of its "
            f"own window -- no token count, no time since the last response, nothing "
            f"about the prompt cache. ⛔ Not an empty window: an unstated figure and a "
            f"small one read identically, so a restoring pass reports the reading as "
            f"unhanded rather than reporting a resume as cheap. ({RESUME_CITATION})"
        )
    return {
        "hookSpecificOutput": {
            "hookEventName": PRICE_EVENT,
            "additionalContext": said,
        }
    }


CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """The carrier registers this module on the event the window reading arrives on.

    ⛔ The same shape two sibling hooks' checks have, and for the same reason: a
    carrier that stopped naming this script would leave every resumed session
    unreported with nothing saying so, and a pass that was handed no reading
    looks exactly like one that was handed an empty window.
    """
    try:
        loaded: object = json.loads(text)
    except ValueError as error:
        return [f"the carrier is not valid JSON ({error})"]
    registered = as_block(as_value(loaded))
    name = Path(__file__).name
    handlers = as_block(registered.get("hooks")).get(PRICE_EVENT)
    if not handlers:
        return [f"the carrier registers no handler for `{PRICE_EVENT}`"]
    # ⛔ Walked rather than searched as text, and the **subcommand** is what is
    # required rather than the script's name: every other subcommand here reads a
    # path it is handed, so a handler naming this module with none of them would
    # print a project's readings into every session instead of the one line this
    # event is for.
    arms = [
        as_list(arm.get("args"))
        for entry in as_blocks(handlers)
        for arm in as_blocks(entry.get("hooks"))
    ]
    calls = [args for args in arms if any(name in str(part) for part in args)]
    problems: list[str] = []
    if not calls:
        problems.append(f"no `{PRICE_EVENT}` handler calls `{name}`")
    elif not any("resume" in [str(part) for part in args] for args in calls):
        problems.append(
            f"the `{PRICE_EVENT}` handler calls `{name}` without the `resume` "
            "subcommand, so the event's own payload reaches no arm"
        )
    called = json.dumps(calls)
    if calls and "${CLAUDE_PLUGIN_ROOT}" not in called:
        problems.append(
            f"a `{PRICE_EVENT}` handler names this script by a path the plugin root does "
            "not expand — the handler must address it through `${CLAUDE_PLUGIN_ROOT}`"
        )
    return problems


def _config(cwd: str | None) -> config.Config | None:
    """The project's configuration, or None where there is none to read."""
    try:
        where = config.hook_root(cwd)
        if not config.configured(where):
            return None
        return config.load(where)
    except (config.ConfigError, OSError):
        return None


# --- what a person needs to choose the work ---------------------------------
#
# ⛔ Three blocks and the reply is made of them (§ 24): which items are in
# flight and who holds each, how far the iteration being worked in is and where
# each of its open items stands, and the next work that can actually be taken.
# None of them is one of the readings above. Those say whether the report can be
# believed; these are what a person starting a session acts on.
#
# ⛔ **And nothing else is in them** (#634): what was checked, why a reading went
# unread, an open value not shown and a candidate passed over are handed over
# under `record`, for the record the role keeps.
#
# ⛔ **Asked about the whole repository and never about the tree the session
# stands in.** `where` reads one tree, so a session standing on the default
# branch read *no item* off it while sibling trees held three, and that nothing
# was in flight was established only by calls a role improvised (#624).
#
# ⛔ **Each line is written here, in words a reader outside the procedure
# follows**, which is why the carrier renders them rather than the role: the
# suite holds the wording to that, and a line a role composed would be held by
# nothing.


class Answer(Protocol):
    """What the tracker port hands back for one operation."""

    @property
    def performed(self) -> bool: ...

    @property
    def detail(self) -> str: ...

    @property
    def result(self) -> object: ...


class Asks(Protocol):
    """What the opening asks of the tracker port."""

    def implements(self, operation: str, /) -> bool: ...

    def invoke(self, operation: str, *args: object, **kwargs: object) -> Answer: ...

    def current_in(self, grouping: str | None = None) -> Answer: ...

    def open_in(self, grouping: str | None = None) -> Answer: ...

    def items_in(self, grouping: str | None = None, *args: object,
                 **kwargs: object) -> Answer: ...

    def standing(self, role: str, item: Value) -> Block: ...

    def roles_before(self, role: str, item: object = None, /) -> list[str]: ...

    def differs_by_type(self) -> bool: ...

    def deploy_moves(self, role: str, item: object, /) -> str | None: ...

    def class_writer(
        self, role: str, item: object = None, paths: Sequence[str] | None = None, /,
    ) -> tuple[str | None, str | None, bool]: ...


class Change(TypedDict):
    """One open change on the host, by the branch it was opened from."""

    number: Value
    state: str
    url: Optional[str]


class Flight(TypedDict):
    """One item in flight: what it is, where its work is, and who holds it."""

    item: Optional[str]
    title: Optional[str]
    title_unread: Optional[str]
    branch: str
    change: Optional[Change]
    change_unread: bool
    working_copy: Optional[str]
    mine: bool
    landed: bool
    holder: str
    said: str
    unestablished: list[str]


class InFlight(TypedDict):
    """Every item in flight in one repository, and what was checked to say so."""

    root: str
    checked: list[str]
    unread: list[str]
    why: list[str]
    items: list[Flight]


class Stood(TypedDict):
    """One item of an iteration: where it stands, and what a start of it would stop on."""

    item: str
    title: Optional[str]
    status: Optional[str]
    role: Optional[str]
    started: bool
    stopped_by: list[str]
    blocked_by: list[str]
    blockers_read: bool
    owes: list[str]
    finishing: list[str]
    writer_unread: Optional[str]


class Owed(TypedDict):
    """What moves a landed item on, read off the writer its own class names (§ 4.2, § 33).

    `owes` is the deploy targets that move it; `finishing` the roles whose move is the
    procedure's own, the finishing role's after its merge and still unmade; `writer_unread`
    why the writer of a status several writers reach could not be read for it.
    """

    owes: list[str]
    finishing: list[str]
    writer_unread: Optional[str]


class Grouped(TypedDict):
    """One value of a grouping, with how far it is and where each open item stands."""

    grouping: str
    label: str
    value: str
    marked_current: bool
    stated: bool
    ordered: bool
    closed_value: bool
    shown: bool
    closed: Optional[int]
    done: Optional[int]
    bar: Optional[str]
    open: Optional[int]
    unplaced: int
    unplaced_items: list[str]
    landed: list[Stood]
    open_items: list[Stood]
    cut: bool
    due: Optional[str]
    unread: Optional[str]


class Iteration(TypedDict):
    """How far the current iteration is, or that it went unread and why."""

    values: list[Grouped]
    unread: list[str]
    why: list[str]


class Offered(TypedDict):
    """The item the ordering offers next, which a start would take."""

    item: Optional[str]
    title: Optional[str]
    title_unread: Optional[str]
    passed_over: list[str]
    unchecked: Optional[str]
    cut: bool
    unread: Optional[str]
    # The yielding labels the offered item carries, where nothing else was free (§ 5).
    yielded: list[str]


class Brief(TypedDict):
    """The opening of a load's reply, and what it was written from."""

    holds_an_item: bool
    in_flight: list[InFlight]
    iteration: Iteration
    plan: StatedPlan
    next: Optional[Offered]
    lines: list[str]
    unread: list[str]
    record: list[str]
    report: list[str]


class _ShortFlight(TypedDict):
    item: Optional[str]
    branch: str
    working_copy: Optional[str]
    mine: bool
    landed: bool
    holder: str
    unestablished: list[str]


class ShortFlight(_ShortFlight, total=False):
    """One item in flight as the short opening prints it: `said` where the holder needs it."""

    said: str


class ShortRoot(TypedDict):
    """The items in flight in one repository, as the short opening prints them."""

    root: str
    items: list[ShortFlight]


class Shortened(TypedDict):
    """What `brief --session` prints, the whole of it being kept at `detail`."""

    holds_an_item: bool
    in_flight: list[ShortRoot]
    lines: list[str]
    unread: list[str]
    detail: str
    report: list[str]


class Rooted(Protocol):
    """One code root of a project, as the opening reads it."""

    @property
    def code_root(self) -> str: ...


class Project(Protocol):
    """What the opening asks of a configuration."""

    @property
    def skills_root(self) -> str: ...

    @property
    def groupings(self) -> Mapping[str, Block]: ...

    @property
    def views(self) -> Mapping[str, Rooted]: ...

    def get(self, path: str, /) -> Value: ...


Titles = Callable[[str], "tuple[Optional[str], Optional[str]]"]
Changes = Callable[[str, str], "tuple[Optional[dict[str, Change]], Optional[str]]"]
Statuses = Callable[[str, str, str, Optional[str]], "carrier.Status"]
Occupants = Callable[[str], "Optional[list[tuple[int, str]]]"]
# Whether § 7 routes an item to the person: True, False, or None where it went unread.
Persons = Callable[[str], "Optional[bool]"]
Orderer = Callable[[str], "tuple[Optional[list[str]], str]"]
# What the change that closed one item touched: (its paths, why they went unread).
Paths = Callable[[object], "tuple[Optional[list[str]], Optional[str]]"]
# What a start of one item would stop on: (why the project's own checks hold it,
# in the opening's words, the open items it waits on, why that went unread).
Gate = Callable[[str], "tuple[list[str], list[str], Optional[str]]"]

# The holders an item in flight is reported under. ⛔ Stated here and nowhere
# else: the surface says the holder is the claim reading's and lists none, so a
# holder added here cannot fall out of step with a second list. `landed`,
# `starting` (§ 10's `provisional`) and `possibly_abandoned` (its
# `orphaned-candidate`) are the claim carrier's readings; the rest say where the
# session holding a claim is, or that there is no published claim to hold.
THIS_SESSION = "this_session"
ANOTHER_SESSION = "another_session"
HELD_ELSEWHERE = "held_elsewhere"
UNPUBLISHED = "unpublished"
STARTING = "starting"
POSSIBLY_ABANDONED = "possibly_abandoned"
# § 10 → The session holding a claim: the session that took the claim marked it ended, and the
# next session to go back to the tree takes it over.
HOLDER_ENDED = "ended"
# § 7's route to the person: a claim that would read `starting` or
# `possibly_abandoned` on an item the person writes by hand is theirs, and is put
# to nobody as an orphan.
PERSONS = "persons"
LANDED = "landed"
HOLDER_UNREAD = "unread"
# The holders a role acts on by their own sentence: asked again, put to the person, taken over
# by the next session, or said as unread (§ 24).
SAID_WHOLE = (STARTING, POSSIBLY_ABANDONED, HOLDER_ENDED, HOLDER_UNREAD)

# The status role a closed item stands in (§ 4.2).
TERMINAL = "terminal"

# The two writers of a status several writers reach that the brief tells apart (§ 4.2): the
# procedure's move is the finishing role's, and only the deploy's is a deploy owed (#749).
PROCEDURE = "procedure"
DEPLOY = "deploy"

# The readiness check that holds an item back by a label it carries (§ 5), which
# is how a project says an item is not a session's to start: reserved for a
# person, waiting on an answer, planned for later.
LABEL_CHECK = "label_absent"

# The name a project planning in one grouping gives it without writing one, where
# the opening says the grouping's `kind` instead.
ONE_GROUPING = "grouping"

# The readiness check that says which statuses a start accepts (§ 5), and the
# role it accepts where a project lists none.
STATE_CHECK = "state_is"
INITIAL = "initial"

# How many open values of a grouping one opening counts, how many items it asks
# the tracker what blocks, and how many of the ordering's candidates it reads
# before it says none of them is free. ⚠️ Each is a call to the tracker: a value
# past the bound is named as not counted, an item past it as not checked, and
# neither is ever said as empty or as free of blockers.
VALUES_COUNTED = 12
BLOCKERS_ASKED = 40
CANDIDATES_READ = 12

# § 40's record and the two `order` values that state an order between the
# values of its grouping, as the closing-out pass reads them.
A_GROUPING_RECORD = "grouping"
BY_TRACKER, BY_SEQUENCE = "tracker", "stated"

# How long one call to the host, one claim's reading, and every claim's reading
# together may take before what is left is reported unread. ⛔ A bound for
# `BASE_TIMEOUT`'s reason: the opening is the first thing a session reads, and a
# call that hangs is a session that never starts. ⚠️ A claim's reading is
# several calls the claim carrier makes with no bound of its own, so it is taken
# in a process of its own and that process is stopped at the bound -- with every
# git and host call it started, which a thread left running would not be. The
# tracker's calls are bounded where they are made, by each implementation, and
# the ordering's by its one runner.
HOST_TIMEOUT = 30.0
CLAIM_TIMEOUT = 60.0
CLAIMS_BUDGET = 180.0

# How many open changes one listing asks the host for. A listing that comes back
# this long is reported as cut, never as whole.
CHANGES_LISTED = 200

# The words the opening may not use of its own accord: the procedure's
# vocabulary, which a reader outside it does not hold (#624). ⛔ Held by the
# suite over every line `brief_lines` writes; a title or a branch the tracker
# holds is data and is quoted as it stands. ⛔ A reason another carrier worded
# never reaches a line: it goes to `unread`, and the line says in this module's
# own words what went unread.
PROCEDURE_WORDS = ("leg", "route", "tree", "carrier", "reading")

# The record a load keeps its own readings in, beside the plans, and how long a
# branch's records are kept once a newer one is written (§ 24).
RECORD_SUBDIR = "loads"
RECORD_DAYS = 30
# The whole of a session's opening, kept beside its record under the same name.
DETAIL_SUFFIX = ".brief.json"

# The verdicts a record's section opens with (§ 24).
VERDICTS = ("taken", "unavailable", "unanswered")


def named_item(item: str) -> str:
    """An item's identifier as a person writes it: a bare number takes the host's `#`."""
    return f"#{item}" if item.isdigit() else item


def item_of(branch: str, key: str | None = None) -> str | None:
    """The item a branch names: its number, or on a tracker that keys its items, its key.

    ⛔ **The key is the tracker's own and never guessed off the branch**: a leaf
    such as `add-2-things` has the shape of a key and names no item, so a keyed
    leaf is read only against the project key the tracker answered with.
    """
    numbered = carrier.item_in_branch(branch)
    if numbered is not None or not key:
        return numbered
    leaf = branch.rsplit("/", 1)[-1]
    lead = key + "-"
    if leaf[:len(lead)].casefold() != lead.casefold():
        return None
    rest = leaf[len(lead):]
    digits = re.match(r"[1-9]\d*(?=-|$)", rest)
    return f"{key}-{rest[:digits.end()]}" if digits else None


def project_key(skills_root: str | Path) -> str | None:
    """The key this project's tracker puts in front of an item's number, or None where it puts none."""
    try:
        named = carrier.tracker_identifier("1", skills_root=skills_root)
    except (carrier.ClaimError, config.ConfigError):
        return None
    match = carrier.KEYED_ITEM.match(named)
    return named.rsplit("-", 1)[0] if match else None


def _work_copies(
    root: str | Path, tree_dir: str | None,
) -> tuple[dict[str, str], list[str], str | None]:
    """(each branch a working copy here holds, the ones on no branch, why none could be listed)."""
    proc = _git(root, "worktree", "list", "--porcelain")
    if proc.returncode != 0:
        return {}, [], proc.stderr.strip() or "git listed no working copy"
    held: dict[str, str] = {}
    detached: list[str] = []
    main_tree: str | None = None
    path: str | None = None
    for line in proc.stdout.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):].strip()
            if main_tree is None:
                main_tree = path
        elif not path or not main_tree or not carrier.a_work_tree(path, main_tree, tree_dir):
            continue
        elif line.startswith("branch "):
            ref = line[len("branch "):].strip()
            if ref.startswith(carrier.REFS_PREFIX):
                held[ref[len(carrier.REFS_PREFIX):]] = path
        elif line.strip() == "detached" and path != main_tree:
            # ⛔ A working copy mid-rebase is on no branch, so it names no item --
            # and is somebody's work all the same, said rather than dropped.
            detached.append(path)
    return held, detached, None


def open_changes(root: str, remote: str) -> tuple[Optional[dict[str, Change]], Optional[str]]:
    """(every open change on the host by its branch, why they could not be read).

    ⛔ **Unread is never an empty list**: a repository with no remote, a remote
    that is not the code host, a client that is missing, a call that failed or
    ran out of time and a listing the host cut each come back as `None` with
    the reason. Whether a repository has a host at all is the caller's question.
    """
    import shutil  # noqa: PLC0415 -- only this arm looks for the host's client
    import subprocess  # noqa: PLC0415 -- and only this arm runs it

    url = carrier.remote_url(root, remote)
    if not url:
        return None, f"`{remote}` could not be read at {root!r}"
    slug = carrier.host_slug(url)
    if not slug:
        return None, f"`{remote}` is not the code host, so it lists no change"
    if not shutil.which("gh"):
        return None, "the host's own client is not installed here"
    try:
        proc = subprocess.run(
            ["gh", "pr", "list", "--repo", slug, "--state", "open", "--limit",
             str(CHANGES_LISTED), "--json", "number,headRefName,isDraft,url"],
            capture_output=True, text=True, check=False, timeout=HOST_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return None, f"the host did not answer within {HOST_TIMEOUT:.0f}s"
    except OSError as error:
        return None, f"the host's client could not be run ({error})"
    if proc.returncode != 0:
        # ⛔ A refusal for a rate limit is unread like any failure and named as one,
        # with the wait its answer states: never *did not answer*, which reads as a
        # call to make again at once.
        refused = throttle.reading(throttle.refused_text(proc.stdout, proc.stderr))
        if refused is not None:
            return None, throttle.noted("the host's list of open changes went unread", refused)
        return None, "the host did not answer"
    try:
        parsed: object = json.loads(proc.stdout or "[]")
    except ValueError:
        return None, "the host's answer did not parse"
    entries = as_blocks(as_value(parsed))
    if len(entries) >= CHANGES_LISTED:
        return None, f"the host holds at least {CHANGES_LISTED} open changes, and the list was cut"
    found: dict[str, Change] = {}
    for entry in entries:
        branch = as_text(entry.get("headRefName"))
        if branch:
            found[branch] = {
                "number": entry.get("number"),
                "state": "draft" if entry.get("isDraft") else "open",
                "url": as_text(entry.get("url")) or None,
            }
    return found, None


# Runs the host's client for `closing_paths`: (exit status, what it printed, what it refused with).
HostRun = Callable[[Sequence[str]], "tuple[int, str, str]"]


def _host_run(command: Sequence[str]) -> tuple[int, str, str]:
    """The host's client, run once and bounded; a client that could not run answers 127."""
    import shutil  # noqa: PLC0415 -- only this arm looks for the host's client
    import subprocess  # noqa: PLC0415 -- and only this arm runs it

    if not shutil.which(command[0]):
        return 127, "", "the host's own client is not installed here"
    try:
        proc = subprocess.run(list(command), capture_output=True, text=True, check=False,
                              timeout=HOST_TIMEOUT)
    except subprocess.TimeoutExpired:
        return 124, "", f"the host did not answer within {HOST_TIMEOUT:.0f}s"
    except OSError as error:
        return 127, "", f"the host's client could not be run ({error})"
    return proc.returncode, proc.stdout, proc.stderr


class Closes(Protocol):
    """What `closing_paths` asks of the tracker port: which change closed an item."""

    def implements(self, operation: str, /) -> bool: ...

    def invoke(self, operation: str, *args: object, **kwargs: object) -> Answer: ...


def closing_paths(tracker: Closes, repo: Optional[str], run: HostRun | None = None) -> Paths:
    """A reader of what the changes that closed one item touched, for § 4.2's class.

    The changes are the tracker's answer (`read_closing_change`), every merged
    reference it names, and their paths are the code host's. ⛔ **Unread is never
    no paths**: a tracker that cannot name the change, an item no merged change
    closed, a repository nobody states, a client that is missing and a host that
    refused or did not answer each come back as `None` with the reason. ⛔ **Paths
    of the changes it did read are not the item's** (§ 4.2), so one change unread
    leaves the whole answer unread. ⛔ **A refusal is held for every later item the
    same reader is asked about**, a rate limit's with the wait it names, and the
    host is not asked again in the same opening (#694's rule, held here).
    """
    running = run or _host_run
    refused: list[str] = []

    def read(item: object) -> tuple[Optional[list[str]], Optional[str]]:
        if refused:
            return None, refused[0]
        if not tracker.implements("read_closing_change"):
            return None, "this tracker cannot say which change closed it"
        answered = tracker.invoke("read_closing_change", str(item))
        if not answered.performed:
            return None, answered.detail
        answer = as_block(as_value(answered.result))
        references = as_blocks(answer.get("references")) or [answer]
        merged = [one.get("change") for one in references
                  if one.get("merged") and one.get("change") is not None]
        if not merged:
            return None, "no merged change closed it"
        if not repo:
            return None, "the repository its changes are in could not be read"
        touched: set[str] = set()
        for change in merged:
            code, out, err = running(["gh", "api", "--paginate",
                                      f"repos/{repo}/pulls/{change}/files?per_page=100",
                                      "--jq", ".[].filename"])
            if code != 0:
                missed = f"the files of change #{change} went unread"
                limited = throttle.reading(throttle.refused_text(out, err))
                refused.append(throttle.noted(missed, limited) if limited is not None
                               else f"{missed}: {err.strip() or 'the host did not answer'}")
                return None, refused[0]
            touched.update(line.strip() for line in out.splitlines() if line.strip())
        return sorted(touched), None

    return read


def _recorded_holder(working_copy: str) -> "holder.Verdict | None":
    """The holder record's reading of a working copy for this session, or None where it carries
    none or could not be read."""
    try:
        import holder  # noqa: PLC0415 -- the one reader of the holder record

        reading = holder.verdict_for_tree(working_copy, holder.identity(), take_over=False)
    except Exception:  # noqa: BLE001 -- an unread record leaves the other readings to answer
        return None
    return None if reading.kind == holder.FREE else reading


def _held_by(
    held: "carrier.Status", working_copy: str | None, change: Change | None,
    mine: bool, occupants: Occupants,
) -> tuple[str, str, list[str]]:
    """(the holder, what the opening says of it, what could not be established).

    ⛔ **Where the session is comes before whether the work landed**: a session
    standing in the working copy of an item whose change has merged still holds
    it, and one another session occupies is not *nobody's*.
    """
    live = held.liveness
    # ⚠️ Who published the claim and when is the holder record's, and nothing
    # here is worded from it, so what it could not establish is left with it.
    missing = list(live.unestablished) if live else []
    landed = live is not None and live.landed
    # ⛔ The holder record first, where the working copy carries one: it names the session that
    # took the claim, which neither the working directory nor the open-file table can (§ 10 → The
    # session holding a claim). A reading only: nothing is taken over here.
    if working_copy:
        recorded = _recorded_holder(working_copy)
        if recorded is not None:
            import holder  # noqa: PLC0415 -- the one reader of the holder record

            merged = "; its work is already merged" if landed else ""
            if recorded.kind == holder.HOLDS:
                return THIS_SESSION, f"held by this session{merged}", missing
            if recorded.kind == holder.OTHER:
                return ANOTHER_SESSION, (
                    f"held by another session on this machine ({holder.short(recorded.holder)})"
                    f"{merged}"), missing
            if recorded.kind == holder.ENDED:
                return HOLDER_ENDED, (
                    f"its session ({holder.short(recorded.holder)}) ended; the next session to go "
                    f"back to its working copy takes it over and says so{merged}"), missing
            if recorded.kind == holder.HANDED_OVER:
                return HOLDER_ENDED, (
                    f"its session ({holder.short(recorded.holder)}) handed it over; the next "
                    f"session to go back to its working copy takes it over and says so{merged}"
                    ), missing
            if recorded.kind == holder.GAVE_UP:
                return HOLDER_ENDED, (
                    "handed over by this session; the next session to go back to its working copy "
                    f"takes it over, and this one takes it back by entering it{merged}"), missing
            if recorded.kind == holder.CRASHED and not landed:
                return POSSIBLY_ABANDONED, (
                    f"possibly abandoned: session {holder.short(recorded.holder)} holds it and "
                    "recorded no end, and its lease is stale. Whether to take it over "
                    "(`holder.py adopt`) or leave it is yours to say"), missing
            if recorded.kind == holder.NO_IDENTITY:
                missing.append("which session holds it, this session carrying no readable "
                               "identity")
    if working_copy and mine:
        return THIS_SESSION, (
            "held by this session; its work is already merged" if landed
            else "held by this session"
        ), missing
    others: Optional[list[tuple[int, str]]] = []
    if working_copy:
        others = occupants(working_copy)
        if others is None:
            missing.append("whether another session is working in its working copy")
    if others:
        return ANOTHER_SESSION, (
            "held by another session on this machine; its work is already merged" if landed
            else "held by another session on this machine"
        ), missing
    if landed:
        return LANDED, "landed: its work is merged and nobody holds it", missing
    if not held.taken:
        if change is not None:
            return HELD_ELSEWHERE, (
                "its change is open from a branch this repository does not hold"
            ), missing
        return UNPUBLISHED, "on this machine only: no branch for it is published", missing
    if live is not None and live.live:
        why = (
            "its change is open" if change is not None
            else "its claim still shows work under way"
        )
        return HELD_ELSEWHERE, f"held, with no session on this machine found in it: {why}", missing
    if live is not None and live.provisional:
        return STARTING, "just claimed: another session is starting on it", missing
    return POSSIBLY_ABANDONED, (
        "possibly abandoned: it is claimed, and nothing found shows a session, unmerged work "
        "or an open change behind it. Whether it is still wanted is yours to say"
    ), missing


def _published(root: str, remote: str) -> list[str]:
    """Every branch in the namespace the claims live in, the host's listing held to a bound."""
    import subprocess  # noqa: PLC0415 -- only the bound's own exception is needed

    if not carrier.remote_url(root, remote):
        return [name for name, _sha in carrier.all_refs(root, remote)]
    try:
        proc = carrier.git(root, "ls-remote", "--heads", remote, check=False,
                           timeout=HOST_TIMEOUT)
    except subprocess.TimeoutExpired as late:
        raise carrier.ClaimError(
            f"`{remote}` did not answer within {HOST_TIMEOUT:.0f}s"
        ) from late
    if proc.returncode != 0:
        raise carrier.ClaimError(f"could not read `{remote}`: {proc.stderr.strip()}")
    found: list[str] = []
    for line in proc.stdout.splitlines():
        ref = line.partition("\t")[2].strip()
        if ref.startswith(carrier.REFS_PREFIX):
            found.append(ref[len(carrier.REFS_PREFIX):])
    return found


def status_block(held: "carrier.Status") -> Block:
    """A claim's reading as the `claim-reading` arm prints it."""
    live = held.liveness
    liveness: Block | None = None if live is None else {
        "live": live.live, "reason": live.reason, "landed": live.landed,
        "provisional": live.provisional, "unestablished": [*live.unestablished],
    }
    return {
        "taken": held.taken, "ref_sha": held.ref_sha, "local_only": held.local_only,
        "holder_unestablished": [*held.holder.unestablished], "liveness": liveness,
    }


def claim_reading(
    root: str, branch: str, remote: str, tree_dir: str | None,
    timeout: float = CLAIM_TIMEOUT,
) -> "carrier.Status":
    """One claim's reading, taken in a process of its own and stopped at the bound.

    ⛔ **Stopped, not abandoned**: the process is the leader of its own group, and
    the group is killed where the bound passes, so no fetch the reading started
    is still writing into the repository while the next claim is read or after
    the opening says what was fetched. A reading that did not come back is
    `ClaimError`, which the caller reports as unread.
    """
    import signal  # noqa: PLC0415 -- only the stop needs it
    import subprocess  # noqa: PLC0415 -- and only this arm starts a process

    command = [sys.executable, os.path.abspath(__file__), "claim-reading",
               "--repo-root", root, "--branch", branch, "--remote", remote]
    if tree_dir:
        command += ["--tree-dir", tree_dir]
    try:
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, start_new_session=True)
    except OSError as error:
        raise carrier.ClaimError(f"the claim's reading could not be started ({error})") from error
    try:
        printed, said = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as late:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()
        proc.communicate()
        raise carrier.ClaimError(
            f"the claim's reading did not come back within {timeout:.0f}s and was stopped"
        ) from late
    exited: int = proc.wait()
    if exited != 0:
        raise carrier.ClaimError(said.strip() or "the claim's reading failed")
    try:
        parsed: object = json.loads(printed)
    except ValueError as error:
        raise carrier.ClaimError("the claim's reading did not parse") from error
    held = as_block(as_value(parsed))
    stated = held.get("liveness")
    live = as_block(stated)
    return carrier.Status(
        taken=bool(held.get("taken")),
        ref_sha=as_text(held.get("ref_sha")) or None,
        holder=carrier.Holder(
            unestablished=[str(one) for one in as_list(held.get("holder_unestablished"))],
        ),
        liveness=None if stated is None else carrier.Liveness(
            bool(live.get("live")), as_text(live.get("reason")),
            landed=bool(live.get("landed")), provisional=bool(live.get("provisional")),
            unestablished=[str(one) for one in as_list(live.get("unestablished"))],
        ),
        local_only=bool(held.get("local_only")),
    )


def in_flight(
    root: str | Path, *, tree_dir: str | None = None, remote: str = REMOTE,
    prefixes: tuple[str, ...] = (), key: str | None = None, here: str | None = None,
    titles: Titles | None = None, changes: Changes | None = None,
    status: Statuses | None = None, occupants: Occupants | None = None,
    timeout: float = CLAIM_TIMEOUT, budget: float = CLAIMS_BUDGET,
    persons: Persons | None = None,
) -> InFlight:
    """Every item with a published claim, a working copy or an open change, in one repository.

    ⛔ **Across every tree and not only the one the session stands in**, and each
    one's holder is § 10's own claim reading, taken through the claim carrier
    rather than derived again here. ⛔ **A claim that could not be read is
    reported unread, never as free**: an entry whose status could not be asked
    stays in the list saying so, and a listing that failed is named under
    `unread` beside whatever the other two listings found.

    ⚠️ **The claim reading fetches**: it brings the commit a claim points at into
    the repository, and refreshes the remote-tracking ref of a base a claim
    recorded (§ 24 names this as the one exception to *nothing is fetched*).

    `unread` is worded here for a reader outside the procedure; `why` carries
    the reasons as whatever answered worded them. `prefixes` narrows the
    published branches to the ones a start would have named, and `key` is the
    project key a tracker that keys its items puts in a branch name. A branch an
    open change or a working copy holds is listed whatever it is called.
    """
    import time  # noqa: PLC0415 -- only the claims' shared budget reads a clock

    root = str(root)
    ask_occupants = occupants or carrier.foreign_occupants
    checked: list[str] = []
    unread: list[str] = []
    why: list[str] = []

    branches: list[str] = []
    hosted = bool(carrier.remote_url(root, remote))
    try:
        published = _published(root, remote)
    except carrier.ClaimError as error:
        published = []
        unread.append(f"the branches published on `{remote}` could not be listed")
        why.append(f"the branches published on `{remote}`: {error}")
    else:
        checked.append(
            f"the branches published on `{remote}`" if hosted else "the branches on this machine"
        )
    for name in published:
        if item_of(name, key) is None:
            continue
        if prefixes and not any(name.startswith(prefix + "/") for prefix in prefixes):
            continue
        branches.append(name)

    copies, detached, uncopied = _work_copies(root, tree_dir)
    if uncopied:
        unread.append("the working copies on this machine could not be listed")
        why.append(f"the working copies on this machine: {uncopied}")
    else:
        checked.append("the working copies on this machine")
    for path in detached:
        unread.append(
            f"the working copy at `{path}` is on no branch, so which item it holds went unread"
        )
    branches.extend(name for name in copies if item_of(name, key) is not None)

    opened: dict[str, Change] = {}
    changes_unread = False
    if not hosted and changes is None:
        checked.append("no host holds this repository, so there is no change to list")
    else:
        listed, unlisted = (changes or open_changes)(root, remote)
        if listed is None:
            changes_unread = True
            unread.append("the open changes could not be listed")
            why.append(f"the open changes: {unlisted}")
        else:
            opened = listed
            checked.append("the open changes on the host")
    branches.extend(opened)

    # ⛔ The session's own working copy is the innermost one it stands in, never every one it
    # stands below: an item's working copy is routinely nested under the main one, so a session
    # in it stands below both, and the main one's item is not this session's.
    around = [path for path in copies.values() if carrier.standing_in(path, here)]
    own: str | None = None
    for path in around:
        if own is None or len(os.path.realpath(path)) > len(os.path.realpath(own)):
            own = path

    items: list[Flight] = []
    until = time.monotonic() + budget
    for branch in sorted(set(branches)):
        item = item_of(branch, key)
        change = opened.get(branch)
        copy = copies.get(branch)
        mine = copy is not None and copy == own
        landed = False
        left = until - time.monotonic()
        try:
            if left <= 0:
                raise carrier.ClaimError(
                    f"the claims' readings together passed {budget:.0f}s, so this one was not taken"
                )
            held = (
                status(root, branch, remote, tree_dir) if status
                else claim_reading(root, branch, remote, tree_dir, min(timeout, left))
            )
        except carrier.ClaimError as error:
            # ⛔ Where the session stands is known on this machine, whatever the claim's
            # reading did: a session in its own item's working copy holds that item with
            # the host unreachable too.
            missing = [str(error)]
            holder, said = HOLDER_UNREAD, "who holds it could not be checked"
            if mine:
                holder, said = THIS_SESSION, "held by this session; its claim could not be checked"
        else:
            landed = held.liveness is not None and held.liveness.landed
            holder, said, missing = _held_by(held, copy, change, mine, ask_occupants)
            # ⛔ Asked only of a claim nothing shows work behind, and never in place of
            # the claim's own reading: an unread route keeps that reading (§ 7).
            if holder in (STARTING, POSSIBLY_ABANDONED) and item is not None and persons:
                theirs = persons(item)
                if theirs:
                    holder, said = PERSONS, (
                        "yours: you are writing it by hand, and nothing is committed to it yet"
                    )
                elif theirs is None:
                    missing.append("whether it is an item you write by hand")
            if missing and holder not in (THIS_SESSION, ANOTHER_SESSION):
                said += "; part of this could not be checked"
        title, untitled = (None, "no item is named in its branch") if item is None else (
            titles(item) if titles else (None, "the tracker was not asked")
        )
        items.append({
            "item": item, "title": title, "title_unread": None if title else untitled,
            "branch": branch, "change": change,
            "change_unread": changes_unread and change is None, "working_copy": copy,
            "mine": mine, "landed": landed,
            "holder": holder, "said": said, "unestablished": missing,
        })
    return {"root": root, "checked": checked, "unread": unread, "why": why, "items": items}


def persons_from(skills_root: str | Path) -> Persons:
    """Whether § 7 routes an item to the person, read off the item by the claim carrier."""

    def theirs(item: str) -> Optional[bool]:
        return carrier.route_of(item, skills_root=skills_root,
                                timeout=carrier.ROUTE_TIMEOUT_SECONDS).person

    return theirs


def titles_from(tracker: Asks | None, skills_root: str | Path) -> Titles:
    """An item's title as the tracker holds it, or why it went unread."""

    def titled(item: str) -> tuple[Optional[str], Optional[str]]:
        if tracker is None:
            return None, "the tracker could not be reached"
        if not tracker.implements("read_item"):
            return None, "this tracker cannot be asked for an item"
        try:
            named = carrier.tracker_identifier(item, skills_root=skills_root)
            answered = tracker.invoke("read_item", named)
        except (carrier.ClaimError, config.ConfigError) as error:
            return None, str(error)
        if not answered.performed:
            return None, answered.detail
        held = as_block(as_value(answered.result))
        for key in ("title", "summary", "name"):
            text = as_text(held.get(key)) or as_text(as_block(held.get("fields")).get(key))
            if text.strip():
                return text.strip(), None
        return None, "the tracker's answer carries no title"

    return titled


def label_checks(readiness: Value) -> list[tuple[str, str]]:
    """(label, the project's own stop) for each check of § 5's list that holds an item by a label.

    ⛔ **Read off the project's list and never stated here**: which label means
    *a person writes this one* is the project's, and so are the words for it.
    """
    found: list[tuple[str, str]] = []
    for entry in as_blocks(readiness):
        label = as_text(entry.get("label")).strip()
        if entry.get("check") == LABEL_CHECK and label:
            found.append((label, as_text(entry.get("stop")).strip()))
    return found


def yielding_labels(readiness: Value) -> list[str]:
    """The labels of § 5's list stated to yield once their grouping is exhausted."""
    return [as_text(entry.get("label")).strip() for entry in as_blocks(readiness)
            if entry.get("check") == LABEL_CHECK and as_text(entry.get("label")).strip()
            and entry.get(config.YIELDS_KEY) == config.YIELDS_EXHAUSTED]


def startable_roles(readiness: Value) -> tuple[str, ...]:
    """The status roles a start accepts: § 5's `state_is` roles, or the first one where none is listed."""
    found: list[str] = []
    for entry in as_blocks(readiness):
        if entry.get("check") == STATE_CHECK:
            found.extend(str(role) for role in as_list(entry.get("roles")) if role)
    return tuple(found) or (INITIAL,)


def blocker_bar(readiness: Value) -> str:
    """The status role a blocker clears at: § 5's `no_open_blockers` `clears_at`, else terminal.

    ⛔ **One bar for every reader** -- the start gate, the progress listing, the
    plan's candidates and the yields reading each take it from here, so a listing
    and a start never disagree about the same item. The configuration reader
    refuses two entries stating different bars and a role no status list maps.
    """
    for entry in as_blocks(readiness):
        if (entry.get("check") == config.BLOCKERS_CHECK
                and as_text(entry.get(config.CLEARS_AT_KEY))):
            return as_text(entry.get(config.CLEARS_AT_KEY))
    return TERMINAL


def _forms(item: str) -> set[str]:
    """An identifier in each form a claim and a tracker may carry it in: the key, and its number."""
    keyed = carrier.KEYED_ITEM.match(item.lstrip("#"))
    return {item.lstrip("#"), str(keyed.group(1))} if keyed else {item.lstrip("#")}


def _held_for(stopped_by: Sequence[str], started: bool, status: Optional[str]) -> list[str]:
    """Why a start would stop on an item, in the opening's words; empty where nothing holds it."""
    reasons = [f"held back by `{label}`" for label in stopped_by]
    if started:
        reasons.append(f"already in `{status}`" if status else "already started")
    return reasons


def blockers_of(
    tracker: Asks, item: str, repo: str | None = None, clears_at: str = TERMINAL,
) -> tuple[list[str], Optional[str]]:
    """(the open items `item` waits on, why they went unread).

    ⛔ **Asked of the port's own `read_blockers`**, which is what § 5's blocker
    check reads, and never read off an item's body. ⛔ **A blocker is cleared
    only by having reached the project's bar**: `clears_at`, the role § 5's
    `no_open_blockers` states (`blocker_bar`), terminal where it states none --
    a status at or past that role's, or closed with its work done. One closed
    without its work -- not planned, a duplicate -- still blocks at any bar,
    since what the dependent waits on was never produced; and one whose
    standing could not be placed is counted as open, an unplaced blocker read
    as landed being an item offered that a start would refuse. A blocker held
    in another repository than `repo` is named with its repository.
    """
    if not tracker.implements("read_blockers"):
        return [], "this tracker cannot be asked what blocks an item"
    try:
        answered = tracker.invoke("read_blockers", item)
    except (carrier.ClaimError, config.ConfigError) as error:
        return [], str(error)
    if not answered.performed:
        return [], answered.detail
    waiting: list[str] = []
    for one in as_blocks(as_block(as_value(answered.result)).get("blockers")):
        try:
            stood = tracker.standing(clears_at, one)
        except config.ConfigError as error:
            return [], str(error)
        if not stood.get("dropped") and (stood.get("reached") or stood.get("closed")):
            continue
        named = str(stood.get("item"))
        abroad = as_text(stood.get("repo"))
        if abroad and repo and abroad.casefold() != repo.casefold():
            named = f"{abroad}#{named}"
        waiting.append(named)
    return waiting, None


def _label_of(name: str, block: Block) -> str:
    """What the opening calls a grouping: its own name, or its kind where it was given none."""
    word = name
    if name == ONE_GROUPING:
        word = as_text(block.get("kind")) or name
    word = word.replace("_", " ").strip()
    return word[:1].upper() + word[1:]


def _counted(
    tracker: Asks, grouping: str, value: str, due: Value = None, *, current: bool = False,
    stated: bool = False, label: str = "", checks: Sequence[tuple[str, str]] = (),
    startable: Sequence[str] = (INITIAL,),
) -> Grouped:
    """One grouping value: its closed and open counts, and where each open item stands.

    ⛔ **Closed is the host's own fact and the last status is another**, on a
    tracker that keeps both: an item whose issue is closed while its status is
    short of the last one is counted closed and listed under `landed`, never
    folded into either count in silence (#634). One the host closed without its
    work is counted closed and owes nothing. ⛔ **An open item nothing here
    places is named under `unplaced_items`**, never counted out of the open ones
    in silence, and one whose status is past the ones a start accepts carries
    `started`, so it is never said as free.
    """
    counted: Grouped = {
        "grouping": grouping, "label": label or grouping, "value": value,
        "marked_current": current, "stated": stated, "ordered": False,
        "closed_value": False, "shown": False,
        "closed": None, "done": None, "bar": None, "open": None, "unplaced": 0,
        "unplaced_items": [], "landed": [], "open_items": [], "cut": False,
        "due": str(due)[:10] if due else None, "unread": None,
    }
    if not tracker.implements("grouping_items"):
        counted["unread"] = "this tracker cannot list what it holds"
        return counted
    try:
        answered = tracker.items_in(grouping, value)
    except config.ConfigError as error:
        counted["unread"] = str(error)
        return counted
    if not answered.performed:
        counted["unread"] = answered.detail
        return counted
    result = as_value(answered.result)
    listing = as_block(result) if isinstance(result, dict) else {}
    held = as_list(listing.get("items")) if isinstance(result, dict) else as_list(result)
    # The value's own state where its read states one: what passes over a closed value
    # the ordering record's sequence names, with the open listing unread (#640).
    counted["closed_value"] = (as_text(listing.get("state")) or "").lower() == "closed"
    closed = done = 0
    bars: set[str] = set()
    for entry in held:
        try:
            stood = tracker.standing(TERMINAL, entry)
        except config.ConfigError as error:
            counted["unread"] = str(error)
            return counted
        # ⛔ One word only where every item is judged against the same one: under a workflow
        # per item type the bar is each type's own, and a set mixing them names none (§ 4.2).
        bars.add(as_text(stood.get("bar")) or "")
        counted["bar"] = next(iter(bars - {""}), None) if len(bars - {""}) == 1 else None
        reached = stood.get("reached")
        if reached is None:
            # ⛔ An open item nothing here places is still an open item: named, and
            # never the reason a value reads *nothing open*.
            counted["unplaced"] += 1
            if not stood.get("closed"):
                counted["unplaced_items"].append(str(stood.get("item")))
            continue
        carried = [str(one) for one in as_list(stood.get("labels"))]
        role = as_text(stood.get("role")) or None
        one: Stood = {
            "item": str(stood.get("item")), "title": as_text(stood.get("title")) or None,
            "status": as_text(stood.get("status")) or None, "role": role,
            "started": role is not None and role not in startable,
            "stopped_by": [name for name, _stop in checks if name in carried],
            "blocked_by": [], "blockers_read": False, "owes": [], "finishing": [],
            "writer_unread": None,
        }
        if reached:
            closed += 1
            done += 1
        elif stood.get("closed"):
            closed += 1
            # ⛔ Closed without its work -- not planned, a duplicate -- owes nothing.
            if not stood.get("dropped"):
                counted["landed"].append(one)
        else:
            counted["open_items"].append(one)
    counted["closed"] = closed
    counted["done"] = done
    counted["open"] = len(counted["open_items"])
    # ⛔ A listing the tracker cut is a count of at least that many, and says so.
    counted["cut"] = bool(listing.get("at_limit"))
    return counted


def ordered_groupings(record: Value) -> dict[str, Block]:
    """The grouping whose values § 40's record states an order between, keyed by its name.

    Empty for a record kept in a document, for one stating no order, and for a
    project with no record: each of those leaves the closed-items reading
    unchanged.
    """
    held = as_block(record)
    if held.get("carrier") != A_GROUPING_RECORD or held.get("order") not in (
            BY_TRACKER, BY_SEQUENCE):
        return {}
    name = as_text(held.get("grouping"))
    return {name: held} if name else {}


def in_the_order(
    listed: Sequence[Block], undated: Sequence[Block], record: Block, *, cut: bool = False,
) -> tuple[list[Block] | None, str]:
    """`(the open values in the order the record states, why not)` for one grouping.

    The order is § 40's, read the way the closing-out pass reads it: ⛔ **the
    tracker's own order wins wherever it places every open value**, which is the
    listing `open_groupings` answered with no value under `unplaced`, and read
    whole: ⛔ a listing the tracker `cut` is one nobody read whole and orders
    nothing. Otherwise, under `order: stated`, the open values by their place in
    `sequence`, a value matched by its value or its name regardless of case (§ 40:
    one grouping spelt two ways is one grouping), and the open ones the sequence
    leaves out after them in the listing's order. A sequence value the listing does
    not hold open -- closed, or not held at all -- is passed over. ⛔ **Never a sort
    of the names.** Under `order: tracker` there is then no order, and the reason
    is returned in its place.
    """
    if not undated and not cut:
        return list(listed), ""
    if record.get("order") != BY_SEQUENCE:
        if cut:
            return None, ("the tracker cut its listing of open values, so its order was not "
                          "read whole, and `order: tracker` reads no other")
        return None, (
            "the tracker places " + ", ".join(
                repr(as_text(one.get("name")) or str(one.get("value"))) for one in undated)
            + " nowhere in its order, and `order: tracker` reads no other"
        )
    sequence = [str(one).casefold() for one in as_list(record.get("sequence"))]

    def place(one: Block) -> int:
        names = {str(one.get("value")).casefold(), (as_text(one.get("name")) or "").casefold()}
        return next((at for at, value in enumerate(sequence) if value in names), len(sequence))

    return sorted(listed, key=place), ""


def iteration(
    groupings: Mapping[str, Block], tracker: Asks | None, *,
    stated: Mapping[str, str] | None = None, every: bool = False,
    checks: Sequence[tuple[str, str]] = (), asked: int = BLOCKERS_ASKED,
    startable: Sequence[str] = (INITIAL,), repo: str | None = None,
    most: int = VALUES_COUNTED, ordered: Mapping[str, Block] | None = None,
    clears_at: str = TERMINAL,
) -> Iteration:
    """How far the iteration the person is working in is, and where each open item stands.

    Which value that is, per grouping:

    * the one named on the invocation (`stated`), where the project's tracker
      marks none current (§ 4.8's `current: stated`);
    * the one the tracker marks, under `discoverable`;
    * with neither, where the project's ordering record states an order between
      this grouping's values (`ordered`, § 40's `order`), the open values are
      counted in that order and the first is shown (#640);
    * with none of those, **every** open value is counted and the ones holding
      closed items are shown -- the first listed where none holds any. ⛔ A value
      with closed items is never dropped for one with none (#634): the
      tracker's listing order is not the order work is done in.

    A value counted and not shown carries `shown: False`, and `every` shows them
    all, under either `current`. ⛔ **At most `most` open values are counted**,
    each being a call to the tracker, and the rest are named as not counted.
    ⛔ **Unread is said and never rounded to *no iteration***: a project
    planning in no grouping, a tracker that lists none and a call that did not
    go through are each a line saying which. `unread` is worded here for a
    reader outside the procedure, and `why` carries the reason as the port
    worded it.

    What blocks an open item is asked for the shown values only, `asked` items
    at most; an item past that carries `blockers_read: False`.
    """
    found: Iteration = {"values": [], "unread": [], "why": []}
    if not groupings:
        found["unread"].append("this project plans its items in no iteration")
        return found
    if tracker is None:
        found["unread"].append("the tracker could not be reached")
        return found
    named = dict(stated or {})
    for name, block in sorted(groupings.items()):
        label = _label_of(name, block)
        try:
            given = named.get(name)
            if given is None and block.get("current") == "discoverable" and tracker.implements(
                    "read_current_grouping"):
                answered = tracker.current_in(name)
                marked = as_block(as_value(answered.result)) if answered.performed else {}
                if not answered.performed:
                    found["unread"].append(f"the current {name}: the tracker did not answer")
                    found["why"].append(f"the current {name}: {answered.detail}")
                elif marked.get("value") is None:
                    found["unread"].append(
                        f"the current {name}: the tracker marks none, or more than one"
                    )
                    found["why"].append(
                        f"the current {name}: {as_text(marked.get('ask')) or 'none is marked'}"
                    )
                else:
                    shown = as_text(marked.get("name")) or str(marked.get("value"))
                    counted = _counted(
                        tracker, name, str(marked.get("value")),
                        marked.get("due") or marked.get("end") or marked.get("endDate"),
                        current=True, label=label, checks=checks, startable=startable,
                    )
                    counted["value"] = shown
                    counted["shown"] = True
                    found["values"].append(counted)
                    if every and tracker.implements("open_groupings"):
                        beside = tracker.open_in(name)
                        if not beside.performed:
                            found["unread"].append(
                                f"the open {name} values: the tracker did not answer")
                            found["why"].append(f"the open {name} values: {beside.detail}")
                            continue
                        also = as_block(as_value(beside.result))
                        rest = [one for one in [*as_blocks(also.get("open")),
                                                *as_blocks(also.get("unplaced"))]
                                if str(one.get("value")) != str(marked.get("value"))]
                        for one in rest[:most]:
                            beside_it = _counted(tracker, name, str(one.get("value")),
                                                 one.get("due"), label=label, checks=checks,
                                                 startable=startable)
                            beside_it["value"] = as_text(one.get("name")) or beside_it["value"]
                            beside_it["shown"] = True
                            found["values"].append(beside_it)
                        if rest[most:]:
                            found["unread"].append(
                                f"{len(rest[most:])} more open {name} value(s), not counted")
                continue
            values: list[Block] = []
            undated: list[Block] = []
            cut_listing = False
            record = as_block((ordered or {}).get(name))
            sequence = [str(one) for one in as_list(record.get("sequence"))] if (
                record.get("order") == BY_SEQUENCE) else []
            # ⛔ Under a stated sequence the order needs no listing, as the closing-out
            # pass reads it (§ 40): each value the sequence names is read on its own.
            by_sequence_alone = given is None and bool(sequence)
            listing_read = False
            if tracker.implements("open_groupings"):
                listed = tracker.open_in(name)
                if listed.performed:
                    listing_read = True
                    held = as_block(as_value(listed.result))
                    undated = as_blocks(held.get("unplaced"))
                    values = [*as_blocks(held.get("open")), *undated]
                    if held.get("at_limit"):
                        cut_listing = True
                        found["unread"].append(f"the open {name} values: the tracker cut its list")
                elif given is None:
                    found["unread"].append(f"the open {name} values: the tracker did not answer")
                    found["why"].append(f"the open {name} values: {listed.detail}")
                    if not by_sequence_alone:
                        continue
            elif given is None and not by_sequence_alone:
                found["unread"].append(
                    f"the current {name}: this tracker marks none and lists none"
                )
                continue
            ranked: list[Block] | None = None
            if given is None and not listing_read and by_sequence_alone:
                found["unread"].append(
                    f"which {name} values are open: the ordering record's sequence was read "
                    "in its place, and a value whose own read says it is closed is passed over"
                )
                ranked = values = [{"value": one} for one in sequence]
            elif given is None and name in (ordered or {}):
                ranked, missed = in_the_order(values, undated, record, cut=cut_listing)
                if ranked is None:
                    found["unread"].append(f"the order between the {name} values: {missed}")
                else:
                    values = ranked
            if given is not None:
                # ⛔ Counted whether or not the tracker lists it as open: the value is
                # the person's statement, and one they name is the one reported.
                matching = [one for one in values
                            if given in (str(one.get("value")), as_text(one.get("name")))]
                first = matching[0] if matching else {}
                counted = _counted(
                    tracker, name, str(first.get("value") or given), first.get("due"),
                    stated=True, label=label, checks=checks, startable=startable,
                )
                counted["value"] = as_text(first.get("name")) or given
                counted["shown"] = True
                found["values"].append(counted)
                values = [one for one in values if one not in matching] if every else []
            elif not values:
                found["unread"].append(f"the current {name}: the tracker holds none open")
                continue
            others: list[Grouped] = []
            for one in values[:most]:
                counted = _counted(tracker, name, str(one.get("value")), one.get("due"),
                                   label=label, checks=checks, startable=startable)
                counted["value"] = as_text(one.get("name")) or counted["value"]
                others.append(counted)
            if values[most:]:
                # ⛔ Named, never dropped: a value past the bound may be the one in
                # progress, and the opening says it did not look.
                uncounted = [as_text(one.get("name")) or str(one.get("value"))
                             for one in values[most:]]
                found["unread"].append(
                    f"{len(uncounted)} more open {name} value(s), not counted: "
                    f"{', '.join(uncounted)}"
                )
            if given is None and ranked is not None:
                # ⛔ The order the record states, and never the closed counts: a later value
                # holding a landed item is still later (#640). A value whose own read says it
                # is closed is not an open one, whatever named it.
                for other in others:
                    other["ordered"] = True
                still_open = [other for other in others if not other["closed_value"]]
                for other in (still_open if every else still_open[:1]):
                    other["shown"] = True
            elif given is None:
                under_way = [other for other in others if other["closed"]]
                for other in (others if every else under_way or others[:1]):
                    other["shown"] = True
            elif every:
                for other in others:
                    other["shown"] = True
            found["values"].extend(others)
        except config.ConfigError as error:
            found["unread"].append(f"the current {name}: the tracker could not be asked")
            found["why"].append(f"the current {name}: {error}")
    left = asked
    for reported in found["values"]:
        if not reported["shown"]:
            continue
        for stood in reported["open_items"]:
            if left <= 0:
                break
            left -= 1
            waiting, unread = blockers_of(tracker, stood["item"], repo, clears_at)
            if unread is None:
                stood["blocked_by"], stood["blockers_read"] = waiting, True
            else:
                found["why"].append(f"what blocks {named_item(stood['item'])}: {unread}")
    return found


def read_ordering(skills_root: str) -> tuple[Optional[list[str]], str]:
    """The project's ordering through its one runner (§ 12), or why it went unread."""
    import plan_first  # noqa: PLC0415 -- the start's own reader of the ordering

    return plan_first.read_ordering(skills_root)


def next_offered(
    skills_root: str | Path, flights: list[Flight], *, titles: Titles | None = None,
    orderer: Orderer | None = None, gate: Gate | None = None,
    read: int = CANDIDATES_READ, namer: Callable[[str], str] | None = None,
    yielding: Sequence[str] = (),
) -> Offered:
    """The item the ordering offers next that can actually be taken.

    ⛔ **Reported and never taken** (§ 24): naming it is a report, and claiming it
    is the starting role's act. ⛔ **Read and never re-derived** (§ 12): the
    first candidate the ordering printed that nothing in flight names, the
    claims being the ones `in_flight` already read. A candidate somebody holds
    is passed over, and so is one whose work has already merged: it is not open
    work, whatever the ordering still lists.

    ⛔ **A candidate a start would stop on is passed over too** (#634): one
    carrying a label the project's own checks hold an item back by, one already
    past the statuses a start accepts, and one waiting on an open item. An ordering offers and does not gate, so its first
    line is routinely an item nobody can start. Where what holds a candidate
    could not be read it is offered with `unchecked` saying so, never as free;
    and past `read` candidates the answer is `cut`, never a longer wait.
    `namer` names each item passed over, where a reader shows them with titles.

    ⛔ **A candidate held only by labels that yield** (§ 5, `yielding`) is passed
    over while anything later is free, and offered once nothing is, with
    `yielded` naming them: the start's own reading of its grouping decides.
    """
    naming = namer or named_item
    offered: Offered = {
        "item": None, "title": None, "title_unread": None, "passed_over": [],
        "unchecked": None, "cut": False, "unread": None, "yielded": [],
    }
    fallback: Optional[tuple[str, list[str], Optional[str]]] = None
    candidates, why = (orderer or read_ordering)(str(skills_root))
    if candidates is None:
        offered["unread"] = why
        return offered
    held: dict[str, Flight] = {}
    for flight in flights:
        named = flight["item"]
        if named is None:
            continue
        held.setdefault(named, flight)
        keyed = carrier.KEYED_ITEM.match(named)
        if keyed:
            held.setdefault(str(keyed.group(1)), flight)
    asked = 0
    for candidate in candidates:
        bare = candidate.lstrip("#")
        match = carrier.KEYED_ITEM.match(bare)
        holder = held.get(bare) or (held.get(str(match.group(1))) if match else None)
        if holder is not None:
            offered["passed_over"].append(f"{naming(bare)} ({holder['said']})")
            continue
        if gate is not None:
            if asked >= read:
                offered["cut"] = True
                return offered
            asked += 1
            stopped, waiting, unread = gate(bare)
            only = [label for label in yielding if f"held back by `{label}`" in stopped]
            if stopped and not waiting and len(only) == len(stopped) and fallback is None:
                # ⚠️ A label that held it stopped the reading before its blockers were asked.
                fallback = (bare, only,
                            unread or "what blocks it was not read while a label held it")
            if stopped:
                offered["passed_over"].append(f"{naming(bare)} ({'; '.join(stopped)})")
                continue
            if waiting:
                offered["passed_over"].append(
                    f"{naming(bare)} (blocked by "
                    f"{', '.join(naming(one) for one in waiting)})"
                )
                continue
            offered["unchecked"] = unread
        return _offer(offered, bare, titles)
    if fallback is not None:
        bare, offered["yielded"], offered["unchecked"] = fallback
        offered["passed_over"] = [one for one in offered["passed_over"]
                                  if not one.startswith(f"{naming(bare)} (")]
        return _offer(offered, bare, titles)
    return offered


def _offer(offered: Offered, bare: str, titles: Titles | None) -> Offered:
    """`offered` naming `bare` as the item, with its title read where a reader is handed."""
    offered["item"] = bare
    if titles:
        offered["title"], offered["title_unread"] = titles(bare)
    else:
        offered["title_unread"] = "the tracker was not asked"
    return offered


def _named(item: Optional[str], title: Optional[str]) -> str:
    """An item as the opening names it: its identifier and its title, quoted as the tracker holds it."""
    if item is None:
        return "No item named"
    if title:
        return f'{named_item(item)} "{title}"'
    return f"{named_item(item)} (its title went unread)"


def _listed(items: Sequence[str]) -> str:
    """Identifiers in a line: commas, and an *and* before the last where there are several."""
    if len(items) < 3:
        return " and ".join(items)
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def _deploys(owes: Sequence[str]) -> str:
    """The deploy a landed item still owes, by the targets that move it on."""
    marks = [f"`{name}`" for name in owes]
    return f"a {marks[0]} deploy" if len(marks) == 1 else f"a deploy to {' or '.join(marks)}"


def _moved_to(role: str, bar: str) -> str:
    """The status a procedure's move puts a landed item in: its bar where that is the last one."""
    return bar if role == TERMINAL else f"its `{role}` status"


def _value_named(value: Grouped) -> str:
    """A grouping value as the opening names it: `Version 0.2`, and `Sprint 4` said once."""
    label, named = value["label"], value["value"]
    return named if named.casefold().startswith(label.casefold()) else f"{label} {named}"


def _progress_lines(
    value: Grouped, under_way: set[str], stops: Mapping[str, str],
) -> list[str]:
    """One iteration's block: closed over total, then the open items by who can take them."""
    lines = [f"**{_value_named(value)} progress**"]
    if value["unread"]:
        lines.append("- Its items went unread.")
        return lines
    closed, done = value["closed"] or 0, value["done"] or 0
    total = closed + (value["open"] or 0) + value["unplaced"]
    share = (200 * closed + total) // (2 * total) if total else 0
    first = f"- {closed} of {total} items closed ({share}%)"
    if done != closed and value["bar"]:
        first += f", {done} of them `{value['bar']}`"
    if value["cut"]:
        first += " (at least: the tracker cut its list)"
    if value["due"]:
        first += f"; due {value['due']}"
    lines.append(first + ".")
    opened = value["open_items"]
    adrift = [named_item(item) for item in value.get("unplaced_items", [])]
    if value["unplaced"]:
        # ⛔ Named where they are open: an item nothing here places is not *nothing open*.
        lines.append(
            f"- {value['unplaced']} in a state nothing here maps"
            + (f", open: {_listed(adrift)}." if adrift else ".")
        )
    if not opened:
        if not adrift:
            lines.append("- Nothing open.")
        return lines
    words: dict[str, int] = {}
    for one in opened:
        if one["status"]:
            words[one["status"]] = words.get(one["status"], 0) + 1
    standing = ""
    if len(words) == 1 and sum(words.values()) == len(opened):
        standing = f", all `{next(iter(words))}`"
    elif words:
        standing = ", " + ", ".join(f"{count} `{word}`" for word, count in words.items())
    lines.append(f"- {len(opened)} open{standing}:")
    # ⛔ Each open item is in exactly one group, the first that holds it: already
    # started, held back by the project's own rule, free, blocked, not checked.
    # ⛔ Started is an item in flight names it, in either form a claim and a
    # tracker carry an identifier in, or a status past the ones a start accepts.
    def begun(one: Stood) -> bool:
        return bool(_forms(one["item"]) & under_way) or bool(one.get("started"))

    rest = [one for one in opened if not begun(one)]
    going = [
        named_item(one["item"]) + (
            f" (`{one['status']}`)" if one.get("started") and one["status"] else "")
        for one in opened if begun(one)
    ]
    if going:
        lines.append(f"  - {len(going)} already started: {_listed(going)}.")
    for label, stop in stops.items():
        marked = [named_item(one["item"]) for one in rest if label in one["stopped_by"]]
        rest = [one for one in rest if label not in one["stopped_by"]]
        if marked:
            # ⚠️ The stop is the project's own sentence, quoted as it stands.
            said = f" (\"{stop.replace(chr(34), chr(39))}\")" if stop else ""
            lines.append(f"  - {len(marked)} held back by `{label}`{said}: {_listed(marked)}.")
    free = [named_item(one["item"]) for one in rest
            if one["blockers_read"] and not one["blocked_by"]]
    if free:
        lines.append(f"  - {len(free)} free to start: {_listed(free)}.")
    blocked = [
        f"{named_item(one['item'])} by {_listed([named_item(by) for by in one['blocked_by']])}"
        for one in rest if one["blocked_by"]
    ]
    if blocked:
        lines.append(f"  - {len(blocked)} blocked: {_listed(blocked)}.")
    unchecked = [named_item(one["item"]) for one in rest if not one["blockers_read"]]
    if unchecked:
        lines.append(
            f"  - {len(unchecked)} not checked for what blocks them: {_listed(unchecked)}."
        )
    return lines


def brief_lines(
    flights: list[InFlight], iterated: Iteration, stated: StatedPlan,
    offered: Offered | None, *, questions: Sequence[str] = (),
    stops: Mapping[str, str] | None = None,
) -> list[str]:
    """The opening of a load's reply: in flight, the iteration's progress, then the next work.

    ⛔ Three blocks in that order and nothing else (#634), in words a reader
    outside the procedure follows -- the suite holds every line this writes to
    `PROCEDURE_WORDS`. ⛔ So no reason another carrier worded is written into a
    line, and neither is what was checked, a value not shown or a candidate
    passed over: `brief` hands those over under `record`. A line says that
    something went unread only where that changes what the block answers.
    """
    shown = [value for value in iterated["values"] if value["shown"]]
    landed = [(value, one) for value in shown for one in value["landed"]]
    lines: list[str] = ["**In flight**"]
    several = len(flights) > 1
    under_way: set[str] = set()
    for flight in flights:
        lead = f"In `{flight['root']}`: " if several else ""
        if not flight["items"]:
            # ⛔ *Nothing in progress* is said only where every listing was read.
            lines.append(
                f"- {lead}Nothing was found in progress, and not everything could be checked."
                if flight["unread"] else f"- {lead}Nothing in progress."
            )
        for one in flight["items"]:
            if one["item"] and not one["landed"]:
                under_way.update(_forms(one["item"]))
            change = one["change"]
            where = (
                f"change #{change['number']} {change['state']}" if change is not None
                else "merged" if one["landed"]
                else "its change went unread" if one["change_unread"]
                else "no change opened"
            )
            lines.append(
                f"- {lead}{_named(one['item'], one['title'])} — branch "
                f"`{one['branch']}`, {where} — {one['said']}"
            )
    for value, behind in landed:
        # ⛔ Closed on the host and short of the last status is work still owed,
        # so it is in flight and never folded into *closed* (#634).
        bar = f"`{value['bar']}`" if value["bar"] else "finished"
        said = [f"it needs {_deploys(behind['owes'])}"] if behind["owes"] else []
        # ⛔ A move the procedure makes is never said as a deploy owed (#749).
        said.extend(
            f"its move to {_moved_to(role, bar)} is the finishing role's, after its merge, "
            "and was not made" for role in behind["finishing"]
        )
        if behind["writer_unread"] and not said:
            said.append("which writer moves it on went unread")
        owed = "; ".join(said) or (
            f"it is still in `{behind['status']}`" if behind["status"]
            else "its status went unread"
        )
        lines.append(
            f"- {_named(behind['item'], behind['title'])} is closed but not {bar}; {owed}."
        )

    for value in shown:
        lines.extend(_progress_lines(value, under_way, stops or {}))
    if not shown:
        lines.append("**Iteration progress**")
    # ⛔ Said whether or not another grouping was shown: a grouping whose value
    # went unread, a listing the tracker cut and a value past the bound each
    # change what the block answers.
    lines.extend(f"- Went unread: {missed}." for missed in iterated["unread"])

    lines.append("**Next work**")
    entries: list[list[str]] = []
    for value, behind in landed:
        named = _named(behind["item"], behind["title"])
        bar = f"`{value['bar']}`" if value["bar"] else "finished"
        need = _deploys(behind["owes"]) if behind["owes"] else ""
        entries.extend(
            [f"Make the finishing role's move of {named} to {_moved_to(role, bar)}: what its "
             "change touched is the procedure's to move, so no deploy will."]
            for role in behind["finishing"]
        )
        if need or not behind["finishing"]:
            entries.append([
                f"{need[:1].upper()}{need[1:]}, which {named} needs to be {bar}." if need
                else f"Move {named} on to {bar}: it is closed and not there yet."
            ])
    entries.extend([f"A question the last save left open: {asked}"] for asked in questions)
    plan = stated["plan"]
    if plan is None and stated["spent"]:
        # A spent plan reads as none: one line names it, and the order's item fills the entry.
        entries.append([stated["spent"]])
    if stated["unestablished"]:
        entries.append(["The plan you stated went unread. That is not *no plan*."])
    elif plan is not None:
        where = (
            f"for the project as a whole, on `{stated['stated_on']}`"
            if stated["from_checkout"] else f"on `{stated['stated_on']}`"
        )
        earlier = plan["replaced"]
        replaced = f"; it replaced one stated {earlier['stated']}" if earlier else ""
        confirmed = plan.get("confirmed")
        stands = f" (you said it still stands {confirmed['said']})" if confirmed else ""
        entries.append([
            f"The plan you stated {plan['stated']}{stands}, {where}{replaced}:",
            *(f"   {number}. {step}" for number, step in enumerate(plan["steps"], 1)),
        ])
    elif offered is not None:
        if offered["unread"]:
            entries.append(["The next item in the project's order went unread."])
        elif offered["cut"]:
            entries.append([
                "None of the first items in the project's order is free to start; "
                "the rest were not checked."
            ])
        elif offered["item"] is None:
            entries.append(["The project's order offers no item that is free to start."])
        else:
            doubt = (
                " Whether anything holds it back could not be checked."
                if offered["unchecked"] else ""
            )
            yielded = (
                f" It carries {', '.join(f'`{one}`' for one in offered['yielded'])}, "
                "which yields where nothing else in its grouping is takeable: nothing else in "
                "the order was, and the start reads its grouping before it takes it."
                if offered["yielded"] else ""
            )
            entries.append([
                f"{_named(offered['item'], offered['title'])} — the next item in the "
                f"project's order that is free to start. Nothing was started.{doubt}{yielded}"
            ])
    for number, entry in enumerate(entries, 1):
        lines.append(f"{number}. {entry[0]}")
        lines.extend(entry[1:])
    return lines


def record_path(root: str | Path, session: str) -> str | None:
    """Where one session's load on this branch keeps its readings, or None where git cannot say.

    Beside the plans, in the git directory every tree of the repository shares:
    no tree shows it, no commit carries it, and it needs no artifact store
    (§ 24). ⛔ **One per session and never one per branch**: sessions opening on
    the default branch are the ordinary case, and a file per branch let one
    session's record replace another's while each reply pointed at the path.
    """
    plan = save.plan_path(str(root))
    slug = "".join(one if one.isalnum() or one in "._-" else "_" for one in session)
    if plan is None or not slug.strip("._"):
        return None
    held = Path(plan)
    # ⛔ A directory per branch, so no file name of one branch can be matched by another's.
    return str(held.parent.parent / RECORD_SUBDIR / held.stem / f"{slug}.md")


def _written(path: str, text: str) -> None:
    """Write one file beside the plans, whole or not at all."""
    import tempfile  # noqa: PLC0415 -- only a write needs a scratch file

    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    handle_no, partial = tempfile.mkstemp(dir=folder, suffix=".partial")
    try:
        with os.fdopen(handle_no, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(partial, path)
    except OSError:
        Path(partial).unlink(missing_ok=True)
        raise


def detail_path(root: str | Path, session: str) -> str | None:
    """Where the whole of one session's opening is kept, beside its record, or None."""
    path = record_path(root, session)
    return None if path is None else path[: -len(".md")] + DETAIL_SUFFIX


def shortened(answer: Brief, path: str) -> Shortened:
    """What `brief` prints once its whole answer is kept at `path` (§ 24).

    ⛔ **Nothing the role acts on is left in the file alone**: the lines, what
    went unread, whether the session holds an item, and each holder with what it
    could not establish are printed. A holder that is asked again, put to the
    person or said as unread carries its sentence too.
    """
    flights: list[ShortRoot] = []
    for flight in answer["in_flight"]:
        items: list[ShortFlight] = []
        for one in flight["items"]:
            brief_one: ShortFlight = {
                "item": one["item"], "branch": one["branch"],
                "working_copy": one["working_copy"], "mine": one["mine"],
                "landed": one["landed"], "holder": one["holder"],
                "unestablished": one["unestablished"],
            }
            if one["holder"] in SAID_WHOLE:
                brief_one["said"] = one["said"]
            items.append(brief_one)
        flights.append({"root": flight["root"], "items": items})
    first, _recorded, *rest = answer["report"]
    return {
        "holds_an_item": answer["holds_an_item"],
        "in_flight": flights,
        "lines": answer["lines"],
        "unread": answer["unread"],
        "detail": path,
        "report": [
            first,
            "The whole of what the opening read is kept at `detail`, for the thirty days the "
            "record is: each value counted, the plan, the candidate offered and those passed "
            "over, what was checked. The record names that path and copies none of it; it is "
            "opened where the person asks (§ 24).",
            *rest,
        ],
    }


def keep_detail(root: str | Path, session: str, answer: Brief) -> Brief | Shortened:
    """Keep the opening whole and hand back the short form, or the whole where it was not kept."""
    path = detail_path(root, session)
    why = "git places no repository and branch here, or the session names nothing"
    if path is not None:
        try:
            _written(path, json.dumps(answer, indent=2, ensure_ascii=False) + "\n")
            return shortened(answer, path)
        except OSError as error:
            why = f"the file could not be written ({error.strerror or type(error).__name__})"
    # ⛔ A detail nobody kept is printed, never dropped with a path that holds nothing.
    whole = answer.copy()
    whole["unread"] = [*answer["unread"], f"the opening's detail was not kept: {why}"]
    return whole


def record_form() -> str:
    """The form a load's record is held to: one section per reading, in the procedure's order."""
    return "\n\n".join(
        f"## {name}\n\n<{' | '.join(VERDICTS)}>: <what it found, or what is absent>"
        for name in ORDER
    ) + "\n"


def record(root: str | Path, text: str, session: str) -> tuple[str | None, list[str]]:
    """(where the record was written, what refused it).

    ⛔ **The role's half of what a load writes**, beside the detail `keep_detail` writes, and both
    are to the repository's own git directory and to no tree (§ 24). ⛔ **A reading with no verdict
    is refused rather than recorded**: every reading is still taken, and a record with a section
    missing, blank or left as the form printed it reads to the next person as a reading that found
    nothing. A record of the same branch written more than `RECORD_DAYS` days ago is removed, and
    so is a detail that old, and no other file is.
    """
    import time  # noqa: PLC0415 -- only the removal of old ones reads a clock

    sections: dict[str, str] = {}
    current: str | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip().strip("`")
            sections.setdefault(current, "")
        elif current is not None:
            sections[current] += line + "\n"
    problems: list[str] = []
    for name in ORDER:
        body = sections.get(name, "").strip()
        opening = body.lower().lstrip("*_` ")
        if name not in sections:
            problems.append(f"no `## {name}` section")
        elif not body:
            problems.append(f"the `## {name}` section is empty")
        elif not opening.startswith(VERDICTS):
            problems.append(
                f"the `## {name}` section does not open with its verdict "
                f"({', '.join(VERDICTS)})"
            )
    if problems:
        return None, problems
    path = record_path(root, session)
    if path is None:
        return None, [f"git places no repository and branch at {str(root)!r}, or the session "
                      f"{session!r} names nothing, so the record has nowhere to go"]
    _written(path, text if text.endswith("\n") else text + "\n")
    oldest = time.time() - RECORD_DAYS * 86400
    own = (path, detail_path(root, session))
    folder = Path(path).parent
    for one in [*folder.glob("*.md"), *folder.glob(f"*{DETAIL_SUFFIX}")]:
        if str(one) not in own and _mtime(one) < oldest:
            one.unlink(missing_ok=True)
    return path, []


def moved_on_by(
    configuration: Project, tracker: Asks | None, role: Optional[str], item: object = None,
    paths: Paths | None = None,
) -> Owed:
    """What moves an item on from the status role it stands in (§ 33, § 4.2).

    A target that advances items to a role past this one. ⛔ **The position is
    asked of the port**, which alone reads the status ladder (§ 4.2); what is
    read here is each target's own `advances`. No target where the project states
    none, which is an answer and not a failure. ⛔ Where a workflow per item type
    is stated, the ladder and the writer are the item's own type's: a target is
    named only where its deploy moves this item there (§ 4.2).

    ⛔ **Where the status a target advances to states several writers, the item's
    own class decides whether the deploy is its writer at all** (#749): `paths`
    reads what the item's closing change touched, and is asked only for such a
    status. A target is named only where the writer, one stated or the class's, is
    the deploy; a terminal status the procedure writes is the finishing role's
    move, unmade, under `finishing`; and a change that could not be read is
    `writer_unread`, never a deploy.
    """
    owed: Owed = {"owes": [], "finishing": [], "writer_unread": None}
    if tracker is None or not role:
        return owed
    typed = item is not None and tracker.differs_by_type()
    read: tuple[Optional[list[str]], Optional[str]] | None = None
    for target in as_blocks(configuration.get("deploy")):
        advances, name = as_text(target.get("advances")), as_text(target.get("name"))
        if not advances or not name:
            continue
        if typed and tracker.deploy_moves(advances, item) is not None:
            continue
        if role not in tracker.roles_before(advances, item if typed else None):
            continue
        writer, why, classed = tracker.class_writer(advances, item if typed else None)
        if classed:
            if read is None:
                read = paths(item) if paths is not None else (
                    None, "nothing here reads the change that closed it")
            touched, unread = read
            if touched is None:
                owed["writer_unread"] = unread
                continue
            writer, why, _classed = tracker.class_writer(
                advances, item if typed else None, touched)
            if writer is None:
                owed["writer_unread"] = why
                continue
        # ⛔ Only the terminal move is the finishing role's (`--after-merge` reads no other), and
        # a status nobody but another writer reaches names no deploy either (#749).
        if writer == PROCEDURE and advances == TERMINAL:
            if advances not in owed["finishing"]:
                owed["finishing"].append(advances)
            continue
        if writer != DEPLOY:
            continue
        owed["owes"].append(name)
    return owed


def gate_from(
    tracker: Asks | None, skills_root: str | Path, checks: Sequence[tuple[str, str]],
    known: Mapping[str, Stood], *, startable: Sequence[str] = (INITIAL,),
    repo: str | None = None, clears_at: str = TERMINAL,
) -> Gate:
    """What a start of one item would stop on, from what the iteration already read or the tracker."""
    by_form: dict[str, Stood] = {}
    for stood in known.values():
        for form in _forms(stood["item"]):
            by_form.setdefault(form, stood)

    def gate(item: str) -> tuple[list[str], list[str], Optional[str]]:
        seen = next((by_form[form] for form in _forms(item) if form in by_form), None)
        if seen is not None:
            held = _held_for(seen["stopped_by"], seen["started"], seen["status"])
            if held or seen["blockers_read"]:
                return held, seen["blocked_by"], None
        if tracker is None:
            return [], [], "the tracker could not be reached"
        try:
            named = carrier.tracker_identifier(item, skills_root=skills_root)
            if seen is None:
                if not tracker.implements("read_item"):
                    return [], [], "this tracker cannot be asked for an item"
                answered = tracker.invoke("read_item", named)
                if not answered.performed:
                    return [], [], answered.detail
                read = tracker.standing(TERMINAL, as_value(answered.result))
                carried = [str(one) for one in as_list(read.get("labels"))]
                role = as_text(read.get("role")) or None
                held = _held_for(
                    [label for label, _stop in checks if label in carried],
                    role is not None and role not in startable,
                    as_text(read.get("status")) or None,
                )
                if held:
                    return held, [], None
        except (carrier.ClaimError, config.ConfigError) as error:
            return [], [], str(error)
        waiting, unread = blockers_of(tracker, named, repo, clears_at)
        return [], waiting, unread

    return gate


def own_repo(configuration: Project) -> str | None:
    """Which repository this is, for a blocker held in another.

    ⚠️ One root's own remote, and none where the project carries several.
    """
    views = configuration.views
    if len(views) != 1:
        return None
    return carrier.host_slug(
        carrier.remote_url(next(iter(views.values())).code_root, REMOTE) or "") or None


def brief(
    configuration: Project, *, tracker: Asks | None = None, here: str | None = None,
    changes: Changes | None = None, orderer: Orderer | None = None,
    titles: Titles | None = None, occupants: Occupants | None = None,
    stated_values: Mapping[str, str] | None = None, every: bool = False,
    questions: Sequence[str] = (), paths: Paths | None = None,
) -> Brief:
    """What a person needs to choose the work, for every code root this project carries.

    `stated_values` is the current value of a grouping as the invocation named
    it, `every` shows the open values the opening would leave out, and
    `questions` are the ones the last save left open, in its own words: the
    save's artifact is the role's to find and read, so they arrive here.
    `paths` reads what a landed item's closing change touched, asked only where a
    status several writers reach decides what it owes, and the host's by default.
    """
    views = configuration.views
    tree_dir = as_text(configuration.get("branch_model.tree_dir")) or None
    stated_prefixes = as_block(configuration.get("work_item.type_branch_prefix"))
    prefixes = tuple(sorted({str(value) for value in stated_prefixes.values() if value}))
    titled = titles or titles_from(tracker, configuration.skills_root)
    key = project_key(configuration.skills_root)
    checks = label_checks(configuration.get("readiness"))
    startable = startable_roles(configuration.get("readiness"))
    bar = blocker_bar(configuration.get("readiness"))
    repo = own_repo(configuration)
    flights = [
        in_flight(view.code_root, tree_dir=tree_dir, prefixes=prefixes, key=key, here=here,
                  titles=titled, changes=changes, occupants=occupants,
                  persons=persons_from(configuration.skills_root))
        for view in views.values()
    ]
    iterated = iteration(configuration.groupings, tracker, stated=stated_values, every=every,
                         checks=checks, startable=startable, repo=repo, clears_at=bar,
                         ordered=ordered_groupings({
                             # ⛔ Key by key: the block holds a private key (`dir`), and the
                             # reader refuses a read of the block whole for that reason (§ 28).
                             key: configuration.get(f"ordering.record.{key}")
                             for key in ("carrier", "grouping", "order", "sequence")}))
    known: dict[str, Stood] = {}
    # ⛔ One reader for the whole opening, so a refusal it met is held for the next item.
    read_paths = paths if paths is not None or tracker is None else closing_paths(tracker, repo)
    for value in iterated["values"]:
        for landed in value["landed"]:
            owed = moved_on_by(
                configuration, tracker, landed["role"], landed["item"], read_paths)
            landed["owes"] = owed["owes"]
            landed["finishing"] = owed["finishing"]
            landed["writer_unread"] = owed["writer_unread"]
        for waiting_one in value["open_items"]:
            known.setdefault(waiting_one["item"], waiting_one)
    plan_root = (
        configuration.skills_root if len(views) != 1 else next(iter(views.values())).code_root
    )
    stated = plan_reading(plan_root, skills_root=configuration.skills_root)
    everything = [one for flight in flights for one in flight["items"]]
    offered = (
        next_offered(configuration.skills_root, everything, titles=titled, orderer=orderer,
                     gate=gate_from(tracker, configuration.skills_root, checks, known,
                                    startable=startable, repo=repo, clears_at=bar),
                     yielding=yielding_labels(configuration.get("readiness")))
        if stated["plan"] is None and not stated["unestablished"] else None
    )
    holds = any(one["mine"] for one in everything)
    # ⛔ Everything the opening could not establish, with the reason as whatever
    # answered worded it: the lines say what went unread in plain words, and
    # this is where the role reads why.
    unread: list[str] = []
    for flight in flights:
        unread.extend(flight["why"])
        unread.extend(missed for missed in flight["unread"] if "on no branch" in missed)
        for one in flight["items"]:
            named = named_item(one["item"]) if one["item"] else f"`{one['branch']}`"
            if one["title_unread"] and one["item"]:
                unread.append(f"the title of {named}: {one['title_unread']}")
            unread.extend(f"who holds {named}: {missed}" for missed in one["unestablished"])
    unread.extend(iterated["why"])
    unread.extend(
        missed for missed in iterated["unread"]
        if not any(reason.startswith(missed.split(":", 1)[0]) for reason in iterated["why"])
    )
    unread.extend(
        f"the items of {one['grouping']} {one['value']}: {one['unread']}"
        for one in iterated["values"] if one["unread"]
    )
    unread.extend(
        f"which writer moves {named_item(landed['item'])} on: {landed['writer_unread']}"
        for one in iterated["values"] for landed in one["landed"] if landed["writer_unread"]
    )
    if stated["unestablished"]:
        unread.append(f"the plan: {stated['unestablished']}")
    if offered is not None and offered["unread"]:
        unread.append(f"the next item in the project's order: {offered['unread']}")
    if offered is not None and offered["item"] and offered["title_unread"]:
        unread.append(f"the title of {named_item(offered['item'])}: {offered['title_unread']}")
    if offered is not None and offered["item"] and offered["unchecked"]:
        unread.append(
            f"what holds {named_item(offered['item'])} back: {offered['unchecked']}"
        )
    # ⛔ What the opening read and does not say: the record's, and the reply's
    # only where the person asks (#634).
    kept: list[str] = []
    for flight in flights:
        kept.append(
            f"checked for work in progress in `{flight['root']}`: "
            f"{', '.join(flight['checked']) or 'nothing'}"
        )
        kept.extend(f"not checked in `{flight['root']}`: {missed}" for missed in flight["unread"])
    led: set[str] = set()
    for value in iterated["values"]:
        named = _value_named(value)
        if value["shown"] and value["ordered"] and not value["stated"]:
            if value["grouping"] in led:
                kept.append(
                    f"{named} was shown because every open value was asked for, in the order "
                    "the project's ordering record states"
                )
            else:
                led.add(value["grouping"])
                kept.append(
                    f"{named} was reported because it is the first open one in the order the "
                    "project's ordering record states: the tracker marks none current and none "
                    "was named on the invocation"
                )
        elif value["shown"] and not value["stated"] and not value["marked_current"]:
            kept.append(
                f"{named} was reported because it holds closed items or is the first open one: "
                "the tracker marks none current and none was named on the invocation"
            )
        elif not value["shown"]:
            kept.append(
                f"{named} is open and was not shown: its items went unread" if value["unread"]
                else f"{named} is open and was not shown: {value['closed']} closed, "
                     f"{value['open']} open"
            )
    if offered is not None and offered["passed_over"]:
        kept.append(
            f"passed over in the project's order, not free: {'; '.join(offered['passed_over'])}"
        )
    kept.extend(f"unread: {missed}" for missed in unread)
    said = [
        "The reply is `lines`, as they stand, and a request for a go on the next work; with no "
        "position statement, since this session holds no item and there is none to name (§ 24)."
        if not holds else
        "This session holds an item, so the reply opens with the position statement; `lines` "
        "follow it, and then a request for a go on the next work (§ 24).",
        "Every entry of `record` goes in the record with the other readings, and none of them "
        "in the reply: what was checked, what went unread and why, an open value not shown, a "
        "candidate passed over. One reaches the reply only where it changes what the person "
        "does next, and the lines already say what went unread wherever it changes what a "
        "block answers (§ 24).",
        "The claims were read through the claim carrier, which fetches the commit each claim "
        "points at and refreshes the base a claim recorded: nothing else was fetched (§ 24).",
    ]
    if any(value["shown"] and value["ordered"] and not value["stated"]
           for value in iterated["values"]):
        said.append(
            "No current value was named for a grouping whose tracker marks none, so every open "
            "one was shown, as asked, in the order the ordering record states (§ 24)."
            if every else
            "No current value was named for a grouping whose tracker marks none, so the first "
            "open one in the order the ordering record states was reported. Where the person is "
            "working in another, ask again with `--grouping-value`; `--all-values` shows every "
            "open one (§ 24)."
        )
    elif any(value["shown"] and not value["stated"] and not value["marked_current"]
             for value in iterated["values"]):
        said.append(
            "No current value was named for a grouping whose tracker marks none, so the "
            "one holding closed items was reported. Where the person is working in another, "
            "ask again with `--grouping-value`; `--all-values` shows every open one (§ 24)."
        )
    return {
        "holds_an_item": holds,
        "in_flight": flights,
        "iteration": iterated,
        "plan": stated,
        "next": offered,
        "lines": brief_lines(
            flights, iterated, stated, offered, questions=questions,
            stops={label: stop for label, stop in checks},
        ),
        "unread": unread,
        "record": kept,
        "report": said,
    }


# --- the self-test ---------------------------------------------------------


def _snapshot(root: str | Path) -> dict[str, tuple[int, str]]:
    """Every path under a root, by (size, digest). The writes-nothing assertion.

    ⛔ On the bytes and not on a modification time: a file rewritten with its own
    contents is not a file this module left alone, and a stat-based snapshot
    would call a rewritten one changed and a same-second one unchanged.

    ⛔ **Directories are in it**, which is not where this started: a snapshot of
    files alone passes a module that created an empty directory, and creating the
    store a reading could not find is exactly the shape that would. Found by
    planting that write and watching the general arm stay green while only the
    one named assertion beside it reddened.

    ⛔ **And every other kind of entry is in it too** — a symlink, a socket, a
    fifo — for the same reason one step over: a snapshot that recorded files and
    directories alone stayed green against a planted symlink, which is a write
    like any other. Found by review on this change, reproduced by compiling a
    mutant that plants one.
    """
    import hashlib  # noqa: PLC0415 -- the one arm that needs a digest

    found: dict[str, tuple[int, str]] = {}
    for path in sorted(Path(root).rglob("*")):
        # ⛔ The symlink arm first: a link to a directory answers `is_dir()`, and
        # a dangling one answers neither, which is how it went unrecorded.
        if path.is_symlink():
            found[str(path.relative_to(root)) + "@"] = (0, f"a link to {os.readlink(path)}")
            continue
        if path.is_dir():
            found[str(path.relative_to(root)) + "/"] = (0, "a directory")
            continue
        if path.is_file():
            try:
                blob = path.read_bytes()
            except OSError:
                continue
            found[str(path.relative_to(root))] = (
                len(blob), hashlib.sha256(blob).hexdigest()
            )
            continue
        # Anything else that exists -- a socket, a fifo, a device -- recorded as
        # being there at all, which is the whole of what this assertion needs.
        found[str(path.relative_to(root)) + "?"] = (0, "an entry of another kind")
    return found


# The one path a read of a working tree may legitimately touch: git's own stat
# cache. ⛔ Named rather than tolerated generally, so a module that wrote
# anything else would redden.
GITS_OWN = {".git/index"}


def _a_world(where: Path, branch: str = "feature/31-a-branch") -> tuple[str, str]:
    """(a bare repository standing in for the host, a clone on a branch of its own).

    Real repositories and no stand-in: what is in question is what git says about
    a position, and a fake would assert the fake's own idea of one.
    """
    import subprocess  # noqa: PLC0415 -- the fixture's own git, not the module's

    def run(*args: str, root: Path | None = None) -> None:
        proc = subprocess.run(
            ["git", *(["-C", str(root)] if root else []), *args],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise AssertionError(
                f"the fixture's `git {' '.join(args)}` failed: "
                f"{proc.stderr.strip() or proc.stdout.strip()}"
            )

    where = where.resolve()
    origin = where / "origin.git"
    run("init", "--quiet", "--bare", "--initial-branch=main", str(origin))
    tree = where / "a-tree"
    run("clone", "--quiet", str(origin), str(tree))
    for key, value in (("user.email", "a@tree"), ("user.name", "A Tree")):
        run("config", key, value, root=tree)
    (tree / "base.txt").write_text("a line\n", encoding="utf-8")
    run("add", "base.txt", root=tree)
    run("commit", "--quiet", "-m", "add base.txt", root=tree)
    run("branch", "-M", "main", root=tree)
    run("push", "--quiet", "origin", "main", root=tree)
    run("checkout", "--quiet", "-b", branch, root=tree)
    return str(origin), str(tree)


def _a_commit(root: str, name: str, text: str = "a line\n") -> None:
    import subprocess  # noqa: PLC0415 -- the fixture's own git

    (Path(root) / name).write_text(text, encoding="utf-8")
    for args in (["add", name], ["commit", "--quiet", "-m", f"add {name}"]):
        proc = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError(f"the fixture could not commit {name}: {proc.stderr.strip()}")


def _a_transcript(path: Path, records: list[Block]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")


def _a_call(name: str, field: str, where: str, **rest: Value) -> Block:
    return {
        "type": "assistant",
        "message": {"role": "assistant", "content": [
            {"type": "tool_use", "name": name, "input": {field: where, **rest}},
        ]},
    }


def _a_turn(kind: str, text: str) -> Block:
    return {"type": kind, "message": {"role": kind, "content": [{"type": "text", "text": text}]}}


def _a_boundary(dropped: int = 600000) -> list[Block]:
    return [
        {"type": "system", "subtype": BOUNDARY_TYPE, "compactMetadata": {
            "trigger": "manual", "preTokens": 617688, "postTokens": 14285,
            "cumulativeDroppedTokens": dropped,
        }},
        {"type": "user", SUMMARY_FLAG: True, "message": {
            "role": "user", "content": "This session is being continued from a previous…",
        }},
    ]


def _a_payload(source: str = "resume", fields: Block | None = None) -> Block:
    return {"hook_event_name": PRICE_EVENT, "cwd": ".", "source": source, **(fields or {})}


def _a_carrier(registered: Block) -> str:
    return json.dumps(registered)


def _a_project_without_the_role(where: Path) -> Path:
    """A project that states a whole configuration and maps no restoring role.

    ⛔ Built from a shipped example rather than from a few keys written here: the
    reader refuses an incomplete configuration before it ever looks at
    `carriers`, so a hand-written fixture asserts the refusal instead of the
    arm. ⚠️ And the example is **read for its own sake** — an example that began
    mapping this role would redden this arm rather than passing it, which is the
    direction that fails safe.
    """
    root = where / "maps-no-restoring-role"
    stated = root / config.CONFIG_PATH
    stated.parent.mkdir(parents=True, exist_ok=True)
    example = sorted(Path(config.EXAMPLES).glob("*.yaml"))[0]
    stated.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
    return root


def procedure_words_in(lines: list[str]) -> list[str]:
    """The procedure's own words a line of the opening uses, quoted spans left out.

    What sits between backticks or double quotes is the tracker's or git's --
    a branch, a title -- and is data the opening quotes as it stands.
    """
    found: list[str] = []
    for line in lines:
        bare = re.sub(r"`[^`]*`|\"[^\"]*\"", " ", line).lower()
        found.extend(
            f"{word!r} in {line!r}" for word in PROCEDURE_WORDS
            if re.search(rf"\b{word}s?\b", bare)
        )
    return found


class _AnAnswer:
    """What `_ATracker` hands back for one operation."""

    def __init__(self, result: object, performed: bool = True, detail: str = "") -> None:
        self.performed = performed
        self.detail = detail
        self.result = result


# The fake tracker's status roles, in order.
_LADDER = ["initial", "in_flight", "code_landed", "deployed", "accepted", "terminal"]


class _ATracker:
    """A tracker port answering what the opening asks, from what a case plants in it."""

    def __init__(self, operations: set[str], *, current: object = None, listed: object = None,
                 held: dict[str, list[Value]] | None = None, fails: str = "",
                 cut: bool = False, blockers: dict[str, list[Value]] | None = None,
                 labels: dict[str, list[Value]] | None = None,
                 words: dict[str, str] | None = None) -> None:
        self.blockers = blockers or {}
        self.labels = labels or {}
        self.words = words or {}
        self.counted: list[str] = []
        self.operations = operations
        self.current = current
        self.listed = listed
        self.held = held or {}
        self.fails = fails
        self.cut = cut

    def implements(self, operation: str, /) -> bool:
        return operation in self.operations

    def invoke(self, operation: str, *args: object, **kwargs: object) -> _AnAnswer:
        if operation == "read_blockers":
            if self.fails == "blockers":
                return _AnAnswer(None, performed=False, detail="the host said no")
            return _AnAnswer({"blockers": self.blockers.get(str(args[0]), [])})
        return _AnAnswer({"title": f"the title of {args[0]}", "number": args[0],
                          "state": "open", "status": self.words.get(str(args[0]), "Todo"),
                          "labels": self.labels.get(str(args[0]), [])})

    def current_in(self, grouping: str | None = None) -> _AnAnswer:
        if self.fails:
            return _AnAnswer(None, performed=False, detail=self.fails)
        return _AnAnswer(self.current)

    def open_in(self, grouping: str | None = None) -> _AnAnswer:
        return _AnAnswer(self.listed)

    def items_in(self, grouping: str | None = None, *args: object,
                 **kwargs: object) -> _AnAnswer:
        self.counted.append(str(args[0]))
        return _AnAnswer({"items": self.held.get(str(args[0]), []), "at_limit": self.cut})

    def standing(self, role: str, item: Value) -> Block:
        held = as_block(item)
        state = as_text(held.get("state"))
        word = as_text(held.get("status")) or state
        ladder = {"open": "initial", "Todo": "initial", "In Progress": "in_flight",
                  "Merged": "code_landed", "Published": "deployed", "Accepted": "accepted",
                  "closed": "terminal",
                  "Done": "terminal"}
        return {
            "item": held.get("number") or held.get("key"), "title": held.get("title"),
            "status": word if word in ladder else None, "role": ladder.get(word),
            "bar": "Done",
            # Judged against the role asked, on the same order `roles_before` reads.
            "reached": (_LADDER.index(ladder[word]) >= _LADDER.index(role)
                        if word in ladder and role in _LADDER else None),
            "closed": state == "closed" if state else None,
            "dropped": state == "closed"
            and as_text(held.get("state_reason")) in ("not_planned", "duplicate"),
            "repo": held.get("repo"),
            "labels": [as_block(one).get("name") for one in as_list(held.get("labels"))],
        }

    def roles_before(self, role: str, item: object = None, /) -> list[str]:
        return _LADDER[: _LADDER.index(role)] if role in _LADDER else []

    def differs_by_type(self) -> bool:
        return False

    def deploy_moves(self, role: str, item: object, /) -> str | None:
        return None

    def class_writer(
        self, role: str, item: object = None, paths: Sequence[str] | None = None, /,
    ) -> tuple[str | None, str | None, bool]:
        return "deploy", None, False


class _ARoot:
    """One code root of `_AProject`."""

    def __init__(self, code_root: str) -> None:
        self.code_root = code_root


class _AProject:
    """A configuration answering what `brief` asks: one code root, and what a case states."""

    def __init__(self, root: str, stated: dict[str, Value],
                 groupings: dict[str, Block] | None = None) -> None:
        self.skills_root = root
        self.groupings: dict[str, Block] = groupings or {}
        self.views: dict[str, _ARoot] = {"code": _ARoot(root)}
        self.stated = stated

    def get(self, path: str, /) -> Value:
        return self.stated.get(path)


class _Checks(Protocol):
    """The suite's own `check`: a label, what must hold, and what to print where it does not."""

    def __call__(self, label: str, condition: object, detail: str = "") -> None: ...


def _hold_the_opening(check: _Checks) -> None:  # noqa: PLR0915 -- one suite
    """What a person needs to choose the work, held over real repositories (#624)."""
    import contextlib  # noqa: PLC0415 -- the arm that reads what `main` printed
    import io  # noqa: PLC0415 -- and where it is caught
    import subprocess  # noqa: PLC0415 -- the fixture's own git
    import tempfile  # noqa: PLC0415 -- the arms that need a repository
    import time  # noqa: PLC0415 -- the one arm that outlasts its bound

    def run(root: str, *args: str) -> str:
        proc = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError(f"the fixture's `git {' '.join(args)}` failed: {proc.stderr}")
        return proc.stdout

    def titled(item: str) -> tuple[Optional[str], Optional[str]]:
        return f"the title of {item}", None

    def nobody(_path: str) -> Optional[list[tuple[int, str]]]:
        return []

    def no_changes(_root: str, _remote: str) -> tuple[Optional[dict[str, Change]], Optional[str]]:
        return {}, None

    no_iteration: Iteration = {
        "values": [], "unread": ["this project plans its items in no iteration"], "why": [],
    }

    print()
    print("what a person needs to choose the work (§ 24, #624)")
    with tempfile.TemporaryDirectory() as scratch:
        origin, clone = _a_world(Path(scratch))
        run(clone, "checkout", "--quiet", "main")
        run(clone, "branch", "--quiet", "-D", "feature/31-a-branch")

        empty = in_flight(clone, tree_dir="trees", titles=titled, changes=no_changes,
                          occupants=nobody)
        check("with no claim, no working copy and no change, nothing is in flight",
              empty["items"] == [] and not empty["unread"], repr(empty))
        check("and what was checked to say so is named, all three of them",
              len(empty["checked"]) == 3, repr(empty["checked"]))
        nothing = brief_lines(
            [empty], no_iteration, plan_reading(clone),
            {"item": "45", "title": "the title of 45", "title_unread": None,
             "passed_over": [], "unchecked": None, "cut": False, "unread": None,
             "yielded": []},
        )
        check("⛔ with nothing in flight, nothing stale and nothing unread the opening fits "
              "one screen", len(nothing) <= 8, repr(nothing))
        check("it says nothing is in progress, that the iteration went unread, and the next "
              "item by identifier and title",
              any(line == "- Nothing in progress." for line in nothing)
              and any("Went unread" in line for line in nothing)
              and any('#45 "the title of 45"' in line and "Nothing was started" in line
                      for line in nothing), repr(nothing))
        check("⛔ and what was checked to say so is not in the opening",
              not any("Checked" in line for line in nothing), repr(nothing))
        local = str(Path(scratch) / "local")
        run(scratch, "init", "--quiet", "--initial-branch=main", local)
        hostless = in_flight(local, tree_dir="trees", titles=titled, occupants=nobody)
        check("⛔ a repository no host holds says so, and is never told its changes were listed",
              not any("open changes on the host" in one for one in hostless["checked"])
              and any("no host" in one for one in hostless["checked"]), repr(hostless))
        check("⛔ open changes asked of a place git cannot read are unread, never none",
              open_changes(str(Path(scratch) / "nowhere"), "origin")[0] is None)
        for label, limit in (
            ("the primary limit's line", "gh: API rate limit exceeded for user ID 1. (HTTP 403)"),
            ("the secondary limit's line under a 429",
             "gh: You have exceeded a secondary rate limit. (HTTP 429)"),
        ):
            listed_changes, why = _listed_under(limit)
            check(f"⛔ {label}: open changes refused for a rate limit are unread, never none, "
                  "naming the limit and its wait",
                  listed_changes is None and why is not None and "rate limit" in why
                  and "60 s" in why and "did not answer" not in why, repr(why))

        # One item landed by a squash, then three in flight, each held differently.
        run(clone, "checkout", "--quiet", "-b", "feature/44-landed")
        _a_commit(clone, "landed.txt")
        run(clone, "push", "--quiet", "origin", "feature/44-landed")
        run(clone, "checkout", "--quiet", "main")
        run(clone, "merge", "--quiet", "--squash", "feature/44-landed")
        run(clone, "commit", "--quiet", "-m", "land 44")
        run(clone, "push", "--quiet", "origin", "main")
        run(clone, "checkout", "--quiet", "-b", "feature/41-first")
        _a_commit(clone, "first.txt")
        run(clone, "push", "--quiet", "origin", "feature/41-first")
        run(clone, "checkout", "--quiet", "main")
        second = str(Path(clone) / "trees" / "42-second")
        run(clone, "worktree", "add", "--quiet", "-b", "feature/42-second", second)
        _a_commit(second, "second.txt")
        run(second, "push", "--quiet", "origin", "feature/42-second")
        run(clone, "push", "--quiet", "origin", "main:refs/heads/feature/43-third")
        run(clone, "push", "--quiet", "origin", "main:refs/heads/chore/tidy")
        run(clone, "push", "--quiet", "origin", "main:refs/heads/other/50-elsewhere")

        def one_change(_root: str, _remote: str) -> tuple[
                Optional[dict[str, Change]], Optional[str]]:
            return {"feature/41-first": {"number": 7, "state": "open", "url": None}}, None

        def in_the_second(path: str) -> Optional[list[tuple[int, str]]]:
            return [(1, "a session")] if os.path.realpath(path) == os.path.realpath(second) else []

        def held_in(flight: InFlight) -> dict[Optional[str], str]:
            return {one["item"]: one["holder"] for one in flight["items"]}

        refs_before = run(origin, "for-each-ref")
        status_before = run(clone, "status", "--porcelain")
        standing = position(clone, base="main")
        found = in_flight(clone, tree_dir="trees", prefixes=("feature",), titles=titled,
                          changes=one_change, occupants=in_the_second, here=clone)
        holders = held_in(found)
        check("⛔ a session standing on the default branch reads no item off its own tree, "
              "which is the reading that reported nothing in flight",
              standing.get("item_in_branch") is None, repr(standing.get("item_in_branch")))
        check("⛔ and the same session is told every item in flight, across every tree",
              set(holders) == {"41", "42", "43", "44"}, repr(holders))
        check("a branch naming no item and holding no change is not an item in flight, nor "
              "is one outside the prefixes a start names",
              all(one["branch"] not in ("chore/tidy", "other/50-elsewhere")
                  for one in found["items"]), repr(found["items"]))
        check("an item whose change is open and nobody here is in is held elsewhere",
              holders.get("41") == HELD_ELSEWHERE, repr(holders))
        check("an item another session is working in is held by another session",
              holders.get("42") == ANOTHER_SESSION, repr(holders))
        check("⛔ a claim with no session, no work and no change is possibly abandoned, "
              "never free", holders.get("43") == POSSIBLY_ABANDONED, repr(holders))
        check("an item whose work is merged is landed, not held",
              holders.get("44") == LANDED, repr(holders))
        check("every item carries its title and the state of its change",
              all(one["title"] == f"the title of {one['item']}" for one in found["items"])
              and [one["change"] for one in found["items"] if one["item"] == "41"]
              == [{"number": 7, "state": "open", "url": None}], repr(found["items"]))
        # § 7's route to the person: the same claim on 43 is theirs, and 41's is untouched, its
        # change being work behind it. ⛔ An unread route keeps the abandoned reading.
        person_flight = in_flight(clone, tree_dir="trees", prefixes=("feature",),
                                  titles=titled, changes=one_change,
                                  occupants=in_the_second, here=clone,
                                  persons=lambda item: True)
        person_items = {one["item"]: one for one in person_flight["items"]}
        check("⛔ a claim with nothing behind it on an item the person writes by hand is "
              "theirs, and is not put to them as possibly abandoned",
              person_items["43"]["holder"] == PERSONS
              and "by hand" in person_items["43"]["said"]
              and person_items["41"]["holder"] == HELD_ELSEWHERE, repr(person_items))
        unread_route = in_flight(clone, tree_dir="trees", prefixes=("feature",), titles=titled,
                                 changes=one_change, occupants=in_the_second, here=clone,
                                 persons=lambda item: None)
        unread_43 = {one["item"]: one for one in unread_route["items"]}["43"]
        check("⛔ a route that went unread keeps the claim's own reading and names what it lost",
              unread_43["holder"] == POSSIBLY_ABANDONED
              and any("by hand" in why for why in unread_43["unestablished"]), repr(unread_43))
        mine = in_flight(clone, tree_dir="trees", titles=titled, changes=one_change,
                         occupants=in_the_second, here=second)
        check("the item whose working copy the session stands in is this session's",
              held_in(mine).get("42") == THIS_SESSION, repr(mine["items"]))
        run(clone, "checkout", "--quiet", "feature/41-first")
        nested = in_flight(clone, tree_dir="trees", titles=titled, changes=one_change,
                           occupants=nobody, here=second)
        run(clone, "checkout", "--quiet", "main")
        check("⛔ a session in a working copy nested under the main one holds its own item "
              "and not the main one's",
              held_in(nested).get("42") == THIS_SESSION
              and held_in(nested).get("41") != THIS_SESSION, repr(held_in(nested)))

        landed_now = carrier.Status(True, "a" * 40, carrier.Holder(),
                                    carrier.Liveness(False, "merged", landed=True), False)
        check("⛔ a session standing in the working copy of an item already merged still "
              "holds it", _held_by(landed_now, second, None, True, nobody)[0] == THIS_SESSION)
        check("⛔ and a merged item another session occupies is not *nobody's*",
              _held_by(landed_now, second, None, False, in_the_second)[0] == ANOTHER_SESSION)
        import holder  # noqa: PLC0415 -- the suite's

        taken_now = carrier.Status(True, "a" * 40, carrier.Holder(),
                                   carrier.Liveness(False, "no arm answered"), False)
        inherited = os.environ.get(holder.SESSION_ENV)
        holder_kept: Optional[Path] = None
        try:
            holder_kept = holder.record(second, "session-x")
            os.environ[holder.SESSION_ENV] = "session-y"
            check("⛔ the holder record is read before where the session stands: standing in "
                  "another session's working copy is not holding it",
                  _held_by(taken_now, second, None, True, nobody)[0] == ANOTHER_SESSION)
            os.environ[holder.SESSION_ENV] = "session-x"
            check("⛔ and the recorded holder holds it with no process found in the copy",
                  _held_by(taken_now, second, None, False, nobody)[0] == THIS_SESSION)
            holder.mark_ended("session-x", second)
            os.environ[holder.SESSION_ENV] = "session-y"
            ended = _held_by(taken_now, second, None, False, nobody)
            check("an ended holder reads ended, and the reading takes nothing over",
                  ended[0] == HOLDER_ENDED and holder.verdict_for_tree(
                      second, "session-y", take_over=False).kind == holder.ENDED, repr(ended))
            holder.record(second, "session-x")
            holder.hand_over(clone, "42", "session-x")
            given = holder_kept.read_bytes() if holder_kept is not None else b""
            handed = _held_by(taken_now, second, None, False, nobody)
            os.environ[holder.SESSION_ENV] = "session-x"
            own = _held_by(taken_now, second, None, True, nobody)
            check("a claim handed over reads so to the next session and to the one that gave it "
                  "up, and neither reading moves it",
                  handed[0] == own[0] == HOLDER_ENDED and "handed it over" in handed[1]
                  and "by this session" in own[1] and holder_kept is not None
                  and holder_kept.read_bytes() == given, repr((handed, own)))
        finally:
            if inherited is None:
                os.environ.pop(holder.SESSION_ENV, None)
            else:
                os.environ[holder.SESSION_ENV] = inherited
            if holder_kept is not None:
                holder_kept.unlink(missing_ok=True)
        unsure = carrier.Status(
            True, "a" * 40, carrier.Holder(),
            carrier.Liveness(False, "no arm answered",
                             unestablished=["what the host records about this branch"]), False,
        )
        doubted = _held_by(unsure, None, None, False, nobody)
        check("⛔ a possibly abandoned claim is never said to have no open change as a fact, "
              "and what could not be established comes back with it",
              doubted[0] == POSSIBLY_ABANDONED and "no open change" not in doubted[1]
              and len(doubted[2]) == 1, repr(doubted))

        def refuses(_root: str, branch: str, _remote: str,
                    _trees: Optional[str]) -> "carrier.Status":
            raise carrier.ClaimError(f"the carrier could not read the tree of `{branch}`")

        unasked = in_flight(clone, tree_dir="trees", prefixes=("feature",), titles=titled,
                            changes=one_change, occupants=nobody, status=refuses)
        check("⛔ a claim that could not be read is reported unread, never as free",
              len(unasked["items"]) == 4
              and all(one["holder"] == HOLDER_UNREAD for one in unasked["items"]),
              repr(unasked["items"]))

        own_unasked = in_flight(clone, tree_dir="trees", prefixes=("feature",), titles=titled,
                                changes=one_change, occupants=nobody, status=refuses,
                                here=second)
        check("⛔ a session standing in its own item's working copy holds that item where "
              "its claim could not be read too",
              held_in(own_unasked).get("42") == THIS_SESSION
              and [one["mine"] for one in own_unasked["items"] if one["item"] == "42"] == [True],
              repr(held_in(own_unasked)))

        real = claim_reading(clone, "feature/44-landed", "origin", "trees")
        direct = carrier.status(clone, "feature/44-landed", "origin", None, "trees")
        check("a claim's reading taken in a process of its own is the claim carrier's reading",
              real.taken == direct.taken and real.ref_sha == direct.ref_sha
              and real.liveness is not None and direct.liveness is not None
              and real.liveness.landed is True
              and real.liveness.reason == direct.liveness.reason, repr(status_block(real)))
        stopped_at = time.monotonic()
        try:
            claim_reading(clone, "feature/43-third", "origin", "trees", timeout=0.001)
            late = "it came back"
        except carrier.ClaimError as error:
            late = str(error)
        check("⛔ a claim's reading that does not come back in time is stopped, not left "
              "running, and is unread",
              "was stopped" in late and time.monotonic() - stopped_at < 10, late)
        spent = in_flight(clone, tree_dir="trees", prefixes=("feature",), titles=titled,
                          changes=one_change, occupants=nobody, budget=0.0)
        check("⛔ once the claims' readings together pass their budget the rest are unread, "
              "and the opening is still written",
              len(spent["items"]) == 4
              and all(one["holder"] == HOLDER_UNREAD
                      and any("together passed" in missed for missed in one["unestablished"])
                      for one in spent["items"]),
              repr([one["unestablished"] for one in spent["items"]]))
        merged_mine: Flight = {
            "item": "42", "title": "the title of 42", "title_unread": None,
            "branch": "feature/42-second", "change": None, "change_unread": False,
            "working_copy": second, "mine": True, "landed": True, "holder": THIS_SESSION,
            "said": "held by this session; its work is already merged", "unestablished": [],
        }
        merged_lines = brief_lines(
            [{"root": clone, "checked": [], "unread": [], "why": [], "items": [merged_mine]}],
            no_iteration, plan_reading(clone), None,
        )
        check("⛔ an item whose work is merged is never said to have no change opened, "
              "whoever holds it",
              any("merged — held by this session" in line for line in merged_lines)
              and not any("no change opened" in line for line in merged_lines),
              repr(merged_lines))

        def unlisted(_root: str, _remote: str) -> tuple[
                Optional[dict[str, Change]], Optional[str]]:
            return None, "the carrier's route to the host gave no reading"

        partial = in_flight(clone, tree_dir="trees", prefixes=("feature",), titles=titled,
                            changes=unlisted, occupants=nobody)
        check("⛔ open changes that could not be listed are named unread beside what was found",
              any("open changes" in missed for missed in partial["unread"])
              and len(partial["items"]) == 4, repr(partial))
        partial_lines = brief_lines([partial], no_iteration, plan_reading(clone), None)
        check("⛔ and no item is then said to have no change opened",
              not any("no change opened" in line for line in partial_lines)
              and any("its change went unread" in line for line in partial_lines),
              repr(partial_lines))
        blind_lines = brief_lines(
            [{"root": clone, "checked": ["the working copies on this machine"],
              "unread": ["the open changes could not be listed"], "why": [], "items": []}],
            no_iteration, plan_reading(clone), None,
        )
        check("⛔ *nothing is in flight* is not said where a listing went unread",
              not any("Nothing in progress." in line for line in blind_lines)
              and any("not everything could be checked" in line for line in blind_lines),
              repr(blind_lines))

        offered = next_offered(clone, found["items"], titles=titled,
                               orderer=lambda _root: (["41", "#44", "45"], "read"))
        check("the next item is the ordering's first candidate nothing in flight names, "
              "with its title",
              offered["item"] == "45" and offered["title"] == "the title of 45",
              repr(offered))
        check("⛔ a candidate somebody holds and one whose work is already merged are each "
              "passed over and named",
              len(offered["passed_over"]) == 2
              and any("#41" in one for one in offered["passed_over"])
              and any("#44" in one and "merged" in one for one in offered["passed_over"]),
              repr(offered["passed_over"]))
        unordered = next_offered(
            clone, [], titles=titled,
            orderer=lambda _root: (None, "the ordering's carrier names no route"),
        )
        check("⛔ an ordering that could not be read is unread, never *no item*",
              unordered["item"] is None and unordered["unread"] is not None, repr(unordered))

        project = _AProject(clone, {
            "branch_model.tree_dir": "trees",
            "work_item.type_branch_prefix": {"feature": "feature"},
        })
        whole_brief = brief(project, tracker=None, here=clone, changes=one_change,
                            orderer=lambda _root: (["41", "45"], "read"), titles=titled,
                            occupants=in_the_second)
        check("`brief` answers the whole repository in one call, for a session holding no item",
              whole_brief["holds_an_item"] is False
              and len(whole_brief["in_flight"]) == 1
              and set(held_in(whole_brief["in_flight"][0])) == {"41", "42", "43", "44"}
              and "position statement" in whole_brief["report"][0], repr(whole_brief["report"]))
        check("with no plan recorded it reads the ordering and names the next item",
              whole_brief["next"] is not None and whole_brief["next"]["item"] == "45"
              and any('#45 "the title of 45"' in line for line in whole_brief["lines"]),
              repr(whole_brief["next"]))
        shown_before = run(clone, "status", "--porcelain")
        short = keep_detail(clone, "s-short", whole_brief)
        short_file = detail_path(clone, "s-short")
        in_file: object = None if short_file is None else json.loads(
            Path(short_file).read_text(encoding="utf-8"))
        check("⛔ with a session named the whole opening is kept beside its record, every key of it",
              short_file is not None and short.get("detail") == short_file
              and in_file == whole_brief,
              repr(short_file))
        check("⛔ and what is printed leaves out only what the file holds: the lines and what went "
              "unread are whole",
              set(whole_brief) - set(short) == {"iteration", "plan", "next", "record"}
              and short["lines"] == whole_brief["lines"]
              and short["unread"] == whole_brief["unread"], repr(sorted(short)))
        flights_whole = {one["branch"]: one for one in whole_brief["in_flight"][0]["items"]}
        flights_short = {one["branch"]: one for one in short["in_flight"][0]["items"]}
        check("every item in flight is still printed with its holder",
              flights_short.keys() == flights_whole.keys()
              and all(one["holder"] == flights_whole[branch]["holder"]
                      for branch, one in flights_short.items()), repr(flights_short))
        a_flight = whole_brief["in_flight"][0]["items"][0]
        for held_as in SAID_WHOLE:
            planted: Brief = whole_brief.copy()
            unread_flight = a_flight.copy()
            unread_flight["holder"] = held_as
            unread_flight["said"] = "who holds it"
            unread_flight["unestablished"] = ["the claim went unread"]
            planted["in_flight"] = [{**whole_brief["in_flight"][0], "items": [unread_flight]}]
            one_short = shortened(planted, "a-path")["in_flight"][0]["items"][0]
            check(f"⛔ a holder reading `{held_as}` is printed with its sentence and what it "
                  "could not establish",
                  one_short["holder"] == held_as and one_short.get("said") == "who holds it"
                  and one_short["unestablished"] == ["the claim went unread"], repr(one_short))
        loads = Path(record_path(clone, "x") or "").parent
        blocked = loads.parent / "blocked"
        os.replace(loads, blocked)
        loads.write_text("a file where the folder goes", encoding="utf-8")
        unkept = keep_detail(clone, "s-blocked", whole_brief)
        check("⛔ a detail that could not be kept is printed whole, saying so",
              "detail" not in unkept and set(unkept) == set(whole_brief)
              and any("was not kept" in one for one in unkept["unread"])
              and not any("was not kept" in one for one in whole_brief["unread"]),
              repr(unkept["unread"]))
        loads.unlink()
        os.replace(blocked, loads)
        kept_at = str(detail_path(clone, "s-asked"))
        asked_at: list[tuple[str, str]] = []

        def told_where(root: str | Path, session: str) -> str | None:
            asked_at.append((str(Path(root).resolve()), session))
            return kept_at

        def told_whole(*_given: object, **_named: object) -> Brief:
            return whole_brief

        module = sys.modules[__name__]
        held = (brief, detail_path)
        answers: list[tuple[int, object, list[tuple[str, str]]]] = []
        try:
            setattr(module, "brief", told_whole)
            setattr(module, "detail_path", told_where)
            for named in ([], ["--session", "s-asked"]):
                caught = io.StringIO()
                with contextlib.redirect_stdout(caught):
                    status = main(["--skills-root", config.REPO_ROOT, "brief", *named])
                printed: object = json.loads(caught.getvalue())
                answers.append((status, printed, list(asked_at)))
        finally:
            setattr(module, "brief", held[0])
            setattr(module, "detail_path", held[1])
        check("⛔ `brief` with no session prints the whole answer and keeps nothing",
              answers[0] == (0, whole_brief, []), repr(answers[0]))
        check("⛔ `brief --session` prints the short form, the whole kept by the plan's own root",
              answers[1] == (0, shortened(whole_brief, kept_at),
                             [(str(Path(config.REPO_ROOT).resolve()), "s-asked")])
              and Path(kept_at).is_file(), repr(answers[1]))
        check("and one whose session names nothing is printed whole too",
              "detail" not in keep_detail(clone, "..", whole_brief))
        check("⛔ and no working copy shows the detail",
              run(clone, "status", "--porcelain") == shown_before)
        boarded = brief(
            _AProject(clone, {
                "branch_model.tree_dir": "trees",
                "readiness": [{"check": "label_absent", "label": "hands-on",
                               "stop": "He writes it himself."}],
                "deploy": [{"name": "dev", "invoke": "command", "advances": "terminal"}],
            }, {"release": {"current": "stated"}}),
            tracker=_ATracker(
                {"open_groupings", "grouping_items", "read_blockers", "read_item"},
                listed={"open": [{"value": "1.0"}, {"value": "0.2"}], "unplaced": []},
                held={"1.0": [{"number": 90, "state": "open", "status": "Todo"}],
                      "0.2": [{"number": 60, "state": "closed", "status": "Done"},
                              {"number": 70, "title": "a landed item", "state": "closed",
                               "status": "Merged"},
                              {"number": 65, "state": "open", "status": "Todo",
                               "labels": [{"name": "hands-on"}]},
                              {"number": 78, "state": "open", "status": "Todo"}]},
            ),
            here=clone, changes=one_change, titles=titled, occupants=in_the_second,
            orderer=lambda _root: (["65", "78"], "read"),
            questions=["Which stack does the demo run on?"],
        )
        kept = " | ".join(boarded["record"])
        said = " | ".join(boarded["lines"])
        check("⛔ `brief` reads what a landed item owes, passes over the item the project "
              "holds back, and offers the free one",
              "it needs a `dev` deploy" in said and boarded["next"] is not None
              and boarded["next"]["item"] == "78"
              and "A question the last save left open" in said, repr(boarded["lines"]))
        check("⛔ what was checked, the open value not shown, how the shown one was chosen "
              "and the candidate passed over go to the record",
              all(part in kept for part in (
                  "checked for work in progress", "Release 1.0 is open and was not shown",
                  "Release 0.2 was reported because", "passed over in the project's order",
              )), kept)
        check("⛔ and none of them is in the opening, which is three blocks",
              not any(part in said for part in (
                  "checked for", "not shown", "was reported because", "passed over", "1.0",
              ))
              and [line for line in boarded["lines"] if line.startswith("**")]
              == ["**In flight**", "**Release 0.2 progress**", "**Next work**"],
              repr(boarded["lines"]))
        check("the role is told the reply is the opening and a request for a go, that the "
              "record takes the rest, and how to name another value",
              "request for a go" in boarded["report"][0]
              and "`record`" in boarded["report"][1]
              and any("--grouping-value" in line for line in boarded["report"]),
              repr(boarded["report"]))

        # The ordering record wired through `brief`, key by key, as a configuration states it
        # (#640): the later milestone holds the landed item, so only the order shows 0.2.0.
        in_milestones = _ATracker(
            {"open_groupings", "grouping_items", "read_blockers", "read_item"},
            listed={"open": [], "unplaced": [{"value": "1", "name": "0.3.0"},
                                             {"value": "3", "name": "0.2.0"}]},
            held={"1": [{"number": 80, "state": "closed", "status": "Done"},
                        {"number": 81, "state": "open", "status": "Todo"}],
                  "3": [{"number": 83, "state": "open", "status": "Todo"}]},
        )
        milestone_project = _AProject(clone, {
            "branch_model.tree_dir": "trees",
            "ordering.record.carrier": "grouping", "ordering.record.grouping": "release",
            "ordering.record.order": "stated",
            "ordering.record.sequence": ["0.2.0", "0.3.0"],
        }, {"release": {"current": "stated"}})
        in_order_brief = brief(milestone_project, tracker=in_milestones, here=clone,
                               changes=one_change, titles=titled, occupants=in_the_second,
                               orderer=lambda _root: (["83"], "read"))
        ordered_kept = " | ".join(in_order_brief["record"])
        check("⛔ `brief` reads the ordering record key by key and shows the first open "
              "milestone in its order, saying why in the record and in the report",
              "**Release 0.2.0 progress**" in in_order_brief["lines"]
              and "Release 0.2.0 was reported because it is the first open one in the order "
                  "the project's ordering record states" in ordered_kept
              and "Release 0.3.0 is open and was not shown" in ordered_kept
              and any("the first open one in the order the ordering record states was "
                      "reported" in line for line in in_order_brief["report"]),
              repr((in_order_brief["lines"], ordered_kept, in_order_brief["report"])))
        all_brief = brief(milestone_project, tracker=in_milestones, here=clone,
                          changes=one_change, titles=titled, occupants=in_the_second,
                          orderer=lambda _root: (["83"], "read"), every=True)
        all_kept = " | ".join(all_brief["record"])
        check("⛔ with every value asked for, only the first is called the first in the order, "
              "and the report says every open one was shown",
              "Release 0.2.0 was reported because it is the first open one" in all_kept
              and "Release 0.3.0 was shown because every open value was asked for" in all_kept
              and "Release 0.3.0 was reported because" not in all_kept
              and any("every open one was shown, as asked" in line
                      for line in all_brief["report"]),
              repr((all_kept, all_brief["report"])))

        def untitled(_item: str) -> tuple[Optional[str], Optional[str]]:
            return None, "the tracker said no to the title"

        in_the_dark = brief(
            _AProject(clone, {"branch_model.tree_dir": "trees"},
                      {"sprint": {"current": "discoverable"}}),
            tracker=_ATracker({"read_current_grouping"}, fails="the tracker said no to the sprint"),
            here=clone, changes=unlisted, titles=untitled, occupants=nobody,
            orderer=lambda _root: (None, "the ordering said no"),
        )
        reasons = " | ".join(in_the_dark["unread"])
        check("⛔ everything `brief` could not establish is handed over with the reason "
              "whatever answered gave: the changes, a title, the iteration and the ordering",
              all(reason in reasons for reason in (
                  "the carrier's route to the host gave no reading",
                  "the tracker said no to the title", "the tracker said no to the sprint",
                  "the ordering said no",
              )), reasons)
        check("⛔ and none of those reasons is written into a line of the opening",
              not any(reason in line for line in in_the_dark["lines"] for reason in (
                  "gave no reading", "said no")), repr(in_the_dark["lines"]))
        mine_brief = brief(project, tracker=None, here=second, changes=one_change,
                           orderer=lambda _root: (["45"], "read"), titles=titled,
                           occupants=nobody)
        check("a session standing in an item's working copy holds an item, and is told the "
              "position statement comes first",
              mine_brief["holds_an_item"] is True
              and "opens with the position statement" in mine_brief["report"][0],
              repr(mine_brief["report"]))
        check("⛔ reading what is in flight and naming the next item publish no ref and "
              "change no file of the working copy",
              run(origin, "for-each-ref") == refs_before
              and run(clone, "status", "--porcelain") == status_before)

        save.record_plan(clone, ["finish the review"], "2026-12-10T08:00:00+00:00", "now")
        planned_brief = brief(project, tracker=None, here=clone, changes=one_change,
                              orderer=lambda _root: (["45"], "read"), titles=titled,
                              occupants=nobody)
        check("⛔ with a plan recorded the ordering is not read and no next item is named",
              planned_brief["next"] is None
              and not any("next item in the project's order" in line
                          for line in planned_brief["lines"]), repr(planned_brief["lines"]))
        lines = brief_lines(
            [found],
            {"values": [{"grouping": "sprint", "label": "Sprint", "value": "Sprint 4",
                         "marked_current": True, "stated": False, "ordered": False,
                         "closed_value": False, "shown": True,
                         "closed": 15, "done": 15, "bar": "Done", "open": 9, "unplaced": 0,
                         "unplaced_items": [], "landed": [], "open_items": [], "cut": False,
                         "due": "2026-12-20", "unread": None}], "unread": [], "why": []},
            plan_reading(clone), offered,
        )
        heads = [line for line in lines if line.startswith("**")]
        check("the opening answers in flight, then the iteration's progress, then the next "
              "work, and a value carrying its grouping's word says it once",
              heads == ["**In flight**", "**Sprint 4 progress**", "**Next work**"], repr(heads))
        check("each item is named with its title, its branch and who holds it",
              any('#42 "the title of 42"' in line and "`feature/42-second`" in line
                  and "another session" in line for line in lines), repr(lines))
        check("the iteration carries its closed and open counts and its date",
              any("15 of 24 items closed (63%); due 2026-12-20." in line for line in lines),
              repr(lines))
        check("a recorded plan is shown in the person's words",
              any("1. finish the review" in line for line in lines), repr(lines))
        check("a planted line using the procedure's own words is caught",
              len(procedure_words_in(["- held in its tree, on the next leg"])) == 2)
        check("and a title or a branch quoting one of them is not",
              procedure_words_in(['- #9 "the tree" — branch `feature/9-route`']) == [])
        unread_lines = [
            *brief_lines([unasked], no_iteration, plan_reading(clone), None),
            *partial_lines,
            *brief_lines(
                [empty],
                iteration({"sprint": {"current": "discoverable"}}, _ATracker(
                    {"read_current_grouping"}, fails="the carrier's route gave no reading")),
                {"path": None, "plan": None, "stated_on": None, "from_checkout": False,
                 "unestablished": "the carrier could not read the tree", "report": [],
                 "spent": None},
                unordered,
            ),
        ]
        check("⛔ no line of the opening uses the procedure's own words, with everything read",
              procedure_words_in([*lines, *nothing]) == [],
              repr(procedure_words_in([*lines, *nothing])))
        check("⛔ nor where a claim, the changes, the iteration, the plan and the ordering "
              "each went unread for a reason another carrier worded in them",
              procedure_words_in(unread_lines) == [], repr(procedure_words_in(unread_lines)))

        run(clone, "push", "--quiet", "origin", "main:refs/heads/feature/PRJ-12-keyed")
        keyed = in_flight(clone, tree_dir="trees", key="PRJ", titles=titled,
                          changes=no_changes, occupants=nobody)
        check("⛔ on a tracker that keys its items, a claim named by the key is in flight",
              "PRJ-12" in held_in(keyed) and item_of("feature/PRJ-12-keyed") is None,
              repr(held_in(keyed)))
        check("and a leaf that only has the shape of a key names no item",
              item_of("feature/add-2-things", "PRJ") is None
              and item_of("feature/prj-12-keyed", "PRJ") == "PRJ-12")
        keyed_next = next_offered(clone, keyed["items"], titles=titled,
                                  orderer=lambda _root: (["12", "PRJ-12", "PRJ-13"], "read"))
        check("the keyed claim holds its item against a candidate in either form",
              keyed_next["item"] == "PRJ-13" and len(keyed_next["passed_over"]) == 2,
              repr(keyed_next))

        loose = str(Path(clone) / "trees" / "46-loose")
        run(clone, "worktree", "add", "--quiet", "--detach", loose)
        with_loose = in_flight(clone, tree_dir="trees", titles=titled, changes=no_changes,
                               occupants=nobody)
        check("⛔ a working copy on no branch is said, never dropped in silence",
              any("on no branch" in missed for missed in with_loose["unread"]),
              repr(with_loose["unread"]))

        clean_before = run(clone, "status", "--porcelain")
        refused_path, problems = record(clone, "## work\n\ntaken: on `main`\n", "s1")
        check("⛔ a record missing a reading's section is refused, each one named",
              refused_path is None and len(problems) == len(ORDER) - 1, repr(problems))
        unfilled_path, unfilled = record(clone, record_form(), "s1")
        check("⛔ the form handed straight back is refused: a section with no verdict is "
              "no reading", unfilled_path is None and len(unfilled) == len(ORDER),
              repr(unfilled))
        whole = "".join(f"## {name}\n\ntaken: what {name} found\n\n" for name in ORDER)
        written, problems = record(clone, whole, "s1")
        check("a record carrying every reading's verdict is written, in the repository's "
              "git directory",
              written is not None and problems == [] and written == record_path(clone, "s1")
              and os.sep + ".git" + os.sep in written
              and Path(written).read_text(encoding="utf-8") == whole, repr((written, problems)))
        other, _none = record(clone, whole.replace("found", "saw"), "s2")
        check("⛔ a second session on the same branch writes a record of its own and "
              "replaces nobody's",
              other is not None and written is not None and other != written
              and Path(written).exists()
              and Path(written).read_text(encoding="utf-8") == whole, repr((written, other)))
        check("a branch's records sit in a directory of that branch's own, so no other "
              "branch's file name can match them",
              written is not None and Path(written).parent.name == "main"
              and Path(written).name == "s1.md", repr(written))
        for number in range(12):
            record(clone, whole, f"later-{number}")
        check("⛔ a record is not removed because newer ones were written",
              written is not None and Path(written).exists(), repr(written))
        long_ago = time.time() - (RECORD_DAYS + 1) * 86400
        if written is not None:
            os.utime(written, (long_ago, long_ago))
        details: dict[str, Path] = {}
        for number, name in enumerate(("s1", "s2", "later-still")):
            placed = detail_path(clone, name)
            if placed is not None:
                _written(placed, "{}\n")
                details[name] = Path(placed)
                if number != 1:
                    os.utime(placed, (long_ago, long_ago))
        record(clone, whole, "later-still")
        check("⛔ an old detail goes with it, a newer one stays, and so does the session's own",
              {name: one.exists() for name, one in details.items()}
              == {"s1": False, "s2": True, "later-still": True}, repr(details))
        check("one written longer ago than the kept days is, and the others stay",
              written is not None and not Path(written).exists()
              and other is not None and Path(other).exists(), repr((written, other)))
        check("⛔ and no working copy shows any of it",
              run(clone, "status", "--porcelain") == clean_before)
        check("the form is asked for with no repository named, and a record with none is refused",
              main(["record", "--form"]) == 0
              and main(["record", "--file", "nowhere.md"]) == NOTHING_IS_ASKED_ABOUT)

    print()
    print("how far the iteration is")
    no_iteration_here: Iteration = {
        "values": [], "unread": ["this project plans its items in no iteration"], "why": [],
    }
    none_planned = iteration({}, _ATracker(set()))
    check("⛔ a project planning in no iteration says it went unread",
          none_planned["values"] == [] and len(none_planned["unread"]) == 1, repr(none_planned))
    sprint: dict[str, Block] = {"sprint": {"current": "discoverable"}}
    items: dict[str, list[Value]] = {
        "12": [{"state": "closed"}, {"state": "closed"}, {"state": "open"}, {"state": "odd"}],
    }
    marked = iteration(sprint, _ATracker(
        {"read_current_grouping", "grouping_items"},
        current={"value": 12, "name": "Sprint 4", "end": "2026-12-20T10:00:00Z"}, held=items,
    ))
    check("the value the tracker marks current is counted: closed, open, and unplaced apart",
          [(one["value"], one["closed"], one["open"], one["unplaced"])
           for one in marked["values"]] == [("Sprint 4", 2, 1, 1)], repr(marked))
    check("⛔ and it carries its date where the tracker's answer carries one",
          [one["due"] for one in marked["values"]] == ["2026-12-20"], repr(marked))
    several = iteration(sprint, _ATracker(
        {"read_current_grouping", "grouping_items"},
        current={"value": None, "ask": "2 sprints are open at once"}, held=items,
    ))
    check("⛔ several marked current is unread with the tracker's reason, never the first",
          several["values"] == [] and len(several["unread"]) == 1
          and any("2 sprints are open" in one for one in several["why"]), repr(several))
    failed = iteration(sprint, _ATracker({"read_current_grouping"}, fails="the host said no"))
    check("⛔ a call that did not go through is unread, never an empty iteration",
          failed["values"] == [] and len(failed["unread"]) == 1
          and any("the host said no" in one for one in failed["why"]), repr(failed))
    release: dict[str, Block] = {"release": {"current": "stated"}}
    open_ones = iteration(release, _ATracker(
        {"open_groupings", "grouping_items"},
        listed={"open": [{"value": "12", "name": "0.4.0", "due": "2026-12-20T00:00:00Z"}],
                "unplaced": []},
        held=items, cut=True,
    ))
    check("where the tracker marks none current, each open value is counted with its date",
          [(one["value"], one["closed"], one["open"], one["due"])
           for one in open_ones["values"]] == [("0.4.0", 2, 1, "2026-12-20")], repr(open_ones))
    open_lines = brief_lines([], open_ones, plan_reading(os.getcwd()), None)
    check("⛔ and it is shown without being called the current one",
          [(one["marked_current"], one["stated"], one["shown"])
           for one in open_ones["values"]] == [(False, False, True)], repr(open_ones))
    check("⛔ a listing the tracker cut is counted as at least that many, and says so",
          [one["cut"] for one in open_ones["values"]] == [True]
          and any("at least" in line for line in open_lines), repr(open_lines))
    versions = {"open": [{"value": "1.0"}, {"value": "2.0"}, {"value": "3.0"},
                         {"value": "0.2"}], "unplaced": []}
    in_the_version: list[Value] = [
        {"number": 60, "state": "closed", "status": "Done"},
        {"number": 61, "state": "closed", "status": "Done"},
        {"number": 67, "state": "closed", "status": "Done"},
        {"number": 70, "title": "a landed item", "state": "closed", "status": "Merged"},
        {"number": 78, "state": "open", "status": "Todo"},
        {"number": 65, "state": "open", "status": "Todo", "labels": [{"name": "hands-on"}]},
        {"number": 66, "state": "open", "status": "Todo"},
    ]
    planned: dict[str, list[Value]] = {
        "1.0": [{"number": 90, "state": "open", "status": "Todo"}],
        "2.0": [{"number": 91, "state": "open", "status": "Todo"}],
        "3.0": [], "0.2": in_the_version,
    }
    waits: dict[str, list[Value]] = {
        "66": [{"number": 65, "state": "open"}], "78": [{"number": 61, "state": "closed"}],
    }
    reads = {"open_groupings", "grouping_items", "read_blockers", "read_item"}
    by_hand = [("hands-on", "He writes it himself.")]
    picked = iteration(release, _ATracker(reads, listed=versions, held=planned, blockers=waits),
                       checks=by_hand)
    check("⛔ with no value named, a value holding closed items is never dropped for the "
          "ones listed ahead of it: every open value is counted and that one is shown",
          [(one["value"], one["shown"]) for one in picked["values"]]
          == [("1.0", False), ("2.0", False), ("3.0", False), ("0.2", True)], repr(picked))
    named_one = iteration(release, _ATracker(reads, listed=versions, held=planned,
                                             blockers=waits),
                          stated={"release": "0.2"}, checks=by_hand)
    check("⛔ the value named on the invocation is the iteration reported, and no other is",
          [(one["value"], one["stated"], one["shown"]) for one in named_one["values"]]
          == [("0.2", True, True)], repr(named_one))
    unstarted = iteration(release, _ATracker(
        reads, listed=versions, held={"1.0": planned["1.0"], "2.0": planned["2.0"]}))
    check("where no open value holds a closed item, the first listed is the one shown",
          [one["value"] for one in unstarted["values"] if one["shown"]] == ["1.0"],
          repr(unstarted))
    all_of_them = iteration(release, _ATracker(reads, listed=versions, held=planned),
                            every=True)
    check("every open value is shown where that is asked for",
          [one["shown"] for one in all_of_them["values"]] == [True] * 4, repr(all_of_them))
    # --- the order the ordering record states between milestones (#640) -----------------
    # GitHub's milestones as its adapter lists them: undated, so all under `unplaced`, in the
    # host's own order. The later milestone holds a landed item, which the closed-items reading
    # would show in place of the earlier one.
    undated = {"open": [], "unplaced": [{"value": "1", "name": "0.3.0"},
                                        {"value": "2", "name": "0.4.0"},
                                        {"value": "3", "name": "0.2.0"}]}
    milestones: dict[str, list[Value]] = {
        "1": [{"number": 80, "state": "closed", "status": "Done"},
              {"number": 81, "state": "open", "status": "Todo"}],
        "2": [{"number": 82, "state": "open", "status": "Todo"}],
        "3": [{"number": 83, "state": "open", "status": "Todo"}],
    }
    stated_order: dict[str, Block] = {"release": {
        "carrier": "grouping", "grouping": "release", "order": "stated",
        "sequence": ["0.2.0", "0.3.0", "0.4.0"]}}
    in_order = iteration(release, _ATracker(reads, listed=undated, held=milestones),
                         ordered=stated_order)
    check("⛔ with a stated sequence over undated milestones, the values are counted in the "
          "sequence's order and its first open one is shown, even where a later one holds a "
          "landed item",
          [(one["value"], one["shown"], one["ordered"]) for one in in_order["values"]]
          == [("0.2.0", True, True), ("0.3.0", False, True), ("0.4.0", False, True)],
          repr(in_order))
    check("and nothing about the order went unread", in_order["unread"] == [], repr(in_order))
    # Each fixture below puts the landed item where the closed-items reading would show a
    # different milestone from the order's, so every case reddens with the order absent.
    past = {"open": [], "unplaced": [{"value": "1", "name": "0.3.0"},
                                     {"value": "2", "name": "0.4.0"}]}
    later_landed: dict[str, list[Value]] = {
        "1": [{"number": 81, "state": "open", "status": "Todo"}],
        "2": [{"number": 84, "state": "closed", "status": "Done"},
              {"number": 82, "state": "open", "status": "Todo"}],
    }
    gone = iteration(release, _ATracker(reads, listed=past, held=later_landed), ordered={
        "release": {**stated_order["release"],
                    "sequence": ["x-not-held", "0.2.0", "0.3.0", "0.4.0"]}})
    check("⛔ a sequence value the tracker does not list open -- closed, or not held at all -- "
          "is passed over, and the next open one in the sequence is shown",
          [(one["value"], one["shown"], one["ordered"]) for one in gone["values"]]
          == [("0.3.0", True, True), ("0.4.0", False, True)], repr(gone))
    stray = {"open": [], "unplaced": [{"value": "9", "name": "0.9.0"}, *undated["unplaced"]]}
    left_out = iteration(release, _ATracker(reads, listed=stray, held=milestones),
                         ordered=stated_order)
    check("an open milestone the sequence leaves out is counted after the ones it orders, "
          "and is not the one shown",
          [(one["value"], one["shown"]) for one in left_out["values"]]
          == [("0.2.0", True), ("0.3.0", False), ("0.4.0", False), ("0.9.0", False)],
          repr(left_out))
    dated = {"open": [{"value": "1", "name": "0.3.0", "due": "2027-01-10T00:00:00Z"},
                      {"value": "3", "name": "0.2.0", "due": "2027-02-10T00:00:00Z"}],
             "unplaced": []}
    first_landed: dict[str, list[Value]] = {
        "1": [{"number": 81, "state": "open", "status": "Todo"}],
        "3": [{"number": 85, "state": "closed", "status": "Done"},
              {"number": 83, "state": "open", "status": "Todo"}],
    }
    by_dates = iteration(release, _ATracker(reads, listed=dated, held=first_landed),
                         ordered=stated_order)
    check("⛔ where the tracker's dates place every open milestone, its order wins over the "
          "sequence, as the closing-out pass reads it (§ 40)",
          [(one["value"], one["shown"], one["ordered"]) for one in by_dates["values"]]
          == [("0.3.0", True, True), ("0.2.0", False, True)], repr(by_dates))
    cut_list = iteration(release, _ATracker(reads, listed={**dated, "at_limit": True},
                                            held=first_landed), ordered=stated_order)
    check("⛔ a listing the tracker cut is not the tracker's order: the sequence orders it, as "
          "the closing-out pass reads a listing nobody read whole",
          [(one["value"], one["shown"]) for one in cut_list["values"]]
          == [("0.2.0", True), ("0.3.0", False)], repr(cut_list))
    cut_tracker = iteration(release, _ATracker(reads, listed={**dated, "at_limit": True},
                                               held=later_landed),
                            ordered={"release": {**stated_order["release"], "order": "tracker"}})
    check("⛔ and under `order: tracker` a cut listing leaves the order unread, said as cut",
          not any(one["ordered"] for one in cut_tracker["values"])
          and any("the order between the release values" in one and "cut" in one
                  for one in cut_tracker["unread"]), repr(cut_tracker))
    spelt = {"open": [], "unplaced": [{"value": "7", "name": "V0.3"},
                                      {"value": "8", "name": "V0.2"}]}
    by_case = iteration(release, _ATracker(reads, listed=spelt, held={}), ordered={
        "release": {**stated_order["release"], "sequence": ["v0.2", "v0.3"]}})
    check("⛔ a sequence value is matched to a milestone regardless of case, as § 40 reads one "
          "grouping spelt two ways",
          [(one["value"], one["shown"]) for one in by_case["values"]]
          == [("V0.2", True), ("V0.3", False)], repr(by_case))
    by_tracker = iteration(release, _ATracker(reads, listed=undated, held=milestones),
                           ordered={"release": {**stated_order["release"], "order": "tracker"}})
    check("⛔ `order: tracker` over a milestone the tracker places nowhere says the order went "
          "unread and keeps the closed-items reading, never a sort of the names",
          [(one["value"], one["shown"], one["ordered"]) for one in by_tracker["values"]]
          == [("0.3.0", True, False), ("0.4.0", False, False), ("0.2.0", False, False)]
          and any("the order between the release values" in one and "'0.2.0'" in one
                  for one in by_tracker["unread"]), repr(by_tracker))
    check("⛔ and its reason names `order: tracker`, never a sequence the record may well state",
          not any("states no sequence" in one for one in by_tracker["unread"])
          and any("`order: tracker` reads no other" in one for one in by_tracker["unread"]),
          repr(by_tracker["unread"]))

    class _Unlisted(_ATracker):
        """A tracker whose open listing does not answer, and whose closed values say so."""

        def __init__(self, closed: set[str], held: dict[str, list[Value]]) -> None:
            super().__init__({"open_groupings", "grouping_items"}, held=held)
            self.closed = closed

        def open_in(self, grouping: str | None = None) -> _AnAnswer:
            return _AnAnswer(None, performed=False, detail="the host said no")

        def items_in(self, grouping: str | None = None, *args: object,
                     **kwargs: object) -> _AnAnswer:
            value = str(args[0])
            return _AnAnswer({"items": self.held.get(value, []), "at_limit": False,
                              "state": "closed" if value in self.closed else "open"})

    sequence_read = iteration(release, _Unlisted({"0.1.0"}, {
        "0.1.0": [{"number": 86, "state": "closed", "status": "Done"}],
        "0.2.0": [{"number": 87, "state": "open", "status": "Todo"}],
        "0.3.0": [{"number": 88, "state": "closed", "status": "Done"},
                  {"number": 89, "state": "open", "status": "Todo"}],
    }), ordered={"release": {**stated_order["release"],
                             "sequence": ["0.1.0", "0.2.0", "0.3.0"]}})
    check("⛔ with the open listing unread, a stated sequence is read value by value as the "
          "closing-out pass reads it: a value whose own read is closed is passed over, the "
          "next one is shown, and the listing is said as unread",
          [(one["value"], one["shown"], one["ordered"]) for one in sequence_read["values"]]
          == [("0.1.0", False, True), ("0.2.0", True, True), ("0.3.0", False, True)]
          and any("the ordering record's sequence was read" in one
                  for one in sequence_read["unread"]), repr(sequence_read))
    every_ordered = iteration(release, _ATracker(reads, listed=undated, held=milestones),
                              ordered=stated_order, every=True)
    check("every open milestone is shown, in the stated order, where that is asked for",
          [(one["value"], one["shown"]) for one in every_ordered["values"]]
          == [("0.2.0", True), ("0.3.0", True), ("0.4.0", True)], repr(every_ordered))
    check("the order is read off a record kept in a grouping that states one, and off nothing "
          "else",
          ordered_groupings(stated_order["release"]) == stated_order
          and ordered_groupings({**stated_order["release"], "order": "none"}) == {}
          and ordered_groupings({"carrier": "document", "document": "plan.md"}) == {}
          and ordered_groupings(None) == {}, "ordered_groupings")
    flat = iteration({}, _ATracker(reads, listed=undated, held=milestones),
                     ordered=stated_order)
    check("⛔ a project planning in no grouping still reads as one, whatever the record states",
          flat["values"] == [] and flat["unread"] == ["this project plans its items in no "
                                                      "iteration"], repr(flat))
    version = named_one["values"][0]
    check("⛔ an item closed on the host and short of the last status is counted closed and "
          "kept apart as landed, never folded into finished or open",
          (version["closed"], version["done"], version["open"]) == (4, 3, 3)
          and [one["item"] for one in version["landed"]] == ["70"], repr(version))
    check("each open item carries what a start of it would stop on: the project's own label "
          "check, and the open items it waits on",
          [(one["item"], one["stopped_by"], one["blocked_by"]) for one in version["open_items"]]
          == [("78", [], []), ("65", ["hands-on"], []), ("66", [], ["65"])],
          repr(version["open_items"]))
    version["landed"][0]["owes"] = ["dev"]
    no_plan: StatedPlan = {"path": None, "plan": None, "stated_on": None,
                           "from_checkout": False, "unestablished": None, "report": [],
                           "spent": None}
    free_one: Offered = {"item": "78", "title": "the title of 78", "title_unread": None,
                         "passed_over": ["#65 (held back by `hands-on`)"],
                         "unchecked": None, "cut": False, "unread": None, "yielded": []}
    accepted = brief_lines([], named_one, no_plan, free_one,
                           questions=["Which stack does the demo run on?"],
                           stops=dict(by_hand))
    check("⛔ the opening is three blocks and nothing else",
          [line for line in accepted if line.startswith("**")]
          == ["**In flight**", "**Release 0.2 progress**", "**Next work**"], repr(accepted))
    check("⛔ the landed item is in flight with what it still owes, not *nothing in flight*",
          '- #70 "a landed item" is closed but not `Done`; it needs a `dev` deploy.' in accepted,
          repr(accepted))
    check("the progress is closed over total with its share, and the count in the last status",
          "- 4 of 7 items closed (57%), 3 of them `Done`." in accepted, repr(accepted))
    check("⛔ the open items are grouped by who can take them and what blocks them, by "
          "identifier, in the project's own words for a held one",
          "- 3 open, all `Todo`:" in accepted
          and '  - 1 held back by `hands-on` ("He writes it himself."): #65.' in accepted
          and "  - 1 free to start: #78." in accepted
          and "  - 1 blocked: #66 by #65." in accepted, repr(accepted))
    check("⛔ next work is ordered: what a landed item owes, a question the last save left "
          "open, then the first item that is free to start",
          [line[:2] for line in accepted[accepted.index("**Next work**") + 1:]]
          == ["1.", "2.", "3."]
          and "`dev` deploy" in accepted[-3] and "#70" in accepted[-3]
          and accepted[-2] == "2. A question the last save left open: Which stack does the "
                              "demo run on?"
          and '#78 "the title of 78"' in accepted[-1], repr(accepted[-3:]))
    check("⛔ a candidate passed over is not offered, and is not in the opening either",
          not any("#65" in line for line in accepted[accepted.index("**Next work**"):]),
          repr(accepted))
    check("⛔ no line of the accepted opening uses the procedure's own words",
          procedure_words_in(accepted) == [], repr(procedure_words_in(accepted)))
    shown_all = brief_lines([], all_of_them, no_plan, None)
    check("⛔ other open values are in the opening only where they were asked for",
          not any("1.0" in line for line in brief_lines([], picked, no_plan, None))
          and any("Release 1.0 progress" in line for line in shown_all), repr(shown_all))
    unasked_blockers = iteration(release, _ATracker(
        reads, listed=versions, held=planned, fails="blockers"), stated={"release": "0.2"})
    doubt = brief_lines([], unasked_blockers, no_plan, None)
    check("⛔ an item whose blockers went unread is not checked, never free to start",
          any("3 not checked for what blocks them" in line for line in doubt)
          and not any("free to start" in line for line in doubt)
          and any("the host said no" in one for one in unasked_blockers["why"]), repr(doubt))
    past_the_bound = iteration(release, _ATracker(reads, listed=versions, held=planned,
                                                  blockers=waits),
                               stated={"release": "0.2"}, asked=1)
    check("⛔ and neither is one past the bound on how many are asked",
          [one["blockers_read"] for one in past_the_bound["values"][0]["open_items"]]
          == [True, False, False], repr(past_the_bound))

    def gated(item: str) -> tuple[list[str], list[str], Optional[str]]:
        return {"65": (["held back by `hands-on`"], [], None),
                "66": ([], ["65"], None)}.get(
            item, ([], [], "the tracker said no" if item == "79" else None))

    takeable = next_offered(os.getcwd(), [], orderer=lambda _root: (["65", "66", "78"], "read"),
                            gate=gated)
    check("⛔ an item the ordering offers that is held back or blocked is passed over, and "
          "the first free one is the next work",
          takeable["item"] == "78" and len(takeable["passed_over"]) == 2
          and "held back by `hands-on`" in takeable["passed_over"][0]
          and "blocked by #65" in takeable["passed_over"][1], repr(takeable))
    unsure_next = next_offered(os.getcwd(), [], orderer=lambda _root: (["79"], "read"),
                               gate=gated)
    check("⛔ a candidate whose standing went unread is offered saying so, never as free",
          unsure_next["item"] == "79" and unsure_next["unchecked"] == "the tracker said no"
          and any("could not be checked" in line
                  for line in brief_lines([], no_iteration_here, no_plan, unsure_next)),
          repr(unsure_next))
    bounded = next_offered(os.getcwd(), [], orderer=lambda _root: (["65", "66", "78"], "read"),
                           gate=gated, read=2)
    check("⛔ and past the bound on candidates read none is offered, said as not checked",
          bounded["item"] is None and bounded["cut"] is True
          and any("the rest were not checked" in line
                  for line in brief_lines([], no_iteration_here, no_plan, bounded)),
          repr(bounded))
    unyielding = next_offered(os.getcwd(), [], orderer=lambda _root: (["65", "66"], "read"),
                              gate=gated)
    yielded = next_offered(os.getcwd(), [], orderer=lambda _root: (["65", "66"], "read"),
                           gate=gated, yielding=["hands-on"])
    still_held = next_offered(os.getcwd(), [],
                              orderer=lambda _root: (["65", "66", "78"], "read"),
                              gate=gated, yielding=["hands-on"])
    check("⛔ a candidate held only by a label that yields is offered once nothing else in the "
          "order is free, saying so and never as unchecked-free, and held while anything is",
          unyielding["item"] is None and yielded["item"] == "65"
          and yielded["yielded"] == ["hands-on"] and yielded["unchecked"] is not None
          and any("which yields" in line
                  for line in brief_lines([], no_iteration_here, no_plan, yielded))
          and still_held["item"] == "78", repr([unyielding, yielded, still_held]))
    check("and the yielding labels are read off the list's own entries",
          yielding_labels([{"check": "label_absent", "label": "hands-on",
                            "yields": "grouping_exhausted"},
                           {"check": "label_absent", "label": "blocked"}]) == ["hands-on"])
    board = _AProject(os.getcwd(), {
        "readiness": [{"check": "label_absent", "label": "hands-on",
                       "stop": "He writes it himself."},
                      {"check": "no_open_blockers", "stop": "It waits on another."},
                      {"check": "state_is", "roles": ["initial", "in_flight"]}],
        "deploy": [{"name": "dev", "invoke": "command", "advances": "terminal"},
                   {"name": "preview", "invoke": "command", "advances": "code_landed"},
                   {"name": "production", "invoke": "not_implemented",
                    "reason": "not built"}],
    }, release)
    a_port = _ATracker(reads)
    check("what a landed item owes is read off the project's own targets: each one advancing "
          "items past the role it stands in, the position asked of the port",
          moved_on_by(board, a_port, "code_landed")["owes"] == ["dev"]
          and moved_on_by(board, a_port, "in_flight")["owes"] == ["dev", "preview"]
          and moved_on_by(board, a_port, "terminal")["owes"] == []
          and moved_on_by(board, a_port, None)["owes"] == []
          and moved_on_by(board, None, "initial")["owes"] == [],
          repr(moved_on_by(board, a_port, "code_landed")))

    class _ATypedTracker(_ATracker):
        """A workflow per item type in which no deploy moves a task (§ 4.2)."""

        def differs_by_type(self) -> bool:
            return True

        def deploy_moves(self, role: str, item: object, /) -> str | None:
            return "a task's workflow is the person's" if item == "T-1" else None

    typed_port = _ATypedTracker(reads)
    check("⛔ under a workflow per item type, a landed item owes only the deploys that move its "
          "own type",
          moved_on_by(board, typed_port, "in_flight", "T-1")["owes"] == []
          and moved_on_by(board, typed_port, "in_flight", "B-1")["owes"] == ["dev", "preview"],
          repr(moved_on_by(board, typed_port, "in_flight", "T-1")))

    class _AClassedTracker(_ATracker):
        """#749: `Done` reached by the procedure for the paths no image is built from, and by
        the deploy for the rest (§ 4.2)."""

        def class_writer(
            self, role: str, item: object = None, paths: Sequence[str] | None = None, /,
        ) -> tuple[str | None, str | None, bool]:
            if role != "terminal":
                return "deploy", None, False
            if paths is None:
                return None, "not read", True
            if all(path == "README.md" or path.startswith("docs/") for path in paths):
                return "procedure", None, True
            return "deploy", None, True

    classed_port = _AClassedTracker(reads)
    touched: dict[str, tuple[Optional[list[str]], Optional[str]]] = {
        "70": (["README.md"], None), "71": (["app/main.py", "README.md"], None),
        "72": (None, "this tracker cannot say which change closed it"),
    }
    asked_paths: list[object] = []

    def change_of(item: object) -> tuple[Optional[list[str]], Optional[str]]:
        asked_paths.append(item)
        return touched[str(item)]

    owed_document = moved_on_by(board, classed_port, "code_landed", "70", change_of)
    owed_image = moved_on_by(board, classed_port, "code_landed", "71", change_of)
    owed_unread = moved_on_by(board, classed_port, "code_landed", "72", change_of)
    check("⛔ a landed item whose change touched only the procedure's paths owes no deploy: its "
          "move to the last status is the finishing role's, unmade (#749)",
          owed_document == {"owes": [], "finishing": ["terminal"], "writer_unread": None},
          repr(owed_document))
    check("and one whose change touched code owes the deploy, as before",
          owed_image == {"owes": ["dev"], "finishing": [], "writer_unread": None},
          repr(owed_image))
    check("⛔ and one whose change went unread is said as unread, never as owing a deploy",
          owed_unread == {"owes": [], "finishing": [],
                          "writer_unread": "this tracker cannot say which change closed it"},
          repr(owed_unread))
    before = len(asked_paths)
    check("⛔ the change is read only for a status several writers reach, and once an item",
          moved_on_by(board, classed_port, "in_flight", "70", change_of)["owes"] == ["preview"]
          and len(asked_paths) == before + 1
          and moved_on_by(board, a_port, "code_landed", "70", change_of)["owes"] == ["dev"]
          and len(asked_paths) == before + 1, repr(asked_paths))
    finishing_one = iteration(release, _ATracker(reads, listed=versions, held=planned),
                              stated={"release": "0.2"})
    finishing_value = finishing_one["values"][0]
    landed_one = finishing_value["landed"][0]

    def owed_into(owed: Owed) -> None:
        # What `brief` writes onto a landed item, from `moved_on_by`'s own answer.
        landed_one["owes"], landed_one["finishing"] = owed["owes"], owed["finishing"]
        landed_one["writer_unread"] = owed["writer_unread"]

    owed_into(owed_document)
    finishing_lines = brief_lines([], finishing_one, no_plan, None)
    check("⛔ the brief names that move as the finishing role's and never a deploy, in flight "
          "and as the next work",
          '- #70 "a landed item" is closed but not `Done`; its move to `Done` is the finishing '
          "role's, after its merge, and was not made." in finishing_lines
          and any(line.startswith("1. Make the finishing role's move of #70") and "`Done`" in line
                  for line in finishing_lines)
          and not any("deploy," in line or "needs a" in line for line in finishing_lines),
          repr(finishing_lines))
    owed_into(owed_unread)
    unread_lines = brief_lines([], finishing_one, no_plan, None)
    check("and a writer that went unread is said as unread, with no deploy named",
          '- #70 "a landed item" is closed but not `Done`; which writer moves it on went '
          "unread." in unread_lines
          and not any("deploy" in line for line in unread_lines), repr(unread_lines))
    owed_into(owed_image)
    image_lines = brief_lines([], finishing_one, no_plan, None)
    check("and an item in the deploy's class is said as needing that deploy, as before",
          '- #70 "a landed item" is closed but not `Done`; it needs a `dev` deploy.' in image_lines
          and not any("finishing role" in line for line in image_lines), repr(image_lines))

    class _AOneWriterTracker(_ATracker):
        """Every status written by one stated writer, `procedure` or `automation` (§ 4.2)."""

        def __init__(self, operations: set[str], writer: str) -> None:
            super().__init__(operations)
            self.writer = writer

        def class_writer(
            self, role: str, item: object = None, paths: Sequence[str] | None = None, /,
        ) -> tuple[str | None, str | None, bool]:
            return self.writer, None, False

    by_procedure = moved_on_by(board, _AOneWriterTracker(reads, "procedure"), "in_flight", "70",
                               change_of)
    by_automation = moved_on_by(board, _AOneWriterTracker(reads, "automation"), "in_flight",
                                "70", change_of)
    check("⛔ a status one writer states names a deploy only where that writer is the deploy: "
          "the procedure's terminal status is the finishing role's move, and a status below it "
          "the procedure writes is nobody's here",
          by_procedure == {"owes": [], "finishing": ["terminal"], "writer_unread": None}
          and by_automation == {"owes": [], "finishing": [], "writer_unread": None},
          repr([by_procedure, by_automation]))
    twice = _AProject(os.getcwd(), {"deploy": [
        {"name": "dev", "invoke": "command", "advances": "terminal"},
        {"name": "staging", "invoke": "command", "advances": "terminal"}]}, release)
    before = len(asked_paths)
    check("⛔ and the change is read once for an item, however many targets reach a status "
          "several writers reach",
          moved_on_by(twice, classed_port, "code_landed", "71", change_of)["owes"]
          == ["dev", "staging"] and len(asked_paths) == before + 1, repr(asked_paths))

    class _ACloser:
        """A tracker naming the changes that closed an item, for `closing_paths`."""

        def __init__(self, answers: dict[str, Value], can: bool = True) -> None:
            self.answers = answers
            self.can = can
            self.asked: list[str] = []

        def implements(self, operation: str, /) -> bool:
            return self.can and operation == "read_closing_change"

        def invoke(self, operation: str, *args: object, **kwargs: object) -> _AnAnswer:
            self.asked.append(str(args[0]))
            return _AnAnswer(self.answers.get(str(args[0])))

    files: dict[str, tuple[int, str, str]] = {
        "5": (0, "README.md\ndocs/a.md\n", ""), "6": (0, "app/main.py\n", ""),
        "7": (1, "", "gh: API rate limit exceeded (HTTP 403)"),
    }
    host_asked: list[str] = []

    def a_host(command: Sequence[str]) -> tuple[int, str, str]:
        number = command[3].split("/pulls/")[1].split("/")[0]
        host_asked.append(number)
        return files[number]

    closer = _ACloser({
        "1": {"change": 6, "merged": True, "references": [
            {"change": 5, "merged": True}, {"change": 9, "merged": False},
            {"change": 6, "merged": True}]},
        "2": {"change": 5, "merged": True},
        "3": {"change": 4, "merged": False, "references": [{"change": 4, "merged": False}]},
        "4": {"change": 7, "merged": True}, "8": {"change": 6, "merged": True},
    })
    reader = closing_paths(closer, "o/r", a_host)
    both_merged, one_answer, unmerged = reader("1"), reader("2"), reader("3")
    check("⛔ the closing changes' paths are every merged reference's together, a single answer "
          "read where no references come back, and an item no merged change closed is unread",
          both_merged == (["README.md", "app/main.py", "docs/a.md"], None)
          and one_answer == (["README.md", "docs/a.md"], None)
          and unmerged == (None, "no merged change closed it")
          and host_asked == ["5", "6", "5"], repr([both_merged, one_answer, unmerged, host_asked]))
    limited, after = reader("4"), reader("8")
    check("⛔ a refusal is held: the next item is not asked of the tracker or the host again",
          limited[0] is None and "change #7 went unread" in (limited[1] or "")
          and "rate limit" in (limited[1] or "") and after == limited
          and host_asked == ["5", "6", "5", "7"] and closer.asked == ["1", "2", "3", "4"],
          repr([limited, after, host_asked, closer.asked]))
    check("and a tracker that cannot name the change, or no repository, is unread and asks "
          "the host nothing",
          closing_paths(_ACloser({}, can=False), "o/r", a_host)("1")
          == (None, "this tracker cannot say which change closed it")
          and closing_paths(closer, None, a_host)("2")
          == (None, "the repository its changes are in could not be read")
          and host_asked == ["5", "6", "5", "7"], repr(host_asked))
    check("and the label checks are read off the project's own readiness list",
          label_checks(board.get("readiness")) == by_hand, repr(label_checks(board.get("readiness"))))
    check("the statuses a start accepts are the readiness list's own, and the first one "
          "where it lists none",
          startable_roles(board.get("readiness")) == ("initial", "in_flight")
          and startable_roles([]) == ("initial",), repr(startable_roles(board.get("readiness"))))

    odd_ones: dict[str, list[Value]] = {"0.2": [
        {"number": 5, "state": "open", "status": "Triage"},
        {"number": 6, "state": "closed", "status": "Triage"},
        {"number": 70, "state": "open", "status": "Merged"},
        {"number": 9, "title": "a dropped item", "state": "closed",
         "state_reason": "not_planned", "status": "Todo"},
        {"number": 78, "state": "open", "status": "Todo"},
    ]}
    odd = iteration(release, _ATracker(reads, listed=versions, held=odd_ones),
                    stated={"release": "0.2"})
    odd_value = odd["values"][0]
    odd_lines = brief_lines([], odd, no_plan, None)
    check("⛔ an open item nothing here places is named, and is never *nothing open*",
          odd_value["unplaced"] == 2 and odd_value["unplaced_items"] == ["5"]
          and "- 2 in a state nothing here maps, open: #5." in odd_lines
          and not any("Nothing open" in line for line in odd_lines), repr(odd_lines))
    only_adrift = brief_lines([], iteration(
        release, _ATracker(reads, listed=versions, held={"0.2": odd_ones["0.2"][:1]}),
        stated={"release": "0.2"}), no_plan, None)
    check("⛔ nor where it is the only open item of the value",
          not any("Nothing open" in line for line in only_adrift)
          and any("#5" in line for line in only_adrift), repr(only_adrift))
    check("⛔ an open item whose status is past the ones a start accepts is already started, "
          "with its status, never free to start",
          "  - 1 already started: #70 (`Merged`)." in odd_lines
          and "  - 1 free to start: #78." in odd_lines, repr(odd_lines))
    check("⛔ an item the host closed without its work is counted closed and owes nothing",
          odd_value["closed"] == 1 and odd_value["landed"] == []
          and not any("#9" in line for line in odd_lines), repr(odd_lines))
    accepting = iteration(release, _ATracker(reads, listed=versions, held=odd_ones),
                          stated={"release": "0.2"}, startable=("initial", "code_landed"))
    check("a status the project's own start accepts is not *already started*",
          [one["started"] for one in accepting["values"][0]["open_items"]] == [False, False],
          repr(accepting["values"][0]["open_items"]))
    keyed_value: Grouped = {
        "grouping": "sprint", "label": "Sprint", "value": "4", "marked_current": True,
        "stated": False, "ordered": False, "closed_value": False, "shown": True, "closed": 0,
        "done": 0,
        "bar": "Done", "open": 1,
        "unplaced": 0, "unplaced_items": [], "landed": [], "cut": False, "due": None,
        "unread": None,
        "open_items": [{"item": "PRJ-12", "title": None, "status": "Todo", "role": "initial",
                        "started": False, "stopped_by": [], "blocked_by": [],
                        "blockers_read": True, "owes": [], "finishing": [],
                        "writer_unread": None}],
    }
    keyed_flight: Flight = {
        "item": "12", "title": "a title", "title_unread": None, "branch": "feature/12-a",
        "change": None, "change_unread": False, "working_copy": None, "mine": False,
        "landed": False, "holder": HELD_ELSEWHERE, "said": "held", "unestablished": [],
    }
    keyed_lines = brief_lines(
        [{"root": ".", "checked": [], "unread": [], "why": [], "items": [keyed_flight]}],
        {"values": [keyed_value], "unread": [], "why": []}, no_plan, None)
    check("⛔ an item in flight under its bare number is already started where the tracker "
          "names it by its key",
          "  - 1 already started: PRJ-12." in keyed_lines
          and not any("free to start" in line for line in keyed_lines), repr(keyed_lines))
    still_waiting = blockers_of(_ATracker(reads, blockers={"78": [
        {"number": 61, "state": "closed", "state_reason": "not_planned"},
        {"number": 62, "state": "closed", "state_reason": "completed"},
        {"number": 63, "state": "open", "repo": "another/place"},
        {"number": 64, "state": "open", "repo": "Here/Now"},
    ]}), "78", "here/now")
    check("⛔ a blocker closed without its work still blocks, one that landed does not, and "
          "one held in another repository is named with it",
          still_waiting == (["61", "another/place#63", "64"], None), repr(still_waiting))
    # --- the bar a blocker clears at, § 5's `clears_at` (#748) ---------------------------
    ladder_blockers: list[Value] = [
        {"number": 71, "state": "open", "status": "Merged"},
        {"number": 72, "state": "open", "status": "Published"},
        {"number": 73, "state": "open", "status": "Done"},
        {"number": 77, "state": "open", "status": "Accepted"},
        {"number": 74, "state": "open", "status": "In Progress"},
        {"number": 75, "state": "closed", "state_reason": "not_planned"},
        {"number": 76, "state": "open", "status": "Somewhere nobody mapped"},
    ]

    def waiting_at(bar: str | None) -> tuple[list[str], Optional[str]]:
        held = _ATracker(reads, blockers={"79": ladder_blockers})
        return blockers_of(held, "79") if bar is None else blockers_of(held, "79", None, bar)

    check("⛔ `clears_at: code_landed` clears a blocker at code_landed, deployed, accepted and "
          "terminal, and not one short of it",
          waiting_at("code_landed") == (["74", "75", "76"], None), repr(waiting_at("code_landed")))
    check("⛔ with no bar stated, a blocker at code_landed, deployed or accepted still blocks",
          waiting_at(None) == (["71", "72", "77", "74", "75", "76"], None)
          and waiting_at("terminal") == waiting_at(None), repr(waiting_at(None)))
    check("⛔ a blocker closed without its work blocks at every bar, terminal included, and one "
          "whose standing could not be placed reads as open at every bar",
          all({"75", "76"} <= set(waiting_at(bar)[0])
              for bar in (None, "in_flight", "code_landed", "deployed", "terminal")),
          repr([waiting_at(bar) for bar in ("in_flight", "deployed")]))
    stated_bar: Value = [
        {"check": "state_is", "roles": ["initial"]},
        {"check": "no_open_blockers", "clears_at": "code_landed", "stop": "Waits."},
    ]
    check("the bar is read off the list's own `no_open_blockers` entry, terminal where it states "
          "none or carries no such entry",
          blocker_bar(stated_bar) == "code_landed"
          and blocker_bar([{"check": "no_open_blockers", "stop": "Waits."}]) == TERMINAL
          and blocker_bar([]) == TERMINAL and blocker_bar(None) == TERMINAL)
    bar_gate = gate_from(_ATracker(reads, blockers={"79": ladder_blockers}), os.getcwd(), (), {},
                         clears_at="code_landed")
    bar_listing = iteration(release, _ATracker(
        reads, listed=versions, held=planned, blockers={"78": ladder_blockers}),
        stated={"release": "0.2"}, clears_at="code_landed")
    listed_78 = next(one for one in bar_listing["values"][0]["open_items"]
                     if one["item"] == "78")
    check("⛔ the start gate and the progress listing give the verdict `blockers_of` gives under "
          "the one bar",
          bar_gate("79") == ([], ["74", "75", "76"], None)
          and listed_78["blocked_by"] == ["74", "75", "76"] and listed_78["blockers_read"],
          repr([bar_gate("79"), listed_78]))
    two_groupings: dict[str, Block] = {"release": {"current": "stated"},
                                       "sprint": {"current": "discoverable"}}
    half_read = iteration(two_groupings, _ATracker(
        reads | {"read_current_grouping"}, current={"value": None}, listed=versions,
        held=planned))
    half_lines = brief_lines([], half_read, no_plan, None)
    check("⛔ a grouping whose value went unread is said beside the one that was shown",
          any("Release 0.2 progress" in line for line in half_lines)
          and any("Went unread: the current sprint" in line for line in half_lines),
          repr(half_lines))
    beside_marked = iteration({"sprint": {"current": "discoverable"}}, _ATracker(
        reads | {"read_current_grouping"}, current={"value": "4", "name": "Sprint 4"},
        listed={"open": [{"value": "4"}, {"value": "5"}], "unplaced": []}), every=True)
    check("every open value is shown where asked for under a marked value too, the marked "
          "one once",
          [(one["value"], one["marked_current"], one["shown"]) for one in beside_marked["values"]]
          == [("Sprint 4", True, True), ("5", False, True)], repr(beside_marked))
    many = _ATracker(reads, listed={"open": [{"value": str(number)} for number in range(60)],
                                    "unplaced": []})
    bounded_values = iteration(release, many)
    check("⛔ the open values counted are held to a bound, and the rest are named as not "
          "counted in the opening, never dropped",
          len(many.counted) == VALUES_COUNTED
          and any(f"{60 - VALUES_COUNTED} more open release value(s), not counted" in line
                  for line in brief_lines([], bounded_values, no_plan, None)),
          repr(len(many.counted)))
    started_gate = gate_from(
        _ATracker(reads, words={"80": "Merged"}, labels={"81": [{"name": "hands-on"}]},
                  blockers={"82": [{"number": 65, "state": "open"}]}),
        os.getcwd(), by_hand, {"PRJ-12": keyed_value["open_items"][0]})
    check("⛔ a candidate the iteration did not read is asked of the tracker: one already "
          "started, one held back and one blocked are each stopped on, and a known one is "
          "found under either form of its identifier",
          started_gate("80") == (["already in `Merged`"], [], None)
          and started_gate("81") == (["held back by `hands-on`"], [], None)
          and started_gate("82") == ([], ["65"], None)
          and started_gate("12") == ([], [], None),
          repr([started_gate(one) for one in ("80", "81", "82", "12")]))
    blind = iteration(release, _ATracker(set()))
    check("⛔ a tracker that marks none and lists none is unread",
          blind["values"] == [] and len(blind["unread"]) == 1, repr(blind))


def _listed_under(printed: str) -> tuple[Optional[dict[str, Change]], Optional[str]]:
    """`open_changes` with the host's client refusing the list, printing `printed`.

    The remote, the host's address and the client are stood in for, so the one call
    that reaches the host is the planted refusal.
    """
    import shutil  # noqa: PLC0415 -- the client `open_changes` looks for
    import subprocess  # noqa: PLC0415 -- the client `open_changes` runs

    def a_remote(_root: str, _remote: str) -> str:
        return "a-remote"

    def a_slug(_url: str) -> str:
        return "an-owner/a-name"

    def a_client(_name: str) -> str:
        return "a-client"

    def refused(command: list[str], **_keywords: object) -> object:
        return subprocess.CompletedProcess(command, 1, "", printed)

    held = (carrier.remote_url, carrier.host_slug)
    held_which: object = shutil.which
    held_run: object = subprocess.run
    setattr(carrier, "remote_url", a_remote)
    setattr(carrier, "host_slug", a_slug)
    setattr(shutil, "which", a_client)
    setattr(subprocess, "run", refused)
    try:
        return open_changes(".", "origin")
    finally:
        setattr(carrier, "remote_url", held[0])
        setattr(carrier, "host_slug", held[1])
        setattr(shutil, "which", held_which)
        setattr(subprocess, "run", held_run)


def self_test() -> int:  # noqa: PLR0915 -- one suite, read top to bottom
    import io  # noqa: PLC0415 -- the arm that hands `main` a payload
    import tempfile  # noqa: PLC0415 -- the arms that need a tree

    failures: list[str] = []
    ran = 0

    def check(label: str, condition: object, detail: str = "") -> None:
        nonlocal ran
        ran += 1
        if condition:
            print(f"  ok    {label}")
        else:
            failures.append(label)
            print(f"  FAIL  {label}" + (f": {detail}" if detail else ""))

    live = config.load(config.REPO_ROOT)

    print("the readings, in the procedure's order rather than a configuration's")
    taken = readings(live)
    check(
        "every reading the procedure states comes back, in its order",
        [entry["reading"] for entry in taken] == ORDER,
        f"came back {[e['reading'] for e in taken]!r}",
    )
    check(
        "and each one names what it reads",
        all(entry["reads"] for entry in taken),
        f"came back {taken!r}",
    )
    check(
        "every reading this module places names what it reads",
        set(ORDER) <= set(READS),
        f"placed {ORDER!r} and names {sorted(READS)!r}",
    )
    # ⛔ The store reading, now that it has a store to read (§ 25), asserted in
    # both directions over the two configurations that produce them rather than
    # as an equivalence against a set written here -- a set would make this an
    # assertion about this file's own spelling.
    class _Stating:
        """A configuration this reader cannot produce, for the state it must read.

        § 25 refuses a project that runs the memory third and states no block, so
        this is a state no loadable configuration here reaches -- and it is the
        one a tree cut before § 25 is in, § 1 resolving such a tree against its
        own surface. The permissive reading of it restates a recalled fact as
        current, which is what makes the arm worth an object.
        """

        def __init__(self, **values: Value) -> None:
            self.values = values

        def get(self, path: str, default: Value = None) -> Value:
            return self.values.get(path, default)

    carried = [e for e in taken if e["reading"] == MEMORY_READING]
    check(
        "this project carries the block, so both arms below are asked",
        bool(carried) and live.get(f"{MEMORY_KEY}.carrier") is not None,
        f"came back {carried!r} -- with no block the arms assert nothing",
    )
    check(
        "a store the project carries is reported available",
        all(entry["available"] for entry in carried),
        f"came back {carried!r}",
    )
    absent = readings(_Stating(), tracker=None)
    check(
        "a store no block states is reported unavailable rather than dropped",
        all(
            entry["available"] is False
            for entry in absent
            if entry["reading"] == MEMORY_READING
        ),
        f"came back {absent!r}",
    )
    # ⛔ The one thing holding this module's reading to the surface's own
    # spelling. A block renamed on the surface would otherwise leave every
    # project's memory reading reported unavailable, in silence and green.
    with config.open_surface(config.SURFACE) as handle:
        check(
            "the block this module reads is one the surface declares",
            f"{MEMORY_KEY}.carrier" in config.surface_keys(handle.read()),
            f"`{MEMORY_KEY}.carrier` is declared nowhere on the surface",
        )
    check(
        "the reading nothing here can answer comes back unanswered, not absent",
        all(
            entry["available"] is None
            for entry in taken
            if entry["reading"] in ANSWERED_ELSEWHERE
        ),
        f"came back {taken!r}",
    )
    check(
        "the store reading and the unanswerable one are each placed",
        {MEMORY_READING} | ANSWERED_ELSEWHERE <= set(ORDER),
        f"{{{MEMORY_READING!r}}} | {ANSWERED_ELSEWHERE!r} against {ORDER!r}",
    )
    said = report_for(live, taken)
    check(
        "this project's own absences are each said out loud",
        any("mechanics" in line for line in said),
        f"said {said!r}",
    )
    # ⛔ The reading's § 24 obligation is in the report wherever the store is
    # carried, and it is the premise rather than the store that has to be named:
    # a report naming where memory is leaves the role to invent the check, which
    # is the restatement § 24 forbids.
    #
    # ⚠️ Labelled for what it checks and no more. It is green off whichever arm
    # this project's own carrier reaches, and under `derived` that is the sentence
    # saying a premise is **not** to be expected -- so the arm holds that the word
    # is in the report and not that the report says the entry carries one. Which
    # arm says what is the pair below. Found by review on the change that added
    # the derived arm: the label read as a content claim it had stopped making.
    check(
        "this project's own carrier, whichever it is, is reported with a word "
        "about the premise rather than about where the store is",
        any("premise" in line for line in said),
        f"said {said!r}",
    )
    # ⛔ The two carriers are reported apart, and the derived arm is asserted
    # **negatively** as well: what was wrong before was not an omission but a
    # claim, this project being told each recalled fact carried a provenance when
    # the admission that would have written one never ran (§ 25). ⚠️ Each arm is
    # built rather than taken from `live`, so the pair is asked whichever carrier
    # this repository comes to state.
    derived_said = report_for(
        _Stating(**{f"{MEMORY_KEY}.carrier": "derived"}),
        readings(_Stating(**{f"{MEMORY_KEY}.carrier": "derived"}), tracker=None),
    )
    check(
        "a derived store is reported as one whose entries went through no admission",
        any("admission" in line and "unchecked" in line for line in derived_said),
        f"said {derived_said!r}",
    )
    check(
        "and never as one whose facts carry a provenance",
        not any("fact carries its provenance" in line for line in derived_said),
        f"said {derived_said!r} -- a store with no admission behind it has no "
        "provenance in any entry it did not get elsewhere, and a report claiming "
        "one is the restatement § 24 refuses said by the report meant to prevent "
        "it",
    )
    # ⛔ The value a fact with no provenance reads as is in the line, and is the
    # carrier's own rather than a word spelled here: a copy would let this role
    # be told one thing while `recall` answers another. ⚠️ Found by review on this
    # change -- the claim was in the report and in no assertion.
    check(
        "the derived line names what such a fact reads as, out of the carrier "
        "that owns the word",
        any(f"**{save.UNSTATED_READS_AS}**" in line for line in derived_said),
        f"said {derived_said!r} against {save.UNSTATED_READS_AS!r}",
    )
    # ⛔ And it is an expectation rather than a claim about every entry, which is
    # the half the first form of this line got wrong: nothing stops an entry in
    # the form from sitting in a derived store, and `recall` reads one back whole.
    # ⚠️ Found by review on this change, reproduced against `save.recalled`.
    check(
        "and it says to expect neither field rather than that no entry states them",
        any("expect neither" in line for line in derived_said)
        and not any("none of them states" in line for line in derived_said),
        f"said {derived_said!r} -- an absolute here is falsified by the command "
        "this role runs on the entries",
    )
    recalled_entry: tuple[int, save.Recalled] = save.recalled(
        "fact: a fact in the form, in a store whose carrier is derived\n"
        "provenance: measured\n"
        "source: a command somebody ran\n"
        "premise: the command stops answering that way\n",
        "holds",
    )
    in_the_form = recalled_entry[1]
    check(
        "which the carrier's own reading of such an entry is what falsifies",
        in_the_form["reads_as"] == "measured"
        and in_the_form["standing"] == save.CURRENT,
        f"the carrier read {in_the_form!r} -- if this came back unstated the "
        "absolute would have been true and the line above over-careful",
    )
    pinned_said = report_for(
        _Stating(**{f"{MEMORY_KEY}.carrier": "path"}),
        readings(_Stating(**{f"{MEMORY_KEY}.carrier": "path"}), tracker=None),
    )
    check(
        "a pinned store is reported as one whose entries do carry both fields",
        any("fact carries its provenance" in line for line in pinned_said),
        f"said {pinned_said!r}",
    )
    absent_said = report_for(_Stating(), readings(_Stating(), tracker=None))
    check(
        "and a store no block states is reported as a reading nobody took",
        any(MEMORY_KEY in line and "could not check" in line for line in absent_said),
        f"said {absent_said!r}",
    )
    # ⛔ The project that keeps no memory, which is a shipped configuration and
    # not a built fixture -- and which this role runs for whatever `session.parts`
    # says. ⚠️ Found by review on this change, reproduced: this reading came back
    # **available** for it, which is a load told to check a recalled fact against
    # a store the project states it keeps none of.
    keeps_none = _Stating(**{f"{MEMORY_KEY}.carrier": "none"})
    kept = readings(keeps_none, tracker=None)
    check(
        "a store the project states it keeps none of is not reported available",
        all(
            entry["available"] is False
            for entry in kept
            if entry["reading"] == MEMORY_READING
        ),
        f"came back {kept!r}",
    )
    # ⛔ And the two absences are reported apart, because they license different
    # next steps: a stated decision, against a block nothing declares.
    kept_said = report_for(keeps_none, kept)
    check(
        "and it is reported as a stated decision rather than as a block that is missing",
        any("keeps" in line and "none of" in line for line in kept_said)
        and not any("carries no such block" in line for line in kept_said),
        f"said {kept_said!r}",
    )

    # ⛔ The other arm of the environment reading, which this project cannot
    # reach: where the project does point at a setup, the pointer's own value is
    # what the role is handed — a report naming only that one exists leaves the
    # role with nothing to read and no key it may read it from.
    class _Points:
        def __init__(self, at: str) -> None:
            self.at = at

        def get(self, key: str) -> Value:
            if key == "branch_model.mechanics":
                return self.at
            carriers: Block = {"carriers": {ROLE: "skill"}}
            return carriers.get(key)

        def unavailable(self) -> list[str]:
            return []

    pointed = _Points("tools/stand-up-the-stack")
    check(
        "a project that points at its own setup is handed the pointer's value",
        any("tools/stand-up-the-stack" in line
            for line in report_for(pointed, readings(pointed))),
        f"said {report_for(pointed, readings(pointed))!r}",
    )
    check(
        "and a tree-per-item project is told to sweep the checkout's store too",
        any("checkout" in line for line in said),
        f"said {said!r}",
    )
    # The item reading's availability is the port's answer and never a second one.
    class _Says:
        def __init__(self, answer: bool) -> None:
            self.answer = answer

        def implements(self, _operation: str) -> bool:
            return self.answer

    check(
        "the item reading follows the port rather than answering for it",
        readings(live, tracker=_Says(False))[1]["available"] is False
        and readings(live, tracker=_Says(True))[1]["available"] is True,
        f"came back {readings(live, tracker=_Says(False))[1]!r}",
    )
    # ⛔ And each of those states has its own line in the report, asserted on the
    # state rather than on the happy path: an item the port cannot read and an
    # item nothing asked about are different sentences to whoever reads this.
    unreadable = report_for(live, readings(live, tracker=_Says(False)))
    check(
        "an item the port cannot read is reported as unread, not as empty",
        any("names the item" in line and "unread" in line for line in unreadable),
        f"said {unreadable!r}",
    )
    check(
        "and an item nothing asked about is reported as unanswered",
        any("could not be asked about" in line for line in said),
        f"said {said!r}",
    )

    print()
    print("where the work is: the two readings that look like nothing to do")
    with tempfile.TemporaryDirectory() as directory:
        _origin, tree = _a_world(Path(directory))
        found = position(tree, base="main")
        check("a fresh branch names itself", found.get("branch") == "feature/31-a-branch")
        check(
            "and the item its name carries",
            found.get("item_in_branch") == "31",
            f"came back {found.get('item_in_branch')!r}",
        )
        check(
            "a branch with no ref on the remote is reported as unpublished",
            found.get("unpushed_branch") is True and found.get("published_ref") is None,
            f"came back {found!r}",
        )
        check(
            "and the position names the fetch it did not do",
            "nothing here fetched" in found.get("as_of", ""),
            f"came back {found.get('as_of')!r}",
        )

        _a_commit(tree, "work.txt")
        found = position(tree, base="main")
        check(
            "a commit that is nowhere else is counted as unpushed",
            found.get("unpushed_count") == 1,
            f"came back {found.get('unpushed_count')!r} from {found.get('unpushed')!r}",
        )
        check(
            "and named, not only counted",
            any("work.txt" in line for line in found.get("unpushed", [])),
            f"came back {found.get('unpushed')!r}",
        )
        check(
            "and the report says so in words",
            any("nothing outside this tree has" in line for line in found.get("report", [])),
            f"reported {found.get('report')!r}",
        )
        check(
            "the position against the base is read",
            found.get("ahead_of_base") == 1 and found.get("behind_base") == 0,
            f"came back {found!r}",
        )

        import subprocess  # noqa: PLC0415 -- the fixture's own git

        subprocess.run(["git", "-C", tree, "push", "--quiet", "-u", "origin",
                        "feature/31-a-branch"], capture_output=True, text=True, check=True)
        found = position(tree, base="main")
        check(
            "a pushed branch has nothing unpushed",
            found.get("unpushed_count") == 0 and found.get("published_ref")
            == "origin/feature/31-a-branch",
            f"came back {found!r}",
        )
        _a_commit(tree, "more.txt")
        found = position(tree, base="main")
        check(
            "and a commit after the push is unpushed again",
            found.get("unpushed_count") == 1 and found.get("ahead_of_published") == 1,
            f"came back {found!r}",
        )
        # ⛔ The behind-the-remote arm, planted by moving the published ref from
        # a second clone: the one direction a sweep reading only this tree cannot
        # see, and the one that reads as nothing to do.
        other = Path(directory) / "another-clone"
        subprocess.run(["git", "clone", "--quiet", "-b", "feature/31-a-branch",
                        _origin, str(other)], capture_output=True, text=True, check=True)
        for key, value in (("user.email", "b@tree"), ("user.name", "B Tree")):
            subprocess.run(["git", "-C", str(other), "config", key, value], check=True)
        _a_commit(str(other), "theirs.txt")
        subprocess.run(["git", "-C", str(other), "push", "--quiet", "origin",
                        "feature/31-a-branch"], capture_output=True, text=True, check=True)
        subprocess.run(["git", "-C", tree, "fetch", "--quiet", "origin"],
                       capture_output=True, text=True, check=True)
        found = position(tree, base="main")
        check(
            "a branch behind its own published ref is reported as behind",
            found.get("behind_published") == 1,
            f"came back {found!r}",
        )
        check(
            "and the report names what moved the claim's ref",
            any("moved the claim" in line for line in found.get("report", [])),
            f"reported {found.get('report')!r}",
        )
        # ⛔ The hazard § 10 names: an upstream pointing at the base.
        subprocess.run(["git", "-C", tree, "branch", "--set-upstream-to", "origin/main"],
                       capture_output=True, text=True, check=True)
        found = position(tree, base="main")
        check(
            "an upstream pointing at the base is named as the hazard it is",
            found.get("upstream_is_base") is True
            and any("writes to the base" in line for line in found.get("report", [])),
            f"came back {found!r}",
        )
        (Path(tree) / "untracked.txt").write_text("not committed\n", encoding="utf-8")
        found = position(tree, base="main")
        check(
            "an untracked file is in the dirty reading",
            any("untracked.txt" in line for line in found.get("dirty", [])),
            f"came back {found.get('dirty')!r}",
        )
        check(
            "and the report states that nothing was moved",
            any("Nothing was stashed" in line for line in found.get("report", [])),
            f"reported {found.get('report')!r}",
        )
        # ⚠️ The green side of the same arm: a path that is not a repository is
        # reported as that rather than raising out of a read-only sweep.
        plain = Path(directory) / "not-a-repository"
        plain.mkdir()
        found = position(str(plain))
        check(
            "a path that is no repository is reported, not raised",
            any("not a git repository" in line for line in found.get("unestablished", [])),
            f"came back {found!r}",
        )
        # ⛔ The four readings a position can be wrong about rather than silent
        # on, each planted on a real repository because each was found by review
        # reporting something false with a straight face.
        empty_repo = Path(directory) / "no-commit-yet"
        subprocess.run(["git", "init", "--quiet", "-b", "main", str(empty_repo)], check=True)
        found = position(str(empty_repo))
        check(
            "a repository with no commit is reported as that, not as no repository",
            any("no commit on its checked-out branch" in line
                for line in found.get("unestablished", []))
            and not any("not a git repository" in line
                        for line in found.get("unestablished", [])),
            f"came back {found!r}",
        )
        check(
            "and it still names the branch that exists",
            found.get("branch") == "main",
            f"came back {found.get('branch')!r}",
        )
        # A repository with no remote: the one derivation of a base falls back to
        # this branch, and counting a branch against itself is a reading nobody
        # took rather than a pair of zeroes.
        alone = Path(directory) / "no-remote"
        subprocess.run(["git", "init", "--quiet", "-b", "main", str(alone)], check=True)
        for key, value in (("user.email", "c@tree"), ("user.name", "C Tree")):
            subprocess.run(["git", "-C", str(alone), "config", key, value], check=True)
        _a_commit(str(alone), "first.txt")
        subprocess.run(["git", "-C", str(alone), "checkout", "--quiet", "-b",
                        "feature/7-alone"], check=True)
        _a_commit(str(alone), "second.txt")
        found = position(str(alone))
        check(
            "a repository with no remote reports the base as unread, never as zero",
            "behind_base" not in found and "ahead_of_base" not in found
            and any("which is this branch" in line
                    for line in found.get("unestablished", [])),
            f"came back {found!r}",
        )
        check(
            "and its own commits are still reported as unpushed",
            found.get("unpushed_count") == 2,
            f"came back {found.get('unpushed_count')!r}",
        )
        # A detached head: every other reading is about a position nothing owns.
        sha = subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["git", "-C", tree, "checkout", "--quiet", "--detach", sha],
                       capture_output=True, text=True, check=True)
        found = position(tree, base="main")
        check(
            "a detached tree is reported as on no branch at all",
            found.get("detached") is True
            and any("no branch at all" in line for line in found.get("report", [])),
            f"came back {found!r}",
        )
        subprocess.run(["git", "-C", tree, "checkout", "--quiet", "feature/31-a-branch"],
                       capture_output=True, text=True, check=True)
        # A base ref that is not there at all, which is a reading unread rather
        # than a position of zero.
        found = position(tree, base="no-such-base")
        check(
            "a base ref this tree does not have is reported unread",
            "behind_base" not in found
            and any("could be counted" in line for line in found.get("unestablished", [])),
            f"came back {found!r}",
        )

        # ⛔ A tree cut from a grouping's branch names the base its claim recorded
        # (§ 10), and its upstream hazard is that branch's tracking ref. The
        # remote's default has moved past the cut, so a report deriving the base
        # again names `main` and misses an upstream that writes to `release/x`.
        cut = Path(directory) / "cut-from-a-grouping"
        _origin, grouped = _a_world(cut, branch="feature/7-x")
        subprocess.run(["git", "-C", grouped, "push", "--quiet", "origin", "main:release/x"],
                       capture_output=True, text=True, check=True)
        _a_commit(grouped, "mine.txt")
        subprocess.run(["git", "-C", grouped, "branch", "--set-upstream-to",
                        "origin/release/x"], capture_output=True, text=True, check=True)
        found = position(grouped)
        check(
            "with nothing recorded the base is the remote's default, as it always was",
            found.get("base") == "main" and found.get("upstream_is_base") is False,
            f"came back {found!r}",
        )
        carrier.record_base(grouped, "feature/7-x", "release/x")
        found = position(grouped)
        check(
            "⛔ with `release/x` recorded the base named is `release/x`",
            found.get("base") == "release/x",
            f"came back {found.get('base')!r}",
        )
        check(
            "⛔ and an upstream of `origin/release/x` is flagged as the hazard",
            found.get("upstream_is_base") is True
            and any("writes to the base" in line for line in found.get("report", [])),
            f"came back {found!r}",
        )
        carrier.record_base(grouped, "feature/7-x", "release/gone")
        subprocess.run(["git", "-C", grouped, "update-ref", "refs/remotes/origin/release/gone",
                        "refs/remotes/origin/release/x"], capture_output=True, text=True,
                       check=True)
        found = position(grouped)
        check(
            "⛔ a recorded base the remote carries no branch for is unestablished, never "
            "the default and never a tracking ref left here",
            found.get("base") is None and "behind_base" not in found
            and any("release/gone" in line for line in found.get("unestablished", [])),
            f"came back {found!r}",
        )

    print()
    print("what the last pass was doing, and what a compaction left of it")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        work = root / "a-tree"
        work.mkdir()
        store = root / "store"
        derived = store_dir_for(work, store)
        if derived is None:
            raise AssertionError("a store named on the invocation derives no directory")
        check(
            "the store directory is derived by the harness's own convention",
            derived.name == re.sub(r"[^A-Za-z0-9-]", "-", os.path.realpath(str(work))),
            f"came back {derived.name!r}",
        )
        # ⛔ The derivation a role actually gets, with no store named: every
        # assertion passing `--store` left the production path asserted nowhere.
        # Found by review on this change.
        production = store_dir_for(work)
        check(
            "and with no store named it lands under the harness's own directory",
            production is not None
            and production.parent == (harness_dir() or Path()) / SESSIONS_UNDER
            and production.name == derived.name,
            f"came back {production!r} against {harness_dir()!r}",
        )
        # The two text readings, each asserted on the shape the live store has
        # rather than on the fixture's convenience.
        check(
            "a record whose content is a bare string is read",
            _text_of({"message": {"content": "a plain string"}}) == "a plain string",
        )
        check(
            "a span the harness appends to a real turn is stripped from it",
            _text_of({"message": {"content": [
                {"type": "text", "text": "do the work <system-reminder>not this</system-reminder>"},
            ]}}) == "do the work",
            f"came back {_text_of({'message': {'content': []}})!r}",
        )
        check(
            "and a quotation longer than the bound says it was trimmed",
            _trim("x" * (QUOTED + 50)).endswith(f"(trimmed at {QUOTED} characters)"),
            f"came back {_trim('x' * (QUOTED + 50))[-60:]!r}",
        )
        empty = session(work, store=store)
        check(
            "a store that is not there is reported as not found",
            empty["found"] is False
            and any("no store directory" in line for line in empty["unestablished"]),
            f"came back {empty!r}",
        )
        check(
            "⛔ and never as a project with no history",
            any("Not a project with no history" in line for line in empty["unestablished"]),
            f"came back {empty['unestablished']!r}",
        )

        # ⛔ The store root is the harness's and is read out of the shell, so the
        # arm where the shell holds neither name is asserted rather than assumed:
        # a module that fell back to a path of its own would be writing down a
        # path on whoever's machine it was written on.
        held = {name: os.environ.pop(name, None) for name in (CONFIG_DIR, HOME)}
        try:
            check(
                "with neither name in the shell there is no store to derive",
                harness_dir() is None and store_dir_for(work) is None,
                f"came back {harness_dir()!r}",
            )
            nowhere = session(work)
            check(
                "and the reading is reported as underivable, naming both names",
                any(
                    CONFIG_DIR in line and HOME in line
                    for line in nowhere["unestablished"]
                ),
                f"came back {nowhere!r}",
            )
            check(
                "while a store named on the invocation is read anyway",
                store_dir_for(work, store) is not None,
                "the override is what a shell holding neither name leaves a person",
            )
        finally:
            for name, held_value in held.items():
                if held_value is not None:
                    os.environ[name] = held_value

        _a_transcript(derived / "aaaa.jsonl", [
            _a_turn("user", "take the next item"),
            _a_call("Write", "file_path", str(work / "notes.md"), content="first\n"),
            *_a_boundary(dropped=603403),
            _a_turn("user", "carry on"),
            _a_turn("assistant", "the item is implemented and the tree is clean"),
        ])
        (derived / "aaaa" / "subagents").mkdir(parents=True)
        (derived / "aaaa" / "subagents" / "agent-1.jsonl").write_text("", encoding="utf-8")
        of_a_workflow = derived / "aaaa" / "subagents" / "workflows" / "wf_1"
        of_a_workflow.mkdir(parents=True)
        (of_a_workflow / "agent-2.jsonl").write_text("", encoding="utf-8")
        (derived / "aaaa" / "tool-results").mkdir(parents=True)
        read = session(work, store=store)
        check("the store is found once it is there", read["found"] is True)
        one = read["transcripts"][0]
        check(
            "the last instruction and the last reply are both read",
            one["last_instruction"] == "carry on"
            and (one["last_reply"] or "").startswith("the item is implemented"),
            f"came back {one!r}",
        )
        check(
            "a compaction boundary is read with what it dropped",
            one["compacted"] is True and one["boundaries"][0]["dropped"] == 603403
            and one["boundaries"][0]["trigger"] == "manual",
            f"came back {one['boundaries']!r}",
        )
        check(
            "and the summary record is not read as the last instruction",
            "continued from a previous" not in str(one["last_instruction"]),
            f"came back {one['last_instruction']!r}",
        )
        check(
            "the sidecars are counted rather than read",
            read["sidecars"] == 2 and read["tool_results"] == 1,
            f"came back {read!r}",
        )
        check(
            "and the report says that is what it did",
            any("counts them rather than reading" in line for line in read["report"]),
            f"reported {read['report']!r}",
        )
        check(
            "and each transcript carries the path the replay reading takes",
            one["path"].endswith("aaaa.jsonl") and os.path.isabs(one["path"]),
            f"came back {one.get('path')!r}",
        )
        check(
            "a pass that excluded nothing is told the first file may be its own",
            any("may be the one this" in line for line in read["report"]),
            f"reported {read['report']!r}",
        )
        # ⛔ The three arms of the exclusion, each planted. A session holds the
        # transcript it is writing as a path, the role's own instruction names it
        # that way, and a path matched against a file name excluded nothing while
        # reporting that it had -- with the warning about exactly that gated on
        # the argument being empty, so the mistake switched off its own alarm.
        # Measured by running this role on this project rather than by reading it.
        by_name = session(work, store=store, exclude="aaaa.jsonl")
        by_path = session(work, store=store, exclude=str(derived / "aaaa.jsonl"))
        check(
            "`--exclude` takes the transcript's path and its bare name alike",
            by_name["excluded"] == by_path["excluded"] == ["aaaa.jsonl"]
            and by_name["transcripts"] == [] and by_path["transcripts"] == [],
            f"by name {by_name['excluded']!r}, by path {by_path['excluded']!r}",
        )
        missed = session(work, store=store, exclude=str(derived / "zzzz.jsonl"))
        check(
            "a value matching no transcript is reported as having matched nothing",
            missed["excluded"] is None
            and any("matched no transcript" in line for line in missed["unestablished"]),
            f"came back {missed['excluded']!r} with {missed['unestablished']!r}",
        )
        check(
            "and its warning is not silenced by the argument that failed to take",
            any("matched no transcript here" in line for line in missed["report"])
            and missed["exclude_asked"] == str(derived / "zzzz.jsonl"),
            f"reported {missed['report']!r}",
        )
        # ⛔ What the harness writes as a `user` record that no person typed. The
        # plant is the shape measured on this repository's own store, where 78 of
        # 138 transcripts ended on one and the reading took it as the last
        # instruction.
        _a_transcript(derived / "bbbb.jsonl", [
            _a_turn("user", "take the next item"),
            _a_turn("assistant", "taken, and the tree is cut"),
            _a_turn("user", "<command-name>/exit</command-name>"),
            {"type": "user", META: True, "message": {
                "role": "user", "content": "<local-command-caveat>Caveat…</local-command-caveat>",
            }},
            _a_turn("user", "<local-command-stdout>Bye!</local-command-stdout>"),
        ])
        farewell = session(work, store=store, exclude="aaaa")["transcripts"][0]
        check(
            "the harness's own plumbing is not read as the last instruction",
            farewell["last_instruction"] == "take the next item",
            f"came back {farewell['last_instruction']!r}",
        )
        check(
            "and a session that finished on a reply is not reported as a stop",
            farewell["ended_on"] == "a reply"
            and not any("stopped mid-turn" in line
                        for line in session(work, store=store, exclude="aaaa")["report"]),
            f"came back {farewell['ended_on']!r}",
        )
        # ⛔ A session that died on its twenty-first turn carries twenty replies,
        # so the tell is the order the records end in and never two last values.
        _a_transcript(derived / "cccc.jsonl", [
            _a_turn("user", "the first part"),
            _a_turn("assistant", "done the first part"),
            _a_turn("user", "now do the second part"),
        ])
        stopped = session(work, store=store, exclude="aaaa")
        check(
            "an instruction with a reply before it and none after is a stop mid-turn",
            stopped["transcripts"][0]["ended_on"] == "an instruction"
            and stopped["transcripts"][0]["last_reply"] is not None
            and any("stopped mid-turn" in line for line in stopped["report"]),
            f"came back {stopped['transcripts'][0]!r}",
        )
        # ⚠️ A half-written last line is legitimate in a live transcript, and ⛔ a
        # line cut **inside a character** is the shape that raised rather than
        # being skipped: this tree's own transcripts are full of multi-byte
        # markers. Found by review on this change.
        for tail in (b'{"type": "user", "message"', '{"x": "⛔'.encode()[:-1]):
            with (derived / "cccc.jsonl").open("ab") as appending:
                appending.write(tail)
            check(
                f"a last line cut at {len(tail)} bytes is skipped rather than fatal",
                session(work, store=store, exclude="aaaa")["transcripts"][0]["records"] == 3,
                "a transcript being appended to while it is read has a partial last line",
            )
        # The cap, and that what is beyond it is counted rather than dropped.
        for name in ("dddd", "eeee", "ffff"):
            _a_transcript(derived / f"{name}.jsonl", [_a_turn("user", name)])
        capped = session(work, store=store)
        check(
            f"a store with more transcripts than the bound reads {READ_BACK}",
            len(capped["transcripts"]) == READ_BACK
            and capped["transcripts_in_the_store"] == 6,
            f"came back {len(capped['transcripts'])!r} of "
            f"{capped.get('transcripts_in_the_store')!r}",
        )
        check(
            "and names the older ones as counted and unread",
            capped["older_unread"] == 3
            and any("counted and" in line for line in capped["report"]),
            f"came back {capped!r}",
        )

        print()
        print("whether a file that is gone replays, and from what")
        gone = work / "notes.md"
        answer = replay(gone, derived / "aaaa.jsonl")
        check(
            "a file first written whole replays byte for byte",
            answer["replayable"] is True and len(answer["calls"]) == 1,
            f"came back {answer!r}",
        )
        check(
            "and the file being missing is stated rather than assumed",
            answer["exists"] is False,
            f"came back {answer['exists']!r}",
        )
        # ⛔ The measured fact the whole answer rests on: a compaction appends,
        # so a write **before** a boundary is still in the file after it.
        _a_transcript(derived / "replay-after-a-boundary.jsonl", [
            _a_call("Write", "file_path", str(gone), content="first\n"),
            *_a_boundary(),
            _a_turn("user", "and on we go"),
        ])
        after = replay(gone, derived / "replay-after-a-boundary.jsonl")
        check(
            "a write before a compaction replays after it",
            after["replayable"] is True and after["boundaries_before_the_first_write"] == 0,
            f"came back {after!r}",
        )
        _a_transcript(derived / "replay-edited-only.jsonl", [
            _a_call("Edit", "file_path", str(gone), old_string="a", new_string="b"),
        ])
        edited = replay(gone, derived / "replay-edited-only.jsonl")
        check(
            "a file only ever edited does not replay from the transcript",
            edited["replayable"] is False,
            f"came back {edited!r}",
        )
        check(
            "and the other place to look is named",
            "file-history" in str(edited.get("why")),
            f"came back {edited.get('why')!r}",
        )
        _a_transcript(derived / "replay-wrote-nothing.jsonl", [_a_turn("user", "nothing was written")])
        silent = replay(gone, derived / "replay-wrote-nothing.jsonl")
        check(
            "a transcript that wrote it nowhere says so, and claims nothing wider",
            silent["replayable"] is False and "never existed" in str(silent.get("why")),
            f"came back {silent!r}",
        )
        unread = replay(gone, derived / "no-such.jsonl")
        check(
            "a transcript that is not there is reported, not raised",
            "unestablished" in unread,
            "a path that is not a transcript is an answer rather than a crash",
        )
        check(
            "⛔ and it is unanswered rather than answered no",
            unread["replayable"] is None and "unanswered" in str(unread.get("why")),
            f"came back {unread!r}",
        )
        # ⛔ The discriminator of the whole reading: a call that wrote **another**
        # path answers nothing about this one. Planted because deleting the path
        # comparison left every assertion green. Found by review on this change.
        _a_transcript(derived / "replay-another-path.jsonl", [
            _a_call("Write", "file_path", str(work / "something-else.md"), content="x\n"),
        ])
        elsewhere = replay(gone, derived / "replay-another-path.jsonl")
        check(
            "a whole write of another path is not read as this file's",
            elsewhere["replayable"] is False and not elsewhere["calls"],
            f"came back {elsewhere!r}",
        )
        # ⛔ § 24's fourth row: a path whose directory is not there is a moved or
        # renamed checkout rather than a file nobody wrote.
        moved = replay(root / "a-tree-that-moved" / "notes.md",
                       derived / "replay-wrote-nothing.jsonl")
        check(
            "a path that does not resolve is reported as that, not as never written",
            moved["replayable"] is None and moved["resolves"] is False
            and "moved or renamed" in str(moved.get("why")),
            f"came back {moved!r}",
        )
        # The backup record the harness writes beside an edit, read as the second
        # source rather than as the content itself.
        _a_transcript(derived / "replay-with-a-backup.jsonl", [
            {"type": "file-history-delta", "trackingPath": "notes.md",
             "backup": {"backupFileName": "abc@v1", "version": 1,
                        "realParentDir": str(work)}},
            _a_call("Edit", "file_path", str(gone), old_string="a", new_string="b"),
        ])
        backed = replay(gone, derived / "replay-with-a-backup.jsonl")
        check(
            "a backup record for that path is reported beside the answer",
            backed["backups"] and backed["backups"][0]["file"] == "abc@v1",
            f"came back {backed['backups']!r}",
        )

    print()
    print("the window's own reading, and the absence that is not an empty window")
    priced = _a_payload(fields={TOKENS: 617688, SINCE: 4000, EXPIRED: True})
    mapped = config.load(config.REPO_ROOT)
    answered = resume_answer(priced, config_for=lambda _cwd: mapped)
    text = str(answered.get("hookSpecificOutput", {}).get("additionalContext", ""))
    check("a payload that states a window is reported", bool(text))
    check("the figure itself is in it", "617688" in text, text[:160])
    check("the time since the last response is in it", "4000 second" in text, text[:160])
    check("the prompt cache is in it", "cache had likely expired" in text, text[:160])
    check("the rule is cited", RESUME_CITATION in text, text[:160])
    check(
        "⛔ and it reaches the session rather than the person",
        "hookSpecificOutput" in answered and "systemMessage" not in answered,
        f"came back {sorted(answered)!r}",
    )
    opened = resume_answer(_a_payload(source="startup", fields={TOKENS: 10}),
                           config_for=lambda _cwd: mapped)
    check(
        "a session that just opened is said nothing to",
        opened == {},
        f"came back {opened!r}",
    )
    none_of_it = resume_answer(_a_payload(), config_for=lambda _cwd: mapped)
    said_of_none = str(none_of_it.get("hookSpecificOutput", {}).get("additionalContext", ""))
    check("a resume the harness stated nothing about is reported", bool(said_of_none))
    check(
        "⛔ as unhanded rather than as an empty window",
        "no reading" in said_of_none and "read identically" in said_of_none,
        said_of_none[:200],
    )
    check(
        "another event's payload is not answered at all",
        resume_answer({"hook_event_name": "Stop", "source": "resume"},
                      config_for=lambda _cwd: mapped) == {},
    )
    check(
        "⛔ and a payload naming no event is not answered as though it were this one",
        resume_answer({"source": "resume", TOKENS: 10},
                      config_for=lambda _cwd: mapped) == {},
        "the event was defaulted, so any other event's payload carrying a source got "
        "a window reading reported for it",
    )
    # ⛔ A figure stated as a float is a figure, and reporting it as *no reading*
    # is the one failure this arm exists against. Found by review on this change.
    floated = resume_answer(_a_payload(fields={TOKENS: 617688.0}), config_for=lambda _cwd: mapped)
    check(
        "a token count handed over as a float is reported as the figure it is",
        "617688" in str(floated.get("hookSpecificOutput", {}).get("additionalContext", "")),
        f"came back {floated!r}",
    )
    check(
        "a project that states no configuration is said nothing to",
        resume_answer(priced, config_for=lambda _cwd: None) == {},
        "§ 7: a project that configures nothing has agreed to no rule this reports for",
    )
    # ⛔ The role being mapped is what the arm reports for, asserted in both
    # directions: an arm that answered for a project mapping no restoring role
    # would be putting a reading into a session nothing there reads.
    class _Maps:
        def __init__(self, roles: Block) -> None:
            self.roles = roles

        def get(self, key: str) -> Value:
            return self.roles if key == "carriers" else None

    check(
        "a project mapping no restoring role is said nothing to",
        resume_answer(priced, config_for=lambda _cwd: _Maps({"start": "skill"})) == {},
        "the arm reports for a role the project maps, by § 7",
    )
    check(
        "and one that maps it is",
        bool(resume_answer(priced, config_for=lambda _cwd: _Maps({ROLE: "skill"}))),
    )
    check(
        "this project maps the role, so the arm above was asked something live",
        ROLE in as_block(mapped.get("carriers")),
        f"carriers are {sorted(as_block(mapped.get('carriers')))!r}",
    )
    # ⛔ And the carrier still calls this, which is what makes the arm above reach
    # a session at all. Asserted in both directions: a carrier that names the
    # script and not the subcommand is the shape that passes a text search.
    registered = CARRIER.read_text(encoding="utf-8")
    check(
        "the carrier registers this module on the event it answers",
        not check_the_carrier_still_calls_this(registered),
        f"reported {check_the_carrier_still_calls_this(registered)!r}",
    )
    for label, planted, named in (
        ("a carrier that registers the event and not this module",
         _a_carrier({"hooks": {PRICE_EVENT: [{"hooks": [
             {"type": "command", "command": "python3", "args": ["elsewhere.py"]}]}]}}),
         "calls"),
        ("a carrier that calls this module with no subcommand",
         _a_carrier({"hooks": {PRICE_EVENT: [{"hooks": [
             {"type": "command", "command": "python3",
              "args": ["${CLAUDE_PLUGIN_ROOT}/scripts/load.py"]}]}]}}),
         "without the `resume` subcommand"),
        ("a carrier that drops the event altogether", _a_carrier({"hooks": {}}),
         "registers no handler"),
        ("a carrier naming this module by a path the plugin root does not expand",
         _a_carrier({"hooks": {PRICE_EVENT: [{"hooks": [
             {"type": "command", "command": "python3",
              "args": ["plugins/mjolnir/scripts/load.py", "resume"]}]}]}}),
         "plugin root does not expand"),
        ("a carrier that is not valid JSON", "{", "not valid JSON"),
    ):
        refused = check_the_carrier_still_calls_this(planted)
        check(
            f"{label} is refused, naming it",
            any(named in problem for problem in refused),
            f"reported {refused!r}",
        )

    print()
    print("⛔ every subcommand writes nothing, run where a naive one would have")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _origin, tree = _a_world(root / "world")
        _a_commit(tree, "work.txt")
        work = root / "a-tree"
        work.mkdir()
        store = root / "store"
        derived = store_dir_for(work, store)
        if derived is None:
            raise AssertionError("a store named on the invocation derives no directory")
        _a_transcript(derived / "aaaa.jsonl", [
            _a_turn("user", "take the next item"),
            _a_call("Write", "file_path", str(work / "gone.md"), content="first\n"),
        ])
        # A store that does not exist, a working file that is missing, and an
        # artifact a resuming pass would be tempted to create: the three places a
        # sweep that *restored* rather than reported would write.
        absent_store = root / "no-store-here"
        missing = work / "gone.md"
        before = _snapshot(root)
        position(tree, base="main")
        session(work, store=store)
        session(work, store=absent_store)
        replay(missing, derived / "aaaa.jsonl")
        replay(missing, absent_store / "no-such.jsonl")
        readings(mapped)
        resume_answer(priced, config_for=lambda _cwd: mapped)
        snapped = _snapshot(root)
        created = sorted(set(snapped) - set(before))
        removed = sorted(set(before) - set(snapped))
        changed = sorted(
            path for path in set(before) & set(snapped) if before[path] != snapped[path]
        )
        check(
            "nothing is created anywhere, the store that is absent included",
            not created,
            f"created {created!r}",
        )
        check("and nothing is removed", not removed, f"removed {removed!r}")
        check(
            "and nothing but git's own index differs",
            all(path.endswith(tuple(GITS_OWN)) for path in changed),
            f"changed {changed!r}",
        )
        check(
            "the missing file is still missing, so nothing restored it",
            not missing.exists() and not absent_store.exists(),
            "a sweep that helpfully restored what it found missing has decided something",
        )
        # ⛔ The assertion is believed only once it has been shown it can fail,
        # and it is shown on every kind of entry rather than on a file alone: a
        # files-and-directories snapshot stayed green against a planted symlink.
        # Found by review on this change.
        for label, plant in (
            ("a file", lambda: (root / "planted.txt").write_text("x", encoding="utf-8")),
            ("a directory", lambda: (root / "planted-dir").mkdir()),
            ("a symlink to nowhere", lambda: os.symlink("nowhere", root / "planted-link")),
        ):
            plant()
            replanted = _snapshot(root)
            check(
                f"the snapshot sees {label} appear",
                sorted(set(replanted) - set(snapped)),
                f"{label} was planted and the snapshot reported no difference",
            )
            snapped = replanted

        print()
        print("⛔ and the same invocation twice gives the same report")
        check(
            "the position is the same read twice",
            json.dumps(position(tree, base="main"), sort_keys=True)
            == json.dumps(position(tree, base="main"), sort_keys=True),
        )
        check(
            "the session reading is the same read twice",
            json.dumps(session(work, store=store), sort_keys=True)
            == json.dumps(session(work, store=store), sort_keys=True),
        )
        check(
            "the replay answer is the same read twice",
            json.dumps(replay(missing, derived / "aaaa.jsonl"), sort_keys=True)
            == json.dumps(replay(missing, derived / "aaaa.jsonl"), sort_keys=True),
        )
        check(
            "and the readings are",
            json.dumps(readings(mapped), sort_keys=True)
            == json.dumps(readings(mapped), sort_keys=True),
        )

    print()
    print("every documented exit status, on the path that produces it")
    with tempfile.TemporaryDirectory() as directory:
        check(
            "a project stating no configuration is told so rather than refused",
            main(["--skills-root", directory]) == NOTHING_TO_ANSWER,
            "whoever invoked this by name is owed the answer that the project states "
            "nothing, which § 7 makes an invitation rather than silence",
        )
        check(
            "this project's own readings come back",
            main(["--skills-root", config.REPO_ROOT]) == 0,
        )
        check(
            "a root that is no repository exits one",
            main(["where", "--repo-root", directory]) == 1,
        )
        check(
            "a transcript that is not there exits one",
            main(["replay", "--missing", directory, "--transcript",
                  os.path.join(directory, "no-such.jsonl")]) == 1,
        )
        check(
            "a store that is not there exits one",
            main(["session", "--root", directory, "--store",
                  os.path.join(directory, "no-store")]) == NOTHING_IS_ASKED_ABOUT,
        )
        # ⛔ And a store whose **location** could not be derived exits two, which
        # is the split the four values exist for: a role told *nothing is being
        # asked about* reports a clean resume. Found by review on this change.
        held = {name: os.environ.pop(name, None) for name in (CONFIG_DIR, HOME)}
        try:
            check(
                "a store whose location could not be derived exits two, not one",
                main(["session", "--root", directory]) == COULD_NOT_BE_READ,
                "a store nothing could locate has not answered that there is nothing in it",
            )
        finally:
            for name, held_value in held.items():
                if held_value is not None:
                    os.environ[name] = held_value
        check(
            "a project that maps no restoring role is told so rather than refused",
            main(["--skills-root", str(_a_project_without_the_role(Path(directory)))])
            == NOTHING_TO_ANSWER,
            "a role nobody mapped has nothing to restore and no reading to take (§ 7)",
        )
        # ⛔ The one path the hook invokes, which no assertion reached: the
        # subcommand itself, through `main`, with the payload on standard input.
        held_in = sys.stdin
        try:
            sys.stdin = io.StringIO(json.dumps(_a_payload(fields={TOKENS: 617688})))
            check("the resume subcommand answers through main", main(["resume"]) == 0)
            sys.stdin = io.StringIO("not json at all")
            check(
                "and a payload it cannot read is silence rather than a refusal",
                main(["resume"]) == 0,
                "a hook that cannot read its own event must not stand in the way",
            )
        finally:
            sys.stdin = held_in

    print()
    print("the hook arm without its reader: fails open, as every other hook arm does")
    import shutil  # noqa: PLC0415 -- the arm that copies this module away from its reader
    import subprocess  # noqa: PLC0415 -- the copy is run as the harness runs it

    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as bare_dir:
        # ⛔ Every sibling but the reader, so what is missing is the reader alone:
        # a copy of this file by itself would also lose `claim`, which this
        # module does not need the reader for, and would test a different absence.
        for sibling in here.glob("*.py"):
            if sibling.name != "config.py":
                shutil.copy(sibling, bare_dir)
        copied_alone = str(Path(bare_dir) / Path(__file__).name)

        def run_alone(*args: str, payload: str = "") -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, "-I", copied_alone, *args], input=payload,
                capture_output=True, text=True, cwd=bare_dir, check=False,
            )

        priced_text = json.dumps(_a_payload(fields={TOKENS: 617688}))
        for args in (["resume"], ["--skills-root", bare_dir, "resume"]):
            ran_alone = run_alone(*args, payload=priced_text)
            shown = ["<dir>" if part == bare_dir else part for part in args]
            check(
                f"`{' '.join(shown)}` with no reader beside it exits 0 and prints nothing",
                ran_alone.returncode == 0 and not ran_alone.stdout and not ran_alone.stderr,
                f"exit {ran_alone.returncode}, stdout {ran_alone.stdout!r}, "
                f"stderr {ran_alone.stderr[-300:]!r}",
            )
        for args in (["where", "--repo-root", bare_dir], ["--skills-root", bare_dir]):
            ran_alone = run_alone(*args)
            shown = ["<dir>" if part == bare_dir else part for part in args]
            check(
                f"`{' '.join(shown)}` with no reader stops and names it",
                ran_alone.returncode == COULD_NOT_BE_READ and "config.py" in ran_alone.stderr,
                f"exit {ran_alone.returncode}, stderr {ran_alone.stderr[-300:]!r}",
            )

        # The guard covers the module reading through the reader as well, so a
        # broken one beside a present reader is the same two answers -- and the
        # stop names it rather than blaming the reader alone.
        shutil.copy(here / "config.py", bare_dir)
        (Path(bare_dir) / "save.py").write_text("def broken(:\n", encoding="utf-8")
        ran_alone = run_alone("resume", payload=priced_text)
        check(
            "`resume` beside a broken `save.py` exits 0 and prints nothing",
            ran_alone.returncode == 0 and not ran_alone.stdout and not ran_alone.stderr,
            f"exit {ran_alone.returncode}, stderr {ran_alone.stderr[-300:]!r}",
        )
        ran_alone = run_alone("where", "--repo-root", bare_dir)
        check(
            "`where` beside a broken `save.py` stops and names `save.py`",
            ran_alone.returncode == COULD_NOT_BE_READ and "`save.py`" in ran_alone.stderr,
            f"exit {ran_alone.returncode}, stderr {ran_alone.stderr[-300:]!r}",
        )

    print()
    print("the plan a person stated for the next session (§ 24)")
    import subprocess  # noqa: PLC0415 -- the fixture's own git

    with tempfile.TemporaryDirectory() as planned_dir:
        _plan_origin, plan_tree = _a_world(Path(planned_dir))
        plan_none = plan_reading(plan_tree)
        check("with no plan recorded, the reading says so in one line",
              plan_none["plan"] is None and plan_none["unestablished"] is None
              and plan_none["report"] == ["No plan for this session was recorded."],
              repr(plan_none))
        check("and `plan` exits one: nothing is asked about",
              main(["plan", "--root", plan_tree]) == NOTHING_IS_ASKED_ABOUT)

        save.record_plan(plan_tree, ["manual check of staging", "release 5.7.3 to prod"],
                         "2026-12-09T18:00:00+00:00", "2026-12-09T18:01:00+00:00")
        save.record_plan(plan_tree, ["release 5.7.3 to prod", "resume 5.8 by rebasing"],
                         "2026-12-09T19:00:00+00:00", "2026-12-09T19:01:00+00:00")
        plan_shown = plan_reading(plan_tree)
        plan_held = plan_shown["plan"]
        check("⛔ the plan reads back as the person's steps, in their order",
              plan_held is not None
              and plan_held["steps"] == ["release 5.7.3 to prod", "resume 5.8 by rebasing"],
              repr(plan_shown))
        check("⛔ with when it was stated, the branch it was stated on, and the plan it replaced "
              "kept with its own steps",
              plan_held is not None and plan_held["stated"] == "2026-12-09T19:00:00+00:00"
              and plan_shown["stated_on"] == "feature/31-a-branch"
              and plan_held["replaced"] is not None
              and plan_held["replaced"]["stated"] == "2026-12-09T18:00:00+00:00"
              and plan_held["replaced"]["steps"] == ["manual check of staging",
                                                     "release 5.7.3 to prod"]
              and "replaced a plan stated 2026-12-09T18:00:00+00:00" in plan_shown["report"][0],
              repr(plan_shown))
        check("⛔ and the report says the plan is shown and never carried out",
              "never carries it out" in plan_shown["report"][0], repr(plan_shown["report"]))

        # ⛔ One plan per branch: a sibling tree's save does not overwrite this one, and a
        # tree with none of its own reads the main checkout's, named as that.
        plan_side = str(Path(planned_dir) / "side")
        subprocess.run(["git", "-C", plan_tree, "worktree", "add", "--quiet", "-b", "side",
                        plan_side], capture_output=True, check=False)
        plan_from_side = plan_reading(plan_side)
        check("⛔ a tree whose branch has no plan reads the main checkout's, and says so",
              plan_from_side["plan"] is not None and plan_from_side["from_checkout"]
              and "in the main checkout" in plan_from_side["report"][0], repr(plan_from_side))
        save.record_plan(plan_side, ["finish 580"], "2026-12-10T09:00:00+00:00", "now")
        plan_mine = plan_reading(plan_tree)["plan"]
        plan_theirs = plan_reading(plan_side)["plan"]
        check("⛔ a sibling tree's save leaves this branch's plan as it was",
              plan_mine is not None and plan_mine["steps"][0] == "release 5.7.3 to prod"
              and plan_theirs is not None and plan_theirs["steps"] == ["finish 580"],
              repr((plan_mine, plan_theirs)))
        check("and nothing of it is in any tree's working files",
              not subprocess.run(["git", "-C", plan_tree, "status", "--porcelain"],
                                 capture_output=True, text=True, check=False).stdout.strip())

        # ⛔ A plan whose every step naming work is finished is spent and read as no plan,
        # through the start's one reading, and the file is left as it was (issue 768).
        import plan_first  # noqa: PLC0415 -- the one reading of a spent plan

        save.record_plan(plan_tree, ["finish #1", "then #2"], "2026-12-11T09:00:00+00:00", "now")
        spent_file = save.plan_path(plan_tree)
        spent_before = Path(spent_file).read_bytes() if spent_file else b""
        spent_offered: Offered = {"item": "5", "title": "the title of 5", "title_unread": None,
                                  "passed_over": [], "unchecked": None, "cut": False,
                                  "unread": None, "yielded": []}
        spent_iteration: Iteration = {"values": [], "unread": [], "why": []}

        def spent_read(done: Mapping[str, str]) -> StatedPlan:
            return plan_reading(plan_tree, finished=lambda one: done.get(one.lstrip("#")),
                                values=[], titles=lambda one: (f"the title of {one}", None))

        def holds_spent(read: Callable[[Mapping[str, str]], StatedPlan]) -> bool:
            got = read({"1": "Done", "2": "Done"})
            said = "\n".join(got["report"])
            opening = "\n".join(brief_lines([], spent_iteration, got, spent_offered))
            open_one = read({"1": "Done"})
            return (got["plan"] is None and got["unestablished"] is None
                    and "is spent" in said and "2026-12-11T09:00:00+00:00" in said
                    and "`feature/31-a-branch`" in said and said.count("in `Done`") == 2
                    and got["spent"] is not None and got["spent"] in opening
                    and "the next item in the project's order" in opening
                    and open_one["plan"] is not None and open_one["spent"] is None)

        def kept_current(done: Mapping[str, str]) -> StatedPlan:
            held: plan_first.SpentReading = plan_first.spent
            setattr(plan_first, "spent", plan_first._never_spent)  # noqa: B010, SLF001
            try:
                return spent_read(done)
            finally:
                setattr(plan_first, "spent", held)  # noqa: B010

        check("a reading that keeps a spent plan current is caught", not holds_spent(kept_current))
        check("⛔ a plan whose every work step is finished reads as no plan, one line naming it "
              "spent, and the order's item fills the opening; one item open keeps it",
              holds_spent(spent_read))
        check("⛔ and the plan file's bytes are unchanged by reading it spent",
              spent_file is not None and Path(spent_file).read_bytes() == spent_before)
        save.record_plan(plan_tree, ["release 5.7.3 to prod", "resume 5.8 by rebasing"],
                         "2026-12-11T10:00:00+00:00", "now")
        spent_replaced = plan_reading(plan_tree)["plan"]
        check("⛔ and the next plan a save records keeps the spent one under `replaced`",
              spent_replaced is not None and spent_replaced["replaced"] is not None
              and spent_replaced["replaced"]["steps"] == ["finish #1", "then #2"],
              repr(spent_replaced))

        # ⛔ A project mapping no restoring role still shows a recorded plan, and is never
        # told there is nothing to restore over one -- nor over one it could not read.
        plan_unmapped = _a_project_without_the_role(Path(planned_dir) / "unmapped")
        subprocess.run(["git", "init", "--quiet", str(plan_unmapped)], capture_output=True,
                       check=False)
        save.record_plan(str(plan_unmapped), ["finish the review"], "2026-12-10T08:00:00+00:00",
                         "2026-12-10T08:00:00+00:00")

        def plan_main(*argv: str) -> tuple[int, str]:
            plan_printed = io.StringIO()
            plan_stdout = sys.stdout
            try:
                sys.stdout = plan_printed
                plan_code = main(list(argv))
            finally:
                sys.stdout = plan_stdout
            return plan_code, plan_printed.getvalue()

        plan_exit, plan_out = plan_main("--skills-root", str(plan_unmapped))
        check("⛔ a project mapping no restoring role shows the recorded plan",
              plan_exit == 0 and "finish the review" in plan_out
              and "nothing here to restore" not in plan_out, plan_out[-400:])
        plan_unmapped_file = save.plan_path(str(plan_unmapped))
        if plan_unmapped_file:
            Path(plan_unmapped_file).write_text("{", encoding="utf-8")
        plan_exit, plan_out = plan_main("--skills-root", str(plan_unmapped))
        check("⛔ and one whose plan cannot be read names it unread and exits two, never "
              "*nothing to restore*",
              plan_exit == COULD_NOT_BE_READ and "could not be read" in plan_out
              and "nothing here to restore" not in plan_out, plan_out[-400:])

        # ⛔ A plan is recorded with no configuration, so it is read with none too.
        plan_bare = Path(planned_dir) / "bare"
        subprocess.run(["git", "init", "--quiet", str(plan_bare)], capture_output=True,
                       check=False)
        save.record_plan(str(plan_bare), ["finish the review"], "2026-12-10T08:00:00+00:00",
                         "now")
        plan_exit, plan_out = plan_main("--skills-root", str(plan_bare))
        check("⛔ a project stating no configuration still shows a recorded plan",
              plan_exit == 0 and "finish the review" in plan_out, plan_out[-400:])

        plan_broken = save.plan_path(plan_tree)
        if plan_broken:
            Path(plan_broken).write_text("not json", encoding="utf-8")
        plan_unread = plan_reading(plan_tree)
        check("⛔ a plan file that cannot be read is unread, never *no plan*",
              plan_unread["plan"] is None and plan_unread["unestablished"] is not None
              and "Not *no plan*" in plan_unread["report"][0], repr(plan_unread))
        check("and `plan` exits two over it",
              main(["plan", "--root", plan_tree]) == COULD_NOT_BE_READ)

    _hold_the_opening(check)

    print()
    check(
        "this run executed assertions rather than reporting a green nothing",
        ran > 1,
        "a suite that executes no case and exits zero is the degradation every check "
        "here is written against",
    )
    print()
    if failures:
        print(f"{len(failures)} check(s) failed:")
        for label in failures:
            print(f"  - {label}")
        return 1
    print(f"every check passed ({ran} assertions).")
    return 0


# --- the command line ------------------------------------------------------


def _print(payload: object) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    skills_root: str
    self_test: bool
    what: str | None
    repo_root: str
    remote: str
    base: str | None
    root: str
    record_root: str | None
    store: str | None
    exclude: str
    missing: str
    transcript: str
    here: str | None
    grouping_value: str | None
    grouping: str | None
    all_values: bool
    open_question: list[str]
    detail_session: str | None
    file: str | None
    session: str | None
    form: bool
    branch: str
    tree_dir: str | None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="The restoring role's readings, and the evidence each is read out of.",
    )
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="what")

    where = sub.add_parser("where", help="where the work is, read-only and unfetched")
    where.add_argument("--repo-root", required=True)
    where.add_argument("--remote", default=REMOTE)
    where.add_argument("--base", default=None)

    last = sub.add_parser("session", help="what the last pass was doing")
    last.add_argument("--root", required=True)
    last.add_argument("--store", default=None)
    last.add_argument(
        "--exclude", default="", metavar="PATH-OR-NAME",
        help="a transcript this pass is itself writing, by path or by bare name",
    )

    lost = sub.add_parser("replay", help="whether a file that is gone replays, and from what")
    lost.add_argument("--missing", required=True)
    lost.add_argument("--transcript", required=True)

    sub.add_parser("resume", help="the `SessionStart` arm, payload on stdin")

    planned = sub.add_parser("plan", help="the plan a person stated for the next session")
    planned.add_argument("--root", required=True)

    opening = sub.add_parser("brief", help="what a person needs to choose the work")
    opening.add_argument(
        "--here", default=None, metavar="DIR",
        help="the directory the session stands in, where it is not this process's own",
    )
    opening.add_argument(
        "--grouping-value", default=None, metavar="VALUE",
        help="the grouping value the person is working in, where the tracker marks none "
             "current (§ 4.8's `current: stated`)",
    )
    opening.add_argument(
        "--grouping", default=None, metavar="NAME",
        help="which grouping `--grouping-value` names, where the project carries several",
    )
    opening.add_argument(
        "--all-values", action="store_true",
        help="show every open value of a grouping, not only the one being worked in",
    )
    no_question: list[str] = []
    opening.add_argument(
        "--open-question", action="append", default=no_question, metavar="TEXT",
        help="a question the last save left open, in its own words; once per question",
    )
    opening.add_argument(
        "--session", dest="detail_session", default=None, metavar="ID",
        help="keep the whole answer beside this session's record and print the short form",
    )

    claimed = sub.add_parser("claim-reading", help="one claim's reading, for `brief`")
    claimed.add_argument("--repo-root", required=True)
    claimed.add_argument("--branch", required=True)
    claimed.add_argument("--remote", default=REMOTE)
    claimed.add_argument("--tree-dir", default=None)

    kept = sub.add_parser("record", help="keep this load's readings where the reply points")
    kept.add_argument("--root", dest="record_root", default=None)
    kept.add_argument("--file", default=None)
    kept.add_argument(
        "--session", default=None, metavar="ID",
        help="this session's own identifier, such as its transcript's bare name",
    )
    kept.add_argument("--form", action="store_true")

    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()

    if args.what == "claim-reading":
        try:
            reading = carrier.status(args.repo_root, args.branch, args.remote, None, args.tree_dir)
        except carrier.ClaimError as error:
            print(error, file=sys.stderr)
            return COULD_NOT_BE_READ
        _print(status_block(reading))
        return 0

    if args.what == "record":
        if args.form:
            print(record_form(), end="")
            return 0
        if not args.file or not args.record_root or not args.session:
            print("`record` takes `--root`, `--session` and `--file`, or `--form` alone for "
                  "the form a record is held to", file=sys.stderr)
            return NOTHING_IS_ASKED_ABOUT
        try:
            text = Path(args.file).read_text(encoding="utf-8")
        except OSError as error:
            print(f"the record at {args.file} could not be read: {error}", file=sys.stderr)
            return COULD_NOT_BE_READ
        path, problems = record(args.record_root, text, args.session)
        _print({"path": path, "refused": problems, "sections": ORDER})
        return 0 if path else COULD_NOT_BE_READ

    # ⛔ The three readings below are procedure and are answered before any
    # configuration is read: each holds what it is handed by path, so a project
    # that configures nothing still gets an answer out of them.
    if args.what == "where":
        placed = position(args.repo_root, remote=args.remote, base=args.base)
        _print(placed)
        return NOTHING_IS_ASKED_ABOUT if "branch" not in placed else 0

    if args.what == "session":
        found = session(args.root, store=args.store, exclude=args.exclude)
        _print(found)
        if found["found"]:
            return 0
        # ⛔ Two different answers, and collapsing them was the conflation the
        # exit statuses exist to prevent: a store that is **there and empty** is
        # nothing being asked about, while a store whose location could not be
        # derived at all is something that had to be read and could not be.
        # Found by review on this change.
        return NOTHING_IS_ASKED_ABOUT if found["store"] else COULD_NOT_BE_READ

    if args.what == "replay":
        replayed = replay(args.missing, args.transcript)
        _print(replayed)
        return NOTHING_IS_ASKED_ABOUT if "unestablished" in replayed else 0

    if args.what == "plan":
        stated = plan_reading(args.root)
        _print(stated)
        if stated["plan"] is not None:
            return 0
        return COULD_NOT_BE_READ if stated["unestablished"] else NOTHING_IS_ASKED_ABOUT

    if args.what == "resume":
        try:
            stdin: TextIO = sys.stdin
            payload: object = json.loads(stdin.read() or "{}")
        except ValueError:
            # ⛔ Silence and not a refusal: a hook that cannot read its own event
            # has nothing to report and must not stand in the way of the session.
            return 0
        answered = resume_answer(as_block(as_value(payload)))
        if answered:
            _print(answered)
        return 0

    # ⛔ Asked before the configuration is loaded and answered rather than
    # refused, per § 7: whoever invoked this by name is owed the answer that the
    # project states nothing.
    if not config.configured(args.skills_root):
        # ⛔ A plan is recorded without any configuration, so it is read without one
        # too: an unconfigured project is never told nothing is known over a plan.
        unconfigured_plan = plan_reading(args.skills_root)
        _print({
            "plan": unconfigured_plan,
            "readings": [],
            "report": [
                "This project states no configuration, so nothing is known about its "
                "restoring role. Write `.claude/mjolnir.yaml`; the keys are stated in "
                "the configuration surface shipped with the toolkit.",
                *unconfigured_plan["report"],
            ],
        })
        return _plan_exit(unconfigured_plan, NOTHING_TO_ANSWER)

    try:
        configuration = config.load(args.skills_root)
    except (config.ConfigError, OSError) as exc:
        print(exc, file=sys.stderr)
        return COULD_NOT_BE_READ

    # ⛔ Read at the code root, which is where the bookkeeping role records it: a
    # skills root in another repository would read another repository's plan or
    # none. Where the project carries several roots there is no one answer here,
    # and the report sends the role to `plan --root` per root.
    views = configuration.views
    several = len(views) != 1
    plan_root = args.skills_root if several else next(iter(views.values())).code_root
    stated = plan_reading(plan_root, skills_root=args.skills_root)
    if several:
        stated["report"].append(
            f"This project carries {len(views)} code roots, so the plan was read at the "
            "skills root only: ask `load.py plan --root <code root>` for each root the "
            "work is in."
        )
    if ROLE not in as_block(configuration.get("carriers")):
        # ⛔ Never *nothing here to restore* over a recorded plan, nor over one that
        # could not be read: the plan is the person's own statement of what this
        # session is for, and a project mapping no restoring role still has one
        # (§ 24).
        if stated["plan"] is not None:
            said = (
                f"This project maps no `{ROLE}` role (§ 7), so no reading is taken -- but a "
                f"plan for this session is recorded at {stated['path']}, shown under `plan`."
            )
        elif stated["unestablished"]:
            said = (
                f"This project maps no `{ROLE}` role (§ 7), so no reading is taken -- and a "
                f"plan for this session could not be read: {stated['unestablished']}."
            )
        else:
            said = (
                f"This project maps no `{ROLE}` role (§ 7), so there is nothing here to "
                "restore a session for and no reading to take."
            )
        _print({"plan": stated, "readings": [], "report": [said, *stated["report"]]})
        return _plan_exit(stated, NOTHING_TO_ANSWER)

    tracker: port.Port | None = None
    try:
        import port  # noqa: PLC0415 -- asked only where an item reading is wanted

        tracker = port.load(args.skills_root)
    except Exception:  # noqa: BLE001 -- the port's absence is reported, never raised
        tracker = None
    if args.what == "brief":
        named: dict[str, str] = {}
        if args.grouping_value is not None:
            carried = configuration.groupings
            takes_one = [
                name for name, block in carried.items() if block.get("current") == "stated"
            ]
            asked_of = [args.grouping] if args.grouping else takes_one
            if len(asked_of) != 1 or asked_of[0] not in takes_one:
                # ⛔ Under `discoverable` the value is the tracker's to mark, and one
                # named beside it would be a second answer free to disagree (§ 4.8).
                print(
                    "`--grouping-value` names the value of one grouping whose `current` is "
                    f"`stated`, and this project carries {', '.join(sorted(takes_one)) or 'none'} "
                    f"of those among {', '.join(sorted(carried)) or 'no grouping'}: say which "
                    "with `--grouping` (§ 4.8).",
                    file=sys.stderr,
                )
                return COULD_NOT_BE_READ
            named[asked_of[0]] = args.grouping_value
        opened = brief(configuration, tracker=tracker, here=args.here, stated_values=named,
                       every=args.all_values, questions=args.open_question)
        if args.detail_session is None:
            _print(opened)
            return 0
        _print(keep_detail(plan_root, args.detail_session, opened))
        return 0
    taken = readings(configuration, tracker=tracker)
    _print({
        "plan": stated,
        "readings": taken,
        "store": configuration.get("context.artifacts.carrier"),
        "report": [*stated["report"], *report_for(configuration, taken)],
    })
    return 0


if __name__ == "__main__":
    sys.exit(main())
