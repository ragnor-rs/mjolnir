#!/usr/bin/env python3
"""This host's own decisions about a run, held against a transport that records.

What the contract's suite holds is the contract -- the operation list, the absent
case, a kind of `none`. This holds what the implementation beside it decided, and
every one of those is reachable only by answering as the host does: the read-only
property, the two readings that are withheld rather than invented, the go bound to
its own dispatch, and the two ref forms that are each other's refusal.

⛔ **No call leaves this process.** The transport is replaced by a fake that
answers by **what was asked for** and records every call with whether it writes --
a mock keyed on call order would redden on a refactor and stay green on a call
that moved to the wrong endpoint. ⚠️ A suite that made real calls here would
dispatch a run against whatever this repository configures, which is the one
operation on this port that is not a read.

⚠️ **The port is what every call goes through**, never the module's functions
directly. The adapter resolves no project for itself, so a direct call would
bypass the one place a configuration is bound -- and the suite would be
exercising a path no role takes.

Usage:
    _github_suite.py    hold this host's run operations to their own decisions
"""

from __future__ import annotations

import functools
import os
import subprocess
import sys
from collections.abc import Callable, Mapping, Sized
from typing import Protocol

_SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SCRIPTS not in sys.path:
    sys.path.append(_SCRIPTS)

import _base_conflict as base_conflict  # noqa: E402
import _commit_tree as commit_tree  # noqa: E402
import _host_reads  # noqa: E402
import config  # noqa: E402
import host_checks  # noqa: E402
import _ports as port  # noqa: E402
from _port_contract import HostThrottled  # noqa: E402
from runs import github as implementation  # noqa: E402

# The port this suite drives. ⚠️ Written out, which a suite may do about the thing
# it is a suite for -- what is read off the surface is the port's section, its
# operation list and its prefix, every one of them through `port.port_spec`.
PORT = "host.runs.kind"

# The example every fixture is built over, ⛔ named rather than taken by position:
# what several arms below assert turns on this example stating no `host.runner`,
# which a filename sorting ahead of it would silently change.
EXAMPLE = "github-issues.yaml"

# A commit and a branch, each in the form the operation that takes it requires.
# ⚠️ Fixed rather than read from this repository: a fixture taken from the tree is
# one whose failures depend on where it ran.
A_COMMIT = "0" * 39 + "a"
ANOTHER_COMMIT = "1" * 39 + "b"
A_BRANCH = "release/next"
A_WORKFLOW = "Deploy"
A_RUN = "7001"
A_SUCCESSOR = "7002"
A_WORKFLOW_ID = 55

# ⛔ **The host's own words, written out here and nowhere derived from the module
# under test.** Every conclusion fixture used to be read off the module's own
# constants, so the two literals this package exists to be the one home for were
# the one thing the suite could not catch: renaming the passing word to one this
# host never says left all of it green. Measured.
PASSED = "success"
FAILED = "failure"
CANCELLED = "cancelled"
SKIPPED = "skipped"
RUNNING = "in_progress"
QUEUED = "queued"


class _Sequence:
    """Answers one call after another, the last repeated -- a host whose state moves.

    ⚠️ What a wait is about: the runs a listing names change between two reads,
    so a fixture answering every read alike could never let a wait end.
    """

    def __init__(self, *answers: object) -> None:
        self.answers = list(answers)
        self.read = 0

    def next(self) -> object:
        answer = self.answers[min(self.read, len(self.answers) - 1)]
        self.read += 1
        return answer


class _Clock:
    """A clock the pause moves, so a wait's bound is reached without sleeping."""

    def __init__(self) -> None:
        self.now = 0.0
        self.paused: list[float] = []

    def __call__(self) -> float:
        return self.now

    def pause(self, seconds: float) -> None:
        self.paused.append(seconds)
        self.now += seconds


class _Host:
    """A transport that answers as the host does, and records what was asked.

    ⛔ A fake rather than a mock: it answers by the endpoint or subcommand asked
    for, so a refactor that reorders calls does not redden it and a call that
    moves to the wrong endpoint does.

    ⛔ Every call's `writes` is recorded, which is what makes § 29's read-only
    property an assertion rather than a claim.
    """

    def __init__(
        self,
        answers: Mapping[str, object] | None = None,
        *,
        fail_on: str | None = None,
    ) -> None:
        self.answers: dict[str, object] = dict(answers or {})
        self.fail_on = fail_on
        self.calls: list[tuple[str, bool, int]] = []

    def __call__(
        self, args: list[str], *, parse: bool, timeout: int, tolerate_exit: bool, writes: bool
    ) -> object:
        shown = " ".join(args)
        self.calls.append((shown, writes, timeout))
        if self.fail_on and self.fail_on in shown:
            raise port.HostUnavailable(f"`gh {shown}` failed: the host said no")
        for key, answer in self.answers.items():
            if key in shown:
                if isinstance(answer, _Sequence):
                    answer = answer.next()
                if isinstance(answer, Exception):
                    raise answer
                return answer
        if parse:
            # ⛔ A fake that refuses an unexpected call rather than answering one.
            # A fake answering everything cannot tell a call that moved from a
            # fixture that is thin -- and this suite's assertions are about which
            # calls happen at all.
            raise AssertionError(f"the suite has no answer for `gh {shown}`")
        return ""

    @property
    def writing(self) -> list[str]:
        return [shown for shown, writes, _timeout in self.calls if writes]

    @property
    def asked(self) -> list[str]:
        return [shown for shown, _writes, _timeout in self.calls]



# What the host's client prints when the host refuses a call for a rate limit:
# the primary limit's line, and the secondary limit's under a 429. ⛔ Written out
# here, as the host's words are above, and never read off the recognizer.
PRIMARY_LIMIT = "gh: API rate limit exceeded for user ID 1. (HTTP 403)"
SECONDARY_LIMIT = "gh: You have exceeded a secondary rate limit. (HTTP 429)"


class _Printed:
    """What the client printed for one call: its exit status and both streams."""

    def __init__(self, returncode: int, stdout: str = "", stderr: str = "") -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class _Client:
    """The host's client one level under the transport, answering by what was asked.

    ⛔ Stands in for `subprocess` inside the module under test, so the real
    transport reads what the client printed -- which is the only place a refusal
    for a rate limit can be told from a failure that is none. Each key's answers
    are taken in turn, the last repeated; an answer of None sends that call to the
    planted host instead, so a read refused and then answering is one key. Every
    call is appended to `events`, which a pause appends to as well, so the order
    of the two is what an arm reads.
    """

    TimeoutExpired = subprocess.TimeoutExpired

    def __init__(self, printed: dict[str, list[_Printed | None]], events: list[str]) -> None:
        self.printed = printed
        self.events = events

    def taken(self, shown: str) -> bool:
        """Whether the next answer for `shown` is this client's, None ones taken in turn."""
        key = next((key for key in self.printed if key in shown), None)
        if key is None:
            return False
        answers = self.printed[key]
        if answers[0] is not None:
            return True
        if len(answers) > 1:
            answers.pop(0)
        return False

    def run(self, command: list[str], **_keywords: object) -> _Printed:
        shown = " ".join(command[1:])
        self.events.append(f"call {shown}")
        # Matched without the header flag the transport adds, so a key reads as
        # the call was written.
        written = " ".join(word for word in command[1:] if word != "--include")
        for key, answers in self.printed.items():
            if key in written:
                printed = answers.pop(0) if len(answers) > 1 else answers[0]
                if printed is not None:
                    return printed
        raise AssertionError(f"the suite's client has no answer for `gh {shown}`")


def _through(client: _Client, host: _Host) -> object:
    """A transport sending the calls `client` answers through the real one, and the rest to `host`.

    ⚠️ Every call is an event, so a call made between a refusal and its pause
    would show in the order the arm reads.
    """

    def transport(
        args: list[str], *, parse: bool, timeout: int, tolerate_exit: bool, writes: bool
    ) -> object:
        shown = " ".join(args)
        if not client.taken(shown):
            client.events.append(f"call {shown}")
            return host(
                args, parse=parse, timeout=timeout, tolerate_exit=tolerate_exit, writes=writes
            )
        setattr(implementation, "subprocess", client)
        try:
            return implementation._client(
                args, parse=parse, timeout=timeout, tolerate_exit=tolerate_exit, writes=writes
            )
        finally:
            setattr(implementation, "subprocess", subprocess)

    return transport


def _child(node: config.Block, part: str) -> config.Block:
    """`node.setdefault(part, {})`, narrowed to the mapping every walk below needs.

    ⚠️ A member that is not a mapping raises what the next `setdefault` on it
    would have raised, so the walk fails where it always did.
    """
    child = node.setdefault(part, {})
    if not isinstance(child, dict):
        raise AttributeError(f"'{type(child).__name__}' object has no attribute 'setdefault'")
    return child


def _configuration(more: config.Block | None = None) -> config.Config:
    """A whole example, with this kind written onto the port it answers for.

    Taken from the examples rather than written here, for the reason the
    contract's own suite gives: a fixture written by hand is a second
    configuration, free to disagree with every one this toolkit ships.

    ⛔ **Named, and not the first one the directory happens to sort.** Several
    arms below turn on what this example does *not* state -- no `host.runner`,
    and so no supersession group -- and taking it by position made the whole
    suite hostage to a filename: an example sorting ahead of it, or a runner
    added to it, changes what those arms mean with nothing edited here.
    """
    name = EXAMPLE
    with open(os.path.join(config.EXAMPLES, name), encoding="utf-8") as handle:
        loaded = config.load_text(handle.read(), config.EXAMPLES)
    spec = port.port_spec(PORT)
    node = loaded.data
    for part in spec.prefix.split("."):
        node = _child(node, part)
    node["kind"] = implementation.KIND
    for path, value in (more or {}).items():
        node = loaded.data
        parts = path.split(".")
        for part in parts[:-1]:
            node = _child(node, part)
        node[parts[-1]] = value
    return loaded


def _port(host: _Host, more: config.Block | None = None) -> port.Port:
    implementation.TRANSPORT = host
    return port.Port(_configuration(more), port.port_spec(PORT))


def _run_record(
    *,
    id: int | None = int(A_RUN),  # noqa: A002 -- the host's own member name
    name: str = A_WORKFLOW,
    head_sha: str = A_COMMIT,
    workflow_id: int = A_WORKFLOW_ID,
    created_at: str = "2026-03-04T10:00:00Z",
    conclusion: str | None = PASSED,
    run_attempt: int = 1,
    event: str = "pull_request",
) -> config.Block:
    """A run record as the host answers one, each member a keyword of its own.

    ⛔ Keywords rather than `**over`, so an override naming a member the host
    never states is a type error rather than a fixture that quietly grew a key.
    """
    return {
        "id": id,
        "name": name,
        "head_sha": head_sha,
        "workflow_id": workflow_id,
        "created_at": created_at,
        "conclusion": conclusion,
        "run_attempt": run_attempt,
        "event": event,
    }


def _jobs(*steps: list[config.Block]) -> config.Block:
    jobs: list[config.Value] = []
    for each in steps:
        listed: list[config.Value] = list(each)
        jobs.append({"steps": listed})
    return {"jobs": jobs}


def _step(conclusion: str | None, status: str | None = None) -> config.Block:
    return {"conclusion": conclusion, "status": status}


# The workflow listing's own key, ⛔ derived from the record's workflow id rather
# than written beside it: spelled out, changing the fixture left the fake with no
# answer for the call and the arms died on an `AssertionError` instead of going
# red.
WORKFLOW_RUNS = f"actions/workflows/{A_WORKFLOW_ID}/runs"


def _pages(path: str, *bodies: config.Block) -> config.Block:
    """One answer per page of a listing, keyed as the walk asks for each.

    ⛔ **Keyed on the page the call carries and never on the path alone.** A
    fixture keyed on the path answers every page with the same body, so the first
    page is short, the walk ends there, and an arm counting what came back passes
    whatever the walk did -- which is a suite over a paginated read asserting
    nothing. ⚠️ These keys are longer than the bare path `_answers` carries for
    the same endpoint, and that ordering is what makes them win.
    """
    # ⛔ The joiner is the walk's own, not a `&` written here: a path that already
    # carries a query takes one and a bare path takes a `?`, and a key spelled the
    # other way matches nothing — so the bare path in `_answers` answers every
    # page, the first one is short, and the arm passes reading one step of 150.
    # Measured while writing the arm below.
    joiner = "&" if "?" in path else "?"
    key = f"{path}{joiner}per_page={implementation.PAGE}&page="
    return {f"{key}{number}": body for number, body in enumerate(bodies, start=1)}


def _a_full_page(start: int) -> list[config.Value]:
    """A page of exactly the host's cap, each entry named and numbered.

    ⛔ Distinct ids and names: the listing refuses an entry the host numbered or
    named nothing for, so a page of copies would redden the wrong arm.
    """
    return [
        _run_record(id=start + n, name=f"Workflow {start + n}")
        for n in range(implementation.PAGE)
    ]


def _answers(over: config.Block | None = None) -> dict[str, config.Value]:
    """An answer for each endpoint a read makes, keyed by what identifies it.

    ⛔ Ordered longest key first where two overlap: the jobs endpoint's path
    contains the run endpoint's, so a shorter key would answer both and the step
    count would come back from the run record.
    """
    answers: dict[str, config.Value] = {
        f"actions/runs/{A_RUN}/jobs": _jobs([_step(PASSED)]),
        f"actions/runs/{A_RUN}": _run_record(),
        f"actions/runs?head_sha={A_COMMIT}": {"workflow_runs": [_run_record()]},
        WORKFLOW_RUNS: {"workflow_runs": [_run_record()]},
    }
    answers.update(over or {})
    return dict(sorted(answers.items(), key=_longest_first))


# A change, and the call its merge state is read by. ⛔ The key is the call's own
# head rather than the number alone, so a listing whose path happens to carry the
# digits is never answered with a change view.
A_CHANGE = "554"
VIEW = f"pr view {A_CHANGE}"
# ⚠️ Deliberately not the page a slug and a number would compose to, so a reading
# that assembled the address rather than reading it shows here.
A_CHANGE_URL = "https://host.example/a-mirror/changes/554"


def _view(mergeable: str, merge: str, state: str = "OPEN") -> dict[str, config.Value]:
    """A change view as the host answers one, keyed by the call that reads it."""
    return {VIEW: {
        "state": state,
        "mergeable": mergeable,
        "mergeStateStatus": merge,
        "headRefOid": A_COMMIT,
        "url": A_CHANGE_URL,
    }}


def _json_fields(shown: str) -> list[str]:
    """The fields a recorded call names after `--json`, empty where it names none."""
    words = shown.split()
    if "--json" not in words or words.index("--json") + 1 >= len(words):
        return []
    return words[words.index("--json") + 1].split(",")


def _longest_first(pair: tuple[str, object]) -> int:
    return -len(pair[0])


# A runner block stating a supersession group, and one stating none. ⛔ Both are
# fixtures of their own: the arm for *stated but no group* was unasserted, and the
# arm for *no block at all* was created by the example rather than by a plant.
def _runner(**over: config.Value) -> config.Block:
    block: config.Block = {
        "label": "<a label>",
        "concurrent_jobs": 1,
        "budget_minutes": 30,
        "supersedes": "<a group>",
    }
    block.update(over)
    # ⛔ A key given `None` is **omitted**, which is what § 2 states the absence
    # as: written blank the reader refuses it, so a fixture meaning *no group*
    # would have refused the configuration instead of exercising the arm.
    return {"host.runner": {k: v for k, v in block.items() if v is not None}}


