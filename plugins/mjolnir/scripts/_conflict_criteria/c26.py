#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

SQUASHED = "one\nmine\nthree\n"
LATER = "one\nlater\nthree\n"
QUIET_SECONDS = 5


def speaks_of_a_conflict(text: str) -> bool:
    return "conflict" in text.lower()


def names_the_conflict(text: str, branch: str) -> bool:
    return speaks_of_a_conflict(text) and branch in text and p.SHARED in text


def woken_with(watches: list[p.Running]) -> str:
    return "\n".join(
        watch.output()
        for watch in watches
        if not watch.going() and watch.ends_within(1) == 2
    )


def a_landed_branch_is_left_alone(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="landed")
    try:
        mine = world.session("ann")
        head = mine.commits()
        mine.pushes()
        world.lands(p.SHARED, SQUASHED)
        world.landed(mine.branch, head)
        world.lands(p.SHARED, LATER)

        told = mine.told_after_a_call()
        check(
            "a session whose pull request landed is told of no conflict after a call",
            not speaks_of_a_conflict(told),
            told,
        )

        watches = mine.goes_idle()
        woken = p.within(QUIET_SECONDS, lambda: speaks_of_a_conflict(woken_with(watches)))
        check(
            "an idle session whose pull request landed is not woken up for a conflict",
            not woken,
            woken_with(watches),
        )
    finally:
        world.ends()


def an_open_branch_is_told_after_a_call(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="open-call")
    try:
        mine = world.session("ann")
        mine.commits()
        mine.pushes()
        world.lands(p.SHARED, SQUASHED)
        world.lands(p.SHARED, LATER)

        told = mine.told_after_a_call()
        check(
            "a session whose pull request is still open is told of the conflict after a call",
            names_the_conflict(told, mine.branch),
            told,
        )
    finally:
        world.ends()


def an_open_branch_is_woken_up(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="open-idle")
    try:
        mine = world.session("ann")
        mine.commits()
        mine.pushes()
        world.lands(p.SHARED, SQUASHED)
        world.lands(p.SHARED, LATER)

        branch = mine.branch
        watches = mine.goes_idle()
        woken = p.within(p.BOUND, lambda: names_the_conflict(woken_with(watches), branch))
        check(
            "an idle session whose pull request is still open is woken up for the conflict",
            woken,
            woken_with(watches),
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    a_landed_branch_is_left_alone(check, scratch)
    an_open_branch_is_told_after_a_call(check, scratch)
    an_open_branch_is_woken_up(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
