#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

PLACE_TAKEN = "1 against the cap"
PLACE_FREE = "0 against the cap"


def a_merge_on_the_host_reaches_the_remote_alone(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="unseen")
    try:
        mine = world.session("ann")
        mine.commits()
        believed = mine.git("rev-parse", "origin/main").strip()
        landed = world.lands().strip()
        still_believed = mine.git("rev-parse", "origin/main").strip()
        check(
            "the clone knows nothing of a merge made on the host when it happens",
            still_believed == believed and still_believed != landed,
            f"before {believed}, after {still_believed}, merged {landed}",
        )
    finally:
        world.ends()


def a_merge_on_the_host_ends_the_running_pass(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="merged")
    try:
        mine = world.session("ann")
        world.session("bob")
        mine.commits()
        running = mine.starts_the_pass()
        under_way = p.within(
            p.BOUND,
            lambda: bool(world.still_running("first")) and PLACE_TAKEN in world.held_places(),
        )
        check(
            "the full pass runs and holds the place before the merge",
            under_way and running.going(),
            f"queue: {world.held_places()}",
        )
        if not under_way:
            return

        world.lands()
        p.within(
            p.BOUND,
            lambda: (
                not running.going()
                and not world.still_running()
                and PLACE_FREE in world.held_places()
            ),
        )

        ended = not running.going()
        left = world.still_running()
        queue = world.held_places()
        output = running.output()
        check(
            "the pass has ended within a minute of the merge on the host",
            ended,
            "the pass still runs",
        )
        check(
            "none of the processes of the pass is left",
            not left,
            f"still alive: {left}",
        )
        check(
            "the queue shows the place free",
            PLACE_FREE in queue,
            f"queue: {queue}",
        )
        check(
            "the output of the pass speaks of a conflict and names the conflicting file",
            ended and "conflict" in output.lower() and p.SHARED in output,
            f"output: {output}",
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    a_merge_on_the_host_reaches_the_remote_alone(check, scratch)
    a_merge_on_the_host_ends_the_running_pass(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
