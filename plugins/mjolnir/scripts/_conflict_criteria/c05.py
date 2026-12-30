#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

AFFECTED_CONFLICT_EXIT = 4
SCENARIO_CONFLICT_EXIT = 7


def judges_the_end(
    check: p.Check, world: p.World, what: str, name: str, branch: str, run: p.Running, status: int
) -> None:
    ended = run.ends_within(1)
    output = run.output()
    left = world.still_running(name)
    check(f"{what}: the run ends within a minute", ended is not None, output)
    check(f"{what}: it exits {status}", ended == status, f"exit {ended}: {output}")
    check(f"{what}: no process of it is left", not left, f"still running: {left}")
    check(f"{what}: the output says conflict", "conflict" in output.lower(), output)
    check(f"{what}: the output names the conflicting file", p.SHARED in output, output)
    check(f"{what}: the output names the branch", branch in output, output)


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, affected="sleep 100", scenario="sleep 100")
    try:
        ann = world.session("ann")
        bob = world.session("bob")
        ann.commits()
        bob.commits()
        bob.keeps_design("plan", "research", "implementation", "tests")

        affected = ann.starts_the_affected_tests()
        scenarios = bob.starts_the_scenarios()
        began = p.within(20, lambda: bool(world.ran("affected")) and bool(world.ran("scenario")))
        check(
            "the affected tests and the scenario both began",
            began,
            f"affected: {affected.output()}\nscenarios: {scenarios.output()}",
        )
        if not began:
            return
        check("the affected tests run until main moves", affected.going(), affected.output())
        check("the scenarios run until main moves", scenarios.going(), scenarios.output())

        world.lands()
        p.within(
            p.BOUND,
            lambda: not (
                affected.going()
                or scenarios.going()
                or world.still_running("affected")
                or world.still_running("scenario")
            ),
        )

        judges_the_end(
            check,
            world,
            "affected tests",
            "affected",
            ann.branch,
            affected,
            AFFECTED_CONFLICT_EXIT,
        )
        judges_the_end(
            check,
            world,
            "end-to-end scenarios",
            "scenario",
            bob.branch,
            scenarios,
            SCENARIO_CONFLICT_EXIT,
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
