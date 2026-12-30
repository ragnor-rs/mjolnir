#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402
from _values import Value, as_block  # noqa: E402

STOPPED_PARTWAY: list[tuple[str, str, str]] = [
    ("one", "completed", "success"),
    ("two", "completed", "cancelled"),
]


def reading_in(output: str) -> str:
    try:
        loaded: Value = json.loads(output)
    except ValueError:
        return ""
    reading = as_block(as_block(loaded).get("result")).get("reading")
    return reading if isinstance(reading, str) else ""


def reading_cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="reading")
    try:
        mine = world.session("ann")
        mine.commits()
        commit = mine.pushes()
        stopped = world.host_run(
            p.HOST_CHECK,
            mine.branch,
            commit,
            status="completed",
            conclusion="cancelled",
            steps=STOPPED_PARTWAY,
            notes=(p.STOPPED_NOTE,),
        )
        out_of_time = world.host_run(
            p.A_CHECK,
            mine.branch,
            commit,
            status="completed",
            conclusion="cancelled",
            steps=STOPPED_PARTWAY,
            notes=(p.TIME_LIMIT_NOTE,),
        )

        asked = mine.runs_port("conclusion", str(stopped))
        asked.ends_within(p.BOUND)
        output = asked.output()
        check(
            "a run stopped after it executed steps is read as stopped, not failed and not green",
            reading_in(output) == "no answer, stopped by a cancel",
            output,
        )

        asked = mine.runs_port("conclusion", str(out_of_time))
        asked.ends_within(p.BOUND)
        output = asked.output()
        check(
            "a run its own time limit ended after the same steps is read as failed",
            reading_in(output) == "failed",
            output,
        )
    finally:
        world.ends()


def merge_cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="merging")
    try:
        mine = world.session("ann")
        mine.commits()
        commit = mine.pushes()
        mine.merge_is_approved(commit)
        for workflow in (p.A_CHECK, p.B_CHECK, p.HOST_CHECK, p.GATE):
            world.host_run(
                workflow, mine.branch, commit, status="completed", conclusion="success"
            )
        told = mine.refused_command(mine.merge_command())
        check("an approved merge resting on green runs goes through", told == "", told)

        world.host_run(
            p.GATE,
            mine.branch,
            commit,
            status="completed",
            conclusion="cancelled",
            steps=STOPPED_PARTWAY,
            notes=(p.STOPPED_NOTE,),
        )
        told = mine.refused_command(mine.merge_command())
        check(
            "the same merge is refused once the newest run of the gate was stopped",
            told.startswith("deny:"),
            told or "the merge went through",
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    reading_cases(check, scratch)
    merge_cases(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
