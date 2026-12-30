#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

QUIET_SECONDS = 5


def plants_the_others(world: p.World, branch: str, commit: str) -> dict[str, int]:
    other = world.session("bob")
    main_commit = other.head()
    other_commit = other.commits(p.SHARED, "one\nanother\nthree\n")
    return {
        "a run of another branch": world.host_run(p.HOST_CHECK, other.branch, other_commit),
        "a run on main": world.host_run(p.HOST_CHECK, "main", main_commit),
        "a deploy started from the same branch": world.host_run(
            p.DEPLOY, branch, commit, event="workflow_dispatch"
        ),
    }


def judges_the_others(
    check: p.Check, world: p.World, after: str, others: dict[str, int]
) -> None:
    p.within(QUIET_SECONDS, lambda: set(others.values()) <= set(world.cancelled()))
    cancelled = world.cancelled()
    for name, run in others.items():
        check(
            f"after {after}, {name} is still going",
            run not in cancelled,
            f"run {run} is among the cancelled runs {cancelled}",
        )


def a_wait_that_ends_on_the_conflict(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="wait")
    try:
        mine = world.session("ann")
        mine.commits()
        commit = mine.pushes()
        own = world.host_run(p.HOST_CHECK, mine.branch, commit)
        others = plants_the_others(world, mine.branch, commit)

        waiting = mine.runs_port("settle", commit, "1", "wait", "synchronize")
        world.lands()
        status = waiting.ends_within(p.BOUND)
        output = waiting.output()
        check(
            "the wait ends on the conflict",
            status is not None and "conflict" in output.lower(),
            f"exit status {status}, output: {output}",
        )
        check(
            "the wait that ended on the conflict cancelled the branch's own check",
            status is not None and p.within(p.BOUND, lambda: own in world.cancelled()),
            f"run {own} is not among the cancelled runs {world.cancelled()}",
        )
        judges_the_others(check, world, "the cancel of a wait that met a conflict", others)
    finally:
        world.ends()


def a_cancel_alone(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="cancel")
    try:
        mine = world.session("ann")
        mine.commits()
        commit = mine.pushes()
        own = world.host_run(p.HOST_CHECK, mine.branch, commit)
        others = plants_the_others(world, mine.branch, commit)
        landed = world.lands()
        others["a run on main at the commit that landed"] = world.host_run(
            p.HOST_CHECK, "main", landed
        )

        cancelling = mine.runs_port("cancel", commit)
        status = cancelling.ends_within(p.BOUND)
        check(
            "the cancel of the commit in conflict is performed",
            status == 0,
            f"exit status {status}, output: {cancelling.output()}",
        )
        check(
            "the cancel alone cancelled the branch's own check",
            status is not None and own in world.cancelled(),
            f"run {own} is not among the cancelled runs {world.cancelled()}",
        )
        judges_the_others(check, world, "the cancel alone", others)
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    a_wait_that_ends_on_the_conflict(check, scratch)
    a_cancel_alone(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
