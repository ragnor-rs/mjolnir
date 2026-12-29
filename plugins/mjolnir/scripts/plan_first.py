#!/usr/bin/env python3
"""Decide which item a start with nothing named takes, or that it ends.

The rule is `plugins/mjolnir/config/schema.md § 12 -> A start with nothing named, and the plan the
person stated`, and none of it is restated here: this module performs that subsection's tables. The
current milestone is read through `_readiness.current_value`, the plan through `save.read_plan`,
the one reading the restoring role uses, and the ordering through the one runner of its command.

What the module adds is how an item's identifier is found in a step's text, which the surface does
not carry and which is stated at the functions that do it.

Usage:
    plan_first.py read --root DIR [--named ITEM]
    plan_first.py --self-test

`--root` is the skills root: the plan is the one recorded for its branch, else the main
checkout's, and the ordering is the one its configuration states. `--named` is the item the
invocation named, where it named one.

Exit status: 0 the start goes on, on the named item or on `take`, with `fall_through` the items a
refused claim or gate goes to next; 3 the start ends, claiming nothing and asking nothing, and
`report` says why; 4 the project keeps no ordering, so an item is asked for by its identifier; 2
the command line was refused. Any other status is the carrier failing, which the start reads as a
stop.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import dataclasses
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
from typing import TYPE_CHECKING, Optional, Protocol, TypedDict, TypeVar

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import save  # noqa: E402 -- the plan's one reading, never a second one
from _readiness import read_ordering as read_ordering  # noqa: E402
import _readiness as starts  # noqa: E402
import _item_names as item_names  # noqa: E402

if TYPE_CHECKING:
    import config
    import _ports as port

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "reading"

CITATION = "schema.md § 12 → A start with nothing named, and the plan the person stated"

GOES_ON = 0
USAGE = 2
ENDS = 3
ASKS_ITEM = 4

NAMED = "named"
NO_PLAN = "no_plan"
UNREAD_PLAN = "unread"
RECORDED = "recorded"

ROW_ISSUE = "issue"
ROW_MILESTONE = "milestone"
ROW_OLDER = "older"
ROW_NEITHER = "neither"

# The remote a claim is published to, as `claim.py take` defaults it.
REMOTE = "origin"
AT_ONCE = 6
# How long the landing's fetch may take before it reads unread, so a start never hangs on it.
LANDING_TIMEOUT = 30.0

# An item's identifier as a step of free text names it: a number after `#`, which is how a
# tracker numbering its items is written in prose, or a key of capitals, a hyphen and a number,
# which is how a tracker prefixing its numbers with a project key is written. ⚠️ The pattern
# alone also matches what is no item -- a change's number, a token such as an encoding's name --
# so what it finds counts as an item only where the ordering offers it or the tracker titles it.
IDENTIFIER = re.compile(r"(?<![\w&])#(?P<number>\d+)\b|\b(?P<key>[A-Z][A-Z0-9]+-\d+)\b")

Reader = Callable[[str], save.PlanReading]
# The ordering's lines, or None with why it could not be read.
OrderingReading = tuple[Optional[list[str]], str]
Orderer = Callable[[str], OrderingReading]
# An item's title as the tracker holds it, or None with why it went unread.
Titler = Callable[[str], "tuple[Optional[str], Optional[str]]"]
# What a start of one item would stop on, by the restoring role's own reading (`_readiness.Gate`):
# (why the project's checks hold it, the open items it waits on, why that went unread).
Gate = Callable[[str], "tuple[list[str], list[str], Optional[str]]"]
# The gate the configuration at a root states, or None with why no gate could be read.
Gating = Callable[[str], "tuple[Optional[Gate], str]"]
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
    """One item the tracker holds in a grouping value."""

    item: str
    open: bool
    routed: Optional[str]
    unplaced: bool


class Grouping(TypedDict):
    """The values a plan step can name, and how the reading of them went."""

    values: list[str]
    why: str


Grouper = Callable[[str], Grouping]
# The members of one value, or None with why they could not be read.
Members = Callable[[str, str], tuple[Optional[list[Member]], str]]


class Landing(TypedDict):
    """The latest landing where a value's work lands: the branch read, its tip's committer time,
    how many first-parent commits it carries since the plan was stated, or why it went unread."""

    branch: Optional[str]
    at: Optional[str]
    count: Optional[int]
    why: Optional[str]


# The landing for a value, read against when the plan was stated (None where that is unread).
Lander = Callable[[str, "Optional[datetime.datetime]"], Landing]


class Stopped(TypedDict):
    item: str
    named: str
    why: str


class Decision(TypedDict):

    case: str
    exit: int
    row: Optional[str]
    plan: Optional[save.Plan]
    plan_path: Optional[str]
    stated_on: Optional[str]
    from_checkout: bool
    unestablished: Optional[str]
    steps_named: list[str]
    milestone: Optional[str]
    take: Optional[str]
    take_step: Optional[int]
    fall_through: list[str]
    held: list[Stopped]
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
        return item_names.named(_bare(identifier), title, why)

    return name


def read_titles(root: str) -> Titler:
    """Each item's title through the tracker port's `read_item`, by the restoring role's reading.

    ⛔ A port that cannot be loaded leaves every title unread, said so per item, and never a bare
    number (§ 8).
    """
    import _ports as port  # noqa: PLC0415 -- asked only where a plan is recorded

    try:
        tracker = port.load(root)
    except Exception as error:  # noqa: BLE001 -- the port's absence is reported per title
        why = f"the tracker could not be reached ({type(error).__name__})"
        return lambda _identifier: (None, why)
    return starts.titles_from(tracker, root)


def _steps_named(steps: list[str], titles: Titler, key: Optional[str]) -> list[str]:
    """The plan's steps with every piece of work they name followed by its title.

    ⛔ Found by the grammar the question guard reads (`named_work`), never by `IDENTIFIER`: that
    pattern also matches what is no item (an encoding's name), which only the tracker's titles filter,
    and it misses work named in words (*PR 598*), so a step shown through it is either asked
    about a token or left bare.
    """
    def title_of(identifier: str) -> str:
        return item_names.title_part(*titles(identifier))

    return [item_names.titled_text(step, title_of, key) for step in steps]


def _stops(gate: Gate, item: str, naming: Namer) -> tuple[list[str], Optional[str]]:
    """(what the readiness list would stop `item` on, why that went unread), by the gate."""
    held, waiting, unread = gate(_bare(item))
    if waiting:
        held = [*held, "blocked by " + ", ".join(naming(one) for one in waiting)]
    return held, unread


_Asked = TypeVar("_Asked")
_Answer = TypeVar("_Answer")


def at_once(read: Callable[[_Asked], _Answer], asked: Sequence[_Asked]) -> list[_Answer]:
    with concurrent.futures.ThreadPoolExecutor(max_workers=AT_ONCE) as pool:
        return list(pool.map(read, asked))


def read_claims(root: str, candidates: list[str]) -> ClaimReading:
    """What the claim says of each candidate, the namespace listed once for all of them.

    ⛔ Held is `claim.ItemStatus.contending`'s answer and never a second rule: taken and not
    landed. A candidate whose claim could not be read is `unread`, never free. ⚠️ The namespace is
    listed once and the host is asked only about refs that name a candidate, so a start over a long
    ordering spends one listing rather than one per item.
    """
    import claim  # noqa: PLC0415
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

    def reading_of(one: str) -> tuple[str, str]:
        number = _bare(one)
        try:
            readings = [(branch, claim.status(root, branch, tree_dir=tree_dir))
                        for branch, _sha in sorted(refs) if claim.ref_is_for_item(branch, number)]
        except Exception as error:  # noqa: BLE001
            return UNREAD_CLAIM, f"its claim could not be read ({type(error).__name__})"
        held = claim.ItemStatus(item=number, readings=readings, local_only=local_only)
        contending = held.contending()
        if contending:
            branch, status = contending[0]
            return HELD, f"claimed by `{branch}` ({status.holder.describe()})"
        if any(status.taken for _branch, status in readings):
            return LANDED, "its claim has landed"
        return FREE, "free"

    return dict(zip(candidates, at_once(reading_of, candidates)))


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
    item here only where `offered` holds it: the pattern alone also matches a token such as an
    encoding's name. Where the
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


def read_routes(root: str, items: Sequence[str]) -> dict[str, Optional[str]]:
    import config  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415

    try:
        route_of = starts.route_reader(config.load(root), port.load(root))
    except Exception:  # noqa: BLE001
        return {_bare(one): starts.ROUTE_UNREAD for one in items}
    if route_of is None:
        return {}
    return dict(zip([_bare(one) for one in items], at_once(route_of, items)))


def read_members(root: str, value: str) -> tuple[Optional[list[Member]], str]:
    """The items the tracker holds in `value` of the record's grouping, each with its route.

    ⛔ An item a `carrier_routes` entry matches (§ 7) is not the loop's work, so a start
    never takes it: an item kept for the person's own hands is one the project routes so.
    """
    import config  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415

    try:
        resolved = config.load(root)
        tracker = port.load(root)
        grouping = config.as_text(resolved.get("ordering.record.grouping"))
        outcome = tracker.items_in(grouping or None, value)
        if outcome.failed or not outcome.performed:
            return None, f"the items in {value!r} could not be read: {outcome.detail}"
        listing = config.as_block(config.as_value(outcome.result))
        if listing.get("at_limit"):
            return None, f"the tracker cut its listing of the items in {value!r}"
        items = config.as_blocks(listing.get("items"))
        # ⛔ Open is the port's placing against `statuses` (§ 4.2), never a state word compared
        # here: one tracker's word is not every project's.
        placed = tracker.short_of("terminal", [*items])
        short = {_placed(config.as_block(one)) for one in config.as_list(placed.get("short"))}
        unplaced = {_placed(config.as_block(one))
                    for one in config.as_list(placed.get("unanswered"))}
        route_of = starts.router(resolved, tracker)
        members: list[Member] = [
            {"item": number, "open": number in short or number in unplaced,
             "unplaced": number in unplaced,
             "routed": route_of(one, number if number in short else None)}
            for one, number in ((one, _placed(one)) for one in items)]
    except Exception as error:  # noqa: BLE001 -- members unread take nothing
        return None, f"the items in {value!r} could not be read ({type(error).__name__})"
    return members, "read"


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
                    standing = tracker.standing(starts.TERMINAL, config.as_value(answered.result))
                    word = standing.get("status")
                    if standing.get("reached") is True:
                        status = (word if isinstance(word, str) else "") or TERMINAL_UNNAMED
        except Exception:  # noqa: BLE001 -- an item unread is not done
            status = None
        held[bare] = status
        return status

    return read


def read_yielding(root: str) -> list[str]:
    """The labels the configuration at `root` states yield once their grouping is exhausted (§ 5)."""
    import config  # noqa: PLC0415
    try:
        return starts.yielding_labels(config.load(root).get("readiness"))
    except (config.ConfigError, OSError, ValueError):
        return []


def read_gate(root: str) -> tuple[Optional[Gate], str]:
    """The readiness gate the configuration at `root` states, by the restoring role's reading.

    ⛔ One reading of what a start stops on (`load.gate_from` over the project's own list), never
    a second one here. A configuration or a tracker that cannot be loaded leaves no gate, and the
    report then says the item taken was not gated here, with why.
    """
    import config  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415

    try:
        configuration = config.load(root)
        tracker = port.load(root)
    except (config.ConfigError, OSError, ValueError) as error:
        return None, f"the readiness list could not be read ({type(error).__name__}: {error})"
    readiness = configuration.get("readiness")
    return starts.gate_from(tracker, root, starts.label_checks(readiness), {},
                            startable=starts.startable_roles(readiness),
                            repo=starts.own_repo(configuration),
                            clears_at=starts.blocker_bar(readiness)), ""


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
    """Whether a change landed after `since`, an unread side counting as one that did."""
    at = save.zoned_time(landing["at"] or "")
    return since is None or at is None or at > since


def plan_home(root: str, from_checkout: bool) -> str:
    """Where a plan's confirm or retire is run: the main checkout for its plan, else `root`."""
    if not from_checkout:
        return root
    shared = subprocess.run(["git", "-C", root, "rev-parse", "--path-format=absolute",
                             "--git-common-dir"], capture_output=True, text=True, check=False)
    common = shared.stdout.strip()
    return os.path.dirname(os.path.normpath(common)) if common else root


def read_current(root: str) -> starts.Current:
    import config  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415

    got: starts.Current = {"state": starts.ORDER_UNREAD, "value": None, "names": {}, "open": [],
                           "missing": [], "why": ""}
    try:
        resolved = config.load(root)
        if resolved.get("ordering.carrier") != "command":
            return {**got, "state": starts.NO_ORDERING,
                    "why": "the project keeps no ordering of its issues"}
        return starts.current_value(resolved, port.load(root))
    except Exception as error:  # noqa: BLE001
        return {**got, "why": f"the configuration or the tracker could not be read "
                              f"({type(error).__name__}: {error})"}


def read_branching(root: str, value: str) -> Optional[str]:
    import _git_refs as git_refs  # noqa: PLC0415
    import claim  # noqa: PLC0415
    import config  # noqa: PLC0415

    try:
        resolved = config.load(root)
        grouping = config.as_text(resolved.get("ordering.record.grouping")) or None
        code = plan_home(resolved.code_root, True)
        _branch, _tip, composed = git_refs._claim_base(  # noqa: SLF001
            code, REMOTE, grouping_value=value, grouping=grouping, skills_root=root,
            timeout=LANDING_TIMEOUT)
        if (composed or not git_refs.grouping_ref(root, value, grouping)
                or not git_refs.absent_takes_default(root, grouping)):
            return None
        earlier, _note = claim.earlier_unbranched(
            code, REMOTE, grouping_value=value, grouping=grouping, skills_root=root)
    except Exception as error:  # noqa: BLE001
        return f"whether a claim in {value} would ask about its branch went unread ({error})"
    if not earlier:
        return None
    return (f"{', '.join(earlier)} is open before {value} and has no branch of its own, so a claim "
            "in it would first ask which branch the two land on (§ 10)")


@dataclasses.dataclass
class Readings:
    plan: Reader = save.read_plan
    current: Callable[[str], starts.Current] = read_current
    orderer: Orderer = read_ordering
    titles: Callable[[str], Titler] = read_titles
    gating: Gating = read_gate
    yielding: Callable[[str], list[str]] = read_yielding
    claims: Claims = read_claims
    grouper: Grouper = read_grouping
    members: Members = read_members
    routes: Callable[[str, Sequence[str]], dict[str, Optional[str]]] = read_routes
    finished: Callable[[str], Finished] = read_finished
    released: Callable[[str], Released] = read_released
    landing: Callable[[str], Lander] = read_landing
    branching: Callable[[str, str], Optional[str]] = read_branching


def _within(candidates: Sequence[str], members: Sequence[Member]) -> list[str]:
    held = {_bare(one["item"]) for one in members if one["open"]}
    return [one for one in candidates if _bare(one) in held]


class _Free(TypedDict):
    free: list[str]
    labelled: dict[str, str]
    held: list[Stopped]
    unread: Optional[str]
    cut: bool


class _Work:
    def __init__(self, root: str, ask: Readings, candidates: Optional[list[str]],
                 name: Namer) -> None:
        self.root, self.ask, self.candidates, self.name = root, ask, candidates, name
        self.gate, self.ungated = ask.gating(root)
        self.yielding = ask.yielding(root)
        self.members: dict[str, tuple[Optional[list[Member]], str]] = {}

    def members_of(self, value: str) -> tuple[Optional[list[Member]], str]:
        if value not in self.members:
            self.members[value] = self.ask.members(self.root, value)
        return self.members[value]

    def sift(self, items: Sequence[str], routed: Mapping[str, Optional[str]],
             most: Optional[int] = None) -> _Free:
        got: _Free = {"free": [], "labelled": {}, "held": [], "unread": None, "cut": False}
        claims = self.ask.claims(self.root, [one for one in items if not routed.get(_bare(one))])
        open_ones = [one for one in items if not routed.get(_bare(one))
                     and claims.get(one, (UNREAD_CLAIM, ""))[0] == FREE]
        if most is not None and len(open_ones) > most:
            got["cut"] = True
            items = items[:items.index(open_ones[most])]
            open_ones = open_ones[:most]
        gate = self.gate
        stopped = {} if gate is None else dict(zip(open_ones, at_once(
            lambda one: _stops(gate, one, self.name), open_ones)))
        last: list[str] = []
        held: list[tuple[str, str]] = []
        for one in items:
            route = routed.get(_bare(one))
            if one not in open_ones:
                held.append((one, f"routed to `{route}` by the project (§ 7)" if route else
                             claims.get(one, (UNREAD_CLAIM, "its claim was not read"))[1]))
                continue
            stops, unread = stopped.get(one, ([], None))
            only = [label for label in self.yielding if f"held back by `{label}`" in stops]
            if not stops and not unread:
                got["free"].append(one)
            elif stops and len(only) == len(stops):
                last.append(one)
                got["labelled"][one] = "; ".join(stops)
            else:
                held.append((one, "; ".join(stops) or f"what holds it went unread: {unread}"))
        named = at_once(self.name, [one for one, _why in held])
        got["held"] = [{"item": _bare(one), "named": shown, "why": why}
                       for (one, why), shown in zip(held, named)]
        got["free"].extend(last)
        return got

    def unoffered(self, found: _Free, items: Sequence[str]) -> list[Stopped]:
        return [{"item": _bare(one), "named": self.name(one), "why": "; ".join(
            [*filter(None, [found["labelled"].get(one)]), "the ordering does not offer it"])}
                for one in items]

    def in_milestone(self, value: str) -> _Free:
        members, why = self.members_of(value)
        if members is None:
            return {"free": [], "labelled": {}, "held": [], "unread": why, "cut": False}
        routed = {_bare(one["item"]): one["routed"] for one in members}
        unplaced = [one["item"] for one in members if one["unplaced"]]
        members = [one for one in members if not one["unplaced"]]
        offered = _within(self.candidates or [], members)
        got = self.sift(offered, routed)
        seen = {_bare(one) for one in offered}
        rest = [one["item"] for one in members if one["open"] and _bare(one["item"]) not in seen]
        left = self.sift(rest, routed)
        got["held"].extend(left["held"])
        got["held"].extend(self.unoffered(left, left["free"]))
        got["held"].extend({"item": _bare(one), "named": self.name(one),
                            "why": "its status could not be placed, so whether it is done is unread"}
                           for one in unplaced)
        return got

    def anywhere(self) -> _Free:
        candidates = self.candidates or []
        return self.sift(candidates, self.ask.routes(self.root, candidates),
                         starts.CANDIDATES_READ)

    def named(self, items: Sequence[str], current: starts.Current) -> _Free:
        offered = None if self.candidates is None else {_bare(one) for one in self.candidates}
        routed = self.ask.routes(self.root, items)
        asks: dict[str, str] = {}
        planned: set[str] = set()
        unread: list[str] = []
        for value in current["open"]:
            members, why = self.members_of(value)
            if members is None:
                unread.append(f"whether it is planned into {_called(current, value)} is unread: "
                              f"{why}")
            here = [one for one in members or [] if any(_bare(one["item"]) == _bare(item)
                                                        for item in items)]
            for one in here:
                routed[_bare(one["item"])] = one["routed"]
                planned.add(_bare(one["item"]))
            if here and value != current["value"]:
                blocked = self.ask.branching(self.root, value)
                if blocked:
                    asks.update({_bare(one["item"]): blocked for one in here})
        if unread:
            asks.update({_bare(one): "; ".join(unread) for one in items
                         if _bare(one) not in planned})
        got = self.sift([one for one in items if _bare(one) not in asks], routed)
        got["held"].extend({"item": _bare(one), "named": self.name(one), "why": asks[_bare(one)]}
                           for one in items if _bare(one) in asks)
        if offered is not None:
            got["held"].extend(self.unoffered(
                got, [one for one in got["free"] if _bare(one) not in offered]))
            got["free"] = [one for one in got["free"] if _bare(one) in offered]
        return got


def _same(one: Optional[str], other: Optional[str]) -> bool:
    return (one or "").casefold() == (other or "").casefold()


def _called(current: starts.Current, value: str) -> str:
    return current["names"].get(value, value)


def _older(landing: Landing, since: tuple[Optional[datetime.datetime], str]) -> Optional[str]:
    if not landed_since(landing, since[0]):
        return None
    if since[0] is None:
        return (f"when the plan was stated, `{since[1]}`, is not a time with its zone, so whether "
                "a change has landed since is unread")
    if landing["why"] is not None:
        return f"whether a change has landed since the plan is unread: {landing['why']}"
    counted = "a change has" if landing["count"] is None else f"{landing['count']} change(s) have"
    return (f"the plan is older than the latest change: {counted} landed on "
            f"`{landing['branch']}` since {since[1]}, the latest at {landing['at']}")


def _plan_shown(plan: save.Plan, steps: Sequence[str], where: str, home: str) -> list[str]:
    confirmed = plan.get("confirmed")
    stands = f", said to still stand {confirmed['said']}," if confirmed else ""
    return [
        f"A plan stated {plan['stated']}{stands} is recorded {where}:",
        *(f"{place}. {step}" for place, step in enumerate(steps, start=1)),
        "The start left the plan as it is. The person drops it by saying so, and their word is "
        f'recorded with `python3 "{HERE / "save.py"}" retire-plan --standing-in "{home}" '
        '--said "<when they said it, ISO 8601 with its zone>" --word "<their words>"`.',
    ]


def _held_lines(held: Sequence[Stopped]) -> list[str]:
    return [f"- {one['named']}: {one['why']}." for one in held]


def _takes(got: Decision, found: _Free, why: str, name: Namer) -> Decision:
    got["take"], got["fall_through"] = found["free"][0], found["free"][1:]
    got["exit"], got["held"] = GOES_ON, found["held"]
    got["report"].append(f"The start takes {name(found['free'][0])}, {why}.")
    if found["held"]:
        got["report"].extend(["Not taken:", *_held_lines(found["held"])])
    return got


def _ends(got: Decision, *why: str) -> Decision:
    got["take"], got["take_step"], got["fall_through"] = None, None, []
    got["exit"] = ENDS
    got["report"].extend([*why, "The start ends here. Nothing was claimed."])
    return got


def _milestone_ends(got: Decision, value: str, found: _Free, current: bool) -> Decision:
    got["held"] = found["held"]
    is_it = f"{value} is the current milestone" if current else f"The plan names {value}"
    if found["unread"] is not None:
        return _ends(got, f"{is_it}, and its issues could not be read: {found['unread']}.")
    if not found["held"]:
        return _ends(got, f"{is_it}. It has no open issue left and is not closed yet. Closing it "
                          "is what moves the work on.")
    return _ends(got, f"{is_it}, and none of its open issues can be taken:",
                 *_held_lines(found["held"]))


def _by_plan(got: Decision, plan: save.Plan, work: _Work, current: starts.Current,
             values: list[str], read: Titler, done: Finished,
             released: Released) -> Optional[Decision]:
    ask, name = work.ask, work.name
    prefix = f"{item_names.project_key(work.root)}-"
    real = [*(work.candidates or []),
            *(one for step in plan["steps"] for one in identifiers_in(step)
              if one.isdigit() or one.startswith(prefix) or read(one)[0] is not None)]
    place, items, valued = current_step(plan["steps"], values, real, done, released)
    got["row"] = ROW_NEITHER
    if place is None:
        got["report"].append("No step of it names an issue or a milestone still to work, so the "
                             "start did not act on it.")
        return None
    if items:
        found = work.named(items, current)
        if found["free"]:
            got["row"], got["take_step"] = ROW_ISSUE, place
            taken = _takes(got, found, f"which step {place} of the plan names", name)
            seen = {_bare(one) for one in found["free"]}
            if current["state"] == starts.NO_ORDER:
                taken["fall_through"].extend(
                    one for one in work.anywhere()["free"] if _bare(one) not in seen)
            if current["value"] is not None:
                others = work.in_milestone(current["value"])
                if others["unread"] is not None:
                    taken["report"].append(
                        f"No other issue is left to go on to if this one is refused: the issues of "
                        f"{_called(current, current['value'])}, the current milestone, could not be "
                        f"read: {others['unread']}.")
                taken["fall_through"].extend(
                    one for one in others["free"] if _bare(one) not in seen)
            return taken
        got["report"].extend([f"The start did not act on step {place} of the plan. Nothing it "
                              "names can be taken:", *_held_lines(found["held"])])
        return None
    if len(valued) != 1:
        got["report"].append(f"The start did not act on step {place} of the plan, which names "
                             f"{', '.join(valued)} and does not say which is the work.")
        return None
    if current["state"] == starts.NO_ORDERING:
        got["report"].append(f"The start did not act on step {place} of the plan, which names "
                             f"{valued[0]}: the project keeps no ordering to take its issues in.")
        return None
    value = next((one for one in current["open"]
                  if _same(one, valued[0]) or _same(_called(current, one), valued[0])), None)
    if current["state"] == starts.ORDER_READ and value is None:
        got["report"].append(f"The start did not act on step {place} of the plan: {valued[0]}, "
                             "which it names, is not open.")
        return None
    value = value or valued[0]
    called = _called(current, value)
    since = plan_since(plan)
    older = _older(ask.landing(work.root)(value, since[0]), since)
    if older is not None:
        got["row"] = ROW_OLDER
        got["report"].append(f"The start did not act on step {place} of the plan, which names "
                             f"{called}: {older}.")
        return None
    if not _same(value, current["value"]):
        blocked = ask.branching(work.root, value)
        if blocked:
            got["report"].append(f"The start did not act on step {place} of the plan, which names "
                                 f"{called}: {blocked}.")
            return None
    got["row"], got["take_step"], got["milestone"] = ROW_MILESTONE, place, value
    found = work.in_milestone(value)
    if not found["free"]:
        return _milestone_ends(got, called, found, _same(value, current["value"]))
    return _takes(got, found, f"the first free issue of {called}, which step {place} of the plan "
                              "names", name)


def decide(root: str, named: Optional[str] = None, readings: Optional[Readings] = None) -> Decision:
    ask = readings or Readings()
    got: Decision = {
        "case": NAMED, "exit": GOES_ON, "row": None, "plan": None, "plan_path": None,
        "stated_on": None, "from_checkout": False, "unestablished": None, "steps_named": [],
        "milestone": None, "take": None, "take_step": None, "fall_through": [], "held": [],
        "report": [],
    }
    if named:
        got["report"] = ["The item named on the invocation chose the work: neither the plan nor "
                         f"the order of milestones is read against it ({CITATION})."]
        return got
    found = ask.plan(root)
    got["plan_path"], got["stated_on"] = found["path"], found["stated_on"]
    got["from_checkout"] = found["from_checkout"]
    unread = found["unestablished"]
    if unread is None and found["path"] is None:
        # ⛔ Where git placed no repository at the skills root, whether a plan is recorded could
        # not be asked, which is not a plan known to be absent.
        unread = (f"git placed no repository at {root!r}, so whether a plan is recorded there "
                  "could not be asked")
    current = ask.current(root)
    if unread:
        got["case"], got["unestablished"] = UNREAD_PLAN, unread
        why = [f"The plan could not be read: {unread}. That is not *no plan*."]
        if current["state"] in (starts.ORDER_MISSING, starts.ORDER_UNREAD):
            why.append(f"The order of milestones could not be read: {current['why']}.")
        return _ends(got, *why)
    read = held_titles(ask.titles(root))
    name = namer_from(read)
    plan = found["plan"]
    done, released = ask.finished(root), ask.released(root)
    values: list[str] = []
    if plan is None:
        got["case"] = NO_PLAN
        got["report"].append("No plan is recorded.")
    else:
        where = where_stated(found["stated_on"], found["from_checkout"])
        grouping = ask.grouper(root)
        values = grouping["values"]
        all_done = spent(plan["steps"], spent_values(grouping), done, released)
        if all_done is not None:
            got["case"] = NO_PLAN
            got["report"].append(spent_said(plan, where, all_done, name))
            plan = None
        else:
            got["case"], got["plan"] = RECORDED, plan
            got["steps_named"] = _steps_named(plan["steps"], read, item_names.project_key(root))
            got["report"].extend(_plan_shown(plan, got["steps_named"], where,
                                             plan_home(root, found["from_checkout"])))
    if current["state"] == starts.ORDER_MISSING:
        return _ends(got, f"The order of milestones cannot be used: {current['why']}.")
    if current["state"] == starts.ORDER_UNREAD:
        return _ends(got, f"The order of milestones could not be read: {current['why']}.")
    candidates: Optional[list[str]] = None
    if current["state"] != starts.NO_ORDERING:
        candidates, why_unread = ask.orderer(root)
        if candidates is None:
            return _ends(got, f"The ordering could not be read: {why_unread}.")
    work = _Work(root, ask, candidates, name)
    if work.gate is None and work.ungated:
        got["report"].append("What the project's readiness list stops on was not checked here: "
                             f"{work.ungated}. The start's own gate still asks it.")
    got["milestone"] = current["value"]
    if plan is not None:
        answered = _by_plan(got, plan, work, current, values, read, done, released)
        if answered is not None:
            return answered
        got["milestone"] = current["value"]
    if current["state"] == starts.NO_ORDERING:
        got["exit"] = ASKS_ITEM
        got["report"].append("The project keeps no ordering, so there is no first issue to take, "
                             f"and an item is asked for by its identifier ({CITATION}).")
        return got
    if current["state"] == starts.NO_ORDER:
        anywhere = work.anywhere()
        if anywhere["free"]:
            return _takes(got, anywhere, "the first free issue of the ordering", name)
        got["held"] = anywhere["held"]
        past = ([f"The rest, past the first {starts.CANDIDATES_READ} asked, were not checked."]
                if anywhere["cut"] else [])
        return _ends(got, "The ordering offers no issue that can be taken" + (
            ":" if anywhere["held"] else "."), *_held_lines(anywhere["held"]), *past)
    if current["value"] is None:
        return _ends(got, "No milestone is open, so there is no current one to work.")
    in_it = work.in_milestone(current["value"])
    if not in_it["free"]:
        return _milestone_ends(got, _called(current, current["value"]), in_it, True)
    return _takes(got, in_it, f"the first free issue of {_called(current, current['value'])}, the "
                              "current milestone", name)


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


def _in(*items: str, routed: tuple[str, ...] = ()) -> list[Member]:
    return [{"item": one, "open": True, "unplaced": False,
             "routed": "planted-carrier" if one in routed else None}
            for one in items]


def _recorded_at(stated: str, *steps: str, confirmed: Optional[str] = None) -> Reader:
    def reader(root: str) -> save.PlanReading:
        plan = _plan(*steps)
        plan["stated"] = stated
        if confirmed is not None:
            plan["confirmed"] = {"said": confirmed, "recorded": confirmed}
        return {"path": "/planted/plan.json", "plan": plan, "stated_on": "main",
                "from_checkout": False, "unestablished": None}
    return reader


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


SpentReading = Callable[[list[str], list[str], Optional[Finished]],
                        Optional[list[tuple[str, str]]]]


def _never_spent(steps: list[str], values: list[str], finished: Optional[Finished],
                 released: Optional[Released] = None) -> Optional[list[tuple[str, str]]]:
    """The planted violation's reading: no plan is ever spent."""
    return None


def _finished(done: Mapping[str, str]) -> Finished:
    """A tracker placing each item in `done` at its terminal role, under the status word given."""
    return lambda identifier: done.get(_bare(identifier))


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


_TITLES = {"5": "Pace the waits", "12": "Read the plan first", "13": "Name work by title",
           "14": "Name the held one", "30": "Work of the next milestone"}
_STEP = "work on 0.2.0"


def _titles(identifier: str) -> tuple[Optional[str], Optional[str]]:
    """A tracker holding five titles, and saying no for any other item."""
    held = _TITLES.get(identifier)
    return (held, None) if held else (None, "planted: the tracker said no")


def _gate(item: str) -> tuple[list[str], list[str], Optional[str]]:
    """A readiness list holding 13 behind 5 and 14 by a label, admitting the rest."""
    return {"13": ([], ["5"], None),
            "14": (["held back by `hands-on`"], [], None)}.get(item, ([], [], None))


def _no_plan(root: str) -> save.PlanReading:
    return {"path": "/planted/plan.json", "plan": None, "stated_on": None, "from_checkout": False,
            "unestablished": None}


def _order(*values: str, state: str = starts.ORDER_READ, why: str = "read",
           ) -> Callable[[str], starts.Current]:
    return lambda _root: {"state": state, "value": values[0] if values else None,
                          "names": {one: one for one in values}, "open": list(values),
                          "missing": [], "why": why}


def _world(plan: Reader = _no_plan, *, queue: Optional[list[str]] = None,
           members: Optional[dict[str, list[Member]]] = None,
           claimed: Optional[dict[str, str]] = None, landing: Optional[Lander] = None,
           current: Optional[Callable[[str], starts.Current]] = None,
           done: Optional[dict[str, str]] = None, branching: Optional[str] = None,
           gating: Optional[Gating] = None, yielding: Sequence[str] = (),
           routes: Optional[dict[str, Optional[str]]] = None) -> Readings:
    held = ({"0.2.0": _in("5", "12"), "0.3.0": _in("30")} if members is None else members)
    known = {one["item"]: one["routed"] for some in held.values() for one in some}
    return Readings(
        plan=plan, current=current or _order("0.2.0", "0.3.0"),
        orderer=_ordering_of(["5", "12", "30"] if queue is None else queue),
        titles=lambda _root: _titles, gating=gating or (lambda _root: (_gate, "")),
        yielding=lambda _root: list(yielding), claims=_claims(claimed or {}),
        grouper=_grouping("0.2.0", "0.3.0"),
        members=_members(held),
        routes=lambda _root, _items: {**known, **(routes or {})},
        finished=lambda _root: _finished(done or {}), released=lambda _root: lambda _value: None,
        landing=lambda _root: landing or _landed(_BEFORE),
        branching=lambda _root, _value: branching)


Decider = Callable[[Readings], Decision]


def _real(ask: Readings) -> Decision:
    return decide("/nowhere", None, ask)


def _said(got: Decision) -> str:
    return "\n".join(got["report"])


def _asks_nothing(got: Decision) -> bool:
    return "question" not in got and "?" not in _said(got) and got["exit"] in (GOES_ON, ENDS)


def _takes_it(got: Decision, item: str, then: Sequence[str] = ()) -> bool:
    return (got["exit"] == GOES_ON and got["take"] == item and got["fall_through"] == list(then)
            and _asks_nothing(got))


def _ended(got: Decision) -> bool:
    return (got["exit"] == ENDS and got["take"] is None and got["fall_through"] == []
            and "Nothing was claimed" in _said(got) and _asks_nothing(got))


def _holds_first_free(decider: Decider) -> bool:
    none = decider(_world(queue=["30", "5", "12"]))
    spent_one = decider(_world(_recorded("finish #13"), done={"13": "Done"}))
    return (_takes_it(none, "5", ["12"]) and none["case"] == NO_PLAN
            and _takes_it(spent_one, "5", ["12"]) and spent_one["case"] == NO_PLAN
            and "is spent" in _said(spent_one))


def _holds_passed_over(decider: Decider) -> bool:
    got = decider(_world(queue=["5", "12", "13", "14", "77"], claimed={"12": "feature/12-x"},
                         members={"0.2.0": _in("5", "12", "13", "14", "77", routed=("5",)),
                                  "0.3.0": _in("30")}))
    return _takes_it(got, "77") and [one["item"] for one in got["held"]] == ["5", "12", "13", "14"]


def _nothing_free() -> Readings:
    return _world(queue=["12", "14", "30"], claimed={"12": "feature/12-x"},
                  members={"0.2.0": _in("12", "13", "14"), "0.3.0": _in("30")})


def _holds_bounded(decider: Decider) -> bool:
    got = decider(_nothing_free())
    held = {one["item"]: one["why"] for one in got["held"]}
    return (_ended(got) and set(held) == {"12", "13", "14"}
            and "feature/12-x" in held["12"] and "blocked by #5" in held["13"]
            and "hands-on" in held["14"]
            and all(f'#{one} "{_TITLES[one]}"' in _said(got) for one in held)
            and "30" not in json.dumps(got))


def _everything(candidates: Sequence[str], _members: Sequence[Member]) -> list[str]:
    return list(candidates)


def _unbounded(ask: Readings) -> Decision:
    module = sys.modules[__name__]
    held = _within
    setattr(module, "_within", _everything)  # noqa: B010
    try:
        return _real(ask)
    finally:
        setattr(module, "_within", held)  # noqa: B010


def _holds_refused_claim(decider: Decider) -> bool:
    first = decider(_world(queue=["5", "30", "12"]))
    after = decider(_world(queue=["5", "30", "12"], claimed={"5": "feature/5-x"}))
    last = decider(_world(claimed={"5": "feature/5-x", "12": "feature/12-x"}))
    return (_takes_it(first, "5", ["12"]) and _takes_it(after, "12") and _ended(last)
            and "30" not in json.dumps(last))


def _holds_empty(decider: Decider) -> bool:
    got = decider(_world(queue=["30"], members={"0.2.0": [], "0.3.0": _in("30")},
                         branching="planted: a claim there asks about the release branch"))
    return (_ended(got) and "It has no open issue left and is not closed yet" in _said(got)
            and "30" not in json.dumps(got) and "release branch" not in _said(got))


def _holds_named(decider: Callable[[Readings], Decision]) -> bool:
    asked: list[str] = []

    def reader(root: str) -> save.PlanReading:
        asked.append(root)
        return _no_plan(root)

    def order(root: str) -> starts.Current:
        asked.append(root)
        return _order("0.2.0")(root)

    got = decider(_world(reader, current=order))
    return not asked and got["case"] == NAMED and got["exit"] == GOES_ON and got["take"] is None


def _shows_plan(got: Decision, *steps: str) -> bool:
    said = _said(got)
    return (PLANTED_STATED in said and "retire-plan" in said and got["case"] == RECORDED
            and all(f"{place}. {step}" in said for place, step in enumerate(steps, start=1)))


def _holds_row_issue(decider: Decider) -> bool:
    got = decider(_world(_recorded("then #12")))
    later = decider(_world(_recorded("then #30")))
    return (_takes_it(got, "12", ["5"]) and got["row"] == ROW_ISSUE and got["take_step"] == 1
            and _shows_plan(got, 'then #12 "Read the plan first"') and _takes_it(later, "30",
                                                                               ["5", "12"]))


def _holds_row_milestone(decider: Decider) -> bool:
    got = decider(_world(_recorded(_STEP)))
    later = decider(_world(_recorded("work on 0.3.0")))
    none = decider(_world(_recorded(_STEP), claimed={"5": "feature/5-x", "12": "feature/12-x"}))
    return (_takes_it(got, "5", ["12"]) and got["row"] == ROW_MILESTONE and _shows_plan(got, _STEP)
            and _takes_it(later, "30") and later["milestone"] == "0.3.0"
            and _ended(none) and _shows_plan(none, _STEP) and "30" not in json.dumps(none["held"]))


def _holds_row_older(decider: Decider) -> bool:
    step = "work on 0.3.0"
    got = decider(_world(_recorded(step), landing=_landed(_AFTER, count=57)))
    unread = decider(_world(_recorded(step), landing=_landed(None, "planted: the fetch failed")))
    unzoned = decider(_world(_recorded_at("2026-12-14 20:14", step)))
    said = "2026-12-19T10:00:00+00:00"
    confirmed = decider(_world(_recorded_at(PLANTED_STATED, step, confirmed=said),
                               landing=_landed(_AFTER)))
    return (_takes_it(got, "5", ["12"]) and got["row"] == ROW_OLDER and _shows_plan(got, step)
            and "older than the latest change: 57 change(s)" in _said(got)
            and _takes_it(unread, "5", ["12"]) and "planted: the fetch failed" in _said(unread)
            and _takes_it(unzoned, "5", ["12"]) and "not a time with its zone" in _said(unzoned)
            and _takes_it(confirmed, "30") and f"still stand {said}" in _said(confirmed))


def _holds_row_neither(decider: Decider) -> bool:
    cases: list[tuple[str, Readings, str]] = [
        ("upkeep", _world(_recorded("upkeep")), "names an issue or a milestone still to work"),
        ("leave 0.2.0 for 0.3.0", _world(_recorded("leave 0.2.0 for 0.3.0")),
         "does not say which is the work"),
        ('finish #14 "Name the held one"',
         _world(_recorded("finish #14"), queue=["5", "12", "14", "30"]), "hands-on"),
        ('finish #13 "Name work by title"', _world(_recorded("finish #13")),
         "blocked by #5"),
        ('finish #14 "Name the held one" in 0.3.0',
         _world(_recorded("finish #14 in 0.3.0"), queue=["5", "12", "14", "30"]), "hands-on"),
        ("work on 0.3.0", _world(_recorded("work on 0.3.0"), branching="planted: would ask"),
         "planted: would ask"),
        ('then #30 "Work of the next milestone"',
         _world(_recorded("then #30"), branching="planted: would ask"), "planted: would ask"),
    ]
    for step, ask, words in cases:
        got = decider(ask)
        if not (_takes_it(got, "5", ["12"]) and got["row"] == ROW_NEITHER
                and _shows_plan(got, step) and words in _said(got)
                and "did not act on" in _said(got)):
            return False
    return True


def _holds_missing(decider: Decider) -> bool:
    why = ("milestone 0.2.1 is open and the order does not place it. Add it to "
           "`ordering.record.sequence` in `/p/.claude/mjolnir.yaml`, line 9, in the place it has")
    order = _order(state=starts.ORDER_MISSING, why=why)
    none = decider(_world(current=order))
    over = decider(_world(_recorded("then #12"), current=order))
    return (_ended(none) and why in _said(none) and _ended(over) and why in _said(over)
            and _shows_plan(over, 'then #12 "Read the plan first"'))


def _holds_unread(decider: Decider) -> bool:
    def broken(root: str) -> save.PlanReading:
        return {**_no_plan(root), "unestablished": "planted: not JSON"}

    order = _world(current=_order(state=starts.ORDER_UNREAD, why="planted: no listing"))
    queue = _world()
    queue.orderer = _ordering_of(None)
    issues = _world()
    issues.members = lambda _root, _value: (None, "planted: no members")
    ungated = decider(_world(gating=lambda _root: (None, "planted: no list read")))
    far = _world(_recorded("then #30"))
    near = far.members
    far.members = lambda root, value: ((None, "planted: no 0.3.0") if value == "0.3.0"
                                       else near(root, value))
    astray = decider(far)
    alone = _world(_recorded("then #30"))
    alone.members = lambda root, value: ((None, "planted: no 0.2.0") if value == "0.2.0"
                                         else near(root, value))
    lone = decider(alone)
    got = [decider(order), decider(queue), decider(_world(broken)), decider(issues)]
    words = ["planted: no listing", "planted: unread", "planted: not JSON", "planted: no members"]
    return (all(_ended(one) and word in _said(one) and "identifier" not in _said(one)
                for one, word in zip(got, words))
            and got[2]["case"] == UNREAD_PLAN
            and "planted: no list read" in _said(ungated) and "was not checked here" in _said(ungated)
            and _takes_it(astray, "5", ["12"]) and "planted: no 0.3.0" in _said(astray)
            and _takes_it(lone, "30") and "planted: no 0.2.0" in _said(lone))


def _holds_no_order(decider: Decider) -> bool:
    first = decider(_world(queue=["13", "30", "5"], current=_order(state=starts.NO_ORDER)))
    none = decider(_world(queue=["13"], current=_order(state=starts.NO_ORDER)))
    asks = decider(_world(current=_order(state=starts.NO_ORDERING)))
    routed = decider(_world(current=_order(state=starts.NO_ORDER), queue=["30", "5"],
                            routes={"30": "planted-carrier"}))
    over = decider(_world(_recorded(_STEP), current=_order(state=starts.NO_ORDERING)))
    return (_takes_it(first, "30", ["5"]) and _ended(none) and _takes_it(routed, "5")
            and over["exit"] == ASKS_ITEM and "keeps no ordering to take" in _said(over)
            and "planted-carrier" in _said(routed) and asks["exit"] == ASKS_ITEM
            and asks["take"] is None and "by its identifier" in _said(asks))


def _holds_label_named(decider: Decider) -> bool:
    got = decider(_world(queue=["5"], claimed={"5": "feature/5-x"},
                         members={"0.2.0": _in("5", "14")}, yielding=["hands-on"]))
    why = {one["item"]: one["why"] for one in got["held"]}
    return (_ended(got) and "hands-on" in why["14"]
            and "the ordering does not offer it" in why["14"])


def _holds_step_unread(decider: Decider) -> bool:
    got = decider(_world(_recorded("finish #99", "then #12")))
    return (_takes_it(got, "5", ["12"]) and got["take_step"] is None
            and "did not act on step 1" in _said(got) and "#99" in _said(got))


def _holds_unordered_falls_through(decider: Decider) -> bool:
    got = decider(_world(_recorded("then #12"), queue=["5", "12"],
                         current=_order(state=starts.NO_ORDER)))
    return _takes_it(got, "12", ["5"])


def _holds_yielding_last(decider: Decider) -> bool:
    members = {"0.2.0": _in("14", "5")}
    both = decider(_world(queue=["14", "5"], members=members, yielding=["hands-on"]))
    alone = decider(_world(queue=["14", "5"], members=members, yielding=["hands-on"],
                           claimed={"5": "feature/5-x"}))
    return _takes_it(both, "5", ["14"]) and _takes_it(alone, "14")


class _Listing:
    def __init__(self, held: object, *, performed: bool = True, failed: bool = False) -> None:
        self.performed, self.failed, self.result = performed, failed, held
        self.detail = "planted: said no"
        self.by_value: dict[str, object] = {}
        self.unplaceable: set[int] = set()

    def implements(self, operation: str, /) -> bool:
        return True

    def invoke(self, operation: str, *args: object, **kwargs: object) -> "_Listing":
        return self

    def current_in(self, grouping: Optional[str] = None) -> "_Listing":
        return self

    def open_in(self, grouping: Optional[str] = None) -> "_Listing":
        return self

    def items_in(self, grouping: Optional[str] = None, *args: object,
                 **kwargs: object) -> "_Listing":
        return _Listing(self.by_value.get(str(args[0]), {"items": []}))

    def standing(self, role: str, item: "config.Value") -> "config.Block":
        import config  # noqa: PLC0415

        if isinstance(item, dict) and item.get("number") in self.unplaceable:
            raise config.ConfigError("work_item.type", "planted: unread")
        return {"closed": isinstance(item, dict) and item.get("state") == "closed"}

    def roles_before(self, role: str, item: object = None, /) -> list[str]:
        return []

    def differs_by_type(self) -> bool:
        return False

    def deploy_moves(self, role: str, item: object, /) -> Optional[str]:
        return None

    def class_writer(self, role: str, item: object = None, paths: Optional[Sequence[str]] = None,
                     /) -> tuple[Optional[str], Optional[str], bool]:
        return None, None, False


class _Project:
    groupings: Mapping[str, "config.Block"] = {}
    views: Mapping[str, starts.Rooted] = {}

    def __init__(self, root: str, **record: "config.Value") -> None:
        self.skills_root = root
        self.record = record

    def get(self, path: str, /) -> "config.Value":
        return self.record.get(path.rsplit(".", 1)[-1])

    def route_for(self, values: list[str]) -> "config.Block":
        return {"routed": False}


def _milestones(placed: Sequence[str], loose: Sequence[str] = ()) -> _Listing:
    return _Listing({"open": [{"value": one, "name": one} for one in placed],
                     "unplaced": [{"value": one, "name": one} for one in loose]})


def _check_members(suite: _Suite) -> None:
    import config  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415

    class Routes(_Project):
        def route_for(self, values: list[str]) -> "config.Block":
            return {"routed": "theirs" in values, "carrier": "planted-carrier"}

    class Places(_Listing):
        def __init__(self, listing: "config.Block") -> None:
            super().__init__(listing)
            self.by_value["0.2.0"] = listing

        def short_of(self, role: str, items: list["config.Value"]) -> "config.Block":
            return {"short": [{"item": 8}, {"item": 9}], "unanswered": [{"item": 7}]}

    project = Routes("/nowhere", grouping="grouping", carrier_routes=[{"label": "theirs"}])
    listing: "config.Block" = {"items": [{"number": 7}, {"number": 8}, {
        "number": 9, "labels": [{"name": "theirs"}]}]}
    real = config.load, port.load

    def decided(held: "config.Block", state: str = starts.ORDER_READ) -> Decision:
        def loads(_root: str) -> Routes:
            return project

        def opens(_root: str) -> Places:
            return Places(held)

        setattr(config, "load", loads)
        setattr(port, "load", opens)
        try:
            ask = _world(queue=["9", "7"], current=_order("0.2.0", state=state))
            ask.members, ask.routes = read_members, read_routes
            return _real(ask)
        finally:
            setattr(config, "load", real[0])
            setattr(port, "load", real[1])

    got = decided(listing)
    suite.ok("⛔ an issue whose status could not be placed is held and named, never read as closed",
             _ended(got) and "could not be placed" in _said(got) and "#7" in _said(got)
             and "no open issue left" not in _said(got), _said(got))
    suite.ok("an issue a route matches is named with the carrier it goes to",
             "planted-carrier" in _said(got), _said(got))
    cut = decided({**listing, "at_limit": True})
    suite.ok("⛔ a listing the tracker cut is unread", _ended(cut) and "cut its listing" in _said(cut),
             _said(cut))


def _check_current(suite: _Suite, tmp: str) -> None:
    root = os.path.join(tmp, "order")
    os.makedirs(os.path.join(root, ".claude"))
    Path(root, ".claude", "mjolnir.yaml").write_text(
        "work_item:\n  sequence: no\nordering:\n  # a comment\n  carrier: command\n  record:\n"
        "    order: stated\n    sequence: [\"0.2.0\", \"0.3.0\"]\n", encoding="utf-8")
    stated = _Project(root, carrier="grouping", grouping="grouping", order="stated",
                      sequence=["0.2.0", "0.3.0"])
    dated = _Project(root, carrier="grouping", grouping="grouping", order="tracker")
    read = starts.current_value(stated, _milestones([], ["0.3.0", "0.2.0"]))
    suite.ok("the first open milestone in the stated order is the current one",
             (read["state"], read["value"], read["open"])
             == (starts.ORDER_READ, "0.2.0", ["0.2.0", "0.3.0"]), repr(read))
    missing = starts.current_value(stated, _milestones([], ["0.2.0", "0.2.1", "0.3.0"]))
    suite.ok("⛔ an open milestone the order leaves out is named with the file, the key and its "
             "line, and no milestone is current",
             missing["state"] == starts.ORDER_MISSING and missing["value"] is None
             and missing["missing"] == ["0.2.1"] and "0.2.1" in missing["why"]
             and "`ordering.record.sequence`" in missing["why"] and "line 8" in missing["why"]
             and os.path.join(root, ".claude", "mjolnir.yaml") in missing["why"], repr(missing))
    by_date = starts.current_value(dated, _milestones(["0.3.0", "0.2.0"]))
    undated = starts.current_value(dated, _milestones(["0.3.0"], ["0.2.0"]))
    suite.ok("under the tracker's own order its first is current, and one with no due date is "
             "missing, the line of `order` named",
             by_date["value"] == "0.3.0" and undated["state"] == starts.ORDER_MISSING
             and "due date" in undated["why"] and "line 7" in undated["why"], repr(undated))
    unordered = starts.current_value(_Project(root, carrier="document"), _milestones(["0.2.0"]))
    failed = starts.current_value(stated, _Listing(None, performed=False, failed=True))
    suite.ok("no order stated, a listing that failed and no tracker are each said as what they are",
             unordered["state"] == starts.NO_ORDER and failed["state"] == starts.ORDER_UNREAD
             and "planted: said no" in failed["why"]
             and starts.current_value(stated, None)["state"] == starts.ORDER_UNREAD)
    none_open = starts.current_value(stated, _milestones([]))
    suite.ok("no milestone open reads as none, never as an order unread",
             none_open["state"] == starts.ORDER_READ and none_open["value"] is None)
    unlisted = _Listing(None, performed=False)
    unlisted.by_value = {"0.2.0": {"state": "closed", "items": [{"number": 1}]},
                         "0.3.0": {"items": [{"number": 30}]}}
    walked = starts.current_value(stated, unlisted)
    suite.ok("a tracker that lists no open milestones is walked in the stated order",
             walked["value"] == "0.3.0", repr(walked))
    unlisted.by_value["0.2.0"] = {"state": "open", "items": []}
    empty = starts.current_value(stated, unlisted)
    suite.ok("⛔ one that says an empty milestone is open keeps it current",
             empty["value"] == "0.2.0", repr(empty))
    unlisted.by_value["0.2.0"] = {"items": [{"number": 1, "state": "closed"}], "at_limit": True}
    short = starts.current_value(stated, unlisted)
    suite.ok("⛔ one whose listing was cut with nothing open in it is unread, never passed over",
             short["state"] == starts.ORDER_UNREAD and "0.2.0" in short["why"], repr(short))
    unlisted.by_value["0.2.0"] = {"items": [{"number": 1}]}
    unlisted.unplaceable = {1}
    unread = starts.current_value(stated, unlisted)
    suite.ok("⛔ one whose issues could not be placed is unread, never passed for a later one",
             unread["state"] == starts.ORDER_UNREAD and "0.2.0" in unread["why"], repr(unread))


def _landing_decision(root: str) -> Decision:
    ask = _world(_recorded(_STEP))
    ask.landing = read_landing
    return decide(root, None, ask)


def _check_landings(suite: _Suite, tmp: str) -> None:
    release = os.path.join(tmp, "release")
    os.makedirs(release)
    _origin, one, two = _landing_world(release, absent_default=False)
    _git(two, "checkout", "--quiet", "-b", "release/0.2.0")
    _commit_at(two, _AFTER, "landed on the release after the plan")
    _git(two, "push", "--quiet", "origin", "release/0.2.0")
    on_release = _landing_decision(one)
    suite.ok("⛔ under `ref_prefix`, a commit on the remote's `release/0.2.0` after the plan makes "
             "it older, naming that branch",
             on_release["row"] == ROW_OLDER and "`origin/release/0.2.0`" in _said(on_release),
             _said(on_release))
    default = os.path.join(tmp, "default")
    os.makedirs(default)
    _origin, one, two = _landing_world(default, absent_default=True)
    quiet = _landing_decision(one)
    _commit_at(two, _AFTER, "landed on the default after the plan")
    _git(two, "push", "--quiet", "origin", "main")
    on_default = _landing_decision(one)
    suite.ok("⛔ under `ref_absent: default` the default branch is read, before and after a landing",
             quiet["row"] == ROW_MILESTONE and on_default["row"] == ROW_OLDER
             and "`origin/main`" in _said(on_default), _said(on_default))
    config_text = Path(one, ".claude", "mjolnir.yaml").read_text()
    lone, tree = os.path.join(tmp, "lone"), os.path.join(tmp, "lone-tree")
    subprocess.run(["git", "init", "--quiet", "--initial-branch=main", lone], check=True,
                   capture_output=True)
    _commit_at(lone, _BEFORE, "root, before the plan")
    _git(lone, "worktree", "add", "--quiet", "-b", "feature/2-lone", tree)
    for place in (lone, tree):
        os.makedirs(os.path.join(place, ".claude"), exist_ok=True)
        Path(place, ".claude", "mjolnir.yaml").write_text(config_text)
    _commit_at(tree, _AFTER, "the tree's own work, after the plan, landed nowhere")
    suite.ok("⛔ with no remote, a tree reads the branch its checkout reads, so its own unlanded "
             "commit is no landing",
             _landing_decision(lone)["row"] == _landing_decision(tree)["row"] == ROW_MILESTONE)


def _check_store(suite: _Suite, tmp: str) -> None:
    main, side = _repository(os.path.join(tmp, "store"))
    save.record_plan(main, ["then #12"], PLANTED_STATED, "r")
    located = Path(str(save.plan_path(main)))
    before = located.read_bytes()
    plans: list[tuple[str, ...]] = [("then #12",), (_STEP,), ("work on 0.3.0",), ("upkeep",),
                                    ("finish #14",)]
    unchanged = True
    for steps in plans:
        save.record_plan(main, list(steps), PLANTED_STATED, "r")
        held = located.read_bytes()
        for landing in (_landed(_BEFORE), _landed(_AFTER)):
            got = decide(side, None, _world(save.read_plan, landing=landing))
            unchanged = unchanged and located.read_bytes() == held and _asks_nothing(got) \
                and PLANTED_STATED in _said(got) and got["from_checkout"]
    suite.ok("⛔ no row of the table writes the plan's file or asks, each showing the plan",
             unchanged and bool(before))
    shown = next(one for one in _said(got).split("`") if "retire-plan" in one)
    words = shlex.split(shown)
    answered = {"--said": "2026-12-22T10:00:00+00:00", "--word": "drop that plan"}
    filled = [answered.get(words[at - 1], word) for at, word in enumerate(words)]
    ran = subprocess.run([sys.executable, *filled[1:]], capture_output=True, text=True, check=False)
    after = decide(side, None, _world(save.read_plan))
    suite.ok("the command shown in a tree drops the plan in the main checkout, and the next start "
             "reads none",
             os.path.realpath(words[words.index("--standing-in") + 1]) == os.path.realpath(main)
             and ran.returncode == 0 and after["case"] == NO_PLAN, ran.stderr)
    broken = Path(str(save.plan_path(side)))
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text("{ not json", encoding="utf-8")
    unread = decide(side, None, _world(save.read_plan))
    nowhere = os.path.join(tmp, "nowhere")
    os.makedirs(nowhere)
    suite.ok("⛔ a plan file that is not JSON, and a root git places no repository at, end the "
             "start as unread, never as no plan",
             unread["case"] == UNREAD_PLAN and _ended(unread)
             and decide(nowhere, None, _world(save.read_plan))["case"] == UNREAD_PLAN)
    with contextlib.redirect_stdout(io.StringIO()):
        cli = main_cli(["read", "--root", main])
        named = main_cli(["read", "--root", main, "--named", "7"])
    suite.ok("the command line ends over a root with no configuration, and goes on over a named "
             "item", cli == ENDS and named == GOES_ON, f"{cli} {named}")
    no_gate, why_none = read_gate(main)
    unconfigured, why = read_ordering(main)
    suite.ok("a root with no configuration yields no gate and no ordering, each said why",
             no_gate is None and bool(why_none) and unconfigured is None and bool(why))


def _check_steps(suite: _Suite) -> None:
    key = "KEY" + "-7"
    suite.ok("identifiers are found as a tracker writes them, and nothing else",
             identifiers_in(f"then #12, {key} and v0.2-3 on 2026-12-11 &#39;") == ["12", key])
    suite.ok("a milestone is named as a whole word, a closing full stop included",
             values_in("works on 0.2.0.", ["0.2.0"]) == ["0.2.0"]
             and values_in("on 10.2.0 and 0.2.0-dev", ["0.2.0"]) == [])
    done = _finished({"12": "Done"})
    suite.ok("a step whose items are all done is passed over, and no other",
             current_step(["complete #12", "then #13"], [], None, done) == (2, ["13"], [])
             and current_step(["complete #12 and #13"], [], None, done) == (1, ["12", "13"], []))
    released = released_from(_Marks(), "grouping")
    suite.ok("a step naming a released milestone is passed over; open, failed or absent is not",
             current_step(["work 0.2.0", "then #12"], ["0.2.0"], None, None, released)[0] == 2
             and all(current_step([f"work {one}", "then #12"], [one], None, None, released)[0] == 1
                     for one in ("0.3.0", "failed", "absent", "raises")))
    suite.ok("released is a performed answer saying so", _holds_released_read(released_from))
    suite.ok("done is the port's `reached` at terminal, never the word `Done`",
             _holds_terminal_read(lambda tracker: finished_from(tracker, "/nowhere")))
    shipped: Released = lambda value: "reads released" if value == "0.2.0" else None
    suite.ok("a plan is spent where every work step is finished and none is owed after it",
             spent(["finish #12", "then wait while 0.2.0 ships"], ["0.2.0"], done, shipped)
             == [("12", "Done")]
             and spent(["finish #12", "then the release"], [], done) is None
             and spent(["finish #12", "then 0.2.0"], ["0.2.0"], done) is None
             and spent(["finish #12"], None, done) is None)
    asked: list[str] = []

    def recording(identifier: str) -> tuple[Optional[str], Optional[str]]:
        asked.append(identifier)
        return _titles(identifier)

    steps = _steps_named(["land PR 598, then " + "UTF" + "-8 and #12"], recording, None)
    suite.ok("a step's work named in words is titled, and a token that is no item is not asked "
             "about", asked == ["12", "598"] and item_names.bare(steps[0]) == [], repr(steps))


def self_test() -> int:
    suite = _Suite()
    print("Each case is shown a planted violation it must redden on, then the rule is held.\n")
    print("planted violations:")

    def asks(ask: Readings) -> Decision:
        got = _real(ask)
        if got["take"]:
            got["report"].append("Which work does this start take?")
        return got

    def bounds_nothing(ask: Readings) -> Decision:
        read = ask.members

        def every(root: str, _value: str) -> tuple[Optional[list[Member]], str]:
            return [*(read(root, "0.2.0")[0] or []), *(read(root, "0.3.0")[0] or [])], "read"

        ask.members = every
        return _real(ask)

    def claims_unread(ask: Readings) -> Decision:
        ask.claims = _claims({})
        return _real(ask)

    def ungated(ask: Readings) -> Decision:
        ask.gating = lambda _root: (None, "planted: no list read")
        return _real(ask)

    def plan_ignored(ask: Readings) -> Decision:
        ask.plan = _no_plan
        return _real(ask)

    def landing_ignored(ask: Readings) -> Decision:
        ask.landing = lambda _root: _landed(_BEFORE)
        return _real(ask)

    def missing_placed_last(ask: Readings) -> Decision:
        ask.current = _order("0.2.0", "0.3.0", "0.2.1")
        return _real(ask)

    def unread_as_empty(ask: Readings) -> Decision:
        ask.orderer = _ordering_of(["5"])
        return _real(ask)

    def branch_unasked(ask: Readings) -> Decision:
        ask.branching = lambda _root, _value: None
        return _real(ask)

    violations: list[tuple[str, Callable[[Decider], bool], Decider]] = [
        ("a start that asks which work to take", _holds_first_free, asks),
        ("⛔ a start whose bound to the current milestone is taken away", _holds_bounded,
         _unbounded),
        ("an empty milestone passed for the next one", _holds_empty, bounds_nothing),
        ("a claimed issue taken", _holds_passed_over, claims_unread),
        ("a stopped issue taken", _holds_passed_over, ungated),
        ("a refused claim that goes on to a later milestone", _holds_refused_claim, _unbounded),
        ("a plan's issue passed over", _holds_row_issue, plan_ignored),
        ("a plan's milestone passed over", _holds_row_milestone, plan_ignored),
        ("a landing since the plan left unread", _holds_row_older, landing_ignored),
        ("a plan that would raise the release-branch question", _holds_row_neither, branch_unasked),
        ("an open milestone the order leaves out placed last", _holds_missing, missing_placed_last),
        ("an ordering that went unread taken for a read one", _holds_unread, unread_as_empty),
        ("the plan and the order read against a named issue", _holds_named, _real),
    ]
    for label, check, planted in violations:
        suite.ok(f"{label} is caught", not check(planted), "the check held it")
    free_one = _unbounded(_nothing_free())
    suite.ok("⛔ and that planted start takes the free issue of the next milestone",
             free_one["take"] == "30", repr(free_one["take"]))

    print("\nthe rule, held:")
    suite.ok("with no plan, or a spent one, the first free issue of the current milestone is taken "
             "and nothing is asked", _holds_first_free(_real))
    suite.ok("a routed, a claimed and a stopped issue are passed over, each named with why",
             _holds_passed_over(_real))
    suite.ok("⛔ nothing free in the current milestone ends the start, each open issue named with "
             "what holds it and the later free one nowhere", _holds_bounded(_real))
    suite.ok("a refused claim goes to the milestone's next free issue, and past the last it ends",
             _holds_refused_claim(_real))
    suite.ok("⛔ a milestone open with no open issue ends the start, saying it is not closed yet",
             _holds_empty(_real))
    suite.ok("an issue named goes on, with neither the plan nor the order read",
             _holds_named(lambda ask: decide("/nowhere", "30", ask)))
    suite.ok("plan row: a free issue the step names is taken", _holds_row_issue(_real))
    suite.ok("plan row: a milestone with nothing landed since is worked, or ends the start",
             _holds_row_milestone(_real))
    suite.ok("plan row: a landing since, or one unread, works the current milestone and says so",
             _holds_row_older(_real))
    suite.ok("plan row: anything else works the current milestone, the step not acted on said",
             _holds_row_neither(_real))
    suite.ok("⛔ an open milestone missing from the order ends the start, the repair named",
             _holds_missing(_real))
    suite.ok("an order, an ordering, a plan or a milestone's issues unread end it with the reason",
             _holds_unread(_real))
    suite.ok("no order between milestones takes the ordering's first free issue, and no ordering "
             "asks for one by its identifier", _holds_no_order(_real))
    suite.ok("an issue held only by a yielding label comes last", _holds_yielding_last(_real))
    suite.ok("⛔ one the ordering leaves out too is named with its label", _holds_label_named(_real))
    suite.ok("⛔ a step whose issue could not be read stays the current one and is said, never "
             "passed over for a later step", _holds_step_unread(_real))
    suite.ok("with no order between milestones an issue of the plan falls through to the "
             "ordering's other free ones", _holds_unordered_falls_through(_real))
    _check_steps(suite)
    with tempfile.TemporaryDirectory() as tmp:
        _check_current(suite, tmp)
        _check_members(suite)
        _check_store(suite, tmp)
        _check_landings(suite, tmp)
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
    reading = sub.add_parser("read", help="what a start does, by § 12's tables")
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
