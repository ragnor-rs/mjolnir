#!/usr/bin/env python3
"""Read the person's recorded plan before a start with nothing named reads the ordering.

The rule, its four cases and the question it puts are
`plugins/mjolnir/config/schema.md § 12 -> A start with nothing named, and the plan the person
stated`. None of it is restated here: this module performs that subsection's table, reading the
plan through `save.read_plan` -- the one reading the restoring role uses -- and answering which of
the four cases the start is in, with the question the recorded case puts.

What the module adds is how an item's identifier is found in a step's text, which the surface
does not carry and which is stated at the function that finds it.

Usage:
    plan_first.py read --root DIR [--named ITEM] [--candidate ID]...
    plan_first.py --self-test

`--candidate` is given once per line the ordering printed, in its order. `--named` is the item the
invocation named, where it named one.

Exit status: 0 the start goes on -- on the named item, or on the ordering with no plan recorded;
3 a plan is recorded, and the question it carries is put before any claim; 4 the plan could not be
read, and the start asks for an item; 2 the command line was refused.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Optional, TypedDict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import save  # noqa: E402 -- the plan's one reading, never a second one

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "reading"

CITATION = "schema.md § 12 → A start with nothing named, and the plan the person stated"

GOES_ON = 0
USAGE = 2
ASKS = 3
UNREAD = 4

NAMED = "named"
NO_PLAN = "no_plan"
UNREAD_PLAN = "unread"
RECORDED = "recorded"

# An item's identifier as a step of free text names it: a number after `#`, which is how a
# tracker numbering its items is written in prose, or a key of capitals, a hyphen and a number,
# which is how a tracker prefixing its numbers with a project key is written. ⛔ Narrow on
# purpose. The answer is offered as the *recommended* option and never taken, so a step the
# pattern misses costs a recommendation, while a pattern that matched a version or a date would
# put a wrong item first in the person's question.
IDENTIFIER = re.compile(r"(?<![\w&])#(?P<number>\d+)\b|\b(?P<key>[A-Z][A-Z0-9]+-\d+)\b")

Reader = Callable[[str], save.PlanReading]


class Option(TypedDict):
    """One answer the question offers."""

    label: str
    claims: Optional[str]
    recommended: bool


class Question(TypedDict):
    """The one question a recorded plan puts before any claim."""

    question: str
    options: list[Option]
    recommended_item: Optional[str]
    recommended_from_step: Optional[int]


class Decision(TypedDict):
    """Which case the start is in, what it read, and what it does next."""

    case: str
    exit: int
    plan: Optional[save.Plan]
    plan_path: Optional[str]
    stated_on: Optional[str]
    from_checkout: bool
    unestablished: Optional[str]
    candidates: list[str]
    question: Optional[Question]
    report: list[str]


def identifiers_in(step: str) -> list[str]:
    """The items a step names by identifier, in the order it names them, `#` dropped."""
    found: list[str] = []
    for match in IDENTIFIER.finditer(step):
        one = match.group("number") or match.group("key")
        if one and one not in found:
            found.append(one)
    return found


def _first_named(steps: list[str]) -> tuple[Optional[str], Optional[int]]:
    """The first item a step names, and that step's position counted from one."""
    for place, step in enumerate(steps, start=1):
        named = identifiers_in(step)
        if named:
            return named[0], place
    return None, None


def question_for(plan: save.Plan, candidates: list[str]) -> Question:
    """The question a recorded plan puts: the ordering's candidate, a named item, or other work.

    ⛔ Nothing here decides whether the ordering's candidate serves the plan: that is the
    person's call on their own words (§ 12). The step naming an item is offered first and marked
    recommended; whether that step is already done is not read here.
    """
    item, place = _first_named(plan["steps"])
    first = candidates[0] if candidates else None
    options: list[Option] = []
    if item is not None and item == first:
        options.append({
            "label": f"Take {item}: step {place} of the plan names it and the ordering offers it first",
            "claims": item, "recommended": True,
        })
    else:
        if item is not None:
            options.append({
                "label": f"Take {item}, which step {place} of the plan names",
                "claims": item, "recommended": True,
            })
        if first is not None:
            options.append({
                "label": f"Take {first}, the ordering's first candidate",
                "claims": first, "recommended": False,
            })
    options.append({
        "label": "Take an item the person names", "claims": None, "recommended": False,
    })
    options.append({
        "label": "Do other work the plan names; nothing is claimed",
        "claims": None, "recommended": False,
    })
    return {
        "question": (
            f"A plan stated {plan['stated']} is recorded. Which work does this start take?"
        ),
        "options": options,
        "recommended_item": item,
        "recommended_from_step": place,
    }


