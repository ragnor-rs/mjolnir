#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

THEIRS_AGAIN = "one\ntheirs again\nthree\n"
FIRST_RESOLUTION = "one\nmine and theirs\nthree\n"


def names_the_conflict(told: str, branch: str) -> bool:
    return "conflict" in told.lower() and branch in told and p.SHARED in told


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch)
    try:
        mine = world.session("ann")
        mine.commits()
        world.lands()
        told = mine.told_after_a_call()
        check(
            "the session is told of the first conflict",
            names_the_conflict(told, mine.branch),
            told,
        )

        mine.begins_a_merge()
        world.lands(p.SHARED, THEIRS_AGAIN)
        told = mine.told_after_a_call()
        check(
            "nothing is told of a conflict while the merge is in progress",
            "conflict" not in told.lower(),
            told,
        )

        mine.edits(p.SHARED, FIRST_RESOLUTION)
        mine.git("add", "--all")
        mine.git("commit", "-q", "-m", "Merge main")
        told = mine.told_after_a_call()
        check(
            "the second conflict is told once the merge is committed",
            names_the_conflict(told, mine.branch),
            told,
        )

        early = mine.starts_the_pass()
        p.within(p.BOUND, lambda: not early.going() or bool(world.ran("first")))
        status = early.ends_within(2)
        check(
            "a full pass started over the second conflict exits 4",
            status == 4,
            f"exit status {status}",
        )
        began = world.ran("first") + world.ran("second")
        check(
            "no check of that pass began",
            not began,
            f"processes of checks that began: {began}",
        )
        if status != 4 or began:
            return

        mine.merges_main()
        passing = mine.starts_the_pass()
        check(
            "a full pass begins its checks once the second conflict is resolved",
            p.within(p.BOUND, lambda: bool(world.ran("first")) or not passing.going())
            and bool(world.ran("first")),
            f"still running: {passing.going()}",
        )
        told = mine.told_after_a_call()
        check(
            "nothing is told of a conflict once the second one is resolved",
            "conflict" not in told.lower(),
            told,
        )
        check(
            "the full pass over the resolved tree goes on",
            not p.within(5, lambda: not passing.going()),
            f"still running: {passing.going()}",
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
