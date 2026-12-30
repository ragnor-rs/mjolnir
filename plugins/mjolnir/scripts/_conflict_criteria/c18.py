#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_sessions as p  # noqa: E402

PLUGIN = HERE.parent
CRITIC = "mjolnir:critic"


def told_to_stop(text: str, agent_id: str) -> re.Match[str] | None:
    return re.search(
        rf"\bStop\b(?:(?!\bWait for\b).)*?(?<![\w-]){re.escape(agent_id)}(?![\w-])",
        text,
        re.DOTALL,
    )


def stops_before_the_merge(text: str, agent_id: str) -> bool:
    stop = told_to_stop(text, agent_id)
    conflict = re.search(r"\bconflict", text, re.IGNORECASE)
    if stop is None or conflict is None:
        return False
    merge = re.compile(r"\bmerge\b", re.IGNORECASE).search(text, conflict.end())
    return merge is not None and stop.end() <= merge.start()


def named_files(text: str) -> list[Path]:
    tokens = [str(match.group(0)) for match in re.finditer(r"[^\s`'\"()<>,;]+", text)]
    names = [token.split("#")[0].rstrip(".:") for token in tokens]
    return [PLUGIN / name for name in names if name and (PLUGIN / name).is_file()]


def states_stop_and_dispatch_again(path: Path) -> bool:
    text = " ".join(path.read_text(encoding="utf-8", errors="replace").split())
    stops = re.search(r"\bstop", text, re.IGNORECASE)
    again = re.search(
        r"\bdispatch\w*\b.{0,80}?\bagain\b.{0,80}?\bcommit\b", text, re.IGNORECASE
    )
    return stops is not None and again is not None


def kept_reports(world: p.World, agent_id: str) -> list[str]:
    kept = Path(world.checkout) / ".git" / "mjolnir" / "records" / "handbacks"
    return [
        str(path)
        for path in kept.rglob("*")
        if path.is_file()
        and (
            agent_id in path.name
            or agent_id in path.read_text(encoding="utf-8", errors="replace")
        )
    ]


def wake_up_text(watches: list[p.Running]) -> str:
    return "\n".join(
        watch.output() for watch in watches if not watch.going() and watch.ends_within(1) == 2
    )


def judge_message(
    check: p.Check, world: p.World, how: str, text: str, branch: str, agent_id: str
) -> None:
    check(
        f"{how}: the session is told of the conflict, with its branch and the file",
        "conflict" in text.lower() and branch in text and p.SHARED in text,
        text,
    )
    check(
        f"{how}: the running critic is named as one to stop",
        told_to_stop(text, agent_id) is not None,
        text,
    )
    check(
        f"{how}: the critic is to be stopped before the target branch is merged in",
        stops_before_the_merge(text, agent_id),
        text,
    )
    files = named_files(text)
    check(
        f"{how}: a file the message names says to stop, and to dispatch again on the new commit",
        any(states_stop_and_dispatch_again(path) for path in files),
        f"files named: {[str(path) for path in files]}; message: {text}",
    )
    reports = kept_reports(world, agent_id)
    check(f"{how}: no report of the stopped critic is kept", not reports, str(reports))


def at_work(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="work")
    try:
        mine = world.session("ann")
        mine.commits()
        mine.dispatches("a-critic", CRITIC)
        before = mine.told_after_a_call()
        check(
            "at work: the critic is left alone while nothing conflicts",
            told_to_stop(before, "a-critic") is None,
            before,
        )
        world.lands()
        told = mine.told_after_a_call()
        judge_message(check, world, "at work", told, mine.branch, "a-critic")

        mine.agent_ends("a-critic")
        mine.merges_main()
        answer = mine.refused(
            "Agent", {"subagent_type": CRITIC, "description": "x", "prompt": "y"}
        )
        check("the critic can be dispatched again on the fixed commit", answer == "", answer)
    finally:
        world.ends()


def idle_and_waiting(check: p.Check, scratch: str) -> None:
    world = p.World(scratch, name="idle")
    try:
        idle = world.session("ann")
        idle.commits()
        idle.dispatches("a-critic", CRITIC)
        waiting = world.session("bob")
        waiting.commits()
        waiting.dispatches("b-critic", CRITIC)

        idle_watches = idle.goes_idle()
        waiting_watches = waiting.goes_idle("PreToolUse", "AskUserQuestion")
        world.lands()

        def both_told() -> bool:
            return all(
                "conflict" in wake_up_text(watches).lower()
                for watches in (idle_watches, waiting_watches)
            )

        def none_left() -> bool:
            return not any(watch.going() for watch in idle_watches + waiting_watches)

        p.within(p.BOUND, lambda: both_told() or none_left())
        judge_message(
            check, world, "idle", wake_up_text(idle_watches), idle.branch, "a-critic"
        )
        judge_message(
            check,
            world,
            "waiting for the person",
            wake_up_text(waiting_watches),
            waiting.branch,
            "b-critic",
        )
    finally:
        world.ends()


def cases(check: p.Check, scratch: str) -> None:
    at_work(check, scratch)
    idle_and_waiting(check, scratch)


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