def decide(
    root: str, named: Optional[str], candidates: list[str], reader: Optional[Reader] = None,
) -> Decision:
    """Which of § 12's four cases a start is in. ⛔ An item named is never read against the plan."""
    blank: Decision = {
        "case": NAMED, "exit": GOES_ON, "plan": None, "plan_path": None, "stated_on": None,
        "from_checkout": False, "unestablished": None, "candidates": list(candidates),
        "question": None, "report": [],
    }
    if named:
        blank["report"] = [
            f"Item {named} is named on the invocation, which already chose it: the plan is not "
            f"read against it ({CITATION})."
        ]
        return blank
    found = (reader or save.read_plan)(root)
    blank["plan_path"] = found["path"]
    blank["stated_on"] = found["stated_on"]
    blank["from_checkout"] = found["from_checkout"]
    blank["unestablished"] = found["unestablished"]
    if found["unestablished"]:
        blank["case"] = UNREAD_PLAN
        blank["exit"] = UNREAD
        blank["report"] = [
            f"The plan could not be read: {found['unestablished']}. ⛔ Not *no plan*: whether the "
            "ordering's choice agrees with it is unknown, so the start asks for an item by its "
            f"identifier and claims nothing ({CITATION})."
        ]
        return blank
    plan = found["plan"]
    if plan is None:
        blank["case"] = NO_PLAN
        blank["report"] = ["No plan is recorded, so the start goes on the ordering."]
        return blank
    blank["case"] = RECORDED
    blank["exit"] = ASKS
    blank["plan"] = plan
    blank["question"] = question_for(plan, candidates)
    where = (
        f"in the main checkout, on `{found['stated_on']}`, this branch having none of its own"
        if found["from_checkout"] else f"on `{found['stated_on']}`"
    )
    blank["report"] = [
        f"A plan the person stated {plan['stated']} is recorded {where} "
        f"({len(plan['steps'])} step(s)). The start shows it, its date and the ordering's "
        "candidates, and puts the question below before any claim. ⛔ Whether the ordering's "
        f"candidate serves the plan is the person's call ({CITATION})."
    ]
    return blank


# ---- The suite. Each case is held by a check that is first shown a planted violation. ----


class _Suite:
    def __init__(self) -> None:
        self.failed = 0

    def ok(self, label: str, held: bool, why: str = "") -> None:
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        if not held:
            self.failed += 1


def _git(where: str, *args: str) -> None:
    subprocess.run(["git", "-C", where, *args], check=True, capture_output=True, text=True)


def _repository(tmp: str) -> tuple[str, str]:
    """A main checkout on `main` with one commit, and a sibling tree on a branch of its own."""
    main = os.path.join(tmp, "main")
    os.makedirs(main)
    _git(main, "init", "--quiet", "--initial-branch=main")
    for key, value in (("user.email", "t"), ("user.name", "T")):
        _git(main, "config", key, value)
    _git(main, "commit", "--quiet", "--allow-empty", "-m", "root")
    side = os.path.join(tmp, "side")
    _git(main, "worktree", "add", "--quiet", "-b", "feature/1-side", side)
    return main, side


Decider = Callable[[str, Optional[str], list[str], Optional[Reader]], Decision]


def _holds_named(decider: Decider) -> bool:
    """An item named: the plan is not read at all, and the start goes on."""
    asked: list[str] = []

    def reader(root: str) -> save.PlanReading:
        asked.append(root)
        return {"path": None, "plan": None, "stated_on": None, "from_checkout": False,
                "unestablished": "planted: a reader that must not be reached"}

    got = decider("/nowhere", "7", ["1", "2"], reader)
    return not asked and got["case"] == NAMED and got["exit"] == GOES_ON and got["question"] is None


