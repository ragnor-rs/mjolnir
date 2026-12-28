from __future__ import annotations

import fnmatch
import os
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_e2e_register as register  # noqa: E402
import config as reader  # noqa: E402
import host_checks  # noqa: E402
import _record_store as record_store  # noqa: E402
import local_checks  # noqa: E402
import performance  # noqa: E402
import _test_results as test_results  # noqa: E402
import scenarios  # noqa: E402
import ties  # noqa: E402

PASSED, FAILED = "passed", "failed"
NOT_RUN = "not_run"
NOTHING = "executed_nothing"
UNESTABLISHED = "not_established"
STATES = (PASSED, FAILED, NOT_RUN, NOTHING, UNESTABLISHED)
FINISHED = (PASSED, FAILED, NOTHING)
HERE_TAKEN, HOST_TAKEN = "here", "host"
DECLINED = "the person declined to have it run"

Keep = Callable[[list[reader.Block]], None]


@dataclass
class Asked:
    spends: tuple[str, ...] = ()
    refused: bool = False


@dataclass
class _Shared:
    """The run one shared job's checks are all read from, or what stopped it being had."""

    newest: reader.Block | None = None
    stopped: Exception | None = None
    read: scenarios.Read = field(default_factory=scenarios.Read)


@dataclass
class Taking:
    this: scenarios.Pass
    head: str
    asked: Asked = field(default_factory=Asked)
    standing: list[reader.Block] = field(default_factory=list)
    shared: dict[str, _Shared] = field(default_factory=dict)


class _Waits(Exception):
    pass


def _said(state: str, why: str, **more: reader.Value) -> reader.Block:
    return {"state": state, "why": why, **more}


def _name(suite: reader.Block) -> str:
    return reader.as_text(suite.get("name"))


def _hosted(taking: Taking, suite: reader.Block) -> bool:
    if not suite.get("workflow"):
        return False
    return (suite.get("kind") != reader.RELEASE_END_TO_END
            or taking.this.resolved.end_to_end()["remote"] is True)


def _call(taking: Taking, suite: reader.Block) -> tuple[str, str]:
    root = taking.this.root
    if isinstance(suite.get("runs"), str):
        if suite.get("invoke"):
            raise scenarios.Halt(scenarios.STOP, "its command root is reached through a form, "
                                 "which is not run here. State a root by its path")
        return reader.as_text(suite["runs"]), os.path.normpath(
            os.path.join(root, reader.as_text(suite.get("runs_in")) or "."))
    named = reader.as_block(suite.get("named"))
    if suite.get("kind") == reader.RELEASE_END_TO_END and named.get("command"):
        cases = reader.as_text(named.get("cases"))
        files = sorted(path for path in register.tracked_at(root, taking.head)
                       if fnmatch.fnmatch(path, cases))
        if not files:
            raise scenarios.Halt(scenarios.FAILED, f"no file of this commit matches `{cases}`, so "
                                 "it has no scenario to run")
        return " ".join([reader.as_text(named["command"]), *map(shlex.quote, files)]), root
    if suite.get("workflow"):
        raise scenarios.Halt(scenarios.STOP, "it is an end-to-end suite with no command that runs "
                             f"it from here, and `{reader.REMOTE_END_TO_END}` is off. State "
                             "`named.command` on it, or turn that setting on")
    raise scenarios.Halt(scenarios.STOP, "it states neither a `command` nor a `workflow`, so "
                         "nothing can run it whole. State one of the two")


def cost_of(taking: Taking, suite: reader.Block) -> str | None:
    commands: list[str] = []
    if not _hosted(taking, suite):
        try:
            commands.append(_call(taking, suite)[0])
            if suite.get("invalidate"):
                commands.append(reader.as_text(suite["invalidate"]))
            if (suite.get("kind") == reader.RELEASE_END_TO_END
                    and scenarios._deployed(taking.this, suite) is None):
                commands.extend(scenarios._starts_the_copy(taking.this, suite))
        except scenarios.Halt:
            pass
    return scenarios._cost(taking.this, suite, *commands)


