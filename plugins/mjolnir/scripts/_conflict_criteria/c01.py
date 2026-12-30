#!/usr/bin/env python3
from __future__ import annotations

import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch)
    try:
        mine = world.session("ann")
        world.session("ben")
        mine.commits()
        running = mine.starts_the_pass()

        started = p.within(p.BOUND, lambda: bool(world.ran("first")))
        check("the full pass starts its first check", started, running.output())
        if not started:
            return
        place_before = world.held_places()
        check("the full pass runs before the merge", running.going(), running.output())
        check(
            "the full pass holds the place before the merge",
            "1 against the cap" in place_before,
            place_before,
        )

        world.lands()
        deadline = time.monotonic() + p.BOUND

        status = running.ends_within(p.BOUND)
        output = running.output()
        check(
            "the full pass ends within a minute of the conflicting merge",
            status is not None,
            output,
        )
        check("the conflict is what ended the pass", status == 4, f"exit {status}: {output}")

        none_left = p.within(
            max(0.0, deadline - time.monotonic()), lambda: not world.still_running()
        )
        check(
            "none of the pass's processes is left within a minute of the merge",
            none_left,
            f"still running: {world.still_running()}",
        )

        place_free = p.within(
            max(0.0, deadline - time.monotonic()),
            lambda: "0 against the cap" in world.held_places(),
        )
        check(
            "the queue shows the place free within a minute of the merge",
            place_free,
            world.held_places(),
        )

        check("the output says there is a conflict", "conflict" in output.lower(), output)
        check("the output names the branch in conflict", mine.branch in output, output)
        check("the output names the conflicting file", p.SHARED in output, output)
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
