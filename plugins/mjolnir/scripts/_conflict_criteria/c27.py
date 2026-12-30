#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

WORKFLOWS = (p.A_CHECK, p.B_CHECK, p.HOST_CHECK, p.GATE)
AGENT = "agent-c27"


def says_main_was_not_read(text: str) -> bool:
    return any(
        "could not be read" in line and re.search(r"\bmain\b", line) is not None
        for line in text.splitlines()
    )


def what_runs_goes_on(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="running")
    try:
        mine = world.session("ann")
        other = world.session("ben")
        mine.commits()
        other.commits()
        commit = mine.pushes()
        for workflow in WORKFLOWS:
            world.host_run(workflow, mine.branch, commit)
        mine.dispatches(AGENT, "general-purpose")

        full_pass = mine.starts_the_pass()
        check(
            "the full pass runs its check before the remote goes away",
            p.within(p.BOUND, lambda: bool(world.still_running("first"))),
            full_pass.output(),
        )
        started = set(world.still_running("first"))
        in_line = other.waits_in_line()
        check(
            "the second session is in line before the remote goes away",
            p.within(p.BOUND, lambda: "1 session(s) in line" in world.held_places()),
            world.held_places(),
        )
        settling = mine.runs_port("settle", commit, "1", "wait", "synchronize")

        world.goes_away()
        time.sleep(5)

        check("the full pass goes on", full_pass.going(), full_pass.output())
        check("the wait in line goes on", in_line.going(), in_line.output())
        check("the wait for the host's runs goes on", settling.going(), settling.output())

        p.within(
            p.BOUND,
            lambda: says_main_was_not_read(full_pass.output())
            and says_main_was_not_read(in_line.output()),
        )
        check(
            "the full pass says that main could not be read",
            says_main_was_not_read(full_pass.output()),
            full_pass.output(),
        )
        check(
            "the wait in line says that main could not be read",
            says_main_was_not_read(in_line.output()),
            in_line.output(),
        )

        told = mine.told_after_a_call()
        check(
            "the session is told after a call that main could not be read",
            says_main_was_not_read(told),
            told,
        )
        check(
            "the session is not told to stop its agent",
            re.search(rf"\bStop\b[^.\n]*{re.escape(AGENT)}", told) is None,
            told,
        )

        alive = set(world.still_running("first"))
        check(
            "the check of the full pass is still the one that was started",
            bool(started) and started <= alive,
            f"started {sorted(started)}, alive {sorted(alive)}",
        )
        check(
            "the host was asked to cancel nothing",
            world.cancelled() == [],
            str(world.cancelled()),
        )
    finally:
        world.ends()


def the_settled_answer_says_it(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="settled")
    try:
        mine = world.session("ann")
        mine.commits()
        commit = mine.pushes()
        for workflow in WORKFLOWS:
            world.host_run(
                workflow, mine.branch, commit, status="completed", conclusion="success"
            )
        world.goes_away()

        settling = mine.runs_port("settle", commit, "1", "wait", "synchronize")
        status = settling.ends_within(p.BOUND)
        check(
            "the wait for the host's runs is performed with the remote away",
            status == 0,
            f"exit status {status}: {settling.output()}",
        )
        check(
            "the answer of the wait for the host's runs says that main could not be read",
            says_main_was_not_read(settling.output()),
            settling.output(),
        )
        check(
            "the host was asked to cancel none of the settled runs",
            world.cancelled() == [],
            str(world.cancelled()),
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    what_runs_goes_on(check, scratch)
    the_settled_answer_says_it(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