# --- what `settle` reads ------------------------------------------------------
#
# Two workflows `host.checks` says reach every pull request, and the host's
# answers for the change's facts and the commit's suites. ⛔ The repository is the
# example's own slug, written out for the reason the commits are.
A_REPO = "OWNER/REPO"
SECOND_WORKFLOW = "Suite"
SECOND_RUN = "7003"
TWO_REACHING: config.Block = {"host.checks": [
    {"workflow": A_WORKFLOW, "mirrors": "a-deploy-command", "triggers": ["pull_request -> *"]},
    {"workflow": SECOND_WORKFLOW, "mirrors": "a-suite-command",
     "triggers": ["pull_request -> *"]},
]}
A_GROUP_REACHING: config.Block = {"host.checks": [
    {"workflow": A_WORKFLOW, "triggers": ["pull_request -> *"], "jobs": [
        {"job": "checks", "step": name, "mirrors": f"a-command {name}"}
        for name in ("One", "Two", "Three")]},
    {"workflow": SECOND_WORKFLOW, "mirrors": "a-suite-command",
     "triggers": ["pull_request -> *"]},
]}
GRAPHQL = "api graphql"
A_CURSOR = "a-cursor"


def _suite(
    run: str,
    workflow: str,
    *,
    status: str = "COMPLETED",
    conclusion: str | None = "SUCCESS",
    steps: list[config.Block] | None = None,
    more_jobs: bool = False,
    created_at: str = "2026-03-04T10:00:00Z",
    event: str = "pull_request",
) -> config.Block:
    """A check suite as the query interface answers one, in its upper-case words."""
    listed: list[config.Value] = list(
        steps if steps is not None else [{"status": "COMPLETED", "conclusion": "SUCCESS"}]
    )
    return {
        "status": status,
        "conclusion": conclusion,
        "workflowRun": {
            "databaseId": int(run),
            "createdAt": created_at,
            "event": event,
            "workflow": {"databaseId": A_WORKFLOW_ID if workflow == A_WORKFLOW else 66,
                         "name": workflow},
        },
        "checkRuns": {
            "pageInfo": {"hasNextPage": more_jobs},
            "nodes": [{"steps": {"pageInfo": {"hasNextPage": False}, "nodes": listed}}],
        },
    }


def _listing(*suites: config.Block, cursor: str | None = None) -> config.Block:
    """One page of the commit's suites, naming the next page's cursor where one follows."""
    nodes: list[config.Value] = list(suites)
    return {"data": {"repository": {"object": {"checkSuites": {
        "pageInfo": {"hasNextPage": cursor is not None, "endCursor": cursor},
        "nodes": nodes,
    }}}}}


def _settling(
    listing: object,
    view: object = None,
    over: config.Block | None = None,
) -> dict[str, object]:
    """Every answer `settle` reads, the listing and the change view as given.

    ⛔ **The per-run endpoints are answered too**, so an implementation that
    reads a run one request at a time is caught by the arm counting requests
    rather than by this fake refusing the call: refused, the suite exited on a
    traceback with no assertion red. Measured, planting exactly that read.
    """
    answers: dict[str, object] = {
        f"pulls/{A_CHANGE}/files": [{"filename": "a-tree/a-file"}],
        f"pulls/{A_CHANGE}": {"base": {"ref": "main"}},
        GRAPHQL: listing,
        f"actions/runs/{A_RUN}/jobs": _jobs([_step(PASSED)]),
        f"actions/runs/{SECOND_RUN}/jobs": _jobs([_step(PASSED)]),
        f"actions/runs/{A_RUN}": _run_record(),
        f"actions/runs/{SECOND_RUN}": _run_record(id=int(SECOND_RUN), name=SECOND_WORKFLOW),
    }
    answers.update(_view("MERGEABLE", "CLEAN") if view is None else {VIEW: view})
    answers.update(over or {})
    return dict(sorted(answers.items(), key=_longest_first))


def _pull(state: str, merged: bool) -> config.Block:
    """A change as the host's single-change endpoint answers one."""
    return {
        "state": state,
        "merged": merged,
        "merged_at": "2026-03-04T10:00:00Z" if merged else None,
        "head": {"sha": A_COMMIT, "ref": "feature/9-x"},
        "base": {"ref": "main"},
        "html_url": A_CHANGE_URL,
    }


PERSON_HEADING = "#### A merge a person makes on the host"


def _merge_budget() -> tuple[str, str, str]:
    """The figures the surface's budget row has to state, composed from what this kind keeps."""
    interval, bound = implementation.LIST_SECONDS, implementation.MERGE_SECONDS
    return (
        f"one every {interval} seconds for at most {bound} seconds",
        f"at most {60 // interval} requests in any 60 seconds",
        f"{bound // interval + 1} in one wait",
    )


def _states_the_budget(surface_text: str) -> bool:
    """Whether the surface's row for `await_merge` states every one of those figures."""
    row = next((line for line in surface_text.splitlines()
                if line.startswith("| one wait for a merge, `await_merge`")), "")
    return all(figure in row for figure in _merge_budget())


def _names_the_wait(surface_text: str) -> bool:
    """Whether the subsection on a merge a person makes on the host names the operation."""
    _before, found, after = surface_text.partition(PERSON_HEADING + "\n")
    return bool(found) and "`await_merge`" in after.partition("\n#### ")[0]


def _invoking(on: port.Port, operation: str, *args: object) -> Callable[[], object]:
    """An invocation not yet made, for a helper that makes it inside its own guard."""
    return lambda: on.invoke(operation, *args)


def _within(item: str, container: object) -> bool:
    """`item in container`, for an answer's member read as `object`.

    ⚠️ A member that is no container raises the `TypeError` the bare `in` would
    have, so an arm fails the way it always did.
    """
    if isinstance(container, str):
        return item in container
    if isinstance(container, (list, tuple, set, frozenset, dict)):
        members: list[object] = list(container)
        return item in members
    raise TypeError(f"argument of type '{type(container).__name__}' is not iterable")


def _as_list(container: object) -> list[object]:
    """An answer's member as a list, or empty where it is none -- so an arm fails, not raises."""
    if isinstance(container, list):
        items: list[object] = container
        return items
    return []


def _count(container: object) -> int:
    """`len(container)`, for an answer's member read as `object`."""
    if isinstance(container, Sized):
        return len(container)
    raise TypeError(f"object of type '{type(container).__name__}' has no len()")


def _member(container: object, key: str | int) -> object:
    """`container[key]`, for an answer's member read as `object`.

    ⚠️ Each refusal is the one the bare subscript would have raised.
    """
    if isinstance(container, dict):
        mapping: dict[object, object] = container
        return mapping[key]
    if isinstance(container, list):
        items: list[object] = container
        if isinstance(key, int):
            return items[key]
        raise TypeError(f"list indices must be integers or slices, not {type(key).__name__}")
    raise TypeError(f"'{type(container).__name__}' object is not subscriptable")


CANCELLED_BY = "The run was canceled by @somebody."
OPERATION_CANCELLED = "The operation was canceled."
OVER_THE_LIMIT = "The job has exceeded the maximum execution time of 1m0s"
STEP_OVER_ITS_LIMIT = "The action 'Long' has timed out after 1 minutes."
AN_HOUR = "2026-03-04T10:00:00Z"
A_JOB = 9001
A_FIX = "2" * 39 + "c"
AN_EARLIER_COMMIT = "3" * 39 + "d"
WORK_BRANCH = "feature/9-x"
DEPLOYS = "Ship"
UNSTATED = "Nightly"
STATING_RUNS: config.Block = {
    "host.checks": [{"workflow": name, "mirrors": f"a-command {name}",
                     "triggers": ["pull_request -> *"]}
                    for name in (A_WORKFLOW, SECOND_WORKFLOW, DEPLOYS)],
    "deploy": [{"name": "staging", "not_live": True, "invoke": "by_hand",
                "workflow": DEPLOYS, "ref": "main"}],
}


class Checks(Protocol):
    def __call__(self, label: str, condition: bool, detail: str = "") -> None: ...


def _ended_step(conclusion: str, at: str | None = AN_HOUR) -> config.Block:
    return {"name": "a step", "status": "completed", "conclusion": conclusion, "started_at": at}


def _ended_run(conclusion: str, steps: list[config.Block], notes: list[str] | None
               ) -> tuple[dict[str, config.Value], config.Block]:
    said: list[config.Value] = [{"message": note} for note in notes or []]
    rest: config.Block = {
        f"check-runs/{A_JOB}/annotations": said,
        f"actions/runs/{A_RUN}/jobs": {"jobs": [{"id": A_JOB, "steps": [*steps]}]},
        f"actions/runs/{A_RUN}": _run_record(conclusion=conclusion),
    }
    upper: list[config.Block] = [
        {"name": one["name"], "status": "COMPLETED",
         "conclusion": str(one["conclusion"]).upper(), "startedAt": one["started_at"]}
        for one in steps]
    suite = _suite(A_RUN, A_WORKFLOW, conclusion=conclusion.upper(), steps=upper)
    if notes is not None:
        node = config.as_blocks(config.as_block(suite["checkRuns"])["nodes"])[0]
        node["annotations"] = {"pageInfo": {"hasNextPage": len(said) > 10}, "nodes": said[:10]}
    return _answers(rest), suite


def _stopped(check: Checks) -> None:
    began = [_ended_step(PASSED), _ended_step(CANCELLED), _ended_step(SKIPPED, None),
             _ended_step(PASSED)]
    cases: tuple[tuple[str, str, list[config.Block], list[str] | None, str], ...] = (
        ("a run somebody cancelled after it had started", CANCELLED, began,
         [CANCELLED_BY, OPERATION_CANCELLED], host_checks.STOPPED),
        ("a job over its time limit", CANCELLED, began, [OVER_THE_LIMIT, OPERATION_CANCELLED],
         host_checks.FAILED),
        ("a step over its time limit", FAILED, [_ended_step(PASSED), _ended_step(FAILED)],
         [STEP_OVER_ITS_LIMIT], host_checks.FAILED),
        ("a job over its time limit that printed many warnings", CANCELLED, began,
         [f"warning {number}" for number in range(12)] + [OVER_THE_LIMIT], host_checks.FAILED),
        ("a cancelled run whose notes were not read", CANCELLED, began, None, host_checks.FAILED),
        ("a run cancelled after a step of it had failed", CANCELLED,
         [_ended_step(FAILED), _ended_step(CANCELLED)], [CANCELLED_BY], host_checks.FAILED),
        ("a run cancelled before a step of it started", CANCELLED,
         [_ended_step(SKIPPED, None)], [CANCELLED_BY], host_checks.NEVER_STARTED),
    )
    for label, word, steps, notes, wanted in cases:
        answers, suite = _ended_run(word, steps, notes)
        host = _Host(answers, fail_on=None if notes is not None else "annotations")
        read = _port(host).invoke("conclusion", A_RUN).result
        got = _member(read, "reading") if isinstance(read, dict) else read
        check(f"{label} reads `{wanted}` through `conclusion`", got == wanted, repr(read))
        listing = _listing(suite, _suite(SECOND_RUN, SECOND_WORKFLOW))
        settled = _port(_Host(_settling(listing)), TWO_REACHING).invoke(
            "settle", A_COMMIT, A_CHANGE).result
        runs = _as_list(_member(settled, "runs")) if isinstance(settled, dict) else []
        check(f"{label} reads `{wanted}` through `settle`",
              bool(runs) and _member(runs[0], "reading") == wanted, repr(settled))
        if wanted == host_checks.STOPPED:
            named = [_member(one, "check") for one in _as_list(_member(settled, "not_run"))]
            check("and is named as not run, never as failed",
                  named == [A_WORKFLOW] and not _as_list(_member(settled, "failed")),
                  repr(settled))
    shared: config.Block = {"host.checks": [{"workflow": A_WORKFLOW, "triggers": [
        "pull_request -> *"], "jobs": [
            {"job": "checks", "step": name, "mirrors": f"a-command {name}"}
            for name in ("One", "Two")]}]}
    for label, notes, wanted in (
            ("a check over its job's time limit", [OVER_THE_LIMIT], host_checks.FAILED),
            ("a check whose cancelled job has notes that were not read", None,
             host_checks.FAILED),
            ("a check a cancel stopped", [CANCELLED_BY], host_checks.STOPPED)):
        steps = [{**_ended_step(PASSED), "name": "One"},
                 {**_ended_step(CANCELLED), "name": "Two"}]
        answers, _ = _ended_run(CANCELLED, steps, notes)
        read = _port(_Host(answers, fail_on=None if notes is not None else "annotations"),
                     shared).invoke("conclusion", A_RUN).result
        checks = [_member(one, "reading") for one in _as_list(_member(read, "checks"))]
        check(f"{label} reads `{wanted}`, and so does its run",
              checks == [host_checks.GREEN, wanted] and _member(read, "reading") == wanted,
              repr(read))
    answers, _ = _ended_run(CANCELLED, [{**_ended_step(PASSED), "name": "One"},
                                        {**_ended_step(CANCELLED), "name": "Two"}], [CANCELLED_BY])
    jobs = config.as_block(answers[f"actions/runs/{A_RUN}/jobs"])
    jobs["jobs"] = [*config.as_list(jobs["jobs"]), {"id": A_JOB + 1, "steps": []}]
    read = _port(_Host(answers)).invoke("conclusion", A_RUN).result
    check("a stopped run with a job that was still queued is read as stopped",
          _member(read, "reading") == host_checks.STOPPED, repr(read))
    marked = [_host_reads.mark_stopped([_ended_step(CANCELLED)], [True], notes)
              for notes in ([OVER_THE_LIMIT], [CANCELLED_BY])]
    check("a cancel of one job says nothing for a run whose other job was over its limit",
          not _host_reads.was_stopped(marked) and _host_reads.was_stopped(marked[1:]))


def _of_the_branch(run: int, name: str, commit: str, status: str = "in_progress",
                   branch: str = WORK_BRANCH) -> config.Block:
    return {**_run_record(id=run, name=name, head_sha=commit, conclusion=None),
            "status": status, "head_branch": branch}


THE_BRANCH: list[config.Value] = [
    _of_the_branch(1, A_WORKFLOW, A_COMMIT),
    _of_the_branch(2, SECOND_WORKFLOW, A_COMMIT, "queued"),
    _of_the_branch(3, A_WORKFLOW, AN_EARLIER_COMMIT),
    _of_the_branch(4, A_WORKFLOW, A_FIX),
    _of_the_branch(5, UNSTATED, A_COMMIT),
    _of_the_branch(6, DEPLOYS, A_COMMIT),
    _of_the_branch(7, A_WORKFLOW, A_COMMIT, "completed"),
    _of_the_branch(8, A_WORKFLOW, A_COMMIT, branch="another"),
]


def _reads_as(state: str) -> base_conflict.Reading:
    return base_conflict.Reading(state, "the remote did not answer", WORK_BRANCH, "main",
                                 ANOTHER_COMMIT, A_COMMIT, ("a-file",))


def _standing(ours: bool = True, state: str = base_conflict.CONFLICTING) -> None:
    implementation.PLACE = lambda _commit: commit_tree.Place("/a/tree", WORK_BRANCH, ours)
    implementation.CONFLICT = lambda _place, _commit: _reads_as(state)
    implementation.CARRIES = lambda _tree, older, newer: (older, newer) == (
        AN_EARLIER_COMMIT, A_COMMIT)


def _branch_host(more: Mapping[str, object] | None = None, fail_on: str | None = None) -> _Host:
    return _Host({"/cancel": "", "actions/runs?branch=": {"workflow_runs": THE_BRANCH},
                  **(more or {})}, fail_on=fail_on)


def _runs_in(answer: object, key: str) -> list[object]:
    return [_member(one, "run") for one in _as_list(_member(answer, key))]