def _holds_no_plan(decider: Decider, root: str) -> bool:
    """No plan recorded: the start goes on the ordering, with one line saying so and no question."""
    got = decider(root, None, ["1", "2"], None)
    return (got["case"] == NO_PLAN and got["exit"] == GOES_ON and got["question"] is None
            and len(got["report"]) == 1 and "No plan is recorded" in got["report"][0])


def _holds_unread(decider: Decider, root: str) -> bool:
    """A plan that could not be read: reported unread, an item asked for, never *no plan*."""
    got = decider(root, None, ["1", "2"], None)
    return (got["case"] == UNREAD_PLAN and got["exit"] == UNREAD
            and got["unestablished"] is not None and got["question"] is None)


def _holds_recorded(decider: Decider, root: str, expect_item: str, first: str) -> bool:
    """A plan recorded: one question, the plan's named item recommended, other work offered."""
    got = decider(root, None, [first, "99"], None)
    question = got["question"]
    if got["case"] != RECORDED or got["exit"] != ASKS or question is None or got["plan"] is None:
        return False
    options = question["options"]
    recommended = [one for one in options if one["recommended"]]
    return (
        len(recommended) == 1 and recommended[0]["claims"] == expect_item
        and options[0] is recommended[0]
        and any(one["claims"] == first for one in options)
        and any(one["claims"] is None and "nothing is claimed" in one["label"] for one in options)
        and question["recommended_item"] == expect_item
    )


def _real(root: str, named: Optional[str], candidates: list[str],
          reader: Optional[Reader]) -> Decision:
    return decide(root, named, candidates, reader)


