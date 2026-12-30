#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402
from _values import Block, Value, as_block, as_list  # noqa: E402

STILL_WAITING_AFTER = 2


def printed_document(text: str) -> Block:
    try:
        loaded: Value = json.loads(text)
    except ValueError:
        return {}
    return as_block(loaded)


def wait_ends_on_the_conflict(check: p.Check, scratch: str, operation: str) -> bool:
    world = p.World(scratch, name=operation)
    try:
        mine = world.session("ann")
        mine.commits()
        commit = mine.pushes()
        running = world.host_run(p.A_CHECK, mine.branch, commit, status="in_progress")
        queued = world.host_run(p.B_CHECK, mine.branch, commit, status="queued")
        completed = world.host_run(
            p.HOST_CHECK, mine.branch, commit, status="completed", conclusion="success"
        )
        unfinished = {running, queued}

        if operation == "settle":
            waiting = mine.runs_port("settle", commit, "1", "wait", "synchronize")
        else:
            waiting = mine.runs_port("conclusion", str(running), "wait", "1")

        ended_early = p.within(STILL_WAITING_AFTER, lambda: not waiting.going())
        asked_early = world.cancelled()
        waits_first = not ended_early and not asked_early
        check(
            f"{operation}: before the merge the session waits and no check is cancelled",
            waits_first,
            f"ended: {ended_early}, cancelled: {asked_early}, output: {waiting.output()}",
        )
        if not waits_first:
            return False

        world.lands()
        deadline = time.monotonic() + p.BOUND
        status = waiting.ends_within(p.BOUND)
        output = waiting.output()
        document = printed_document(output)
        result = as_block(document.get("result"))

        ends = status == 0 and document.get("performed") is True
        check(
            f"{operation}: the wait ends within a minute of the conflicting merge, performed",
            ends,
            f"exit status: {status}, output: {output}",
        )
        names_conflict = result.get("merge_state") == "conflicting"
        check(
            f"{operation}: what ended the wait is the conflict",
            names_conflict,
            f"merge_state: {result.get('merge_state')}, output: {output}",
        )
        names_file = p.SHARED in as_list(result.get("files"))
        check(
            f"{operation}: the file in conflict is named",
            names_file,
            f"files: {result.get('files')}, output: {output}",
        )

        asked = p.within(
            max(1.0, deadline - time.monotonic()),
            lambda: unfinished <= set(world.cancelled()),
        )
        cancelled = world.cancelled()
        check(
            f"{operation}: within a minute the host is asked to cancel the running and queued checks",
            asked,
            f"running: {running}, queued: {queued}, cancelled: {cancelled}",
        )
        spares_completed = completed not in cancelled
        check(
            f"{operation}: the completed check is not cancelled",
            spares_completed,
            f"completed: {completed}, cancelled: {cancelled}",
        )
        return ends and names_conflict and names_file and asked and spares_completed
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    for operation in ("settle", "conclusion"):
        if not wait_ends_on_the_conflict(check, scratch, operation):
            return


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
