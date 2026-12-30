#!/usr/bin/env python3
"""GitHub Actions behind the run port: list, read, log, and dispatch by hand.

The one host kind this repository runs on, which is why this implementation
exists first: a port nothing stands on is a port whose holes are nobody's
problem. Every call goes through `gh`, which holds the credential and the host's
base URL, so an enterprise host needs no key here. The configuration arrives
from the port through `bind`; nothing here resolves a project for itself.

What it implements, and the decisions that are this kind's rather than § 29's:

  * **Every operation § 29 states.** None of them is a capability this host
    lacks. ⛔ No count of them is carried: the list is closed and stated once, in
    § 29, and a number here would be wrong the next time it grows.
  * ⛔ **Only the dispatch, the re-run and the cancel write, and that is held rather than
    claimed.** Every
    host call goes through `_host`, which reads off the call itself whether it
    writes and refuses a disagreement with what the operation declared -- so the
    property is about the command and not about a keyword somebody remembered.
    § 29 states it; this is where it can fail.
  * ⛔ **`conclusion` hands the facts to the one reading and keeps none of its
    own.** How many steps the run's jobs executed, whether the host calls it a
    pass, and the id of any run that retired it are read here -- the host's
    vocabulary belongs in this package -- and which of § 2's five readings they
    make is the consumer beside this package's. ⚠️ **The host's conclusion word
    does not leave this file**, for the reason that consumer states rather than
    one restated here.
  * ⛔ **An empty step list is *unavailable* and never zero.** The host returns
    no jobs for a run it has not expanded yet and a job with no step list at all,
    and zero executed steps is § 2's never-started reading -- so reading the
    first as the second would report *the queue ate this run* about a run that
    may have executed every step it has. Those come back with the reading
    withheld and precondition 3 named, which is § 2's rule that a precondition
    which cannot be answered is reported as the step it was.
  * ⛔ **A run that has not concluded is not a reading either.** Asked to wait,
    this kind reads again at `LIST_SECONDS` until the run concludes or the bound
    passes -- the pacing § 29 states as the operation's, with the request budget
    it keeps. ⛔ Never the host client's own watch, which polls every three
    seconds. Asked not to, an unconcluded run comes back with precondition 4
    named; a wait that ran out says so, with the same precondition.
  * ⛔ **A refusal for a rate limit is its own failure, read whatever the exit**:
    `_client` reads it through `throttle.reading` -- the answer's `retry-after`,
    else its reset, else GitHub's floor -- and raises `port.HostThrottled`
    carrying the wait. ⚠️ **The wait lives here and in no role**: `settle`,
    `conclusion` and `await_merge` pause it out inside their own bound, serially,
    and an operation not asked to wait hands it back as the port's throttled
    failure.
  * ⛔ **A merge a person makes is waited for here too**, on the same pacing and
    under a bound of its own. This host says *closed* for a merged change and for
    one closed unmerged alike, so the two are told apart by its merged flag, and
    a body without it is a failed call.
  * ⚠️ **A supersession across events is read only where the project states a
    group.** § 2 makes the omission of `host.runner.supersedes` a statement -- no
    run of this project's retires one made for another event -- so where it is
    absent the successor is the newest run of the same workflow for the same
    commit *and the same event*: an event that runs a workflow again on an
    unmoved head, a body edit or a review, answers what the older run answered.
    Where it is stated, the successor is the newest run of the same workflow for
    the same commit whatever its event, and ⛔ **a group keyed on anything else is
    not readable from the host at all**: the concurrency expression lives in the workflow file and
    the host publishes no *retired by* field. A supersession this misses reads as
    never-started rather than as green, which sends a reader to the queue instead
    of to the successor -- the wrong remedy, and not coverage.
  * ⛔ **A log is returned as a tail with both counts beside it.** A whole run log
    is unbounded and a truncated one that did not say so reads as a whole one, so
    the answer carries how many lines came back and how many there were.
  * ⛔ **And every listing is walked to its end, for that same reason one call
    out.** This host caps a page at `PAGE`, so the three reads that list -- a
    commit's runs, a run's jobs, and the runs of one workflow for one commit --
    each answered with the first page and said nothing about it. ⚠️ **The worse
    of the two measured outcomes is the count rather than the list**: a listing
    cut short reports § 2's precondition 2 unmet for a run that exists, while a
    job list cut short answers precondition **3** with a number that is simply
    wrong -- the one direction `_executed` keeps `None` to avoid. A page shorter
    than the cap ends the walk, and a host that never ends one is a failed call.
  * ⛔ **A dispatch takes a branch or a tag and a listing takes a commit**, which
    is this host's own shape rather than an inconsistency: its dispatch endpoint
    rejects a commit, and precondition 2 asks about a commit and not about
    whatever a branch points at now. Each operation refuses the other's form.
  * ⛔ **A body the host answered with and this reader cannot walk is a failed
    call**, member by member and not only at the envelope. The envelope was
    guarded and the members were not, so an unexpected shape -- a proxy's, an
    enterprise host's, a redirected path's -- reached a role as a raw
    `AttributeError`, which is the traceback this package exists not to hand one.
  * ⛔ **The bound configuration is given back after every operation**, so a
    direct call that bypassed the port is refused in a process that has already
    invoked something. It used to be sticky for the life of the process, which
    made that refusal reachable only before the first call.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
from collections.abc import Callable, Iterable

# The package's parent, appended rather than prepended: this module is imported
# as `runs.github`, so the contract beside it is not otherwise on the path, and
# putting it first would shadow a standard-library name.
_SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SCRIPTS not in sys.path:
    sys.path.append(_SCRIPTS)

import config  # noqa: E402
import host_checks  # noqa: E402
import _base_conflict  # noqa: E402
import _commit_tree  # noqa: E402
import _exclusive  # noqa: E402
import _host_reads  # noqa: E402
import _port_contract as port  # noqa: E402
import throttle  # noqa: E402

KIND = "github"

# What this host calls a pass. ⛔ The one conclusion word read here and the one
# that may be: § 2 has a caller read *whether the host calls it a pass* off the
# host, and every other word -- `cancelled` above all -- is excluded on purpose,
# since one of them arrives on two different readings.
PASSED = "success"

# A step the host reports as not having executed. A skipped step ran nothing, so
# it is not part of the count § 2's precondition 3 asks for.
SKIPPED = "skipped"
CANCELLED = "cancelled"

# What this host's status word says about a step that carries no conclusion: one
# that is running has executed, and one still queued has not. ⛔ Read because the
# conclusion alone counted a run cut off mid-step as having executed nothing,
# which is the never-started reading about a run that reached a runner.
STARTED = {"in_progress"}

# A commit, as this host's run listing is keyed on it. ⛔ Full length and nothing
# shorter: the listing filter takes a whole object name, and an abbreviated one
# comes back as a listing with nothing in it -- which reads exactly like a commit
# the host made no run for.
COMMIT = re.compile(r"^[0-9a-f]{40}$")

# Which of this client's calls write on the host, as the subcommand pair that
# stands at the head of one, and which request methods read. ⛔ The host's own
# vocabulary, which is what this package exists to be the one place for -- and
# what `_writes` below holds a caller's declaration against.
WRITING_CALLS = {
    ("workflow", "run"),
    ("run", "rerun"),
    ("run", "cancel"),
    ("run", "delete"),
}
READ_METHODS = {"GET", "HEAD"}

# One word of a go, and of a thing a go has to name. ⛔ The characters a ref, a
# workflow name and an input value are **made of**, so everything else is a
# separator: a slashed ref and a dotted version are one token each, while the
# prose around them is not part of any of them.
TOKEN = re.compile(r"[A-Za-z0-9_./-]+")

# How many entries this host puts in one page of a listing, and how many pages
# are walked before the walk gives up. ⛔ The cap is the host's and the backstop is
# this kind's: a listing is walked to its end because the first page answers
# *every run for this commit* with the first hundred, and the walk stops
# somewhere because a host answering full pages forever is a call that does not
# come back rather than a listing.
PAGE = 100
PAGES = 50

# How much of a log comes back by default, and ⚠️ **a tail rather than a head**:
# what a reader of a failed run needs is where it stopped. The number is this
# kind's own and is reported beside every answer, so a caller never has to know
# it to tell a cut log from a whole one.
LOG_LINES = 200

# The two bounds: one call's timeout, and how long one wait may hold before it
# says it ran out. ⛔ The wait's is its own, long one: the window from a push to
# the last conclusion can run to many minutes, and the ordinary one would turn every wait into a timeout.
CALL_SECONDS = 30
WATCH_SECONDS = 1800

# What a caller writes to ask for the wait. Text rather than a flag, because every
# argument reaching an operation through the port's own invocation is text.
YES = ("yes", "true", "1", "wait")

# The words this host's change view says a merge state in, ⛔ read here and never
# carried out of this file: what leaves is one of § 2's merge readings. A
# conflict is said twice -- once on the mergeability field and once on the state
# word -- and either one is the conflict; a state not yet computed is said as the
# same word on either.
CONFLICTING = {("mergeable", "CONFLICTING"), ("mergeStateStatus", "DIRTY")}
UNCOMPUTED = {("mergeable", "UNKNOWN"), ("mergeStateStatus", "UNKNOWN")}

# The state word of a change this host still computes a merge state for. ⚠️
# Measured on this repository: a merged change answers the uncomputed word on both
# fields for ever, so read without this a merged or closed change would be handed
# back as *read again* however many times it was read.
OPEN = "OPEN"

# How many times one `merge_state` reads a state the host has not computed yet.
# ⚠️ Back to back and with no sleep between them: this host has no blocking client
# for a merge state, and a read is what starts its computation, so a second read a
# round trip later is the host's own first answer rather than a poll of a state
# that moves on its own. A state still uncomputed after these is handed back as
# `uncomputed` -- read again, never clean and never conflicting.
MERGE_READS = 5

# A change, as this host numbers one.
CHANGE = re.compile(r"^[1-9][0-9]*$")

# The event a change's own runs are made on, and the type a caller names it by.
# ⚠️ The host's own vocabulary, and the event § 2's triggers are matched against
# for a change -- the ref being the change's base.
CHANGE_EVENT = "pull_request"

# How long a wait holds between two reads of the host, in `settle`, `conclusion`
# and `await_merge` alike. ⛔ **Every wait in this package is paced here, and none
# blocks in the host's own client**: `gh run watch` polls at its own default of
# three seconds, so a watch spent twenty or more requests a minute on one run,
# every session on the machine spending the one account's limits together
# (issue 695). A pass read at this interval is one serial read on a fixed
# schedule, which is what the host's own guidance asks of a client that polls.
# ⚠️ The window between a push and the host creating a run can run to many
# minutes, so a wait is minutes of passes either way, and a run
# concluding is seen at most this long after it did.
LIST_SECONDS = 30

# What a wait ends on where the host's refusal for a rate limit outlasts its
# bound, and the key a run's watch holds its doubling wait under. ⛔ A reading of its own and
# never `timed_out`: the runs were not waited on to the bound, the host refused
# to be asked.
THROTTLED = "throttled"

# How long `await_merge` waits for a person, and how many failed reads in a row
# end it. ⛔ **The bound sits under two hours**: that is the most a harness was
# documented to allow a background command in a session nobody attends, so a
# longer wait would be cut off there instead of saying how it ended. The count of
# failures is this kind's own choice: no client library read for it states one.
MERGE_SECONDS = 6600
MERGE_FAILURES = 5

# The commit's runs, each with its jobs and their steps, in one query per page
# of suites. ⛔ **A fixed document and the only one this package sends to the
# query interface**: `_writes` places a query-interface call as a read only where
# its document is this text, since nothing else about such a call says whether
# it reads. ⚠️ The jobs and steps are paged at a size a single workflow rarely
# exceeds, and a suite whose jobs or steps run past it is counted through the
# run's own job listing instead -- one request for that run, never a count of
# the part that came back. ⛔ **Fifteen suites a page, because the host's time
# grows with the steps on a page and it answers HTTP 502 past its limit**:
# measured on this repository against a 59-run commit, a page of fifty took 5 to
# 7 seconds and two waits each ended on a 502 under load, while a page of fifteen
# took 1.4 to 2.6.
SUITES_QUERY = (
    "query($owner: String!, $name: String!, $oid: GitObjectID!, $after: String) {"
    " repository(owner: $owner, name: $name) { object(oid: $oid) { ... on Commit {"
    " checkSuites(first: 15, after: $after) {"
    " pageInfo { hasNextPage endCursor }"
    " nodes { status conclusion"
    " workflowRun { databaseId createdAt event workflow { databaseId name } }"
    " checkRuns(first: 20, filterBy: {checkType: LATEST}) {"
    " pageInfo { hasNextPage }"
    " nodes { conclusion annotations(first: 10) { pageInfo { hasNextPage }"
    " nodes { message } }"
    " steps(first: 50) { pageInfo { hasNextPage }"
    " nodes { name status conclusion startedAt } } }"
    " } } } } } } }"
)

# The commit's runs with their status and conclusion and nothing else, read by a
# wait on each pass. ⛔ **The steps are what make `SUITES_QUERY` heavy**, and a
# pass asks only whether every reached run exists and has concluded, so it
# carries no job and no step and takes a hundred suites a page -- one request a
# pass for a commit of up to a hundred runs. The readings are taken once, from
# `SUITES_QUERY`, when the wait ends.
STATES_QUERY = (
    "query($owner: String!, $name: String!, $oid: GitObjectID!, $after: String) {"
    " repository(owner: $owner, name: $name) { object(oid: $oid) { ... on Commit {"
    " checkSuites(first: 100, after: $after) {"
    " pageInfo { hasNextPage endCursor }"
    " nodes { status conclusion"
    " workflowRun { databaseId createdAt event workflow { databaseId name } }"
    " } } } } } }"
)
READ_QUERIES = frozenset((SUITES_QUERY, STATES_QUERY))

# The suite status that says a run has concluded, in this host's query words.
COMPLETED = "completed"

# The clock and the pause `settle` reads, as names this module's own suite can
# replace. ⛔ A seam rather than a convenience: a suite that could not stand in
# for them would either sleep for real or assert nothing about the wait.
CLOCK: object = None
PAUSE: object = None
PLACE: Callable[[str], _commit_tree.Place | None] | None = None
CONFLICT: Callable[[_commit_tree.Place, str], _base_conflict.Reading] | None = None
CARRIES: Callable[[str, str, str], bool] = _commit_tree.carries

# The configuration the port last handed down, and the only place one comes from.
# ⛔ Never resolved here, and never from the working directory: which repository's
# runs these are is `host.repo`'s to say (§ 2), and a process serving more than
# one project would otherwise pin every later call to the first one's repository.
_bound: config.Config | None = None

# The transport, as a name this module's own suite can replace. ⛔ A seam rather
# than a convenience: every operation here makes a host call, so a suite that
# could not stand in for one would either assert nothing or dispatch a real run
# against whatever this repository configures.
TRANSPORT: object = None


def bind(configuration: config.Config) -> None:
    """Take the configuration for the operation about to run.

    `Port.invoke` calls this before every operation, so it is per call rather
    than per process and switching projects needs no reset.
    """
    global _bound
    _bound = configuration


def _through_the_port(operation: object) -> object:
    """One operation, with the bound configuration given back afterwards.

    ⛔ **Given back, so that a direct call is refused in a process that has
    already invoked something.** `bind` is per call, but the value it set used to
    outlive the call: measured, one legitimate invocation left the configuration
    sticky for the life of the process, so a later direct call answered -- about
    whichever project happened to be last. The refusal that exists for that case
    was reachable only in a process that had never invoked anything.
    """
    if not callable(operation):
        raise TypeError(f"{operation!r} is not an operation")

    def performed(*args: object, **kwargs: object) -> object:
        global _bound
        try:
            result: object = operation(*args, **kwargs)
            return result
        finally:
            _bound = None

    name: object = getattr(operation, "__name__", None)
    doc: object = getattr(operation, "__doc__", None)
    if isinstance(name, str):
        performed.__name__ = name
    performed.__doc__ = doc if isinstance(doc, str) else None
    return performed


def _body(answer: object, key: str, what: str) -> config.Block:
    """A host body this reader can walk, or a failed call saying it could not.

    ⛔ Every member read below goes through this or its own `isinstance`: the
    envelope was guarded and the members were not, so a body the host answered
    200 with in an unexpected shape -- a proxy's, an enterprise host's, a
    redirected path's -- reached a role as a raw `AttributeError`. That is the
    traceback this package refuses to hand a role, and `Port.invoke` converts
    only `HostUnavailable`.
    """
    if not isinstance(answer, dict):
        raise port.HostUnavailable(
            f"{what} came back as something other than a body this reader can "
            f"walk, so {key} is unestablished"
        )
    pairs: dict[str, object] = answer
    return {name: config.as_value(member) for name, member in pairs.items()}


# The directory this module sits in, which is the whole of what declares which
# port it answers for -- the sibling packages' rule, for the reason they state.
_PACKAGE = os.path.basename(os.path.dirname(os.path.abspath(__file__)))


def _spec() -> port.PortSpec:
    """This port's declaration, resolved by the directory this module sits in."""
    for spec in port.surface_ports().values():
        if spec.package == _PACKAGE:
            return spec
    raise config.ConfigError(
        f"{_PACKAGE}/{os.path.basename(__file__)}",
        "sits in a package no `# port:` marker names, so which port it answers "
        "for cannot be resolved. A module's own directory is what declares that "
        "(§ 26), and no port on the surface is read out of this one.",
    )