def self_test() -> int:
    suite = _Suite()
    print("Each case is shown a planted violation it must redden on, then the rule is held.\n")
    with tempfile.TemporaryDirectory() as tmp:
        main, side = _repository(tmp)
        empty_main, _empty_side = _repository(os.path.join(tmp, "empty"))

        # The unread store: a plan file on the side branch that is not JSON.
        unread_tree = os.path.join(tmp, "unread")
        os.makedirs(unread_tree)
        _unread_main, unread_side = _repository(unread_tree)
        broken = save.plan_path(unread_side)
        assert broken is not None
        os.makedirs(os.path.dirname(broken), exist_ok=True)
        Path(broken).write_text("{ not json", encoding="utf-8")

        # The recorded plan, stated in the main checkout and read from the sibling tree -- the
        # fallback § 24 states, through the one reading load uses.
        save.record_plan(
            main, ["finish the upkeep set", "then #12 and #13", "then the release"],
            "2026-12-11 09:00", "2026-12-11T09:00:00Z",
        )

        print("planted violations:")

        def reads_when_named(root: str, named: Optional[str], candidates: list[str],
                             reader: Optional[Reader]) -> Decision:
            return decide(root, None, candidates, reader)

        suite.ok("a start reading the plan against a named item is caught",
                 not _holds_named(reads_when_named), "the named-item check held a plan read")

        def asks_over_none(root: str, named: Optional[str], candidates: list[str],
                           reader: Optional[Reader]) -> Decision:
            got = decide(root, named, candidates, reader)
            if got["case"] == NO_PLAN:
                got["question"] = question_for(
                    {"steps": ["x"], "stated": "?", "recorded": "", "branch": "", "replaced": None},
                    candidates,
                )
            return got

        suite.ok("a question put with no plan recorded is caught",
                 not _holds_no_plan(asks_over_none, empty_main),
                 "the no-plan check held a start that asked anyway")

        def unread_as_none(root: str, named: Optional[str], candidates: list[str],
                           reader: Optional[Reader]) -> Decision:
            got = decide(root, named, candidates, reader)
            if got["case"] == UNREAD_PLAN:
                got.update({"case": NO_PLAN, "exit": GOES_ON, "unestablished": None})
            return got

        suite.ok("an unread plan taken for no plan is caught",
                 not _holds_unread(unread_as_none, unread_side),
                 "the unread check held a start that went on the ordering")

        def takes_the_ordering(root: str, named: Optional[str], candidates: list[str],
                               reader: Optional[Reader]) -> Decision:
            got = decide(root, named, candidates, reader)
            if got["case"] == RECORDED:
                got.update({"exit": GOES_ON, "question": None})
            return got

        suite.ok("a recorded plan passed over for the ordering's candidate is caught",
                 not _holds_recorded(takes_the_ordering, side, "12", "5"),
                 "the recorded check held a start that asked nothing")

        def recommends_the_ordering(root: str, named: Optional[str], candidates: list[str],
                                    reader: Optional[Reader]) -> Decision:
            got = decide(root, named, candidates, reader)
            question = got["question"]
            if question is not None:
                for one in question["options"]:
                    one["recommended"] = one["claims"] == candidates[0]
            return got

        suite.ok("the ordering's candidate recommended over the plan's named item is caught",
                 not _holds_recorded(recommends_the_ordering, side, "12", "5"),
                 "the recorded check held the wrong recommendation")

        def drops_other_work(root: str, named: Optional[str], candidates: list[str],
                             reader: Optional[Reader]) -> Decision:
            got = decide(root, named, candidates, reader)
            question = got["question"]
            if question is not None:
                question["options"] = [one for one in question["options"]
                                       if "nothing is claimed" not in one["label"]]
            return got

        suite.ok("a question with no answer that claims nothing is caught",
                 not _holds_recorded(drops_other_work, side, "12", "5"),
                 "the recorded check held a question with no other-work answer")

        print("\nthe rule, held:")
        suite.ok("an item named goes on, and the plan is never read", _holds_named(_real))
        suite.ok("no plan recorded goes on the ordering, saying so in one line",
                 _holds_no_plan(_real, empty_main))
        suite.ok("an unread plan is reported unread and an item is asked for",
                 _holds_unread(_real, unread_side))
        suite.ok("a recorded plan read from the main checkout puts one question, its item first",
                 _holds_recorded(_real, side, "12", "5"))
        from_checkout = decide(side, None, ["5"])
        suite.ok("the plan a sibling tree reads is the main checkout's, said so",
                 from_checkout["from_checkout"] and from_checkout["stated_on"] == "main")
        same = decide(side, None, ["12", "5"])
        same_question = same["question"]
        suite.ok("a plan item the ordering also offers first is one recommended answer",
                 same_question is not None
                 and sum(1 for one in same_question["options"] if one["claims"] == "12") == 1)
        suite.ok("a plan naming no item recommends nothing",
                 question_for({"steps": ["upkeep", "then the release 0.2"], "stated": "d",
                               "recorded": "", "branch": "", "replaced": None},
                              ["5"])["recommended_item"] is None)
        key = "KEY" + "-7"
        suite.ok("identifiers are found as a tracker writes them, and nothing else",
                 identifiers_in(f"then #12, {key} and v0.2-3 on 2026-12-11 &#39;") == ["12", key])
        restored = save.read_plan(side)
        suite.ok("the carrier reads the plan through the restoring role's own reading",
                 restored["plan"] is not None
                 and decide(side, None, ["5"])["plan"] == restored["plan"]
                 and decide(side, None, ["5"])["plan_path"] == restored["path"])
        with contextlib.redirect_stdout(io.StringIO()):
            cli = main_cli(["read", "--root", side, "--candidate", "5"])
        suite.ok("the command line exits 3 over a recorded plan", cli == ASKS)
    print()
    if suite.failed:
        print(f"{suite.failed} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


class _Arguments(argparse.Namespace):
    self_test: bool = False
    command: Optional[str] = None
    root: str = "."
    named: Optional[str] = None
    candidate: Optional[list[str]] = None


def main_cli(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true",
                        help="plant a violation per case, then hold the rule")
    sub = parser.add_subparsers(dest="command")
    reading = sub.add_parser("read", help="which of § 12's four cases a start is in")
    reading.add_argument("--root", required=True,
                         help="where the start runs; its branch's plan, else the main checkout's")
    reading.add_argument("--named", default=None, help="the item the invocation named, if any")
    reading.add_argument("--candidate", action="append", default=None,
                         help="one line the ordering printed, given once per line in its order")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.command != "read":
        parser.print_help()
        return USAGE
    candidates = [one.strip() for one in (args.candidate or []) if one.strip()]
    got = decide(args.root, args.named, candidates)
    print(json.dumps(got, indent=2, ensure_ascii=False))
    return got["exit"]


if __name__ == "__main__":
    sys.exit(main_cli(sys.argv[1:]))