def _judged(suite: reader.Block, status: int, count: int | None, skipped: list[reader.Value],
            on: str) -> tuple[str, str]:
    if status != 0:
        return FAILED, "it failed" if on == HOST_TAKEN else f"it exited {status}"
    if count == 0:
        return NOTHING, "it executed nothing, and a run that executed nothing is not a pass"
    if count is None:
        return UNESTABLISHED, "how many tests it executed could not be read"
    if suite.get("kind") == reader.RELEASE_END_TO_END:
        if not ties.scenarios_pass(status, count, skipped, 1):
            return FAILED, "it skipped scenarios, and a skipped scenario is not a pass"
        return PASSED, ""
    if not test_results.passes(status, count, skipped):
        return FAILED, "a skip it printed does not say what it wanted"
    return PASSED, ""


def _target_of(taking: Taking, suite: reader.Block) -> str | None:
    if suite.get("kind") == reader.RELEASE_END_TO_END:
        return scenarios._deployed(taking.this, suite)
    if reader.ESTABLISHED_BY_IDENTITY not in reader.as_texts(suite.get("needs")):
        return None
    way = reader.as_block(suite.get("establish")).get(reader.ESTABLISHED_BY_IDENTITY)
    if not isinstance(way, str):
        raise scenarios.Halt(scenarios.STOP, "it needs a deployed copy and names no target "
                             "that serves one (`establish.deploy`)")
    return way


def _ready(taking: Taking, suite: reader.Block) -> tuple[str, str, str | None]:
    this = taking.this
    end_to_end = suite.get("kind") == reader.RELEASE_END_TO_END
    command, at = _call(taking, suite)
    scenarios._hold_the_command(this, command)
    target = _target_of(taking, suite)
    if target is not None:
        scenarios._hold_the_target(this, suite, target)
        scenarios._serves(this, target, taking.head)
    elif end_to_end:
        scenarios._starts_the_copy(this, suite)
    scenarios._hold_the_needs(this, suite)
    return command, at, target


def _from_here(taking: Taking, suite: reader.Block) -> reader.Block:
    this = taking.this
    end_to_end = suite.get("kind") == reader.RELEASE_END_TO_END
    try:
        command, at, target = _ready(taking, suite)
    except scenarios.Halt as halted:
        return _said(NOTHING if halted.exit_status == scenarios.FAILED else NOT_RUN, halted.why)
    before = this.now()
    seconds = this.asked.timeout
    invalidate = suite.get("invalidate")
    if isinstance(invalidate, str):
        scenarios._hold_the_command(this, invalidate)
        cleared, printed = scenarios._launch(invalidate, at, seconds)
        if cleared != 0:
            return _said(UNESTABLISHED, f"`{invalidate}` exited {cleared}, so an old pass could "
                         "be read as this one", output=local_checks.tail(printed))
    if end_to_end:
        if target is None:
            command, _copy = scenarios._placed(this, suite, command)
            scenarios._hold_the_command(this, command)
        else:
            command = scenarios._addressed(command, [])
    status, output = scenarios._launch(command, at, seconds)
    if target is not None:
        scenarios._serves(this, target, taking.head)
    moved = record_store.stale_by(before, this.now())
    if moved:
        return _said(UNESTABLISHED, f"the tree's {', '.join(moved)} moved while it ran, so its "
                     "result is of no commit. A run may write only what git ignores")
    count, skipped = test_results.counts(output)
    state, why = _judged(suite, status, count, skipped, HERE_TAKEN)
    return _said(state, why, command=command, status=status, executed=count, skipped=[*skipped],
                 output=local_checks.tail(output), where=ties._place(target))


def _listed(taking: Taking, workflow: str) -> list[reader.Block]:
    return scenarios._runs_of(taking.this, workflow, taking.head)