def _operations() -> str:
    """The key a refusal about a *call* names: this port's operation list.

    ⛔ Never a key the surface does not declare. A `ConfigError`'s key is
    contractually the thing to go and edit, and what is wrong when a caller hands
    over a branch where a commit belongs is the call.
    """
    return f"{_spec().prefix}.operations"


def _configuration() -> config.Config:
    if _bound is None:
        raise config.ConfigError(
            _spec().name,
            "was asked for an operation before the port bound a configuration to "
            "it. Every operation is reached through `Port.invoke`, which binds "
            "first; a direct call bypasses the one place the project is stated.",
        )
    return _bound


def _repo() -> str:
    """The repository the bound configuration addresses.

    The surface marks `host.repo` `# required`, so a configuration that reached
    here states one; what this refuses is the shape, which nothing else checks.
    """
    repo = _configuration().get("host.repo")
    if not isinstance(repo, str) or repo.count("/") != 1:
        raise config.ConfigError(
            "host.repo",
            f"is {repo!r}, which is not `owner/name`. Every call here addresses "
            "the repository by that pair, so a URL or a bare name has no reading "
            "this host could act on.",
        )
    return repo


def _client(
    args: list[str], *, parse: bool, timeout: int, tolerate_exit: bool, writes: bool
) -> object:
    """The real transport: one `gh` call, every failure the contract's own.

    ⛔ `port.HostUnavailable` rather than a class of this module's: the port turns
    it into a `failed` outcome, and a role must be able to tell a broken call from
    a missing capability without knowing which host answered. The command is in
    every message, so a failure is reproducible by hand.

    ⚠️ `writes` is taken and not read here. It is declared at the call so that
    something can hold § 29's read-only property, and the transport the suite
    stands in for is what reads it; branching on it here would make the real
    client the second reader of a fact the call already states.
    """
    shown = "gh " + " ".join(args)
    # ⛔ Every `api` call asks for the response's headers, which is where the
    # host states how long a refusal for a rate limit lasts; the subcommands
    # print none, and their refusal is read off the text alone.
    included = args[:1] == ["api"]
    sent = ["api", "--include", *args[1:]] if included else args
    try:
        done = subprocess.run(
            ["gh"] + sent, capture_output=True, text=True, timeout=timeout
        )
    except FileNotFoundError:
        raise port.HostUnavailable(
            f"`gh` is not on PATH, so `{shown}` could not run"
        ) from None
    except subprocess.TimeoutExpired:
        raise port.HostUnavailable(f"`{shown}` timed out after {timeout}s") from None
    if done.returncode != 0:
        # ⛔ Read before `tolerate_exit` is: a watch the host refused for a rate
        # limit returns at once, and read as a watch that ended it sends the
        # caller straight back to the host. A failed run's watch names no limit
        # and still reads as ended.
        port.refuse_a_throttle(shown, done.stdout, done.stderr)
        if not tolerate_exit:
            raise port.HostUnavailable(
                f"`{shown}` failed: {done.stderr.strip() or 'no stderr'}"
            )
    printed = throttle.body_of(done.stdout) if included else done.stdout
    if not parse:
        return printed
    if not printed.strip():
        raise port.HostUnavailable(
            f"`{shown}` answered with nothing where a body was expected"
        )
    try:
        loaded: object = json.loads(printed)
    except ValueError:
        raise port.HostUnavailable(
            f"`{shown}` answered with something that is not a body this reader "
            "can parse"
        ) from None
    answer = config.as_value(loaded)
    # ⚠️ The query interface can answer a rate limit with a success status and
    # the limit in its `errors`, so a body carrying errors is read for one too.
    if isinstance(answer, dict) and answer.get("errors"):
        port.refuse_a_throttle(shown, "", _error_lines(answer))
    return answer


def _error_lines(answer: config.Block) -> str:
    """The query interface's own error messages and types, one to a line: never the data beside them."""
    lines: list[str] = []
    for error in config.as_blocks(answer.get("errors")):
        lines.append(" ".join(config.as_text(error.get(key)) for key in ("type", "message")))
    return "\n".join(lines)


def _writes(args: list[str]) -> bool | None:
    """Whether this call writes, read off the call itself, or `None` for neither.

    ⛔ **Derived and then compared against what the caller declared**, rather
    than taken on the caller's word. A flag defaulting to *this is a read* is a
    property held against an author who remembers to mark their own write, which
    is not a property at all: measured, a `run rerun` and an `api --method
    DELETE` added to a read were recorded as reads and the read-only assertion
    stayed green.

    ⛔ **`None` is *this call cannot be classified*, and the one call in that
    state is the query interface's**: a mutation and a query reach it through the
    same subcommand and the same request method, so nothing in the call says
    which it is. Read as a read it would be the hole this derivation exists to
    close; read as a write it would make every future query declare one. So it
    is refused where it is made, which is the direction § 7's table puts an
    unestablished fact for an act that cannot be undone.

    ⚠️ **Except a document this module states**: a query-interface call whose
    document is one of `READ_QUERIES` is a read, placed by the document's
    identity rather than by parsing it, so no other text reaches that arm.
    """
    words = [word for word in args if word]
    if not words:
        return False
    if words[:2] == ["api", "graphql"]:
        documents = [
            word.partition("=")[2] for word in words if word.startswith("query=")
        ]
        if len(documents) == 1 and documents[0] in READ_QUERIES:
            return False
        return None
    if words[0] == "api":
        method = ""
        for index, word in enumerate(words):
            if word == "--method" and index + 1 < len(words):
                method = words[index + 1].upper()
            elif word.startswith("--method="):
                method = word.partition("=")[2].upper()
            elif word in ("-X",) and index + 1 < len(words):
                method = words[index + 1].upper()
        return bool(method) and method not in READ_METHODS
    return tuple(words[:2]) in WRITING_CALLS


