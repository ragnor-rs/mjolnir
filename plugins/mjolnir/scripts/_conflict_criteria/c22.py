#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

WRITING = ("mjolnir:test-writer", "general-purpose")
READING = ("mjolnir:critic", "mjolnir:researcher", "mjolnir:web-reader")
MERGE = "git merge origin/main"


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch)
    try:
        mine = world.session("ann")

        def start(kind: str) -> str:
            return mine.refused(
                "Agent", {"subagent_type": kind, "description": "x", "prompt": "y"}
            )

        def writers_are_refused() -> bool:
            return all(start(kind).startswith("deny:") for kind in WRITING)

        def writers_may_start() -> bool:
            return all(start(kind) == "" for kind in WRITING)

        def check_the_starts(when: str) -> None:
            for kind in WRITING:
                said = start(kind)
                check(f"{when}, starting {kind} is refused", said.startswith("deny:"), said)
            for kind in READING:
                said = start(kind)
                check(f"{when}, starting {kind} goes through", said == "", said)

        mine.commits()
        for kind in (*WRITING, *READING):
            said = start(kind)
            check(f"before the conflict, starting {kind} goes through", said == "", said)

        mine.dispatches("writer-one", WRITING[0])
        mine.dispatches("writer-two", WRITING[1])
        world.lands()
        mine.told_after_a_call()
        p.within(p.BOUND, writers_are_refused)
        check_the_starts("in conflict, with writing agents still running")

        said = mine.refused_command(MERGE)
        check(
            "the merge is refused while two writing agents run", said.startswith("deny:"), said
        )
        mine.agent_ends("writer-one")
        said = mine.refused_command(MERGE)
        check(
            "the merge is refused while one writing agent still runs",
            said.startswith("deny:"),
            said,
        )
        mine.agent_ends("writer-two")
        p.within(p.BOUND, lambda: mine.refused_command(MERGE) == "")
        said = mine.refused_command(MERGE)
        check("the merge goes through once every writing agent ended", said == "", said)
        check_the_starts("in conflict, with no agent running")

        mine.begins_a_merge()
        check_the_starts("with the merge begun and unfinished")
        mine.told_after_a_call()
        check_the_starts("with the merge unfinished, after another reading")

        mine.git("merge", "--abort")
        mine.merges_main()
        mine.told_after_a_call()
        p.within(p.BOUND, writers_may_start)
        for kind in (*WRITING, *READING):
            said = start(kind)
            check(f"with the conflict resolved, starting {kind} goes through", said == "", said)
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
