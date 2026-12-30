#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

ENDED_BY_A_CONFLICT = 4
UNTIL_FINISH = 'while [ ! -e "$FLAGS/finish" ]; do sleep 0.2; done'


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, check=UNTIL_FINISH)
    try:
        holder = world.session("ann")
        waiter = world.session("bob")
        holder.commits(p.BESIDE, "a change of the holder\n")
        waiter.commits()

        def waiter_is_named() -> bool:
            places = world.held_places()
            return waiter.name in places or waiter.branch in places

        holding = holder.starts_the_pass()
        check(
            "the first session's pass holds the place",
            p.within(
                p.BOUND,
                lambda: len(world.ran("first")) == 1
                and "1 against the cap" in world.held_places(),
            ),
            world.held_places(),
        )

        waiting = waiter.waits_in_line()
        check(
            "the second session is in line before the conflict arises",
            p.within(
                30,
                lambda: "1 session(s) in line" in world.held_places() and waiter_is_named(),
            )
            and waiting.going(),
            world.held_places(),
        )

        world.lands()
        status = waiting.ends_within()
        check(
            "the conflict ends the wait of the session in line",
            status == ENDED_BY_A_CONFLICT,
            f"exit status {status}: {waiting.output()}",
        )

        places = world.held_places()
        check(
            "the session in conflict is no longer in line",
            "1 session(s) in line" not in places and not waiter_is_named(),
            places,
        )
        check(
            "it left while the place was still taken by the first session",
            holding.going() and "1 against the cap" in places,
            places,
        )
        check(
            "no pass began beside the first session's",
            len(world.ran("first")) == 1,
            f"passes that began: {world.ran('first')}",
        )

        world.flag("finish")
        check(
            "the place is free once the first session's pass ended",
            holding.ends_within() is not None
            and p.within(10, lambda: "0 against the cap" in world.held_places()),
            f"{world.held_places()}\n{holding.output()}",
        )
        another_began = p.within(5, lambda: len(world.ran("first")) > 1)
        check(
            "the session in conflict starts no pass when the place becomes free",
            not another_began and len(world.ran("first")) == 1,
            f"passes that began: {world.ran('first')}",
        )
        places = world.held_places()
        check(
            "the session in conflict neither takes the free place nor returns to the line",
            "0 against the cap" in places and not waiter_is_named(),
            places,
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