def _host(
    args: list[str],
    *,
    writes: bool = False,
    parse: bool = True,
    timeout: int = CALL_SECONDS,
    tolerate_exit: bool = False,
) -> object:
    """One host call, holding what it writes to what the call itself says.

    ⛔ `writes` is what makes § 29's read-only property checkable rather than
    claimed, and ⛔ **it is checked here against the call** rather than carried:
    the reads must never pass it and must never make a call that writes, and a
    disagreement between the two is this module's own mistake and is refused
    before the call goes out.
    """
    derived = _writes(args)
    if derived is None:
        raise config.ConfigError(
            f"{_operations()}",
            f"was about to run `gh {' '.join(args)}`, which this reader cannot "
            "classify as a read or a write: a mutation and a query reach the "
            "query interface through the same subcommand and the same request "
            "method. § 29 states which operations write on the host and every other as read-only, "
            "and a call nothing can place on that line is refused where it is "
            "made rather than assumed to be the harmless one.",
        )
    if derived != writes:
        raise config.ConfigError(
            f"{_operations()}",
            f"was about to run `gh {' '.join(args)}`, which "
            + ("writes on the host" if derived else "is a read")
            + ", declared as "
            + ("a write" if writes else "a read")
            + ". § 29 states which operations write on the host and every other as read-only, so "
            "the two have to agree: a read that writes is a defect here and a "
            "write declared as a read is the property going unheld.",
        )
    transport: object = TRANSPORT if TRANSPORT is not None else _client
    if not callable(transport):
        raise TypeError(f"{transport!r} is not a transport")
    answered: object = transport(
        args,
        parse=parse,
        timeout=timeout,
        tolerate_exit=tolerate_exit,
        writes=writes,
    )
    return answered


def _paged(path: str, key: str, what: str, unestablished: str) -> list[config.Value] | None:
    """Every entry of a paginated listing, or `None` where the key is not a list.

    ⛔ **Walked to its end rather than read off the first page.** This host caps a
    page, so one call answers *every run the host made for this commit* with the
    first hundred and nothing in the answer says which it was -- the same defect
    `log` beside it refuses to commit, a listing returned in part and reported as
    a listing reading as the whole of it. ⚠️ **Measured on this port before the
    walk existed**: a commit the host stated 137 runs for came back as 100 with
    three keys and no count beside them, and a run of 150 jobs counted 200
    executed steps where there were 300 -- which is § 2's precondition 3 answered
    **wrongly** rather than withheld, the one direction `_executed` reserves `None`
    to avoid. ⚠️ The second is the reachable one: a matrix expands to a job per
    combination, so one workflow exceeds a page without a repository being large.

    ⛔ **A short page ends the walk and the backstop is a failed call**, never a
    listing reported whole: a reader that stopped at the host's own cap and said
    nothing is what this walk replaces, so stopping at a cap of its own and
    saying nothing would reinstate it one page further out.

    ⚠️ **`total_count` is deliberately not the test.** The host states it beside
    every page and it moves while the walk runs -- a run created between page one
    and page two changes it -- so holding the collected count against it would
    make a correct walk fail on a busy repository. A page shorter than the cap is
    the host's own statement that there is no page after it.
    """
    collected: list[config.Value] = []
    joiner = "&" if "?" in path else "?"
    for page in range(1, PAGES + 1):
        answer = _body(
            _host(["api", f"{path}{joiner}per_page={PAGE}&page={page}"]),
            unestablished,
            what,
        )
        listed = answer.get(key)
        if not isinstance(listed, list):
            return None
        collected += listed
        if len(listed) < PAGE:
            return collected
    raise port.HostUnavailable(
        f"{what} answered a full page of {PAGE} for {PAGES} pages running, so "
        f"{unestablished} is unestablished. The walk stops rather than following "
        "a host that does not end a listing, and stopping is reported rather "
        "than the pages that did come back being reported as all of them"
    )


# --- the operations ---------------------------------------------------------
#
# Each takes what a role already has and returns what a role can carry onward.
# None of them reads a capability: being here *is* the declaration (§ 3).


def _change(change: str, operation: str) -> str:
    """A change number this host addresses, or the refusal naming the operation."""
    number = str(change).strip().lstrip("#")
    if not CHANGE.match(number):
        raise config.ConfigError(
            f"{_operations()}.{operation}",
            f"was given {change!r} as a change, which is not a number this host "
            "addresses a pull request by. A merge state belongs to one change, "
            "and a branch or a blank would address whichever change the host "
            "picked (§ 2).",
        )
    return number


def _merge_reading(repo: str, number: str, commit: str = "") -> config.Block:
    """One change's merge state, as one of § 2's merge readings.

    ⛔ Conflicting outranks uncomputed: either field naming the conflict is the
    conflict, since a change the host already knows conflicts makes no run
    whatever the other field has not yet caught up on.

    ⛔ **Given the commit a caller is about to list, a view of another head is
    read again**, and one still describing another head after `MERGE_READS`
    reads is `uncomputed`: the host has not yet said anything about the commit
    asked about. Right after a push the view lags the branch, and a *not
    conflicting* read off the head before it would stamp a listing of the new
    commit with a state nobody computed for it.
    """
    what = f"the merge state of change `{number}` in `{repo}`"
    view: config.Block = {}
    for _ in range(MERGE_READS):
        view = _body(
            _host([
                "pr", "view", number, "--repo", repo,
                "--json", "state,mergeable,mergeStateStatus,headRefOid,url",
            ]),
            "whether this change conflicts with its base",
            what,
        )
        head = view.get("headRefOid")
        open_word = str(view.get("state") or "").upper()
        if not open_word:
            raise port.HostUnavailable(
                f"{what} came back without the change's state in it, so whether "
                "the host still computes a merge state for it is unestablished"
            )
        if open_word != OPEN:
            return {"merge_state": "not_open", "head": head, "url": _address(view)}
        said = {
            (field, str(view.get(field) or "").upper())
            for field in ("mergeable", "mergeStateStatus")
        }
        if not all(word for _field, word in said):
            # ⛔ A view stating neither word is a body this reader cannot walk,
            # never a clean change: an absent word read as *no conflict* is the
            # absence of signal § 2 refuses as an answer.
            raise port.HostUnavailable(
                f"{what} came back without the host's merge words in it, so "
                "whether this change conflicts with its base is unestablished"
            )
        if commit and head != commit:
            continue
        if said & CONFLICTING:
            return {"merge_state": "conflicting", "head": head, "url": _address(view)}
        if not said & UNCOMPUTED:
            return {"merge_state": "not_conflicting", "head": head, "url": _address(view)}
    return {
        "merge_state": "uncomputed", "head": view.get("headRefOid"), "url": _address(view),
    }


def _address(view: config.Block) -> str | None:
    """The change's page on the host, as the host states it, `None` where it states none.

    ⛔ **Read and never composed** (§ The loop → The merge ask is the default): a
    URL assembled from the slug and the number names a page whether or not the
    host serves one there, and an ask carrying it reads as one the host
    confirmed. A view stating no address hands back `None`, which the asking role
    reports as unread rather than filling in.
    """
    url = view.get("url")
    return url if isinstance(url, str) and url.strip() else None


# What a caller is told beside a merge reading that is not *not conflicting*.
# ⛔ Each is the reading itself and its remedy, never *no run* and never
# precondition 2.
UNANSWERED = {
    "conflicting": (
        "the change conflicts with its base, so the host makes no run of the "
        "change's own event for its head. ⛔ An empty listing here is the "
        "conflict, never precondition 2 unanswered and never nothing to wait "
        "for: resolve the conflicts on the change's branch, push, and read the "
        "merge state again (§ 2). A run that is listed came from another trigger."
    ),
    "uncomputed": (
        f"the host had not computed whether the change conflicts at the commit "
        f"asked about after {MERGE_READS} reads. ⛔ Neither clean nor "
        "conflicting, and an empty listing here is not yet precondition 2: read "
        "the merge state again (§ 2)."
    ),
    "not_open": (
        "the change is merged or closed, so the host computes no merge state for "
        "it. ⛔ Not a reading to read again, and no wait is about it (§ 2)."
    ),
}


def merge_state(change: str) -> config.Block:
    """Whether one change conflicts with its base, read before any run is.

    ⛔ **The first read of every wait on a change's runs** (§ 2): a conflicting
    change gets no run of its own event for its head, so a listing comes back
    empty and a wait has nothing it can ever end on. The readings are § 2's and
    the host's words stay here; `uncomputed` is read again and never taken for
    clean or conflicting, and `not_open` is a merged or closed change the host
    computes nothing for.
    """
    repo = _repo()
    number = _change(change, "merge_state")
    reading = _merge_reading(repo, number)
    answer: config.Block = {"repo": repo, "change": number, **reading}
    unanswered = UNANSWERED.get(str(reading["merge_state"]))
    if unanswered:
        answer["unanswered"] = unanswered
    return answer


def _merge_beside(change: str, operation: str, commit: str = "") -> config.Block:
    """The merge reading a listing or a wait carries, empty where no change was given."""
    if not str(change).strip():
        return {}
    number = _change(change, operation)
    reading = _merge_reading(_repo(), number, commit)
    beside: config.Block = {"change": number, **reading}
    unanswered = UNANSWERED.get(str(reading["merge_state"]))
    if unanswered:
        beside["unanswered"] = unanswered
    return beside