def _started(taking: Taking, workflow: str) -> reader.Block:
    this, head = taking.this, taking.head
    branch = scenarios._branch(this.root)
    if not scenarios._pushed(this, branch, head):
        raise scenarios.Halt(scenarios.STOP, f"the host holds no run of it at {head[:12]}, and "
                             f"`{branch}` does not stand at that commit there. Push it, then take "
                             "the runs again")
    how, why = scenarios.how_started(this, workflow, branch, _touched(this.root, head))
    if how == scenarios.BY_HAND_WORDS:
        if not scenarios._go_names(this, workflow):
            if taking.asked.refused:
                raise scenarios.Halt(scenarios.STOP, DECLINED)
            raise _Waits(f"start the workflow `{workflow}` by hand against `{branch}` at "
                         f"{head[:12]}, where it has no run")
        scenarios._host(this, "dispatch", workflow, branch, this.asked.go or "")
    elif how != host_checks.PUSH_EVENT:
        if "could not be read" in why:
            raise scenarios.Halt(scenarios.STOP, why)
        raise scenarios.Halt(scenarios.STOP, f"it has no run at {head[:12]}: the triggers and the "
                             f"paths `host.checks` states for it start none on a push of this "
                             f"commit to `{branch}`, and it states no start by hand. Give the "
                             "workflow a start by hand and state it there. Where the push held "
                             "earlier commits it does start on, take the runs again once the host "
                             "shows its run")
    return scenarios._appearing(this, workflow, head)


def _touched(root: str, head: str) -> list[str]:
    listed = subprocess.run(
        ["git", "-C", root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "-z",
         "-m", "--first-parent", head], capture_output=True, text=True, check=False)
    return [one for one in listed.stdout.split("\0") if one]


def _newest(taking: Taking, workflow: str) -> reader.Block:
    listed = _listed(taking, workflow)
    return max(listed, key=performance._made_at) if listed else _started(taking, workflow)


def _shared_run(taking: Taking, workflow: str) -> _Shared:
    held = taking.shared.get(workflow)
    if held is None:
        held = taking.shared[workflow] = _Shared()
        try:
            held.newest = _newest(taking, workflow)
        except (scenarios.Halt, scenarios.Unread, _Waits) as stopped:
            held.stopped = stopped
    if held.stopped is not None:
        raise held.stopped
    return held


def _on_the_host(taking: Taking, suite: reader.Block) -> reader.Block:
    this, workflow = taking.this, reader.as_text(suite.get("workflow"))
    end_to_end = suite.get("kind") == reader.RELEASE_END_TO_END
    target = _target_of(taking, suite)
    if target is not None:
        scenarios._hold_the_target(this, suite, target)
    check = reader.as_text(suite.get("check")) or None
    if check is None:
        ended = scenarios.ended_run(this, workflow, taking.head, _newest(taking, workflow))
    else:
        held = _shared_run(taking, workflow)
        ended = scenarios.ended_run(this, workflow, taking.head, held.newest or {}, check,
                                    held.read)
    if target is not None:
        scenarios._serves(this, target, taking.head)
    count, skipped = ended.counted
    more: reader.Block = {"run": ended.run, "event": ended.event, "executed": count,
                          "skipped": [*skipped],
                          "where": f"the host's run {ended.run} of the workflow {workflow}"
                                   + (f", its check {check}" if check else "")}
    if ended.green and 0 in ended.counts:
        return _said(NOTHING, f"run {ended.run}: a job of it executed nothing, and a run that "
                     "executed nothing is not a pass", **{**more, "executed": 0})
    if ended.green and ended.uncounted and len(ended.counts) == 1:
        return _said(FAILED, f"run {ended.run}: {ended.uncounted}", **more)
    if ended.green and ended.uncounted and not end_to_end:
        return _said(PASSED, "", uncounted=ended.uncounted, **more)
    state, why = _judged(suite, 0 if ended.green else 1, count, skipped, HOST_TAKEN)
    if state == UNESTABLISHED:
        why = f"{why}: {ended.uncounted}"
    return _said(state, f"run {ended.run}: {why}" if why else "", **more)


