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
"""

from __future__ import annotations

import argparse
import calendar
import contextlib
import fnmatch
import functools
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote
from typing import (
    TYPE_CHECKING, Callable, Iterator, Mapping, Protocol, Sequence, TextIO, TypedDict, Union,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _background as background  # noqa: E402
import spend as position  # noqa: E402 -- the one reading of where a command is
import holder  # noqa: E402
import live  # noqa: E402 -- § 21's one reading of who would answer a prompt
try:
    from _values import ConfigError, as_block, as_blocks, as_list, as_text, as_texts, as_value
    from config import Config, RELEASE_END_TO_END, STARTS_COPY
except Exception:  # noqa: BLE001 -- what the reader failing to load leaves is decided below
    # ⛔ An install whose own reader cannot be loaded holds nothing, and a hook arm says
    # nothing about it: the silent direction `_states_a_configuration` states. Every other
    # arm is somebody asking, so it stops on the reader by name.
    if __name__ == "__main__" and sys.argv[1:2] in (["guard"], ["release"]):
        sys.exit(0)
    raise
# After the reader, which it imports, so a reader that cannot load still exits as above.
import land  # noqa: E402 -- the finishing role's merge command, and its one grammar
import rules_files  # noqa: E402 -- § 38's one reading of a rules file and of its split
import try_it  # noqa: E402 -- § 53's run marker and target, never a second reading of either
from _leases import (  # noqa: E402
    HOST_TIMEOUT, SHOWN, _ahead, _call_key, _cap, _handed_to, _held_key, _lease_key, _lined,
    _number, _publish, _read_lease, _resource, _run_git, _sharing, _signed, _store_at,
    _ticket_files, _ticket_path, _tickets, _whole, _whose, _with_terms, live_leases, occupancy,
    shared_stores, store_for,
)
from _host_reads import (  # noqa: E402
    ALREADY_RUN_TIMEOUT, COMMIT, READ_AGAIN, _run_host as _run_host, _run_host_in, _throttled,
    _timed_out, RUNS_PAGE, change_head, host_comments, jobs_of_run, runs_for_commit,
    none_failed, step_awaited, step_reading, steps_of,
)
from _merge_ahead import unproved as merge_ahead_unproved  # noqa: E402
from _merge_record import (  # noqa: E402
    AHEAD_BY, AHEAD_CITATION, APPROVED, DONE_CITATION, MERGE_QUESTION, POLICY_BY,
    POLICY_CITATION, RECORD_CITATION, TRY_IT_CHECK, WAIVED, WRITE_UNKNOWN,
    _post_record as _post_record, recorded_answer, verdicts, write_record,
)
from _guard_answers import GUARD_EVENT, Reading, _deny  # noqa: E402
from _done_checks import (  # noqa: E402
    COVERS_CONTENT, GATE_CITATION, MERGE_MODE_KEY, MERGE_MODE_PERSON, _landing, _views,
    approval_covers, done_unpassed, gate_unread, person_merges, same_content, split_unheld,
)
from _exclusive import (  # noqa: E402
    GUARD_ASKS_BY, LEASE_CITATION, PROBE_TIMEOUT, PROTECTED, SHARED_CITATION, ShellRun,
    _differences, _held_name, _named_apart, _of_call, _oldest_first, _place, _process_space,
    _promised, _reported, _rewrite, _room_owed, _run_in_a_group, _run_in_shell, _slug, _started,
    _state, _tree_key, capacity_guard, claims, end_background, probe_reading, process_table,
    project_id, release, resources, resources_here, room_for_one, room_reading,
)

if TYPE_CHECKING:
    import leads
    from _leases import (
        ChangeRead, GitRun, Held, HostRun, HostRunIn, Started, Table, TreeRead,
    )
    from _values import Block, Value

# --- the shapes a guard reads and the readers it is handed -----------------
#
# A lease, a ticket, a note and every host answer are JSON, read into `Value`
# and narrowed where they are read. The readers below are what an arm is handed
# in place of the real host, git or shell, so a fixture is held to the shape of
# the one it stands in for.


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


def _dumps(value: Value) -> str:
    """`json.dumps`, for a value of the shape everything here reads back."""
    return json.dumps(value)


DIRECTION_CITATION = "schema § 7 → Which direction a guard fails in"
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


MERGE_MODE_POLICY = "auto_when_proven"
PERSON_CITATION = "schema § The loop → A merge a person makes on the host"
POLICY_BUNDLE = re.compile(r"\bbundle (?P<digest>[0-9a-f]{64})\b")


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


# How long a wait rests between two readings of a resource. A probe is a command the
# project pays for, so the rest is what bounds how often it is asked.
WAIT_REST = 2


# What the host's client prints, lower-cased, where the branch has no change open
# on it: the one failed conflict read that is an answer, since a branch with no
# change is the ordinary state the already-run guard proceeds in.
NO_CHANGE_OPEN = "no pull requests found"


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


# --- whether background work has ended --------------------------------------


LISTED_START_SLACK = 2.0


def _unquoted(text: str) -> str:
    return re.sub(r"[\s'\"\\]", "", text)


def _pid_of(process: list[Value]) -> float:
    return _number(process[0])


def _descent(table: Table, me: int) -> set[int]:
    line: set[int] = set()
    pid = me
    while pid in table and pid not in line:
        line.add(pid)
        pid = table[pid][0]
    return line


def launched_process(command: str, table: Table, recorded: set[tuple[Value, ...]], me: int,
                     started: Started = _started, expected: int = 1,
                     which: int = 0) -> list[Value] | None:
    """The process the harness started for this command, as `[pid, started]`.

    A child of something this process descends from, whose arguments carry the
    command. ⛔ Compared without quotes and whitespace, the harness quoting the
    command again on its way into a shell. `None` where none matches, or more than
    `expected`.
    """
    line = _descent(table, me)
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


def _begun_at(listed: str) -> float | None:
    try:
        return float(calendar.timegm(time.strptime(listed, "%a %b %d %H:%M:%S %Y")))
    except ValueError:
        return None


def _harness(table: Table, me: int) -> int:
    pid = table[me][0] if me in table else me
    passed = {me}
    while pid in table and pid not in passed and Path(__file__).name in table[pid][2]:
        passed.add(pid)
        pid = table[pid][0]
    return pid


def begun_since(command: str, table: Table, recorded: set[tuple[Value, ...]], me: int, taken: float,
                started: Started = _started) -> list[list[Value]] | None:
    line, harness = _descent(table, me), _harness(table, me)
    wanted = _unquoted(command)
    found: list[list[Value]] = []
    for pid, (parent, listed, arguments) in table.items():
        carries = wanted in _unquoted(arguments)
        if pid in line or not (carries or parent == harness):
            continue
        one: list[Value] = [pid, started(pid, listed)]
        if tuple(one) in recorded:
            continue
        if carries and parent in line:
            return None
        begun = _begun_at(listed)
        if begun is None or begun >= taken - LISTED_START_SLACK:
            found.append(one)
    return found


def _launches(held: Held, entry: Block, session: str, command: str,
              call: str) -> tuple[Held, int, int]:
    def alike(lease: Block) -> bool:
        return (lease.get("resource") == _resource(entry)
                and (lease.get("project_id") or "") == _whose(entry)
                and lease.get("said") == _call_key(session, command))

    waiting = sorted(((path, lease) for path, lease in held
                      if alike(lease) and lease.get("background")
                      and not lease.get("processes") and "begun_since" not in lease),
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
            since = None if found is not None or read is None else begun_since(
                command, read, recorded, os.getpid() if me is None else me,
                _number(lease.get("taken")), started)
            if since is not None:
                lease["begun_since"] = [*as_list(lease.get("begun_since")), *since]
                lease["space"] = _process_space()
            elif found is None:
                # ⛔ Kept on the lease: a tree's place may cover work that was
                # identified too, and its end is not this one's.
                lease["unidentified"] = True
                missed.append(str(entry.get("name")))
            else:
                lease["processes"] = [*as_list(lease.get("processes")), found]
                lease["space"] = _process_space()
            _rewrite(path, lease)
    return missed


# --- the resources a project states ----------------------------------------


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


def unrecorded_merge(config: Reading, slug: str) -> str:
    """What a merge no approval covers gets in this repository, by § 2's key."""
    return _landing(config, slug, UNRECORDED_MERGE, UNRECORDED_DENY)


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