def runs_for_ref(ref: str, change: str = "") -> config.Block:
    """Every run the host made for one commit.

    ⛔ Keyed on the commit and never on a branch (§ 29): a branch names whatever
    is newest when it is read, and § 2's precondition 2 asks whether a run exists
    for *this* commit.

    ⚠️ An empty list is an answer and not an absence. The capability is present,
    so what it means -- precondition 2 unmet, which on this host is most often a
    conflicted change producing no run at all -- is the caller's reading.

    ⚠️ **A commit this host does not have comes back the same way**, measured: the
    listing filter simply matches nothing, so an unpushed or unknown object name
    is indistinguishable here from a commit the host made no run for. ⛔ That is
    § 2's precondition **1** rather than a reading this operation can supply --
    nothing committed is unpushed, asked before precondition 2 and by the role --
    and telling the two apart would cost a second call to establish a fact the
    caller already had to have.

    ⛔ **Given the change, its merge state at this commit is read first and
    carried beside the listing** (§ 2), with what an empty listing means under
    it. Nothing is withheld: a run another trigger made for a conflicting head
    exists and is listed, and a conflicting change's empty list is reported as
    the conflict rather than as precondition 2 unmet.
    """
    commit = str(ref).strip()
    if not COMMIT.match(commit):
        raise config.ConfigError(
            f"{_operations()}.runs_for_ref",
            f"was given {ref!r}, which is not a commit this host's run listing is "
            "keyed on: a full 40-character object name. A branch names whatever "
            "is newest at the moment it is read, and an abbreviated name comes "
            "back as a listing with nothing in it -- which reads exactly like a "
            "commit the host made no run for (§ 29).",
        )
    repo = _repo()
    beside = _merge_beside(change, "runs_for_ref", commit)
    what = f"the run listing for `{commit}` in `{repo}`"
    found = _paged(
        f"repos/{repo}/actions/runs?head_sha={commit}",
        "workflow_runs",
        what,
        "which runs exist for this commit",
    )
    if found is None:
        raise port.HostUnavailable(
            f"{what} came back without a run list in it, so which runs exist for "
            "this commit is unestablished"
        )
    # ⛔ Every entry walked rather than the envelope alone. A listed run with no
    # id and no workflow name came back as an answer -- and the name is the key
    # § 2's `checks` is read by, so a `None` there matches nothing while reading
    # as a run that exists.
    listed: list[config.Block] = []
    for run in found:
        if not isinstance(run, dict) or not run.get("id") or not run.get("name"):
            raise port.HostUnavailable(
                f"{what} lists a run the host named or numbered nothing for, so "
                "which runs exist for this commit is unestablished"
            )
        listed.append(run)
    return {
        "repo": repo,
        "commit": commit,
        **beside,
        "runs": [
            {
                # The workflow's **name**, which is the key § 2's `checks` is read
                # by -- never the file path or the job's name.
                "workflow": run.get("name"),
                # ⚠️ As text, which is the form every other operation's answer
                # carries a run in: a consumer comparing an id from the listing
                # against one from a reading would otherwise never match.
                "run": str(run.get("id")),
                "attempt": run.get("run_attempt"),
                "created_at": run.get("created_at"),
                "event": run.get("event"),
            }
            for run in listed
        ],
    }


def conclusion(run: str, wait: str = "no", change: str = "") -> config.Block:
    """Which of § 2's five readings one run concluded in.

    The three facts are read here and the reading is the consumer's, so that the
    turning of one into the other happens once for every caller (§ 29).

    ⛔ Two answers withhold the reading rather than inventing one, each naming the
    precondition it could not answer: a run the host has not concluded, where the
    caller did not ask to wait, and a step count the host does not state.

    ⛔ **Asked to wait, the run is read again every `LIST_SECONDS` until it
    concludes or `WATCH_SECONDS` pass** -- one request a pass, never the host
    client's own watch, which polls every three seconds (issue 695). A wait that
    ran out says `timed_out` with precondition 4 unanswered, and never tells the
    caller to ask for the wait they just asked for.

    ⚠️ **What this answers about is the run, and the host keeps a second record
    that lags it.** Measured on this repository: a run reported `completed` with
    its conclusion set while the job behind it was still `in_progress` with no
    conclusion of its own, and the pull request's own check view -- which reads
    that second record -- showed the check pending for the same commit at the
    same moment. ⛔ **Neither record is wrong and this operation does not
    reconcile them**: § 2's preconditions are about a run, so a run is what is
    read, and whether a *change* may merge is the host's own merge state, which
    the finishing role reads separately. A consumer told green here and refused
    by the host is meeting that lag rather than a disagreement about the run.

    ⛔ **Given the change and asked to wait, its merge state is read before the
    wait** (§ 2), and anything but *not conflicting* is handed back with the
    reading withheld and nothing watched: a wait on a conflicting change's runs
    is a wait on runs the host never makes for its head. ⚠️ Not asked to wait,
    the run is read as it stands, whatever the change's state -- a run that
    exists has an answer to read.
    """
    identifier = str(run).strip()
    if not identifier:
        raise config.ConfigError(
            f"{_operations()}.conclusion",
            "was given no run to read. A reading is about one run, and a blank "
            "identifier would address the repository's newest -- an answer about "
            "a commit nobody asked about.",
        )
    repo = _repo()
    waited = str(wait).strip().lower() in YES
    if waited:
        beside = _merge_beside(change, "conclusion")
        if beside and beside.get("merge_state") != "not_conflicting":
            return {"repo": repo, "run": identifier, "reading": None, **beside,
                    **(_cancelled_with(repo, identifier)
                       if beside.get("merge_state") == "conflicting" else {})}
    deadline = _clock() + WATCH_SECONDS
    backoff = throttle.Backoff()
    place: _commit_tree.Place | None = None
    placed = False
    unread: config.Block = {}
    while True:
        try:
            record = _body(
                _host(["api", f"repos/{repo}/actions/runs/{identifier}"]),
                f"how run `{identifier}` concluded",
                f"the record of run `{identifier}` in `{repo}`",
            )
        except port.HostThrottled as refused:
            # ⛔ A refusal for a rate limit is paused out inside the bound, no call
            # made meanwhile; not asked to wait, or a wait past the bound, it is
            # the port's throttled failure carrying the wait.
            paused = backoff.wait(THROTTLED, throttle.Throttle(refused.wait, refused.source, ""))
            if not waited or _clock() + paused >= deadline:
                raise port.HostThrottled(str(refused), paused, refused.source) from None
            _pause(paused)
            continue
        backoff.clear(THROTTLED)
        # ⛔ One read of the run a pass, at `LIST_SECONDS`, and never the
        # client's own watch: that one polls every three seconds (issue 695).
        if not waited or record.get("conclusion") or _clock() >= deadline:
            break
        commit = config.as_text(record.get("head_sha"))
        if not placed:
            place, placed = (_placed(commit, unread) if record.get("name") in _stoppable()
                             else (None, True))
        ended = _ended_on_a_conflict(place, commit, unread)
        if ended:
            return {"repo": repo, "run": identifier, "workflow": record.get("name"),
                    "commit": commit, "reading": None, **ended}
        _pause(LIST_SECONDS)
    workflow = record.get("name")
    read: config.Block = {
        "repo": repo,
        "run": identifier,
        "workflow": workflow,
        "commit": record.get("head_sha"),
        **unread,
    }
    if not record.get("conclusion"):
        if waited:
            # ⛔ A wait that ran out is said as that, and never as an invitation
            # to ask for the wait the caller just asked for.
            return dict(
                read,
                reading=None,
                timed_out=True,
                unanswered=(
                    f"the wait ran out after {WATCH_SECONDS}s with the run still not "
                    "concluded, so § 2's precondition 4 is unanswered. ⛔ Not a "
                    "failing check and not green: the run is still going on the host."
                ),
            )
        return dict(
            read,
            reading=None,
            unanswered=(
                "the host has not concluded this run, so § 2's precondition 4 is "
                "unanswered. ⛔ Not a failing check and not green: ask for the "
                f"wait, which reads the run again every {LIST_SECONDS}s until it "
                "concludes."
            ),
        )
    jobs = _run_jobs(repo, identifier)
    steps = _executed(jobs)
    left_out = _left_out_of(repo, str(change).strip(), record)
    if left_out:
        read["left_out"] = [*left_out]
    away = [config.as_text(one["step"]) for one in left_out]
    if steps is None:
        return dict(read, **_with_checks(workflow, jobs, {
            "reading": None,
            "unanswered": (
                "the host states no step list for this run, so how many steps its "
                "jobs executed is unestablished and § 2's precondition 3 is "
                "unanswered. ⛔ Never read as zero steps, which is the "
                "never-started reading and would report the queue about a run "
                "that may have executed everything it has."
            ),
        }, away))
    reading = host_checks.conclusion(
        steps,
        record.get("conclusion") == PASSED,
        _superseded_by(repo, record),
        _host_reads.was_stopped(jobs),
    )
    return dict(read, steps=steps, **_with_checks(workflow, jobs, reading, away))


def _left_out_of(repo: str, change: str, record: config.Block) -> list[config.Block]:
    configuration = _configuration()
    if (not change or record.get("event") != CHANGE_EVENT
            or configuration.selection()["holds"] is not True):
        return []
    base, paths = _change_facts(repo, change)
    return [one for one in host_checks.kept_off(configuration, base, paths)
            if one["step"] is not None and one["workflow"] == record.get("name")]


def _ran(one: config.Block, runs: list[config.Block]) -> bool:
    own = [run for run in runs if run["workflow"] == one["workflow"]]
    return bool(own) if one["step"] is None else any(
        check["check"] == one["check"] and check["reading"] != host_checks.NEVER_STARTED
        for run in own for check in config.as_blocks(run.get("checks")))


def _clock() -> float:
    """Now, on a clock that only moves forward, through the suite's seam."""
    clock: object = CLOCK if CLOCK is not None else time.monotonic
    if not callable(clock):
        raise TypeError(f"{clock!r} is not a clock")
    now: object = clock()
    if not isinstance(now, (int, float)):
        raise TypeError(f"the clock answered {now!r}, not a number")
    return float(now)


def _pause(seconds: float) -> None:
    """The one paced wait in this package, through the suite's seam."""
    pause: object = PAUSE if PAUSE is not None else time.sleep
    if not callable(pause):
        raise TypeError(f"{pause!r} is not a pause")
    pause(seconds)


def _entries(path: str, what: str, unestablished: str) -> list[config.Value]:
    """Every entry of a listing this host answers as a bare list, walked to its end.

    `_paged`'s rule for a listing the host does not wrap in a key: a short page
    ends the walk, and a host that never ends one is a failed call.
    """
    collected: list[config.Value] = []
    joiner = "&" if "?" in path else "?"
    for page in range(1, PAGES + 1):
        answer = _host(["api", f"{path}{joiner}per_page={PAGE}&page={page}"])
        if not isinstance(answer, list):
            raise port.HostUnavailable(
                f"{what} came back as something other than a list, so "
                f"{unestablished} is unestablished"
            )
        listed: list[config.Value] = answer
        collected += listed
        if len(listed) < PAGE:
            return collected
    raise port.HostUnavailable(
        f"{what} answered a full page of {PAGE} for {PAGES} pages running, so "
        f"{unestablished} is unestablished"
    )


def _change_facts(repo: str, number: str) -> tuple[str, list[str]]:
    """The ref a change is against and every path it touches, as § 2's triggers read them.

    ⛔ Read off the host and never off the working directory: the change is the
    host's, and a tree may carry files the change does not.
    """
    what = f"change `{number}` in `{repo}`"
    view = _body(
        _host(["api", f"repos/{repo}/pulls/{number}"]),
        "which ref the change is against",
        what,
    )
    base = view.get("base")
    ref = base.get("ref") if isinstance(base, dict) else None
    if not isinstance(ref, str) or not ref:
        raise port.HostUnavailable(
            f"{what} came back without the ref it is against, so which runs reach "
            "it is unestablished"
        )
    paths: list[str] = []
    for touched in _entries(
        f"repos/{repo}/pulls/{number}/files",
        f"the paths {what} touches",
        "which runs reach it",
    ):
        filename = touched.get("filename") if isinstance(touched, dict) else None
        if not isinstance(filename, str) or not filename:
            raise port.HostUnavailable(
                f"the paths {what} touches list an entry with no file name, so "
                "which runs reach it is unestablished"
            )
        paths += host_checks.names_of(_configuration(), config.as_block(touched))
    return ref, paths


def _member_of(node: config.Value, key: str, what: str) -> config.Value:
    """One member of a query answer's object, or a failed call where it is no object."""
    if not isinstance(node, dict):
        raise port.HostUnavailable(
            f"{what} came back with `{key}` under something other than an object, "
            "so which runs exist for this commit is unestablished"
        )
    return node.get(key)


# A step count the query could not give whole: the suite's jobs or one job's steps
# ran past the page the query asks for, so the run's own job listing counts it.
OVERFLOW = "overflow"


