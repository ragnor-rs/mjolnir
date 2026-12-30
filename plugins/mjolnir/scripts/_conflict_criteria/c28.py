#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402
from _values import Block, Value, as_block, as_blocks  # noqa: E402

AGENT = "agent-c28-critic"


def document(text: str) -> Block:
    try:
        loaded: Value = json.loads(text)
    except ValueError:
        return {}
    return as_block(loaded)


def runs_named(rows: list[Block]) -> list[tuple[str, str]]:
    return [(str(row.get("run")), str(row.get("workflow"))) for row in rows]


def woke_the_session(watch: p.Running) -> bool:
    return not watch.going() and watch.ends_within() == 2


def is_ordered(message: str, agent: str) -> bool:
    return any(agent in message.partition(word)[2] for word in ("Stop", "Wait for"))


def a_waiting_session(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="waiting")
    try:
        mine = world.session("ann")
        mine.commits()
        pushed = mine.pushes()
        refused = world.host_run(p.HOST_CHECK, mine.branch, pushed, refuses=True)
        agreed = world.host_run(p.A_CHECK, mine.branch, pushed)
        wait = mine.runs_port("settle", pushed, "1", "wait", "synchronize")
        check(
            "the wait goes on while the checks run and nothing conflicts",
            wait.ends_within(1) is None,
            wait.output(),
        )
        world.lands()
        ended = wait.ends_within()
        printed = wait.output()
        check("the wait ends once the conflict has landed", ended is not None, printed)

        cancelled = as_block(as_block(document(printed).get("result")).get("cancelled"))
        check(
            "the answer names the run the host refused to cancel, with its workflow",
            runs_named(as_blocks(cancelled.get("refused"))) == [(str(refused), p.HOST_CHECK)],
            printed,
        )
        check(
            "the answer names the other run, and it alone, as cancelled",
            runs_named(as_blocks(cancelled.get("cancelled"))) == [(str(agreed), p.A_CHECK)],
            printed,
        )
        check(
            "the refusal does not keep the other run from being cancelled",
            agreed in world.cancelled(),
            str(world.cancelled()),
        )

        merged = mine.merges_main()
        check(
            "the conflict is resolved in a new commit of the branch",
            merged != pushed and mine.head() == merged,
            f"pushed {pushed}, merged {merged}, head {mine.head()}",
        )
        full_pass = mine.starts_the_pass()
        check(
            "a full pass on the new commit begins while the refused run still goes on",
            p.within(p.BOUND, lambda: bool(world.ran("first"))),
            full_pass.output(),
        )
    finally:
        world.ends()


def an_idle_session(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="idle")
    try:
        mine = world.session("ann")
        mine.commits()
        pushed = mine.pushes()
        world.host_run(p.HOST_CHECK, mine.branch, pushed, refuses=True)
        agreed = world.host_run(p.A_CHECK, mine.branch, pushed)
        mine.dispatches(AGENT, "mjolnir:critic")
        watches = mine.goes_idle()
        world.lands()
        woken = p.within(p.BOUND, lambda: any(woke_the_session(watch) for watch in watches))
        message = "\n".join(watch.output() for watch in watches if woke_the_session(watch))
        check(
            "the idle session is brought back",
            woken,
            "\n".join(watch.output() for watch in watches),
        )
        check(
            "the message names the workflow of the run the host refused to cancel",
            p.HOST_CHECK in message,
            message,
        )
        check(
            "the message still names the conflict, the branch and the file",
            "conflict" in message.lower() and mine.branch in message and p.SHARED in message,
            message,
        )
        check(
            "the message still says what to do with the running agent",
            is_ordered(message, AGENT),
            message,
        )
        check(
            "the other run of the idle session is cancelled all the same",
            agreed in world.cancelled(),
            str(world.cancelled()),
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    a_waiting_session(check, scratch)
    an_idle_session(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