# --- which way history moves (§ 2, held by § 7) ---------------------------

HISTORY_CITATION = "schema § 7 → Which way a branch's history moves, held at the call"
HISTORY_RULE = "schema § 2 → Which way history moves between an item branch and its base"
LANDING_METHOD = "host.landing.method"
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
TREE_DIR = "branch_model.tree_dir"
TREE_ACT = "tree"
TREE_BRANCH_FLAGS = ("-b", "-B")
HAND_MADE_CITATION = ("schema § 7 → A commit in a worktree made by hand, with no claim recorded "
                      "for it")
HARNESS_TREES = (".claude", "worktrees")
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
            if verb == "worktree" and rest[:1] == ["add"]:
                named = _positionals(rest[1:], {*TREE_BRANCH_FLAGS, "--reason"})
                if named:
                    made = os.path.normpath(os.path.join(here, os.path.expanduser(named[0])))
                    drifts = DETACH in rest or "-d" in rest
                    switched[made] = "" if drifts else (
                        _flag_value(rest, *TREE_BRANCH_FLAGS)
                        or (named[1] if len(named) > 1 else os.path.basename(made)))
                    found.append({"act": TREE_ACT, "dir": made, "branch": switched[made] or None})
                break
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


def _a_made_tree(config: Configuration, tree: str, main: str) -> str | None:
    import _git_refs as refs  # noqa: PLC0415 -- read only for a commit in a linked tree

    tree_dir = config.get(TREE_DIR)
    trees = refs.tree_root(tree_dir, main) if isinstance(tree_dir, str) and tree_dir else None
    if (trees is None or not refs.a_work_tree(tree, main, trees)
            or os.path.realpath(trees) == os.path.realpath(os.path.join(main, *HARNESS_TREES))):
        return None
    return trees


