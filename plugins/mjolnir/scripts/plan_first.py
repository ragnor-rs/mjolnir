#!/usr/bin/env python3
"""Read the person's recorded plan before a start with nothing named reads the ordering.

The rule, its four cases and the question it puts are
`plugins/mjolnir/config/schema.md § 12 -> A start with nothing named, and the plan the person
stated`. None of it is restated here: this module performs that subsection's table, reading the
plan through `save.read_plan` -- the one reading the restoring role uses -- and, only where a plan
is recorded, the ordering after it, through the one runner of that command (`milestone.ordering`).

What the module adds is how an item's identifier is found in a step's text and which one is
recommended, which the surface does not carry and which is stated at the functions that do it.

Usage:
    plan_first.py read --root DIR [--named ITEM]
    plan_first.py --self-test

`--root` is the skills root: the plan is the one recorded for its branch, else the main
checkout's, and the ordering is the one its configuration states. `--named` is the item the
invocation named, where it named one.

Exit status: 0 the start goes on -- on the named item, or on the ordering with no plan recorded;
3 a plan is recorded, and the question it carries is put before any claim; 4 the plan could not be
read, and the start asks for an item; 2 the command line was refused. Any other status is the
carrier failing, which the start reads as a stop and never as no plan.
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
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Optional, TypedDict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import named_work  # noqa: E402 -- the one rendering of an item named for the person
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
# which is how a tracker prefixing its numbers with a project key is written. ⚠️ The pattern
# alone also matches what is no item -- a change's number, a token such as an encoding's name --
# so what it finds is never recommended on its own where the ordering was read: `recommend`
# keeps only what the ordering offers.
IDENTIFIER = re.compile(r"(?<![\w&])#(?P<number>\d+)\b|\b(?P<key>[A-Z][A-Z0-9]+-\d+)\b")

Reader = Callable[[str], save.PlanReading]
# The ordering's lines, or None with why it could not be read.
OrderingReading = tuple[Optional[list[str]], str]
Orderer = Callable[[str], OrderingReading]
# An item's title as the tracker holds it, or None with why it went unread.
Titler = Callable[[str], "tuple[Optional[str], Optional[str]]"]
# What a start of one item would stop on, by the restoring role's own reading (`load.Gate`):
# (why the project's checks hold it, the open items it waits on, why that went unread).
Gate = Callable[[str], "tuple[list[str], list[str], Optional[str]]"]
# The gate the configuration at a root states, or None with why no gate could be read.
Gating = Callable[[str], "tuple[Optional[Gate], str]"]
UNGATED = "no readiness list was read for it"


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
    recommended_unchecked: bool
    recommended_stopped: list[str]
    named_not_offered: list[str]
    offered_item: Optional[str]
    offered_unchecked: Optional[str]
    passed_over: list[str]
    offered_cut: bool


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
    candidates_named: list[str]
    steps_named: list[str]
    ordering_unread: Optional[str]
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


def _bare(identifier: str) -> str:
    """An identifier compared as the ordering may print it: `#12` and `12` are one item."""
    return identifier.strip().lstrip("#")


def recommend(
    steps: list[str], candidates: Optional[list[str]],
) -> tuple[Optional[str], Optional[int], bool, list[str]]:
    """(the item recommended, its step from one, whether it went unchecked, named and not offered).

    ⛔ Where the ordering was read, only an identifier it offers is recommended: the ordering is
    what lists the takeable items (§ 12), so a step naming a change, an item not takeable now, or a
    token that only looks like a key recommends nothing. Where it could not be read there is
    nothing to check against, so the first identifier named is recommended and said to be
    unchecked.
    """
    named: list[tuple[str, int]] = []
    for place, step in enumerate(steps, start=1):
        named.extend((one, place) for one in identifiers_in(step))
    if candidates is None:
        if named:
            return named[0][0], named[0][1], True, []
        return None, None, False, []
    offered = {_bare(one): one for one in candidates}
    chosen: Optional[tuple[str, int]] = None
    missing: list[str] = []
    for one, place in named:
        if _bare(one) in offered:
            if chosen is None:
                chosen = (offered[_bare(one)], place)
        elif one not in missing:
            missing.append(one)
    if chosen is None:
        return None, None, False, missing
    return chosen[0], chosen[1], False, missing


Namer = Callable[[str], str]


def held_titles(titles: Titler) -> Titler:
    """`titles`, each identifier read once however often it is named."""
    held: dict[str, tuple[Optional[str], Optional[str]]] = {}

    def read(identifier: str) -> tuple[Optional[str], Optional[str]]:
        bare = _bare(identifier)
        if bare not in held:
            held[bare] = titles(bare)
        return held[bare]

    return read


def namer_from(titles: Titler) -> Namer:
    """Each identifier named for the person with its title (§ 8)."""
    def name(identifier: str) -> str:
        title, why = titles(identifier)
        return named_work.named(_bare(identifier), title, why)

    return name


def _unasked(identifier: str) -> str:
    """An identifier named where no tracker was asked: its title said to be unread."""
    return named_work.named(_bare(identifier), None, "no tracker was asked")


def read_titles(root: str) -> Titler:
    """Each item's title through the tracker port's `read_item`, by the restoring role's reading.

    ⛔ A port that cannot be loaded leaves every title unread, said so per item, and never a bare
    number (§ 8).
    """
    import load  # noqa: PLC0415 -- the one reading of an item's title
    import port  # noqa: PLC0415 -- asked only where a plan is recorded

    try:
        tracker = port.load(root)
    except Exception as error:  # noqa: BLE001 -- the port's absence is reported per title
        why = f"the tracker could not be reached ({type(error).__name__})"
        return lambda _identifier: (None, why)
    return load.titles_from(tracker, root)


def _steps_named(steps: list[str], titles: Titler, key: Optional[str]) -> list[str]:
    """The plan's steps with every piece of work they name followed by its title.

    ⛔ Found by the grammar the question guard reads (`named_work`), never by `IDENTIFIER`: that
    pattern also matches what is no item (an encoding's name), which `recommend` alone filters,
    and it misses work named in words (*PR 598*), so a step shown through it is either asked
    about a token or left bare.
    """
    def title_of(identifier: str) -> str:
        return named_work.title_part(*titles(identifier))

    return [named_work.titled_text(step, title_of, key) for step in steps]


def _stops(gate: Gate, item: str, naming: Namer) -> tuple[list[str], Optional[str]]:
    """(what the readiness list would stop `item` on, why that went unread), by the gate."""
    held, waiting, unread = gate(_bare(item))
    if waiting:
        held = [*held, "blocked by " + ", ".join(naming(one) for one in waiting)]
    return held, unread


def question_for(plan: save.Plan, candidates: Optional[list[str]],
                 name: Optional[Namer] = None, gate: Optional[Gate] = None,
                 ungated: str = UNGATED, yielding: Sequence[str] = ()) -> Question:
    """The question a recorded plan puts: the plan's item, the ordering's candidate, or other work.

    ⛔ Nothing here decides whether the ordering's candidate serves the plan: that is the
    person's call on their own words (§ 12). Whether a step is already done is not read here.
    ⛔ Every item an option names carries its title, or says it is unread (§ 8).
    ⛔ An item offered to claim is one the readiness list admits, by the restoring role's own
    walk (`load.next_offered`), or it is said not to have been gated and why: the ordering offers
    and does not gate, so its first line can be an item the start would stop on (§ 12). `gate` is
    None where no list was read, and `ungated` then says why. ⛔ A candidate held only by a label
    in `yielding` is offered once nothing else is, saying the start reads its grouping (§ 5).
    """
    import load  # noqa: PLC0415 -- the one walk of the ordering through the gate

    naming = name or _unasked
    item, place, unchecked, missing = recommend(plan["steps"], candidates)
    first: Optional[str] = None
    first_unchecked: Optional[str] = None
    passed_over: list[str] = []
    cut = False
    if candidates:
        walked = load.next_offered("", [], orderer=lambda _root: (list(candidates), "read"),
                                   gate=gate, namer=naming, yielding=yielding)
        first, passed_over = walked["item"], walked["passed_over"]
        first_unchecked = ungated if gate is None else walked["unchecked"]
        if walked["yielded"]:
            first_unchecked = (
                f"it carries {', '.join(f'`{one}`' for one in walked['yielded'])}, which "
                "yields only where nothing else in its grouping is takeable; nothing else in the "
                f"order was, and the start reads its grouping before it claims ({first_unchecked})")
        cut = walked["cut"]
        if cut:
            first_unchecked = None
            passed_over.append(f"the rest, past the first {load.CANDIDATES_READ} asked, "
                               "were not checked")
    stopped: list[str] = []
    item_unread: Optional[str] = ungated if gate is None else None
    if item is not None:
        if gate is None:
            unchecked = True
        else:
            stopped, item_unread = _stops(gate, item, naming)
            unchecked = unchecked or (item_unread is not None and not stopped)
    recommended = item is not None and not stopped
    options: list[Option] = []
    if recommended and item is not None and first is not None and _bare(item) == _bare(first):
        gated = f" (not gated: {first_unchecked})" if first_unchecked else ""
        options.append({
            "label": f"Take {naming(first)}: step {place} of the plan names it and it is the "
                     f"ordering's first candidate the readiness list admits{gated}",
            "claims": first, "recommended": True,
        })
    else:
        if item is not None:
            checked = " (the ordering could not be read to check it)" if candidates is None else ""
            if stopped:
                checked += "; the readiness list would stop it: " + "; ".join(stopped)
            elif item_unread:
                checked += f" (not gated: {item_unread})"
            options.append({
                "label": f"Take {naming(item)}, which step {place} of the plan names{checked}",
                "claims": item, "recommended": recommended,
            })
        if first is not None:
            gated = (f" (not gated: {first_unchecked})" if first_unchecked
                     else " that the readiness list admits")
            options.append({
                "label": f"Take {naming(first)}, the ordering's first candidate{gated}",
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
        "recommended_item": item if recommended else None,
        "recommended_from_step": place if recommended else None,
        "recommended_unchecked": recommended and unchecked,
        "recommended_stopped": stopped,
        "named_not_offered": missing,
        "offered_item": first,
        "offered_unchecked": first_unchecked,
        "passed_over": passed_over,
        "offered_cut": cut,
    }


def read_ordering(root: str) -> OrderingReading:
    """The ordering the configuration at `root` states, through its one runner (§ 12)."""
    import config  # noqa: PLC0415 -- only a recorded plan reads the ordering
    import milestone  # noqa: PLC0415 -- the one runner of `ordering.command`

    try:
        resolved = config.load(root)
    except (config.ConfigError, OSError, ValueError) as error:
        return None, f"the configuration could not be read ({type(error).__name__}: {error})"
    return milestone.ordering(resolved)


def read_yielding(root: str) -> list[str]:
    """The labels the configuration at `root` states yield once their grouping is exhausted (§ 5)."""
    import config  # noqa: PLC0415 -- only a recorded plan reads the gate
    import load  # noqa: PLC0415 -- the one reading of the readiness list

    try:
        return load.yielding_labels(config.load(root).get("readiness"))
    except (config.ConfigError, OSError, ValueError):
        return []


def read_gate(root: str) -> tuple[Optional[Gate], str]:
    """The readiness gate the configuration at `root` states, by the restoring role's reading.

    ⛔ One reading of what a start stops on (`load.gate_from` over the project's own list), never
    a second one here. A configuration or a tracker that cannot be loaded leaves no gate, and the
    question then says each item it offers was not gated, with why.
    """
    import config  # noqa: PLC0415 -- only a recorded plan reads the gate
    import load  # noqa: PLC0415 -- the one reading of what a start stops on
    import port  # noqa: PLC0415

    try:
        configuration = config.load(root)
        tracker = port.load(root)
    except (config.ConfigError, OSError, ValueError) as error:
        return None, f"the readiness list could not be read ({type(error).__name__}: {error})"
    readiness = configuration.get("readiness")
    return load.gate_from(tracker, root, load.label_checks(readiness), {},
                          startable=load.startable_roles(readiness),
                          repo=load.own_repo(configuration)), ""


def decide(
    root: str, named: Optional[str], reader: Optional[Reader] = None,
    orderer: Optional[Orderer] = None, titles: Optional[Titler] = None,
    gating: Optional[Gating] = None,
) -> Decision:
    """Which of § 12's four cases a start is in, the plan read before the ordering.

    ⛔ An item named is never read against the plan, and the ordering is read here only where a
    plan is recorded: with none, the start reads it as it always has. Titles are read only there
    too, for every candidate and every identifier the plan names (§ 8).
    """
    blank: Decision = {
        "case": NAMED, "exit": GOES_ON, "plan": None, "plan_path": None, "stated_on": None,
        "from_checkout": False, "unestablished": None, "candidates": [],
        "candidates_named": [], "steps_named": [],
        "ordering_unread": None, "question": None, "report": [],
    }
    if named:
        blank["report"] = [
            "The item named on the invocation already chose the work: the plan is not read "
            f"against it ({CITATION})."
        ]
        return blank
    found = (reader or save.read_plan)(root)
    blank["plan_path"] = found["path"]
    blank["stated_on"] = found["stated_on"]
    blank["from_checkout"] = found["from_checkout"]
    unread = found["unestablished"]
    if unread is None and found["path"] is None:
        # ⛔ Where git placed no repository at the skills root, whether a plan is recorded could
        # not be asked, which is not a plan known to be absent: the start runs in a repository,
        # and git failing to say so reads exactly like one with no plan.
        unread = (f"git placed no repository at {root!r}, so whether a plan is recorded there "
                  "could not be asked")
    blank["unestablished"] = unread
    if unread:
        blank["case"] = UNREAD_PLAN
        blank["exit"] = UNREAD
        blank["report"] = [
            f"The plan could not be read: {unread}. ⛔ Not *no plan*: whether the ordering's "
            "choice agrees with it is unknown, so the start asks for an item by its identifier "
            f"and claims nothing ({CITATION})."
        ]
        return blank
    plan = found["plan"]
    if plan is None:
        blank["case"] = NO_PLAN
        blank["report"] = ["No plan is recorded, so the start goes on the ordering."]
        return blank
    candidates, why = (orderer or read_ordering)(root)
    blank["case"] = RECORDED
    blank["exit"] = ASKS
    blank["plan"] = plan
    blank["candidates"] = list(candidates or [])
    blank["ordering_unread"] = None if candidates is not None else why
    read = held_titles(titles or read_titles(root))
    name = namer_from(read)
    blank["candidates_named"] = [name(one) for one in blank["candidates"]]
    blank["steps_named"] = _steps_named(plan["steps"], read, named_work.project_key(root))
    gate, ungated = (gating or read_gate)(root)
    question = question_for(plan, candidates, name, gate, ungated or UNGATED,
                            read_yielding(root) if gating is None else ())
    blank["question"] = question
    where = (
        f"in the main checkout, on `{found['stated_on']}`, this branch having none of its own"
        if found["from_checkout"] else f"on `{found['stated_on']}`"
    )
    said = [
        f"A plan the person stated {plan['stated']} is recorded {where} "
        f"({len(plan['steps'])} step(s)). The start shows it, its date and the ordering's "
        "candidates, and puts the question below before any claim. ⛔ Whether the ordering's "
        f"candidate serves the plan is the person's call ({CITATION})."
    ]
    if candidates is None:
        said.append(f"The ordering was not read: {why}. The question offers no candidate of it.")
    if question["passed_over"]:
        said.append("Passed over before the candidate offered, by the readiness list: "
                    + "; ".join(question["passed_over"]) + ".")
    if question["offered_cut"]:
        import load  # noqa: PLC0415 -- the walk's own bound, stated once
        said.append(f"None of the first {load.CANDIDATES_READ} candidates asked is one the "
                    "readiness list admits and the rest were not asked, so the question offers "
                    "none of them.")
    elif candidates and question["offered_item"] is None:
        said.append("No candidate of the ordering is one the readiness list admits, so the "
                    "question offers none of them.")
    if question["offered_unchecked"]:
        said.append(f"The candidate offered was not gated: {question['offered_unchecked']}.")
    if question["recommended_stopped"]:
        said.append("The plan's item is not recommended: the readiness list would stop it ("
                    + "; ".join(question["recommended_stopped"]) + ").")
    if question["named_not_offered"]:
        said.append(
            "The plan names " + ", ".join(name(one) for one in question["named_not_offered"])
            + ", which the "
            "ordering does not offer, so none of them is recommended: each is a change, an item "
            "not takeable now, or no item at all."
        )
    blank["report"] = said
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


Decider = Callable[[str, Optional[str], Optional[Reader], Optional[Orderer]], Decision]


def _ordering_of(lines: Optional[list[str]], asked: Optional[list[str]] = None) -> Orderer:
    """An ordering that answers `lines`, noting each time it was read."""
    def orderer(root: str) -> OrderingReading:
        if asked is not None:
            asked.append(root)
        return (list(lines), "read") if lines is not None else (None, "planted: unread")
    return orderer


def _plan(*steps: str) -> save.Plan:
    return {"steps": list(steps), "stated": "d", "recorded": "", "branch": "", "replaced": None}


def _holds_named(decider: Decider) -> bool:
    """An item named: neither the plan nor the ordering is read, and the start goes on."""
    asked: list[str] = []

    def reader(root: str) -> save.PlanReading:
        asked.append(root)
        return {"path": None, "plan": None, "stated_on": None, "from_checkout": False,
                "unestablished": "planted: a reader that must not be reached"}

    got = decider("/nowhere", "7", reader, _ordering_of(["1"], asked))
    return not asked and got["case"] == NAMED and got["exit"] == GOES_ON and got["question"] is None


def _holds_no_plan(decider: Decider, root: str) -> bool:
    """No plan recorded: the start goes on the ordering, with one line saying so and no question."""
    got = decider(root, None, None, _ordering_of(["1", "2"]))
    return (got["case"] == NO_PLAN and got["exit"] == GOES_ON and got["question"] is None
            and len(got["report"]) == 1 and "No plan is recorded" in got["report"][0])


def _holds_unread(decider: Decider, root: str) -> bool:
    """A plan that could not be read: reported unread, an item asked for, never *no plan*."""
    asked: list[str] = []
    got = decider(root, None, None, _ordering_of(["1"], asked))
    return (got["case"] == UNREAD_PLAN and got["exit"] == UNREAD and not asked
            and got["unestablished"] is not None and got["question"] is None)


def _holds_recorded(decider: Decider, root: str) -> bool:
    """A plan recorded: read before the ordering, one question, the plan's offered item first."""
    order: list[str] = []

    def reader(where: str) -> save.PlanReading:
        order.append("plan")
        return save.read_plan(where)

    def orderer(where: str) -> OrderingReading:
        order.append("ordering")
        return ["5", "12"], "read"

    got = decider(root, None, reader, orderer)
    question = got["question"]
    if got["case"] != RECORDED or got["exit"] != ASKS or question is None or got["plan"] is None:
        return False
    options = question["options"]
    recommended = [one for one in options if one["recommended"]]
    return (
        order == ["plan", "ordering"]
        and len(recommended) == 1 and recommended[0]["claims"] == "12"
        and options[0] is recommended[0]
        and any(one["claims"] == "5" for one in options)
        and any(one["claims"] is None and "nothing is claimed" in one["label"] for one in options)
    )


def _holds_offered_only(question: Callable[[save.Plan, Optional[list[str]]], Question]) -> bool:
    """Only an item the ordering offers is recommended, wherever the ordering was read."""
    change = question(_plan("land PR #598, then the release"), ["5"])
    token = question(_plan("convert the export to " + "UTF" + "-8, then #12"), ["12"])
    printed = question(_plan("then #12"), ["#12"])
    unread = question(_plan("then #12"), None)
    return (
        change["recommended_item"] is None and change["named_not_offered"] == ["598"]
        and token["recommended_item"] == "12"
        and sum(1 for one in printed["options"] if one["claims"] is not None) == 1
        and unread["recommended_item"] == "12" and unread["recommended_unchecked"]
        and not any(one["claims"] is not None and not one["recommended"]
                    for one in unread["options"])
    )


Questioner = Callable[[save.Plan, Optional[list[str]], Optional[Gate]], Question]


def _gate(item: str) -> tuple[list[str], list[str], Optional[str]]:
    """A readiness list holding 65 by a label, 66 behind 65, unable to read 79, admitting the rest."""
    return {"65": (["held back by `hands-on`"], [], None), "66": ([], ["65"], None),
            "79": ([], [], "planted: the tracker said no")}.get(item, ([], [], None))


def _holds_gated(question: Questioner) -> bool:
    """The candidate offered to claim is the first the gate admits, each one passed over named."""
    got = question(_plan("upkeep"), ["65", "66", "78"], _gate)
    claims = [one["claims"] for one in got["options"] if one["claims"] is not None]
    over = got["passed_over"]
    return (claims == ["78"] and got["offered_item"] == "78" and got["offered_unchecked"] is None
            and len(over) == 2 and "#65" in over[0] and "hands-on" in over[0]
            and "#66" in over[1] and "blocked by #65" in over[1])


def _holds_said_ungated(question: Questioner) -> bool:
    """A candidate offered with no gate, or one whose standing went unread, is said not gated."""
    none = question(_plan("upkeep"), ["65"], None)
    unread = question(_plan("upkeep"), ["79"], _gate)
    later = question(_plan("then #79"), ["78", "79"], _gate)
    return all(
        got["offered_unchecked"] and any(
            one["claims"] == offered and "not gated" in one["label"] for one in got["options"])
        for got, offered in ((none, "65"), (unread, "79"))) and any(
            one["claims"] == "79" and "not gated: planted" in one["label"]
            for one in later["options"])


def _holds_plan_item_gated(question: Questioner) -> bool:
    """The plan's item is gated too: unread, it is recommended unchecked; stopped, not recommended."""
    unread = question(_plan("then #79"), ["79", "78"], _gate)
    blocked = question(_plan("then #66"), ["66", "78"], _gate)
    return (unread["recommended_item"] == "79" and unread["recommended_unchecked"]
            and blocked["recommended_item"] is None and blocked["recommended_stopped"] != []
            and not any(one["recommended"] for one in blocked["options"])
            and any(one["claims"] == "66" and "would stop it" in one["label"]
                    for one in blocked["options"]))


def _holds_cut_said(report: Callable[[list[str]], list[str]]) -> bool:
    """A walk cut at its bound with every candidate asked stopped says the rest went unasked."""
    import load  # noqa: PLC0415 -- the walk's own bound

    said = "\n".join(report([str(100 + one) for one in range(load.CANDIDATES_READ + 2)]))
    empty = "\n".join(report([]))
    return ("the rest were not asked" in said and "No candidate of the ordering" not in said
            and "readiness list admits" not in empty)


def _gated_question(plan: save.Plan, candidates: Optional[list[str]],
                    gate: Optional[Gate]) -> Question:
    return question_for(plan, candidates, None, gate)


_TITLES = {"5": "Pace the waits", "12": "Read the plan first", "13": "Name work by title"}


def _titles(identifier: str) -> tuple[Optional[str], Optional[str]]:
    """A tracker holding three titles, and saying no for any other item."""
    held = _TITLES.get(identifier)
    return (held, None) if held else (None, "planted: the tracker said no")


def _put_to_the_person(got: Decision) -> str:
    """Every line the start shows or asks from this decision, as the person reads them."""
    question = got["question"]
    said = list(got["report"]) + got["candidates_named"] + got["steps_named"]
    if question is not None:
        said.append(question["question"])
        said.extend(one["label"] for one in question["options"])
    return "\n".join(said)


def _holds_titled(decider: Decider, root: str) -> bool:
    """A recorded plan: every candidate, option, step and report line names its work by title.

    ⚠️ Each candidate and each step is held alone as well as the whole: the check reads a reference
    as named where any occurrence carries a title, and a step's items are titled in an option or
    the report too, so the whole alone would pass a step shown bare.
    """
    got = decider(root, None, None, _ordering_of(["5", "12", "77"]))
    shown = _put_to_the_person(got)
    lines = got["candidates_named"] + got["steps_named"]
    return (got["question"] is not None and named_work.bare(shown) == []
            and all(named_work.bare(line) == [] for line in lines)
            and '#12 "Read the plan first"' in shown and '#13 "Name work by title"' in shown
            and f"#77 ({named_work.UNREAD}: planted: the tracker said no)" in shown)


def _real(root: str, named: Optional[str], reader: Optional[Reader],
          orderer: Optional[Orderer]) -> Decision:
    return decide(root, named, reader, orderer, _titles)


def self_test() -> int:
    suite = _Suite()
    print("Each case is shown a planted violation it must redden on, then the rule is held.\n")
    with tempfile.TemporaryDirectory() as tmp:
        main, side = _repository(tmp)
        empty_main, _empty_side = _repository(os.path.join(tmp, "empty"))
        nowhere = os.path.join(tmp, "nowhere")
        os.makedirs(nowhere)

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

        def reads_when_named(root: str, named: Optional[str], reader: Optional[Reader],
                             orderer: Optional[Orderer]) -> Decision:
            return decide(root, None, reader, orderer)

        suite.ok("a start reading the plan against a named item is caught",
                 not _holds_named(reads_when_named), "the named-item check held a plan read")

        def asks_over_none(root: str, named: Optional[str], reader: Optional[Reader],
                           orderer: Optional[Orderer]) -> Decision:
            got = decide(root, named, reader, orderer)
            if got["case"] == NO_PLAN:
                got["question"] = question_for(_plan("x"), ["1"])
            return got

        suite.ok("a question put with no plan recorded is caught",
                 not _holds_no_plan(asks_over_none, empty_main),
                 "the no-plan check held a start that asked anyway")

        def unread_as_none(root: str, named: Optional[str], reader: Optional[Reader],
                           orderer: Optional[Orderer]) -> Decision:
            got = decide(root, named, reader, orderer)
            if got["case"] == UNREAD_PLAN:
                got.update({"case": NO_PLAN, "exit": GOES_ON, "unestablished": None})
            return got

        suite.ok("an unread plan taken for no plan is caught",
                 not _holds_unread(unread_as_none, unread_side),
                 "the unread check held a start that went on the ordering")
        suite.ok("a skills root git places no repository at, taken for no plan, is caught",
                 not _holds_unread(unread_as_none, nowhere),
                 "the unread check held a start that read no repository as no plan")

        def takes_the_ordering(root: str, named: Optional[str], reader: Optional[Reader],
                               orderer: Optional[Orderer]) -> Decision:
            got = decide(root, named, reader, orderer)
            if got["case"] == RECORDED:
                got.update({"exit": GOES_ON, "question": None})
            return got

        suite.ok("a recorded plan passed over for the ordering's candidate is caught",
                 not _holds_recorded(takes_the_ordering, side),
                 "the recorded check held a start that asked nothing")

        def ordering_first(root: str, named: Optional[str], reader: Optional[Reader],
                           orderer: Optional[Orderer]) -> Decision:
            if orderer is not None:
                orderer(root)
            return decide(root, named, reader, _ordering_of(["5", "12"]))

        suite.ok("the ordering read before the plan is caught",
                 not _holds_recorded(ordering_first, side),
                 "the recorded check held a start that read the ordering first")

        def recommends_the_ordering(root: str, named: Optional[str], reader: Optional[Reader],
                                    orderer: Optional[Orderer]) -> Decision:
            got = decide(root, named, reader, orderer)
            question = got["question"]
            if question is not None:
                for one in question["options"]:
                    one["recommended"] = one["claims"] == got["candidates"][0]
            return got

        suite.ok("the ordering's candidate recommended over the plan's offered item is caught",
                 not _holds_recorded(recommends_the_ordering, side),
                 "the recorded check held the wrong recommendation")

        def drops_other_work(root: str, named: Optional[str], reader: Optional[Reader],
                             orderer: Optional[Orderer]) -> Decision:
            got = decide(root, named, reader, orderer)
            question = got["question"]
            if question is not None:
                question["options"] = [one for one in question["options"]
                                       if "nothing is claimed" not in one["label"]]
            return got

        suite.ok("a question with no answer that claims nothing is caught",
                 not _holds_recorded(drops_other_work, side),
                 "the recorded check held a question with no other-work answer")

        def first_named(plan: save.Plan, candidates: Optional[list[str]]) -> Question:
            got = question_for(plan, None)
            if candidates:
                got["options"].insert(1, {"label": "x", "claims": candidates[0],
                                          "recommended": False})
            return got

        suite.ok("a plan identifier recommended though the ordering does not offer it is caught",
                 not _holds_offered_only(first_named),
                 "the offered-only check held a recommendation the ordering never offered")

        def by_number(root: str, named: Optional[str], reader: Optional[Reader],
                      orderer: Optional[Orderer]) -> Decision:
            got = decide(root, named, reader, orderer, _titles)
            got["candidates_named"] = list(got["candidates"])
            question = got["question"]
            if question is not None:
                for one in question["options"]:
                    if one["claims"]:
                        one["label"] = f"Take #{one['claims']}"
            return got

        suite.ok("a candidate or an option naming its item by number alone is caught",
                 not _holds_titled(by_number, side),
                 "the titled check held a question naming work by number")

        def steps_as_recorded(root: str, named: Optional[str], reader: Optional[Reader],
                              orderer: Optional[Orderer]) -> Decision:
            got = decide(root, named, reader, orderer, _titles)
            plan = got["plan"]
            got["steps_named"] = list(plan["steps"]) if plan else []
            return got

        suite.ok("a plan step shown with its identifiers bare is caught",
                 not _holds_titled(steps_as_recorded, side),
                 "the titled check held a plan shown by number")

        def raw_first(plan: save.Plan, candidates: Optional[list[str]],
                      gate: Optional[Gate]) -> Question:
            return question_for(plan, candidates, None, None)

        suite.ok("the ordering's raw first line offered to claim past the gate is caught",
                 not _holds_gated(raw_first), "the gated check held an ungated offer")

        def silent(plan: save.Plan, candidates: Optional[list[str]],
                   gate: Optional[Gate]) -> Question:
            got = question_for(plan, candidates, None, gate)
            got["offered_unchecked"] = None
            for one in got["options"]:
                one["label"] = one["label"].split(" (not gated")[0]
            return got

        suite.ok("a candidate offered unread or ungated without saying so is caught",
                 not _holds_said_ungated(silent), "the ungated check held a silent offer")

        def plan_item_waved(plan: save.Plan, candidates: Optional[list[str]],
                            gate: Optional[Gate]) -> Question:
            return question_for(plan, candidates, None,
                                lambda item: ([], [], None) if gate is None else
                                ([], [], None) if item in ("66", "79") else gate(item))

        suite.ok("a plan item recommended without the gate's reading is caught",
                 not _holds_plan_item_gated(plan_item_waved),
                 "the plan-item check held an item the gate was never asked about")

        def cut_as_none(candidates: list[str]) -> list[str]:
            said = decide(side, None, None, _ordering_of(candidates), _titles,
                          lambda _root: (lambda _item: (["held"], [], None), ""))["report"]
            return [one.replace("None of the first", "No candidate of the ordering")
                    .replace("the rest were not asked", "") for one in said]

        suite.ok("a walk cut at its bound reported as no candidate admitted is caught",
                 not _holds_cut_said(cut_as_none), "the cut check held a cut read as none")

        def empty_as_none(candidates: list[str]) -> list[str]:
            said = decide(side, None, None, _ordering_of(candidates), _titles,
                          lambda _root: (lambda _item: (["held"], [], None), ""))["report"]
            return [*said, "No candidate of the ordering is one the readiness list admits."] \
                if not candidates else said

        suite.ok("an empty ordering reported as no candidate admitted is caught",
                 not _holds_cut_said(empty_as_none), "the cut check held an empty ordering")

        print("\nthe rule, held:")
        held_by_hand = question_for(_plan("upkeep"), ["65", "66"], None, _gate)
        yielded_by_hand = question_for(_plan("upkeep"), ["65", "66"], None, _gate,
                                       yielding=["hands-on"])
        suite.ok("a candidate held only by a yielding label is offered once nothing else in the "
                 "order is, saying the start reads its grouping, and held otherwise",
                 held_by_hand["offered_item"] is None
                 and yielded_by_hand["offered_item"] == "65"
                 and "yields only where" in str(yielded_by_hand["offered_unchecked"]),
                 repr([held_by_hand["offered_item"], yielded_by_hand["offered_unchecked"]]))
        suite.ok("the candidate offered is the first the readiness list admits, each one passed "
                 "over named with what stopped it", _holds_gated(_gated_question))
        suite.ok("a candidate offered ungated, or unread by the gate, says it was not gated",
                 _holds_said_ungated(_gated_question))
        suite.ok("the plan's item is gated: unread it is recommended unchecked, stopped it is "
                 "not recommended", _holds_plan_item_gated(_gated_question))
        reported = decide(side, None, None, _ordering_of(["65", "66", "78"]), _titles,
                          lambda _root: (_gate, ""))
        said = "\n".join(reported["report"])
        suite.ok("the start's report names every candidate passed over, with its title",
                 "Passed over" in said and '#65 (' in said and "hands-on" in said
                 and named_work.bare(_put_to_the_person(reported)) == [], said)
        suite.ok("a walk cut at its bound says the candidates past it were not asked, and an "
                 "empty ordering is no gate verdict",
                 _holds_cut_said(lambda candidates: decide(
                     side, None, None, _ordering_of(candidates), _titles,
                     lambda _root: (lambda _item: (["held"], [], None), ""))["report"]))
        no_gate, why_none = read_gate(side)
        suite.ok("a root whose configuration cannot be read yields no gate, said why",
                 no_gate is None and bool(why_none), why_none)
        suite.ok("every candidate, option and step names its work by title, an unread one said so",
                 _holds_titled(_real, side))
        asked: list[str] = []

        def recording(identifier: str) -> tuple[Optional[str], Optional[str]]:
            asked.append(identifier)
            return _titles(identifier)

        steps = _steps_named(["land PR 598, then " + "UTF" + "-8 and #12"], recording, None)
        suite.ok("a step's work named in words is titled, and a token that is no item is not "
                 "asked about", asked == ["12", "598"] and named_work.bare(steps[0]) == [],
                 f"asked {asked}, shown {steps}")
        suite.ok("an item named goes on, and neither the plan nor the ordering is read",
                 _holds_named(_real))
        suite.ok("no plan recorded goes on the ordering, saying so in one line",
                 _holds_no_plan(_real, empty_main))
        suite.ok("an unread plan is reported unread and an item is asked for",
                 _holds_unread(_real, unread_side))
        suite.ok("a skills root git places no repository at is unread, not no plan",
                 _holds_unread(_real, nowhere))
        suite.ok("a recorded plan is read before the ordering and puts one question, its item "
                 "first", _holds_recorded(_real, side))
        suite.ok("only an item the ordering offers is recommended, `#` or not; unread, the "
                 "first named is, said unchecked", _holds_offered_only(question_for))
        from_checkout = decide(side, None, None, _ordering_of(["5"]))
        suite.ok("the plan a sibling tree reads is the main checkout's, said so",
                 from_checkout["from_checkout"] and from_checkout["stated_on"] == "main")
        same = decide(side, None, None, _ordering_of(["12", "5"]))
        same_question = same["question"]
        suite.ok("a plan item the ordering also offers first is one recommended answer",
                 same_question is not None
                 and sum(1 for one in same_question["options"] if one["claims"] == "12") == 1)
        no_order = decide(side, None, None, _ordering_of(None))
        suite.ok("an ordering that could not be read is named and offers no candidate",
                 no_order["ordering_unread"] is not None and no_order["candidates"] == []
                 and no_order["exit"] == ASKS)
        suite.ok("a plan naming no item recommends nothing",
                 question_for(_plan("upkeep", "then the release 0.2"),
                              ["5"])["recommended_item"] is None)
        key = "KEY" + "-7"
        suite.ok("identifiers are found as a tracker writes them, and nothing else",
                 identifiers_in(f"then #12, {key} and v0.2-3 on 2026-12-11 &#39;") == ["12", key])
        restored = save.read_plan(side)
        read_here = decide(side, None, None, _ordering_of(["5"]))
        suite.ok("the carrier reads the plan through the restoring role's own reading",
                 restored["plan"] is not None and read_here["plan"] == restored["plan"]
                 and read_here["plan_path"] == restored["path"])
        unconfigured, why = read_ordering(side)
        suite.ok("the real ordering runner reports a root with no configuration as unread",
                 unconfigured is None and bool(why))
        with contextlib.redirect_stdout(io.StringIO()):
            cli = main_cli(["read", "--root", side])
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


def main_cli(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true",
                        help="plant a violation per case, then hold the rule")
    sub = parser.add_subparsers(dest="command")
    reading = sub.add_parser("read", help="which of § 12's four cases a start is in")
    reading.add_argument("--root", required=True,
                         help="the skills root: its branch's plan, else the main checkout's, and "
                         "the ordering its configuration states")
    reading.add_argument("--named", default=None, help="the item the invocation named, if any")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.command != "read":
        parser.print_help()
        return USAGE
    got = decide(args.root, args.named)
    print(json.dumps(got, indent=2, ensure_ascii=False))
    return got["exit"]


if __name__ == "__main__":
    sys.exit(main_cli(sys.argv[1:]))
