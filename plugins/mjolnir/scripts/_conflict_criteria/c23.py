#!/usr/bin/env python3
from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

QUIET_SECONDS = 5.0


def speaks_of_a_conflict(text: str) -> bool:
    return "conflict" in text.lower()


def told_of_a_conflict(call: Callable[[], str], seconds: float) -> str:
    heard: list[str] = []

    def told() -> bool:
        heard.append(call())
        return speaks_of_a_conflict(heard[-1])

    p.within(seconds, told)
    return "\n".join(text for text in heard if speaks_of_a_conflict(text))


def woken_by_a_conflict(watches: Sequence[p.Running], seconds: float) -> str:
    def wakings() -> list[str]:
        ended = [watch for watch in watches if not watch.going()]
        woke = [watch.output() for watch in ended if watch.ends_within(1) == 2]
        return [text for text in woke if speaks_of_a_conflict(text)]

    p.within(seconds, lambda: bool(wakings()))
    return "\n".join(wakings())


def only_one_branch_conflicts(check: p.Check, scratch: str) -> bool:
    world = p.World(scratch, name="one")
    try:
        mine = world.session("ann")
        other = world.session("bob")
        mine.commits()
        other.commits(p.BESIDE, "another file\n")
        mine.dispatches("a-reader", "mjolnir:web-reader")
        mine.dispatches("ann-critic", "mjolnir:critic")
        other.dispatches("bob-critic", "mjolnir:critic")
        world.lands()

        message = told_of_a_conflict(mine.told_after_a_call, p.BOUND)
        check(
            "the session in conflict is told so, and its own critic is named",
            "ann-critic" in message,
            message or "no message about a conflict",
        )
        if not message:
            return False

        other_message = told_of_a_conflict(other.told_after_a_call, QUIET_SECONDS)
        check(
            "the session whose branch does not conflict is told of no conflict",
            not other_message,
            other_message,
        )

        messages = message + "\n" + mine.told_after_a_call()
        check(
            "the web reader of the session in conflict is named in no message",
            "a-reader" not in messages,
            messages,
        )
        check(
            "the critic of the other session is named in no message to the session in conflict",
            "bob-critic" not in messages,
            messages,
        )
        return True
    finally:
        world.ends()


def both_branches_conflict(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="both")
    try:
        mine = world.session("ann")
        other = world.session("bob")
        mine.commits()
        other.commits()
        mine.dispatches("a-reader", "mjolnir:web-reader")
        mine.dispatches("ann-critic", "mjolnir:critic")
        other.dispatches("bob-reader", "mjolnir:web-reader")
        other.dispatches("bob-critic", "mjolnir:critic")
        world.lands()

        message = told_of_a_conflict(mine.told_after_a_call, p.BOUND)
        check(
            "with both in conflict, the first session is told about its own critic",
            "ann-critic" in message,
            message or "no message about a conflict",
        )
        check(
            "with both in conflict, the first session is told of no agent of the other",
            "bob-critic" not in message and "bob-reader" not in message,
            message,
        )
        check(
            "with both in conflict, the first session's web reader is not named",
            "a-reader" not in message,
            message,
        )
        if not message:
            return

        other_message = told_of_a_conflict(other.told_after_a_call, p.BOUND)
        check(
            "with both in conflict, the other session is told about its own critic",
            "bob-critic" in other_message,
            other_message or "no message about a conflict",
        )
        check(
            "with both in conflict, the other session is told of no agent of the first",
            "ann-critic" not in other_message and "a-reader" not in other_message,
            other_message,
        )
        check(
            "with both in conflict, the other session's web reader is not named",
            "bob-reader" not in other_message,
            other_message,
        )
    finally:
        world.ends()


def idle_sessions(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="idle")
    try:
        mine = world.session("ann")
        other = world.session("bob")
        mine.commits()
        other.commits(p.BESIDE, "another file\n")
        mine.dispatches("a-reader", "mjolnir:web-reader")
        mine.dispatches("ann-critic", "mjolnir:critic")
        other.dispatches("bob-critic", "mjolnir:critic")
        my_watches = mine.goes_idle()
        other_watches = other.goes_idle()
        world.lands()

        message = woken_by_a_conflict(my_watches, p.BOUND)
        check(
            "the idle session in conflict is woken up, and its own critic is named",
            "ann-critic" in message,
            message or "not woken up about a conflict",
        )
        check(
            "the web reader of the idle session in conflict is not named",
            "a-reader" not in message,
            message,
        )
        check(
            "the critic of the other session is not named to the idle session in conflict",
            "bob-critic" not in message,
            message,
        )

        other_message = woken_by_a_conflict(other_watches, QUIET_SECONDS)
        check(
            "the idle session whose branch does not conflict is not woken up about one",
            not other_message,
            other_message,
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    if not only_one_branch_conflicts(check, scratch):
        return
    both_branches_conflict(check, scratch)
    idle_sessions(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
