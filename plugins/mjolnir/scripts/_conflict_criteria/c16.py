#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402


def every_check_is_green(world: p.World, branch: str, commit: str) -> None:
    for workflow in (p.A_CHECK, p.B_CHECK, p.HOST_CHECK, p.GATE):
        world.host_run(workflow, branch, commit, status="completed", conclusion="success")


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch)
    try:
        mine = world.session("ann")
        mine.commits()
        approved = mine.pushes()
        mine.merge_is_approved(approved)
        every_check_is_green(world, mine.branch, approved)
        told = mine.refused_command(mine.merge_command())
        check("the approved merge goes through before the conflict", told == "", told)

        world.lands()
        mine.merges_main()
        fixed = mine.pushes()
        every_check_is_green(world, mine.branch, fixed)
        check(
            "fixing the conflict made a new commit",
            fixed != approved and fixed == mine.head(),
            f"approved {approved}, fixed {fixed}, head {mine.head()}",
        )

        told = mine.refused_command(mine.merge_command())
        check(
            "the approval given before the conflict does not let the fixed commit merge",
            told != "",
            f"the merge of {fixed} went through on the approval of {approved}",
        )

        mine.merge_is_approved(fixed)
        told = mine.refused_command(mine.merge_command())
        check(
            "an approval at the fixed commit is all the merge was waiting for",
            told == "",
            told,
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
