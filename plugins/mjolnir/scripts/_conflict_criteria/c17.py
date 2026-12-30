#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

PASSED = 0
ENDED_BY_A_CONFLICT = 4


def a_check_during_the_merge(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="resolving", check="sleep 6; exit 0")
    try:
        mine = world.session("ann")
        mine.commits()
        world.lands()
        mine.begins_a_merge()
        mine.edits(p.SHARED, "one\nmine and theirs\nthree\n")
        running = mine.starts_the_pass("--check", p.A_CHECK)
        started = p.within(p.BOUND, lambda: bool(world.ran("first")))
        check("the check starts while the merge is being resolved", started, running.output())
        if not started:
            return
        world.lands(p.SHARED, "one\ntheirs again\nthree\n")
        check(
            "the check is still running when a further conflicting change has landed",
            bool(world.still_running("first")),
            running.output(),
        )
        status = running.ends_within()
        check(
            "the check run while the merge is being resolved runs to its end and passes",
            status == PASSED,
            f"exit status {status}: {running.output()}",
        )
    finally:
        world.ends()


def a_pass_outside_a_merge(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="unmerged", check="sleep 30; exit 0")
    try:
        mine = world.session("ann")
        mine.commits()
        running = mine.starts_the_pass()
        started = p.within(p.BOUND, lambda: bool(world.ran("first")))
        check("the full pass outside a merge starts", started, running.output())
        if not started:
            return
        world.lands()
        status = running.ends_within()
        check(
            "the same conflict does end a full pass where no merge is being resolved",
            status == ENDED_BY_A_CONFLICT,
            f"exit status {status}: {running.output()}",
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    a_check_during_the_merge(check, scratch)
    a_pass_outside_a_merge(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