def _taken(taking: Taking, suite: reader.Block) -> reader.Block:
    hosted = _hosted(taking, suite)
    at = taking.this.now()
    out: reader.Block = {
        "suite": suite.get("suite"), "name": _name(suite), "tier": suite.get("tier"),
        "smoke": suite.get("smoke") is True, "taken_on": HOST_TAKEN if hosted else HERE_TAKEN,
        **{part: at.get(part) for part in record_store.BOUND}}
    kept = _held(taking, suite)
    if kept is not None:
        return kept
    try:
        answer = (_on_the_host if hosted else _from_here)(taking, suite)
    except scenarios.Halt as halted:
        answer = _said(NOT_RUN, halted.why)
    except (scenarios.Unread, record_store.Unreadable, register.Unreadable,
            reader.ConfigError) as error:
        answer = _said(UNESTABLISHED, str(error))
    return {**out, **answer, "taken": record_store._now()}


def same(one: reader.Block, other: reader.Block) -> bool:
    return (one.get("name"), one.get("suite")) == (other.get("name"), other.get("suite"))


def _held(taking: Taking, suite: reader.Block) -> reader.Block | None:
    if _hosted(taking, suite):
        return None
    now = taking.this.now()
    return next((one for one in taking.standing
                 if same(one, suite) and one.get("taken_on") == HERE_TAKEN
                 and one.get("state") in FINISHED and not record_store.stale_by(one, now)), None)


def _unstarted(taking: Taking, suite: reader.Block, why: str) -> reader.Block:
    return {"suite": suite.get("suite"), "name": _name(suite), "tier": suite.get("tier"),
            "smoke": suite.get("smoke") is True, "head": taking.head, "state": NOT_RUN, "why": why}


def _owes_an_answer(taking: Taking, suite: reader.Block) -> bool:
    if not _hosted(taking, suite):
        return _held(taking, suite) is None
    try:
        return not _listed(taking, reader.as_text(suite.get("workflow")))
    except scenarios.Unread:
        return True


def _the_question(taking: Taking, paid: list[tuple[reader.Block, str]]) -> str:
    names = [_name(suite) for suite, _why in paid]
    costs = "; ".join(f"`{_name(suite)}`: {why}" for suite, why in paid)
    given = "" if not taking.asked.spends else (
        f"The go names {', '.join(f'`{one}`' for one in taking.asked.spends)}, which are not the "
        "paid suites owed, so none was started. ")
    flags = " ".join(f"--spends {shlex.quote(name)}" for name in names)
    if taking.this.asked.go:
        flags += " --go <the answer already given>"
    return (f"{given}This release needs its paid suites run at {taking.head[:12]}: {costs}. Run "
            f"again with `{flags}`: that call is what asks the person, so put no other question. "
            "Where they decline, run again with `--refused`, and the release is refused.")


def take(taking: Taking, suites: list[reader.Block], keep: Keep) -> tuple[list[reader.Block],
                                                                          str | None]:
    results: dict[int, reader.Block] = {}
    waiting: list[str] = []
    waiting_paid: list[str] = []

    def kept(place: int, result: reader.Block) -> None:
        results[place] = result
        keep([results[one] for one in sorted(results)])

    def run_all(places: list[int]) -> None:
        for place in places:
            try:
                kept(place, _taken(taking, suites[place]))
            except _Waits as waits:
                if str(waits) not in waiting:
                    waiting.append(str(waits))
                if costs[place] is not None:
                    waiting_paid.append(_name(suites[place]))
                kept(place, _unstarted(taking, suites[place], f"it waits for the go to {waits}"))

    def stopped_by(places: list[int]) -> list[str]:
        return [_name(suites[one]) for one in places if results[one].get("state") != PASSED]

    costs = {place: cost_of(taking, suite) for place, suite in enumerate(suites)}
    free = [place for place in costs if costs[place] is None]
    smoke = [place for place in free if suites[place].get("smoke") is True]
    rest = [place for place in free if place not in smoke]
    paid = [place for place in costs if costs[place] is not None]

    def leave(places: list[int], because: list[str]) -> None:
        for place in places:
            kept(place, _unstarted(taking, suites[place], "it was not started, "
                                   f"{', '.join(f'`{one}`' for one in because)} not having passed"))

    run_all(smoke)
    bad = stopped_by(smoke)
    if bad:
        leave([*rest, *paid], bad)
    else:
        run_all(rest)
        bad = stopped_by(rest)
        if bad:
            leave(paid, bad)
        else:
            question = _take_the_paid(taking, suites, paid, costs, run_all, kept)
            if question is not None:
                return [results[one] for one in sorted(results)], question
    asked = None if not waiting else _by_hand(taking, waiting, waiting_paid)
    return [results[one] for one in sorted(results)], asked


