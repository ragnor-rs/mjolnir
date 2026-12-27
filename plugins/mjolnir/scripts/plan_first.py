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

Exit status: 0 the start goes on -- on the named item, on the ordering with no plan recorded, or
on `take` where the plan's current step names a grouping value and the plan was stated after the
latest landing where that value's work lands; 3 a plan is recorded, and the question it carries is
put before any claim -- `plan_stale` where that step was stated before such a landing, an answer
carrying `records` having that command run before the plan is read again; 4 the plan could not be
read, and the start asks for an item; 2 the command line was refused. Any other status is the
carrier failing, which the start reads as a stop and never as no plan.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Optional, Protocol, TypedDict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import named_work  # noqa: E402 -- the one rendering of an item named for the person
import save  # noqa: E402 -- the plan's one reading, never a second one

if TYPE_CHECKING:
    import config
    import _ports as port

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
TAKES = "plan_takes"
STALE = "plan_stale"

# How an answer's item enters the start's gate and claim (§ 12 → An item picked from the
# question). An item the question offered is the start's own pick, the person having accepted it:
# a refusal, a gate stop or a taken claim on it falls through to the option's `then`. An item the
# person types in is named, and a refusal on it stops and asks.
AUTO_PICKED = "auto-picked"
NAMED_PICK = "named"
PERSON_NAMES = "Take an item the person names"
# The most options the harness's question tool takes in one question. The tool adds a free-text
# answer of its own, which is where `PERSON_NAMES` goes once two items are offered.
OPTIONS_MOST = 4
RETIRES = "Retire the plan: the start goes on as if it were not recorded"
# What a command recording an answer is filled with (§ 24).
ANSWERED = "<when the person answered, ISO 8601 with its zone>"
TYPED = "An item no answer here offers is taken by typing its identifier as the answer."
UNFINISHABLE = ("No step names an item or a grouping value, so no reading can finish this plan: it "
                "stays until the person retires or replaces it.")

# The remote a claim is published to, as `claim.py take` defaults it.
REMOTE = "origin"
# How long the landing's fetch may take before it reads unread, so a start never hangs on it.
LANDING_TIMEOUT = 30.0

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
# Whether an item is done: the status it stands in where the tracker places it at the terminal
# role (§ 4.2), else None -- not done, or not read, which a finished step never rests on.
Finished = Callable[[str], Optional[str]]
# The status a done item is named by where the tracker's answer carried no word for it.
TERMINAL_UNNAMED = "the tracker's terminal status"
# Whether a grouping value is released: how the tracker reads its mark where it carries the one
# `mark_grouping_released` writes (§ 3), else None -- not released, or not read, or absent, which
# a finished step never rests on.
Released = Callable[[str], Optional[str]]

# What the claim says of each candidate: (state, detail), the state one of the four below.
FREE, HELD, LANDED, UNREAD_CLAIM = "free", "held", "landed", "unread"
ClaimReading = dict[str, tuple[str, str]]
Claims = Callable[[str, list[str]], ClaimReading]


class _Outcome(Protocol):
    """What the tracker port hands back for one operation, as the done reading reads it."""

    @property
    def performed(self) -> bool: ...

    @property
    def failed(self) -> bool: ...

    @property
    def result(self) -> object: ...


class ItemReader(Protocol):
    """The tracker port, as far as whether an item is done asks it (§ 3, § 4.2)."""

    def implements(self, operation: str, /) -> bool: ...

    def invoke(self, operation: str, *args: object, **kwargs: object) -> _Outcome: ...

    def standing(self, role: str, item: "config.Value") -> Mapping[str, object]: ...


class _GroupingReader(Protocol):
    """The tracker port, as far as whether a grouping value is released asks it (§ 3)."""

    def released_in(self, grouping: Optional[str] = None, *args: object) -> _Outcome: ...


class Member(TypedDict):
    """One item the tracker holds in a grouping value, as the grouping arm reads it."""

    item: str
    open: bool
    routed: Optional[str]
    mine: bool


class Grouping(TypedDict):
    """The values a plan step can name, and a reading of who is in one of them."""

    values: list[str]
    why: str


Grouper = Callable[[str], Grouping]
# The members of one value, or None with why they could not be read.
Members = Callable[[str, str], tuple[Optional[list[Member]], str]]


class _OptionBase(TypedDict):
    label: str
    claims: Optional[str]
    recommended: bool


class Option(_OptionBase, total=False):
    """One answer the question offers.

    `records` is the command the start runs on that answer before anything else, filled with
    when the person answered and, for a retire, their words; the start then reads the plan again.
    `enters` is how the answer's item enters the gate and the claim: `auto-picked` on an option
    that claims an item the question offered, `named` on the one taking an item the person types
    in, and absent where nothing is claimed. `then` is, on an auto-picked option, the candidates a
    refusal, a gate stop or a taken claim falls through to, in order (§ 12).
    """

    records: str
    enters: str
    then: list[str]


class Landing(TypedDict):
    """The latest landing where a value's work lands: the branch read, its tip's committer time,
    how many first-parent commits it carries since the plan was stated, or why it went unread."""

    branch: Optional[str]
    at: Optional[str]
    count: Optional[int]
    why: Optional[str]


# The landing for a value, read against when the plan was stated (None where that is unread).
Lander = Callable[[str, "Optional[datetime.datetime]"], Landing]


class Question(TypedDict):
    """The one question a recorded plan puts before any claim.

    `typed_enters` is how an item the person types as the answer enters the gate and the claim,
    whether or not an option offers taking one.
    """

    question: str
    options: list[Option]
    typed_enters: str
    recommended_item: Optional[str]
    recommended_from_step: Optional[int]
    recommended_unchecked: bool
    recommended_stopped: list[str]
    named_not_offered: list[str]
    finished: list[str]
    offered_item: Optional[str]
    offered_unchecked: Optional[str]
    passed_over: list[str]
    offered_cut: bool


class Dropped(TypedDict):
    """A candidate the ordering offered that no answer offers, and why."""

    item: str
    state: str
    why: str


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
    dropped: list[Dropped]
    candidates_named: list[str]
    steps_named: list[str]
    ordering_unread: Optional[str]
    take: Optional[str]
    take_step: Optional[int]
    takeable: list[str]
    question: Optional[Question]
    fall_through: list[str]
    fall_through_from: str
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


def done_phrase(status: str) -> str:
    """A done item's status as the person reads it: a status word in backticks, else the role."""
    return f"at {status}" if status == TERMINAL_UNNAMED else f"in `{status}`"


def _not_done(finished: Optional[Finished]) -> Callable[[str], bool]:
    """Whether an identifier is not read as done; with no reading, none is."""
    return lambda one: finished is None or finished(_bare(one)) is None


def recommend(
    steps: list[str], candidates: Optional[list[str]], finished: Optional[Finished] = None,
) -> tuple[Optional[str], Optional[int], bool, list[str]]:
    """(the item recommended, its step from one, whether it went unchecked, named and not offered).

    ⛔ Where the ordering was read, only an identifier it offers is recommended: the ordering is
    what lists the takeable items (§ 12), so a step naming a change, an item not takeable now, or a
    token that only looks like a key recommends nothing. Where it could not be read there is
    nothing to check against, so the first identifier named is recommended and said to be
    unchecked. ⛔ An item `finished` reads as done is never recommended, whatever the ordering's
    state: no work is left on it to claim (§ 12).
    """
    open_one = _not_done(finished)
    named: list[tuple[str, int]] = []
    for place, step in enumerate(steps, start=1):
        named.extend((one, place) for one in identifiers_in(step) if open_one(one))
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
    import _ports as port  # noqa: PLC0415 -- asked only where a plan is recorded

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


def finished_steps(steps: list[str], finished: Optional[Finished],
                   naming: Namer, values: Sequence[str] = (),
                   released: Optional[Released] = None,
                   offered: Optional[Sequence[str]] = None) -> list[str]:
    """Each finished step, said with every item and its status, or with its value and the reading.

    ⛔ Done is the tracker's terminal role (`read_finished`), never a status word matched here. A
    step with one item not done, or not read, is not finished. ⛔ A step naming one value of
    `values` and no item is finished where `released` reads the value released (§ 12); it is said
    in one clause, with no colon, so the question's line carries the value and the reading. ⛔ An
    item there is one `offered` lists, by `current_step`'s own reading, so the two agree on which
    steps name a value and no item; with `offered` None every identifier counts, as there.
    """
    items = None if offered is None else {_bare(one) for one in offered}
    said: list[str] = []
    for place, step in enumerate(steps, start=1):
        named = identifiers_in(step)
        valued = values_in(step, list(values))
        offered_here = [one for one in named if items is None or _bare(one) in items]
        if not offered_here and len(valued) == 1 and released is not None:
            reading = released(valued[0])
            if reading is not None:
                said.append(f"step {place} is done, {valued[0]} {reading}")
            continue
        if finished is None:
            continue
        done = [(one, finished(_bare(one))) for one in named]
        if named and all(status is not None for _one, status in done):
            said.append(f"step {place} is done: " + ", ".join(
                f"{naming(one)} is {done_phrase(status)}" for one, status in done
                if status is not None))
    return said


def retire_option(home: str) -> Option:
    """The answer that retires the plan: it claims nothing and records the person's word (§ 24)."""
    save_py = str(HERE / "save.py")
    return {"label": RETIRES, "claims": None, "recommended": False,
            "records": f'python3 "{save_py}" retire-plan --standing-in "{home}" '
                       f'--said "{ANSWERED}" --word "<the person\'s words>"'}


