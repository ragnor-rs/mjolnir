#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402
from _values import Block, Value, as_block  # noqa: E402


def document(output: str) -> Block:
    try:
        loaded: Value = json.loads(output[output.find("{") : output.rfind("}") + 1])
    except ValueError:
        return {}
    return as_block(loaded)


def was_refused_with_a_reason(running: p.Running) -> tuple[bool, str]:
    status = running.ends_within(p.BOUND)
    output = running.output()
    answer = document(output)
    reason = answer.get("detail")
    refused = (
        status is not None
        and status != 0
        and answer.get("performed") is False
        and isinstance(reason, str)
        and bool(reason.strip())
    )
    return refused, f"exit {status}: {output}"


def was_performed(running: p.Running) -> tuple[bool, str]:
    status = running.ends_within(p.BOUND)
    output = running.output()
    performed = status == 0 and document(output).get("performed") is True
    return performed, f"exit {status}: {output}"


def only_a_conflicting_branch(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="own")
    try:
        mine = world.session("ann")
        mine.commits()
        commit = mine.pushes()
        run = world.host_run(p.HOST_CHECK, mine.branch, commit)

        refused, said = was_refused_with_a_reason(mine.runs_port("cancel", commit))
        check("cancel is refused for a branch level with main", refused, said)
        check(
            "no run of a branch level with main is cancelled",
            world.cancelled() == [],
            str(world.cancelled()),
        )

        world.lands_beside()
        refused, said = was_refused_with_a_reason(mine.runs_port("cancel", commit))
        check("cancel is refused for a branch behind main without a conflict", refused, said)
        check(
            "no run of a branch behind main without a conflict is cancelled",
            world.cancelled() == [],
            str(world.cancelled()),
        )

        world.lands()
        told = mine.refused_command(mine.port_command("cancel", commit))
        check("an allowed cancel goes through with no question to the person", told == "", told)
        performed, said = was_performed(mine.runs_port("cancel", commit))
        check("cancel is performed for the session's own conflicting branch", performed, said)
        check(
            "the run of the conflicting branch is the one cancelled",
            world.cancelled() == [run],
            f"planted {run}, cancelled {world.cancelled()}",
        )

        mine.merges_main()
        resolved = mine.pushes()
        world.host_run(p.HOST_CHECK, mine.branch, resolved)
        refused, said = was_refused_with_a_reason(mine.runs_port("cancel", resolved))
        check("cancel is refused once the conflict is resolved", refused, said)
        check(
            "no run of the resolved branch is cancelled",
            world.cancelled() == [run],
            f"allowed before {run}, cancelled {world.cancelled()}",
        )
    finally:
        world.ends()


def only_the_session_that_holds_it(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="held")
    try:
        mine = world.session("ann")
        other = world.session("bob")
        mine.commits()
        mine.pushes()
        other.commits()
        commit = other.pushes()
        run = world.host_run(p.HOST_CHECK, other.branch, commit)
        world.lands()

        refused, said = was_refused_with_a_reason(mine.runs_port("cancel", commit))
        check("cancel is refused for a branch another session holds", refused, said)
        check(
            "no run of the other session's branch is cancelled",
            world.cancelled() == [],
            str(world.cancelled()),
        )

        told = other.refused_command(other.port_command("cancel", commit))
        check("the session that holds the branch cancels with no question", told == "", told)
        performed, said = was_performed(other.runs_port("cancel", commit))
        check("the same cancel is performed for the session that holds it", performed, said)
        check(
            "the holder's request cancels the run",
            world.cancelled() == [run],
            f"planted {run}, cancelled {world.cancelled()}",
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    only_a_conflicting_branch(check, scratch)
    only_the_session_that_holds_it(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