def _by_hand(taking: Taking, waiting: list[str], paid: list[str]) -> str:
    branch = scenarios._branch(taking.this.root)
    kept = "".join(f" `--spends {shlex.quote(name)}`" for name in paid)
    beside = f" Beside it give{kept} again, which they already agreed to." if paid else ""
    return (f"Ask the person for the go to {'; and to '.join(waiting)}. On a yes, run again with "
            f"`--go` and their answer, which names each workflow and `{branch}`.{beside} On a no, "
            "run again with `--refused`, and the release is refused.")


def _unready(taking: Taking, suite: reader.Block) -> str:
    try:
        if not _hosted(taking, suite):
            _ready(taking, suite)
            return ""
        target = _target_of(taking, suite)
        if target is not None:
            scenarios._hold_the_target(taking.this, suite, target)
            scenarios._serves(taking.this, target, taking.head)
    except (scenarios.Halt, scenarios.Unread, record_store.Unreadable, register.Unreadable,
            reader.ConfigError) as error:
        return error.why if isinstance(error, scenarios.Halt) else str(error)
    return ""


def _denied(taking: Taking, suite: reader.Block) -> str:
    said = ("it costs money and the project states `spend_guard.approval: denied`, so no session "
            "starts it. ")
    if _hosted(taking, suite):
        return said + "A person starts it on the host at this commit, and its run is then read"
    return said + ("It runs from here alone, where no run a person makes is read. List a workflow "
                   "of the host that runs it and that a person starts, or state "
                   "`spend_guard.approval: per_invocation`")


def _take_the_paid(taking: Taking, suites: list[reader.Block], paid: list[int],
                   costs: dict[int, str | None], run_all: Callable[[list[int]], None],
                   kept: Callable[[int, reader.Block], None]) -> str | None:
    owed = [place for place in paid if _owes_an_answer(taking, suites[place])]
    run_all([place for place in paid if place not in owed])
    if not owed:
        return None
    unready = {place: said for place in owed for said in [_unready(taking, suites[place])] if said}
    if unready:
        short = [_name(suites[place]) for place in unready]
        for place in owed:
            kept(place, _unstarted(taking, suites[place], unready.get(place) or (
                "it was not started, "
                f"{', '.join(f'`{one}`' for one in short)} being unable to run")))
        return None
    if taking.this.resolved.get("spend_guard.approval") == "denied":
        for place in owed:
            kept(place, _unstarted(taking, suites[place], _denied(taking, suites[place])))
        return None
    if taking.asked.refused:
        why = DECLINED
    elif sorted(taking.asked.spends) == sorted(_name(suites[place]) for place in owed):
        run_all(owed)
        return None
    else:
        for place in owed:
            kept(place, _unstarted(taking, suites[place],
                                   "it costs money and waits for the person's answer"))
        return _the_question(taking, [(suites[place], reader.as_text(costs[place]))
                                      for place in owed])
    for place in owed:
        kept(place, _unstarted(taking, suites[place], why))
    return None
