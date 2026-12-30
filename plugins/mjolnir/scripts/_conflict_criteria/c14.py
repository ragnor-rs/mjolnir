#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

PLUGIN = HERE.parent
WAKES_THE_SESSION = 2
QUIET_SECONDS = 5


def brought_back_with(watches: list[p.Running]) -> str:
    return "\n".join(
        watch.output()
        for watch in watches
        if not watch.going() and watch.ends_within(1) == WAKES_THE_SESSION
    )


def documents_on_conflicts(text: str) -> list[str]:
    found = {str(match.group(0)) for match in re.finditer(r"[\w.-]+\.md\b", text)}
    names = found - {Path(p.SHARED).name}
    return sorted(
        str(document)
        for name in names
        for document in PLUGIN.rglob(name)
        if "conflict" in document.read_text(encoding="utf-8").lower()
    )


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch)
    try:
        mine = world.session("ann")
        mine.commits()
        pushed = mine.pushes()
        runs = {
            world.host_run(p.HOST_CHECK, mine.branch, pushed),
            world.host_run(p.A_CHECK, mine.branch, pushed),
        }

        watches = mine.goes_idle("PreToolUse", "AskUserQuestion")
        cancelled_early = p.within(QUIET_SECONDS, lambda: bool(world.cancelled()))
        check(
            "with a question open and no conflict, the host's checks are left running",
            not cancelled_early,
            f"cancelled before the conflict: {world.cancelled()}",
        )

        world.lands()
        p.within(
            p.BOUND,
            lambda: (
                runs <= set(world.cancelled())
                and "conflict" in brought_back_with(watches).lower()
            ),
        )

        cancelled = world.cancelled()
        check(
            "the host's checks of the branch are cancelled while the question is still open",
            set(cancelled) == runs,
            f"planted {sorted(runs)}, cancelled {cancelled}",
        )

        message = brought_back_with(watches)
        seen = message or "no watch brought the session back"
        check(
            "what the session reads after the answer says there is a conflict",
            "conflict" in message.lower(),
            seen,
        )
        check(
            "what the session reads after the answer names its branch",
            mine.branch in message,
            seen,
        )
        check(
            "what the session reads after the answer names the file in conflict",
            p.SHARED in message,
            seen,
        )
        check(
            "what the session reads after the answer names the file with the order of the work",
            bool(documents_on_conflicts(message)),
            seen,
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
