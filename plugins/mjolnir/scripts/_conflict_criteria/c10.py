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
from _values import Value, as_block  # noqa: E402

STOPPED_READING = "no answer, stopped by a cancel"
FAILED_READING = "failed"

STEPS_THEN_CANCELLED: list[tuple[str, str, str]] = [
    ("one", "completed", "success"),
    ("two", "completed", "cancelled"),
]

SAYS_STOPPED = re.compile(r"\b(?:stopped|cancell?ed)\b")

BLAME = (
    r"\b(?:fail(?:s|ed|ing|ures?)?|red|fix(?:es|ed|ing)?|findings?"
    r"|found\s+(?:something|(?:an?\s+)?(?:problem|error|defect)s?))\b"
)
BLAMES = re.compile(BLAME)
DENIED_BLAME = re.compile(
    r"\b(?:not|never|no|nothing|neither|nor|without|\w+n['’]t)\b"
    r"(?:\s+because(?:\s+\w+){1,3}?|(?:\s+(?!(?:and|but|because|since)\b)[\w-]+){0,3}?)"
    r"\s+" + BLAME + r"(?:\s+(?:or|nor)\s+(?:an?\s+|to\s+)?" + BLAME + r")*"
)


def reading_of(run: p.Running) -> tuple[str, str]:
    status = run.ends_within()
    output = run.output()
    detail = f"exit {status}: {output}"
    try:
        loaded: Value = json.loads(output)
    except ValueError:
        return "", detail
    reading = as_block(as_block(loaded).get("result")).get("reading")
    return (reading if isinstance(reading, str) else ""), detail


def blame_in(told: str, names: tuple[str, ...]) -> list[str]:
    text = told
    for name in names:
        text = text.replace(name, "NAME")
    text = re.sub(r"[`*\"“”]", "", text).lower()
    return [found.group(0) for found in BLAMES.finditer(DENIED_BLAME.sub(" ", text))]


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch)
    try:
        mine = world.session("ann")
        mine.commits()
        commit = mine.pushes()
        mine.merge_is_approved(commit)
        for workflow in (p.A_CHECK, p.B_CHECK, p.HOST_CHECK, p.GATE):
            world.host_run(workflow, mine.branch, commit, status="completed", conclusion="success")

        allowed = mine.refused_command(mine.merge_command())
        check("an approved merge resting on green runs goes through", allowed == "", allowed)

        stopped = world.host_run(
            p.GATE,
            mine.branch,
            commit,
            status="completed",
            conclusion="cancelled",
            steps=STEPS_THEN_CANCELLED,
            notes=(p.STOPPED_NOTE,),
        )
        reading, detail = reading_of(mine.runs_port("conclusion", str(stopped)))
        check(
            "a run stopped after it executed steps is read as stopped, not failed and not green",
            reading == STOPPED_READING,
            detail,
        )

        told = mine.refused_command(mine.merge_command())
        check("a merge resting on a stopped run is refused", told.startswith("deny:"), told)
        check(
            "the refusal says that the run was stopped or cancelled",
            SAYS_STOPPED.search(told.lower()) is not None,
            told,
        )
        blame = blame_in(told, (p.GATE, str(mine.tree), mine.branch))
        check(
            "the refusal does not present the stopped run as failed or as having found something",
            told != "" and not blame,
            f"{blame} in: {told}",
        )

        timed_out = world.host_run(
            p.HOST_CHECK,
            mine.branch,
            commit,
            status="completed",
            conclusion="cancelled",
            steps=STEPS_THEN_CANCELLED,
            notes=(p.TIME_LIMIT_NOTE,),
        )
        reading, detail = reading_of(mine.runs_port("conclusion", str(timed_out)))
        check(
            "a run its own time limit ended after the same steps is read as failed",
            reading == FAILED_READING,
            detail,
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