def _takes_no_claim(config: Configuration, directory: str, branch: str | None,
                    git: GitRun) -> bool:
    return bool(branch) and (branch == str(config.get(EXEMPT_DESTINATION) or "")
                             or _held_name(directory, str(branch), config.get(PROTECTED), git))


def _claim_command(config: Configuration, main: str, trees: str) -> str:
    carrier = shlex.quote(str(Path(__file__).resolve().parent / "claim.py"))
    return (f"  python3 {carrier} take --no-item --repo-root {shlex.quote(main)} --skills-root "
            f"{shlex.quote(os.path.abspath(str(config.skills_root)))} --branch <branch> "
            f"--tree {shlex.quote(trees)}/<name>\n")


ISSUE_ROUTE = "A change with an issue is taken through the starting role (`start`). "
VERSION_BASE = ("Where the change belongs on a version's branch, add `--grouping-value \"<the "
                "version>\"` to that command: without it the new worktree is cut from the default")


def hand_made_tree_guard(config: Configuration, directory: str, branch: str | None,
                         git: GitRun) -> Block:
    found = holder.tree_claim(directory, str(config.code_root or ""))
    if found is None or found[2] == holder.CLAIMED:
        return {}
    tree, main, state = found
    trees = _a_made_tree(config, str(tree), str(main))
    if trees is None or _takes_no_claim(config, directory, branch, git):
        return {}
    if state == holder.UNREAD:
        return {"systemMessage": (
            f"Whether a claim is recorded for the worktree {tree} could not be read, so this "
            f"commit was not held ({HAND_MADE_CITATION}).")}
    old, new = shlex.quote(str(tree)), f"{shlex.quote(trees)}/<name>"
    patch = f"{shlex.quote(tempfile.gettempdir())}/<name>.patch"
    return _deny(
        f"This command commits in the worktree {tree}, which was made by hand: no claim is "
        f"recorded for it, so nothing says whose it is ({HAND_MADE_CITATION}). Nothing was "
        f"committed and the edits stay where they are. {ISSUE_ROUTE}A change with no issue is "
        "claimed with this command, which makes a new worktree on a new branch and cannot take "
        "over this one:\n"
        + _claim_command(config, str(main), trees)
        + f"{VERSION_BASE}, and the commands below would carry that branch's own commits in as "
        "edits.\n"
        "Then carry the edits, and any commit already made here, into the new worktree:\n"
        f"  git -C {old} add -A\n"
        f"  git -C {old} diff-index --cached --no-ext-diff --binary --merge-base "
        f"--output={patch} <branch>\n"
        f"  git -C {new} apply --index --whitespace=nowarn {patch}\n"
        "Enter the new worktree and commit there. Remove this one once the new one is seen to "
        "hold the edits.")