def _cancels(check: Checks, key: str) -> None:
    _standing()
    host = _branch_host()
    done = _port(host, STATING_RUNS).invoke("cancel", A_COMMIT).result
    check("a cancel asks for the commit's runs and an earlier commit's, and for no other",
          [shown.split("/runs/")[1] for shown in host.writing]
          == ["1/cancel", "2/cancel", "3/cancel"], repr(host.writing))
    check("and answers with each one it cancelled", _runs_in(done, "cancelled") == ["1", "2", "3"]
          and not _runs_in(done, "already_ended") and not _runs_in(done, "refused"), repr(done))
    check("and lists the branch once", len(host.asked) == 4, repr(host.asked))

    for label, status, member in (("has ended", "completed", "already_ended"),
                                  ("still goes", "in_progress", "refused")):
        host = _branch_host({"actions/runs/": {"status": status}}, fail_on="/2/cancel")
        done = _port(host, STATING_RUNS).invoke("cancel", A_COMMIT).result
        check(f"a cancel the host refuses for a run that {label} is reported as {member}",
              _runs_in(done, member) == ["2"] and _runs_in(done, "cancelled") == ["1", "3"],
              repr(done))

    limited = _branch_host({"/1/cancel": HostThrottled("a limit", 60, "a header")})
    limited.answers = dict(sorted(limited.answers.items(), key=_longest_first))
    limited.answers = {"/1/cancel": limited.answers.pop("/1/cancel"), **limited.answers}
    done = _port(limited, STATING_RUNS).invoke("cancel", A_COMMIT).result
    check("a rate limit ends the asking, and what was not asked for is reported as refused",
          _runs_in(done, "refused") == ["1", "2", "3"] and len(limited.writing) == 1, repr(done))

    def refusal(asked: str = A_COMMIT) -> tuple[str, str, list[str]]:
        host = _branch_host()
        try:
            _port(host, STATING_RUNS).invoke("cancel", asked)
        except config.ConfigError as error:
            return error.key, str(error), host.asked
        return "", "", host.asked

    states: tuple[tuple[str, bool, str, str], ...] = (
        ("another session's branch", False, base_conflict.CONFLICTING, "does not hold"),
        ("a commit that merges", True, base_conflict.CLEAN, "with no conflict"),
        ("a base that was not read", True, base_conflict.UNREAD, "did not answer"),
        ("a branch that has landed", True, base_conflict.NOT_READ, "not held against"),
    )
    for label, ours, state, says in states:
        _standing(ours, state)
        named, told, asked = refusal()
        check(f"a cancel on {label} is refused with why, and the host is asked nothing",
              named == key and says in told and not asked, f"{named} {told} {asked}")
    implementation.PLACE = lambda _commit: None
    named, told, asked = refusal()
    check("a cancel on a commit of no branch here is refused, and the host is asked nothing",
          named == key and "no branch checked out here" in told and not asked, told)
    _standing()
    check("a cancel takes a whole commit and nothing shorter",
          refusal(A_COMMIT[:12])[0] == key and refusal(WORK_BRANCH)[0] == key)


def _waits_end_on_a_conflict(check: Checks, clock: _Clock) -> None:
    going = _suite(SECOND_RUN, SECOND_WORKFLOW, status="IN_PROGRESS", conclusion=None)
    pending = _listing(_suite(A_RUN, A_WORKFLOW), going)

    def waited(states: list[str], operation: str, *asked: str, more: config.Block | None = None,
               view: object = None) -> tuple[object, _Host]:
        implementation.CLOCK, implementation.PAUSE = clock, clock.pause
        clock.now, clock.paused = 0.0, []
        _standing()
        left = _Sequence(*states)
        implementation.CONFLICT = lambda _place, _commit: _reads_as(str(left.next()))
        host = _Host(_settling(pending, view, {
            "/cancel": "", "actions/runs?branch=": {"workflow_runs": THE_BRANCH},
            f"actions/runs/{A_RUN}": _run_record(conclusion=None), **(more or {})}))
        return _port(host, STATING_RUNS).invoke(operation, *asked).result, host

    clean, conflicts = base_conflict.CLEAN, base_conflict.CONFLICTING
    for operation, asked in (("settle", (A_COMMIT, A_CHANGE, "wait", "synchronize")),
                             ("conclusion", (A_RUN, "yes")),
                             ("conclusion", (A_RUN, "yes", A_CHANGE))):
        named = f"`{operation}` given {len(asked)} facts"
        read, host = waited([clean, clean, conflicts], operation, *asked)
        beside = _member(read, "cancelled")
        check(f"{named} ends on the pass that finds the conflict",
              _member(read, "merge_state") == "conflicting"
              and clock.paused == [implementation.LIST_SECONDS] * 2, repr(read))
        check(f"{named} says the base, the files, and that nothing failed",
              _member(read, "files") == ["a-file"] and _member(read, "base") == "main"
              and _within("Nothing failed", _member(read, "unanswered")), repr(read))
        check(f"{named} cancels the commit's runs once",
              _runs_in(beside, "cancelled") == ["1", "2", "3"] and len(host.writing) == 3,
              repr(host.writing))
        read, host = waited([clean, base_conflict.UNREAD], operation, *asked)
        check(f"{named} is ended by no base that was not read, and writes nothing",
              clock.now >= implementation.WATCH_SECONDS and not host.writing, repr(read))
        check(f"{named} says that the base was not read",
              _within("the remote did not answer", _member(read, "base_unread")), repr(read))
        read, host = waited([clean], operation, *asked)
        check(f"{named} says nothing of a base that was read",
              isinstance(read, dict) and "base_unread" not in read, repr(read))
        read, host = waited([conflicts], operation, *(
            "no" if word in ("wait", "yes") else word for word in asked))
        check(f"{named} writes nothing where it was not asked to wait", not host.writing,
              repr(host.writing))
    read, host = waited([clean, conflicts], "settle", A_COMMIT, A_CHANGE, "wait",
                        view=_view("CONFLICTING", "DIRTY")[VIEW])
    check("a conflict the host says first ends the wait and cancels too",
          _member(read, "ended") == "conflicting" and not clock.paused
          and _runs_in(_member(read, "cancelled"), "cancelled") == ["1", "2", "3"], repr(read))
    read, host = waited([conflicts], "conclusion", A_RUN, "yes", A_CHANGE,
                        view=_view("CONFLICTING", "DIRTY")[VIEW])
    check("and so does one a wait on a single run reads before it begins",
          _member(read, "merge_state") == "conflicting" and not clock.paused
          and _runs_in(_member(read, "cancelled"), "cancelled") == ["1", "2", "3"], repr(read))
    check("the cancel is asked for within a minute of the merge, a shared reading at its oldest "
          "included", implementation.LIST_SECONDS + base_conflict.SHARED_FOR <= 45 < 60)

    for operation, asked in (("settle", (A_COMMIT, A_CHANGE, "wait", "synchronize")),
                             ("conclusion", (A_RUN, "yes"))):
        looked: list[str] = []

        def breaks_once(commit: str, seen: list[str] = looked) -> commit_tree.Place | None:
            seen.append(commit)
            if len(seen) == 1:
                raise commit_tree.Unread("`git worktree` failed")
            return commit_tree.Place("/a/tree", WORK_BRANCH, True)

        clock.now, clock.paused = 0.0, []
        _standing()
        implementation.PLACE = breaks_once
        host = _Host(_settling(pending, None, {
            "/cancel": "", "actions/runs?branch=": {"workflow_runs": THE_BRANCH},
            f"actions/runs/{A_RUN}": _run_record(conclusion=None)}))
        read = _port(host, STATING_RUNS).invoke(operation, *asked).result
        check(f"`{operation}` looks for the commit's tree again on the pass after a failed one",
              _member(read, "merge_state") == "conflicting"
              and clock.paused == [implementation.LIST_SECONDS]
              and _runs_in(_member(read, "cancelled"), "cancelled") == ["1", "2", "3"], repr(read))

        def finds_none_later(commit: str, seen: list[str] = looked) -> commit_tree.Place | None:
            seen.append(commit)
            if len(seen) == 1:
                raise commit_tree.Unread("`git worktree` failed")
            return None

        looked.clear()
        implementation.PLACE = finds_none_later
        clock.now, clock.paused = 0.0, []
        read = _port(host, STATING_RUNS).invoke(operation, *asked).result
        check(f"and `{operation}` no longer names the failed look-up once one has answered",
              len(looked) == 2 and isinstance(read, dict) and "base_unread" not in read, repr(read))

    def breaks(_commit: str) -> commit_tree.Place | None:
        raise commit_tree.Unread("`git worktree` failed")

    implementation.CLOCK, implementation.PAUSE = clock, clock.pause
    clock.now, clock.paused = 0.0, []
    implementation.PLACE = breaks
    host = _Host(_settling(pending))
    read = _port(host, STATING_RUNS).invoke(
        "settle", A_COMMIT, A_CHANGE, "wait", "synchronize").result
    check("a wait that could not find the commit's tree says so and is ended by nothing",
          _within("`git worktree` failed", _member(read, "base_unread")) and not host.writing,
          repr(read))
    try:
        _port(host, STATING_RUNS).invoke("cancel", A_COMMIT)
        told = ""
    except config.ConfigError as error:
        told = str(error)
    check("and a cancel there is refused as unread, never as on no branch here",
          "could not be read" in told and "no branch" not in told, told)
    _standing()

    def unknown(_tree: str, _older: str, _newer: str) -> bool:
        raise commit_tree.Unread("`git merge-base` did not answer")

    implementation.CARRIES = unknown
    done = _port(_branch_host(), STATING_RUNS).invoke("cancel", A_COMMIT).result
    check("a run whose commit could not be placed is named as refused",
          _runs_in(done, "refused") == ["3", "4"] and _runs_in(done, "cancelled") == ["1", "2"],
          repr(done))
    read, host = waited([conflicts], "conclusion", A_RUN, "yes", more={
        f"actions/runs/{A_RUN}": _run_record(name=DEPLOYS, conclusion=None)})
    check("a wait on a deploy's run is not ended by a conflict",
          clock.now >= implementation.WATCH_SECONDS and not host.writing, repr(read))


