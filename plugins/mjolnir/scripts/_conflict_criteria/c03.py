#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402
from _values import Value, as_block, as_list  # noqa: E402

MINE = "one\nmine\nthree\n"


def reply_of(output: str) -> str:
    try:
        loaded: Value = json.loads(output)
    except json.JSONDecodeError:
        return ""
    return "\n".join(str(sentence) for sentence in as_list(as_block(loaded).get("reply")))


def conflict_ends_the_pass(check: p.Check, scratch: str, *, committed: bool) -> None:
    half = "committed" if committed else "uncommitted"
    world = p.World(scratch, name=half)
    try:
        mine = world.session("ann")
        if committed:
            mine.commits()
        else:
            mine.edits(p.SHARED, MINE)
            mine.git("add", p.SHARED)
            mine.edits(p.BESIDE, "not staged\n")

        shared = Path(mine.tree) / p.SHARED
        head_before = mine.head()
        stood_before = mine.as_it_stood()
        shared_before = shared.read_bytes()

        running = mine.starts_the_pass() if committed else mine.starts_the_pass(
            "--check", p.A_CHECK
        )
        started = p.within(p.BOUND, lambda: bool(world.ran("first")))
        check(
            f"{half}: the pass runs its check while nothing conflicts",
            started and running.going(),
            running.output(),
        )
        if not started:
            return

        world.lands()
        status = running.ends_within(p.BOUND)
        output = running.output()
        ended = status is not None
        check(
            f"{half}: the pass ends within a minute of the conflict, and not as passed",
            ended and status != 0,
            f"exit status {status}: {output}",
        )

        reply = reply_of(output)
        check(
            f"{half}: the reply says there is a conflict",
            "conflict" in reply.lower(),
            output,
        )
        check(f"{half}: the reply names the branch", mine.branch in reply, output)
        check(f"{half}: the reply names the file in conflict", p.SHARED in reply, output)

        check(
            f"{half}: nothing the pass started is left running",
            ended and p.within(5, lambda: not world.still_running()),
            str(world.still_running()),
        )
        places = world.held_places()
        check(
            f"{half}: the place of the full pass is free",
            ended and "0 against the cap" in places,
            places,
        )

        stood_after = mine.as_it_stood()
        check(
            f"{half}: the tree and the staged files are the same after the reading",
            ended and stood_after == stood_before,
            f"before: {stood_before!r}\nafter: {stood_after!r}",
        )
        shared_after = shared.read_bytes()
        check(
            f"{half}: the file in conflict holds the session's own text",
            ended and shared_after == shared_before,
            f"before: {shared_before!r}\nafter: {shared_after!r}",
        )
        head_after = mine.head()
        check(
            f"{half}: the branch is at the same commit",
            ended and head_after == head_before,
            f"before: {head_before}, after: {head_after}",
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    conflict_ends_the_pass(check, scratch, committed=True)
    conflict_ends_the_pass(check, scratch, committed=False)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