def question_for(plan: save.Plan, candidates: Optional[list[str]],
                 name: Optional[Namer] = None, gate: Optional[Gate] = None,
                 ungated: str = UNGATED, yielding: Sequence[str] = (),
                 finished: Optional[Finished] = None,
                 titles: Optional[Titler] = None, key: Optional[str] = None,
                 held: Optional[tuple[str, Sequence[tuple[str, str]]]] = None,
                 values: Sequence[str] = (), released: Optional[Released] = None,
                 ordered: Optional[Sequence[str]] = None,
                 home: str = ".", unfinishable: bool = False) -> Question:
    """The question a recorded plan puts: the plan's item, the ordering's candidate, an item the
    person names, other work, or retiring the plan.

    ⛔ Nothing here decides whether the ordering's candidate serves the plan: that is the
    person's call on their own words (§ 12). ⛔ Whether a step is done is read, by `finished`: a
    done item is never a `claims` value of any option, and a step whose items are all done is said
    done rather than offered. A stop a person can lift -- a blocker, a label, an item in progress --
    keeps its option, marked with the stop.
    ⛔ Every item an option names carries its title, or says it is unread (§ 8).
    ⛔ An item offered to claim is one the readiness list admits, by the restoring role's own
    walk (`load.next_offered`), or it is said not to have been gated and why: the ordering offers
    and does not gate, so its first line can be an item the start would stop on (§ 12). `gate` is
    None where no list was read, and `ungated` then says why. ⛔ A candidate held only by a label
    in `yielding` is offered once nothing else is, saying the start reads its grouping (§ 5).
    ⛔ `held` confines the question to the grouping value the plan's current step names, where
    none of its items can be taken: a heading line, then each item with why it cannot be taken
    (titled there, and pointed at from a step naming it), and no item of the ordering or of
    the plan is offered, and the only answers are an item the person names, other work, or
    retiring the plan (§ 12).
    ⛔ At most `OPTIONS_MOST` options: where two items are offered, taking an item the person names
    is left to the question tool's free-text answer, and the question says so. Retiring the plan,
    run at `home`, is never the answer left out. `unfinishable` says no reading can finish it.
    """
    import load  # noqa: PLC0415 -- the one walk of the ordering through the gate

    naming = name or _unasked
    if held is not None:
        candidates = []
    item, place, unchecked, missing = recommend(plan["steps"], candidates, finished)
    if held is not None:
        item, missing = None, []
    done_steps = finished_steps(plan["steps"], finished, naming, values, released, ordered)
    first: Optional[str] = None
    first_unchecked: Optional[str] = None
    passed_over: list[str] = []
    cut = False
    walk_gate: Optional[Gate] = gate
    if finished is not None:
        reading = finished

        def walk_gate(one: str) -> tuple[list[str], list[str], Optional[str]]:
            # ⛔ A done candidate is passed over like one the gate stops, and the walk goes on.
            status = reading(_bare(one))
            if status is not None:
                return [f"already done, {done_phrase(status)}"], [], None
            return gate(one) if gate is not None else ([], [], None)

    if candidates:
        walked = load.next_offered("", [], orderer=lambda _root: (list(candidates), "read"),
                                   gate=walk_gate, namer=naming, yielding=yielding)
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
    if item is not None and first is not None and _bare(item) == _bare(first):
        # ⛔ One item is one answer. A stopped one is here only where a yielding label is all that
        # holds it, so it is not said to be admitted.
        gated = f" (not gated: {first_unchecked})" if first_unchecked else ""
        admits = "" if stopped else " the readiness list admits"
        options.append({
            "label": f"Take {naming(first)}: step {place} of the plan names it and it is the "
                     f"ordering's first candidate{admits}{gated}",
            "claims": first, "recommended": recommended,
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
    folded = len(options) + 3 > OPTIONS_MOST
    if not folded:
        options.append({
            "label": PERSON_NAMES, "claims": None, "recommended": False,
        })
    options.append({
        "label": "Do other work the plan names; nothing is claimed",
        "claims": None, "recommended": False,
    })
    options.append(retire_option(home))
    # ⛔ Laid out in lines, the ask last and alone (§ 8, a question laid out in lines): the
    # steps are what the choice turns on, so they are shown. Each item a step names is titled
    # once: an item an option offers is titled there, and its step points at it.
    offered = {_bare(str(one["claims"])) for one in options if one["claims"]}
    listed = {_bare(one) for one, _why in (held[1] if held else [])}

    def title_of(identifier: str) -> str:
        if _bare(identifier) in offered:
            return "(offered below)"
        if _bare(identifier) in listed:
            return "(listed below)"
        return named_work.title_part(*titles(identifier)) if titles else ""

    steps = [named_work.titled_text(step, title_of, key) if titles else step
             for step in plan["steps"]]
    lines = [f"A plan stated {plan['stated']} is recorded:"]
    lines += [f"{place}. {step}" for place, step in enumerate(steps, start=1)]
    lines += [f"Of these, {one.split(':')[0]}." for one in done_steps]
    if unfinishable:
        lines.append(UNFINISHABLE)
    if held:
        # A second group, so a blank line sets it apart from the plan's (§ 8, grouped).
        lines += ["", held[0]]
        lines += [f"- {naming(one)}: {why}" for one, why in held[1]]
    if folded:
        lines += ["", TYPED]
    lines += ["", "Which work does this start take?"]
    return {
        "question": "\n".join(lines),
        "options": options,
        "typed_enters": NAMED_PICK,
        "recommended_item": item if recommended else None,
        "recommended_from_step": place if recommended else None,
        "recommended_unchecked": recommended and unchecked,
        "recommended_stopped": stopped,
        "named_not_offered": missing,
        "finished": done_steps,
        "offered_item": first,
        "offered_unchecked": first_unchecked,
        "passed_over": passed_over,
        "offered_cut": cut,
    }


def read_claims(root: str, candidates: list[str]) -> ClaimReading:
    """What the claim says of each candidate, the namespace listed once for all of them.

    ⛔ Held is `claim.ItemStatus.contending`'s answer and never a second rule: taken and not
    landed. A candidate whose claim could not be read is `unread`, never free. ⚠️ The namespace is
    listed once and the host is asked only about refs that name a candidate, serially, so a start
    over a long ordering spends one listing rather than one per item.
    """
    import claim  # noqa: PLC0415 -- only a recorded plan reads claims
    import config  # noqa: PLC0415

    tree_dir: Optional[str] = None
    with contextlib.suppress(Exception):
        # Where the trees are only sharpens the liveness reading; a claim is read without it.
        tree_dir = config.as_text(config.load(root).get("branch_model.tree_dir")) or None
    try:
        refs = claim.all_refs(root, "origin")
        local_only = not claim.remote_url(root, "origin")
    except Exception as error:  # noqa: BLE001 -- any failure is an unread claim, never free
        why = f"the claims could not be listed ({type(error).__name__})"
        return {one: (UNREAD_CLAIM, why) for one in candidates}
    got: ClaimReading = {}
    for one in candidates:
        number = _bare(one)
        try:
            readings = [(branch, claim.status(root, branch, tree_dir=tree_dir))
                        for branch, _sha in sorted(refs) if claim.ref_is_for_item(branch, number)]
        except Exception as error:  # noqa: BLE001
            got[one] = (UNREAD_CLAIM, f"its claim could not be read ({type(error).__name__})")
            continue
        held = claim.ItemStatus(item=number, readings=readings, local_only=local_only)
        contending = held.contending()
        if contending:
            branch, status = contending[0]
            got[one] = (HELD, f"claimed by `{branch}` ({status.holder.describe()})")
        elif any(status.taken for _branch, status in readings):
            got[one] = (LANDED, "its claim has landed")
        else:
            got[one] = (FREE, "free")
    return got


def free_only(candidates: list[str], claims: ClaimReading) -> tuple[list[str], list[Dropped]]:
    """The candidates whose claim is free, and every other one named with why."""
    kept: list[str] = []
    dropped: list[Dropped] = []
    for one in candidates:
        state, why = claims.get(one, (UNREAD_CLAIM, "its claim was not read"))
        if state == FREE:
            kept.append(one)
        else:
            dropped.append({"item": one, "state": state, "why": why})
    return kept, dropped


_EDGE = r"(?<![\w.-]){}(?![\w-]|\.\w)"

# What `read_grouping` answers for a project keeping no grouping record: no values, and read.
NO_GROUPING = "the ordering record names no grouping"


def values_in(step: str, values: list[str]) -> list[str]:
    """The grouping values a step names, as whole words, in the order the values are listed.

    ⚠️ Whole words: `0.2.0` is not named by `0.2.0-dev` or `10.2.0`, and a sentence's closing full
    stop after it does not hide it.
    """
    return [value for value in values if value and re.search(
        _EDGE.format(re.escape(value)), step, flags=re.IGNORECASE)]


def current_step(
    steps: list[str], values: list[str], offered: Optional[list[str]] = None,
    finished: Optional[Finished] = None, released: Optional[Released] = None,
) -> tuple[Optional[int], list[str], list[str]]:
    """(the plan's current step from one, the items it names, the values it names).

    The current step is the first that names an item or a grouping value: a step naming neither --
    *wait*, *then the release* -- chooses no work for a start to take. ⚠️ An identifier is an
    item here only where the ordering offered it, claimed or not, for `recommend`'s reason: the
    pattern alone also matches a change's number or a token such as an encoding's name. Where the
    ordering was not read (`offered` None), every identifier counts. ⛔ A step naming items and no
    value, every one of them read done by `finished`, is finished and passed over (§ 12). ⛔ So is
    a step naming one value and no item where `released` reads that value released, under any
    order of the record: a value read not released, or unread, leaves the step current.
    """
    items = None if offered is None else {_bare(one) for one in offered}
    open_one = _not_done(finished)
    for place, step in enumerate(steps, start=1):
        named = [one for one in identifiers_in(step) if items is None or _bare(one) in items]
        valued = values_in(step, values)
        if step_finished(named, valued, open_one, released):
            continue
        if named or valued:
            return place, named, valued
    return None, [], []


def step_finished(named: list[str], valued: list[str], open_one: Callable[[str], bool],
                  released: Optional[Released] = None) -> bool:
    """Whether a step is finished: it names items and no value, and none of them is open, or it
    names one value and no item and `released` reads that value released (§ 12).

    The one rule both `current_step` and `spent` apply. ⚠️ They hand it different identifiers:
    `current_step` only those the ordering offers, `spent` every one a step names. So a step
    naming a done item beside a token that is no item -- an encoding's name, a change's number --
    is passed over by the start and still holds the plan current, the token reading unread and
    so not done (§ 24).
    """
    if not named and len(valued) == 1 and released is not None:
        return released(valued[0]) is not None
    return bool(named) and not valued and not any(open_one(one) for one in named)


def spent(steps: list[str], values: Optional[list[str]],
          finished: Optional[Finished],
          released: Optional[Released] = None) -> Optional[list[tuple[str, str]]]:
    """Each item a spent plan names with the status it is done in; None where it is not spent.

    ⛔ A plan is spent where at least one step names an item, every step naming an item or a
    grouping value is finished by `step_finished`, and no step naming neither comes after the
    last of those: a step such as *then the release* placed after the work is work the person
    still owes, and one placed before it was overtaken by the work the person put after it
    (§ 24). Every identifier a step names is read, with no ordering filter, since a done item is
    usually one the ordering no longer offers. An item unread is not done, so a plan resting on
    one is not spent, and so is any plan where the grouping's values went unread (`values` None):
    a step naming a value would read as naming no work. Read, never written: the plan file is the
    bookkeeping role's (§ 24).
    """
    if finished is None or values is None:
        return None
    open_one = _not_done(finished)
    last_work = 0
    done: list[tuple[str, str]] = []
    for place, step in enumerate(steps, start=1):
        named = identifiers_in(step)
        valued = values_in(step, values)
        if not named and not valued:
            continue
        if not step_finished(named, valued, open_one, released):
            return None
        last_work = place
        for one in named:
            status = finished(_bare(one))
            if status is not None and all(_bare(one) != _bare(seen) for seen, _ in done):
                done.append((one, status))
    if not done or last_work < len(steps):
        return None
    return done


def spent_values(grouping: Grouping) -> Optional[list[str]]:
    """The values `spent` reads: the grouping's, none where it keeps none, None where unread."""
    return grouping["values"] if grouping["why"] in ("read", NO_GROUPING) else None


def names_no_work(steps: Sequence[str], values: Optional[Sequence[str]],
                  key: Optional[str] = None) -> bool:
    """Whether no step names an item or a grouping value, so no reading can finish the plan (§ 24).

    ⛔ Over every identifier a step names, as `spent` reads them, so a plan `spent` can finish is
    never one of these, and over the work the question titles (`named_work`, *issue 5*), so it
    never says a step it titles names none. With the values unread (None) a step may name one, so
    the answer is no.
    """
    return values is not None and not any(
        identifiers_in(step) or named_work.occurrences(step, key)
        or values_in(step, list(values)) for step in steps)


def where_stated(stated_on: Optional[str], from_checkout: bool) -> str:
    """Which branch a plan was read from, as the start and the load each say it (§ 24)."""
    return (f"in the main checkout, on `{stated_on}`, this branch having none of its own"
            if from_checkout else f"on `{stated_on}`")


def done_items(done: list[tuple[str, str]], naming: Namer) -> str:
    """Each item of a spent plan with the status it is done in, as one clause."""
    return "; ".join(f"{naming(one)} is {done_phrase(status)}" for one, status in done)


def spent_said(plan: save.Plan, where: str, done: list[tuple[str, str]], naming: Namer) -> str:
    """The one line a start and a load give over a spent plan: its date, its branch, its items."""
    return (
        f"The plan the person stated {plan['stated']}, recorded {where}, is spent: every step "
        f"naming work is finished ({done_items(done, naming)}), so it is read as no plan. It "
        "stays in its file untouched, and the next plan a save records keeps it under `replaced` "
        "(§ 24)."
    )


def read_grouping(root: str) -> Grouping:
    """The values of the ordering record's grouping a plan step can name (§ 40).

    The record's `sequence` where its order is stated, else the tracker's open values of that
    grouping. A project keeping no grouping record names none, and the arm takes nothing.
    """
    import config  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415

    try:
        resolved = config.load(root)
        if resolved.get("ordering.record.carrier") != "grouping":
            return {"values": [], "why": NO_GROUPING}
        if resolved.get("ordering.record.order") == "stated":
            return {"values": [str(one) for one in
                               config.as_list(resolved.get("ordering.record.sequence"))],
                    "why": "read"}
        listed = port.load(root).open_in(
            config.as_text(resolved.get("ordering.record.grouping")) or None)
    except Exception as error:  # noqa: BLE001 -- a grouping unread takes nothing
        return {"values": [], "why": f"the grouping could not be read ({type(error).__name__})"}
    if listed.failed or not listed.performed:
        return {"values": [], "why": f"the open values could not be read: {listed.detail}"}
    held = config.as_block(config.as_value(listed.result))
    values = [config.as_text(one.get("name")) or str(one.get("value"))
              for key in ("open", "unplaced") for one in config.as_blocks(held.get(key))]
    return {"values": values, "why": "read"}


def _placed(item: Mapping[str, object]) -> str:
    """An item's identifier as a listing or the port's placing names it."""
    for key in ("item", "number", "key", "id"):
        if item.get(key) not in (None, ""):
            return str(item.get(key))
    return ""


def read_members(root: str, value: str,
                 grouping: Optional[str] = None) -> tuple[Optional[list[Member]], str]:
    """The items the tracker holds in `value` of the record's grouping, each with its route.

    `grouping` names another of the project's groupings, where the value was read in one the
    ordering record does not name (`read_current`).

    ⛔ An item a `carrier_routes` entry matches (§ 7) is not the loop's work, so the grouping arm
    never takes it: an item kept for the person's own hands is one the project routes so.
    """
    import config  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415

    try:
        resolved = config.load(root)
        tracker = port.load(root)
        grouping = grouping or config.as_text(resolved.get("ordering.record.grouping"))
        outcome = tracker.items_in(grouping or None, value)
        if outcome.failed or not outcome.performed:
            return None, f"the items in {value!r} could not be read: {outcome.detail}"
        listing = config.as_block(config.as_value(outcome.result))
        items = config.as_blocks(listing.get("items"))
        # ⛔ Open is the port's placing against `statuses` (§ 4.2), never a state word compared
        # here: one tracker's word is not every project's. An item it could not place is not open.
        placed = tracker.short_of("terminal", [*items])
        short = {_placed(config.as_block(one)) for one in config.as_list(placed.get("short"))}
        # ⚠️ A listing need not carry an item's type -- GitHub's milestone listing does not -- so
        # where a route reads a type that is not a label, the type is read off the item itself.
        by_type = resolved.get("work_item.type.carrier") != "label" and any(
            entry.get("type") is not None
            for entry in config.as_blocks(resolved.get("carrier_routes")))
        me = _identity(resolved, tracker)
        members: list[Member] = []
        for one in items:
            number = _placed(one)
            labels = [config.as_text(config.as_block(label).get("name")) or str(label)
                      for label in config.as_list(one.get("labels"))]
            kind = config.as_text(one.get("type"))
            routed: Optional[str] = None
            if by_type and not kind and number in short:
                read = tracker.invoke("read_item", number)
                if read.failed or not read.performed:
                    routed = "a type route, and the item's type could not be read"
                else:
                    kind = config.as_text(
                        config.as_block(config.as_value(read.result)).get("type"))
            try:
                route = resolved.route_for([*labels, kind])
                if route.get("routed") and routed is None:
                    routed = config.as_text(route.get("carrier")) or (
                        "the person" if route.get("kind") == "person" else "a carrier")
            except config.ConfigError:
                # ⛔ A route the reader refuses is still a route: the item is not the loop's.
                routed = "a route the reader refused"
            members.append({"item": number, "open": number in short, "routed": routed,
                            "mine": _held_by(one, me)})
    except Exception as error:  # noqa: BLE001 -- members unread take nothing
        return None, f"the items in {value!r} could not be read ({type(error).__name__})"
    return members, "read"


def _identity(resolved: "config.Config", tracker: "port.Port") -> Optional[Mapping[str, object]]:
    """Who a claim taken now would write, in an assignee's shape, or None where that is unread.

    ⛔ The claim carrier's own reading -- the role-to-person map's handle where one is mapped,
    else the identity the tracker authenticates as -- so the person's own items are the ones a
    claim would read as theirs, never a second reading of who the person is.
    """
    import claim  # noqa: PLC0415 -- the one reading of who takes an item

    who, _unestablished = claim.claiming_identity(resolved, tracker, None)
    return who or None


def _held_by(item: Mapping[str, object], me: Optional[Mapping[str, object]]) -> bool:
    """Whether a listed item is assigned to `me`, through the claim carrier's one person match."""
    import claim  # noqa: PLC0415 -- the one match of an assignee to a person
    import config  # noqa: PLC0415

    if me is None:
        return False
    people = [*config.as_blocks(config.as_value(item.get("assignees"))),
              *config.as_blocks([config.as_value(item.get("assignee"))])]
    return any(claim.same_person(one, me) for one in people)


def current_grouping(groupings: Mapping[str, Mapping[str, object]],
                     record: Optional[str]) -> tuple[Optional[str], str]:
    """Which of the project's groupings the current value is read in, or None with why (§ 4.8).

    The ordering record's grouping, else the only one, else the one grouping whose tracker marks
    a value current (`current: discoverable`). ⛔ Of several with none or more than one marked so,
    none is chosen: the first of them would be the guess § 4.8 forbids.
    """
    if record:
        return record, "read"
    if len(groupings) == 1:
        return next(iter(groupings)), "read"
    if not groupings:
        return None, "the project plans in no grouping"
    marked = [name for name, block in groupings.items() if block.get("current") == "discoverable"]
    if len(marked) == 1:
        return marked[0], "read"
    return None, (f"the project carries {len(groupings)} groupings and "
                  f"{'none' if not marked else len(marked)} the tracker marks a value current in, "
                  "so none is the current one")


def read_current(root: str) -> tuple[list[str], str, Optional[str]]:
    """The project's own grouping values, where no ordering record names any (§ 4.8, § 12).

    In the grouping `current_grouping` reads: the value the tracker marks current under
    `current: discoverable`, else its open values in the tracker's own order. The third element
    names that grouping.
    """
    import config  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415

    try:
        resolved = config.load(root)
        name, why = current_grouping(
            resolved.groupings, config.as_text(resolved.get("ordering.record.grouping")) or None)
        if name is None:
            return [], why, None
        block = resolved.grouping(name)
        tracker = port.load(root)
        discoverable = block.get("current") == "discoverable"
        listed = tracker.current_in(name) if discoverable else tracker.open_in(name)
    except Exception as error:  # noqa: BLE001 -- a grouping unread names no value
        return [], f"the grouping could not be read ({type(error).__name__})", None
    if listed.failed or not listed.performed:
        return [], f"the grouping's values could not be read: {listed.detail}", name
    held = config.as_value(listed.result)
    if discoverable:
        value = config.as_block(held).get("name") if isinstance(held, Mapping) else held
        return ([str(value)] if value not in (None, "") else []), "read", name
    block = config.as_block(held)
    return [config.as_text(one.get("name")) or str(one.get("value"))
            for key in ("open", "unplaced") for one in config.as_blocks(block.get(key))], \
        "read", name


# The project's own grouping values, or none with why, and the grouping they are values of.
Current = Callable[[str], tuple[list[str], str, Optional[str]]]
# The members of a value of a named grouping, where the values were read in one.
MembersIn = Callable[[Optional[str]], Members]


def grouping_pool(
    root: str, named: Optional[str], values: Sequence[str], members: Members, claims: Claims,
    released: Released, current: Optional[Current] = None,
    members_in: Optional[MembersIn] = None,
) -> tuple[list[str], str]:
    """What an offered pick falls through to where the ordering gave no candidates (§ 12).

    The open items of the current grouping value -- the one the plan's current step names, else
    the first value not read released -- that no route takes away, the person's own first and
    each whose claim is free. Empty, with why, where none is: only then does a refused pick ask
    for an item by its identifier.
    """
    pool = list(values)
    grouping: Optional[str] = None
    if named is None and not pool:
        pool, why, grouping = (current or read_current)(root)
        if not pool:
            return [], f"no grouping value could be read ({why})"
    value = named or next((one for one in pool if released(one) is None), None)
    if value is None:
        return [], "every grouping value reads released"
    reading = members_in(grouping) if grouping is not None and members_in is not None else members
    listed, why = reading(root, value)
    if listed is None:
        return [], f"the items of {value} could not be read ({why})"
    open_ones = [one for one in listed if one["open"] and not one["routed"]]
    ordered = [one["item"] for one in open_ones if one.get("mine")] + [
        one["item"] for one in open_ones if not one.get("mine")]
    free, _dropped = free_only(ordered, claims(root, ordered)) if ordered else ([], [])
    if not free:
        return [], f"no open item of {value} is free to claim"
    return free, (f"the open items of {value} whose claim is free, the person's own first: "
                  "the ordering gave no candidates")


def _members_in(grouping: Optional[str]) -> Members:
    """`read_members` in a named grouping."""
    return lambda root, value: read_members(root, value, grouping)


def entered(question: Optional[Question], pool: Sequence[str]) -> None:
    """Mark each option with how its item enters the gate and the claim (§ 12).

    ⛔ An option claiming an item the question offered is the start's own pick, so it is
    auto-picked and carries `then`: the pool without its own item. The answer taking an item the
    person types in is named. An answer claiming nothing carries neither.
    """
    if question is None:
        return
    for one in question["options"]:
        if one["claims"]:
            one["enters"] = AUTO_PICKED
            one["then"] = [other for other in pool if _bare(other) != _bare(str(one["claims"]))]
        elif one["label"] == PERSON_NAMES:
            one["enters"] = NAMED_PICK


def grouping_take(
    candidates: list[str], value: str, members: Optional[list[Member]],
) -> tuple[list[str], list[Dropped]]:
    """The free candidates in `value` no route takes away, in order, and every routed one named."""
    if members is None:
        return [], []
    held = {_bare(one["item"]): one for one in members if one["open"]}
    skipped: list[Dropped] = []
    takeable: list[str] = []
    for one in candidates:
        member = held.get(_bare(one))
        if member is None:
            continue
        if member["routed"]:
            skipped.append({"item": one, "state": "routed",
                            "why": f"routed to `{member['routed']}` by `carrier_routes` (§ 7), so "
                                   "it is not the loop's to take"})
            continue
        takeable.append(one)
    return takeable, skipped


def read_released(root: str) -> Released:
    """Whether each value of the ordering record's grouping is released, through the port (§ 3).

    ⛔ A configuration or a port that cannot be loaded reads every value not released, so a step
    resting on one stays current (§ 12).
    """
    import config  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415 -- asked only where a plan is recorded

    try:
        resolved = config.load(root)
        if resolved.get("ordering.record.carrier") != "grouping":
            return lambda _value: None
        tracker = port.load(root)
        grouping = config.as_text(resolved.get("ordering.record.grouping")) or None
    except Exception:  # noqa: BLE001 -- nothing loaded reads nothing released
        return lambda _value: None
    return released_from(tracker, grouping)


def released_from(tracker: _GroupingReader, grouping: Optional[str]) -> Released:
    """`read_released` over a tracker already loaded, each value read once.

    ⛔ Released only where the port performed the read and its answer says `released` is true. An
    answer that failed, a capability absent (§ 3's fallback) or a refusal reads not released.
    """
    held: dict[str, Optional[str]] = {}

    def read(value: str) -> Optional[str]:
        if value in held:
            return held[value]
        reading: Optional[str] = None
        try:
            answered = tracker.released_in(grouping, value)
            result = answered.result
            if (answered.performed and not answered.failed and isinstance(result, Mapping)
                    and result.get("released") is True):
                state = result.get("state")
                reading = ("reads released on the tracker"
                           + (f" (`{state}`)" if isinstance(state, str) and state else ""))
        except Exception:  # noqa: BLE001 -- a value unread is not released
            reading = None
        held[value] = reading
        return reading

    return read


def read_finished(root: str) -> Finished:
    """Whether each item is done, as the tracker port places it against the terminal role (§ 4.2).

    ⛔ The port's `standing` answers `reached`, never a status word compared here: one tracker's
    last status is `Done`, another's `Closed` or `Shipped`. An item that could not be read, or a
    port that could not be loaded, reads as not done, so a step resting on it stays current.
    """
    import _ports as port  # noqa: PLC0415 -- asked only where a plan is recorded

    try:
        tracker = port.load(root)
    except Exception:  # noqa: BLE001 -- no port reads nothing as done
        return lambda _identifier: None
    return finished_from(tracker, root)


def finished_from(tracker: ItemReader, root: str) -> Finished:
    """`read_finished` over a tracker already loaded: `reached` at terminal, each item read once."""
    import claim  # noqa: PLC0415 -- the identifier as the tracker is asked for it
    import config  # noqa: PLC0415
    import load  # noqa: PLC0415 -- the terminal role's one name

    held: dict[str, Optional[str]] = {}

    def read(identifier: str) -> Optional[str]:
        bare = _bare(identifier)
        if bare in held:
            return held[bare]
        status: Optional[str] = None
        try:
            if tracker.implements("read_item"):
                answered = tracker.invoke(
                    "read_item", claim.tracker_identifier(bare, skills_root=root))
                if answered.performed and not answered.failed:
                    standing = tracker.standing(load.TERMINAL, config.as_value(answered.result))
                    word = standing.get("status")
                    if standing.get("reached") is True:
                        status = (word if isinstance(word, str) else "") or TERMINAL_UNNAMED
        except Exception:  # noqa: BLE001 -- an item unread is not done
            status = None
        held[bare] = status
        return status

    return read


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
    import _ports as port  # noqa: PLC0415

    try:
        configuration = config.load(root)
        tracker = port.load(root)
    except (config.ConfigError, OSError, ValueError) as error:
        return None, f"the readiness list could not be read ({type(error).__name__}: {error})"
    readiness = configuration.get("readiness")
    return load.gate_from(tracker, root, load.label_checks(readiness), {},
                          startable=load.startable_roles(readiness),
                          repo=load.own_repo(configuration),
                          clears_at=load.blocker_bar(readiness)), ""


def plan_since(plan: save.Plan) -> tuple[Optional[datetime.datetime], str]:
    """(when the plan was last stated, None where `stated` is no time with its zone; the text).

    The later of `stated` and the person's confirmation that it stands (§ 24). ⛔ A `stated` that
    does not parse with its zone, and no confirmation that does, is unread, never a plan read as
    current; a zoned confirmation over an unzoned `stated` is the person's word and is read.
    """
    stated = save.zoned_time(plan["stated"])
    confirmed = plan.get("confirmed")
    said = save.zoned_time(confirmed["said"]) if confirmed else None
    if said is not None and confirmed is not None and (stated is None or said > stated):
        return said, confirmed["said"]
    return stated, plan["stated"]


def _unlanded(why: str, branch: Optional[str] = None) -> Landing:
    return {"branch": branch, "at": None, "count": None, "why": why}


def read_landing(root: str) -> Lander:
    """The latest landing on the branch a value's work lands on (§ 24), read at the remote's tip.

    The branch is the one a claim with that grouping value is cut from (`claim._claim_base`), so
    no branch is named here: the composed branch, fetched, where the grouping states `ref_prefix`
    and the remote holds it; the remote's default, fetched, otherwise. With no remote the local
    branch is read, as a claim reads it. ⛔ Anything that could not be read is said why, and the
    start reads it as a landing it cannot rule out.
    """
    import _git_refs as git_refs  # noqa: PLC0415 -- the one derivation of the branch a value lands on
    import config  # noqa: PLC0415

    def read(value: str, since: Optional[datetime.datetime]) -> Landing:
        try:
            resolved = config.load(root)
            # The main checkout of the code root, so a tree reads the branch its checkout reads
            # even with no remote, where the claim falls back to the branch checked out (§ 24).
            code = plan_home(resolved.code_root, True)
            grouping = config.as_text(resolved.get("ordering.record.grouping")) or None
            branch, tip, composed = git_refs._claim_base(  # noqa: SLF001 -- the claim's own base
                code, REMOTE, grouping_value=value, grouping=grouping, skills_root=root,
                timeout=LANDING_TIMEOUT)
            if not composed:
                tip, unread = git_refs._remote_tip(  # noqa: SLF001 -- the claim's own fetch
                    code, REMOTE, branch, LANDING_TIMEOUT)
                if unread:
                    return _unlanded(f"`{branch}` could not be fetched from `{REMOTE}` ({unread})",
                                     branch)
        except Exception as error:  # noqa: BLE001 -- a landing unread is never no landing
            return _unlanded(f"the branch {value} lands on could not be derived ({error})")
        shown = tip.removeprefix("refs/remotes/")
        at = subprocess.run(["git", "-C", code, "log", "-1", "--format=%cI", tip],
                            capture_output=True, text=True, check=False)
        if at.returncode != 0 or not at.stdout.strip():
            return _unlanded(f"the tip of `{shown}` could not be read "
                             f"({at.stderr.strip() or 'no output'})", shown)
        count: Optional[int] = None
        if since is not None:
            utc = since.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")
            counted = subprocess.run(
                ["git", "-C", code, "rev-list", "--count", "--first-parent", f"--since={utc}",
                 tip], capture_output=True, text=True, check=False)
            if counted.returncode == 0 and counted.stdout.strip().isdigit():
                count = int(counted.stdout.strip())
        return {"branch": shown, "at": at.stdout.strip(), "count": count, "why": None}

    return read


def landed_since(landing: Landing, since: Optional[datetime.datetime]) -> bool:
    """Whether the start asks: a change landed after `since`, or either side went unread."""
    at = save.zoned_time(landing["at"] or "")
    return since is None or at is None or at > since


def stale_question(plan: save.Plan, where: str, place: int, value: str, take: str,
                   since: tuple[Optional[datetime.datetime], str], landing: Landing,
                   name: Namer, home: str, titles: Optional[Titler] = None,
                   key: Optional[str] = None) -> Question:
    """The one question a start puts where its plan's value step was stated before a landing (§ 12).

    Laid out in groups, the ask last and alone (§ 8). Its answers: the plan stands, which takes
    `take` as the start would have and records the confirmation; retire the plan; or an item
    the person names. ⛔ No item of another value is offered.
    """
    save_py = str(HERE / "save.py")

    def title_of(identifier: str) -> str:
        if _bare(identifier) == _bare(take):
            return "(offered below)"
        return named_work.title_part(*titles(identifier)) if titles else ""

    steps = [named_work.titled_text(step, title_of, key) if titles else step
             for step in plan["steps"]]
    stated = plan["stated"]
    lines = [f"A plan stated {stated} is recorded {where}:"]
    lines += [f"{number}. {step}" for number, step in enumerate(steps, start=1)]
    confirmed = plan.get("confirmed")
    if confirmed:
        lines.append(f"The person said it still stands {confirmed['said']}.")
    lines.append("")
    # What the count runs from: the statement, or the person's later word that it stands.
    moment = ("it was stated" if confirmed is None or since[1] != confirmed["said"]
              else "the person said it stands")
    if since[0] is None:
        lines.append(f"Step {place} names {value}. When the plan was stated, `{since[1]}`, is "
                     "not a time with its zone, so whether anything landed since is unread.")
    elif landing["why"] is not None:
        lines.append(f"Step {place} names {value}. Whether anything landed since {since[1]} is "
                     f"unread: {landing['why']}.")
    elif landing["count"] is not None:
        lines.append(f"Step {place} names {value}. {landing['count']} change(s) have landed on "
                     f"`{landing['branch']}` since {moment}, the latest at {landing['at']}.")
    else:
        lines.append(f"Step {place} names {value}. The latest landing on `{landing['branch']}` "
                     f"is at {landing['at']}, after {moment}.")
    lines += ["", f"Does the plan stated {stated} still stand?"]
    return {
        "question": "\n".join(lines),
        "options": [
            {"label": f"It stands: take {name(take)}, which step {place} names, and record that "
                      "the plan stands",
             "claims": take, "recommended": False,
             "records": f'python3 "{save_py}" confirm-plan --standing-in "{home}" '
                        f'--said "{ANSWERED}"'},
            retire_option(home),
            {"label": PERSON_NAMES, "claims": None, "recommended": False},
        ],
        "typed_enters": NAMED_PICK,
        "recommended_item": None, "recommended_from_step": None,
        "recommended_unchecked": False, "recommended_stopped": [], "named_not_offered": [],
        "finished": [], "offered_item": take, "offered_unchecked": None, "passed_over": [],
        "offered_cut": False,
    }


def plan_home(root: str, from_checkout: bool) -> str:
    """Where a plan's confirm or retire is run: the main checkout for its plan, else `root`."""
    if not from_checkout:
        return root
    shared = subprocess.run(["git", "-C", root, "rev-parse", "--path-format=absolute",
                             "--git-common-dir"], capture_output=True, text=True, check=False)
    common = shared.stdout.strip()
    return os.path.dirname(os.path.normpath(common)) if common else root


def decide(
    root: str, named: Optional[str], reader: Optional[Reader] = None,
    orderer: Optional[Orderer] = None, titles: Optional[Titler] = None,
    gating: Optional[Gating] = None, claims: Optional[Claims] = None,
    grouper: Optional[Grouper] = None, members: Optional[Members] = None,
    finished: Optional[Finished] = None, released: Optional[Released] = None,
    landing: Optional[Lander] = None, current: Optional[Current] = None,
) -> Decision:
    """`_decide`, each option of the question it carries marked with how its item enters (§ 12)."""
    got = _decide(root, named, reader, orderer, titles, gating, claims, grouper, members,
                  finished, released, landing, current)
    entered(got["question"], got["fall_through"])
    return got


def _decide(
    root: str, named: Optional[str], reader: Optional[Reader] = None,
    orderer: Optional[Orderer] = None, titles: Optional[Titler] = None,
    gating: Optional[Gating] = None, claims: Optional[Claims] = None,
    grouper: Optional[Grouper] = None, members: Optional[Members] = None,
    finished: Optional[Finished] = None, released: Optional[Released] = None,
    landing: Optional[Lander] = None, current: Optional[Current] = None,
) -> Decision:
    """Which of § 12's four cases a start is in, the plan read before the ordering.

    ⛔ An item named is never read against the plan, and the ordering is read here only where a
    plan is recorded: with none, the start reads it as it always has. Titles are read only there
    too, for every candidate and every identifier the plan names (§ 8). ⛔ Where it is read, a
    candidate whose claim is not free is dropped before anything is offered or taken.
    """
    blank: Decision = {
        "case": NAMED, "exit": GOES_ON, "plan": None, "plan_path": None, "stated_on": None,
        "from_checkout": False, "unestablished": None, "candidates": [], "dropped": [],
        "candidates_named": [], "steps_named": [],
        "ordering_unread": None, "take": None, "take_step": None, "takeable": [], "question": None,
        "fall_through": [], "fall_through_from": "", "report": [],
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
    where = where_stated(found["stated_on"], found["from_checkout"])
    done = finished or read_finished(root)
    grouping = (grouper or read_grouping)(root)
    values = grouping["values"]
    read = held_titles(titles or read_titles(root))
    name = namer_from(read)
    shipped = released or read_released(root)
    all_done = spent(plan["steps"], spent_values(grouping), done, shipped)
    if all_done is not None:
        # ⛔ A spent plan is the *No plan is recorded* case: the start goes on the ordering, and
        # the plan file is left as it is (§ 12, § 24).
        blank["case"] = NO_PLAN
        blank["report"] = [spent_said(plan, where, all_done, name)
                           + " So the start goes on the ordering."]
        return blank
    home = plan_home(root, found["from_checkout"])
    unfinishable = names_no_work(plan["steps"], spent_values(grouping),
                                 named_work.project_key(root))
    candidates, why = (orderer or read_ordering)(root)
    blank["plan"] = plan
    blank["ordering_unread"] = None if candidates is not None else why
    free: Optional[list[str]] = None
    if candidates is not None:
        free, blank["dropped"] = free_only(
            list(candidates), (claims or read_claims)(root, list(candidates)))
    blank["candidates"] = list(free or [])
    blank["candidates_named"] = [name(one) for one in blank["candidates"]]
    blank["steps_named"] = _steps_named(plan["steps"], read, named_work.project_key(root))
    gate, ungated = (gating or read_gate)(root)
    # The question is built whatever arm is taken: where the start takes an item and the gate
    # then stops every one it may take, this is the question it puts.
    question = question_for(plan, free, name, gate, ungated or UNGATED,
                            read_yielding(root) if gating is None else (), done,
                            read, named_work.project_key(root), values=values, released=shipped,
                            ordered=candidates, home=home, unfinishable=unfinishable)
    blank["question"] = question
    confined_to: Optional[str] = None
    dropped_lines = [f"Candidate {name(one['item'])} is not offered: {one['why']}."
                     for one in blank["dropped"]]
    place, named_here, valued = current_step(plan["steps"], values, candidates, done, shipped)
    if free is not None:
        blank["fall_through"] = list(free)
        blank["fall_through_from"] = "the ordering's free candidates, in its order"
    else:
        blank["fall_through"], blank["fall_through_from"] = grouping_pool(
            root, valued[0] if place is not None and len(valued) == 1 else None, values,
            members or read_members, claims or read_claims, shipped, current,
            None if members is not None else _members_in)
    passed_over: list[str] = []
    if place is not None and len(valued) > 1 and not named_here:
        # A step naming two values -- *leave 0.2.0 for 0.3.0* -- has not said which one is the work.
        passed_over.append(f"Step {place} names {', '.join(valued)}, more than one value, so it "
                           "has not chosen the work and the question is put.")
    elif place is not None and valued and not named_here and free is not None:
        value = valued[0]
        listed, listed_why = (members or read_members)(root, value)
        takeable, routed = grouping_take(free, value, listed)
        passed_over = [f"Candidate {name(one['item'])} is not taken: {one['why']}."
                       for one in routed]
        why_not = {_bare(one["item"]): one["why"] for one in [*blank["dropped"], *routed]}
        if gate is not None:
            # ⛔ The readiness list the question is gated by gates what is taken too: an item it
            # would stop -- a label keeping it for the person, a blocker -- is never taken here.
            admitted: list[str] = []
            for one in takeable:
                stops, unread_gate = _stops(gate, one, name)
                if stops or unread_gate:
                    stop = f"the readiness list would stop it ({'; '.join(stops) or unread_gate})"
                    passed_over.append(f"Candidate {name(one)} is not taken: {stop}.")
                    why_not[_bare(one)] = stop
                else:
                    admitted.append(one)
            takeable = admitted
        # ⛔ With no item of the value left to take, the question stays inside the value: an item
        # of a later value -- the next milestone -- is reached only by the person naming it
        # or retiring the plan (§ 12). Each open item of the value is named with what keeps it from
        # being taken.
        offered = {_bare(one) for one in candidates or []}
        for one in takeable:
            why_not[_bare(one)] = "the readiness list stopped it when the start came to claim it"
        items: list[tuple[str, str]] = []
        if listed is None:
            heading = f"Step {place} names {value}, and its items could not be read ({listed_why})."
        else:
            for one in [member["item"] for member in listed if member["open"]]:
                why_it = why_not.get(_bare(one))
                if why_it is None and gate is not None:
                    # An item the ordering leaves out is read through the same gate, so a blocker
                    # is named as the blocker rather than as the ordering's silence.
                    stops, unread_gate = _stops(gate, one, name)
                    if stops or unread_gate:
                        why_it = ("the readiness list would stop it "
                                  f"({'; '.join(stops) or unread_gate})")
                        passed_over.append(f"Candidate {name(one)} is not taken: {why_it}.")
                if why_it is None:
                    why_it = "held" if _bare(one) in offered else "the ordering does not offer it"
                items.append((one, why_it))
            heading = (f"Step {place} names {value}, and none of its items can be taken:" if items
                       else f"Step {place} names {value}, which holds no open item.")
        question = question_for(plan, free, name, gate, ungated or UNGATED,
                                read_yielding(root) if gating is None else (), done,
                                read, named_work.project_key(root), held=(heading, items),
                                values=values, released=shipped, ordered=candidates, home=home)
        confined_to = value
        blank["question"] = question
        take = takeable[0] if takeable else None
        # ⛔ Inside the value: a pick refused here falls through to the next item of the value the
        # gate admits, never to the ordering's next item outside it (§ 12).
        blank["fall_through"] = list(takeable)
        blank["fall_through_from"] = (f"the free candidates the ordering offers in {value} that "
                                      "the readiness list admits")
        if take is not None:
            since = plan_since(plan)
            landed = (landing or read_landing(root))(value, since[0])
            if landed_since(landed, since[0]):
                # ⛔ Stated before the latest landing where the value's work lands, or either
                # side unread: the step has not answered which work by itself, so the person is
                # asked whether the plan still stands before any claim (§ 12, § 24).
                blank.update({"case": STALE, "exit": ASKS, "take": take, "take_step": place,
                              "takeable": takeable})
                blank["question"] = stale_question(
                    plan, where, place, value, take, since, landed, name,
                    home, read, named_work.project_key(root))
                why = (f"`stated` ({since[1]}) is not a time with its zone" if since[0] is None
                       else f"the landing went unread ({landed['why']})" if landed["why"]
                       else f"`{landed['branch']}` moved at {landed['at']}, after {since[1]}")
                blank["report"] = [
                    f"A plan the person stated {plan['stated']} is recorded {where}. Its step "
                    f"{place} names {value}, and {why}, so the start asks whether the plan still "
                    f"stands before it takes {name(take)} ({CITATION}).",
                    *dropped_lines, *passed_over,
                ]
                return blank
            blank.update({"case": TAKES, "exit": GOES_ON, "take": take, "take_step": place,
                          "takeable": takeable})
            blank["report"] = [
                f"A plan the person stated {plan['stated']} is recorded {where}. Its step "
                f"{place} reads \"{plan['steps'][place - 1]}\", which names {value}, so the start "
                f"takes {name(take)}, the first free candidate the ordering offers in {value}, "
                f"without a question ({CITATION}). Where the gate stops it, the next of "
                f"{'; '.join(name(one) for one in takeable[1:]) or 'none'} is tried, and with "
                f"none left the question carried here is put, offering no item outside {value}.",
                *dropped_lines, *passed_over,
            ]
            return blank
        passed_over.append(
            f"Step {place} names {value}, and no free candidate of the ordering is in it"
            + ("" if listed is not None else f" that could be read ({listed_why})")
            + f", so the question is put. It offers no item outside {value}: a later value is "
            "reached only by an item the person names, or by retiring the plan.")
    blank["case"] = RECORDED
    blank["exit"] = ASKS
    said = [
        f"A plan the person stated {plan['stated']} is recorded {where} "
        f"({len(plan['steps'])} step(s)). The start shows it, its date and the ordering's "
        "candidates, and puts the question below before any claim. ⛔ Whether the ordering's "
        f"candidate serves the plan is the person's call ({CITATION})."
    ] if confined_to is None else [
        f"A plan the person stated {plan['stated']} is recorded {where} "
        f"({len(plan['steps'])} step(s)). The start shows it and each open item of "
        f"{confined_to} with what keeps it from being taken, and puts the question below before "
        f"any claim, offering no item outside {confined_to} ({CITATION})."
    ]
    if candidates is None:
        said.append(f"The ordering was not read: {why}. The question offers no candidate of it.")
    said.extend(dropped_lines)
    said.extend(passed_over)
    if question["finished"]:
        said.append("Finished, so passed over and offered to nobody: "
                    + "; ".join(question["finished"]) + ".")
    if question["passed_over"]:
        said.append("Passed over before the candidate offered, by the readiness list or as "
                    "already done: "
                    + "; ".join(question["passed_over"]) + ".")
    if question["offered_cut"]:
        import load  # noqa: PLC0415 -- the walk's own bound, stated once
        said.append(f"None of the first {load.CANDIDATES_READ} candidates asked is one the "
                    "readiness list admits and the rest were not asked, so the question offers "
                    "none of them.")
    elif candidates and question["offered_item"] is None and confined_to is None:
        said.append("No candidate of the ordering is one the readiness list admits and that is "
                    "not done, so the question offers none of them.")
    if question["offered_unchecked"]:
        said.append(f"The candidate offered was not gated: {question['offered_unchecked']}.")
    if question["recommended_stopped"]:
        said.append("The plan's item is not recommended: the readiness list would stop it ("
                    + "; ".join(question["recommended_stopped"]) + ").")
    if question["named_not_offered"]:
        said.append(
            "The plan names " + ", ".join(name(one) for one in question["named_not_offered"])
            + ", which the ordering does not offer free, so none of them is recommended: each "
            "is a change, an item claimed or not takeable now, or no item at all."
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


# When every planted plan was stated, and a landing before it and one after it.
PLANTED_STATED = "2026-12-14T20:14:48.465Z"
_BEFORE = "2026-12-14T19:00:00+00:00"
_AFTER = "2026-12-18T21:50:08+04:00"


def _landed(at: Optional[str], why: Optional[str] = None, asked: Optional[list[str]] = None,
            count: Optional[int] = 0) -> Lander:
    """A landing on `origin/main` at `at`, or one unread with `why`, noting each value asked."""
    def lander(value: str, since: Optional[datetime.datetime]) -> Landing:
        if asked is not None:
            asked.append(value)
        if why is not None:
            return {"branch": "origin/main", "at": None, "count": None, "why": why}
        return {"branch": "origin/main", "at": at, "count": count, "why": None}
    return lander


def _plan(*steps: str) -> save.Plan:
    return {"steps": list(steps), "stated": PLANTED_STATED, "recorded": "", "branch": "",
            "replaced": None}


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
    question = got["question"]
    # ⛔ The payload the question tool is handed is held alone, as the hook reads it: the report
    # and `steps_named` titling a step's item do not title it in the question.
    payload = "\n".join([question["question"], *(one["label"] for one in question["options"])]
                        ) if question is not None else ""
    return (question is not None and named_work.bare(shown) == []
            and named_work.bare(payload) == []
            and all(named_work.bare(line) == [] for line in lines)
            and '#12 "Read the plan first"' in shown and '#13 "Name work by title"' in shown
            and f"#77 ({named_work.UNREAD}: planted: the tracker said no)" in shown)


def _real(root: str, named: Optional[str], reader: Optional[Reader],
          orderer: Optional[Orderer]) -> Decision:
    return decide(root, named, reader, orderer, _titles)


# The plan arms over claims and a grouping: a decider handed every reader it reads.
Full = Callable[[Reader, Orderer, Claims, Grouper, Members], Decision]


def _full_real(reader: Reader, orderer: Orderer, claims: Claims, grouper: Grouper,
               members: Members) -> Decision:
    return decide("/nowhere", None, reader, orderer, titles=_titles, claims=claims,
                  grouper=grouper, members=members, landing=_landed(_BEFORE))


def _recorded(*steps: str) -> Reader:
    def reader(root: str) -> save.PlanReading:
        return {"path": "/planted/plan.json", "plan": _plan(*steps), "stated_on": "main",
                "from_checkout": False, "unestablished": None}
    return reader


def _claims(held: dict[str, str]) -> Claims:
    """Each candidate free but those `held` names, each with the ref that holds it."""
    def claims(root: str, candidates: list[str]) -> ClaimReading:
        return {one: ((HELD, f"claimed by `{held[one]}`") if one in held else (FREE, "free"))
                for one in candidates}
    return claims


def _grouping(*values: str) -> Grouper:
    return lambda root: {"values": list(values), "why": "read"}


def _members(by_value: dict[str, list[Member]], asked: Optional[list[str]] = None) -> Members:
    def members(root: str, value: str) -> tuple[Optional[list[Member]], str]:
        if asked is not None:
            asked.append(value)
        return by_value.get(value, []), "read"
    return members


def _in(*items: str, routed: tuple[str, ...] = (), mine: tuple[str, ...] = ()) -> list[Member]:
    return [{"item": one, "open": True, "routed": "planted-carrier" if one in routed else None,
             "mine": one in mine} for one in items]


def _holds_offered_enters(decider: Full, stale: "StaleDecider") -> bool:
    """An item the question offers enters auto-picked, falling through; a typed one is named.

    The defect measured on 2026-12-18 (#771): the person accepted the plan's next item, its take
    was refused by a sibling claiming it in the same second, and the start stopped and asked
    instead of taking the next candidate.
    """
    got = decider(_recorded("then #5"), _ordering_of(["5", "12", "30"]),
                  _claims({"30": "feature/30-x"}), _grouping(), _members({}))
    question = got["question"]
    if question is None:
        return False
    by_claim = {one["claims"]: one for one in question["options"] if one["claims"]}
    typed = [one for one in question["options"] if one["label"] == PERSON_NAMES]
    rest = [one for one in question["options"]
            if not one["claims"] and one["label"] != PERSON_NAMES]
    held_stale = stale(_recorded(_STEP, "cut 0.2.0 and switch to 0.3.0"), _landed(_AFTER))
    stands = (held_stale["question"] or {"options": []})["options"]
    stale_typed = [one for one in stands if one["label"] == PERSON_NAMES]
    return (
        set(by_claim) == {"5"}
        and by_claim["5"].get("enters") == AUTO_PICKED and by_claim["5"].get("then") == ["12"]
        and len(typed) == 1 and typed[0].get("enters") == NAMED_PICK and "then" not in typed[0]
        and bool(rest) and all("enters" not in one and "then" not in one for one in rest)
        and got["fall_through"] == ["5", "12"]
        # The value arm: the pick is the value's, and a refusal stays inside the value.
        and held_stale["case"] == STALE and bool(stands)
        and stands[0].get("enters") == AUTO_PICKED and stands[0].get("then") == []
        and held_stale["fall_through"] == ["12"]
        and len(stale_typed) == 1 and stale_typed[0].get("enters") == NAMED_PICK
    )


def _holds_current_grouping(reading: Callable[[Mapping[str, Mapping[str, object]],
                                                 Optional[str]], tuple[Optional[str], str]]
                            ) -> bool:
    """The grouping a current value is read in: the record's, the only one, or the one marked.

    A project keeping a sprint the tracker marks current and a fix version it does not, and no
    ordering record, reads the sprint; two marked, or none, choose neither.
    """
    sprint = {"current": "discoverable"}
    version = {"current": "stated"}
    return (
        reading({"sprint": sprint, "fix_version": version}, None)[0] == "sprint"
        and reading({"sprint": sprint, "fix_version": version}, "fix_version")[0] == "fix_version"
        and reading({"grouping": version}, None)[0] == "grouping"
        and reading({"a": sprint, "b": sprint}, None)[0] is None
        and reading({"a": version, "b": version}, None)[0] is None
        and reading({}, None)[0] is None
    )


# A start over a plan with the ordering unread, handed the members and the project's values.
Unordered = Callable[[Grouper, Members, Claims, Current], Decision]


def _unordered_real(grouper: Grouper, members: Members, claims: Claims,
                    current: Current) -> Decision:
    return decide("/nowhere", None, _recorded("take #7 next"), _ordering_of(None),
                  titles=_titles, claims=claims, grouper=grouper, members=members,
                  released=lambda value: "reads released" if value == "0.1.0" else None,
                  landing=_landed(_BEFORE), current=current)


def _holds_unordered_pool(decider: Unordered) -> bool:
    """With no ordering, a refused pick falls through to the current value's free open items.

    The person's own first, a routed or claimed one never, and a released value passed over;
    with no record naming a value, the project's own current value is read.
    """
    members = _members({"0.2.0": [*_in("3", "8", "7", "9", mine=("8", "9")),
                                  *_in("4", routed=("4",))],
                        "0.1.0": _in("1"), "V1": _in("2", "6", mine=("6",))})
    claims = _claims({"9": "feature/9-x"})
    got = decider(_grouping("0.1.0", "0.2.0"), members, claims,
                  lambda _root: ([], "planted", None))
    question = got["question"]
    picked = [one for one in (question or {"options": []})["options"] if one["claims"] == "7"]
    by_project = decider(_grouping(), members, claims, lambda _root: (["V1"], "read", None))
    none_left = decider(_grouping("0.2.0"), _members({"0.2.0": _in("7")}), _claims({}),
                        lambda _root: ([], "planted", None))
    none_picked = [one for one in (none_left["question"] or {"options": []})["options"]
                   if one["claims"] == "7"]
    return (
        got["fall_through"] == ["8", "3", "7"]
        and len(picked) == 1 and picked[0].get("enters") == AUTO_PICKED
        and picked[0].get("then") == ["8", "3"]
        and "0.2.0" in got["fall_through_from"]
        and by_project["fall_through"] == ["6", "2"]
        # Only once nothing else is claimable does a refused pick ask for an item by number.
        and len(none_picked) == 1 and none_picked[0].get("then") == []
    )


def _holds_claimed_dropped(decider: Full) -> bool:
    """A claimed candidate is offered by no answer, recommended by none, and named with its ref."""
    got = decider(_recorded("then #5"), _ordering_of(["5", "12"]), _claims({"5": "feature/5-x"}),
                  _grouping(), _members({}))
    question = got["question"]
    return (
        question is not None and got["exit"] == ASKS
        and not any(one["claims"] == "5" for one in question["options"])
        and question["recommended_item"] is None
        and any(one["claims"] == "12" for one in question["options"])
        and [one["item"] for one in got["dropped"]] == ["5"]
        and any("feature/5-x" in line for line in got["report"])
    )


def _holds_grouping_takes(decider: Full) -> bool:
    """A current step naming a grouping takes its first free candidate, asking nothing."""
    step = "now let's wait while claude works on 0.2.0."
    got = decider(_recorded(step, "cut 0.2.0 and switch to 0.3.0"),
                  _ordering_of(["5", "30", "12"]), _claims({"5": "feature/5-x"}),
                  _grouping("0.2.0", "0.3.0"), _members({"0.2.0": _in("5", "12")}))
    question = got["question"]
    return (got["case"] == TAKES and got["exit"] == GOES_ON and got["take"] == "12"
            and got["take_step"] == 1 and any(step in line for line in got["report"])
            # The question is carried for the gate stopping every item it may take, never put,
            # and it stays inside the value: "30" is in no value the step names.
            and question is not None and _confined(question))


def _confined(question: Question) -> bool:
    """Nothing is offered to claim: only an item the person names, other work, or retiring."""
    return [one["label"] for one in question["options"]] == [
        "Take an item the person names", "Do other work the plan names; nothing is claimed",
        "Retire the plan: the start goes on as if it were not recorded",
    ] and not any(one["claims"] for one in question["options"])


def _holds_value_confined(decider: Full) -> bool:
    """A step naming 0.2.0 with its one item claimed offers nothing of 0.3.0, as on 2026-12-18."""
    got = decider(_recorded("now let's wait while claude works on 0.2.0.", "then land #5",
                            "cut 0.2.0 and switch to 0.3.0", "then start #13"),
                  _ordering_of(["5", "12"]), _claims({"5": "feature/5-x"}),
                  _grouping("0.2.0", "0.3.0"),
                  _members({"0.2.0": _in("5"), "0.3.0": _in("12", "13")}))
    question = got["question"]
    text = "" if question is None else question["question"]
    said = "\n".join(got["report"])
    return (got["case"] == RECORDED and got["exit"] == ASKS and got["take"] is None
            and question is not None and _confined(question)
            and question["offered_item"] is None and question["recommended_item"] is None
            and "ordering's first candidate" not in text
            and '- #5 "Pace the waits": claimed by `feature/5-x`' in text
            # Titled once (§ 8): the step naming #5 points at the line listing it.
            and text.count("Pace the waits") == 1 and "then land #5 (listed below)" in text
            and text.rstrip().endswith("Which work does this start take?")
            and '#5 "Pace the waits" is not offered: claimed by `feature/5-x`' in said
            and "serves the plan" not in said
            and any("no item outside 0.2.0" in line for line in got["report"]))


def _holds_value_names_stops(gating: Gating) -> bool:
    """An item of the value the ordering leaves out is named with the stop the gate reads."""
    got = decide("/nowhere", None, _recorded("work 0.2.0"), _ordering_of(["5", "12"]),
                 titles=_titles, gating=gating, claims=_claims({"5": "feature/5-x"}),
                 grouper=_grouping("0.2.0", "0.3.0"),
                 members=_members({"0.2.0": _in("5", "13"), "0.3.0": _in("12")}),
                 landing=_landed(_BEFORE))
    question = got["question"]
    stop = 'the readiness list would stop it (blocked by #5 "Pace the waits")'
    return (question is not None and _confined(question)
            and f'- #13 "Name work by title": {stop}' in question["question"]
            and f'#13 "Name work by title" is not taken: {stop}' in "\n".join(got["report"]))


def _holds_take_gated(gating: Optional[Gating]) -> bool:
    """An item the readiness list would stop is never taken, and is named; the next one is."""
    got = decide("/nowhere", None, _recorded("work 0.2.0"), _ordering_of(["65", "78"]),
                 titles=_titles, gating=gating, claims=_claims({}), grouper=_grouping("0.2.0"),
                 members=_members({"0.2.0": _in("65", "78")}),
                 landing=_landed(_BEFORE))
    return got["take"] == "78" and any("hands-on" in line for line in got["report"])


def _holds_step_chooses(decider: Full) -> bool:
    """A token that is no item never makes a step current, and a step naming two values asks."""
    token = decider(_recorded("fix the " + "UTF" + "-8 export", "then work 0.2.0"),
                    _ordering_of(["12"]), _claims({}), _grouping("0.2.0"),
                    _members({"0.2.0": _in("12", "13")}))
    two = decider(_recorded("leave 0.2.0 and switch to 0.3.0"), _ordering_of(["12", "40"]),
                  _claims({}), _grouping("0.2.0", "0.3.0"),
                  _members({"0.2.0": _in("12"), "0.3.0": _in("40")}))
    fallback = decider(_recorded("work 0.2.0"), _ordering_of(["12", "13"]), _claims({}),
                       _grouping("0.2.0"), _members({"0.2.0": _in("12", "13")}))
    return (token["take"] == "12" and token["take_step"] == 2
            and two["take"] is None and two["exit"] == ASKS
            and fallback["takeable"] == ["12", "13"]
            and any("#13 \"Name work by title\"" in line for line in fallback["report"]))


def _holds_routed_not_taken(decider: Full) -> bool:
    """An item a route takes away is never taken by the grouping arm, and is named."""
    some = decider(_recorded("work 0.2.0"), _ordering_of(["12", "13"]), _claims({}),
                   _grouping("0.2.0"), _members({"0.2.0": _in("12", "13", routed=("12",))}))
    every = decider(_recorded("work 0.2.0"), _ordering_of(["12"]), _claims({}),
                    _grouping("0.2.0"), _members({"0.2.0": _in("12", routed=("12",))}))
    return (some["take"] == "13" and any("planted-carrier" in line for line in some["report"])
            and every["take"] is None and every["exit"] == ASKS)


def _holds_nothing_named(decider: Full) -> bool:
    """A plan naming neither an item nor a grouping value puts the question, unchanged."""
    asked: list[str] = []
    got = decider(_recorded("upkeep", "then the release"), _ordering_of(["5"]), _claims({}),
                  _grouping("0.2.0"), _members({"0.2.0": _in("5")}, asked))
    question = got["question"]
    return (got["case"] == RECORDED and got["exit"] == ASKS and got["take"] is None
            and question is not None and question["options"][0]["claims"] == "5" and not asked)


# The value arm over a plan and a landing: a decider handed both.
StaleDecider = Callable[[Reader, Lander], Decision]
_STEP = "now let's wait while claude works on 0.2.0."


def _recorded_at(stated: str, *steps: str, confirmed: Optional[str] = None) -> Reader:
    def reader(root: str) -> save.PlanReading:
        plan = _plan(*steps)
        plan["stated"] = stated
        if confirmed is not None:
            plan["confirmed"] = {"said": confirmed, "recorded": confirmed}
        return {"path": "/planted/plan.json", "plan": plan, "stated_on": "main",
                "from_checkout": False, "unestablished": None}
    return reader


def _stale_real(reader: Reader, landing: Lander, root: str = "/nowhere") -> Decision:
    """The value arm with 0.2.0 holding #5 (claimed) and #12, and #30 in 0.3.0."""
    return decide(root, None, reader, _ordering_of(["5", "30", "12"]), titles=_titles,
                  claims=_claims({"5": "feature/5-x"}), grouper=_grouping("0.2.0", "0.3.0"),
                  members=_members({"0.2.0": _in("5", "12"), "0.3.0": _in("30")}),
                  landing=landing)


def _holds_stale(decider: StaleDecider) -> bool:
    """A plan stated before a landing on its value's branch asks whether it still stands.

    The defect measured on 2026-12-18: a start took a 0.2.0 item off a four-day-old plan's step
    with 57 changes landed since, asking nothing.
    """
    got = decider(_recorded(_STEP, "cut 0.2.0 and switch to 0.3.0"), _landed(_AFTER, count=57))
    question = got["question"]
    if question is None or got["case"] != STALE:
        return False
    lines = question["question"].split("\n")
    options = question["options"]
    labels = [one["label"] for one in options]
    return (
        got["exit"] == ASKS and got["take"] == "12" and got["take_step"] == 1
        and lines[-1] == f"Does the plan stated {PLANTED_STATED} still stand?" and lines[-2] == ""
        and f"1. {_STEP}" in lines
        and "Step 1 names 0.2.0. 57 change(s) have landed on `origin/main` since it was stated, "
            f"the latest at {_AFTER}." in lines
        and len(options) == 3
        and labels[0].startswith('It stands: take #12 "Read the plan first"')
        and options[0]["claims"] == "12" and "confirm-plan" in options[0].get("records", "")
        and labels[1].startswith("Retire the plan") and options[1]["claims"] is None
        and "retire-plan" in options[1].get("records", "")
        and labels[2] == "Take an item the person names" and options[2]["claims"] is None
        and "#30" not in question["question"]
        and named_work.bare("\n".join([question["question"], *labels])) == []
        and any("asks whether the plan still stands" in line for line in got["report"])
    )


def _holds_fresh(decider: StaleDecider) -> bool:
    """A plan stated after the latest landing takes off its value step, asking nothing."""
    got = decider(_recorded(_STEP, "cut 0.2.0 and switch to 0.3.0"), _landed(_BEFORE))
    return got["case"] == TAKES and got["exit"] == GOES_ON and got["take"] == "12"


def _holds_unread_stale(decider: StaleDecider) -> bool:
    """A `stated` with no zone, and a landing whose read failed, each ask, naming what is unread."""
    unzoned = decider(_recorded_at("2026-12-14 20:14", _STEP), _landed(_BEFORE))
    failed = decider(_recorded(_STEP), _landed(None, "planted: the fetch failed"))
    return (unzoned["case"] == STALE and unzoned["exit"] == ASKS
            and any("is not a time with its zone" in line for line in unzoned["report"])
            and failed["case"] == STALE and failed["exit"] == ASKS
            and any("planted: the fetch failed" in line for line in failed["report"]))


def _holds_confirmed(decider: StaleDecider) -> bool:
    """A confirmation after the landing takes, over an unzoned `stated` too; a landing after it asks
    again, counting from the confirmation."""
    said = "2026-12-19T10:00:00+00:00"
    over = decider(_recorded_at(PLANTED_STATED, _STEP, confirmed=said), _landed(_AFTER))
    later = decider(_recorded_at(PLANTED_STATED, _STEP, confirmed=said),
                    _landed("2026-12-19T12:00:00+00:00"))
    unzoned = decider(_recorded_at("2026-12-14", _STEP, confirmed=said), _landed(_AFTER))
    later_asked = later["question"]
    return (over["case"] == TAKES and later["case"] == STALE and unzoned["case"] == TAKES
            and later_asked is not None
            and "since the person said it stands" in later_asked["question"])


def _commit_at(where: str, when: str, message: str) -> None:
    """An empty commit whose author and committer times are `when`."""
    subprocess.run(["git", "-C", where, "-c", "user.email=t", "-c", "user.name=T", "commit",
                    "--quiet", "--allow-empty", "-m", message], check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when})


def _landing_world(tmp: str, *, absent_default: bool) -> tuple[str, str, str]:
    """(a bare remote, a clone standing for the main checkout, a second clone that pushes).

    Both clones carry the shipped GitHub example as their configuration, whose grouping states
    `ref_prefix: "release/"`; `absent_default` adds `ref_absent: "default"` to it.
    """
    origin = os.path.join(tmp, "origin.git")
    subprocess.run(["git", "init", "--quiet", "--bare", "--initial-branch=main", origin],
                   check=True, capture_output=True)
    seed = os.path.join(tmp, "seed")
    subprocess.run(["git", "init", "--quiet", "--initial-branch=main", seed], check=True,
                   capture_output=True)
    _commit_at(seed, _BEFORE, "root, before the plan")
    _git(seed, "push", "--quiet", origin, "main")
    one, two = os.path.join(tmp, "one"), os.path.join(tmp, "two")
    example = (HERE.parent / "config" / "examples" / "github-issues.yaml").read_text()
    prefixed = '    ref_prefix: "release/"\n'
    if prefixed not in example:
        raise AssertionError("the shipped example no longer states the grouping's ref_prefix")
    if absent_default:
        example = example.replace(prefixed, prefixed + '    ref_absent: "default"\n')
    for clone in (one, two):
        subprocess.run(["git", "clone", "--quiet", origin, clone], check=True,
                       capture_output=True)
        os.makedirs(os.path.join(clone, ".claude"))
        Path(clone, ".claude", "mjolnir.yaml").write_text(example)
    return origin, one, two


SpentDecider = Callable[[Reader, Finished], Decision]


def _spent_real(reader: Reader, finished: Finished) -> Decision:
    return decide("/nowhere", None, reader, _ordering_of(["5"]), titles=_titles,
                  gating=lambda _root: (_gate_done, ""), claims=_claims({}),
                  grouper=_grouping("0.2.0"), members=_members({}), finished=finished)


def _holds_spent(decider: SpentDecider) -> bool:
    """A plan whose every work step is finished reads as no plan, said spent; no other does.

    § 24 → A spent plan: measured on 2026-12-18 (issue 768), a plan carried out in full stopped
    every later start with nothing named on a question offering no claim for it.
    """
    both = decider(_recorded("finish #1", "then #2"), _finished({"1": "Done", "2": "Done"}))
    said = "\n".join(both["report"])
    if not (both["case"] == NO_PLAN and both["exit"] == GOES_ON and both["question"] is None
            and both["take"] is None and "is spent" in said and f"stated {PLANTED_STATED}," in said
            and "#1" in said and "#2" in said and said.count("in `Done`") == 2):
        return False
    shapes: list[tuple[tuple[str, ...], dict[str, str], bool]] = [
        (("finish #1", "then #2"), {"1": "Done"}, False),
        (("finish #1", "then the release"), {"1": "Done"}, False),
        (("wait for the run", "then #1"), {"1": "Done"}, True),
        (("finish #1", "then 0.2.0"), {"1": "Done"}, False),
        (("upkeep", "then the release"), {}, False),
    ]
    return (all((decider(_recorded(*steps), _finished(done))["case"] == NO_PLAN) is reads_spent
                for steps, done, reads_spent in shapes)
            and spent(["work 0.2.0", "then #1"], None, _finished({"1": "Done"})) is None
            and spent(["work 0.2.0", "then #1"], [], _finished({"1": "Done"})) is not None)


SpentReading = Callable[[list[str], list[str], Optional[Finished]],
                        Optional[list[tuple[str, str]]]]


def _never_spent(steps: list[str], values: list[str], finished: Optional[Finished],
                 released: Optional[Released] = None) -> Optional[list[tuple[str, str]]]:
    """The planted violation's reading: no plan is ever spent."""
    return None


def _kept_current(reader: Reader, finished: Finished) -> Decision:
    """The planted violation: a reading that keeps a spent plan current."""
    module = sys.modules[__name__]
    held: SpentReading = spent
    setattr(module, "spent", _never_spent)  # noqa: B010 -- the planted reading, put back below
    try:
        return _spent_real(reader, finished)
    finally:
        setattr(module, "spent", held)  # noqa: B010


# A plan whose step 2 names an item already done, as measured on 2026-12-16 (issue 745).
_DONE_PLAN = ("before all, test basic functions locally", "complete #12",
              "then deploy staging", "then smoke both")

DoneQuestioner = Callable[[save.Plan, Optional[list[str]], Optional[Finished]], Question]


def _finished(done: Mapping[str, str]) -> Finished:
    """A tracker placing each item in `done` at its terminal role, under the status word given."""
    return lambda identifier: done.get(_bare(identifier))


def _gate_done(item: str) -> tuple[list[str], list[str], Optional[str]]:
    """The restoring role's gate as it reads a done item and one in progress: both `already in`."""
    return {"12": (["already in `Done`"], [], None),
            "67": (["already in `In Progress`"], [], None)}.get(item, ([], [], None))


def _done_question(plan: save.Plan, candidates: Optional[list[str]],
                   finished: Optional[Finished]) -> Question:
    return question_for(plan, candidates, None, _gate_done, finished=finished)


def _holds_laid_out(question: DoneQuestioner) -> bool:
    """The question is in lines: each step numbered, a done step its own line, the ask last alone.

    § 8, a question laid out in lines: the measured question ran the plan, the items and the ask
    into one paragraph, the ask buried at its end.
    """
    got = question(_plan(*_DONE_PLAN), None, _finished({"12": "Done"}))["question"]
    lines = got.split("\n")
    return (lines[-1] == "Which work does this start take?" and lines[-2] == ""
            and all(f"{place}. {step}" in lines
                    for place, step in enumerate(_DONE_PLAN, start=1))
            and any(line.startswith("Of these, step 2 is done") for line in lines))


HeldQuestioner = Callable[[save.Plan, tuple[str, Sequence[tuple[str, str]]]], Question]

_HELD_HEADING = "Step 1 names 0.9.0, and none of its items can be taken:"


def _held_question(plan: save.Plan, held: tuple[str, Sequence[tuple[str, str]]]) -> Question:
    return question_for(plan, [], None, _gate_done, held=held)


def _holds_grouped(question: HeldQuestioner) -> bool:
    """The plan's steps and a step's held items are two groups: the heading labels its items once,
    each a list item under it, and a blank line sets it apart from the steps (§ 8, grouped).

    Measured on this toolkit: a start ran its plan, a held item and two blocked ones into one run,
    no group set apart from the next.
    """
    held = (_HELD_HEADING, [("5", "held"), ("6", "the ordering does not offer it")])
    lines = question(_plan("work 0.9.0"), held)["question"].split("\n")
    if _HELD_HEADING not in lines:
        return False
    at = lines.index(_HELD_HEADING)
    members = lines[at + 1:at + 3]
    return (lines[at - 1] == "" and len(members) == 2
            and members[0].startswith("- #5") and members[0].endswith(": held")
            and members[1].startswith("- #6")
            and members[1].endswith(": the ordering does not offer it")
            and sum(_HELD_HEADING in line for line in lines) == 1
            and lines[-1] == "Which work does this start take?" and lines[-2] == "")


Held = Optional[tuple[str, Sequence[tuple[str, str]]]]
# An arm of `question_for`: the plan, the ordering's candidates, the value it is confined to.
ArmQuestioner = Callable[[save.Plan, Optional[list[str]], Held], Question]


def _arm_question(plan: save.Plan, candidates: Optional[list[str]], held: Held) -> Question:
    return question_for(plan, candidates, None, _gate, held=held)


def _retiring(question: Question) -> list[Option]:
    """The options of a question whose command retires the plan."""
    return [one for one in question["options"] if "retire-plan" in one.get("records", "")]


def _holds_retire_offered(question: ArmQuestioner) -> bool:
    """Every arm offers retiring the plan, last, within the four options the question tool takes.

    Where two items are offered, taking an item the person names is left to the tool's free-text
    answer, and the question says so; an item typed in enters as named either way.
    """
    held: Held = (_HELD_HEADING, [("5", "held")])
    arms: list[tuple[save.Plan, Optional[list[str]], Held, list[str]]] = [
        (_plan("then #12"), ["12", "5"], None, ["12"]),
        (_plan("then #12"), ["5", "12"], None, ["12", "5"]),
        (_plan("then #65"), ["65", "78"], None, ["65", "78"]),
        (_plan("then #12"), None, None, ["12"]),
        (_plan("upkeep"), ["5"], None, ["5"]),
        (_plan("upkeep"), [], None, []),
        (_plan("work 0.9.0", "then #12"), ["12"], held, []),
    ]
    for plan, candidates, confined, claims in arms:
        got = question(plan, candidates, confined)
        options, retiring = got["options"], _retiring(got)
        listed = any(one["label"] == PERSON_NAMES for one in options)
        if not (2 <= len(options) <= 4 and len(retiring) == 1 and options[-1] is retiring[0]
                and retiring[0]["claims"] is None and not retiring[0]["recommended"]
                and [one["claims"] for one in options if one["claims"]] == claims
                and any("nothing is claimed" in one["label"] for one in options)
                and listed is (len(claims) < 2)
                and ("typing its identifier" in got["question"]) is not listed
                and got.get("typed_enters") == NAMED_PICK):
            return False
    return True


def _holds_yielding_once(question: Question) -> bool:
    """An item a yielding label holds, named by the plan and first in the order: one answer."""
    claimed = [one for one in question["options"] if one["claims"]]
    return (len(claimed) == 1 and claimed[0]["claims"] == "65" and not claimed[0]["recommended"]
            and "yields only where" in claimed[0]["label"]
            and any(one["label"] == PERSON_NAMES for one in question["options"])
            and len(_retiring(question)) == 1)


def _holds_unfinishable_said(decider: Full) -> bool:
    """A plan naming no work says no reading can finish it; one naming any, or unread, does not."""
    cases: list[tuple[tuple[str, ...], Grouper, bool]] = [
        (("upkeep", "then the release"), _grouping("0.2.0"), True),
        (("upkeep",), lambda _root: {"values": [], "why": NO_GROUPING}, True),
        (("upkeep", "then #99"), _grouping("0.2.0"), False),
        # Named in words, as the question titles it, which `identifiers_in` does not read.
        (("finish issue 5",), _grouping("0.2.0"), False),
        (("work 0.2.0",), _grouping("0.2.0"), False),
        # Two values put the general question, where one puts the confined one.
        (("leave 0.2.0 for 0.3.0",), _grouping("0.2.0", "0.3.0"), False),
        (("upkeep",), lambda _root: {"values": [], "why": "planted: unread"}, False),
    ]
    for steps, grouper, wanted in cases:
        got = decider(_recorded(*steps), _ordering_of(["5"]), _claims({}), grouper, _members({}))
        question = got["question"]
        if question is None or got["exit"] != ASKS or len(_retiring(question)) != 1 \
                or ("no reading can finish this plan" in question["question"]) is not wanted:
            return False
    return True


# A start over the plan the store holds, asked from one root.
StoreDecider = Callable[[str], Decision]


def _store_real(root: str) -> Decision:
    return decide(root, None, None, _ordering_of(["5"]), titles=_titles,
                  gating=lambda _root: (None, "planted: no list read"), claims=_claims({}),
                  grouper=_grouping("0.2.0"), members=_members({}), finished=_finished({}),
                  released=lambda _value: None)


def _holds_retired(decider: StoreDecider, tmp: str) -> bool:
    """A tree shown the checkout's plan retires it there, and no later start asks about it.

    The command is run as the question printed it, its two placeholders filled. Asking leaves the
    plan's file as it was.
    """
    main, side = _repository(tmp)
    save.record_plan(main, ["pause for today", "then go on with the work in flight"],
                     PLANTED_STATED, "r")
    located = Path(str(save.plan_path(main)))
    before = located.read_bytes()
    got = decider(side)
    question = got["question"]
    if question is None or got["exit"] != ASKS or located.read_bytes() != before:
        return False
    retiring = _retiring(question)
    if len(retiring) != 1 or retiring[0]["claims"] is not None:
        return False
    words = shlex.split(retiring[0].get("records", ""))
    place = words[words.index("--standing-in") + 1]
    answered = {"--said": "2026-12-22T10:00:00+00:00", "--word": "drop that plan"}
    filled = [answered.get(words[at - 1], word) for at, word in enumerate(words)]
    ran = subprocess.run([sys.executable, *filled[1:]], capture_output=True, text=True, check=False)
    after = [decider(side), decider(main)]
    # Real paths, since git prints a resolved one where the temporary directory is a link.
    return (os.path.realpath(place) == os.path.realpath(main) and ran.returncode == 0
            and all(one["case"] == NO_PLAN and one["exit"] == GOES_ON for one in after))


TitledQuestioner = Callable[[save.Plan, list[str], Finished, Titler], Question]


def _titled_question(plan: save.Plan, candidates: list[str], finished: Finished,
                     titles: Titler) -> Question:
    return question_for(plan, candidates, namer_from(titles), _gate_done, finished=finished,
                        titles=titles)


def _holds_titled_once(question: TitledQuestioner) -> bool:
    """Each item the question names carries its title once: in its option where one offers it,
    in its step otherwise, and a done step is said done without its items again (§ 8)."""
    got = question(_plan("complete #12", "then #13", "then #5"), ["13"],
                   _finished({"12": "Done"}), held_titles(_titles))
    text = got["question"]
    shown = "\n".join([text, *(one["label"] for one in got["options"])])
    return (named_work.bare(shown) == []
            and all(shown.count(f'"{_TITLES[one]}"') == 1 for one in ("12", "13", "5"))
            and "#13 (offered below)" in text)


def _holds_done_not_offered(question: DoneQuestioner, status: str = "Done") -> bool:
    """A done item is never claimed; a later open item is recommended; none left says it is done."""
    done = _finished({"12": status})
    alone = question(_plan(*_DONE_PLAN), None, done)
    later = question(_plan(*_DONE_PLAN, "then #13"), None, done)
    mixed = question(_plan("complete #12 and #13"), None, done)
    read = question(_plan(*_DONE_PLAN), ["12", "13"], done)
    labels = [one["label"] for one in alone["options"]]
    return (
        all(one["claims"] != "12" for got in (alone, later, mixed, read)
            for one in got["options"])
        and alone["recommended_item"] is None
        and not any(one["claims"] for one in alone["options"])
        and "Take an item the person names" in labels
        and any("nothing is claimed" in one for one in labels)
        and any("step 2 is done" in one and "#12" in one and f"`{status}`" in one
                for one in alone["finished"])
        and "step 2 is done" in alone["question"]
        and later["recommended_item"] == "13" and later["recommended_from_step"] == 5
        and mixed["recommended_item"] == "13" and mixed["finished"] == []
        and read["offered_item"] == "13"
    )


def _holds_liftable_offered(question: DoneQuestioner) -> bool:
    """An item in progress, not done, keeps #703's offer: marked with its stop, not recommended."""
    got = question(_plan("complete #67"), None, _finished({"12": "Done"}))
    return (any(one["claims"] == "67" and "In Progress" in one["label"] for one in got["options"])
            and got["recommended_stopped"] == ["already in `In Progress`"]
            and got["finished"] == [])


def _holds_ordering_done_passed(question: DoneQuestioner) -> bool:
    """A done candidate the gate admits is never offered; the walk goes on to the next one."""
    got = question(_plan("upkeep"), ["14", "13"], _finished({"14": "Shipped"}))
    return (got["offered_item"] == "13"
            and all(one["claims"] != "14" for one in got["options"])
            and any("#14" in one and "already done, in `Shipped`" in one
                    for one in got["passed_over"]))


class _Answered:
    """A port answer carrying an item as the tracker returned it."""

    def __init__(self, result: dict[str, str]) -> None:
        self.performed, self.failed, self.result = True, False, result


class _Terminal:
    """A tracker whose last status is `Shipped`, with a `Done` short of it (§ 4.2)."""

    ROLES = {"Shipped": True, "Done": False}

    def implements(self, operation: str, /) -> bool:
        return operation == "read_item"

    def invoke(self, operation: str, *args: object, **kwargs: object) -> _Answered:
        return _Answered({"number": str(args[0]),
                          "status": {"20": "Shipped", "21": "Done"}.get(str(args[0]), "Todo")})

    def standing(self, role: str, item: object) -> dict[str, object]:
        word = str(item.get("status")) if isinstance(item, dict) else ""
        return {"status": word, "reached": self.ROLES.get(word, False) if role == "terminal"
                else None}


def _holds_terminal_read(reader: Callable[[ItemReader], Finished]) -> bool:
    """Done is `reached` at terminal: `Shipped` is done, a `Done` short of terminal is not."""
    done = reader(_Terminal())
    return done("20") == "Shipped" and done("21") is None and done("22") is None


Stepper = Callable[[list[str], Optional[Finished]], "tuple[Optional[int], list[str], list[str]]"]


def _holds_finished_step_passed(stepper: Stepper) -> bool:
    """`current_step` passes over a step whose items are all done, and only such a step."""
    done = _finished({"12": "Done"})
    steps = ["complete #12", "then #13"]
    return (stepper(steps, done) == (2, ["13"], [])
            and stepper(steps, _finished({})) == (1, ["12"], [])
            and stepper(["complete #12 and #13"], done) == (1, ["12", "13"], [])
            and stepper(["complete #12"], done) == (None, [], []))


# A plan whose step 1 names a milestone and no item, and whose step 2 names an item, as measured on
# 2026-12-18 (issue 767): step 1 stays current for as long as 0.2.0 is in the stated sequence.
_RELEASED_PLAN = ("now let's wait while claude works on 0.2.0.", "then #12")


def _released_decision(released: Released) -> Decision:
    """The start over `_RELEASED_PLAN`, 0.2.0 holding no open item and #12 in 0.3.0."""
    return decide("/nowhere", None, _recorded(*_RELEASED_PLAN), _ordering_of(["12"]),
                  titles=_titles, claims=_claims({}), grouper=_grouping("0.2.0", "0.3.0"),
                  members=_members({"0.2.0": [], "0.3.0": _in("12")}),
                  finished=_finished({}), released=released)


def _said(got: Decision) -> str:
    question = got["question"]
    return "\n".join([*got["report"], *([question["question"]] if question else []),
                      *(one["label"] for one in (question["options"] if question else []))])


def _holds_released_passed(released: Released) -> bool:
    """A value step whose value reads released is passed over; the next step's item recommended."""
    got = _released_decision(released)
    question = got["question"]
    return (question is not None and got["exit"] == ASKS
            and question["recommended_item"] == "12"
            and question["recommended_from_step"] == 2
            and "Step 1 names 0.2.0" not in _said(got)
            and "step 1 is done, 0.2.0 reads released" in question["question"])


def _holds_unreleased_current(released: Released) -> bool:
    """A value read not released, or unread, leaves the step current and the question confined."""
    got = _released_decision(released)
    question = got["question"]
    return (question is not None and got["exit"] == ASKS and _confined(question)
            and question["recommended_item"] is None
            and "Step 1 names 0.2.0" in question["question"])


class _Read:
    """A port answer to the released reading: performed or not, failed or not, and its result."""

    def __init__(self, performed: bool, failed: bool, result: object) -> None:
        self.performed, self.failed, self.result = performed, failed, result


class _Marks:
    """A tracker answering the released reading per value: released, open, failed or absent."""

    def __init__(self) -> None:
        self.asked: list[tuple[Optional[str], tuple[object, ...]]] = []

    def released_in(self, grouping: Optional[str] = None, *args: object) -> _Read:
        self.asked.append((grouping, args))
        value = str(args[0]) if args else ""
        if value == "0.2.0":
            return _Read(True, False, {"value": value, "state": "closed", "released": True})
        if value == "0.3.0":
            return _Read(True, False, {"value": value, "state": "open", "released": False})
        if value == "failed":
            return _Read(False, True, None)
        if value == "raises":
            raise RuntimeError("planted: the host went away")
        return _Read(False, False, None)


def _holds_released_read(reader: Callable[[_GroupingReader, Optional[str]], Released]) -> bool:
    """Released only on a performed answer saying so: open, failed, absent and raised are not."""
    marks = _Marks()
    got = reader(marks, "grouping")
    return (got("0.2.0") is not None and got("0.3.0") is None and got("failed") is None
            and got("absent") is None and got("raises") is None
            and marks.asked[0] == ("grouping", ("0.2.0",)))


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

        def ignores_claims(reader: Reader, orderer: Orderer, claims: Claims, grouper: Grouper,
                           members: Members) -> Decision:
            return _full_real(reader, orderer, _claims({}), grouper, members)

        suite.ok("a claimed candidate offered in the question is caught",
                 not _holds_claimed_dropped(ignores_claims),
                 "the claimed check held a question offering a claimed item")

        def always_asks(reader: Reader, orderer: Orderer, claims: Claims, grouper: Grouper,
                        members: Members) -> Decision:
            return _full_real(reader, orderer, claims, _grouping(), members)

        suite.ok("a step naming the grouping that still asks is caught",
                 not _holds_grouping_takes(always_asks),
                 "the grouping check held a start that asked")

        def whole_ordering(reader: Reader, orderer: Orderer, claims: Claims, grouper: Grouper,
                           members: Members) -> Decision:
            # The defect measured on 2026-12-18: the value's arm puts the question built over the
            # whole ordering, so a later value's first free candidate is offered.
            got = _full_real(reader, orderer, claims, grouper, members)
            plan = got["plan"]
            if plan is not None and got["take"] is None:
                got["question"] = question_for(plan, ["12"], namer_from(_titles), None, UNGATED, (),
                                               None, _titles)
            return got

        suite.ok("a later value's candidate offered where the step's value has none free is "
                 "caught", not _holds_value_confined(whole_ordering),
                 "the confinement check held a question offering an item of 0.3.0")

        def ignores_routes(reader: Reader, orderer: Orderer, claims: Claims, grouper: Grouper,
                           members: Members) -> Decision:
            def unrouted(root: str, value: str) -> tuple[Optional[list[Member]], str]:
                listed, why = members(root, value)
                return ([{**one, "routed": None} for one in listed or []], why)
            return _full_real(reader, orderer, claims, grouper, unrouted)

        suite.ok("a routed item taken by the grouping arm is caught",
                 not _holds_routed_not_taken(ignores_routes),
                 "the routed check held a start that took a routed item")

        def takes_anyway(reader: Reader, orderer: Orderer, claims: Claims, grouper: Grouper,
                         members: Members) -> Decision:
            got = _full_real(reader, orderer, claims, grouper, members)
            if got["question"] is not None and got["candidates"]:
                got.update({"case": TAKES, "exit": GOES_ON, "take": got["candidates"][0],
                            "question": None})
            return got

        suite.ok("a step naming nothing taken without the question is caught",
                 not _holds_nothing_named(takes_anyway),
                 "the nothing-named check held a start that asked nothing")

        def first_value_taken(reader: Reader, orderer: Orderer, claims: Claims,
                              grouper: Grouper, members: Members) -> Decision:
            def first_only(root: str) -> Grouping:
                found = grouper(root)
                return {"values": found["values"][:1], "why": found["why"]}
            return _full_real(reader, orderer, claims, first_only, members)

        suite.ok("a take the readiness list was not asked about is caught",
                 not _holds_take_gated(lambda _root: (None, "planted: no list read")),
                 "the gated-take check held a start that took an item the list stops")

        def done_unread(plan: save.Plan, candidates: Optional[list[str]],
                        finished: Optional[Finished]) -> Question:
            return question_for(plan, candidates, None, _gate_done)

        suite.ok("a question offering a done item as `claims` is caught",
                 not _holds_done_not_offered(done_unread),
                 "the done check held a question offering a done item")

        def one_paragraph(plan: save.Plan, candidates: Optional[list[str]],
                          finished: Optional[Finished]) -> Question:
            got = question_for(plan, candidates, None, _gate_done, finished=finished)
            got["question"] = " ".join(line for line in got["question"].split("\n") if line)
            return got

        suite.ok("a question run into one paragraph is caught",
                 not _holds_laid_out(one_paragraph),
                 "the layout check held a one-paragraph question")
        suite.ok("the question shows the plan's steps and the done step in lines, the ask last "
                 "and alone", _holds_laid_out(_done_question))

        def held_flat(plan: save.Plan, held: tuple[str, Sequence[tuple[str, str]]]) -> Question:
            got = _held_question(plan, held)
            text = got["question"]
            got["question"] = text.replace(f"\n\n{_HELD_HEADING}", f"\n{_HELD_HEADING}", 1)
            return got

        suite.ok("⛔ a held step's items run into the plan's steps with no blank line is caught",
                 not _holds_grouped(held_flat),
                 "the grouping check held a question with no blank line before the held group")
        suite.ok("⛔ the plan's steps and a step's held items are two groups, the heading labelling "
                 "its items once with a blank line before it, the ask last and alone",
                 _holds_grouped(_held_question))

        def titled_twice(plan: save.Plan, candidates: list[str], finished: Finished,
                         titles: Titler) -> Question:
            got = question_for(plan, candidates, namer_from(titles), _gate_done,
                               finished=finished)
            got["question"] = "\n".join([*_steps_named(plan["steps"], titles, None),
                                         *(f"Of these, {one}." for one in got["finished"]),
                                         got["question"]])
            return got

        suite.ok("a question titling an item its option or its done step already titles is "
                 "caught", not _holds_titled_once(titled_twice),
                 "the titled-once check held a title repeated")
        suite.ok("each item the question names is titled once, an offered one in its option",
                 _holds_titled_once(_titled_question))

        def by_word(plan: save.Plan, candidates: Optional[list[str]],
                    finished: Optional[Finished]) -> Question:
            def word(identifier: str) -> Optional[str]:
                status = finished(identifier) if finished else None
                return status if status == "Done" else None
            return question_for(plan, candidates, None, _gate_done, finished=word)

        suite.ok("done read by matching the word `Done` is caught on a last status named "
                 "otherwise", not _holds_done_not_offered(by_word, "Shipped"),
                 "the done check held a reading that matched a status word")

        def first_done_offered(plan: save.Plan, candidates: Optional[list[str]],
                               finished: Optional[Finished]) -> Question:
            return question_for(plan, candidates, None, _gate_done)

        suite.ok("a question offering the ordering's done candidate as `claims` is caught",
                 not _holds_ordering_done_passed(first_done_offered),
                 "the ordering-done check held a done candidate offered")

        def word_done(tracker: ItemReader) -> Finished:
            def read(identifier: str) -> Optional[str]:
                answered = _Terminal().invoke("read_item", identifier)
                return "Done" if answered.result["status"] == "Done" else None
            return read

        suite.ok("done read by the status word `Done` rather than the terminal role is caught",
                 not _holds_terminal_read(word_done),
                 "the terminal check held a reading of the word `Done`")

        def stops_on_finished(steps: list[str], finished: Optional[Finished]
                              ) -> tuple[Optional[int], list[str], list[str]]:
            return current_step(steps, [])

        suite.ok("a `current_step` that stops on a finished step is caught",
                 not _holds_finished_step_passed(stops_on_finished),
                 "the finished-step check held a step that is done")

        def done_as_stop(plan: save.Plan, candidates: Optional[list[str]],
                         finished: Optional[Finished]) -> Question:
            return question_for(plan, candidates, None, _gate_done,
                                finished=lambda _identifier: "Done")

        suite.ok("an item in progress read as done, so no longer offered, is caught",
                 not _holds_liftable_offered(done_as_stop),
                 "the liftable check held an in-progress item taken for done")

        suite.ok("a step naming two values that takes from the first is caught",
                 not _holds_step_chooses(first_value_taken),
                 "the step check held a start that took from one of two values")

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

        suite.ok("a reading that keeps a spent plan current is caught",
                 not _holds_spent(_kept_current),
                 "the spent check held a plan whose every work step is finished")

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

        reads_items = current_step

        def items_only(steps: list[str], values: list[str], offered: Optional[list[str]] = None,
                       finished: Optional[Finished] = None, released: Optional[Released] = None
                       ) -> tuple[Optional[int], list[str], list[str]]:
            return reads_items(steps, values, offered, finished)

        this_module = sys.modules[__name__]
        setattr(this_module, "current_step", items_only)  # noqa: B010 -- put back below
        try:
            ignored = _holds_released_passed(released_from(_Marks(), "grouping"))
        finally:
            setattr(this_module, "current_step", reads_items)  # noqa: B010
        suite.ok("a `current_step` reading only a step's items, the value's release ignored, is "
                 "caught", not ignored, "the released check held a step whose value is released")

        def any_answer(tracker: _GroupingReader, grouping: Optional[str]) -> Released:
            def read(value: str) -> Optional[str]:
                try:
                    tracker.released_in(grouping, value)
                except Exception:  # noqa: BLE001
                    return None
                return "reads released on the tracker"
            return read

        suite.ok("a failed or absent released reading taken for released is caught",
                 not _holds_released_read(any_answer),
                 "the released-read check held a failed reading as released")
        suite.ok("a failed released reading that passes the step over is caught",
                 not _holds_unreleased_current(any_answer(_Marks(), "failed")),
                 "the current check held a step passed over on a failed reading")

        def skips_landing(reader: Reader, landing: Lander) -> Decision:
            # The defect measured on 2026-12-18: the value arm takes without reading the landing.
            return _stale_real(reader, _landed(_BEFORE))

        suite.ok("⛔ a value step taken with no reading of the landing since the plan is caught",
                 not _holds_stale(skips_landing),
                 "the stale check held a start that took off a plan stated before a landing")

        def unread_as_fresh(reader: Reader, landing: Lander) -> Decision:
            def fresh(value: str, since: Optional[datetime.datetime]) -> Landing:
                got = landing(value, since)
                return _landed(_BEFORE)(value, since) if got["why"] or since is None else got
            return _stale_real(reader, fresh)

        suite.ok("an unzoned `stated` or an unread landing taken for a current plan is caught",
                 not _holds_unread_stale(unread_as_fresh),
                 "the unread check held a start that took over an unread side")

        def confirmation_ignored(reader: Reader, landing: Lander) -> Decision:
            def unconfirmed(root: str) -> save.PlanReading:
                found = reader(root)
                if found["plan"] is not None:
                    found["plan"].pop("confirmed", None)
                return found
            return _stale_real(unconfirmed, landing)

        suite.ok("a confirmation the start does not read is caught",
                 not _holds_confirmed(confirmation_ignored),
                 "the confirmed check held a start that asked again over the same landing")

        print("\nthe rule, held:")
        suite.ok("⛔ a value step stated before a landing on its branch asks whether the plan "
                 "stands, the ask last and alone, offering it stands, retire it, or a named item",
                 _holds_stale(_stale_real))
        suite.ok("a value step stated after the latest landing takes, asking nothing",
                 _holds_fresh(_stale_real))
        suite.ok("an unzoned `stated` and an unread landing each ask, saying what went unread",
                 _holds_unread_stale(_stale_real))
        suite.ok("a confirmation after the landing takes, and a later landing asks again",
                 _holds_confirmed(_stale_real))
        confirmed_root = os.path.join(tmp, "confirmed")
        os.makedirs(confirmed_root)
        confirmed_main, _confirmed_side = _repository(confirmed_root)
        save.record_plan(confirmed_main, [_STEP], PLANTED_STATED, "r")
        before_confirm = _stale_real(save.read_plan, _landed(_AFTER), confirmed_main)
        save.confirm_plan(confirmed_main, "2026-12-19T10:00:00+00:00", "now")
        after_confirm = _stale_real(save.read_plan, _landed(_AFTER), confirmed_main)
        after_later = _stale_real(save.read_plan, _landed("2026-12-19T12:00:00+00:00"),
                                  confirmed_main)
        suite.ok("the confirmation `save.py confirm-plan` records takes over the same landing, and "
                 "a landing after it asks again",
                 [before_confirm["case"], after_confirm["case"], after_later["case"]]
                 == [STALE, TAKES, STALE],
                 repr([before_confirm["case"], after_confirm["case"], after_later["case"]]))
        stale_asked = before_confirm["question"]
        stale_options = stale_asked["options"] if stale_asked is not None else []
        suite.ok("the answers' commands name the checkout the plan is confirmed or retired from",
                 len(stale_options) == 3
                 and f'--standing-in "{confirmed_main}"' in stale_options[0].get("records", "")
                 and f'--standing-in "{confirmed_main}"' in stale_options[1].get("records", ""),
                 repr(stale_options))

        def real_landing(root: str) -> Decision:
            return decide(root, None, _recorded(_STEP), _ordering_of(["12"]), titles=_titles,
                          gating=lambda _root: (None, "planted: no list read"),
                          claims=_claims({}), grouper=_grouping("0.2.0"),
                          members=_members({"0.2.0": _in("12")}),
                          finished=lambda _item: None, released=lambda _value: None)

        release_world = os.path.join(tmp, "release")
        os.makedirs(release_world)
        _origin, one, two = _landing_world(release_world, absent_default=False)
        _git(two, "checkout", "--quiet", "-b", "release/0.2.0")
        _commit_at(two, _AFTER, "landed on the release after the plan")
        _git(two, "push", "--quiet", "origin", "release/0.2.0")
        on_release = real_landing(one)
        suite.ok("⛔ under `ref_prefix`, a commit on the remote's `release/0.2.0` after the plan "
                 "asks, naming `release/0.2.0`",
                 on_release["case"] == STALE and "release/0.2.0" in "\n".join(on_release["report"])
                 and on_release["question"] is not None
                 and "`origin/release/0.2.0`" in on_release["question"]["question"],
                 "\n".join(on_release["report"]))
        default_world = os.path.join(tmp, "default")
        os.makedirs(default_world)
        _origin, one, two = _landing_world(default_world, absent_default=True)
        quiet = real_landing(one)
        _commit_at(two, _AFTER, "landed on the default after the plan")
        _git(two, "push", "--quiet", "origin", "main")
        on_default = real_landing(one)
        suite.ok("⛔ under `ref_absent: default` with no `release/0.2.0`, the default before the "
                 "plan takes, and a commit on it after the plan asks, naming the default",
                 quiet["case"] == TAKES and on_default["case"] == STALE
                 and "origin/main" in "\n".join(on_default["report"]),
                 f"{quiet['case']} {on_default['report']}")
        tree_world = os.path.join(tmp, "tree")
        os.makedirs(tree_world)
        _origin, one, two = _landing_world(tree_world, absent_default=True)
        save.record_plan(one, [_STEP], PLANTED_STATED, "r")
        side_tree = os.path.join(tree_world, "side")
        _git(one, "worktree", "add", "--quiet", "-b", "feature/1-side", side_tree)
        os.makedirs(os.path.join(side_tree, ".claude"), exist_ok=True)
        Path(side_tree, ".claude", "mjolnir.yaml").write_text(
            Path(one, ".claude", "mjolnir.yaml").read_text())
        _commit_at(two, _AFTER, "landed after the plan, not yet in the checkout's main")
        _git(two, "push", "--quiet", "origin", "main")

        def from_store(root: str) -> Decision:
            return decide(root, None, None, _ordering_of(["12"]), titles=_titles,
                          gating=lambda _root: (None, "planted: no list read"),
                          claims=_claims({}), grouper=_grouping("0.2.0"),
                          members=_members({"0.2.0": _in("12")}),
                          finished=lambda _item: None, released=lambda _value: None)

        local_main = subprocess.run(["git", "-C", one, "log", "-1", "--format=%cI", "main"],
                                    capture_output=True, text=True, check=False).stdout.strip()
        in_checkout, in_tree = from_store(one), from_store(side_tree)
        suite.ok("⛔ a tree reading the main checkout's plan gives the checkout's case over the "
                 "remote-tracking ref, while the checkout's local `main` stands behind it",
                 in_tree["from_checkout"] and in_checkout["case"] == in_tree["case"] == STALE
                 and save.zoned_time(local_main) == save.zoned_time(_BEFORE),
                 f"{in_checkout['case']} {in_tree['case']} {local_main}")
        lone = os.path.join(tmp, "lone")
        subprocess.run(["git", "init", "--quiet", "--initial-branch=main", lone], check=True,
                       capture_output=True)
        _commit_at(lone, _BEFORE, "root, before the plan")
        lone_config = Path(tree_world, "one", ".claude", "mjolnir.yaml").read_text()
        os.makedirs(os.path.join(lone, ".claude"))
        Path(lone, ".claude", "mjolnir.yaml").write_text(lone_config)
        save.record_plan(lone, [_STEP], PLANTED_STATED, "r")
        lone_tree = os.path.join(tmp, "lone-tree")
        _git(lone, "worktree", "add", "--quiet", "-b", "feature/2-lone", lone_tree)
        os.makedirs(os.path.join(lone_tree, ".claude"), exist_ok=True)
        Path(lone_tree, ".claude", "mjolnir.yaml").write_text(lone_config)
        _commit_at(lone_tree, _AFTER, "the tree's own work, after the plan, landed nowhere")
        lone_checkout, lone_in_tree = from_store(lone), from_store(lone_tree)
        suite.ok("⛔ with no remote, a tree reads the branch its checkout reads, so the tree's own "
                 "unlanded commit after the plan is no landing",
                 lone_checkout["case"] == lone_in_tree["case"] == TAKES,
                 f"{lone_checkout['case']} {lone_in_tree['case']} {lone_in_tree['report']}")
        suite.ok("a plan whose every work step is finished is read as no plan, said spent; a "
                 "step owed after the work, an item open or unread, or a value step keeps it",
                 _holds_spent(_spent_real))
        suite.ok("a done item is never offered to claim; a later open item is recommended from "
                 "its step; with none left the question says the step is done",
                 _holds_done_not_offered(_done_question))
        suite.ok("done is the tracker's terminal role, so a last status named `Shipped` reads "
                 "the same", _holds_done_not_offered(_done_question, "Shipped"))
        suite.ok("the ordering's done candidate is passed over, said done, and the next one is "
                 "offered", _holds_ordering_done_passed(_done_question))
        suite.ok("done is the port's `reached` at terminal, never the word `Done`",
                 _holds_terminal_read(lambda tracker: finished_from(tracker, "/nowhere")))
        suite.ok("an item in progress is still offered with its stop, as #703 settled",
                 _holds_liftable_offered(_done_question))
        suite.ok("`current_step` passes over a step whose items are all done, and no other",
                 _holds_finished_step_passed(
                     lambda steps, finished: current_step(steps, [], None, finished)))
        finished_report = decide("/nowhere", None, _recorded(*_DONE_PLAN), _ordering_of(None),
                                 titles=_titles, gating=lambda _root: (_gate_done, ""),
                                 claims=_claims({}), grouper=_grouping(), members=_members({}),
                                 finished=_finished({"12": "Done"}))
        finished_said = "\n".join(finished_report["report"])
        suite.ok("the start's report names the finished step, its item by title and its status",
                 '#12 "Read the plan first" is in `Done`' in finished_said
                 and finished_report["question"] is not None
                 and finished_report["question"]["recommended_item"] is None, finished_said)
        suite.ok("a step naming 0.2.0 and no item, 0.2.0 read released, is passed over: step 2's "
                 "#12 is recommended and no line names step 1's value as current",
                 _holds_released_passed(released_from(_Marks(), "grouping")))
        suite.ok("0.2.0 read not released keeps step 1 current, the question confined to it",
                 _holds_unreleased_current(lambda _value: None))
        suite.ok("0.2.0 whose reading failed keeps step 1 current, the question confined to it",
                 _holds_unreleased_current(lambda value: released_from(_Marks(), "grouping")(
                     "failed" if value == "0.2.0" else value)))
        suite.ok("released is a performed answer saying so; open, failed, absent and raised are "
                 "not", _holds_released_read(released_from))
        unoffered = ["wait while 0.2.0 ships, see #774", "then #12"]
        shipped_only: Released = lambda value: "reads released" if value == "0.2.0" else None
        suite.ok("a value step naming an identifier the ordering does not offer is passed over "
                 "and said done alike, by one reading of which identifiers are items",
                 current_step(unoffered, ["0.2.0", "0.3.0"], ["12"], _finished({}),
                              shipped_only)[0] == 2
                 and any(one.startswith("step 1 is done, 0.2.0")
                         for one in finished_steps(unoffered, _finished({}), _unasked,
                                                   ["0.2.0", "0.3.0"], shipped_only, ["12"])))
        closing = ["complete #12", "then wait while 0.2.0 ships"]
        suite.ok("a plan whose items are done and whose last step's value reads released is spent; "
                 "the value open, or the reading ignored, it is not",
                 spent(closing, ["0.2.0"], _finished({"12": "Done"}), shipped_only)
                 == [("12", "Done")]
                 and spent(closing, ["0.2.0"], _finished({"12": "Done"}),
                           lambda _value: None) is None
                 and spent(closing, ["0.2.0"], _finished({"12": "Done"})) is None)
        suite.ok("a step naming items and a value keeps the item reading, the value released",
                 current_step(["work #12 in 0.2.0"], ["0.2.0"], None, _finished({}),
                              lambda _value: "reads released") == (1, ["12"], ["0.2.0"]))
        suite.ok("a claimed candidate is dropped, named with its ref, and never offered",
                 _holds_claimed_dropped(_full_real))
        suite.ok("an item the question offers enters auto-picked with the candidates it falls "
                 "through to, and an item the person types in enters named",
                 _holds_offered_enters(_full_real, _stale_real))
        suite.ok("with no ordering, a refused pick falls through to the current value's free "
                 "open items, the person's own first",
                 _holds_unordered_pool(_unordered_real))
        suite.ok("the current value is read in the record's grouping, the only one, or the one "
                 "the tracker marks current, and of several otherwise in none",
                 _holds_current_grouping(current_grouping))

        def first_of_several(groupings: Mapping[str, Mapping[str, object]],
                             record: Optional[str]) -> tuple[Optional[str], str]:
            return (record or next(iter(groupings), None)), "planted: the first"

        suite.ok("the first of several groupings read as the current one is caught",
                 not _holds_current_grouping(first_of_several),
                 "the grouping check held the first of several")

        def single_form_only(groupings: Mapping[str, Mapping[str, object]],
                             record: Optional[str]) -> tuple[Optional[str], str]:
            # The defect the review found: only the single form's grouping is read at all.
            return (record or ("grouping" if "grouping" in groupings else None)), "planted"

        suite.ok("a collection of groupings read as no grouping is caught",
                 not _holds_current_grouping(single_form_only),
                 "the grouping check held a collection read as none")

        def offered_as_named(reader: Reader, orderer: Orderer, claims: Claims, grouper: Grouper,
                             members: Members) -> Decision:
            got = _full_real(reader, orderer, claims, grouper, members)
            for one in (got["question"] or {"options": []})["options"]:
                if one["claims"]:
                    one["enters"] = NAMED_PICK
            return got

        def stale_as_named(reader: Reader, landing: Lander) -> Decision:
            got = _stale_real(reader, landing)
            for one in (got["question"] or {"options": []})["options"]:
                if one["claims"]:
                    one["enters"] = NAMED_PICK
            return got

        suite.ok("an offered pick made to stop on a refused take, entering as named, is caught",
                 not _holds_offered_enters(offered_as_named, _stale_real)
                 and not _holds_offered_enters(_full_real, stale_as_named),
                 "the entry check held an offered pick that stops and asks")

        def nothing_to_fall_to(reader: Reader, orderer: Orderer, claims: Claims,
                               grouper: Grouper, members: Members) -> Decision:
            got = _full_real(reader, orderer, claims, grouper, members)
            for one in (got["question"] or {"options": []})["options"]:
                if one["claims"]:
                    one["then"] = []
            return got

        suite.ok("an offered pick with no candidate to fall through to is caught",
                 not _holds_offered_enters(nothing_to_fall_to, _stale_real),
                 "the entry check held a pick that falls through to nothing")

        def typed_as_offered(reader: Reader, orderer: Orderer, claims: Claims,
                             grouper: Grouper, members: Members) -> Decision:
            got = _full_real(reader, orderer, claims, grouper, members)
            for one in (got["question"] or {"options": []})["options"]:
                if one["label"] == PERSON_NAMES:
                    one["enters"] = AUTO_PICKED
            return got

        suite.ok("an item the person types in treated as auto-picked is caught",
                 not _holds_offered_enters(typed_as_offered, _stale_real),
                 "the entry check held a typed item that falls through")

        def mine_last(grouper: Grouper, members: Members, claims: Claims,
                      current: Current) -> Decision:
            def unmarked(root: str, value: str) -> tuple[Optional[list[Member]], str]:
                listed, why = members(root, value)
                return ([{**one, "mine": False} for one in listed] if listed is not None
                        else None), why
            return _unordered_real(grouper, unmarked, claims, current)

        suite.ok("a pool that does not put the person's own items first is caught",
                 not _holds_unordered_pool(mine_last),
                 "the pool check held a pool read without the person's own first")

        def claimed_kept(grouper: Grouper, members: Members, claims: Claims,
                         current: Current) -> Decision:
            return _unordered_real(grouper, members, _claims({}), current)

        suite.ok("a pool keeping a claimed item is caught",
                 not _holds_unordered_pool(claimed_kept),
                 "the pool check held a pool with a claimed item")

        def asks_at_once(grouper: Grouper, members: Members, claims: Claims,
                         current: Current) -> Decision:
            got = _unordered_real(grouper, members, claims, current)
            got["fall_through"] = []
            entered(got["question"], [])
            return got

        suite.ok("with no ordering, a refused pick that asks for an item by number though the "
                 "value holds a free one is caught",
                 not _holds_unordered_pool(asks_at_once),
                 "the pool check held a start that asked with an item claimable")

        def no_retire(plan: save.Plan, candidates: Optional[list[str]], held: Held) -> Question:
            got = _arm_question(plan, candidates, held)
            got["options"] = [one for one in got["options"]
                              if "retire-plan" not in one.get("records", "")]
            return got

        suite.ok("a question with no answer retiring the plan is caught",
                 not _holds_retire_offered(no_retire),
                 "the retire check held a question whose every answer keeps the plan")

        def five_options(plan: save.Plan, candidates: Optional[list[str]],
                         held: Held) -> Question:
            got = _arm_question(plan, candidates, held)
            if all(one["label"] != PERSON_NAMES for one in got["options"]):
                got["options"].insert(0, {"label": PERSON_NAMES, "claims": None,
                                          "recommended": False})
            return got

        suite.ok("a question of five options is caught",
                 not _holds_retire_offered(five_options),
                 "the retire check held more options than the question tool takes")

        def folds_in_silence(plan: save.Plan, candidates: Optional[list[str]],
                             held: Held) -> Question:
            got = _arm_question(plan, candidates, held)
            got["question"] = "\n".join(line for line in got["question"].split("\n")
                                        if "typing its identifier" not in line)
            return got

        suite.ok("an answer folded without the question saying so is caught",
                 not _holds_retire_offered(folds_in_silence),
                 "the retire check held a question that hides an answer")

        def unread_as_read(reader: Reader, orderer: Orderer, claims: Claims, grouper: Grouper,
                           members: Members) -> Decision:
            return _full_real(reader, orderer, claims,
                              lambda root: {"values": grouper(root)["values"], "why": "read"},
                              members)

        suite.ok("values that went unread taken for a plan naming none is caught",
                 not _holds_unfinishable_said(unread_as_read),
                 "the unfinishable check held a plan whose steps may name a value")

        def values_dropped(reader: Reader, orderer: Orderer, claims: Claims, grouper: Grouper,
                           members: Members) -> Decision:
            def valueless(root: str) -> Grouping:
                got = grouper(root)
                return {"values": [], "why": got["why"]}
            return _full_real(reader, orderer, claims, valueless, members)

        suite.ok("a plan naming a grouping value said to name no work is caught",
                 not _holds_unfinishable_said(values_dropped),
                 "the unfinishable check held a plan a value's release finishes")

        def retires_from_the_tree(root: str) -> Decision:
            def this_tree(_found: re.Match[str]) -> str:
                return f'--standing-in "{root}"'

            got = _store_real(root)
            for one in (got["question"] or {"options": []})["options"]:
                if "records" in one:
                    one["records"] = re.sub(r'--standing-in "[^"]*"', this_tree, one["records"])
            return got

        suite.ok("a retire run from the tree that only shows the plan is caught",
                 not _holds_retired(retires_from_the_tree, os.path.join(tmp, "retired-wrong")),
                 "the retired check held a command naming the wrong checkout")
        suite.ok("every arm of the question offers retiring the plan within four options, and "
                 "says where a folded answer went", _holds_retire_offered(_arm_question))
        suite.ok("a plan naming no work says no reading can finish it; one naming an item or a "
                 "value, or values unread, does not", _holds_unfinishable_said(_full_real))
        suite.ok("the retire a tree is offered runs in the main checkout, asking wrote nothing, "
                 "and the next start reads no plan",
                 _holds_retired(_store_real, os.path.join(tmp, "retired")))
        suite.ok("a step naming the grouping takes its first free candidate, quoting the step",
                 _holds_grouping_takes(_full_real))
        suite.ok("a step whose value has no free item offers nothing outside it, naming each "
                 "held item with its ref", _holds_value_confined(_full_real))
        def waits_on_5(one: str) -> tuple[list[str], list[str], Optional[str]]:
            return ([], ["5"], None) if one == "13" else ([], [], None)

        suite.ok("an item of the value the ordering leaves out is named with its stop",
                 _holds_value_names_stops(lambda _root: (waits_on_5, "")))
        suite.ok("an item of the value named without the stop that keeps it is caught",
                 not _holds_value_names_stops(lambda _root: (None, "planted: no gate read")),
                 "the stop check held a question that named no stop")
        suite.ok("an item a route takes away is named and never taken by the grouping arm",
                 _holds_routed_not_taken(_full_real))
        suite.ok("a plan naming neither an item nor a grouping value asks, unchanged",
                 _holds_nothing_named(_full_real))
        suite.ok("a token that is no item makes no step current, two values ask, and the "
                 "fallback items are named by title", _holds_step_chooses(_full_real))
        suite.ok("an item the readiness list would stop is never taken, and is named",
                 _holds_take_gated(lambda _root: (_gate, "")))
        suite.ok("a grouping value is named as a whole word, a closing full stop included",
                 values_in("works on 0.2.0.", ["0.2.0"]) == ["0.2.0"]
                 and values_in("on 10.2.0 and 0.2.0-dev", ["0.2.0"]) == [])
        held_by_hand = question_for(_plan("upkeep"), ["65", "66"], None, _gate)
        yielded_by_hand = question_for(_plan("upkeep"), ["65", "66"], None, _gate,
                                       yielding=["hands-on"])
        suite.ok("a candidate held only by a yielding label is offered once nothing else in the "
                 "order is, saying the start reads its grouping, and held otherwise",
                 held_by_hand["offered_item"] is None
                 and yielded_by_hand["offered_item"] == "65"
                 and "yields only where" in str(yielded_by_hand["offered_unchecked"]),
                 repr([held_by_hand["offered_item"], yielded_by_hand["offered_unchecked"]]))
        suite.ok("the plan's item offered back as the only candidate, held by a yielding label, is "
                 "one answer, so taking an item the person names stays listed",
                 _holds_yielding_once(question_for(_plan("then #65"), ["65"], None, _gate,
                                                   yielding=["hands-on"])))
        suite.ok("a question offering two answers to claim, where one item is held, is caught",
                 not _holds_yielding_once(question_for(_plan("then #65"), ["65", "78"], None,
                                                       _gate)),
                 "the yielding check held two answers")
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
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main_cli(sys.argv[1:])))