def _step_of(node: config.Value, what: str) -> config.Block:
    return {
        "name": str(_member_of(node, "name", what) or ""),
        "status": str(_member_of(node, "status", what) or "").lower(),
        "conclusion": str(_member_of(node, "conclusion", what) or "").lower(),
    }


def _executed(jobs: list[list[config.Block]] | None) -> int | None:
    if not jobs or (not all(jobs) and not _host_reads.was_stopped(jobs)):
        return None
    return sum(
        1 for steps in jobs for step in steps
        if (step["conclusion"] != SKIPPED if step["conclusion"] else step["status"] in STARTED)
    )


def _with_checks(workflow: object, jobs: list[list[config.Block]] | None,
                 reading: config.Block, away: Iterable[str] = ()) -> config.Block:
    names = host_checks.checks_in(_configuration(), workflow)
    if not names:
        return reading
    checks = [{"check": name, **_host_reads.step_reading(name, names, jobs)} for name in names]
    checks = [check for check in checks
              if str(check["check"]) not in away or check["reading"] != host_checks.NEVER_STARTED]
    if reading["reading"] is None:
        return {**reading, "checks": [*checks]}
    return {**host_checks.group_reading(checks, reading), "checks": [*checks]}


def _suite_jobs(node: config.Value, what: str) -> list[list[config.Block]] | str:
    jobs = _member_of(node, "checkRuns", what)
    if _member_of(_member_of(jobs, "pageInfo", what), "hasNextPage", what):
        return OVERFLOW
    nodes = _member_of(jobs, "nodes", what)
    if not isinstance(nodes, list):
        raise port.HostUnavailable(
            f"{what} states a suite's jobs as something other than a list, so how "
            "many steps its run executed is unestablished"
        )
    found: list[list[config.Block]] = []
    for job in nodes:
        steps = _member_of(job, "steps", what)
        if _member_of(_member_of(steps, "pageInfo", what), "hasNextPage", what):
            return OVERFLOW
        listed = _member_of(steps, "nodes", what)
        if not isinstance(listed, list):
            raise port.HostUnavailable(
                f"{what} states a job's steps as something other than a list, so "
                "how many steps its run executed is unestablished"
            )
        kept = [_step_of(step, what) for step in listed]
        notes = _member_of(job, "annotations", what)
        said = config.as_blocks(_member_of(notes, "nodes", what)) if notes else []
        began = [bool(_member_of(step, "startedAt", what)) for step in listed]
        cut = any(one["conclusion"] == CANCELLED and at for one, at in zip(kept, began))
        if cut and notes and _member_of(_member_of(notes, "pageInfo", what), "hasNextPage", what):
            return OVERFLOW
        found.append(_host_reads.mark_stopped(
            kept, began, [config.as_text(note.get("message")) for note in said]))
    return found


def _suites(repo: str, commit: str, query: str = SUITES_QUERY) -> list[config.Block]:
    """Every run the host made for one commit, each with its conclusion and step count.

    ⛔ **One query per page of suites, never one request per run**: the run
    listing, every run's conclusion and every job's steps come back together, so
    a commit with sixty runs is read in four requests where a read per run made
    about two hundred and forty. ⚠️ A suite no workflow run made is another
    application's and is not a run of this port's.

    Given `STATES_QUERY`, the steps are not asked for and each run's `jobs` is
    `None`: that listing answers whether runs exist and have concluded, and
    never a reading.
    """
    owner, name = repo.split("/")
    what = f"the runs of `{commit}` in `{repo}`"
    runs: list[config.Block] = []
    after = ""
    for _ in range(PAGES):
        args = [
            "api", "graphql", "-f", f"query={query}",
            "-f", f"owner={owner}", "-f", f"name={name}", "-f", f"oid={commit}",
        ]
        if after:
            args += ["-f", f"after={after}"]
        body = _body(_host(args), "which runs exist for this commit", what)
        found = _member_of(_member_of(body.get("data"), "repository", what), "object", what)
        if found is None:
            # The host holds no such commit: the listing matches nothing, as the
            # run listing does -- § 2's precondition 1 rather than a reading here.
            return runs
        suites = _member_of(found, "checkSuites", what)
        nodes = _member_of(suites, "nodes", what)
        if not isinstance(nodes, list):
            raise port.HostUnavailable(
                f"{what} came back without a suite list in it, so which runs exist "
                "for this commit is unestablished"
            )
        for node in nodes:
            made_by = _member_of(node, "workflowRun", what)
            if made_by is None:
                continue
            workflow = _member_of(made_by, "workflow", what)
            ident = _member_of(made_by, "databaseId", what)
            named = _member_of(workflow, "name", what)
            if not ident or not isinstance(named, str) or not named:
                raise port.HostUnavailable(
                    f"{what} lists a run the host named or numbered nothing for, so "
                    "which runs exist for this commit is unestablished"
                )
            runs.append({
                "workflow": named,
                "workflow_id": _member_of(workflow, "databaseId", what),
                "run": str(ident),
                "created_at": _member_of(made_by, "createdAt", what),
                "event": _member_of(made_by, "event", what),
                "status": str(_member_of(node, "status", what) or "").lower(),
                "passed": str(_member_of(node, "conclusion", what) or "").lower() == PASSED,
                "jobs": config.as_value(_suite_jobs(node, what))
                if query == SUITES_QUERY else None,
            })
        page = _member_of(suites, "pageInfo", what)
        if not _member_of(page, "hasNextPage", what):
            return runs
        cursor = _member_of(page, "endCursor", what)
        if not isinstance(cursor, str) or not cursor:
            raise port.HostUnavailable(
                f"{what} said another page follows and named no cursor for it, so "
                "which runs exist for this commit is unestablished"
            )
        after = cursor
    raise port.HostUnavailable(
        f"{what} answered another page for {PAGES} pages running, so which runs "
        "exist for this commit is unestablished"
    )


def _created_then_id(run: config.Block) -> tuple[str, int]:
    """The key a successor is the largest of in a listing: creation, then the run's id."""
    return str(run.get("created_at") or ""), _whole(run["run"])


def _successor_in(listed: list[config.Block], run: config.Block) -> str | None:
    """The run that retired this one, read off the commit's own listing.

    `_superseded_by`'s rule -- the newest run of the same workflow for the same
    commit, of the same event or of one sharing its group, ties broken on the run's
    id -- with the listing already in hand, so no request is made for it.
    """
    scope = _supersedes()
    workflow, created, event = run.get("workflow_id"), run.get("created_at"), run.get("event")
    if not workflow or not isinstance(created, str) or (not _widened(scope, event) and not event):
        return None
    newer = [
        other for other in listed
        if other.get("workflow_id") == workflow
        and other["run"] != run["run"]
        and (other.get("event") == event or _shares_a_group(scope, event, other.get("event")))
        and _later({"created_at": other.get("created_at"), "id": other["run"]},
                   created, run["run"])
    ]
    if not newer:
        return None
    latest = max(newer, key=_created_then_id)
    return str(latest["run"])


def _reading_of(repo: str, run: config.Block, listed: list[config.Block],
                left_out: Iterable[config.Block] = ()) -> config.Block:
    """One listed run's reading, as `conclusion` gives it, from the listing alone."""
    read: config.Block = {
        "workflow": run["workflow"],
        "run": run["run"],
        "created_at": run.get("created_at"),
    }
    if run["status"] != COMPLETED:
        return dict(
            read,
            reading=None,
            unanswered=(
                "the host has not concluded this run, so § 2's precondition 4 is "
                "unanswered. ⛔ Not a failing check and not green: ask `settle` "
                f"for the wait, which reads again every {LIST_SECONDS}s until it "
                "concludes."
            ),
        )
    listed_jobs = run["jobs"]
    jobs = (_run_jobs(repo, str(run["run"])) if listed_jobs == OVERFLOW else
            [config.as_blocks(steps) for steps in config.as_list(listed_jobs)])
    away = [config.as_text(one["step"]) for one in left_out
            if one["step"] is not None and one["workflow"] == run["workflow"]
            and run.get("event") == CHANGE_EVENT]
    steps = _executed(jobs)
    if steps is None:
        return dict(read, **_with_checks(run["workflow"], jobs, {
            "reading": None,
            "unanswered": (
                "the host states no step list for this run, so how many steps its "
                "jobs executed is unestablished and § 2's precondition 3 is "
                "unanswered. ⛔ Never read as zero steps."
            ),
        }, away))
    reading = host_checks.conclusion(steps, run["passed"] is True, _successor_in(listed, run),
                                     _host_reads.was_stopped(jobs))
    return dict(read, steps=steps, **_with_checks(run["workflow"], jobs, reading, away))


def _named_checks(runs: list[config.Block], listed: list[config.Block]
                  ) -> tuple[list[config.Value], list[config.Value]]:
    concluded = {run["run"] for run in listed if run["status"] == COMPLETED}
    failed: list[config.Value] = []
    not_run: list[config.Value] = []
    for run in runs:
        if run["run"] not in concluded or run["reading"] == host_checks.SUPERSEDED:
            continue
        checks = config.as_blocks(run.get("checks"))
        if not any(check["reading"] != host_checks.GREEN for check in checks):
            checks = [{"check": run["workflow"], "reading": run["reading"],
                       "because": run.get("because") or run.get("unanswered")}]
        for check in checks:
            if check["reading"] == host_checks.GREEN:
                continue
            (failed if check["reading"] == host_checks.FAILED else not_run).append(
                {**check, "workflow": run["workflow"], "run": run["run"]})
    return failed, not_run


# What a caller is told where the change's head is a later commit than the one asked
# about. ⛔ Not uncomputed: that one is read again, and a head that moved on does not
# come back, so reading it again spent the whole bound saying nothing. Measured by
# review.
HEAD_MOVED = (
    "the change's head is a later commit than the one asked about, so this commit "
    "is no longer what the change would merge and no wait on it can end in an answer "
    "about the change. ⛔ Not uncomputed and not settled: ask about the head named "
    "beside this answer (§ 2)."
)


def _moved_past(repo: str, commit: str, head: config.Value) -> bool:
    """Whether the change's head is a later commit than the one asked about.

    ⚠️ A view of another head is also what a push looks like before the host has
    caught up, when the view still names the commit before it. The host's own
    comparison tells the two apart: only a head that is *ahead* of the commit
    asked about has moved past it, and every other answer is read again.
    """
    if not isinstance(head, str) or not COMMIT.match(head) or head == commit:
        return False
    compared = _body(
        _host(["api", f"repos/{repo}/compare/{commit}...{head}"]),
        "whether the change's head has moved past this commit",
        f"the comparison of `{commit}` with the change's head `{head}` in `{repo}`",
    )
    return compared.get("status") == "ahead"


def _created(run: config.Block) -> str:
    """When a listed run was created, the key unconcluded runs are listed in."""
    return str(run.get("created_at") or "")


def _pending(
    listed: list[config.Block], reach: config.Block
) -> tuple[list[str], list[config.Block]]:
    """The reached workflows with no run in a listing, and its runs not concluded.

    ⛔ Only a run of the change's own event answers for a reached workflow: the
    same workflow run by another trigger for this commit is listed and read, and
    never stands in for the run the facet said reaches the change.
    """
    names = {run["workflow"] for run in listed if run.get("event") == CHANGE_EVENT}
    missing = [
        workflow for workflow in config.as_texts(reach["reached"]) if workflow not in names
    ]
    unconcluded = sorted((run for run in listed if run["status"] != COMPLETED), key=_created)
    return missing, unconcluded


