#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402
from _values import Block, Value, as_block, as_list  # noqa: E402

QUIET_SECONDS = 5


@dataclass(frozen=True)
class Waiting:
    operation: str
    world: p.World
    wait: p.Running
    unfinished: frozenset[int]
    finished: int


def begins_waiting(world: p.World, operation: str) -> Waiting:
    session = world.session("ann")
    session.commits()
    commit = session.pushes()
    running = world.host_run(p.A_CHECK, session.branch, commit)
    queued = world.host_run(p.B_CHECK, session.branch, commit, status="queued")
    finished = world.host_run(
        p.HOST_CHECK, session.branch, commit, status="completed", conclusion="success"
    )
    if operation == "settle":
        wait = session.runs_port("settle", commit, "1", "wait", "synchronize")
    else:
        wait = session.runs_port("conclusion", str(running), "wait", "1")
    return Waiting(operation, world, wait, frozenset({running, queued}), finished)


def document(text: str) -> Block:
    try:
        loaded: Value = json.loads(text)
    except ValueError:
        return {}
    return as_block(loaded)


def seconds_left(deadline: float) -> int:
    return max(1, round(deadline - time.monotonic()))


def judges_before_the_merge(check: p.Check, waiting: Waiting) -> None:
    name = waiting.operation
    going = waiting.wait.going()
    check(
        f"{name}: the session still waits while nothing conflicts",
        going,
        "" if going else waiting.wait.output(),
    )
    asked = waiting.world.cancelled()
    check(
        f"{name}: no run is asked to be cancelled while nothing conflicts",
        not asked,
        f"cancelled: {asked}",
    )


def judges_after_the_merge(check: p.Check, waiting: Waiting, deadline: float) -> None:
    name = waiting.operation
    world = waiting.world
    status = waiting.wait.ends_within(seconds_left(deadline))
    every_run_asked = p.within(
        seconds_left(deadline), lambda: waiting.unfinished <= set(world.cancelled())
    )
    asked = world.cancelled()
    output = "the wait still runs" if status is None else waiting.wait.output()
    printed: Block = {} if status is None else document(output)
    result = as_block(printed.get("result"))

    check(
        f"{name}: the wait ends within a minute of the merge, with exit status 0",
        status == 0,
        f"status {status}: {output}",
    )
    check(f"{name}: the wait reports itself performed", printed.get("performed") is True, output)
    check(
        f"{name}: the wait ends on the conflict",
        result.get("merge_state") == "conflicting",
        output,
    )
    check(
        f"{name}: the wait names the file in conflict",
        p.SHARED in as_list(result.get("files")),
        output,
    )
    check(
        f"{name}: the host is asked to cancel the running and the queued run within a minute",
        every_run_asked,
        f"expected {sorted(waiting.unfinished)}, cancelled: {asked}",
    )
    check(
        f"{name}: the host is asked to cancel those two runs and not the completed one",
        set(asked) == waiting.unfinished,
        f"expected {sorted(waiting.unfinished)}, completed {waiting.finished}, cancelled: {asked}",
    )


def cases(check: p.Check, scratch: str) -> None:
    settle_world = p.World(scratch, name="settle")
    try:
        conclusion_world = p.World(scratch, name="conclusion")
        try:
            both = (
                begins_waiting(settle_world, "settle"),
                begins_waiting(conclusion_world, "conclusion"),
            )
            p.within(QUIET_SECONDS, lambda: not all(each.wait.going() for each in both))
            for waiting in both:
                judges_before_the_merge(check, waiting)

            for waiting in both:
                waiting.world.lands()
            deadline = time.monotonic() + p.BOUND
            for waiting in both:
                judges_after_the_merge(check, waiting, deadline)
        finally:
            conclusion_world.ends()
    finally:
        settle_world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
