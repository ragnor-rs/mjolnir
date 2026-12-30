#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_decisions as d  # noqa: E402
import _planted_sessions as p  # noqa: E402

WORKERS = 6
SHOWN = 2000

TOPICS: dict[str, tuple[str, ...]] = {
    "the landed branch": (r"\blanded\b",),
    "the merge in progress": (r"\bmerge\b", r"\bprogress\b"),
    "uncommitted work": (r"\buncommitted\b",),
    "the unread base": (r"\bunread\b", r"\bbase\b"),
    "the end of the work": (r"\bend(s|ed)?\b", r"\bwork\b"),
    "the critic": (r"\bcritic\b",),
    "the web reader": (r"\bweb\b", r"\breader\b"),
    "the agent that writes": (r"\bagent\b", r"\bwrit(es|ing)\b"),
    "the idle session": (r"\bidle\b",),
    "what is never cancelled": (r"\bnever\b", r"\bcancel(s|led)?\b"),
}


def names_topic(name: str, patterns: tuple[str, ...]) -> bool:
    words = re.sub(r"[-_]+", " ", name.lower())
    return all(re.search(pattern, words) for pattern in patterns)


def cases(check: p.Check, scratch: str) -> None:
    names = [decision.name for decision in d.DECISIONS]
    for topic, patterns in TOPICS.items():
        check(
            f"a decision is named for {topic}",
            any(names_topic(name, patterns) for name in names),
            ", ".join(names),
        )

    unlisted = sorted({decision.suite for decision in d.DECISIONS} - set(d.SUITES))
    check("every suite that holds a decision is listed", not unlisted, ", ".join(unlisted))

    suites = sorted({decision.suite for decision in d.DECISIONS} | set(d.SUITES))
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        standing = pool.map(lambda suite: d.as_it_stands(scratch, suite), suites)
        removed = pool.map(lambda decision: d.without(scratch, decision), d.DECISIONS)

        for suite, (status, output) in zip(suites, standing, strict=True):
            check(
                f"{suite} holds over the scripts as they stand",
                status == 0,
                f"status {status}: {output[-SHOWN:]}",
            )
        for decision, (status, output) in zip(d.DECISIONS, removed, strict=True):
            check(
                f"{decision.suite} ends and fails without the decision: {decision.name}",
                status is not None and status != 0,
                f"status {status}: {output[-SHOWN:]}",
            )


if __name__ == "__main__":
    sys.exit(p.judged(cases, sys.argv[1:]))