def settle(commit: str, change: str, wait: str = "no", kind: str = "") -> config.Block:
    """Whether every run `host.checks` says reaches a change exists and has concluded.

    ⛔ **The wait for the window from a push to the last conclusion** (§ 29):
    the change's merge state first, then which workflows reach it -- read off
    the facet against the change's own base and paths -- then one listing of the
    commit's runs carrying every conclusion and step count. Asked to wait, it
    holds until every reached workflow has a run and every listed run has
    concluded, or `WATCH_SECONDS` pass.

    ⛔ **Ended at the first run it would read green over the rest**, so a
    reached workflow with no run keeps the wait going and is named in the
    answer; ⛔ a wait that ran out says `timed_out`, never a listing reported
    whole. ⛔ **Every pass is paced at `LIST_SECONDS`, and nothing blocks in the
    host's own client**, whose watch polls every three seconds: a pass reads the
    merge state and `STATES_QUERY`, one request for up to a hundred runs, and
    the listing carrying the steps is read once, when that one reads nothing
    pending or the wait ends (issue 695).

    ⛔ A conflicting or closed change is handed back at once with that
    reading, and an uncomputed one is read again inside the wait. A host that
    does not answer is a failed call, never *no runs*.

    `kind` is the change event's type (`opened` for the first head,
    `synchronize` after a push); omitted, a trigger filtering on types cannot be
    placed and its workflow is named under `not_reached` rather than waited on.
    """
    sha = str(commit).strip()
    if not COMMIT.match(sha):
        raise config.ConfigError(
            f"{_operations()}.settle",
            f"was given {commit!r}, which is not a commit this host's runs are "
            "keyed on: a full 40-character object name (§ 29).",
        )
    number = _change(change, "settle")
    repo = _repo()
    waited = str(wait).strip().lower() in YES
    stated_kind = str(kind).strip() or None
    deadline = _clock() + WATCH_SECONDS
    reach: config.Block | None = None
    # ⛔ One doubling per read, cleared once that read answers: a repeat refusal of
    # the same read lengthens its wait, and a later refusal of another starts at
    # the answer's own wait or the floor.
    backoff = throttle.Backoff()
    asking = "merge"
    unread: config.Block = {}
    place: _commit_tree.Place | None = None
    placed = not waited
    while True:
        try:
            if not placed:
                place, placed = _placed(sha, unread)
            ended = _ended_on_a_conflict(place, sha, unread)
            if ended:
                return {"repo": repo, "commit": sha, "change": number, **ended,
                        "settled": False, "ended": "conflicting"}
            asking = "merge"
            merge = _merge_reading(repo, number, sha)
            backoff.clear(asking)
            state = str(merge["merge_state"])
            if state == "uncomputed" and _moved_past(repo, sha, merge.get("head")):
                return {
                    "repo": repo, "commit": sha, "change": number, **merge,
                    "merge_state": "head_moved", "settled": False, "ended": "head_moved",
                    "unanswered": HEAD_MOVED,
                }
            if state == "uncomputed" and waited and _clock() < deadline:
                _pause(LIST_SECONDS)
                continue
            if state != "not_conflicting":
                return {
                    "repo": repo, "commit": sha, "change": number, **merge,
                    "settled": False, "ended": state, "unanswered": UNANSWERED[state],
                    **({"cancelled": _cancelled_beside(sha)}
                       if waited and state == "conflicting" else {}),
                }
            if reach is None:
                asking = "facts"
                base, paths = _change_facts(repo, number)
                backoff.clear(asking)
                reach = host_checks.reaching(
                    _configuration(), CHANGE_EVENT, base, stated_kind, paths
                )
            # ⛔ A pass of the wait reads the light listing, one request for up to a
            # hundred runs, and pauses while anything is pending; the listing that
            # carries the steps is read only once the light one reads nothing pending
            # or the wait ends (issue 695).
            if waited and _clock() < deadline:
                asking = "states"
                missing, unconcluded = _pending(_suites(repo, sha, STATES_QUERY), reach)
                backoff.clear(asking)
                if missing or unconcluded:
                    _pause(LIST_SECONDS)
                    continue
            asking = "listing"
            listed = _suites(repo, sha)
            backoff.clear(asking)
            missing, unconcluded = _pending(listed, reach)
            if waited and _clock() < deadline and (missing or unconcluded):
                _pause(LIST_SECONDS)
                continue
            break
        except port.HostThrottled as refused:
            # ⛔ A refusal for a rate limit is waited out here, inside this
            # operation's own bound and serially: no call is made during the
            # pause, and the next is the same read again. Not asked to wait, it
            # is the port's throttled failure, carrying the wait. ⚠️ A wait that
            # would carry past the bound is not slept towards: the answer ends
            # `throttled` with the wait named, never `timed_out` and never a
            # listing.
            paused = backoff.wait(asking, throttle.Throttle(refused.wait, refused.source, ""))
            if not waited:
                raise
            if _clock() + paused >= deadline:
                return {
                    "repo": repo, "commit": sha, "change": number, "settled": False,
                    "ended": THROTTLED, "wait": paused, **unread,
                    "unanswered": (
                        f"the host refused this wait's reads for a rate limit ({refused}), and "
                        f"the wait owed before the next read, {paused} s, runs past this "
                        f"operation's bound of "
                        f"{WATCH_SECONDS}s. ⛔ Not a listing and not a timeout: ask for the "
                        "wait again once that many seconds have passed."
                    ),
                }
            _pause(paused)
            continue
    settled = not missing and not unconcluded
    # ⛔ Read off the clock and never inferred from having waited: a wait that
    # stopped short of its bound is not one that ran out, and saying so would
    # report a timeout nobody reached.
    timed_out = waited and not settled and _clock() >= deadline
    left_out = config.as_blocks(reach["left_out"])
    runs = [_reading_of(repo, run, listed, left_out) for run in listed]
    failed, not_run = _named_checks(runs, listed)
    answer: config.Block = {
        "repo": repo,
        "commit": sha,
        "change": number,
        **merge,
        "reached": reach["reached"],
        "not_reached": reach["not_reached"],
        "missing": [*missing],
        "runs": [*runs],
        "failed": failed,
        "not_run": not_run,
        "left_out": [one for one in left_out if not _ran(one, runs)],
        "settled": settled,
        "ended": "settled" if settled else ("timed_out" if timed_out else "not_waited"),
        **unread,
    }
    if not settled:
        answer["unanswered"] = (
            (f"the wait ran out after {WATCH_SECONDS}s. " if timed_out else "")
            + "⛔ Not a listing reported whole: "
            + (f"{len(missing)} reached workflow(s) have no run for this commit "
               "yet, named under `missing`" if missing else "")
            + ("; " if missing and unconcluded else "")
            + (f"{len(unconcluded)} run(s) have not concluded" if unconcluded else "")
            + ("." if timed_out else ". Ask for the wait to hold until they do.")
        )
    return answer


def _landing_reading(repo: str, number: str) -> config.Block:
    """Where one change stands: `state` as `open`, `closed` or `merged`, with what it landed.

    ⛔ **One request through `api`**, the one client call whose headers state how
    long a refusal for a rate limit lasts. ⛔ This host says `closed` for a merged
    change and for one closed unmerged alike, so `merged` is read beside it, and
    a body missing either is a failed call: absent, it says nothing about which.
    """
    what = f"change `{number}` in `{repo}`"
    unestablished = "whether the change is merged"
    view = _body(_host(["api", f"repos/{repo}/pulls/{number}"]), unestablished, what)
    state, merged = view.get("state"), view.get("merged")
    if state not in ("open", "closed") or not isinstance(merged, bool):
        raise port.HostUnavailable(
            f"{what} came back without its state or without whether it merged, so "
            f"{unestablished} is unestablished"
        )
    head, base = view.get("head"), view.get("base")
    url = view.get("html_url")
    return {
        "state": "merged" if merged else state,
        "head": head.get("sha") if isinstance(head, dict) else None,
        "branch": head.get("ref") if isinstance(head, dict) else None,
        "base": base.get("ref") if isinstance(base, dict) else None,
        "merged_at": view.get("merged_at"),
        "url": url if isinstance(url, str) and url.strip() else None,
    }


def await_merge(change: str) -> config.Block:
    """Wait until a person merges one change on the host, or closes it, or the bound passes.

    ⛔ **The wait for a merge no session makes** (§ The loop → A merge a person
    makes on the host): one request a pass at `LIST_SECONDS`, for `MERGE_SECONDS`
    at most. `ended` is `merged`, `closed` for one closed unmerged, `timed_out`
    for one still open at the bound, or `throttled`; only `merged` releases
    anything.

    ⛔ **A read that failed is never one of those.** The first read failing is a
    failed call at once, since nothing says the host can be read at all. A later
    one is made again on the next pass, and `MERGE_FAILURES` in a row, or one
    standing at the bound, is a failed call too.
    """
    number = _change(change, "await_merge")
    repo = _repo()
    deadline = _clock() + MERGE_SECONDS
    backoff = throttle.Backoff()
    asking = "landing"
    answered = False
    failures = 0
    while True:
        try:
            reading = _landing_reading(repo, number)
        except port.HostThrottled as refused:
            paused = backoff.wait(asking, throttle.Throttle(refused.wait, refused.source, ""))
            if _clock() + paused >= deadline:
                return {
                    "repo": repo, "change": number, "ended": THROTTLED, "wait": paused,
                    "unanswered": (
                        f"the host refused this wait's reads for a rate limit ({refused}), and "
                        f"the wait owed before the next read, {paused} s, runs past this "
                        f"operation's bound of {MERGE_SECONDS}s. ⛔ Whether the change is merged "
                        "is unread, so it releases nothing."
                    ),
                }
            _pause(paused)
            continue
        except port.HostUnavailable as error:
            failures += 1
            if not answered:
                raise
            if failures >= MERGE_FAILURES or _clock() >= deadline:
                raise port.HostUnavailable(
                    f"the wait for change `{number}` to be merged ended on {failures} failed "
                    f"read(s) in a row, so whether it is merged is unestablished: {error}"
                ) from None
            _pause(LIST_SECONDS)
            continue
        answered = True
        failures = 0
        backoff.clear(asking)
        ended = str(reading.pop("state"))
        if ended != "open":
            answer: config.Block = {"repo": repo, "change": number, "ended": ended, **reading}
            if ended == "closed":
                answer["unanswered"] = (
                    "the change was closed without being merged, so it releases nothing."
                )
            return answer
        if _clock() >= deadline:
            return {
                "repo": repo, "change": number, "ended": "timed_out", **reading,
                "unanswered": (
                    f"the wait ran out after {MERGE_SECONDS}s with the change still open, so it "
                    "releases nothing."
                ),
            }
        _pause(LIST_SECONDS)