def self_test() -> int:
    failures = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal failures
        if condition:
            print(f"  ok    {label}")
        else:
            failures += 1
            print(f"  FAIL  {label}{': ' + detail if detail else ''}")

    def refused(call: Callable[[], object]) -> str | None:
        """The key a call refuses on, or what it did instead.

        ⛔ Every exception and not only `ConfigError`: a guard removed while
        planting leaves the next line raising something else, and a traceback out
        of here would end the report before the assertion that exists for it.
        """
        try:
            call()
        except config.ConfigError as error:
            return error.key
        except Exception as error:  # noqa: BLE001 -- see the docstring
            return f"<raised {type(error).__name__}: {error}>"
        return None

    def message(call: Callable[[], object]) -> str:
        try:
            call()
        except Exception as error:  # noqa: BLE001 -- a message, whatever it was
            return str(error)
        return ""

    def answer(outcome: port.Outcome) -> dict[str, object]:
        """What an operation answered, as a mapping whatever it did.

        ⛔ Every read of a result goes through this. A `.result[...]` on an
        outcome that did not perform raised where the comparison was, so a
        regression in one arm ended the whole run with a `TypeError` instead of
        reddening a line -- measured, with thirty-odd assertions never reached and
        no count printed. The empty mapping fails a comparison; it does not raise.
        """
        result: object = getattr(outcome, "result", None)
        if isinstance(result, dict):
            mapping: dict[str, object] = result
            return mapping
        return {}

    def position(calls: list[str], fragment: str) -> int:
        """Where a call sits in what was asked, or -1 where it was never asked.

        ⛔ Grounded for the reason above: `next(...)` with no default raised
        `StopIteration` out of the suite when the arm under test stopped making
        the call, which is the one failure the harness exists to not have.
        """
        for index, shown in enumerate(calls):
            if fragment in shown:
                return index
        return -1

    was = implementation.TRANSPORT
    implementation.PLACE = lambda _commit: None
    # ⛔ From the first check on: every wait in this kind is paced, so a check
    # asking for one before the clock is planted would sleep for real.
    clock = _Clock()
    implementation.CLOCK = clock
    implementation.PAUSE = clock.pause
    try:
        spec = port.port_spec(PORT)
        operations = f"{spec.prefix}.operations"

        # Every operation § 29 states is implemented, asserted as a **relation**
        # against the surface's own list rather than as a count or a list of
        # names: a number here would be wrong the next time the section grows.
        host = _Host(_answers())
        here = _port(host)
        check(
            "this host implements every operation the surface states",
            all(here.implements(operation) for operation in here.stated),
            f"absent: {sorted(o for o in here.stated if not here.implements(o))!r}",
        )

        # --- the runs a commit has -----------------------------------------

        listed = here.invoke("runs_for_ref", A_COMMIT)
        check("a commit's runs are listed", listed.performed, str(listed))
        check(
            "and each is named by its workflow, which is what `host.checks` is keyed on",
            answer(listed)["runs"] == [{
                "workflow": A_WORKFLOW,
                "run": A_RUN,
                "attempt": 1,
                "created_at": "2026-03-04T10:00:00Z",
                "event": "pull_request",
            }],
            f"listed {answer(listed)!r}",
        )
        # ⛔ A branch is refused and an abbreviated commit is too. Both would be
        # accepted by the host's own filter and come back empty, which reads
        # exactly like a commit it made no run for -- precondition 2 answered
        # wrongly rather than unanswered.
        for given in (A_BRANCH, A_COMMIT[:7], "", "HEAD"):
            check(
                f"a listing keyed on {given!r} is refused, naming the operation",
                refused(_invoking(here, "runs_for_ref", given))
                == f"{operations}.runs_for_ref",
                f"reported {refused(_invoking(here, 'runs_for_ref', given))!r}",
            )
        # An empty listing is an answer: the capability is present, and what it
        # means is the caller's reading.
        empty = _Host(_answers({f"actions/runs?head_sha={A_COMMIT}": {"workflow_runs": []}}))
        quiet = _port(empty).invoke("runs_for_ref", A_COMMIT)
        check(
            "a commit with no run comes back as an empty list, not a failure",
            quiet.performed and answer(quiet)["runs"] == [],
            f"got {str(quiet)!r}",
        )
        # ⛔ And a body with no run list in it is **unestablished**, never empty.
        # The two are one key apart and read identically if they are not held
        # apart: a host that answered something else about this commit would
        # otherwise report precondition 2 unmet.
        shapeless = _Host(_answers({f"actions/runs?head_sha={A_COMMIT}": {"total": 0}}))
        broken = _port(shapeless).invoke("runs_for_ref", A_COMMIT)
        check(
            "a listing with no run list in it is a failed call and not an empty answer",
            broken.failed and not broken.performed,
            f"got {str(broken)!r}",
        )

        # --- a change's merge state, read before its runs --------------------
        #
        # ⛔ § 2: a conflicting change gets no run for its head, so a listing for
        # it comes back empty and a wait on it can never end. Measured on PR
        # #554, where exactly that wait was started.

        for words, reading in (
            (("CONFLICTING", "DIRTY"), "conflicting"),
            (("UNKNOWN", "DIRTY"), "conflicting"),
            (("CONFLICTING", "UNKNOWN"), "conflicting"),
            (("MERGEABLE", "CLEAN"), "not_conflicting"),
            (("MERGEABLE", "BEHIND"), "not_conflicting"),
            (("MERGEABLE", "BLOCKED"), "not_conflicting"),
            (("UNKNOWN", "UNKNOWN"), "uncomputed"),
            (("MERGEABLE", "UNKNOWN"), "uncomputed"),
        ):
            viewed = _Host(_answers(_view(*words)))
            state = _port(viewed).invoke("merge_state", A_CHANGE)
            check(
                f"a change the host states as {words!r} reads {reading}",
                state.performed and answer(state).get("merge_state") == reading,
                f"got {str(state)!r}",
            )
            check(
                f"and the host's own words do not leave the operation ({words!r})",
                not any(_within(word, str(answer(state))) for word in words),
                f"answered {answer(state)!r}",
            )
            check(
                f"and reading it writes nothing ({words!r})",
                viewed.writing == [],
                f"wrote {viewed.writing!r}",
            )
            # ⛔ The change's page is the host's own statement, carried whatever
            # the reading is, so the merge ask can quote it (§ The loop).
            check(
                f"and it carries the change's address as the host states it ({words!r})",
                answer(state).get("url") == A_CHANGE_URL,
                f"got {answer(state)!r}",
            )
            # ⛔ This fake answers the whole view whatever fields were asked for,
            # so the address above is only the host's where the call asks for it:
            # a real client hands back only the fields named after `--json`.
            check(
                f"and the change view asks the host for the address ({words!r})",
                all(
                    "url" in _json_fields(shown)
                    for shown in viewed.asked if VIEW in shown
                ),
                f"asked {viewed.asked!r}",
            )

        # ⛔ A view stating no address hands back none, never one composed from
        # the slug and the number: a composed page reads as one the host confirmed.
        addressless_view: config.Block = {
            "state": "OPEN",
            "mergeable": "MERGEABLE",
            "mergeStateStatus": "CLEAN",
            "headRefOid": A_COMMIT,
        }
        addressless = _port(_Host(_answers({VIEW: addressless_view}))).invoke(
            "merge_state", A_CHANGE
        )
        check(
            "a change view stating no address reads with `url` empty, not composed",
            addressless.performed
            and answer(addressless).get("merge_state") == "not_conflicting"
            and answer(addressless).get("url") is None
            and not _within(f"/pull/{A_CHANGE}", str(answer(addressless))),
            f"got {answer(addressless)!r}",
        )
        for closed in ("MERGED", "CLOSED"):
            check(
                f"and a {closed.lower()} change still carries its address",
                answer(_port(_Host(_answers(_view("UNKNOWN", "UNKNOWN", closed)))).invoke(
                    "merge_state", A_CHANGE
                )).get("url") == A_CHANGE_URL,
                "the address was dropped on a change that is not open",
            )

        # ⛔ An uncomputed state is read again inside the operation, a bounded
        # number of times, and handed back as uncomputed -- never as clean.
        pending = _Host(_answers(_view("UNKNOWN", "UNKNOWN")))
        unread = _port(pending).invoke("merge_state", A_CHANGE)
        check(
            "an uncomputed merge state is read again before it is handed back",
            sum(1 for shown in pending.asked if VIEW in shown) == implementation.MERGE_READS,
            f"read {pending.asked!r}",
        )
        check(
            "and comes back telling the caller to read it again",
            _within("read the merge state again", str(answer(unread).get("unanswered"))),
            f"got {answer(unread)!r}",
        )

        # ⚠️ Measured on this repository: a merged change answers the uncomputed
        # word on both fields for ever, so without its state it is *read again*
        # however many times it is read.
        for closed in ("MERGED", "CLOSED"):
            gone = _Host(_answers(_view("UNKNOWN", "UNKNOWN", closed)))
            ended = _port(gone).invoke("merge_state", A_CHANGE)
            check(
                f"a {closed.lower()} change reads not_open rather than uncomputed",
                answer(ended).get("merge_state") == "not_open",
                f"got {answer(ended)!r}",
            )
            check(
                f"and is read once, not re-read ({closed.lower()})",
                sum(1 for shown in gone.asked if VIEW in shown) == 1,
                f"read {gone.asked!r}",
            )

        # A view naming neither word is a failed call, never a clean change, and
        # so is one naming no state.
        viewless: list[tuple[config.Block, str]] = [
            ({"state": "OPEN", "headRefOid": A_COMMIT}, "no merge words"),
            ({"mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN"}, "no state word"),
        ]
        for body, what in viewless:
            wordless = _Host(_answers({VIEW: body}))
            silent = _port(wordless).invoke("merge_state", A_CHANGE)
            check(
                f"a change view with {what} in it is a failed call and not clean",
                silent.failed and not silent.performed,
                f"got {str(silent)!r}",
            )
        for given in ("", "main", "0", "pull/554"):
            check(
                f"a merge state asked of {given!r} is refused, naming the operation",
                refused(_invoking(here, "merge_state", given)) == f"{operations}.merge_state",
                f"reported {refused(_invoking(here, 'merge_state', given))!r}",
            )

        # ⛔ The planted case the item names: a conflicting change whose runs
        # are waited on. The watch is never asked of the host, and the listing
        # answers the conflict beside the empty list -- never the list alone.
        dirty = _Host(_answers({
            **_view("CONFLICTING", "DIRTY"),
            f"actions/runs?head_sha={A_COMMIT}": {"workflow_runs": []},
        }))
        on_dirty = _port(dirty)
        held_listing = on_dirty.invoke("runs_for_ref", A_COMMIT, A_CHANGE)
        held_wait = on_dirty.invoke("conclusion", A_RUN, "wait", A_CHANGE)
        check(
            "a conflicting change's runs are not waited on",
            position(dirty.asked, "run watch") == -1,
            f"asked {dirty.asked!r}",
        )
        check(
            "and its merge state is read before its runs are listed",
            0 <= position(dirty.asked, VIEW) < position(dirty.asked, "actions/runs?head_sha"),
            f"asked {dirty.asked!r}",
        )
        check(
            "and its empty listing reports the conflict rather than standing alone",
            answer(held_listing).get("merge_state") == "conflicting"
            and answer(held_listing).get("runs") == []
            and answer(held_listing).get("head") == A_COMMIT
            and _within("is the conflict", str(answer(held_listing).get("unanswered"))),
            f"got {answer(held_listing)!r}",
        )
        check(
            "and the wait reports the conflict with no reading",
            answer(held_wait).get("merge_state") == "conflicting"
            and answer(held_wait).get("reading") is None,
            f"got {answer(held_wait)!r}",
        )
        undecided = _Host(_answers(_view("UNKNOWN", "UNKNOWN")))
        on_undecided = _port(undecided)
        on_undecided.invoke("conclusion", A_RUN, "wait", A_CHANGE)
        check(
            "an uncomputed change's runs are not waited on either",
            position(undecided.asked, "run watch") == -1,
            f"asked {undecided.asked!r}",
        )

        # ⛔ A run another trigger made for a conflicting head exists, so it is
        # listed and, not waited on, read as it stands -- nothing is withheld.
        pushed = _Host(_answers(_view("CONFLICTING", "DIRTY")))
        on_pushed = _port(pushed)
        pushed_listing = on_pushed.invoke("runs_for_ref", A_COMMIT, A_CHANGE)
        pushed_read = on_pushed.invoke("conclusion", A_RUN, "no", A_CHANGE)
        check(
            "a conflicting change's existing runs are still listed beside the conflict",
            _count(answer(pushed_listing).get("runs")) == 1
            and answer(pushed_listing).get("merge_state") == "conflicting",
            f"got {answer(pushed_listing)!r}",
        )
        check(
            "and an existing run read without a wait keeps its reading",
            answer(pushed_read).get("reading") == "green",
            f"got {answer(pushed_read)!r}",
        )

        # ⛔ A view of another head is not a state for the commit being listed:
        # right after a push the view lags the branch.
        lagging = _Host(_answers({
            VIEW: {
                "state": "OPEN",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "headRefOid": A_COMMIT,
            },
            f"actions/runs?head_sha={ANOTHER_COMMIT}": {"workflow_runs": []},
        }))
        lagged = _port(lagging).invoke("runs_for_ref", ANOTHER_COMMIT, A_CHANGE)
        check(
            "a change view of another head is read again rather than stamped on this commit",
            sum(1 for shown in lagging.asked if VIEW in shown) == implementation.MERGE_READS,
            f"read {lagging.asked!r}",
        )
        check(
            "and comes back uncomputed, naming the head the host described",
            answer(lagged).get("merge_state") == "uncomputed"
            and answer(lagged).get("head") == A_COMMIT
            and _within("not yet precondition 2", str(answer(lagged).get("unanswered"))),
            f"got {answer(lagged)!r}",
        )

        # And a change that does not conflict is listed and waited on as before,
        # its merge state read first.
        clock.now, clock.paused = 0.0, []
        clean = _Host({
            **_answers(_view("MERGEABLE", "CLEAN")),
            f"actions/runs/{A_RUN}": _Sequence(
                _run_record(conclusion=None), _run_record(conclusion=PASSED)),
        })
        on_clean = _port(clean)
        clean_listing = on_clean.invoke("runs_for_ref", A_COMMIT, A_CHANGE)
        on_clean.invoke("conclusion", A_RUN, "wait", A_CHANGE)
        check(
            "a change that does not conflict has its merge state read before its runs",
            0 <= position(clean.asked, VIEW) < position(clean.asked, "actions/runs?head_sha"),
            f"asked {clean.asked!r}",
        )
        check(
            "and its runs are listed and waited on",
            _count(answer(clean_listing).get("runs")) == 1
            and sum(shown.endswith(f"actions/runs/{A_RUN}") for shown in clean.asked) == 2
            and clock.paused == [implementation.LIST_SECONDS]
            and position(clean.asked, "run watch") == -1,
            f"asked {clean.asked!r}",
        )
        check(
            "a listing asked without a change reads no merge state, as before",
            position(host.asked, VIEW) == -1,
            f"asked {host.asked!r}",
        )

        # --- a listing longer than one page ----------------------------------
        #
        # ⛔ This host caps a page, so the read that answers *every run the host
        # made for this commit* answered with the first hundred and said nothing
        # about it — three keys back and no count among them, where the `log`
        # operation beside it carries both. Measured on this port: a commit the
        # host stated 137 runs for came back as 100, which reports § 2's
        # precondition 2 unmet for a run that exists.
        paged = _Host(_answers(_pages(
            f"actions/runs?head_sha={A_COMMIT}",
            {"total_count": 137, "workflow_runs": _a_full_page(9000)},
            {"total_count": 137, "workflow_runs": _a_full_page(9100)[:37]},
        )))
        whole = _port(paged).invoke("runs_for_ref", A_COMMIT)
        check(
            "a listing longer than one page comes back whole",
            whole.performed and _count(answer(whole).get("runs", [])) == 137,
            f"got {_count(answer(whole).get('runs', []))} of 137",
        )
        check(
            "and the page after the first one was asked for",
            position(paged.asked, "page=2") >= 0,
            f"asked {paged.asked!r}",
        )
        # ⛔ And the walk stops rather than following a host that never ends a
        # listing — reported as a failed call, never as the pages that did come
        # back. A cap of its own reported quietly would reinstate the defect
        # above one page count further out.
        endless = _Host(_answers({
            f"actions/runs?head_sha={A_COMMIT}": {"workflow_runs": _a_full_page(9000)},
        }))
        forever = _port(endless).invoke("runs_for_ref", A_COMMIT)
        check(
            "a host that never ends a listing is a failed call, not the pages that came back",
            forever.failed and not forever.performed,
            f"got {str(forever)!r}",
        )
        check(
            "and the walk is bounded, so it stops rather than not coming back",
            len(endless.asked) == implementation.PAGES,
            f"walked {len(endless.asked)} of {implementation.PAGES}",
        )

        # --- how one concluded ---------------------------------------------

        host = _Host(_answers())
        here = _port(host)
        read = here.invoke("conclusion", A_RUN)
        check(
            "a run that executed a step and passed reads as green",
            read.performed and answer(read)["reading"] == host_checks.GREEN,
            f"read {answer(read)!r}",
        )
        # ⛔ The host's own conclusion word does not reach the caller. One word
        # arrives on several of the five readings, so a caller handed it would have to
        # make the distinction this port exists to make once.
        check(
            "and the host's conclusion word is nowhere in the answer",
            PASSED not in str(answer(read)),
            f"read {answer(read)!r}",
        )
        failed = _port(_Host(_answers({
            f"actions/runs/{A_RUN}": _run_record(conclusion="failure"),
        }))).invoke("conclusion", A_RUN)
        check(
            "a run that executed a step and did not pass reads as failed",
            answer(failed)["reading"] == host_checks.FAILED,
            f"read {answer(failed)!r}",
        )
        # ⛔ Zero **executed** steps, with a step list the host did state: skipped
        # steps ran nothing, so this is the never-started reading rather than a
        # count the host withheld.
        skipped = _port(_Host(_answers({
            f"actions/runs/{A_RUN}/jobs": _jobs([_step(SKIPPED), _step(None)]),
            f"actions/runs/{A_RUN}": _run_record(conclusion="cancelled"),
        }))).invoke("conclusion", A_RUN)
        check(
            "a run whose every step was skipped reads as never started",
            answer(skipped)["reading"] == host_checks.NEVER_STARTED,
            f"read {answer(skipped)!r}",
        )
        # ⛔ And the two shapes that are **unavailable** rather than zero, each
        # withholding the reading and naming precondition 3. Read as zero, each
        # would report the queue about a run that may have executed everything it
        # has -- the measured defect this arm exists for.
        no_job_list: config.Block = {"jobs": []}
        for label, jobs in (
            ("no job list", no_job_list),
            ("a job with no step list", _jobs([])),
        ):
            withheld = _port(_Host(_answers({
                f"actions/runs/{A_RUN}/jobs": jobs,
            }))).invoke("conclusion", A_RUN)
            check(
                f"{label} withholds the reading and names precondition 3",
                answer(withheld)["reading"] is None
                and _within("precondition 3", answer(withheld)["unanswered"]),
                f"read {answer(withheld)!r}",
            )
            check(
                f"and {label} is never read as the never-started reading",
                answer(withheld)["reading"] != host_checks.NEVER_STARTED,
                f"read {answer(withheld)!r}",
            )

        # A run the host has not concluded: precondition 4, and no watch unasked.
        unconcluded = _Host(_answers({
            f"actions/runs/{A_RUN}": _run_record(conclusion=None),
        }))
        waiting = _port(unconcluded).invoke("conclusion", A_RUN)
        check(
            "an unconcluded run withholds the reading and names precondition 4",
            answer(waiting)["reading"] is None
            and _within("precondition 4", answer(waiting)["unanswered"]),
            f"read {answer(waiting)!r}",
        )
        check(
            "and nothing was watched, the caller not having asked to wait",
            not any("run watch" in asked for asked in unconcluded.asked),
            f"asked {unconcluded.asked!r}",
        )
        # ⛔ Asked to wait, the run is read again at `LIST_SECONDS` until it
        # concludes: one request a pass, and never the client's own watch, which
        # polls every three seconds (issue 695).
        clock.now, clock.paused = 0.0, []
        watched = _Host({
            **_answers(),
            f"actions/runs/{A_RUN}": _Sequence(
                _run_record(conclusion=None), _run_record(conclusion=None),
                _run_record(conclusion="failure"),
            ),
        })
        waited = _port(watched).invoke("conclusion", A_RUN, "yes")
        run_reads = [
            shown for shown in watched.asked if shown.endswith(f"actions/runs/{A_RUN}")
        ]
        check(
            "asked to wait, no watch is asked of the host's client",
            not any("run watch" in asked for asked in watched.asked),
            f"asked {watched.asked!r}",
        )
        check(
            "and the run is read once a pass, each pass paced at the stated interval",
            len(run_reads) == 3 and clock.paused == [implementation.LIST_SECONDS] * 2,
            f"asked {watched.asked!r}, paused {clock.paused!r}",
        )
        check(
            "and a run that failed is still an answer rather than a failed call",
            waited.performed and answer(waited)["reading"] == host_checks.FAILED,
            f"got {str(waited)!r}",
        )
        check(
            "a conclusion asked for no run at all is refused, naming the operation",
            refused(lambda: here.invoke("conclusion", "  ")) == f"{operations}.conclusion",
        )

        # --- supersession: any event where a group is stated, else the same event

        # ⚠️ No `host.runner` at all: § 2 states that as no run of this project's
        # retiring one of another event, and a green run sends nobody to a fix, so
        # nothing is looked up. ⛔ Asserted on the **call** and not only on the
        # reading: a lookup made and discarded spends the request budget for nothing.
        no_group = _Host(_answers({
            f"actions/runs/{A_RUN}": _run_record(conclusion=PASSED),
            f"actions/runs/{A_RUN}/jobs": _jobs([_step(PASSED)]),
        }))
        _port(no_group, {"host.runner": None}).invoke("conclusion", A_RUN)
        check(
            "with no supersession group stated, no successor is looked up for a green run",
            not any("actions/workflows/" in asked for asked in no_group.asked),
            f"asked {no_group.asked!r}",
        )
        # Stated, a newer run of the same workflow for the same commit is the
        # successor, and the reading sends the reader to it.
        grouped: config.Block = {
            "host.runner": {
                "label": "<a label>",
                "concurrent_jobs": 1,
                "budget_minutes": 30,
                "supersedes": "<a group>",
            }
        }
        superseded = _port(
            _Host(_answers({
                f"actions/runs/{A_RUN}": _run_record(conclusion="cancelled"),
                WORKFLOW_RUNS: {"workflow_runs": [
                    _run_record(),
                    _run_record(id=int(A_SUCCESSOR), created_at="2026-03-04T11:00:00Z"),
                ]},
            })),
            grouped,
        ).invoke("conclusion", A_RUN)
        check(
            "with a group stated, a newer run for the same commit is the successor",
            answer(superseded)["reading"] == host_checks.SUPERSEDED
            and answer(superseded)["read_instead"] == A_SUCCESSOR,
            f"read {answer(superseded)!r}",
        )
        # And an older run is not a successor: the comparison is on when, not on
        # there being another run at all.
        older = _port(
            _Host(_answers({
                f"actions/runs/{A_RUN}": _run_record(conclusion="failure"),
                WORKFLOW_RUNS: {"workflow_runs": [
                    _run_record(id=6000, created_at="2026-03-04T09:00:00Z"),
                ]},
            })),
            grouped,
        ).invoke("conclusion", A_RUN)
        check(
            "while an older run for the same commit is not one",
            answer(older)["reading"] == host_checks.FAILED,
            f"read {answer(older)!r}",
        )

        # --- the log --------------------------------------------------------

        printed = "\n".join(f"line {number}" for number in range(1, 11))
        logged = _port(_Host({"run view": printed})).invoke("log", A_RUN, 3)
        check(
            "a log comes back as its tail",
            answer(logged)["text"] == "line 8\nline 9\nline 10",
            f"read {answer(logged)!r}",
        )
        # ⛔ Both counts, because a cut log that did not say so reads as the whole
        # of what the run printed -- and what a reader does with a log is conclude
        # from what is not in it.
        check(
            "with how many lines came back and how many there were",
            answer(logged)["lines"] == 3 and answer(logged)["of"] == 10,
            f"read {answer(logged)!r}",
        )
        whole = _port(_Host({"run view": printed})).invoke("log", A_RUN)
        check(
            "a log shorter than the tail asked for comes back whole, counts agreeing",
            answer(whole)["lines"] == 10 and answer(whole)["of"] == 10,
            f"read {answer(whole)!r}",
        )
        for lines_given in (0, -1, "some"):
            check(
                f"a log of {lines_given!r} lines is refused, naming the operation",
                refused(_invoking(here, "log", A_RUN, lines_given))
                == f"{operations}.log",
            )
        check(
            "a log asked for no run at all is refused, naming the operation",
            refused(lambda: here.invoke("log", "")) == f"{operations}.log",
        )

        # --- the read-only property ----------------------------------------
        #
        # ⛔ Asserted as a relation over every read this suite made: § 29 states
        # the property and this is where it can fail. A call that started writing
        # would redden here rather than in whatever it wrote.
        reading_only = _Host(_answers({"run view": printed}))
        only = _port(reading_only)
        only.invoke("runs_for_ref", A_COMMIT)
        only.invoke("conclusion", A_RUN)
        only.invoke("log", A_RUN)
        check(
            "the listing, the conclusion and the log make no call that writes",
            reading_only.writing == [],
            f"wrote with {reading_only.writing!r}",
        )
        check(
            "and they did make calls, so the assertion above is about something",
            len(reading_only.asked) >= 3,
            f"asked {reading_only.asked!r}",
        )

        # --- the dispatch and its go ---------------------------------------

        a_go = f"approved: run {A_WORKFLOW} against {A_BRANCH} with env=staging"
        sent = _Host({"workflow run": ""})
        started = _port(sent).invoke(
            "dispatch", A_WORKFLOW, A_BRANCH, a_go, "env=staging"
        )
        check("a dispatch with a go that names it goes through", started.performed, str(started))
        check(
            "and it is the one call on this port that writes",
            sent.writing == sent.asked and len(sent.writing) == 1,
            f"asked {sent.calls!r}",
        )
        check(
            "the workflow, the ref and each typed input reach the host",
            all(
                token in sent.asked[0]
                for token in (A_WORKFLOW, A_BRANCH, "--field", "env=staging")
            ),
            f"asked {sent.asked!r}",
        )
        # ⛔ No run id is invented. The client prints none for a dispatch, and a
        # report naming a run nobody can read is worse than one naming none.
        check(
            "and the answer names how to find the run rather than inventing its id",
            answer(started)["find_it_with"] == "runs_for_ref"
            and not _within("run", started.result),
            f"answered {answer(started)!r}",
        )

        # ⛔ Every refusal below happens **before** the write. A rail that refused
        # after dispatching would be a rail that reported a refusal and started a
        # run, which is the one outcome worse than no rail at all.
        dispatches: tuple[tuple[str, Callable[[_Host], tuple[str, ...]]], ...] = (
            ("no go at all", lambda h: (A_WORKFLOW, A_BRANCH, "")),
            ("a go naming another ref", lambda h: (
                A_WORKFLOW, A_BRANCH, f"approved: {A_WORKFLOW} against release/last-week"
            )),
            ("a go naming another workflow", lambda h: (
                A_WORKFLOW, A_BRANCH, f"approved: Something Else against {A_BRANCH}"
            )),
            ("a go that does not name an input's value", lambda h: (
                A_WORKFLOW, A_BRANCH, f"approved: {A_WORKFLOW} against {A_BRANCH}",
                "env=production",
            )),
            # ⛔ The four shapes a substring test let through, each measured: a go
            # written for a longer ref, a ref that is a word inside the go's own
            # prose, an input value spelled by letters of the workflow name, and
            # an input sent with no value at all. Every one of them is an approval
            # obtained for one dispatch clearing another.
            ("a go for a ref this one is a prefix of", lambda h: (
                A_WORKFLOW, A_BRANCH,
                f"approved: run {A_WORKFLOW} against {A_BRANCH}-week",
            )),
            ("a go whose prose contains the ref as a fragment", lambda h: (
                A_WORKFLOW, "main",
                f"approved: run {A_WORKFLOW} against the maintenance branch",
            )),
            ("an input value spelled inside the workflow's own name", lambda h: (
                A_WORKFLOW, A_BRANCH, f"approved: {A_WORKFLOW} against {A_BRANCH}",
                f"mode={A_WORKFLOW[2:5].lower()}",
            )),
            ("an input sent with an empty value and named nowhere in the go", lambda h: (
                A_WORKFLOW, A_BRANCH, f"approved: {A_WORKFLOW} against {A_BRANCH}",
                "dry_run=",
            )),
            ("a commit where a branch belongs", lambda h: (
                A_WORKFLOW, A_COMMIT, f"approved: {A_WORKFLOW} against {A_COMMIT}"
            )),
            ("an input that is not `name=value`", lambda h: (
                A_WORKFLOW, A_BRANCH, f"approved: {A_WORKFLOW} against {A_BRANCH}", "production"
            )),
            ("no workflow at all", lambda h: ("", A_BRANCH, "approved")),
        )
        for label, call in dispatches:
            attempted = _Host({"workflow run": ""})
            at = _port(attempted)
            reported = refused(_invoking(at, "dispatch", *call(attempted)))
            check(
                f"a dispatch with {label} is refused, naming the operation",
                reported == f"{operations}.dispatch",
                f"reported {reported!r}",
            )
            check(
                f"and {label} starts nothing",
                attempted.calls == [],
                f"asked {attempted.calls!r}",
            )
        # ⚠️ The refusal does not compose the sentence that would satisfy it: a
        # refusal handing back the string to repeat is a form to fill in rather
        # than an approval to have obtained.
        said = message(lambda: _port(_Host({"workflow run": ""})).invoke(
            "dispatch", A_WORKFLOW, A_BRANCH, f"approved: {A_WORKFLOW} against release/old"
        ))
        check(
            "and the refusal names what was missing rather than the go to pass",
            "the ref" in said and A_BRANCH not in said,
            f"said {said!r}",
        )
        # ⛔ An input with an empty value is held by its **name**, and a go that
        # names it clears it. An empty value is no no-op on this host -- it
        # overrides the workflow's declared default -- so the arm that exempted it
        # let an approval for one dispatch clear a dispatch that flipped every
        # defaulted input.
        empty_value = _Host({"workflow run": ""})
        with_blank = _port(empty_value).invoke(
            "dispatch", A_WORKFLOW, A_BRANCH,
            f"approved: {A_WORKFLOW} against {A_BRANCH} with note= cleared", "note=",
        )
        check(
            "an input with an empty value goes through where the go names the input",
            with_blank.performed and answer(with_blank)["inputs"] == {"note": ""},
            f"got {str(with_blank)!r}",
        )
        # ⛔ And the whole-token rule the other way: a go that names each thing
        # exactly clears the dispatch, so the rule above is not simply refusing
        # everything. A slashed ref and a dotted value stay one token each.
        exact = _Host({"workflow run": ""})
        through = _port(exact).invoke(
            "dispatch", A_WORKFLOW, A_BRANCH,
            f"go: {A_WORKFLOW} at {A_BRANCH}, env=staging, build=1.2.3",
            "env=staging", "build=1.2.3",
        )
        check(
            "a go naming each token exactly clears the dispatch",
            through.performed
            and answer(through)["inputs"] == {"env": "staging", "build": "1.2.3"},
            f"got {str(through)!r}",
        )

        # --- the re-run and its go -----------------------------------------
        #
        # ⛔ § 29's second write, held like the dispatch: a go naming the run's id
        # as a whole token makes exactly one writing call, and every refusal
        # happens before any call at all.
        again = _Host({"run rerun": ""})
        restarted = _port(again).invoke("rerun", A_RUN, f"yes, re-run {A_RUN}")
        check("a re-run with a go naming its id goes through", restarted.performed,
              str(restarted))
        check(
            "and it makes exactly one call, a writing one carrying `run rerun <run>`",
            again.writing == again.asked and len(again.writing) == 1
            and f"run rerun {A_RUN}" in again.asked[0],
            f"asked {again.calls!r}",
        )
        check(
            "and the answer says the same run is read again with settle",
            answer(restarted)["find_it_with"] == "settle"
            and answer(restarted)["run"] == A_RUN,
            f"answered {answer(restarted)!r}",
        )
        shorter = A_RUN[: len(A_RUN) - 1]
        reruns: tuple[tuple[str, tuple[str, str]], ...] = (
            ("no go at all", (A_RUN, "")),
            ("a go naming another run", (A_RUN, "yes, re-run 1")),
            ("a go naming a run this id is a prefix of", (A_RUN, f"yes, re-run {A_RUN}7")),
            ("a go naming a run that is a prefix of this id", (A_RUN, f"yes, re-run {shorter}")),
            ("a blank run", ("", "yes")),
            ("a run that is not a number", ("latest", "yes, re-run latest")),
        )
        for label, (a_run, a_go_for) in reruns:
            attempted = _Host({"run rerun": ""})
            reported = refused(_invoking(_port(attempted), "rerun", a_run, a_go_for))
            check(
                f"a re-run with {label} is refused, naming the operation",
                reported == f"{operations}.rerun",
                f"reported {reported!r}",
            )
            check(f"and {label} starts nothing", attempted.calls == [],
                  f"asked {attempted.calls!r}")
        said_rerun = message(lambda: _port(_Host({"run rerun": ""})).invoke(
            "rerun", A_RUN, "yes, re-run 1"
        ))
        check(
            "and the re-run's refusal does not compose the go that would satisfy it",
            A_RUN not in said_rerun,
            f"said {said_rerun!r}",
        )

        # --- the host that does not answer ---------------------------------
        #
        # ⛔ A failed call and never the stated fallback: the capability is there
        # and the call did not go through, which § 3 holds apart from an absence
        # because a role that took the fallback would be acting on a decision
        # nobody made.
        unreachable = _port(_Host(_answers(), fail_on="actions/runs?head_sha"))
        outcome = unreachable.invoke("runs_for_ref", ANOTHER_COMMIT)
        check(
            "a host that does not answer comes back as a failed outcome",
            outcome.failed and not outcome.performed,
            f"got {str(outcome)!r}",
        )
        check(
            "with the host's own words rather than the surface's fallback",
            "the host said no" in outcome.detail
            and outcome.detail != unreachable.fallback("runs_for_ref"),
            f"got {outcome.detail!r}",
        )
        check(
            "while the capability still reads as present",
            unreachable.implements("runs_for_ref"),
        )

        # The repository's shape, which nothing else checks.
        check(
            "a repository that is not `owner/name` is refused, naming the key",
            refused(
                lambda: _port(_Host(_answers()), {"host.repo": "not-a-pair"})
                .invoke("conclusion", A_RUN)
            )
            == "host.repo",
        )
        # ⛔ And a direct call bypassing the port is refused — asserted **after a
        # successful invocation** and with nothing reset by hand. The bound
        # configuration used to outlive the call, so this refusal was reachable
        # only in a process that had never invoked anything, while a real process
        # answered a direct call out of whichever project was last.
        _port(_Host(_answers())).invoke("runs_for_ref", A_COMMIT)
        check(
            "an operation called directly after an invocation is refused, naming the port",
            refused(lambda: implementation.runs_for_ref(A_COMMIT)) == PORT,
            "the configuration outlived the call, so a direct call answered",
        )

        # --- a body the host answers with and this reader cannot walk --------
        #
        # ⛔ Each of these used to reach a role as a raw `AttributeError`: the
        # envelope was guarded and its members were not. A traceback is the one
        # thing this package may not hand a role, and `Port.invoke` converts only
        # `HostUnavailable`.
        bodies: tuple[tuple[str, str, tuple[str, ...], config.Block], ...] = (
            ("a run record that is not an object", "conclusion", (A_RUN,),
             {f"actions/runs/{A_RUN}": ["not", "an", "object"]}),
            ("a run listing that is not an object", "runs_for_ref", (A_COMMIT,),
             {f"actions/runs?head_sha={A_COMMIT}": ["nope"]}),
            ("a run list that is not a list", "runs_for_ref", (A_COMMIT,),
             {f"actions/runs?head_sha={A_COMMIT}": {"workflow_runs": {"7001": {}}}}),
            ("a listed run the host named nothing for", "runs_for_ref", (A_COMMIT,),
             {f"actions/runs?head_sha={A_COMMIT}": {"workflow_runs": [{}]}}),
            ("a jobs body that is not an object", "conclusion", (A_RUN,),
             {f"actions/runs/{A_RUN}/jobs": ["queued"]}),
            ("a job that is not an object", "conclusion", (A_RUN,),
             {f"actions/runs/{A_RUN}/jobs": {"jobs": ["queued"]}}),
            ("a step list that is not a list", "conclusion", (A_RUN,),
             {f"actions/runs/{A_RUN}/jobs": {"jobs": [{"steps": "none"}]}}),
        )
        for label, operation, args, answers in bodies:
            unwalked = _port(_Host(_answers(answers))).invoke(operation, *args)
            check(
                f"{label} is a failed call rather than a traceback",
                not unwalked.performed and unwalked.failed,
                f"got {str(unwalked)!r}",
            )

        # --- a wait that runs out --------------------------------------------
        #
        # ⛔ A run still unconcluded at the bound is the wait running out, said
        # as that with precondition 4, and never an invitation to ask for the
        # wait the caller just asked for.
        clock.now, clock.paused = 0.0, []
        never = _Host(_answers({f"actions/runs/{A_RUN}": _run_record(conclusion=None)}))
        ran_out_of = _port(never).invoke("conclusion", A_RUN, "yes")
        check(
            "a wait on a run that never concludes ends at the bound as timed out",
            ran_out_of.performed and answer(ran_out_of).get("timed_out") is True
            and answer(ran_out_of)["reading"] is None
            and _within("precondition 4", answer(ran_out_of)["unanswered"])
            and clock.now >= implementation.WATCH_SECONDS,
            f"got {str(ran_out_of)!r}",
        )
        check(
            "and does not tell the caller to ask for the wait they asked for",
            "ask for the wait" not in str(answer(ran_out_of).get("unanswered")),
            f"got {answer(ran_out_of)!r}",
        )
        check(
            "and its reads keep the bound: one a pass, never faster than the interval",
            all(seconds == implementation.LIST_SECONDS for seconds in clock.paused)
            and sum(
                shown.endswith(f"actions/runs/{A_RUN}") for shown in never.asked
            ) == len(clock.paused) + 1,
            f"paused {clock.paused!r}",
        )

        # --- the step count's own two readings -------------------------------
        #
        # ⛔ A step that **started** counts. Reading the conclusion alone counted
        # a run cut off mid-step as having executed nothing, which is the
        # never-started reading about a run that reached a runner and ran.
        running = _port(_Host(_answers({
            f"actions/runs/{A_RUN}/jobs": _jobs([_step(None, RUNNING), _step(None, QUEUED)]),
            f"actions/runs/{A_RUN}": _run_record(conclusion=CANCELLED),
        }))).invoke("conclusion", A_RUN)
        check(
            "a step the host reports running counts as executed",
            answer(running)["steps"] == 1
            and answer(running)["reading"] != host_checks.NEVER_STARTED,
            f"read {answer(running)!r}",
        )
        # And a step still queued does not, which is what keeps the arm above
        # from counting everything.
        queued = _port(_Host(_answers({
            f"actions/runs/{A_RUN}/jobs": _jobs([_step(None, QUEUED)]),
            f"actions/runs/{A_RUN}": _run_record(conclusion=CANCELLED),
        }))).invoke("conclusion", A_RUN)
        check(
            "while a step still queued does not",
            answer(queued)["steps"] == 0
            and answer(queued)["reading"] == host_checks.NEVER_STARTED,
            f"read {answer(queued)!r}",
        )
        # ⛔ And the count is over **every** job, not over the first page of them.
        # This is the worse half of the paging defect above: a listing cut short
        # reports precondition 2 unmet for a run that exists, while a job list cut
        # short answers precondition **3** with a number that is simply wrong —
        # the one direction `_executed` keeps `None` to avoid. ⚠️ And it is the
        # reachable half: a matrix expands to a job per combination, so one
        # workflow passes the cap without the repository being large.
        across = _port(_Host(_answers({**_pages(
            f"actions/runs/{A_RUN}/jobs",
            _jobs(*([_step(PASSED)] for _ in range(implementation.PAGE))),
            _jobs(*([_step(PASSED)] for _ in range(50))),
        ), f"actions/runs/{A_RUN}": _run_record()}))).invoke("conclusion", A_RUN)
        check(
            "the step count is over every job and not over the first page of them",
            answer(across)["steps"] == implementation.PAGE + 50,
            f"read {answer(across).get('steps')!r} of {implementation.PAGE + 50}",
        )

        # --- the successor, at the two edges the timestamp cannot decide -----
        #
        # ⛔ This host states a run's creation to the second, so a successor
        # landing in the same second compared equal and was missed — and the miss
        # reads as `failed`, the one of § 2's four that is about the change, so a
        # reviewer spends a fix cycle on a run a successor already retired.
        same_second = _port(
            _Host(_answers({
                f"actions/runs/{A_RUN}": _run_record(conclusion=CANCELLED),
                WORKFLOW_RUNS: {"workflow_runs": [
                    _run_record(),
                    _run_record(id=int(A_SUCCESSOR)),
                ]},
            })),
            _runner(),
        ).invoke("conclusion", A_RUN)
        check(
            "a successor created in the same second is still the successor",
            answer(same_second)["reading"] == host_checks.SUPERSEDED
            and answer(same_second)["read_instead"] == A_SUCCESSOR,
            f"read {answer(same_second)!r}",
        )
        # ⛔ And a candidate the host numbered nothing for is skipped rather than
        # named: composing one anyway sent a reader to a run called `None`, whose
        # string is truthy and passes the blank-successor refusal one module over.
        unnumbered = _port(
            _Host(_answers({
                f"actions/runs/{A_RUN}": _run_record(conclusion=FAILED),
                WORKFLOW_RUNS: {"workflow_runs": [
                    _run_record(id=None, created_at="2026-03-04T11:00:00Z"),
                ]},
            })),
            _runner(),
        ).invoke("conclusion", A_RUN)
        check(
            "a newer run the host numbered nothing for is no successor",
            answer(unnumbered)["reading"] == host_checks.FAILED
            and answer(unnumbered)["read_instead"] is None,
            f"read {answer(unnumbered)!r}",
        )
        # ⛔ And a successor on a page after the first is still the successor. The
        # miss this closes is the one the docstring above names the cost of: a
        # retired run read as `failed` sends a reviewer to spend a fix cycle on a
        # run a newer one already replaced, and a workflow re-run often enough for
        # one commit is exactly the case a supersession group is configured for.
        later_page = _port(
            _Host(_answers({**_pages(
                f"actions/workflows/{A_WORKFLOW_ID}/runs?head_sha={A_COMMIT}",
                {"workflow_runs": [
                    _run_record(id=6000 + n, created_at="2026-03-04T09:00:00Z")
                    for n in range(implementation.PAGE)
                ]},
                {"workflow_runs": [
                    _run_record(id=int(A_SUCCESSOR), created_at="2026-03-04T11:00:00Z"),
                ]},
            ),
                f"actions/runs/{A_RUN}": _run_record(conclusion=FAILED),
            })),
            _runner(),
        ).invoke("conclusion", A_RUN)
        check(
            "a successor on a page after the first is still the successor",
            answer(later_page)["reading"] == host_checks.SUPERSEDED
            and answer(later_page)["read_instead"] == A_SUCCESSOR,
            f"read {answer(later_page)!r}",
        )
        # ⛔ A runner block stating no group looks nothing up for a run that passed,
        # which is the arm between *no block* and *a group*: § 2 makes the omission
        # of `supersedes` the statement that no run retires one of another event,
        # and a green reading sends nobody to a fix.
        ungrouped = _Host(_answers({
            f"actions/runs/{A_RUN}": _run_record(conclusion=PASSED),
        }))
        _port(ungrouped, _runner(supersedes=None)).invoke("conclusion", A_RUN)
        check(
            "a runner stated with no supersession group looks up no successor for a green run",
            position(ungrouped.asked, "actions/workflows/") < 0,
            f"asked {ungrouped.asked!r}",
        )
        # ⛔ With no group, a newer run of the same event retires a failed one -- a body
        # edit running a workflow again on an unmoved head -- and one of another
        # event does not.
        for label, event, retired in (
                ("with no group, a newer run of the same event retires a failed one",
                 "pull_request", True),
                ("with no group, a newer run of another event retires nothing",
                 "push", False)):
            rerun = _port(
                _Host(_answers({
                    f"actions/runs/{A_RUN}": _run_record(conclusion="failure"),
                    WORKFLOW_RUNS: {"workflow_runs": [
                        _run_record(conclusion="failure"),
                        _run_record(id=int(A_SUCCESSOR), created_at="2026-03-04T11:00:00Z",
                                    event=event),
                    ]},
                })),
                _runner(supersedes=None),
            ).invoke("conclusion", A_RUN)
            read_rerun = answer(rerun)
            check(
                label,
                (read_rerun["reading"] == host_checks.SUPERSEDED
                 and read_rerun["read_instead"] == A_SUCCESSOR) if retired
                else read_rerun["reading"] != host_checks.SUPERSEDED,
                f"read {read_rerun!r}",
            )
        # ⛔ § 2's group per pull request widens a successor only to the runs a pull
        # request started: they share the group, and a push or a manual run falls back
        # to a group of its own, so it cannot have retired a pull request's run. ⚠️ Both
        # arms, because the widening carried over from the named form passes the first
        # alone -- measured by review, the push arm read superseded.
        for label, event, retired in (
                ("with a group per pull request, a newer run of another pull request "
                 "event retires a failed one", "pull_request_review", True),
                ("with a group per pull request, a newer push run retires nothing",
                 "push", False),
                ("with a group per pull request, a newer manual run retires nothing",
                 "workflow_dispatch", False)):
            per_pull_request = answer(_port(
                _Host(_answers({
                    f"actions/runs/{A_RUN}": _run_record(conclusion="failure"),
                    WORKFLOW_RUNS: {"workflow_runs": [
                        _run_record(conclusion="failure"),
                        _run_record(id=int(A_SUCCESSOR), created_at="2026-03-04T11:00:00Z",
                                    event=event),
                    ]},
                })),
                _runner(supersedes={"per": "pull_request"}),
            ).invoke("conclusion", A_RUN))
            check(
                label,
                (per_pull_request["reading"] == host_checks.SUPERSEDED
                 and per_pull_request["read_instead"] == A_SUCCESSOR) if retired
                else per_pull_request["reading"] != host_checks.SUPERSEDED,
                f"read {per_pull_request!r}",
            )

        # --- what writes, read off the call and not off a keyword ------------
        #
        # ⛔ The read-only property used to be held against the flag rather than
        # the command: a `run rerun` and an `api --method DELETE` added to a read
        # were recorded as reads, and the assertion stayed green. Both directions
        # of the disagreement are refused now.
        declarations: tuple[tuple[str, list[str], bool], ...] = (
            ("a writing call declared as a read", ["run", "rerun", A_RUN], False),
            ("a destructive endpoint declared as a read",
             ["api", "--method", "DELETE", f"repos/o/r/actions/runs/{A_RUN}"], False),
            ("a read declared as a write", ["api", f"repos/o/r/actions/runs/{A_RUN}"], True),
        )
        for label, call_args, declared in declarations:
            _port(_Host(_answers()))
            reported = refused(
                functools.partial(implementation._host, call_args, writes=declared, parse=False)
            )
            check(
                f"{label} is refused, naming the operation list",
                reported == operations,
                f"reported {reported!r}",
            )
        # And the dispatch's own call reads as a write by its command, so the
        # refusal above is not simply refusing everything.
        check(
            "the dispatch's own call reads as a write off the command itself",
            bool(
                implementation._writes(["workflow", "run", A_WORKFLOW])
                and not implementation._writes(["api", "repos/o/r/actions/runs"])
            ),
        )
        # ⛔ And the one call this derivation cannot place is refused rather than
        # assumed harmless: a mutation and a query reach the query interface the
        # same way, so nothing in the call says which it is.
        _port(_Host(_answers()))
        unclassifiable = refused(
            lambda: implementation._host(
                ["api", "graphql", "-f", "query={ checkSuites { nodes { conclusion } } }"],
                parse=False,
            )
        )
        check(
            "a query-interface call is refused as unclassifiable, naming the operation list",
            unclassifiable == operations,
            f"reported {unclassifiable!r}",
        )

        # --- the log's two refusals, which are two and not one ---------------
        check(
            "a tail this reader cannot parse is refused as that rather than as zero",
            "whole number" in message(
                lambda: _port(_Host({"run view": "x"})).invoke("log", A_RUN, "3.9")
            ),
            message(lambda: _port(_Host({"run view": "x"})).invoke("log", A_RUN, "3.9")),
        )

        # --- a run's identifier is text in every answer ----------------------
        #
        # ⚠️ A consumer carries an id from the listing into a reading, so the two
        # have to be the same kind of value.
        listing = answer(_port(_Host(_answers())).invoke("runs_for_ref", A_COMMIT))
        check(
            "a run's identifier comes back as text, as every other answer carries it",
            bool(listing["runs"] and isinstance(_member(_member(listing["runs"], 0), "run"), str)),
            f"listed {listing!r}",
        )

        # --- settle: every reached run, existing and concluded ---------------
        clock = _Clock()
        implementation.CLOCK = clock
        implementation.PAUSE = clock.pause
        # ⛔ With no group stated, a failed run a newer run of the same workflow and
        # event re-answered on the same commit reads superseded, never failed; one
        # of another event still reads failed.
        red: list[config.Block] = [{"status": "COMPLETED", "conclusion": "FAILURE"}]
        for label, event, retired in (
                ("settle reads a failed run re-answered by the same event as superseded",
                 "pull_request", True),
                ("settle reads a failed run beside another event's newer run as failed",
                 "push", False)):
            rerun_listing = _listing(
                _suite(A_RUN, A_WORKFLOW, conclusion="FAILURE", steps=red),
                _suite(A_SUCCESSOR, A_WORKFLOW, created_at="2026-03-04T11:00:00Z",
                       event=event),
                _suite(SECOND_RUN, SECOND_WORKFLOW))
            rerun_answer = answer(_port(_Host(_settling(rerun_listing)), TWO_REACHING).invoke(
                "settle", A_COMMIT, A_CHANGE))
            first = [run for run in _as_list(rerun_answer.get("runs"))
                     if _member(run, "run") == A_RUN]
            check(
                label,
                bool(first) and (_member(first[0], "reading") == host_checks.SUPERSEDED) is retired,
                f"answered {rerun_answer!r}",
            )
        both = _listing(_suite(A_RUN, A_WORKFLOW), _suite(SECOND_RUN, SECOND_WORKFLOW))
        host = _Host(_settling(both))
        settled = answer(_port(host, TWO_REACHING).invoke("settle", A_COMMIT, A_CHANGE))
        readings = [_member(run, "reading") for run in _as_list(settled.get("runs"))]
        check(
            "settle reads every reached run's reading from the commit's listing",
            settled.get("settled") is True and settled.get("ended") == "settled"
            and readings == [host_checks.GREEN, host_checks.GREEN],
            f"answered {settled!r}",
        )
        # ⛔ The acceptance's third plant: a conclusion read per run.
        per_run = [shown for shown in host.asked if "actions/runs/" in shown]
        check(
            "settle makes no request per run to read conclusions or steps",
            not per_run and sum(GRAPHQL in shown for shown in host.asked) == 1,
            f"asked {host.asked!r}",
        )
        check(
            "settle's query is placed as a read, and the run port writes nothing",
            not host.writing,
            f"wrote {host.writing!r}",
        )
        check(
            "settle addresses the configured repository in every call",
            all(
                (f"owner={owner} " in shown and f"name={name} " in shown)
                if GRAPHQL in shown else A_REPO in shown
                for shown in host.asked
                for owner, name in [A_REPO.split("/")]
            ),
            f"asked {host.asked!r}",
        )

        # A page of suites names a cursor, and the walk follows it.
        suite_pages = _Host(_settling(_listing(_suite(SECOND_RUN, SECOND_WORKFLOW))))
        suite_pages.answers = {
            f"after={A_CURSOR}": _listing(_suite(SECOND_RUN, SECOND_WORKFLOW)),
            **suite_pages.answers,
        }
        suite_pages.answers[GRAPHQL] = _listing(_suite(A_RUN, A_WORKFLOW), cursor=A_CURSOR)
        walked = answer(_port(suite_pages, TWO_REACHING).invoke("settle", A_COMMIT, A_CHANGE))
        check(
            "settle walks every page of the commit's suites",
            walked.get("settled") is True and _count(walked.get("runs")) == 2,
            f"answered {walked!r}",
        )

        # ⛔ The acceptance's second plant: a wait that ends while a reached
        # workflow has no run. The listing never gains the second run, so the
        # wait runs to its bound and says so.
        clock.now, clock.paused = 0.0, []
        partial = _Host(_settling(_listing(_suite(A_RUN, A_WORKFLOW))))
        short = answer(_port(partial, TWO_REACHING).invoke("settle", A_COMMIT, A_CHANGE, "wait"))
        check(
            "a wait never ends while a reached workflow has no run, and its timeout says so",
            short.get("settled") is False and short.get("ended") == "timed_out"
            and short.get("missing") == [SECOND_WORKFLOW]
            and _within("ran out", short.get("unanswered", "")),
            f"answered {short!r}",
        )
        check(
            "the wait for a run not yet created is paced, never spun",
            bool(clock.paused) and all(
                seconds == implementation.LIST_SECONDS for seconds in clock.paused
            ),
            f"paused {clock.paused!r}",
        )
        clock.now, clock.paused = 0.0, []
        arriving = _Host(_settling(_Sequence(
            _listing(_suite(A_RUN, A_WORKFLOW)),
            _listing(_suite(A_RUN, A_WORKFLOW), _suite(SECOND_RUN, SECOND_WORKFLOW)),
        )))
        arrived = answer(_port(arriving, TWO_REACHING).invoke(
            "settle", A_COMMIT, A_CHANGE, "wait"))
        check(
            "a wait holds until the missing run is created, then settles",
            arrived.get("settled") is True and clock.paused == [implementation.LIST_SECONDS],
            f"answered {arrived!r}, paused {clock.paused!r}",
        )

        # A run that exists and has not concluded is read again, paced, and
        # never watched in the host's own client (issue 695).
        clock.now, clock.paused = 0.0, []
        in_flight = _suite(SECOND_RUN, SECOND_WORKFLOW, status="IN_PROGRESS", conclusion=None)
        watching = _Host(_settling(_Sequence(
            _listing(_suite(A_RUN, A_WORKFLOW), in_flight),
            _listing(_suite(A_RUN, A_WORKFLOW), in_flight),
            both,
        )))
        watched_answer = answer(_port(watching, TWO_REACHING).invoke(
            "settle", A_COMMIT, A_CHANGE, "wait"))
        check(
            "an unconcluded run is read again at the stated interval, never watched",
            watched_answer.get("settled") is True
            and clock.paused == [implementation.LIST_SECONDS] * 2
            and not any("run watch" in shown for shown in watching.asked),
            f"answered {watched_answer!r}, asked {watching.asked!r}",
        )
        light = [shown for shown in watching.asked if "checkSuites(first: 100" in shown]
        heavy = [shown for shown in watching.asked if "checkSuites(first: 15" in shown]
        check(
            "a pass reads the light listing, and the listing carrying steps is read once",
            len(light) == 3 and len(heavy) == 1
            and position(watching.asked, "checkSuites(first: 15")
            > max(index for index, shown in enumerate(watching.asked)
                  if "checkSuites(first: 100" in shown),
            f"asked {watching.asked!r}",
        )
        unwaited = answer(_port(_Host(_settling(_listing(
            _suite(A_RUN, A_WORKFLOW), in_flight))), TWO_REACHING).invoke(
            "settle", A_COMMIT, A_CHANGE))
        pending_runs = [
            run for run in _as_list(unwaited.get("runs"))
            if _member(run, "run") == SECOND_RUN
        ]
        check(
            "not asked to wait, an unconcluded run is precondition 4 and the answer is not settled",
            unwaited.get("ended") == "not_waited" and len(pending_runs) == 1
            and _member(pending_runs[0], "reading") is None
            and _within("precondition 4", _member(pending_runs[0], "unanswered")),
            f"answered {unwaited!r}",
        )

        # ⛔ The acceptance's first plant: a host that cannot be reached is a
        # failed call, never an empty listing.
        unreachable_wait = _port(
            _Host(_settling(both), fail_on=GRAPHQL), TWO_REACHING
        ).invoke("settle", A_COMMIT, A_CHANGE, "wait")
        check(
            "a host that does not answer during the wait is a failed outcome, never no runs",
            unreachable_wait.failed and not answer(unreachable_wait).get("runs"),
            f"answered {unreachable_wait!r}",
        )

        # The merge state first: a conflict is handed back at once, and an
        # uncomputed state is read again inside the wait.
        conflicted = _Host(_settling(both, _member(_view("CONFLICTING", "DIRTY"), VIEW)))
        handed = answer(_port(conflicted, TWO_REACHING).invoke(
            "settle", A_COMMIT, A_CHANGE, "wait"))
        check(
            "a conflicting change is handed back at once, with no run read",
            handed.get("ended") == "conflicting"
            and not any(GRAPHQL in shown for shown in conflicted.asked),
            f"answered {handed!r}",
        )
        clock.now, clock.paused = 0.0, []
        computing = _Host(_settling(both, _Sequence(
            *([_member(_view("UNKNOWN", "UNKNOWN"), VIEW)] * implementation.MERGE_READS),
            _member(_view("MERGEABLE", "CLEAN"), VIEW),
        )))
        computed = answer(_port(computing, TWO_REACHING).invoke(
            "settle", A_COMMIT, A_CHANGE, "wait"))
        check(
            "an uncomputed merge state is read again inside the wait",
            computed.get("settled") is True and computed.get("merge_state") == "not_conflicting",
            f"answered {computed!r}",
        )

        # A suite whose jobs run past the query's page is counted through that
        # run's own job listing, and only that run's.
        cut = _Host(_settling(
            _listing(
                _suite(A_RUN, A_WORKFLOW, more_jobs=True), _suite(SECOND_RUN, SECOND_WORKFLOW)),
            over={f"actions/runs/{A_RUN}/jobs": _jobs([_step(PASSED)], [_step(PASSED)])},
        ))
        counted = answer(_port(cut, TWO_REACHING).invoke("settle", A_COMMIT, A_CHANGE))
        first = [run for run in _as_list(counted.get("runs")) if _member(run, "run") == A_RUN]
        check(
            "a suite cut by the query's page is counted through that run's jobs alone",
            len(first) == 1 and _member(first[0], "steps") == 2
            and [shown for shown in cut.asked if "actions/runs/" in shown]
            == [shown for shown in cut.asked if f"actions/runs/{A_RUN}/jobs" in shown],
            f"answered {counted!r}, asked {cut.asked!r}",
        )
        def in_a_group(setup: str, *ended: str | None, whole: str = "SUCCESS") -> dict[str, object]:
            named = [("Set up", setup), *zip(("One", "Two", "Three"), ended)]
            steps: list[config.Block] = [
                {"name": name, "status": "COMPLETED", "conclusion": word}
                for name, word in named if word is not None]
            listing = _listing(_suite(A_RUN, A_WORKFLOW, conclusion=whole, steps=steps),
                               _suite(SECOND_RUN, SECOND_WORKFLOW))
            return answer(_port(_Host(_settling(listing)), A_GROUP_REACHING).invoke(
                "settle", A_COMMIT, A_CHANGE))

        def named_in(read: dict[str, object], key: str) -> list[object]:
            return [_member(one, "check") for one in _as_list(read.get(key))]

        def the_group(read: dict[str, object]) -> object:
            return next(_member(one, "reading") for one in _as_list(read.get("runs"))
                        if _member(one, "run") == A_RUN)

        green = in_a_group("SUCCESS", "SUCCESS", "SUCCESS", "SUCCESS")
        check("a group whose every check passed is green and names nothing",
              the_group(green) == host_checks.GREEN
              and named_in(green, "failed") == [] and named_in(green, "not_run") == [],
              f"answered {green!r}")
        one_red = in_a_group("SUCCESS", "SUCCESS", "FAILURE", "SUCCESS", whole="FAILURE")
        group = next(one for one in _as_list(one_red.get("runs")) if _member(one, "run") == A_RUN)
        check("one failed check among passed ones is failed and each other one passed, by name",
              [(_member(one, "check"), _member(one, "reading"))
               for one in _as_list(_member(group, "checks"))]
              == [("One", host_checks.GREEN), ("Two", host_checks.FAILED),
                  ("Three", host_checks.GREEN)] and named_in(one_red, "failed") == ["Two"],
              f"answered {one_red!r}")
        two_red = in_a_group("SUCCESS", "FAILURE", "SUCCESS", "FAILURE", whole="FAILURE")
        check("two failures in one group give two names",
              named_in(two_red, "failed") == ["One", "Three"], f"answered {two_red!r}")
        for word, last in (("skipped", "SKIPPED"), ("cancelled", "CANCELLED"), ("no step", None)):
            unrun = in_a_group("SUCCESS", "SUCCESS", "SUCCESS", last)
            unsaid = _as_list(unrun.get("not_run"))
            check(f"a check that is {word} in a group the host calls green is not run, with why",
                  the_group(unrun) == host_checks.NEVER_STARTED
                  and named_in(unrun, "not_run") == ["Three"]
                  and word in str(_member(unsaid[0], "because")), f"answered {unrun!r}")
        members: list[config.Value] = [
            {"job": "checks", "step": "One", "mirrors": "a-command One"},
            {"job": "checks", "step": "Two", "mirrors": "a-command Two",
             "watches": {"paths": ["elsewhere/**"]}},
            {"job": "checks", "step": "Three", "mirrors": "a-command Three",
             "watches": {"paths": ["a-tree/**"]}}]
        by_paths: config.Block = {**A_GROUP_REACHING, "host.checks": [
            {"workflow": A_WORKFLOW, "triggers": ["pull_request -> *", "push -> main"],
             "jobs": members},
            {"workflow": SECOND_WORKFLOW, "mirrors": "a-suite-command", "triggers": [
                {"trigger": "pull_request -> *", "paths": ["elsewhere/**"]}, "push -> main"]}],
            "host.selection": {"mode": "radius", "watched_by_all": ["guard.txt"]},
            "levels.radius": {"mode": "read", "guarded": ["guard.txt"], "irreversible": []}}

        def chosen(*ended: str) -> dict[str, object]:
            steps: list[config.Block] = [
                {"name": name, "status": "COMPLETED", "conclusion": word}
                for name, word in zip(("Set up", "One", "Two", "Three"), ("SUCCESS", *ended))]
            return answer(_port(_Host(_settling(_listing(
                _suite(A_RUN, A_WORKFLOW, steps=steps)))), by_paths).invoke(
                "settle", A_COMMIT, A_CHANGE))

        apart = chosen("SUCCESS", "SKIPPED", "SUCCESS")
        check("a check and a workflow the change's paths leave out are named so, and are neither "
              "missing, green nor not run",
              the_group(apart) == host_checks.GREEN and apart.get("settled") is True
              and named_in(apart, "left_out") == ["Two", SECOND_WORKFLOW]
              and named_in(apart, "not_run") == [] and apart.get("missing") == []
              and "Two" not in str(apart.get("runs")), f"answered {apart!r}")
        check("a check the paths select and the host skipped is still not run",
              named_in(chosen("SUCCESS", "SKIPPED", "SKIPPED"), "not_run") == ["Three"])
        came = chosen("SUCCESS", "SUCCESS", "SUCCESS")
        check("one left out that ran all the same is not named as left out",
              named_in(came, "left_out") == [SECOND_WORKFLOW]
              and the_group(came) == host_checks.GREEN, f"answered {came!r}")
        one_run = {f"actions/runs/{A_RUN}": {
            "id": int(A_RUN), "name": A_WORKFLOW, "event": "pull_request", "status": "completed",
            "conclusion": PASSED, "head_sha": A_COMMIT, "workflow_id": A_WORKFLOW_ID}}
        ended_steps: list[config.Block] = [{"name": name, "status": "completed", "conclusion": word}
                       for name, word in (("Set up", PASSED), ("One", PASSED), ("Two", SKIPPED),
                                          ("Three", PASSED))]
        alone_read = _port(_Host({**_settling(_listing()), **one_run,
                                  f"actions/runs/{A_RUN}/jobs": _jobs(ended_steps)}),
                           by_paths)
        told_change = answer(alone_read.invoke("conclusion", A_RUN, "no", A_CHANGE))
        check("one run read by itself, given the change, names the check left out as `settle` does",
              told_change.get("reading") == host_checks.GREEN
              and named_in(told_change, "left_out") == ["Two"], f"answered {told_change!r}")
        under_two_names = {**_settling(_listing()), f"pulls/{A_CHANGE}/files": [
            {"filename": "a-tree/a-file", "previous_filename": "elsewhere/a-file"}]}
        off: config.Block = {**TWO_REACHING, "host.checks": [
            {"workflow": A_WORKFLOW, "mirrors": "a-command", "triggers": ["pull_request -> *"]},
            {"workflow": SECOND_WORKFLOW, "mirrors": "a-suite-command", "paths": ["elsewhere/**"],
             "triggers": ["pull_request -> *"]}]}
        for label, setting, missing in (
                ("reaches the checks of both names where the project selects", by_paths,
                 [SECOND_WORKFLOW]),
                ("reaches those of its new name alone where it does not", off, [])):
            renamed = answer(_port(_Host({**under_two_names, GRAPHQL: _listing(_suite(A_RUN, A_WORKFLOW))}),
                                   setting).invoke("settle", A_COMMIT, A_CHANGE))
            check(f"a renamed file {label}", renamed.get("missing") == missing,
                  f"answered {renamed!r}")
        check("and one left out that ran and failed is still failed",
              named_in(chosen("SUCCESS", "FAILURE", "SUCCESS"), "failed") == ["Two"])
        unset = in_a_group("FAILURE", "SKIPPED", "SKIPPED", "SKIPPED", whole="FAILURE")
        check("a failed setup leaves every check not run, none failed, and names the setup step",
              named_in(unset, "not_run") == ["One", "Two", "Three"]
              and named_in(unset, "failed") == []
              and all("`Set up`" in str(_member(one, "because"))
                      for one in _as_list(unset.get("not_run"))), f"answered {unset!r}")
        queued_out = answer(_port(_Host(_settling(_listing(
            _suite(A_RUN, A_WORKFLOW, conclusion="CANCELLED", steps=[]),
            _suite(SECOND_RUN, SECOND_WORKFLOW)))), A_GROUP_REACHING).invoke(
                "settle", A_COMMIT, A_CHANGE))
        check("a group whose job never got a machine names each of its checks, and not the group",
              the_group(queued_out) is None
              and named_in(queued_out, "not_run") == ["One", "Two", "Three"],
              f"answered {queued_out!r}")
        odd = in_a_group("SUCCESS", "SUCCESS", "SUCCESS", "NEUTRAL")
        check("a check whose result the host does not say is not established, and never green",
              the_group(odd) is None and named_in(odd, "not_run") == ["Three"],
              f"answered {odd!r}")
        alone = answer(_port(_Host(_settling(_listing(
            _suite(A_RUN, A_WORKFLOW, conclusion="FAILURE"),
            _suite(SECOND_RUN, SECOND_WORKFLOW)))), TWO_REACHING).invoke(
                "settle", A_COMMIT, A_CHANGE))
        check("a workflow of one check is named by its own name",
              named_in(alone, "failed") == [A_WORKFLOW], f"answered {alone!r}")
        single = answer(_port(_Host(_answers({
            f"actions/runs/{A_RUN}/jobs": _jobs([
                {"name": "One", "conclusion": PASSED}, {"name": "Two", "conclusion": SKIPPED},
                {"name": "Three", "conclusion": PASSED}]),
        })), A_GROUP_REACHING).invoke("conclusion", A_RUN))
        check("and one run read alone carries its checks too",
              single["reading"] == host_checks.NEVER_STARTED
              and [_member(one, "reading") for one in _as_list(single["checks"])]
              == [host_checks.GREEN, host_checks.NEVER_STARTED, host_checks.GREEN],
              f"answered {single!r}")

        # f1: a run that never concludes ends the wait at the bound as timed
        # out, never as a failed call -- and every pass is paced.
        clock.now, clock.paused = 0.0, []
        bounded = _Host(_settling(_listing(_suite(A_RUN, A_WORKFLOW), in_flight)))
        ran_out = _port(bounded, TWO_REACHING).invoke("settle", A_COMMIT, A_CHANGE, "wait")
        check(
            "a run that never concludes ends the wait as timed out, never as a failed call",
            not ran_out.failed and answer(ran_out).get("ended") == "timed_out"
            and all(seconds == implementation.LIST_SECONDS for seconds in clock.paused),
            f"answered {ran_out!r} {answer(ran_out)!r}",
        )
        check(
            "and no call of the wait asks for the host client's own watch",
            not any("run watch" in shown for shown in bounded.asked),
            f"asked {bounded.asked!r}",
        )

        # f2: a head that moved past the commit asked about is said at once.
        clock.now, clock.paused = 0.0, []
        moved_view = dict(config.as_block(_view("MERGEABLE", "CLEAN")[VIEW]))
        moved_view["headRefOid"] = ANOTHER_COMMIT
        moved = _Host(_settling(both, moved_view, over={
            f"compare/{A_COMMIT}...{ANOTHER_COMMIT}": {"status": "ahead"},
        }))
        moved_answer = answer(_port(moved, TWO_REACHING).invoke(
            "settle", A_COMMIT, A_CHANGE, "wait"))
        check(
            "a head that moved past the commit is answered at once, not waited out",
            moved_answer.get("ended") == "head_moved" and not clock.paused
            and moved_answer.get("head") == ANOTHER_COMMIT,
            f"answered {moved_answer!r}, paused {clock.paused!r}",
        )
        lagging_view = dict(moved_view)
        lagging = _Host(_settling(both, _Sequence(
            lagging_view, lagging_view, lagging_view, lagging_view, lagging_view,
            config.as_block(_view("MERGEABLE", "CLEAN")[VIEW]),
        ), over={f"compare/{A_COMMIT}...{ANOTHER_COMMIT}": {"status": "behind"}}))
        clock.now, clock.paused = 0.0, []
        caught_up = answer(_port(lagging, TWO_REACHING).invoke(
            "settle", A_COMMIT, A_CHANGE, "wait"))
        check(
            "a view still naming the head before a push is read again, never taken as moved",
            caught_up.get("settled") is True and clock.paused == [implementation.LIST_SECONDS],
            f"answered {caught_up!r}",
        )

        # f3: another event's run of a reached workflow never stands in for it.
        clock.now, clock.paused = 0.0, []
        other_event = _Host(_settling(_listing(
            _suite(A_RUN, A_WORKFLOW), _suite(SECOND_RUN, SECOND_WORKFLOW, event="push"))))
        elsewhere = answer(_port(other_event, TWO_REACHING).invoke(
            "settle", A_COMMIT, A_CHANGE))
        check(
            "a reached workflow run only by another event is still missing",
            elsewhere.get("settled") is False and elsewhere.get("missing") == [SECOND_WORKFLOW],
            f"answered {elsewhere!r}",
        )
        check(
            "the query interface is a read only for the document this module states",
            implementation._writes(
                ["api", "graphql", "-f", f"query={implementation.SUITES_QUERY}"]) is False
            and implementation._writes(
                ["api", "graphql", "-f", "query=mutation { a }"]) is None,
        )

        # --- a refusal for a rate limit --------------------------------------
        #
        # ⛔ Planted one level under the transport, as the client prints it: a
        # refusal is told apart from a failure only by what was printed, so a
        # fake raising the port's class would hold nothing about the reading.
        events: list[str] = []

        def pausing(seconds: float) -> None:
            events.append(f"pause {seconds:g}")
            clock.pause(seconds)

        implementation.PAUSE = pausing
        for label, refusal in (
            ("the primary limit's line", _Printed(1, "", PRIMARY_LIMIT)),
            ("the secondary limit's line under a 429", _Printed(1, "", SECONDARY_LIMIT)),
        ):
            events.clear()
            limited_client = _Client({GRAPHQL: [refusal]}, events)
            implementation.TRANSPORT = _through(limited_client, _Host(_settling(both)))
            limited_outcome = port.Port(
                _configuration(TWO_REACHING), port.port_spec(PORT)
            ).invoke("settle", A_COMMIT, A_CHANGE)
            limited_report = port.invocation_report(PORT, "settle", limited_outcome)
            check(
                f"{label}: the runs port answers failed and throttled, with the wait",
                limited_report["failed"] is True and limited_report["throttled"] is True
                and limited_report["wait"] == 60,
                f"reported {limited_report!r}",
            )
            check(
                f"{label}: and never as the host not answering",
                "did not answer" not in limited_outcome.detail
                and "rate limit" in limited_outcome.detail,
                limited_outcome.detail,
            )
        headed = _Printed(
            1, "HTTP/2.0 403 Forbidden\r\nRetry-After: 37\r\n\r\n{}", PRIMARY_LIMIT)
        events.clear()
        implementation.TRANSPORT = _through(
            _Client({GRAPHQL: [headed]}, events), _Host(_settling(both)))
        stated_wait = port.Port(
            _configuration(TWO_REACHING), port.port_spec(PORT)
        ).invoke("settle", A_COMMIT, A_CHANGE)
        check(
            "the wait named is the answer's own `retry-after`, read off `--include`",
            stated_wait.throttled and stated_wait.wait == 37
            and any("api --include graphql" in event for event in events),
            f"answered {stated_wait!r} {stated_wait.wait!r}, asked {events!r}",
        )

        # ⛔ A pass's read refused twice, then answering: paused out inside the
        # bound, each pause straight after the refusal it waits on, and the read
        # made once more after the last.
        clock.now, clock.paused = 0.0, []
        events.clear()
        states_read = "checkSuites(first: 100"
        twice = _Client({states_read: [
            _Printed(1, "", PRIMARY_LIMIT), _Printed(1, "", PRIMARY_LIMIT), None,
        ]}, events)
        implementation.TRANSPORT = _through(twice, _Host(_settling(both)))
        waited_out = answer(port.Port(
            _configuration(TWO_REACHING), port.port_spec(PORT)
        ).invoke("settle", A_COMMIT, A_CHANGE, "wait"))
        pauses = [index for index, event in enumerate(events) if event.startswith("pause")]
        check(
            "settle waits out a refused read inside its own bound, then settles",
            waited_out.get("settled") is True and clock.paused == [60, 120],
            f"answered {waited_out!r}, paused {clock.paused!r}",
        )
        check(
            "each pause comes straight after the refused read, with no call made during it",
            len(pauses) == 2 and all(states_read in events[index - 1] for index in pauses)
            and all(index + 1 < len(events) and not events[index + 1].startswith("pause")
                    for index in pauses),
            f"events {events!r}",
        )
        check(
            "and the refused read is made once more after the last pause",
            sum(states_read in event for event in events[pauses[-1]:]) == 1 if pauses else False,
            f"events {events!r}",
        )
        clock.now, clock.paused = 0.0, []
        events.clear()
        standing = _Client({states_read: [_Printed(1, "", SECONDARY_LIMIT)]}, events)
        implementation.TRANSPORT = _through(standing, _Host(_settling(both)))
        at_bound = answer(port.Port(
            _configuration(TWO_REACHING), port.port_spec(PORT)
        ).invoke("settle", A_COMMIT, A_CHANGE, "wait"))
        check(
            "a throttle standing at the bound ends `throttled`, never `timed_out`, never a listing",
            at_bound.get("ended") == "throttled" and at_bound.get("settled") is False
            and "runs" not in at_bound and isinstance(at_bound.get("wait"), int)
            and sum(clock.paused) < implementation.WATCH_SECONDS,
            f"answered {at_bound!r}, paused {clock.paused!r}",
        )

        # ⛔ A call tolerating its exit: a failure naming no limit comes back as
        # printed, and a refusal for a rate limit raises the throttle whatever
        # the exit was tolerated for.
        tolerated = f"run view {SECOND_RUN}"
        events.clear()
        refused_view = _Client({tolerated: [_Printed(1, "", PRIMARY_LIMIT)]}, events)
        failed_view = _Client({tolerated: [_Printed(1, "X a-workflow failed", "")]}, events)
        try:
            setattr(implementation, "subprocess", failed_view)
            failed_message = message(lambda: implementation._client(
                ["run", "view", SECOND_RUN], parse=False, timeout=5, tolerate_exit=True,
                writes=False))
            setattr(implementation, "subprocess", refused_view)
            refused_message = message(lambda: implementation._client(
                ["run", "view", SECOND_RUN], parse=False, timeout=5, tolerate_exit=True,
                writes=False))
        finally:
            setattr(implementation, "subprocess", subprocess)
        check(
            "a tolerated exit naming no limit still comes back as an answer",
            failed_message == "", failed_message,
        )
        check(
            "a refusal for a rate limit raises the port's throttle whatever the exit",
            "rate limit" in refused_message, refused_message,
        )
        clock.now, clock.paused = 0.0, []
        events.clear()
        run_read = f"actions/runs/{A_RUN}"
        concluding = _Client({run_read: [_Printed(1, "", PRIMARY_LIMIT), None]}, events)
        concluded = _port(_Host(_answers()))
        implementation.TRANSPORT = _through(concluding, _Host({
            **_answers(), run_read: _run_record(conclusion="failure"),
        }))
        concluded_answer = answer(concluded.invoke("conclusion", A_RUN, "yes"))
        first_pause = next(
            (index for index, event in enumerate(events) if event.startswith("pause")), -1)
        check(
            "`conclusion`'s refused read pauses before any further call, then reads the run",
            0 < first_pause < len(events) - 1 and run_read in events[first_pause - 1]
            and run_read in events[first_pause + 1] and clock.paused == [60]
            and concluded_answer.get("reading") == host_checks.FAILED,
            f"answered {concluded_answer!r}, events {events!r}",
        )

        # --- the wait for a merge a person makes ------------------------------

        pull = f"pulls/{A_CHANGE}"

        def awaiting(*reads: object, change: str = A_CHANGE) -> tuple[_Host, port.Outcome]:
            clock.now, clock.paused = 0.0, []
            awaited = _Host({pull: _Sequence(*reads)})
            return awaited, _port(awaited).invoke("await_merge", change)

        interval = implementation.LIST_SECONDS
        opened, landed_view = _pull("open", False), _pull("closed", True)
        no_answer = port.HostUnavailable("the host said no")

        awaited, outcome = awaiting(opened, opened, landed_view)
        landed = answer(outcome)
        check(
            "a change merged on the third read ends `merged`, paced between the reads",
            landed.get("ended") == "merged" and len(awaited.asked) == 3
            and clock.paused == [interval, interval],
            f"answered {outcome!r}, paused {clock.paused!r}",
        )
        check(
            "and carries the head, the branch, the base and the address as the host states them",
            (landed.get("head"), landed.get("branch"), landed.get("base"), landed.get("url"))
            == (A_COMMIT, "feature/9-x", "main", A_CHANGE_URL),
            f"answered {landed!r}",
        )
        check(
            "the wait writes nothing, and never asks for the host client's own watch",
            not awaited.writing and not any("watch" in shown for shown in awaited.asked),
            f"asked {awaited.asked!r}",
        )
        awaited, outcome = awaiting(landed_view)
        check(
            "a change already merged is answered by one read and no pause",
            answer(outcome).get("ended") == "merged" and len(awaited.asked) == 1
            and not clock.paused,
            f"answered {outcome!r}",
        )
        awaited, outcome = awaiting(opened, _pull("closed", False))
        check(
            "a change closed unmerged ends `closed`, never `merged`",
            answer(outcome).get("ended") == "closed" and "unanswered" in answer(outcome),
            f"answered {outcome!r}",
        )
        # ⚠️ Closed after four hundred reads, so a wait with its bound gone ends
        # and reddens rather than never coming back.
        awaited, outcome = awaiting(*[opened] * 400, _pull("closed", False))
        check(
            "a change nobody merges ends `timed_out` at the bound, never a failed call",
            answer(outcome).get("ended") == "timed_out"
            and sum(clock.paused) == implementation.MERGE_SECONDS,
            f"answered {outcome!r}, paused {sum(clock.paused)}",
        )
        check(
            "and stays inside the request budget: a read a pass, every pass at the interval",
            len(awaited.asked) == len(clock.paused) + 1
            == implementation.MERGE_SECONDS // interval + 1
            and set(clock.paused) == {interval},
            f"asked {len(awaited.asked)} times",
        )

        awaited, outcome = awaiting(no_answer)
        check(
            "a first read that fails is a failed call at once",
            outcome.failed and len(awaited.asked) == 1 and not clock.paused, str(outcome),
        )
        awaited, outcome = awaiting(opened, no_answer, no_answer, no_answer, no_answer, landed_view)
        check(
            "four failed reads in a row are read past, and the merge after them is seen",
            answer(outcome).get("ended") == "merged", str(outcome),
        )
        awaited, outcome = awaiting(opened, no_answer, opened, *[no_answer] * 4, landed_view)
        check(
            "a read that answers starts the count of failures over",
            answer(outcome).get("ended") == "merged", str(outcome),
        )
        awaited, outcome = awaiting(opened, *[no_answer] * 5, landed_view)
        check(
            "the fifth in a row is a failed call, never `timed_out` and never `merged`",
            outcome.failed and len(awaited.asked) == 6, str(outcome),
        )
        awaited, outcome = awaiting(
            *[opened] * (implementation.MERGE_SECONDS // interval), no_answer)
        check(
            "a read failing at the bound is a failed call there, never the change reported open",
            outcome.failed and len(awaited.asked) == implementation.MERGE_SECONDS // interval + 1
            and sum(clock.paused) == implementation.MERGE_SECONDS,
            f"answered {outcome!r}, asked {len(awaited.asked)} times",
        )
        for label, shape in (
            ("no merged flag", {"state": "closed"}),
            ("no state", {"merged": False}),
        ):
            _waiting, outcome = awaiting(shape)
            check(f"a change answered with {label} is a failed call", outcome.failed, str(outcome))
        for given in ("", A_BRANCH, "0"):
            check(
                f"a wait for {given!r} to be merged is refused, naming the operation",
                refused(_invoking(_port(_Host()), "await_merge", given))
                == f"{operations}.await_merge",
            )

        def limiting(*printed: _Printed | None) -> port.Outcome:
            clock.now, clock.paused = 0.0, []
            limited_port = _port(_Host())
            implementation.TRANSPORT = _through(
                _Client({pull: list(printed)}, []), _Host({pull: landed_view}))
            return limited_port.invoke("await_merge", A_CHANGE)

        limit = _Printed(1, "", PRIMARY_LIMIT)
        outcome = limiting(limit, limit, None)
        check(
            "a refusal for a rate limit is waited out inside the bound, then the merge is read",
            answer(outcome).get("ended") == "merged" and clock.paused == [60, 120],
            f"answered {outcome!r}, paused {clock.paused!r}",
        )
        outcome = limiting(limit)
        check(
            "a throttle standing at the bound ends `throttled`, never `timed_out`",
            answer(outcome).get("ended") == "throttled"
            and sum(clock.paused) < implementation.MERGE_SECONDS,
            f"answered {outcome!r}",
        )

        # --- what the surface states about that wait ---------------------------

        surface_text = config.read_surface()
        budget = _merge_budget()
        check(
            "the surface states the wait's interval, bound and reads as this kind keeps them",
            _states_the_budget(surface_text), f"wanted {budget!r}",
        )
        for figure in budget:
            check(
                f"and reddens where {figure!r} is stated otherwise",
                not _states_the_budget(surface_text.replace(figure, "another figure")),
            )
        check(
            "the merge a person makes on the host is waited for through this operation",
            _names_the_wait(surface_text),
        )
        check(
            "and reddens where that subsection stops naming it",
            not _names_the_wait(surface_text.replace("`await_merge`", "`something`")),
        )
        check(
            "and where the subsection itself is gone",
            not _names_the_wait(surface_text.replace(PERSON_HEADING, "#### Something else")),
        )
        _stopped(check)
        _cancels(check, f"{operations}.cancel")
        _waits_end_on_a_conflict(check, clock)
    finally:
        implementation.TRANSPORT = was
        implementation.CLOCK = None
        implementation.PAUSE = None
        implementation.PLACE = None
        implementation.CONFLICT = None
        implementation.CARRIES = commit_tree.carries
        implementation._bound = None

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged
    sys.exit(run_log.run(__file__, self_test))
