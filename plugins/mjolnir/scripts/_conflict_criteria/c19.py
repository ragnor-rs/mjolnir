#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

READERS = {
    "a1critic": "mjolnir:critic",
    "a2qacritic": "mjolnir:critic",
    "a3planner": "mjolnir:planner",
    "a4researcher": "mjolnir:researcher",
}
AGAIN = {
    "b1critic": "mjolnir:critic",
    "b2qacritic": "mjolnir:critic",
    "b3planner": "mjolnir:planner",
    "b4researcher": "mjolnir:researcher",
}
DOCUMENTS = ("plan", "research", "implementation", "tests")
MERGE_MAIN = "git merge origin/main"


def ids_to_stop(message: str) -> str:
    return message.partition("Stop")[2].partition("Wait for")[0]


def judges_the_message(check: p.Check, when: str, message: str, branch: str) -> None:
    for name, text in (("conflict", "conflict"), ("branch", branch), ("file", p.SHARED)):
        check(f"{when}: the message names the {name}", text in message, message)
    for agent, kind in READERS.items():
        check(
            f"{when}: the session is told to stop {agent} ({kind})",
            agent in ids_to_stop(message),
            message,
        )


def heard(watches: list[p.Running]) -> str:
    woke = [watch for watch in watches if not watch.going() and watch.ends_within(1) == 2]
    return "\n".join(watch.output() for watch in woke)


def a_working_session(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="working")
    try:
        mine = world.session("ann")
        mine.commits()
        mine.pushes()
        for agent, kind in READERS.items():
            mine.dispatches(agent, kind)

        world.lands_beside()
        told = mine.told_after_a_call()
        check(
            "a merge that conflicts with nothing stops no reader",
            not any(agent in ids_to_stop(told) for agent in READERS),
            told,
        )

        world.lands()
        judges_the_message(check, "working", mine.told_after_a_call(), mine.branch)

        for agent, kind in READERS.items():
            refusal = mine.refused_command(MERGE_MAIN)
            check(
                f"main is not merged in while {agent} ({kind}) still runs",
                refusal.startswith("deny:") and agent in refusal,
                refusal or "the merge went through",
            )
            mine.agent_ends(agent)
        refusal = mine.refused_command(MERGE_MAIN)
        check(
            "main can be merged in once every reader is stopped",
            not refusal.startswith("deny:"),
            refusal,
        )

        mine.merges_main()
        mine.told_after_a_call()
        for agent, kind in AGAIN.items():
            refusal = mine.refused(
                "Agent", {"subagent_type": kind, "description": "x", "prompt": "y"}
            )
            check(
                f"{agent} ({kind}) can be dispatched again on the fixed commit",
                "conflict" not in refusal,
                refusal,
            )
            mine.dispatches(agent, kind)
        told = mine.told_after_a_call()
        check(
            "a reader dispatched on the fixed commit is not stopped",
            not any(agent in ids_to_stop(told) for agent in AGAIN),
            told,
        )
    finally:
        world.ends()


def an_idle_session(check: p.Check, scratch: str, question_open: bool) -> bool:
    when = "waiting for an answer" if question_open else "idle"
    world = p.World(scratch, name="waiting" if question_open else "idle")
    try:
        mine = world.session("ann")
        mine.commits()
        if question_open:
            mine.pushes()
        for agent, kind in READERS.items():
            mine.dispatches(agent, kind)
        watches = (
            mine.goes_idle("PreToolUse", "AskUserQuestion") if question_open else mine.goes_idle()
        )
        world.lands()
        p.within(
            p.BOUND,
            lambda: (
                "conflict" in heard(watches) or not any(watch.going() for watch in watches)
            ),
        )
        message = heard(watches)
        woken = "conflict" in message
        check(
            f"{when}: the session is woken about the conflict within a minute",
            woken,
            message or "no watch woke the session",
        )
        if woken:
            judges_the_message(check, when, message, mine.branch)
        return woken
    finally:
        world.ends()


def a_half_written_design(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="design")
    try:
        mine = world.session("ann")
        mine.commits()
        mine.dispatches("a3planner", READERS["a3planner"])
        mine.keeps_design("plan")
        world.lands()
        told = mine.told_after_a_call()
        check(
            "the planner is stopped with its plan half written",
            "a3planner" in ids_to_stop(told),
            told,
        )
        mine.agent_ends("a3planner")
        mine.merges_main()

        for count in range(1, len(DOCUMENTS)):
            kept = DOCUMENTS[:count]
            mine.keeps_design(*kept)
            status, output = mine.design_reads()
            check(
                f"a design that holds only {', '.join(kept)} does not read as finished",
                status != 0,
                output,
            )
        mine.keeps_design(*DOCUMENTS)
        status, output = mine.design_reads()
        check("a design with all four documents reads as finished", status == 0, output)
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    a_working_session(check, scratch)
    a_half_written_design(check, scratch)
    if an_idle_session(check, scratch, question_open=False):
        an_idle_session(check, scratch, question_open=True)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