def log(run: str, lines: int = LOG_LINES) -> config.Block:
    """What one run printed, as a tail with both counts beside it.

    ⛔ The counts are part of the answer: a log cut to its tail and reported as a
    log reads as the whole of what the run printed, and the one thing a reader
    does with a log is conclude from what is not in it -- whether a failure was
    the change's or the environment's (§ 2).

    ⚠️ What comes back is text somebody else's run wrote, so § 14's ingestion
    step is the caller's next act. This operation does not perform it: a role
    that was handed pre-cleared text would have no step of its own to report.
    """
    identifier = str(run).strip()
    if not identifier:
        raise config.ConfigError(
            f"{_operations()}.log",
            "was given no run to read. A log belongs to one run, and a blank "
            "identifier would address the repository's newest.",
        )
    # ⛔ Two refusals and not one. Reading a count this reader cannot parse as
    # *zero or less* told a caller who asked for `3.9` lines that they had asked
    # for none, which sends them to fix the wrong thing.
    try:
        wanted = int(lines)
    except (TypeError, ValueError):
        raise config.ConfigError(
            f"{_operations()}.log",
            f"was asked for {lines!r} lines, which is not a whole number of "
            "them. A tail is a count of lines, and every argument reaching an "
            "operation through the port is text -- so a count is written as "
            "digits.",
        ) from None
    if wanted < 1:
        raise config.ConfigError(
            f"{_operations()}.log",
            f"was asked for {lines!r} lines. A tail is at least one line, and a "
            "count of zero or less would come back as a log with nothing in it -- "
            "which reads as a run that printed nothing.",
        )
    repo = _repo()
    text = _host(
        ["run", "view", identifier, "--repo", repo, "--log"], parse=False
    )
    if not isinstance(text, str):
        raise TypeError(f"the log of run `{identifier}` came back as {text!r}, not text")
    whole = text.splitlines()
    return {
        "repo": repo,
        "run": identifier,
        "lines": len(whole[-wanted:]),
        "of": len(whole),
        "text": "\n".join(whole[-wanted:]),
    }


def dispatch(workflow: str, ref: str, go: str, *inputs: str) -> config.Block:
    """Start one run by hand, refused without a go that names this dispatch.

    ⛔ The refusal is the port's and not each role's (§ 29), and what the go must
    name is the workflow, the ref and every input this call sends -- so an
    approval given for another ref or another input does not clear this call.
    ⚠️ **What it cannot catch is stated in § 29 rather than here**: a go replayed
    against a byte-identical dispatch, and that a person gave the go at all.

    ⛔ The ref is a branch or a tag, this host's dispatch endpoint rejecting a
    commit -- the opposite form from the listing above, which is that host's own
    shape rather than an inconsistency here.
    """
    named = str(workflow).strip()
    at = str(ref).strip()
    if not named or not at:
        raise config.ConfigError(
            f"{_operations()}.dispatch",
            f"was given {workflow!r} as a workflow and {ref!r} as a ref. A "
            "dispatch names the workflow it starts and the ref it is against, "
            "and a blank either side would start whatever the host picked.",
        )
    if COMMIT.match(at):
        raise config.ConfigError(
            f"{_operations()}.dispatch",
            f"was given the commit {at!r} as its ref. This host's dispatch takes "
            "a branch or a tag and rejects a commit, which is the opposite form "
            "from the run listing's and is the host's own shape (§ 29). Name the "
            "branch or tag the run is against.",
        )
    values: list[tuple[str, str]] = []
    for stated in inputs:
        name, separator, value = str(stated).partition("=")
        if not separator or not name.strip():
            raise config.ConfigError(
                f"{_operations()}.dispatch",
                f"was given {stated!r} as an input. § 29 states a dispatch's "
                "inputs as typed, so each one is written `name=value`; a bare "
                "word names no input and would be sent as a value with no key.",
            )
        values.append((name.strip(), value))
    _hold_the_go(go, named, at, values)
    repo = _repo()
    args = ["workflow", "run", named, "--repo", repo, "--ref", at]
    for name, value in values:
        args += ["--field", f"{name}={value}"]
    _host(args, writes=True, parse=False)
    return {
        "repo": repo,
        "workflow": named,
        "ref": at,
        "inputs": dict(values),
        "dispatched": True,
        # ⛔ No run id is composed here. The host's client prints none for a
        # dispatch, and inventing one would be a report naming a run nobody can
        # read; the run this started is found by asking for the runs of the
        # commit the ref now points at.
        "find_it_with": "runs_for_ref",
    }


def rerun(run: str, go: str) -> config.Block:
    """Start one run again whole, refused without a go that names its id.

    ⛔ One of § 29's writes that carries a go, held the way the dispatch is: the go has
    to carry the run's id as a whole token, so an approval for one run does not
    clear another whose id begins or ends with the same digits, and the refusal
    names what was missing without composing the sentence that would satisfy it.

    ⚠️ The run keeps its id on this host, and the new attempt is read with
    `settle` or `conclusion`: no attempt number is composed here, the listing's
    own one reading 1 while a re-run is still queued (measured).
    """
    named = str(run).strip()
    if not named.isdecimal():
        raise config.ConfigError(
            f"{_operations()}.rerun",
            f"was given {run!r} as a run. A re-run names the one run it starts "
            "again by its numeric id, and anything else would start whatever "
            "the host matched.",
        )
    _hold_the_rerun_go(go, named)
    repo = _repo()
    _host(["run", "rerun", named, "--repo", repo], writes=True, parse=False)
    return {
        "repo": repo,
        "run": named,
        "rerun": True,
        # The run keeps its id, so the new attempt is the same run read again.
        "find_it_with": "settle",
    }


def _hold_the_rerun_go(go: object, run: str) -> None:
    """Refuse a re-run whose go does not name the run's id as a whole token.

    The dispatch's own rule (`_held_tokens`), never a second copy of it: the go is
    required and read as whole tokens, and only what it has to name differs.
    """
    named = _held_tokens(
        go, "rerun",
        "was asked to start a run again with no go for it. § 29 holds a re-run to a go "
        "per run, as it holds a dispatch: ask, and pass what was approved -- it has to "
        "name the run this call starts again.",
    )
    if run not in named:
        raise config.ConfigError(
            f"{_operations()}.rerun",
            "was given a go that does not name the run's id, so it is not an "
            "approval of this re-run. § 29 binds a go to the run it was given "
            "for: an approval for another run does not clear this call.",
        )


def _place(commit: str) -> _commit_tree.Place | None:
    if PLACE is not None:
        return PLACE(commit)
    bound = _configuration()
    return _commit_tree.of(bound.code_root, commit,
                           protected=bound.get(_exclusive.PROTECTED))


def _placed(commit: str, unread: config.Block) -> tuple[_commit_tree.Place | None, bool]:
    try:
        place = _place(commit)
    except _commit_tree.Unread as error:
        unread["base_unread"] = (f"whether `{commit[:12]}` conflicts with its base is not known: "
                                 f"{error}. Nothing was stopped for it")
        return None, False
    unread.pop("base_unread", None)
    return place, True


def _conflict(place: _commit_tree.Place, commit: str) -> _base_conflict.Reading:
    if CONFLICT is not None:
        return CONFLICT(place, commit)
    return _base_conflict.read(
        place.tree, revision=commit, branch=place.branch,
        protected=_configuration().get(_exclusive.PROTECTED))


def _stoppable() -> set[str]:
    bound = _configuration()
    deploys = {config.as_text(one.get("workflow")) for one in config.as_blocks(bound.get("deploy"))}
    return {config.as_text(one.get("workflow")) for one in bound.defined_runs()} - deploys


def _ended_on_a_conflict(place: _commit_tree.Place | None, commit: str,
                         unread: config.Block) -> config.Block:
    if place is None:
        return {}
    reading = _conflict(place, commit)
    if reading.state == _base_conflict.UNREAD:
        unread["base_unread"] = _base_conflict.said(reading)
    else:
        unread.pop("base_unread", None)
    if not reading.conflicting:
        return {}
    return {"merge_state": "conflicting", "base": reading.base,
            "base_commit": reading.base_commit, "files": [*reading.files],
            "unanswered": f"the wait was ended. {_base_conflict.said(reading)}",
            "cancelled": _cancelled_beside(commit)}


def _cancelled_with(repo: str, run: str) -> config.Block:
    what = f"the record of run `{run}` in `{repo}`"
    try:
        record = _body(_host(["api", f"repos/{repo}/actions/runs/{run}"]),
                       "which commit the run is of", what)
    except port.HostUnavailable as error:
        return {"cancelled": {"cancelled": [], "because": f"the host did not answer: {error}"}}
    if record.get("name") not in _stoppable():
        return {}
    return {"cancelled": _cancelled_beside(config.as_text(record.get("head_sha")))}


def _cancelled_beside(commit: str) -> config.Block:
    try:
        return cancel(commit)
    except config.ConfigError as error:
        return {"cancelled": [], "because": str(error)}
    except port.HostUnavailable as error:
        return {"cancelled": [], "because": f"the host did not answer: {error}"}


def cancel(commit: str) -> config.Block:
    sha, where = str(commit).strip(), f"{_operations()}.cancel"
    if not COMMIT.match(sha):
        raise config.ConfigError(
            where, f"was given {commit!r}, which is not a commit this host's runs are keyed on: a "
                   "full 40-character object name (§ 29).")
    try:
        place = _place(sha)
    except _commit_tree.Unread as error:
        raise config.ConfigError(
            where, f"was given `{sha[:12]}`, and which branch here holds it could not be read: "
                   f"{error}. Ask again (§ 29).") from error
    if place is None:
        raise config.ConfigError(
            where, f"was given `{sha[:12]}`, which is on no branch checked out here. Only the runs "
                   "of a branch this session works on are cancelled (§ 29).")
    if not place.ours:
        raise config.ConfigError(
            where, f"was given `{sha[:12]}`, which is on `{place.branch}` in {place.tree}, and "
                   "this session does not hold that tree. The session holding it cancels its own "
                   "runs (§ 29).")
    reading = _conflict(place, sha)
    if not reading.conflicting:
        raise config.ConfigError(
            where, f"was given `{sha[:12]}`, and no conflict of it with its base was read, so its "
                   f"runs go on: {_base_conflict.said(reading)} (§ 29)")
    repo = _repo()
    stoppable = _stoppable()
    done: list[config.Value] = []
    ended: list[config.Value] = []
    refused: list[config.Value] = []
    limited = ""
    for run in _going(repo, place.branch):
        at = config.as_text(run.get("head_sha"))
        if run.get("name") not in stoppable:
            continue
        one: config.Block = {"run": str(run.get("id")), "workflow": run.get("name"), "commit": at}
        try:
            if at != sha and not CARRIES(place.tree, at, sha):
                continue
        except _commit_tree.Unread as error:
            refused.append({**one, "because": f"not asked for: whether `{at[:12]}` comes before "
                                              f"`{sha[:12]}` could not be read: {error}"})
            continue
        if not limited:
            try:
                _host(["api", "--method", "POST",
                       f"repos/{repo}/actions/runs/{run.get('id')}/cancel"],
                      writes=True, parse=False)
                done.append(one)
                continue
            except port.HostThrottled as error:
                limited = str(error)
            except port.HostUnavailable as error:
                state, why = _after_a_refusal(repo, str(run.get("id")), str(error))
                if state == COMPLETED:
                    ended.append(one)
                else:
                    refused.append({**one, "because": why})
                continue
        refused.append({**one, "because": f"not asked for, or not answered: {limited}"})
    return {"repo": repo, "commit": sha, "branch": place.branch, "base": reading.base,
            "base_commit": reading.base_commit, "files": [*reading.files],
            "cancelled": done, "already_ended": ended, "refused": refused}