def tree_made_here_guard(config: Configuration, directory: str, branch: str | None,
                         made: list[str], git: GitRun) -> Block:
    at = os.path.realpath(directory)
    tree = next((one for one in made if at == one or at.startswith(one + os.sep)), None)
    common = holder.common_dir(str(config.code_root or "")) if tree is not None else None
    if tree is None or common is None or common.name != ".git":
        return {}
    main = str(common.parent)
    trees = _a_made_tree(config, tree, main)
    if trees is None or _takes_no_claim(config, main, branch, git):
        return {}
    return _deny(
        f"This command makes the worktree {tree} by hand and commits in it, with no claim to say "
        f"whose it is ({HAND_MADE_CITATION}). Nothing of it ran. {ISSUE_ROUTE}A change with no "
        "issue is claimed with this command, which makes the worktree:\n"
        + _claim_command(config, main, trees)
        + f"{VERSION_BASE}. Then enter the worktree, and make the edits and the commit there.")


def shared_checkout_guard(config: Configuration, command: str, cwd: str, *,
                          git: GitRun | None = None) -> Block:
    """Refuse a commit, a push or a cut in the shared checkout with no claim, else `{}`.

    A commit in a linked tree is `hand_made_tree_guard`'s, whose answer may be a message alone.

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
    unheld: Block = {}
    made: list[str] = []
    for act, directory, branch, remote in acts:
        if act == TREE_ACT:
            made.append(os.path.realpath(directory))
            continue
        shared = _shared_checkout(directory, root, runner)
        if shared is False:
            answered = (hand_made_tree_guard(config, directory, branch, runner)
                        if act == COMMIT_VERB else {})
            if answered.get("hookSpecificOutput"):
                return answered
            unheld = unheld or answered
            continue
        if shared is None:
            if act != PUSH:
                answered = (tree_made_here_guard(config, directory, branch, made, runner)
                            if act == COMMIT_VERB else {})
                if answered:
                    return answered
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
    return unheld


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
    if answer and answer["verdict"] == APPROVED and answer["answered by"] == AHEAD_BY:
        refused = merge_ahead_unproved(transcript, f"{slug}#{number}", head, answer)
        if refused:
            return _unapproved(config, slug, number, head, mode, asked,
                f"This command merges {slug}#{number} at {head}, and the answer to "
                f"`{MERGE_QUESTION}` recorded last on it rests on an approval given in advance "
                f"that does not allow this merge: {refused} ({AHEAD_CITATION}). ⛔ Two ways past "
                f"it: run `python3 {Path(__file__).resolve().parent}/merge_ahead.py admit` at "
                f"this head, or put the question to the person and record their answer:\n{again}")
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
                        run: HostRunIn | None = None,
                        shown: str | None = None) -> tuple[str | None, str | None]:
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
    jobs, unread = jobs_of_run(slug, str(found.get("databaseId")), root,
                               run if run is not None else _run_host_in)
    if unread:
        return None, unread
    if record.get("job"):
        mine = [j for j in jobs if j.get("name") in (record["job"], shown)]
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
        return _was_cancelled(record, mine[:1]), None
    if not any(_answering(job) for job in jobs):
        return (
            f"the run of {record['mirrored_by']} for this commit executed no step — it was "
            "cancelled, skipped or never started — so it is no answer about this command "
            "rather than an answer of any kind",
            None,
        )
    return _was_cancelled(record, jobs) if found.get("conclusion") == "cancelled" else None, None


def _was_cancelled(record: Block, jobs: list[Block]) -> str | None:
    cut = [job for job in jobs if job.get("conclusion") == "cancelled"
           or any(step["conclusion"] == "cancelled" for step in steps_of([job])[0])]
    if not cut or not none_failed([step for steps in steps_of(jobs) for step in steps]):
        return None
    return (f"the run of {record['mirrored_by']} for this commit was cancelled before it had "
            "concluded, and nothing in it had failed, so it is no answer about this command")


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
    exempt = _never_guarded(config, command, launchers)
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
    import _record_store as record_store  # noqa: PLC0415
    import local_checks  # noqa: PLC0415

    here = [record for record in records if local_checks.left_out(config, record) is None]
    if not here:
        return None
    try:
        root = record_store.top(config.code_root)
        binding = record_store.binding(root, record_store.config_digest(config))
        kept = as_block(local_checks.load_record(
            local_checks.record_path(config, root, binding), binding).get("checks"))
    except (record_store.Unreadable, local_checks.Unreadable, OSError) as error:
        return _held_nothing(f"what this machine has already checked could not be read: {error}")
    for record in here:
        result = as_block(kept.get(local_checks.key_of(record)))
        if result.get("state") == local_checks.PASSED and "reused" in result:
            return _deny(
                f"{REPORT_PREFIX} — {ALREADY_GREEN_HERE}: "
                f"`{_ran(record, command, launchers)}`{_where(record)} passed on this machine at "
                f"{as_text(result.get('reused'))[:12]}, and nothing it read has changed since "
                f"({LOCAL_PASS_CITATION}). Go on: commit and push, or edit first. To run it again "
                f"all the same, `local_checks.py run --check` with the check's name.")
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
    import _record_store as record_store  # noqa: PLC0415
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
                root = record_store.top(directory)
                answer = local_checks.read_at(owner, root, commit, branch,
                                              timeout=ALREADY_RUN_TIMEOUT)
            except (record_store.Unreadable, local_checks.Unreadable, OSError) as error:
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
                f"change does not is answered by the same command's `excuse --check <check>`.")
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
    import _lead_records as lead_records  # noqa: PLC0415

    runner = git if git is not None else _run_git
    reading: lead_records.Reading | None = None
    for push in pushes(command, cwd, git=runner, every_reference=True):
        code, top = runner(push["dir"], ["rev-parse", "--show-toplevel"])
        code_url, url = runner(push["dir"], ["remote", "get-url", push["remote"]])
        own = boundary.toolkit_repository().casefold()
        address = (url if code_url == 0 else push["remote"]).strip().removesuffix(".git").casefold()
        if not (code == 0 and boundary.is_mjolnir(boundary.side_of_root(top))
                or own and address.replace(":", "/").endswith("/" + own)):
            continue
        reading = reading if reading is not None else lead_records.read()
        if reading.unread and not reading.leads:
            return _deny(f"This push is refused. "
                         f"{lead_records.refusal(lead_records.Held(unread=reading.unread), True)}")
        if not reading.leads and not reading.foreign:
            continue
        sources = [source or "HEAD" for source, _branch, _plus in push["updates"]]
        texts = _carried_by(push["dir"], push["remote"], sources, reading, runner) if sources else []
        if texts is None:
            return _deny(
                f"What this push carries could not be read whole, and a figure kept privately from "
                f"another project may be in it, so it is refused unread ({lead_records.CITATION}).")
        why = lead_records.refusal(lead_records.held(texts, reading), True)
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
        if len(runs) >= RUNS_PAGE:
            return UNESTABLISHED, (
                f"the host listed {len(runs)} runs for this commit, the most one listing holds, "
                f"and {record['mirrored_by']} is not among them, so whether it ran is not known"
            )
        return NO_RUN_YET, (
            f"the host has made no run of {record['mirrored_by']} for this commit"
        )
    if record.get("step"):
        return _step_answer(mine[0], record, slug, root, config, host, probe)
    standing, unread = _how_the_run_stands(
        mine[0], record, slug, root, run=host, shown=_shown_job(config, record))
    if unread:
        return UNESTABLISHED, unread
    if standing:
        return NOTHING_HAS_RUN, standing
    operational, why = _operational(config, mine[0], root, run=probe)
    if not operational:
        return UNESTABLISHED, why
    state = mine[0].get("conclusion") or mine[0].get("status") or "unreported"
    return ALREADY_RUN, f"{record['mirrored_by']} reports {state} for this commit"


def _step_answer(found: Block, record: Block, slug: str, root: str, config: Reading,
                 host: HostRunIn | None, probe: ShellRun | None) -> tuple[str, str]:
    named = str(record["mirrored_by"])
    if str(found.get("conclusion") or "") in NOT_OPERATIONAL:
        return NOTHING_HAS_RUN, (
            f"the host reports the run of {named} as {found['conclusion']} for this commit, which "
            "is a fact about where the run was made rather than about this code")
    jobs, unread = jobs_of_run(slug, str(found.get("databaseId")), root,
                               host if host is not None else _run_host_in)
    if unread:
        return UNESTABLISHED, unread
    import host_checks  # noqa: PLC0415 -- read only where a mirrored call names a step

    step, listed = as_text(record["step"]), steps_of(jobs)
    names = (host_checks.checks_in(config, record["workflow"]) if isinstance(config, Config)
             else [step])
    ended = "in progress"
    if not _in_flight(found) or not step_awaited(step, listed):
        read = step_reading(step, names, listed)
        if read["reading"] is None:
            return UNESTABLISHED, f"{read['because']}, for {named}"
        if read["reading"] == host_checks.NEVER_STARTED:
            return NOTHING_HAS_RUN, (f"{read['because']}, so the run answers nothing about "
                                     f"{named}")
        ended = "success" if read["reading"] == host_checks.GREEN else "failure"
    operational, because = _operational(config, found, root, run=probe)
    if not operational:
        return UNESTABLISHED, because
    return ALREADY_RUN, (f"{named} reports {ended} for this commit, in run "
                         f"{found.get('databaseId')}")


def _shown_job(config: Reading, record: Block) -> str | None:
    if not record.get("job") or not isinstance(config, Config):
        return None
    import check_host_checks  # noqa: PLC0415 -- read only where an entry names a job

    return check_host_checks.shown_job_name(
        str(config.code_root), as_text(config.get("host.kind")), as_text(record["workflow"]),
        as_text(record["job"]))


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


def _never_guarded(config: Reading, command: str, launchers: Sequence[Block]) -> str | None:
    return next(
        (entry for entry in as_list(config.get("already_run.never_guard"))
         if isinstance(entry, str) and in_command_position(command, entry, launchers)),
        None,
    )


def background_guard(config: Configuration, command: str, cwd: str | None, *,
                     backgrounded: bool, agent: str) -> Block:
    if backgrounded or agent:
        return {}
    launchers = position.launchers_of(config)
    named = background.owed(command, launchers)
    if not named and _never_guarded(config, command, launchers) is None:
        named = next((f"`{_ran(record, command, launchers)}`, a check the host runs too"
                      for record in config.mirrors() if record.get("runs_normalised")
                      and any(in_command_position(command, form, launchers)
                              for form in _forms(record))
                      and _call_is_in_the_root(config, record, cwd)), "")
    return _deny(background.refusal(named)) if named else {}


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
    if shared.get("hookSpecificOutput"):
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
    waited_on = background_guard(
        loaded, command, str(payload.get("cwd") or "") or None,
        backgrounded=bool(tool_input.get("run_in_background")),
        agent=as_text(payload.get("agent_id")),
    )
    if waited_on:
        return waited_on
    if "git" in command and ("merge" in command or "pull" in command):
        import conflict_watch  # noqa: PLC0415 -- read for this one call alone
        unmerged = conflict_watch.merge_answer(payload, position.launchers_of(loaded))
        if unmerged:
            return unmerged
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
    said = [str(one["systemMessage"]) for one in (shared, answered, held)
            if one.get("systemMessage")]
    return {"systemMessage": " ".join(said)} if said else held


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


def takes_the_local_pass(entry: Block, launchers: Sequence[Block] = ()) -> bool:
    script = Path(__file__).resolve().parent / "local_checks.py"
    return claims(entry, f'python3 "{script}" run --root . --skills-root .', launchers)


def wait_unless_in_conflict(config: Configuration, number: int, *, within: float | None, cwd: str,
                            session: str | None, store: Path | None = None,
                            every: float | None = None) -> tuple[str, int]:
    stated = resources_here(config)
    entry = stated[number - 1] if 1 <= number <= len(stated) else None
    if entry is None or not takes_the_local_pass(entry, position.launchers_of(config)):
        return wait_for(config, number, within=within, cwd=cwd, session=session, store=store)
    import _base_conflict as base_conflict  # noqa: PLC0415 -- read for this one wait alone

    addressed, stop = _standing_in(config, cwd)

    def reads() -> base_conflict.Reading:
        if addressed is None:
            return base_conflict.Reading(base_conflict.UNREAD, stop.strip())
        return base_conflict.read(cwd, protected=addressed.get(PROTECTED))

    try:
        with base_conflict.watching(reads, every=every, told=base_conflict.on_error):
            return wait_for(config, number, within=within, cwd=cwd, session=session, store=store,
                            probe=_run_in_a_group)
    except base_conflict.Conflicts as error:
        where = _place(entry, store if store is not None else store_for(config.skills_root))
        if where is not None and session:
            key = _tree_key(cwd) if entry.get("subject") == "tree" else None
            _ticket_path(entry, where, session).unlink(missing_ok=True)
            _handed_path(entry, where, key, session).unlink(missing_ok=True)
        return (base_conflict.said(error.reading, f"The wait for {entry.get('name')}")
                + " No place is held, and none is kept in line."), base_conflict.ENDED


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
    if args.arm == "wait":
        loaded = _config(args.skills_root)
        if loaded is None:
            print("⛔ Not established: the project's configuration could not be read, so there "
                  "is nothing to wait for.")
            return 2
        report, status = wait_unless_in_conflict(loaded, args.resource, within=args.within,
                                                 cwd=args.cwd, session=args.session)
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
