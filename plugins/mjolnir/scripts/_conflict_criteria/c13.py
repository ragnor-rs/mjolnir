#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

WAKES = 2
QUIET_SECONDS = 5


def tells_the_conflict(text: str, branch: str) -> bool:
    return "conflict" in text.lower() and branch in text and p.SHARED in text


def wake_ups(watches: list[p.Running]) -> list[str]:
    return [
        watch.output()
        for watch in watches
        if not watch.going() and watch.ends_within(1) == WAKES
    ]


def woken_over_the_conflict(watches: list[p.Running], branch: str) -> bool:
    return any(tells_the_conflict(text, branch) for text in wake_ups(watches))


def described(watches: list[p.Running]) -> str:
    if not watches:
        return "no watch was started"
    return "\n".join(
        "still running" if watch.going() else f"exit {watch.ends_within(1)}: {watch.output()}"
        for watch in watches
    )


def merge_within_the_limit(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="within")
    try:
        mine = world.session("ann")
        mine.commits()
        mine.pushes()

        watches = mine.goes_idle()
        check(
            "an idle session is not woken over a conflict while there is none",
            not p.within(QUIET_SECONDS, lambda: woken_over_the_conflict(watches, mine.branch)),
            described(watches),
        )

        world.lands()
        check(
            "a conflicting merge within the limit wakes the idle session with the conflict, "
            "its branch and its file",
            p.within(p.BOUND, lambda: woken_over_the_conflict(watches, mine.branch)),
            described(watches),
        )

        mine.merges_main()
        mine.pushes()
        told = mine.told_after_a_call()
        check(
            "the conflict is no longer told once the woken session has fixed it",
            not tells_the_conflict(told, mine.branch),
            told,
        )
        watches_after = mine.goes_idle()
        check(
            "the session that fixed the conflict is not woken over it again",
            not p.within(
                QUIET_SECONDS, lambda: woken_over_the_conflict(watches_after, mine.branch)
            ),
            described(watches_after),
        )
    finally:
        world.ends()


def merge_after_the_limit(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="after")
    try:
        mine = world.session("ann")
        mine.commits()
        mine.pushes()

        watches = mine.goes_idle(watch_for=2.0)
        ended = p.within(p.BOUND, lambda: not any(watch.going() for watch in watches))
        check(
            "the watch of an idle session ends at its limit",
            bool(watches) and ended,
            described(watches),
        )
        check(
            "a watch that ends at its limit neither wakes the session nor tells of a conflict",
            bool(watches)
            and ended
            and not wake_ups(watches)
            and not any(tells_the_conflict(watch.output(), mine.branch) for watch in watches),
            described(watches),
        )

        world.lands()
        told = mine.told_after_a_call()
        check(
            "after the limit the session is told the conflict, its branch and its file "
            "the next time it is used",
            tells_the_conflict(told, mine.branch),
            told,
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    merge_within_the_limit(check, scratch)
    merge_after_the_limit(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