def _going(repo: str, branch: str) -> list[config.Block]:
    what = f"the runs of the branch `{branch}` in `{repo}`"
    unestablished = "which of its runs are still going"
    listed = _paged(f"repos/{repo}/actions/runs?branch={urllib.parse.quote(branch, safe='')}",
                    "workflow_runs", what, unestablished)
    if listed is None:
        raise port.HostUnavailable(f"{what} came back without a run list in it, so "
                                   f"{unestablished} is unestablished")
    return [run for run in config.as_blocks(listed)
            if run.get("status") != COMPLETED and run.get("head_branch") == branch]


def _after_a_refusal(repo: str, run: str, said: str) -> tuple[str, str]:
    try:
        record = _body(_host(["api", f"repos/{repo}/actions/runs/{run}"]),
                       f"whether run `{run}` is still going", f"the record of run `{run}`")
    except port.HostUnavailable as error:
        return "", f"{said}; and whether it still goes could not be read: {error}"
    return config.as_text(record.get("status")), said


def _held_tokens(go: object, operation: str, unstated: str) -> set[str]:
    """What a go names, as whole tokens, refused where no go was passed at all.

    ⛔ The one reading of a go for § 29's writes that carry one: an empty go is refused,
    keyed `<operations>.<operation>`, with the operation's own words.
    """
    stated = "" if go is None else str(go).strip()
    if not stated:
        raise config.ConfigError(f"{_operations()}.{operation}", unstated)
    return _tokens(stated)


def _tokens(text: str) -> set[str]:
    """What a go names, as whole tokens and never as a run of characters.

    ⛔ Split rather than searched. A substring test is what this rail shipped as
    and it is defeated by the ordinary spellings of the things it holds:
    measured, a go for `release/next-week` cleared a dispatch against
    `release/next`, a go naming *the maintenance branch* cleared `main`, and an
    input value of `loy` was cleared by the letters inside `Deploy`. Each of
    those is an approval obtained for one dispatch clearing another, which is the
    whole of what this rail is for.

    ⚠️ The separators are everything a ref, a workflow name and an input value do
    **not** contain, so a slashed ref and a dotted version stay one token each.
    """
    words: list[str] = [found.group(0) for found in TOKEN.finditer(str(text))]
    return {word.lower() for word in words if word}


def _hold_the_go(go: object, workflow: str, ref: str, values: list[tuple[str, str]]) -> None:
    """Refuse a dispatch whose go does not name it.

    ⛔ The refusal names what was missing and does not compose the string that
    would satisfy it. A refusal that handed back the sentence to repeat would be
    a form to fill in rather than an approval to have obtained.

    ⛔ **An input is held by its name whenever it is sent, whatever its value.**
    An input stated with an empty value is not a no-op on this host -- it
    overrides whatever default the workflow declares for it, so an empty boolean
    is a false one -- and exempting it let an approval for one dispatch clear a
    dispatch that flipped every defaulted input. Measured.
    """
    named = _held_tokens(
        go, "dispatch",
        "was asked to start a run with no go for this dispatch. § 29 makes "
        "the confirmation the one rail between a routine command and a "
        "production write, and it is per dispatch: ask, and pass what was "
        "approved -- it has to name this workflow, this ref and every input "
        "this call sends.",
    )
    wanted: list[tuple[str, str]] = [("the workflow", workflow), ("the ref", ref)]
    for name, value in values:
        wanted.append((f"the `{name}` input", name))
        if value:
            wanted.append((f"the `{name}` input's value", value))
    missing = [
        label for label, token in wanted if not _tokens(token) <= named
    ]
    if missing:
        raise config.ConfigError(
            f"{_operations()}.dispatch",
            f"was given a go that does not name {', '.join(missing)}, so it is "
            "not an approval of this dispatch. § 29 binds a go to the workflow, "
            "the ref and the inputs it was given for: an approval obtained for "
            "another ref or another input does not clear this call, and that is "
            "what *per dispatch* means mechanically.",
        )


def _run_jobs(repo: str, run: str) -> list[list[config.Block]]:
    what = f"the jobs of run `{run}` in `{repo}`"
    jobs = _paged(
        f"repos/{repo}/actions/runs/{run}/jobs",
        "jobs",
        what,
        "how many steps the run's jobs executed",
    )
    if jobs is None:
        raise port.HostUnavailable(
            f"{what} came back with something other than a job list in it, so "
            "how many steps the run's jobs executed is unestablished"
        )
    found: list[list[config.Block]] = []
    for job in jobs:
        # ⛔ A shape this reader cannot walk is a **failed call**, while a list
        # the host stated empty is the count being unavailable: precondition 3
        # reported unanswered about a body that was garbage would be a decision
        # nobody made rather than one the host made.
        if not isinstance(job, dict):
            raise port.HostUnavailable(
                f"{what} lists a job this reader cannot walk, so how many steps "
                "the run's jobs executed is unestablished"
            )
        steps = job.get("steps")
        if not isinstance(steps, list):
            raise port.HostUnavailable(
                f"{what} states a job's steps as something other than a list, so "
                "how many steps the run's jobs executed is unestablished"
            )
        for step in steps:
            if not isinstance(step, dict):
                raise port.HostUnavailable(
                    f"{what} states a step this reader cannot walk, so how many "
                    "steps the run's jobs executed is unestablished"
                )
        kept = [_step_of(step, what) for step in steps]
        began = [bool(_member_of(step, "started_at", what)) for step in steps]
        if any(one["conclusion"] == CANCELLED and at for one, at in zip(kept, began)):
            kept = _host_reads.mark_stopped(kept, began, _notes_on(repo, job.get("id")))
        found.append(kept)
    return found


def _notes_on(repo: str, job: config.Value) -> list[str]:
    if not job:
        return []
    try:
        answer = _host(["api", f"repos/{repo}/check-runs/{job}/annotations?per_page={PAGE}"])
    except port.HostThrottled:
        raise
    except port.HostUnavailable:
        return []
    return [config.as_text(note.get("message"))
            for note in config.as_blocks(config.as_value(answer))]


def _superseded_by(repo: str, record: config.Block) -> str | None:
    """The run that retired this one: of the same event, or of one sharing its group (§ 2).

    ⚠️ Where `host.runner.supersedes` is absent, § 2 states that omission as *no
    run of this project's retires one made for another event*, so only a newer
    run of the same event is a successor, and ⛔ **a run that passed asks nothing
    there**: a green reading sends nobody to a fix, so the lookup is spent only
    where a retired red would cost a fix cycle (§ 29's request budget).

    ⛔ And the successor is the newest run of the same workflow for the same
    commit, which is the whole of what this host publishes: the concurrency
    expression lives in the workflow file and there is no *retired by* field. A
    group keyed on anything else is a supersession this misses, and ⚠️ **what a
    miss reads as is the reading the run would have had without it** -- which for
    a run that failed is `failed`, the one of § 2's five that is about the change,
    so a reviewer spends a fix cycle on a run a successor already retired.

    ⛔ **The tie is broken on the run's own id and never left to the timestamp
    alone.** This host states a run's creation to the second, so two runs of one
    workflow for one commit landing in the same second compared equal and the
    successor was missed -- measured. Ids are issued in order here, which is what
    makes them the second key.

    ⛔ **A candidate the host numbered nothing for is skipped rather than named.**
    Composing one anyway sent a reader to a run called `None`: the string is
    truthy, so it passes the blank-successor refusal one module over and the
    reading says *read the newer run* about a run nobody can open.
    """
    scope = _supersedes()
    event = record.get("event")
    if not _widened(scope, event) and (record.get("conclusion") == PASSED or not event):
        return None
    commit, workflow = record.get("head_sha"), record.get("workflow_id")
    created, mine = record.get("created_at"), record.get("id")
    if not commit or not workflow or not created:
        return None
    what = f"the runs of workflow `{workflow}` for `{commit}` in `{repo}`"
    listed = _paged(
        f"repos/{repo}/actions/workflows/{workflow}/runs?head_sha={commit}",
        "workflow_runs",
        what,
        "whether a newer run retired this one",
    )
    if listed is None:
        return None
    newer = [
        run
        for run in listed
        if isinstance(run, dict)
        and run.get("id")
        and run.get("id") != mine
        and (run.get("event") == event or _shares_a_group(scope, event, run.get("event")))
        and _later(run, created, mine)
    ]
    if not newer:
        return None
    return str(max(newer, key=_newest)["id"])


# The events whose runs carry a pull request, and so share the group § 2's
# `supersedes: {per: pull_request}` stands for. ⛔ Every other event's run falls
# back to a group of its own -- its run id -- so it retires nothing and nothing
# but a run of its own event retires it. The host's own event names.
PULL_REQUEST_EVENTS = frozenset({
    "pull_request", "pull_request_target", "pull_request_review",
    "pull_request_review_comment",
})


def _supersedes() -> config.Value:
    """`host.runner.supersedes` as the reader walked it, or `None` where none is stated."""
    stated = host_checks.runner(_configuration())
    runner = stated["runner"]
    return runner.get("supersedes") if stated["stated"] and isinstance(runner, dict) else None


def _widened(scope: config.Value, event: config.Value) -> bool:
    """Whether a run of `event` shares a group beyond its own event, under `scope`.

    A named group is one for the whole repository, so every run shares it. Under
    `per: pull_request` only a run a pull request started does: the group of any
    other is its own run id (§ 2).
    """
    if isinstance(scope, str):
        return bool(scope)
    return isinstance(scope, dict) and event in PULL_REQUEST_EVENTS


def _shares_a_group(scope: config.Value, event: config.Value, other: config.Value) -> bool:
    """Whether a run of `other` can have retired one of `event`, beyond their being one event.

    ⛔ Under `per: pull_request` both have to be runs a pull request started: a push
    or a manual run is in a group of its own and cannot retire a pull request's run.
    ⚠️ Two such runs listed for one workflow and one commit are read as one pull
    request's: the listing is keyed on the commit, so two pull requests at one head
    commit are a supersession this reads that the host may not have made.
    """
    if isinstance(scope, str):
        return bool(scope)
    return (isinstance(scope, dict) and event in PULL_REQUEST_EVENTS
            and other in PULL_REQUEST_EVENTS)


def _newest(run: config.Block) -> tuple[str, int]:
    """The key the successor is the largest of: creation, then the run's own id."""
    when, ident = run.get("created_at") or "", run["id"]
    if not isinstance(when, str) or not isinstance(ident, int):
        raise TypeError(f"a run created {when!r} and numbered {ident!r} does not compare")
    return when, ident


def _later(run: config.Block, created: config.Value, mine: config.Value) -> bool:
    """Whether this run was created after the one being read.

    ⛔ Second-resolution timestamps, so an equal one falls through to the id.
    """
    when = run.get("created_at") or ""
    if when != created:
        if not isinstance(when, str) or not isinstance(created, str):
            raise TypeError(f"creation times {when!r} and {created!r} do not compare")
        return when > created
    try:
        return _whole(run["id"]) > _whole(mine)
    except (TypeError, ValueError):
        return False


def _whole(value: config.Value) -> int:
    """`int(value)`, refusing with the same `TypeError` what `int` takes no reading of."""
    if isinstance(value, (str, int, float)):
        return int(value)
    raise TypeError(f"{value!r} is not a number")


ADAPTER = port.Adapter(binder=bind, operations={
    name: _through_the_port(operation)
    for name, operation in {
        "merge_state": merge_state,
        "runs_for_ref": runs_for_ref,
        "conclusion": conclusion,
        "settle": settle,
        "await_merge": await_merge,
        "log": log,
        "dispatch": dispatch,
        "rerun": rerun,
        "cancel": cancel,
    }.items()
})
