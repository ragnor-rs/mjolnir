#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

QUIET_SECONDS = 5


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch)
    try:
        mine = world.session("ann")
        mine.commits()
        conflicting = mine.pushes()
        conflicting_run = world.host_run(p.HOST_CHECK, mine.branch, conflicting)

        world.lands()
        mine.merges_main()
        fix = mine.pushes()
        fix_runs = {
            world.host_run(p.HOST_CHECK, mine.branch, fix),
            world.host_run(p.GATE, mine.branch, fix, status="queued"),
        }
        check(
            "the fix is pushed as a commit of its own",
            fix != conflicting,
            f"both pushes gave {fix}",
        )

        late_cancel = mine.runs_port("cancel", conflicting)
        status = late_cancel.ends_within(p.BOUND)
        check(
            "the late cancel of the conflicting commit is performed",
            status == 0,
            f"exit status {status}: {late_cancel.output()}",
        )
        check(
            "the late cancel stops the run of the conflicting commit",
            p.within(QUIET_SECONDS, lambda: conflicting_run in world.cancelled()),
            f"run {conflicting_run} is not among the cancelled {world.cancelled()}",
        )

        fix_was_cancelled = p.within(
            QUIET_SECONDS, lambda: not fix_runs.isdisjoint(world.cancelled())
        )
        check(
            "the late cancel leaves the checks of the commit that carries the fix running",
            not fix_was_cancelled,
            f"runs of the fix {sorted(fix_runs)}, cancelled {world.cancelled()}",
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
