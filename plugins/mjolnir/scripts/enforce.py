#!/usr/bin/env python3
"""Refuse an act on the strength of a record, and hold a place on what contends.

The surface states what a hook may refuse and what it reads to refuse it -- see
`schema.md § 7 -> What a hook refuses, and the record it reads`, the subsection
beside it that fixes which direction a guard fails in, the one after that which
states the lease, and the one above them all which says what a hook does in a
project that states no configuration. This script is the carrier for each:

    guard     a `PreToolUse` answer: refuse a merge with no recorded answer,
              refuse a local run the host's own runs have already made, then
              hold a place on whatever the call puts at stake -- and nothing at
              all where the project states no configuration
    release   an answer to any event `RELEASE_EVENTS` maps: give back the
              places this session is holding -- and, at two of those events,
              report whether this tree's branch has fallen behind its base
    record    write the recorded answer a guard reads onto a change
    held      report what is held right now, and by what

⛔ **Nothing here judges the work.** A guard reads a record somebody else wrote,
a count somebody else's command printed and runs somebody else's host made;
where any of them is missing it says so in those words. The two directions it
may fail in are the surface's and not this file's choice, and both are exercised
below -- the merge refusing on what it could not establish and the local run
proceeding on it.

⚠️ **One arm here refuses nothing at all**, and that is the surface's statement
rather than this file's restraint: a branch behind its base is a state somebody
else's merge produced, answered at two exit events where no call is in hand to
hold. `schema.md § 7 -> A branch that has fallen behind its base` is its rule.

⚠️ **The third refusal is an arm here rather than a carrier of its own**, which
is what keeps the ordering in one place: a sibling script denying a call after
this one has taken a place leaves that place behind, a denied call reaching no
exit event at all. `schema.md § 18` is its rule, and the facet it reads is § 2's.

⚠️ **What this cannot hold is the live half**: whether the place a guard took was
actually given back, on a machine nobody is watching. The `ttl` is what bounds
that, and the residue is stated in `docs/single-source-of-truth.md` § The
enforcement half rather than restated here.

Usage:
    enforce.py guard                        a hook payload on stdin
    enforce.py release                      a hook payload on stdin
    enforce.py record --change O/R#N --question Q --given TEXT --by WHO
    enforce.py held   [--skills-root R]
    enforce.py wait   --resource N [--within SECONDS] [--skills-root R] [--cwd DIR]
    enforce.py --self-test
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import fnmatch
import functools
import hashlib
import io
import itertools
import json
import math
import os
import re
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import quote
from typing import (TYPE_CHECKING, Callable, Iterator, Mapping, NamedTuple, Protocol,
                    Sequence, TextIO, TypedDict, Union)

sys.path.insert(0, str(Path(__file__).resolve().parent))

import spend as position  # noqa: E402 -- the one reading of where a command is
import holder  # noqa: E402
import live  # noqa: E402 -- § 21's one reading of who would answer a prompt
import throttle  # noqa: E402 -- the one reading of a refusal for a rate limit
try:
    from _values import ConfigError, as_block, as_blocks, as_list, as_text, as_texts, as_value
    from config import Config, parse_trigger, RELEASE_END_TO_END, STARTS_COPY
except Exception:  # noqa: BLE001 -- what the reader failing to load leaves is decided below
    # ⛔ An install whose own reader cannot be loaded holds nothing, and a hook arm says
    # nothing about it: the silent direction `_states_a_configuration` states. Every other
    # arm is somebody asking, so it stops on the reader by name.
    if __name__ == "__main__" and sys.argv[1:2] in (["guard"], ["release"]):
        sys.exit(0)
    raise
# After the reader, which it imports, so a reader that cannot load still exits as above.
import documents  # noqa: E402 -- what an unread rules file is raised as
import land  # noqa: E402 -- the finishing role's merge command, and its one grammar
import open_change  # noqa: E402 -- the finishing role's open command, and its own suite
import rules_files  # noqa: E402 -- § 38's one reading of a rules file and of its split
import try_it  # noqa: E402 -- § 53's run marker and target, never a second reading of either
import performance  # noqa: E402

# --- the shapes a guard reads and the readers it is handed -----------------
#
# A lease, a ticket, a note and every host answer are JSON, read into `Value`
# and narrowed where they are read. The readers below are what an arm is handed
# in place of the real host, git or shell, so a fixture is held to the shape of
# the one it stands in for.

if TYPE_CHECKING:
    import leads
    from _values import Block, Value

    Held = list[tuple[Path, Block]]
    Table = dict[int, tuple[int, str, str]]
    GitRun = Callable[[str, list[str]], tuple[int, str]]
    HostRun = Callable[[list[str], int], tuple[int, str]]
    HostRunIn = Callable[[list[str], str, int], tuple[int, str]]
    Started = Callable[[int, str], str]
    TreeRead = Callable[[str], tuple[str, bool, Union[str, None]]]
    # (the tree's branch, the base it is pushed against, every path, or why not)
    ChangeRead = Callable[[str], tuple[str, str, list[str], Union[str, None]]]


class Check(Protocol):
    """The self-test's own assertion, as a group of cases is handed it."""

    def __call__(self, name: str, ok: bool, detail: str = "", /) -> None: ...


class ShellRun(Protocol):
    """A project's own command run whole from a root, as `_run_in_shell` runs it."""

    def __call__(self, command: str, root: str | Path, timeout: float,
                 told: dict[str, str] | None = None, /) -> tuple[int, str]: ...


class Reading(position.Reads, Protocol):
    """What an arm reads of a configuration: the dotted-path accessor and the skills root."""

    @property
    def skills_root(self) -> str: ...


class Configuration(Reading, Protocol):
    """What the already-run arm reads beside: the code root, the mirror records, § 31's reading."""

    @property
    def code_root(self) -> str: ...

    def mirrors(self) -> list[Block]: ...

    def local_tests(self) -> Block: ...


class LocalMerge(TypedDict):
    """A local merge into a held branch: the branch, where, and the refs that are changes."""

    into: str | None
    dir: str
    changes: list[tuple[str, str]]
    linear: bool


class GitResult(Protocol):
    """What the claim carrier's `git` hands back."""

    @property
    def returncode(self) -> int: ...

    @property
    def stdout(self) -> str: ...


class ClaimCarrier(Protocol):
    """The reads this carrier makes of the claim carrier (`claim.py`)."""

    def git(self, root: str, *args: str, check: bool = True,
            timeout: float | None = None) -> GitResult: ...

    def remote_url(self, root: str, remote: str) -> str | None: ...

    def base_branch(self, root: str, remote: str, branch: str,
                    timeout: float | None = None) -> tuple[str, bool]: ...

    def change_in(self, root: str, remote: str, timeout: float | None = None,
                  ) -> tuple[str, str, list[str], str | None]: ...

    def remote_ref_sha(self, root: str, remote: str, branch: str,
                       timeout: float | None = None) -> str | None: ...


if TYPE_CHECKING:
    Loader = Callable[[], Union[ClaimCarrier, None]]


class BehindRead(Protocol):
    """What `behind_of` answers for a directory: § 7's answer, its figure, its words."""

    def __call__(self, where: str, /, *,
                 load: Loader | None = None) -> tuple[str | None, int | None, str]: ...

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. ⛔ The class is the hook's own and not
# the role's: a role's carrier declares itself in its own file, and one script can be both.
CARRIER_CLASS = "guard"

# --- where the rules live --------------------------------------------------

SURFACE = Path(__file__).resolve().parent.parent / "config" / "schema.md"


def _surface_text() -> str:
    """The surface's whole text, read through the one reader of its parts (`config.read_surface`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config  # noqa: PLC0415 -- the path is set one line up

    return config.read_surface(str(SURFACE))

# The subsections this script is the carrier for, by the anchors the code host
# would give their headings. Grammar: a heading may be reworded without touching
# this file only if its anchor survives, which is the bargain every citation of
# the surface already makes.
ARM_ANCHORS = {
    "unconfigured": "a-hook-in-a-project-that-states-no-configuration",
    "record": "what-a-hook-refuses-and-the-record-it-reads",
    "direction": "which-direction-a-guard-fails-in",
    # § 19's cadence, which is the reader's rather than this carrier's: the arm
    # below hands it the stop and sends whatever it answers.
    "cadence": "how-often-a-configuration-that-does-not-resolve-is-reported",
    "lease": "a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it",
    "shared": "a-resource-several-projects-share-and-the-one-count-they-hold-it-to",
    "already_run": "18-the-guard-on-a-command-the-host-has-already-run",
    "guardable": "what-may-be-guarded-and-the-two-ways-a-refusal-stands-down",
    "local_pass": "the-checks-a-push-starts-run-here-before-it",
    "unchecked_push": "a-push-whose-checks-have-not-passed-here-held-at-the-call",
    "held_nothing_cadence": "how-often-an-answer-that-holds-the-call-to-nothing-is-said",
    "behind": ("a-branch-that-has-fallen-behind-its-base-and-the-two-points-it-is-"
               "reported-at"),
    "prompt": "a-merge-put-to-the-person-at-the-prompt-and-the-record-it-leaves",
    "history": "which-way-a-branchs-history-moves-held-at-the-call",
    "filing": "an-item-created-by-hand-outside-the-filing-role-held-at-the-call",
    "offer": "a-done-check-a-person-answers-holds-the-merge-before-the-ask-does",
    "bare": "a-merge-made-outside-the-finishing-roles-command-held-at-the-call",
    # § 10's rule the sentence probe `unclaimed_acts` holds the shipped skills to.
    "exclusive_acts": "what-a-role-may-do-to-what-an-exclusive-resource-covers",
}

RECORD_CITATION = "schema § 7 → What a hook refuses, and the record it reads"
DIRECTION_CITATION = "schema § 7 → Which direction a guard fails in"
LEASE_CITATION = ("schema § 7 → A lease on an exclusive resource, and the exit paths that "
                  "release it")
SHARED_CITATION = ("schema § 7 → A resource several projects share, and the one count they hold "
                   "it to")
ALREADY_RUN_CITATION = "schema § 18 → The guard on a command the host has already run"
GUARDED_CITATION = ("schema § 18 → What may be guarded, and the two ways a refusal stands "
                    "down")
LOCAL_PASS_CITATION = "schema § 18 → The checks a push starts, run here before it"
UNCHECKED_PUSH_CITATION = ("schema § 7 → A push whose checks have not passed here, held at the "
                           "call")
LOCAL_TESTS_CITATION = "schema § 31 → The tests a session runs on its own machine"
LOCAL_TESTS_CARRIER = "local_tests.py"
SCENARIOS_CARRIER = "scenarios.py"
RELEASE_RUNS_CARRIER = "release_runs.py"
HELD_NOTHING_CADENCE_CITATION = ("schema § 18 → How often an answer that holds the call to "
                                 "nothing is said")
PROMPT_CITATION = ("schema § 7 → A merge put to the person at the prompt, and the record it "
                   "leaves")
BEHIND_CITATION = ("schema § 7 → A branch that has fallen behind its base, and the two points "
                   "it is reported at")

# § 18's five answers. ⛔ The first two refuse and the last three proceed, and the
# three are still reported apart: their remedies differ, which is the whole reason
# *nothing can run* exists -- a reader told *nothing has run* on a conflicted
# change is sent to run a suite whose result cannot land.
# What every answer of this arm is headed by. ⚠️ The guard's subject rather than
# its answer: one of the five answers below is spelled *already run* too, and a
# report headed by the same words twice reads as a stutter rather than as a
# verdict -- measured on this repository's own first live refusal.
REPORT_PREFIX = "The host's own runs"

ALREADY_RUN = "already run"
ALREADY_GREEN_HERE = "already green here"
NOTHING_HAS_RUN = "nothing has run"
NOTHING_CAN_RUN = "nothing can run"
UNESTABLISHED = "unestablished"
# § 18's fifth answer, and the second that refuses: a run mirroring the command
# reaches the change this tree is pushed as, and none exists for the code in hand
# yet. ⛔ It is the state a session is in while it iterates, which is why the
# guard is read on the change and not on the runs alone: read on the runs, every
# edit opened the guard again, and a session ran every mirror locally before each
# push and then waited for the host to run the same commands on the same code.
THE_HOSTS_TO_RUN = "the host's to run"
# A record of the facet the host has made no run of for this commit at all. ⚠️ Not
# one of § 18's answers: it is what sends the call to the reach reading, and it is
# reported as *nothing has run* where that reading lets the call through.
NO_RUN_YET = "no run yet"

# The remote a tree's base is read from, as `behind_of` reads it.
REMOTE = "origin"

# ⛔ The reasons § 18's escape table admits, each with what follows its colon,
# written `<kind>: <why>`. The list is closed, and what is left off it is the
# measured defect: a session set the escape to "the tree changed since the host's
# run" again and again, and the guard recorded overrides instead of preventing
# duplicates. The surface holds this list: the self-test asserts each entry is
# a row of § 18's table, and every refusal names them from here.
ESCAPE_KINDS: dict[str, str] = {
    "probe": "the defect planted",
}

# What a project's own probe prints where the host can run these jobs, and ⛔ the
# only string that satisfies the operational condition through that key: anything
# else proceeds, which is the fail-open direction arriving at somebody else's
# command.
OPERATIONAL = "operational"

# What the host reports for a run that never became one. ⚠️ A conclusion and not
# a status: the two cases § 2 names -- a suspended billing account and a run
# awaiting an action -- surface here rather than as an absent run, which is why
# condition 3 stands apart from the conclusion at all.
NOT_OPERATIONAL = {"startup_failure", "action_required", "stale"}

# A run or a job the host has not finished with. ⛔ Read as *the time is being
# spent now*, which is the duplicate this guard exists for -- and it is the one
# state where no step having executed is not an answer about the run: § 2's third
# precondition is a test for a run that is *over*, and applying it to one still
# going would wave through exactly the call that duplicates live work.
#
# ⚠️ Open rather than closed, deliberately: a status this set does not name is
# read as finished, and a finished run is then held to its steps. The vocabulary
# is the host's (§ 2), so a status nobody here has seen errs towards the check
# rather than past it.
IN_FLIGHT = {"queued", "in_progress", "requested", "waiting", "pending"}

# The carrier, and every event an arm here answers. ⛔ Held rather than assumed:
# an event that stopped being registered leaves the arm dead in every session,
# and a dead guard reports green on every act it was supposed to refuse.
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"
GUARD_EVENT = "PreToolUse"

# The events that give a place back, and what each of them covers. ⚠️ The keys
# are the harness's event names and the values are what the sweep is scoped to --
# the one call that just ended, the places the session took itself, the places
# one of its subagents took, or every place it is holding.
RELEASE_EVENTS = {
    "PostToolUse": "call",
    "PostToolUseFailure": "call",
    "Stop": "turn",
    "StopFailure": "turn",
    "SessionEnd": "session",
    "SubagentStop": "agent",
}

# The one tool whose calls reach anything a project would guard. A place is held
# by a command, and a command arrives through this tool.
GUARDED_TOOL = "Bash"

# § 7's two points a branch is measured against its base at, and ⛔ **two of the
# events above rather than all of them**: a session ending is a report
# nobody is left to act on, and a subagent stopping is not this tree's turn
# ending. The second entry is further narrowed to a call that merged, which is
# read with the merge guard's own grammar rather than a second one.
TURN_ENDED = "Stop"
CALL_FINISHED = "PostToolUse"
BEHIND_EVENTS = (TURN_ENDED, CALL_FINISHED)

# § 7's three answers for that reading. ⛔ Only the middle one carries a figure,
# and the figure may be absent on it: a base this tree does not hold yet is
# behind by an amount no local read can establish, which is still not level.
# ⚠️ `UNESTABLISHED` is § 18's own name reused rather than a second spelling of
# it, both subsections meaning the same thing by it.
LEVEL = "level"
BEHIND = "behind"

# What every answer of this arm is headed by, the way `REPORT_PREFIX` heads the
# already-run arm's: a report that opens with its subject is one a reader can
# tell from the lease sweep's in the same message.
BEHIND_PREFIX = "This branch against its base"

# ⛔ **Bounded against the carrier's own registered budget rather than picked**,
# and the arithmetic is the whole of the reason: this arm reaches the network
# twice at worst -- once to derive the base where the clone has no record of the
# remote's default, once for that base's head -- so two of these have to fit
# inside the budget the release hook is registered with, with the three local
# reads and the interpreter's own start inside what is left over. A read that
# hangs then costs itself rather than the hook, which is what the bound is for.
BEHIND_TIMEOUT = 3

# --- the record a guard reads ----------------------------------------------
#
# The form is the surface's: one comment on the change, keyed by the repository
# and the change's own number, stating the question, its verdict, the answer as it
# came back, who answered and when. It is a visible table rather than a hidden marker, for
# two reasons: the boundary carrier reports an HTML comment as a span that
# renders as nothing, so a record written as one would be surfaced as a finding
# every time a role ingested the change; and a record a person cannot read on the
# change is a record only a machine can audit.

RECORD_MARKER = "**mjolnir · recorded answer**"
RECORD_COLUMNS = ["question", "verdict", "answer", "answered by", "answered at", "at commit"]

# ⚠️ A record written without a verdict or a commit is still read, so that the
# questions no guard holds keep their answers and the merge guard can say what the
# answer lacks rather than that there is no answer.
OPTIONAL_COLUMNS = ("verdict", "at commit")

# ⛔ The whole commit and never a prefix: a comparison with an abbreviation is a
# comparison something has to resolve, and the guard resolves nothing.
COMMIT = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")

# § 2's key for what an approval covers, the value that widens it, and the value
# a project that states nothing has.
APPROVAL_COVERS = "host.landing.approval_covers"
COVERS_COMMIT = "commit"
COVERS_CONTENT = "content"

# § 2's key for what a merge with no approval covering it gets, the value that
# puts it to a person at the harness's own prompt, and the value a project that
# states nothing has. ⛔ Which mode a person answers is § 21's reading and is
# taken from the live guard rather than listed a second time here.
UNRECORDED_MERGE = "host.landing.unrecorded_merge"
UNRECORDED_DENY = "deny"
UNRECORDED_PROMPT = "prompt"

# What a record written for an answer given at the prompt states as the answer
# and as who gave it. ⛔ The second names the route and no person: the hook sees
# that the call was allowed and never who allowed it, and a name written here
# would be the fabricated attestation § 7 forbids.
PROMPT_ANSWER = "approved the merge call at the harness's permission prompt"
PROMPT_ANSWERER = "whoever answered the harness's permission prompt"

# The question a merge is held on, and where the whole vocabulary comes from.
# ⛔ The name is read out of the surface's own alternation rather than carried
# here: a role recording `merge-now` would satisfy nothing, and a guard matching
# a spelling this file invented would be the second statement of a vocabulary the
# surface already publishes.
#
# ⚠️ The spelling below is the one the guard matches, and `--self-test` asserts
# the surface still states it. That is the bargain every citation of the surface
# makes: one name, held by a run rather than by whoever edits either file.
#
# ⛔ This is the ask the route puts to a person immediately before the merge, and
# that is the point rather than an accident of which key was free. A guard keyed
# on any other question refuses a merge the person has already authorized --
# measured, and the reason the key moved here from `read_by_a_person`, which the
# surface has since retired from the alternation entirely.
#
# ⚠️ What this guard therefore establishes is that an approval is recorded, never
# that a person gave it: the verdict and the `answered by` cell are written by the
# same pass that writes the answer. § 7 states that bound rather than implying the
# stronger one, and what holds that cell honest is the authorship rule.
MERGE_QUESTION = "merge_now"
# The question whose record says the plan was run, which a plan not whole refuses (§ 41).
PLAN_QUESTION = "plan_run_by"
QUESTION_VOCABULARY = "recorded_answer.question"

# The one verdict that allows a merge, held to the surface's list the same way.
APPROVED = "approved"
WAIVED = "waived"
DECLINED = "declined"
VERDICT_VOCABULARY = "recorded_answer.verdict"

# § 13's done list as the guard reads it (issue 712). ⛔ The check names are the
# surface's: a question carries a verdict where it is both a recorded question and
# a done check, read from the two alternations, so no list of them is kept here.
DONE_KEY = "done"
DONE_VOCABULARY = "done.check"
DONE_BY_PERSON = "human"
DONE_MERGED = "merged"
DONE_CITATION = "schema § 7 → A done check a person answers holds the merge before the ask does"
# The person-answered check a configured try-it target's run is handed with (§ 53).
TRY_IT_CHECK = "human_verification"
TRY_IT_CITATION = "schema § 53 → What the finishing role does with it"
MERGES = "This command merges"
# The newest run of a gate that reads the change's body holds the merge (issue 839).
GATE_CITATION = (
    "schema § 7 → The newest run of a body-reading gate holds the merge beside the done checks"
)
# The event type whose trigger makes a workflow one that reads the body as it stands.
BODY_EDITED = "edited"
# The events whose `edited` is the change's own, and whose runs read the change: a run of
# any other event at the same head -- a push -- is not a reading of the body.
CHANGE_EVENTS = ("pull_request", "pull_request_target")
# ⛔ What the gate's reads share, in seconds, beside the done checks' reads: the guard's
# carrier timeout holds HOST_TIMEOUT x MERGE_READS + GATE_BUDGET and the budget § 38's
# reading of a split shares, which `--self-test` asserts, since a hook killed at its limit lets the merge through unheld.
GATE_BUDGET = 10
# The largest page the run listing asks for; a full page is read as unread, never whole.
GATE_PAGE = 100

# § 49's merge policy: the name a record it writes carries in `answered by`, the
# setting under which a guard holds such a record, and the digest of the bundle
# it admitted on. ⛔ A record naming the policy is written by its carrier alone:
# the `record` arm refuses the name, so an answer typed in a session cannot pass
# for the policy's.
POLICY_CITATION = "schema § 49 → A merge a project's policy admits, and the record it writes"
POLICY_BY = "policy merge.mode auto_when_proven"
MERGE_MODE_KEY = "merge.mode"
MERGE_MODE_POLICY = "auto_when_proven"
# The setting under which a person merges on the host's own interface, and no
# session merges by any route this guard holds.
MERGE_MODE_PERSON = "person_on_host"
PERSON_CITATION = "schema § The loop → A merge a person makes on the host"
POLICY_BUNDLE = re.compile(r"\bbundle (?P<digest>[0-9a-f]{64})\b")

# A change named the way the record is keyed. ⛔ The repository is part of the
# address and not context: a bare number names a different change in every
# repository the route carries.
CHANGE_ADDRESS = re.compile(r"^(?P<slug>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#(?P<number>\d+)$")

# A cell's own pipe, escaped on the way in so an answer carrying one does not
# become two columns. Read back by the inverse, so the answer a guard reports is
# the answer somebody gave.
PIPE = "|"
PIPE_ESCAPED = "\\|"

# --- what a merge call looks like ------------------------------------------
#
# ⛔ Two spellings, because both are in use: the host client's own subcommand and
# the same act through its raw API arm. A grammar that knew only the first would
# leave the second unguarded, which is a guard that reads as installed.
#
# ⚠️ Matched on the parsed words rather than on the text, for the reason the
# boundary carrier's outward arm is: a flag that takes a value has to be skipped
# with its value, and a path that happens to contain the word `merge` is not a
# merge.
MERGE_API = re.compile(r"^/?repos/(?P<slug>[^/]+/[^/]+)/pulls/(?P<number>\d+)/merge$")
WRITE_METHODS = {"PUT", "POST", "PATCH"}

# ⛔ The same endpoint named by its address, which any client that speaks HTTP
# can write to -- the host's own client among them. Searched for inside a word
# rather than matched against one, so an address inside a program a call runs is
# read as well as one standing alone. ⚠️ The address is the API's on either a
# hosted or an enterprise host, which is the one shape `api/v3/` distinguishes.
MERGE_URL = re.compile(
    r"https?://[^/\s'\"]+/(?:api/v3/)?repos/(?P<slug>[^/\s'\"]+/[^/\s'\"]+)/pulls/"
    r"(?P<number>\d+)/merge(?![\w/.-])"
)
# ⛔ The methods that leave the endpoint as it was. A request naming the address
# and stating none of them is a write: what the guard holds is irreversible, so a
# method it could not read is the merge rather than the read (§ 7's direction).
READ_METHODS = {"GET", "HEAD"}
REQUEST_METHOD_FLAGS = ("-X", "--request", "--method")
REQUEST_READ_FLAGS = {"-I", "--head", "--spider"}

# The administrator override, and the key a project allows it under.
ADMIN_FLAG = "--admin"
ADMIN_OVERRIDE = "host.landing.admin_override"
OVERRIDE_ALLOWED = "allowed"

# ⛔ A local merge into a held branch, which the client's merge subcommand never
# sees. Held is the integration branch -- what a remote records as its default,
# read and never named here -- and every branch `protected` names.
PROTECTED = "host.landing.protected"
LOCAL_MERGES = {"merge", "pull"}
# ⚠️ These continue or abandon a merge already begun, which was held when it began.
LOCAL_MERGE_RESUMES = {"--abort", "--quit", "--continue"}
LOCAL_VALUE_FLAGS = {"-m", "-F", "--file", "-s", "--strategy", "-X", "--strategy-option",
                     "--into-name", "--cleanup", "--depth", "--deepen", "--shallow-since",
                     "--shallow-exclude", "--upload-pack", "-j", "--jobs", "--recurse-submodules"}
GIT_VALUE_FLAGS = {"-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
# The names a merge uses for a branch's own upstream, which brings the branch
# level with itself rather than landing anything on it.
OWN_UPSTREAM = {"@{u}", "@{upstream}", "@{push}"}
# The subcommands that change which branch a later merge in the same call lands
# on, and the flags whose value is the branch they create and check out.
BRANCH_SWITCHES = {"checkout", "switch"}
NEW_BRANCH_FLAGS = ("-b", "-B", "-c", "-C", "--orphan")

# A change named as a web address, which is the other form the client accepts.
PULL_URL = re.compile(r"/pull/(?P<number>\d+)")

# ⛔ The flags of each subcommand that take a **separate** value, which have to
# be skipped with their value before anything else is read as the change. The
# same measurement the boundary carrier records for `git -C`: dropping every word
# that starts with a dash and reading the next one makes a flag's value look like
# a positional, and here that value is `--repo`'s — so a merge naming no change
# would have been checked against the repository slug read as a change.
MERGE_VALUE_FLAGS = {"--repo", "-R", "--body", "-b", "--body-file", "-F", "--subject", "-t",
                     "--match-head-commit", "--author-email", "-A"}
API_VALUE_FLAGS = {"--method", "-X", "--field", "-F", "--raw-field", "-f", "--input",
                   "--header", "-H", "--jq", "-q", "--template", "--hostname", "--cache"}

# ⛔ The raw arm needs the method read, because the same path is a read and a
# write. With no method stated the client sends a read unless a field is passed,
# in which case it sends a write -- so a grammar that fired on the path alone
# would refuse the call that *asks* whether a change is merged, which is one of
# the reads the finishing role makes before merging anything.
METHOD_FLAGS = ("--method", "-X")
FIELD_FLAGS = ("-f", "--raw-field", "-F", "--field", "--input")

# How long a command of somebody else's may run before its answer is no longer
# worth waiting for. ⚠️ Bounded well inside the carrier's own timeout: a probe
# that hangs must cost the call a known delay rather than the whole hook.
# ⚠️ A resource's own `probe_timeout` is read in its place where the project states
# one, and the reader bounds that value for the same reason.
PROBE_TIMEOUT = 5

# How long one reading may spend asking whether background work has ended, over
# every lease it asks about. Shared, because the guard's own budget is.
BACKGROUND_BUDGET = 5

# How long a project's `room` command may run where its `room_timeout` is unwritten,
# and the two first lines it may answer with (§ 10).
ROOM_TIMEOUT = 5
HAS_ROOM = "room"
NO_ROOM = "no room"

# The seconds from the start of a guard's answer by which every ask about a resource
# stating `room` has ended. ⛔ Inside the limit the carrier registers for the guard,
# which `--self-test` asserts: a guard stopped there lets its call through unheld.
GUARD_ASKS_BY = 30

# How long a wait rests between two readings of a resource. A probe is a command the
# project pays for, so the rest is what bounds how often it is asked.
WAIT_REST = 2

# ⛔ The merge guard makes up to this many host reads in one call, and a hook the
# harness kills is a merge held to nothing -- so the two figures multiplied stay
# inside the carrier's own timeout, which `--self-test` asserts off the carrier.
HOST_TIMEOUT = 5
MERGE_READS = 5

# What every refusal of a host read names as its remedy. ⛔ A re-run, and never a
# wait inside the hook: a hook ended at its time limit lets its call through
# unheld (ruling 56 in `docs/divergences-and-rulings.md`), so the wait is named
# and the person or role re-runs the call once it has passed.
RERUN = "Re-run this command"

# What the already-run guard's reports name instead: that guard proceeds on what
# it could not read, so nothing is re-run -- it reads the host again on the next
# call.
READ_AGAIN = "The next call reads the host again"

# `write_record`'s status for a write whose outcome is unknown: the client was
# stopped at its bound, so the comment may or may not have reached the host. ⛔
# Apart from a refusal, which is a write that did not land; the carrier exits 1
# on either.
WRITE_UNKNOWN = 3

# ⚠️ Tighter than the merge guard's, because this arm may make three reads where
# that one makes two and runs on every call rather than on a merge: the whole of
# what it may cost has to stay inside the carrier's own timeout, and a guard that
# makes a session slow is a guard somebody removes.
ALREADY_RUN_TIMEOUT = 5

# What the host's client prints, lower-cased, where the branch has no change open
# on it: the one failed conflict read that is an answer, since a branch with no
# change is the ordinary state the already-run guard proceeds in.
NO_CHANGE_OPEN = "no pull requests found"

# How much of a command a report quotes.
SHOWN = 160


# --- the store --------------------------------------------------------------
#
# ⛔ Derived, never configured. A lease is not an artifact a role hands the next
# one (§ 11's store), and nothing reads it to decide what to do next: it is this
# guard's own scratch, and a key for it would be one more thing an adopting
# project has to get right before anything is held.
#
# ⚠️ Under the system temp directory **on purpose**, which is the one place § 11
# warns a store does not survive a reboot. For a lease that is the wanted
# behaviour and not a cost: a reboot releases the resource too, so a lease that
# outlived one would hold a place on something that is no longer running.


def _number(value: Value) -> float:
    """`float(value or 0)`, for a figure read back from a lease or a configuration."""
    if not value:
        return 0.0
    if isinstance(value, (int, float, str)):
        return float(value)
    raise TypeError(f"float() argument must be a string or a number, not "
                    f"'{type(value).__name__}'")


def _whole(value: Value, absent: int) -> int:
    """`int(value or absent)`, for a figure read back from a lease or a configuration."""
    if not value:
        return absent
    if isinstance(value, (int, float, str)):
        return int(value)
    raise TypeError(f"int() argument must be a string or a number, not "
                    f"'{type(value).__name__}'")


def _key(value: Value, key: str) -> Value:
    """`value[key]` for a parsed mapping, raising as subscripting anything else would."""
    if isinstance(value, dict):
        return value[key]
    raise TypeError(f"'{type(value).__name__}' object is not subscriptable by {key!r}")


def _dumps(value: Value) -> str:
    """`json.dumps`, for a value of the shape everything here reads back."""
    return json.dumps(value)


def _slug(config: Reading) -> str | None:

    """The repository this configuration states, or None where it states none."""
    stated = config.get("host.repo")
    return str(stated) if stated else None


def store_key(skills_root: str | Path, git: GitRun | None = None) -> str:
    """What one project's leases are counted under, the same from every tree of it.

    ⛔ **The repository and not the tree** (§ 7 → A lease on an exclusive resource):
    the repository's common git directory, which every work tree of it and every
    subdirectory resolves to alike, with the skills root's place inside its tree,
    so two projects living in one repository still count apart. Keyed by the
    skills root's own path, a session in a sibling tree wrote its leases where
    this one never read, and `subject: tree` queued nothing against it.

    Where git answers nothing — no repository, no git on the path, a read that
    timed out — the key is the skills root's resolved path, which is what every
    project was keyed by before, so a directory with no repository behind it
    keeps its one place.
    """
    root = str(Path(skills_root).resolve())
    code, out = (git or _run_git)(root, ["rev-parse", "--git-common-dir", "--show-prefix"])
    lines = out.split("\n") if code == 0 else []
    if not lines or not lines[0].strip():
        return root
    common = Path(lines[0].strip())
    if not common.is_absolute():
        common = Path(root) / common
    prefix = lines[1].strip().strip("/") if len(lines) > 1 else ""
    return f"{common.resolve()}\0{prefix}"


def store_for(skills_root: str | Path, git: GitRun | None = None) -> Path:
    """Where this project's leases live.

    Keyed by a digest of `store_key` rather than by a path, so two projects on
    one machine never share a place and nothing about either of them is written
    into a directory name.
    """
    return _store_at(store_key(skills_root, git))


def _store_at(key: str) -> Path:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / "mjolnir-leases" / digest


# --- a resource several projects share --------------------------------------
#
# The rule is § 7's *A resource several projects share, and the one count they hold it
# to*. A shared entry is one that states `shared_as`; `resources_here` puts what this
# project is and where the count lives on it as `_shared`, and every reading below asks
# the entry rather than the configuration.

# ⛔ Fixed, and never read from TMPDIR, HOME or an XDG variable: each of those follows
# the environment, and two sessions of one user standing in different environments
# would each count alone. A module name so that a suite can point it elsewhere.
SHARED_BASE = Path("/tmp")

# How long what a project states about a shared resource stands with no session of that
# project reading the resource. A project that left the machine stops ruling the cap.
STATED_FOR = 7 * 24 * 60 * 60


def shared_root(make: bool = True) -> tuple[Path | None, str]:
    """(where this user's shared stores live, "") or (None, why it cannot be used).

    ⛔ Every user can write in the directory this one is made in, so what stands at the
    name is trusted only where it is a real directory of this user, closed to others.
    """
    kept = SHARED_BASE / f"mjolnir-{os.getuid()}"
    if make:
        try:
            kept.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError as error:
            return None, f"{kept} could not be made ({type(error).__name__})"
    try:
        found = os.lstat(kept)
    except OSError as error:
        return None, f"{kept} could not be read ({type(error).__name__})"
    if stat.S_ISLNK(found.st_mode):
        return None, f"{kept} is a symbolic link"
    if not stat.S_ISDIR(found.st_mode):
        return None, f"{kept} is not a directory"
    if found.st_uid != os.getuid():
        return None, f"{kept} belongs to another user"
    if found.st_mode & 0o077:
        return None, f"{kept} is open to other users"
    return kept / "shared", ""


def shared_store(name: str) -> tuple[Path | None, str]:
    """(where the places on one shared resource live, "") or (None, why not)."""
    root, why = shared_root()
    if root is None:
        return None, why
    store = root / hashlib.sha256(name.encode("utf-8")).hexdigest()[:16]
    try:
        store.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        return None, f"{store} could not be made ({type(error).__name__})"
    if not os.access(store, os.W_OK | os.X_OK):
        return None, f"{store} cannot be written"
    return store, ""


def shared_stores() -> list[Path]:
    """Every shared store of this user that exists, none being made by the asking."""
    root, _why = shared_root(make=False)
    if root is None:
        return []
    try:
        return sorted(one for one in root.iterdir() if one.is_dir())
    except OSError:
        return []


def project_id(skills_root: str | Path) -> str:
    """What one project is told apart by in a shared store: a digest of `store_key`."""
    return hashlib.sha256(store_key(skills_root).encode("utf-8")).hexdigest()[:16]


def project_name(config: Reading) -> str:
    """How a project is named to the sessions of another one."""
    common, _, prefix = store_key(config.skills_root).partition("\0")
    try:
        shown = _slug(config)
    except Exception as error:  # noqa: BLE001 -- only the reader's refusal is answered here
        # A repository each of several roots states for itself has no one name to give.
        if type(error).__name__ != "ConfigError":
            raise
        shown = None
    if shown is None:
        shown = str(Path(common).parent) if Path(common).name == ".git" else common
    return f"{shown} ({prefix})" if prefix else shown


def resources_here(config: Reading) -> list[Block]:
    """`resources`, with what a shared entry is counted by put on it as `_shared`."""
    stated = resources(config)
    if not any(entry.get("shared_as") for entry in stated):
        return stated
    identity, project = project_id(config.skills_root), project_name(config)
    root = (config.root_key or "") if isinstance(config, Config) else ""
    found: list[Block] = []
    for entry in stated:
        name = as_text(entry.get("shared_as"))
        if name:
            store, why = shared_store(name)
            entry = {**entry, "_shared": {
                "name": name, "id": identity, "project": project, "root": root,
                "store": "" if store is None else str(store), "why": why,
            }}
        found.append(entry)
    return found


def _sharing(entry: Block) -> Block:
    return as_block(entry.get("_shared"))


def _resource(entry: Block) -> str:
    """What a lease and a ticket on this entry are matched by."""
    return str(_sharing(entry).get("name") or entry.get("name"))


def _place(entry: Block, where: Path) -> Path | None:
    """The store this entry's places live in: its shared one, or the repository's."""
    told = _sharing(entry)
    if not told:
        return where
    return Path(as_text(told.get("store"))) if told.get("store") else None


def _whose(entry: Block) -> str:
    """The project a reading of this entry is made for, or `""` where nothing is shared."""
    return as_text(_sharing(entry).get("id"))


def _held_key(project: Value, key: Value) -> str:
    """A holding key as it is compared: with its project, where it carries one.

    ⛔ One session running one command in two projects has one call key, so without the
    project a call in the second would be answered from the lease of the first.
    """
    return f"{project}\0{key}" if project else str(key)


def _lease_key(lease: Block) -> str:
    return _held_key(lease.get("project_id"), lease.get("key"))


def _lined(entry: Block) -> bool:
    """Whether the places in line count against a call: a line stated, or a shared entry.

    ⛔ Every shared entry, whatever this project states about waiting: another project's
    session may be in line, and a call that did not look would overtake it.
    """
    return entry.get("wait_holds_for") is not None or bool(_sharing(entry))


def _signed(entry: Block, record: Block) -> Block:
    """A lease or a ticket, naming its project where the resource is shared."""
    told = _sharing(entry)
    if not told:
        return record
    return {**record, "project": told.get("project"), "project_id": told.get("id")}


def _with_terms(entry: Block, lease: Block) -> Block:
    """A lease signed, with what its own project states about when it ends (§ 7).

    ⛔ Written by the project that took it, so that no other project's settings end it
    or leave it out of the count.
    """
    if entry.get("room") is not None:
        # What tells a holder that was asked about from one that was not (`_promised`).
        lease = {**lease, "room": True}
    if not _sharing(entry):
        return lease
    return {**_signed(entry, lease), "stated": {
        key: entry.get(key) for key in ("grace", "probe_reaches", "background_end")
    }}


# What a project states about a shared resource that another may state differently.
COMPARED = ("cap", "wait_up_to", "wait_holds_for")


def _statement_path(entry: Block, store: Path) -> Path:
    told = _sharing(entry)
    digest = hashlib.sha256(f"{told.get('id')}\0{told.get('root')}".encode("utf-8")).hexdigest()
    return store / f"{digest[:24]}.project"


def _state(entry: Block, store: Path, now: float) -> None:
    """Leave what this project states beside the places, for every other one to read."""
    if _sharing(entry):
        _rewrite(_statement_path(entry, store),
                 {**_signed(entry, {}), **{key: entry.get(key) for key in COMPARED}, "at": now})


def _statements(store: Path, now: float) -> Held:
    """What each project states about one shared resource, the lapsed ones removed."""
    found: Held = []
    try:
        files = sorted(one for one in store.iterdir() if one.suffix == ".project")
    except OSError:
        return []
    for path in files:
        told = _read_lease(path)
        if told is None or now - _number(told.get("at")) >= STATED_FOR:
            path.unlink(missing_ok=True)
            continue
        found.append((path, told))
    return found


def _cap(entry: Block, store: Path, now: float) -> int:
    """How many may hold it: the smallest cap any project sharing it states."""
    own = _whole(entry.get("cap"), 1)
    if not _sharing(entry):
        return own
    return min([own, *(_whole(told.get("cap"), own) for _path, told in _statements(store, now))])


def _named_apart(entry: Block, record: Block) -> str:
    """The project a lease, a ticket or a statement names, told apart from this one."""
    told = _sharing(entry)
    name = str(record.get("project"))
    if record.get("project_id") != told.get("id") and name == told.get("project"):
        return f"{name} (another checkout of it)"
    return name


def _differences(entry: Block, store: Path, now: float) -> list[str]:
    """One line per figure two projects state differently, with both and what holds."""
    told = _sharing(entry)
    if not told:
        return []
    mine = _statement_path(entry, store)
    cap = _cap(entry, store, now)
    lines: list[str] = []
    for path, other in _statements(store, now):
        if path == mine:
            continue
        for key in COMPARED:
            here, there = entry.get(key), other.get(key)
            if here == there:
                continue
            lines.append(
                f"`{key}` differs on the shared `{told.get('name')}`: {told.get('project')} "
                f"states {'none' if here is None else here} and {_named_apart(entry, other)} "
                f"states {'none' if there is None else there}; "
                + (f"the smallest, {cap}, holds" if key == "cap"
                   else "each project's own wait keeps its own")
            )
    return lines


def _reported(entry: Block, counted: int, leases: Held) -> str:
    """What the probe's count is a count of, in the words a report carries."""
    if entry.get("probe") is None:
        return "the resource cannot be asked, so its leases are the whole of the count"
    told = _sharing(entry)
    if not told or entry.get("probe_reaches") == "machine":
        return f"the resource itself reports {counted} held"
    others = sum(1 for _path, lease in leases
                 if lease.get("resource") == _resource(entry)
                 and lease.get("project_id") != told.get("id"))
    return (f"the probe of {told.get('project')} reports {counted} held, a partial count: it "
            f"sees that project's holders only, and {others} lease(s) of other projects are "
            "added to it")


def _who_holds(entry: Block, store: Path, session: str, now: float) -> str:
    """The projects holding a shared resource and the ones in line ahead of this session."""
    if not _sharing(entry):
        return ""
    held = [_named_apart(entry, lease) for _path, lease in live_leases(store, now)
            if lease.get("resource") == _resource(entry)]
    line = _tickets(entry, store, now)
    ahead = [_named_apart(entry, ticket)
             for _path, ticket in line[:_ahead(line, session, _whose(entry))]]
    said = [f"{verb} {', '.join(f'{names.count(one)} from {one}' for one in sorted(set(names)))}"
            for verb, names in (("its leases are", held), ("in line ahead are", ahead)) if names]
    return f" ({'; '.join(said)})" if said else ""


def _forget_unstated(config: Reading, now: float) -> None:
    """Drop what this project left about shared resources it no longer states.

    ⛔ Not where this project still holds a place or a turn there: its work trees are one
    project, and the one asking may be the only one whose configuration lacks the name.
    """
    stores = shared_stores()
    if not stores:
        return
    views: Sequence[Reading] = _views(config) or [config]
    kept = {hashlib.sha256(name.encode("utf-8")).hexdigest()[:16]
            for view in views for entry in resources(view)
            for name in [as_text(entry.get("shared_as"))] if name}
    mine = project_id(config.skills_root)
    for store in stores:
        if store.name in kept:
            continue
        waiting = [ticket for path in _ticket_files(store)
                   for ticket in [_read_lease(path) or {}] if _number(ticket.get("until")) >= now]
        if any(one.get("project_id") == mine
               for one in [*waiting, *(lease for _path, lease in live_leases(store, now))]):
            continue
        for path in store.glob("*.project"):
            if (_read_lease(path) or {}).get("project_id") == mine:
                path.unlink(missing_ok=True)


def _publish(path: Path, record: Block) -> None:
    """Write a record under a name nobody holds, seen whole or not at all.

    ⛔ Written beside the name and linked to it: a reader deletes a lease it cannot
    parse, so one opened and then filled could be deleted half written, and its holder
    would run uncounted. A filesystem that refuses links takes the plain exclusive
    write, with that gap. Raises `FileExistsError` where the name is taken.
    """
    handle, beside = tempfile.mkstemp(dir=str(path.parent), suffix=".new")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(record, out)
        try:
            os.link(beside, path)
        except FileExistsError:
            raise
        except OSError:
            with open(path, "x", encoding="utf-8") as plain:
                json.dump(record, plain)
    finally:
        Path(beside).unlink(missing_ok=True)


def _lease_files(store: Path) -> list[Path]:
    try:
        return sorted(p for p in store.iterdir() if p.suffix == ".json")
    except OSError:
        return []


# What a record beside a resource is counted or ordered by.
FIGURES = ("taken", "ttl", "until", "arrived", "at", "cap", "admitted")


def _read_lease(path: Path) -> Block | None:
    """A lease, a ticket or a statement, or `None` where it is no record of this arm's.

    ⛔ One whose figures are no figures is none either: every reader counts by them, and
    in a store several projects share one such file would stop the exits of them all.
    """
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
        read = as_value(loaded)
    except (OSError, ValueError):
        return None
    if not isinstance(read, dict):
        return None
    figures = [read.get(key) for key in FIGURES] + [as_block(read.get("stated")).get("grace")]
    if any(one is not None and (isinstance(one, bool) or not isinstance(one, (int, float))
                                or not math.isfinite(one)) for one in figures):
        return None
    return read


def _ticket_files(store: Path) -> list[Path]:
    try:
        return sorted(p for p in store.iterdir() if p.suffix == ".ticket")
    except OSError:
        return []


def live_tickets(store: Path, resource: Value, now: float) -> Held:
    """Every place in line for one resource, first arrival first, the stale ones removed.

    ⛔ A ticket is kept by its waiter reading the resource again, and never by the
    call that wrote it: a wait has a hard time limit, and a ticket that died with
    its call would put its waiter at the back each time it waited again.
    """
    found: Held = []
    for path in _ticket_files(store):
        ticket = _read_lease(path)
        if ticket is None or now > _number(ticket.get("until")):
            path.unlink(missing_ok=True)
            continue
        if ticket.get("resource") == resource:
            found.append((path, ticket))
    # The file name breaks a tie, so every reader sees one order.
    def arrival(one: tuple[Path, Block]) -> tuple[float, str]:
        return _number(one[1].get("arrived")), one[0].name

    return sorted(found, key=arrival)


def _tickets(entry: Block, store: Path, now: float) -> Held:
    """`live_tickets` for one entry."""
    return live_tickets(store, _resource(entry), now)


def _ticket_path(entry: Block, store: Path, session: str | None) -> Path:
    who = _held_key(_whose(entry), session)
    digest = hashlib.sha256(f"{_resource(entry)}\0{who}".encode("utf-8")).hexdigest()[:24]
    return store / f"{digest}.ticket"


def _ahead(tickets: Held, session: str | None, project: str = "") -> int:
    """How many in line are ahead of this session: everyone, where it holds no ticket."""
    for count, (_path, ticket) in enumerate(tickets):
        if ticket.get("session") == session and (ticket.get("project_id") or "") == project:
            return count
    return len(tickets)


def live_leases(store: Path, now: float) -> Held:
    """Every lease still counting, with the expired ones removed on the way past.

    ⛔ Expiry is applied on every read rather than by anything sweeping on a
    schedule. There is no process here that runs when no session is running, so a
    lease that only a sweep could remove would be a place held until somebody
    happened to take the next one.
    """
    found: Held = []
    for path in _lease_files(store):
        lease = _read_lease(path)
        if lease is None:
            # ⚠️ A file this cannot parse is removed rather than counted: it was
            # written by this arm or by nothing, and counting it would hold a
            # place against a record no release could ever match.
            path.unlink(missing_ok=True)
            continue
        if now - _number(lease.get("taken")) >= _number(lease.get("ttl")):
            path.unlink(missing_ok=True)
            continue
        found.append((path, lease))
    return found


# --- whether background work has ended --------------------------------------


def process_table() -> dict[int, tuple[int, str, str]] | None:
    """Every process here as pid -> (parent, when it started, its arguments).

    ⛔ `None` where the table could not be read, and a table this process is not
    in is one: what is missing from it has not been shown to have ended.
    ⚠️ A process that has exited and is not yet reaped is left out.
    """
    try:
        proc = subprocess.run(
            ["ps", "-axww", "-o", "pid=,ppid=,stat=,lstart=,args="],
            capture_output=True, text=True, errors="replace", timeout=PROBE_TIMEOUT,
            # The start is a local time, so the zone is fixed for it to compare.
            env={**os.environ, "LC_ALL": "C", "TZ": "UTC"},
        )
    except (OSError, subprocess.SubprocessError):
        return None
    table: Table = {}
    for line in proc.stdout.splitlines():
        parts = line.split(None, 8)
        if len(parts) < 8 or not (parts[0].isdigit() and parts[1].isdigit()):
            continue
        if parts[2].startswith("Z"):
            continue
        table[int(parts[0])] = (
            int(parts[1]), " ".join(parts[3:8]), parts[8] if len(parts) > 8 else ""
        )
    return table if os.getpid() in table else None


def _started(pid: int, listed: str) -> str:
    """When a process started, in the most exact form this machine states.

    ⚠️ Where the kernel states it in ticks, the listed time is derived from them
    and moves when the clock is set, so the ticks are what is compared.
    """
    try:
        told = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
        return told.rpartition(")")[2].split()[19]
    except (OSError, IndexError):
        return listed


def _process_space() -> str:
    """What a process identifier is relative to, or `""` where it is the machine."""
    try:
        return os.readlink("/proc/self/ns/pid")
    except OSError:
        return ""


def _unquoted(text: str) -> str:
    return re.sub(r"[\s'\"\\]", "", text)


def _pid_of(process: list[Value]) -> float:
    return _number(process[0])


def _oldest_first(one: tuple[Path, Block]) -> tuple[float, str]:
    return _number(one[1].get("taken")), one[0].name


def launched_process(command: str, table: Table, recorded: set[tuple[Value, ...]], me: int,
                     started: Started = _started, expected: int = 1,
                     which: int = 0) -> list[Value] | None:
    """The process the harness started for this command, as `[pid, started]`.

    A child of something this process descends from, whose arguments carry the
    command. ⛔ Compared without quotes and whitespace, the harness quoting the
    command again on its way into a shell. `None` where none matches, or more than
    `expected`.
    """
    line: set[int] = set()
    pid = me
    while pid in table and pid not in line:
        line.add(pid)
        pid = table[pid][0]
    wanted = _unquoted(command)
    found: list[list[Value]] = []
    for pid, (parent, listed, arguments) in table.items():
        if pid in line or parent not in line or wanted not in _unquoted(arguments):
            continue
        one: list[Value] = [pid, started(pid, listed)]
        if tuple(one) not in recorded:
            found.append(one)
    found.sort(key=_pid_of)
    return found[which] if which < len(found) <= expected else None


def _launches(held: Held, entry: Block, session: str, command: str,
              call: str) -> tuple[Held, int, int]:
    def alike(lease: Block) -> bool:
        return (lease.get("resource") == _resource(entry)
                and (lease.get("project_id") or "") == _whose(entry)
                and lease.get("said") == _call_key(session, command))

    waiting = sorted(((path, lease) for path, lease in held
                      if alike(lease) and lease.get("background")
                      and not lease.get("processes")),
                     key=_oldest_first)
    mine = _of_call([one for one in waiting if not one[1].get("unidentified")], session, command,
                    call, lambda: _whose(entry))
    beside = any(alike(lease) and not lease.get("background") for _path, lease in held)
    which = next((number for number, path in enumerate(
        path for path, lease in waiting if not lease.get("unidentified"))
                  if mine and path == mine[0][0]), 0)
    return mine, 1 if beside else max(1, len(waiting)), which


def record_process(stated: list[Block], store: Path, session: str, cwd: str, command: str,
                   now: float, table: Table | None = None, me: int | None = None,
                   started: Started = _started, launchers: Sequence[Block] = (),
                   call: str = "", carried: Sequence[str] = ()) -> list[str]:
    """Write which process a launched background call started onto its lease.

    Returns the resources whose process could not be identified.
    """
    mine = [entry for entry in stated
            if entry.get("background_end") == "process"
            and any(claims(entry, one, launchers) for one in (command, *carried))]
    if not mine:
        return []
    held = {at: live_leases(at, now)
            for at in {place for entry in mine for place in [_place(entry, store)] if place}}
    recorded = {tuple(as_list(one)) for leases in held.values() for _path, lease in leases
                for one in as_list(lease.get("processes"))}
    read = process_table() if table is None else table
    missed: list[str] = []
    for entry in mine:
        at = _place(entry, store)
        if at is None:
            continue
        expected, which = 1, 0
        if entry.get("subject") == "tree":
            key = _held_key(_whose(entry), _tree_key(cwd))
            launched = [(path, lease) for path, lease in held[at]
                        if lease.get("resource") == _resource(entry)
                        and _lease_key(lease) == key and lease.get("background")]
        else:
            launched, expected, which = _launches(held[at], entry, session, command, call)
        found = None if read is None else launched_process(
            command, read, recorded, os.getpid() if me is None else me, started, expected, which
        )
        for path, lease in launched:
            if found is None:
                # ⛔ Kept on the lease: a tree's place may cover work that was
                # identified too, and its end is not this one's.
                lease["unidentified"] = True
                missed.append(str(entry.get("name")))
            else:
                lease["processes"] = [*as_list(lease.get("processes")), found]
                lease["space"] = _process_space()
            _rewrite(path, lease)
    return missed


def _rewrite(path: Path, lease: Block) -> None:
    beside = path.with_suffix(f".{os.getpid()}")
    try:
        beside.write_text(json.dumps(lease), encoding="utf-8")
        os.replace(beside, path)
    except OSError:
        # The lease stands as it was, with no process on it, so it expires.
        beside.unlink(missing_ok=True)


def _process_ended(lease: Block, table: Table | None, started: Started) -> tuple[bool, str]:
    """(whether every process recorded on this lease has ended, or why not known)."""
    processes = as_list(lease.get("processes"))
    if lease.get("unidentified") or not processes:
        return False, "the process it started was not identified"
    if table is None:
        return False, "the processes here could not be read"
    if lease.get("space") != _process_space():
        return False, "its process was recorded from somewhere its identifier means another one"
    for one in processes:
        pid, began = as_list(one)
        # ⛔ The start is compared and not the identifier alone, which is handed
        # out again once its process is gone.
        if isinstance(pid, int) and pid in table and started(pid, table[pid][1]) == began:
            return False, ""
    return True, ""


def _probe_ended(entry: Block, lease: Block, root: str | Path, run: ShellRun | None,
                 limit: float, now: float) -> tuple[bool, str]:
    if now - _number(lease.get("taken")) <= _whole(entry.get("background_grace"), 0):
        return False, ""
    if limit <= 0:
        return False, "the time for asking had run out"
    runner: ShellRun = run if run is not None else _run_in_shell
    told = {
        "MJOLNIR_PLACE_KEY": str(lease.get("key")),
        "MJOLNIR_PLACE_COMMAND": str(lease.get("command")),
    }
    try:
        code, out = runner(str(entry.get("background_probe")), root, limit, told)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return False, f"{type(error).__name__} while asking whether its work has ended"
    said = out.strip()
    if code != 0 or said not in ("running", "ended"):
        return False, f"the background probe exited {code} printing {said[:40]!r}"
    return said == "ended", ""


def end_background(stated: list[Block], store: Path, now: float, root: str | Path, *,
                   run: ShellRun | None = None, most: float | None = None,
                   table: Table | None = None, started: Started = _started) -> dict[Path, str]:
    """Free every place whose background work has ended, on the way past.

    Returns why it is unestablished, for each lease where it is. ⛔ Those are left
    to their lifetime, and nothing here lengthens one.

    ⛔ A shared lease ends by what the project that took it states, which the lease
    carries, and its `background_probe` is run by that project alone: a hook running
    another project's command runs what nobody in this one agreed to.
    """
    asked = [entry for entry in stated
             if _sharing(entry) or entry.get("background_end") in ("process", "probe")]
    if not asked:
        return {}
    budget = BACKGROUND_BUDGET if most is None else min(BACKGROUND_BUDGET, most)
    deadline = time.monotonic() + budget
    unknown: dict[Path, str] = {}
    read = False
    held = [(entry, path, lease) for entry in asked for at in [_place(entry, store)]
            if at is not None for path, lease in live_leases(at, now)
            if lease.get("resource") == _resource(entry) and lease.get("background")]
    for entry, path, lease in held:
        shared = bool(_sharing(entry))
        mode = (as_block(lease.get("stated")) if shared else entry).get("background_end")
        if mode not in ("process", "probe"):
            continue
        if mode == "process":
            if table is None and not read and lease.get("processes"):
                table, read = process_table(), True
            ended, why = _process_ended(lease, table, started)
        elif shared and lease.get("project_id") != _whose(entry):
            ended, why = False, (f"only {_named_apart(entry, lease)}, which took it, asks "
                                 "whether its work has ended")
        elif not entry.get("background_probe"):
            ended, why = False, "this project no longer states the command that says so"
        else:
            ended, why = _probe_ended(
                entry, lease, root, run, deadline - time.monotonic(), now
            )
        if ended:
            path.unlink(missing_ok=True)
        elif why:
            unknown[path] = why
    return unknown


# --- the resources a project states ----------------------------------------


def resources(config: Reading) -> list[Block]:
    """`branch_model.exclusive_resources`, as the configuration states it.

    ⛔ Read through the shared reader and never parsed here, which is also what
    makes the empty case free: a project that states `[]` reaches this with an
    empty list and every arm below answers nothing.
    """
    return as_blocks(config.get("branch_model.exclusive_resources"))


def claims(entry: Block, command: str, launchers: Sequence[Block] = ()) -> bool:
    """Does this call put that resource at stake?

    The two forms of `claimed_by` are `schema.md § 10 -> Exclusive resources`'s.
    ⛔ A list is read at each command position, and a form that never claims
    spares the position it matches and no other, so it hides no claim beside it.
    """
    stated = entry.get("claimed_by")
    if isinstance(stated, list):
        spared = as_blocks(entry.get("never_claims"))
        return any(
            any(position.names_the_call(called, arguments, one) for one in as_blocks(stated))
            and not any(position.names_the_call(called, arguments, one) for one in spared)
            for segment in position.segments(command, launchers)
            for called, arguments in position.command_chain(segment, launchers)
        )
    pattern = str(stated or "")
    if not pattern:
        return False
    try:
        return bool(re.search(pattern, command))
    except re.error:
        # ⛔ The reader refuses a pattern that does not compile, so reaching this
        # means the guard is running against a configuration nothing validated.
        # Not claiming is the open direction, which is the one the surface states
        # for a call.
        return False


def probe_count(entry: Block, root: str | Path, run: ShellRun | None = None,
                most: float | None = None) -> tuple[int, str | None]:
    """How many of this resource are held right now, or why that is unestablished.

    `probe: null` is a stated absence and not a count of zero: it returns `0`
    with no complaint, because the leases are then the whole of the count.
    `most` shortens the probe's own limit for a caller with less time than that.
    """
    counted, _holders, unestablished = probe_reading(entry, root, run=run, most=most)
    return counted, unestablished


def probe_reading(entry: Block, root: str | Path, run: ShellRun | None = None,
                  most: float | None = None) -> tuple[int, list[str] | None, str | None]:
    """The probe's count, the holders it names, and why the count is unestablished.

    The holders are `None` where the probe prints a count (`probe_prints: count`,
    the unwritten default), which names nobody, and one entry per non-blank line
    where it prints `holders`, the count being how many there are.
    """
    command = entry.get("probe")
    if command is None:
        return 0, None, None
    if most is not None and most <= 0:
        return 0, None, "the time for asking had run out, so how many are held is unestablished"
    runner: ShellRun = run if run is not None else _run_in_shell
    try:
        limit = _whole(entry.get("probe_timeout"), PROBE_TIMEOUT)
        code, out = runner(str(command), root, limit if most is None else min(limit, most))
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return 0, None, f"{type(error).__name__} while asking how many are held"
    if code != 0:
        return 0, None, "the probe exited non-zero, so how many are held is unestablished"
    if entry.get("probe_prints") == "holders":
        named = [line.strip() for line in out.splitlines() if line.strip()]
        return len(named), named, None
    first = out.strip().splitlines()[0].strip() if out.strip() else ""
    if not re.fullmatch(r"\d+", first):
        return 0, None, (f"the probe printed {first[:40]!r} rather than a count, so how many "
                         "are held is unestablished")
    return int(first), None, None


def standing_holders(entry: Block, holders: list[str] | None) -> list[str]:
    """The holders the project marks as never freeing by themselves (`standing`)."""
    patterns = [str(one) for one in as_list(entry.get("standing")) if str(one)]
    marked: list[str] = []
    for holder in holders or []:
        for pattern in patterns:
            try:
                if re.search(pattern, holder):
                    marked.append(holder)
                    break
            except re.error:
                # ⛔ The reader refuses a pattern that does not compile; one reaching
                # here marks nothing, which leaves the wait waiting as before.
                continue
    return marked


class RoomAnswer(NamedTuple):
    """What a project's `room` command said."""

    room: bool | None  # None where whether there is room is not established
    words: str         # what it printed under its first line, on one line
    why: str           # why it is not established
    cut: bool          # it was stopped by the asker's own time and not by its limit


def room_reading(entry: Block, root: str | Path, key: str, command: str,
                 run: ShellRun | None = None, most: float | None = None) -> RoomAnswer:
    """Whether the project's own command says there is room for one more holder.

    ⛔ Three answers and never two: only an exact first line on a zero exit is an
    answer, and everything else is not established, with why. `most` shortens the
    command's own limit for a caller with less time than that, and at zero or below
    nothing is started.
    """
    limit = _whole(entry.get("room_timeout"), ROOM_TIMEOUT)
    allowed = limit if most is None else min(limit, most)
    short = allowed < limit
    if allowed <= 0:
        return RoomAnswer(None, "", "the time for asking had run out", True)
    runner: ShellRun = run if run is not None else _run_in_a_group
    told = {"MJOLNIR_PLACE_KEY": key, "MJOLNIR_PLACE_COMMAND": command[:SHOWN]}
    try:
        code, out = runner(str(entry.get("room")), root, allowed, told)
    except subprocess.TimeoutExpired:
        return RoomAnswer(None, "", f"its command was still running after {allowed:.3g}s", short)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return RoomAnswer(None, "", f"{type(error).__name__} while running its command", False)
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    first = lines[0] if lines else ""
    if code != 0 or first not in (HAS_ROOM, NO_ROOM):
        return RoomAnswer(None, "", f"its command exited {code} printing {first[:40]!r}", False)
    return RoomAnswer(first == HAS_ROOM, " ".join(lines[1:])[:SHOWN], "", False)


def _run_in_a_group(command: str, root: str | Path, timeout: float,
                    told: dict[str, str] | None = None) -> tuple[int, str]:
    """`_run_in_shell` for a command that may hang: at its limit all it started is ended.

    ⛔ Its output goes to a file and not a pipe. Ending a shell leaves what it started
    running, and a pipe one of those still holds is read until it closes, so the limit
    would hold the shell and not the call.
    """
    with tempfile.TemporaryFile() as printed:
        proc = subprocess.Popen(
            command, shell=True, cwd=str(root), stdin=subprocess.DEVNULL, stdout=printed,
            stderr=subprocess.DEVNULL, start_new_session=True,
            env={**os.environ, **told} if told else None,
        )
        try:
            code = proc.wait(timeout=timeout)
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                # A group whose members are all gone answers with either, by platform.
                pass
            proc.wait()
            raise
        printed.seek(0)
        return code, printed.read().decode("utf-8", errors="replace")


def _run_in_shell(command: str, root: str | Path, timeout: float,
                  told: dict[str, str] | None = None) -> tuple[int, str]:

    """Run a command the project stated, whole, from the skills root.

    ⚠️ Through a shell because the command is stated whole and the procedure
    supplies no part of it: a project's probe may be a pipeline, and splitting it
    here would be this file deciding what shape somebody else's command has.
    """
    proc = subprocess.run(
        command, shell=True, cwd=str(root), capture_output=True, text=True, timeout=timeout,
        env={**os.environ, **told} if told else None,
    )
    return proc.returncode, proc.stdout


# --- holding a place -------------------------------------------------------


def _call_key(session: str, command: str) -> str:
    """One command of one session: what names a merge prompt's note.

    ⚠️ Two identical commands in flight in one session share it.
    """
    return hashlib.sha256(f"{session}\0{command}".encode("utf-8")).hexdigest()[:16]


def _place_key(entry: Block, session: str, cwd: str, call: str) -> str:
    if entry.get("subject") == "tree":
        return _tree_key(cwd)
    return _call_key(session, call or os.urandom(16).hex())


def _tree_key(cwd: str) -> str:
    """What holds a place under `subject: tree`.

    The working directory the call was made from, resolved. ⚠️ Not the git
    worktree root, which would cost a subprocess on a path this arm reaches for
    every claiming call -- and two sessions in one tree share a directory as
    surely as they share a tree.
    """
    try:
        return str(Path(cwd or ".").resolve())
    except OSError:
        return str(cwd or ".")


def occupancy(entry: Block, leases: Held, counted: int | None,
              now: float) -> tuple[int, set[str], set[str]]:
    """What is compared against `cap`: the resource's own count plus the young leases.

    Returns (the sum, every key holding a lease, the keys the sum added). ⛔ The
    second is not the third: a holder the probe already counts still holds its
    place, so a second call under its key is answered from its lease.

    `counted` is `None` where the count could not be established, and then no
    lease is left out: nothing reported the holder a lease would be left out for.

    ⛔ A sum and never a maximum of the two: a build
    started outside the loop holds the resource with no lease, while one just
    launched holds a lease the resource does not report yet, and reading the two
    as a maximum lets a third through a cap of two.

    ⛔ Distinct keys rather than lease files, which is what `subject` decides: two
    sessions in one tree share one place, and two calls each hold their own.

    ⛔ A shared lease is left out by the `grace` it carries and never by this entry's,
    and one of another project only where both probes count the whole machine: a probe
    that sees one project has not seen the other's holder, whatever its age.
    """
    asked = entry.get("probe") is not None and counted is not None
    keys: set[str] = set()
    added: set[str] = set()
    for _path, lease in leases:
        if lease.get("resource") != _resource(entry):
            continue
        key = _lease_key(lease)
        keys.add(key)
        grace = entry.get("grace")
        if _sharing(entry):
            told = as_block(lease.get("stated"))
            seen = lease.get("project_id") == _whose(entry) or (
                told.get("probe_reaches") == entry.get("probe_reaches") == "machine")
            grace = told.get("grace") if seen else None
        age = now - _number(lease.get("taken"))
        # ⛔ A place a wait handed over always counts: nothing is running under it
        # yet, so no count the resource reports can have seen it.
        if lease.get("handed") or not asked or grace is None or age <= _whole(grace, 0):
            added.add(key)
    return (counted or 0) + len(added), keys, added


def take(entry: Block, store: Path, key: str, session: str, command: str,
         background: bool, counted: int, now: float, call: str = "",
         agent: str = "") -> tuple[Path | None, bool, int, int]:
    """Take a place, or report that there is none.

    Returns (the lease this call wrote or None, taken, occupancy as it stood, cap)
    — the path because a caller taking places on several resources has to be able
    to give back the ones it took when a later one refuses.

    ⛔ The place is written **before** the count is read back, which is the same
    test-and-set the claim on a work item takes and for the same reason: counting
    and then writing lets two sessions each read the last place as free. A lease
    that puts the resource over its cap is removed again, so the bias is towards
    refusing rather than towards two holders.

    ⛔ Where the resource keeps a line (`wait_holds_for`), a place a wait handed
    this session is the one this call takes, and everyone in line ahead of this
    session counts against the cap: a call that never waited does not take the
    place somebody is waiting for.

    `call` is the harness's id for the call, which the lease keeps so that the end of
    another call is not read as the end of this one.
    """
    cap = _cap(entry, store, now)
    held = live_leases(store, now)
    queued = _lined(entry)
    handed = _handed_to(entry, held, session) if queued else None
    standing, keys, _added = occupancy(entry, held, counted, now)
    if handed is None and _held_key(_whose(entry), key) in keys:
        # The place is already this key's -- the `tree` case, where a second call
        # from the same tree takes no second place. ⛔ No path comes back, because
        # this call did not write the lease and must not give back a place a
        # sibling session is holding.
        if queued and entry.get("room") is not None:
            # ⛔ Out of line too: under `room` anyone in line keeps every later call off,
            # and this session has its place.
            _ticket_path(entry, store, session).unlink(missing_ok=True)
        return None, True, standing, cap

    store.mkdir(parents=True, exist_ok=True)
    ticket = next((one for path, one in _tickets(entry, store, now)
                   if path == _ticket_path(entry, store, session)), None) if queued else None
    arrived = (handed[1] if handed is not None else ticket or {}).get("arrived")
    try:
        path = _write_lease(entry, store, key, session, command, background, now, call, agent,
                            None if handed is None else handed[1], arrived)
    except OSError:
        # ⛔ A store that cannot be written is a guard holding nothing, which is
        # the open direction for a call: the answer says so rather than refusing.
        return None, True, standing, cap
    if handed is not None:
        if _removed(handed[0]):
            _ticket_path(entry, store, session).unlink(missing_ok=True)
            standing, _keys, _added = occupancy(entry, live_leases(store, now), counted, now)
            return path, True, standing, cap
        if _holds_a_place(entry, store, key, now, but=path):
            path.unlink(missing_ok=True)
            return None, True, standing, cap

    # ⛔ The cap is read again after the lease is written: a project that stated a
    # smaller one meanwhile did so before writing its own lease.
    cap = _cap(entry, store, now)
    standing, _keys, _added = occupancy(entry, live_leases(store, now), counted, now)
    ahead = _ahead(_tickets(entry, store, now), session, _whose(entry)) if queued else 0
    if standing + ahead > cap:
        path.unlink(missing_ok=True)
        return None, False, standing - 1, cap
    if queued:
        _ticket_path(entry, store, session).unlink(missing_ok=True)
    return path, True, standing, cap


def _write_lease(entry: Block, store: Path, key: str, session: str, command: str,
                 background: bool, now: float, call: str, agent: str,
                 handed: Block | None = None, arrived: Value = None) -> Path:
    lease = _with_terms(entry, {
        "resource": _resource(entry),
        "subject": entry.get("subject"),
        "key": key,
        "session": session,
        "command": command[:SHOWN],
        "said": _call_key(session, command),
        "background": bool(background),
        "taken": now,
        "ttl": _whole(entry.get("ttl"), 1),
        **({"call": call} if call else {}),
        **({"agent": agent} if agent else {}),
        **({"handed_at": handed.get("taken")} if handed is not None else {}),
        **({"arrived": arrived} if arrived is not None else {}),
    })
    path = store / f"{hashlib.sha256(json.dumps(lease, sort_keys=True).encode()).hexdigest()[:24]}.json"
    _publish(path, lease)
    return path


def _handed_to(entry: Block, held: Held, session: str | None) -> tuple[Path, Block] | None:
    return next(((path, lease) for path, lease in held
                 if lease.get("handed") and lease.get("resource") == _resource(entry)
                 and _of_session(entry, lease, session)), None)


def _removed(path: Path) -> bool:
    try:
        path.unlink()
    except OSError:
        return False
    return True


def _undo_take(entry: Block, store: Path, path: Path, session: str, moment: float) -> None:
    arrived = (_read_lease(path) or {}).get("arrived")
    _give_back(entry, store, path, session,
               _number(arrived) if arrived is not None and entry.get("wait_holds_for") is not None
               else None, moment)


def _give_back_unrun(entry: Block, store: Path, session: str, transcript: str,
                     now: float) -> None:
    held = {as_text(lease.get("call")): (path, lease)
            for path, lease in live_leases(store, now)
            if lease.get("resource") == _resource(entry) and lease.get("call")
            and _of_session(entry, lease, session)}
    if not held or not transcript:
        return
    try:
        with open(transcript, encoding="utf-8", errors="replace") as lines:
            told = [line for line in lines
                    if '"tool_result"' in line and any(one in line for one in held)]
    except OSError:
        return
    for line in told:
        try:
            loaded: object = json.loads(line)
            read = as_block(as_value(loaded))
        except ValueError:
            continue
        for part in as_blocks(as_block(read.get("message")).get("content")):
            answered = held.get(as_text(part.get("tool_use_id")))
            if answered is None or part.get("type") != "tool_result":
                continue
            if part.get("is_error") is True or not answered[1].get("background"):
                answered[0].unlink(missing_ok=True)


# --- room for one more ------------------------------------------------------
#
# A holder just admitted uses nothing yet, so the next answer of the project's
# `room` command still counts what that holder is about to use as free. What keeps
# a second call off it is a reservation: a file of its own beside the leases,
# because a lease ends with its call and what the call started may still be growing.


def _reserve_room(entry: Block, store: Path, key: str, session: str, command: str,
                  moment: float) -> Path | None:
    """Keep the room a call was admitted on for `room_grace` seconds, or None."""
    kept = _signed(entry, {
        "resource": _resource(entry), "key": key, "session": session,
        "command": command[:SHOWN], "admitted": moment,
        "until": moment + _whole(entry.get("room_grace"), 1),
    })
    try:
        store.mkdir(parents=True, exist_ok=True)
        # Written beside and moved in, so no reader finds half of one.
        handle, beside = tempfile.mkstemp(suffix=".part", dir=store)
        with os.fdopen(handle, "w", encoding="utf-8") as writing:
            json.dump(kept, writing)
        path = Path(beside).with_suffix(".room")
        os.replace(beside, path)
    except OSError:
        return None
    return path


def _reservations(store: Path, resource: Value, asked: float) -> Held:
    """Every reservation on one resource that a reading begun at `asked` cannot see past."""
    try:
        files = sorted(path for path in store.iterdir() if path.suffix == ".room")
    except OSError:
        return []
    found: Held = []
    for path in files:
        kept = _read_lease(path)
        until = _number(kept.get("until")) if kept is not None else 0.0
        if until < asked:
            # ⛔ Left for a slower reader that began before it ended, and removed once no
            # guard can still be answering on a reading that old.
            if until < asked - GUARD_ASKS_BY:
                path.unlink(missing_ok=True)
            continue
        if kept is not None and kept.get("resource") == resource:
            found.append((path, kept))
    return found


def _promised(entry: Block, store: Path, asked: float) -> Held:
    """The reservations, and beside them the holders nobody asked about room for.

    ⛔ A configuration that states no `room` reserves nothing, be it another project's on a
    shared resource or another tree's of this one. Its lease stands in for the reservation,
    for this entry's own `room_grace`: the use it is about to make is as unseen.
    """
    kept = _reservations(store, _resource(entry), asked)
    grace = _whole(entry.get("room_grace"), 1)
    for path, lease in live_leases(store, asked):
        taken = _number(lease.get("taken"))
        if (lease.get("resource") == _resource(entry) and not lease.get("handed")
                and not lease.get("room") and taken + grace >= asked):
            kept.append((path, {**lease, "admitted": taken, "until": taken + grace}))
    return kept


def _room_owed(entry: Block, store: Path, key: str, session: str | None,
               asked: float, mine: Path | None = None) -> list[Block]:
    """What the room a reading begun at `asked` reports is already promised to.

    ⛔ Compared with when the reading **began**: one that began before an earlier
    holder's use could show is stale however late it ended. A place a wait handed
    another session is a promise too, nothing running under it yet.

    A tree is one holder however many calls it makes, so its own promise is left out. A
    call is a holder of its own: the same command run again is a second one, and only
    `mine`, the promise this call just wrote, is left out.
    """
    own = _held_key(_whose(entry), key)
    of_a_tree = entry.get("subject") == "tree"
    kept = [one for path, one in _promised(entry, store, asked)
            if path != mine and not (of_a_tree and _lease_key(one) == own)]
    handed = [
        lease for _path, lease in live_leases(store, asked)
        if lease.get("handed") and lease.get("resource") == _resource(entry)
        and not _of_session(entry, lease, session) and _lease_key(lease) != own
    ]
    return kept + handed


def _of_session(entry: Block, record: Block, session: str | None) -> bool:
    """Whether a lease is this session's, taken for the project this entry is read for."""
    return (record.get("session") == session
            and (record.get("project_id") or "") == _whose(entry))


def _owed_words(entry: Block, owed: list[Block], at: float) -> str:
    """The promise that keeps a call off the room, as a refusal names it."""
    def until(one: Block) -> float:
        return _number(one.get("until"))

    last = max(owed, key=until)
    of = f" of {_named_apart(entry, last)}" if _sharing(entry) else ""
    if last.get("handed"):
        return (f"its room is kept for session {last.get('session')}{of}, which a wait handed "
                "a place")
    return (f"its room is kept for a holder{of} admitted "
            f"{max(0, round(at - _number(last.get('admitted'))))}s ago, for another "
            f"{max(0, round(_number(last.get('until')) - at))}s, until the answer can show what "
            "that one uses")


class RoomRead(NamedTuple):
    """Whether one more holder may be admitted on the room there is."""

    lacks: str    # why not, or empty
    unsaid: str   # why whether there is room is not established, or empty
    cut: bool     # `RoomAnswer.cut`
    began: float  # when the reading began, which a reservation is compared with


def room_for_one(entry: Block, store: Path, root: str | Path, key: str, session: str | None,
                 command: str, ahead: int, *, run: ShellRun | None, most: float | None,
                 clock: Callable[[], float]) -> RoomRead:
    """The line, then the reservations, then the project's command, the first refusal ending it.

    The command is not run where neither of its answers could admit the call.
    """
    began = clock()
    if ahead:
        return RoomRead(f"{ahead} in line ahead of it are asked about first", "", False, began)
    owed = _room_owed(entry, store, key, session, began)
    if owed:
        return RoomRead(_owed_words(entry, owed, began), "", False, began)
    answer = room_reading(entry, root, key, command, run=run, most=most)
    if answer.room is False:
        said = f": {answer.words}" if answer.words else ""
        return RoomRead(f"the project's own command says `{NO_ROOM}`{said}", "", False, began)
    return RoomRead("", answer.why, answer.cut, began)


def _give_back(entry: Block, store: Path, path: Path | None, session: str,
               arrived: float | None, moment: float) -> None:
    """Give back a place this call will not use, its session back in line where it stood."""
    if arrived is not None:
        # ⛔ The ticket first, so there is no moment at which the session holds neither.
        _rewrite(_ticket_path(entry, store, session), _signed(entry, {
            "resource": _resource(entry), "session": session, "arrived": arrived,
            "until": moment + _whole(entry.get("wait_holds_for"), 1),
        }))
    if path is not None:
        path.unlink(missing_ok=True)


def _holds_a_place(entry: Block, store: Path, key: str, now: float,
                   but: Path | None = None) -> bool:
    """Whether a call under this key, other than `but`'s, is in its place, not merely owed one."""
    return any(
        lease.get("resource") == _resource(entry)
        and _lease_key(lease) == _held_key(_whose(entry), key)
        and not lease.get("handed") and path != but
        for path, lease in live_leases(store, now)
    )


class RoomTake(NamedTuple):
    """What a call asking for a place on a resource stating `room` came away with."""

    undo: list[Callable[[], object]]  # what a later resource's refusal of the call runs
    taken: bool
    standing: int
    lacks: str        # why there is no room; empty where the cap refused
    notes: list[str]
    placed: bool      # whether the call holds a place, which an unread count leaves in doubt


def take_with_room(entry: Block, store: Path, root: str | Path, key: str, session: str,
                   command: str, background: bool, counted: int | None, *,
                   run: ShellRun | None, left: Callable[[], float],
                   clock: Callable[[], float], call: str = "",
                   agent: str = "") -> RoomTake:
    """`take`, for a resource that says whether there is room for one more holder.

    The cap decides first, the room second. ⛔ Asked before the place is written, since
    a call arriving meanwhile would read a cap filled by a call that may be refused; the
    reservation is then written **before** the others are read, as `take` writes a lease,
    so of two calls asking at one moment at least one sees the other.

    `counted` is `None` where how many are held is not established. The room is still
    asked about, and no place is taken but one a wait already held.
    """
    name = entry.get("name")
    at = clock()
    leases = live_leases(store, at)
    waited: Path | None = None  # the place a wait handed this session
    handed: tuple[Path, Block] | None = None  # the same, or one handed to this key's tree
    arrived: float | None = None
    ahead = 0
    if _lined(entry):
        line = _tickets(entry, store, at)
        ahead = _ahead(line, session, _whose(entry))
        if ahead < len(line):
            arrived = _number(line[ahead][1].get("arrived"))
        for path, lease in leases:
            if not lease.get("handed") or lease.get("resource") != _resource(entry):
                continue
            if _of_session(entry, lease, session):
                waited, handed = path, (path, dict(lease))
                arrived = _number(lease.get("arrived")) or at
                break
            if _lease_key(lease) == _held_key(_whose(entry), key):
                handed = (path, dict(lease))
    standing, _keys, _added = occupancy(entry, leases, counted, at)
    if counted is not None and handed is None and standing >= _cap(entry, store, at):
        return RoomTake([], False, standing, "", [], False)

    def spent() -> bool:
        """Whether another call of this session took the place a wait held for it.

        One that is gone ran out, and costs its session no turn.
        """
        return waited is not None and handed is not None and any(
            lease.get("resource") == _resource(entry) and _of_session(entry, lease, session)
            and lease.get("handed_at") == handed[1].get("taken")
            for _path, lease in live_leases(store, clock()))

    def refused(lacks: str, place: Path | None, written: Path | None = None) -> RoomTake:
        # ⛔ Only a place this call wrote is left out. The one a wait held is this call's to
        # give back while it is still handed, and another call of the tree may have taken it.
        if _holds_a_place(entry, store, key, clock(), but=written):
            # Another call of this tree took its place while this one was asked about, and
            # what the answer now counts is that call's use.
            return RoomTake([], True, standing, "", [], True)
        # ⛔ A place another call took is that call's, and the session's turn went with it.
        back = place is not None and (written is not None or not spent())
        if back:
            _give_back(entry, store, place, session, arrived, clock())
        now_held, _all, _sum = occupancy(entry, live_leases(store, clock()), counted, clock())
        if back and waited is not None:
            lacks += "; the place a wait held for this session is given back, and the session " \
                     "is in line again where it stood"
        return RoomTake([], False, now_held, lacks, [], False)

    read = room_for_one(entry, store, root, key, session, command,
                        0 if handed is not None else ahead, run=run, most=left(), clock=clock)
    if read.lacks:
        return refused(read.lacks, waited)
    place = waited
    if counted is not None:
        place, taken, standing, _capped = take(entry, store, key, session, command, background,
                                            counted, clock(), call, agent)
        if not taken:
            if waited is not None and not spent():
                # The place a wait held ran out while the room was asked about.
                _give_back(entry, store, waited, session, arrived, clock())
            return RoomTake([], False, standing, "", [], False)
    kept = _reserve_room(entry, store, key, session, command, clock())
    owed = _room_owed(entry, store, key, session, read.began, mine=kept)
    if owed:
        if kept is not None:
            kept.unlink(missing_ok=True)
        return refused(_owed_words(entry, owed, clock()), place, None if counted is None else place)
    undo: list[Callable[[], object]] = []
    if handed is not None and (place is None or counted is None):
        # A place handed to this tree's other session, or one whose count is unread, is one
        # `take` leaves as it was handed. ⛔ It is this call's from here: left as handed, the
        # tree's next call would be asked about, and refused for its own use.
        path, before = handed
        with contextlib.suppress(OSError):
            own = _write_lease(entry, store, key, session, command, background, clock(), call,
                               agent, before, before.get("arrived"))
            if _removed(path):
                undo.extend([lambda: _rewrite(path, before),
                             lambda: own.unlink(missing_ok=True)])
            else:
                own.unlink(missing_ok=True)
    elif place is not None:
        written = place
        undo.append(lambda: _give_back(entry, store, written, session, arrived, clock()))
    if counted is None:
        # `take` leaves the line where it admits, and it was not called.
        _ticket_path(entry, store, session).unlink(missing_ok=True)
    if waited is None and (counted is None or handed is not None):
        undo.append(lambda: _give_back(entry, store, None, session, arrived, clock()))
    notes: list[str] = []
    if read.unsaid:
        notes.append(f"{name}: whether there is room was not established ({read.unsaid})"
                     + (", so the place was taken on the cap alone" if counted is not None else ""))
    if kept is None:
        notes.append(f"{name}: the room this call was admitted on could not be reserved, so "
                     "another call may be admitted on it too")
    else:
        reserved = kept
        undo.append(lambda: reserved.unlink(missing_ok=True))
    return RoomTake(undo, True, standing, "", notes,
                    counted is not None or _holds_a_place(entry, store, key, clock()))


def _of_call(held: Held, session: str, command: str, call: str,
             project: Callable[[], str]) -> Held:
    mine = [(path, lease) for path, lease in held
            if lease.get("session") == session and not lease.get("handed")]
    exact = [one for one in mine if call and one[1].get("call") == call]
    if exact:
        return exact
    oldest: dict[Value, tuple[Path, Block]] = {}
    for path, lease in sorted(mine, key=_oldest_first):
        if ((call and lease.get("call")) or lease.get("said") != _call_key(session, command)
                or (lease.get("project_id") and lease.get("project_id") != project())):
            continue
        oldest.setdefault(as_text(lease.get("resource")), (path, lease))
    return list(oldest.values())


def release(store: Path, session: str, scope: str, command: str, now: float, call: str = "",
            project: Callable[[], str] = str, agent: str = "") -> list[Block]:
    """Give back what this session holds, and report what was given back.

    ⛔ A backgrounded call's place is skipped deliberately, by the surface's own
    table: the call itself finishes at launch, so a sweep that released it would
    hand the place back while the work ran. `end_background` is what frees one.
    """
    held = [(path, lease) for path, lease in live_leases(store, now)
            if lease.get("session") == session and not lease.get("background")]
    if scope == "call":
        held = _of_call(held, session, command, call, project)
    elif scope in ("turn", "agent"):
        whose = agent if scope == "agent" else ""
        held = [(path, lease) for path, lease in held
                if as_text(lease.get("agent")) == whose and (whose or scope == "turn")]
    for path, _lease in held:
        path.unlink(missing_ok=True)
    return [lease for _path, lease in held]


def release_shared(session: str, scope: str, command: str, call: str,
                   project: Callable[[], str], now: float, agent: str = "") -> list[Block]:
    """`release`, over every shared store of this user.

    ⛔ Keyed on the session and never on where it stands: a session takes a place in one
    project and may end in another, or in one whose configuration has since changed.

    ⛔ One finished call gives back the place taken under its own id, wherever it ended:
    the directory an exit names follows a `cd` the call made, and the same command may
    still be running in another project. Where either side carries no id, `project`
    answers which project the exit stands in, and only that project's place goes back.
    """
    here = functools.lru_cache(maxsize=1)(project)
    return [lease for store in shared_stores()
            for lease in release(store, session, scope, command, now, call, here, agent)]


def release_tree_places(store: Path | None, tree: str | Path, now: float) -> list[Block]:
    """`release_tree` over this repository's store, where one is named, and every shared one."""
    return [lease for one in ([] if store is None else [store]) + shared_stores()
            for lease in release_tree(one, tree, now)]


def tree_giver(skills_root: str | Path) -> Callable[[str], str]:
    """What a removal calls with the tree it removed: its places given back, in words."""
    def give(tree: str) -> str:
        given = release_tree_places(store_for(skills_root), tree, time.time())
        return (f"{len(given)} place(s) given back on "
                + ", ".join(sorted({str(lease.get("resource")) for lease in given}))
                if given else "")

    return give


def release_tree(store: Path, tree: str | Path, now: float) -> list[Block]:
    """Give back every `subject: tree` place held by `tree` or a directory below it.

    The rule is schema § 10 → *The resource a merged change's tree holds*. ⛔ Whichever session
    took the place and whether or not its call was backgrounded: the caller has already read the
    tree's resource back as stopped, which is what a backgrounded place waits on. A `subject: call`
    place carries a digest and no tree, so it is never matched here.
    """
    try:
        held = os.path.realpath(str(tree))
    except OSError:
        return []
    given: list[Block] = []
    for path, lease in live_leases(store, now):
        if lease.get("subject") != "tree":
            continue
        stated = str(lease.get("key") or "")
        # ⚠️ Absolute or nothing: a relative key would resolve against wherever this process
        # stands, which may be the very tree being released.
        if not os.path.isabs(stated):
            continue
        key = os.path.realpath(stated)
        if key != held and not key.startswith(held.rstrip(os.sep) + os.sep):
            continue
        path.unlink(missing_ok=True)
        given.append(lease)
    return given


# --- reading the record ----------------------------------------------------


def _cell(text: str) -> str:
    # ⛔ One line: a newline inside a cell cuts the row in two, and a refusal that
    # does not parse would leave the approval before it standing.
    return " ".join(text.split()).replace(PIPE, PIPE_ESCAPED)


def record_body(question: str, given: str, by: str, at: str, head: str = "",
                verdict: str = "") -> str:
    """The comment a recorded answer is, in the form the surface states."""
    return record_rows([(question, verdict)], given, by, at, head)


def record_rows(answered: Sequence[tuple[str, str]], given: str, by: str, at: str,
                head: str = "", note: str = "") -> str:
    rows = [[question, verdict, _cell(given), _cell(by), _cell(at), head]
            for question, verdict in answered]
    return "\n".join([
        RECORD_MARKER,
        "",
        *([_cell(note), ""] if note else []),
        "| " + " | ".join(RECORD_COLUMNS) + " |",
        "|" + "---|" * len(RECORD_COLUMNS),
        *("| " + " | ".join(cells) + " |" for cells in rows),
        "",
        f"Read by a guard rather than by a reader ({RECORD_CITATION}).",
    ])


def answers_in(text: str) -> list[dict[str, str]]:
    """Every recorded answer in one comment body.

    ⛔ The marker is required. A table of a few columns is an ordinary shape in a
    change's conversation, and reading one as a record would let a guard be
    satisfied by somebody's notes.
    """
    if RECORD_MARKER not in text:
        return []
    found: list[dict[str, str]] = []
    columns: list[str] = []
    for line in text.splitlines():
        if not line.strip().startswith(PIPE):
            continue
        split: list[str] = re.split(r"(?<!\\)\|", line.strip().strip(PIPE))
        cells = [cell.strip().replace(PIPE_ESCAPED, PIPE) for cell in split]
        named = [name for name in RECORD_COLUMNS
                 if name in cells or name not in OPTIONAL_COLUMNS]
        if cells == named:
            columns = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        if len(cells) != len(columns):
            # ⛔ Kept with nothing in it rather than skipped: a row that cannot be
            # read may be a refusal, and skipping it leaves the one before standing.
            cells = [cells[0], *[""] * (len(RECORD_COLUMNS) - 1)]
            found.append(dict(zip(RECORD_COLUMNS, cells)))
            continue
        found.append({**dict.fromkeys(OPTIONAL_COLUMNS, ""), **dict(zip(columns, cells))})
    return found


def recorded_answer(comments: list[str], question: str) -> dict[str, str] | None:
    """The last answer recorded for this question, or None.

    ⛔ The last and not the first: an answer recorded twice is a question asked
    again, and the standing answer is the one given most recently -- the same
    reading `§ An artifact states what is true now` gives every artifact. ⛔ And
    chosen before it is judged whole: an incomplete record dropped first would
    leave an earlier approval standing under a later answer.
    """
    recorded = [
        answer
        for text in comments
        for answer in answers_in(text)
        if answer["question"] == question
    ]
    if not recorded or not recorded[-1]["answer"] or not recorded[-1]["answered by"]:
        return None
    return recorded[-1]


def host_comments(slug: str, number: str,
                  run: HostRun | None = None) -> tuple[list[str], str | None]:
    """Every comment on a change, or why they could not be read.

    ⛔ Full pages of a hundred, the host's largest: its default is thirty, and every merge
    attempt reads the whole list again, so a change of 150 comments was five requests an attempt
    where it is two (issue 695).
    """
    runner = run if run is not None else _run_host
    what = "this change's comments"
    try:
        code, out = runner(
            ["api", "--paginate", f"repos/{slug}/issues/{number}/comments?per_page=100"],
            HOST_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return [], _timed_out(what, HOST_TIMEOUT)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return [], f"{type(error).__name__} while reading the change's own comments"
    if code != 0:
        return [], _throttled(out, what) or f"the host did not answer for {what}"
    bodies: list[str] = []
    # ⚠️ A paginated read prints one array per page, so the text is read as a
    # stream of values rather than as one document.
    decoder = json.JSONDecoder()
    index, text = 0, out.strip()
    while index < len(text):
        try:
            decoded: tuple[object, int] = decoder.raw_decode(text, index)
        except json.JSONDecodeError:
            return [], "the host's answer about this change's comments did not parse"
        parsed, index = decoded
        value = as_value(parsed)
        while index < len(text) and text[index] in " \t\r\n":
            index += 1
        for item in value if isinstance(value, list) else []:
            if isinstance(item, dict):
                body = item.get("body")
                if isinstance(body, str):
                    bodies.append(body)
    return bodies, None


def change_head(slug: str, number: str,
                run: HostRun | None = None) -> tuple[str, str, str | None]:
    """(the change's head commit, the ref it lands on, or why they are unknown)."""
    runner = run if run is not None else _run_host
    what = "this change's head commit"
    try:
        code, out = runner(["api", f"repos/{slug}/pulls/{number}"], HOST_TIMEOUT)
    except subprocess.TimeoutExpired:
        return "", "", _timed_out(what, HOST_TIMEOUT)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return "", "", f"{type(error).__name__} while reading {what}"
    refused = _throttled(out, what) if code != 0 else None
    if refused:
        return "", "", refused
    try:
        parsed: object = None
        if code == 0:
            parsed = json.loads(out)
        loaded = as_value(parsed)
        if loaded is None:
            return "", "", "the host did not say what this change's head commit is"
        head = str(_key(_key(loaded, "head"), "sha"))
        base = str(_key(_key(loaded, "base"), "ref"))
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return "", "", f"{type(error).__name__} while reading this change's head commit"
    if not COMMIT.match(head) or not base:
        return "", "", "the host's answer named no head commit"
    return head, base, None


def patch_lines(diff: str) -> list[str] | None:
    """What a diff changes, with where it sits taken out; None where it cannot say.

    ⛔ What is dropped is the hunk's line numbers and the blob names, the two
    things a rebase moves without changing a line. Every other character is kept,
    whitespace included, which is why this is not `git patch-id`.

    ⛔ A file the diff does not show is one nothing can be said about: a binary
    file's bytes are not in the text, so it answers None rather than *the same*.
    """
    kept = []
    in_hunk = False
    # ⚠️ Split on the newline alone: `splitlines` also cuts at a form feed or a
    # carriage return inside a line, and the remainder would read as a header.
    for line in diff.split("\n"):
        if line.startswith("diff --git "):
            in_hunk = False
        elif line.startswith("@@"):
            in_hunk = True
            kept.append("@@")
            continue
        if not in_hunk:
            if line.startswith(("Binary files ", "GIT binary patch")):
                return None
            if line.startswith("index "):
                continue
        kept.append(line)
    return kept


def same_content(slug: str, base: str, approved: str, head: str,
                 run: HostRun | None = None) -> tuple[bool | None, str]:
    """(whether both commits carry one change against the base, why not where not).

    ⛔ None where either diff went unread -- stopped at its bound, refused for a rate
    limit, or failed: an unread comparison is no answer that the two differ, and
    the caller refuses it as unestablished rather than asking a person again.
    """
    runner = run if run is not None else _run_host
    read: list[list[str]] = []
    for commit in (approved, head):
        what = f"what {commit} changes"
        try:
            code, out = runner(
                ["api", "-H", "Accept: application/vnd.github.diff",
                 f"repos/{slug}/compare/{quote(base, safe='')}...{commit}"],
                HOST_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            return None, _timed_out(what, HOST_TIMEOUT)
        except Exception as error:  # noqa: BLE001 -- any failure is a named absence
            return None, f"{type(error).__name__} while reading what {commit} changes"
        lines = patch_lines(out) if code == 0 else None
        if code != 0:
            return None, _throttled(out, what) or f"the host did not say {what}"
        if lines is None:
            return False, f"what {commit} changes includes a binary file the diff does not show"
        if not any(lines):
            return False, f"the host's answer about what {commit} changes was empty"
        read.append(lines)
    if read[0] != read[1]:
        return False, "the two commits do not carry the same change against the base"
    return True, ""


def _views(config: Reading) -> list[Config]:
    """§ 1's roots of a configuration, or none for a stand-in that carries no roots."""
    return list(config.views.values()) if isinstance(config, Config) else []


def _landing(config: Reading, slug: str, key: str, narrow: str) -> str:
    """One of § 2's landing keys for the repository a change is in.

    ⛔ Read from the root whose repository the change is in, and the narrow value
    where there is none: a repository the project states nothing about has not
    widened anything.
    """
    for view in [*_views(config), config]:
        try:
            if view.get("host.repo") == slug:
                return str(view.get(key) or narrow)
        except Exception:  # noqa: BLE001 -- a read that stops widens nothing
            continue
    return narrow


def approval_covers(config: Reading, slug: str) -> str:
    """What an approval covers in this repository, by § 2's key."""
    return _landing(config, slug, APPROVAL_COVERS, COVERS_COMMIT)


def unrecorded_merge(config: Reading, slug: str) -> str:
    """What a merge no approval covers gets in this repository, by § 2's key."""
    return _landing(config, slug, UNRECORDED_MERGE, UNRECORDED_DENY)


def _run_host(args: list[str], timeout: int) -> tuple[int, str]:
    """The host's client: its body where it answered, everything it printed where not.

    ⛔ An `api` call asks for the response's headers, which is where the host
    states how long a refusal for a rate limit lasts, and they are taken out of a
    body that answered. ⛔ A failed call hands back standard output and standard
    error both, since standard error is where the client prints the host's own
    line -- a refusal kept only on standard output cannot say what the host said.
    `subprocess.TimeoutExpired` is let out, for each reader to name the bound.
    """
    included = args[:1] == ["api"]
    sent = ["api", "--include", *args[1:]] if included else args
    # ⛔ Decoded here and not by `text=True`, which rewrites a carriage return: two
    # diffs that differ in their line endings alone would come back the same.
    proc = subprocess.run(["gh", *sent], capture_output=True, timeout=timeout)
    printed = proc.stdout.decode("utf-8", errors="replace")
    if proc.returncode != 0:
        return proc.returncode, throttle.refused_text(
            printed, proc.stderr.decode("utf-8", errors="replace"))
    return proc.returncode, throttle.body_of(printed) if included else printed


def _timed_out(what: str, bound: int, again: str = RERUN) -> str:
    """Why a read stopped at its bound is no answer, naming the bound and the re-run."""
    return (
        f"the host did not answer for {what} within {bound} s, the bound each of this guard's "
        f"host reads is held to, so the read was stopped there and nothing about it is "
        f"established. {again} once the host answers"
    )


def _throttled(printed: str, what: str, again: str = RERUN) -> str | None:
    """Why a failed read is a refusal for a rate limit, naming its wait; None where it is not.

    ⛔ Read off what the client printed, the answer's own headers where it printed
    them, and never waited out here: a hook does not sleep (ruling 56), so the
    wait is named in the refusal and the call is made again once it has passed.
    """
    found = throttle.reading(printed)
    return throttle.refusal(what, found, again) if found is not None else None


# --- which call is a merge -------------------------------------------------


def _words(command: str) -> list[str]:
    """The call's words, with its shell comments taken out and nothing else.

    ⛔ Not shlex's own comment handling: it reads a `#` inside a word as a comment too, so the
    `<owner>/<repo>#<number>` the finishing role's command names dropped every word after it, a
    merge chained behind that command included.
    """
    try:
        return shlex.split(_without_comments(command), comments=False)
    except ValueError:
        found: list[str] = re.findall(r"[^\s;&|()]+", command)
        return found


def _without_comments(command: str) -> str:
    """The call with each shell comment removed: a `#` opening an unquoted word, to the line's end."""
    out: list[str] = []
    quote: str | None = None
    previous, index = " ", 0
    while index < len(command):
        char = command[index]
        if char == "\\" and quote != "'" and index + 1 < len(command):
            out.append(command[index:index + 2])
            previous, index = "x", index + 2
            continue
        if quote is not None:
            quote = None if char == quote else quote
        elif char in "'\"":
            quote = char
        elif char == "#" and (previous.isspace() or previous in ";&|()"):
            end = command.find("\n", index)
            if end < 0:
                break
            previous, index = "\n", end
            continue
        out.append(char)
        previous, index = char, index + 1
    return "".join(out)


def _flag_value(words: list[str], *names: str) -> str | None:
    for index, word in enumerate(words):
        flag, _, inline = word.partition("=")
        if flag not in names:
            continue
        value = inline or (words[index + 1] if index + 1 < len(words) else "")
        if value and not value.startswith("-"):
            return value
    return None


def _positionals(words: list[str], value_flags: set[str]) -> list[str]:
    """The words that are arguments rather than flags or the values of flags."""
    out, expecting = [], False
    for word in words:
        if expecting:
            expecting = False
            continue
        if word.startswith("-"):
            flag, sign, _value = word.partition("=")
            if not sign and flag in value_flags:
                expecting = True
            continue
        out.append(word)
    return out


def merge_target(
    command: str, fallback_slug: str | None, *, toolkit: bool = True
) -> tuple[str | None, str | None, str | None] | None:
    """(repository, number, the change as the command named it), else None.

    ⛔ `toolkit` reads the finishing role's own merge command as the merge it
    makes, so every caller of this grammar holds that command as it holds the
    client's subcommand. The bare-merge arm reads with it off, which leaves only
    the merges made by hand.

    The number is `None` where the command names no change -- the client's own
    form for *the change on this branch* -- and then the third member is `None`
    too, which is what tells the caller it may resolve one.

    ⛔ **A change named in a form this cannot read comes back with the number
    `None` and the name as written**, and the caller refuses it rather than
    resolving the branch's. A command merging one change, checked against another
    change's record, is the one way this guard could pass an act nobody answered
    for.
    """
    words = _words(command)
    if not words:
        return None
    if toolkit:
        for landing in landings(command):
            landed_slug, landed_number = landing["slug"], landing["number"]
            if landed_slug and landed_number:
                return landed_slug, landed_number, f"{landed_slug}#{landed_number}"
            # ⛔ A call of the command this grammar could not read exactly is a change named
            # in a form nothing resolves, which the caller refuses rather than passes.
            if landing["named"] is not None:
                return None, None, landing["named"]
    # ⚠️ The words the client's own raw arm has already read, write or not: its
    # method rule is its own, so the address arm below does not read them again.
    read_by_client: set[str] = set()
    for index, word in enumerate(words):
        if os.path.basename(word) != "gh":
            continue
        after = words[index + 1:]
        slug = _flag_value(after, "--repo", "-R") or fallback_slug
        merging = _positionals(after, MERGE_VALUE_FLAGS)
        if len(merging) >= 2 and merging[0] == "pr" and merging[1] == "merge":
            named = merging[2] if len(merging) > 2 else None
            if named is None:
                return slug, None, None
            if named.isdigit():
                return slug, named, named
            found = PULL_URL.search(named)
            return slug, (found.group("number") if found else None), named
        raw = _positionals(after, API_VALUE_FLAGS)
        if raw and raw[0] == "api":
            method = _flag_value(after, *METHOD_FLAGS)
            writes = (
                method.upper() in WRITE_METHODS if method
                else any(w.partition("=")[0] in FIELD_FLAGS for w in after)
            )
            for candidate in raw[1:]:
                found = MERGE_API.match(candidate) or MERGE_URL.fullmatch(candidate)
                if found:
                    read_by_client.add(candidate)
                if found and writes:
                    return found.group("slug"), found.group("number"), candidate
    # ⛔ A read is read off the command naming the address and no other: a method
    # word standing in a later command of the same call says nothing about this one.
    for segment in position.segments(command) or [words]:
        for word in segment:
            if word in read_by_client:
                continue
            found = MERGE_URL.search(word)
            if found and not _states_a_read(segment):
                return found.group("slug"), found.group("number"), found.group(0)
    return None


def _states_a_read(words: list[str]) -> bool:
    """Whether a request in these words states a method that leaves the endpoint alone.

    ⛔ Only a stated read is read as one. The flag forms are the common clients'
    own, and a bare method word standing alone is the form a client taking the
    method positionally is given.
    """
    for index, word in enumerate(words):
        flag, sign, inline = word.partition("=")
        if word in REQUEST_READ_FLAGS or word.upper() in READ_METHODS:
            return True
        if flag in REQUEST_METHOD_FLAGS:
            value = inline if sign else (words[index + 1] if index + 1 < len(words) else "")
            if value.upper() in READ_METHODS:
                return True
        if word.startswith("-X") and word[2:].upper() in READ_METHODS:
            return True
    return False


def _run_git(directory: str, args: list[str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(["git", "-C", directory, *args], capture_output=True,
                              text=True, timeout=HOST_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return proc.returncode, proc.stdout.strip()


def _held_branches(directory: str, protected: Value, git: GitRun,
                   switched: str | None = None) -> tuple[str | None, set[str], bool]:
    """(the branch checked out, the remotes, whether that branch is held).

    ⛔ The integration branch is read off what each remote records as its
    default and never named here, which is § 10's derivation without its network
    fallback: a guard on every call does not ask a remote anything. ⛔ A branch
    the same call switched to before merging is the one merged into, and what is
    checked out now is not.
    """
    code, branch = (0, switched) if switched else git(
        directory, ["symbolic-ref", "--short", "-q", "HEAD"])
    if code != 0 or not branch:
        return None, set(), False
    code, listed = git(directory, ["remote"])
    remotes = set(listed.split()) if code == 0 else set()
    defaults: set[str] = set()
    for remote in remotes:
        code, name = git(directory, ["symbolic-ref", "--short", "-q",
                                     f"refs/remotes/{remote}/HEAD"])
        if code == 0 and name.startswith(remote + "/"):
            defaults.add(name[len(remote) + 1:])
    # ⚠️ A single name written without the list is that one name, never nothing:
    # read as nothing, a misspelt list would hold less than the project stated.
    globs = ([str(each) for each in protected] if isinstance(protected, list)
             else [protected] if isinstance(protected, str) and protected else [])
    held = branch in defaults or any(fnmatch.fnmatchcase(branch, glob) for glob in globs)
    return branch, remotes, held


def local_merge(command: str, cwd: str, protected: Value,
                git: GitRun | None = None, *, toolkit: bool = True) -> LocalMerge | None:
    """The first local merge this call makes into a held branch, else None."""
    return next(local_merges(command, cwd, protected, git=git, toolkit=toolkit), None)


def landings(command: str) -> Iterator[land.Landing]:
    """Every landing this call makes through the finishing role's merge command.

    ⛔ Read at every command position, by that command's own grammar and no
    second one: a call this would read differently from the command itself is a
    merge the guard holds to the wrong change, or one it does not see at all.
    """
    for segment in position.segments(command):
        for token, args in position.command_chain(segment):
            found = land.landing_of(token, args)
            if found is not None:
                yield found


def local_merges(command: str, cwd: str, protected: Value,
                 git: GitRun | None = None, *, toolkit: bool = True) -> Iterator[LocalMerge]:
    """Every local merge this call makes into a held branch, in the call's order.

    What comes back names the branch merged into, the directory, and the refs it
    merges that are **changes** -- a ref that is the held branch's own upstream
    brings it level with itself and is not one. ⛔ Merging into any other branch,
    the base into a work branch among them, is no merge this guard holds.
    """
    runner = git if git is not None else _run_git
    directory = cwd or "."
    switched: dict[str, str] = {}
    for segment in position.segments(command):
        for token, args in position.command_chain(segment):
            if token == "cd" and args and not args[0].startswith("-"):
                directory = os.path.join(directory, os.path.expanduser(args[0]))
                break
            # ⛔ The finishing role's local landing is the merge it makes, read
            # as that merge so it is held where the same `git merge` would be.
            landing = land.landing_of(token, args) if toolkit else None
            landed_ref = landing["local"] if landing is not None else None
            landed_root = landing["root"] if landing is not None else None
            if landing is not None and landed_ref and landed_root:
                form = (["--ff-only"] if landing["ff_only"]
                        else ["--squash"] if landing["squash"] else [])
                token, args = "git", ["-C", landed_root, "merge", *form, landed_ref]
            if os.path.basename(token) != "git":
                continue
            here, index = directory, 0
            while index < len(args) and args[index].startswith("-"):
                flag = args[index]
                if flag == "-C" and index + 1 < len(args):
                    here = os.path.join(here, os.path.expanduser(args[index + 1]))
                    index += 2
                    continue
                index += 2 if flag in GIT_VALUE_FLAGS else 1
            if index < len(args) and args[index] in BRANCH_SWITCHES and "--" not in args:
                rest = args[index + 1:]
                name = (_flag_value(rest, *NEW_BRANCH_FLAGS)
                        or next(iter(_positionals(rest, set(NEW_BRANCH_FLAGS))), None))
                if name:
                    switched[os.path.normpath(here)] = name
                break
            if index >= len(args) or args[index] not in LOCAL_MERGES:
                break
            verb, rest = args[index], args[index + 1:]
            if any(flag in LOCAL_MERGE_RESUMES for flag in rest):
                break
            branch, remotes, held = _held_branches(here, protected, runner,
                                                   switched.get(os.path.normpath(here)))
            if not held:
                break
            # ⚠️ A lone dash is the branch checked out before this one, which no
            # change is resolved from, so it stays a ref and is refused as one.
            named = _positionals(rest, LOCAL_VALUE_FLAGS) + (["-"] if "-" in rest else [])
            remote: str | None = None
            if verb == "pull":
                remote, named = (named[0], named[1:]) if named else (None, [])
            changes: list[tuple[str, str]] = []
            for ref in named:
                plain = ref.removeprefix("refs/heads/").removeprefix("refs/remotes/")
                head, _, tail = plain.partition("/")
                if tail and head in remotes:
                    plain = tail
                plain = plain.partition(":")[0] if verb == "pull" else plain
                if ref in OWN_UPSTREAM or plain == branch:
                    continue
                changes.append((ref if verb == "merge" else f"{remote}/{plain}", plain))
            yield {"into": branch, "dir": here, "changes": changes,
                   "linear": linear_flags(verb, rest)}
            break


def change_on_this_branch(slug: str,
                          run: HostRun | None = None) -> tuple[str | None, str | None]:
    """The number of the change the current branch has open, or why it is unknown."""
    runner = run if run is not None else _run_host
    what = "which change this branch has open"
    try:
        code, out = runner(["pr", "view", "--repo", slug, "--json", "number"], HOST_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, _timed_out(what, HOST_TIMEOUT)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return None, f"{type(error).__name__} while resolving {what}"
    if code != 0:
        return None, _throttled(out, what) or f"the host did not say {what}"
    try:
        parsed: object = json.loads(out or "{}")
    except json.JSONDecodeError:
        return None, "the host's answer about this branch's change did not parse"
    number = as_block(as_value(parsed)).get("number")
    if not isinstance(number, int):
        return None, "the host's answer named no change number"
    return str(number), None


# --- the guard -------------------------------------------------------------


def _deny(reason: str) -> Block:
    return {
        "hookSpecificOutput": {
            "hookEventName": GUARD_EVENT,
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def merge_guard(config: Reading, command: str, *, host: HostRun | None = None, cwd: str = ".",
                git: GitRun | None = None, mode: str = "",
                asked: dict[str, str] | None = None, transcript: str = "") -> Block:
    """Refuse a merge unless the merge ask's last record approves this commit.

    ⛔ Refused rather than waved through where the record could not be read at
    all, which is the surface's fail direction for an act that cannot be undone.
    ⛔ Every route to a merge comes here: the client's subcommand, the endpoint
    written to by any client, and a local merge into a held branch.
    ⚠️ Where the record was read and approves nothing this commit carries, a
    project stating `prompt` has the call put to the person instead, in a mode a
    person answers: `asked` is then filled with the change and the commit the
    question is about, which is what the record written afterwards states.
    """
    target = merge_target(command, _slug(config))
    if target is None:
        return local_merge_guard(config, command, cwd, host=host, git=git, mode=mode,
                                 asked=asked, transcript=transcript)
    slug, number, named = target
    if person_merges(config):
        return _person_refusal(
            f"{slug or 'this repository'}#{number}" if number
            else f"the change named {named!r}" if named else "the change on this branch")
    # ⚠️ The finishing role's command is read by its own grammar too: the words
    # above treat the `#` of its `<owner>/<repo>#<number>` as a comment, which
    # would drop an override written after it.
    overrides = ADMIN_FLAG in _words(command) or any(
        landing["admin"] for landing in landings(command))
    if overrides and str(config.get(ADMIN_OVERRIDE) or "") != OVERRIDE_ALLOWED:
        return _deny(
            f"This command merges with `{ADMIN_FLAG}`, which overrides the protections the host "
            f"holds the integration branch to, and this project does not state "
            f"`{ADMIN_OVERRIDE}: {OVERRIDE_ALLOWED}` ({RECORD_CITATION}). ⛔ Refused whatever "
            f"is recorded on the change. Merge without the override once what the host holds "
            f"it to is met, or state the key where the project allows it."
        )
    if number is None and named is not None:
        return _deny(
            f"This command merges a change named {named!r}, which is not a form this guard can "
            f"resolve to a number. ⛔ The branch's own change is not read instead: a merge "
            f"checked against another change's record is an act nobody answered for "
            f"({RECORD_CITATION}). Name the change by its number."
        )
    if not slug:
        return _deny(
            "This command merges a change and names no repository, and the configuration "
            f"states none either. A recorded answer is keyed by the repository and the "
            f"change's number ({RECORD_CITATION}), so there is nothing to resolve it against: "
            "name the repository on the command."
        )
    unread = None
    if number is None:
        number, unread = change_on_this_branch(slug, run=host)
    if number is None:
        return _deny(
            f"This command merges a change in {slug} and the change itself could not be "
            f"established: {unread}. ⛔ A merge is not undone, so an unestablished record is "
            f"refused rather than read as a pass ({RECORD_CITATION}). Name the change's own "
            "number on the command, or re-run once the host answers."
        )
    return held_to_record(config, slug, number, host=host, mode=mode, asked=asked,
                          transcript=transcript)


def local_merge_guard(config: Reading, command: str, cwd: str, *, host: HostRun | None = None,
                      git: GitRun | None = None, mode: str = "",
                      asked: dict[str, str] | None = None, transcript: str = "") -> Block:
    """Hold a local merge into a held branch to the record of the change it lands.

    ⛔ The change is the open one whose head branch is the ref merged, and the
    commit merged has to be that change's head on the host: a local ref ahead of
    or behind what was approved lands something nobody answered for.
    """
    merging = local_merge(command, cwd, config.get(PROTECTED), git=git)
    if merging is None or not merging["changes"]:
        return {}
    into = merging["into"]
    if person_merges(config):
        return _person_refusal(f"`{merging['changes'][0][0]}` into `{into}`")
    if len(merging["changes"]) > 1:
        return _deny(
            f"This command merges {len(merging['changes'])} refs into `{into}` at once, and "
            f"each would land a change held to its own record ({RECORD_CITATION}). Merge one "
            "change at a time."
        )
    ref, branch = merging["changes"][0]
    slug = _slug(config)
    if not slug:
        return _deny(
            f"This command merges `{ref}` into `{into}`, and the configuration states no "
            f"repository to resolve the change in ({RECORD_CITATION})."
        )
    runner = host if host is not None else _run_host
    listed: Value = None
    what = f"which change has `{branch}` as its head"
    unread: str | None = None
    try:
        code, out = runner(["pr", "list", "--repo", slug, "--head", branch, "--state", "open",
                            "--json", "number"], HOST_TIMEOUT)
        parsed: object = None
        if code == 0:
            parsed = json.loads(out or "[]")
        else:
            unread = _throttled(out, what)
        listed = as_value(parsed)
    except subprocess.TimeoutExpired:
        unread = _timed_out(what, HOST_TIMEOUT)
    except Exception:  # noqa: BLE001 -- any failure is a named absence
        listed = None
    numbers = [str(entry.get("number")) for entry in as_blocks(listed)]
    if listed is None or len(numbers) != 1:
        why = (unread or "the host did not say which change has it as its head"
               if listed is None
               else f"{len(numbers)} open changes have `{branch}` as their head")
        return _deny(
            f"This command merges `{ref}` into `{into}`, which is held, and the change it lands "
            f"could not be established: {why}. ⛔ A local merge into a held branch is held to "
            f"the record of the change it lands, as the host's merge is ({RECORD_CITATION}). "
            "Land the change through its own merge, or open one for this branch first."
        )
    code, local = (git if git is not None else _run_git)(
        merging["dir"], ["rev-parse", "--verify", "-q", f"{ref}^{{commit}}"])
    return held_to_record(config, slug, numbers[0], host=host, mode=mode, asked=asked,
                          landing=local if code == 0 and local else "no commit",
                          transcript=transcript)


def person_merges(config: Reading) -> bool:
    """Whether the project states that a person merges on the host, and no session does.

    ⛔ A setting that cannot be read is not this one: the guard then holds the merge to
    its record as it always has, which refuses rather than allows.
    """
    try:
        return str(config.get(MERGE_MODE_KEY) or "") == MERGE_MODE_PERSON
    except Exception:  # noqa: BLE001 -- an unread setting is the default's
        return False


# --- which way history moves (§ 2, held by § 7) ---------------------------

HISTORY_CITATION = "schema § 7 → Which way a branch's history moves, held at the call"
HISTORY_RULE = "schema § 2 → Which way history moves between an item branch and its base"
LANDING_METHOD = "host.landing.method"
MERGE_COMMIT_METHOD = "merge_commit"
LINEAR_METHODS = {"squash", "rebase"}
PUSH = "push"
FORCE_FLAGS = {"--force", "--force-with-lease", "--force-if-includes"}
PUSH_VALUE_FLAGS = {"--repo", "-o", "--push-option", "--receive-pack", "--exec"}
PUSH_DELETES = {"--delete", "-d", "--all", "--mirror"}
PUSH_REMOVES = {"--delete", "-d"}
TAGS_ONLY = "--tags"
WHOLE_PUSHES = {"--all": "--branches", "--branches": "--branches", "--mirror": "--all", TAGS_ONLY: "--tags"}
LINEAR_MERGE_FLAGS = {"--ff-only", "--squash"}
LINEAR_PULL_FLAGS = {"--ff-only", "--rebase", "-r"}
NOT_LINEAR_FLAGS = {"--no-ff", "--no-rebase", "--rebase=false"}
HOST_MERGE_FLAGS = {"--merge": "merge", "-m": "merge", "--squash": "squash", "-s": "squash",
                    "--rebase": "rebase", "-r": "rebase"}
MERGE_METHOD_FIELD = re.compile(
    r"merge_method\\?[\"']?\s*[=:]\s*\\?[\"']?(?P<method>[a-z_]+)")


class Push(TypedDict):
    """One `git push` in a call: where it runs, the remote, and each branch it updates."""

    dir: str
    remote: str
    forced: bool
    updates: list[tuple[str, str, bool]]


def linear_flags(verb: str, rest: Sequence[str]) -> bool:
    """Whether a local merge or pull states a form that makes no merge commit.

    ⛔ Read off the call alone: a git setting that would make a bare pull
    fast-forward only is not read, so the call states the flag or is refused.
    """
    if verb == "pull" and "--ff-only" in rest:
        return True
    if any(word in NOT_LINEAR_FLAGS for word in rest):
        return False
    stated = LINEAR_MERGE_FLAGS if verb == "merge" else LINEAR_PULL_FLAGS
    return any(word in stated or (verb == "pull" and word.startswith("--rebase="))
               for word in rest)


def _forced(word: str) -> bool:
    if word in FORCE_FLAGS or word.startswith("--force-with-lease="):
        return True
    return word.startswith("-") and not word.startswith("--") and "f" in word[1:]


def pushes(command: str, cwd: str, git: GitRun | None = None,
           every_reference: bool = False) -> list[Push]:
    """Every `git push` the call makes, with the branches each one updates.

    ⚠️ A push naming no refspec is read as its branch pushed to the same name,
    which is git's `simple` default; a deletion, `--all`, `--mirror` and
    `--tags` update no branch this reads and are not claimed covered. With
    `every_reference`, the last three are read too, as the `rev-list` flag
    naming what they send in the source's place.
    """
    runner = git if git is not None else _run_git
    found: list[Push] = []
    directory = cwd or "."
    for segment in position.segments(command):
        for token, args in position.command_chain(segment):
            if token == "cd" and args and not args[0].startswith("-"):
                directory = os.path.join(directory, os.path.expanduser(args[0]))
                break
            if os.path.basename(token) != "git":
                continue
            here, index = directory, 0
            while index < len(args) and args[index].startswith("-"):
                if args[index] == "-C" and index + 1 < len(args):
                    here = os.path.join(here, os.path.expanduser(args[index + 1]))
                    index += 2
                    continue
                index += 2 if args[index] in GIT_VALUE_FLAGS else 1
            if index >= len(args) or args[index] != PUSH:
                break
            rest = args[index + 1:]
            whole = [flag for word, flag in WHOLE_PUSHES.items() if word in rest]
            named = _positionals(rest, PUSH_VALUE_FLAGS)
            if every_reference and whole and not PUSH_REMOVES & set(rest):
                found.append({"dir": here, "remote": named[0] if named else REMOTE,
                              "forced": False, "updates": [(flag, "", False) for flag in whole]})
            if any(word in PUSH_DELETES for word in rest):
                break
            code, current = runner(here, ["symbolic-ref", "--short", "-q", "HEAD"])
            current = current if code == 0 else ""
            remote = named[0] if named else ""
            if not remote:
                code, configured = runner(here, ["config", "--get", f"branch.{current}.remote"])
                remote = configured if code == 0 and configured else REMOTE
            updates: list[tuple[str, str, bool]] = []
            # ⚠️ `--tags` naming no branch pushes tags alone; naming one, it
            # updates that branch beside them, and the branch is read.
            alone = [current] if current and TAGS_ONLY not in rest else []
            for place, spec in enumerate(named[1:] or alone):
                if place and named[place] == "tag" or spec == "tag" and place + 2 < len(named):
                    if every_reference and spec != "tag":
                        updates.append((f"refs/tags/{spec}", "", False))
                    continue
                plus = spec.startswith("+")
                source, sep, target = spec.lstrip("+").partition(":")
                if sep and not source:
                    continue
                if not sep:
                    target = current if source == "HEAD" else source
                if target.startswith("refs/") and not target.startswith("refs/heads/"):
                    if every_reference:
                        updates.append((source, "", plus))
                    continue
                updates.append((source, target.removeprefix("refs/heads/"), plus))
            found.append({"dir": here, "remote": remote,
                          "forced": any(_forced(word) for word in rest), "updates": updates})
            break
    return found


def _held_name(directory: str, name: str, protected: Value, git: GitRun) -> bool:
    """Whether a branch of this name is held: a remote's default, or one `protected` names."""
    code, listed = git(directory, ["remote"])
    for remote in listed.split() if code == 0 else []:
        code, default = git(directory, ["symbolic-ref", "--short", "-q",
                                        f"refs/remotes/{remote}/HEAD"])
        if code == 0 and default == f"{remote}/{name}":
            return True
    globs = ([str(each) for each in protected] if isinstance(protected, list)
             else [protected] if isinstance(protected, str) and protected else [])
    return any(fnmatch.fnmatchcase(name, glob) for glob in globs)


def held_name(directory: str, name: str, protected: Value) -> bool:
    return _held_name(directory, name, protected, _run_git)


def host_merge_method(command: str) -> str | None:
    """The method a host merge in this call names, or None where it names none.

    ⚠️ The client's merge subcommand names one by its flag and refuses to run
    without one where nobody answers it, so no flag is None. The endpoint merges
    by `merge` where no `merge_method` is written, which is the host's default.
    """
    for landing in landings(command):
        if landing["slug"]:
            return landing["method"]
    words = _words(command)
    for index, word in enumerate(words):
        if os.path.basename(word) != "gh":
            continue
        after = words[index + 1:]
        merging = _positionals(after, MERGE_VALUE_FLAGS)
        if merging[:2] == ["pr", "merge"]:
            return next((HOST_MERGE_FLAGS[flag] for flag in after if flag in HOST_MERGE_FLAGS),
                        None)
    found = MERGE_METHOD_FIELD.search(command)
    return found.group("method") if found else "merge"


def history_guard(config: Reading, command: str, cwd: str, *, host: HostRun | None = None,
                  git: GitRun | None = None) -> Block:
    """Refuse a call that moves history against § 2's direction, else `{}`.

    Four arms: a force push to a branch with an open change, a local merge or
    pull into a held branch that states no linear form, a push carrying a merge
    commit onto a held branch, and a host merge by `merge` where the project
    lands by squash or rebase. ⛔ A read any of them could not make refuses,
    naming it: each act rewrites or adds to history somebody else reads.
    """
    runner = git if git is not None else _run_git
    protected = config.get(PROTECTED)
    slug = _slug(config)
    target = merge_target(command, slug)
    if target is not None:
        method = host_merge_method(command)
        stated = _landing(config, target[0] or slug or "", LANDING_METHOD, "")
        if method == "merge" and stated in LINEAR_METHODS:
            return _deny(
                f"This command lands a change by a merge commit, and this project lands by "
                f"`{stated}` (`{LANDING_METHOD}`), so its integration branch takes no merge "
                f"commit ({HISTORY_RULE}; {HISTORY_CITATION}). Name `--{stated}` on the merge.")
    for merging in local_merges(command, cwd, protected, git=git):
        if not merging["linear"]:
            return _deny(
                f"This command merges into `{merging['into']}`, which is held, and states none "
                f"of `--ff-only`, `--squash` or (for a pull) `--rebase`, so it may write a merge "
                f"commit onto it ({HISTORY_RULE}; {HISTORY_CITATION}). A held branch takes work "
                f"by the host's merge of a change, and its own remote by a fast-forward.")
    for push in pushes(command, cwd, git=git):
        for source, branch, plus in push["updates"]:
            if _held_name(push["dir"], branch, protected, runner):
                span = _held_span(push["dir"], push["remote"], source or "HEAD", protected,
                                  runner)
                code, merge = (1, "") if span is None else runner(
                    push["dir"], ["rev-list", "--min-parents=2", "--max-count=1", *span])
                if code != 0:
                    return _deny(
                        f"This command pushes to `{branch}`, which is held, and which commits "
                        f"it carries could not be read. ⛔ A merge commit reaching a held branch "
                        f"is refused, and an unread push is refused with it ({HISTORY_CITATION}).")
                if merge:
                    return _deny(
                        f"This command pushes `{merge[:12]}`, a commit with more than one "
                        f"parent that no held branch on `{push['remote']}` holds yet, onto "
                        f"`{branch}`, which is held ({HISTORY_RULE}; {HISTORY_CITATION}). A held "
                        f"branch takes work by the host's merge of a change; rebuild the branch "
                        f"without the merge commit.")
                continue
            if not (plus or push["forced"]):
                continue
            listed, unread = _open_changes(slug, branch, host)
            if listed is None:
                return _deny(
                    f"This command force-pushes `{branch}`, and whether it has an open change "
                    f"could not be established: {unread}. ⛔ A force push rewrites what a "
                    f"change's reviewers read, so it is refused unread ({HISTORY_CITATION}).")
            if listed:
                return _deny(
                    f"This command force-pushes `{branch}`, the head of "
                    f"{', '.join(f'#{n}' for n in listed)}, which rewrites its published "
                    f"commits ({HISTORY_RULE}; {HISTORY_CITATION}). Merge the base into the "
                    f"branch and push without force; a fix is a further commit.")
    return {}


def _held_span(directory: str, remote: str, source: str, protected: Value,
               git: GitRun) -> list[str] | None:
    """The `rev-list` span of what a push brings that no held branch on the remote holds.

    ⛔ Every held branch's copy on the remote is excluded, so a fast-forward of one
    held branch onto another carries nothing new; an item branch's own copy is
    not, since a merge commit pushed there first is still new to every held one.
    Where the remote has no held branch at all, everything on the remote is. None
    where the remote's branches could not be listed.
    """
    prefix = f"refs/remotes/{remote}/"
    code, listed = git(directory, ["for-each-ref", "--format=%(refname)", prefix])
    if code != 0:
        return None
    held = [ref for ref in listed.split()
            if ref != prefix + "HEAD"
            and _held_name(directory, ref[len(prefix):], protected, git)]
    return ([source, *(f"^{ref}" for ref in held)] if held
            else [source, "--not", f"--remotes={remote}"])


def _open_changes(slug: str | None, branch: str,
                  host: HostRun | None) -> tuple[list[str] | None, str]:
    """(the open changes with this head branch, "") or (None, why they are unread)."""
    if not slug:
        return None, "the configuration states no repository to ask"
    runner = host if host is not None else _run_host
    what = f"which change has `{branch}` as its head"
    try:
        code, out = runner(["pr", "list", "--repo", slug, "--head", branch, "--state", "open",
                            "--json", "number"], HOST_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, _timed_out(what, HOST_TIMEOUT)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return None, f"{type(error).__name__} while reading {what}"
    if code != 0:
        return None, _throttled(out, what) or f"the host did not say {what}"
    try:
        parsed: object = json.loads(out or "[]")
    except json.JSONDecodeError:
        return None, f"the host's answer about {what} did not parse"
    return [str(entry.get("number")) for entry in as_blocks(as_value(parsed))], ""


# --- the shared checkout under the worktree model (§ 10, held by § 7) -------

SHARED_CHECKOUT_CITATION = "schema § 7 → A commit in the shared checkout with no claim, held at the call"
BRANCH_MODEL_KIND = "branch_model.kind"
WORKTREE_KIND = "worktree"
EXEMPT_DESTINATION = "loop_exempt.destination"
COMMIT_VERB = "commit"
CUT_FLAGS = ("-b", "-B", "-c", "-C", "--create", "--force-create")
TRACK_FLAGS = ("-t", "--track")
DETACH = "--detach"
SHARED_READ = ["rev-parse", "--is-bare-repository", "--absolute-git-dir", "--git-common-dir"]
START_ROUTE = ("Take the item through the starting role (`start`), which publishes its claim and "
               "cuts its tree, and do the work in that tree; a change § 30 exempts is committed to "
               "the integration branch or the stated destination instead")


class SharedAct(TypedDict):
    """One act § 7 holds in the shared checkout: what it is, where, and the branch it writes."""

    act: str
    dir: str
    branch: str | None


def shared_checkout_acts(command: str, cwd: str, git: GitRun | None = None) -> list[SharedAct]:
    """Every commit and branch cut this call makes, with where and on which branch.

    A commit's branch is the one checked out, or the one an earlier switch in
    the same call moved to; a cut's is the name it creates. ⚠️ A plain
    `checkout <name>` is followed only where a local branch of that name
    exists, since the same form restores a file. Pushes are read by `pushes()`.
    """
    runner = git if git is not None else _run_git
    found: list[SharedAct] = []
    directory = cwd or "."
    switched: dict[str, str] = {}
    for segment in position.segments(command):
        for token, args in position.command_chain(segment):
            if token == "cd" and args and not args[0].startswith("-"):
                directory = os.path.join(directory, os.path.expanduser(args[0]))
                break
            if os.path.basename(token) != "git":
                continue
            here, index = directory, 0
            while index < len(args) and args[index].startswith("-"):
                if args[index] == "-C" and index + 1 < len(args):
                    here = os.path.join(here, os.path.expanduser(args[index + 1]))
                    index += 2
                    continue
                index += 2 if args[index] in GIT_VALUE_FLAGS else 1
            if index >= len(args):
                break
            verb, rest = args[index], args[index + 1:]
            key = os.path.normpath(here)
            if verb in BRANCH_SWITCHES and "--" not in rest:
                cut = _flag_value(rest, *CUT_FLAGS)
                if cut:
                    switched[key] = cut
                    found.append({"act": "cut", "dir": here, "branch": cut})
                    break
                # ⚠️ A detached HEAD is recorded as no branch, so a commit
                # after it is the detached-HEAD refusal and not the branch
                # checked out before the call; `-t` names the branch it
                # creates by the remote ref's name less the remote.
                if DETACH in rest or (verb == "switch" and "-d" in rest):
                    switched[key] = ""
                    break
                tracked = _flag_value(rest, *TRACK_FLAGS)
                if tracked and "/" in tracked:
                    switched[key] = tracked.split("/", 1)[1]
                    break
                named = _positionals(rest, set(NEW_BRANCH_FLAGS))
                if named and (verb == "switch" or runner(
                        here, ["rev-parse", "--verify", "-q", f"refs/heads/{named[0]}"])[0] == 0):
                    switched[key] = named[0]
                break
            if verb == COMMIT_VERB:
                if key in switched:
                    branch: str | None = switched[key] or None
                else:
                    code, current = runner(here, ["symbolic-ref", "--short", "-q", "HEAD"])
                    branch = current if code == 0 and current else None
                found.append({"act": COMMIT_VERB, "dir": here, "branch": branch})
            break
    return found


def _shared_checkout(directory: str, root: str, git: GitRun) -> bool | None:
    """Whether `directory` is the main working tree of the code root's repository.

    None where unread. ⛔ Which tree is the main one is git's own record: its git
    directory is the common one, and a linked tree's is its own under it. Both
    are canonicalised, since a relative answer is relative to the directory git
    ran in. Whose repository it is, is the configuration's: a scratch repository
    a session makes elsewhere is no project's shared checkout. A bare repository
    has no working tree to hold.
    """
    code, printed = git(directory, SHARED_READ)
    lines = printed.splitlines()
    if code != 0 or len(lines) != len(SHARED_READ) - 1:
        return None
    if lines[0].strip() == "true":
        return False
    base = os.path.abspath(directory)
    own = os.path.realpath(os.path.join(base, lines[1].strip()))
    common = os.path.realpath(os.path.join(base, lines[2].strip()))
    return own == common and os.path.dirname(common) == os.path.realpath(root)


def _a_tag(directory: str, source: str, git: GitRun) -> bool:
    """Whether a push's source names a tag and no local branch, so it updates no branch."""
    if not source or source == "HEAD":
        return False
    name = source.removeprefix("refs/tags/")
    if git(directory, ["rev-parse", "--verify", "-q", f"refs/heads/{name}"])[0] == 0:
        return False
    return git(directory, ["rev-parse", "--verify", "-q", f"refs/tags/{name}"])[0] == 0


def _claim_published(directory: str, remote: str, branch: str, git: GitRun) -> bool:
    """Whether a ref of this branch's name is on the remote, as this clone last read it.

    ⚠️ The remote-tracking ref and not a host call: the claim's own push writes
    it, and a ref deleted on the remote since the last fetch still reads here.
    """
    return git(directory, ["rev-parse", "--verify", "-q", f"refs/remotes/{remote}/{branch}"])[0] == 0


def shared_checkout_guard(config: Configuration, command: str, cwd: str, *,
                          git: GitRun | None = None) -> Block:
    """Refuse a commit, a push or a cut in the shared checkout with no claim, else `{}`.

    Inert unless the branch model is `worktree`. ⛔ A branch the shared checkout
    may take with no claim is a held one -- the integration branch, a protected
    branch -- or § 30's stated destination; any other is refused unless a ref of
    its name is on the remote. Where the checkout could not be read, a commit or
    a cut proceeds and a push is refused (§ 7 → Which direction a guard fails in).
    """
    try:
        kind = str(config.get(BRANCH_MODEL_KIND) or "")
        destination = str(config.get(EXEMPT_DESTINATION) or "")
    except Exception:  # noqa: BLE001 -- an unread setting holds nothing here
        return {}
    root = str(config.code_root or "")
    if kind != WORKTREE_KIND or not root:
        return {}
    runner = git if git is not None else _run_git
    protected = config.get(PROTECTED)
    acts: list[tuple[str, str, str | None, str]] = []
    for found in shared_checkout_acts(command, cwd, git=runner):
        acts.append((found["act"], found["dir"], found["branch"], ""))
    for push in pushes(command, cwd, git=runner):
        for source, updated, _plus in push["updates"]:
            if not _a_tag(push["dir"], source, runner):
                acts.append((PUSH, push["dir"], updated, push["remote"]))
    for act, directory, branch, remote in acts:
        shared = _shared_checkout(directory, root, runner)
        if shared is False:
            continue
        if shared is None:
            if act != PUSH:
                continue
            return _deny(
                f"This command pushes `{branch}`, and whether it runs in the shared checkout could "
                f"not be read. ⛔ A push publishes, so it is refused unread ({SHARED_CHECKOUT_CITATION}).")
        if branch is None:
            return _deny(
                f"This command commits in the shared checkout with no branch checked out, which "
                f"is no held branch and carries no claim ({SHARED_CHECKOUT_CITATION}). {START_ROUTE}.")
        if branch == destination or _held_name(directory, branch, protected, runner):
            continue
        if not remote:
            code, configured = runner(directory, ["config", "--get", f"branch.{branch}.remote"])
            remote = configured if code == 0 and configured else REMOTE
        if _claim_published(directory, remote, branch, runner):
            continue
        what = {"cut": "cuts", COMMIT_VERB: "commits on", PUSH: "pushes"}[act]
        return _deny(
            f"This command {what} `{branch}` in the shared checkout, and the branch model is "
            f"`worktree`: `{branch}` is not held, is not the exempt destination, and no claim of "
            f"that name is published on `{remote}` ({SHARED_CHECKOUT_CITATION}). {START_ROUTE}.")
    return {}


# --- an item created by hand (§ 7) -----------------------------------------
#
# ⛔ The filing role's own create is never seen here: the port makes its client
# call inside its own process, so the hook reads `port.py --invoke create_item`
# and nothing that writes. What reaches this arm is a create a session wrote by
# hand, which skips the duplicate search, the grouping and the classification.

FILING_CITATION = "schema § 7 → An item created by hand, outside the filing role, held at the call"
# Each client's create, as the words that follow the client's own name.
FILING_CLIENTS: dict[str, tuple[tuple[str, ...], ...]] = {
    "gh": (("issue", "create"), ("project", "item-create")),
    "jira": (("issue", "create"),),
    "acli": (("jira", "workitem", "create"),),
}
FILING_VALUE_FLAGS = {"--repo", "-R", "--hostname", "--owner"}
HELP_FLAGS = {"--help", "-h"}
ISSUES_API = re.compile(
    r"^(?:https?://[^/]+/(?:api/v3/)?|/)?repos/[^/]+/[^/]+/issues/?(?:\?.*)?$")
FILING_MUTATIONS = ("createIssue", "addProjectV2DraftIssue")
# ⚠️ A create endpoint by its address, ending where the collection does: an
# address under it -- one item, its comments -- is not a create.
FILING_URL = re.compile(
    r"https?://[^\s'\"]+?/(?:(?:api/v3/)?repos/[^/\s'\"]+/[^/\s'\"]+/issues"
    r"|rest/api/(?:\d+|latest)/issue(?:/bulk)?|1/cards)/?(?=$|[?\s'\"])"
)
CREATE_METHOD = "POST"
BODY_FLAGS = {"-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "--json",
              "-F", "--form", "--form-string", "--post-data", "--post-file"}
# `-d` inside a cluster of short flags, as in `-sd @a-body.json`.
CLUSTERED_BODY = re.compile(r"^-[A-Za-z]*d")
# A body a request sends as its query string instead, which leaves it a read.
GET_FLAGS = {"-G", "--get"}
# ⛔ The flags whose value is text the request carries rather than its address:
# an address standing there is quoted, not requested (§ 7).
QUOTING_FLAGS = BODY_FLAGS | {"-H", "--header", "-e", "--referer", "-b", "--body", "-t",
                              "--title", "-m", "--message", "-f", "--field", "--raw-field",
                              "--input", "-o", "--output", "-u", "--user"}
# HTTPie and its kin post wherever a data item is given, with no method stated;
# `key==value` is a query parameter and `Name:value` a header, neither a body.
HTTPIE_CLIENTS = {"http", "https", "xh", "xhs"}
DATA_ITEM = re.compile(r"^[^-=:\s][^=:\s]*(?::=|=(?!=))")


def _states_a_create(name: str, words: list[str]) -> bool:
    """Whether a request in these words states a `POST`, by a method or by a body.

    ⚠️ The opposite default from `_states_a_read`: a request stating nothing
    reads the collection, which is a call roles make often.
    """
    for index, word in enumerate(words):
        flag, sign, inline = word.partition("=")
        if word.upper() == CREATE_METHOD or word == f"-X{CREATE_METHOD}":
            return True
        if flag in REQUEST_METHOD_FLAGS:
            value = inline if sign else (words[index + 1] if index + 1 < len(words) else "")
            if value.upper() == CREATE_METHOD:
                return True
    stated_body = any(word.partition("=")[0] in BODY_FLAGS
                      or (CLUSTERED_BODY.match(word) and not word.startswith("--"))
                      or (name in HTTPIE_CLIENTS and DATA_ITEM.match(word))
                      for word in words)
    sent_as_query = any(word in GET_FLAGS for word in words)
    return bool(stated_body) and not sent_as_query and not _states_a_read(words)


def _request_targets(arguments: list[str],
                     pattern: re.Pattern[str] = FILING_URL) -> Iterator[str]:
    """The create endpoints this request is addressed to, never one its text quotes.

    ⚠️ Only a quoting flag standing bare takes the next word as its value: one written with its
    value inline, as `--data=@a-body.json`, has already taken it, and the word after is the
    request's own.
    """
    for index, word in enumerate(arguments):
        found = pattern.match(word)
        if found and (index == 0 or arguments[index - 1] not in QUOTING_FLAGS):
            yield found.group(0)


def _filing_in(called: str, arguments: list[str]) -> str | None:
    """The create this one command position makes, as the call spelled it, or None."""
    name = os.path.basename(called)
    leading = _positionals(arguments, FILING_VALUE_FLAGS)
    for form in FILING_CLIENTS.get(name, ()):
        if tuple(leading[:len(form)]) == form and not HELP_FLAGS & set(arguments):
            return " ".join([name, *form])
    if name == "gh":
        raw = _positionals(arguments, API_VALUE_FLAGS)
        if raw[:1] == ["api"]:
            method = _flag_value(arguments, *METHOD_FLAGS)
            writes = (method.upper() == CREATE_METHOD if method
                      else any(w.partition("=")[0] in FIELD_FLAGS for w in arguments))
            if writes and any(ISSUES_API.match(path) for path in raw[1:]):
                return "gh api " + next(p for p in raw[1:] if ISSUES_API.match(p))
            if raw[1:2] == ["graphql"]:
                for mutation in FILING_MUTATIONS:
                    if any(mutation in word for word in arguments):
                        return f"gh api graphql {mutation}"
    for target in _request_targets(arguments):
        if _states_a_create(name, arguments):
            return f"{name} {CREATE_METHOD} {target}"
    return None


def filing_guard(config: Reading, command: str) -> Block:
    """Refuse a tracker create a session writes by hand, else `{}` (§ 7).

    Read at every command position of the call, a listed launcher's included, so
    the words of a create inside a search pattern or a message are not one.
    """
    launchers = position.launchers_of(config)
    for segment in position.segments(command, launchers):
        for called, arguments in position.command_chain(segment, launchers):
            made = _filing_in(called, arguments)
            if made:
                return _deny(
                    f"This command creates a work item by hand (`{made}`), outside the filing "
                    f"role, so the item skips its duplicate search, grouping and classification "
                    f"({FILING_CITATION}). File it through the filing role, whose create is the "
                    f"port's `create_item`, from the project whose tracker the item belongs in.")
    return {}


# --- a change opened outside the finishing role's command (§ 7) -------------
#
# ⛔ The finishing role's own open is never seen here: `open_change.py` makes its
# client call inside its own process, so the hook reads that command and nothing
# that writes. What reaches this arm is a create a session wrote by hand, which
# can carry a field no step states -- a milestone, a label, a reviewer, a draft.

CREATE_CITATION = ("schema § 7 → A change opened outside the finishing role's command, held at "
                   "the call")
# Each client's create of a change, as the words that follow the client's own name.
CHANGE_CLIENTS: dict[str, tuple[tuple[str, ...], ...]] = {
    "gh": (("pr", "create"), ("pr", "new")),
}
PULLS_API = re.compile(
    r"^(?:https?://[^/]+/(?:api/v3/)?|/)?repos/[^/]+/[^/]+/pulls/?(?:\?.*)?$")
CHANGE_MUTATIONS = ("createPullRequest",)
# ⚠️ The pulls collection by its address, ending where the collection does: an
# address under it -- one change, its comments, its reviewers -- is not a create.
PULLS_URL = re.compile(
    r"(?:https?://[^\s'\"/]+|[^\s'\"/]+\.[^\s'\"/]+)/(?:api/v3/)?repos/[^/\s'\"]+/[^/\s'\"]+"
    r"/pulls/?(?=$|[?\s'\"])"
)
OPEN_ROUTE = (
    "Open it through the finishing role, whose open is its own command: `python3 "
    "<plugin>/scripts/open_change.py --repo <owner>/<repo> --branch <the claim's branch> "
    "--title <the rendered title> --body-file <the body> --repo-root <code-root> "
    "--source-root <the session's opening directory> --skills-root <skills-root>`, with "
    "`--grouping-value` where the item carries one. It derives the base, holds the title and the "
    "body, sets no other field and reads the change back."
)


def _change_create_in(called: str, arguments: list[str]) -> str | None:
    """The change create this one command position makes, as the call spelled it, or None."""
    name = os.path.basename(called)
    leading = _positionals(arguments, FILING_VALUE_FLAGS)
    for form in CHANGE_CLIENTS.get(name, ()):
        if tuple(leading[:len(form)]) == form and not HELP_FLAGS & set(arguments):
            return " ".join([name, *form])
    if name == "gh":
        raw = _positionals(arguments, API_VALUE_FLAGS)
        if raw[:1] == ["api"]:
            method = _flag_value(arguments, *METHOD_FLAGS)
            writes = (method.upper() == CREATE_METHOD if method
                      else any(w.partition("=")[0] in FIELD_FLAGS for w in arguments))
            if writes and any(PULLS_API.match(path) for path in raw[1:]):
                return "gh api " + next(p for p in raw[1:] if PULLS_API.match(p))
            if raw[1:2] == ["graphql"]:
                for mutation in CHANGE_MUTATIONS:
                    if any(mutation in word for word in arguments):
                        return f"gh api graphql {mutation}"
    for target in _request_targets(arguments, PULLS_URL):
        if _states_a_create(name, arguments):
            return f"{name} {CREATE_METHOD} {target}"
    return None


def create_change_guard(config: Reading, command: str) -> Block:
    """Refuse a change a session opens by hand, else `{}` (§ 7).

    Read at every command position of the call, a listed launcher's included, so
    the words of a create inside a search pattern, a message or the finishing
    role's own command line are not one.
    """
    launchers = position.launchers_of(config)
    for segment in position.segments(command, launchers):
        for called, arguments in position.command_chain(segment, launchers):
            made = _change_create_in(called, arguments)
            if made:
                return _deny(
                    f"This command opens a change by hand (`{made}`), outside the finishing "
                    f"role's command, so the change can carry a field no step states -- a "
                    f"milestone, labels, assignees, reviewers or a draft state -- and nothing "
                    f"reads that it was set ({CREATE_CITATION}). {OPEN_ROUTE}")
    return {}


# --- a merge made outside the finishing role's command (§ 7) ---------------
#
# ⛔ The finishing role's own merge is never refused here: `land.py` makes its
# client call inside its own process, so the hook reads that command and holds
# it to the record. What reaches this arm is a merge a session wrote by hand,
# which skips the reads before the merge, the item's move and the release of its
# tree and branch, whatever is recorded on the change.

BARE_CITATION = ("schema § 7 → A merge made outside the finishing role's command, held at "
                 "the call")
LANDING_ROUTE = (
    "Merge through the finishing role, whose merge is its own command: `python3 "
    "<plugin>/scripts/land.py --change <owner>/<repo>#<number> --method <method> "
    "--item <the item>`, with `--no-item` for a change that carries none, or `--local <ref> "
    "--root <the checkout>` where the project lands by a local merge")


def bare_merge_guard(config: Reading, command: str, cwd: str = ".",
                     git: GitRun | None = None) -> Block:
    """Refuse a merge made by any route but the finishing role's command, else `{}`.

    ⛔ Read before any record, so an approval does not allow it and `prompt`
    does not put it. ⛔ Under `person_on_host` the refusal is that setting's own,
    unchanged: no session merges there by any route, this command included.
    """
    target = merge_target(command, _slug(config), toolkit=False)
    what = None
    if target is not None:
        slug, number, named = target
        what = (f"{slug or 'this repository'}#{number}" if number
                else f"the change named {named!r}" if named else "the change on this branch")
    else:
        merging = local_merge(command, cwd, config.get(PROTECTED), git=git, toolkit=False)
        if merging is not None and merging["changes"]:
            what = f"`{merging['changes'][0][0]}` into `{merging['into']}`"
    if what is None:
        return {}
    if person_merges(config):
        return _person_refusal(what)
    return _deny(
        f"This command merges {what} by hand, outside the finishing role's own merge command, "
        f"so the reads before the merge, the item's move and the release of its tree and branch "
        f"are skipped ({BARE_CITATION}). ⛔ Refused whatever is recorded on the change, an "
        f"approval included. {LANDING_ROUTE}.")


def _person_refusal(what: str) -> Block:
    """The refusal for any merge a session attempts under `person_on_host`.

    ⛔ Read before any record: no answer recorded on the change allows it, a
    person's `approved` and a policy's included, and `prompt` does not put it.
    """
    return _deny(
        f"This command merges {what}, and this project states `{MERGE_MODE_KEY}: "
        f"{MERGE_MODE_PERSON}`: the project merges on the code host, and a person makes that "
        f"merge on the host's own interface ({PERSON_CITATION}). ⛔ No session merges here by "
        "any route, whatever is recorded on the change. Name the change's address as waiting "
        "on the person's merge, and leave the merge to them."
    )


def held_to_record(config: Reading, slug: str, number: str, *, host: HostRun | None = None,
                   landing: str | None = None, mode: str = "",
                   asked: dict[str, str] | None = None, transcript: str = "") -> Block:
    """The refusal for {slug}#{number} unless its last merge record approves its head.

    `landing` is the commit a local merge would land, where one is merging; it
    has to be the change's head on the host before any record is read against it.
    """
    comments, unread = host_comments(slug, number, run=host)
    if unread:
        return _deny(
            f"This command merges {slug}#{number} and whether the review question has an "
            f"answer could not be established: {unread}. ⛔ Refused rather than allowed: a "
            f"merge is not undone, and an unread record is not an empty one "
            f"({RECORD_CITATION})."
        )
    answer = recorded_answer(comments, MERGE_QUESTION)
    head, base, unread = change_head(slug, number, run=host)
    if unread:
        return _deny(
            f"This command merges {slug}#{number} and the commit it would merge could not be "
            f"established: {unread}. ⛔ Refused rather than allowed: an approval covers the "
            f"commit it was given for, and a merge is not undone ({RECORD_CITATION}). Re-run "
            "once the host answers."
        )
    if landing is not None and landing != head:
        return _deny(
            f"This command merges {slug}#{number} locally, landing {landing}, and the change's "
            f"head on the host is {head} ({RECORD_CITATION}). ⛔ What a record approves is the "
            "change's head, so a local ref that is not it lands a commit nobody answered for. "
            "Bring the local ref level with the change, or land the change through its own merge."
        )
    # ⛔ Before the merge ask is read, and refused rather than prompted: an approval
    # of the merge is no answer to a check the merge waits on (issue 712).
    held, unread = done_unpassed(config, slug, number, base, head, comments, host=host,
                                 transcript=transcript)
    if unread:
        return _deny(
            f"This command merges {slug}#{number}, and which checks a person answers before "
            f"the merge could not be established: {unread}. ⛔ Refused rather than allowed: a "
            f"merge is not undone ({DONE_CITATION})."
        )
    gated, unread = gate_unread(config, slug, number, head, host=host)
    if unread:
        return _deny(
            f"This command merges {slug}#{number}, and whether the newest run of a gate that "
            f"reads its body holds it could not be established: {unread}. ⛔ Refused rather "
            f"than allowed: a merge is not undone ({GATE_CITATION})."
        )
    split, unread = split_unheld(config, slug, base, head)
    if unread:
        return _deny(
            f"This command merges {slug}#{number}, and whether it carries over every line of a "
            f"rules file it splits could not be established: {unread}. ⛔ Refused rather than "
            f"allowed: a merge is not undone ({rules_files.CITATION})."
        )
    held = [*held, *gated, *split]
    if held:
        # ⛔ Every one named, the run first: a change failing two checks hears about both.
        return _deny("\n\n".join(held))
    known = [one for one in verdicts() if one != WAIVED]
    again = (
        f"  python3 {Path(__file__).resolve()} record \\\n"
        f"    --change {slug}#{number} --question {MERGE_QUESTION} --head {head} \\\n"
        f"    --verdict '<{' | '.join(known) or 'the verdict'}>' \\\n"
        "    --given '<the answer as it came back>' --by '<who answered>'"
    )
    if answer and answer["verdict"] == APPROVED and answer["answered by"] == POLICY_BY:
        refused = _policy_refusal(config, slug, number, head, answer)
        if refused:
            return _unapproved(config, slug, number, head, mode, asked, f"{refused}\n{again}")
        return {}
    if answer and answer["verdict"] == APPROVED:
        approved = answer["at commit"]
        if approved == head:
            return {}
        why = "the two are not the same commit"
        if not COMMIT.match(approved):
            approved = approved or "no commit"
            why = "the record names no commit to compare"
        elif approval_covers(config, slug) == COVERS_CONTENT:
            same, why = same_content(slug, base, approved, head, run=host)
            if same:
                return {}
            if same is None:
                return _deny(
                    f"This command merges {slug}#{number} at {head}, and whether it carries the "
                    f"change approved at {approved} could not be established: {why}. ⛔ Refused "
                    "rather than allowed: a merge is not undone, and an unread comparison is not "
                    f"one that differs ({RECORD_CITATION})."
                )
        return _unapproved(config, slug, number, head, mode, asked,
            f"This command merges {slug}#{number} at {head}, and the answer to "
            f"`{MERGE_QUESTION}` recorded on it was given at {approved}: {why} "
            f"({RECORD_CITATION}). ⛔ An approval covers the commit it was given for and no "
            "later one. Put the question to a person again about the commit that would merge, "
            f"then record their answer:\n{again}"
        )
    # ⛔ The remedy is named as a command somebody can run, not as a description of
    # one: a refusal whose remedy has to be worked out is a refusal somebody gets
    # past by editing the guard. The path is this file's own, so it names whichever
    # copy of the plugin the session actually loaded.
    if answer and answer["verdict"] and (not known or answer["verdict"] in known):
        found = (
            f"the answer to `{MERGE_QUESTION}` recorded last on it is `{answer['verdict']}`: "
            f"{answer['answer']!r}, by {answer['answered by']}"
        )
    elif answer:
        found = (
            f"the answer to `{MERGE_QUESTION}` recorded last on it states "
            + (f"`{answer['verdict']}`, which is no verdict" if answer["verdict"]
               else "no verdict")
            + f": {answer['answer']!r}, by {answer['answered by']}"
        )
    else:
        found = f"no complete answer to `{MERGE_QUESTION}` is the last one recorded on it"
    return _unapproved(config, slug, number, head, mode, asked,
        f"This command merges {slug}#{number}, and {found} ({RECORD_CITATION}). ⛔ Only a "
        f"recorded `{APPROVED}` allows a merge. The question is whether this change goes in "
        "now, put to a person once everything that would have stopped the merge is "
        "established — and it is procedure rather than a setting. ⛔ Ask it before recording "
        "it: an answer written on somebody's behalf is a fabricated attestation, which is the "
        "one thing this record may not "
        f"carry. What unblocks this is their answer written onto the change:\n{again}"
    )


def person_checks(config: Reading) -> tuple[list[str], str | None]:
    """The done checks a person answers that stand before `merged`, or why they are unread.

    ⛔ The whole list where no `merged` entry stands, which § 13 reads as entirely
    pre-merge. A list that is absent or empty holds nothing here.
    """
    try:
        entries = as_blocks(as_value(config.get(DONE_KEY)))
    except Exception as error:  # noqa: BLE001 -- an unread list is named, never empty
        return [], f"`{DONE_KEY}` could not be read ({type(error).__name__})"
    held: list[str] = []
    for entry in entries:
        check = str(entry.get("check") or "")
        if check == DONE_MERGED:
            break
        if str(entry.get("answered_by") or "") == DONE_BY_PERSON and check:
            held.append(check)
    return held, None


def _check_remedy(config: Reading, slug: str, number: str, head: str, check: str) -> str:
    if check != TRY_IT_CHECK or person_merges(config):
        return (
            f"Put `{check}` to a person about {head}, on its own and before the merge ask, then "
            f"record their answer:\n"
            f"  python3 {Path(__file__).resolve()} record \\\n"
            f"    --change {slug}#{number} --question {check} --head {head} \\\n"
            f"    --verdict '<the verdict>' --given '<the answer as it came back>' "
            "--by '<who answered>'"
        )
    script = Path(__file__).resolve().parent / "merge_offer.py"
    ran = " --run <the run record>" if try_it.target(config) is not None else ""
    return (
        f"Put the merge offer to a person about {head}, exactly as the first command prints it, "
        "then record their pick with the second:\n"
        f"  python3 {script} compose --change {slug}#{number} --head {head} \\\n"
        "    --item <the item> --body <the change's body> --facts <the ask's facts> "
        f"--root <the item's tree>{ran}\n"
        f"  python3 {script} record --change {slug}#{number} --head {head} "
        "--by '<who answered>'"
    )


def _waiver_refused(slug: str, number: str, head: str, comments: list[str], answer: dict[str, str],
                    check: str, transcript: str) -> str:
    if check != TRY_IT_CHECK:
        return f"`{WAIVED}` is a verdict of `{TRY_IT_CHECK}` alone"
    if answer["at commit"] != head:
        return f"it was waived at {answer['at commit'] or 'no commit'}, and a waiver is one commit's"
    written = next(body for body in reversed(comments)
                   if any(row["question"] == check for row in answers_in(body)))
    merging = recorded_answer([written], MERGE_QUESTION)
    if (merging is None or merging["verdict"] != APPROVED or merging["at commit"] != head
            or merging["answered by"] != answer["answered by"]
            or answer["answered by"] == POLICY_BY):
        return ("the comment waiving it carries no approval of the merge by the same person at this "
                "commit")
    import merge_offer  # noqa: PLC0415

    return merge_offer.waiver_unproved(transcript, f"{slug}#{number}", head)


def check_unpassed(config: Reading, slug: str, number: str, base: str, head: str,
                   comments: list[str], check: str, *, host: HostRun | None = None,
                   acting: str = MERGES, transcript: str = "") -> str:
    """Why a person-answered done check does not pass at this head; empty where it does.

    `acting` opens the refusal: the merge guard's command, or the merge ask `qa.py ask` holds.
    """
    answer = recorded_answer(comments, check)
    offered = check == TRY_IT_CHECK and not person_merges(config)
    remedy = _check_remedy(config, slug, number, head, check)
    if answer and answer["verdict"] == APPROVED:
        given = answer["at commit"]
        if given == head:
            return ""
        why = "the two are not the same commit"
        if not COMMIT.match(given):
            given, why = given or "no commit", "the record names no commit to compare"
        elif approval_covers(config, slug) == COVERS_CONTENT:
            same, why = same_content(slug, base, given, head, run=host)
            if same:
                return ""
            if same is None:
                return (
                    f"{acting} {slug}#{number} at {head}, and whether it carries the "
                    f"change `{check}` was answered for at {given} could not be established: "
                    f"{why}. ⛔ Refused rather than allowed ({DONE_CITATION})."
                )
        found = f"was answered at {given}: {why}"
    elif answer and answer["verdict"] == WAIVED:
        why = _waiver_refused(slug, number, head, comments, answer, check, transcript)
        if not why:
            return ""
        found = f"is recorded last as `{WAIVED}`, by {answer['answered by']}, and {why}"
    elif answer and offered and answer["verdict"] == DECLINED and answer["at commit"] == head:
        return (
            f"{acting} {slug}#{number} at {head}, and the done check `{check}` is recorded last as "
            f"`{DECLINED}` there: {answer['answer']!r}, by {answer['answered by']} "
            f"({DONE_CITATION}). ⛔ Refused whatever the merge ask's record says. The change goes "
            "back for the fix, and the merge offer is put at the head that carries it."
        )
    elif answer:
        found = (f"is recorded last as `{answer['verdict'] or 'no verdict'}`: "
                 f"{answer['answer']!r}, by {answer['answered by']}")
    else:
        found = "has no complete answer recorded on it"
    return (
        f"{acting} {slug}#{number} at {head}, and the done check `{check}`, which a "
        f"person answers before the merge, {found} ({DONE_CITATION}). ⛔ Refused whatever the "
        f"merge ask's record says, and never put to the person as the merge: only a recorded "
        f"`{APPROVED}` at this head passes it"
        + (f", or the person's own `{WAIVED}` through the merge offer" if offered else "")
        + f". {remedy}"
    )


def try_it_unrun(config: Reading, slug: str, number: str, base: str, head: str,
                 comments: list[str], *, host: HostRun | None = None,
                 acting: str = MERGES, offered: bool = False) -> str:
    """Why a configured target's run does not hold at this head; empty where it does.

    ⛔ Read off the marker `try_it.py` writes as the run comment's first line, so a note
    written by hand is no run. Under `approval_covers: content` a run at an earlier head of
    the same change passes, as an answer given there does. ⛔ And the run comes first: an
    answer to `human_verification` recorded before the run was written is no answer about
    it (§ 53's order), so it is put again once the run is on the change.
    """
    name = try_it.target(config)
    if name is None:
        return ""
    runs = [(at, ran) for at, body in enumerate(comments) for ran in try_it.run_heads([body])]
    heads = [ran for _, ran in runs]
    passing = next((at for at, ran in reversed(runs) if ran == head), None)
    script = Path(try_it.__file__).resolve()
    remedy = (
        f"Stand the target up from the item's tree at {head}, run every step against it, hold "
        "the run record to § 53, post the `comment` it prints onto the change as printed -- its "
        f"first line is the marker this reads -- then put `{TRY_IT_CHECK}`, which the merge offer "
        "carries:\n"
        f"  python3 {script} start --tree <the item's tree> --head {head}\n"
        f"  python3 {script} check --file <the run record> --tree <the item's tree>"
    )
    if passing is None and runs and approval_covers(config, slug) == COVERS_CONTENT:
        unread = ""
        for at, ran in reversed(runs):
            same, why = same_content(slug, base, ran, head, run=host)
            if same:
                passing = at
                break
            if same is None and not unread:
                unread = why
        if passing is None and unread:
            return (
                f"{acting} {slug}#{number} at {head}, and whether it carries the change the "
                f"try-it run at {heads[-1]} ran could not be established: {unread}. ⛔ Refused "
                f"rather than allowed ({TRY_IT_CITATION})."
            )
    if passing is None:
        found = (f"the last try-it run written on it is at {heads[-1]}" if heads
                 else "no try-it run is written on it")
        return (
            f"{acting} {slug}#{number} at {head}, and `try_it.target` is `{name}`, so "
            f"`{TRY_IT_CHECK}` is handed with a run of the change at its head, and {found} "
            f"({TRY_IT_CITATION}). ⛔ Refused whatever is recorded for `{TRY_IT_CHECK}`: an "
            f"answer given without the run is an answer about nothing the person could repeat. "
            f"{remedy}"
        )
    answered = next((at for at in range(len(comments) - 1, -1, -1)
                     if recorded_answer([comments[at]], TRY_IT_CHECK)), None)
    if answered is not None and answered < passing and not offered:
        return (
            f"{acting} {slug}#{number} at {head}, and the answer recorded for `{TRY_IT_CHECK}` "
            f"was written before the try-it run it is handed with ({TRY_IT_CITATION}). ⛔ The "
            "check is put once the run is on the change, so an answer given before it is about "
            "nothing the person could repeat. "
            + _check_remedy(config, slug, number, head, TRY_IT_CHECK)
        )
    return ""


def performance_unclear(config: Reading, slug: str, number: str, base: str, head: str,
                        comments: list[str], *, acting: str = MERGES) -> str:
    found = performance.marked(comments)
    if found == (head, performance.CLEAR):
        return ""
    if found is None:
        why = "no measuring comment is written on it"
    elif found[0] != head:
        why = f"the last measuring comment on it is for {found[0]}"
    else:
        why = ("the measuring comment for it says a target holds the merge, which a fix lifts, "
               "or a change of the target that the merge ask then names")
    script = Path(performance.__file__).resolve()
    return (
        f"{acting} {slug}#{number} at {head}, and `done` states `{performance.CHECK}` "
        f"before `{DONE_MERGED}`, and {why} ({performance.CITATION}). ⛔ Refused whatever the merge "
        "ask's record says. Measure at this head in the item's tree, then post what `comment` "
        "prints onto the change as printed -- its first line is the marker this reads:\n"
        f"  python3 {script} measure --root <the item's tree> --base <the remote>/{base}\n"
        f"  python3 {script} comment --root <the item's tree> --base <the remote>/{base}"
    )


def done_unpassed(config: Reading, slug: str, number: str, base: str, head: str,
                  comments: list[str], *, host: HostRun | None = None,
                  acting: str = MERGES, transcript: str = "",
                  offered: bool = False) -> tuple[list[str], str | None]:
    """Every reason the done checks read off the change hold this head, or why they are unread.

    ⛔ The one reading the merge guard and the merge ask share (issue 801): § 60's figures
    where `done` carries that check before `merged`, then the try-it run, where a target is
    set and `human_verification` is a person check before `merged`, then every
    person-answered check that does not pass -- all of them, never the first.
    `offered` leaves out `human_verification`'s own answer, which the merge offer is about to ask.
    """
    pending, unread = person_checks(config)
    if unread:
        return [], unread
    held: list[str] = []
    if performance.holds_the_merge(as_value(config.get(DONE_KEY))):
        refused = performance_unclear(config, slug, number, base, head, comments, acting=acting)
        if refused:
            held.append(refused)
    if TRY_IT_CHECK in pending:
        refused = try_it_unrun(config, slug, number, base, head, comments, host=host,
                               acting=acting, offered=offered)
        if refused:
            held.append(refused)
    for check in pending:
        if offered and check == TRY_IT_CHECK:
            continue
        refused = check_unpassed(config, slug, number, base, head, comments, check, host=host,
                                 acting=acting, transcript=transcript)
        if refused:
            held.append(refused)
    return held, None



def _body_readers(config: Reading, slug: str) -> list[str]:
    """The workflows whose `host.checks` triggers name a change's `edited`, in its repository.

    ⛔ Read off the facet's entries and never off a name, a mirrored command or none: such a
    workflow reads the change's body when its job runs, so only its newest run at the head
    answers about the body that would merge. Only a change's own events count -- an
    `edited` comment is not the body -- and the repository is matched as the host matches
    it, without regard to case. A configuration stating no such entry names none.
    """
    names: list[str] = []
    wanted = slug.lower()
    for view in [*_views(config), config]:
        try:
            if str(view.get("host.repo") or "").lower() != wanted:
                continue
            entries = as_blocks(as_value(view.get("host.checks")))
        except Exception:  # noqa: BLE001 -- a root that cannot be read names nothing
            continue
        for entry in entries:
            name = str(entry.get("workflow") or "")
            stated = as_value(entry.get("triggers"))
            for pattern in [stated] if isinstance(stated, str) else as_texts(stated):
                parsed = parse_trigger(pattern)
                if (parsed is not None and parsed[0] in CHANGE_EVENTS
                        and BODY_EDITED in (parsed[1] or []) and name and name not in names):
                    names.append(name)
    return names


def _instant(stamp: object) -> float | None:
    """A host timestamp as seconds, or None where it states none."""
    if not isinstance(stamp, str) or not stamp.strip():
        return None
    try:
        from datetime import datetime
        return datetime.fromisoformat(stamp.strip().replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _gate_runs(slug: str, head: str, workflow: str, runner: HostRun,
               bound: int) -> tuple[list[Block], str | None]:
    """Every run of `workflow` at `head`, or why the listing is no answer."""
    what = f"the runs of `{workflow}` at {head}"
    try:
        code, out = runner(
            ["run", "list", "--repo", slug, "--commit", head, "--workflow", workflow,
             "--limit", str(GATE_PAGE), "--json",
             "databaseId,status,conclusion,createdAt,startedAt,event,url"],
            bound,
        )
    except subprocess.TimeoutExpired:
        return [], _timed_out(what, bound)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return [], f"{type(error).__name__} while reading {what}"
    if code != 0:
        return [], _throttled(out, what) or f"the host did not answer for {what}"
    try:
        loaded: object = json.loads(out or "[]")
        parsed = as_value(loaded)
    except (json.JSONDecodeError, TypeError, ValueError):
        return [], f"the host's answer about {what} did not parse"
    runs = [as_block(item) for item in parsed if isinstance(item, dict)] \
        if isinstance(parsed, list) else []
    if len(runs) >= GATE_PAGE:
        return [], (f"{what} filled the listing's whole page of {GATE_PAGE}, so the newest "
                    "of them is not established")
    return runs, None


def _body_edited_at(slug: str, number: str, runner: HostRun,
                    bound: int) -> tuple[float | None, str | None]:
    """When the change's body was last edited, None where never, or why it is unread."""
    owner, _, name = slug.partition("/")
    what = "when this change's body was last edited"
    query = ("query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r)"
             "{pullRequest(number:$n){lastEditedAt}}}")
    try:
        code, out = runner(["api", "graphql", "-f", f"query={query}", "-f", f"o={owner}",
                            "-f", f"r={name}", "-F", f"n={number}"], bound)
    except subprocess.TimeoutExpired:
        return None, _timed_out(what, bound)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return None, f"{type(error).__name__} while reading {what}"
    if code != 0:
        return None, _throttled(out, what) or f"the host did not answer for {what}"
    try:
        answered: object = json.loads(out)
        data = as_block(as_value(answered))
        change = as_block(as_block(as_block(data.get("data")).get("repository"))
                          .get("pullRequest"))
    except (json.JSONDecodeError, TypeError, ValueError):
        return None, f"the host's answer about {what} did not parse"
    if "lastEditedAt" not in change:
        return None, f"the host's answer about {what} carried no `lastEditedAt`"
    stamp = change.get("lastEditedAt")
    if stamp is None:
        return None, None
    found = _instant(stamp)
    if found is None:
        return None, f"the host's answer about {what} carried no readable time"
    return found, None


def _named(run: Block) -> str:
    """One run as a refusal names it: its id, its state and its page."""
    state = str(run.get("conclusion") or "") if run.get("status") == "completed" \
        else str(run.get("status") or "no status")
    page = str(run.get("url") or "")
    return f"run {run.get('databaseId')} ({state or 'no conclusion'}" + \
        (f", {page})" if page else ")")


def gate_unread(config: Reading, slug: str, number: str, head: str, *,
                host: HostRun | None = None,
                acting: str = MERGES) -> tuple[list[str], str | None]:
    """Every reason the newest run of a body-reading gate holds this head, or why unread.

    ⛔ Per workflow whose triggers name `edited`, the newest run at the head is read, never
    any green one (issue 839): none, or any not concluded, holds and names `settle` with its
    wait; a newest one concluded other than `success` holds; a newest `success` whose start
    is before the change's last body edit holds and names the run to re-run, a host write
    put to the person first. A read that does not answer is the unread reason.
    """
    names = _body_readers(config, slug)
    if not names:
        return [], None
    runner = host if host is not None else _run_host
    began = time.monotonic()

    def bound() -> int:
        return max(0, min(HOST_TIMEOUT, int(GATE_BUDGET - (time.monotonic() - began))))

    portal = Path(__file__).resolve().parent / "port.py"
    settle = (f"  python3 {portal} --port host.runs.kind --invoke settle \\\n"
              f"    --argument {head} --argument {number} --argument wait --argument edited")
    held: list[str] = []
    edited: tuple[float | None, str | None] | None = None
    for name in names:
        left = bound()
        if left <= 0:
            return [], _timed_out(f"the runs of `{name}` at {head}", GATE_BUDGET)
        runs, unread = _gate_runs(slug, head, name, runner, left)
        if unread:
            return [], unread
        opening = f"{acting} {slug}#{number} at {head}, and `{name}` reads the change's body"
        # ⛔ Only a run the change started reads it: a push at the same head does not.
        runs = [run for run in runs if str(run.get("event") or "").startswith("pull_request")]
        if not runs:
            held.append(
                f"{opening}, and no run of it is at this head ({GATE_CITATION}). ⛔ Refused "
                f"rather than allowed: no run has read the body that would merge. Wait for "
                f"its run with:\n{settle}"
            )
            continue
        pending = [run for run in runs if run.get("status") != "completed"]
        greens = [run for run in runs if run.get("status") == "completed"
                  and run.get("conclusion") == "success"]
        if pending:
            ignored = (f" The green {', '.join(_named(run) for run in greens)} is not counted: "
                       "the newest run answers, never any green one." if greens else "")
            held.append(
                f"{opening}, and {', '.join(_named(run) for run in pending)} of it has not "
                f"concluded ({GATE_CITATION}).{ignored} ⛔ Refused until it concludes green. "
                f"Wait for it with:\n{settle}"
            )
            continue
        timed: list[tuple[float, float, int, Block]] = []
        for run in runs:
            started = _instant(run.get("startedAt"))
            if started is None:
                return [], (f"{_named(run)} of `{name}` at {head} states no start, so which "
                            "run is the newest is not established")
            created = _instant(run.get("createdAt")) or 0.0
            try:
                ident = int(str(run.get("databaseId")))
            except ValueError:
                ident = 0
            timed.append((started, created, ident, run))
        newest = timed[0]
        for each in timed[1:]:
            if (each[0], each[1], each[2]) > (newest[0], newest[1], newest[2]):
                newest = each
        run = newest[3]
        if run.get("conclusion") != "success":
            ignored = (f" The green {', '.join(_named(each) for each in greens)} is not "
                       "counted: the newest run answers, never an earlier one." if greens else "")
            held.append(
                f"{opening}, and its newest run at this head, {_named(run)}, did not conclude "
                f"green ({GATE_CITATION}).{ignored} ⛔ Refused: what that run found is the "
                "review's to fix, and a push makes the next run."
            )
            continue
        if edited is None:
            left = bound()
            if left <= 0:
                return [], _timed_out("when this change's body was last edited", GATE_BUDGET)
            edited = _body_edited_at(slug, number, runner, left)
        last, unread = edited
        if unread:
            return [], unread
        if last is not None and newest[0] < last:
            held.append(
                f"{opening}, and its newest run at this head, {_named(run)}, started before "
                f"the body was last edited, so it read an earlier body ({GATE_CITATION}). "
                f"⛔ Refused: no run has read the body that would merge. Re-running it is a "
                f"host write, put to the person first, then the runs read again:\n"
                f"  python3 {portal} --port host.runs.kind --invoke rerun \\\n"
                f"    --argument {run.get('databaseId')} --argument '<the go, as given>'\n"
                f"{settle}"
            )
    return held, None


ASKS = "This merge ask would merge"


def offer_owed(config: Reading, slug: str, number: str, base: str, head: str,
               comments: list[str], *, host: HostRun | None = None) -> bool:
    pending, unread = person_checks(config)
    if unread or TRY_IT_CHECK not in pending or person_merges(config):
        return False
    answer = recorded_answer(comments, TRY_IT_CHECK)
    if answer and answer["verdict"] == DECLINED and answer["at commit"] == head:
        return False
    if (answer and answer["verdict"] == APPROVED and answer["at commit"] != head
            and COMMIT.match(answer["at commit"])
            and approval_covers(config, slug) == COVERS_CONTENT
            and same_content(slug, base, answer["at commit"], head, run=host)[0] is None):
        return False
    if check_unpassed(config, slug, number, base, head, comments, TRY_IT_CHECK, host=host):
        return True
    alone, carried = (try_it_unrun(config, slug, number, base, head, comments, host=host,
                                   offered=offered) for offered in (False, True))
    return bool(alone) and not carried


def done_held(config: Reading, change: str, head: str, *,
              host: HostRun | None = None) -> tuple[list[str], str | None, bool]:
    """Every reason the merge ask on `change` at `head` is withdrawn, or why none could be read,
    and whether the ask is then put as the merge offer.

    ⛔ The host is read, so an unread host answers the reason and never an empty list: the
    ask's carrier (`qa.py ask --change`) exits 2 on it, never 0.
    """
    matched = CHANGE_ADDRESS.match(change)
    if not matched:
        return [], f"`{change}` is not a change's address, `<owner>/<repo>#<number>`", False
    slug, number = matched.group("slug"), matched.group("number")
    comments, unread = host_comments(slug, number, run=host)
    if unread:
        return [], unread, False
    actual, base, unread = change_head(slug, number, run=host)
    if unread:
        return [], unread, False
    held: list[str] = []
    if actual != head:
        held.append(
            f"{ASKS} {slug}#{number} at {actual}, its head on the host, and the ask was "
            f"prepared at {head}: push, or prepare the ask again at the head that would merge "
            f"({DONE_CITATION})."
        )
    offered = offer_owed(config, slug, number, base, actual, comments, host=host)
    found, unread = done_unpassed(config, slug, number, base, actual, comments, host=host,
                                  acting=ASKS, offered=offered)
    if unread:
        return [], unread, False
    gated, unread = gate_unread(config, slug, number, actual, host=host, acting=ASKS)
    if unread:
        return [], unread, False
    split, unread = split_unheld(config, slug, base, actual)
    if unread:
        return [], unread, False
    return [*held, *found, *gated, *split], None, offered


def split_unheld(config: Reading, slug: str, base: str, head: str) -> tuple[list[str], str | None]:
    """Why § 38 holds a change over the text of a rules file it splits, or why that is unread.

    ⛔ Read at the root whose repository the change is in, and nothing where no root is: a
    project states nothing about another's rules files. A change touching no rules file is
    answered from the clone, with no host and no network call.
    """
    for view in _views(config):
        try:
            if str(view.get("host.repo") or "").lower() != slug.lower():
                continue
            return rules_files.landing_reason(view.code_root, base, head, view), None
        except (documents.Unreadable, ConfigError) as error:
            return [], str(error)
    return [], None


# A sentence putting the merge ask in one question with a person-answered done
# check (issue 712). ⚠️ A reading of prose, so it is held by the self-test over the
# shipped skills rather than at run time, and a negation before the joining words
# reads as the rule restated rather than broken.
MERGE_ASK_WORDS = re.compile(r"merge ask|merge_now|\bask(?:s|ing|ed)? (?:for )?the merge\b",
                             re.IGNORECASE)
JOINING_WORDS = re.compile(r"\b(?:same|one|single) (?:question|ask|prompt)\b|question group|"
                           r"together|alongside|\bbeside\b|bundl\w*|at once", re.IGNORECASE)
# ⛔ Read over the few words just before the joining words, so a negation elsewhere
# in the sentence does not clear a line that bundles the two.
NEGATING_WORDS = re.compile(r"\b(?:never|not|no|nor|without)\b(?:\W+\w+){0,2}\W*$",
                            re.IGNORECASE)


TOLD_APART = re.compile(r"\boptions tell a check that was made from one that was not\b",
                        re.IGNORECASE)


def bundled_asks(text: str) -> list[str]:
    """Every sentence in `text` that puts the merge ask and a person's done check in one.

    ⛔ One is admitted, by § 7: `human_verification` alone, in a sentence saying that the options
    tell a check that was made from one that was not.
    """
    checks = [name for name in questions(vocabulary=DONE_VOCABULARY) if name in questions()]
    found: list[str] = []
    paragraphs: list[str] = re.split(r"\n\s*\n", text)
    for paragraph in paragraphs:
        sentences: list[str] = re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split()))
        for sentence in sentences:
            joined = JOINING_WORDS.search(sentence)
            if TOLD_APART.search(sentence) and not any(
                    name in sentence for name in checks if name != TRY_IT_CHECK):
                continue
            if (joined and MERGE_ASK_WORDS.search(sentence)
                    and any(name in sentence for name in checks)
                    and not NEGATING_WORDS.search(sentence[:joined.start()])):
                found.append(sentence)
    return found


def bundled_skill_lines() -> list[str]:
    """`bundled_asks` over every skill, reference and agent file this plugin ships."""
    plugin = Path(__file__).resolve().parent.parent
    found: list[str] = []
    for path in sorted([*plugin.glob("skills/**/*.md"), *plugin.glob("agents/*.md")]):
        found.extend(f"{path.relative_to(plugin)}: {sentence}"
                     for sentence in bundled_asks(path.read_text(encoding="utf-8")))
    return found


# § The loop → A question that can end the work is put alone, and before the rest (#876): a
# sentence joining such a question to one that has a subject only if the work goes on.
# ⚠️ A reading of prose, held by the self-test over the shipped text and never at run time.
ENDING_WORDS = re.compile(
    r"\bgo\?|\b(?:releas|keep|abandon)\w* (?:\w+ ){0,2}claim\b|\btak\w* (?:\w+ ){0,2}over\b|"
    r"\bclaim (?:question|ask)\b|\btake-?over\b|\bbuilt (?:check|finding|step|question)\b|"
    r"\b(?:the|a|its) go (?:of|on|for)\b|\bapproach (?:ask|go|question)\b|\bexempt\w*|"
    r"\bgate'?s? (?:\w+ )?outcomes?\b|\boutcomes of the gate\b|\bburn-down\b|"
    r"\bcontract (?:ask|question|to the person)\b|"
    r"\b(?:fit|duplicate) (?:ask|gate|question|check)\b|\bend(?:s|ing)? the work\b",
    re.IGNORECASE)
DEPENDENT_WORDS = re.compile(
    r"\bthe split\b|\bhow (?:to do )?the work\b|\bscope\b|\bdesign questions?\b|"
    r"\b(?:other|remaining) (?:questions?|ones)\b|\brest of the questions\b", re.IGNORECASE)
ENDING_JOIN = re.compile(
    r"\b(?:same|one|single) (?:question|ask|prompt|call|confirmation)\b|question group|"
    r"\btogether (?:with|in)\b|\balongside\b|\bbundl\w*", re.IGNORECASE)
# ⛔ Only a sentence about asking is read, so an instruction to act is never one.
ASKING_WORDS = re.compile(r"\b(?:ask|put|question|confirm|prompt)\w*", re.IGNORECASE)
APART_WORDS = re.compile(r"\b(?:alone|on its own|of its own|by itself)\b", re.IGNORECASE)
# A bullet whose question is named only as `the question` takes its subject from the file's title.
UNNAMED_SUBJECT = re.compile(r"\bthe question\b", re.IGNORECASE)


def bundled_endings(text: str) -> list[str]:
    """Every sentence in `text` that joins a question that can end the work to one depending on it.

    A joining phrase is cleared by a negation just before it, or by the ending question having
    been put apart earlier in the sentence, unless that is itself negated.
    """
    def cleared(before: str) -> bool:
        return bool(NEGATING_WORDS.search(before)) or any(
            not NEGATING_WORDS.search(before[:apart.start()])
            for apart in APART_WORDS.finditer(before))

    titled = re.search(r"^# (.+)$", text, re.MULTILINE)
    title = titled.group(1) if titled else ""
    found: list[str] = []
    paragraphs: list[str] = re.split(r"\n\s*\n|\n(?=\s*[-*] )", text)
    for paragraph in paragraphs:
        sentences: list[str] = re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split()))
        for sentence in sentences:
            subject = f"{sentence} {title}" if UNNAMED_SUBJECT.search(sentence) else sentence
            if not (ENDING_WORDS.search(subject) and DEPENDENT_WORDS.search(sentence)
                    and ASKING_WORDS.search(sentence)):
                continue
            if any(not cleared(sentence[:joined.start()])
                   for joined in ENDING_JOIN.finditer(sentence)):
                found.append(sentence)
    return found


def script_strings(source: str) -> list[str]:
    """Every string a script carries, an f-string's fixed parts read as one."""
    tree = ast.parse(source)
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            found.append("…".join(part.value for part in node.values
                                  if isinstance(part, ast.Constant)
                                  and isinstance(part.value, str)))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.append(node.value)
    return found


def bundled_ending_lines(plugin: Path | None = None) -> list[str]:
    """`bundled_endings` over every skill, reference and agent, and every script's strings.

    ⛔ This file alone is left out, by its exact path: its suite holds the planted sentences.
    """
    here = Path(__file__).resolve()
    root = plugin if plugin is not None else here.parent.parent
    found: list[str] = []
    for path in sorted([*root.glob("skills/**/*.md"), *root.glob("agents/*.md")]):
        found.extend(f"{path.relative_to(root)}: {sentence}"
                     for sentence in bundled_endings(path.read_text(encoding="utf-8")))
    for path in sorted(root.glob("scripts/**/*.py")):
        if path.resolve() == here:
            continue
        for value in script_strings(path.read_text(encoding="utf-8")):
            found.extend(f"{path.relative_to(root)}: {sentence}"
                         for sentence in bundled_endings(value))
    return found


# § 53 → The running change as the role found it: a step the session is refused is put to the
# person on its own, never inside a person-answered check's question (#732).
SETUP_WORDS = re.compile(
    r"\b(?:re)?start(?:ing)?\b|\b(?:bring|stand|spin)(?:ing)? (?:\w+ )?up\b|"
    r"\brebuild(?:ing)?\b|\breset(?:ting)?\b|\b(?:re)?launch(?:ing)?\b|\brepair(?:ing)?\b|"
    r"\breinstall(?:ing)?\b",
    re.IGNORECASE)
FOLDING_WORDS = re.compile(
    r"\b(?:in|inside|within|into|part of) (?:the|its|that|this|one) "
    r"(?:`[^`]+` |check'?s? )?question\b|\bfold(?:s|ed|ing)?\b|"
    r"(?P<sequence>\b(?:and|then) (?:then )?(?:check|verify|look at|confirm|answer)\b)",
    re.IGNORECASE)


def folded_steps(text: str) -> list[str]:
    """Every sentence in `text` that folds a setup step into a person-answered check's question.

    A sentence naming such a check and a setup act, with a folding phrase no negation stands
    within a few words before in its own clause -- the shape `bundled_asks` reads for the merge
    ask. Every fold in the sentence is read, so a negated one does not clear a later one; a
    sequencing phrase folds only after a setup act in the same clause.
    """
    checks = [name for name in questions(vocabulary=DONE_VOCABULARY) if name in questions()]
    found: list[str] = []
    paragraphs: list[str] = re.split(r"\n\s*\n", text)
    for paragraph in paragraphs:
        sentences: list[str] = re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split()))
        for sentence in sentences:
            if not (SETUP_WORDS.search(sentence) and any(name in sentence for name in checks)):
                continue
            for folded in FOLDING_WORDS.finditer(sentence):
                before = sentence[:folded.start()]
                clause = before[max(before.rfind(";"), before.rfind(":")) + 1:]
                if NEGATING_WORDS.search(clause):
                    continue
                if folded.start("sequence") >= 0 and not SETUP_WORDS.search(clause):
                    continue
                found.append(sentence)
                break
    return found


def folded_skill_lines() -> list[str]:
    """`folded_steps` over every skill, reference and agent file this plugin ships."""
    return _shipped_lines(folded_steps)


def _shipped_lines(probe: Callable[[str], list[str]]) -> list[str]:
    """`probe` over every skill, reference and agent file this plugin ships."""
    plugin = Path(__file__).resolve().parent.parent
    found: list[str] = []
    for path in sorted([*plugin.glob("skills/**/*.md"), *plugin.glob("agents/*.md")]):
        found.extend(f"{path.relative_to(plugin)}: {sentence}"
                     for sentence in probe(path.read_text(encoding="utf-8")))
    return found


def _sentences(text: str) -> list[str]:
    """Every sentence of `text`, paragraph by paragraph, its whitespace folded."""
    found: list[str] = []
    paragraphs: list[str] = re.split(r"\n\s*\n", text)
    for paragraph in paragraphs:
        sentences: list[str] = re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split()))
        found.extend(sentences)
    return found


def _unnegated(sentence: str, act: re.Match[str], beside: re.Pattern[str] | None = None) -> bool:
    """No negation stands within a few words before `act` in its own clause.

    `beside` is a phrase the probe keys on that carries a negating word of its own (`no
    target`), set aside before the clause is read so it does not read as negating the act.
    """
    before = sentence[:act.start()]
    clause = before[max(before.rfind(";"), before.rfind(":"), before.rfind(","),
                        before.rfind("—")) + 1:]
    if beside is not None:
        clause = beside.sub(" ", clause)
    return not CLAUSE_NEGATING_WORDS.search(clause)


# A negation a few words before the act in its clause: wider than `NEGATING_WORDS`, since an
# act is often the object of the negated verb ("never run against a launch").
CLAUSE_NEGATING_WORDS = re.compile(
    r"\b(?:never|not|no|nor|without|nothing)\b(?:\W+\w+){0,4}\W*$", re.IGNORECASE)


# § 53's `none` arm (#818): with no try-it target, no role stands the change up for
# `human_verification`, nor at the person's request. ⚠️ A reading of prose, held by the
# self-test over the shipped skills, as `folded_steps` is.
NO_TARGET_WORDS = re.compile(
    r"\bno (?:try-it )?target\b|`try_it\.target`(?: is)? (?:`none`|unset|unstated)|"
    r"\bunder `none`|\bwith `none`|`try_it\.target: none`",
    re.IGNORECASE)
STAND_UP_WORDS = re.compile(
    r"\b(?:stand|bring|spin)(?:s|ing)? (?:(?:it|them|the|this|that|its|a|\w+'s) )?"
    r"(?:\w+ )?up\b|\blaunch(?:es|ed|ing)?\b|"
    r"\b(?:re)?start(?:s|ed|ing)? (?:(?:the|this|that|its|a|their|\w+'s) )?(?:\w+ )?"
    r"(?:stack|target|services?|containers?|change|app|application)\b|"
    r"\brun(?:s|ning)? the (?:\w+ )?(?:stack|app|application)\b",
    re.IGNORECASE)


def composed_launches(text: str) -> list[str]:
    """Every sentence in `text` that, with no try-it target, has a role stand the change up.

    A sentence stating the `none` arm and a stand-up act no negation stands within a few words
    before in its own clause (`schema.md § 53`, the `none` arm).
    """
    return [
        sentence for sentence in _sentences(text)
        if NO_TARGET_WORDS.search(sentence)
        and any(_unnegated(sentence, act, NO_TARGET_WORDS)
                for act in STAND_UP_WORDS.finditer(sentence))
    ]


def composed_launch_lines() -> list[str]:
    """`composed_launches` over every skill, reference and agent file this plugin ships."""
    return _shipped_lines(composed_launches)


# `schema.md § 10`, what a role does to what an exclusive resource covers (#818): nothing
# such a resource covers is stopped, paused or started outside a call its `claimed_by`
# matches. A sentence handing the step to the person is § 53's refused-step route, read there.
RESOURCE_ACT_WORDS = re.compile(
    r"\b(?:stop|pause|kill|restart|start|tear(?:s|ing)? down|bring(?:s|ing)? down)"
    r"(?:s|ped|ping|ed|ing)?\s+"
    r"(?:(?:the|its|this|that|a|an|every|each|any|another|other|shared|own|main|standing)\s+)"
    r"{0,4}(?:[\w'-]+\s+)?"
    r"(?:stacks?|containers?|services?|daemons?|exclusive resources?)\b",
    re.IGNORECASE)
CLAIMING_WORDS = re.compile(
    r"claimed_by|\bclaiming (?:call|command)\b|`enforce\.py held`", re.IGNORECASE)
HANDED_OVER_WORDS = re.compile(
    r"\b(?:put|handed|hand(?:s|ed)? over|given) to the person\b", re.IGNORECASE)
# Where one act ends and the next begins: a claiming call names the act in its own clause.
ACT_BOUNDARY = re.compile(r"[;:,—]|\b(?:and|then|before|after|once)\b", re.IGNORECASE)


def unclaimed_acts(text: str) -> list[str]:
    """Every sentence in `text` directing a stop, pause or start of what a resource covers
    outside a claiming call.

    Each act is read in its own clause: no negation within a few words before it, and no
    claiming call named in that clause. A claiming call beside another act claims nothing for
    this one. The one act read as a step handed over rather than taken is a gerund (`such as
    starting a stopped stack`) in a sentence putting that step to the person, which is § 53's
    refused-step route.
    """
    found: list[str] = []
    for sentence in _sentences(text):
        handed = bool(HANDED_OVER_WORDS.search(sentence))
        for act in RESOURCE_ACT_WORDS.finditer(sentence):
            if not _unnegated(sentence, act):
                continue
            if handed and act.group(0).split()[0].lower().endswith("ing"):
                continue
            ends = [m.start() for m in ACT_BOUNDARY.finditer(sentence, act.end())]
            starts = [m.end() for m in ACT_BOUNDARY.finditer(sentence, 0, act.start())]
            clause = sentence[max(starts, default=0):min(ends, default=len(sentence))]
            if not CLAIMING_WORDS.search(clause):
                found.append(sentence)
                break
    return found


def unclaimed_act_lines() -> list[str]:
    """`unclaimed_acts` over every skill, reference and agent file this plugin ships."""
    return _shipped_lines(unclaimed_acts)


def _policy_refusal(config: Reading, slug: str, number: str, head: str,
                    answer: dict[str, str]) -> str:
    """Why a record § 49's policy wrote does not allow this merge; empty where it does.

    ⛔ Held more narrowly than a person's approval, never more widely: the
    project has to state the setting the record names, the record has to carry
    the digest of the bundle it admitted on, and it covers exactly the commit
    it was written at -- `approval_covers: content` does not widen it, since the
    bundle it rests on is bound to that commit.
    """
    try:
        stated = str(config.get(MERGE_MODE_KEY) or "")
    except Exception:  # noqa: BLE001 -- a setting that cannot be read admits nothing
        stated = ""
    if stated != MERGE_MODE_POLICY:
        return (
            f"This command merges {slug}#{number}, and the answer to `{MERGE_QUESTION}` "
            f"recorded last on it was written by the merge policy (`{POLICY_BY}`) while this "
            f"project states `{MERGE_MODE_KEY}: {stated or 'nothing'}` ({POLICY_CITATION}). ⛔ "
            "A record naming a policy the project does not state approves nothing. Put the "
            "question to a person, then record their answer:"
        )
    if not POLICY_BUNDLE.search(answer.get("answer", "")):
        return (
            f"This command merges {slug}#{number}, and the merge policy's record on it names no "
            f"evidence bundle digest ({POLICY_CITATION}). ⛔ The policy admits a merge only on "
            "a bundle that holds, so a record not naming one is no admission. Run the policy's "
            "`admit` again, or put the question to a person and record their answer:"
        )
    if answer.get("at commit") != head:
        return (
            f"This command merges {slug}#{number} at {head}, and the merge policy admitted "
            f"{answer.get('at commit') or 'no commit'} ({POLICY_CITATION}). ⛔ The bundle the "
            "policy read is bound to the commit it read it at, so its record covers that commit "
            "alone. Run the policy's `admit` again at this head, or put the question to a "
            "person and record their answer:"
        )
    return ""


def _unapproved(config: Reading, slug: str, number: str, head: str, mode: str,
                asked: dict[str, str] | None, reason: str) -> Block:
    """The answer for a merge whose record was read and approves nothing it carries.

    ⛔ The one arm `prompt` reaches. A record that could not be established is
    refused before this, by the fail direction for an irreversible act: a prompt
    is a way of obtaining the answer, never a way past a record nobody could read.
    ⛔ And refused wherever the session would answer its own prompt, which is
    § 21's reading taken whole -- a prompt nobody can answer is not an ask.
    """
    if unrecorded_merge(config, slug) != UNRECORDED_PROMPT:
        return _deny(reason)
    if live.verdict_for(mode) != "ask":
        return _deny(
            f"{reason}\n⚠️ This project puts such a merge to a person at the harness's prompt, "
            f"and in the mode this session is in ({mode or 'none stated'}) no person answers "
            f"it ({PROMPT_CITATION}), so it is refused instead."
        )
    if asked is not None:
        asked.update({"slug": slug, "number": str(number), "head": head})
    return {
        "hookSpecificOutput": {
            "hookEventName": GUARD_EVENT,
            "permissionDecision": "ask",
            "permissionDecisionReason": (
                f"This command merges {slug}#{number} at {head}, and no recorded answer to "
                f"`{MERGE_QUESTION}` approves that commit. This project puts the merge to "
                f"you here instead of refusing it ({PROMPT_CITATION}): allowing this call is "
                "your answer, and it is recorded on the change once the call has run."
            ),
        }
    }


def unread_merge_guard(command: str, stop: str, cwd: str = ".",
                       git: GitRun | None = None) -> Block:
    """Refuse a merge where the project's configuration does not resolve.

    ⛔ The grammar is `merge_target`'s and `local_merge`'s and no third one, so
    what is a merge here is what is a merge where the configuration resolves. The
    repository is not supplied: nothing about the change is looked up, and only
    whether the call merges is asked. ⚠️ With no `protected` to read, a local
    merge is held only where it lands on the integration branch.
    """
    local = local_merge(command, cwd, None, git=git)
    if merge_target(command, None) is None and not (local and local["changes"]):
        return {}
    return _deny(
        "This command merges a change, and the project's configuration is there and does not "
        "resolve, so what the merge is held to could not be established. ⛔ A merge is not "
        f"undone, so it is refused rather than let through ({DIRECTION_CITATION}).{stop} "
        "Repair the configuration and re-run the merge; no other call is refused for it."
    )


# --- the run the host has already made -------------------------------------
#
# ⛔ The facet is not read here and no part of it is carried: which run mirrors a
# command, what triggers it and which paths it watches are `host.checks`, reached
# through the reader's own accessor. What this half adds is the three facts a
# facet cannot hold, each of them about one commit.


def in_command_position(call: str, wanted: str, launchers: Sequence[Block] = ()) -> bool:
    """Does this call run `wanted`, as a command rather than as text?

    ⛔ **The defect this exists for**: a predicate matching the raw
    string takes a build slot for a text search whose prose merely contains the
    build command. Where a command stands in a call is § 19's one statement of
    it, read through the parser the sibling guards read, so what a listed
    launcher runs is read here too.

    ⚠️ **A prefix and not an equality.** A flagged form of a command is that
    command, and a project that wants one of those left alone names it in
    `never_guard` -- which is read through this same function, so the longer form
    is matched there before the shorter one is matched here.

    ⛔ **§ 17's whitespace rule is not spelled again here**: both sides are cut
    into words, and runs of whitespace are gone by the time anything is compared.
    ⚠️ Only the outermost position of each segment is compared: a command behind a
    runner is not read as the mirrored one, in a project listing launchers or not.

    ⛔ **A compound `wanted` is matched segment by segment, in order and without a
    gap** (§ 18). Cut at its separators it is several commands, and a call
    running the same ones one after another is that compound: compared as one
    position it matched nothing, its own call included. ⚠️ The last of them
    keeps the prefix rule and the ones before it do not -- a flag added in the
    middle of a chain is a different chain, while one added at its end is the
    flagged form of the command the chain ends in.
    """
    stated = [_outermost(segment) for segment in position.segments(wanted)]
    if not stated or not all(stated):
        return False
    ran = [_outermost(segment) for segment in position.segments(call, launchers)]
    for start in range(len(ran) - len(stated) + 1):
        window = ran[start:start + len(stated)]
        if all(words == want for words, want in zip(window[:-1], stated[:-1])) and \
                window[-1][:len(stated[-1])] == stated[-1]:
            return True
    return False


_outermost = position.outermost


def _sets(call: str, names: list[str], forms: list[str],
          launchers: Sequence[Block] = ()) -> str | None:
    """The first of `names` this call sets for a command in `forms`, or `None` (§ 18)."""
    assigned = _assigned(call, names, forms, launchers)
    return assigned[0] if assigned is not None else None


def _assigned(call: str, names: list[str], forms: list[str],
              launchers: Sequence[Block] = ()) -> tuple[str, str] | None:
    """The first of `names` this call sets for a command in `forms`, and its value (§ 18).

    ⛔ **What the call sets for the mirrored command, and nothing else.** Two
    ways reach it: an assignment standing before that command in its own
    segment, and an `export` of the variable earlier in the same call. ⚠️ An
    assignment before another command reaches only that one, an assignment
    standing alone sets a shell variable no command is handed, and an export
    after the command or in an earlier call is not this call setting it for
    this command -- each of those is refused like any call setting nothing.
    """
    wanted = set(names)
    stated = [_outermost(segment) for form in forms for segment in position.segments(form)]
    # ⚠️ The value is the one the shell hands the command: a later export
    # replaces an earlier one, and the command's own assignment replaces both.
    exported: dict[str, str] = {}
    for segment in position.segments(call, launchers):
        words = segment[1:] if segment[:1] == ["!"] else segment
        if words[:1] == ["export"]:
            for word in words[1:]:
                name, equals, value = word.partition("=")
                if equals and name in wanted:
                    exported[name] = value
            continue
        ran = _outermost(segment)
        if not ran or not any(want and ran[:len(want)] == want for want in stated):
            continue
        for word in words:
            name, equals, value = word.partition("=")
            if not equals:
                break
            if name in wanted:
                return (name, value)
        if exported:
            return next(iter(exported.items()))
    return None


def _held_nothing(why: str, answer: str = UNESTABLISHED) -> Block:
    """The proceeding answer, naming which of § 18's values it is.

    ⛔ Never an empty answer. A guard that proceeds without saying so is a guard
    nobody can tell from one that is not installed, and the three proceeding
    answers have three different remedies. How often a session is told one is
    the caller's, at § 18's cadence.
    """
    return {"systemMessage": f"{REPORT_PREFIX} — {answer}: {why} ({ALREADY_RUN_CITATION})."}


def _this_code(root: str) -> tuple[str, bool, str | None]:
    """(the commit in the tree, whether it carries anything uncommitted, or why not).

    ⚠️ Both halves of § 2's first precondition are asked of the tree rather than
    of the host: what is unpushed is what the next read answers, a run existing
    for this commit at all.
    """
    try:
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=PROBE_TIMEOUT,
        )
        status = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True, text=True, timeout=PROBE_TIMEOUT,
        )
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return "", False, f"{type(error).__name__} while reading the commit in this tree"
    if head.returncode != 0 or not head.stdout.strip():
        return "", False, ("the commit in this tree could not be read, so no run can be "
                           "matched to it")
    return head.stdout.strip(), bool(status.stdout.strip()), None


def runs_for_commit(slug: str, head: str, root: str,
                    run: HostRunIn | None = None) -> tuple[list[Block], str | None]:
    """Every run the host made for this commit, or why they could not be read.

    ⛔ **The client's exit status is not read as the answer anywhere here.** The
    measured client exits non-zero while runs are pending and also when one has
    failed, so a guard reading it is a no-op while the host runs and a blocker
    once it has finished. What is read is the runs themselves; a non-zero exit is
    the host not answering, which proceeds.

    ⚠️ **The page is bounded and the bound errs towards proceeding**: a commit
    with more runs than this asks for may come back without the mirroring one,
    and the answer is then *nothing has run* rather than a refusal.
    """
    runner = run if run is not None else _run_host_in
    what = "which runs exist for this commit"
    try:
        code, out = runner(
            ["run", "list", "--repo", slug, "--commit", head, "--limit", "50",
             "--json", "databaseId,workflowName,status,conclusion"],
            root, ALREADY_RUN_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return [], _timed_out(what, ALREADY_RUN_TIMEOUT, READ_AGAIN)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return [], f"{type(error).__name__} while asking the host which runs exist for this commit"
    if code != 0:
        return [], _throttled(out, what, READ_AGAIN) or f"the host did not say {what}"
    try:
        parsed: object = json.loads(out or "[]")
    except json.JSONDecodeError:
        return [], "the host's answer about this commit's runs did not parse"
    return as_blocks(as_value(parsed)), None


def change_is_conflicted(slug: str, root: str,
                         run: HostRunIn | None = None) -> tuple[bool, str | None]:
    """Whether this change is one the host can run nothing for.

    ⚠️ Asked only where no run was found, which is the one state the two answers
    share a shape in: § 2 records that *no checks reported* is almost always the
    conflicted case and reads as *nothing to wait for* to anyone not told.

    ⛔ Read on both of the host's words, as the run port reads them (§ 2 → A
    change's merge state is read before its runs): either one naming the
    conflict is the conflict, and a state the host has not computed yet is
    *unestablished* -- never read as *not conflicted*, which would tell the
    reader that nothing has run when the reason is not yet known.
    """
    runner = run if run is not None else _run_host_in
    what = "whether this change conflicts with its base"
    try:
        code, out = runner(
            ["pr", "view", "--repo", slug, "--json", "mergeable,mergeStateStatus"], root,
            ALREADY_RUN_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return False, _timed_out(what, ALREADY_RUN_TIMEOUT, READ_AGAIN)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return False, f"{type(error).__name__} while asking whether this change is conflicted"
    if code != 0:
        # ⛔ A refusal for a rate limit, or any failure but the client's own *no
        # change open*, is unread and says why -- never read as *not conflicted,
        # nothing unread*, which is the answer for a branch with no change at all.
        refused = _throttled(out, what, READ_AGAIN)
        if refused:
            return False, refused
        if NO_CHANGE_OPEN in out.lower():
            # ⛔ Not an error to report: a branch with no change open on it is the
            # ordinary state this guard proceeds in, and it is the first of § 18's
            # conditions rather than a failure to establish one.
            return False, None
        said = next((line.strip() for line in out.splitlines() if line.strip()), "")
        return False, f"the host did not say {what}" + (f": {said[:SHOWN]}" if said else "")
    try:
        parsed: object = json.loads(out or "{}")
    except json.JSONDecodeError:
        return False, "the host's answer about this change did not parse"
    view = as_block(as_value(parsed))
    mergeable = str(view.get("mergeable") or "").upper()
    state = str(view.get("mergeStateStatus") or "").upper()
    if mergeable == "CONFLICTING" or state == "DIRTY":
        return True, None
    if "UNKNOWN" in (mergeable, state):
        return False, "the host has not computed yet whether this change conflicts with its base"
    return False, None


def _in_flight(entity: Block) -> bool:
    """Is the host still working on this run or job?"""
    return str(entity.get("status") or "") in IN_FLIGHT


def _how_the_run_stands(found: Block, record: Block, slug: str, root: str,
                        run: HostRunIn | None = None) -> tuple[str | None, str | None]:
    """(why this run is not one to be refused on, or None — then why that is unknown).

    ⛔ **Where the facet names a job, the job is what this is read on**, by § 2: a
    workflow concluding anything says nothing about a command whose job was
    skipped, filtered out of the run or never started, and a per-workflow reading
    reports a run on a job that never ran.

    ⛔ **§ 2's third precondition is read on a workflow-level entry too**, which is
    the defect this review reproduced: with the jobs read only where the facet
    names one, a run cancelled in the queue, skipped, or concluding neutral
    refused the local check on the strength of a run that executed nothing —
    ⚠️ **and a run cancelled in the queue is routine rather than exotic** on an
    account whose runners take one job at a time.
    """
    if str(found.get("conclusion") or "") in NOT_OPERATIONAL:
        return (
            f"the host reports {record['mirrored_by']} as {found['conclusion']} for this "
            "commit, which is a fact about where the run was made rather than about this code",
            None,
        )
    # ⛔ A run the host is still working on answers for the command without any
    # step having executed yet, and the jobs are not read for it: the time is
    # being spent now, which is the duplicate. ⚠️ Only where the entry names no
    # job — a workflow still going says nothing about whether *this command's*
    # job has started, which is the same absence rule one level down.
    if _in_flight(found) and not record.get("job"):
        return None, None
    runner = run if run is not None else _run_host_in
    what = "which jobs this commit's run executed"
    try:
        code, out = runner(
            ["run", "view", str(found.get("databaseId")), "--repo", slug, "--json", "jobs"],
            root, ALREADY_RUN_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return None, _timed_out(what, ALREADY_RUN_TIMEOUT, READ_AGAIN)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return None, f"{type(error).__name__} while reading the jobs of the run for this commit"
    if code != 0:
        return None, _throttled(out, what, READ_AGAIN) or f"the host did not say {what}"
    try:
        parsed: object = json.loads(out or "{}")
    except json.JSONDecodeError:
        return None, "the host's answer about this run's jobs did not parse"
    jobs = as_blocks(as_block(as_value(parsed)).get("jobs"))
    if record.get("job"):
        mine = [j for j in jobs if j.get("name") == record["job"]]
        if not mine:
            return (
                f"the run for this commit executed no job named `{record['job']}`, so nothing "
                "in it answers about this command",
                None,
            )
        if not _answering(mine[0]):
            return (
                f"the job `{record['job']}` executed no step for this commit, which is no "
                "answer about this command rather than an answer of any kind",
                None,
            )
        return None, None
    if not any(_answering(job) for job in jobs):
        return (
            f"the run of {record['mirrored_by']} for this commit executed no step — it was "
            "cancelled, skipped or never started — so it is no answer about this command "
            "rather than an answer of any kind",
            None,
        )
    return None, None


def _answering(entity: Block) -> bool:
    """Is this run or job something to refuse a local run on?

    ⛔ **In flight, or it executed a step.** § 2's third precondition stands apart
    from the conclusion precisely because a run can conclude having started
    nothing, and the two states it separates are the two this answers: work being
    done now, and work that was done.
    """
    return _in_flight(entity) or bool(entity.get("steps"))


def _operational(config: Reading, found: Block, root: str,
                 run: ShellRun | None = None) -> tuple[bool, str]:
    """§ 18's one condition a project may answer in place of the host.

    ⛔ Anything but the stated word proceeds, the probe's own failure included: a
    probe that cannot answer is not a host that can.
    """
    stated = config.get("already_run.operational_when")
    if not stated:
        # The host's own answer, already read beside the run's standing. Reaching
        # here means nothing it reported was a startup failure or an awaited
        # action, which is the whole of what this condition asks.
        return True, ""
    runner: ShellRun = run if run is not None else _run_in_shell
    try:
        code, out = runner(str(stated), root, PROBE_TIMEOUT)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return False, (f"{type(error).__name__} while asking this project's own probe whether "
                       "the host can run these jobs")
    if code != 0:
        return False, ("this project's `operational_when` probe exited non-zero, so whether the "
                       "host can run these jobs is unestablished")
    printed = out.strip().splitlines()[0].strip() if out.strip() else ""
    if printed != OPERATIONAL:
        return False, (f"this project's `operational_when` probe printed {printed[:40]!r} rather "
                       f"than `{OPERATIONAL}`, so the host is not reported able to run these jobs")
    return True, ""


def _run_host_in(args: list[str], root: str, timeout: int) -> tuple[int, str]:
    """The host client, run from the tree whose change is being asked about.

    ⚠️ Rooted deliberately: the client resolves which change is open from the
    branch it is standing on, and a call made wherever the hook happened to start
    would answer about another tree or about none.
    """
    proc = subprocess.run(
        ["gh", *args], cwd=str(root), capture_output=True, text=True, timeout=timeout,
    )
    # ⛔ Standard error too where the call failed: it holds the host's own line,
    # a refusal for a rate limit's and *no change open*'s alike.
    if proc.returncode != 0:
        return proc.returncode, throttle.refused_text(proc.stdout, proc.stderr)
    return proc.returncode, proc.stdout


def _call_is_in_the_root(config: Configuration, record: Block, cwd: str | None) -> bool:
    """Whether this call was made in the command root the record mirrors (§ 1).

    ⛔ The arm the facet exists for, on this side of it: two command roots'
    identically-named commands are one string, so the text cannot tell them
    apart and the directory the call was made in is what does. Buried in a
    `mirrors` as a directory flag, neither could be read at all.

    ⚠️ Three cases, which the record reduces to two branches -- and ⛔ the test
    is `runs_in` rather than the root's name, so this function names no key of
    the facet and cannot spell one differently from the reader that resolved it.
    - A root stated as a **path** carries one: the call has to have been made at
      or under it. ⛔ An unreadable or absent `cwd` does **not** match -- holding
      nothing is this guard's open direction throughout, and a refusal taken on
      a guess about where a call was made is the expensive mistake.
    - A root reached through an **invoke** form carries none: the form is in the
      call's own text, so the text match already discriminated. The directory is
      not asked about: it can be a path no checkout holds.
    - **No root at all** carries none either, which is the code root: every
      project whose commands run there, answered exactly as this guard answered
      before the facet existed.
    """
    if record.get("runs_in") is None:
        return True
    if not cwd:
        return False
    try:
        root = Path(config.code_root, str(record["runs_in"])).resolve()
        here = Path(cwd).resolve()
    except OSError:
        return False
    return here == root or root in here.parents


def already_run_guard(config: Configuration, command: str, *, host: HostRunIn | None = None,
                      probe: ShellRun | None = None,
                      environment: Mapping[str, str] | None = None,
                      code: TreeRead | None = None, cwd: str | None = None,
                      session: str | None = None, change: ChangeRead | None = None) -> Block:
    """§ 18's answer for one call, said to a session as often as the surface states.

    ⛔ **A refusal is returned every time, untouched.** What has a cadence is the
    answer that holds the call to nothing: it asks nothing of anyone, so it is
    said where it is first given and again where it changes, and otherwise the
    call proceeds with nothing said (§ 18 → How often an answer that holds the
    call to nothing is said).

    ⚠️ The two halves below in one call, for a caller nothing else answers
    beside. `_resolved_answer` takes them apart, because an arm after this one
    may refuse the call and the answer is then never sent.
    """
    answered, standing = _already_run_reading(config, command, host=host, probe=probe,
                                              environment=environment, code=code, cwd=cwd,
                                              change=change)
    return _at_its_cadence(answered, standing, session)


def _already_run_reading(config: Configuration, command: str, *, host: HostRunIn | None = None,
                         probe: ShellRun | None = None,
                         environment: Mapping[str, str] | None = None,
                         code: TreeRead | None = None,
                         cwd: str | None = None,
                         change: ChangeRead | None = None,
                         ) -> tuple[Block, tuple[str, str] | None]:
    """(§ 18's answer, and what it stands as where it has a cadence).

    What an answer stands as is two strings: what it is about, and what it says.
    ⛔ **Nothing is remembered here.** An answer is said once it is the one the
    call is answered with, and only `_at_its_cadence` records that.

    ⚠️ **About: the tree, the mirrored command and which arm answered.** One
    remembered answer per tree would be overwritten by every other mirrored
    command a session runs, and two checks run in turn would each read as
    changed on every call.

    ⚠️ **Says: the sentence and the commit.** The sentence carries the reason
    and whatever the host reported. The commit is the one the arm below read,
    and is read here for the answers given before any tree is read, so a commit
    moving is a change under every one of them.
    """
    told: dict[str, str] = {}
    answered = _already_run_answer(config, command, host=host, probe=probe,
                                   environment=environment, code=code, cwd=cwd, told=told,
                                   change=change)
    said = answered.get("systemMessage")
    if answered.get("hookSpecificOutput") or not said:
        return answered, None
    head = told.get("head")
    try:
        if head is None:
            head = (code if code is not None else _this_code)(config.code_root)[0]
        tree = str(Path(config.code_root).resolve())
    except Exception:  # noqa: BLE001 -- an answer nothing can key is said every time
        return answered, None
    about = "\x00".join(("already_run", tree, told.get("mirrors", ""), told.get("arm", "")))
    return answered, (about, f"{said}\x00{head}")


def _at_its_cadence(answered: Block, standing: tuple[str, str] | None,
                    session: str | None) -> Block:
    """The answer where it is news to this session, and nothing where it was last said.

    ⚠️ A caller naming no session is answered every time, there being nothing to
    key what was said on, and a store that cannot be reached is spoken past.
    """
    if standing is None or not (session or "").strip():
        return answered
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        anew = reader.said_anew(str(session), standing[0], standing[1])
    except Exception:  # noqa: BLE001 -- an unreachable store is spoken past
        return answered
    if not anew:
        return {}
    return {"systemMessage": f"{answered['systemMessage']} Said once while it stands, and again "
                             f"when it changes ({HELD_NOTHING_CADENCE_CITATION})."}


def _already_run_answer(config: Configuration, command: str, *, host: HostRunIn | None = None,
                        probe: ShellRun | None = None,
                        environment: Mapping[str, str] | None = None,
                        code: TreeRead | None = None, cwd: str | None = None,
                        told: dict[str, str] | None = None,
                        change: ChangeRead | None = None) -> Block:
    """Refuse a local run of a command the host's own runs have made or will make.

    ⛔ **Nothing is read here that the facet already states.** Which run mirrors
    the command is `host.checks`, read through the shared reader's accessor, and
    the keying is the workflow's name — never a job's, which is the measured
    defect § 2 records. What this arm adds is the three per-commit facts no facet
    can carry: a run exists for this commit, it executed steps, and it is
    operational.

    ⛔ **And where no run exists for the code in hand, whether one will.** A tree
    carrying edits, a commit not pushed and a pushed commit whose run the host has
    not created are each read against the workflow's own triggers and path
    filters, on the change this tree is pushed as: a workflow reaching it answers
    for the command once the code is pushed, so the call is refused with that
    remedy (§ 18's *the host's to run*). Read on the runs alone, every edit opened
    the guard again — the measured defect this reading closes.

    ⚠️ **How that run concluded is deliberately not read**, by § 18: a red run has
    spent the time and answered, and what releases the call afterwards is the work
    itself, pushed — which the host then runs.

    ⛔ **The call is matched against the command *as its root runs it*, and in
    that root** (§ 1). A command resolved through an `invoke` form is a different
    string from the one the project wrote, so matching the written form would
    never recognise the call; and two package roots' identically-named commands
    are the same string, so matching text alone refuses a run on the strength of
    a host run made somewhere else.

    ⚠️ `told` is handed back what the answer was read on, for the caller keeping
    § 18's cadence: the workflows mirroring the command, the commit where one
    was read, and which arm took the call out of the guard where one did.
    """
    noted = told if told is not None else {}
    stated = config.get("already_run.never_guard")
    if stated is None:
        # The reader refuses a configuration that states no list, so reaching this
        # means the guard is running against one nothing validated. Holding
        # nothing is the open direction, which is this guard's throughout.
        return {}
    launchers = position.launchers_of(config)
    records = [
        record for record in config.mirrors()
        if record.get("runs_normalised")
        and any(in_command_position(command, form, launchers) for form in _forms(record))
        and _call_is_in_the_root(config, record, cwd)
    ]
    if not records:
        # ⛔ The silent arm, and the one every call in every project takes: a
        # command no entry mirrors is § 17's complement, and `checks: []` reaches
        # here with nothing to match at all.
        return {}
    # ⛔ **Every record mirroring this command, never the first or the longest.**
    # § 2 ranks across a command two entries mirror and makes `reached` outrank
    # the rest, for the stated reason that a run reaching this change exists —
    # and the reproduction here was the mirror image: with one record read, a
    # command mirrored twice reported *nothing has run* and named a workflow that
    # was not the one the host had run.
    # ⚠️ On the string that was **matched**, which is the command as its root
    # runs it: sorted on the written form, a form-resolved record would be
    # ordered by a string this call never contained.
    records.sort(key=lambda r: -len(as_text(r["runs_normalised"])))
    local = config.local_tests()
    held_to = [record for record in records
               if not _runs_locally(config, record, command, launchers, cwd, local)]
    if not held_to:
        noted["mirrors"] = "\x00".join(sorted(str(record["workflow"]) for record in records))
        noted["arm"] = "local_tests"
        return {"systemMessage": (
            f"{REPORT_PREFIX}: this is a command § 31 names for a session's own machine, so it "
            f"was not held to the host's runs ({LOCAL_TESTS_CITATION}). "
            f"`{LOCAL_TESTS_CARRIER} run` tells it the change and keeps the record.")}
    records = held_to
    noted["mirrors"] = "\x00".join(sorted(str(record["workflow"]) for record in records))
    exempt = next(
        (entry for entry in as_list(stated)
         if isinstance(entry, str) and in_command_position(command, entry, launchers)),
        None,
    )
    if exempt is not None:
        noted["arm"] = "never_guard"
        return {"systemMessage": (
            f"{REPORT_PREFIX}: `{exempt}` is one of this project's `never_guard` commands, so "
            f"this call was not held to them ({GUARDED_CITATION})."
        )}
    setting = _sets(
        command, as_texts(config.get("already_run.unguarded_when_set")),
        [form for record in records for form in _forms(record)],
        launchers,
    )
    if setting is not None:
        # ⛔ The name and never its value, in the report as in the configuration:
        # what the call set it to is the project's own database or account, and
        # § 14 keeps a value out of anything this guard writes.
        noted["arm"] = "unguarded_when_set"
        return {"systemMessage": (
            f"{REPORT_PREFIX}: this call sets `{setting}`, one of this project's "
            f"`unguarded_when_set` variables, so it was not held to the host's runs "
            f"({GUARDED_CITATION})."
        )}
    held = environment if environment is not None else os.environ
    escape = config.get("already_run.escape")
    # What the escape was set to where § 18 does not admit it, named in the
    # refusal so the session reads why it did not stand the call down.
    declined = ""
    if escape:
        # ⛔ The value is the reason, so a variable set to nothing is not an
        # escape: a blank why would stand every refusal down for whoever exported
        # it once and forgot. ⛔ And the reason is one of § 18's own kinds, never
        # any sentence: an escape honoured whatever it said was set to "the tree
        # changed" on every call, which is the state the guard refuses in.
        # ⛔ What the call itself sets for the mirrored command first, by the
        # reading `unguarded_when_set` takes: a hook runs in the harness's
        # environment, so an assignment the call writes reaches it only as
        # text, and reading the environment alone refused every inline probe
        # (#784). The environment still answers where the call sets nothing.
        inline = _assigned(command, [str(escape)],
                           [form for record in records for form in _forms(record)],
                           launchers)
        why = (inline[1] if inline is not None
               else str(held.get(str(escape)) or "")).strip()
        kind, colon, given = why.partition(":")
        if colon and kind.strip() in ESCAPE_KINDS and given.strip():
            noted["arm"] = "escape"
            return {"systemMessage": (
                f"{REPORT_PREFIX}: stood down by `{escape}` — {why} ({GUARDED_CITATION})."
            )}
        if why:
            declined = (
                f" `{escape}` is set to “{why}”, which is not a reason § 18 admits, so it "
                f"stood nothing down ({GUARDED_CITATION})."
            )
    slug = _slug(config)
    if not slug:
        return _held_nothing(
            "this project's configuration names no repository, so the host cannot be asked "
            "which runs exist for this commit"
        )
    root = config.code_root
    head, dirty, unread = (code if code is not None else _this_code)(root)
    noted["head"] = head
    if unread:
        return _held_nothing(unread)
    here = _the_local_passes(config, records, command, launchers)
    if dirty and here is not None:
        return here
    if dirty:
        # § 2's first precondition, read for the opposite act: an edit the host
        # never received is an edit no run answered about yet. ⛔ Whether one will
        # is the change's, read off the facet without asking the host: a workflow
        # reaching the change answers for the edit once it is pushed, so the local
        # run is a duplicate of a run that is one push away.
        return _the_hosts_to_run(
            config, records, command, launchers,
            "this tree carries changes the host has not seen",
            change, declined,
        )
    runs, unread = runs_for_commit(slug, head, root, run=host)
    green_here = here if here is not None and here.get("hookSpecificOutput") else None
    if unread:
        return green_here or _held_nothing(unread)
    answered = [
        (record, *_record_answer(record, runs, slug, root, config, host=host, probe=probe))
        for record in records
    ]
    # ⛔ § 2's ranking, applied here rather than re-derived: a run that reaches
    # this change exists, so what a sibling entry could not say does not unmake
    # it. The first record answering `already run` is the one refused on.
    refusing = next((a for a in answered if a[1] == ALREADY_RUN), None)
    if refusing is not None:
        record, _answer, why = refusing
        return _deny(
            f"{REPORT_PREFIX} — {ALREADY_RUN}: {why}, {head[:12]} ({ALREADY_RUN_CITATION}). "
            f"⛔ Its conclusion is not what is read here — the run exists for this code and "
            f"did not conclude without executing one, so running "
            f"`{_ran(record, command, launchers)}`{_where(record)} locally spends the time a "
            f"second time and holds whatever place the call puts at stake. Read that run "
            f"through the runs port's `settle`; a red one is answered by an edit, pushed."
            f"{_locally(record, local)}{_admitted(config)}{declined}"
        )
    # ⛔ A record the host has made no run of for this commit is read on the change,
    # as an edited tree is, and **before the host is asked whether the change is
    # conflicted**: a commit not pushed, a change not opened and a run not created
    # yet are each one step short of the run that answers for the command, and a
    # merge state the host has not computed — the ordinary state just after a push —
    # is not a reason to run it here. A conflicted change is named in the refusal,
    # since `settle` reports it once the push is made. Measured by review: asked in
    # the other order, an uncomputed merge state let every such call through.
    if green_here is not None:
        return green_here
    unrun = [a[0] for a in answered if a[1] == NO_RUN_YET]
    if unrun and here is not None:
        return here
    if unrun:
        refused = _the_hosts_to_run(
            config, unrun, command, launchers,
            f"the host has made no run of {_names(unrun)} for {head[:12]} yet",
            change, declined,
        )
        if refused.get("hookSpecificOutput"):
            return refused
    # ⛔ The conflict is asked about only once nothing has a run, which is the one
    # state the two answers share a shape in — and asked once for the call rather
    # than once per record.
    if all(a[1] in (NOTHING_HAS_RUN, NO_RUN_YET) for a in answered):
        conflicted, unread = change_is_conflicted(slug, root, run=host)
        if conflicted:
            return _held_nothing(
                "this change is conflicted, so the host produces no run for it at all — "
                f"{answered[0][0]['mirrored_by']} has nothing to report until that is "
                "resolved, and a local run answers nothing that can land",
                answer=NOTHING_CAN_RUN,
            )
        if unread:
            return _held_nothing(
                f"no run answering for this command exists for this commit, and whether that "
                f"is because the change is conflicted could not be established: {unread}",
            )
    # ⚠️ Every record is reported and not only the one that decided it, the way
    # the facet's own consumer reports each run it read.
    worst = next(a for a in answered if a[1] == UNESTABLISHED) if any(
        a[1] == UNESTABLISHED for a in answered
    ) else answered[0]
    return _held_nothing(
        "; ".join(why for _record, _answer, why in answered),
        answer=NOTHING_HAS_RUN if worst[1] == NO_RUN_YET else worst[1],
    )


def _runs_checks_locally(config: Reading) -> bool:
    return isinstance(config, Config) and config.run_checks_locally()


def _runner_command(config: Configuration, *rest: str) -> str:
    here = Path(__file__).resolve().parent / "local_checks.py"
    return " ".join([f'python3 "{here}"', "--skills-root",
                     f'"{Path(config.skills_root).resolve()}"', *rest])


def _the_local_passes(config: Configuration, records: list[Block], command: str,
                      launchers: list[Block]) -> Block | None:
    if not _runs_checks_locally(config) or not isinstance(config, Config):
        return None
    import ledger  # noqa: PLC0415
    import local_checks  # noqa: PLC0415

    here = [record for record in records if local_checks.left_out(config, record) is None]
    if not here:
        return None
    try:
        root = ledger.top(config.code_root)
        binding = ledger.binding(root, ledger.config_digest(config))
        kept = as_block(local_checks.load_record(
            local_checks.record_path(config, root, binding), binding).get("checks"))
    except (ledger.Unreadable, local_checks.Unreadable, OSError) as error:
        return _held_nothing(f"what this machine has already checked could not be read: {error}")
    for record in here:
        result = as_block(kept.get(local_checks.key_of(record)))
        if result.get("state") == local_checks.PASSED:
            return _deny(
                f"{REPORT_PREFIX} — {ALREADY_GREEN_HERE}: "
                f"`{_ran(record, command, launchers)}`{_where(record)} passed on this machine in "
                f"{result.get('seconds')} s on exactly this content ({LOCAL_PASS_CITATION}). ⛔ It "
                f"would show the same again. Go on: commit and push, or edit first.")
    return {}


MOVING_VERBS = {"commit", "merge", "cherry-pick", "revert", "rebase", "am", "pull", "reset",
                "checkout", "switch"}


def _moves_the_head(verb: str, rest: list[str]) -> bool:
    if verb not in ("reset", "checkout"):
        return verb in MOVING_VERBS
    before_paths = rest[:rest.index("--")] if "--" in rest else rest
    named = [word for word in before_paths if word == "-" or not word.startswith("-")]
    return any(word != "HEAD" for word in named) and not (
        verb == "checkout" and "--" in rest)


def _moved_before_it_pushes(command: str) -> str | None:
    written: str | None = None
    for segment in position.segments(command):
        for token, args in position.command_chain(segment):
            if os.path.basename(token) != "git":
                continue
            index = 0
            while index < len(args) and args[index].startswith("-"):
                index += 2 if args[index] == "-C" or args[index] in GIT_VALUE_FLAGS else 1
            verb = args[index] if index < len(args) else ""
            if verb == PUSH and written is not None:
                return written
            if _moves_the_head(verb, args[index + 1:]):
                written = verb
            break
    return None


def _configuration_pushed(config: Config, directory: str, git: GitRun) -> Config | None:
    read = ["rev-parse", "--show-toplevel"]
    code, pushed = git(directory, read)
    here, stood = git(config.code_root, read)
    if code == 0 and here == 0 and os.path.realpath(pushed.strip()) == os.path.realpath(
            stood.strip()):
        return config
    if not _states_a_configuration(directory):
        return None
    loaded, _stop = _read(directory)
    if loaded is None:
        return None
    standing, _stop = _standing_in(loaded, directory)
    return standing if isinstance(standing, Config) else None


def local_pass_guard(config: Configuration, command: str, cwd: str, *,
                     git: GitRun | None = None) -> Block:
    if not isinstance(config, Config):
        return {}
    import ledger  # noqa: PLC0415
    import local_checks  # noqa: PLC0415

    runner = git if git is not None else _run_git
    for push in pushes(command, cwd, git=runner):
        directory, remote = push["dir"], push["remote"]
        code, _top = runner(directory, ["rev-parse", "--show-toplevel"])
        if code != 0 and _runs_checks_locally(config) and config.defined_runs():
            return _deny(
                f"This command pushes from `{directory}`, which could not be read as a git tree, "
                f"so neither the commit it carries nor what its checks showed is known. ⛔ A push "
                f"publishes, so it is refused unread ({UNCHECKED_PUSH_CITATION}). Write the "
                f"directory out in full, with no variable in it.")
        owner = _configuration_pushed(config, directory, runner)
        if owner is None or not _runs_checks_locally(owner) or not owner.defined_runs():
            continue
        for source, branch, _plus in push["updates"]:
            if _a_tag(directory, source, runner):
                continue
            verb = _moved_before_it_pushes(command)
            if verb is not None:
                return _deny(
                    f"This command runs `git {verb}` and pushes `{branch}` in one call, so which "
                    f"commit it would push is not settled yet and no check of it can be read "
                    f"({UNCHECKED_PUSH_CITATION}). Make it two calls: `git {verb}` first, then "
                    f"`{_runner_command(owner, 'run')}`, then the push.")
            code, commit = runner(directory, ["rev-parse", "--verify", "-q",
                                              f"{source or 'HEAD'}^{{commit}}"])
            commit = commit.strip()
            if code != 0 or not commit:
                return _deny(
                    f"This command pushes `{branch}`, and which commit it carries could not be "
                    f"read. ⛔ A push publishes, so it is refused unread "
                    f"({UNCHECKED_PUSH_CITATION}).")
            code, _held = runner(directory, ["merge-base", "--is-ancestor", commit,
                                             f"refs/remotes/{remote}/{branch}"])
            if code == 0:
                continue
            try:
                root = ledger.top(directory)
                answer = local_checks.read_at(owner, root, commit, branch,
                                              timeout=ALREADY_RUN_TIMEOUT)
            except (ledger.Unreadable, local_checks.Unreadable, OSError) as error:
                return _deny(
                    f"This command pushes `{branch}`, and what its checks showed on this machine "
                    f"could not be read: {error} ⛔ A push publishes, so it is refused unread "
                    f"({UNCHECKED_PUSH_CITATION}).")
            if not answer["changes"] or local_checks.status_of(answer) == 0:
                continue
            runs = ["run", "--root", f'"{root}"']
            said = "\n".join(f"- {line}" for line in local_checks.report(answer)[1:])
            code, stands_on = runner(directory, ["symbolic-ref", "--short", "-q", "HEAD"])
            if code != 0 or stands_on.strip() != branch:
                runs += ["--branch", branch]
            code, checked_out = runner(directory, ["rev-parse", "HEAD"])
            first = ("" if code == 0 and checked_out.strip() == commit
                     else f"check {commit[:12]} out, ")
            return _deny(
                f"This command pushes {commit[:12]} to `{branch}`, and not every check that push "
                f"starts has passed on this machine for that commit ({UNCHECKED_PUSH_CITATION}):\n"
                f"{said}\nFix what failed and commit it, then {first}run "
                f"`{_runner_command(owner, *runs)}` in the "
                f"background and push once it ends with 0. A failure this machine causes and the "
                f"change does not is answered by the same command's `excuse --check <workflow>`.")
    return {}


PUSH_READ_SECONDS = 25
PUSH_READ_LIMIT = 32 * 1024 * 1024
COMMIT_MARK = "\x01commit\x01"


def _published(directory: str, remote: str, git: GitRun) -> list[str]:
    def plain(address: str) -> str:
        return "/".join(re.split(r"[/:]", address.strip().rstrip("/").removesuffix(".git"))[-2:])

    code, listed = git(directory, ["remote"])
    names = listed.split() if code == 0 else []
    if remote not in names:
        same = []
        for name in names:
            code, address = git(directory, ["remote", "get-url", name])
            if code == 0 and plain(address) == plain(remote):
                same.append(name)
        names = same
    else:
        names = [remote]
    return ["--not", *(f"--remotes={name}" for name in names)] if names else []


def _added(hunk: str, reading: leads.Reading) -> list[str]:
    import leads  # noqa: PLC0415

    found: list[str] = []
    paragraph: list[str] = []
    for line in [*hunk.splitlines(), " "]:
        if line[:1] not in ("+", " ") or line.startswith("+++ "):
            continue
        if line[1:].strip():
            paragraph.append(line)
            continue
        added = [one[1:] for one in paragraph if one[0] == "+"]
        found += leads.blocks("\n".join(added))
        prose = [one for one in paragraph if not one[1:].lstrip().startswith("|")]
        around = "\n".join(one[1:] for one in prose if one[0] == " ")
        if around and len(around.splitlines()) < len(prose) and not leads.held(
                [around], reading).names:
            found.append("\n".join(one[1:] for one in prose))
        paragraph = []
    return found


def _carried_by(directory: str, remote: str, sources: Sequence[str], reading: leads.Reading,
                git: GitRun) -> list[str] | None:
    with tempfile.TemporaryFile() as out:
        try:
            done = subprocess.run(
                ["git", "-C", directory, "log", "-p", "--no-color", "--no-ext-diff", "--text",
                 "--unified=3", "--diff-merges=remerge", f"--format={COMMIT_MARK}%B%x02", *sources,
                 *_published(directory, remote, git)],
                stdout=out, stderr=subprocess.DEVNULL, timeout=PUSH_READ_SECONDS, check=False)
        except (OSError, subprocess.SubprocessError):
            return None
        if done.returncode != 0 or out.tell() > PUSH_READ_LIMIT:
            return None
        out.seek(0)
        said = out.read().decode("utf-8", "replace")
    found: list[str] = []
    marks = re.compile(r"^(?:@@.*|diff --git .*)$", re.MULTILINE)
    for one in said.split(COMMIT_MARK)[1:]:
        message, _, difference = one.partition("\x02")
        found.append(message)
        for hunk in marks.sub(COMMIT_MARK, difference).split(COMMIT_MARK):
            found += _added(hunk, reading)
    return found


def private_push_guard(command: str, cwd: str, *, git: GitRun | None = None) -> Block:
    import boundary  # noqa: PLC0415
    import leads  # noqa: PLC0415

    runner = git if git is not None else _run_git
    reading: leads.Reading | None = None
    for push in pushes(command, cwd, git=runner, every_reference=True):
        code, top = runner(push["dir"], ["rev-parse", "--show-toplevel"])
        code_url, url = runner(push["dir"], ["remote", "get-url", push["remote"]])
        own = boundary.toolkit_repository().casefold()
        address = (url if code_url == 0 else push["remote"]).strip().removesuffix(".git").casefold()
        if not (code == 0 and boundary.is_mjolnir(boundary.side_of_root(top))
                or own and address.replace(":", "/").endswith("/" + own)):
            continue
        reading = reading if reading is not None else leads.read()
        if reading.unread and not reading.leads:
            return _deny(f"This push is refused. "
                         f"{leads.refusal(leads.Held(unread=reading.unread), True)}")
        if not reading.leads and not reading.foreign:
            continue
        sources = [source or "HEAD" for source, _branch, _plus in push["updates"]]
        texts = _carried_by(push["dir"], push["remote"], sources, reading, runner) if sources else []
        if texts is None:
            return _deny(
                f"What this push carries could not be read whole, and a figure kept privately from "
                f"another project may be in it, so it is refused unread ({leads.CITATION}).")
        why = leads.refusal(leads.held(texts, reading), True)
        if why:
            return _deny(f"A commit this push carries is refused, in its message or in the lines it "
                         f"adds. {why} A later commit that removes it does not: rewrite the commit "
                         "that added it, which is not pushed yet.")
    return {}


def _segments_of(text: str, launchers: Sequence[Block] = ()) -> list[list[str]]:
    return [_outermost(segment) for segment in position.segments(text, launchers)]


def _runs_locally(config: Configuration, record: Block, command: str,
                  launchers: Sequence[Block], cwd: str | None, local: Block) -> bool:
    calls = position.marked_calls(command)
    if any(position.nested(call)[1] for call in calls):
        return False
    exact: list[list[list[str]]] = []
    for suite in as_blocks(local.get("suites")):
        for admitted in as_blocks(suite.get("admits")):
            if not _call_is_in_the_root(config, admitted, cwd):
                continue
            exact.extend(_segments_of(position.marked_calls(form)[0])
                         for form in _forms(admitted))
    ran = [segment for call in calls for segment in _segments_of(call, launchers)]
    covered: set[int] = set()
    for form in exact:
        for start in range(len(ran) - len(form) + 1):
            if form and ran[start:start + len(form)] == form:
                covered.update(range(start, start + len(form)))
    if not covered:
        return False
    for wanted in (_segments_of(position.marked_calls(form)[0]) for form in _forms(record)):
        if not wanted:
            continue
        for start in range(len(ran) - len(wanted) + 1):
            window = ran[start:start + len(wanted)]
            matched = window[:-1] == wanted[:-1] and \
                window[-1][:len(wanted[-1])] == wanted[-1]
            if matched and not covered.issuperset(range(start, start + len(wanted))):
                return False
    return True


def _locally(record: Block, local: Block) -> str:
    for suite in as_blocks(local.get("suites")):
        admitted = as_blocks(suite.get("admits"))
        if not admitted or suite.get("workflow") != record.get("workflow"):
            continue
        named = " or ".join(f"`{as_text(one.get('runs'))}`" for one in admitted)
        return (f" Of that suite a session runs {named} on its own machine, exactly as "
                f"written ({LOCAL_TESTS_CITATION})"
                + ("." if suite.get("before_push") else
                   "; `test_tiers.full_suite_locally` admits the whole of it."))
    return ""


def _names(records: list[Block]) -> str:
    """The workflows these records name, as a refusal says them."""
    return ", ".join(sorted({str(record["mirrored_by"]) for record in records}))


def _where(record: Block) -> str:
    """The command root a record's command runs in, said where there is one.

    ⚠️ With command roots configured, the same written form belongs to another
    root whose run has not happened, so a refusal naming no root names the wrong
    one half the time.
    """
    return (f" in the `{record['command_root']}` command root"
            if record.get("command_root") else "")


def _ran(record: Block, command: str, launchers: list[Block]) -> str:
    """The command that would **run**, which is what a refusal names.

    ⚠️ Where the call is one of the command's § 2 parts, the part is what would run
    and is named, with the command whose run answers for it: the whole command is a
    string this call never contained.
    """
    ran = str(record["runs"])
    if not in_command_position(command, as_text(record["runs_normalised"]), launchers):
        part = next((p for p in as_texts(record.get("parts_run"))
                     if in_command_position(command, p, launchers)), None)
        if part is not None:
            ran = f"{part}`, a part of `{record['runs']}"
    return ran


def _admitted(config: Reading) -> str:
    """The escape's admitted reasons, said in a refusal where the project states one.

    ⛔ The remedy is named as something somebody can do, by § 7, and the escape
    is named with the only values that stand it down: a refusal naming the
    variable alone invites any reason, which is the measured defect.
    """
    escape = config.get("already_run.escape")
    if not escape:
        return ""
    kinds = " or ".join(f"`{escape}=\"{kind}: <{what}>\"`"
                        for kind, what in ESCAPE_KINDS.items())
    return (f" A local run is admitted only as {kinds} ({GUARDED_CITATION}).")


def _the_hosts_to_run(config: Configuration, records: list[Block], command: str,
                      launchers: list[Block], state: str, change: ChangeRead | None,
                      declined: str) -> Block:
    """Refuse where a run mirroring the command reaches the change this tree is pushed as.

    The answer for a command no run exists for yet (§ 18's *the host's to run*).
    ⛔ **Read off the facet and the tree, never off the host**: which workflows
    reach the change is § 2's triggers and path filters against the change's own
    event, base and paths, and those are the tree's until it is pushed.

    ⚠️ Where no record reaches the change, the call proceeds with what each record
    answered: a trigger that does not fire and a path filter that excludes the
    change are *nothing has run*, the host never running anything for it, and a
    change that could not be read is *unestablished* — the guard's open direction.
    """
    import host_checks  # noqa: PLC0415 -- read only where a mirrored call has no run

    branch, base, paths, unread = (change if change is not None else _this_change)(
        config.code_root)
    if unread:
        return _held_nothing(
            f"{state}, and whether a run mirroring this command reaches the change it is "
            f"pushed as could not be established: {unread}"
        )
    shown = " or ".join(f"`{event} -> {ref}`"
                        for event, ref, _kinds in host_checks.push_events(branch, base))
    reached: list[Block] = []
    elsewhere: list[dict[str, str]] = []
    for record in records:
        answer = host_checks.pushed(record, branch, base, paths)
        if answer["answer"] == host_checks.REACHED:
            reached.append(record)
        else:
            elsewhere.append(answer)
    if reached:
        record = reached[0]
        return _deny(
            f"{REPORT_PREFIX} — {THE_HOSTS_TO_RUN}: {state}, and {_names(reached)} reaches "
            f"the change it is pushed as ({shown}) ({ALREADY_RUN_CITATION}). "
            f"⛔ The host answers for `{_ran(record, command, launchers)}`{_where(record)} "
            f"once the code is pushed, so a local run of it is the same command on the same "
            f"code run twice. Commit, push — opening the change where there is none — and "
            f"read the run through the runs port's `settle`; a conflicted change gets no run "
            f"until its base is merged in, which `settle` reports."
            f"{_locally(record, config.local_tests())}{_admitted(config)}{declined}"
        )
    unknown = [a for a in elsewhere
               if a["answer"] in (host_checks.NO_ANSWER, host_checks.UNREADABLE)]
    return _held_nothing(
        f"{state}, and no run mirroring this command reaches the change it is pushed as "
        f"({shown}): " + "; ".join(a["because"] for a in elsewhere),
        answer=UNESTABLISHED if unknown else NOTHING_HAS_RUN,
    )


def _this_change(root: str) -> tuple[str, str, list[str], str | None]:
    """(the branch, its base, every path, or why not) of the change this tree is pushed as.

    ⛔ **The claim carrier's one derivation of it** (§ 10), which § 31's local tests are
    told too. Which events a push of the branch produces is the guard's to derive from it.
    """
    carrier = _claim()
    if carrier is None:
        return "", "", [], (
            f"the claim carrier could not be loaded from {Path(__file__).resolve().parent}, "
            "so the base this tree is pushed against could not be derived")
    return carrier.change_in(root, REMOTE, timeout=ALREADY_RUN_TIMEOUT)


def _forms(record: Block) -> list[str]:
    """The command a mirror record answers for as its root runs it, then each of its parts."""
    return [as_text(record["runs_normalised"]), *as_texts(record.get("parts_run"))]


def _record_answer(record: Block, runs: list[Block], slug: str, root: str, config: Reading,
                   host: HostRunIn | None = None,
                   probe: ShellRun | None = None) -> tuple[str, str]:
    """§ 18's answer for one record of the facet, and what decided it.

    ⚠️ **The workflow's name and never a job's**, which is § 2's keying rule: two
    unrelated workflows named their job identically, and a job-keyed reading
    refused a build on a check that only validated a title. ⚠️ **The first of
    several runs is the newest**, the host listing them that way, and a re-run is
    the answer that stands — the same reading § 11 gives every artifact.
    """
    mine = [r for r in runs if r.get("workflowName") == record["workflow"]]
    if not mine:
        return NO_RUN_YET, (
            f"the host has made no run of {record['mirrored_by']} for this commit"
        )
    standing, unread = _how_the_run_stands(mine[0], record, slug, root, run=host)
    if unread:
        return UNESTABLISHED, unread
    if standing:
        return NOTHING_HAS_RUN, standing
    operational, why = _operational(config, mine[0], root, run=probe)
    if not operational:
        return UNESTABLISHED, why
    state = mine[0].get("conclusion") or mine[0].get("status") or "unreported"
    return ALREADY_RUN, f"{record['mirrored_by']} reports {state} for this commit"


def _at_its_cap(entry: Block, store: Path, session: str, standing: int, cap: int,
                counted: int, differing: list[str], unknown: dict[Path, str],
                now: float) -> str:
    """One resource whose cap refused a call, as the refusal names it."""
    leases = live_leases(store, now)
    whys = sorted({
        unknown[held] for held, lease in leases
        if held in unknown and lease.get("resource") == _resource(entry)
    })
    ahead = _ahead(_tickets(entry, store, now), session, _whose(entry)) if _lined(entry) else 0
    return (
        f"{entry.get('name')} is at its cap of {cap}, with {standing} held"
        + (f" and {ahead} waiting ahead of this call" if ahead else "")
        + _who_holds(entry, store, session, now)
        + (f" ({_reported(entry, counted, leases)})"
           if entry.get("probe_reaches") == "project" and _sharing(entry) else "")
        + "".join(f"; {line}" for line in differing)
        + (f" ({'; '.join(whys)}, so a backgrounded holder's place counts until it "
           "expires)" if whys else "")
    )


def _launched_locally(loaded: Reading, command: str, cwd: str) -> list[str]:
    if not isinstance(loaded, Config):
        return []
    launchers = position.launchers_of(loaded)
    running: set[str] = set()
    at = cwd
    for segment in position.segments(command, launchers):
        for called, arguments in position.command_chain(segment, launchers):
            words = [called, *arguments]
            if os.path.basename(called).startswith("python"):
                words = words[1:]
            carrier = os.path.basename(words[0]) if words else ""
            if carrier in (LOCAL_TESTS_CARRIER, SCENARIOS_CARRIER, RELEASE_RUNS_CARRIER) \
                    and "run" in words[1:]:
                running.add(carrier)
                for place, word in enumerate(words):
                    if word.startswith("--root="):
                        at = os.path.join(cwd, word.partition("=")[2])
                    elif word == "--root" and place + 1 < len(words):
                        at = os.path.join(cwd, words[place + 1])
    if not running:
        return []
    try:
        addressed = [loaded.standing_in(at)]
    except Exception as error:  # noqa: BLE001 -- only the reader's refusal is answered here
        if type(error).__name__ != "ConfigError":
            raise
        addressed = list(loaded.views.values())
    launched: list[str] = []
    for view in addressed:
        starts: list[str] = []
        if LOCAL_TESTS_CARRIER in running:
            starts.extend(as_text(one.get("runs"))
                          for suite in as_blocks(view.local_tests().get("suites"))
                          for one in as_blocks(suite.get("runs")))
        if SCENARIOS_CARRIER in running:
            starts.extend(_scenarios_start(view))
        if RELEASE_RUNS_CARRIER in running:
            starts.extend(_release_starts(view))
        launched.extend(one for one in dict.fromkeys(starts, True) if one and one not in launched)
    return launched


def _release_starts(view: Config) -> list[str]:
    suites = as_blocks(view.release_suites().get("suites"))
    starts = [as_text(one.get(key)) for one in suites for key in ("invalidate", "runs")]
    driven = [one for one in suites if one.get("kind") == RELEASE_END_TO_END]
    return [*starts, *_starts_of(view, driven)]


def _scenarios_start(view: Config) -> list[str]:
    return _starts_of(view, as_blocks(view.end_to_end().get("suites")))


def _starts_of(view: Config, suites: list[Block]) -> list[str]:
    starts = [as_text(as_block(one.get("named")).get("command")) or as_text(one.get("command"))
              for one in suites]
    copy = try_it.target(view)
    if copy is not None and any(one.get(STARTS_COPY) is not True for one in suites):
        starts.extend(as_text(one.get("command")) for one in as_blocks(view.get("deploy"))
                      if one.get("name") == copy)
    return starts


def capacity_guard(config: Reading, command: str, session: str, cwd: str, background: bool,
                   *, now: float, store: Path | None = None,
                   probe: ShellRun | None = None, asks_by: float | None = None,
                   call: str = "", transcript: str = "", agent: str = "",
                   carried: Sequence[str] = ()) -> Block:
    """Hold a place on whatever this call puts at stake, or refuse the call.

    `asks_by` is the moment on the monotonic clock after which nothing more is asked,
    read only where a resource the call reaches states `room`.

    ⛔ Every refusal the arm above can make has already been made, which is the
    ordering the surface's own table implies and the measured leak it closes: a
    place taken by a call that is then denied is a place nothing releases, because
    a call refused before it runs reaches no event at all.
    """
    stated = resources_here(config)
    if not stated:
        return {}
    where = store if store is not None else store_for(config.skills_root)
    launchers = position.launchers_of(config)
    refusals: list[str] = []
    roomless: list[str] = []
    notes: list[str] = []
    undo: list[Callable[[], object]] = []
    waits: list[str] = []
    claimed = [(number, entry) for number, entry in enumerate(stated, 1)
               if any(claims(entry, one, launchers) for one in (command, *carried))]
    begun = time.monotonic()
    ends = begun + GUARD_ASKS_BY if asks_by is None else asks_by
    bounded = any(entry.get("room") is not None for _number_of, entry in claimed)
    # Beside `room` a count stopped at its limit is ended whole, as the room command is:
    # ending the shell alone leaves running what the command started.
    counting = _run_in_a_group if bounded and probe is None else probe

    def left() -> float:
        return ends - time.monotonic()

    def clock() -> float:
        return now + (time.monotonic() - begun)

    unknown = end_background(
        [entry for _number_of, entry in claimed], where, now, config.skills_root, run=counting,
        most=left() if bounded else None,
    )
    for number, entry in claimed:
        at = _place(entry, where)
        if at is None:
            notes.append(f"{entry.get('name')}: the count shared as `{_resource(entry)}` cannot "
                         f"be kept, since {_sharing(entry).get('why')}, so no place was held "
                         f"({SHARED_CITATION})")
            continue
        _state(entry, at, clock())
        # ⛔ Before the count is asked for: a call let go because its count could not be
        # established still says where two projects differ.
        differing = _differences(entry, at, clock())
        notes.extend(differing)
        counted, unestablished = probe_count(entry, config.skills_root, run=counting,
                                             most=left() if bounded else None)
        key = _place_key(entry, session, cwd, call)
        if entry.get("subject") != "tree":
            _give_back_unrun(entry, at, session, transcript, clock())
        lacks = ""
        # ⛔ The open direction, per the surface: a call can be run again, so
        # the answer says the place was not held rather than refusing.
        unheld = f"{entry.get('name')}: {unestablished}, so no place was held"
        if entry.get("room") is not None and not _holds_a_place(entry, at, key, clock()):
            got = take_with_room(
                entry, at, config.skills_root, key, session, command, background,
                None if unestablished else counted, run=probe, left=left, clock=clock, call=call,
                agent=agent,
            )
            taken, standing, lacks = got.taken, got.standing, got.lacks
            if unestablished:
                notes.append(f"{entry.get('name')}: {unestablished}, and this call is in the "
                             "place a wait held" if got.placed else unheld)
            notes.extend(got.notes)
            undo.extend(got.undo)
        elif unestablished:
            notes.append(unheld)
            continue
        else:
            path, taken, standing, _capped = take(
                entry, at, key, session, command, background, counted, now, call, agent
            )
            if path is not None:
                undo.append(functools.partial(_undo_take, entry, at, path, session, clock()))
        if not taken:
            queued = entry.get("wait_holds_for") is not None
            cap = _cap(entry, at, clock())
            if lacks:
                roomless.append(
                    f"{entry.get('name')}, with {standing} of its {cap} places held"
                    + _who_holds(entry, at, session, clock())
                    + (f" ({unestablished})" if unestablished else "") + f": {lacks}"
                    + "".join(f"; {line}" for line in differing)
                )
            else:
                refusals.append(_at_its_cap(entry, at, session, standing, cap, counted,
                                            differing, unknown, now))
            if entry.get("wait_up_to"):
                waits.append(
                    f"`python3 \"{Path(__file__).resolve()}\" wait --resource {number} "
                    f"--skills-root \"{Path(config.skills_root).resolve()}\""
                    + (f" --session \"{session}\"" if queued else "")
                    + f"` waits up to {entry['wait_up_to']}s for one on {entry.get('name')}"
                    + (", in line, and ends holding it for this session's next call"
                       if queued else "")
                )
    if refusals or roomless:
        # ⛔ Every place this call took on its way to being refused is given back
        # here. One call may claim several resources, and a place taken for a call
        # that is then denied is a place nothing releases — a denied call reaching
        # no exit event at all, which is the measured leak this whole arm is
        # ordered around.
        for step in undo:
            step()
        frees = "a place coming back — a holder finishing, or its lease expiring"
        roomy = "room coming back, which can happen with no place being given up"
        return _deny(
            "This command puts a resource at stake that "
            + " And one that ".join(
                [f"is fully held: {'; '.join(refusals)}."] * bool(refusals)
                + [f"has no room for one more holder: {'; '.join(roomless)}."] * bool(roomless))
            + f" ⛔ The call is refused rather than queued ({LEASE_CITATION}). What unblocks "
            f"it is {', and '.join([frees] * bool(refusals) + [roomy] * bool(roomless))}."
            + (" " + "; ".join(waits) + ", and the call is then made again." if waits else "")
        )
    if notes:
        return {"systemMessage": "Capacity: " + "; ".join(notes) + f". ({LEASE_CITATION})"}
    return {}


def guard_answer(payload: Block, *, config: Configuration | None = None,
                 now: float | None = None, store: Path | None = None,
                 probe: ShellRun | None = None, host: HostRun | None = None,
                 runs: HostRunIn | None = None, code: TreeRead | None = None,
                 git: GitRun | None = None, change: ChangeRead | None = None) -> Block:
    """The `PreToolUse` answer for one call."""
    asks_by = time.monotonic() + GUARD_ASKS_BY
    if payload.get("tool_name") != GUARDED_TOOL:
        return {}
    tool_input = as_block(payload.get("tool_input"))
    command = str(tool_input.get("command") or "")
    if not command.strip():
        return {}
    if config is None and not _states_a_configuration(_cwd(payload)):
        # ⛔ Silence, and not a report: this arm fires on every command in every
        # project the install reaches, and a project that states no configuration
        # has agreed to no rule this guard could hold. Separate from the branch
        # below, which is a configuration that *is* stated and does not resolve.
        return {}
    loaded: Configuration | None
    loaded, stop = (config, "") if config is not None else _read(_cwd(payload))
    if loaded is not None:
        # § 1's root this call addresses, before any arm reads a per-root fact:
        # one root answers for itself, and several answer by where the call
        # stands. ⛔ A call standing in none of several is the reader's stop, and
        # it goes down the unresolved path below rather than into an arm that
        # would raise on its first per-root read with no cause named.
        loaded, stop = _standing_in(loaded, _cwd(payload))
    if loaded is None:
        # ⛔ A merge is recognised from the call alone, so it is refused here;
        # § 7 states why, and the arm below is every other call.
        refused = unread_merge_guard(command, stop, str(payload.get("cwd") or "."), git=git)
        if refused:
            return refused
        # ⛔ Reported, and the call proceeds, by § 7's table: what a broken
        # configuration cannot say is whether this call is one another arm
        # guards, so the refusing arm would refuse every call in the project --
        # the edit that repairs the configuration included (§ 19).
        # ⛔ And the answer is the reader's own, sent once for the session
        # rather than once per guard per call: the sentence names every guard
        # the configuration makes inert, so this arm composes none of it and
        # carries no prefix of its own (§ 19 -> How often).
        return _inert(str(payload.get("session_id") or ""), stop)
    try:
        return _resolved_answer(loaded, payload, command, tool_input, now=now, store=store,
                                probe=probe, host=host, runs=runs, code=code, git=git,
                                change=change, asks_by=asks_by)
    except Exception as error:  # noqa: BLE001 -- only the reader's refusal is answered here
        if type(error).__name__ != "ConfigError":
            raise
        # ⛔ A read the configuration refuses inside an arm is the configuration
        # not resolving for this call, so it is answered as the branch above
        # answers one: a merge refused naming the reader's stop, and every other
        # call proceeding with that stop reported (§ 7 -> Which direction a guard
        # fails in). Without this the refusal escaped to `hook`, whose answer
        # names the exception's type and not its cause.
        stop = _stopped_on(error)
        refused = unread_merge_guard(command, stop, str(payload.get("cwd") or "."), git=git)
        return refused or _inert(str(payload.get("session_id") or ""), stop)


def _cwd(payload: Block) -> str | None:
    """The directory a hook payload names, or None where it names none."""
    cwd = payload.get("cwd")
    return cwd if isinstance(cwd, str) else None


def _standing_in(loaded: Configuration, cwd: str | None) -> tuple[Configuration | None, str]:
    """(§ 1's root a call standing in `cwd` addresses, "") or (None, the stop).

    ⛔ The reader's own resolution, so which root a guard holds a call to and
    which root a role addresses are one answer. ⚠️ A stand-in that carries no
    roots answers as itself: the arms' plants hand over the facts one arm reads
    and nothing about § 1.
    """
    if not isinstance(loaded, Config):
        return loaded, ""
    try:
        return loaded.standing_in(cwd or "."), ""
    except Exception as error:  # noqa: BLE001 -- only the reader's refusal is answered here
        if type(error).__name__ != "ConfigError":
            raise
        return None, _stopped_on(error)


def _stopped_on(error: BaseException) -> str:
    """The reader's refusal as a guard's answer carries it, after `REFUSAL_PREFACE`.

    ⛔ The reader's sentence and its cut, for `_read`'s reason: the stop a guard
    names is the same stop the reader gives, never one composed here.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        return f" {reader.REFUSAL_PREFACE} {reader.refusal_text(error)}"
    except Exception:  # noqa: BLE001 -- an unreachable reader still names the type
        return f" {type(error).__name__}"


def _resolved_answer(loaded: Configuration, payload: Block, command: str, tool_input: Block, *,
                     now: float | None, store: Path | None, probe: ShellRun | None,
                     host: HostRun | None, runs: HostRunIn | None, code: TreeRead | None,
                     git: GitRun | None, change: ChangeRead | None = None,
                     asks_by: float | None = None) -> Block:
    """`guard_answer`'s arms, over a configuration resolved to the root the call addresses."""
    filed = filing_guard(loaded, command)
    if filed:
        return filed
    created = create_change_guard(loaded, command)
    if created:
        return created
    asked: dict[str, str] = {}
    # ⛔ Before the record and the prompt are read: a merge made by hand is
    # refused over an approval, and never put to the person (§ 7).
    refused = bare_merge_guard(loaded, command, str(payload.get("cwd") or "."), git=git)
    if not refused:
        refused = merge_guard(loaded, command, host=host, asked=asked,
                              mode=str(payload.get(live.PERMISSION_MODE) or ""),
                              cwd=str(payload.get("cwd") or "."), git=git,
                              transcript=str(payload.get("transcript_path") or ""))
    # ⛔ The direction history moves is held over an approval and over a prompt
    # alike: an approved merge that writes a merge commit onto a held branch is
    # still one, and a person asked at the prompt would be approving it (§ 2).
    direction = history_guard(loaded, command, str(payload.get("cwd") or "."), host=host,
                              git=git)
    if direction:
        # ⛔ Where the record refuses too, both are named, the direction first: a
        # session sent only for the approval would get one for a merge this
        # guard then refuses (§ 7).
        held = as_block(refused.get("hookSpecificOutput")) if refused else {}
        asked.clear()
        refused = direction if held.get("permissionDecision") != "deny" else _deny(
            f"{as_block(direction['hookSpecificOutput'])['permissionDecisionReason']} "
            f"And separately: {held.get('permissionDecisionReason')}")
    # ⛔ Item work outside an item's tree is held beside the direction, and
    # neither silences the other: where both refuse, both are named.
    shared = shared_checkout_guard(loaded, command, str(payload.get("cwd") or "."), git=git)
    if shared:
        held = as_block(refused.get("hookSpecificOutput")) if refused else {}
        asked.clear()
        refused = shared if held.get("permissionDecision") != "deny" else _deny(
            f"{held.get('permissionDecisionReason')} And separately: "
            f"{as_block(shared['hookSpecificOutput'])['permissionDecisionReason']}")
    if as_block(refused.get("hookSpecificOutput")).get("permissionDecision") != "deny":
        unchecked = private_push_guard(
            command, str(payload.get("cwd") or "."), git=git) or local_pass_guard(
            loaded, command, str(payload.get("cwd") or "."), git=git)
        if unchecked:
            asked.clear()
            refused = unchecked
    # ⛔ Settled on every call, and not only where it asks: the note is what the
    # exit event records an approval from, so a note a declined prompt left
    # behind is replaced or removed by the next answer to the same call rather
    # than read as that call's approval.
    _settle_prompt(prompts_for(loaded, store), payload, asked, now)
    if refused:
        # ⚠️ An ask returns here too, before any place is taken: a prompt the
        # person declines runs nothing, and no exit event gives a place back.
        return refused
    # ⛔ Before any place is taken, for the reason the arm below is ordered after
    # the merge guard: a place taken by a call that is then denied is a place
    # nothing releases. ⚠️ And this arm proceeds far more often than it refuses,
    # so its `systemMessage` is returned only where it had something to say.
    # ⚠️ Its host reader is its own and not the merge guard's: the two arms ask
    # different questions of the client and one of them is rooted in the tree,
    # so one stand-in for both would answer with the wrong shape.
    # ⚠️ The directory is handed over for § 1's sake and not the host's: two
    # command roots' identically-named commands are one string, so where the
    # call was made is the only thing that tells them apart.
    answered, standing = _already_run_reading(
        loaded, command, host=runs, probe=probe, code=code, change=change,
        cwd=str(payload.get("cwd") or "") or None,
    )
    if answered.get("hookSpecificOutput"):
        return answered
    held = capacity_guard(
        loaded,
        command,
        str(payload.get("session_id") or ""),
        str(payload.get("cwd") or "."),
        bool(tool_input.get("run_in_background")),
        now=time.time() if now is None else now,
        store=store,
        probe=probe,
        asks_by=asks_by,
        call=as_text(payload.get("tool_use_id")),
        transcript=as_text(payload.get("transcript_path")),
        agent=as_text(payload.get("agent_id")),
        carried=_launched_locally(loaded, command, str(payload.get("cwd") or ".")),
    )
    # ⛔ A refusal below wins, and the arm above still gets to say what it found:
    # two arms answering one call must not silence each other, and only one of
    # the two can refuse at a time.
    if held.get("hookSpecificOutput"):
        # ⛔ Before anything is remembered as said: the answer above is dropped
        # here, and one recorded first would never reach the session at all.
        return held
    answered = _at_its_cadence(answered, standing, str(payload.get("session_id") or ""))
    if not answered.get("systemMessage"):
        return held
    if not held.get("systemMessage"):
        return answered
    return {"systemMessage": str(answered["systemMessage"]) + " " + str(held["systemMessage"])}


# --- the branch against its base -------------------------------------------
#
# ⛔ **Nothing in this arm refuses, and that is the surface's statement rather
# than a preference.** Both points it answers at are exit events, so there is no
# call in hand to hold: `§ 7 -> A branch that has fallen behind its base` states
# it, and what this produces is a report. ⚠️ Which also means the fail-direction
# rule does not reach it -- an unestablished reading here costs a report naming
# what it could not read, there being no act to let through or refuse.


def _claim() -> ClaimCarrier | None:
    """The claim carrier, or None where it could not be loaded.

    ⛔ Imported rather than re-implemented, for the same reason the configuration
    is read through its own reader: which branch a project integrates into, and
    what the remote says that branch's head is, are one derivation -- and a
    second one here would be free to disagree with the one every start and every
    landing already takes.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import claim as carrier  # noqa: PLC0415 -- the path is set one line up
        return carrier
    except Exception:  # noqa: BLE001 -- any failure is reported by the caller
        return None


def commits_behind(printed: str) -> int:
    """How many commits of the base carry a patch this branch does not.

    ⛔ **The marked lines and never the line count.** The carrier prints one line
    per commit of the base this branch lacks *by ancestry*, marking it `-` where
    an equivalent patch is in the branch anyway -- and `-` lines are exactly what
    a rewritten base produces, so a count of lines is the plain count § 7
    forbids, reached one character later.
    """
    return sum(1 for line in printed.splitlines() if line.startswith("+"))


def _commits(figure: int) -> str:
    return f"{figure} commit" if figure == 1 else f"{figure} commits"


def behind_of(where: str, *, remote: str = "origin",
              load: Loader | None = None) -> tuple[str | None, int | None, str]:
    """(§ 7's answer, the figure where there is one, the answer in words).

    ⛔ **`(None, None, "")` is the silent case and not an answer**: a directory
    that is no work tree, and a code root that publishes no base at all. § 7
    splits those from a base that could not be *reached*, which is the section's
    own absent-against-unreadable rule and is the direction a report every turn
    would otherwise get this arm switched off in.

    ⛔ **The words name the tree the answer was taken in.** A session stands in
    one tree per item, so an answer with no tree named is an answer whose subject
    a reader has to guess.
    """
    carrier = (load if load is not None else _claim)()
    if carrier is None:
        return UNESTABLISHED, None, (
            f"the claim carrier could not be loaded from {Path(__file__).resolve().parent}, so "
            "which branch this project integrates into could not be derived"
        )

    # ⛔ **Every read this arm makes goes through one bound and one failure path.**
    # The review of this change reproduced the alternative: with three of the
    # reads unwrapped, a timeout on any of them escaped this function altogether,
    # so the arm produced no answer at all rather than an unestablished one -- and
    # took the lease sweep's own message out with it on the way, two arms of one
    # event lost to one read.
    #
    # ⚠️ **A non-zero exit is not a failed read and stays each caller's to
    # interpret.** `cat-file` exiting non-zero is the object being absent, which
    # is this arm's *behind* answer; conflating the two would report a timeout as
    # a branch behind its base.
    unread: list[str] = []

    def run(root: str, *args: str) -> GitResult | None:
        try:
            return carrier.git(root, *args, check=False, timeout=BEHIND_TIMEOUT)
        except Exception as error:  # noqa: BLE001 -- any failure is a named absence
            unread.append(f"{type(error).__name__} while running `{args[0]}` in {root}")
            return None

    top = run(where, "rev-parse", "--show-toplevel")
    if top is None:
        return UNESTABLISHED, None, (
            f"{unread[-1]}, so which tree {where} is in could not be established"
        )
    if top.returncode != 0 or not top.stdout.strip():
        # ⛔ Silent: no work tree means no branch and no base, which is nothing to
        # have fallen behind rather than something unread.
        return None, None, ""
    tree = top.stdout.strip()
    try:
        publishes = bool(carrier.remote_url(tree, remote))
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return UNESTABLISHED, None, (
            f"in {tree}, {type(error).__name__} while asking whether this code root publishes a "
            "base at all"
        )
    if not publishes:
        # ⛔ Silent for the same reason, by § 10's derived local-only claim: a
        # code root with no remote publishes no base.
        return None, None, ""
    # ⚠️ The branch names the answer's subject and does not decide it, so a read
    # that could not answer here leaves the tree alone as the subject rather than
    # making the whole answer unestablished.
    named = run(tree, "rev-parse", "--abbrev-ref", "HEAD")
    branch = named.stdout.strip() if named is not None and named.returncode == 0 else ""
    here = f"{tree} on `{branch}`" if branch else tree
    # ⛔ The base the claim recorded, through the carrier's one derivation of it
    # (§ 10): a tree cut from a grouping's branch is behind that branch or level
    # with it, never behind the remote's default its work does not land on.
    try:
        base, recorded = carrier.base_branch(tree, remote, branch, timeout=BEHIND_TIMEOUT)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return UNESTABLISHED, None, f"in {here}, the base could not be named: {error}"
    if recorded:
        here = f"{here}, recorded as cut from `{base}`"
    try:
        head = carrier.remote_ref_sha(tree, remote, base, timeout=BEHIND_TIMEOUT)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return UNESTABLISHED, None, (
            f"in {here}, the head of `{base}` could not be read from `{remote}`: {error}"
        )
    if head is None:
        return UNESTABLISHED, None, (
            f"in {here}, `{remote}` carries no branch named `{base}`, so there is no base to "
            "read this branch against"
        )
    held_here = run(tree, "cat-file", "-e", f"{head}^{{commit}}")
    if held_here is None:
        return UNESTABLISHED, None, (
            f"in {here}, {unread[-1]}, so whether this tree holds `{base}` at {head[:12]} is "
            "unknown"
        )
    if held_here.returncode != 0:
        # ⛔ Behind with no figure, never level: the remote reports a head this
        # tree does not hold, which is § 2's absence of signal one ref over.
        return BEHIND, None, (
            f"in {here}, `{remote}/{base}` is at {head[:12]} and this tree does not hold that "
            f"commit, so how far behind it this branch is cannot be read here — fetch "
            f"`{remote}` and the figure follows"
        )
    compared = run(tree, "cherry", "HEAD", head)
    if compared is None or compared.returncode != 0:
        return UNESTABLISHED, None, (
            f"in {here}, the commits of `{base}` could not be compared against this branch by "
            "patch" + (f": {unread[-1]}" if compared is None else "")
        )
    figure = commits_behind(compared.stdout)
    if figure == 0:
        return LEVEL, 0, (
            f"in {here}, `{remote}/{base}` at {head[:12]} carries no commit whose patch this "
            "branch does not"
        )
    return BEHIND, figure, (
        f"in {here}, `{remote}/{base}` at {head[:12]} carries {_commits(figure)} whose patch "
        "this branch does not — what clears it is the base brought into this branch"
    )


def behind_answer(payload: Block, *, event: str | None = None, load: Loader | None = None,
                  read: BehindRead | None = None) -> str:
    """§ 7's report for one exit event, or `""` where this is not one of its points.

    ⛔ **Two of the release events, and the second one narrowed further.**
    A session ending is a report nobody is left to act on and a subagent stopping
    is not this tree's turn ending; a finished call is one of the two points only
    where the call *merged*, which is read with the merge guard's own grammar
    rather than a second one written here.
    """
    fired = event if event is not None else str(payload.get("hook_event_name") or "")
    # ⛔ The two points are read out of the one place that states them, never
    # matched again here: the first form of this arm compared the event against
    # each name inline and left the list beside it decorative — measured by
    # widening the list to every event and watching only the list's own
    # assertion redden while the arm went on answering at two.
    if fired not in BEHIND_EVENTS:
        return ""
    if fired == CALL_FINISHED:
        if payload.get("tool_name") != GUARDED_TOOL:
            return ""
        command = _command(payload)
        # ⚠️ The repository is not supplied, and nothing here needs it: what is
        # asked is whether the call was a merge, which the grammar answers off
        # the parsed words alone. ⚠️ Nor is the call's own result read -- a merge
        # that failed moved no base, and `level` is the true answer for it.
        if not command.strip() or merge_target(command, None) is None:
            return ""
    reader: BehindRead = read if read is not None else behind_of
    answer, _figure, said = reader(str(payload.get("cwd") or "."), load=load)
    if answer is None:
        return ""
    return f"{BEHIND_PREFIX} — {answer}: {said} ({BEHIND_CITATION})."


def release_answer(payload: Block, *, config: Configuration | None = None,
                   now: float | None = None, store: Path | None = None,
                   load: Loader | None = None, read: BehindRead | None = None,
                   host: HostRun | None = None) -> Block:
    """The answer for whichever event gives a place back, and reports the base.

    ⛔ This arm was already silent in a project that states no configuration,
    the reader refusing and the answer being empty either way. It asks the
    question anyway, so that both arms of this carrier ask it before anything
    else: reaching the same silence through a refusal costs the surface's own
    parse on every call in a project that holds nothing.

    ⛔ **A configuration that is there and does not resolve still gets the base
    reported**, which is § 7's absent-against-unreadable split applied to this
    arm rather than inherited: the sweep below reads `exclusive_resources` and
    can do nothing without it, while the arm beside it reads no key at all.
    """
    event = str(payload.get("hook_event_name") or "")
    scope = RELEASE_EVENTS.get(event)
    if scope is None:
        return {}
    # ⛔ Before whether this directory states a configuration is asked: the place was
    # taken where the session stood then, and this project may state nothing (§ 7).
    shared: list[Block] = []
    with contextlib.suppress(OSError):
        shared = [] if _only_launched(payload, scope) else release_shared(
            str(payload.get("session_id") or ""), scope, _command(payload),
            as_text(payload.get("tool_use_id")),
            lambda: project_id(config.skills_root if config is not None
                               else _hook_root(_cwd(payload))),
            time.time() if now is None else now, as_text(payload.get("agent_id")),
        )
    if config is None and not _states_a_configuration(_cwd(payload)):
        return {}
    loaded: Configuration | None = (
        config if config is not None else _config(_hook_root(_cwd(payload)))
    )
    # ⛔ The root the call stood in, resolved as the guard resolved it, so the
    # resources a background process is recorded against are the ones the guard
    # leased. `None` where the call stood in none of several roots: the guard
    # held nothing there, so there is no process to record.
    rooted = _standing_in(loaded, _cwd(payload))[0] if loaded is not None else None
    said = [
        # ⛔ First, so that a hook killed at its budget has written the record
        # before it reaches the reads that may hang.
        _prompt_recorded(loaded, payload, event, now=now, store=store, host=host),
        _process_recorded(rooted, payload, event, now=now, store=store),
        _places_given_back(loaded, payload, scope, now=now, store=store, shared=shared),
        behind_answer(payload, event=event, load=load, read=read),
    ]
    spoken = [line for line in said if line]
    return {"systemMessage": " ".join(spoken)} if spoken else {}


def prompts_for(loaded: Reading, store: Path | None) -> Path:
    """Where a merge put to the person at the prompt is noted until its exit event.

    Beside this project's leases and not among them: the lease sweep reads the
    files of its own directory, and a note is no place on anything.

    ⚠️ Keyed by the skills root's own path and never by `store_key`: a note is
    one session's, read back by that session's own exit event, so no sibling
    tree has a reason to see it — and this is reached on every guarded call, so
    the repository's key would put a git process on each one in a project that
    states no exclusive resource at all.
    """
    return (store if store is not None else _store_at(str(Path(loaded.skills_root).resolve()))
            ) / "prompts"


def _note_path(where: Path, payload: Block) -> Path:
    return where / f"{_call_key(str(payload.get('session_id') or ''), _command(payload))}.json"


def _command(payload: Block) -> str:
    return str(as_block(payload.get("tool_input")).get("command") or "")


def _settle_prompt(where: Path, payload: Block, asked: dict[str, str],
                   now: float | None) -> None:
    """Note the change and commit a prompt is about, or clear this call's note."""
    path = _note_path(where, payload)
    try:
        if asked:
            where.mkdir(parents=True, exist_ok=True)
            path.write_text(_dumps({**asked, "at": time.time() if now is None else now}),
                            encoding="utf-8")
        else:
            path.unlink(missing_ok=True)
    except OSError:
        # ⚠️ A note that could not be written is an answer the exit event finds
        # nothing to record from, and so says nothing about: the ask itself is
        # what states that its answer is recorded only once the call has run.
        pass


def _prompt_recorded(loaded: Reading | None, payload: Block, event: str, *, now: float | None,
                     store: Path | None, host: HostRun | None = None) -> str:
    """Record an approval given at the prompt, or say that it was not recorded."""
    if loaded is None or RELEASE_EVENTS.get(event) != "call":
        return ""
    if payload.get("tool_name") != GUARDED_TOOL:
        return ""
    path = _note_path(prompts_for(loaded, store), payload)
    noted = _read_lease(path)
    if noted is None:
        return ""
    with contextlib.suppress(OSError):
        path.unlink()
    slug, number, head = noted.get("slug"), noted.get("number"), noted.get("head")
    if event != CALL_FINISHED:
        # ⛔ A call that failed is not read as one the person allowed: whether
        # the harness reports a declined prompt on this event is not something
        # this hook can establish, and a record it cannot stand behind is the
        # one it must not write.
        return (
            f"The merge of {slug}#{number} was put to the person at the prompt and the call "
            f"failed, so whether it was allowed is not established and ⛔ no answer to "
            f"`{MERGE_QUESTION}` was recorded ({PROMPT_CITATION})."
        )
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if now is None else now))
    try:
        said, code = write_record(f"{slug}#{number}", MERGE_QUESTION, PROMPT_ANSWER,
                                  PROMPT_ANSWERER, at, str(head or ""), run=host,
                                  verdict=APPROVED)
    except OSError as error:
        # ⛔ A write that raised is still reported: a hook that dies here says
        # nothing, and the record it did not write would then read as written.
        said, code = f"the host's client did not run ({type(error).__name__}).", 1
    if code == 0:
        return (f"The merge of {slug}#{number} at {head} was allowed at the prompt, and that "
                f"answer is recorded on the change ({PROMPT_CITATION}).")
    if code == WRITE_UNKNOWN:
        # ⛔ Never *not recorded*: a write stopped at its bound may have landed, and
        # one recorded again on that word may be on the change twice.
        return (
            f"The merge of {slug}#{number} at {head} was allowed at the prompt, and ⛔ whether "
            f"that answer was recorded on the change is unknown: {said.splitlines()[0]} Read the "
            f"change's comments before running `record` again ({PROMPT_CITATION})."
        )
    return (
        f"The merge of {slug}#{number} at {head} was allowed at the prompt, and ⛔ that answer "
        f"was NOT recorded on the change: {said.splitlines()[0]} Record it with `record`, "
        f"naming who answered ({PROMPT_CITATION})."
    )


def _process_recorded(loaded: Reading | None, payload: Block, event: str, *, now: float | None,
                      store: Path | None) -> str:
    """What a background launch left unidentified, in words, or `""`."""
    tool_input = as_block(payload.get("tool_input"))
    if loaded is None or event != "PostToolUse" or not tool_input.get("run_in_background"):
        return ""
    missed = record_process(
        resources_here(loaded),
        store if store is not None else store_for(loaded.skills_root),
        str(payload.get("session_id") or ""),
        str(payload.get("cwd") or "."),
        str(tool_input.get("command") or ""),
        time.time() if now is None else now,
        launchers=position.launchers_of(loaded),
        call=as_text(payload.get("tool_use_id")),
        carried=_launched_locally(loaded, str(tool_input.get("command") or ""),
                                  str(payload.get("cwd") or ".")),
    )
    if not missed:
        return ""
    return (
        "Capacity: the process this call started was not identified, so its place on "
        + ", ".join(sorted(set(missed)))
        + f" counts until it expires. ({LEASE_CITATION})"
    )


def _states_resources(loaded: Reading) -> bool:
    """Whether any root of this configuration states an exclusive resource.

    A stand-in carrying no roots answers for itself, as `_standing_in` does.
    """
    views = _views(loaded)
    if views:
        return any(resources(view) for view in views)
    return bool(resources(loaded))


def _only_launched(payload: Block, scope: str) -> bool:
    return scope == "call" and bool(as_block(payload.get("tool_input")).get("run_in_background"))


def _places_given_back(loaded: Reading | None, payload: Block, scope: str, *,
                       now: float | None, store: Path | None,
                       shared: Sequence[Block] = ()) -> str:
    """What the sweep released, in words, or `""` where it released nothing.

    `shared` is what came back already on the resources several projects share.

    ⛔ Whether to sweep is asked of **every** root, and never of the project
    alone: the guard leases a resource the root a call stands in states, so under
    § 1's collection of several a project-level read of the key is refused, and
    the sweep then gave back nothing while the lease held its place until its
    `ttl`. The release itself is keyed on the session and the call, so it needs
    no root.
    """
    given = list(shared)
    if (loaded is not None and not _only_launched(payload, scope)
            and _states_resources(loaded)):
        given.extend(release(
            store if store is not None else store_for(loaded.skills_root),
            str(payload.get("session_id") or ""),
            scope,
            _command(payload),
            time.time() if now is None else now,
            as_text(payload.get("tool_use_id")),
            agent=as_text(payload.get("agent_id")),
        ))
    if not given:
        return ""
    return (
        "Capacity: gave back " + ", ".join(sorted({str(g.get("resource")) for g in given}))
        + f". ({LEASE_CITATION})"
    )


def _states_a_configuration(cwd: str | None) -> bool:
    """Whether the project this event names states a configuration at all.

    ⛔ Asked through the shared reader rather than by testing a path here: where
    a project's configuration lives is one statement, and a second copy of that
    path drifts the first time either moves.

    ⛔ False where the reader cannot be reached at all, which is the silent
    direction deliberately: an install whose own reader is missing cannot hold a
    project to a file it has no way to find.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        return bool(reader.configured(reader.hook_root(cwd)))
    except Exception:  # noqa: BLE001 -- an unreachable reader answers no, per above
        return False


def _hook_root(cwd: str | None) -> str:
    """The directory this event's configuration is resolved under (§ 7).

    ⛔ The reader's rule and not one of this carrier's: the event's directory
    follows the session's shell, and which project it is standing in is the
    reader's `hook_root` to answer. A role's own `--skills-root` never passes
    through here.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        return reader.hook_root(cwd)
    except Exception:  # noqa: BLE001 -- an unreachable reader resolves nothing new
        return cwd or "."


def _config(cwd: str | None) -> Config | None:
    """The project's configuration, or None where it could not be read.

    ⛔ Read through the shared reader, never parsed here: a second reader is a
    second set of defaults, and two sets drift apart with nothing noticing.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        return reader.load(cwd or ".", check_paths=False)
    except Exception:  # noqa: BLE001 -- any failure is reported by the caller
        return None


def _read(cwd: str | None) -> tuple[Config | None, str]:
    """The configuration, and what the answer adds where it refused (§ 19).

    ⛔ One load for both, which is why the message arm calls this rather than
    `_config` and then a second question: resolving asks the whole surface, and
    a hook that asked twice would pay for it in every process a command starts.

    ⛔ Asked through the shared reader, for `_config`'s own reason: the sentence
    and the stop inside it are both the reader's, so a guard holding a copy of
    either would drift from the three beside it.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        loaded, stop = reader.read_or_why(reader.hook_root(cwd))
        return loaded, (f" {reader.REFUSAL_PREFACE} {stop}" if stop else "")
    except Exception:  # noqa: BLE001 -- an unreachable reader explains nothing
        return None, ""


def _inert(session: str, stop: str) -> Block:
    """The reader's own answer where the configuration did not resolve (§ 19).

    ⛔ Asked through the shared reader for `_read`'s reason, the cadence
    included: the sentence, the set of guards it names and the key it is said
    once per are one statement, so an arm composing any of them would drift from
    the three beside it. ⚠️ **This arm is where that drifted**, and it is the
    half a reader notices: its own sentence was the one of the four that cited
    no section at all.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        return reader.inert_report(session, stop)
    except Exception:  # noqa: BLE001 -- an unreachable reader answers nothing
        return {}


# --- the arms a role invokes ------------------------------------------------


def questions(surface_text: str | None = None,
              vocabulary: str = QUESTION_VOCABULARY) -> list[str]:
    """The questions an answer may be recorded for, read out of the surface.

    ⛔ Through the surface's own reader and never parsed here, which is what makes
    the alternation one statement rather than two. An empty list where the
    alternation cannot be read at all, which the caller reports rather than
    treating as *every question is fine*.

    ⚠️ **Which copy of the surface** is § 1's question and not this arm's, so it
    is asked through the reader rather than answered here: the working directory
    is the skills root this arm is invoked from, and a tree that ships the surface
    is read against its own copy. Without that, a question a branch adds to the
    vocabulary is refused by the installed branch's list while the configuration
    beside it loads -- the same skew one facet over.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        text = (
            surface_text
            if surface_text is not None
            else reader.read_surface(reader.surface_for())
        )
        return list(reader.surface_facts(text)["enums"].get(vocabulary) or [])
    except Exception:  # noqa: BLE001 -- any failure is a named absence to the caller
        return []


def verdicts(surface_text: str | None = None) -> list[str]:
    """The verdicts the merge ask is answered with, read as the questions are."""
    return questions(surface_text, VERDICT_VOCABULARY)


def _plan_held(runner: HostRun, slug: str, number: str) -> tuple[str, int] | None:
    """Why the plan is not recorded as run, read off the change's body, or `None` where it is.

    ⛔ A plan line that left the plan for a heading no role collects is held as unrun, and so is an
    unticked one (§ 41 → A criterion only a deploy target can answer): the record that the plan
    was run is refused rather than written over either.
    """
    import held  # noqa: E402 -- the plan's one reader

    try:
        code, printed = runner(
            ["pr", "view", number, "--repo", slug, "--json", "body", "--jq", ".body"],
            HOST_TIMEOUT,
        )
    except (subprocess.TimeoutExpired, OSError) as error:
        code, printed = 1, f"{type(error).__name__}: {error}"
    if code != 0:
        return (
            f"⛔ Not established: the body of {slug}#{number} could not be read ({printed.strip()}), "
            f"so whether its plan is whole is unknown. Nothing was recorded for "
            f"`{PLAN_QUESTION}`.",
            1,
        )
    refusal = held.plan_refusal(held.plan(printed, held.configured_headings(".")))
    if refusal is None:
        return None
    return (f"Refused: the plan on {slug}#{number} is not run — {refusal} Nothing was recorded "
            f"for `{PLAN_QUESTION}`.", 2)


def write_record(address: str, question: str, given: str, by: str, at: str,
                 head: str = "", run: HostRun | None = None, *,
                 verdict: str = "", policy: bool = False) -> tuple[str, int]:
    """Write a recorded answer onto a change, and say where it went.

    ⛔ A question outside the surface's own vocabulary is refused rather than
    written. A record under a name nothing reads is a record a guard sees as
    absent, so writing one would report an answer recorded and leave the act
    refused — which is the failure the keying rule above is about, one field over.
    """
    if by.strip() == POLICY_BY and not policy:
        return (
            f"Refused: `{POLICY_BY}` is the name the merge policy's own record carries, and "
            f"only its carrier writes it ({POLICY_CITATION}). ⛔ Nothing was written: an "
            "answer recorded here names whoever gave it.",
            2,
        )
    known = questions()
    if not known:
        return (
            "⛔ Not established: the surface's own list of questions could not be read, so "
            f"whether `{question}` is one of them is unknown. Nothing was recorded — a record "
            "under a name nothing reads is a record a guard sees as absent.",
            1,
        )
    if question not in known:
        return (
            f"Refused: `{question}` is not one of the questions an answer is recorded for "
            f"({' | '.join(known)}). ⛔ Nothing was written: a record under a name nothing "
            f"reads leaves the act refused however it was answered ({RECORD_CITATION}).",
            2,
        )
    if verdict == WAIVED:
        return (
            f"Refused: `{WAIVED}` is written by the merge offer's own recorder alone, off the "
            f"option the person picked, and never by this command ({DONE_CITATION}). ⛔ Nothing was "
            "written: put the offer `merge_offer.py compose` prints, then run `merge_offer.py "
            "record`.",
            2,
        )
    allowed = [one for one in verdicts() if one != WAIVED]
    # ⛔ A done check's answer is held to a commit by the guard, so it carries a
    # verdict and a head as the merge ask's does (issue 712).
    judged = question == MERGE_QUESTION or question in questions(vocabulary=DONE_VOCABULARY)
    if judged and not allowed:
        return (
            "⛔ Not established: the surface's own list of verdicts could not be read, so "
            "nothing was recorded.",
            1,
        )
    if judged and verdict not in allowed:
        return (
            f"Refused: an answer to `{question}` is recorded with a verdict, and "
            f"{verdict!r} is not one ({' | '.join(allowed)}). Nothing was written: add "
            f"`--verdict` with the one the answer gives, and leave the words as given "
            f"({RECORD_CITATION}).",
            2,
        )
    if not judged and verdict:
        return (
            f"Refused: `{question}` carries no verdict, only `{MERGE_QUESTION}` and a done "
            f"check a person answers do ({RECORD_CITATION}). Nothing was written.",
            2,
        )
    if not given.strip() or not by.strip():
        return (
            "Refused: a record states the answer as it came back and who gave it, and one of "
            f"the two is empty ({RECORD_CITATION}). Nothing was written.",
            2,
        )
    found = CHANGE_ADDRESS.match(address.strip())
    if not found:
        return (
            f"Refused: {address!r} is not a change the way a record is keyed. The form is "
            f"`<owner>/<repository>#<number>` ({RECORD_CITATION}): a bare number names a "
            "different change in every repository the route carries.",
            2,
        )
    if (head or judged) and not COMMIT.match(head):
        # ⛔ Stated by the pass that asked and never read from the host here: a
        # push between the ask and this call would be recorded as approved.
        return (
            f"Refused: {head!r} is not the commit the answer was given for. ⛔ Nothing was "
            f"written: `{question}` covers one commit, so its record names the whole "
            f"head commit the person was asked about, on `--head` ({RECORD_CITATION}).",
            2,
        )
    slug, number = found.group("slug"), found.group("number")
    body = record_body(question, given, by, at, head, verdict)
    runner = run if run is not None else _run_host
    if question == PLAN_QUESTION:
        held_back = _plan_held(runner, slug, number)
        if held_back is not None:
            return held_back
    return _post_record(
        slug, number, body,
        f"`{question}` answered {given!r} by {by} at {at}"
        + (f", verdict `{verdict}`" if verdict else ""), runner)


def write_offer(address: str, checked: str, merged: str, given: str, by: str, at: str, head: str,
                note: str = "", run: HostRun | None = None) -> tuple[str, int]:
    found = CHANGE_ADDRESS.match(address.strip())
    known = verdicts()
    if not found or not COMMIT.match(head) or not by.strip() or by.strip() == POLICY_BY:
        return ("Refused: the offer's answer is recorded on a change keyed `<owner>/<repository>"
                f"#<number>`, at the whole commit it named, by the person who answered "
                f"({DONE_CITATION}). Nothing was written.", 2)
    if checked not in known or merged not in known or merged == WAIVED:
        return (f"⛔ Not established: {checked!r} and {merged!r} are not both verdicts the surface "
                f"lists for these two questions ({' | '.join(known)}). Nothing was recorded.", 1)
    body = record_rows([(TRY_IT_CHECK, checked), (MERGE_QUESTION, merged)], given, by, at, head,
                       note)
    return _post_record(
        found.group("slug"), found.group("number"), body,
        f"{given!r} by {by} at {at}: `{TRY_IT_CHECK}` is `{checked}` and `{MERGE_QUESTION}` is "
        f"`{merged}`, both at {head}", run if run is not None else _run_host)


def _post_record(slug: str, number: str, body: str, said: str,
                 runner: HostRun) -> tuple[str, int]:
    import boundary  # noqa: PLC0415

    private = boundary.sent_refusal([body], boundary.side_of_repo(slug), holder.identity())
    if private:
        return f"Refused: {private} Nothing was written.", 2
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as out:
        out.write(body + "\n")
        path = out.name
    try:
        code, printed = runner(
            ["pr", "comment", number, "--repo", slug, "--body-file", path], HOST_TIMEOUT
        )
    except subprocess.TimeoutExpired:
        # ⛔ Neither landed nor not: the client was stopped at its bound, and a
        # comment it had already sent is on the change while one it had not is
        # not. Reported as unknown with the read that settles it, never as a
        # traceback and never as *not recorded* -- a record written again on that
        # word may be written twice.
        return (
            f"⛔ Unknown whether the record reached {slug}#{number}: the host's client did not "
            f"answer within {HOST_TIMEOUT} s and was stopped at that bound, so the comment may "
            "or may not have reached the host. Read the change's comments before writing "
            f"again ({RECORD_CITATION}).",
            WRITE_UNKNOWN,
        )
    except OSError as error:
        # ⛔ The client never started, so nothing was sent: a refusal naming why,
        # never a traceback.
        return (
            f"Refused: the host's client could not be run to record on {slug}#{number} "
            f"({type(error).__name__}: {error}). ⛔ Nothing was recorded, so a guard reading this "
            "change still has no answer to read. Run `record` again once the client runs.",
            1,
        )
    finally:
        os.unlink(path)
    if code != 0:
        refused = throttle.reading(printed)
        if refused is not None:
            return (
                f"Refused: the host refused the record for {slug}#{number} for a rate limit "
                f"(“{refused.said}”), and the wait is {throttle.stated(refused)}. ⛔ Nothing was "
                "recorded, so a guard reading this change still has no answer to read. Run "
                "`record` again once that wait has passed.",
                1,
            )
        return (
            f"Refused: the host did not accept the record for {slug}#{number}. ⛔ Nothing was "
            "recorded, so a guard reading this change still has no answer to read.",
            1,
        )
    return (
        f"Recorded on {slug}#{number}: {said}.\n{printed.strip()}",
        0,
    )


def _handed_path(entry: Block, store: Path, key: str | None, session: str | None) -> Path:
    whose = f"{_resource(entry)}\0{_whose(entry)}\0{session}\0{key or ''}"
    return store / f"{hashlib.sha256(whose.encode('utf-8')).hexdigest()[:24]}.handed.json"


def _hand_over(entry: Block, store: Path, key: str | None, session: str | None,
               counted: int | None, moment: float, *, asked: float | None = None) -> bool:
    """Take the place this session waited for, held for its next claiming call.

    `asked` is when the reading of the room it is handed on began, where the resource
    states `room`: the place then gives way to one promised that room meanwhile, and
    carries when its session arrived, for a call that finds the room gone.

    ⛔ Written before the count is read back, as `take` writes a lease, and
    before the ticket is removed, so there is no moment at which this waiter
    holds neither and a call arriving then finds the place free.
    """
    holds = _whole(entry.get("wait_holds_for"), 1)
    lease = _with_terms(entry, {
        "resource": _resource(entry),
        "subject": entry.get("subject"),
        "key": key or f"handed:{session}",
        "session": session,
        "command": "",
        "background": False,
        "taken": moment,
        "ttl": holds,
        "handed": True,
    })
    ticket = _read_lease(_ticket_path(entry, store, session))
    lease["arrived"] = ticket.get("arrived") if ticket is not None else moment
    try:
        store.mkdir(parents=True, exist_ok=True)
        path = _handed_path(entry, store, key, session)
        _publish(path, lease)
    except OSError:
        return False
    standing, _keys, _added = occupancy(entry, live_leases(store, moment), counted, moment)
    ahead = _ahead(_tickets(entry, store, moment), session, _whose(entry))
    if standing + ahead > _cap(entry, store, moment) or (
            asked is not None and _room_owed(entry, store, key or "", session, asked)):
        path.unlink(missing_ok=True)
        return False
    _ticket_path(entry, store, session).unlink(missing_ok=True)
    return True


def _in_line(entry: Block, store: Path, session: str | None, key: str | None,
             moment: float) -> Held:
    """Keep this session's place in line, taking one at the back where it holds none."""
    path = _ticket_path(entry, store, session)
    ticket = _read_lease(path) if path.exists() else None
    if ticket is None or moment > _number(ticket.get("until")):
        ticket = _signed(entry, {"resource": _resource(entry), "session": session, "key": key,
                                 "arrived": moment})
    ticket["until"] = moment + _whole(entry.get("wait_holds_for"), 1)
    try:
        store.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    _rewrite(path, ticket)
    return _tickets(entry, store, moment)


def wait_for(config: Reading, number: int, *, within: float | None = None, cwd: str = ".",
             session: str | None = None, store: Path | None = None,
             probe: ShellRun | None = None, clock: Callable[[], float] = time.time,
             rest: Callable[[float], None] = time.sleep) -> tuple[str, int]:
    """Wait for a place on one resource, up to the bound its project states.

    ⛔ A command and never a hook: what a hook blocks on is killed at the hook's
    own limit, and a killed guard lets its call through unheld.

    ⚠️ Where the resource states no `wait_holds_for` it holds nothing: a place
    found free here is taken by the call's own guard, which may still refuse it.
    Where it states one, the wait keeps a place in line that outlives this call,
    is served in arrival order, and ends holding the place for the session's next
    claiming call.

    Where it states `room`, a place within the cap is waited for until there is room
    too, and only the first in line is asked about: room can come back with no lease
    ending, so each reading asks again.

    The resource is named by its position, so that the call waiting for it does
    not carry the text its own `claimed_by` matches.
    """
    stated = resources_here(config)
    if not 1 <= number <= len(stated):
        return (f"No resource {number}: this project states {len(stated)} "
                "(`branch_model.exclusive_resources`)."), 2
    if within is not None and not within > 0:
        return f"`--within` is {within}; it is the seconds this call has, above zero.", 2
    entry = stated[number - 1]
    queued = entry.get("wait_holds_for") is not None and bool(entry.get("wait_up_to"))
    if queued and not session:
        return (f"{entry.get('name')} keeps a line (`wait_holds_for`), so the wait names the "
                "session it holds a place for: `--session`, as the refusal that named this "
                "wait wrote it."), 2
    where = _place(entry, store if store is not None else store_for(config.skills_root))
    if where is None:
        return (f"⛔ Not established: {entry.get('name')} is shared as `{_resource(entry)}`, and "
                f"its count cannot be kept, since {_sharing(entry).get('why')}. No place is "
                f"held and there is nothing to wait for ({SHARED_CITATION})."), 2
    _state(entry, where, clock())
    said, status = _waited(entry, config, where, queued=queued, within=within, cwd=cwd,
                           session=session, probe=probe, clock=clock, rest=rest)
    return "\n".join([said, *(f"  {line}" for line in _differences(entry, where, clock()))]), status


def _waited(entry: Block, config: Reading, where: Path, *, queued: bool, within: float | None,
            cwd: str, session: str | None, probe: ShellRun | None, clock: Callable[[], float],
            rest: Callable[[float], None]) -> tuple[str, int]:
    """`wait_for`, once the resource, its line and its store are settled."""
    name = entry.get("name")
    bound = _number(entry.get("wait_up_to"))
    if within is not None:
        bound = min(bound, within)
    key = _tree_key(cwd) if entry.get("subject") == "tree" else None
    started = clock()
    deadline = started + bound
    full: tuple[int, int | None, Held, float, dict[Path, str], list[str] | None] | None = None
    asks = entry.get("room") is not None
    counting = _run_in_a_group if asks and probe is None else probe
    # Why the last reading had no room, or empty where it was the cap that held.
    lacks = ""
    # ⛔ A probe is given no longer than the wait has left, so the bound holds
    # whatever the probe's own limit is. The first reading is always taken, and
    # is held to what the caller has where the caller says.
    most = within
    while True:
        asked = clock()
        cap = _cap(entry, where, asked)
        counted, holders, unestablished = probe_reading(entry, config.skills_root,
                                                         run=counting, most=most)
        moment = clock()
        in_time = full is None or moment < deadline
        if unestablished and not asks and in_time:
            return (f"{name}: {unestablished}, so there is nothing to wait for and no place "
                    f"is held ({LEASE_CITATION})."), 0
        if not unestablished or (asks and in_time):
            known = None if unestablished else counted
            unknown = end_background(
                [entry], where, moment, config.skills_root, run=counting,
                most=None if most is None else most - (moment - asked),
            )
            leases = live_leases(where, moment)
            standing, keys, _added = occupancy(entry, leases, known, moment)
            if key is not None and _held_key(_whose(entry), key) in keys:
                if queued:
                    # ⛔ Out of line too: a ticket left standing would count against
                    # the cap for a place this waiter no longer needs.
                    _ticket_path(entry, where, session).unlink(missing_ok=True)
                return (f"{name}: this tree already holds a place after "
                        f"{int(moment - started)}s, so the call is made in it."), 0
            waiting = _handed_to(entry, leases, session) if queued and key is None else None
            if waiting is not None:
                _ticket_path(entry, where, session).unlink(missing_ok=True)
                left = _number(waiting[1].get("taken")) + _number(waiting[1].get("ttl")) - moment
                return (f"{name}: a place is already held for this session, for its next claiming "
                        f"call, which is made now: it is given back in {int(left)}s with no "
                        "call taking it."), 0
            # ⛔ On a shared entry the line counts whether or not this project keeps one.
            ahead = len(_tickets(entry, where, moment)) if _lined(entry) and not queued else 0
            if queued:
                line = _in_line(entry, where, session, key, clock() if asks else moment)
                ahead = _ahead(line, session, _whose(entry))
            began: float | None = None
            short = unsaid = ""
            if asks and (known is None or standing < cap):
                read = room_for_one(
                    entry, where, config.skills_root, key or "", session, "", ahead, run=probe,
                    most=None if most is None else most - (clock() - asked), clock=clock,
                )
                moment, began, short = clock(), read.began, read.lacks
                if read.cut and full is not None:
                    # ⛔ Stopped by this wait's own end, which is no answer: an earlier
                    # reading was whole, so this one hands nothing over.
                    short = lacks or ("whether there is room could not be asked in the time "
                                      "this wait had left")
                elif read.unsaid:
                    unsaid = f" ⚠️ Whether there is room was not established: {read.unsaid}."
            if known is None and not short:
                # ⛔ The ticket stays: it is what keeps the next in line off the room until
                # this session's call, which gives it up.
                return (f"{name}: {unestablished}, so there is nothing to wait for and no place "
                        f"is held ({LEASE_CITATION})."
                        + (f" This session is first in line for {entry['wait_holds_for']}s, "
                           "and its call is made now." if queued else "") + unsaid), 0
            if not queued and standing + ahead < cap and not short:
                return (f"{name}: a place is free after {int(moment - started)}s. ⚠️ It is not "
                        f"held: the call itself takes it.{unsaid}"), 0
            if queued and standing + ahead < cap and not short:
                if _hand_over(entry, where, key, session, known, moment, asked=began):
                    return (f"{name}: a place is held for this session after "
                            f"{int(moment - started)}s, for its next claiming call, which is "
                            f"made now: it is given back after "
                            f"{entry['wait_holds_for']}s with no call taking it.{unsaid}"), 0
                if asks:
                    short = "another session was admitted while this one was asked about"
            # ⛔ Only where there is a wait to cut short: a resource stating none
            # refuses below at once, naming the same holders.
            stuck = (_nobody_frees(entry, cap, standing, keys, known, holders,
                                   first=full is None)
                     if bound and known is not None else None)
            if stuck is not None:
                if queued:
                    # ⛔ Out of line: a place nobody frees is owed to nobody, and a
                    # ticket left standing would count against the next waiter.
                    _ticket_path(entry, where, session).unlink(missing_ok=True)
                return "\n".join([
                    f"Refused: {name} is at its cap of {cap}, and no release of this loop "
                    f"can free a place, so the wait stopped after {int(moment - started)}s "
                    f"rather than waiting out {int(bound)}s ({LEASE_CITATION}).",
                    f"  {stuck}. Whether to free one, or to wait for it, is the person's call.",
                    *_holders(entry, leases, moment, known, unknown),
                    *_probed(entry, known, holders),
                ]), 1
            full, lacks = (standing, known, leases, moment, unknown, holders), short
        if moment >= deadline:
            break
        rest(min(WAIT_REST, deadline - moment))
        most = deadline - clock()
        if most <= 0:
            break
    assert full is not None, "a wait that ends unanswered has always read the resource"
    standing, known, leases, moment, unknown, holders = full
    lines = [
        (f"Refused: {name} has no room for one more, with {standing} of its {cap} places held, "
         if lacks
         else f"Refused: {name} has {cap - standing} of its {cap} places free and every one of "
         "them promised to a session ahead in line, "
         if _lined(entry) and standing < cap
         else f"Refused: {name} is at its cap of {cap}, with {standing} held, ")
        + (f"after {int(bound)}s of waiting" if bound
           else "and this project states no wait for it")
        + f" ({LEASE_CITATION}).",
        *([f"  {lacks}"] if lacks else []),
        "  how many the resource itself holds is unestablished" if known is None
        else f"  {_reported(entry, known, leases)}",
    ]
    lines.extend(_holders(entry, leases, moment, known, unknown))
    lines.extend(_probed(entry, known, holders))
    if queued:
        line = _tickets(entry, where, moment)
        lines.append(
            f"  this session is {_ahead(line, session, _whose(entry)) + 1} of {len(line)} in "
            f"line, and keeps that place for {entry['wait_holds_for']}s: the same wait, run again within "
            "them, waits from it rather than from the back"
        )
    return "\n".join(lines), 1


def _holders(entry: Block, leases: Held, now: float,
             counted: int | None, unknown: dict[Path, str]) -> list[str]:
    """One line per lease on this resource: what holds it, and for how long."""
    _standing, _keys, added = occupancy(entry, leases, counted, now)
    return [
        f"    - {lease.get('key')}, a lease of session {lease.get('session')}"
        + (f" of {_named_apart(entry, lease)}" if _sharing(entry) else "") + " — "
        f"{int(now - _number(lease.get('taken')))}s old of {lease.get('ttl')}s"
        + (", backgrounded" if lease.get("background") else "")
        + (", handed by a wait to this session's next claiming call" if lease.get("handed")
           else "")
        + ("" if _lease_key(lease) in added
           else ", past its grace and left to the resource's own count")
        + (f", counting until it expires: {unknown[path]}" if path in unknown else "")
        for path, lease in leases
        if lease.get("resource") == _resource(entry)
    ]


def _nobody_frees(entry: Block, cap: int, standing: int, keys: set[str], counted: int,
                  holders: list[str] | None, *, first: bool) -> str | None:
    """Why no release of this loop can free a place on a full resource, or `None`.

    Two readings, and only these. The holders `standing` marks fill the cap alone,
    which the project stated. Or, on the wait's `first` reading only, no lease is
    on the resource while the probe counts the cap full, which is inferred. ⛔ Only
    the first: a lease that expired or was given back during the wait leaves work
    that may still be ending, which the probe counts with no lease behind it.
    """
    if standing < cap:
        return None
    marked = standing_holders(entry, holders)
    if len(marked) >= cap:
        return (f"stated: the project marks {len(marked)} of the probe's holders as standing "
                "(`standing`), and they fill the cap alone")
    if first and not keys and counted > 0:
        return ("inferred: every place is the probe's and no session's lease stands behind "
                "any of them, though a holder started outside the loop may still end by itself")
    return None


def _probed(entry: Block, counted: int | None, holders: list[str] | None) -> list[str]:
    """One line per holder the probe counts, or one saying it names none."""
    if entry.get("probe") is None or not counted:
        return []
    if holders is None:
        return [f"    - {counted} the probe's, unnamed: it prints a count rather than its "
                "holders (`probe_prints`)"]
    marked = set(standing_holders(entry, holders))
    return [
        f"    - {holder}, the probe's"
        + (", stated standing by the project" if holder in marked else "")
        for holder in holders
    ]


def _claiming_route(entry: Block) -> str:
    """The calls `claimed_by` matches, said as the route a step that starts or stops what the
    resource covers is taken through (`schema.md § 10`, the claiming call)."""
    stated = entry.get("claimed_by")
    if isinstance(stated, list):
        routes = [
            f"`{one.get('command')}`"
            + (f" with arguments matching `{one.get('args_match')}`" if one.get("args_match")
               else "")
            for one in as_blocks(stated)
        ]
        return "; ".join(routes) if routes else "nothing (an empty `claimed_by`)"
    return f"a call matching `{stated}`" if stated else "nothing (no `claimed_by` stated)"


def _room_lines(entry: Block, store: Path, root: str | Path, now: float,
                run: ShellRun | None) -> list[str]:
    """What the project's command says of room for one more, and what is kept from it."""
    answer = room_reading(entry, root, "", "", run=run)
    said = f": {answer.words}" if answer.words else ""
    return [
        f"  ⛔ whether there is room for one more is unestablished: {answer.why}"
        if answer.room is None
        else f"  room for one more: {'yes' if answer.room else 'no'}{said}",
        *(f"    - kept for {one.get('key')}"
          + (f" of {_named_apart(entry, one)}" if _sharing(entry) else "") + ", admitted "
          f"{max(0, round(now - _number(one.get('admitted'))))}s ago, for another "
          f"{round(_number(one.get('until')) - now)}s"
          for _path, one in _promised(entry, store, now)),
    ]


def held_report(config: Reading, *, now: float | None = None, store: Path | None = None,
                probe: ShellRun | None = None) -> tuple[str, int]:
    """What is held right now, and by what."""
    _forget_unstated(config, time.time() if now is None else now)
    stated = resources_here(config)
    lines = [f"What is held on this project's exclusive resources ({LEASE_CITATION})."]
    if not stated:
        lines.append("")
        lines.append(
            "Nothing is exclusive here (`branch_model.exclusive_resources: []`), so no place "
            "is held and no guard is installed. ⛔ Not an absence of signal: the project "
            "states it."
        )
        return "\n".join(lines), 0
    where = store if store is not None else store_for(config.skills_root)
    moment = time.time() if now is None else now
    unknown = end_background(stated, where, moment, config.skills_root, run=probe)
    for entry in stated:
        at = _place(entry, where)
        if at is None:
            lines.append("")
            lines.append(f"{entry.get('name')} — shared as `{_resource(entry)}`, and ⛔ what is "
                         f"held is unknown: {_sharing(entry).get('why')} ({SHARED_CITATION})")
            continue
        _state(entry, at, moment)
        leases = live_leases(at, moment)
        counted, holders, unestablished = probe_reading(entry, config.skills_root, run=probe)
        standing, _keys, added = occupancy(
            entry, leases, None if unestablished else counted, moment
        )
        lines.append("")
        lines.append(
            f"{entry.get('name')} — "
            + (f"shared across this machine as `{_resource(entry)}`, " if _sharing(entry) else "")
            + f"cap {_cap(entry, at, moment)}, held by {entry.get('subject')}"
        )
        lines.extend(f"  {line}" for line in _differences(entry, at, moment))
        lines.append(f"  claimed through: {_claiming_route(entry)}")
        if unestablished:
            lines.append(f"  ⛔ {unestablished}")
        else:
            lines.append(f"  {_reported(entry, counted, leases)}")
        lines.append(f"  {len(added)} lease(s) still counting, so {standing} against the cap")
        if entry.get("room") is not None:
            lines.extend(_room_lines(entry, at, config.skills_root, moment, probe))
        lines.extend(
            _holders(entry, leases, moment, None if unestablished else counted, unknown)
        )
        if not unestablished:
            lines.extend(_probed(entry, counted, holders))
        if _lined(entry):
            line = _tickets(entry, at, moment)
            lines.append(f"  {len(line)} session(s) in line, first arrival first")
            lines.extend(
                f"    {place}. session {ticket.get('session')}"
                + (f" of {_named_apart(entry, ticket)}" if _sharing(entry) else "")
                + " — waiting "
                f"{int(moment - _number(ticket.get('arrived')))}s"
                for place, (_path, ticket) in enumerate(line, 1)
            )
    return "\n".join(lines), 0


# --- holding this file to the surface and to its carrier --------------------


def _anchor(heading: str) -> str:
    text = heading.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


def check_the_surface_still_states_this(text: str) -> list[str]:
    """Every subsection this script is the carrier for is still there, by anchor."""
    anchors = {
        _anchor(line.lstrip("#").strip())
        for line in text.splitlines()
        if line.startswith("#")
    }
    problems: list[str] = []
    for arm, slug in sorted(ARM_ANCHORS.items()):
        if slug not in anchors:
            problems.append(
                f"the `{arm}` rule cites `{slug}`, which is not a heading of the surface. "
                "Either the subsection was reworded or the rule it holds is gone."
            )
    return problems


OFFER_RULE = ("put in one question only where its options tell a check that was made from one that "
              "was not")


def offer_rule_stated(text: str) -> str:
    whole = " ".join(text.replace("*", "").split()).count(OFFER_RULE)
    lines = text.splitlines()
    starts = [at for at, line in enumerate(lines) if line.startswith("#")]
    unit = next(("\n".join(lines[at:end]) for at, end in zip(starts, starts[1:] + [len(lines)])
                 if _anchor(lines[at].lstrip("#").strip()) == ARM_ANCHORS["offer"]), "")
    inside = " ".join(unit.replace("*", "").split()).count(OFFER_RULE)
    if whole == inside == 1:
        return ""
    return f"stated {whole} time(s) on the surface, {inside} of them under #{ARM_ANCHORS['offer']}"


def check_the_shared_exception_is_stated(text: str) -> list[str]:
    """§ 7 says two repositories never share a place only beside the resource that is shared."""
    inside, body = False, []
    for line in text.splitlines():
        if line.startswith("#"):
            inside = _anchor(line.lstrip("#").strip()) == ARM_ANCHORS["lease"]
        elif inside:
            body.append(line)
    said = [" ".join(part.split()) for part in "\n".join(body).split("\n\n")]
    ruled = [part for part in said if "never share a place" in part]
    if not ruled:
        return ["the lease subsection no longer says when two repositories share a place."]
    return ["the lease subsection says two repositories never share a place and does not "
            "except a resource stating `shared_as`." for part in ruled if "`shared_as`" not in part]


def check_a_call_holds_its_own_place(text: str) -> list[str]:
    inside, body = False, []
    for line in text.splitlines():
        if line.startswith("#"):
            inside = _anchor(line.lstrip("#").strip()) == ARM_ANCHORS["lease"]
        elif inside:
            body.append(line)
    said = " ".join(" ".join(body).split())
    problems = [
        f"the lease subsection says {words!r} without limiting it to `subject: tree`."
        for words in ("takes no second", "is not asked about")
        for one in re.split(r"(?<=[.]) ", said) if words in one and "`subject: tree`" not in one
    ]
    if "the same command run beside itself" not in said:
        problems.append("the lease subsection does not say that the same command run beside "
                        "itself holds a place of its own.")
    if "each invocation holds and releases its own, identical commands included" not in " ".join(
            text.split()):
        problems.append("`subject` does not say that identical commands each hold their own.")
    return problems


def check_every_exit_is_held(text: str, mapped: dict[str, str]) -> list[str]:
    """§ 7's exit table and the events mapped here name the same exits.

    ⛔ Both directions: a row naming an event nothing maps is an exit that holds
    its place until the next sweep, and a mapped event no row names is a release
    the surface does not state. A row with no event is the stated expiry case
    and only that.
    """
    rows: list[list[str]] = []
    inside = False
    for line in text.splitlines():
        if line.startswith("#"):
            inside = _anchor(line.lstrip("#").strip()) == ARM_ANCHORS["lease"]
        elif inside and line.startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    rows = rows[2:]
    if not rows:
        return ["the lease subsection states no exit table, so no exit is held to anything."]
    problems: list[str] = []
    named: set[str] = set()
    for row in rows:
        if len(row) != 3:
            problems.append(f"the exit {row[0]!r} does not state what releases it and the "
                            "events registered for it.")
            continue
        events: list[str] = re.findall(r"`([^`]+)`", row[2])
        named.update(events)
        if not events and (row[2] != "none" or "`background_end`" not in row[1]
                           or "expiry" not in row[1]):
            problems.append(f"the exit {row[0]!r} names no event and is not the backgrounded case.")
        for event in events:
            if event not in mapped:
                problems.append(f"the exit {row[0]!r} is released on {event}, which no release "
                                "arm maps.")
    for event in sorted(set(mapped) - named):
        problems.append(f"{event} releases a place here and no exit of the surface names it.")
    return problems


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """`hooks.json` still registers this file on the guard event and on every release event.

    ⛔ Every event rather than one: a release event that stopped being registered
    leaks a place on exactly the exit path it covered, and the leak is invisible
    until a cap is pinned with nothing running.
    """
    try:
        parsed: object = json.loads(text)
    except json.JSONDecodeError as error:
        return [f"{CARRIER.name} is not readable as JSON ({error}), so nothing calls this."]
    hooks = as_block(as_block(as_value(parsed)).get("hooks"))
    mine = Path(__file__).name
    problems: list[str] = []
    for event in [GUARD_EVENT, *sorted(RELEASE_EVENTS)]:
        called: Block | None = None
        for group in as_blocks(hooks.get(event)):
            for item in as_blocks(group.get("hooks")):
                named = " ".join([str(item.get("command") or "")]
                                 + [str(a) for a in as_list(item.get("args"))])
                if mine in named:
                    called = group
        if called is None:
            problems.append(
                f"{CARRIER.name} registers no {event} hook calling {mine}, so whatever that "
                "event covers is covered by nothing."
            )
            continue
        if event == GUARD_EVENT or RELEASE_EVENTS.get(event) == "call":
            matcher = called.get("matcher") or ""
            if GUARDED_TOOL not in str(matcher):

                problems.append(
                    f"{CARRIER.name} calls {mine} on {event} with matcher {matcher!r}, which "
                    f"does not select the one tool a place is held by a call of."
                )
    return problems


# --- the plants ------------------------------------------------------------


class _Loaded:
    """`_a_config`'s stand-in: the dotted-path accessor over `data`, and the skills root.

    ⚠️ The code root and the mirror records are the already-run arm's reads, which
    no plant built on this ever reaches: it states no `already_run` block, so that
    arm answers nothing before it asks either.
    """

    def __init__(self, data: Block, root: str) -> None:
        self.skills_root = root
        self.code_root = root
        self.data = data

    def get(self, path: str, default: Value = None) -> Value:
        node: Value = self.data
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def mirrors(self) -> list[Block]:
        return []

    def local_tests(self) -> Block:
        return {"carried": False, "full_suite_locally": False, "suites": []}


def _a_config(resources_stated: list[Value], repo: str | None = "an-owner/a-repository",
              root: str = ".") -> _Loaded:
    """A stand-in for the shared reader's answer, carrying only what an arm reads.

    ⛔ A fake and not a mock: it answers as the reader does for the two things an
    arm asks it, so a rename of either key reddens here rather than passing.
    ⚠️ Its shape is the production one -- the dotted-path accessor and the skills
    root -- because a fixture thinner than that tests the fixture.
    """
    return _Loaded({
        "host": {"repo": repo},
        "branch_model": {"exclusive_resources": resources_stated},
    }, root)


A_REPO = "/a-repo"


def _a_config_at_kind(kind: str, root: str) -> _Loaded:
    """`_a_config` stating a branch model kind, at a code root."""
    loaded = _a_config([], root=root)
    as_block(loaded.data["branch_model"])["kind"] = kind
    return loaded


def _a_resource(**overrides: Value) -> Block:
    entry: Block = {
        "name": "a-held-thing",
        "cap": 2,
        "subject": "call",
        "claimed_by": "a-claiming-command",
        "probe": None,
        "ttl": 600,
    }
    entry.update(overrides)
    return entry


A_HEAD = "a" * 40
A_LATER_HEAD = "b" * 40


def _a_diff(added: str = "+a line", at: int = 1, blob: str = "1111111") -> str:
    return (f"diff --git a/a-file b/a-file\nindex {blob}..2222222 100644\n--- a/a-file\n"
            f"+++ b/a-file\n@@ -{at},2 +{at},3 @@ a heading\n a kept line\n{added}\n a last line\n")


A_GATE_GREEN: Block = {"databaseId": 11, "status": "completed", "conclusion": "success",
                       "createdAt": "2026-01-01T00:01:00Z",
                       "startedAt": "2026-01-01T00:01:00Z", "event": "pull_request",
                       "url": "https://a-host/runs/11"}


def _a_host(comments: list[str] | None = None, number: int | None = 7, code: int = 0,
            head: str | None = A_HEAD, diffs: dict[str, str] | None = None,
            listed: Sequence[int] = (7,), gate: list[Value] | None = None,
            edited: str | None = "2026-01-01T00:00:00Z", gate_code: int = 0) -> HostRun:
    """A stand-in for the host, answering the reads the merge guard makes.

    `gate` is every run the body-reading gate has at the head, one current green by
    default, and `edited` the change's last body edit, None where it was never edited.
    """

    def run(args: list[str], _timeout: int) -> tuple[int, str]:
        if code:
            return code, ""
        if args[:2] == ["run", "list"]:
            listing: list[Value] = [A_GATE_GREEN] if gate is None else gate
            return (gate_code, "") if gate_code else (0, _dumps(listing))
        if args[:2] == ["api", "graphql"]:
            return 0, _dumps({"data": {"repository": {"pullRequest": {"lastEditedAt": edited}}}})
        if args[0] == "api" and re.fullmatch(r"repos/[^/]+/[^/]+/pulls/\d+", args[-1]):
            return (0, _dumps({"head": {"sha": head}, "base": {"ref": "a-base/ref"}})) \
                if head is not None else (1, "")
        if args[0] == "api" and "/compare/a-base%2Fref..." in args[-1]:
            found = (diffs or {}).get(args[-1].rpartition("...")[2])
            return (0, found) if found is not None else (1, "")
        if args[:2] == ["api", "--paginate"]:
            return 0, _dumps([{"body": body} for body in (comments or [])])
        if args[:2] == ["pr", "view"]:
            return 0, _dumps({"number": number} if number is not None else {})
        if args[:2] == ["pr", "list"]:
            return 0, _dumps([{"number": each} for each in listed])
        return 1, ""

    return run


def _a_git(branch: str | None = "a-base", remotes: Sequence[str] = ("a-remote",),
           defaults: dict[str, str] | None = None,
           commits: dict[str, str] | None = None, merges: str | None = "",
           covers: Sequence[str] = (), shared: bool | None = None) -> GitRun:
    """A stand-in for the local repository, answering the reads a local merge makes.

    `merges` is what a read of the commits with two parents prints: none by
    default, and None where that read fails. A span excluding one of `covers`
    finds none, as a merge commit that ref already holds is not new to it.

    ⛔ Placeholder names: `a-base` is what the remote records as its default, and
    nothing here names a branch any project has. `shared` is whether the
    directory is the main working tree, and None where that read fails.
    """
    known = {"a-remote": "a-base"} if defaults is None else defaults
    held = {} if commits is None else commits

    def run(_directory: str, args: list[str]) -> tuple[int, str]:
        if args == SHARED_READ:
            if shared is None:
                return 1, ""
            return 0, ("false\n/a-repo/.git\n/a-repo/.git" if shared
                       else "false\n/a-repo/.git/worktrees/a-tree\n/a-repo/.git")
        if args == ["symbolic-ref", "--short", "-q", "HEAD"]:
            return (0, branch) if branch else (1, "")
        if args == ["remote"]:
            return 0, "\n".join(remotes)
        if args[:3] == ["symbolic-ref", "--short", "-q"]:
            remote = args[-1].split("/")[2]
            return (0, f"{remote}/{known[remote]}") if remote in known else (1, "")
        if args[:3] == ["rev-parse", "--verify", "-q"]:
            ref = args[-1].removesuffix("^{commit}")
            return (0, held[ref]) if ref in held else (1, "")
        if args[0] == "rev-list":
            if any(f"^{ref}" in args for ref in covers):
                return 0, ""
            return (0, merges) if merges is not None else (1, "")
        if args[0] == "for-each-ref":
            return 0, "\n".join(ref for ref in held if ref.startswith(args[-1]))
        return 1, ""

    return run


# ⛔ Placeholder names throughout, as `host_checks.py`'s fixtures are: a workflow
# name, a command or a path belonging to a project is a fact this toolkit must not
# carry, and a fixture is where one would arrive unnoticed.
A_MIRRORED_RUN: list[Value] = [{
    "workflow": "A workflow",
    "mirrors": "a-mirrored-command",
    "triggers": "pull_request -> *",
}]

A_MIRRORED_JOB: list[Value] = [{
    "workflow": "A workflow",
    "triggers": "pull_request -> *",
    "jobs": [{"job": "a-job", "mirrors": "a-mirrored-command"}],
}]

# § 1's case as this guard meets it: one command name in two package
# roots, each mirrored by a workflow of its own, and only one of the two with a
# run for this commit. ⚠️ `a-root-that-has-run` is the root whose workflow the
# fixtures below give a run -- the name says which arm it is for and nothing
# about any project.
TWO_PACKAGE_ROOTS: Block = {
    "a-root-that-has-run": {"path": "a-package-root"},
    "a-root-that-has-not": {"path": "another-package-root"},
}

ONE_COMMAND_IN_TWO_ROOTS: list[Value] = [
    {
        "workflow": "A workflow",
        "mirrors": "a-mirrored-command",
        "command_root": "a-root-that-has-run",
        "triggers": "pull_request -> *",
    },
    {
        "workflow": "Another workflow",
        "mirrors": "a-mirrored-command",
        "command_root": "a-root-that-has-not",
        "triggers": "pull_request -> *",
    },
]

# And the other half of § 1: a root reached through a form, where the call's own
# text is what tells it apart and no directory is asked about.
A_ROOT_REACHED_THROUGH_A_FORM: Block = {
    "a-root-reached-through-a-form": {"invoke": "a-wrapper <command>"},
}

A_FORM_MIRRORED_RUN: list[Value] = [{
    "workflow": "A workflow",
    "mirrors": "a-mirrored-command",
    "command_root": "a-root-reached-through-a-form",
    "triggers": "pull_request -> *",
}]


def _two_code_roots_with_suites(where: Path) -> Config:
    import yaml  # noqa: PLC0415 -- a fixture's dependency, not the arm's
    import config as reader  # noqa: PLC0415 -- the path is set by the caller

    roots: Block = {}
    for name in ("first", "second"):
        (where / name).mkdir(parents=True)
        roots[name] = {"path": str(where / name), "host": {
            "repo": f"an-owner/{name}", "run_checks_locally": False,
            "checks": [{"workflow": f"Suite {name}", "mirrors": f"a-runner {name}",
                        "triggers": "pull_request -> *"}]}}
    with open(SURFACE.parent / "examples" / "github-issues.yaml", encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = as_block(as_value(loaded))
    as_block(data["roots"])["code"] = roots
    for key in ("repo", "checks"):
        as_block(data["host"]).pop(key, None)
    data["checks_local"] = []
    as_block(data["work_item"])["code_root"] = {
        "carrier": "none", "absent_reason": "the fixture reads no item"}
    data["test_tiers"] = {"carrier": "list", "tiers": [
        {"tier": "unit", "needs": [], "started": "automatic", "selects": "a criterion",
         "workflow": f"Suite {name}"} for name in roots]}
    return reader.load_text(yaml.safe_dump(data), str(where), check_paths=False)


def _a_project(checks: Value, never_guard: list[str] | None = None,
               escape: str | None = None, operational_when: str | None = None,
               repo: str = "an-owner/a-repository", command_roots: Value = None,
               unguarded_when_set: list[str] | None = None, root: str = ".",
               run_checks_locally: bool = False, test_tiers: Value = None,
               resources_stated: Value = None) -> Config:
    """A loadable configuration carrying this facet and this guard's own keys.

    ⛔ Built from an example and loaded through the shared reader rather than
    hand-written here, for the reason `host_checks.py` builds its fixtures that
    way: the records this arm reads are the reader's own walk of § 2, so a plant
    assembling them by hand would assert the plant.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import yaml  # noqa: PLC0415 -- a fixture's dependency, not the arm's
    import config as reader  # noqa: PLC0415 -- the path is set two lines up

    with open(SURFACE.parent / "examples" / "github-issues.yaml", encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = as_block(as_value(loaded))
    host = as_block(data["host"])
    host["repo"] = repo
    host["checks"] = checks
    host["run_checks_locally"] = run_checks_locally
    # § 1's command roots, absent by default: the example states none, which is
    # the shape every other arm of this suite was written against and the one
    # that has to keep answering identically.
    if command_roots is not None:
        data[reader.COMMAND_ROOTS] = command_roots
    # § 17's collision refusal reads `host.checks`, so the example's own local
    # list is cleared rather than left to collide with a planted entry.
    data["checks_local"] = []
    if test_tiers is not None:
        data["test_tiers"] = test_tiers
    else:
        as_block(data.get("test_tiers")).pop("at_release", None)
    if resources_stated is not None:
        as_block(data["branch_model"])["exclusive_resources"] = resources_stated
    named: list[Value] = list(never_guard or [])
    stated: Block = {"never_guard": named}
    if escape is not None:
        stated["escape"] = escape
    if operational_when is not None:
        stated["operational_when"] = operational_when
    if unguarded_when_set is not None:
        unguarded: list[Value] = list(unguarded_when_set)
        stated["unguarded_when_set"] = unguarded
    data["already_run"] = stated
    return reader.load_text(yaml.safe_dump(data), root, check_paths=False)


class _HostAnswers(TypedDict, total=False):
    """What `_a_host` may be told to answer differently, by its own keywords."""

    code: int
    number: int | None
    head: str | None


class _AlreadyArgs(TypedDict, total=False):
    """The stand-ins an already-run plant may be handed in place of the defaults."""

    tree: TreeRead
    runs: list[Value]
    change: ChangeRead


def _registered_timeout(event: str) -> Value:
    """The timeout `hooks.json` registers this file's hook with on one event."""
    loaded: object = json.loads(CARRIER.read_text(encoding="utf-8"))
    return next(
        hook_entry["timeout"]
        for group in as_blocks(as_block(as_block(as_value(loaded))["hooks"])[event])
        for hook_entry in as_blocks(group["hooks"])
        if Path(__file__).name in " ".join(as_texts(hook_entry.get("args")))
    )


def _no_reading(_where: str, /, *,
                load: Loader | None = None) -> tuple[str | None, int | None, str]:
    """A base reading that answers nothing, for a plant asserting the other arms."""
    return None, None, ""


def _record_base(tree: str, branch: str, base: str) -> None:

    """Record the base a claim cut `tree`'s branch from, through the claim carrier."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import claim as carrier  # noqa: PLC0415 -- the path is set one line up

    carrier.record_base(tree, branch, base)


def _a_run(workflow: str = "A workflow", status: str = "completed",

           conclusion: str | None = "success") -> Block:
    return {
        "databaseId": 1,
        "workflowName": workflow,
        "status": status,
        "conclusion": conclusion,
    }


# A run that genuinely ran: one job, finished, with a step behind it. ⛔ The
# default rather than an empty job list, and the review that reproduced the
# defect is why: with no jobs the fixtures asserted a refusal on a run that had
# executed nothing, which is the state § 2's third precondition exists to catch.
A_JOB_THAT_RAN: list[Value] = [
    {"name": "a-job", "status": "completed", "steps": [{"name": "a-step"}]}
]


def _a_host_making(runs: list[Value] | None = None, jobs: list[Value] | None = None,
                   mergeable: str | None = None, code: int = 0,
                   merge_status: str | None = None,
                   refused: dict[str, str] | None = None) -> HostRunIn:
    """A stand-in for the host, answering the three reads this guard makes.

    `refused` maps a read -- `run list`, `run view`, `pr view` -- to what the client
    prints when the host refuses it, which it then answers with exit 1.
    """

    def run(args: list[str], _root: str, _timeout: int) -> tuple[int, str]:
        if code:
            return code, ""
        printed = (refused or {}).get(" ".join(args[:2]))
        if printed is not None:
            return 1, printed
        if args[:2] == ["run", "list"]:
            return 0, _dumps(runs if runs is not None else [])
        if args[:2] == ["run", "view"]:
            return 0, _dumps({"jobs": jobs if jobs is not None else A_JOB_THAT_RAN})
        if args[:2] == ["pr", "view"]:
            # ⚠️ Non-zero, with the client's own line, is a branch with no change
            # open on it, which is the ordinary state and not a failure to
            # establish anything.
            if mergeable is None:
                return 1, 'no pull requests found for branch "a-branch"'
            view: Block = {"mergeable": mergeable}
            if merge_status is not None:
                view["mergeStateStatus"] = merge_status
            return 0, _dumps(view)
        return 1, ""

    return run


def _a_tree(head: str = "a-commit-in-the-tree", dirty: bool = False,
            unread: str | None = None) -> TreeRead:
    def read(_root: str) -> tuple[str, bool, str | None]:
        return head, dirty, unread

    return read


def _a_change(branch: str = "a-branch", base: str = "a-base",
              paths: Sequence[str] = ("a-file",), unread: str | None = None) -> ChangeRead:
    """The change a tree is pushed as, answered without a repository behind it."""
    def read(_root: str) -> tuple[str, str, list[str], str | None]:
        return branch, base, list(paths), unread

    return read


# A change the plants' workflows reach: they trigger on every change against any base.
A_CHANGE_IT_REACHES = _a_change()
# And one they do not: a tree standing on its base, pushed straight to it, which no
# `pull_request` trigger fires on. ⚠️ The default for every plant written before
# § 18 read the change, so each still asks what it asked — the answer where no run
# reaches the change.
A_CHANGE_NOTHING_WATCHES = _a_change(branch="a-base", base="a-base")


def _a_probe(count: int | None = 0, code: int = 0, prints: str | None = None) -> ShellRun:
    def run(_command: str, _root: str | Path, _timeout: float,
            _told: dict[str, str] | None = None) -> tuple[int, str]:
        if prints is not None:
            return code, prints
        return code, "" if count is None else f"{count}\n"

    return run


def _a_root(where: Path, states: str | None) -> str:
    """A project root stating this configuration, or stating none at all.

    ⛔ Written at the reader's own `CONFIG_PATH` rather than at a path spelled
    out here: a fixture built against a literal would stay green after that path
    moved, while every live hook went silent in every project.
    """
    where.mkdir(parents=True, exist_ok=True)
    if states is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import config as reader  # noqa: PLC0415 -- the path is set one line up

        stated = where / reader.CONFIG_PATH
        stated.parent.mkdir(parents=True, exist_ok=True)
        stated.write_text(states, encoding="utf-8")
    return str(where)


def _in(root: str | Path, *args: str) -> str:
    """A fixture's own git, which raises rather than returning a bad fixture quietly."""
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise AssertionError(
            f"the fixture's `git {' '.join(args)}` failed in {root}: "
            f"{proc.stderr.strip() or proc.stdout.strip()}"
        )
    return proc.stdout.strip()


def _a_commit(root: str | Path, name: str, text: str = "a line\n") -> None:
    (Path(root) / name).write_text(text, encoding="utf-8")
    _in(root, "add", name)
    _in(root, "commit", "--quiet", "-m", f"add {name}")


def _a_published_base(where: Path, branch: str = "a-branch") -> tuple[str, str, str]:
    """(a bare repository standing in for the host, a clone that moves the base, a tree).

    ⛔ **Real repositories and no stand-in anywhere in this arm**, which is the
    one thing the rewritten-base plant below cannot be asserted without: what is
    in question is what git itself says about a base whose hashes changed, and a
    fake would assert the fake's own idea of a patch.

    ⚠️ The integration branch is named explicitly, for the reason the claim
    carrier's own fixture names it: a bare repository's `HEAD` follows this
    machine's default branch name, and a clone of one whose `HEAD` points at a
    ref nothing created has no local integration branch at all.
    """
    # ⚠️ Resolved, and the suite's assertions compare against these: the answer
    # names the tree as git reports it, and the temporary directory this is built
    # under is reached through a symlink on one of the two platforms measured --
    # so a path taken straight from the fixture matches nothing in the report.
    where = where.resolve()
    origin = where / "origin.git"
    subprocess.run(
        ["git", "init", "--quiet", "--bare", "--initial-branch=main", str(origin)], check=True
    )
    seed = where / "a-clone-that-moves-the-base"
    # ⚠️ Captured rather than discarded: a clone of a repository with no commits
    # warns on stderr, which `--quiet` does not cover, and a clone that genuinely
    # fails must still be able to say why.
    subprocess.run(["git", "clone", "--quiet", str(origin), str(seed)],
                   capture_output=True, text=True, check=True)
    for key, value in (("user.email", "a@seed"), ("user.name", "A Seed")):
        _in(seed, "config", key, value)
    _a_commit(seed, "base.txt")
    _in(seed, "branch", "-M", "main")
    _in(seed, "push", "--quiet", "origin", "main")

    tree = where / "a-tree"
    subprocess.run(["git", "clone", "--quiet", str(origin), str(tree)],
                   capture_output=True, text=True, check=True)
    for key, value in (("user.email", "a@tree"), ("user.name", "A Tree")):
        _in(tree, "config", key, value)
    _in(tree, "checkout", "--quiet", "-b", branch)
    return str(origin), str(seed), str(tree)


def _rewrite_the_base(seed: str) -> None:
    """Rewrite every commit the base has, leaving its content identical.

    ⛔ **The plant the whole reading exists for**, and it has to rewrite a commit
    the branch *already carries* to be one: rewriting a commit the branch never
    had is a base that genuinely advanced, which is a different answer and was
    the first form of this plant.
    """
    _in(seed, "commit", "--quiet", "--amend", "--no-edit",
        "--author", "Another Name <another@seed>")
    _in(seed, "push", "--quiet", "--force", "origin", "main")


def _a_carrier_that_will_not_load() -> ClaimCarrier | None:
    return None


class _OneReadMissing:
    """The claim carrier with one of this arm's reads unable to run at all.

    ⛔ **The real carrier with one call replaced, never a stand-in for the whole
    of it**: what is in question is this arm's own failure path, so every other
    read has to answer exactly as it really does — a fake carrier would assert
    the fake.
    """

    def __init__(self, real: ClaimCarrier, which: str) -> None:
        self._real, self._which = real, which

    def remote_url(self, root: str, remote: str) -> str | None:
        return self._real.remote_url(root, remote)

    def base_branch(self, root: str, remote: str, branch: str,
                    timeout: float | None = None) -> tuple[str, bool]:
        return self._real.base_branch(root, remote, branch, timeout)

    def change_in(self, root: str, remote: str, timeout: float | None = None,
                  ) -> tuple[str, str, list[str], str | None]:
        return self._real.change_in(root, remote, timeout)

    def remote_ref_sha(self, root: str, remote: str, branch: str,
                       timeout: float | None = None) -> str | None:
        return self._real.remote_ref_sha(root, remote, branch, timeout)

    def git(self, root: str, *args: str, check: bool = True,
            timeout: float | None = None) -> GitResult:
        if args and args[0] == self._which:
            raise subprocess.TimeoutExpired(cmd=["git", self._which], timeout=timeout or 0)
        return self._real.git(root, *args, check=check, timeout=timeout)


def _a_carrier_that_cannot_run(which: str) -> Loader:
    def load() -> ClaimCarrier | None:
        real = _claim()
        if real is None:
            raise AssertionError("the fixture could not load the claim carrier to break")
        return _OneReadMissing(real, which)

    return load


def _call(command: str, session: str = "a-session", cwd: str = ".",
          background: bool = False, mode: str | None = None) -> Block:
    payload: Block = {
        "tool_name": GUARDED_TOOL,
        "session_id": session,
        "cwd": cwd,
        "tool_input": {"command": command, "run_in_background": background},
    }
    if mode is not None:
        payload[live.PERMISSION_MODE] = mode
    return payload


LAND_SCRIPT = "plugins/mjolnir/scripts/land.py"


def _land_call(*rest: str, change: str = "an-owner/a-repository#7", method: str = "squash",
             item: str | None = "1") -> str:
    """The finishing role's merge command, as the role calls it (§ 7)."""
    tail = ["--item", item] if item is not None else ["--no-item"]
    return " ".join(["python3", LAND_SCRIPT, "--change", change, "--method", method, *rest,
                     *tail])


def _land_local(ref: str, *rest: str, root: str = ".") -> str:
    """The same command landing a ref by a local merge into the held branch at `root`."""
    return " ".join(["python3", LAND_SCRIPT, "--local", ref, "--root", root, *rest,
                     "--item", "1"])


def _exit(event: str, cwd: str, session: str = "a-session", command: str = "") -> Block:
    """An exit payload. ⛔ **The directory is stated and has no default.**

    One arm of the release answer measures the tree the event names against its
    base, so a payload defaulting to `.` would point every lease assertion in
    this suite at **this** repository and reach the network from a suite that
    must not. The directory passed below is one that is no work tree at all.
    """
    return {
        "hook_event_name": event,
        "session_id": session,
        "cwd": cwd,
        "tool_input": {"command": command},
    }


def _plant_in(text: str, what: str, replacement: str) -> str:
    if what not in text:
        raise AssertionError(f"the plant's target {what!r} is not in the text")
    return text.replace(what, replacement, 1)


def _plant_across_lines(text: str, what: str, replacement: str) -> str:
    def replaced(_found: re.Match[str]) -> str:
        return replacement

    planted, times = re.subn(r"\s+".join(re.escape(word) for word in what.split()),
                             replaced, text, count=1)
    if not times:
        raise AssertionError(f"the plant's target {what!r} is not in the text")
    return planted


def _reword_heading(text: str, slug: str) -> str:
    out: list[str] = []
    planted = False

    for line in text.splitlines():
        if line.startswith("#") and _anchor(line.lstrip("#").strip()) == slug:
            out.append("#" * (len(line) - len(line.lstrip("#"))) + " Reworded")
            planted = True
            continue
        out.append(line)
    if not planted:
        raise AssertionError(f"no heading of the surface is anchored {slug!r} to reword")
    return "\n".join(out)


class _Clock:
    """A clock a wait rests on, so that no case waits in real time."""

    def __init__(self) -> None:
        self.at = 1000.0

    def now(self) -> float:
        return self.at

    def rest(self, seconds: float) -> None:
        self.at += seconds


def _a_shared(**overrides: Value) -> Block:
    """`_a_resource` with a cap of one, sharing one name with whoever states it."""
    return _a_resource(**{"name": "the-daemon", "cap": 1, "shared_as": "a-daemon", **overrides})


def _shared_cases(check: Check, fresh: Callable[[str], Path], outside: str) -> None:
    """§ 7's *A resource several projects share*, over two real repositories.

    ⛔ The stores are derived and never handed in, for the reason the per-repository
    cases above give: what is in question is where two projects' places land.
    """
    def repository(name: str) -> str:
        where = fresh(name).resolve()
        _in(where, "init", "--quiet", "--initial-branch=main")
        return str(where)

    in_a, in_b = repository("shared-a"), repository("shared-b")
    names = {in_a: "an-owner/project-a", in_b: "an-owner/project-b"}
    private = {in_a: fresh("shared-a-own"), in_b: fresh("shared-b-own")}
    ran: list[str] = []

    def config(where: str, **stated: Value) -> _Loaded:
        return _a_config([_a_shared(**stated)], repo=names[where], root=where)

    def counting(count: int, background: str = "running") -> ShellRun:
        def run(command: str, _root: str | Path, _timeout: float,
                _told: dict[str, str] | None = None) -> tuple[int, str]:
            ran.append(command)
            return 0, f"{background if 'ask' in command else count}\n"

        return run

    def uncounted(_command: str, _root: str | Path, _timeout: float,
                  _told: dict[str, str] | None = None) -> tuple[int, str]:
        return 1, ""

    def call(where: str, session: str, now: float = 1000.0, background: bool = False,
             asked: ShellRun | None = None, command: str = "a-claiming-command",
             use: str = "", terms: Block | None = None, agent: str = "",
             **stated: Value) -> Block:
        payload = _call(command, session=session, cwd=where, background=background)
        return guard_answer({**payload, "agent_id": agent, **({"tool_use_id": use} if use else {})},
                            config=config(where, **{**(terms or {}), **stated}), now=now,
                            store=private[where], probe=asked)

    def denied(answer: Block) -> bool:
        return _said(answer).startswith("This command puts a resource at stake")

    def wait(where: str, session: str, clock: _Clock, **stated: Value) -> tuple[str, int]:
        return wait_for(config(where, **{"wait_up_to": 1, "wait_holds_for": 30, **stated}), 1,
                        session=session, cwd=where, store=private[where], clock=clock.now,
                        rest=clock.rest)

    def report(where: str, now: float = 1000.0, asked: ShellRun | None = None,
               terms: Block | None = None, **stated: Value) -> str:
        return held_report(config(where, **{**(terms or {}), **stated}), now=now, store=private[where],
                           probe=asked)[0]

    def standing() -> list[Block]:
        return [lease for store in shared_stores() for _path, lease in live_leases(store, 1000.0)]

    def clear() -> None:
        for store in shared_stores():
            for path in store.iterdir():
                path.unlink()
        ran.clear()

    # 1 · one shared name, a cap of one, a place held from the first
    check("a call in the first project takes the shared place",
          not denied(call(in_a, "one")) and len(standing()) == 1)
    refused = call(in_b, "two")
    check("⛔ a call in the second is refused, and the refusal names the first",
          denied(refused) and names[in_a] in _said(refused), _said(refused)[:240])
    said, status = wait(in_b, "two", _Clock())
    check("⛔ so does a wait that ran out", status == 1 and names[in_a] in said, said)
    check("⛔ and the report of what is held", names[in_a] in report(in_b), report(in_b))
    clear()
    call(in_a, "one")
    check("⛔ one session running one command in both is not answered from its other lease",
          denied(call(in_b, "one")))
    clear()

    # 2 · one line over both projects
    call(in_a, "holder")
    clock = _Clock()
    wait(in_b, "first", clock)
    wait(in_a, "second", clock)
    release_shared("holder", "session", "", "", str, clock.at)
    _said_second, behind = wait(in_a, "second", clock)
    check("⛔ a later wait of another project does not overtake the earlier one", behind == 1)
    check("⛔ nor does a call of a project that states no wait at all",
          denied(call(in_a, "third", now=clock.at)))
    said, status = wait(in_b, "first", clock)
    check("the earlier one is served", status == 0 and "held for this session" in said, said)
    check("and its next call takes that place rather than a second",
          not denied(call(in_b, "first", now=clock.at, wait_up_to=1, wait_holds_for=30))
          and len(shared_stores()) == 1
          and len(live_leases(shared_stores()[0], clock.at)) == 1)
    clear()

    # 3 · the same resource with nobody opting in
    call(in_a, "one", shared_as=None)
    check("⛔ stated without `shared_as`, a place in one leaves the other's cap alone",
          not denied(call(in_b, "two", shared_as=None)) and standing() == [])
    for store in private.values():
        release(store, "one", "session", "", 1000.0)
        release(store, "two", "session", "", 1000.0)

    # 4 · caps and waits that differ
    terms_a: Block = {"cap": 1, "wait_up_to": 300, "wait_holds_for": 30}
    terms_b: Block = {"cap": 2, "wait_up_to": 600, "wait_holds_for": 30}

    def both(text: str) -> bool:
        return all(one in text for one in (
            f"{names[in_a]} states 1", f"{names[in_b]} states 2", "the smallest, 1, holds",
            f"{names[in_a]} states 300", f"{names[in_b]} states 600"))

    report(in_a, terms=terms_a)
    admitted = call(in_b, "two", terms=terms_b)
    check("⛔ a cap and a wait two projects state differently are said on an admitted call",
          both(_said(admitted)), _said(admitted))
    refused = call(in_b, "three", terms=terms_b)
    unread = call(in_b, "four", terms={**terms_b, "probe": "count", "probe_reaches": "machine"},
                  asked=uncounted)
    check("⛔ and on a call let go because its count could not be established",
          "no place was held" in _said(unread) and both(_said(unread)), _said(unread))
    check("⛔ and on a refusal, the smallest cap holding", denied(refused) and both(_said(refused)),
          _said(refused))
    said, status = wait(in_b, "three", _Clock(), **terms_b)
    check("⛔ and by the wait", status == 1 and both(said), said)
    check("⛔ and in the report", both(report(in_b, terms=terms_b)), report(in_b, terms=terms_b))
    check("while projects stating the same say nothing of it",
          "differs" not in report(in_a, terms=terms_b))
    lapsed = 1000.0 + STATED_FOR + 1
    report(in_a, terms=terms_a)
    check("a statement nobody renews lapses, and its cap with it",
          "cap 2" in report(in_b, now=lapsed, terms=terms_b)
          and "differs" not in report(in_b, now=lapsed, terms=terms_b))
    clear()
    call(in_a, "one", terms=terms_a)
    report(in_a, shared_as=None)
    check("⛔ a statement stands while its project holds a place, whichever tree asks",
          denied(call(in_b, "two", terms=terms_b)))
    clear()
    report(in_a, terms=terms_a)
    report(in_a, shared_as=None)
    check("and one of a project that no longer shares it is dropped by its own report",
          "differs" not in report(in_b, terms=terms_b))
    clear()

    # 5 · whose settings end a lease
    asks: Block = {"probe": "count", "probe_reaches": "machine", "grace": 1,
                   "background_end": "probe", "background_probe": "ask", "background_grace": 1}
    ended = counting(0, "ended")
    call(in_a, "one", background=True, asked=ended, probe_reaches="machine", probe="count")
    ran.clear()
    refused = call(in_b, "two", now=1100.0, asked=ended, terms=asks)
    check("⛔ another project's `grace` and `background_probe` neither end a lease nor uncount it",
          denied(refused) and "ask" not in ran, f"{_said(refused)} / {ran}")
    clear()
    call(in_a, "one", background=True, asked=ended, terms=asks)
    ran.clear()
    held_text = report(in_b, now=1100.0, asked=counting(1, "ended"), terms={**asks, "grace": None})
    check("⛔ a `background_probe` its own project states is run by no other, which says so",
          "ask" not in ran and f"only {names[in_a]}" in held_text, held_text)
    check("a lease past its own grace is left to a probe that reaches the machine",
          not denied(call(in_b, "two", now=1100.0, asked=counting(0), terms=asks)))
    clear()
    call(in_a, "one", background=True, asked=ended, terms=asks)
    check("and its own project's reading is what frees it",
          "0 lease(s)" in report(in_a, now=1100.0, asked=ended, terms=asks))
    clear()
    call(in_a, "one", background=True, background_end="process")
    for store in shared_stores():
        for path, lease in live_leases(store, 1000.0):
            _rewrite(path, {**lease, "processes": [[2**30, "never"]], "space": _process_space()})
    check("a process the first project recorded is read as ended by the second",
          not denied(call(in_b, "two")))
    clear()

    # 6 · every exit, wherever the session stands by then
    unreadable = _a_root(Path(outside).parent / "shared-unreadable", "roots: [")
    for event, scope in sorted(RELEASE_EVENTS.items()):
        for label, where in (("the other project", in_b), ("no configuration", outside),
                             ("one that does not load", unreadable)):
            by = "an-agent" if scope == "agent" else ""
            call(in_a, "one", use="a-call", agent=by)
            answered = release_answer(
                {**_exit(event, where, session="one", command="a-claiming-command"),
                 "tool_use_id": "a-call", "agent_id": by},
                config=config(in_b) if where == in_b else None, now=1000.0,
                store=private[in_b] if where == in_b else None)
            check(f"⛔ {event}, standing in {label}: the shared place comes back",
                  standing() == [], repr(standing()))
            if where == outside:
                check(f"{event}: and in silence there", answered == {}, repr(answered))
            clear()
        if scope == "call":
            call(in_a, "one", cap=2)
            call(in_b, "one", cap=2)
            release_answer(_exit(event, in_b, session="one", command="a-claiming-command"),
                           config=config(in_b), now=1000.0, store=private[in_b])
            check(f"{event}: one command run in two projects gives back its own project's place",
                  [lease.get("project") for lease in standing()] == [names[in_a]],
                  repr(standing()))
            clear()
            for label, first, second in (("another call", "a-call", "b-call"),
                                         ("a call with no id", "", "")):
                call(in_a, "one", use=first)
                release_answer({**_exit(event, in_b, session="one",
                                        command="a-claiming-command"), "tool_use_id": second},
                               config=config(in_b, shared_as=None), now=1000.0,
                               store=private[in_b])
                check(f"⛔ {event}: {label} ending in a project that shares nothing leaves the "
                      "same command's place in another", len(standing()) == 1)
                clear()
    call(in_a, "one", background=True)
    release_answer(_exit("SessionEnd", in_b, session="one"), config=config(in_b), now=1000.0,
                   store=private[in_b])
    check("a backgrounded shared place is skipped by the sweep like any other",
          len(standing()) == 1)
    clear()
    call(in_a, "one", background=True, subject="tree")
    call(in_b, "two", background=True, subject="tree", cap=2)
    call(in_b, "two", background=True, subject="tree", shared_as="b-daemon")
    release_tree_places(private[in_a], in_a, 1000.0)
    check("⛔ a merged tree gives back its shared place, and no other repository's",
          [lease.get("project") for lease in standing()] == [names[in_b]], repr(standing()))
    clear()

    # 7 · one place to look, whatever the environment
    outcomes: list[str] = []
    for who, where in (("one", in_a), ("two", in_b)):
        elsewhere = fresh(f"shared-env-{who}")
        ran_as = subprocess.run(
            [sys.executable, "-c", _ONE_CALL, str(Path(__file__).resolve().parent),
             str(SHARED_BASE), where, who],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, "TMPDIR": str(elsewhere), "HOME": str(elsewhere),
                 "XDG_RUNTIME_DIR": str(elsewhere)},
        )
        outcomes.append(ran_as.stdout.strip() or ran_as.stderr[-300:])
    check("⛔ two sessions with different temporary directories do not each take the last place",
          outcomes == ["admitted", "refused"], repr(outcomes))
    clear()

    # 8 · a probe that sees one project
    call(in_a, "one")
    partial = report(in_b, asked=counting(2), probe="count", probe_reaches="project")
    check("⛔ a probe reaching one project is never reported as the resource's own count",
          "partial count" in partial and "the resource itself reports" not in partial
          and "1 lease(s) of other projects" in partial, partial)
    refused = call(in_b, "two", asked=counting(0), probe="count", probe_reaches="project")
    check("⛔ nor in a refusal", denied(refused) and "partial count" in _said(refused),
          _said(refused))
    whole = report(in_b, asked=counting(2), probe="count", probe_reaches="machine")
    check("one reaching the machine is", "the resource itself reports 2 held" in whole, whole)
    clear()
    seen: Block = {"probe": "count", "probe_reaches": "project", "grace": 60, "cap": 2}
    call(in_a, "one", asked=counting(0), terms=seen)
    check("a project's own holder is not counted twice by its own probe",
          not denied(call(in_a, "two", now=1100.0, asked=counting(1), terms=seen)))
    clear()

    # The directory every user can write in
    kept = SHARED_BASE / f"mjolnir-{os.getuid()}"
    aside = kept.with_name("aside")
    kept.rename(aside)

    def open_to_others() -> None:
        kept.mkdir()
        kept.chmod(0o770)

    def a_file() -> None:
        kept.write_text("", encoding="utf-8")

    def a_link() -> None:
        kept.symlink_to(aside)

    planted: list[tuple[str, Callable[[], None], str]] = [
        ("a symbolic link", a_link, "is a symbolic link"),
        ("one open to others", open_to_others, "open to other users"),
        ("a file", a_file, "is not a directory"),
    ]
    for label, plant, why in planted:
        plant()
        answered = call(in_a, "one")
        said, status = wait(in_a, "one", _Clock())
        check(f"⛔ {label} at the shared path holds no place, says why, and lets the call go",
              not denied(answered) and why in _said(answered) and "no place was held" in
              _said(answered) and status == 2 and why in said, f"{_said(answered)} / {said}")
        if kept.is_dir() and not kept.is_symlink():
            kept.rmdir()
        else:
            kept.unlink()
    aside.rename(kept)
    owned = os.lstat

    def of_another(path: str | Path) -> os.stat_result:
        found = list(owned(path))
        found[stat.ST_UID] = os.getuid() + 1
        return os.stat_result(found)

    setattr(os, "lstat", of_another)
    try:
        root, why = shared_root()
    finally:
        setattr(os, "lstat", owned)
    check("⛔ and so is one of another user", root is None and "belongs to another user" in why, why)

    # One damaged record in a store every project reads
    call(in_b, "one", shared_as=None)
    damaged, _why = shared_store("somebody-elses")
    assert damaged is not None
    for number, bad in enumerate((b'{"taken": 1, "ttl": "soon"}', b'{"taken": [], "ttl": 1}',
                                  b"\xff")):
        (damaged / f"{number}.json").write_bytes(bad)
    release_answer(_exit("Stop", in_b, session="one"), config=config(in_b, shared_as=None),
                   now=1000.0, store=private[in_b])
    check("⛔ a damaged record in a shared store stops no other project's exit",
          live_leases(private[in_b], 1000.0) == [])
    clear()

    # A lease seen whole or not at all
    beside = fresh("shared-publish")
    published, linked = beside / "a.json", os.link
    glimpsed: list[int] = []

    def while_publishing(source: str, target: Path) -> None:
        glimpsed.append(len(live_leases(beside, 1000.0)))
        linked(source, target)

    setattr(os, "link", while_publishing)
    try:
        _publish(published, {"resource": "x", "taken": 1000.0, "ttl": 60})
    finally:
        setattr(os, "link", linked)
    check("⛔ a reader before a lease is whole neither sees it nor deletes it",
          glimpsed == [0] and len(live_leases(beside, 1000.0)) == 1
          and [one.name for one in beside.iterdir()] == ["a.json"])
    try:
        _publish(published, {"resource": "y"})
        taken = False
    except FileExistsError:
        taken = True
    check("and a name already taken is left as it was",
          taken and (_read_lease(published) or {}).get("resource") == "x")

    # 9 · the surface
    text = _surface_text()
    check("⛔ § 7 states when two repositories share a place",
          check_the_shared_exception_is_stated(text) == [])
    check("⛔ and reddens where the exception is gone",
          check_the_shared_exception_is_stated(
              text.replace("share a place, except on a resource that states `shared_as`",
                           "share a place, whatever a resource states")) != [])


class _Counted:

    def __init__(self, store: Path, root: str, outside: str, stated: Block,
                 beside: Sequence[Block] = ()) -> None:
        self.store, self.root, self.outside = store, root, outside
        self.config = _a_config([_a_resource(**stated), *beside], root=root)
        self.clock = _Clock()
        self.asked: list[str] = []
        self.room = "room\n"

    def _probe(self, command: str, _root: str | Path, _timeout: float,
               _told: dict[str, str] | None = None) -> tuple[int, str]:
        self.asked.append(command)
        return 0, self.room

    def call(self, use: str, command: str = "a-claiming-command", session: str = "one",
             background: bool = False, transcript: str = "", agent: str = "") -> bool:
        answer = guard_answer(
            {**_call(command, session=session, cwd=self.root, background=background),
             "transcript_path": transcript, **({"agent_id": agent} if agent else {}),
             **({"tool_use_id": use} if use else {})},
            config=self.config, now=self.clock.at, store=self.store, probe=self._probe)
        return "hookSpecificOutput" not in answer

    def ends(self, use: str, command: str = "a-claiming-command", session: str = "one",
             event: str = "PostToolUse", background: bool = False, agent: str = "") -> None:
        payload = _exit(event, self.outside, session=session, command=command)
        if agent:
            payload["agent_id"] = agent
        as_block(payload["tool_input"])["run_in_background"] = background
        release_answer({**payload, **({"tool_use_id": use} if use else {})},
                       config=self.config, now=self.clock.at, store=self.store)

    def waits(self, session: str = "one", where: str = "") -> int:
        return wait_for(self.config, 1, session=session, cwd=where or self.root, store=self.store,
                        probe=self._probe, clock=self.clock.now, rest=self.clock.rest)[1]

    def entry(self) -> Block:
        return resources_here(self.config)[0]

    def places(self) -> Held:
        at = _place(self.entry(), self.store)
        return [one for one in (live_leases(at, self.clock.at) if at is not None else [])
                if one[1].get("resource") == _resource(self.entry())]

    def line(self) -> list[Value]:
        at = _place(self.entry(), self.store)
        return [] if at is None else [
            ticket.get("session") for _path, ticket in _tickets(self.entry(), at, self.clock.at)]


AT_ONCE = "three identical calls started together do not run past a cap of two"
UNTOLD = "nor do three that carry no id"
ONE_ENDS = "one of two identical calls ending leaves the other counted, and one place free"
LONG_ALIKE = "commands alike in what a lease shows of them give back their own places"
LONG_TREE = "nor does another call of a tree give back the place its first one took"
ROOM_ASKED = "an identical call started while the first runs is asked about room"
WAITED = "several waits of one session end holding one place"
RACED = "one handed place admits one of two calls started together"
TURN_KEPT = "a wait that ran out keeps its turn, and its call takes no second place"
ONE_TREE = "two calls of one tree hold one place, and the second is not asked about room"
LAUNCHED = "a background launch gives back no place of an identical call in the foreground"
AGENTS = "a turn or a subagent ending frees no place of another subagent's running call"


def _identical_cases(check: Check, fresh: Callable[[str], Path], outside: str, run: str) -> None:
    root = str(fresh(f"identical-{run}-project"))

    def transcript(name: str, *answers: tuple[str, bool]) -> str:
        at = fresh(f"identical-{run}-transcripts") / f"{name}.jsonl"
        at.write_text("".join(
            _dumps({"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": use, "is_error": failed,
                 "content": "an answer"}]}}) + "\n" for use, failed in answers), encoding="utf-8")
        return str(at)

    for kind in ("per repository", "shared"):
        made = itertools.count()

        def held(stated: Block | None = None, beside: Sequence[Block] = (),
                 kind: str = kind, made: Iterator[int] = made) -> _Counted:
            name = f"identical-{run}-{kind.replace(' ', '-')}-{next(made)}"
            return _Counted(fresh(name), root, outside, {
                **(stated or {}), **({"shared_as": name} if kind == "shared" else {})}, beside)

        def said(words: str, ok: bool, detail: str = "", kind: str = kind) -> None:
            check(f"{kind}: {words}", ok, detail)

        one = held()
        admitted = [one.call(use) for use in ("a", "b", "c")]
        said(AT_ONCE, admitted == [True, True, False] and len(one.places()) == 2, repr(admitted))
        one = held()
        admitted = [one.call("") for _number in range(3)]
        said(UNTOLD, admitted == [True, True, False] and len(one.places()) == 2, repr(admitted))
        one = held()
        gate = threading.Barrier(3, timeout=10)
        answers: list[bool] = []

        def together(use: str, one: _Counted = one, gate: threading.Barrier = gate,
                     answers: list[bool] = answers) -> None:
            gate.wait()
            answers.append(one.call(use))

        threads = [threading.Thread(target=together, args=(use,)) for use in ("a", "b", "c")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(20)
        said("nor do three held at one moment", len(answers) == 3 and sum(answers) <= 2
             and len(one.places()) == sum(answers), repr(answers))

        ended: list[str] = []
        alike: list[str] = []
        long = "a-claiming-command " + "x" * SHOWN
        for event in ("PostToolUse", "PostToolUseFailure"):
            for first, second in (("a", "b"), ("", "")):
                one = held()
                one.call(first)
                one.call(second)
                one.ends(first, event=event)
                seen = [len(one.places()), one.call("c", session="two"),
                        one.call("d", session="three")]
                if seen != [1, True, False]:
                    ended.append(f"{event} with id {first!r}: {seen}")
                one = held()
                one.call(first, long + "1")
                one.call(second, long + "2")
                one.ends(first, long + "1", event=event)
                left = [lease.get("said") for _path, lease in one.places()]
                if left != [_call_key("one", long + "2")]:
                    alike.append(f"{event} with id {first!r}: {len(left)}")
        said(ONE_ENDS, not ended, "; ".join(ended))
        said(LONG_ALIKE, not alike, "; ".join(alike))
        one = held({"subject": "tree"})
        one.call("a", long + "1")
        one.call("b", long + "2")
        one.ends("b", long + "2")
        kept = len(one.places())
        one.ends("a", long + "1")
        said(LONG_TREE, [kept, len(one.places())] == [1, 0], repr([kept, one.places()]))

        roomy: Block = {"room": "a-room-command", "room_grace": 1}
        one = held(roomy)
        one.call("a")
        one.clock.at += 10
        one.room = "no room\n"
        again = one.call("b")
        said(ROOM_ASKED, not again and len(one.asked) == 2, repr([again, one.asked]))
        one = held({"subject": "tree", **roomy})
        first_in = one.call("a")
        one.room = "no room\n"
        said(ONE_TREE, first_in and one.call("b") and len(one.asked) == 1
             and len(one.places()) == 1, repr([one.asked, one.places()]))

        lined: Block = {"wait_up_to": 1, "wait_holds_for": 30}
        one = held(lined)
        waits = [one.waits() for _number in range(3)]
        handed = [lease.get("handed") for _path, lease in one.places()]
        admitted = [one.call(use, f"a-claiming-command {use}") for use in ("a", "b", "c")]
        said(WAITED, waits == [0, 0, 0] and handed == [True]
             and admitted == [True, True, False] and len(one.places()) == 2,
             repr([waits, handed, admitted]))
        one = held({"cap": 1, **lined})
        one.waits()
        inner: list[bool] = []
        linked = os.link

        def meanwhile(source: str, target: Path, one: _Counted = one, inner: list[bool] = inner,
                      linked: Callable[[str, Path], None] = linked) -> None:
            setattr(os, "link", linked)
            inner.append(one.call("b"))
            linked(source, target)

        setattr(os, "link", meanwhile)
        try:
            outer = one.call("a")
        finally:
            setattr(os, "link", linked)
        said(RACED, inner == [True] and not outer and len(one.places()) == 1,
             repr([inner, outer, one.places()]))

        one = held({"cap": 1, **lined})
        one.call("h", session="holder")
        turns = [one.waits(), one.waits("two")]
        one.ends("h", session="holder")
        turns += [one.waits("two"), one.waits(), one.waits("two")]
        said(TURN_KEPT, turns == [1, 1, 1, 0, 1] and one.call("a") and len(one.places()) == 1
             and not one.call("b", session="two"), repr([turns, one.places()]))
        full = _a_resource(name="a-full-thing", cap=1)
        one = held({"cap": 1, **lined}, beside=[full])
        take(full, one.store, "a-key", "holder", "a-command", False, 0, one.clock.at)
        one.waits()
        said("a call another resource refuses gives back the place a wait held, and is in line "
             "where it stood", not one.call("a") and not one.places() and one.line() == ["one"],
             repr([one.places(), one.line()]))
        one = held({"ttl": 600, **lined}, beside=[full])
        at = _place(one.entry(), one.store) or one.store
        for use in ("h", "i"):
            take(one.entry(), at, use, "holder", "a-command", False, 0, one.clock.at)
        one.waits()
        one.waits("two")
        one.clock.at += 20
        one.waits("two")
        one.clock.at += 15
        release(at, "holder", "session", "", one.clock.at)
        take(full, one.store, "a-key", "holder", "a-command", False, 0, one.clock.at)
        said("and one whose turn had lapsed is given none back",
             not one.call("a") and not one.places() and one.line() == ["two"],
             repr([one.places(), one.line()]))
        one = held({"subject": "tree", **lined})
        trees = [str(fresh(f"identical-{run}-{tree}")) for tree in ("tree-a", "tree-b")]
        waits = [one.waits(where=tree) for tree in trees]
        said("waits of one session from two trees are each handed a place",
             waits == [0, 0] and len(one.places()) == 2, repr([waits, one.places()]))

        attempts: tuple[tuple[str, bool, str, bool], ...] = (
            ("a call answered as failed is over, and its place free", False,
             transcript("failed", ("a", True)), True),
            ("one with no answer still counts", False, transcript("another", ("z", True)), False),
            ("a backgrounded one answered as launched still counts", True,
             transcript("launched", ("a", False)), False),
            ("a backgrounded one refused is over", True, transcript("refused", ("a", True)), True),
            ("a transcript that cannot be read frees nothing", False,
             str(Path(root) / "no-such-file"), False),
        )
        for words, background, told, admits in attempts:
            one = held({"cap": 1})
            one.call("a", background=background)
            said(words, one.call("b", transcript=told) is admits and len(one.places()) == 1)

        one = held({"cap": 4})
        one.call("m")
        for use in ("a", "b", "c"):
            one.call(use, agent=f"agent-{use}")
        seen_by: list[list[str]] = []
        for event, by in (("Stop", ""), ("SubagentStop", "agent-a"), ("StopFailure", ""),
                          ("SubagentStop", ""), ("SessionEnd", "")):
            one.ends("", event=event, agent=by)
            seen_by.append(sorted(as_text(lease.get("agent")) for _path, lease in one.places()))
        running = ["agent-b", "agent-c"]
        said(AGENTS, seen_by == [["agent-a", *running], running, running, running, []],
             repr(seen_by))
        one = held()
        one.call("m")
        one.call("a", agent="agent-a")
        one.ends("", event="SubagentStop", agent="agent-a")
        said("nor does a subagent ending free one the session's own call holds",
             [lease.get("call") for _path, lease in one.places()] == ["m"], repr(one.places()))

        left_alone: list[str] = []
        for front, launch in (("a", "b"), ("", "")):
            one = held()
            one.call(front)
            one.call(launch, background=True)
            one.ends(launch, background=True)
            if sorted(bool(lease.get("background")) for _path, lease in one.places()) != [
                    False, True]:
                left_alone.append(f"with id {front!r}: {one.places()!r}")
        said(LAUNCHED, not left_alone, "; ".join(left_alone))

        def same(_pid: int, listed: str) -> str:
            return listed

        command = "a-claiming-command"
        line: Table = {9: (1, "s", "an ancestor"), 10: (9, "s", "the hook")}
        for words, before in (("both under way", (11, 12)), ("one under way", (11,))):
            one = held({"background_end": "process"})
            for use in ("a", "b"):
                one.call(use, background=True)
                one.clock.at += 1
            table = {**line, **{pid: (9, "t", command) for pid in before}}
            missed = record_process([one.entry()], one.store, "one", root, command,
                                    one.clock.at, table, 10, same, call="a")
            table[12] = (9, "t", command)
            missed += record_process([one.entry()], one.store, "one", root, command,
                                     one.clock.at, table, 10, same, call="b")
            named = sorted(repr(lease.get("processes")) for _path, lease in one.places())
            del table[11]
            end_background([one.entry()], one.store, one.clock.at, ".", table=table, started=same)
            said(f"two identical launches record a process each, with {words} at the first "
                 "reading", len(set(named)) == 2 and len(one.places()) == 1 and not missed,
                 repr([missed, named]))
        one = held({"background_end": "process"})
        one.call("a", background=True)
        missed = record_process([one.entry()], one.store, "one", root, command, one.clock.at,
                                line, 10, same, call="a")
        one.clock.at += 1
        one.call("b", background=True)
        missed += record_process([one.entry()], one.store, "one", root, command, one.clock.at,
                                 {**line, 11: (9, "t", command)}, 10, same, call="b")
        said("a launch whose process was never seen keeps no later one from its own",
             len(missed) == 1 and [lease.get("call") for _path, lease in one.places()
                                   if lease.get("processes")] == ["b"],
             repr([missed, one.places()]))
        one = held({"background_end": "process"})
        one.call("a")
        one.call("b", background=True)
        table = {**line, 11: (9, "t", command), 12: (9, "t", command)}
        missed = record_process([one.entry()], one.store, "one", root, command, one.clock.at,
                                table, 10, same, call="b")
        said("a launch beside an identical foreground call guesses at neither process",
             len(missed) == 1 and not any(lease.get("processes")
                                          for _path, lease in one.places()), repr(missed))


def _planted_identical(check: Check, fresh: Callable[[str], Path], outside: str) -> None:
    module = sys.modules[__name__]
    moments = itertools.count()

    def by_command(entry: Block, session: str, cwd: str, _call: str) -> str:
        return _tree_key(cwd) if entry.get("subject") == "tree" else _call_key(session, "")

    def by_id_in_a_tree(_entry: Block, session: str, _cwd: str, call: str) -> str:
        return _call_key(session, call or os.urandom(16).hex())

    def by_what_is_shown(held: Held, session: str, command: str, _call: str,
                         _project: Callable[[], str]) -> Held:
        return [(path, lease) for path, lease in held if lease.get("session") == session
                and lease.get("command") == command[:SHOWN]]

    def by_the_moment(_entry: Block, store: Path, _key: str | None,
                      _session: str | None) -> Path:
        return store / f"{next(moments)}.handed.json"

    def none_handed(_entry: Block, _held: Held, _session: str | None) -> None:
        return None

    def always(path: Path) -> bool:
        path.unlink(missing_ok=True)
        return True

    def never(_payload: Block, _scope: str) -> bool:
        return False

    swept = {event: "call" if scope == "call" else "session"
             for event, scope in RELEASE_EVENTS.items()}

    plants: tuple[tuple[str, dict[str, object], tuple[str, ...]], ...] = (
        ("identical calls share one place again", {"_place_key": by_command},
         (AT_ONCE, UNTOLD, ONE_ENDS, ROOM_ASKED)),
        ("a finished call is matched by what a lease shows", {"_of_call": by_what_is_shown},
         (ONE_ENDS, LONG_ALIKE)),
        ("a handed place is named by the moment",
         {"_handed_path": by_the_moment, "_handed_to": none_handed}, (WAITED,)),
        ("a handed place is taken without its removal deciding whose it is",
         {"_removed": always}, (RACED,)),
        ("a tree's calls are told apart", {"_place_key": by_id_in_a_tree}, (ONE_TREE,)),
        ("a launch gives back a place", {"_only_launched": never}, (LAUNCHED,)),
        ("every end sweeps the whole session", {"RELEASE_EVENTS": swept}, (AGENTS,)),
    )
    shipped: dict[str, object] = {
        "_place_key": _place_key, "_of_call": _of_call, "_handed_path": _handed_path,
        "_handed_to": _handed_to, "_removed": _removed, "_only_launched": _only_launched,
        "RELEASE_EVENTS": RELEASE_EVENTS, "project_id": project_id,
    }
    for number, (words, replaced, noticed) in enumerate(plants):
        red: list[str] = []

        def collect(name: str, ok: bool, _detail: str = "", red: list[str] = red) -> None:
            if not ok:
                red.append(name)

        broken = {**replaced, "project_id": functools.lru_cache(project_id)}
        for name, plant in broken.items():
            setattr(module, name, plant)
        try:
            _identical_cases(collect, fresh, outside, f"plant-{number}")
        finally:
            for name in broken:
                setattr(module, name, shipped[name])
        unseen = [f"{kind}: {one}" for kind in ("per repository", "shared") for one in noticed
                  if f"{kind}: {one}" not in red]
        check(f"⛔ planted, {words}: the cases written for it redden", not unseen,
              "; ".join(unseen))


def _said(answer: Block) -> str:
    """Everything one guard answer says, refused or admitted."""
    inside = as_block(answer.get("hookSpecificOutput"))
    return str(inside.get("permissionDecisionReason") or answer.get("systemMessage") or "")


# One claiming call from a process of its own: the scripts, the shared base, the project
# and the session arrive as arguments, and the environment is the caller's.
_ONE_CALL = """
import sys
from pathlib import Path
scripts, base, where, session = sys.argv[1:]
sys.path.insert(0, scripts)
import enforce
enforce.SHARED_BASE = Path(base)
answer = enforce.guard_answer(
    enforce._call("a-claiming-command", session=session, cwd=where),
    config=enforce._a_config([enforce._a_shared()], root=where), now=1000.0)
print("refused" if "hookSpecificOutput" in answer else "admitted")
"""


def _hold_the_local_pass(check: Check, fresh: Callable[[str], Path],
                         reason: Callable[[Block], str]) -> None:
    import config as reader  # noqa: PLC0415
    import local_checks as pass_  # noqa: PLC0415

    def denied(answer: Block) -> bool:
        return as_block(answer.get("hookSpecificOutput")).get("permissionDecision") == "deny"

    def no_host(_args: list[str], _root: str, _timeout: int) -> tuple[int, str]:
        return 0, "[]"

    def asked(root: str, command: str, runs: HostRunIn = no_host) -> Block:
        return guard_answer(_call(command, cwd=root), now=1000.0, store=fresh("local-pass"),
                            runs=runs, host=_a_host())

    def ran(root: str, *names: str) -> None:
        pass_.run(reader.load(root), root, list(names))

    checks = [pass_.a_check("Sound", "grep -q sound app/core.txt"),
              pass_.a_check("Reads the change", "true", not_locally="it reads the open change")]
    root = pass_.a_project(str(fresh("local-pass-on")), checks)
    push = "git push -u origin feature/1-a-change"
    check("a push that only publishes a claim starts no check and passes",
          not denied(asked(root, push)), reason(asked(root, push)))
    pass_.commit_in(root, "app/core.txt", "broken\n")
    check("a first push with no pass taken is refused, naming the check and the command to run",
          denied(asked(root, push)) and "Sound" in reason(asked(root, push))
          and "local_checks.py" in reason(asked(root, push)), reason(asked(root, push)))
    check("a check not yet run on this content is let through by itself",
          not denied(asked(root, "grep -q sound app/core.txt")))
    ran(root)
    check("a failed check refuses the first push, naming it and what it exited with",
          denied(asked(root, push)) and "Failed here: Sound" in reason(asked(root, push))
          and "exited 1" in reason(asked(root, push)), reason(asked(root, push)))
    check("a commit and its push in one call are refused as two calls to make",
          "Make it two calls" in reason(asked(root, "git commit -qam fix && git push")))
    pass_.commit_in(root, "app/core.txt", "sound again\n")
    for before_it in ("git checkout main", "git checkout -", "git switch main",
                      "git reset HEAD~1", "git pull"):
        check(f"and so is a push after `{before_it}`, whose commit is not the one read here",
              "Make it two calls" in reason(asked(root, f"{before_it} && git push origin HEAD")))
    check("a command that moves no commit asks for no second call",
          all("Make it two calls" not in reason(asked(root, f"{still} && git push"))
              for still in ("git reset -q", "git reset --hard HEAD", "git checkout -- app")))
    check("a push from a directory that cannot be read is refused, and never let through unread",
          all("could not be read as a git tree" in reason(asked(root, unread))
              for unread in ("cd $TREE && git push", "git -C $TREE push origin HEAD")))
    check("a fix not checked yet is refused, the old result being about another commit",
          denied(asked(root, push)))
    ran(root)
    check("the first push passes once the fix has passed here",
          not denied(asked(root, push)), reason(asked(root, push)))
    check("a check already green on exactly this content is refused, naming that result",
          ALREADY_GREEN_HERE in reason(asked(root, "grep -q sound app/core.txt")),
          reason(asked(root, "grep -q sound app/core.txt")))
    check("and so where the host cannot be read, the result here needing none",
          ALREADY_GREEN_HERE in reason(asked(root, "grep -q sound app/core.txt",
                                            lambda _args, _root, _timeout: (1, ""))))
    published = str(Path(root).parent / "published.git")
    check("a push that names the remote by its address is answered by the same pass",
          not denied(asked(root, f"git push {published} feature/1-a-change")),
          reason(asked(root, f"git push {published} feature/1-a-change")))
    check("one the project leaves out of the pass keeps the refusal it has",
          THE_HOSTS_TO_RUN in reason(asked(root, "true")), reason(asked(root, "true")))
    _in(root, "push", "-q", "origin", "HEAD")
    made: list[Value] = [_a_run(workflow="Sound")]
    check("one the host has run on exactly this commit is refused, naming the run to read",
          f"{ALREADY_RUN}:" in reason(asked(root, "grep -q sound app/core.txt",
                                            _a_host_making(runs=made, jobs=None))),
          reason(asked(root, "grep -q sound app/core.txt",
                       _a_host_making(runs=made, jobs=None))))

    pass_.write_in(root, "app/core.txt", "an edit\n")
    check("an edit makes the green result out of date for the check itself",
          not denied(asked(root, "grep -q sound app/core.txt")))
    pass_.commit_in(root, "app/core.txt", "broken by a review fix\n")
    ran(root)
    check("a failed check refuses the push of a review fix",
          "Failed here: Sound" in reason(asked(root, "git push")), reason(asked(root, "git push")))
    pass_.commit_in(root, "app/core.txt", "sound after the review\n")
    ran(root)
    check("and passes once fixed", not denied(asked(root, "git push")),
          reason(asked(root, "git push")))

    _in(root, "push", "-q", "origin", "HEAD")
    _in(root, "checkout", "-q", "main")
    pass_.commit_in(root, "app/base.txt", "the base moved\n")
    _in(root, "push", "-q", "origin", "main")
    _in(root, "checkout", "-q", "feature/1-a-change")
    _in(root, "merge", "-q", "--no-commit", "--no-ff", "main")
    pass_.commit_in(root, "app/core.txt", "broken by the merge\n")
    ran(root)
    check("a failed check refuses the push of a base merge",
          "Failed here: Sound" in reason(asked(root, "git push")), reason(asked(root, "git push")))
    pass_.commit_in(root, "app/core.txt", "sound after the merge\n")
    ran(root)
    check("and passes once fixed after the merge", not denied(asked(root, "git push")),
          reason(asked(root, "git push")))

    _in(root, "checkout", "-q", "main")
    pass_.commit_in(root, "app/core.txt", "broken on main\n")
    check("a push to a held branch is read against its own copy on the remote",
          "Sound" in reason(asked(root, "git push origin main")),
          reason(asked(root, "git push origin main")))
    check("a push made from another directory is held to the configuration of the tree it pushes",
          denied(guard_answer(_call(f"git -C {root} push origin main",
                                    cwd=pass_.a_project(str(fresh("elsewhere")), [])),
                              now=1000.0, store=fresh("local-pass"), runs=no_host,
                              host=_a_host())))
    _in(root, "tag", "v1")
    for tagged in ("git push origin v1", "git push origin tag v1"):
        check(f"a tag starts no check: `{tagged}`", not denied(asked(root, tagged)),
              reason(asked(root, tagged)))
    check("and a branch pushed beside a tag is still read",
          "Sound" in reason(asked(root, "git push origin tag v1 main")),
          reason(asked(root, "git push origin tag v1 main")))

    main_only = pass_.a_project(str(fresh("main-only")), [
        pass_.a_check("Main only", "true", triggers=["push -> main"])])
    pass_.commit_in(main_only, "app/more.txt", "more\n")
    ran(main_only)
    _in(main_only, "push", "-q", "origin", "HEAD")
    onto_main = "git push origin HEAD:main"
    check("a commit another branch of the remote holds is still read for the branch it updates",
          "Main only" in reason(asked(main_only, onto_main)), reason(asked(main_only, onto_main)))
    check("and pushed again to the branch that holds it, it starts nothing",
          not denied(asked(main_only, "git push origin HEAD")),
          reason(asked(main_only, "git push origin HEAD")))
    check("a push onto another branch than the tree's names that branch in the command to run",
          "--branch main" in reason(asked(main_only, onto_main)),
          reason(asked(main_only, onto_main)))
    pass_.run(reader.load(main_only), main_only, [], onto="main")
    check("and passes once that command has run", not denied(asked(main_only, onto_main)),
          reason(asked(main_only, onto_main)))

    off = pass_.a_project(str(fresh("local-pass-off")), checks,
                          host={"run_checks_locally": False})
    pass_.commit_in(off, "app/core.txt", "broken\n")
    check("with the setting off a push is held to no local pass",
          not denied(asked(off, push)), reason(asked(off, push)))
    check("and a mirrored check is refused as the host's to run",
          THE_HOSTS_TO_RUN in reason(asked(off, "grep -q sound app/core.txt")))

    for here in (True, False):
        for whole in (True, False):
            for reached in (None, "sh units.sh --affected"):
                stated: Block = {"tier": "unit", "needs": [], "started": "automatic",
                                 "selects": "every case", "workflow": "Units"}
                if reached is not None:
                    stated["affected"] = {"command": reached}
                suite = pass_.a_project(
                    str(fresh(f"both-{here}-{whole}-{reached is None}")),
                    [pass_.a_check("Units", "sh units.sh")], host={"run_checks_locally": here},
                    more={"test_tiers": {"carrier": "list", "full_suite_locally": whole,
                                         "tiers": [stated]}},
                    files={"units.sh": "true\n"})
                pass_.commit_in(suite, "app/more.txt", "more\n")
                wanted = denied(asked(suite, push))
                runs = [as_text(one["runs"]) for one in as_blocks(as_blocks(
                    reader.load(suite).local_tests()["suites"])[0]["runs"])]
                refused = [one for one in runs if denied(asked(suite, one))]
                allowed = not denied(asked(suite, "sh units.sh"))
                combined = (f"run_checks_locally {here}, full_suite_locally {whole}, "
                            f"{'an' if reached else 'no'} affected command")
                check(f"{combined}: a push waits for the suite only where the setting is on, and "
                      "the suite is let through wherever anything asks for it",
                      wanted is here and allowed is (here or whole or reached is None),
                      f"asked for {wanted}, let through {allowed}")
                check(f"{combined}: what the local tests run is let through, the whole suite only "
                      "where no pass before the push runs it",
                      not refused and runs == ([reached] if reached and (here or not whole)
                                               else [] if here else ["sh units.sh"]),
                      f"runs {runs}, refused {refused}")

    import rules_files  # noqa: PLC0415

    gate = [pass_.a_check("Body", "true", triggers=[
        "pull_request(opened, edited, synchronize) -> *"])]
    merged = pass_.a_project(str(fresh("local-pass-merge")), gate, host={
        "repo": "an-owner/a-repository"})
    pass_.commit_in(merged, "app/more.txt", "more\n")
    ran(merged)
    kept_here = pass_.read_at(reader.load(merged), merged, _in(merged, "rev-parse", "HEAD"),
                              "feature/1-a-change")
    check("every check of the change to merge passed here", pass_.status_of(kept_here) == 0)
    approved = [record_body(MERGE_QUESTION, "yes, merge it now", "a-person",
                            "2026-01-01T00:00:00Z", A_HEAD, APPROVED)]

    def merging(status: str | None, conclusion: str = "") -> Block:
        listed: list[Value] = [] if status is None else [{
            "databaseId": 5, "status": status, "conclusion": conclusion, "event": "pull_request",
            "createdAt": "2026-01-01T00:05:00Z", "startedAt": "2026-01-01T00:05:00Z",
            "url": "https://a-host/runs/5"}]
        return guard_answer(_call(_land_call(), cwd=merged), config=reader.load(merged), now=1000.0,
                            store=fresh("local-pass-merge-ask"),
                            host=_a_host(comments=approved, gate=listed))

    def no_split(_root: str | Path, _base: str, _head: str, _config: Config) -> list[str]:
        return []

    read_split = rules_files.landing_reason
    setattr(rules_files, "landing_reason", no_split)
    try:
        by_run = {"red": merging("completed", "failure"), "missing": merging(None),
                  "unfinished": merging("in_progress"), "green": merging("completed", "success")}
    finally:
        setattr(rules_files, "landing_reason", read_split)
    for state in ("red", "missing", "unfinished"):
        check(f"with every check green here, an approved merge is refused on a {state} host run",
              denied(by_run[state]) and "Body" in reason(by_run[state]), reason(by_run[state]))
    check("and goes ahead once the host's run is green", by_run["green"] == {},
          repr(by_run["green"]))
    scripts = Path(__file__).resolve().parent
    reads_it = [name for name in ("land.py", "merge_policy.py", "host_checks.py", "port.py")
                if "local_checks" in (scripts / name).read_text(encoding="utf-8")]
    check("and nothing that admits a merge reads what passed here", not reads_it, repr(reads_it))


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    import _planted_configs as planted_configs  # noqa: PLC0415

    out: list[str] = []
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        out.append(f"  {'ok  ' if ok else 'FAIL'}  {name}"
                   + (f" — {detail}" if detail and not ok else ""))
        if not ok:
            failures.append(name)

    def denied(answer: Block) -> bool:
        return as_block(answer.get("hookSpecificOutput", {})).get("permissionDecision") == "deny"

    def reason(answer: Block) -> str:
        return str(as_block(answer.get("hookSpecificOutput", {})).get(
            "permissionDecisionReason", ""))

    with tempfile.TemporaryDirectory() as directory:
        def fresh(name: str) -> Path:
            where = Path(directory) / name
            where.mkdir(parents=True, exist_ok=True)
            return where

        # ⛔ And the store several projects share: a suite on the machine's own would
        # give back a live session's place.
        setattr(sys.modules[__name__], "SHARED_BASE", fresh("a-shared-base"))

        # ⛔ The per-session store under this directory rather than the machine's
        # own -- a second store beside the lease one above, and for the same
        # reason. The answer about an unresolvable configuration is said once per
        # session (§ 19), and every payload below names one session, so a suite
        # claiming on the real store asserts the message on its first run and
        # the silence on every run after it. ⚠️ Measured on this file: the second
        # run of it reddened both § 7 checks.
        os.environ["CLAUDE_PLUGIN_DATA"] = str(Path(directory) / "a-plugin-store")

        # ⛔ What every exit payload below names as its directory, and the reason
        # is the base-reading arm rather than the leases: that arm answers about
        # the tree the event names, so a payload naming `.` would point it at
        # this repository and reach the network from a suite that must not.
        outside = str(fresh("no-work-tree-at-all"))

        # --- a project with nothing exclusive -----------------------------
        out.append("A project with no capacity concept gets no capacity guard:")
        nothing = _a_config([])
        for command in (
            "a-claiming-command --with a-flag",
            "a-command-that-boots-something",
            "a-command naming a host, a port and a container",
        ):
            answered = guard_answer(
                _call(command), config=nothing, now=1000.0, store=fresh("none"),
                host=_a_host(comments=[]),
            )
            check(f"no answer for: {command[:48]}", answered == {}, repr(answered)[:120])
        check(
            "and no event gives anything back, there being nothing to give",
            release_answer(_exit("Stop", outside), config=nothing, now=1000.0,
                           store=fresh("none")) == {},
        )

        # --- the guard branches on the configuration and on nothing else ---
        out.append("")
        out.append("Every resource the guard names is one the configuration stated:")
        one = _a_config([_a_resource(name="the-first-thing", cap=1, claimed_by="claims-the-first")])
        two = _a_config([_a_resource(name="the-second-thing", cap=1, claimed_by="claims-the-second")])
        where = fresh("differential")
        first = guard_answer(_call("claims-the-first"), config=one, now=1000.0, store=where)
        check("a claiming call under one configuration takes a place", first == {})
        again = guard_answer(_call("claims-the-first", session="another"), config=one,
                             now=1000.0, store=where)
        check("and the next one is refused, the cap being one", denied(again))
        check("and the refusal names the resource the configuration named",
              "the-first-thing" in reason(again), reason(again)[:120])
        check("and names nothing the other configuration states",
              "the-second-thing" not in reason(again))
        check("the same call under the other configuration claims nothing",
              guard_answer(_call("claims-the-first"), config=two, now=1000.0,
                           store=fresh("differential-2")) == {})

        # --- what claims a place ------------------------------------------
        out.append("")
        out.append("A list of claiming commands is read where a command stands:")
        listed = _a_resource(
            claimed_by=[{"command": "./a-wrapper"},
                        {"command": "a-tool", "args_match": r"^compose (.* )?up\b"}],
            never_claims=[{"command": "./a-wrapper", "args_match": r"(^| )--status\b"},
                          {"command": "a-tool", "args_match": r"--dry-run\b"}],
        )

        def takes(command: str, entry: Block = listed,
                  launchers: list[Value] | None = None) -> bool:
            loaded = _a_config([entry])
            if launchers:
                loaded.data["command_position"] = {"launchers": launchers}
            at = Path(tempfile.mkdtemp(dir=directory))
            guard_answer(_call(command), config=loaded, now=1000.0, store=at)
            return bool(live_leases(at, 1000.0))

        for command in (
            "./a-wrapper build", "./a-wrapper", "a-wrapper build", "a-tool compose -f x up -d",
            "A=1 ./a-wrapper build", "cd x && ./a-wrapper build", "ls; a-tool compose up",
            "ls\n./a-wrapper build", "ls | ./a-wrapper build", "timeout 5 ./a-wrapper build",
            "env A=1 ./a-wrapper build", "! ./a-wrapper build", "echo $(./a-wrapper build)",
            "if ./a-wrapper build; then ls; fi", "while ! a-tool compose up; do ls; done",
            "until ./a-wrapper build; do ls; done",
            "cat > f <<'EOF'\nit's text\nEOF\n./a-wrapper build",
            "cat <<EOF | ./a-wrapper build\nit's text\nEOF",
            # A form that never claims spares its own position alone.
            "./a-wrapper --status && ./a-wrapper build", "./a-wrapper build; ./a-wrapper --status",
        ):
            check(f"a place is taken by: {command!r}", takes(command))
        for command in (
            "cat ./a-wrapper", "ls -l a-wrapper", "echo a-tool compose up",
            "grep -rn 'a-tool compose up' .", "printf '%s' './a-wrapper build'",
            'git commit -m "x; a-tool compose up"', "a-tool compose ps",
            "cat <<'EOF'\na-tool compose up\nEOF", "cat <<'EOF'\nit's\na-tool compose up\nEOF",
            "./a-wrapper --status", "timeout 5 ./a-wrapper --status",
            "a-tool compose --dry-run up", "another-a-wrapper build",
        ):
            check(f"no place is taken by: {command!r}", not takes(command))
        check("a listed launcher's inner command takes a place",
              takes("a-shell -c 'ls; ./a-wrapper build'",
                    launchers=[{"command": "a-shell", "string_flags": ["-c"]}]))
        check("a full resource refuses a claiming command and passes one that never claims",
              denied(guard_answer(_call("./a-wrapper build"), config=_a_config(
                  [{**listed, "cap": 1, "probe": "a-count"}]), now=1000.0,
                  store=fresh("listed-full"), probe=_a_probe(1)))
              and guard_answer(_call("./a-wrapper --status"), config=_a_config(
                  [{**listed, "cap": 1, "probe": "a-count"}]), now=1000.0,
                  store=fresh("listed-full"), probe=_a_probe(1)) == {})
        check("a single pattern is still searched for in the whole call",
              takes("echo a-claiming-command", entry=_a_resource())
              and takes("cd x && a-claiming-command", entry=_a_resource())
              and not takes("ls", entry=_a_resource()))

        # --- the exit paths -----------------------------------------------
        out.append("")
        out.append("Every exit path either gives the place back or is covered by the sweep:")
        paths = [
            ("the call finished", "PostToolUse", False),
            ("the call failed", "PostToolUseFailure", False),
            ("the turn ended", "Stop", False),
            ("an API error ended the turn", "StopFailure", False),
            ("the session ended", "SessionEnd", False),
            ("a subagent stopped", "SubagentStop", False),
        ]
        for label, event, background in paths:
            where = fresh(f"exit-{event}")
            config = _a_config([_a_resource(cap=1)])
            by: Block = {"agent_id": "an-agent"} if event == "SubagentStop" else {}
            check(f"{label}: the place is taken",
                  guard_answer({**_call("a-claiming-command", background=background), **by},
                               config=config, now=1000.0, store=where) == {})
            check(f"{label}: and the cap is then full",
                  denied(guard_answer(_call("a-claiming-command", session="another"),
                                      config=config, now=1000.0, store=where)))
            release_answer({**_exit(event, outside, command="a-claiming-command"), **by},
                           config=config, now=1000.0, store=where)
            check(f"{label}: and the place comes back on `{event}`",
                  guard_answer(_call("a-claiming-command", session="another"),
                               config=config, now=1001.0, store=where) == {})

        check("and every release event is one of those paths",
              {event for _label, event, _background in paths} == set(RELEASE_EVENTS))

        # ⛔ A failure is the exit of one call, so it gives back that call's place
        # and leaves its sibling's, rather than sweeping the session.
        where = fresh("exit-failed-sibling")
        config = _a_config([_a_resource(cap=2, subject="call")])
        guard_answer(_call("a-claiming-command --one"), config=config, now=1000.0, store=where)
        guard_answer(_call("a-claiming-command --two"), config=config, now=1000.0, store=where)
        release_answer(_exit("PostToolUseFailure", outside, command="a-claiming-command --one"),
                       config=config, now=1000.0, store=where)
        left = [lease.get("command") for _path, lease in live_leases(where, 1000.0)]
        check("a failed call gives back its own place and not its sibling's",
              left == ["a-claiming-command --two"], repr(left))

        # --- leases counted per repository (§ 7 → A lease) ---------------
        # ⛔ Real repositories and real work trees, and the store derived rather
        # than handed in: what is in question is what git resolves from inside a
        # tree, and a fixture that passed one store to both sessions would assert
        # the fixture. The machine's temp directory is swapped for this one so
        # the derived stores are written nowhere a later run reads.
        out.append("")
        out.append("Two trees of one repository count their leases in one store:")
        machine_temp = tempfile.tempdir
        tempfile.tempdir = str(fresh("a-temp-directory"))
        try:
            repository = fresh("one-repository").resolve()
            _in(repository, "init", "--quiet", "--initial-branch=main")
            for key, value in (("user.email", "a@repo"), ("user.name", "A Repo")):
                _in(repository, "config", key, value)
            _a_commit(repository, "base.txt")
            (repository / "a-project").mkdir()
            _a_commit(repository, "a-project/marker.txt")
            sibling = Path(directory).resolve() / "a-sibling-tree"
            _in(repository, "worktree", "add", "--quiet", "-b", "a-branch", str(sibling))
            check("the tree and the main checkout resolve one store",
                  store_for(repository) == store_for(sibling),
                  f"{store_for(repository)} vs {store_for(sibling)}")
            check("and so does the same project inside each of them",
                  store_for(repository / "a-project") == store_for(sibling / "a-project"))
            check("while two projects in one repository still count apart",
                  store_for(repository) != store_for(repository / "a-project"))

            entry = _a_resource(name="a-shared-stack", cap=1, subject="tree")
            in_a, in_b = _a_config([entry], root=str(repository)), _a_config(
                [entry], root=str(sibling))
            taken_here = guard_answer(_call("a-claiming-command", cwd=str(repository)),
                                      config=in_a,
                                now=1000.0, store=store_for(in_a.skills_root))
            check("a claiming call in one tree takes the place", taken_here == {},
                  repr(taken_here)[:120])
            queued = guard_answer(_call("a-claiming-command", session="another",
                                        cwd=str(sibling)),
                                  config=in_b, now=1000.0, store=store_for(in_b.skills_root))
            check("and one in the sibling tree is refused, with no probe to count it",
                  denied(queued), repr(queued)[:160])

            other = fresh("another-repository").resolve()
            _in(other, "init", "--quiet", "--initial-branch=main")
            check("two repositories on one machine never share a store",
                  store_for(other) != store_for(repository))
            elsewhere = guard_answer(
                _call("a-claiming-command", session="a-third", cwd=str(other)),
                config=_a_config([entry], root=str(other)), now=1000.0,
                store=store_for(other))
            check("so the other repository's call takes a place of its own",
                  elsewhere == {}, repr(elsewhere)[:120])

            bare_directory = fresh("no-repository-here").resolve()
            check("a directory with no repository is keyed by its own path, as before",
                  store_key(bare_directory, git=lambda _root, _args: (128, ""))
                  == str(bare_directory))
            check("and a git that answers nothing reads the same as no repository",
                  store_key(repository, git=lambda _root, _args: (1, ""))
                  == str(repository))

            # ⛔ The note store is reached on every guarded call, so a git
            # process there is paid by every project, resources or none.
            asked_git: list[tuple[str, list[str]]] = []
            this_module = sys.modules[__name__]
            real_git = _run_git

            def asking_git(directory: str, args: list[str]) -> tuple[int, str]:
                asked_git.append((directory, args))
                return 1, ""

            setattr(this_module, "_run_git", asking_git)
            try:
                prompts_for(_a_config([], root=str(repository)), None)
            finally:
                setattr(this_module, "_run_git", real_git)
            check("and the per-call note store asks git nothing", asked_git == [],
                  repr(asked_git)[:120])
        finally:
            tempfile.tempdir = machine_temp

        # ⛔ The path the harness publishes no event for. What is asserted is
        # not that an event fires: it is that the sweep at the end of the turn
        # releases a place whose call never reached a completion at all, which
        # is the only thing that can cover it.
        where = fresh("exit-denied")
        config = _a_config([_a_resource(cap=1)])
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where)
        check("a call refused before it ran reaches no completion, and nothing registers one",
              "PermissionDecision" not in RELEASE_EVENTS
              and not any("denial" in event.lower() for event in RELEASE_EVENTS))
        check("so the end-of-turn sweep is what gives that place back",
              bool(release(where, "a-session", "session", "", 1000.0)))
        check("and the cap is free again",
              guard_answer(_call("a-claiming-command", session="another"), config=config,
                           now=1000.0, store=where) == {})

        # --- the backgrounded path ----------------------------------------
        out.append("")
        out.append("A backgrounded call's place is skipped by every sweep and expires instead:")
        where = fresh("background")
        config = _a_config([_a_resource(cap=1, ttl=120)])
        check("it is taken",
              guard_answer(_call("a-claiming-command", background=True), config=config,
                           now=1000.0, store=where) == {})
        for event in sorted(RELEASE_EVENTS):
            release_answer(_exit(event, outside, command="a-claiming-command"), config=config,
                           now=1000.0, store=where)
        check("and no event released it, the work still running",
              denied(guard_answer(_call("a-claiming-command", session="another"),
                                  config=config, now=1010.0, store=where)))
        check("and it is gone once its lifetime is up",
              guard_answer(_call("a-claiming-command", session="another"), config=config,
                           now=1121.0, store=where) == {})

        # --- how the end of background work is established -----------------
        out.append("")
        out.append("A backgrounded call's place is freed when its work has ended, as stated:")

        def left_at(config: Reading, where: Path, at: float,
                    probe: ShellRun | None = None) -> tuple[int, str]:
            held, _status = held_report(config, now=at, store=where, probe=probe)
            return len(live_leases(where, at)), held

        # ⛔ A process the suite starts, so that what is read is the machine's own
        # table and not the shape a fixture gave one.
        quoted = "sleep 60; echo \"it's a-claiming-command\""
        for subject in ("call", "tree"):
            where = fresh(f"background-process-{subject}")
            config = _a_config([_a_resource(cap=1, subject=subject, background_end="process")])
            guard_answer(_call(quoted, background=True), config=config, now=1000.0, store=where)
            launched = _exit("PostToolUse", ".", command=quoted)
            as_block(launched["tool_input"])["run_in_background"] = True
            work = subprocess.Popen(
                ["sh", "-c", "eval " + shlex.quote(quoted)], start_new_session=True,
                stdout=subprocess.DEVNULL,
            )
            try:
                said = _process_recorded(config, launched, "PostToolUse", now=1000.0, store=where)
                check(f"{subject}: the launched process is identified", said == "", said)
                count, held = left_at(config, where, 1500.0)
                check(f"{subject}: the place is held while the process runs",
                      count == 1 and "until it expires" not in held, held)
                check(f"{subject}: and another session is refused", denied(guard_answer(
                    _call("a-claiming-command", session="another", cwd=directory),
                    config=config, now=1500.0, store=where)))
                release_answer(_exit("Stop", outside), config=config, now=1500.0, store=where)
                check(f"{subject}: and no sweep frees it", len(live_leases(where, 1500.0)) == 1)
            finally:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(work.pid, signal.SIGKILL)
                work.wait()
            check(f"{subject}: and it is free on the next reading once the process has ended",
                  guard_answer(_call("a-claiming-command", session="another", cwd=directory),
                               config=config, now=1500.0, store=where) == {})

        where = fresh("background-waited")
        config = _a_config([_a_resource(cap=1, background_end="process", wait_up_to=5)])
        guard_answer(_call("a-claiming-command", background=True), config=config, now=1000.0,
                     store=where)
        path, lease = live_leases(where, 1000.0)[0]
        lease.update(processes=[[os.getpid(), "another start"]], space=_process_space())
        _rewrite(path, lease)
        printed, status = wait_for(config, 1, store=where, clock=itertools.count(1001).__next__,
                                   rest=lambda _seconds: None)
        check("an identifier reused by an unrelated process holds no place", status == 0, printed)

        line = {9: (1, "s", "an ancestor"), 10: (9, "s", "the hook")}
        shell = "sh -c eval 'a-claiming-command --it'\"'\"'s' < /dev/null"
        def same(_pid: int, listed: str) -> str:
            return listed

        command = "a-claiming-command --it's"
        check("a child of the harness carrying the command is the process",
              launched_process(command, {**line, 11: (9, "t", shell)}, set(), 10, same)
              == [11, "t"])
        check("one belonging to another session is not",
              launched_process(command, {**line, 11: (7, "t", shell)}, set(), 10, same) is None)
        check("two that match identify neither",
              launched_process(command, {**line, 11: (9, "t", shell), 12: (9, "t", shell)},
                               set(), 10, same) is None)
        check("and one already recorded is not matched again",
              launched_process(command, {**line, 11: (9, "t", shell), 12: (9, "t", shell)},
                               {(11, "t")}, 10, same) == [12, "t"])

        where = fresh("background-two")
        config = _a_config([_a_resource(cap=1, subject="tree", background_end="process")])
        guard_answer(_call(command, background=True), config=config, now=1000.0, store=where)
        table = {**line, 11: (9, "t", shell)}
        record_process(resources(config), where, "a-session", ".", command, 1000.0,
                       table, 10, same)
        table[12] = (9, "t", shell)
        record_process(resources(config), where, "a-session", ".", command, 1000.0,
                       table, 10, same)
        del table[12]
        end_background(resources(config), where, 1001.0, ".", table=table, started=same)
        check("a tree's place outlives the second of two pieces of work, the first still running",
              len(live_leases(where, 1001.0)) == 1)
        del table[11]
        end_background(resources(config), where, 1001.0, ".", table=table, started=same)
        check("and is freed once both have ended", not live_leases(where, 1001.0))

        changes: tuple[tuple[str, Block, str], ...] = (
            ("a process never identified", {}, "not identified"),
            ("one of two never identified",
             {"processes": [[1, "s"]], "unidentified": True, "space": _process_space()},
             "not identified"),
            ("an identifier from another process space",
             {"processes": [[1, "s"]], "space": "another"}, "identifier means another"),
        )
        for label, change, reason_given in changes:
            where = fresh(f"background-{label}")
            config = _a_config([_a_resource(cap=1, ttl=120, background_end="process")])
            guard_answer(_call("a-claiming-command", background=True), config=config,
                         now=1000.0, store=where)
            path, lease = live_leases(where, 1000.0)[0]
            lease.update(change)
            _rewrite(path, lease)
            count, held = left_at(config, where, 1100.0)
            check(f"{label}: the place is held and the report says it waits for expiry",
                  count == 1 and "counting until it expires" in held and reason_given in held,
                  held)
            refusal = guard_answer(_call("a-claiming-command", session="another"), config=config,
                                   now=1100.0, store=where)
            check(f"{label}: and the refusal says so",
                  denied(refusal) and "until it expires" in reason(refusal), reason(refusal))
            count, _held = left_at(config, where, 1121.0)
            check(f"{label}: and its lifetime frees it", count == 0)

        unread = _process_ended(
            {"processes": [[1, "s"]], "space": _process_space()}, None, same)
        check("a process table that cannot be read ends nothing",
              unread[0] is False and "could not be read" in unread[1], repr(unread))

        where = fresh("background-unfound")
        config = _a_config([_a_resource(cap=1, background_end="process")])
        guard_answer(_call("a-claiming-command", background=True), config=config, now=1000.0,
                     store=where)
        launched = _exit("PostToolUse", outside, command="a-claiming-command")
        as_block(launched["tool_input"])["run_in_background"] = True
        reported = release_answer(launched, config=config, now=1000.0, store=where)
        check("a launch whose process is not found is reported at the launch",
              "counts until it expires" in str(reported.get("systemMessage", "")),
              repr(reported))

        where = fresh("background-launcher")
        config = _a_config([_a_resource(cap=1, background_end="process",
                                        claimed_by=[{"command": "a-claiming-command"}])])
        config.data["command_position"] = {
            "launchers": [{"command": "a-shell", "string_flags": ["-c"]}]}
        inner = "a-shell -c 'a-claiming-command'"
        guard_answer(_call(inner, background=True), config=config, now=1000.0, store=where)
        launched = _exit("PostToolUse", outside, command=inner)
        as_block(launched["tool_input"])["run_in_background"] = True
        reported = release_answer(launched, config=config, now=1000.0, store=where)
        check("a launch that claims through a listed launcher is looked for too",
              "counts until it expires" in str(reported.get("systemMessage", "")),
              repr(reported))
        path, lease = live_leases(where, 1000.0)[0]
        lease.update(processes=[[os.getpid(), "another start"]], unidentified=False,
                     space=_process_space())
        _rewrite(path, lease)
        check("and its ended work frees the place for a call through one",
              guard_answer(_call(inner, session="another"), config=config, now=1001.0,
                           store=where) == {})

        asked: list[dict[str, str]] = []

        def answering(code: int, printed: str) -> ShellRun:
            def run(_command: str, _root: str | Path, _limit: float,
                    told: dict[str, str] | None = None) -> tuple[int, str]:
                asked.append(told if told is not None else {})
                return code, printed
            return run

        config = _a_config([_a_resource(cap=1, ttl=120, background_end="probe", background_grace=10,
                                        background_probe="a-command-that-says")])
        for label, code, printed, asked_at, kept, said_so in (
            ("ended, past the grace", 0, "ended\n", 1011.0, 0, False),
            ("ended, inside the grace", 0, "ended\n", 1010.0, 1, False),
            ("running", 0, "running\n", 1011.0, 1, False),
            ("nothing printed", 0, "", 1011.0, 1, True),
            ("ended, and a failed exit", 1, "ended\n", 1011.0, 1, True),
            ("running, past the lifetime", 0, "running\n", 1120.0, 0, False),
        ):
            where = fresh(f"background-probe-{label}")
            guard_answer(_call("a-claiming-command", background=True), config=config,
                         now=1000.0, store=where)
            count, held = left_at(config, where, asked_at, answering(code, printed))
            check(f"a probe saying {label}: {'kept' if kept else 'freed'}",
                  count == kept and ("counting until it expires" in held) == said_so, held)
        check("and the probe is told which place it is asked about",
              bool(asked) and all(told["MJOLNIR_PLACE_COMMAND"] == "a-claiming-command"
                                  and told["MJOLNIR_PLACE_KEY"] for told in asked), repr(asked))
        check("what the probe is told reaches a command run for real",
              _run_in_shell('printf %s "$MJOLNIR_PLACE_KEY"', ".", 5,
                            {"MJOLNIR_PLACE_KEY": "a-key"}) == (0, "a-key"))
        where = fresh("background-probe-waited")
        spent = _a_config([_a_resource(cap=1, wait_up_to=60, probe="a-count", ttl=120,
                                       background_end="probe", background_grace=1,
                                       background_probe="a-command-that-says")])
        guard_answer(_call("a-claiming-command", background=True), config=spent, now=1000.0,
                     store=where, probe=_a_probe(prints="0"))
        at: list[float] = [1010.0]
        limits: list[float] = []

        def slow(_command: str, _root: str | Path, limit: float,
                 told: dict[str, str] | None = None) -> tuple[int, str]:
            if told is None:
                at[0] += 4
                return 0, "1"
            limits.append(limit)
            return 0, "running"

        def rests(seconds: float) -> None:
            at[0] += seconds

        wait_for(spent, 1, within=5, store=where, probe=slow, clock=lambda: at[0], rest=rests)
        check("a wait gives the background probe only the time its count left",
              bool(limits) and max(limits) <= 1, repr(limits))
        where = fresh("background-probe-foreground")
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where)
        check("a call not put in the background is not asked about",
              left_at(config, where, 1050.0, answering(0, "ended"))[0] == 1)

        expiries: tuple[Block, ...] = ({}, {"background_end": "expiry"})
        for expiry in expiries:
            where = fresh(f"background-expiry-{len(expiry)}")
            config = _a_config([_a_resource(cap=1, ttl=120, **expiry)])
            guard_answer(_call("a-claiming-command", background=True), config=config,
                         now=1000.0, store=where)
            launched = _exit("PostToolUse", outside, command="a-claiming-command")
            as_block(launched["tool_input"])["run_in_background"] = True
            check("expiry alone, stated or not: nothing is said at launch",
                  release_answer(launched, config=config, now=1000.0, store=where) == {})
            count, held = left_at(config, where, 1119.0)
            check("and it is held to the end of its lifetime, with nothing reported",
                  count == 1 and "until it expires" not in held, held)

        # --- the sum, and the maximum that let a third through -------------
        out.append("")
        out.append("What is compared against the cap is the sum, never the maximum:")
        where = fresh("sum")
        config = _a_config([_a_resource(cap=2, probe="a-command-that-counts-them")])
        taken = guard_answer(_call("a-claiming-command"), config=config, now=1000.0,
                             store=where, probe=_a_probe(count=1))
        check("a call joins a resource the probe already reports one of", taken == {})
        third = guard_answer(_call("a-claiming-command", session="another"), config=config,
                             now=1000.0, store=where, probe=_a_probe(count=1))
        check("and the next is refused: one reported plus one young lease is the cap",
              denied(third), repr(third)[:140])
        leases = live_leases(where, 1000.0)
        standing, keys, _added = occupancy(
            as_blocks(config.get("branch_model.exclusive_resources"))[0], leases, 1, 1000.0)
        check("the sum is what reached the cap", standing == 2, f"was {standing}")
        check("and a maximum would have left a place free",
              max(1, len(keys)) < 2, f"maximum was {max(1, len(keys))}")

        out.append("")
        out.append("A holder is counted once, whether its lease, the probe or both report it:")

        def second_call(label: str, at: float, stated: Block, count: int = 1,
                        session: str = "another",
                        cwd: str | None = None) -> tuple[Block, Path, _Loaded]:
            where = fresh(label)
            config = _a_config([_a_resource(**stated)])
            first = _call("a-claiming-command")
            later = _call("a-claiming-command", session=session)
            if cwd is not None:
                first["cwd"] = later["cwd"] = cwd
            guard_answer(first, config=config, now=1000.0, store=where, probe=_a_probe(count=0))
            answer = guard_answer(later, config=config, now=at, store=where,
                                  probe=_a_probe(count=count))
            return answer, where, config

        graced: Block = {"cap": 2, "probe": "a-command-that-counts-them", "grace": 60}
        check("a lease past its grace is not added to the probe's count",
              second_call("grace-past", 1061.0, graced)[0] == {})
        check("one exactly at its grace still is",
              denied(second_call("grace-at", 1060.0, graced)[0]))
        check("a build started outside the loop and a just-launched one count as two",
              denied(second_call("grace-young", 1001.0, graced)[0]))
        check("a project stating no grace adds every live lease, however old",
              denied(second_call("grace-unstated", 1500.0, {**graced, "grace": None})[0]))
        check("a resource with no probe is counted by its leases alone, grace or none",
              denied(second_call("grace-no-probe", 1061.0,
                                 {"cap": 1, "probe": None, "grace": 60})[0]))
        check("a tree past its grace still holds its own place at a full cap",
              second_call("grace-own", 1061.0, {**graced, "cap": 1, "subject": "tree"},
                          cwd=str(outside))[0] == {})
        _answer, where, config = second_call("grace-report", 1061.0, graced)
        printed, _ = held_report(config, now=1061.0, store=where, probe=_a_probe(count=1))
        check("the report adds only the young lease and names the one left out",
              "1 lease(s) still counting, so 2 against" in printed
              and printed.count("past its grace") == 1, " ".join(printed.split())[:200])
        printed, _ = held_report(config, now=1061.0, store=where, probe=_a_probe(code=1))
        check("and leaves none out where the count could not be established",
              "2 lease(s) still counting" in printed and "past its grace" not in printed,
              " ".join(printed.split())[:200])

        limits = []

        def _a_timed_probe(_command: str, _root: str | Path, timeout: float,
                           _told: dict[str, str] | None = None) -> tuple[int, str]:
            limits.append(timeout)
            return 0, "0\n"

        probe_count(_a_resource(probe="a-command", probe_timeout=7), outside, run=_a_timed_probe)
        probe_count(_a_resource(probe="a-command"), outside, run=_a_timed_probe)
        check("a stated probe time limit is the one used, and an unstated one is unchanged",
              limits == [7, 5], repr(limits))

        out.append("")
        out.append("A wait is bounded, holds nothing, and refuses naming who holds the places:")

        class _Clock:
            def __init__(self) -> None:
                self.at = 1000.0
                self.rests: list[float] = []

            def now(self) -> float:
                return self.at

            def rest(self, seconds: float) -> None:
                self.rests.append(seconds)
                self.at += seconds

        def waited(label: str, probe: Callable[[_Clock], ShellRun] | None = None,
                   within: float | None = None, held: bool = True, cwd: str = ".",
                   on_rest: Callable[[Path, _Clock], object] | None = None,
                   **entry: Value) -> tuple[str, int, _Clock, Path]:
            where = fresh(label)
            config = _a_config([_a_resource(cap=1, **entry)])
            if held:
                guard_answer(_call("a-claiming-command", cwd=cwd), config=config, now=1000.0,
                             store=where, probe=_a_probe(count=0))
            clock = _Clock()

            def rest(seconds: float) -> None:
                clock.rest(seconds)
                if on_rest:
                    on_rest(where, clock)

            report, status = wait_for(config, 1, within=within, cwd=cwd, store=where,
                                      probe=probe(clock) if probe else _a_probe(count=0),
                                      clock=clock.now, rest=rest)
            return report, status, clock, where

        report, status, clock, where = waited("wait-out", wait_up_to=7)
        check("a wait that runs out refuses", status == 1, report[:140])
        check("naming who holds the place", "session a-session" in report, report[:200])
        check("and never past its bound", clock.at == 1007.0, str(clock.at))
        check("and it wrote no lease of its own", len(live_leases(where, 1000.0)) == 1)
        _r, _s, clock, _w = waited("wait-within", wait_up_to=60, within=3)
        check("a caller with less time waits that long and no longer", clock.at == 1003.0,
              str(clock.at))
        _r, _s, clock, _w = waited("wait-within-more", wait_up_to=5, within=60)
        check("and one with more is still held to the bound", clock.at == 1005.0, str(clock.at))
        report, status, clock, _w = waited(
            "wait-freed", wait_up_to=60,
            on_rest=lambda where, _c: release(where, "a-session", "session", "", 1000.0))
        check("a place given back ends the wait", status == 0 and clock.at == 1002.0, report)
        report, status, clock, _w = waited("wait-expired", wait_up_to=60, ttl=5)
        check("and so does a lease that expires", status == 0 and clock.at < 1010.0, report)
        report, status, clock, _w = waited("wait-none")
        check("a resource stating no wait is refused at once", status == 1 and not clock.rests
              and "states no wait" in report, report)
        report, status, clock, _w = waited("wait-null", wait_up_to=None)
        check("and one stating refuse is the same", status == 1 and not clock.rests, report)
        report, status, clock, _w = waited("wait-free", held=False, wait_up_to=60)
        check("a free place is answered without resting", status == 0 and not clock.rests, report)
        report, status, clock, _w = waited("wait-own", wait_up_to=60, subject="tree",
                                           cwd=str(outside))
        check("a tree already holding its place is not made to wait",
              status == 0 and not clock.rests, report)
        limits_given: list[float] = []

        def slowly(clock: _Clock) -> ShellRun:
            def run(_command: str, _root: str | Path, limit: float,
                    _told: dict[str, str] | None = None) -> tuple[int, str]:
                limits_given.append(limit)
                clock.at += 4
                return 0, "1\n"
            return run

        where = fresh("wait-slow")
        config = _a_config([_a_resource(cap=1, probe="a-command", wait_up_to=9)])
        # ⛔ A session's lease beside the probe's count, so the wait has a holder that can
        # leave and rests: a count with no lease behind it is stopped at once (issue 727).
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where,
                     probe=_a_probe(count=0))
        clock = _Clock()
        report, status = wait_for(config, 1, store=where, probe=slowly(clock), clock=clock.now,
                                  rest=clock.rest)
        check("a probe is given no longer than the wait has left",
              status == 1 and limits_given == [5, 3.0], f"{status} {limits_given}")
        report, status = wait_for(config, 1, store=where, probe=_a_probe(code=1),
                                  clock=_Clock().now, rest=_Clock().rest)
        check("a count nobody can read is reported and not waited on",
              status == 0 and "no place" in report, report)
        limits_given.clear()
        clock = _Clock()
        wait_for(config, 1, within=3, store=where, probe=slowly(clock), clock=clock.now,
                 rest=clock.rest)
        check("and the first one no longer than its caller has", limits_given == [3],
              repr(limits_given))
        for seconds in (0, -1, float("nan")):
            check(f"a caller with {seconds} seconds is misuse",
                  wait_for(config, 1, within=seconds, store=where)[1] == 2)
        check("a resource that is not stated is misuse",
              wait_for(config, 2, store=where)[1] == 2)

        out.append("")
        out.append("A wait no holder will end stops at once, and every holder is named with its "
                   "kind:")
        stack = "the main checkout's stack"
        naming = _a_probe(prints=f"{stack}\n")

        def unowned(label: str, probe: ShellRun, held: bool = False,
                    **entry: Value) -> tuple[str, int, _Clock, Path, _Loaded]:
            where = fresh(label)
            stated: Block = {"cap": 1, "probe": "a-command", "wait_up_to": 3600}
            stated.update(entry)
            config = _a_config([_a_resource(**stated)])
            if held:
                guard_answer(_call("a-claiming-command"), config=config, now=1000.0,
                             store=where,
                             probe=_a_probe(prints="" if stated.get("probe_prints") else "0\n"))
            clock = _Clock()
            report, status = wait_for(config, 1, store=where, probe=probe, clock=clock.now,
                                      rest=clock.rest)
            return report, status, clock, where, config

        report, status, clock, _w, _c = unowned("unowned-named", naming, probe_prints="holders")
        check("a probe's holder with no lease behind it stops the wait within one reading",
              status == 1 and not clock.rests, report[:200])
        check("naming the holder as the probe's, inferred, and the person's call",
              f"{stack}, the probe's" in report and "inferred" in report
              and "person's call" in report, report)
        report, status, clock, _w, _c = unowned("unowned-count", _a_probe(count=1))
        check("a counting probe's place with no lease stops it too, said to be unnamed",
              status == 1 and not clock.rests and "unnamed" in report, report)
        report, status, clock, _w, _c = unowned(
            "unowned-standing", naming, held=True, probe_prints="holders",
            standing=["main checkout"])
        check("a holder the project marks standing stops it even beside a session's lease",
              status == 1 and not clock.rests and "stated" in report
              and "stated standing by the project" in report, report)
        report, status, clock, _w, _c = unowned(
            "unowned-leased", naming, held=True, probe_prints="holders", ttl=7200)
        check("a probe's holder beside a session's lease is still waited on",
              status == 1 and bool(clock.rests) and "inferred" not in report, report[:200])
        report, status, clock, _w, _c = unowned(
            "unowned-later", _a_probe(count=1), held=True, ttl=5, wait_up_to=60)
        check("a lease ending mid-wait leaves work that may be ending, so the wait runs on",
              status == 1 and clock.at == 1060.0 and "inferred" not in report,
              f"{clock.at} {report[:200]}")
        report, status, clock, _w, _c = unowned(
            "unowned-leased", naming, held=True, probe_prints="holders", ttl=7200)
        check("and the refusal after the bound names each holder with its kind",
              "a lease of session a-session" in report and f"{stack}, the probe's" in report,
              report)
        lined = _a_config([_a_resource(cap=1, probe="a-command", wait_up_to=3600,
                                       wait_holds_for=30, probe_prints="holders")])
        where = fresh("unowned-lined")
        clock = _Clock()
        report, status = wait_for(lined, 1, session="first", store=where, probe=naming,
                                  clock=clock.now, rest=clock.rest)
        check("a stopped wait leaves no place in line behind it",
              status == 1 and not live_tickets(where, "a-held-thing", clock.at), report[:200])
        _r, _s, _c2, where, config = unowned("unowned-held", naming, held=True,
                                             probe_prints="holders", ttl=7200)
        printed, _ = held_report(config, now=1000.0, store=where, probe=naming)
        check("the report names the session's lease and the probe's holder, each as its kind",
              "a lease of session a-session" in printed and f"{stack}, the probe's" in printed,
              printed)
        check("⛔ and the claiming route beside them, a pattern-form `claimed_by` as its pattern",
              "claimed through: a call matching `a-claiming-command`" in printed, printed)
        routed = _a_config([_a_resource(cap=1, probe="a-command", probe_prints="holders",
                                        claimed_by=[{"command": "./a-wrapper",
                                                     "args_match": "^up"},
                                                    {"command": "a-deploy"}])])
        printed, _ = held_report(routed, now=1000.0, store=fresh("held-route-list"),
                                 probe=naming)
        check("⛔ a list-form `claimed_by` names each command with its argument pattern, beside "
              "the probe's holders",
              "claimed through: `./a-wrapper` with arguments matching `^up`; `a-deploy`"
              in printed and f"{stack}, the probe's" in printed, printed)
        lined_count, lined_holders, _none = probe_reading(
            _a_resource(probe="a-command", probe_prints="holders"), outside,
            run=_a_probe(prints="one\n\ntwo\n"))
        check("a probe printing holders counts them by line",
              lined_count == 2 and lined_holders == ["one", "two"])

        # ⛔ The guard answers at once whatever a resource states: waiting in a
        # hook is what its own time limit ends.
        guarding: tuple[tuple[str, Block, bool], ...] = (
            ("wait-guard", {"wait_up_to": 600}, True), ("wait-guard-none", {}, False))
        for label, waits_stated, named in guarding:
            where = fresh(label)
            config = _a_config([_a_resource(cap=1, **waits_stated)])
            guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where)
            before = time.monotonic()
            answered = guard_answer(_call("a-claiming-command", session="another"),
                                    config=config, now=1000.0, store=where)
            check(f"{label}: a full resource is refused without waiting",
                  denied(answered) and time.monotonic() - before < 5)
            check(f"{label}: the wait is " + ("named" if named else "not named"),
                  ("wait --resource 1" in reason(answered)) is named, reason(answered)[-160:])

        out.append("")
        out.append("A resource that keeps a line serves its waits in arrival order, each one "
                   "ending holding its place:")
        lined = _a_config([_a_resource(cap=1, wait_up_to=1, wait_holds_for=30)])
        where = fresh("line")
        shared = _Clock()

        def claim(session: str) -> Block:
            return guard_answer(_call("a-claiming-command", session=session), config=lined,
                                now=shared.at, store=where)

        def wait_as(session: str) -> tuple[str, int]:
            return wait_for(lined, 1, session=session, store=where, clock=shared.now,
                            rest=shared.rest)

        def done(session: str) -> None:
            release(where, session, "call", "a-claiming-command", shared.at)

        check("a holder is admitted", not denied(claim("holder")))
        refused = claim("first")
        check("a full resource with a line names the wait with the session it holds for",
              denied(refused) and '--session "first"' in reason(refused), reason(refused)[-220:])
        check("a refused caller that never waits takes no ticket",
              live_tickets(where, "a-held-thing", shared.at) == [])
        for session in ("first", "second", "third"):
            report, status = wait_as(session)
            check(f"{session}: a wait that runs out keeps its place in line",
                  status == 1 and "in line" in report, report[-160:])
        order = [t.get("session") for _p, t in live_tickets(where, "a-held-thing", shared.at)]
        check("the line is the order the waits began in", order == ["first", "second", "third"],
              repr(order))
        done("holder")
        report, status = wait_as("third")
        check("a place coming back is not taken by a waiter behind others", status == 1,
              report[:160])
        report, status = wait_as("second")
        check("nor by the second", status == 1, report[:160])
        check("a caller that never waited is refused while the line holds the place",
              denied(claim("fourth")), reason(claim("fourth"))[-160:])
        report, status = wait_as("first")
        check("the first arrival's wait ends holding the place", status == 0 and "held" in report,
              report)
        check("and a session arriving at that moment is refused", denied(claim("fourth")))
        check("the waiter's next claiming call is the one admitted", not denied(claim("first")))
        check("and the place it was handed is the one it holds, not a second",
              len([1 for _p, lease in live_leases(where, shared.at)
                   if lease.get("resource") == "a-held-thing"]) == 1)
        done("first")
        report, status = wait_as("third")
        check("the third still waits behind the second", status == 1, report[:160])
        report, status = wait_as("second")
        check("and the second is served next", status == 0, report)
        claim("second")
        done("second")
        report, status = wait_as("third")
        check("and the third after it", status == 0, report)

        where = fresh("line-stale")
        stale = _Clock()
        guard_answer(_call("a-claiming-command", session="holder"), config=lined,
                     now=stale.at, store=where)
        wait_for(lined, 1, session="gone", store=where, clock=stale.now, rest=stale.rest)
        stale.at += 31
        check("a place in line nobody keeps is given up after `wait_holds_for`",
              live_tickets(where, "a-held-thing", stale.at) == [])
        where = fresh("line-unclaimed")
        unclaimed = _Clock()
        wait_for(lined, 1, session="idle", store=where, clock=unclaimed.now,
                 rest=unclaimed.rest)
        check("a free place is held for the waiter",
              len(live_leases(where, unclaimed.at)) == 1)
        check("and given back when no call comes for it",
              live_leases(where, unclaimed.at + 31) == [])
        check("a wait for a resource keeping a line names its session or is misuse",
              wait_for(lined, 1, store=where)[1] == 2)

        treed = _a_config([_a_resource(cap=2, subject="tree", wait_up_to=1,
                                       wait_holds_for=30)])
        where = fresh("line-tree")
        trees = {name: fresh(f"line-tree-{name}") for name in ("t", "x", "y", "c")}
        in_sibling = _Clock()

        def claim_in(session: str, tree: str) -> Block:
            return guard_answer(_call("a-claiming-command", session=session,
                                      cwd=str(trees[tree])),
                                config=treed, now=in_sibling.at, store=where)

        claim_in("x", "x")
        claim_in("y", "y")
        wait_for(treed, 1, session="a", cwd=str(trees["t"]), store=where, clock=in_sibling.now,
                 rest=in_sibling.rest)
        for holder in ("x", "y"):
            release(where, holder, "call", "a-claiming-command", in_sibling.at)
        claim_in("b", "t")
        wait_for(treed, 1, session="a", cwd=str(trees["t"]), store=where, clock=in_sibling.now,
                 rest=in_sibling.rest)
        check("a waiter whose tree came to hold a place leaves the line, so its ticket holds "
              "no second place",
              live_tickets(where, "a-held-thing", in_sibling.at) == []
              and not denied(claim_in("c", "c")))
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        check("the least `wait_holds_for` the reader admits outlasts the longest gap between "
              "two of a waiter's readings",
              reader.WAIT_HOLDS_LEAST >= WAIT_REST + 8,
              f"{reader.WAIT_HOLDS_LEAST} against {WAIT_REST} + 8")

        unlined = _a_config([_a_resource(cap=1, wait_up_to=1)])
        where = fresh("no-line")
        plain = _Clock()
        guard_answer(_call("a-claiming-command", session="holder"), config=unlined,
                     now=plain.at, store=where)
        wait_for(unlined, 1, session="first", store=where, clock=plain.now, rest=plain.rest)
        release(where, "holder", "call", "a-claiming-command", plain.at)
        check("a resource stating no line keeps none, so a caller that never waited is "
              "admitted as before",
              not denied(guard_answer(_call("a-claiming-command", session="fourth"),
                                      config=unlined, now=plain.at, store=where))
              and not list(where.glob("*.ticket")))
        report, status = wait_for(unlined, 1, store=where, clock=plain.now, rest=plain.rest)
        check("and its wait still holds nothing and needs no session",
              status == 1 and "in line" not in report, report[:160])

        out.append("")
        out.append("Projects stating one `shared_as` hold one count and one line:")
        _shared_cases(check, fresh, outside)

        out.append("")
        out.append("Identical commands of one session each hold a place of their own:")
        _identical_cases(check, fresh, outside, "as-shipped")
        _planted_identical(check, fresh, outside)
        stated = _surface_text()
        check("⛔ § 7 and § 10 say alike what identical calls hold",
              check_a_call_holds_its_own_place(stated) == [],
              "; ".join(check_a_call_holds_its_own_place(stated)))
        for label, was, now_says in (
            ("a second place refused to any key", "Under `subject: tree` a call from a tree "
             "already in its place takes no second", "A call under its key takes no second"),
            ("identical commands left out of `subject`",
             "releases its own, identical commands included", "releases its own"),
        ):
            check(f"⛔ and reddens on {label}", check_a_call_holds_its_own_place(
                _plant_across_lines(stated, was, now_says)) != [])

        out.append("")
        out.append("A count that could not be established holds nothing, and says so:")
        where = fresh("unestablished")
        config = _a_config([_a_resource(cap=1, probe="a-command-that-counts-them")])
        for label, probe in (
            ("a probe that exits non-zero", _a_probe(code=1)),
            ("a probe that prints something that is not a count", _a_probe(prints="lots\n")),
            ("a probe that prints nothing at all", _a_probe(prints="")),
        ):
            answered = guard_answer(_call("a-claiming-command"), config=config, now=1000.0,
                                    store=where, probe=probe)
            check(f"{label}: the call proceeds", not denied(answered))
            check(f"{label}: and the answer says no place was held",
                  "no place was held" in str(answered.get("systemMessage", "")),
                  repr(answered)[:140])
        check("and nothing was written, so no place is held by a count nobody read",
              not live_leases(where, 1000.0))

        out.append("")
        out.append("`probe: null` is a stated absence and not a count of zero:")
        where = fresh("null-probe")
        config = _a_config([_a_resource(cap=1, probe=None)])
        check("the first call takes the only place",
              guard_answer(_call("a-claiming-command"), config=config, now=1000.0,
                           store=where) == {})
        check("and the second is refused on the leases alone",
              denied(guard_answer(_call("a-claiming-command", session="another"),
                                  config=config, now=1000.0, store=where)))

        # --- room for one more --------------------------------------------
        #
        # The resource below reports a count of its own and a room answer of its own, and
        # the stand-in keeps every command it was handed, so an answer that was never asked
        # for is told from one that was asked for and ignored.
        class _Machine:
            def __init__(self, room: str | list[str] = "room", held: int = 0,
                         code: int = 0) -> None:
                self.room, self.held, self.code = room, held, code
                self.calls: list[tuple[str, float, dict[str, str]]] = []
                self.inside: Callable[[], object] | None = None
                self.count_prints: str | None = None

            def __call__(self, command: str, _root: str | Path, timeout: float,
                         told: dict[str, str] | None = None, /) -> tuple[int, str]:
                self.calls.append((command, timeout, dict(told or {})))
                if command != "a-room-command":
                    return 0, f"{self.held}\n" if self.count_prints is None else self.count_prints
                inside, self.inside = self.inside, None
                if inside is not None:
                    inside()
                if isinstance(self.room, list):
                    said = self.room.pop(0) if len(self.room) > 1 else self.room[0]
                else:
                    said = self.room
                if said == "hangs":
                    raise subprocess.TimeoutExpired(command, timeout)
                return self.code, said

            def asked(self) -> int:
                return sum(1 for command, _limit, _told in self.calls
                           if command == "a-room-command")

        def roomy(**overrides: Value) -> Block:
            return _a_resource(**{"probe": "a-count-command", "room": "a-room-command",
                                  "room_grace": 60, **overrides})

        def asks(where: Path, machine: ShellRun, session: str = "a-session", now: float = 1000.0,
                 cwd: str = ".", entries: list[Block] | None = None,
                 asks_by: float | None = None) -> Block:
            return capacity_guard(
                _a_config([*(entries if entries is not None else [roomy()])]),
                "a-claiming-command", session, cwd, False, now=now, store=where, probe=machine,
                asks_by=asks_by)

        def kept_room(where: Path) -> list[Path]:
            return list(where.glob("*.room"))

        out.append("")
        out.append("A resource stating `room` admits nobody the project's command has no room "
                   "for, and the cap still decides first:")
        where = fresh("room-none")
        full_machine = _Machine("no room\n3 units free\n5 units needed\n")
        answered = asks(where, full_machine)
        check("no room within the cap is a refusal", denied(answered), repr(answered)[:200])
        check("which carries what the command printed",
              "3 units free 5 units needed" in reason(answered), reason(answered))
        check("and does not read as a full cap",
              "no room for one more" in reason(answered)
              and "at its cap" not in reason(answered) and "fully held" not in reason(answered),
              reason(answered))
        check("and leaves neither a place nor room kept",
              not live_leases(where, 1000.0) and not kept_room(where))
        told_first = full_machine.calls[-1][2]
        asks(where, full_machine)
        told_again = full_machine.calls[-1][2]
        check("the command is told which place asks, each identical call by a key of its own",
              all(re.fullmatch(r"[0-9a-f]{16}", told["MJOLNIR_PLACE_KEY"])
                  and told["MJOLNIR_PLACE_COMMAND"] == "a-claiming-command"
                  for told in (told_first, told_again))
              and told_first["MJOLNIR_PLACE_KEY"] != told_again["MJOLNIR_PLACE_KEY"],
              repr([told_first, told_again]))
        uncounted = _Machine("no room\n")
        uncounted.count_prints = "lots\n"
        check("no room refuses where how many are held is not established either",
              denied(asks(where, uncounted)))
        check("whatever unit the project's words are in, the first line alone decides",
              denied(asks(where, _Machine("no room\n3 lots of another unit\n")))
              and not denied(asks(where, _Machine("room\n3 lots of another unit\n"))))

        where = fresh("room-at-cap")
        machine = _Machine(held=2)
        answered = asks(where, machine)
        check("room does not admit a call over the cap",
              denied(answered) and "at its cap of 2" in reason(answered)
              and "no room for one more" not in reason(answered), reason(answered))
        check("and the command is not run, neither answer being able to admit it",
              machine.asked() == 0, repr(machine.calls))
        two_things = [_a_resource(name="a-full-thing", cap=1, probe="a-count-command"), roomy()]
        of_each = _Machine("no room\n", held=1)
        answered = asks(fresh("room-both"), of_each, entries=two_things)
        check("a call refused by a cap and by room is told of each",
              "a-full-thing is at its cap" in reason(answered)
              and "a-held-thing, with 1 of its 2 places held" in reason(answered),
              reason(answered))
        where = fresh("room-undone")
        answered = asks(where, _Machine(held=1),
                        entries=[roomy(), _a_resource(name="a-full-thing", cap=1,
                                                      probe="a-count-command")])
        check("a place and its room are given back where a later resource refuses the call",
              denied(answered) and not live_leases(where, 1000.0) and not kept_room(where))

        out.append("")
        out.append("Room one call was admitted on is not given to another before it can show:")
        where = fresh("room-inside")
        machine = _Machine()
        during: list[Block] = []
        machine.inside = lambda: during.append(asks(where, machine, session="another"))
        first = asks(where, machine)
        check("a call admitted while another was being asked about is the only one admitted",
              [denied(during[0]), denied(first)] == [False, True], repr([during, first])[:300])
        where = fresh("room-barrier")
        machine = _Machine()
        gate = threading.Barrier(2, timeout=10)
        answers: dict[str, Block] = {}

        class _Together(_Machine):
            def __call__(self, command: str, root: str | Path, timeout: float,
                         told: dict[str, str] | None = None, /) -> tuple[int, str]:
                if command == "a-room-command":
                    gate.wait()
                return super().__call__(command, root, timeout, told)

        together = _Together()
        threads = [
            threading.Thread(target=lambda name=name: answers.update(
                {name: asks(where, together, session=name)}))
            for name in ("one", "two")
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(20)
        check("two calls told of the same room at one moment are not both admitted",
              len(answers) == 2 and sum(not denied(one) for one in answers.values()) <= 1,
              repr(answers)[:300])

        where = fresh("room-stale-reading")
        machine = _Machine()

        def settles_meanwhile() -> None:
            during.append(asks(where, machine, session="another", now=940.3))
            time.sleep(0.6)

        machine.inside = settles_meanwhile
        during.clear()
        answered = asks(where, machine)
        check("a call whose reading began before another's use could show is refused, though "
              "it ended after", not denied(during[0]) and denied(answered), repr(answered)[:240])

        where = fresh("room-kept")
        machine = _Machine()
        check("the first is admitted", not denied(asks(where, machine)))
        answered = asks(where, machine, session="another", now=1030.0)
        check("a second inside `room_grace` is refused, and told for how long",
              denied(answered) and "admitted 30s ago, for another" in reason(answered),
              reason(answered))
        release(where, "a-session", "session", "", 1031.0)
        check("still so once the first call has finished, what it started may be growing",
              denied(asks(where, machine, session="another", now=1040.0)))
        check("and so is the same command of the same session, a second holder like any other",
              denied(asks(where, machine, now=1041.0)))
        check("and once it can show, the command is asked and the call admitted",
              not denied(asks(where, machine, session="another", now=1062.0)))

        out.append("")
        out.append("An answer that is neither word is reported and the cap decides:")
        for label, prints, code in (
            ("a command that exits non-zero printing `room`", "room\n", 1),
            ("one that exits non-zero printing `no room`", "no room\n", 1),
            ("one that runs past its limit", "hangs", 0),
            ("one that prints nothing", "", 0),
            ("one that prints a word beginning as an answer does", "roomy\n", 0),
            ("one that prints another word", "yes\n", 0),
        ):
            where = fresh(f"room-unsaid-{label}")
            answered = asks(where, _Machine(prints, code=code))
            said = str(answered.get("systemMessage", ""))
            check(f"{label}: the call proceeds and the answer says why",
                  not denied(answered) and "whether there is room was not established (" in said
                  and "on the cap alone" in said, repr(answered)[:240])
            check(f"{label}: and at the cap it is refused",
                  denied(asks(fresh(f"room-unsaid-full-{label}"),
                              _Machine(prints, held=2, code=code))))

        out.append("")
        out.append("A room command that hangs costs its own limit and never the guard's:")
        where = fresh("room-hangs")
        mark = Path(directory) / "room-hangs-pid"
        hanging = roomy(room=f"sleep 60 & echo $! > '{mark}'; wait", room_timeout=1, probe=None)
        begun_at = time.monotonic()
        answered = capacity_guard(_a_config([hanging]), "a-claiming-command", "a-session", ".",
                                  False, now=1000.0, store=where)
        hung_for = time.monotonic() - begun_at
        check("the call is answered at the limit, with the report",
              hung_for < 5 and "still running after 1s" in str(answered.get("systemMessage", "")),
              f"{hung_for:.1f}s {answered!r}"[:240])

        def ends(left: Path) -> bool:
            """Whether the process a stopped command wrote down is gone, given time to go."""
            for _try in range(50):
                table = process_table()
                if table is not None and int(left.read_text(encoding="utf-8")) not in table:
                    return True
                time.sleep(0.1)
            return False

        check("and what the command started is ended with it", ends(mark))
        slow_count = roomy(probe=f"sleep 60 & echo $! > '{mark}'; wait", probe_timeout=1,
                           room="echo room")
        answered = capacity_guard(_a_config([slow_count]), "a-claiming-command", "a-session", ".",
                                  False, now=1000.0, store=fresh("room-slow-count"))
        check("a count beside `room` that hangs is ended whole too", ends(mark)
              and "no place was held" in str(answered.get("systemMessage", "")),
              repr(answered)[:240])
        check("a real command's two answers are read",
              [(read.room, read.words) for read in (
                  room_reading(roomy(room=f"echo '{word}'; echo why"), ".", "", "")
                  for word in (HAS_ROOM, NO_ROOM))] == [(True, "why"), (False, "why")])
        machine = _Machine()
        answered = asks(fresh("room-no-time"), machine, asks_by=time.monotonic() - 1)
        check("with no time left nothing is run, and the answer says so",
              machine.calls == [] and not denied(answered)
              and "time for asking had run out" in str(answered.get("systemMessage", "")),
              repr(answered)[:240])
        machine = _Machine()
        asks(fresh("room-little-time"), machine, asks_by=time.monotonic() + 3)
        check("with little left, no command is given more than that",
              len(machine.calls) == 2 and all(limit <= 3 for _c, limit, _t in machine.calls),
              repr(machine.calls))
        check("the last ask ends inside the limit the carrier registers for the guard",
              GUARD_ASKS_BY + 5 <= _whole(_registered_timeout(GUARD_EVENT), 0))
        check("and the least `wait_holds_for` beside `room` outlasts a waiter's longest gap",
              reader.WAIT_HOLDS_LEAST_ASKING_ROOM >= WAIT_REST + 8 + 8 + BACKGROUND_BUDGET)

        out.append("")
        out.append("A wait is ended by room coming back, in arrival order, and says which of "
                   "the two held it:")
        room_line = roomy(wait_up_to=10, wait_holds_for=30)

        def waits(where: Path, machine: ShellRun, session: str, clock: _Clock,
                  **overrides: Value) -> tuple[str, int]:
            return wait_for(_a_config([{**room_line, **overrides}]), 1, session=session,
                            store=where, probe=machine, clock=clock.now, rest=clock.rest)

        def arrives(where: Path, machine: ShellRun, session: str, clock: _Clock) -> Block:
            return asks(where, machine, session=session, now=clock.at, entries=[room_line])

        where, clock = fresh("room-line"), _Clock()
        machine = _Machine("no room\ntoo little\n")
        report, status = waits(where, machine, "first", clock)
        check("a wait that ran out for want of room says room held it and not the cap",
              status == 1 and "no room for one more, with 0 of its 2" in report
              and "too little" in report and "at its cap" not in report, report)
        before_asks = machine.asked()
        report, status = waits(where, machine, "second", clock)
        check("a waiter behind another is not asked about", status == 1
              and machine.asked() == before_asks and "ahead of it" in report, report)
        machine.room = "room\n"
        answered = arrives(where, machine, "fourth", clock)
        check("a later arrival is refused though the cap has places and there is room",
              denied(answered) and "in line ahead" in reason(answered), reason(answered))
        machine.room = ["no room\n", "room\n"]
        began_at = clock.at
        report, status = waits(where, machine, "first", clock)
        check("room coming back ends the first one's wait within its bound, no lease ending",
              status == 0 and "is held for this session" in report and clock.at - began_at <= 4,
              report)
        report, status = waits(where, machine, "second", clock, wait_up_to=2)
        check("the second is not handed the room the first was", status == 1
              and "kept for session first" in report, report)
        check("nor is a caller that never waited", denied(arrives(where, machine, "fourth", clock)))
        machine.room = "no room\ngone again\n"
        answered = arrives(where, machine, "first", clock)
        check("a handed place is refused where the room has gone, and the answer says so",
              denied(answered) and "gone again" in reason(answered)
              and "given back" in reason(answered), reason(answered))
        order = [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
        check("and its session is in line where it stood", order == ["first", "second"],
              repr(order))
        machine.room = "room\n"
        waits(where, machine, "first", clock)
        ran_out = _Machine("room\n", held=1)

        def runs_out_meanwhile() -> None:
            for path, lease in live_leases(where, clock.at):
                if lease.get("handed"):
                    path.unlink()
            asks(where, ran_out, session="fifth", now=clock.at, entries=[_a_resource()])

        ran_out.inside = runs_out_meanwhile
        check("a handed place that runs out while its call is asked about costs no turn in line",
              denied(arrives(where, ran_out, "first", clock))
              and [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
              == ["first", "second"], repr(live_tickets(where, "a-held-thing", clock.at)))
        release(where, "fifth", "session", "", clock.at)
        waits(where, machine, "first", clock)
        check("the wait run again hands it over, and its call is admitted",
              not denied(arrives(where, machine, "first", clock)))
        check("on one place, the one it was handed",
              len(live_leases(where, clock.at)) == 1 and len(kept_room(where)) == 1)

        where, clock = fresh("room-line-raced"), _Clock()
        machine = _Machine()
        machine.inside = lambda: _reserve_room(room_line, where, "a-key", "asked-earlier",
                                               "a-command", clock.at)
        report, status = waits(where, machine, "first", clock)
        check("a waiter gives way to a call admitted while it was asked about", status == 1
              and "its room is kept for a holder" in report
              and not live_leases(where, clock.at), report)

        where, clock = fresh("room-line-uncounted"), _Clock()
        machine = _Machine("no room\n")
        machine.count_prints = "lots\n"
        for session in ("first", "second"):
            waits(where, machine, session, clock)
        machine.room = "room\n"
        report, status = waits(where, machine, "first", clock)
        check("with the count unread, room coming back still leaves the first one first",
              status == 0 and "first in line" in report
              and denied(arrives(where, machine, "second", clock)), report)
        full_thing = _a_resource(name="a-full-thing", cap=1, probe=None)
        asks(where, machine, session="fifth", now=clock.at, entries=[full_thing])
        answered = asks(where, machine, session="first", now=clock.at,
                        entries=[room_line, full_thing])
        check("a later resource refusing that call leaves it first in line", denied(answered)
              and [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
              == ["first", "second"], repr(answered)[:240])
        check("and its call is admitted and leaves the line",
              not denied(arrives(where, machine, "first", clock))
              and [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
              == ["second"])

        where, clock = fresh("room-line-cap"), _Clock()
        report, status = waits(where, _Machine(held=2), "first", clock, probe_prints="count")
        check("a wait the cap held says the cap", status == 1 and "at its cap of 2" in report
              and "no room for one more" not in report, report)
        where, clock = fresh("room-line-cut"), _Clock()
        machine = _Machine(["no room\nthe whole answer\n", "hangs"])
        report, status = waits(where, machine, "first", clock, wait_up_to=3)
        check("an ask the wait's own end cut short hands nothing over", status == 1
              and "the whole answer" in report and not live_leases(where, clock.at), report)
        where, clock = fresh("room-unlined"), _Clock()
        unlined_room = _a_config([roomy(wait_up_to=10)])
        machine = _Machine(["no room\n", "room\n"])
        report, status = wait_for(unlined_room, 1, store=where, probe=machine, clock=clock.now,
                                  rest=clock.rest)
        check("with no line kept, a wait for room ends holding nothing",
              status == 0 and "not held" in report and clock.at == 1002.0
              and not live_leases(where, clock.at), report)
        where, clock = fresh("room-wait-uncounted"), _Clock()
        machine = _Machine("no room\n")
        machine.count_prints = "lots\n"
        report, status = waits(where, machine, "first", clock)
        check("a wait for room outlasts a count that is not established", status == 1
              and "no room for one more" in report and "is unestablished" in report, report)

        out.append("")
        out.append("A tree already in its place is not asked for room again:")
        where = fresh("room-own")
        one_tree, other_tree = fresh("room-own-tree"), fresh("room-other-tree")
        in_trees = [roomy(subject="tree")]
        asks(where, _Machine(), cwd=str(one_tree), entries=in_trees)
        machine = _Machine("no room\n")
        check("its second call is admitted, whichever session makes it",
              not denied(asks(where, machine, session="another", cwd=str(one_tree), now=1200.0,
                              entries=in_trees)) and machine.asked() == 0)
        check("another tree is refused", denied(
            asks(where, machine, session="another", cwd=str(other_tree), now=1200.0,
                 entries=in_trees)))

        where = fresh("room-own-again")
        asks(where, _Machine(), cwd=str(one_tree), entries=in_trees)
        release(where, "a-session", "session", "", 1005.0)
        check("a tree whose first call has finished is not kept off by its own room",
              not denied(asks(where, _Machine(), cwd=str(one_tree), now=1010.0, entries=in_trees))
              and denied(asks(where, _Machine(), cwd=str(other_tree), now=1010.0,
                              entries=in_trees)))

        where, clock = fresh("room-own-handed"), _Clock()
        lined_tree = {**room_line, "subject": "tree"}
        machine = _Machine()
        wait_for(_a_config([lined_tree]), 1, session="one", cwd=str(one_tree), store=where,
                 probe=machine, clock=clock.now, rest=clock.rest)
        check("a place handed to one session of a tree is taken by the other's call",
              not denied(asks(where, machine, session="two", cwd=str(one_tree), now=1001.0,
                              entries=[lined_tree])))
        machine.room = "no room\n"
        check("and the first one's call is then in the tree's place, not asked about",
              not denied(asks(where, machine, session="one", cwd=str(one_tree), now=1002.0,
                              entries=[lined_tree])) and len(live_leases(where, 1002.0)) == 1)
        where, clock = fresh("room-own-handed-raced"), _Clock()
        machine = _Machine()
        wait_for(_a_config([lined_tree]), 1, session="one", cwd=str(one_tree), store=where,
                 probe=machine, clock=clock.now, rest=clock.rest)
        machine = _Machine(["room\n", "no room\n"])
        machine.inside = lambda: asks(where, machine, session="two", cwd=str(one_tree), now=1001.0,
                                      entries=[lined_tree])
        check("a handed place the tree's other call took meanwhile is not given back under it",
              not denied(asks(where, machine, session="one", cwd=str(one_tree), now=1001.0,
                              entries=[lined_tree]))
              and [lease.get("session") for _p, lease in live_leases(where, 1001.0)] == ["two"],
              repr(live_leases(where, 1001.0)))
        where = fresh("room-own-together")
        machine = _Machine(["room\n", "no room\n"])
        machine.inside = lambda: asks(where, machine, session="two", cwd=str(one_tree),
                                      entries=in_trees)
        check("of two calls of one tree together, the later answer refuses neither",
              not denied(asks(where, machine, session="one", cwd=str(one_tree), entries=in_trees))
              and machine.asked() == 2 and len(live_leases(where, 1000.0)) == 1)

        where, clock = fresh("room-own-turn"), _Clock()
        waits(where, _Machine("no room\n"), "one", clock, subject="tree")
        waits(where, _Machine("no room\n"), "two", clock, subject="tree")
        waits(where, _Machine(), "one", clock, subject="tree")
        full_thing_too = [lined_tree, _a_resource(name="a-full-thing", cap=1,
                                                  probe="a-count-command")]
        check("a tree's place taken by its other session and refused for another resource",
              denied(asks(where, _Machine(held=1), session="two", now=clock.at,
                          entries=full_thing_too)))
        order = [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
        check("leaves that session in line", order == ["two"], repr(order))
        check("and taken for good, leaves nobody in it",
              not denied(asks(where, _Machine(), session="two", now=clock.at,
                              entries=[lined_tree]))
              and live_tickets(where, "a-held-thing", clock.at) == [])
        waits(where, _Machine(), "three", clock, subject="tree")
        _in_line(lined_tree, where, "three", None, clock.at)
        asks(where, _Machine(), session="three", now=clock.at, entries=[lined_tree])
        check("nor does a call answered from its tree's place stay in line",
              live_tickets(where, "a-held-thing", clock.at) == [])

        def two_calls(where: Path, asked: ShellRun, what: str, moment: float,
                      **stated_too: Value) -> Block:
            return capacity_guard(_a_config([{**room_line, **stated_too}]),
                                  f"a-claiming-command {what}", "one", ".", False, now=moment,
                                  store=where, probe=asked)

        for label, turns_said, cap in (("no room is left", ["room\n", "no room\n"], 2),
                                       ("the cap is full", ["room\n"], 1)):
            where, clock = fresh(f"room-two-calls-{cap}"), _Clock()
            waits(where, _Machine(), "one", clock, cap=cap)
            beside: list[Block] = []
            machine = _Machine([*turns_said])

            def takes_it(where: Path = where, machine: _Machine = machine, cap: int = cap,
                         moment: float = clock.at, beside: list[Block] = beside) -> None:
                beside.append(two_calls(where, machine, "y", moment, cap=cap))

            machine.inside = takes_it
            answered = two_calls(where, machine, "x", clock.at, cap=cap)
            check(f"a handed place the session's other call took is that call's, where {label}",
                  not denied(beside[0]) and denied(answered)
                  and "given back" not in reason(answered)
                  and [one.get("command") for _p, one in live_leases(where, clock.at)]
                  == ["a-claiming-command y"]
                  and live_tickets(where, "a-held-thing", clock.at) == [],
                  f"{reason(answered)} {live_leases(where, clock.at)!r}")

        where = fresh("room-key-added")
        asks(where, _Machine(), entries=[_a_resource(probe="a-count-command")])
        answered = asks(where, _Machine(), session="another", now=1010.0)
        check("a holder of a tree whose configuration states no `room` yet keeps its room too",
              denied(answered) and "kept for a holder admitted 10s ago" in reason(answered),
              reason(answered))

        out.append("")
        out.append("Room on a resource several projects share is one room, asked about by each:")
        in_one, in_two = str(fresh("room-project-one")), str(fresh("room-project-two"))
        owners = {in_one: "an-owner/project-one", in_two: "an-owner/project-two"}

        def across(name: str, **overrides: Value) -> Block:
            return roomy(shared_as=name, probe_reaches="machine", **overrides)

        def stating(project: str, entry: Block) -> _Loaded:
            return _a_config([entry], repo=owners[project], root=project)

        def among(project: str, entry: Block, asked: ShellRun, session: str = "a-session",
                  now: float = 1000.0, use: str = "") -> Block:
            return capacity_guard(stating(project, entry), "a-claiming-command", session, project,
                                  False, now=now, probe=asked, call=use)

        def shared_places(name: str, now: float = 1000.0) -> list[Block]:
            at, _why = shared_store(name)
            return [lease for _path, lease in live_leases(at, now)] if at is not None else []

        def queue(project: str, entry: Block, session: str, asked: ShellRun,
                  ticks: _Clock) -> tuple[str, int]:
            return wait_for(stating(project, entry), 1, session=session, cwd=project,
                            probe=asked, clock=ticks.now, rest=ticks.rest)

        one_room = across("room-one")
        check("the first project's call is admitted",
              not denied(among(in_one, one_room, _Machine())))
        answered = among(in_two, one_room, _Machine(), session="another", now=1010.0)
        check("the second's is kept off the room, and told whose it is",
              denied(answered) and "kept for a holder of an-owner/project-one" in reason(answered),
              reason(answered))
        printed, _ = held_report(stating(in_two, one_room), now=1010.0, probe=_Machine())
        check("and its report names the project the room is kept for",
              " of an-owner/project-one, admitted 10s ago" in printed, printed)
        machine = _Machine("no room\n")
        check("one session's same command in the other project is a holder of its own, asked about",
              denied(among(in_two, one_room, machine, now=1100.0)) and machine.asked() == 1)

        by_tree = across("room-tree", subject="tree")
        among(in_one, by_tree, _Machine())
        among(in_two, by_tree, _Machine(), now=1100.0)
        check("and a tree of each holds a place of its own",
              len(shared_places("room-tree", 1100.0)) == 2)

        unasking = _a_resource(shared_as="room-unasked", probe="a-count-command",
                               probe_reaches="machine")
        unasked = across("room-unasked", room_grace=30)
        among(in_two, unasking, _Machine(), session="another")
        answered = among(in_one, unasked, _Machine(), now=1010.0)
        check("a holder of a project stating no `room` keeps its room by its lease",
              denied(answered) and "kept for a holder of an-owner/project-two" in reason(answered),
              reason(answered))
        check("for the asking project's own `room_grace`",
              not denied(among(in_one, unasked, _Machine(), now=1031.0)))

        among(in_two, across("room-cap", cap=1), _Machine(), session="another")
        machine = _Machine()
        answered = among(in_one, across("room-cap"), machine, now=1100.0)
        check("the smallest cap stated refuses before the command is run",
              denied(answered) and "at its cap of 1" in reason(answered)
              and machine.asked() == 0, reason(answered))

        patient = across("room-line", wait_up_to=1, wait_holds_for=30)
        clock = _Clock()
        queue(in_two, patient, "first", _Machine("no room\n"), clock)
        machine = _Machine()
        answered = among(in_one, across("room-line"), machine, now=clock.at)
        check("a call of a project keeping no line does not pass another's waiter",
              denied(answered) and "1 in line ahead" in reason(answered) and machine.asked() == 0,
              reason(answered))
        line_said, status = queue(in_one, across("room-line"), "second", _Machine(), clock)
        check("nor does its wait", status == 1 and "1 in line ahead" in line_said, line_said)
        line_said, status = queue(in_two, patient, "first", _Machine(), clock)
        check("the waiter is handed the place", status == 0 and "is held" in line_said, line_said)
        check("which one session's call in the other project does not take",
              denied(among(in_one, patient, _Machine(), session="first", now=clock.at))
              and [one.get("handed") for one in shared_places("room-line", clock.at)] == [True])
        machine = _Machine("no room\n")
        check("a place given back leaves its session in line, for its own project",
              denied(among(in_two, patient, machine, session="first", now=clock.at))
              and shared_places("room-line", clock.at) == []
              and "1. session first of an-owner/project-two" in held_report(
                  stating(in_one, patient), now=clock.at, probe=_Machine())[0])

        of_tree = across("room-call", subject="tree", wait_up_to=1, wait_holds_for=30)
        clock = _Clock()
        queue(in_one, of_tree, "one", _Machine(), clock)
        among(in_one, of_tree, _Machine(), session="two", now=clock.at, use="a-call")
        check("a handed place the tree's other session takes ends with that call",
              [(one.get("session"), one.get("call"), one.get("handed"))
               for one in shared_places("room-call", clock.at)] == [("two", "a-call", None)],
              repr(shared_places("room-call", clock.at)))

        out.append("")
        out.append("A resource stating no `room` is answered as before:")
        where = fresh("room-unstated")
        machine = _Machine("no room\n")
        plainly = [_a_resource(probe="a-count-command", probe_timeout=7)]
        check("its call is admitted on the cap, with nothing said",
              asks(where, machine, entries=plainly, asks_by=time.monotonic() - 1) == {})
        check("only the count is asked for, for as long as it states",
              machine.calls == [("a-count-command", 7, {})], repr(machine.calls))
        check("and no room is kept", not kept_room(where))

        where = fresh("room-report")
        asks(where, _Machine())
        for label, prints, wanted in (
            ("room", "room\nplenty\n", "room for one more: yes: plenty"),
            ("no room", "no room\n", "room for one more: no"),
            ("neither", "perhaps\n", "whether there is room for one more is unestablished"),
        ):
            printed, _ = held_report(_a_config([roomy()]), now=1010.0, store=where,
                                     probe=_Machine(prints))
            check(f"the report of what is held says it: {label}", wanted in printed, printed)
        check("and what room is kept, for whom and how long",
              "admitted 10s ago, for another" in printed, printed)
        printed, _ = held_report(_a_config([_a_resource()]), now=1010.0, store=where)
        check("a resource stating no `room` has no such line", "room" not in printed, printed)

        # --- what holds a place -------------------------------------------
        out.append("")
        out.append("What holds a place is the subject, and the two release differently:")
        where = fresh("subject-tree")
        config = _a_config([_a_resource(cap=1, subject="tree")])
        check("one tree's first call takes the place",
              guard_answer(_call("a-claiming-command", cwd=directory), config=config,
                           now=1000.0, store=where) == {})
        check("a second session in the same tree shares it rather than queueing",
              guard_answer(_call("a-claiming-command", session="another", cwd=directory),
                           config=config, now=1000.0, store=where) == {})
        check("and another tree queues against it",
              denied(guard_answer(_call("a-claiming-command", session="third",
                                        cwd=str(Path(directory) / "subject-tree")),
                                  config=config, now=1000.0, store=where)))
        where = fresh("subject-call")
        config = _a_config([_a_resource(cap=2, subject="call")])
        guard_answer(_call("a-claiming-command --one"), config=config, now=1000.0, store=where)
        guard_answer(_call("a-claiming-command --two"), config=config, now=1000.0, store=where)
        check("two calls in one session each hold their own",
              denied(guard_answer(_call("a-claiming-command --three"), config=config,
                                  now=1000.0, store=where)))
        release_answer(_exit("PostToolUse", outside, command="a-claiming-command --one"),
                       config=config, now=1000.0, store=where)
        check("and releasing one does not release its sibling",
              len(live_leases(where, 1000.0)) == 1,
              f"{len(live_leases(where, 1000.0))} left")

        # --- the record ---------------------------------------------------
        out.append("")
        out.append("A recorded answer round-trips through the form the surface states:")
        body = record_body(MERGE_QUESTION, "yes, merge it | nobody is going to read it",
                           "a-person", "2026-01-01T00:00:00Z")
        read = answers_in(body)
        check("exactly one answer is read back", len(read) == 1, repr(read)[:140])
        check("and the answer carrying a pipe survives it",
              bool(read) and read[0]["answer"] == "yes, merge it | nobody is going to read it",
              repr(read)[:140])
        check("and the question and the answerer come back as written",
              bool(read) and read[0]["question"] == MERGE_QUESTION
              and read[0]["answered by"] == "a-person")
        check("a table with no marker above it is nobody's record",
              not answers_in(body.replace(RECORD_MARKER, "Some notes")))
        check("a record with no answer in it is not an answer",
              recorded_answer([record_body(MERGE_QUESTION, "", "a-person", "x")],
                              MERGE_QUESTION) is None)
        check("a record with no answerer in it is not an answer either",
              recorded_answer([record_body(MERGE_QUESTION, "yes", "", "x")],
                              MERGE_QUESTION) is None)
        later = recorded_answer(
            [record_body(MERGE_QUESTION, "first", "a-person", "x"),
             record_body(MERGE_QUESTION, "second", "a-person", "y")],
            MERGE_QUESTION,
        )
        check("and an incomplete last record leaves no earlier one standing",
              recorded_answer([record_body(MERGE_QUESTION, "yes", "a-person", "x",
                                           verdict=APPROVED),
                               record_body(MERGE_QUESTION, "", "a-person", "y",
                                           verdict="declined")],
                              MERGE_QUESTION) is None)
        approval = record_body(MERGE_QUESTION, "yes", "a-person", "x", verdict=APPROVED)
        broken = record_body(MERGE_QUESTION, "no", "a-person", "y", verdict="declined")
        check("nor does a last record whose row cannot be read",
              recorded_answer([approval, broken.replace("| no |", "| no | way |")],
                              MERGE_QUESTION) is None)
        check("and a time of several lines does not cut the row",
              [a["verdict"] for a in answers_in(
                  record_body(MERGE_QUESTION, "no", "a-person", "y\nz", verdict="declined"))]
              == ["declined"])
        lines = recorded_answer(
            [record_body(MERGE_QUESTION, "no\nnot\r\nthis week", "a\nperson", "x",
                         verdict="later")],
            MERGE_QUESTION)
        check("an answer of several lines is still one row",
              lines is not None and lines["answer"] == "no not this week"
              and lines["verdict"] == "later", repr(lines))
        check("and the standing answer is the last one recorded",
              later is not None and later["answer"] == "second", repr(later))
        check("an address with no repository in it is refused",
              write_record("7", MERGE_QUESTION, "yes", "a-person", "x", A_HEAD,
                           verdict=APPROVED)[1] == 2)
        # ⛔ The vocabulary is the surface's, so a near-miss spelling is refused
        # rather than written under a name no guard reads.
        refused_said, status = write_record("an-owner/a-repository#7", "merge-now", "yes",
                                            "a-person", "x")
        check("a question outside the surface's own list is refused", status == 2)
        for label, question, verdict, given in (
            ("a merge answer with no verdict", MERGE_QUESTION, "", "yes"),
            ("a merge answer with a verdict outside the list", MERGE_QUESTION, "yes", "yes"),
            ("a verdict under another question", "review_depth", APPROVED, "quick"),
            ("a merge answer with no words", MERGE_QUESTION, APPROVED, " "),
        ):
            stopped: list[list[str]] = []

            def stopping(args: list[str], _timeout: int) -> tuple[int, str]:
                stopped.append(args)
                return 0, ""

            said, status = write_record(
                "an-owner/a-repository#7", question, given, "a-person", "x", A_HEAD,
                run=stopping, verdict=verdict)
            check(f"{label} is refused and nothing reaches the host",
                  status == 2 and not stopped, said[:140])
            if question == MERGE_QUESTION and given != " ":
                check(f"{label}: the refusal says how to record one",
                      "--verdict" in said and all(word in said for word in verdicts() if word != WAIVED),
                      said[:200])
        check("and the refusal names the list it is not in",
              MERGE_QUESTION in refused_said, refused_said[:140])
        # ⛔ A retired question is refused by the same arm and for the same
        # reason, which is what retiring one means here: `read_by_a_person` was
        # in the alternation, the surface has taken it out, and an answer still
        # offered under it is a record no guard would ever resolve.
        retired, status = write_record("an-owner/a-repository#7", "read_by_a_person", "yes",
                                       "a-person", "x")
        check("and a question the surface retired is refused like any other", status == 2,
              retired[:140])

        # ⛔ The write arm reaches the host only through the runner handed to it,
        # and this is the one assertion that exercises the whole of it. ⚠️ Every
        # refusal above returns before any host call, which is what keeps this
        # suite off the network — asserted here by taking the arm all the way
        # through a stand-in that records what it was handed.
        sent: list[str] = []

        def _records(args: list[str], _timeout: int) -> tuple[int, str]:
            sent.append(Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8"))
            return 0, "an-address-the-host-printed"

        printed, status = write_record("an-owner/a-repository#7", MERGE_QUESTION,
                                       "yes, merge it now", "a-person",
                                       "2026-01-01T00:00:00Z", A_HEAD, run=_records,
                                       verdict=APPROVED)
        check("a well-formed record is written, and the arm says where", status == 0
              and "an-owner/a-repository#7" in printed, printed[:140])
        check("and what reached the host parses back as the answer that was given",
              len(sent) == 1
              and recorded_answer(sent, MERGE_QUESTION) is not None
              and (recorded_answer(sent, MERGE_QUESTION) or {}).get("answer")
              == "yes, merge it now",
              repr(sent)[:160])
        check("and the guard allows a merge on exactly that comment",
              guard_answer(_call(_land_call()), config=_a_config([]), now=1000.0,
                           store=fresh("written"), host=_a_host(comments=sent)) == {})

        # ⛔ § 41: the record that the plan was run reads the body first, and a plan line that
        # left the plan or stands unticked refuses it. Derived from the item's own statement.
        whole_plan = "## Test plan\n\n- [x] ran the suite\n"
        for plan_label, plan_body, plan_exit in (
            ("a whole, ticked plan is recorded as run", whole_plan, 0),
            ("a plan line moved under an uncollected heading refuses the record",
             whole_plan + "\n## After deploy\n\n- [ ] rerun on the target\n", 2),
            ("an unticked plan line refuses the record", whole_plan + "- [ ] not run\n", 2),
            ("a body that could not be read records nothing", None, 1),
        ):
            posted: list[list[str]] = []

            def _viewed(args: list[str], _timeout: int, body: str | None = plan_body,
                        into: list[list[str]] = posted) -> tuple[int, str]:
                into.append(args)
                if "view" in args:
                    return (1, "no answer") if body is None else (0, body)
                return 0, "an-address"

            plan_said, plan_status = write_record("an-owner/a-repository#7", PLAN_QUESTION,
                                        "the reviewing role", "the reviewing role", "x",
                                        run=_viewed)
            check(f"{PLAN_QUESTION}: {plan_label}",
                  plan_status == plan_exit
                  and any("comment" in one for one in posted) == (plan_exit == 0),
                  plan_said[:200])

        # --- the merge guard ----------------------------------------------
        out.append("")
        out.append("The guard on a merge reads that record and nothing else:")
        config = _a_config([])
        for label, command in (
            ("the finishing role's own command", _land_call()),
            ("the same for a change that carries no item", _land_call(item=None)),
            ("the same run directly rather than under the interpreter",
             _land_call().removeprefix("python3 ")),
            ("the same with the interpreter's own flags", _land_call().replace("python3",
                                                                           "python3 -I", 1)),
        ):
            answered = guard_answer(_call(command), config=config, now=1000.0,
                                    store=fresh("merge"), host=_a_host(comments=[]))
            check(f"{label}: refused with no record", denied(answered), repr(answered)[:140])
            check(f"{label}: and the refusal names what would unblock it",
                  "--question" in reason(answered) and MERGE_QUESTION in reason(answered),
                  reason(answered)[:160])
        recorded = [record_body(MERGE_QUESTION, "yes, merge it now", "a-person",
                                "2026-01-01T00:00:00Z", A_HEAD, APPROVED)]
        # ⛔ The words say yes in every one of these, so what refuses is the verdict.
        for verdict in [*(word for word in verdicts() if word != APPROVED), "", "Approved"]:
            answered = guard_answer(
                _call(_land_call()), config=config, now=1000.0, store=fresh("merge"),
                host=_a_host(comments=[*recorded, record_body(
                    MERGE_QUESTION, "yes, merge it now", "a-person", "y", A_HEAD, verdict)]))
            check(f"a last record whose verdict is {verdict!r} refuses the merge",
                  denied(answered), repr(answered)[:140])
            check(f"{verdict!r}: and the refusal says what is recorded and how to record one",
                  (f"`{verdict}`" if verdict else "no verdict") in reason(answered)
                  and "--verdict" in reason(answered), reason(answered)[:200])
        before_records = [record_body(MERGE_QUESTION, "not yet", "a-person", "x", A_HEAD,
                                      "later"), *recorded]
        check("and an approval recorded after a later allows it",
              guard_answer(_call(_land_call()), config=config, now=1000.0,
                           store=fresh("merge"), host=_a_host(comments=before_records)) == {})
        bare = "\n".join([
            RECORD_MARKER, "", "| " + " | ".join(
                name for name in RECORD_COLUMNS if name != "verdict") + " |",
            "|---|---|---|---|---|", f"| {MERGE_QUESTION} | yes | a-person | x | {A_HEAD} |"])
        answered = guard_answer(_call(_land_call()), config=config, now=1000.0,
                                store=fresh("merge"), host=_a_host(comments=[bare]))
        check("a record with no verdict column is refused as stating none",
              denied(answered) and "no verdict" in reason(answered)
              and "--verdict" in reason(answered), reason(answered)[:200])
        check("allowed once the person's own merge answer is on the change",
              guard_answer(_call(_land_call()), config=config, now=1000.0,
                           store=fresh("merge"), host=_a_host(comments=recorded)) == {})
        # ⛔ The pair this guard turns on, and the state no fixture reproduced
        # while the key was `read_by_a_person`: an answer under the retired
        # question does not unblock the merge, and one under the live question
        # does. ⚠️ A guard still reading the retired key passes the first of
        # these and refuses the second -- which is the refusal that was measured
        # on a person who had already authorized the merge, and the whole reason
        # the key moved.
        retired_only = [record_body("read_by_a_person", "nobody is going to look", "a-person",
                                    "2026-01-01T00:00:00Z")]
        check("and refused where only the retired question was answered",
              denied(guard_answer(_call(_land_call()), config=config, now=1000.0,
                                  store=fresh("merge"), host=_a_host(comments=retired_only))))
        check("and that refusal names the live question rather than the retired one",
              MERGE_QUESTION in reason(guard_answer(
                  _call(_land_call()), config=config, now=1000.0,
                  store=fresh("merge"), host=_a_host(comments=retired_only))))
        out.append("")
        out.append("An approval covers the commit it was given for and no later one:")

        def merging(project: Configuration = config, comments: list[str] = recorded,
                    head: str | None = A_HEAD, diffs: dict[str, str] | None = None) -> Block:
            return guard_answer(_call(_land_call()), config=project, now=1000.0,
                                store=fresh("merge"),
                                host=_a_host(comments=comments, head=head, diffs=diffs))

        answered = merging(head=A_LATER_HEAD)
        check("a head pushed after the answer is refused", denied(answered), repr(answered)[:140])
        check("and the refusal names both commits",
              A_HEAD in reason(answered) and A_LATER_HEAD in reason(answered),
              reason(answered)[:200])
        check("and how to ask again, about the commit that would merge",
              "again" in reason(answered)
              and f"--question {MERGE_QUESTION} --head {A_LATER_HEAD}" in reason(answered),
              reason(answered)[-300:])
        for label, unsaid in (("no answer about the head", None),
                              ("an answer naming no commit", "")):
            answered = merging(head=unsaid)
            check(f"{label}: refused", denied(answered) and "could not be established"
                  in reason(answered), repr(answered)[:140])
        answered = merging(comments=recorded + [record_body(
            MERGE_QUESTION, "yes", "a-person", "y", A_LATER_HEAD, APPROVED)],
            head=A_LATER_HEAD)
        check("asked again at the later commit, it is allowed", answered == {},
              repr(answered)[:140])
        four = "\n".join([RECORD_MARKER, "", "| question | answer | answered by | answered at |",
                          "|---|---|---|---|", f"| {MERGE_QUESTION} | yes | a-person | x |"])
        check("a record of four columns is read, and once",
              [a["at commit"] for a in answers_in(four)] == [""], repr(answers_in(four)))
        without = "\n".join([
            RECORD_MARKER, "", "| " + " | ".join(
                name for name in RECORD_COLUMNS if name != "at commit") + " |",
            "|---|---|---|---|---|", f"| {MERGE_QUESTION} | {APPROVED} | yes | a-person | x |"])
        answered = merging(comments=[without])
        check("and an approval with no commit column covers no commit",
              denied(answered) and "no commit" in reason(answered), reason(answered)[:200])
        for label, stated_head in (("no commit", ""), ("an abbreviated one", A_HEAD[:7])):
            check(f"a merge answer recorded with {label} is refused",
                  write_record("an-owner/a-repository#7", MERGE_QUESTION, "yes", "a-person",
                               "x", stated_head, run=_records, verdict=APPROVED)[1] == 2)
        moved = {A_HEAD: _a_diff(), A_LATER_HEAD: _a_diff(at=40, blob="3333333")}
        wide = _a_config([])
        as_block(wide.data["host"])["landing"] = {"approval_covers": COVERS_CONTENT}
        check("a push changing no content is refused where nothing is stated",
              denied(merging(head=A_LATER_HEAD, diffs=moved)))
        answered = merging(wide, head=A_LATER_HEAD, diffs=moved)
        check("and keeps the approval where the project states it", answered == {},
              repr(answered)[:200])
        for label, diffs in (
            ("a changed line", {**moved, A_LATER_HEAD: _a_diff("+another line")}),
            ("a line changed in its whitespace alone",
             {**moved, A_LATER_HEAD: _a_diff("+a  line")}),
            ("a line changed in its line ending alone",
             {**moved, A_LATER_HEAD: _a_diff("+a line\r")}),
            ("a changed line carrying a form feed and a hunk header",
             {A_HEAD: _a_diff("+x\f@@ one"), A_LATER_HEAD: _a_diff("+x\f@@ two")}),
            ("a binary file", {key: "diff --git a/x b/x\nindex 1..2\nBinary files a/x and b/x "
                                    "differ\n" for key in moved}),
            ("an empty answer", {key: "" for key in moved}),
            ("an approved commit the host no longer answers for",
             {A_LATER_HEAD: moved[A_LATER_HEAD]}),
        ):
            answered = merging(wide, head=A_LATER_HEAD, diffs=diffs)
            check(f"{label}: refused even there, naming both commits",
                  denied(answered) and A_HEAD in reason(answered)
                  and A_LATER_HEAD in reason(answered), repr(answered)[:200])
        # ⛔ An unread comparison is no answer that the two differ: refused as
        # unestablished even where the project puts an unrecorded merge to a person,
        # and never answered by asking the question again.
        prompting = _a_config([])
        as_block(prompting.data["host"])["landing"] = {
            "approval_covers": COVERS_CONTENT, "unrecorded_merge": UNRECORDED_PROMPT}
        answered = merging(prompting, head=A_LATER_HEAD,
                           diffs={A_LATER_HEAD: moved[A_LATER_HEAD]})
        check("an unread comparison is refused as unestablished, never put to a person again",
              denied(answered) and "could not be established" in reason(answered)
              and "Put the question" not in reason(answered), repr(answered)[:200])
        # ⛔ The stand-in above cannot reach what the real runner does to the bytes,
        # so the runner itself is asked, against a client that prints both endings.
        client = fresh("client")
        client.mkdir(parents=True, exist_ok=True)
        (client / "gh").write_text("#!/bin/sh\nprintf 'a\\r\\nb\\n'\n", encoding="utf-8")
        (client / "gh").chmod(0o755)
        path_held = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{client}{os.pathsep}{path_held}"
        try:
            ran = _run_host(["api"], HOST_TIMEOUT)
        finally:
            os.environ["PATH"] = path_held
        check("and the client's own line endings reach the comparison as printed",
              ran == (0, "a\r\nb\n"), repr(ran))
        check("a repository the project states nothing about widens nothing",
              approval_covers(wide, "another-owner/a-repository") == COVERS_COMMIT)
        allowed = _registered_timeout(GUARD_EVENT)
        check("and every read it may make fits inside the carrier's own timeout",
              isinstance(allowed, (int, float))
              and HOST_TIMEOUT * MERGE_READS + GATE_BUDGET + rules_files.LANDING_BUDGET < allowed,
              f"{HOST_TIMEOUT} x {MERGE_READS} + {GATE_BUDGET} + {rules_files.LANDING_BUDGET}, "
              f"{allowed}")
        check("a record that could not be read is refused, not read as absent",
              denied(guard_answer(_call(_land_call()), config=config, now=1000.0,
                                  store=fresh("merge"), host=_a_host(code=1))))
        check("and that refusal says what it could not establish",
              "could not be established" in reason(
                  guard_answer(_call(_land_call()), config=config, now=1000.0,
                               store=fresh("merge"), host=_a_host(code=1))))
        check("a change nothing could resolve is refused too, by the record arm itself",
              denied(merge_guard(config, "gh pr merge", host=_a_host(number=None))))

        # ⛔ A read the host refused for a rate limit, or one stopped at its bound,
        # is refused naming which it was, the wait or the bound, and the re-run --
        # in one host call per read, and with no sleep inside the hook (ruling 56).
        out.append("")
        out.append("A merge read refused for a rate limit, or stopped at its bound, says which:")
        limited = "gh: API rate limit exceeded for user ID 1. (HTTP 403)"
        limited_with_wait = ("HTTP/2.0 403 Forbidden\r\nRetry-After: 37\r\n\r\n{}\n"
                             "gh: You have exceeded a secondary rate limit. (HTTP 429)")
        timed_out_read = subprocess.TimeoutExpired(["gh"], HOST_TIMEOUT)
        host_reads: list[str] = []
        slept: list[float] = []

        def refused_on(on: str, answer: tuple[int, str] | Exception) -> HostRun:
            """`_a_host` over an approval, with the read naming `on` refused or raised."""
            plain = _a_host(comments=recorded)

            def run(args: list[str], timeout: int) -> tuple[int, str]:
                shown = " ".join(args)
                host_reads.append(shown)
                if on in shown:
                    if isinstance(answer, Exception):
                        raise answer
                    return answer
                return plain(args, timeout)

            return run

        def merged_through(command: str, host: HostRun) -> Block:
            """The guard's answer, with every sleep recorded rather than slept."""
            host_reads.clear()
            slept.clear()
            held_sleep = time.sleep
            setattr(time, "sleep", slept.append)
            try:
                return guard_answer(_call(command), config=config, now=1000.0,
                                    store=fresh("merge-throttled"), host=host,
                                    git=_a_git(commits={"a-work-branch": A_HEAD}))
            except Exception as error:  # noqa: BLE001 -- a raise is what `hook` reports
                return {"systemMessage": f"the guard did not run ({type(error).__name__})"}
            finally:
                setattr(time, "sleep", held_sleep)

        def reads_of(fragment: str) -> int:
            return sum(fragment in shown for shown in host_reads)

        answered = merged_through(_land_call(), refused_on("issues/7/comments", (1, limited)))
        check("a comment read refused for a rate limit: refused, naming the limit",
              denied(answered) and "rate limit" in reason(answered), repr(answered)[:200])
        check("and naming the 60 s default wait and the re-run, never *did not answer*",
              "60 s" in reason(answered) and RERUN in reason(answered)
              and "did not answer for" not in reason(answered), reason(answered)[:300])
        check("in exactly one host call, and with no sleep inside the hook",
              len(host_reads) == 1 and not slept, f"{host_reads!r} {slept!r}")
        answered = merged_through(_land_call(),
                                  refused_on("issues/7/comments", (1, limited_with_wait)))
        check("and naming the wait the host stated, where its answer states one",
              denied(answered) and "37 s" in reason(answered) and "retry-after" in reason(answered),
              reason(answered)[:300])
        answered = merged_through(_land_call(), refused_on("pulls/7", (1, limited)))
        check("a head read refused for a rate limit: refused, naming the limit and the wait",
              denied(answered) and "rate limit" in reason(answered) and "60 s" in reason(answered)
              and reads_of("pulls/7") == 1 and not slept, reason(answered)[:300])
        for label, on, command in (
            ("the comment read", "issues/7/comments", _land_call()),
            ("the head read", "pulls/7", _land_call()),
            ("the local merge guard's listing", "pr list", _land_local("a-work-branch")),
        ):
            answered = merged_through(command, refused_on(on, timed_out_read))
            said = reason(answered)
            check(f"{label} stopped at its bound: refused, naming the bound and the re-run",
                  denied(answered) and f"within {HOST_TIMEOUT} s" in said and RERUN in said,
                  repr(answered)[:300])
            check(f"{label} stopped at its bound: never the exception's name or *did not say*",
                  "TimeoutExpired" not in said and "did not say" not in said
                  and "did not run" not in str(answered), said[:300])
            check(f"{label} stopped at its bound: one host call for it, and no sleep",
                  reads_of(on) == 1 and not slept, f"{host_reads!r} {slept!r}")

        # ⛔ The write: stopped at its bound it is of unknown outcome, reported on
        # one line naming the bound and the read that settles it, never raised.
        def stopped_write(args: list[str], _timeout: int) -> tuple[int, str]:
            raise subprocess.TimeoutExpired(["gh", *args], HOST_TIMEOUT)

        said, status = write_record("an-owner/a-repository#7", MERGE_QUESTION, "yes", "a-person",
                                    "x", A_HEAD, run=stopped_write, verdict=APPROVED)
        check("a write stopped at its bound is returned rather than raised, as unknown",
              status == WRITE_UNKNOWN and "may or may not have reached" in said
              and "Read the change's comments before writing again" in said, said)
        printed_out, printed_err = io.StringIO(), io.StringIO()

        def stopped_client(command: list[str], **_keywords: object) -> object:
            raise subprocess.TimeoutExpired(command, HOST_TIMEOUT)

        held_run: object = subprocess.run
        setattr(subprocess, "run", stopped_client)
        try:
            with contextlib.redirect_stdout(printed_out), contextlib.redirect_stderr(printed_err):
                exited = main(["record", "--change", "an-owner/a-repository#7", "--question",
                               MERGE_QUESTION, "--verdict", APPROVED, "--head", A_HEAD,
                               "--given", "yes", "--by", "a-person"])
        except Exception as error:  # noqa: BLE001 -- a traceback is the plant's red
            exited = -1
            printed_err.write(f"{type(error).__name__}: {error}")
        finally:
            setattr(subprocess, "run", held_run)
        printed_lines = printed_out.getvalue().strip().splitlines()
        check("`record` stopped at its bound exits 1, standard error empty",
              exited == 1 and not printed_err.getvalue(),
              f"{exited} {printed_err.getvalue()[:200]!r}")
        check("and prints one line naming the timeout, its bound and the read before writing again",
              len(printed_lines) == 1 and f"within {HOST_TIMEOUT} s" in printed_lines[0]
              and "may or may not have reached the host" in printed_lines[0]
              and "Read the change's comments before writing again" in printed_lines[0],
              repr(printed_lines))
        said, status = write_record("an-owner/a-repository#7", MERGE_QUESTION, "yes", "a-person",
                                    "x", A_HEAD, run=lambda _args, _timeout: (1, limited),
                                    verdict=APPROVED)
        check("a write refused for a rate limit names the limit and its wait, nothing recorded",
              status == 1 and "rate limit" in said and "60 s" in said and "Nothing was" in said,
              said)
        # ⛔ The change named in a form this cannot read is refused rather than
        # resolved to the branch's, which would check one change's merge against
        # another change's record.
        # ⚠️ The record arm read directly: these are the client's own forms, which the
        # bare-merge arm refuses before any record is read.
        answered = merge_guard(config, "gh pr merge a-branch-name --squash",
                               host=_a_host(comments=recorded))
        check("a change named by its branch is refused rather than resolved to the branch's",
              denied(answered), repr(answered)[:140])
        check("and the refusal quotes the name it could not resolve",
              "a-branch-name" in reason(answered), reason(answered)[:140])
        check("the same change named as an address is read",
              merge_guard(config,
                          "gh pr merge https://a-host.invalid/an-owner/a-repository/pull/7",
                          host=_a_host(comments=recorded)) == {})
        # ⚠️ The flag-value measurement: with `--repo`'s value read as a
        # positional, a merge naming no change was checked against the slug.
        check("a merge naming no change reads past the repository flag's value",
              merge_guard(config, "gh pr merge --repo an-owner/a-repository --squash",
                          host=_a_host(comments=recorded, number=7)) == {})
        check("and a merge naming no repository, with none configured, is refused",
              denied(merge_guard(_a_config([], repo=None), "gh pr merge 7",
                                 host=_a_host(comments=recorded))))

        # --- every route to a merge -----------------------------------------
        out.append("")
        out.append("Every route by which a change lands reaches the same record:")
        endpoint = "https://api.github.invalid/repos/an-owner/a-repository/pulls/7/merge"
        for label, command in (
            ("a request naming the endpoint's address with a write method",
             f"curl -X PUT -H 'Accept: a-type' {endpoint}"),
            ("the same with the method written inline", f"curl --request=PUT {endpoint}"),
            ("the same with no method stated, which is read as the write",
             f"curl {endpoint} -d '{{\"merge_method\": \"squash\"}}'"),
            ("another client, its method a flag", f"wget --method=PUT {endpoint}"),
            ("another client, its method a word", f"http PUT {endpoint}"),
            ("the address inside a program the call runs",
             f"python3 -c 'import urllib.request as u; "
             f"u.urlopen(u.Request(\"{endpoint}\", method=\"PUT\"))'"),
            ("the address of an enterprise host",
             "curl -X PUT https://a-host.invalid/api/v3/repos/an-owner/a-repository/pulls/7/merge"),
            ("the host's own client given the whole address",
             f"gh api -X PUT {endpoint}"),
        ):
            # ⛔ The record arm reads each route, and the bare-merge arm refuses every
            # one of them made by hand over the change's own approval (§ 7).
            answered = merge_guard(config, command, host=_a_host(comments=[]))
            check(f"{label}: the record arm holds it, refusing it with no record",
                  denied(answered) and "--question" in reason(answered), repr(answered)[:160])
            check(f"{label}: and the record arm would allow it on the change's own approval",
                  merge_guard(config, command, host=_a_host(comments=recorded)) == {})
            answered = guard_answer(_call(command), config=config, now=1000.0,
                                    store=fresh("route"), host=_a_host(comments=recorded))
            check(f"{label}: made by hand, refused over that approval, naming the finishing "
                  "role's command",
                  denied(answered) and BARE_CITATION in reason(answered)
                  and "land.py" in reason(answered) and "--question" not in reason(answered),
                  reason(answered)[:200])
        for label, command in (
            ("a request stating a read method", f"curl -X GET {endpoint}"),
            ("a request for the headers alone", f"curl -I {endpoint}"),
            ("a client given the read method as a word", f"http GET {endpoint}"),
            ("the host's own client reading the whole address", f"gh api {endpoint}"),
        ):
            check(f"{label} proceeds, with nothing read off the host",
                  guard_answer(_call(command), config=config, now=1000.0, store=fresh("route"),
                               host=_a_host(code=1)) == {})

        out.append("")
        out.append("The administrator override is refused unless the project allows it:")
        answered = guard_answer(_call(_land_call("--admin")), config=config,
                                now=1000.0, store=fresh("admin"),
                                host=_a_host(comments=recorded))
        check("an override is refused where nothing is stated, an approval recorded or not",
              denied(answered) and ADMIN_OVERRIDE in reason(answered), repr(answered)[:200])
        allowing = _a_config([])
        as_block(allowing.data["host"])["landing"] = {"admin_override": OVERRIDE_ALLOWED}
        check("and allowed where the project states it, on the change's own approval",
              guard_answer(_call(_land_call("--admin")), config=allowing,
                           now=1000.0, store=fresh("admin"),
                           host=_a_host(comments=recorded)) == {})
        check("where it is allowed it is still held to the record",
              denied(guard_answer(_call(_land_call("--admin")), config=allowing, now=1000.0,
                                  store=fresh("admin"), host=_a_host(comments=[]))))
        refusing = _a_config([])
        as_block(refusing.data["host"])["landing"] = {"admin_override": "refused"}
        check("and refused where the project states that it is",
              denied(guard_answer(_call(_land_call("--admin")), config=refusing, now=1000.0,
                                  store=fresh("admin"), host=_a_host(comments=recorded))))

        out.append("")
        out.append("Where a person merges on the host, no session merges by any route:")
        on_host = _a_config([])
        on_host.data["merge"] = {"mode": MERGE_MODE_PERSON}
        on_host_prompting = _a_config([])
        on_host_prompting.data["merge"] = {"mode": MERGE_MODE_PERSON}
        as_block(on_host_prompting.data["host"])["landing"] = {
            "unrecorded_merge": UNRECORDED_PROMPT}
        for label, command, on_host_config in (
            ("the client's merge subcommand", "gh pr merge 7 --squash", on_host),
            ("the client naming no change", "gh pr merge --squash", on_host),
            ("a write to the merge endpoint",
             f"curl -X PUT {endpoint}", on_host),
            ("the host's client writing to it", f"gh api -X PUT {endpoint}", on_host),
            ("a merge the project would otherwise put at the prompt", "gh pr merge 7",
             on_host_prompting),
            ("the finishing role's own command", _land_call(), on_host),
            ("the same landing locally", _land_local("a-work-branch"), on_host),
        ):
            answered = guard_answer(_call(command), config=on_host_config, now=1000.0,
                                    store=fresh("on-host"), host=_a_host(comments=recorded),
                                    git=_a_git(commits={"a-work-branch": A_HEAD}))
            check(f"{label}: refused over a recorded approval, naming the setting",
                  denied(answered) and MERGE_MODE_PERSON in reason(answered)
                  and "--question" not in reason(answered), repr(answered)[:200])
        answered = guard_answer(_call("git merge a-work-branch"), config=on_host, now=1000.0,
                                store=fresh("on-host"), host=_a_host(comments=recorded),
                                git=_a_git(commits={"a-work-branch": A_HEAD}))
        check("a local merge into the integration branch: refused over a recorded approval",
              denied(answered) and MERGE_MODE_PERSON in reason(answered), repr(answered)[:200])
        check("the integration branch brought level with its remote stays free",
              guard_answer(_call("git merge --ff-only a-remote/a-base"), config=on_host,
                           now=1000.0, store=fresh("on-host"), host=_a_host(code=1),
                           git=_a_git()) == {})
        check("and a read of the change stays free",
              guard_answer(_call(f"gh api {endpoint}"), config=on_host, now=1000.0,
                           store=fresh("on-host"), host=_a_host(code=1)) == {})
        for stated in ("ask", MERGE_MODE_POLICY):
            asking = _a_config([])
            asking.data["merge"] = {"mode": stated}
            check(f"under `{stated}` the finishing role's approved merge is allowed, as before",
                  guard_answer(_call(_land_call()), config=asking, now=1000.0,
                               store=fresh("on-host"), host=_a_host(comments=recorded)) == {})

        out.append("")
        out.append("A done check a person answers holds the merge before the ask does:")
        a_check = "human_verification"

        def done_listing(*entries: tuple[str, str], prompt: bool = False,
                         covers: str = "", target: str = "") -> _Loaded:
            project = _a_config([])
            project.data["done"] = [{"check": name, "answered_by": by, "stop": "a stop"}
                                    for name, by in entries]
            if target:
                project.data["try_it"] = {"target": target}
            landing: Block = {}
            if prompt:
                landing["unrecorded_merge"] = UNRECORDED_PROMPT
            if covers:
                landing["approval_covers"] = covers
            as_block(project.data["host"])["landing"] = landing
            return project

        person_held = done_listing(("gate_green", "procedure"), (a_check, "human"),
                              ("merged", "procedure"))

        def done_verified(verdict: str = APPROVED, head: str = A_HEAD) -> str:
            return record_body(a_check, "I ran it and it works", "a-person",
                               "2026-01-01T00:00:00Z", head, verdict)

        def done_merge(project: _Loaded, comments: list[str], mode: str = "default",
                    head: str = A_HEAD, diffs: dict[str, str] | None = None) -> Block:
            return guard_answer(_call(_land_call(), mode=mode), config=project,
                                now=1000.0, store=fresh("done-check"),
                                host=_a_host(comments=comments, head=head, diffs=diffs))

        answered = done_merge(person_held, recorded)
        check("an approved merge ask with the person's check unrecorded: refused, naming it and "
              "the offer that answers it",
              denied(answered) and f"`{a_check}`" in reason(answered)
              and "merge_offer.py compose" in reason(answered)
              and "merge_offer.py record" in reason(answered), reason(answered)[:200])
        answered = done_merge(done_listing((a_check, "human"), prompt=True), recorded)
        check("under `prompt` the same merge is refused, never put to the person",
              denied(answered) and f"`{a_check}`" in reason(answered), repr(answered)[:200])
        answered = done_merge(done_listing((a_check, "human"), prompt=True), [])
        check("and with nothing recorded at all it is refused rather than prompted",
              denied(answered) and f"`{a_check}`" in reason(answered), repr(answered)[:200])
        by_policy = done_listing((a_check, "human"))
        by_policy.data["merge"] = {"mode": MERGE_MODE_POLICY}
        policy_record = record_body(MERGE_QUESTION, f"admitted on bundle {'0' * 64}",
                                    POLICY_BY, "x", A_HEAD, APPROVED)
        check("a merge the policy admitted is refused while the check is unrecorded",
              denied(done_merge(by_policy, [policy_record])))
        for label, record in (
            ("declined", done_verified("declined")),
            ("unanswered", done_verified("unanswered")),
            ("approved at an earlier head", done_verified(head=A_LATER_HEAD)),
            ("approved naming no commit", record_body(a_check, "fine", "a-person", "x", "",
                                                      APPROVED)),
            ("approved, then declined", done_verified() + "\n\n" + done_verified("declined")),
        ):
            answered = done_merge(person_held, [*recorded, record])
            check(f"the check recorded {label}: refused", denied(answered)
                  and f"`{a_check}`" in reason(answered), reason(answered)[:200])
        check("the check recorded approved at this head: the approved merge is allowed",
              done_merge(person_held, [done_verified(), *recorded]) == {})
        check("and the merge ask is still read after it: no ask recorded is refused",
              denied(answered := done_merge(person_held, [done_verified()]))
              and f"--question {MERGE_QUESTION}" in reason(answered), repr(answered)[:200])
        widened = done_listing((a_check, "human"), covers=COVERS_CONTENT)
        check("under `approval_covers: content` the same change at a later head passes",
              done_merge(widened, [done_verified(head=A_LATER_HEAD), record_body(
                  MERGE_QUESTION, "yes", "a-person", "x", A_HEAD, APPROVED)],
                      diffs=moved) == {})
        check("and a different change at that head is refused",
              denied(done_merge(widened, [done_verified(head=A_LATER_HEAD), *recorded],
                             diffs={**moved, A_LATER_HEAD: _a_diff("+another line")})))
        check("a person's check standing after `merged` does not hold the merge",
              done_merge(done_listing(("merged", "procedure"), (a_check, "human")),
                      recorded) == {})
        check("a done list with no person-answered check merges as before",
              done_merge(done_listing(("gate_green", "procedure"), ("merged", "procedure")),
                      recorded) == {}
              and done_merge(_a_config([]), recorded) == {})
        check("a list with no `merged` entry is all before the merge",
              denied(done_merge(done_listing((a_check, "human")), recorded)))
        check("`checklist_ticked` answered by a person holds the merge the same way",
              denied(done_merge(done_listing(("checklist_ticked", "human")), recorded))
              and done_merge(done_listing(("checklist_ticked", "procedure")), recorded) == {})

        both = done_listing((a_check, "human"), ("checklist_ticked", "human"),
                            ("merged", "procedure"))
        answered = done_merge(both, recorded)
        check("⛔ two person checks unrecorded: one refusal names both, never the first alone",
              denied(answered) and "merge_offer.py compose" in reason(answered)
              and "--question checklist_ticked" in reason(answered), reason(answered)[:300])

        out.append("")
        out.append("A check the person waived passes on their own pick alone (issue 873):")
        import found_work  # noqa: PLC0415 -- the harness's record shapes, for the transcripts
        import merge_offer  # noqa: PLC0415 -- the offer whose answer these records are

        an_offer = merge_offer.its_question("an-owner/a-repository#7", A_HEAD, "Some facts.")
        transcripts = Path(tempfile.mkdtemp())

        def transcript(value: str, put: Mapping[str, object] = an_offer) -> str:
            name = f"{len(list(transcripts.iterdir()))}.jsonl"
            return str(found_work.write_transcript(transcripts / name,
                                                   merge_offer.picked(put, value)))

        def both_rows(checked: str = WAIVED, merged: str = APPROVED, head: str = A_HEAD,
                      by: str = "a-person") -> str:
            return record_rows([(a_check, checked), (MERGE_QUESTION, merged)], "as picked", by,
                               "x", head)

        waived_pick = transcript(merge_offer.UNCHECKED)

        def waived_merge(comments: list[str], at: str = waived_pick, *, local: bool = False,
                         project: _Loaded = person_held, head: str = A_HEAD) -> Block:
            call = _call(_land_local("a-work-branch", "--ff-only") if local else _land_call(),
                         mode="default")
            call["transcript_path"] = at
            return guard_answer(call, config=project, now=1000.0, store=fresh("waived"),
                                host=_a_host(comments=comments, head=head, diffs=moved),
                                git=_a_git(commits={"a-work-branch": head}))

        content_covers = done_listing((a_check, "human"), covers=COVERS_CONTENT)
        checklist_waived = record_rows(
            [("checklist_ticked", WAIVED), (MERGE_QUESTION, APPROVED)], "x", "a-person", "x", A_HEAD)
        for local in (False, True):
            route = "locally" if local else "on the host"
            check(f"{route}: waived and approved in one comment, with the pick: allowed",
                  waived_merge([both_rows()], local=local) == {},
                  repr(waived_merge([both_rows()], local=local))[:300])
            check(f"{route}: checked and approved in one comment: allowed, whatever the transcript",
                  waived_merge([both_rows(APPROVED)], "", local=local) == {})
            for label, answered in (
                ("another option was picked",
                 waived_merge([both_rows()], transcript(merge_offer.CHECKED_IT), local=local)),
                ("the merging session holds no transcript",
                 waived_merge([both_rows()], "", local=local)),
                ("the waiver stands in a comment of its own",
                 waived_merge([*recorded, record_body(a_check, "x", "a-person", "x", A_HEAD,
                                                      WAIVED)], local=local)),
                ("the policy is named as who waived it",
                 waived_merge([both_rows(by=POLICY_BY)], local=local)),
                ("it was waived at an earlier commit",
                 waived_merge([both_rows(head=A_LATER_HEAD)], local=local)),
                ("it was waived at an earlier commit of the same change, content covered",
                 waived_merge([both_rows(head=A_LATER_HEAD)], local=local,
                              project=content_covers)),
                ("another check is what was waived",
                 waived_merge([checklist_waived], local=local,
                              project=done_listing(("checklist_ticked", "human")))),
                ("the merge half is missing",
                 waived_merge([record_body(a_check, "x", "a-person", "x", A_HEAD, APPROVED)],
                              local=local)),
                ("the check half is missing", waived_merge(recorded, local=local)),
                ("a later answer put the merge off",
                 waived_merge([both_rows(), both_rows("later", "later")], local=local)),
                ("nobody answered", waived_merge([both_rows("unanswered", "unanswered")],
                                                 local=local)),
            ):
                check(f"⛔ {route}: {label}: refused", denied(answered), repr(answered)[:200])

        def recorded_plainly(question: str, verdict: str, **more: bool) -> tuple[str, int, int]:
            posts: list[list[str]] = []

            def taking(args: list[str], _timeout: int) -> tuple[int, str]:
                posts.append(args)
                return 0, ""

            said, code = write_record("an-owner/a-repository#7", question, "x", "a-person", "x",
                                      A_HEAD, taking, verdict=verdict, **more)
            return said, code, len(posts)

        for question in (a_check, MERGE_QUESTION, "checklist_ticked"):
            said, code, posts_made = recorded_plainly(question, WAIVED)
            check(f"⛔ the plain recorder refuses `{WAIVED}` for `{question}`, naming the offer's",
                  code == 2 and not posts_made and "merge_offer.py record" in said, said[:200])
        said, code, posts_made = recorded_plainly(MERGE_QUESTION, WAIVED, policy=True)
        check("⛔ and refuses it for the merge policy's carrier too", code == 2 and not posts_made,
              said[:200])
        said, code = write_offer("an-owner/a-repository#7", WAIVED, APPROVED, "x", "a-person", "x",
                                 A_HEAD, run=lambda _args, _timeout: (1, "no"))
        check("one write carries both rows, so a failed one leaves neither",
              code == 1 and "Nothing was" in said, said[:200])

        out.append("")
        out.append("A configured try-it target's run holds the merge with the check (issue 801):")
        a_target = "a-local-stack"

        def a_run(head: str = A_HEAD) -> str:
            return (try_it.RUN_MARKER.format(head=head)
                    + f"\n### Try-it run at {head[:12]}\n\nTarget `{a_target}`.")

        with_target = done_listing(("gate_green", "procedure"), (a_check, "human"),
                                   ("merged", "procedure"), target=a_target)
        answered = done_merge(with_target, [done_verified(), *recorded])
        check("⛔ both answers recorded and no run on the change: refused, naming the start",
              denied(answered) and "no try-it run is written on it" in reason(answered)
              and "start --tree <the item's tree>" in reason(answered)
              and f"--head {A_HEAD}" in reason(answered), reason(answered)[:300])
        answered = done_merge(with_target, recorded)
        check("⛔ neither the run nor the check: one refusal names both, the run first",
              denied(answered) and "no try-it run" in reason(answered)
              and "merge_offer.py compose" in reason(answered)
              and reason(answered).index("no try-it run")
              < reason(answered).index("merge_offer.py compose"), reason(answered)[:300])
        answered = done_merge(with_target, [a_run(A_LATER_HEAD), done_verified(), *recorded])
        check("a run at an earlier head: refused, naming the head it ran at",
              denied(answered) and f"last try-it run written on it is at {A_LATER_HEAD}"
              in reason(answered), reason(answered)[:300])
        unmarked = a_run().split("\n", 1)[1]
        check("⛔ a run note written without the marker is no run: refused",
              denied(done_merge(with_target, [unmarked, done_verified(), *recorded])))
        check("the run at this head and both answers: the approved merge is allowed",
              done_merge(with_target, [a_run(), done_verified(), *recorded]) == {})
        answered = done_merge(with_target, [done_verified(), a_run(), *recorded])
        check("⛔ the check answered before the run was written: refused, the check put again",
              denied(answered) and "written before the try-it run" in reason(answered)
              and "merge_offer.py compose" in reason(answered), reason(answered)[:300])
        check("and the check answered again after the run: allowed",
              done_merge(with_target, [done_verified(), a_run(), done_verified(),
                                       *recorded]) == {})
        answered = done_merge(done_listing((a_check, "human"), prompt=True, target=a_target),
                              [done_verified(), *recorded])
        check("⛔ under `prompt` a merge with no run is refused, never put to the person",
              denied(answered) and "no try-it run" in reason(answered), repr(answered)[:200])
        run_widened = done_listing((a_check, "human"), covers=COVERS_CONTENT, target=a_target)
        check("under `approval_covers: content` a run at a later head of the same change passes",
              done_merge(run_widened, [a_run(A_LATER_HEAD), done_verified(), *recorded],
                         diffs=moved) == {})
        check("and a run of a different change is refused",
              denied(done_merge(run_widened, [a_run(A_LATER_HEAD), done_verified(), *recorded],
                                diffs={**moved, A_LATER_HEAD: _a_diff("+another line")})))
        check("and an unread comparison is refused as unestablished",
              "could not be established" in reason(done_merge(
                  run_widened, [a_run(A_LATER_HEAD), done_verified(), *recorded], diffs={})))
        check("a target with no `human_verification` before `merged` holds nothing more",
              done_merge(done_listing(("gate_green", "procedure"), ("merged", "procedure"),
                                      target=a_target), recorded) == {}
              and done_merge(done_listing(("merged", "procedure"), (a_check, "human"),
                                          target=a_target), recorded) == {})
        check("and a target stated `none` merges as before once the check is answered",
              done_merge(done_listing((a_check, "human"), target="none"),
                         [done_verified(), *recorded]) == {})
        answered = guard_answer(_call(_land_local("a-work-branch")), config=with_target,
                                now=1000.0, store=fresh("done-check"),
                                host=_a_host(comments=[done_verified(), *recorded]),
                                git=_a_git(commits={"a-work-branch": A_HEAD}))
        check("⛔ the same landing made locally is refused for the missing run",
              denied(answered) and "no try-it run" in reason(answered), repr(answered)[:200])

        out.append("")
        out.append("A performance check before `merged` holds the merge (§ 60):")
        measured = done_listing(("gate_green", "procedure"), ("performance", "procedure"),
                                ("merged", "procedure"))

        def a_measuring(state: str, at: str = A_HEAD) -> str:
            return performance.MARKER.format(head=at, state=state) + "\n### Performance"

        answered = done_merge(measured, recorded)
        check("⛔ no measuring comment: an approved merge is refused, naming both commands",
              denied(answered) and "no measuring comment" in reason(answered)
              and " measure --root" in reason(answered)
              and " comment --root" in reason(answered), reason(answered)[:300])
        check("a clear comment at this head: the approved merge is allowed",
              done_merge(measured, [a_measuring(performance.CLEAR), *recorded]) == {})
        answered = done_merge(measured, [a_measuring(performance.HELD), *recorded])
        check("⛔ a comment saying a target holds: refused",
              denied(answered) and "a target holds the merge" in reason(answered),
              reason(answered)[:300])
        answered = done_merge(measured, [a_measuring(performance.CLEAR, A_LATER_HEAD), *recorded])
        check("⛔ a clear comment for another head is refused, naming that head",
              denied(answered) and A_LATER_HEAD in reason(answered), reason(answered)[:300])
        check("the newest comment is the one read, in both orders",
              denied(done_merge(measured, [a_measuring(performance.CLEAR),
                                           a_measuring(performance.HELD), *recorded]))
              and done_merge(measured, [a_measuring(performance.HELD),
                                        a_measuring(performance.CLEAR), *recorded]) == {})
        check("⛔ a marker below a comment's first line is no measuring comment",
              denied(done_merge(measured, ["a quotation\n" + a_measuring(performance.CLEAR),
                                           *recorded])))
        measured_wide = done_listing(("performance", "procedure"), ("merged", "procedure"),
                                     covers=COVERS_CONTENT)
        check("⛔ under `approval_covers: content` figures of an earlier head still do not count",
              denied(done_merge(measured_wide, [a_measuring(performance.CLEAR, A_LATER_HEAD),
                                                *recorded], diffs=moved)))
        check("a performance check after `merged` holds nothing",
              done_merge(done_listing(("merged", "procedure"), ("performance", "procedure")),
                         recorded) == {})

        out.append("")
        out.append("The merge ask reads the same checks off the change (`done_held`, issue 801):")
        ask_figures, ask_unread, _ = done_held(measured, "an-owner/a-repository#7", A_HEAD,
                                               host=_a_host(comments=[]))
        check("⛔ an unmeasured head withdraws the ask, worded as the ask",
              ask_unread is None and len(ask_figures) == 1 and ask_figures[0].startswith(ASKS)
              and "no measuring comment" in ask_figures[0], f"{ask_figures} {ask_unread}")
        ask_change = "an-owner/a-repository#7"
        ask_held, ask_unread, ask_offer = done_held(
            with_target, ask_change, A_HEAD, host=_a_host(comments=[a_run(), done_verified()]))
        check("the run and the check at the head: nothing withdraws the ask, and it is no offer",
              ask_held == [] and ask_unread is None and not ask_offer, f"{ask_held} {ask_unread}")
        ask_held, ask_unread, ask_offer = done_held(with_target, ask_change, A_HEAD,
                                                    host=_a_host(comments=[]))
        check("⛔ neither recorded: the missing run withdraws it, and the check is the offer's",
              ask_unread is None and len(ask_held) == 1 and "no try-it run" in ask_held[0]
              and ask_held[0].startswith(ASKS) and ask_offer, f"{ask_held} {ask_offer}")
        earlier_answer = record_body(a_check, "not yet", "a-person", "x", A_LATER_HEAD, "later")
        for label, asking, comments, withdrawn, as_offer in (
            ("the run alone: the ask is put as the offer", with_target, [a_run()], 0, True),
            ("an answer put off before this run: the offer is put again", with_target,
             [earlier_answer, a_run()], 0, True),
            ("⛔ a check declined at this head withdraws it", with_target,
             [a_run(), done_verified("declined")], 1, False),
            ("a check declined at an earlier head is offered again", with_target,
             [a_run(), done_verified("declined", A_LATER_HEAD)], 0, True),
            ("a check passed before the run was written is offered again", with_target,
             [done_verified(), a_run()], 0, True),
            ("⛔ an earlier approval whose comparison the host did not answer withdraws it",
             content_covers, [done_verified(APPROVED, A_LATER_HEAD)], 1, False),
            ("⛔ another person check unanswered withdraws it", both, [], 1, True),
        ):
            ask_held, ask_unread, ask_offer = done_held(asking, ask_change, A_HEAD,
                                                        host=_a_host(comments=comments))
            check(label, ask_unread is None and len(ask_held) == withdrawn
                  and ask_offer is as_offer, f"{ask_held} {ask_offer}")
        refused_at = done_merge(person_held, [done_verified("declined"), *recorded])
        check("⛔ a decline at this head sends the change back, and prints no offer to put",
              denied(refused_at) and "back for the fix" in reason(refused_at)
              and "compose" not in reason(refused_at), reason(refused_at)[:300])
        ran_after = done_merge(with_target, [done_verified(), a_run(), *recorded])
        check("where a target is named the offer's command carries the run record",
              "--run <the run record>" in reason(ran_after), reason(ran_after)[:400])
        check("⛔ and no refusal of a merge offers `waived` as a verdict to record",
              f"| {WAIVED}" not in reason(done_merge(_a_config([]), [])),
              reason(done_merge(_a_config([]), []))[:400])
        hosted = done_listing((a_check, "human"), ("merged", "procedure"))
        hosted.data["merge"] = {"mode": MERGE_MODE_PERSON}
        ask_held, _, ask_offer = done_held(hosted, ask_change, A_HEAD, host=_a_host(comments=[]))
        check("under `person_on_host` the check is put alone, by its own record, and never offered",
              len(ask_held) == 1 and f"--question {a_check}" in ask_held[0] and not ask_offer,
              f"{ask_held} {ask_offer}")
        ask_held, ask_unread, _ = done_held(with_target, ask_change, A_HEAD,
                                         host=_a_host(comments=[a_run(), done_verified()],
                                                      head=A_LATER_HEAD))
        check("⛔ a head moved since the ask was prepared withdraws it, naming both heads",
              ask_unread is None
              and any(A_LATER_HEAD in one and A_HEAD in one for one in ask_held), f"{ask_held}")
        ask_held, ask_unread, _ = done_held(with_target, ask_change, A_HEAD, host=_a_host(code=1))
        check("⛔ a host that does not answer is unread, never an empty list",
              ask_held == [] and bool(ask_unread), f"{ask_held} {ask_unread}")
        ask_held, ask_unread, _ = done_held(with_target, "not-an-address", A_HEAD, host=_a_host())
        check("an address that is not a change's is unread, naming the form",
              ask_held == [] and "<owner>/<repo>#<number>" in str(ask_unread), f"{ask_unread}")
        ask_held, ask_unread, _ = done_held(_a_config([]), ask_change, A_HEAD, host=_a_host())
        check("a project with no person check withdraws nothing",
              ask_held == [] and ask_unread is None, f"{ask_held} {ask_unread}")

        out.append("")
        out.append("The newest run of a body-reading gate holds the merge (issue 839):")

        def gate_entry(types: str, event: str = "pull_request") -> list[Value]:
            # A host-only entry, mirroring no command: § 2 allows one, and it is the body lint.
            return [{"workflow": "A body-reading workflow",
                     "triggers": [f"{event}({types}) -> *"]}]

        def gate_listing(types: str, prompt: bool = False,
                         event: str = "pull_request") -> _Loaded:
            project = _a_config([])
            as_block(project.data["host"])["checks"] = gate_entry(types, event)
            if prompt:
                as_block(project.data["host"])["landing"] = {
                    "unrecorded_merge": UNRECORDED_PROMPT}
            return project

        gated = gate_listing("opened, edited, synchronize")
        unedited = gate_listing("opened, synchronize")
        # ⛔ And once through the shared reader, so the facet's own reading is what is held.
        loaded_gate = _a_project(gate_entry("opened, edited, synchronize"))

        def a_gate_run(ident: int, status: str, conclusion: str, started: str) -> Block:
            return {"databaseId": ident, "status": status, "conclusion": conclusion,
                    "createdAt": started, "startedAt": started, "event": "pull_request",
                    "url": f"https://a-host/runs/{ident}"}

        early_green = a_gate_run(21, "completed", "success", "2026-01-01T00:00:10Z")
        shapes: dict[str, list[Value]] = {
            "queued": [early_green, a_gate_run(22, "queued", "", "2026-01-01T00:05:00Z")],
            "green": [early_green, a_gate_run(22, "completed", "success",
                                              "2026-01-01T00:05:00Z")],
            "red": [early_green, a_gate_run(22, "completed", "failure",
                                            "2026-01-01T00:05:00Z")],
            "stale": [early_green],
        }
        # The body was edited at 00:04: after the early green, before the newer run.
        edit_at = "2026-01-01T00:04:00Z"

        def gate_merge(project: Configuration, shape: str, mode: str = "default",
                       comments: list[str] | None = None) -> Block:
            return guard_answer(_call(_land_call(), mode=mode), config=project, now=1000.0,
                                store=fresh("gate"),
                                host=_a_host(comments=recorded if comments is None
                                             else comments, gate=shapes[shape],
                                             edited=edit_at))

        answered = gate_merge(gated, "queued")
        gate_said = reason(answered)
        check("⛔ PR 831's shape: an approved merge with the newer gate run queued is refused, "
              "naming the workflow, the queued run, the green not counted and settle's wait",
              denied(answered) and "A body-reading workflow" in gate_said
              and "run 22" in gate_said and "run 21" in gate_said
              and "--invoke settle" in gate_said and "--argument wait" in gate_said,
              gate_said[:300])
        check("the newer gate run concluded green: the approved merge goes ahead",
              gate_merge(gated, "green") == {})
        answered = gate_merge(gated, "red")
        check("⛔ the newer gate run concluded red: refused, the earlier green not counted",
              denied(answered) and "run 22" in reason(answered) and "run 21" in reason(answered)
              and "did not conclude green" in reason(answered), reason(answered)[:300])
        answered = gate_merge(gated, "stale")
        check("⛔ the newest green started before the last body edit: refused, naming the "
              "run to re-run",
              denied(answered) and "--invoke rerun" in reason(answered)
              and "--argument 21" in reason(answered), reason(answered)[:300])
        requeued = [a_gate_run(23, "queued", "", "2026-01-01T00:06:00Z"),
                    a_gate_run(24, "completed", "success", "2026-01-01T00:05:00Z")]
        shapes["requeued"] = list(requeued)
        check("⛔ a queued re-run of an older run beside a newer green: refused",
              denied(gate_merge(gated, "requeued")))
        shapes["none"] = []
        check("⛔ no gate run at the head: refused, naming settle",
              "--invoke settle" in reason(gate_merge(gated, "none")))
        answered = guard_answer(_call(_land_call()), config=gated, now=1000.0,
                                store=fresh("gate"),
                                host=_a_host(comments=recorded, gate_code=1))
        check("⛔ a gate listing the host does not answer: denied as unread",
              denied(answered) and "could not be established" in reason(answered),
              reason(answered)[:300])
        for shape in ("queued", "green", "red", "stale"):
            check(f"a workflow whose triggers do not name `edited` holds nothing ({shape})",
                  gate_merge(unedited, shape) == {})
        # ⚠️ The project's root is no clone of that repository, and § 38's reading of one is held
        # by its own cases below, so it is stood in for here.
        read_split = rules_files.landing_reason

        def no_split(_root: str | Path, _base: str, _head: str, _config: Config) -> list[str]:
            return []

        setattr(rules_files, "landing_reason", no_split)
        try:
            through_reader = (gate_merge(loaded_gate, "queued"), gate_merge(loaded_gate, "green"))
        finally:
            setattr(rules_files, "landing_reason", read_split)
        check("⛔ through the shared reader, a host-only entry naming `edited` holds the merge",
              denied(through_reader[0]) and through_reader[1] == {})
        check("⛔ an `edited` comment is not the change's body: a comment event's entry holds "
              "nothing",
              gate_merge(gate_listing("created, edited", event="issue_comment"), "none") == {})
        shapes["pushed"] = [a_gate_run(25, "completed", "failure", "2026-01-01T00:05:00Z"),
                            {**a_gate_run(26, "completed", "success", "2026-01-01T00:06:00Z"),
                             "event": "push"}]
        check("⛔ a push run at the same head is not a reading of the body: the red change run "
              "still holds", denied(gate_merge(gated, "pushed")))
        cased, cased_unread = gate_unread(gated, "AN-OWNER/A-Repository", "7", A_HEAD,
                                          host=_a_host(gate=shapes["queued"], edited=edit_at))
        check("⛔ a change address in another case reaches the same repository's gate",
              cased_unread is None and len(cased) == 1, f"{cased} {cased_unread}")
        check("⛔ under `prompt` the gate's hold is refused, never put to the person",
              denied(answered := gate_merge(gate_listing("opened, edited", prompt=True),
                                            "queued"))
              and "--invoke settle" in reason(answered), reason(answered)[:200])
        gate_policy = [record_body(MERGE_QUESTION, "admitted by the policy", POLICY_BY,
                                     "2026-01-01T00:00:00Z", A_HEAD, APPROVED)]
        check("⛔ over a policy's record the gate's hold is refused too",
              denied(answered := gate_merge(gated, "queued", comments=gate_policy))
              and "--invoke settle" in reason(answered), reason(answered)[:200])
        asked_gate: list[list[str]] = []

        def counting(args: list[str], timeout: int) -> tuple[int, str]:
            asked_gate.append(args)
            return _a_host(comments=recorded)(args, timeout)

        guard_answer(_call(_land_call()), config=unedited, now=1000.0, store=fresh("gate"),
                     host=counting)
        check("and asks the host for no run listing",
              not any(args[:2] == ["run", "list"] for args in asked_gate), f"{asked_gate}")
        for shape, withdrawn in (("queued", True), ("green", False), ("red", True),
                                 ("stale", True)):
            gate_ask, gate_unread_reason, _ = done_held(
                gated, ask_change, A_HEAD,
                host=_a_host(comments=[], gate=shapes[shape], edited=edit_at))
            check(f"the merge ask reads the same gate ({shape}): "
                  + ("withdrawn, worded as the ask" if withdrawn else "not withdrawn"),
                  gate_unread_reason is None
                  and (bool(gate_ask) and all(one.startswith(ASKS) for one in gate_ask)
                       if withdrawn else gate_ask == []), f"{gate_ask}")

        out.append("")
        out.append("A split of a rules file that lost text holds the merge (§ 38, issue 857):")
        clone = rules_files._Project(str(fresh("split")), "clone")  # noqa: SLF001 -- its fixture
        rules_files._configured(clone.root, 900)  # noqa: SLF001
        stated_at = Path(clone.root, ".claude", "mjolnir.yaml")
        stated_at.write_text(stated_at.read_text(encoding="utf-8").replace(
            "OWNER/REPO", "an-owner/a-repository"), encoding="utf-8")
        unsplit = rules_files.OLD
        clone.commit({"CLAUDE.md": unsplit, "docs/runbook.md": "# Runbook\n"})
        clone.push("a-base/ref")
        clone.git("fetch", "-q", "origin")
        whole = rules_files._split_of(unsplit)  # noqa: SLF001
        kept_head = clone.commit(whole, "kept")
        clone.git("checkout", "-q", "main")
        lost_head = clone.commit({**whole, "docs/build.md": str(whole["docs/build.md"]).replace(
            "It is quick.", "")}, "lost")
        clone.git("checkout", "-q", "main")
        plain_head = clone.commit({"src/a.py": "a = 1\n"}, "plain")
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        split_project = reader.load(clone.root)

        def split_merge(head: str) -> Block:
            return guard_answer(
                _call(_land_call()), config=split_project, now=1000.0, store=fresh("split-store"),
                host=_a_host(head=head, comments=[record_body(
                    MERGE_QUESTION, "yes", "a-person", "2026-01-01T00:00:00Z", head, APPROVED)]))

        answered = split_merge(lost_head)
        check("⛔ an approved merge whose split lost a sentence is denied, naming it",
              denied(answered) and "It is quick." in reason(answered), reason(answered)[:400])
        check("an approved merge whose split carried everything goes ahead",
              split_merge(kept_head) == {}, repr(split_merge(kept_head))[:400])
        split_ask = done_held(split_project, ask_change, lost_head, host=_a_host(head=lost_head))
        check("⛔ and the merge ask on the lossy one is withdrawn, naming the same sentence",
              split_ask[1] is None and any("It is quick." in one for one in split_ask[0]),
              repr(split_ask)[:400])
        clone.git("remote", "set-url", "origin", str(Path(clone.root).parent / "gone.git"))
        check("⛔ a split whose base cannot be fetched is denied as unread",
              denied(answered := split_merge(kept_head))
              and "could not be established" in reason(answered), reason(answered)[:400])
        check("a change touching no rules file reads the clone alone, with no fetch to fail",
              split_merge(plain_head) == {}, repr(split_merge(plain_head))[:400])

        def done_record(question: str, verdict: str, head: str) -> tuple[str, int]:
            return write_record("an-owner/a-repository#7", question, "it works", "a-person",
                                "x", head, run=lambda _args, _timeout: (0, ""), verdict=verdict)

        check("the record arm writes a done check's answer with a verdict and the head",
              done_record(a_check, APPROVED, A_HEAD)[1] == 0)
        check("and refuses one with no verdict",
              done_record(a_check, "", A_HEAD)[1] == 2)
        check("and refuses one with no head",
              done_record(a_check, APPROVED, "")[1] == 2)
        check("a question no done check names still carries no verdict",
              done_record("review_depth", APPROVED, A_HEAD)[1] == 2)

        out.append("")
        out.append("No skill puts the merge ask in one question with a person-answered check:")
        planted = ("Put `human_verification` and the merge ask in one question group, so the "
                   "person answers both at once.")
        check("a planted line bundling them reddens", bool(bundled_asks(planted)),
              repr(bundled_asks(planted)))
        for prose in (
            "Ask the merge alongside `human_verification`, together, in the same question.",
            "Offer `merge_now` beside the `checklist_ticked` question.",
            "Without waiting for an answer, put `human_verification` and the merge ask in one "
            "question group.",
            "Put `human_verification` and `merge_now` to the person in a single question.",
            "Ask the merge in the same prompt as `checklist_ticked`.",
        ):
            check(f"so does {prose[:40]!r}", bool(bundled_asks(prose)))
        for prose in (
            "Offer `merge_now` beside `human_verification` in one question, so one answer covers "
            "both.",
            "Put the merge ask and `checklist_ticked` in one question whose options tell a check "
            "that was made from one that was not.",
        ):
            check(f"⛔ and so does the offer's shape without its options, or for another check: "
                  f"{prose[:40]!r}", bool(bundled_asks(prose)))
        for prose in (
            "The merge ask and `human_verification` go in one question, whose options tell a check "
            "that was made from one that was not.",
            "The merge ask is put only once every such check is recorded as passing, and "
            "never in the same question group as `human_verification`.",
            "Put `human_verification` on its own, then the merge ask.",
            "The merge ask is not put in one question with `human_verification`.",
            "A `done:` check a person answers is not the merge ask either.",
        ):
            check(f"the conforming {prose[:40]!r} stays green", not bundled_asks(prose),
                  repr(bundled_asks(prose)))
        shipped = bundled_skill_lines()
        check("the shipped skills and references carry no bundling sentence", not shipped,
              "; ".join(shipped)[:300])

        out.append("")
        out.append("Nothing shipped joins a question that can end the work to one depending on it:")
        # The measured line (#876), under its file's own title, which is where its subject is named.
        exempt_ask = (
            "# File a work item: a unit the project exempts\n\n"
            "- **`ask`** ⇒ the question goes into the same confirmation the split does, with the "
            "class and its\n  kinds named. Not resolved by filing anyway.\n")
        check("the exemption line as it shipped reddens", bool(bundled_endings(exempt_ask)),
              repr(bundled_endings(exempt_ask)))
        joining = (
            "Put whether to release the claim and the scope in one call.",
            "Ask the take-over together with the remaining questions.",
            "The built finding goes in the same question as the design questions.",
            "Ask the go on the approach alongside how the work is split, and the other questions.",
            "Put the `Claim: go?` question and the design question in a single prompt.",
            "Ask for the go of the deploy in the same call as the remaining questions.",
            "Put the gate's three outcomes in one call with the design questions.",
            "Put the contract to the person together with the remaining questions.",
            "Offer to file the burn-down in the same question as the scope.",
            "The claim question is not put alone: it goes in the same call as the design questions.",
        )
        for prose in joining:
            check(f"the planted {prose[:44]!r} reddens", bool(bundled_endings(prose)))
        for prose in (
            "Put the claim question alone, then the design questions in one call.",
            "The exemption is asked first, never in the same call as the split.",
            "The built finding is not put in one question with the design questions.",
            "The remaining questions may share one call where none depends on another.",
            "Release the claim and read its scope in one call.",
            "Take the claim and read the scope of the item at once.",
        ):
            check(f"the conforming {prose[:44]!r} stays green", not bundled_endings(prose),
                  repr(bundled_endings(prose)))
        with tempfile.TemporaryDirectory() as planted_at:
            planted_plugin = Path(planted_at)
            (planted_plugin / "scripts").mkdir()
            (planted_plugin / "scripts" / "ask.py").write_text(
                f"ASK = {joining[0]!r}\nSAID = f'{{ASK}} once'\n", encoding="utf-8")
            carried = bundled_ending_lines(planted_plugin)
            check("a script carrying such a sentence in a string reddens, named by its file",
                  len(carried) == 1 and carried[0].startswith("scripts/ask.py: "), repr(carried))
        joined_lines = bundled_ending_lines()
        check("the shipped skills, references, agents and scripts carry no such sentence",
              not joined_lines, "; ".join(joined_lines)[:300])

        out.append("")
        out.append("No skill folds a setup step into a person-answered check's question:")
        # The case (#732): a stopped stack's restart put to the person inside the check leaves
        # the answer unrecordable, and the check comes twice.
        for prose in (
            "Put `human_verification` asking the person to start the stack and then check the bot.",
            "Fold the restart of the containers into the `human_verification` question.",
            "Ask the person to restart the services inside the `checklist_ticked` question.",
            "Where the stack is down, put `human_verification` as: bring it up, then verify.",
            # A negated fold early in the sentence does not clear a later one.
            "The step is not folded into the check; ask the person to restart the stack and "
            "then verify in `human_verification`.",
        ):
            check(f"the planted {prose[:40]!r} reddens", bool(folded_steps(prose)),
                  repr(folded_steps(prose)))
        for prose in (
            "A step the session is refused, such as starting the stack, is put to the person on "
            "its own before `human_verification`, and is never part of the check's question.",
            "Put `human_verification` on its own once the stack reads as started again.",
            "`human_verification` is put only after this role has exercised the running change.",
            "Ask the person to start the stack, read it back, and only then put "
            "`human_verification`.",
            # Ordinary sequencing after no setup act, and an inflection naming no step.
            "Put `human_verification` once the stack reads as started, and then confirm the "
            "answer is recorded.",
        ):
            check(f"the conforming {prose[:40]!r} stays green", not folded_steps(prose),
                  repr(folded_steps(prose)))
        folded = folded_skill_lines()
        check("the shipped skills and references fold no setup step into such a question",
              not folded, "; ".join(folded)[:300])

        out.append("")
        out.append("No skill stands the change up under `none` (§ 53, #818):")
        # The case (#818): with no target and the person asked to read the change, a session
        # must not stand the tree's stack up itself.
        for prose in (
            "Under `none`, where the person asks, start the stack from the tree and then put "
            "`human_verification`.",
            "With no target configured, stand the change up from the item's tree before the "
            "check is put.",
            "Where `try_it.target` is `none`, launch the services so the person can read the "
            "change.",
            # The arm's own `no` is not a negation of the act (review of #818).
            "Where no target is configured stand the change up from the item's tree.",
        ):
            check(f"the planted {prose[:40]!r} reddens", bool(composed_launches(prose)),
                  repr(composed_launches(prose)))
        for prose in (
            "Under `none` the role composes no launch and stops or starts nothing to stand the "
            "change up.",
            "Each item needing the running change is step 10's, never run against a launch this "
            "role composes.",
            "A request to stand the change up is answered with the same statement and "
            "`try_it.target`, never with a launch.",
            # A stand-up act with no `none` arm stated is the configured target's route.
            "The finishing role stands the target up from the item's tree.",
        ):
            check(f"the conforming {prose[:40]!r} stays green", not composed_launches(prose),
                  repr(composed_launches(prose)))
        launch_lines = composed_launch_lines()
        check("the shipped skills and references stand nothing up under `none`",
              not launch_lines, "; ".join(launch_lines)[:300])

        out.append("")
        out.append("No skill stops or starts what an exclusive resource covers outside a "
                   "claiming call (§ 10, #818):")
        for prose in (
            "Stop the shared stack and start this tree's own.",
            "Pause the main checkout's containers, then run the selective deploy from the tree.",
            "Restart the standing services once the person has read the change.",
            # A claiming call beside another act claims nothing for this one, and a hand-over
            # elsewhere in the sentence clears no act the role takes (review of #818).
            "Stop the shared stack and start this tree's own through the claiming command.",
            "Stop the shared stack and ask the person to check the change.",
        ):
            check(f"the planted {prose[:40]!r} reddens", bool(unclaimed_acts(prose)),
                  repr(unclaimed_acts(prose)))
        for prose in (
            "A step the session is refused, such as starting a stopped stack, is put to the "
            "person on its own.",
            "The process holding it is never killed to unblock a tool, and the stack is not "
            "stopped to free its port.",
            "Start the stack through the project's claiming command, which `claimed_by` "
            "matches.",
            "A role stops nothing an exclusive resource covers.",
        ):
            check(f"the conforming {prose[:40]!r} stays green", not unclaimed_acts(prose),
                  repr(unclaimed_acts(prose)))
        unclaimed_lines = unclaimed_act_lines()
        check("the shipped skills and references stop or start nothing a resource covers "
              "outside a claiming call", not unclaimed_lines, "; ".join(unclaimed_lines)[:300])

        out.append("")
        out.append("A local merge into a held branch is held to the change it lands:")

        def locally(command: str, project: Configuration = config,
                    comments: list[str] = recorded, git: GitRun | None = None,
                    listed: Sequence[int] = (7,)) -> Block:
            return guard_answer(_call(command), config=project, now=1000.0,
                                store=fresh("local"),
                                host=_a_host(comments=comments, listed=listed),
                                git=git if git is not None else _a_git(
                                    commits={"a-work-branch": A_HEAD,
                                             "a-remote/a-work-branch": A_HEAD}))

        for command, linear in (
                (_land_local("a-work-branch"), _land_local("a-work-branch", "--ff-only")),
                (_land_local("a-remote/a-work-branch"),
                 _land_local("a-remote/a-work-branch", "--squash", "--subject", "a-subject")),
                (_land_local("a-work-branch", root="a-directory"),
                 _land_local("a-work-branch", "--ff-only", root="a-directory"))):
            answered = locally(command, comments=[])
            check(f"`{command}` into the integration branch: refused with no record",
                  denied(answered) and "--question" in reason(answered), repr(answered)[:160])
            answered = locally(command)
            check(f"`{command}`: refused over the change's approval, as a merge commit",
                  denied(answered) and HISTORY_CITATION in reason(answered),
                  reason(answered)[:200])
            check(f"`{linear}`: allowed on the change's own approval at its head",
                  locally(linear) == {})
        for command in ("git merge a-work-branch", "git merge --ff-only a-work-branch",
                        "git merge --squash a-remote/a-work-branch",
                        "git -C a-directory merge --ff-only a-work-branch",
                        "cd a-directory && git merge --ff-only a-work-branch",
                        "git pull --rebase a-remote a-work-branch"):
            answered = locally(command)
            check(f"`{command}` made by hand: refused over the change's approval, naming the "
                  "finishing role's command",
                  denied(answered) and BARE_CITATION in reason(answered)
                  and "--local" in reason(answered), reason(answered)[:200])
        answered = locally(_land_local("a-work-branch", "--ff-only"),
                           git=_a_git(commits={"a-work-branch": A_LATER_HEAD}))
        check("a local ref that is not the change's head is refused, naming both",
              denied(answered) and A_HEAD in reason(answered)
              and A_LATER_HEAD in reason(answered), reason(answered)[:200])
        check("and a local ref that resolves to nothing is refused",
              denied(locally(_land_local("a-work-branch", "--ff-only"),
                             git=_a_git(commits={}))))
        opened: tuple[tuple[str, tuple[int, ...]], ...] = (
            ("no open change", ()), ("two open changes", (7, 8)))
        for label, numbers in opened:
            answered = locally(_land_local("a-work-branch", "--ff-only"), listed=numbers)
            check(f"a branch that is the head of {label} is refused, naming the branch",
                  denied(answered) and "a-work-branch" in reason(answered),
                  reason(answered)[:200])
        for redirected in ("git merge a-work-branch 2>&1", "git merge a-work-branch >a-file",
                           "git merge a-work-branch 2>/dev/null"):
            answered = locally(redirected, listed=())
            check(f"a redirected merge names the branch it takes, not the descriptor: "
                  f"{redirected}",
                  denied(answered) and "`a-work-branch`" in reason(answered)
                  and "`2`" not in reason(answered) and "a-file" not in reason(answered),
                  reason(answered)[:200])
        check("two refs merged at once are refused",
              denied(locally("git merge a-work-branch another-work-branch")))
        released = _a_git(branch="release/one", commits={"a-work-branch": A_HEAD})
        check("a branch nothing names as held is free",
              locally("git merge a-work-branch", comments=[], git=released) == {})
        guarded = _a_config([])
        as_block(guarded.data["host"])["landing"] = {"protected": ["release/*"]}
        check("and held once the project names it as protected",
              denied(locally("git merge a-work-branch", project=guarded, comments=[],
                             git=released)))
        as_block(guarded.data["host"])["landing"] = {"protected": "release/*"}
        check("and held where that one name is written without the list",
              denied(locally("git merge a-work-branch", project=guarded, comments=[],
                             git=released)))
        for label, command, git in (
            ("the base merged into a work branch", "git merge a-remote/a-base",
             _a_git(branch="a-work-branch")),
            ("the base pulled into a work branch", "git pull a-remote a-base",
             _a_git(branch="a-work-branch")),
            ("the integration branch brought level with its remote", "git merge --ff-only a-remote/a-base",
             None),
            ("the same with its output redirected and piped",
             "git merge --ff-only a-remote/a-base 2>&1 | tail -2", None),
            ("the same with its errors sent to a file", "git merge --ff-only a-remote/a-base 2>/dev/null",
             None),
            ("the same by its upstream's name", "git merge --ff-only @{u}", None),
            ("the same by a pull naming nothing", "git pull --ff-only", None),
            ("the same by a pull naming the branch itself", "git pull --rebase a-remote a-base",
             None),
            ("a merge already begun, abandoned", "git merge --abort", None),
            ("a merge with no branch checked out", "git merge a-work-branch",
             _a_git(branch=None)),
        ):
            check(f"{label} is free, with nothing read off the host",
                  guard_answer(_call(command), config=config, now=1000.0, store=fresh("local"),
                               host=_a_host(code=1),
                               git=git if git is not None else _a_git()) == {})
        work_git = _a_git(branch="a-work-branch", commits={"a-work-branch": A_HEAD})
        for label, command, git in (
            ("a write whose call goes on to read HEAD", f"curl -X PUT {endpoint} && "
             "git rev-parse HEAD", None),
            ("a write whose call carries the word GET in another command",
             f"curl -X PUT {endpoint}; echo GET", None),
            ("the base checked out and merged into in one call",
             "git checkout a-base && git merge a-work-branch", work_git),
            ("the same by switching", "git switch a-base; git merge a-work-branch", work_git),
            ("the branch checked out before this one, merged by its dash", "git merge -", None),
        ):
            check(f"{label}: refused with no record",
                  denied(guard_answer(_call(command), config=config, now=1000.0,
                                      store=fresh("local"), host=_a_host(comments=[]),
                                      git=git if git is not None else _a_git())))
        check("and a work branch created in the same call and merged into is free",
              guard_answer(_call("git checkout -b another-work-branch && git merge a-remote/a-base"),
                           config=config, now=1000.0, store=fresh("local"),
                           host=_a_host(code=1), git=_a_git()) == {})
        out.append("")
        out.append("History moves one way: the base merged into an item branch, nothing merged "
                   "onto a held branch:")

        def history_call(command: str, project: Configuration = config, git: GitRun | None = None,
                  listed: Sequence[int] = (7,), code: int = 0) -> Block:
            return guard_answer(_call(command), config=project, now=1000.0,
                                store=fresh("history"), host=_a_host(listed=listed, code=code),
                                git=git if git is not None else _a_git(branch="a-work-branch"))

        for command in ("git push --force a-remote a-work-branch",
                        "git push -f a-remote a-work-branch",
                        "git push --force-with-lease a-remote a-work-branch",
                        "git push --force-with-lease=a-work-branch:abc a-remote a-work-branch",
                        "git push a-remote +a-work-branch",
                        "git push a-remote +HEAD:a-work-branch",
                        "git push --force"):
            answered = history_call(command)
            check(f"`{command}` to a branch with an open change: refused, naming the change",
                  denied(answered) and "#7" in reason(answered)
                  and "`a-work-branch`" in reason(answered), reason(answered)[:200])
        check("the same push without force is free",
              history_call("git push a-remote a-work-branch") == {})
        check("a force push to a branch with no open change is free",
              history_call("git push --force a-remote a-work-branch", listed=()) == {})
        answered = history_call("git push --force a-remote a-work-branch", code=1)
        check("a force push whose open change could not be read is refused, saying so",
              denied(answered) and "could not be established" in reason(answered),
              reason(answered)[:200])
        check("and a branch deleted by an empty source is not read as a force push",
              history_call("git push a-remote :a-work-branch", code=1) == {})
        for command in ("git merge a-remote/a-base", "git merge --no-ff a-remote/a-base",
                        "git pull", "git pull --no-rebase a-remote a-base", "git merge @{u}",
                        "git pull --rebase=false"):
            answered = history_call(command, git=_a_git())
            check(f"`{command}` into the integration branch: refused as a merge commit",
                  denied(answered) and HISTORY_CITATION in reason(answered)
                  and "`a-base`" in reason(answered), reason(answered)[:200])
        for command in ("git merge --ff-only a-remote/a-base", "git pull --ff-only",
                        "git pull --rebase", "git pull -r a-remote a-base",
                        "git pull --rebase=merges"):
            check(f"`{command}` into the integration branch is free",
                  history_call(command, git=_a_git()) == {})
        check("and the base merged into an item branch with no flag is free",
              history_call("git merge a-remote/a-base") == {})
        tracked = {"refs/remotes/a-remote/a-base": A_HEAD}
        for command in ("git push a-remote a-base", "git push a-remote HEAD:a-base",
                        "git push a-remote a-work-branch:refs/heads/a-base"):
            answered = history_call(command, git=_a_git(commits=tracked, merges=A_LATER_HEAD))
            check(f"`{command}` carrying a commit with two parents: refused, naming it",
                  denied(answered) and A_LATER_HEAD[:12] in reason(answered),
                  reason(answered)[:200])
            check(f"`{command}` carrying none is free",
                  history_call(command, git=_a_git(commits=tracked)) == {})
        answered = history_call("git push a-remote a-base", git=_a_git(merges=None))
        check("a push onto a held branch whose commits could not be read is refused",
              denied(answered) and "could not be read" in reason(answered),
              reason(answered)[:200])
        guarded_release = _a_config([])
        as_block(guarded_release.data["host"])["landing"] = {"protected": ["release/*"]}
        check("a push onto a branch `protected` names is held the same way",
              denied(history_call("git push a-remote release/one", project=guarded_release,
                           git=_a_git(merges=A_LATER_HEAD))))
        check("and the same commit pushed to an item branch is free",
              history_call("git push a-remote a-work-branch",
                           git=_a_git(merges=A_LATER_HEAD)) == {})
        out.append("")
        out.append("Under the worktree model, the shared checkout takes no commit, push or cut "
                   "on a branch with no claim:")
        cutting = _a_config([], root=A_REPO)
        as_block(cutting.data["branch_model"])["kind"] = WORKTREE_KIND
        claimed = {"refs/remotes/origin/a-prefix/7-a-thing": A_HEAD,
                   "refs/remotes/a-remote/a-prefix/7-a-thing": A_HEAD}

        def shared_call(command: str, project: Configuration = cutting,
                        branch: str | None = "an-unclaimed-branch", shared: bool | None = True,
                        commits: dict[str, str] | None = None) -> Block:
            return guard_answer(_call(command), config=project, now=1000.0,
                                store=fresh("shared"), host=_a_host(listed=()),
                                git=_a_git(branch=branch, shared=shared,
                                           commits=claimed if commits is None else commits))

        for command in ("git switch -c an-unclaimed-branch",
                        "git checkout -b an-unclaimed-branch",
                        "git commit -m 'a message'",
                        "git push -u a-remote an-unclaimed-branch",
                        "git push",
                        "git add a-file && git commit -m 'a message' && git push",
                        "git -C ../a-checkout commit -m 'a message'"):
            answered = shared_call(command)
            check(f"`{command}` in the shared checkout on a branch with no claim: refused, "
                  f"naming the starting role",
                  denied(answered) and SHARED_CHECKOUT_CITATION in reason(answered)
                  and "`start`" in reason(answered)
                  and "`an-unclaimed-branch`" in reason(answered), reason(answered)[:200])
        answered = shared_call("git commit -m 'a message'", branch=None)
        check("a commit on no branch in the shared checkout is refused, saying so",
              denied(answered) and "no branch checked out" in reason(answered),
              reason(answered)[:200])
        for label, command, branch in (
                ("a commit on a branch whose claim is published", "git commit -m 'a message'",
                 "a-prefix/7-a-thing"),
                ("a push of it", "git push a-remote a-prefix/7-a-thing", "a-prefix/7-a-thing"),
                ("a cut of a claimed name", "git switch -c a-prefix/7-a-thing", "a-base"),
                ("the bookkeeping role's commit on the integration branch",
                 "git commit -m 'a message'", "a-base"),
                ("a fast-forward push of the integration branch", "git push a-remote a-base",
                 "a-base"),
                ("a call making no commit, push or cut", "git status && git log -1",
                 "an-unclaimed-branch")):
            check(f"{label} in the shared checkout is free",
                  shared_call(command, branch=branch) == {})
        destined = _a_config([], root=A_REPO)
        as_block(destined.data["branch_model"])["kind"] = WORKTREE_KIND
        destined.data["loop_exempt"] = {"classes": [], "destination": "a-docs-branch"}
        check("an exempt change committed to § 30's stated destination is free",
              shared_call("git commit -m 'a message'", project=destined,
                          branch="a-docs-branch") == {})
        check("a commit on an unclaimed branch in a linked tree is free",
              shared_call("git commit -m 'a message'", shared=False) == {})
        check("a commit where the checkout could not be read proceeds, being undoable",
              shared_call("git commit -m 'a message'", shared=None) == {})
        answered = shared_call("git push a-remote an-unclaimed-branch", shared=None)
        check("a push where the checkout could not be read is refused, saying so",
              denied(answered) and "could not be read" in reason(answered),
              reason(answered)[:200])
        in_place = _a_config([], root=A_REPO)
        as_block(in_place.data["branch_model"])["kind"] = "in_place"
        check("under `in_place` the arm holds nothing",
              shared_call("git switch -c an-unclaimed-branch && git commit -m 'a message'",
                          project=in_place) == {})
        check("and with no branch model stated it holds nothing",
              shared_call("git commit -m 'a message'", project=_a_config([])) == {})
        answered = shared_call("git push --force a-remote an-unclaimed-branch")
        check("a force push the direction admits is still refused in the shared checkout",
              denied(answered) and SHARED_CHECKOUT_CITATION in reason(answered),
              reason(answered)[:200])
        tagged = dict(claimed, **{"refs/tags/a-tag": A_HEAD})
        check("a tag pushed from the integration branch updates no branch, and is free",
              shared_call("git tag a-tag && git push a-remote a-tag", branch="a-base",
                          commits=tagged) == {})
        check("and a branch named like a tag is still read as the branch",
              denied(shared_call("git push a-remote a-tag", commits=dict(
                  tagged, **{"refs/heads/a-tag": A_HEAD}))))
        check("the main tree of another repository is no project's shared checkout",
              shared_call("git -C ../a-scratch commit -m 'a message'",
                          project=_a_config_at_kind(WORKTREE_KIND, "/a-scratch-elsewhere")) == {})
        check("and a configuration naming no code root holds nothing",
              shared_call("git commit -m 'a message'",
                          project=_a_config_at_kind(WORKTREE_KIND, "")) == {})
        for command in ("git switch --detach && git commit -m 'a message'",
                        "git checkout --detach && git commit -m 'a message'",
                        "git switch -d && git commit -m 'a message'"):
            answered = shared_call(command, branch="a-base")
            check(f"`{command}` on the integration branch: refused as a commit on no branch",
                  denied(answered) and "no branch checked out" in reason(answered),
                  reason(answered)[:200])
        check("a branch checked out by `-t` is followed to its published name",
              shared_call("git checkout -t origin/a-prefix/7-a-thing && git commit -m 'a message'",
                          branch="a-base") == {})
        for stated, method_command, refused_here in (
                ("squash", _land_call(method="merge"), True),
                ("rebase", _land_call(method="merge"), True),
                ("squash", "gh pr merge 7 --merge", True),
                ("squash", f"gh api -X PUT {endpoint}", True),
                ("squash", f"gh api -X PUT {endpoint} -f merge_method=merge", True),
                ("squash", _land_call(method="squash"), False),
                ("rebase", _land_call(method="rebase"), False),
                (MERGE_COMMIT_METHOD, _land_call(method="merge"), False)):
            landing = _a_config([])
            as_block(landing.data["host"])["landing"] = {"method": stated}
            answered = guard_answer(_call(method_command), config=landing, now=1000.0,
                                    store=fresh("history"), host=_a_host(comments=recorded))
            check(f"`{method_command}` where the project lands by `{stated}`: "
                  + ("refused, naming the method" if refused_here else "allowed on its record"),
                  (denied(answered) and stated in reason(answered)
                   and HISTORY_CITATION in reason(answered)) if refused_here
                  else answered == {}, reason(answered)[:200])

        out.append("")
        out.append("An item created by hand, outside the filing role, is refused (§ 7):")

        def filing_call(command: str) -> Block:
            return guard_answer(_call(command), config=_a_config([]), now=1000.0,
                                store=fresh("filing"), host=_a_host(comments=[]))

        issues = "repos/an-owner/a-repository/issues"
        for refused_call in (
                "gh issue create --repo an-owner/a-repository --label bug --title a-title",
                "gh issue -R an-owner/a-repository create --title a-title",
                "gh project item-create 1 --owner an-owner --title a-title",
                "jira issue create -tTask -s a-summary",
                "acli jira workitem create --summary a-summary",
                f"gh api {issues} -f title=a-title",
                f"gh api -X POST /{issues} --input a-body.json",
                "gh api graphql -f query='mutation { createIssue(input: {}) { issue { id } } }'",
                f"curl -X POST https://api.github.invalid/{issues} -d @a-body.json",
                f"curl -s https://api.github.invalid/{issues} --json @a-body.json",
                "curl -XPOST https://a-site.invalid/rest/api/3/issue -H a-header",
                "curl --request POST 'https://a-site.invalid/rest/api/2/issue/bulk'",
                "curl -d name=a-card 'https://api.trello.invalid/1/cards?idList=a-list'",
                "http POST https://a-site.invalid/rest/api/3/issue summary=a-summary",
                "http https://a-site.invalid/rest/api/3/issue summary=a-summary",
                f"gh api https://api.github.invalid/{issues} -f title=a-title",
                f"curl -sd @a-body.json https://api.github.invalid/{issues}",
                f"curl --data=@a-body.json https://api.github.invalid/{issues}",
                "env GH_REPO=an-owner/a-repository gh issue create --title a-title",
                "git status && gh issue create --title a-title"):
            answered = filing_call(refused_call)
            check(f"`{refused_call[:60]}` is refused, naming the filing role",
                  denied(answered) and FILING_CITATION in reason(answered)
                  and "filing role" in reason(answered), reason(answered)[:200])
        for allowed_call in (
                "python3 plugins/mjolnir/scripts/port.py --invoke create_item --argument a-body",
                "gh issue list --repo an-owner/a-repository",
                "gh issue view 738 --json title",
                "gh issue comment 738 --body a-comment",
                f"gh api {issues}",
                f"gh api {issues} --jq '.[].number'",
                f"gh api -X PATCH {issues}/7 -f state=closed",
                f"gh api {issues}/7/comments -f body=a-comment",
                f"curl -s https://api.github.invalid/{issues}",
                f"curl -X POST https://api.github.invalid/{issues}/7/comments -d @a-body.json",
                "curl -G https://a-site.invalid/rest/api/3/issue -d fields=summary",
                "http https://a-site.invalid/rest/api/3/issue fields==summary",
                f"gh api {issues}/7/comments -F 'body=see https://api.github.invalid/{issues}'",
                f"curl -d @a-body.json -H 'Link: https://api.github.invalid/{issues}' "
                "https://a-site.invalid/a-hook",
                "gh issue create --help",
                "grep -rn 'gh issue create' plugins",
                "git commit -m 'gh issue create is refused'"):
            answered = filing_call(allowed_call)
            check(f"`{allowed_call[:60]}` creates nothing and is not refused",
                  not denied(answered), reason(answered)[:200])

        out.append("")
        out.append("A change opened outside the finishing role's command is refused (§ 7):")
        pulls = "repos/an-owner/a-repository/pulls"
        raw_create = "gh pr create --repo an-owner/a-repository --base main --body-file b.md"
        for refused_call in (
                raw_create,
                f"gh pr create -d --title a-title --body 'see https://api.github.invalid/{issues}'",
                "gh pr -R an-owner/a-repository create --fill",
                "gh pr new --fill",
                f"gh api {pulls} -f title=a-title -f head=a -f base=main",
                f"gh api -X POST /{pulls} --input a-body.json",
                "gh api graphql -f query='mutation { createPullRequest(input: {}) { id } }'",
                f"curl -X POST https://api.github.invalid/{pulls} -d @a-body.json",
                f"curl -sd @a-body.json https://api.github.invalid/{pulls}",
                f"curl -d @a-body.json api.github.invalid/{pulls}",
                f"wget --post-file=a-body.json https://api.github.invalid/{pulls}",
                f"http POST https://api.github.invalid/{pulls} title=a-title",
                "env GH_REPO=an-owner/a-repository gh pr create --fill",
                "git push origin a-branch && gh pr create --fill"):
            answered = filing_call(refused_call)
            check(f"`{refused_call[:60]}` is refused, naming the finishing role and its command",
                  denied(answered) and CREATE_CITATION in reason(answered)
                  and "finishing role" in reason(answered)
                  and "open_change.py" in reason(answered), reason(answered)[:200])
        for allowed_call in (
                "python3 plugins/mjolnir/scripts/open_change.py --repo an-owner/a-repository "
                "--branch feature/7-x --title 'gh pr create is refused' --body-file b.md "
                "--repo-root . --source-root .",
                "gh pr view 7 --json milestone",
                "gh pr list --head feature/7-x",
                "gh pr edit 7 --body-file b.md",
                "gh pr reopen 7",
                "gh pr create --help",
                f"gh api {pulls}",
                f"gh api {pulls} --jq '.[].number'",
                f"gh api -X PATCH {pulls}/7 -f title=a-title",
                f"gh api {pulls}/7/comments -f body=a-comment",
                f"curl -s https://api.github.invalid/{pulls}",
                "grep -rn 'gh pr create' plugins",
                f"wget -qO- https://api.github.invalid/{pulls}",
                "git commit -m 'gh pr create is refused'"):
            answered = filing_call(allowed_call)
            check(f"`{allowed_call[:60]}` opens nothing and is not refused",
                  not denied(answered), reason(answered)[:200])
        # ⛔ Planted: with the arm removed, the raw create reads as allowed, so the refusal
        # above is this arm's and no other's.
        this_module = sys.modules[__name__]
        kept_arm = create_change_guard

        def no_arm(_config: Reading, _command: str) -> Block:
            return {}

        setattr(this_module, "create_change_guard", no_arm)
        try:
            unarmed = filing_call(raw_create)
        finally:
            setattr(this_module, "create_change_guard", kept_arm)
        check("planted: with the arm removed, the raw create is no longer refused",
              not denied(unarmed), reason(unarmed)[:200])

        out.append("")
        out.append("A merge made outside the finishing role's command is refused (§ 7):")
        by_hand = (
            "gh pr merge 7 --squash",
            "gh pr merge 7 --repo an-owner/a-repository --squash --delete-branch",
            "gh pr merge --squash",
            "gh api --method PUT repos/an-owner/a-repository/pulls/7/merge",
            f"curl -X PUT {endpoint}",
            "git merge --ff-only a-work-branch",
            "git pull --rebase a-remote a-work-branch",
        )
        local_git = _a_git(commits={"a-work-branch": A_HEAD,
                                    "a-remote/a-work-branch": A_HEAD})
        policy_mode = _a_config([])
        policy_mode.data["merge"] = {"mode": MERGE_MODE_POLICY}
        prompt_mode = _a_config([])
        as_block(prompt_mode.data["host"])["landing"] = {"unrecorded_merge": UNRECORDED_PROMPT}
        policy_said = record_body(MERGE_QUESTION, f"admitted on bundle {'0' * 64}", POLICY_BY,
                                  "x", A_HEAD, APPROVED)

        def merged_by(command: str, project: Configuration = config,
                      comments: Sequence[str] = tuple(recorded),
                      mode: str | None = None) -> Block:
            return guard_answer(_call(command, mode=mode), config=project, now=1000.0,
                                store=fresh("bare"), host=_a_host(comments=list(comments)),
                                git=local_git)

        for command in by_hand:
            answered = merged_by(command)
            check(f"`{command}` over an approved record at the head: refused, naming the "
                  "finishing role and its command",
                  denied(answered) and BARE_CITATION in reason(answered)
                  and "finishing role" in reason(answered) and "land.py" in reason(answered),
                  reason(answered)[:200])
            check(f"`{command}` under `prompt`: refused, never put to the person",
                  denied(merged_by(command, project=prompt_mode, mode="default")))
            check(f"`{command}` over the policy's record under `{MERGE_MODE_POLICY}`: refused",
                  denied(answered := merged_by(command, project=policy_mode,
                                               comments=[policy_said]))
                  and BARE_CITATION in reason(answered), reason(answered)[:200])
            check(f"`{command}` under `{MERGE_MODE_PERSON}`: that setting's refusal, unchanged",
                  denied(answered := merged_by(command, project=on_host))
                  and MERGE_MODE_PERSON in reason(answered)
                  and BARE_CITATION not in reason(answered), reason(answered)[:200])
        for label, command in (
            ("the finishing role's command, naming the item", _land_call()),
            ("the same for a change that carries no item, stated", _land_call(item=None)),
            ("the same landing locally", _land_local("a-work-branch", "--ff-only")),
        ):
            check(f"{label}: allowed on the approved record",
                  merged_by(command) == {}, reason(merged_by(command))[:200])
            check(f"{label}: and refused with no record, naming the merge ask",
                  denied(answered := merged_by(command, comments=()))
                  and "--question" in reason(answered), reason(answered)[:200])
        check(f"under `{MERGE_MODE_POLICY}` the policy's record admits the finishing role's "
              "command",
              merged_by(_land_call(), project=policy_mode, comments=[policy_said]) == {})
        # ⛔ The command read in a form the guard cannot read exactly fails closed: the shell
        # may hand it words the guard never saw (a review finding, reproduced).
        for label, command in (
            ("a call the command's own grammar refuses",
             f"python3 {LAND_SCRIPT} --change an-owner/a-repository#7 --method squash"),
            ("a change the shell expands",
             f"C=an-owner/a-repository#7; python3 {LAND_SCRIPT} --change $C --method squash "
             "--no-item"),
        ):
            check(f"{label}: refused over an approved record, as a change nothing resolves",
                  denied(answered := merged_by(command)) and "resolve" in reason(answered),
                  reason(answered)[:200])
        for label, command in (
            ("under an interpreter flag that takes a value",
             _land_call().replace("python3", "python3 -X utf8", 1)),
            ("through `uv run`", _land_call().replace("python3", "uv run", 1)),
            ("followed by a shell comment", _land_call() + " # landing it"),
        ):
            check(f"the command {label}: held to the record, refused with none",
                  denied(answered := merged_by(command, comments=()))
                  and "--question" in reason(answered), reason(answered)[:200])
        answered = merged_by(_land_call() + " && gh pr merge 8 --squash --repo "
                             "an-owner/a-repository")
        check("a merge by hand chained behind the command is refused, the `#` of its change "
              "hiding nothing after it",
              denied(answered) and BARE_CITATION in reason(answered), reason(answered)[:200])
        for label, command, git in (
            ("the base merged into a work branch", "git merge a-remote/a-base",
             _a_git(branch="a-work-branch")),
            ("a held branch brought level with its own remote",
             "git merge --ff-only a-remote/a-base", None),
            ("a merge already begun, continued", "git merge --continue", None),
            ("a merge already begun, abandoned", "git merge --abort", None),
            ("a change's merge state read", "gh pr view 7 --json state,mergedAt,mergeCommit",
             None),
        ):
            check(f"{label} lands no change and stays free",
                  guard_answer(_call(command), config=config, now=1000.0, store=fresh("bare"),
                               host=_a_host(code=1),
                               git=git if git is not None else _a_git()) == {})
        # ⛔ The planted violation: the same bare merge over the same approved record,
        # read by the record arm alone with this arm stood down, is allowed -- which the
        # first assertion of this section reddens on, so that assertion is the arm's.
        stood_down = merge_guard(config, "gh pr merge 7 --squash",
                              host=_a_host(comments=recorded))
        check("planted: with the arm stood down the bare merge is allowed, so the refusal "
              "above is the arm's", stood_down == {}, repr(stood_down)[:200])

        out.append("")
        out.append("Every call in a command is read, whatever comes before it:")
        answered = history_call("git push --force a-remote a-work-branch && gh pr merge 7 --squash")
        check("a force push beside a host merge is still read",
              denied(answered) and "force-pushes" in reason(answered), reason(answered)[:200])
        answered = history_call("git pull --ff-only && git merge a-remote/a-base", git=_a_git())
        check("a linear pull before a merge does not hide the merge",
              denied(answered) and HISTORY_CITATION in reason(answered), reason(answered)[:200])
        check("a force push naming a branch beside `--tags` is read",
              denied(history_call("git push --force --tags a-remote a-work-branch")))
        check("and `--tags` alone updates no branch, so nothing is read for it",
              history_call("git push --force --tags", code=1) == {})
        check("a push onto a held branch beside `--tags` is read",
              denied(history_call("git push --tags a-remote a-base",
                                  git=_a_git(merges=A_LATER_HEAD))))
        escaped_body = ("curl -X PUT -d \"{\\\"merge_method\\\":\\\"squash\\\"}\" "
                        "https://api.github.invalid/repos/an-owner/a-repository/pulls/7/merge")
        check("an endpoint body with escaped quotes is read for its method",
              host_merge_method(escaped_body) == "squash", repr(host_merge_method(escaped_body)))
        check("a pull stating `--ff-only` beside `--no-rebase` is a fast-forward",
              linear_flags("pull", ["--no-rebase", "--ff-only"]))
        two_held = {"refs/remotes/a-remote/a-base": A_HEAD,
                    "refs/remotes/a-remote/release/one": A_HEAD}
        check("a fast-forward of one held branch onto another carries no new merge commit",
              history_call("git push a-remote a-base:release/one", project=guarded_release,
                           git=_a_git(commits=two_held, merges=A_LATER_HEAD,
                                      covers=("refs/remotes/a-remote/a-base",))) == {})
        check("and a merge commit no held branch holds is still refused on the same push",
              denied(history_call("git push a-remote a-base:release/one",
                                  project=guarded_release,
                                  git=_a_git(commits=two_held, merges=A_LATER_HEAD))))
        prompting_squash = _a_config([])
        as_block(prompting_squash.data["host"])["landing"] = {
            "unrecorded_merge": UNRECORDED_PROMPT, "method": "squash"}
        answered = guard_answer(_call("gh pr merge 7 --merge", mode="default"),
                                config=prompting_squash, now=1000.0, store=fresh("history"),
                                host=_a_host(comments=[]))
        check("a merge commit the project would put to the person is refused instead",
              denied(answered) and HISTORY_CITATION in reason(answered), reason(answered)[:200])
        squashing = _a_config([])
        as_block(squashing.data["host"])["landing"] = {"method": "squash"}
        answered = guard_answer(_call(_land_call(method="merge")), config=squashing, now=1000.0,
                                store=fresh("history"), host=_a_host(comments=[]))
        check("a merge commit with no record names both refusals, the direction first",
              denied(answered) and reason(answered).index(HISTORY_CITATION)
              < reason(answered).index("--question"), reason(answered)[:300])

        check("a configuration that does not resolve refuses a local merge into the "
              "integration branch",
              denied(unread_merge_guard("git merge a-work-branch", "", git=_a_git())))
        check("and leaves the base merged into a work branch alone",
              unread_merge_guard("git merge a-remote/a-base", "",
                                 git=_a_git(branch="a-work-branch")) == {})

        # --- a merge put to the person at the prompt ----------------------
        out.append("")
        out.append("A project may put a merge no approval covers to the person at the prompt:")
        prompting = _a_config([])
        as_block(prompting.data["host"])["landing"] = {"unrecorded_merge": UNRECORDED_PROMPT}
        refusing = _a_config([])
        as_block(refusing.data["host"])["landing"] = {"unrecorded_merge": UNRECORDED_DENY}
        notes = itertools.count()

        def decision(answer: Block) -> str:
            return str(as_block(answer.get("hookSpecificOutput")).get("permissionDecision") or "")

        def at_prompt(project: Configuration = prompting, comments: Sequence[str] = (),
                      mode: str = "default", where: Path | None = None,
                      command: str = _land_call(), code: int = 0, number: int | None = 7,
                      head: str | None = A_HEAD) -> Block:
            return guard_answer(_call(command, mode=mode), config=project, now=1000.0,
                                store=where or fresh(f"prompt-{next(notes)}"),
                                host=_a_host(comments=list(comments), code=code, number=number,
                                             head=head))

        for mode in sorted(live.ANSWERED_BY_A_PERSON):
            answered = at_prompt(mode=mode)
            check(f"no record, in {mode!r}: put to the person", decision(answered) == "ask",
                  repr(answered)[:160])
        answered = at_prompt()
        check("and the prompt names the change, the commit and that the answer is recorded",
              "an-owner/a-repository#7" in reason(answered) and A_HEAD in reason(answered)
              and "recorded" in reason(answered), reason(answered)[:200])
        for mode in [*sorted(live.ANSWERED_BY_THE_SESSION), "", "a-mode-nobody-named"]:
            answered = at_prompt(mode=mode)
            check(f"in {mode!r}, where no person answers: refused, saying why",
                  denied(answered) and "no person answers" in reason(answered)
                  and "--question" in reason(answered), repr(answered)[:160])
        check("a project stating nothing is refused in a mode a person answers",
              denied(at_prompt(project=config)))
        check("and so is one stating deny", denied(at_prompt(project=refusing)))
        for verdict in [*(word for word in verdicts() if word != APPROVED), ""]:
            check(f"a last record whose verdict is {verdict!r}: put to the person",
                  decision(at_prompt(comments=[record_body(
                      MERGE_QUESTION, "not now", "a-person", "x", A_HEAD, verdict)])) == "ask")
        check("an approval given at an earlier commit: put to the person",
              decision(at_prompt(comments=recorded, head=A_LATER_HEAD)) == "ask")
        check("an approval covering this commit is allowed without a prompt",
              at_prompt(comments=recorded) == {})
        unanswered: tuple[tuple[str, _HostAnswers], ...] = (
            # ⚠️ No change left unresolved: the finishing role's command always names its
            # change, and the client's form naming none is refused as a merge by hand.
            ("a record the host did not answer for", {"code": 1}),
            ("a head the host did not answer for", {"head": None}))
        for label, host in unanswered:
            check(f"{label}: refused even where the project prompts",
                  denied(at_prompt(**host)))

        out.append("")
        out.append("An approval given at the prompt is recorded, or the report says it was not:")
        bodies: list[str] = []

        def recording(code: int = 0) -> HostRun:
            def run(args: list[str], _timeout: int) -> tuple[int, str]:
                bodies.append(Path(args[args.index("--body-file") + 1]).read_text(
                    encoding="utf-8"))
                return code, "an-address-the-host-printed"
            return run

        def finished(where: Path, event: str = "PostToolUse", project: Configuration = prompting,
                     code: int = 0) -> Block:
            return release_answer({**_call(_land_call(), mode="default"),
                                   "hook_event_name": event},
                                  config=project, now=1000.0, store=where,
                                  host=recording(code),
                                  read=_no_reading)

        where = fresh("prompt-recorded")
        at_prompt(where=where)
        said = str(finished(where).get("systemMessage") or "")
        written = answers_in(bodies[-1]) if bodies else []
        check("the call having run, the answer is recorded as the merge ask's own",
              [(a["question"], a["verdict"], a["at commit"]) for a in written]
              == [(MERGE_QUESTION, APPROVED, A_HEAD)], repr(written))
        check("and names the route as who answered, and no person",
              [a["answered by"] for a in written] == [PROMPT_ANSWERER], repr(written))
        check("and the report says it was recorded",
              "recorded on the change" in said and "NOT" not in said, said[:200])
        check("and the record it wrote is one the guard then allows",
              at_prompt(comments=bodies[-1:]) == {})
        before = len(bodies)
        finished(where)
        check("a second exit event for the same call writes nothing more", len(bodies) == before)
        where = fresh("prompt-unwritten")
        at_prompt(where=where)
        said = str(finished(where, code=1).get("systemMessage") or "")
        check("a record the host refused is reported as not recorded",
              "NOT recorded" in said and "record" in said, said[:200])

        def raising(error: Exception) -> HostRun:
            def run(args: list[str], _timeout: int) -> tuple[int, str]:
                raise error
            return run

        raised_by: tuple[tuple[str, Exception, bool], ...] = (
            ("a write that times out", subprocess.TimeoutExpired(["gh"], HOST_TIMEOUT), True),
            ("a client that is not there", FileNotFoundError("gh"), False))
        for label, raised, unknown in raised_by:
            where = fresh(f"prompt-raised-{next(notes)}")
            at_prompt(where=where)
            said = str(release_answer(
                {**_call(_land_call(), mode="default"), "hook_event_name": CALL_FINISHED},
                config=prompting, now=1000.0, store=where, host=raising(raised),
                read=_no_reading).get("systemMessage") or "")
            if unknown:
                # ⛔ A write stopped at its bound may have landed, so it is never
                # reported as not recorded: the comments are read before `record`.
                check(f"{label}: reported as unknown, naming the comments to read before "
                      "`record` runs again, never as not recorded",
                      "unknown" in said and "change's comments" in said and "`record`" in said
                      and "NOT recorded" not in said, said[:300])
            else:
                check(f"{label}: reported as not recorded rather than raised",
                      "NOT recorded" in said, said[:200])
        where = fresh("prompt-failed")
        at_prompt(where=where)
        before = len(bodies)
        said = str(finished(where, event="PostToolUseFailure").get("systemMessage") or "")
        check("a call that failed records nothing", len(bodies) == before)
        check("and says that nothing was recorded", "no answer" in said and "recorded" in said,
              said[:200])
        where = fresh("prompt-replaced")
        at_prompt(where=where)
        at_prompt(where=where, comments=recorded)
        before = len(bodies)
        finished(where)
        check("a note a declined prompt left is cleared by the next answer to the same call",
              len(bodies) == before)
        where = fresh("prompt-never-asked")
        at_prompt(where=where, comments=recorded)
        before = len(bodies)
        finished(where)
        check("a merge a recorded approval allowed writes no second record",
              len(bodies) == before)
        check("the finishing role's local landing with no record is put to the person too",
              decision(guard_answer(_call(_land_local("a-work-branch", "--ff-only"),
                                          mode="default"), config=prompting,
                                    now=1000.0, store=fresh("prompt-route"),
                                    host=_a_host(comments=[]),
                                    git=_a_git(commits={"a-work-branch": A_HEAD})))
              == "ask")
        for label, command in (
            ("the client's merge subcommand", "gh pr merge 7 --squash"),
            ("a local merge into the integration branch", "git merge --ff-only a-work-branch"),
            ("a write to the endpoint by its address",
             "curl -X PUT https://api.github.invalid/repos/an-owner/a-repository/pulls/7/merge"),
        ):
            answered = guard_answer(_call(command, mode="default"), config=prompting,
                                    now=1000.0, store=fresh("prompt-route"),
                                    host=_a_host(comments=[]),
                                    git=_a_git(commits={"a-work-branch": A_HEAD}))
            check(f"{label} made by hand is refused, never put to the person",
                  denied(answered) and BARE_CITATION in reason(answered), reason(answered)[:200])
        allowed_after = _registered_timeout(CALL_FINISHED)
        check("and the write and the reads after it fit inside the exit hook's own timeout",
              isinstance(allowed_after, (int, float))
              and HOST_TIMEOUT + 2 * BEHIND_TIMEOUT < allowed_after,
              f"{HOST_TIMEOUT} + 2 x {BEHIND_TIMEOUT}, {allowed_after}")

        # ⛔ The measured leak, asserted directly rather than implied by the
        # ordering of the code: a place taken by a call that is then refused is a
        # place nothing releases, a call refused before it runs reaching no event
        # at all.
        out.append("")
        out.append("A call this guard refuses leaves no place behind:")
        where = fresh("ordering")
        both = _a_config([_a_resource(cap=1, claimed_by="pr merge")])
        answered = guard_answer(_call("gh pr merge 7"), config=both, now=1000.0,
                                store=where, host=_a_host(comments=[]))
        check("the merge is refused", denied(answered))
        check("and nothing was held on its way to being refused",
              not live_leases(where, 1000.0),
              f"{len(live_leases(where, 1000.0))} lease(s) left behind")

        # ⛔ The same rule across resources rather than across arms: one call may
        # claim several, and a place taken for a call a later resource refuses is
        # a place nothing releases.
        out.append("")
        out.append("A call refused on one resource gives back the place it took on another:")
        where = fresh("several")
        several = _a_config([
            _a_resource(name="the-free-one", cap=2, claimed_by="a-claiming-command"),
            _a_resource(name="the-full-one", cap=1, claimed_by="a-claiming-command"),
        ])
        guard_answer(_call("a-claiming-command", session="the-holder"), config=several,
                     now=1000.0, store=where)
        before = len(live_leases(where, 1000.0))
        answered = guard_answer(_call("a-claiming-command", session="another"), config=several,
                                now=1000.0, store=where)
        check("the call is refused on the resource that is full", denied(answered))
        check("and names only that one", "the-full-one" in reason(answered)
              and "the-free-one" not in reason(answered), reason(answered)[:140])
        check("and left no place behind on the one that had room",
              len(live_leases(where, 1000.0)) == before,
              f"{len(live_leases(where, 1000.0))} lease(s), was {before}")

        out.append("")
        out.append("And it answers for a merge and for nothing else:")
        for label, command in (
            ("a read of the same change", "gh pr view 7 --json state"),
            ("a path that merely contains the word", "gh api repos/an-owner/a-repository/merges"),
            ("a local merge of branches", "git -C . merge --no-ff a-branch"),
            ("a tool that is not the guarded one", ""),
            # ⚠️ The same path, read rather than written — which is one of the
            # reads the finishing role makes *before* it merges anything, so a
            # grammar firing on the path alone would refuse it.
            ("the raw arm read rather than written",
             "gh api repos/an-owner/a-repository/pulls/7/merge"),
            ("and the same read with its method stated",
             "gh api --method GET repos/an-owner/a-repository/pulls/7/merge"),
        ):
            payload: Block = (_call(command) if command
                              else {"tool_name": "Write", "tool_input": {}})
            answered = guard_answer(payload, config=config, now=1000.0, store=fresh("merge"),
                                    host=_a_host(comments=[]), git=_a_git("a-work-branch"))
            check(f"{label}: no answer", answered == {}, repr(answered)[:140])

        # --- the run the host has already made ------------------------------
        out.append("")
        out.append("A command the host has already run for this commit is refused:")

        def already(command: str, project: Config | None = None, runs: list[Value] | None = None,
                    jobs: list[Value] | None = None, mergeable: str | None = None,
                    host_code: int = 0, tree: TreeRead | None = None,
                    merge_status: str | None = None,
                    environment: Mapping[str, str] | None = None, probe: ShellRun | None = None,
                    cwd: str | None = None, session: str | None = None,
                    change: ChangeRead = A_CHANGE_NOTHING_WATCHES,
                    refused: dict[str, str] | None = None) -> Block:
            return already_run_guard(
                project if project is not None else _a_project(A_MIRRORED_RUN),
                command,
                host=_a_host_making(runs=runs if runs is not None else [_a_run()],
                                    jobs=jobs, mergeable=mergeable, code=host_code,
                                    merge_status=merge_status, refused=refused),
                code=tree if tree is not None else _a_tree(),
                environment=environment if environment is not None else {},
                probe=probe,
                cwd=cwd,
                session=session,
                change=change,
            )

        def message_of(answer: Block) -> str:
            return str(answer.get("systemMessage", ""))

        answered = already("a-mirrored-command")
        check("the mirrored command in command position is refused", denied(answered),
              repr(answered)[:160])
        check("and the refusal names the run it was refused on",
              "A workflow" in reason(answered), reason(answered)[:160])
        check("and names what would unblock it",
              "`settle`" in reason(answered), reason(answered)[:200])

        # ⛔ The measured defect this answer exists against (issue 654): read on the
        # runs alone, a tree the host had not seen yet let every mirrored command
        # through, and a session ran each one locally before every push and then
        # waited for the host to run the same commands on the same code.
        out.append("")
        out.append("A mirrored command the host will run for the change is refused before the push:")
        unpushed_states: tuple[tuple[str, _AlreadyArgs], ...] = (
            ("a tree carrying edits",
             {"tree": _a_tree(dirty=True), "change": A_CHANGE_IT_REACHES}),
            ("a commit the host has no run of yet",
             {"tree": _a_tree(head="an-unpushed-commit"), "runs": [],
              "change": A_CHANGE_IT_REACHES}),
            ("a commit whose only run is another workflow's",
             {"runs": [_a_run(workflow="Another workflow")], "change": A_CHANGE_IT_REACHES}),
        )
        for label, kwargs in unpushed_states:
            unpushed = already("a-mirrored-command", **kwargs)
            check(f"{label}: refused", denied(unpushed), repr(unpushed)[:200])
            check(f"{label}: and the answer is `{THE_HOSTS_TO_RUN}`",
                  THE_HOSTS_TO_RUN in reason(unpushed), reason(unpushed)[:200])
            check(f"{label}: naming the workflow and the remedy",
                  "A workflow" in reason(unpushed) and "push" in reason(unpushed)
                  and "`settle`" in reason(unpushed), reason(unpushed)[:300])
        for label, call in (
            ("a command no workflow mirrors", "an-unmirrored-command"),
            ("a call whose prose merely carries the mirrored one",
             "a-printing-command a-mirrored-command"),
        ):
            allowed = already(call, tree=_a_tree(dirty=True), change=A_CHANGE_IT_REACHES)
            check(f"{label}, on the same unpushed tree: allowed", allowed == {},
                  repr(allowed)[:200])
        only_releases = _a_project([{"workflow": "A workflow", "mirrors": "a-mirrored-command",
                                     "triggers": "pull_request -> a-release-branch"}])
        for label, project, read_as, expected in (
            ("a workflow whose triggers do not fire on the change",
             only_releases, A_CHANGE_IT_REACHES, NOTHING_HAS_RUN),
            ("a change that could not be read", None,
             _a_change(unread="a reason the change was not read"), UNESTABLISHED),
        ):
            answered = already("a-mirrored-command", project=project, tree=_a_tree(dirty=True),
                               change=read_as)
            check(f"{label}: proceeds", not denied(answered), repr(answered)[:200])
            check(f"{label}: and the answer is `{expected}`", expected in message_of(answered),
                  message_of(answered)[:200])
        def triggered(triggers: str) -> Config:
            return _a_project([{"workflow": "A workflow", "mirrors": "a-mirrored-command",
                                "triggers": triggers}])

        check("a trigger naming both types the next push may produce reaches the change",
              denied(already("a-mirrored-command",
                             project=triggered("pull_request (opened, synchronize) -> *"),
                             tree=_a_tree(dirty=True), change=A_CHANGE_IT_REACHES)))
        # ⛔ Measured by review: read as reached where either type reached, a
        # workflow filtering on `opened` refused a call for an already-open change
        # the host would not run it for.
        one_type = already("a-mirrored-command", project=triggered("pull_request (opened) -> *"),
                           tree=_a_tree(dirty=True), change=A_CHANGE_IT_REACHES)
        check("a trigger naming one of the two is unestablished, and the call proceeds",
              not denied(one_type) and UNESTABLISHED in message_of(one_type),
              repr(one_type)[:200])
        check("a tree standing on its base is read as a push to it",
              denied(already("a-mirrored-command", project=triggered("push -> a-base"),
                             tree=_a_tree(dirty=True),
                             change=_a_change(branch="a-base", base="a-base"))))
        # ⛔ Measured by review: read as the change against the base alone, a
        # workflow triggered on a push to any branch was read as reaching nothing.
        check("a branch's own push is read beside the change it opens",
              denied(already("a-mirrored-command", project=triggered("push -> *"),
                             tree=_a_tree(dirty=True), change=A_CHANGE_IT_REACHES)))
        # ⛔ Measured by review: asked whether the change is conflicted before the
        # reach was read, an uncomputed merge state — the ordinary state just after a
        # push — let a pushed commit with no run yet through, and a conflicted one
        # proceeded where an edited tree on the same branch was refused.
        for label, mergeable in (("uncomputed", "UNKNOWN"), ("conflicted", "CONFLICTING")):
            unread_state = already("a-mirrored-command", runs=[], mergeable=mergeable,
                                   tree=_a_tree(head="a-pushed-commit"),
                                   change=A_CHANGE_IT_REACHES)
            check(f"a commit with no run yet whose merge state is {label} is still refused",
                  denied(unread_state), repr(unread_state)[:200])
        # ⛔ A read refused for a rate limit proceeds, in this guard's open direction,
        # and says it was refused -- never *nothing has run* or *no change open*.
        limit = "gh: API rate limit exceeded for user ID 1. (HTTP 403)"
        conflict_unread = change_is_conflicted(
            "an-owner/a-repository", ".", run=lambda _args, _root, _timeout: (1, limit))
        check("a conflict read refused for a rate limit is unread naming the limit",
              conflict_unread[0] is False and "rate limit" in str(conflict_unread[1]),
              repr(conflict_unread))
        conflict_failed = change_is_conflicted(
            "an-owner/a-repository", ".",
            run=lambda _args, _root, _timeout: (1, "gh: Server Error (HTTP 500)"))
        check("and one that failed for any other reason is unread too, never `(False, None)`",
              conflict_failed[0] is False and conflict_failed[1] is not None,
              repr(conflict_failed))
        throttled_reads: tuple[tuple[str, str, list[Value]], ...] = (
            ("the conflict read", "pr view", []),
            ("the runs listing", "run list", []),
            ("the jobs read", "run view", [_a_run()]),
        )
        for label, refused_read, runs_listed in throttled_reads:
            throttled_answer = message_of(already(
                "a-mirrored-command", runs=runs_listed, refused={refused_read: limit}))
            check(f"{label} refused for a rate limit: the answer says so, never *nothing has run*",
                  "rate limit" in throttled_answer and f"— {NOTHING_HAS_RUN}:"
                  not in throttled_answer and "no change" not in throttled_answer,
                  throttled_answer[:300])
        check("and the conflict read's refusal is named as that read's",
              "conflicts with its base" in message_of(already(
                  "a-mirrored-command", runs=[], refused={"pr view": limit})))
        check("and a conflicted change is named in that refusal, with `settle` as what reports it",
              "conflicted" in reason(already("a-mirrored-command", runs=[],
                                             mergeable="CONFLICTING",
                                             change=A_CHANGE_IT_REACHES)))

        # ⛔ The real reading of the change, over real repositories: every case above
        # hands the guard a stand-in, so without this one the branch, the base and
        # the paths it derives would pass the suite whether or not they were read.
        published = fresh("a-change-read")
        _origin, _seed, worktree = _a_published_base(published)
        _a_commit(Path(worktree), "a-committed-file.txt")
        Path(worktree, "base.txt").write_text("an edit\n", encoding="utf-8")
        Path(worktree, "an-untracked-file.txt").write_text("new\n", encoding="utf-8")
        change_read = _this_change(worktree)
        check("the change's branch and base are read off the tree and the claim carrier",
              (change_read[0], change_read[1], change_read[3]) == ("a-branch", "main", None),
              repr(change_read))
        check("and its paths are every path it differs from the base by, committed or not",
              change_read[2] == ["a-committed-file.txt", "an-untracked-file.txt", "base.txt"],
              repr(change_read))
        _in(worktree, "mv", "base.txt", "a-new-name.txt")
        renamed_read = _this_change(worktree)
        check("a renamed file is listed under the name it left and the one it took",
              renamed_read[2] == ["a-committed-file.txt", "a-new-name.txt",
                                  "an-untracked-file.txt", "base.txt"], repr(renamed_read))
        _in(worktree, "checkout", "--quiet", "--detach")
        check("a tree whose branch cannot be read is unestablished, never a change",
              _this_change(worktree)[3] is not None, repr(_this_change(worktree)))
        check("and a run that started no step still proceeds, the host having answered nothing",
              not denied(already("a-mirrored-command", change=A_CHANGE_IT_REACHES,
                                 runs=[_a_run(conclusion="startup_failure")])))

        # ⛔ The defect this arm exists against: a predicate matching the
        # raw string takes a build slot for a text search whose prose merely
        # carries the command.
        out.append("")
        out.append("A call whose prose merely carries that command is not that command:")
        for label, command in (
            ("a search for it", "a-searching-command 'a-mirrored-command' a-file"),
            ("a message naming it", "a-printing-command a-mirrored-command"),
            ("it as a flag's value", "a-command --with-argument a-mirrored-command"),
            ("a longer word beginning with it", "a-mirrored-command-that-is-another"),
        ):
            answered = already(command)
            check(f"{label}: no answer", answered == {}, repr(answered)[:160])
        for label, command in (
            ("after a separator", "a-command && a-mirrored-command"),
            ("after a leading assignment", "A_VARIABLE=a-value a-mirrored-command"),
            ("with flags of its own", "a-mirrored-command --with-a-flag"),
        ):
            check(f"{label}: still the command, and refused", denied(already(command)),
                  repr(already(command))[:160])

        # --- how often an answer that holds nothing is said ------------------
        #
        # ⛔ The measured defect: a tree carrying edits the host has not seen
        # answers every mirrored call the same way, and the sentence reached the
        # person on each one. Each session below is this block's own, so no
        # answer given elsewhere in the suite is what silences or speaks here.
        out.append("")
        out.append("An answer that holds the call to nothing is said once while it stands:")
        told = "a-session-told-once"
        unseen = _a_tree(dirty=True)
        moved_on = _a_tree(head="a-later-commit", dirty=True)
        pushed = _a_tree(head="a-later-commit")

        def notice(session: str | None = told, tree: TreeRead = unseen,
                   runs: list[Value] | None = None, project: Config | None = None,
                   command: str = "a-mirrored-command") -> Block:
            return already(command, project=project, runs=runs, tree=tree, session=session)

        opening = notice()
        check("the first call against an edited tree is told nothing has run",
              NOTHING_HAS_RUN in message_of(opening), repr(opening)[:160])
        check("and is told how often, citing where that is stated",
              HELD_NOTHING_CADENCE_CITATION in message_of(opening), message_of(opening)[-160:])
        check("the same call again, the tree and the commit unchanged, is told nothing",
              all(notice() == {} for _ in range(3)))
        check("and so is another mirrored form of it, the answer being the same one",
              notice(command="a-mirrored-command --with-a-flag") == {})
        check("a caller naming no session is told every time",
              all(NOTHING_HAS_RUN in message_of(notice(session=None)) for _ in range(2)))
        check("and another session is told its own first time",
              NOTHING_HAS_RUN in message_of(notice(session="a-session-told-later")))
        another_tree = _a_project(A_MIRRORED_RUN, root=str(fresh("another-tree")))
        check("a second tree of the same session is told its own first time",
              NOTHING_HAS_RUN in message_of(notice(project=another_tree)))
        check("which did not unsay the first tree's, still standing", notice() == {})

        out.append("")
        out.append("And it is said again where the answer changes:")
        check("the commit moving under the same edits is told again",
              NOTHING_HAS_RUN in message_of(notice(tree=moved_on)))
        clean = notice(tree=pushed, runs=[])
        check("the tree becoming clean, with no run for its commit, is a different answer and told",
              "no run of" in message_of(clean), repr(clean)[:200])
        check("and that one is not repeated either", notice(tree=pushed, runs=[]) == {})
        not_started = notice(tree=pushed, runs=[_a_run(conclusion="startup_failure")])
        check("the host's runs for the commit changing what is read is told",
              "startup_failure" in message_of(not_started), repr(not_started)[:200])
        unread_commit = notice(tree=_a_tree(unread="the commit could not be read"))
        check("a different reason is told",
              UNESTABLISHED in message_of(unread_commit), repr(unread_commit)[:200])
        check("and an answer that returns after another one is told again, not kept as said",
              NOTHING_HAS_RUN in message_of(notice(tree=moved_on)))

        out.append("")
        out.append("What is remembered is per mirrored command, and per arm that answered:")
        two_checks = _a_project([
            {"workflow": "A workflow", "mirrors": "a-mirrored-command",
             "triggers": "pull_request -> *"},
            {"workflow": "Another workflow", "mirrors": "another-mirrored-command",
             "triggers": "pull_request -> *"},
        ])
        in_turn = [
            message_of(notice(session="a-session-running-two", tree=pushed, runs=[],
                              project=two_checks, command=each))
            for each in ("a-mirrored-command", "another-mirrored-command") * 3
        ]
        check("two checks run in turn are each told their own answer the first time",
              "A workflow" in in_turn[0] and "Another workflow" in in_turn[1], repr(in_turn[:2]))
        check("and neither is told again for the other having been run between",
              in_turn[2:] == [""] * 4, repr(in_turn[2:])[:200])
        exempting = _a_project(A_MIRRORED_RUN, never_guard=["a-mirrored-command --with-a-flag"])
        mixed = [
            message_of(notice(session="a-session-running-an-exempt", project=exempting,
                              command=each))
            for each in ("a-mirrored-command --with-a-flag", "a-mirrored-command") * 2
        ]
        check("an exempt form and the guarded one are each told once, run in turn",
              "never_guard" in mixed[0] and NOTHING_HAS_RUN in mixed[1] and mixed[2:] == ["", ""],
              repr(mixed)[:240])
        check("and the commit moving is a change under an exempt form too, which reads no tree",
              "never_guard" in message_of(
                  notice(session="a-session-running-an-exempt", project=exempting,
                         tree=moved_on, command="a-mirrored-command --with-a-flag")))

        out.append("")
        out.append("A refusal is never one of the answers that goes quiet:")
        check("the same refused call is refused every time it is made, and says why",
              all(denied(a) and "A workflow" in reason(a)
                  for a in (already("a-mirrored-command", session="a-session-refused")
                            for _ in range(3))))
        check("and a refusal does not stand in for the notice that follows it",
              NOTHING_HAS_RUN in message_of(notice(session="a-session-refused")))
        check("nor is it silenced by the notice having been said",
              denied(already("a-mirrored-command", session=told)))

        # --- § 1's command roots, on this side of the facet -----------------
        #
        # ⛔ The defect the facet exists against, reproduced as a plant: two
        # package roots run a command of the same name, and only one of them has
        # a host run for this commit. Matched on the text alone, the call in the
        # root that has NOT run is refused on the strength of the other root's
        # run -- which is a verdict about code nobody checked.
        out.append("")
        out.append("One command name in two package roots is told apart by where the call ran:")
        rooted = _a_project(ONE_COMMAND_IN_TWO_ROOTS, command_roots=TWO_PACKAGE_ROOTS)
        at_run, at_pending = (
            str(Path(rooted.code_root, str(as_block(TWO_PACKAGE_ROOTS[name])["path"])))
            for name in ("a-root-that-has-run", "a-root-that-has-not")
        )
        answered = already("a-mirrored-command", project=rooted, cwd=at_run)
        check("the root whose workflow has a run for this commit is refused",
              denied(answered), repr(answered)[:200])
        check("and the refusal names that root, not the command alone",
              "a-root-that-has-run" in reason(answered), reason(answered)[:200])
        answered = already("a-mirrored-command", project=rooted, cwd=at_pending)
        check("while the same command in the other root is not refused",
              not denied(answered), repr(answered)[:200])
        check("and says nothing has run rather than nothing is mirrored",
              NOTHING_HAS_RUN in message_of(answered), message_of(answered)[:200])
        # ⚠️ And a call whose directory could not be read holds nothing, which is
        # this guard's open direction: a refusal taken on a guess about where a
        # call was made is the expensive mistake.
        answered = already("a-mirrored-command", project=rooted, cwd=None)
        check("a call whose directory is unknown is held to neither root",
              answered == {}, repr(answered)[:200])
        # ⛔ And a directory under the root counts, not only the root itself: a
        # command is run from a subdirectory of its package root as readily as
        # from its top.
        answered = already("a-mirrored-command", project=rooted,
                           cwd=str(Path(at_run, "a-subdirectory")))
        check("a call from below the root is still in that root",
              denied(answered), repr(answered)[:200])

        out.append("")
        out.append("A root reached through a form is matched on the command as it runs:")
        formed = _a_project(A_FORM_MIRRORED_RUN,
                            command_roots=A_ROOT_REACHED_THROUGH_A_FORM)
        answered = already("a-wrapper a-mirrored-command", project=formed)
        check("the resolved form in command position is refused", denied(answered),
              repr(answered)[:200])
        check("and the refusal names the command that would run, not the one written",
              "a-wrapper a-mirrored-command" in reason(answered),
              reason(answered)[:200])
        # ⛔ The complement, and the one that would be a false refusal: the
        # written form is not what this project runs anywhere, so a call of it is
        # not the mirrored command.
        answered = already("a-mirrored-command", project=formed)
        check("while the written form alone is not the command the host ran",
              answered == {}, repr(answered)[:200])
        # ⚠️ The green side of the whole facet, stated rather than assumed: every
        # arm above this section runs against a project declaring no command
        # root, and answers as it did before the key existed.
        check("a project declaring no command roots is refused as it always was",
              denied(already("a-mirrored-command")),
              repr(already("a-mirrored-command"))[:200])

        # ⛔ The exit-status measurement. The client exits non-zero while runs are
        # pending *and* when one has failed, so both readings are planted: a
        # pending run is not green, and a failed one is not absent.
        out.append("")
        out.append("A pending run does not read as green, and a failed one does not read as absent:")
        for label, run_state in (
            ("a run still in progress", _a_run(status="in_progress", conclusion=None)),
            ("a run that concluded red", _a_run(conclusion="failure")),
            ("a run still queued", _a_run(status="queued", conclusion=None)),
        ):
            answered = already("a-mirrored-command", runs=[run_state])
            check(f"{label}: refused, the run existing for this commit", denied(answered),
                  repr(answered)[:160])
        check("and the host answering nothing at all proceeds rather than refusing",
              not denied(already("a-mirrored-command", host_code=1)))
        check("naming it as unestablished rather than as no run",
              UNESTABLISHED in message_of(already("a-mirrored-command", host_code=1)),
              message_of(already("a-mirrored-command", host_code=1))[:160])

        out.append("")
        out.append("Each state where the host's run does not answer about this code proceeds:")
        proceeding: tuple[tuple[str, _AlreadyArgs, str], ...] = (
            ("the tree carries uncommitted work",
             {"tree": _a_tree(dirty=True)}, NOTHING_HAS_RUN),
            # ⚠️ The head having moved is this same answer and reaches it by the
            # same route: the runs are asked for by commit, so a commit the host
            # has no run of comes back empty however many runs the branch has.
            ("the commit in the tree is one the host has no run of",
             {"tree": _a_tree(head="a-commit-the-host-has-not-seen"), "runs": []},
             NOTHING_HAS_RUN),
            # ⛔ The path-filtered case, which is why *some live check* says
            # nothing about the command in hand: the host ran something for this
            # commit, and it was not the run that mirrors this command.
            ("a run exists for this commit and the mirroring workflow is not it",
             {"runs": [_a_run(workflow="Another workflow")]}, NOTHING_HAS_RUN),
            # ⛔ § 2's environment failure, which is a fact about where the run
            # was made rather than about the change — and therefore a run that
            # answered nothing, not a fact this arm could not establish.
            ("the host never started the run",
             {"runs": [_a_run(conclusion="startup_failure")]}, NOTHING_HAS_RUN),
            ("the run is awaiting an action",
             {"runs": [_a_run(conclusion="action_required")]}, NOTHING_HAS_RUN),
            ("the commit in the tree could not be read",
             {"tree": _a_tree(unread="a reason")}, UNESTABLISHED),
        )
        for label, kwargs, expected in proceeding:
            answered = already("a-mirrored-command", **kwargs)
            check(f"{label}: the call proceeds", not denied(answered), repr(answered)[:160])
            check(f"{label}: and the answer is `{expected}`", expected in message_of(answered),
                  message_of(answered)[:200])

        # ⛔ § 2's third precondition, reproduced in review as a defect: with the
        # jobs read only where the facet names one, every one of these refused
        # the local check on the strength of a run that had executed nothing —
        # and a run cancelled in the queue is routine on an account whose runners
        # take one job at a time, so this was firing rather than theoretical.
        out.append("")
        out.append("A run that concluded without executing a step is no answer about the command:")
        no_step: list[Value] = [{"name": "a-job", "status": "completed", "steps": []}]
        for label, conclusion, run_status, jobs in (
            ("cancelled in the queue", "cancelled", "completed", no_step),
            ("skipped entirely", "skipped", "completed", no_step),
            ("concluded neutral having run nothing", "neutral", "completed", no_step),
            ("with no job listed at all", "cancelled", "completed", []),
        ):
            answered = already("a-mirrored-command",
                               runs=[_a_run(status=run_status, conclusion=conclusion)], jobs=jobs)
            check(f"a run {label}: the call proceeds", not denied(answered),
                  repr(answered)[:160])
            check(f"a run {label}: and the answer is `{NOTHING_HAS_RUN}`",
                  NOTHING_HAS_RUN in message_of(answered), message_of(answered)[:200])
        # ⛔ And the other side of the same condition, which is what keeps the
        # check from being met by standing every refusal down: a run the host is
        # still working on has executed no step either, and is the duplicate this
        # guard exists for rather than an absence.
        for label, run_status in (("queued", "queued"), ("in progress", "in_progress")):
            check(f"a run still {label} is refused, the time being spent now",
                  denied(already("a-mirrored-command",
                                 runs=[_a_run(status=run_status, conclusion=None)],
                                 jobs=no_step)))
        check("and a run that executed steps and was then cancelled is refused",
              denied(already("a-mirrored-command",
                             runs=[_a_run(conclusion="cancelled")], jobs=A_JOB_THAT_RAN)))

        # ⛔ § 2's ranking across a command two entries mirror, reproduced in
        # review as the mirror image of what the facet states: with one record
        # read, a command mirrored twice reported *nothing has run* and named a
        # workflow that was not the one the host had run.
        out.append("")
        out.append("A command two entries mirror is answered on whichever of them the host ran:")
        twice = _a_project([
            {"workflow": "A workflow", "mirrors": "a-mirrored-command",
             "triggers": "pull_request -> *"},
            {"workflow": "Another workflow", "mirrors": "a-mirrored-command",
             "triggers": "pull_request -> *"},
        ])
        check("the facet states two records for the one command",
              len(twice.mirrors()) == 2, f"{len(twice.mirrors())} record(s)")
        for label, workflow in (
            ("the entry written first", "A workflow"),
            ("the entry written second", "Another workflow"),
        ):
            answered = already("a-mirrored-command", project=twice,
                               runs=[_a_run(workflow=workflow)])
            check(f"a run of {label} refuses the call", denied(answered),
                  repr(answered)[:160])
            check(f"and the refusal names {label} rather than a sibling",
                  workflow in reason(answered), reason(answered)[:160])
        check("and neither having run leaves the call proceeding",
              not denied(already("a-mirrored-command", project=twice,
                                 runs=[_a_run(workflow="A third workflow")])))

        # ⛔ The fourth value, and the reason it is not folded into the first: an
        # empty run list on a conflicted change has the opposite remedy, and a
        # reader told *nothing has run* is sent to run a suite that cannot land.
        out.append("")
        out.append("A conflicted change is told apart from one nothing has run for:")
        conflicted = already("a-mirrored-command", runs=[], mergeable="CONFLICTING")
        check("the call proceeds", not denied(conflicted))
        check("and the answer is the conflict rather than the absence",
              NOTHING_CAN_RUN in message_of(conflicted) and NOTHING_HAS_RUN not in message_of(conflicted),
              message_of(conflicted)[:200])
        check("and it names the remedy as resolving it rather than running anything",
              "conflicted" in message_of(conflicted), message_of(conflicted)[:200])
        check("while the same empty list with no conflict is the other answer",
              NOTHING_HAS_RUN in message_of(already("a-mirrored-command", runs=[], mergeable="MERGEABLE")))
        dirty = already("a-mirrored-command", runs=[], mergeable="UNKNOWN", merge_status="DIRTY")
        check("a conflict the state word names is the conflict too",
              NOTHING_CAN_RUN in message_of(dirty), message_of(dirty)[:200])
        pending = already("a-mirrored-command", runs=[], mergeable="UNKNOWN", merge_status="UNKNOWN")
        check("and a merge state the host has not computed is unestablished, not nothing-has-run",
              "has not computed" in message_of(pending) and NOTHING_CAN_RUN not in message_of(pending),
              message_of(pending)[:200])

        # ⛔ The keying rule, held on the one shape that can disagree with it: a
        # workflow whose job mirrors the command, where a job-keyed reading
        # refused a build on the strength of a check that validated a title.
        out.append("")
        out.append("Where the facet names a job, the job is what the run is read on:")
        jobbed = _a_project(A_MIRRORED_JOB)
        check("a run whose job executed steps is refused",
              denied(already("a-mirrored-command", project=jobbed,
                             jobs=[{"name": "a-job", "steps": [{"name": "a-step"}]}])))
        check("a run that executed no job of that name proceeds",
              not denied(already("a-mirrored-command", project=jobbed,
                                 jobs=[{"name": "another-job", "steps": [{"name": "a-step"}]}])))
        check("and a job that executed no step proceeds, which is not its conclusion",
              not denied(already("a-mirrored-command", project=jobbed,
                                 jobs=[{"name": "a-job", "steps": []}])))
        # ⛔ The in-flight arm read one level down, and the only plant that
        # reaches it: a workflow still going is answered for at the workflow
        # level before any job is read, so without a job of its own in flight
        # that arm could be deleted with the suite staying green — measured by
        # deleting it and watching nothing redden.
        check("a job the host is still running is refused, no step having executed yet",
              denied(already("a-mirrored-command", project=jobbed,
                             runs=[_a_run(status="in_progress", conclusion=None)],
                             jobs=[{"name": "a-job", "status": "in_progress",
                                    "steps": []}])))

        launching = _a_project(A_MIRRORED_RUN)
        launching.data["command_position"] = {"launchers": [
            {"command": "a-shell", "string_flags": ["-c"], "operands": "command"}]}
        check("a mirrored command inside a listed launcher is refused",
              denied(already("a-shell -c 'a-mirrored-command'", project=launching)))
        check("and one it only prints is not", not denied(already(
            "a-shell -c 'a-printing-command a-mirrored-command'", project=launching)))
        check("and an unlisted launcher's text is not read",
              not denied(already("a-shell -c 'a-mirrored-command'")))

        # ⛔ § 18's compound mirror, reproduced at `af2edba` as matching nothing --
        # its own call included, the call being cut at its separators and the
        # mirror not.
        out.append("")
        out.append("A compound mirror is matched as the commands it runs, in order:")
        compound = _a_project([{"workflow": "A workflow",
                                "mirrors": "a-first-command && a-second-command",
                                "triggers": "pull_request -> *"}])
        check("the same compound call is refused",
              denied(already("a-first-command && a-second-command", project=compound)))
        check("and the same commands behind another separator are the same compound",
              denied(already("a-first-command; a-second-command", project=compound)))
        check("and a flag on the last of them is still its flagged form",
              denied(already("a-first-command && a-second-command --a-flag", project=compound)))
        check("while a flag on one before the last is a different chain",
              not denied(already("a-first-command --a-flag && a-second-command",
                                 project=compound)))
        check("one of its commands alone is not the compound",
              not denied(already("a-second-command", project=compound)))
        check("nor are its commands with another between them",
              not denied(already("a-first-command && a-third-command && a-second-command",
                                 project=compound)))
        check("and a call that only carries its text is not matched",
              not denied(already("a-printing-command 'a-first-command && a-second-command'",
                                 project=compound)))

        # ⛔ § 2's `parts`: a call running one task of a mirrored multi-task
        # command matched nothing at `af2edba`, the test being a prefix.
        out.append("")
        out.append("A part a mirrored command states is answered for by the same run:")
        parted = _a_project([{"workflow": "A workflow", "mirrors": "a-task-runner every-task",
                              "parts": ["a-task-runner one-task", "a-task-runner another-task"],
                              "triggers": "pull_request -> *"}])
        check("a stated part is refused",
              denied(already("a-task-runner one-task", project=parted)))
        check("and the refusal names the workflow whose run answers for it",
              "A workflow" in reason(already("a-task-runner one-task", project=parted)))
        check("and names the part that would run, as a part of the command",
              "`a-task-runner one-task`, a part of `a-task-runner every-task`" in reason(
                  already("a-task-runner one-task", project=parted)),
              reason(already("a-task-runner one-task", project=parted))[:300])
        check("a part the list does not state is not guarded",
              not denied(already("a-task-runner a-third-task", project=parted)))
        check("and a call that only carries a part's text is not matched",
              not denied(already("a-printing-command 'a-task-runner one-task'", project=parted)))
        check("while the command itself is still refused",
              denied(already("a-task-runner every-task", project=parted)))
        unparted = _a_project([{"workflow": "A workflow", "mirrors": "a-task-runner every-task",
                                "triggers": "pull_request -> *"}])
        check("and a project stating no parts guards no part, as before",
              not denied(already("a-task-runner one-task", project=unparted)))
        jobbed_parts = _a_project([{
            "workflow": "A workflow", "triggers": "pull_request -> *",
            "jobs": [{"job": "a-job", "mirrors": "a-task-runner every-task",
                      "parts": ["a-task-runner one-task"]}],
        }])
        check("a job's own part is refused on that job's run",
              denied(already("a-task-runner one-task", project=jobbed_parts,
                             jobs=[{"name": "a-job", "steps": [{"name": "a-step"}]}])))
        formed_parts = _a_project([{**as_block(A_FORM_MIRRORED_RUN[0]),
                                    "mirrors": "a-task-runner every-task",
                                    "parts": ["a-task-runner one-task"]}],
                                  command_roots=A_ROOT_REACHED_THROUGH_A_FORM)
        check("a part in a root reached through a form is matched as that root runs it",
              denied(already("a-wrapper a-task-runner one-task", project=formed_parts)))
        check("and not in the form the project wrote it, which is not what runs",
              not denied(already("a-task-runner one-task", project=formed_parts)))
        check("and proceeds where that job executed nothing",
              not denied(already("a-task-runner one-task", project=jobbed_parts,
                                 jobs=[{"name": "another-job",
                                        "steps": [{"name": "a-step"}]}])))

        out.append("")
        out.append("The commands § 31 names for the session's own machine, and nothing beside them:")
        suite_and_lint: list[Value] = [
            {"workflow": "A suite", "mirrors": "a-suite-runner --all",
             "parts": ["a-suite-runner one-part"], "triggers": "pull_request -> *"},
            {"workflow": "Another suite", "mirrors": "another-suite-runner",
             "triggers": "pull_request -> *"},
            {"workflow": "A lint", "mirrors": "a-lint-command", "triggers": "pull_request -> *"},
            {"workflow": "A bare runner", "mirrors": "a-suite-runner",
             "triggers": "pull_request -> *"},
        ]

        def tiered(affected: str | None, whole: bool | None = None,
                   affected_root: str | None = None, roots: Value = None) -> Config:
            unit: Block = {"tier": "unit", "needs": [], "started": "automatic",
                           "selects": "a criterion the cases are chosen by",
                           "workflow": "A suite"}
            if affected is not None:
                stated_command: Block = {"command": affected}
                if affected_root is not None:
                    stated_command["command_root"] = affected_root
                unit["affected"] = stated_command
            tiers: Block = {"carrier": "list", "tiers": [unit, {
                "tier": "integration", "needs": ["dependency"], "stood_up_by": "run",
                "started": "automatic", "selects": "a criterion the cases are chosen by",
                "workflow": "Another suite"}]}
            if whole is not None:
                tiers["full_suite_locally"] = whole
            return _a_project(suite_and_lint, test_tiers=tiers, command_roots=roots)

        reaching = "a-suite-runner --affected"
        with_affected, set_whole = tiered(reaching), tiered(reaching, True)
        none_stated = tiered(None)
        reading_a_file = 'a-suite-runner $(cat "$MJOLNIR_CHANGED_FILES")'
        told_by_a_file = tiered(reading_a_file)

        def before_a_push(call: str, project: Config, cwd: str | None = None) -> Block:
            return already(call, project=project, tree=_a_tree(dirty=True), cwd=cwd,
                           change=A_CHANGE_IT_REACHES)

        for label, call, project in (
            ("the affected-tests command", reaching, with_affected),
            ("it with its output redirected", f"{reaching} > a-file 2>&1", with_affected),
            ("it told a variable", f"MJOLNIR_BASE=a-base {reaching}", with_affected),
            ("the whole suite, no affected command stated", "a-suite-runner --all", none_stated),
            ("a stated part of that suite", "a-suite-runner one-part", none_stated),
            ("the whole suite, the setting on", "a-suite-runner --all", set_whole),
            ("the affected command, the setting on", reaching, set_whole),
            ("an affected command stated with a substitution", reading_a_file, told_by_a_file),
            ("it with its output redirected, the substitution kept", f"{reading_a_file} > a-file",
             told_by_a_file),
        ):
            for state, let_through in (("before a push", before_a_push(call, project)),
                                  ("over a run the host made", already(
                                      call, project=project,
                                      runs=[_a_run(workflow="A suite"),
                                            _a_run(workflow="A bare runner")]))):
                check(f"{label}, {state}: proceeds, naming the carrier that records it",
                      not denied(let_through) and LOCAL_TESTS_CARRIER in message_of(let_through),
                      repr(let_through)[:250])
        for label, call, project in (
            ("the whole suite, the setting off", "a-suite-runner --all", with_affected),
            ("a part of it, the setting off", "a-suite-runner one-part", with_affected),
            ("the affected command with an argument added", f"{reaching} --all", with_affected),
            ("the affected command with an argument a substitution prints",
             f"{reaching} $(echo --all)", with_affected),
            ("a command stated with a substitution, printing something else",
             "a-suite-runner $(echo --all)", told_by_a_file),
            ("the affected command with a lint in a substitution",
             f"{reaching} && echo $(a-lint-command)", with_affected),
            ("a command stated with a substitution, joined to a lint",
             f"{reading_a_file} && a-lint-command", told_by_a_file),
            ("the affected command joined to a lint", f"{reaching} && a-lint-command",
             with_affected),
            ("a lint joined to the affected command", f"a-lint-command; {reaching}",
             with_affected),
            ("the affected command joined to the whole suite",
             f"{reaching} && a-suite-runner --all", with_affected),
            ("the integration suite, stating no affected command", "another-suite-runner",
             set_whole),
            ("a lint, an affected command stated", "a-lint-command", with_affected),
            ("a lint, none stated", "a-lint-command", none_stated),
            ("a lint, the setting on", "a-lint-command", set_whole),
        ):
            check(f"{label}: refused", denied(before_a_push(call, project)),
                  repr(before_a_push(call, project))[:250])
        refused_whole = reason(before_a_push("a-suite-runner --all", with_affected))
        check("and a refused suite names the command a session does run, and the setting",
              f"`{reaching}`" in refused_whole and "full_suite_locally" in refused_whole,
              refused_whole[:600])
        check("while a refused lint names neither",
              "full_suite_locally" not in reason(before_a_push("a-lint-command", with_affected)))
        rooted = tiered(reaching, affected_root="a-root-that-has-run", roots=TWO_PACKAGE_ROOTS)
        check("an affected command is let through in the package root it names",
              not denied(before_a_push(reaching, rooted, cwd=str(Path("a-package-root").resolve()))))
        check("and refused in another one",
              denied(before_a_push(reaching, rooted,
                                   cwd=str(Path("another-package-root").resolve()))))

        carrier_call = f"python3 a-root/{LOCAL_TESTS_CARRIER} --skills-root . run"
        check("the carrier's run launches what § 31 names",
              _launched_locally(with_affected, carrier_call, ".") == [reaching],
              repr(_launched_locally(with_affected, carrier_call, ".")))
        for label, call in (
            ("its plan", f"python3 a-root/{LOCAL_TESTS_CARRIER} plan"),
            ("its record read", f"python3 a-root/{LOCAL_TESTS_CARRIER} read"),
            ("another script's run", "python3 a-root/another.py run"),
            ("a call only naming it", f"a-printing-command {LOCAL_TESTS_CARRIER} run"),
        ):
            check(f"{label} launches nothing", _launched_locally(with_affected, call, ".") == [])
        two_roots = _two_code_roots_with_suites(fresh("local-tests-roots"))
        for label, call, stands, started_there in (
            ("the root the carrier is told, wherever the session stands",
             f"{carrier_call} --root {two_roots.views['second'].code_root}",
             two_roots.views["first"].code_root, ["a-runner second"]),
            ("the root the session stands in, where it is told none", carrier_call,
             two_roots.views["first"].code_root, ["a-runner first"]),
            ("every root, where the one it is told has no answer", f"{carrier_call} --root $TREE",
             "/", ["a-runner first", "a-runner second"]),
        ):
            launches = _launched_locally(two_roots, call, stands)
            check(f"{label}: its suites are what is launched", launches == started_there, repr(launches))
        scenarios_call = f"python3 a-root/{SCENARIOS_CARRIER} --skills-root . run --item 7"

        def driven(starts_copy: bool) -> Config:
            import config as reader  # noqa: PLC0415

            copied: object = json.loads(json.dumps(with_affected.data))
            data = planted_configs._with_try_it(target_over={"command": "a-copy-starter"})(
                as_block(as_value(copied)))
            as_list(as_block(data["test_tiers"])["tiers"]).append({
                "tier": "end_to_end", "needs": ["deploy"], "started": "automatic",
                "selects": "a criterion the cases are chosen by", STARTS_COPY: starts_copy,
                "named": {"cases": "e2e/*.py", "command": "a-scenario-runner"}})
            return reader.load_text(json.dumps(data), ".", check_paths=False)

        check("the scenarios' run launches the suite's command and what starts the copy",
              _launched_locally(driven(False), scenarios_call, ".")
              == ["a-scenario-runner", "a-copy-starter"],
              repr(_launched_locally(driven(False), scenarios_call, ".")))
        check("and the suite's command alone where it starts its own copy",
              _launched_locally(driven(True), scenarios_call, ".") == ["a-scenario-runner"])
        check("its plan and its record read launch nothing",
              not _launched_locally(driven(False), scenarios_call.replace(" run ", " plan "), ".")
              and not _launched_locally(driven(False), scenarios_call.replace(" run ", " read "),
                                        "."))
        check("and a project with no end-to-end suite launches nothing by it",
              _launched_locally(with_affected, scenarios_call, ".") == [])
        releasing = f"python3 a-root/{RELEASE_RUNS_CARRIER} --skills-root . run --version 1.0.0"

        def cut_from(starts_copy: bool) -> Config:
            import config as reader  # noqa: PLC0415

            copied: object = json.loads(json.dumps(driven(starts_copy).data))
            data = as_block(as_value(copied))
            tiers = as_block(data["test_tiers"])
            tiers["at_release"] = {"full_suite": [
                {"tier": tier} for tier in sorted(
                    {as_text(one["tier"]) for one in as_blocks(tiers["tiers"])})]}
            return reader.load_text(json.dumps(data), ".", check_paths=False)

        begun = _launched_locally(cut_from(False), releasing, ".")
        check("a release's run launches its suites' commands and what starts the copy",
              "a-scenario-runner" in begun and "a-copy-starter" in begun, repr(begun))
        check("and no copy where the suite starts its own",
              "a-copy-starter" not in _launched_locally(cut_from(True), releasing, "."))
        check("its record read launches nothing",
              not _launched_locally(cut_from(False), releasing.replace(" run ", " read "), "."))
        claimed_store = fresh("local-tests-places")
        held_by_suite = _a_config([_a_resource(cap=1, claimed_by="a-suite-runner")])
        taken_place = capacity_guard(held_by_suite, carrier_call, "a-session", ".", False,
                                     now=1000.0, store=claimed_store, carried=[reaching])
        check("a resource the affected command claims is taken by the carrier's call",
              taken_place == {} and len(live_leases(claimed_store, 1000.0)) == 1, repr(taken_place)[:200])
        check("and refused at its cap to another session's",
              denied(capacity_guard(held_by_suite, carrier_call, "another-session", ".", False,
                                    now=1000.0, store=claimed_store, carried=[reaching])))
        release(claimed_store, "a-session", "call", carrier_call, 1001.0)
        check("and given back when that call ends",
              not live_leases(claimed_store, 1001.0), repr(live_leases(claimed_store, 1001.0)))

        # ⛔ § 18's `unguarded_when_set`: a run against a project's own database
        # is not the host's verdict, and the variable the call sets is what says
        # so -- named, its value never stated.
        out.append("")
        out.append("A call setting a variable the project names is not held to the host's runs:")
        setting = _a_project(A_MIRRORED_RUN, unguarded_when_set=["A_DATABASE"])
        for label, call in (
            ("assigned before the command", "A_DATABASE=a-value a-mirrored-command"),
            ("exported earlier in the same call",
             "export A_DATABASE=a-value && a-mirrored-command"),
        ):
            check(f"a call setting it {label} proceeds",
                  not denied(already(call, project=setting)))
        set_once = already("A_DATABASE=a-secret-value a-mirrored-command", project=setting)
        check("and the answer names the variable and never its value",
              "A_DATABASE" in message_of(set_once) and "a-secret-value" not in message_of(set_once),
              message_of(set_once)[:200])
        for label, call in (
            ("before another command", "A_DATABASE=a-value another-command && a-mirrored-command"),
            ("standing alone, handed to no command", "A_DATABASE=a-value; a-mirrored-command"),
            ("exported after the command", "a-mirrored-command && export A_DATABASE=a-value"),
        ):
            check(f"an assignment {label} does not reach it, and is refused",
                  denied(already(call, project=setting)))
        check("an argument spelled like an assignment sets nothing, and is refused",
              denied(already("a-mirrored-command A_DATABASE=a-value", project=setting)))
        check("a variable the project does not name is refused",
              denied(already("ANOTHER_VARIABLE=a-value a-mirrored-command", project=setting)))
        check("and a project naming none refuses the same call, as before",
              denied(already("A_DATABASE=a-value a-mirrored-command")))

        # --- the two ways a refusal stands down -----------------------------
        out.append("")
        out.append("The two ways a refusal stands down, and the way that is not one:")
        exempted = _a_project(A_MIRRORED_RUN, never_guard=["a-mirrored-command --with-a-flag"])
        check("a `never_guard` command is not refused",
              not denied(already("a-mirrored-command --with-a-flag", project=exempted)))
        check("and the answer names the list it was exempted by",
              "never_guard" in message_of(already("a-mirrored-command --with-a-flag",
                                            project=exempted)))
        check("while the shorter form it is a variant of is still refused",
              denied(already("a-mirrored-command", project=exempted)))
        escaped = _a_project(A_MIRRORED_RUN, escape="A_VARIABLE")
        # ⛔ Every reason § 18 admits, each held here, and every reason it does not:
        # the escape honoured whatever it said was set to "the tree changed since
        # the host's run" on every call (issue 654), which is the state it refuses in.
        either_run: tuple[tuple[str, _AlreadyArgs], ...] = (
            ("over a run the host made", {}),
            ("over a run the host is still to make",
             {"tree": _a_tree(dirty=True), "change": A_CHANGE_IT_REACHES}),
        )
        for kind in ESCAPE_KINDS:
            given = f"{kind}: a reason given for it"
            for label, kwargs in either_run:
                stood = already("a-mirrored-command", project=escaped,
                                environment={"A_VARIABLE": given}, **kwargs)
                check(f"the escape set to `{kind}: …` stands the refusal down {label}",
                      not denied(stood), repr(stood)[:200])
                check(f"and the answer carries the reason given, {label}",
                      "a reason given for it" in message_of(stood), message_of(stood)[:200])
        for label, value in (
            ("set to nothing", "   "),
            ("set to a kind with no reason after it", "probe:   "),
            ("set to the tree having changed", "the tree changed since the host's run"),
            ("set to the commit being unpushed", "unpushed: the commit is not on the host"),
            ("set to a kind § 18 does not name", "changed: the tree changed"),
            ("set to the person having asked, which a person runs themselves",
             "asked: the person asked for it"),
        ):
            for state, kwargs in either_run:
                refused = already("a-mirrored-command", project=escaped,
                                  environment={"A_VARIABLE": value}, **kwargs)
                check(f"the escape {label} is not an escape, {state}", denied(refused),
                      repr(refused)[:200])
                check(f"and the refusal names the reasons that are, {state}",
                      all(f"{kind}: " in reason(refused) for kind in ESCAPE_KINDS),
                      reason(refused)[-300:])
        unadmitted = reason(already("a-mirrored-command", project=escaped,
                                    environment={"A_VARIABLE": "the tree changed"}))
        check("and names the value it was set to as one that stood nothing down",
              "the tree changed" in unadmitted and "stood nothing down" in unadmitted,
              unadmitted[-300:])
        # ⛔ The escape written in the call itself, which is the form the refusal
        # names: a hook runs in the harness's environment, so an assignment the
        # call writes never reaches it as a variable (#784). Asserted with the
        # environment empty, so only the call's own text can stand it down.
        for label, call in (
            ("set before the mirrored command in its own segment",
             "A_VARIABLE='probe: a reason given for it' a-mirrored-command"),
            ("exported earlier in the same call",
             "export A_VARIABLE='probe: a reason given for it'; a-mirrored-command"),
        ):
            stood = already(call, project=escaped, environment={})
            check(f"the escape {label} stands the refusal down", not denied(stood),
                  repr(stood)[:200])
        # ⛔ What the call sets answers before the environment, and the value
        # is the one the shell hands the command: the last export, replaced by
        # the command's own assignment.
        for label, call, environment in (
            ("set inline to nothing beside an admitted value in the environment",
             "A_VARIABLE= a-mirrored-command", {"A_VARIABLE": "probe: a reason"}),
            ("set inline to an unadmitted reason beside an admitted one in the environment",
             "A_VARIABLE='the tree changed' a-mirrored-command",
             {"A_VARIABLE": "probe: a reason"}),
            ("exported, then set to nothing on the command",
             "export A_VARIABLE='probe: a reason'; A_VARIABLE= a-mirrored-command", {}),
            ("exported twice, the last time to nothing",
             "export A_VARIABLE='probe: a reason'; export A_VARIABLE=; a-mirrored-command", {}),
        ):
            check(f"the escape {label} stands nothing down",
                  denied(already(call, project=escaped, environment=environment)))
        stood = already("A_VARIABLE='probe: a reason given for it' a-mirrored-command",
                        project=escaped, environment={"A_VARIABLE": "the tree changed"})
        check("the escape set inline stands down over an unadmitted value in the environment",
              not denied(stood), repr(stood)[:200])
        for label, call in (
            ("written after the command, as an argument",
             "a-mirrored-command A_VARIABLE='probe: a reason given for it'"),
            ("set inline to a reason § 18 does not admit",
             "A_VARIABLE='the tree changed' a-mirrored-command"),
        ):
            check(f"the escape {label} stands nothing down",
                  denied(already(call, project=escaped, environment={})))

        out.append("")
        out.append("A project's own probe answers the operational condition, and only that one:")
        probed = _a_project(A_MIRRORED_RUN, operational_when="a-command-that-probes")
        check("a probe printing the stated word leaves the refusal standing",
              denied(already("a-mirrored-command", project=probed,
                             probe=_a_probe(prints=f"{OPERATIONAL}\n"))))
        for label, probe in (
            ("a probe printing anything else", _a_probe(prints="a-state-of-some-kind\n")),
            ("a probe that exits non-zero", _a_probe(code=1)),
            ("a probe that prints nothing", _a_probe(prints="")),
        ):
            answered = already("a-mirrored-command", project=probed, probe=probe)
            check(f"{label}: the call proceeds", not denied(answered), repr(answered)[:160])
            check(f"{label}: and the answer names the probe rather than the host",
                  "operational_when" in message_of(answered), message_of(answered)[:200])

        # ⛔ The project with nothing mirrored, which is a configuration rather
        # than a misconfiguration: there is no command to match, so no call here
        # is ever answered.
        out.append("")
        out.append("A project whose host runs no check is guarded by nothing:")
        empty = _a_project([])
        for command in ("a-mirrored-command", "a-command-of-any-kind --with-a-flag"):
            check(f"no answer for: {command}", already(command, project=empty) == {},
                  repr(already(command, project=empty))[:140])

        # ⛔ The ordering, asserted on this arm as it is on the merge guard: a
        # place taken by a call this arm then refuses is a place nothing releases.
        out.append("")
        out.append("A call this arm refuses leaves no place behind either:")
        where = fresh("already-run-ordering")
        claiming = _a_project(A_MIRRORED_RUN)
        as_block(claiming.data["branch_model"])["exclusive_resources"] = [
            _a_resource(cap=1, claimed_by="a-mirrored-command")
        ]
        answered = guard_answer(
            _call("a-mirrored-command"), config=claiming, now=1000.0, store=where,
            host=_a_host(comments=[]), runs=_a_host_making(runs=[_a_run()]),
            code=_a_tree(),
        )
        check("the call is refused", denied(answered), repr(answered)[:160])
        check("and nothing was held on its way to being refused",
              not live_leases(where, 1000.0),
              f"{len(live_leases(where, 1000.0))} lease(s) left behind")

        # ⛔ § 18's cadence on the route a session's call actually takes: the
        # guard is told the session by the event, so an arm handing none over
        # would answer every call and pass every check on the arm alone.
        out.append("")
        out.append("And the event's own session is what the cadence is kept for:")

        def at_the_event(session: str) -> Block:
            return guard_answer(
                _call("a-mirrored-command", session=session), config=_a_project(A_MIRRORED_RUN),
                now=1000.0, store=fresh("already-run-cadence"), host=_a_host(comments=[]),
                runs=_a_host_making(runs=[_a_run()]), code=_a_tree(dirty=True),
                change=A_CHANGE_NOTHING_WATCHES,
            )

        check("a session's first proceeding call is told nothing has run",
              NOTHING_HAS_RUN in message_of(at_the_event("a-session-at-the-event")),
              repr(at_the_event("another-session-at-the-event"))[:160])
        check("and its next one is told nothing, the answer standing",
              at_the_event("a-session-at-the-event") == {},
              repr(at_the_event("a-session-at-the-event"))[:160])

        # ⛔ An answer the next arm drops is not an answer the session was given:
        # remembered there, it would never be said to that session at all.
        contended = _a_project(A_MIRRORED_RUN)
        as_block(contended.data["branch_model"])["exclusive_resources"] = [
            _a_resource(cap=1, claimed_by="a-mirrored-command")
        ]
        places = fresh("already-run-cadence-contended")

        def contending(session: str, at: float) -> Block:
            return guard_answer(
                _call("a-mirrored-command", session=session), config=contended, now=at,
                store=places, host=_a_host(comments=[]), runs=_a_host_making(runs=[]),
                code=_a_tree(dirty=True), change=A_CHANGE_NOTHING_WATCHES,
            )

        contending("a-session-holding-the-place", 1000.0)
        check("a call refused for want of a place is refused, the notice dropped with it",
              denied(contending("a-session-refused-a-place", 1001.0)))
        check("and the notice it never got is still owed to that session's next call",
              NOTHING_HAS_RUN in message_of(contending("a-session-refused-a-place", 9000.0)))

        # --- what a project that states no configuration gets ---------------
        #
        # ⛔ Every answer the arm has, in a project that has adopted nothing:
        # none of them. ⚠️ Reached through the reader rather than by handing the
        # arm a `None`, here and in the pair below: the arm resolves its own
        # configuration where none is passed, so a plant that passed one would be
        # asserting about a branch no session takes.
        out.append("")
        out.append("A project that states no configuration is answered with nothing at all:")
        for label, root in (
            ("a root that is not there", "/nonexistent-root-for-the-self-test"),
            ("a root with no configuration in it", _a_root(Path(directory) / "adopted-nothing",
                                                           None)),
        ):
            where = fresh("unconfigured")
            answered = guard_answer(_call("a-claiming-command", cwd=root), now=1000.0,
                                    store=where)
            check(f"{label}: a claiming call is answered with nothing", answered == {},
                  repr(answered)[:140])
            # ⛔ The irreversible act too, which is the one this arm exists to
            # refuse: a host answering no record would deny if it were reached.
            merge_answer = guard_answer(_call("gh pr merge 7", cwd=root), now=1000.0,
                                        store=where, host=_a_host(comments=[]))
            check(f"{label}: and a merge is not refused either", merge_answer == {},
                  repr(merge_answer)[:140])
            check(f"{label}: and no place was held", not live_leases(where, 1000.0))
            check(f"{label}: and no exit event gives anything back",
                  release_answer(_exit("Stop", outside, command="a-claiming-command"), now=1000.0,
                                 store=where) == {})

        # --- the two directions a guard fails in ---------------------------
        out.append("")
        out.append("The two directions a guard fails in are the two the surface states:")
        # ⛔ A configuration that is *there* and does not resolve, which is the
        # other half of the pair above: the file is the project's own facts badly
        # written, so it is reported rather than read as a project that adopted
        # nothing. A plant pointed at an absent file would take the silent branch
        # and assert this message on a route no session reaches.
        # ⚠️ The fixture's own words are deliberately not the reader's: a file
        # saying `not a block of keys` would make the assertion below pass on an
        # echo of the file as readily as on the reader's answer about it.
        unreadable = _a_root(Path(directory) / "states-something-unreadable",
                             "- not a configuration\n")
        answered = guard_answer(
            _call("a-claiming-command", cwd=unreadable),
            now=1000.0, store=fresh("unreadable"),
        )
        check("a configuration that could not be read holds the call to nothing, and says so",
              "held to nothing" in str(answered.get("systemMessage", "")), repr(answered)[:140])
        # ⛔ Held against the reader's own answer and never a substring of it
        # (§ 19), which a first pass got wrong here twice over: it matched a
        # phrase the fixture file itself contained.
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        stop = reader.why_refused(unreadable)
        check("and it carries the reader's own stop, whole, rather than that there was one",
              bool(stop) and stop in str(answered.get("systemMessage", "")),
              f"stop={stop[:70]!r} said={str(answered.get('systemMessage', ''))[:130]!r}")
        check("and gives nothing back on an exit either, there being nothing read to release",
              release_answer(_exit("Stop", outside), now=1000.0,
                             store=fresh("unreadable")) == {})
        # ⛔ The cadence, which is what makes that one answer rather than one per
        # guard per call, and the arm this file got most wrong: its own sentence
        # was the one of the four that cited no section at all. ⚠️ Asserted here
        # as well as in the reader because an arm that composed its own again
        # would pass both checks above -- those read the message, and only these
        # read how often it comes and whose it is (§ 19 -> How often).
        out.append("")
        out.append("And it is said once for the session rather than on every call:")
        mine = _call("a-claiming-command", session="a-session-of-this-suite", cwd=unreadable)
        first = guard_answer(mine, now=1000.0, store=fresh("once"))
        again = guard_answer(mine, now=1000.0, store=fresh("once"))
        check("the first guarded call of a session is answered",
              bool(first.get("systemMessage")), repr(first)[:160])
        check("and the next one is not, the fact having been said",
              again == {}, repr(again)[:160])
        check("the answer names every guard the configuration makes inert, not this one",
              "every guard" in str(first.get("systemMessage")),
              str(first.get("systemMessage"))[:160])
        check("and it cites the section the cadence is stated in, which this arm cited none of",
              reader.INERT_CITATION in str(first.get("systemMessage")),
              str(first.get("systemMessage"))[:200])
        # ⛔ A second configuration whose stop is a different one, because the
        # claim is keyed on the fact: a key repaired and the reader stopping on
        # the next one is news rather than a repeat.
        other_root = _a_root(Path(directory) / "states-something-else",
                             "roots: [this is not a mapping]\n")
        check("the second fixture's stop is a different one, or this asserts nothing",
              reader.why_refused(other_root) not in ("", stop),
              reader.why_refused(other_root)[:80])
        check("a different stop in the same session is said too",
              bool(guard_answer(_call("a-claiming-command", session="a-session-of-this-suite",
                                      cwd=other_root), now=1000.0,
                                store=fresh("once")).get("systemMessage")))
        check("an event naming no session is never silenced",
              all(bool(guard_answer(_call("a-claiming-command", session="", cwd=unreadable),
                                    now=1000.0, store=fresh("once")).get("systemMessage"))
                  for _ in range(2)))
        out.append("")
        out.append("A merge is refused under a configuration that does not resolve:")
        for merge in ("gh pr merge 7", "gh pr merge", "gh pr merge a-branch --squash",
                      "gh pr merge 7 --repo an-owner/a-name",
                      "cd elsewhere && gh pr merge 7",
                      "gh api -X PUT repos/an-owner/a-name/pulls/7/merge",
                      _land_call(change="an-owner/a-name#7")):
            refusal = guard_answer(_call(merge, cwd=unreadable), now=1000.0,
                                   store=fresh("unreadable-merge"), host=_a_host())
            said = str(as_block(refusal.get("hookSpecificOutput")).get(
                "permissionDecisionReason"))
            check(f"`{merge}` is refused, carrying the reader's own stop",
                  denied(refusal) and stop in said and DIRECTION_CITATION in said, said[:200])
        merging_twice = _call("gh pr merge 7", session="a-session-that-merges", cwd=unreadable)
        check("every time it is made, the cadence being the report's and not the refusal's",
              all(denied(guard_answer(merging_twice, now=1000.0,
                                      store=fresh("unreadable-merge")))
                  for _ in range(2)))
        check("and the session's one report is still owed to the next other call",
              bool(guard_answer(_call("a-claiming-command", session="a-session-that-merges",
                                      cwd=unreadable), now=1000.0,
                                store=fresh("unreadable-merge")).get("systemMessage")))
        for other_call in ("gh pr view 7", "gh pr merge-queue", "git merge a-branch",
                           "gh api repos/an-owner/a-name/pulls/7/merge",
                           "sed -i s/a/b/ .claude/mjolnir.yaml"):
            check(f"`{other_call}` proceeds",
                  not denied(guard_answer(_call(other_call, cwd=unreadable), now=1000.0,
                                          store=fresh("unreadable-other"))))
        edit = _call("", cwd=unreadable)
        edit.update(tool_name="Edit", tool_input={"command": "gh pr merge 7"})
        check("and a call to any other tool proceeds whatever it carries, the repairing edit among them",
              guard_answer(edit, now=1000.0, store=fresh("unreadable-other")) == {})
        check("a merge in a project stating no configuration is unguarded and silent",
              guard_answer(_call("gh pr merge 7", cwd=str(outside)), now=1000.0,
                           store=fresh("unconfigured-merge")) == {})

        out.append("")
        out.append(f"The checks a push starts, run here before it ({LOCAL_PASS_CITATION}):")
        _hold_the_local_pass(check, fresh, reason)

        # ⛔ The same merge typed after a `cd` into the project, which a guard
        # reading the event's directory alone holds to nothing (§ 7): that
        # directory follows the shell, the harness's project directory does not.
        below = Path(unreadable) / "a-package" / "src"
        below.mkdir(parents=True)
        held_project = os.environ.get("CLAUDE_PROJECT_DIR")
        try:
            os.environ["CLAUDE_PROJECT_DIR"] = str(unreadable)
            check("a merge typed in a subdirectory of the project is refused as at its root",
                  denied(guard_answer(_call("gh pr merge 7", cwd=str(below)), now=1000.0,
                                      store=fresh("subdirectory-merge"))))
            os.environ["CLAUDE_PROJECT_DIR"] = str(outside)
            check("while a project directory not containing it reaches nothing above it",
                  guard_answer(_call("gh pr merge 7", cwd=str(below)), now=1000.0,
                               store=fresh("subdirectory-merge")) == {})
        finally:
            if held_project is None:
                os.environ.pop("CLAUDE_PROJECT_DIR", None)
            else:
                os.environ["CLAUDE_PROJECT_DIR"] = held_project

        check("while a merge whose record could not be read is refused",
              denied(guard_answer(_call("gh pr merge 7"), config=_a_config([]), now=1000.0,
                                  store=fresh("merge"), host=_a_host(code=1))))

        # § 1's collection of one root stating command roots in its entry, which
        # the reader accepts. ⛔ Through the hook and from the project's own
        # file, because that is where it failed: the already-run arm read the
        # facet off the project and refused the root's own command root, and the
        # hook answered with the exception's type and nothing else.
        out.append("")
        out.append("A collection of one root is held as that root:")
        import yaml  # noqa: PLC0415 -- a fixture's dependency, not the arm's

        one_collection = planted_configs._a_one_root_collection_with_command_roots()
        for one_entry in as_block(as_block(one_collection["roots"])["code"]).values():
            as_block(one_entry)["path"] = "."
        one_root = _a_root(Path(directory) / "states-one-root", yaml.safe_dump(one_collection))
        printed_out = io.StringIO()
        hook(io.StringIO(_dumps(_call("ls", session="a-one-root-session", cwd=one_root))),
             lambda payload: guard_answer(payload, now=1000.0, store=fresh("one-root")),
             printed_out)
        check("a call there is held rather than let through by a guard that did not run",
              "did not run" not in printed_out.getvalue()
              and "held to nothing" not in printed_out.getvalue(),
              printed_out.getvalue()[:200])

        # And several roots, called from a directory inside none of them: which
        # root the call addresses has no answer, so the guard names the reader's
        # stop rather than raising on its first per-root read.
        several_roots = _a_root(Path(directory) / "states-several-roots",
                                yaml.safe_dump(planted_configs._a_collection_example()))
        nowhere = guard_answer(_call("ls", session="a-session-standing-nowhere",
                                     cwd=several_roots),
                               now=1000.0, store=fresh("several"))
        said = str(nowhere.get("systemMessage", ""))
        check("several roots and a call inside none of them is reported with the cause named",
              reader.REFUSAL_PREFACE in said and "roots.code" in said
              and "did not run" not in said, said[:240])
        merged = guard_answer(_call("gh pr merge 7", cwd=several_roots), now=1000.0,
                              store=fresh("several"))
        merged_reason = str(as_block(merged.get("hookSpecificOutput")).get(
            "permissionDecisionReason"))
        check("and a merge made there is refused naming the same cause",
              denied(merged) and "roots.code" in merged_reason
              and DIRECTION_CITATION in merged_reason,
              merged_reason[:240])

        # ⛔ A place the guard takes on a resource one of several roots states is
        # given back, by the exit event and by the sweep from outside every root.
        # The guard leases off the root it resolved, so a release reading the key
        # off the project was refused and the place held until its `ttl`. ⚠️ The
        # configuration is handed in: loading it from inside a root is a separate
        # question from which root a loaded configuration addresses.
        collection = as_block(planted_configs._a_collection_example())
        code_roots = as_block(as_block(collection["roots"])["code"])
        names = list(code_roots)
        for name in names:
            as_block(code_roots[name])["path"] = name
        first_root = as_block(code_roots[names[0]])
        first_root.setdefault("branch_model", {})
        as_block(first_root["branch_model"])["exclusive_resources"] = [_a_resource(cap=1)]
        nested = Path(_a_root(Path(directory) / "states-a-rooted-resource",
                              yaml.safe_dump(collection)))
        for name in names:
            (nested / name).mkdir(exist_ok=True)
        project = reader.load(str(nested), check_paths=False)
        for event, cwd in (("PostToolUse", nested / names[0]), ("Stop", nested)):
            at_store = fresh(f"rooted-{event}")
            leased = _call("a-claiming-command", session=f"a-rooted-{event}",
                           cwd=str(nested / names[0]))
            guard_answer(leased, config=project, now=1000.0, store=at_store)
            held_count = len(live_leases(at_store, 1000.0))
            ended: Block = {**leased, "hook_event_name": event, "cwd": str(cwd)}
            release_answer(ended, config=project, now=1001.0, store=at_store,
                           load=lambda: None)
            check(f"a place a root's own resource was leased on is given back by `{event}`"
                  + (" from outside every root" if cwd == nested else ""),
                  held_count == 1 and not live_leases(at_store, 1001.0),
                  f"held {held_count}, then {len(live_leases(at_store, 1001.0))}")

        out.append("")
        out.append("A payload neither arm can read interrupts nothing:")
        answered_out = io.StringIO()
        check("a broken payload exits 0", hook(io.StringIO("not json"), guard_answer,
                                               answered_out) == 0)
        check("and reports that nothing held the command",
              "held to nothing" in answered_out.getvalue(), answered_out.getvalue()[:140])
        released_out = io.StringIO()
        check("and the release arm says nothing at all",
              hook(io.StringIO("not json"), release_answer, released_out) == 0
              and not released_out.getvalue())

        # --- the report ---------------------------------------------------
        out.append("")
        out.append("The report says what is held, and what it could not establish:")
        where = fresh("report")
        config = _a_config([_a_resource(cap=2, probe="a-command-that-counts-them")])
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where,
                     probe=_a_probe(count=1))
        printed, status = held_report(config, now=1000.0, store=where,
                                      probe=_a_probe(count=1))
        check("it exits 0", status == 0)
        check("and names the resource and the sum against its cap",
              "a-held-thing" in printed and "2 against the cap" in printed,
              " ".join(printed.split())[:160])
        printed, _ = held_report(config, now=1000.0, store=where, probe=_a_probe(code=1))
        check("and an unestablished count is named rather than shown as zero",
              "unestablished" in printed, " ".join(printed.split())[:160])
        printed, _ = held_report(_a_config([]), now=1000.0, store=where)
        check("a project with nothing exclusive is reported as stating so",
              "states it" in printed, " ".join(printed.split())[:160])

        # --- the branch against its base ----------------------------------
        #
        # ⛔ Real repositories and a real remote on disk, with no stand-in
        # anywhere: what is in question is what git itself says about a base
        # whose hashes changed, and a fake would assert the fake's own idea of a
        # patch. ⚠️ The remote is a bare repository beside the tree, so the suite
        # reaches no network.
        out.append("")
        out.append("A branch level with its base is reported as level, naming the tree:")
        _origin, _seed, tree = _a_published_base(fresh("level"))
        _a_commit(tree, "mine.txt")
        answer, figure, said = behind_of(tree)
        check(f"the answer is `{LEVEL}`", answer == LEVEL, f"was {answer!r}: {said}")
        check("and the figure is nought rather than absent", figure == 0, f"was {figure!r}")
        check("and it names the tree the answer was taken in", tree in said, said[:200])
        check("and the branch in it", "a-branch" in said, said[:200])

        out.append("")
        out.append("A base that has genuinely advanced is reported behind, with its figure:")
        _origin, seed, tree = _a_published_base(fresh("behind"))
        _a_commit(tree, "mine.txt")
        _a_commit(seed, "theirs.txt")
        _a_commit(seed, "theirs-again.txt")
        _in(seed, "push", "--quiet", "origin", "main")
        answer, figure, said = behind_of(tree)
        check("a head the remote reports and this tree does not hold is behind with no figure",
              answer == BEHIND and figure is None, f"{answer!r}, {figure!r}: {said}")
        check("and never level", answer != LEVEL, f"was {answer!r}")
        check("and it names the fetch that would establish the figure",
              "fetch" in said, said[:240])
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("once the tree holds the base the figure is the commits it gained",
              answer == BEHIND and figure == 2, f"{answer!r}, {figure!r}: {said}")
        check("and what clears it is named rather than described",
              "brought into this branch" in said, said[:240])

        # ⛔ The plant the whole reading exists for, and the two readings § 7
        # forbids are computed beside it rather than argued about: both of them
        # call this branch behind, and the base carries every patch it has.
        out.append("")
        out.append("A base whose history was rewritten is level, where ancestry and a count are not:")
        _origin, seed, tree = _a_published_base(fresh("rewritten"))
        _a_commit(tree, "mine.txt")
        _rewrite_the_base(seed)
        _in(tree, "fetch", "--quiet", "origin")
        head = _in(tree, "rev-parse", "origin/main")
        answer, figure, said = behind_of(tree)
        check(f"the answer is `{LEVEL}`", answer == LEVEL and figure == 0,
              f"{answer!r}, {figure!r}: {said}")
        counted = _in(tree, "rev-list", "--count", "--right-only", f"HEAD...{head}")
        check("a plain count of the base's commits would have said behind",
              int(counted) > 0, f"the count was {counted}, so the plant is a no-op")
        ancestry = subprocess.run(
            ["git", "-C", tree, "merge-base", "--is-ancestor", head, "HEAD"],
            capture_output=True, text=True,
        )
        check("and ancestry would have said behind too",
              ancestry.returncode != 0,
              f"ancestry exited {ancestry.returncode}, so the plant is a no-op")
        _a_commit(seed, "theirs.txt")
        _in(seed, "push", "--quiet", "origin", "main")
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("while a rewritten base that also advanced is behind by what it gained",
              answer == BEHIND and figure == 1, f"{answer!r}, {figure!r}: {said}")

        # ⚠️ The surface says the figure is a floor and not a total, because a
        # merge commit carries no patch of its own. Held by a run rather than
        # left as a sentence: the base here gains two commits and one of them is
        # the merge, and the figure is one.
        out.append("")
        out.append("A merge commit on the base carries no patch, so the figure is a floor:")
        _origin, seed, tree = _a_published_base(fresh("a-merge-on-the-base"))
        _a_commit(tree, "mine.txt")
        _in(seed, "checkout", "--quiet", "-b", "a-sibling")
        _a_commit(seed, "theirs.txt")
        _in(seed, "checkout", "--quiet", "main")
        _in(seed, "merge", "--quiet", "--no-ff", "-m", "merge the sibling", "a-sibling")
        _in(seed, "push", "--quiet", "origin", "main")
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("the base gained two commits, one of them the merge",
              int(_in(tree, "rev-list", "--count", "--right-only",
                      f"HEAD...{_in(tree, 'rev-parse', 'origin/main')}")) == 2,
              "the plant put no merge commit on the base")
        check("and the figure is the one commit that carries a patch",
              answer == BEHIND and figure == 1, f"{answer!r}, {figure!r}: {said}")

        # ⚠️ The one limit the surface states, held by a run rather than left as
        # a sentence: a squash is a patch no commit of the branch matches.
        out.append("")
        out.append("A branch whose own work landed as a squash reads as behind by that one commit:")
        _origin, seed, tree = _a_published_base(fresh("squashed"))
        _a_commit(tree, "mine-one.txt")
        _a_commit(tree, "mine-two.txt")
        _in(tree, "push", "--quiet", "origin", "a-branch")
        _in(seed, "fetch", "--quiet", "origin", "a-branch")
        _in(seed, "merge", "--quiet", "--squash", "FETCH_HEAD")
        _in(seed, "commit", "--quiet", "-m", "the squash of the branch")
        _in(seed, "push", "--quiet", "origin", "main")
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("it is behind by one, the squash matching neither of its commits",
              answer == BEHIND and figure == 1, f"{answer!r}, {figure!r}: {said}")

        out.append("")
        out.append("A base that could not be reached or named is unestablished, never level:")
        _origin, _seed, tree = _a_published_base(fresh("unreachable"))
        _a_commit(tree, "mine.txt")
        _in(tree, "remote", "set-url", "origin",
            str(Path(directory) / "a-remote-that-is-not-there.git"))
        answer, _figure, said = behind_of(tree)
        check(f"a remote that does not answer is `{UNESTABLISHED}`", answer == UNESTABLISHED,
              f"was {answer!r}: {said}")
        check("and never level", answer != LEVEL, f"was {answer!r}")
        check("and it names the tree and which half it could not read",
              tree in said and "could not be read" in said, said[:240])
        origin, _seed, tree = _a_published_base(fresh("no-such-base"))
        _a_commit(tree, "mine.txt")
        _in(origin, "update-ref", "-d", "refs/heads/main")
        answer, _figure, said = behind_of(tree)
        check("a remote carrying no such branch is unestablished too",
              answer == UNESTABLISHED, f"was {answer!r}: {said}")
        check("and says the base is what it could not find",
              "no branch named" in said, said[:240])
        # ⛔ A tree cut from a grouping's branch is measured against the branch
        # its claim recorded (§ 10), never the remote's default. The default
        # moves past the point the grouping's branch was cut at, so a reading
        # taken against it calls a level tree behind.
        out.append("")
        out.append("A tree whose claim recorded its base is measured against that base:")
        _origin, seed, tree = _a_published_base(fresh("recorded-base"))
        _a_commit(tree, "mine.txt")
        _in(seed, "push", "--quiet", "origin", "main:release/x")
        _a_commit(seed, "theirs.txt")
        _in(seed, "push", "--quiet", "origin", "main")
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("with nothing recorded it reads against the remote's default, as it always did",
              answer == BEHIND and figure == 1 and "origin/main" in said,
              f"{answer!r}, {figure!r}: {said}")
        _record_base(tree, "a-branch", "release/x")
        answer, figure, said = behind_of(tree)
        check("⛔ with `release/x` recorded it is level with `release/x`, the default moved or not",
              answer == LEVEL and figure == 0 and "origin/release/x" in said,
              f"{answer!r}, {figure!r}: {said}")
        check("and it says the base is the recorded one", "recorded as cut from" in said,
              said[:240])
        _record_base(tree, "a-branch", "release/gone")
        answer, _figure, said = behind_of(tree)
        check("⛔ a recorded base the remote carries no branch for is unestablished, never the "
              "default", answer == UNESTABLISHED and "release/gone" in said,
              f"{answer!r}: {said}")

        answer, _figure, said = behind_of(outside, load=_a_carrier_that_will_not_load)
        check("and a claim carrier that could not be loaded is unestablished, not silence",
              answer == UNESTABLISHED and "claim carrier" in said, f"{answer!r}: {said}")

        # ⛔ The defect the review of this change reproduced: three of this arm's
        # reads were unwrapped, so a read that could not run escaped the arm
        # rather than being answered — and took the sweep's own message with it,
        # two arms of one event lost to one read.
        out.append("")
        out.append("A read this arm cannot make at all is unestablished, and takes nothing with it:")
        _origin, _seed, tree = _a_published_base(fresh("unrunnable"))
        _a_commit(tree, "mine.txt")
        # ⚠️ Each call is caught here, and that is the plant rather than caution:
        # the defect's own shape is an escape, so a plant that let one propagate
        # would kill this suite instead of reddening the assertion written for
        # it — measured by restoring the defect and watching the run die with no
        # failure named at all.
        def answered_for(which: str) -> tuple[str | None, int | None, str]:
            try:
                return behind_of(tree, load=_a_carrier_that_cannot_run(which))
            except Exception as error:  # noqa: BLE001 -- the defect is the escape
                return None, None, f"escaped the arm as {type(error).__name__}"

        for which in ("rev-parse", "cat-file", "cherry"):
            answer, figure, said = answered_for(which)
            check(f"a `{which}` that cannot run is `{UNESTABLISHED}` rather than an escape",
                  answer == UNESTABLISHED and figure is None, f"{answer!r}, {figure!r}: {said}")
            check(f"and the answer names `{which}` as what could not be run",
                  which in said, said[:240])
        check("while a `cat-file` that runs and finds nothing is behind, not unestablished",
              behind_of(tree)[0] == LEVEL, repr(behind_of(tree))[:200])
        where = fresh("unrunnable-store")
        config = _a_config([_a_resource(cap=1)])
        guard_answer(_call("a-claiming-command", cwd=tree), config=config, now=1000.0,
                     store=where)
        try:
            answered = release_answer(
                _exit(TURN_ENDED, tree, command="a-claiming-command"), config=config,
                now=1000.0, store=where, load=_a_carrier_that_cannot_run("cherry"),
            )
        except Exception as error:  # noqa: BLE001 -- the defect is the escape
            answered = {"systemMessage": f"the whole answer escaped as {type(error).__name__}"}
        said = str(answered.get("systemMessage", ""))
        check("the sweep's message survives a read this arm could not make",
              "gave back" in said, said[:240])
        check("and this arm's own answer is beside it, as unestablished",
              UNESTABLISHED in said, said[:240])

        # ⛔ The other direction of § 7's absent-against-unreadable split, and the
        # one that keeps this arm from being switched off: a project with no base
        # answers nothing at all rather than unestablished on every turn.
        out.append("")
        out.append("While a project with no base to fall behind answers nothing at all:")
        alone = fresh("no-remote")
        subprocess.run(
            ["git", "init", "--quiet", "--initial-branch=main", str(alone)], check=True
        )
        for key, value in (("user.email", "a@alone"), ("user.name", "A Name")):
            _in(alone, "config", key, value)
        _a_commit(alone, "base.txt")
        check("a code root with no remote is silent",
              behind_of(str(alone)) == (None, None, ""), repr(behind_of(str(alone)))[:200])
        check("and a directory that is no work tree is silent too",
              behind_of(outside) == (None, None, ""), repr(behind_of(outside))[:200])

        out.append("")
        out.append("It answers at the turn's end and after a merge, and at no other exit:")

        def _a_reading(_where: str, /, *,
                       load: Loader | None = None) -> tuple[str | None, int | None, str]:
            return BEHIND, 3, "in a-tree on `a-branch`, three commits"

        for label, payload in (
            ("the turn ended", _exit(TURN_ENDED, outside)),
            ("a merge finished",
             {**_call("gh pr merge 7"), "hook_event_name": CALL_FINISHED}),
            ("a merge through the raw arm finished",
             {**_call("gh api --method PUT repos/an-owner/a-repository/pulls/7/merge"),
              "hook_event_name": CALL_FINISHED}),
        ):
            behind_said = behind_answer(payload, read=_a_reading)
            check(f"{label}: the answer is made", BEHIND_PREFIX in behind_said,
                  repr(behind_said)[:160])
            check(f"{label}: and it cites the rule it holds", BEHIND_CITATION in behind_said,
                  repr(behind_said)[:200])
        silent: tuple[tuple[str, Block], ...] = (
            ("the session ended", _exit("SessionEnd", outside)),
            ("a subagent stopped", _exit("SubagentStop", outside)),
            ("an API error ended the turn", _exit("StopFailure", outside)),
            ("a merge call failed",
             {**_call("gh pr merge 7"), "hook_event_name": "PostToolUseFailure"}),
            ("a call that merged nothing finished",
             {**_call("a-command-of-some-kind"), "hook_event_name": CALL_FINISHED}),
            ("a read of the same change finished",
             {**_call("gh pr view 7 --json state"), "hook_event_name": CALL_FINISHED}),
            ("a call of a tool that is not the guarded one finished",
             {"hook_event_name": CALL_FINISHED, "tool_name": "Write", "tool_input": {}}),
            ("an event no arm here answers at all", _exit("Notification", outside)),
        )
        for label, payload in silent:
            check(f"{label}: no answer at all", behind_answer(payload, read=_a_reading) == "",
                  repr(behind_answer(payload, read=_a_reading))[:160])

        # ⛔ Two arms answering one event must not silence each other, which is
        # the same rule the guard's two arms are held to one event over.
        out.append("")
        out.append("The sweep's answer and this one share one message rather than replacing it:")
        where = fresh("two-arms")
        config = _a_config([_a_resource(cap=1)])
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where)
        answered = release_answer(
            _exit(TURN_ENDED, outside, command="a-claiming-command"), config=config,
            now=1000.0, store=where, read=_a_reading,
        )
        said = str(answered.get("systemMessage", ""))
        check("the places given back are in it", "gave back" in said, said[:200])
        check("and so is the branch against its base", BEHIND_PREFIX in said, said[:200])

    # --- the surface and the carrier ---------------------------------------
    out.append("")
    out.append("This file is still the carrier the surface and the hooks name:")
    surface = _surface_text()
    problems = check_the_surface_still_states_this(surface)
    check("the surface still states every rule this file holds", not problems,
          "; ".join(problems))
    for arm, slug in sorted(ARM_ANCHORS.items()):
        check(f"and reddens when the `{arm}` subsection is reworded",
              bool(check_the_surface_still_states_this(_reword_heading(surface, slug))))

    problems = check_every_exit_is_held(surface, RELEASE_EVENTS)
    check("every exit the surface states is held to a mapped event or to expiry",
          not problems, "; ".join(problems))
    for event in sorted(RELEASE_EVENTS):
        unmapped = {name: scope for name, scope in RELEASE_EVENTS.items() if name != event}
        check(f"and reddens when `{event}` stops being mapped",
              bool(check_every_exit_is_held(surface, unmapped)))

        check(f"and reddens when the surface stops naming `{event}`",
              bool(check_every_exit_is_held(
                  surface.replace(f"`{event}`", "`Reworded`"), RELEASE_EVENTS)))
    for stated in ("as the resource's `background_end` establishes it", ", and expiry. ⛔"):
        check(f"and reddens when the backgrounded case stops stating {stated!r}",
              bool(check_every_exit_is_held(
                  _plant_in(surface, stated, "a sweep."), RELEASE_EVENTS)))
    check("and reddens when the table is gone",
          bool(check_every_exit_is_held(
              _reword_heading(surface, ARM_ANCHORS["lease"]), RELEASE_EVENTS)))

    # ⛔ The question the guard matches is the surface's own word, held by this
    # run rather than by whoever edits either file. A rename there with no rename
    # here leaves every merge refused and every record ignored, green.
    stated_questions = questions(surface)
    check("the question the guard holds a merge on is one the surface states",
          MERGE_QUESTION in stated_questions, f"the surface states {stated_questions}")
    check("and reddens when the surface stops stating it",
          MERGE_QUESTION not in questions(
              surface.replace(MERGE_QUESTION, "something_else", 1)))
    check("the verdict the guard allows a merge on is one the surface states",
          APPROVED in verdicts(surface), f"the surface states {verdicts(surface)}")
    check("and the verdicts that refuse one are the surface's too",
          {"declined", "later", "unanswered"} <= set(verdicts(surface)))
    check("and the one the person's waiver is recorded under",
          WAIVED in verdicts(surface), f"the surface states {verdicts(surface)}")
    check("⛔ which reddens once the surface stops listing it",
          WAIVED not in verdicts(surface.replace(f" | {WAIVED}", "", 1)))
    offer_rule = offer_rule_stated(surface)
    check("the surface states the one question a check and the merge may share, once and in the "
          "subsection this guard cites", offer_rule == "", offer_rule)
    for label, planted in (
        ("reworded out of it", surface.replace("only where its options tell a check", "where")),
        ("stated a second time", surface + "\n\nThe merge and such a check are put in one "
         "question only where its options tell a check that was\nmade from one that was not.\n"),
    ):
        check(f"⛔ and that reddens with the rule {label}", bool(offer_rule_stated(planted)))
    check("and reddens when the surface stops stating it",
          APPROVED not in verdicts(
              surface.replace(f"verdict: {APPROVED} |", "verdict: something_else |")))

    # ⛔ The four answer names and the word a probe is compared against are a
    # vocabulary § 18 publishes, carried here as strings because the code needs
    # them. What keeps that from being a second statement of the table is this
    # loop — the discipline `host_checks.py` applies to § 2's own four, and the
    # one this arm was missing until the review went looking for it.
    for answer in (ALREADY_RUN, THE_HOSTS_TO_RUN, NOTHING_HAS_RUN, NOTHING_CAN_RUN,
                   UNESTABLISHED):
        check(
            f"§ 18 names the `{answer}` answer",
            f"**{answer}**" in surface,
            "this arm reports under a name the surface does not state, so its "
            "vocabulary is held to nothing",
        )
    check(
        "and reddens when the surface stops naming one",
        f"**{NOTHING_CAN_RUN}**" not in surface.replace(
            f"**{NOTHING_CAN_RUN}**", "**reworded**", 1),
    )
    # ⛔ And the escape's reasons, which are the surface's list and not this file's:
    # a kind admitted here and named nowhere there is an override nobody stated.
    for kind in ESCAPE_KINDS:
        check(
            f"§ 18 admits `{kind}: …` as a reason the escape stands a refusal down for",
            f"`{kind}: <" in surface,
            "the guard admits a reason the surface does not state",
        )
    check(
        f"§ 18 states `{OPERATIONAL}` as what a project's own probe prints",
        f"`{OPERATIONAL}`" in surface,
        "the one word a probe's output is compared against is not on the surface, "
        "so the comparison is held to nothing",
    )
    for word in (HAS_ROOM, NO_ROOM):
        check(
            f"§ 10 states `{word}` as a first line a project's `room` command prints",
            f"`{word}`" in surface,
            "an answer this reads is not on the surface, so a project cannot know to print it",
        )

    # ⛔ The base-reading arm's own three answers, held the same way, and
    # `UNESTABLISHED` is deliberately not re-asserted here: § 18's loop above
    # already holds that spelling, and a second assertion of one name would be
    # the duplication this discipline exists to catch.
    for answer in (LEVEL, BEHIND):
        check(
            f"§ 7 names the `{answer}` answer",
            f"**{answer}**" in surface,
            "this arm reports under a name the surface does not state, so its "
            "vocabulary is held to nothing",
        )
    check(
        "and reddens when the surface stops naming one",
        f"**{LEVEL}**" not in surface.replace(f"**{LEVEL}**", "**reworded**", 1),
    )

    carrier = CARRIER.read_text(encoding="utf-8")
    problems = check_the_carrier_still_calls_this(carrier)
    check("the carrier still calls this file on every event an arm answers", not problems,
          "; ".join(problems))
    check("and reddens when it stops calling it at all",
          bool(check_the_carrier_still_calls_this(
              _plant_in(carrier, Path(__file__).name, "something_else.py"))))
    for event in [GUARD_EVENT, *sorted(RELEASE_EVENTS)]:
        planted = carrier.replace(f'"{event}"', '"Notification"')
        check(f"and reddens when `{event}` stops being registered",
              planted != carrier and bool(check_the_carrier_still_calls_this(planted)),
              "the plant was a no-op" if planted == carrier else "stayed green")
    check("and reddens when the guard's matcher stops selecting the guarded tool",
          bool(check_the_carrier_still_calls_this(
              carrier.replace(f'"matcher": "{GUARDED_TOOL}"', '"matcher": "Read"'))))

    # ⛔ An install whose reader cannot be loaded: every hook arm answers nothing and
    # exits clean, and an arm somebody asked for stops on the missing reader. Run from a
    # copy of the scripts with no reader beside them, since the import is what is held.
    for unloaded, without in (("reader", "config.py"), ("reader's values", "_values.py")):
        with tempfile.TemporaryDirectory() as bare:
            for script in Path(__file__).resolve().parent.glob("*.py"):
                if script.name != without:
                    (Path(bare) / script.name).write_bytes(script.read_bytes())
            copied = str(Path(bare) / Path(__file__).name)
            unread_payload = _dumps({"tool_name": GUARDED_TOOL,
                                     "tool_input": {"command": "gh pr merge 1"}})
            for arm in ("guard", "release"):
                unread_arm: subprocess.CompletedProcess[str] = subprocess.run(
                    [sys.executable, copied, arm], input=unread_payload, capture_output=True, text=True,
                    check=False, timeout=60)
                check(f"with no {unloaded} beside it, the `{arm}` arm answers nothing and exits clean",
                      unread_arm.returncode == 0 and not unread_arm.stdout.strip()
                      and not unread_arm.stderr.strip(),
                      f"exit {unread_arm.returncode}: {unread_arm.stderr.strip()[-160:]}")
            unread_held = subprocess.run([sys.executable, copied, "held"], capture_output=True,
                                         text=True, check=False, timeout=60)
            check(f"and an arm somebody asked for stops on the missing {unloaded}",
                  unread_held.returncode != 0 and Path(without).stem in unread_held.stderr,
                  f"exit {unread_held.returncode}: {unread_held.stderr.strip()[-160:]}")

    # ⛔ The base-reading arm rides the release registration and registers
    # nothing of its own, so each point it answers at has to be one of those
    # events — a point added here with no event behind it would be an arm that
    # never fires, which reads from a green run exactly like one that does.
    check("every point the base-reading arm answers at is a registered release event",
          all(event in RELEASE_EVENTS for event in BEHIND_EVENTS),
          f"{[e for e in BEHIND_EVENTS if e not in RELEASE_EVENTS]} is registered by nothing")
    check("and it answers at fewer of them than the sweep does",
          set(BEHIND_EVENTS) < set(RELEASE_EVENTS),
          "it answers at every release event, so the two points are not two")

    # Issue 695: the guard's comment read asks for full pages, so a change with
    # 150 comments is two requests rather than five, and the last record read is
    # the same. ⛔ The host is many_comments as it pages: `per_page` absent is thirty,
    # and each page is one request, counted.
    many_comments = [f"comment {index}" for index in range(149)] + [
        "<!-- a-last-record -->"]
    pages_asked: list[int] = []

    def paging_host(args: list[str], _timeout: int) -> tuple[int, str]:
        path = args[-1]
        size = 30
        matched = re.search(r"[?&]per_page=(\d+)", path)
        if matched:
            size = min(int(matched.group(1)), 100)
        pages = [many_comments[at:at + size] for at in range(0, len(many_comments), size)]
        pages_asked.append(len(pages))
        return 0, "".join(_dumps([{"body": body} for body in page]) for page in pages)

    read_bodies, unread_why = host_comments("an-owner/a-repo", "7", run=paging_host)
    check("the merge guard reads a change's 150 comments in two requests, not five",
          pages_asked == [2], f"asked {pages_asked} page(s)")
    check("and reads every comment, the last record last",
          unread_why is None and read_bodies == many_comments,
          f"read {len(read_bodies)} comments, ending {read_bodies[-1:]!r}")

    print("\n".join(out))
    print()
    # ⛔ The finishing role's merge command is the half of the merge rule this guard
    # admits, so its own suite runs here, with the guard that holds it.
    print("The finishing role's merge command (land.py):")
    if land.self_test() != 0:
        failures.append("land.py's own self-test")
    print()
    # ⛔ Likewise the finishing role's open command, the half of the create rule
    # this guard admits.
    print("The finishing role's open command (open_change.py):")
    if open_change.self_test() != 0:
        failures.append("open_change.py's own self-test")
    print()
    import merge_offer  # noqa: PLC0415 -- loaded for its suite, and on a waiver

    print("The merge offer and its recorder (merge_offer.py):")
    if merge_offer.self_test() != 0:
        failures.append("merge_offer.py's own self-test")
    print()
    if failures:
        print(f"FAILED: {len(failures)} — " + "; ".join(failures))
        return 1
    print("Every exit path is covered or proved not to fire, both fail directions hold, and the "
          "carrier still calls this file on each event.")
    return 0


# --- entry point -----------------------------------------------------------


def hook(stream: TextIO, answer: Callable[[Block], Block], out: TextIO | None = None) -> int:
    """Answer one payload. ⛔ Interrupts nothing, whatever happens here.

    ⚠️ **It can only say so once it is running.** A failure before that -- the
    harness's timeout, no interpreter on the path, a syntax error here -- produces
    no output, and nothing in the session says the act was held to nothing. That
    residue is irreducible from inside a guard; what covers it is the gate, where
    this file's own run asserts the arms still fire and the carrier still calls
    them.
    """
    out = out if out is not None else sys.stdout
    try:
        payload: object = json.load(stream)
        answered = answer(as_block(as_value(payload)))
    except Exception as error:  # noqa: BLE001 -- any failure here must stay non-fatal
        if answer is guard_answer:
            print(_dumps({"systemMessage": (
                f"Enforcement: the guard did not run ({type(error).__name__}), so this command "
                "was held to nothing."
            )}), file=out)
        return 0
    if answered:
        print(json.dumps(answered), file=out)
    return 0


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    self_test: bool
    arm: str | None
    change: str
    question: str
    given: str
    verdict: str
    by: str
    at: str | None
    head: str
    skills_root: str
    resource: int
    within: float | None
    cwd: str
    session: str | None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Refuse an act on the strength of a record, and hold a place on what "
                    "contends.",
    )
    parser.add_argument("--self-test", action="store_true",
                        help="assert every rule reddens on its plants and stays green off them")
    sub = parser.add_subparsers(dest="arm")

    sub.add_parser("guard", help=f"answer a {GUARD_EVENT} payload on stdin")
    sub.add_parser("release", help="answer an exit payload on stdin: the places this session "
                                   "holds, and the branch against its base")

    writing = sub.add_parser("record", help="write a recorded answer onto a change")
    writing.add_argument("--change", required=True,
                         help="the change, keyed the way a record is: <owner>/<repo>#<number>")
    writing.add_argument("--question", required=True, help="which question was answered")
    writing.add_argument("--given", required=True, help="the answer, as it came back")
    writing.add_argument("--verdict", default="",
                         help=f"what the answer comes to, required on {MERGE_QUESTION} and "
                              "refused on any other question")
    writing.add_argument("--by", required=True, help="who answered it")
    writing.add_argument("--at", default=None, help="when; now where omitted")
    writing.add_argument("--head", default="",
                         help="the change's head commit when the question was put, in full; "
                              f"required for {MERGE_QUESTION}")

    reporting = sub.add_parser("held", help="report what is held right now, and by what")
    reporting.add_argument("--skills-root", default=".",
                           help="the root the configuration is resolved relative to")

    waiting = sub.add_parser("wait", help="wait for a place on a resource, up to its bound")
    waiting.add_argument("--resource", type=int, required=True,
                         help="its position in `branch_model.exclusive_resources`, from one")
    waiting.add_argument("--within", type=float, default=None,
                         help="the seconds this call has, where fewer than the bound stated")
    waiting.add_argument("--skills-root", default=".",
                         help="the root the configuration is resolved relative to")
    waiting.add_argument("--cwd", default=".", help="the tree the call would be made from")
    waiting.add_argument("--session", default=None,
                         help="the session the place is held for, where the resource keeps a line")

    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.arm == "wait":
        loaded = _config(args.skills_root)
        if loaded is None:
            print("⛔ Not established: the project's configuration could not be read, so there "
                  "is nothing to wait for.")
            return 2
        report, status = wait_for(loaded, args.resource, within=args.within, cwd=args.cwd,
                                  session=args.session)
        print(report)
        return status
    if args.arm == "guard":
        return hook(sys.stdin, guard_answer)
    if args.arm == "release":
        return hook(sys.stdin, release_answer)
    if args.arm == "record":
        stamp = args.at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if args.question == TRY_IT_CHECK and args.verdict == APPROVED:
            import merge_offer  # noqa: PLC0415 -- read for this one answer alone

            refused = merge_offer.approval_contradicted(merge_offer.session_records(), args.change)
            if refused:
                print(f"Refused: {refused} ⛔ Nothing was written.")
                return 2
        report, status = write_record(args.change, args.question, args.given, args.by, stamp,
                                      args.head, verdict=args.verdict)
        print(report)
        return 1 if status == WRITE_UNKNOWN else status
    if args.arm == "held":
        loaded = _config(args.skills_root)
        if loaded is None:
            print("⛔ Not established: the project's configuration could not be read, so what "
                  "is held is unknown rather than nothing.")
            return 1
        report, status = held_report(loaded)
        print(report)
        return status
    parser.print_help()
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
