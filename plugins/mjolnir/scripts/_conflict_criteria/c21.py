#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

WRITER = "a-writer"
CRITIC = "a-critic"
WRITTEN_FILE = "app/a-test.txt"
WRITTEN_TEXT = "a test\n"
MERGE = "git fetch origin main && git merge origin/main"
STOP = "Stop"
WAIT = "Wait for"


def orders_about(message: str, agent_id: str) -> set[str]:
    found: set[str] = set()
    for mention in re.finditer(re.escape(agent_id), message):
        before = message[: mention.start()]
        orders = [str(one.group(0)) for one in re.finditer(rf"\b(?:{STOP}|{WAIT})\b", before)]
        if orders:
            found.add(orders[-1])
    return found


def ordered_in_one_sentence(message: str, order: str, agent_id: str) -> bool:
    for sentence in re.split(r"[.;]\s+|\n", message):
        if order in orders_about(sentence, agent_id):
            return True
    return False


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch)
    try:
        mine = world.session("ann")
        mine.commits()
        commit = mine.pushes()
        host_run = world.host_run(p.HOST_CHECK, mine.branch, commit)
        mine.dispatches(WRITER, "mjolnir:test-writer")
        mine.dispatches(CRITIC, "mjolnir:critic")
        full_pass = mine.starts_the_pass()
        check(
            "the full pass is running before the conflict",
            p.within(p.BOUND, lambda: bool(world.still_running("first"))),
            f"started: {world.ran('first')}",
        )

        world.lands()

        pass_ended = full_pass.ends_within() is not None
        check(
            "the running pass ends while the test writer still runs",
            pass_ended,
            "the pass still runs",
        )
        check(
            "the check the pass had started is stopped while the test writer still runs",
            p.within(5, lambda: not world.still_running("first")),
            f"still running: {world.still_running('first')}",
        )

        told: list[str] = []

        def conflict_is_told() -> bool:
            told.append(mine.told_after_a_call())
            return "conflict" in told[-1] and p.SHARED in told[-1]

        check(
            "the session is told of the conflict while the test writer still runs",
            p.within(p.BOUND if pass_ended else 5, conflict_is_told),
            f"told: {told[-1:]}",
        )
        message = told[-1] if told else ""
        check(
            "the test writer is to be waited for",
            WAIT in orders_about(message, WRITER),
            message,
        )
        check(
            "the test writer is not to be stopped",
            WRITER in message and not ordered_in_one_sentence(message, STOP, WRITER),
            message,
        )
        check(
            "the critic is to be stopped",
            STOP in orders_about(message, CRITIC),
            message,
        )
        check(
            "the critic is not to be waited for",
            CRITIC in message and not ordered_in_one_sentence(message, WAIT, CRITIC),
            message,
        )
        check(
            "the session is told how to cancel the host checks of its commit",
            "cancel" in message and commit in message,
            message,
        )

        cancel = mine.runs_port("cancel", commit)
        cancel_status = cancel.ends_within()
        check(
            "the host checks are cancelled while the test writer still runs",
            cancel_status == 0 and host_run in world.cancelled(),
            f"exit {cancel_status}, cancelled {world.cancelled()}: {cancel.output()}",
        )
        mine.agent_ends(CRITIC)

        while_writing = mine.refused_command(MERGE)
        check(
            "the merge is refused while the test writer runs",
            while_writing.startswith("deny:"),
            f"told: {while_writing!r}",
        )

        mine.edits(WRITTEN_FILE, WRITTEN_TEXT)
        mine.agent_ends(WRITER)
        before_the_commit = mine.refused_command(MERGE)
        check(
            "the merge is refused while a file the test writer left is not committed",
            before_the_commit.startswith("deny:"),
            f"told: {before_the_commit!r}",
        )

        mine.commits(WRITTEN_FILE, WRITTEN_TEXT)
        after_the_commit = mine.refused_command(MERGE)
        check(
            "the merge goes through once the files of the test writer are committed",
            after_the_commit == "",
            f"told: {after_the_commit!r}",
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
