#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

PLUGIN = HERE.parent
REPOSITORY = HERE.parents[2]
EXIT_IN_CONFLICT = 4


def names_the_conflict(text: str) -> bool:
    return "conflict" in text.lower() and p.SHARED in text


def hears_of_the_conflict(call: Callable[[], str], heard: list[str]) -> bool:
    heard.append(call())
    return names_the_conflict(heard[-1])


def existing_files_named_in(text: str) -> list[Path]:
    found: list[Path] = []
    for match in re.finditer(r"[^\s`'\"()<>\[\],;]+", text):
        word: str = match.group(0)
        named = word.split("#")[0].rstrip(".:")
        if not named or named == p.SHARED:
            continue
        for root in (PLUGIN, REPOSITORY):
            path = root / named
            if path.is_file() and path not in found:
                found.append(path)
    return found


def states_the_order_of_the_work(path: Path) -> bool:
    if path.suffix == ".py":
        return False
    text = path.read_text(encoding="utf-8", errors="replace").lower()
    return "conflict" in text and "merge" in text


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, check="true")
    try:
        mine = world.session("ann")
        mine.commits()
        before = mine.told_after_a_call()
        check(
            "a session whose branch merges cleanly is told of no conflict",
            not names_the_conflict(before),
            before,
        )

        world.lands()
        heard: list[str] = []
        p.within(p.BOUND, lambda: hears_of_the_conflict(mine.told_after_a_call, heard))
        told = next((text for text in heard if names_the_conflict(text)), "")
        check(
            "a session at work, with nothing pushed and no check running, is told of the conflict"
            " and of the file in conflict",
            told != "",
            heard[-1] if heard else "nothing was read",
        )
        check(
            "what it is told names, by its path, an existing file that states the order of the work",
            any(states_the_order_of_the_work(path) for path in existing_files_named_in(told)),
            told,
        )

        early = mine.starts_the_pass()
        status = early.ends_within(p.BOUND)
        check(
            "a full pass started while the branch is in conflict exits 4",
            status == EXIT_IN_CONFLICT,
            f"exit {status}: {early.output()}",
        )
        began_early = world.ran("first")
        check(
            "no check of that pass began",
            began_early == [],
            f"started: {began_early}",
        )

        mine.merges_main()
        later = mine.starts_the_pass()
        check(
            "once the target branch is merged in, the checks of a full pass begin",
            p.within(p.BOUND, lambda: len(world.ran("first")) > len(began_early)),
            later.output(),
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
