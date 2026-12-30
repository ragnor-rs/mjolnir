#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402
from _values import Block, Value, as_block, as_list  # noqa: E402

FAILS_UNTIL_LONG = 'test -e "$FLAGS/long" && exec sleep 100; exit 1'
FAILED_PASSES = 3


def document(text: str) -> Block:
    try:
        loaded: Value = json.loads(text)
    except ValueError:
        return {}
    return as_block(loaded)


def passes_in_a_row(output: str) -> int | None:
    for line in as_list(document(output).get("reply")):
        found = re.search(r"(\d+) whole passes in a row", str(line))
        if found:
            return int(found.group(1))
    return None


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, check=FAILS_UNTIL_LONG)
    try:
        mine = world.session("ann")
        tree = str(mine.tree)
        read = ("read", "--root", tree, "--skills-root", tree)

        for number in range(1, FAILED_PASSES + 1):
            mine.commits(p.SHARED, f"one\nmine {number}\nthree\n")
            failing = mine.starts_the_pass()
            status = failing.ends_within(p.BOUND)
            check(
                f"pass {number} runs to its end and fails",
                status == 1,
                f"status {status}: {failing.output()}",
            )

        _, before = mine.asks("local_checks.py", *read)
        check(
            "three failed passes in a row are counted before the stopped pass",
            passes_in_a_row(before) == FAILED_PASSES,
            before,
        )

        world.flag("long")
        mine.commits(p.SHARED, "one\nmine at last\nthree\n")
        started = len(world.ran("first"))
        stopped = mine.starts_the_pass()
        check(
            "the fourth pass is running its check",
            p.within(p.BOUND, lambda: len(world.ran("first")) > started) and stopped.going(),
            stopped.output(),
        )
        world.lands()
        status = stopped.ends_within(p.BOUND)
        check(
            "the running pass is stopped once main conflicts with the branch",
            status is not None,
            f"status {status}: {stopped.output()}",
        )

        _, after = mine.asks("local_checks.py", *read)
        check(
            "the count of failed passes in a row is the same after the stopped pass",
            passes_in_a_row(after) == FAILED_PASSES,
            f"before: {before}\nafter: {after}",
        )

        commit = mine.pushes()
        cancelled_run = world.host_run(
            p.HOST_CHECK,
            mine.branch,
            commit,
            status="completed",
            conclusion="cancelled",
            notes=(p.STOPPED_NOTE,),
        )
        failed_run = world.host_run(
            p.GATE, mine.branch, commit, status="completed", conclusion="failure"
        )
        for words, run, expected in (
            ("a stopped host run is no failure to fix", cancelled_run, False),
            ("a failed host run is a failure to fix", failed_run, True),
        ):
            reading = mine.runs_port("conclusion", str(run))
            status = reading.ends_within(p.BOUND)
            result = as_block(document(reading.output()).get("result"))
            check(
                words,
                status == 0 and result.get("about_the_change") is expected,
                f"status {status}: {reading.output()}",
            )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
