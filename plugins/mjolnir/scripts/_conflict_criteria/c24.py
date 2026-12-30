#!/usr/bin/env python3
from __future__ import annotations

import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

UNTIL_DONE = 'until test -e "$FLAGS/done"; do sleep 0.2; done'
QUIET_SECONDS = 5
LONG_WAIT = 50
SHORT_WAIT = 12
WOKEN = 2


def woke_the_session(watch: p.Running) -> bool:
    return not watch.going() and watch.ends_within() == WOKEN


def woken_texts(watches: list[p.Running]) -> list[str]:
    return [watch.output() for watch in watches if woke_the_session(watch)]


def says_to_stop(text: str, agent: str) -> bool:
    _, stop, after = text.partition("Stop")
    return bool(stop) and agent in after


def cases(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, check=UNTIL_DONE)
    try:
        ann = world.session("ann")
        bob = world.session("bob")
        cyd = world.session("cyd")
        sessions = [ann, bob, cyd]
        agents = {session.name: f"critic-of-{session.name}" for session in sessions}
        for session in sessions:
            session.commits()
            session.dispatches(agents[session.name], "mjolnir:critic")
        pushed = ann.pushes()
        world.host_run(p.HOST_CHECK, ann.branch, pushed)
        world.host_run(p.GATE, ann.branch, pushed, status="queued")

        ann_pass = ann.starts_the_pass()
        check(
            "the first session's pass runs and holds the place before the merge",
            p.within(
                p.BOUND,
                lambda: bool(world.ran("first")) and "1 against the cap" in world.held_places(),
            ),
            world.held_places(),
        )
        settling = ann.runs_port("settle", pushed, "1", "wait", "synchronize")

        bob_since = time.monotonic()
        bob_wait = bob.waits_in_line(seconds=LONG_WAIT)
        check(
            "the second session is in line before the merge",
            p.within(p.BOUND, lambda: "1 session(s) in line" in world.held_places()),
            world.held_places(),
        )
        watches = {session.name: session.goes_idle() for session in (ann, bob)}

        cyd_since = time.monotonic()
        cyd_wait = cyd.waits_in_line(seconds=SHORT_WAIT)
        watches[cyd.name] = cyd.goes_idle()

        checking = world.ran("first")
        world.lands_beside()
        time.sleep(QUIET_SECONDS)

        check("the local pass goes on after the merge", ann_pass.going(), ann_pass.output())
        check(
            "the check the pass had started is the one still running",
            bool(checking) and set(checking) <= set(world.still_running("first")),
            f"started {checking}, alive {world.still_running('first')}",
        )
        check("the wait in line goes on after the merge", bob_wait.going(), bob_wait.output())
        check("the other wait in line goes on too", cyd_wait.going(), cyd_wait.output())
        check("the wait for the host runs goes on", settling.going(), settling.output())
        check("no host run is cancelled", world.cancelled() == [], str(world.cancelled()))
        for session in sessions:
            beside = watches[session.name]
            check(
                f"the idle session {session.name} is still watched after the merge",
                any(watch.going() for watch in beside),
                str([watch.output() for watch in beside]),
            )

        cyd_status = cyd_wait.ends_within(p.BOUND)
        cyd_took = time.monotonic() - cyd_since
        check(
            "a wait in line whose place stays taken ends by itself after its own seconds",
            cyd_status is not None and cyd_took >= SHORT_WAIT - 1,
            f"status {cyd_status} after {cyd_took:.1f} s: {cyd_wait.output()}",
        )

        for session in sessions:
            told = session.told_after_a_call()
            check(
                f"{session.name} is told of no conflict after the merge",
                "conflict" not in told.lower(),
                told,
            )
            check(
                f"{session.name} is not told to stop its agent",
                not says_to_stop(told, agents[session.name]),
                told,
            )
        for session in sessions:
            woken = woken_texts(watches[session.name])
            check(f"{session.name} is not brought back for the merge", woken == [], str(woken))
        check(
            "the pass, the wait in line and the wait for the host runs outlast the readings",
            ann_pass.going() and bob_wait.going() and settling.going(),
            f"pass {ann_pass.going()}, line {bob_wait.going()}, host {settling.going()}",
        )

        world.flag("done")
        ann_status = ann_pass.ends_within(p.BOUND)
        check(
            "the pass that ran over the merge ends with every check passed",
            ann_status == 0,
            f"status {ann_status}: {ann_pass.output()}",
        )
        bob_status = bob_wait.ends_within(p.BOUND)
        bob_took = time.monotonic() - bob_since
        check(
            "the wait in line ends once the place is free, ahead of its own limit",
            bob_status is not None and bob_took < LONG_WAIT - 1,
            f"status {bob_status} after {bob_took:.1f} s: {bob_wait.output()}",
        )
        bob_pass = bob.starts_the_pass()
        bob_pass_status = bob_pass.ends_within(p.BOUND)
        check(
            "the session that was in line runs its own pass to the end",
            bob_pass_status == 0 and len(world.ran("first")) > len(checking),
            f"status {bob_pass_status}: {bob_pass.output()}",
        )
        check("the host runs are still waited for", settling.going(), settling.output())
        cancelled = world.cancelled()
        check("no host run was cancelled up to the end", cancelled == [], str(cancelled))

        world.lands()
        heard: list[str] = []

        def hears_of_the_conflict() -> bool:
            heard[:] = [cyd.told_after_a_call(), *woken_texts(watches[cyd.name])]
            return any(
                "conflict" in text.lower() and cyd.branch in text and p.SHARED in text
                for text in heard
            )

        check(
            "the same session does hear of the next merge, which conflicts",
            p.within(p.BOUND, hears_of_the_conflict),
            str(heard),
        )
    finally:
        world.ends()


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
