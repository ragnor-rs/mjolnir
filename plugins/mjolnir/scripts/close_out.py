#!/usr/bin/env python3
"""One read of the backlog, the relations and the ordering record, with the drift named.

Reports, in one pass: the live set and its tiers, the dependency relations, acyclicity, coverage of
the ordering record, ordering violations where the record states an order, the landed items the
record still places, the unblocked queue, and -- against the baseline the last completed pass
wrote -- what was filed, what landed, and which relations were added or removed since.

  close_out.py              read and report; the baseline is left alone
  close_out.py --stamp      same, then write the baseline as the new one
  close_out.py --queue      the takeable items and nothing else, in record order, one per line
  close_out.py --startable  which items MAY be started, from the tracker and the configuration
                            alone -- no record, no baseline. Not an ordering
  close_out.py --bootstrap  the one run that proceeds with no record: report the live state and
                            the relations' layers so an ordering can be drafted, and write nothing
  close_out.py --create     the grouping carrier's half of that: the grouping brought into
                            existence through the port. Under `order: stated` its place is written
                            into the configuration's sequence first, by its version number or by
                            `--before` or `--after`

`--queue` is what a project's `ordering.command` (§ 12) names: that facet fixes the output -- the
takeable items, most takeable first, one identifier per line -- and leaves where the order came
from to whoever states it, which is `ordering.record` (§ 40).

⛔ **Every value is the configuration's and every read is the port's.** No tracker is named here, no
path is composed, and the record's own directory is resolved through the reader -- which is what
lets § 28's private layer answer it for a project that may not commit the value.

Exit 0 when nothing needs an edit, 1 when something does -- and 1 from `--bootstrap`, where the
ordering record itself is the edit the run is reporting. `--create` exits 5 where the new
grouping's place has to be asked for, and 6 where its place was written and it was not opened yet,
the main checkout's order not placing it.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from typing import Iterable, Mapping, Optional, TypedDict, Union

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import config as reader  # noqa: E402 -- the one reader of the surface and of every project
import _ports as ports  # noqa: E402 -- the one way to a tracker (§ 3)
import configure  # noqa: E402

# § 40's keys, spelled once each. ⛔ Read through the reader rather than out of the file, so a
# project that resolves `dir` from § 28's private layer is answered and one that cannot is refused
# with the key named -- which is the one place an absent layer can be reported to somebody who
# can fix it.
RECORD = "ordering.record"
CARRIER = f"{RECORD}.carrier"
GROUPING = f"{RECORD}.grouping"
DIR = f"{RECORD}.dir"
DOCUMENT = f"{RECORD}.document"
ORDER = reader.ORDER_BETWEEN
SEQUENCE = reader.ORDER_SEQUENCE

A_GROUPING, A_DOCUMENT, NOTHING = "grouping", "document", "none"

# § 40's `order`, the three readings of where an order between groupings comes from.
BY_TRACKER, BY_SEQUENCE = "tracker", "stated"

# The baseline's name, derived from the record rather than configured: § 40 states why there is no
# key for it, and the derivation is what makes the two impossible to point at different places.
BASELINE = ".ordering-baseline.json"

# § 4.2's role whose word means the item is off the backlog. The live set is what has not reached
# it, asked through the port because the mapping is the port's (§ 4.2).
TERMINAL = "terminal"

# The bound on one read of the backlog. ⛔ Carried rather than left to a tracker's own default,
# which cuts a long backlog short with nothing saying so, and the answer's own `at_limit` is
# reported: a set that exactly fills the bound is indistinguishable from one the bound cut.
BACKLOG_LIMIT = 1000

# The document carrier's grammar. ⛔ Procedure and not configuration, by § 40: a project that could
# reword it is a project whose ordering the shared role cannot read.
#
#   the row table opens at a header row whose first cell is `row`;
#   a row's label is an integer, and any other first cell is a retired row the parser skips;
#   the **issues cell** is the second one, and it alone places an item;
#   an item is a `#` and digits, or a tracker's key written as it is (ABC-12: capitals, a dash,
#   digits, standing alone), and an arrow between two of them states their order.
#
# ⚠️ A key is read only in the issues cell, which is what keeps a shape such as UTF-8 elsewhere in
# a row from placing anything; an issues cell names items and nothing else (#639).
ROW_HEADER = re.compile(r"^\|\s*row\s*\|", re.IGNORECASE)
AN_ITEM = re.compile(r"#(?P<number>\d+)|(?<![\w-])(?P<key>[A-Z][A-Z0-9_]*-\d+)(?![\w-])")
AN_ARROW = ("→", "->")


def items_named(cell: str) -> list[tuple[Item, int]]:
    """`(the item, where it starts)` for every item an issues cell names, in the cell's order."""
    return [(identifier(found.group("number") or found.group("key")), found.start())
            for found in AN_ITEM.finditer(cell)]


class Stop(Exception):
    """Something this pass reads did not answer, with the key or the operation named."""


# An item's identifier, in the shape the port answered with: a number on a tracker that numbers its
# items, a key such as ABC-123, or an opaque id on one that does not. ⛔ Never coerced to a number -- a
# key read through `int()` is a pass that dies on the first item (#639).
Item = Union[int, str]

# A key as trackers that key their items spell one: a project prefix, a dash, a sequence number.
# Read for the order between two keys alone, so ABC-9 sorts before ABC-10.
A_KEY = re.compile(r"([A-Za-z][A-Za-z0-9_]*)-(\d+)")

# The shapes this pass reads and writes. A place is a row's label against its issues cell and the
# items that cell places -- or, on the grouping carrier, a label against the grouping's own value
# and the items it holds; an edge is `(blocker, dependent)`.
Places = dict[int, tuple[str, list[Item]]]
Edge = tuple[Item, Item]


class Record(TypedDict, total=False):
    """§ 40's keys, resolved."""

    carrier: str
    dir: str
    baseline: str
    document: str
    names: str
    grouping: str
    order: str
    sequence: list[str]


class Layout(TypedDict):
    """The places a record resolves to, and what is ordered among them.

    `ranked` holds the labels whose places are ordered with respect to one another, earliest
    first; `closed` the labels of groupings the tracker holds closed; `unordered` why no order
    could be read, or `None` where one was; `notes` what the read found about the order itself,
    each with whether it needs an edit. `elsewhere` is the items another grouping holds, which a
    pass over one grouping with no order between them leaves to that grouping's own pass, and
    `elsewhere_read` what that reading found -- `None` where a pass reads every place at once.
    """

    places: Places
    ranked: list[int]
    closed: list[int]
    unordered: Optional[str]
    notes: list[tuple[str, bool]]
    elsewhere: list[Item]
    elsewhere_read: Optional[str]


class Backlog(TypedDict):
    """One read of the backlog, placed against § 4.2's terminal role."""

    items: dict[Item, reader.Block]
    live: list[Item]
    landed: list[Item]
    unplaced_state: list[reader.Value]
    at_limit: bool
    limit: reader.Value
    detail: reader.Value


class Landing(TypedDict):
    """The change that closed one item and the commit it landed as, or what went unread."""

    number: Item
    change: reader.Value
    commit: reader.Value
    unread: Optional[str]


class Carried(TypedDict):
    """What a stamped pass left unresolved."""

    unplaced: list[Item]
    isolated: list[Item]


class State(TypedDict, total=False):
    """What a pass writes as the baseline the next one measures drift against."""

    live: list[Item]
    edges: list[list[Item]]
    places: dict[str, list[str]]
    record_sha: Optional[str]
    at: str
    clean: bool
    carried: Carried
    tested: list[Item]


class Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    root: str
    value: str
    stamp: bool
    tested: str
    queue: bool
    startable: bool
    bootstrap: bool
    create: bool
    before: str
    after: str


def identifier(value: object) -> Item:
    """An item's identifier out of an answer or a baseline, in the shape it was given.

    ⛔ **A key stays a key** (#639): a tracker that names its items ABC-123 is answered in that
    shape, and the pass compares, stores and prints it so. ⚠️ A string spelling a number exactly as
    that number prints is read as the number, because a baseline's object keys are strings whatever
    they held: a number written as a key and read back as text would otherwise be a second item.
    ⛔ **Only exactly**: `007`, or digits outside ASCII, would print back as another string and be
    asked about under it, so each stays the text it was given.
    """
    if isinstance(value, bool):
        raise TypeError("an item identifier of type bool")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip():
        text = value.strip()
        if text.isascii() and text.isdigit() and str(int(text)) == text:
            return int(text)
        return text
    raise TypeError(f"an item identifier of type {type(value).__name__}")


def identifier_of(item: reader.Value) -> Item | None:
    """The identifier one item of a port's answer carries, read as the port names it, or `None`."""
    found = ports.identity_of(item)
    return None if found is None else identifier(found)


def order_key(one: Item) -> tuple[int, str, int]:
    """Where an identifier sorts: numbers by value, keys by prefix and then sequence number.

    ⚠️ A sort key and not a reading of the item: the number taken out of a key orders it and is
    never stored, compared or printed in its place.
    """
    if isinstance(one, int):
        return 0, "", one
    found = A_KEY.fullmatch(one)
    if found:
        return 1, str(found.group(1)).upper(), int(found.group(2))
    return 2, one, 0


def in_order(items: Iterable[Item]) -> list[Item]:
    """`items`, sorted by `order_key`."""
    return sorted(items, key=order_key)


def edge_order(edge: Edge) -> tuple[tuple[int, str, int], tuple[int, str, int]]:
    """Where an edge sorts: by its blocker, then by its dependent."""
    return order_key(edge[0]), order_key(edge[1])


def shown(one: Item) -> str:
    """An identifier as a report prints it: `#12` for a number, the key itself for a key."""
    return f"#{one}" if isinstance(one, int) else one


def shown_list(items: Iterable[Item]) -> str:
    """A list of identifiers as a report prints one: `[12, 13]`, and a key unquoted, `[ABC-12]`.

    ⚠️ Not `repr`, which quotes a key as a Python literal in a report a person reads.
    """
    return "[" + ", ".join(str(one) for one in items) + "]"


def shown_places(found: Mapping[Item, list[int]]) -> str:
    """`item -> the places holding it` as a report prints it, each key unquoted."""
    return "{" + ", ".join(f"{one}: {where}" for one, where in found.items()) + "}"


def numbers_in(value: reader.Value) -> list[Item]:
    """The item identifiers a list in a baseline holds; anything else reads as none."""
    return [identifier(one) for one in reader.as_list(value)]


def edge_of(value: reader.Value) -> Edge:
    """One `[blocker, dependent]` pair a baseline holds, as an edge."""
    pair = reader.as_list(value)
    return identifier(pair[0]), identifier(pair[1])


# --- what the configuration says -------------------------------------------


def record_of(configuration: reader.Config) -> Record:
    """§ 40's record, resolved -- or the stop a project that states none produces.

    ⛔ **The directory is read under both carriers**, the baseline needing a place to stand
    whichever carrier the record itself is on, and a read that cannot be answered is a **stop with
    the key named** rather than a pass that measures no drift.
    """
    carrier = configuration.get(CARRIER)
    if carrier == NOTHING:
        raise Stop(
            f"`{CARRIER}` is `none`, so this project keeps no ordering record for this role to "
            "bring into agreement with its backlog. The project's own stated reason is: "
            f"{configuration.get(f'{RECORD}.absent_reason')!r} (§ 40)."
        )
    if carrier not in (A_GROUPING, A_DOCUMENT):
        raise Stop(
            f"`{CARRIER}` is {carrier!r}, which is not a carrier § 40 states. The reader refuses "
            "that where the configuration is read, so this pass is standing on a surface it does "
            "not recognise."
        )
    try:
        directory = configuration.get(DIR)
    except reader.ConfigError as error:
        raise Stop(
            f"`{DIR}` could not be resolved -- {error}. It carries § 28's `# private` mark, so a "
            "project that keeps the value outside its repository is answered from that layer and "
            "a machine without the layer is refused here rather than measured as having no drift."
        ) from error
    if not str(directory or "").strip():
        raise Stop(
            f"`{DIR}` is empty under `{CARRIER}: {carrier}`, so the baseline a pass measures "
            "drift against has nowhere to stand (§ 40)."
        )
    resolved = os.path.expanduser(str(directory).strip())
    out: Record = {"carrier": str(carrier), "dir": resolved,
                   "baseline": os.path.join(resolved, BASELINE)}
    if carrier == A_DOCUMENT:
        name = str(configuration.get(DOCUMENT) or "").strip()
        if not name:
            raise Stop(f"`{DOCUMENT}` is empty under `{CARRIER}: {carrier}` (§ 40).")
        out["document"] = os.path.join(resolved, name)
        out["names"] = name
    else:
        out["grouping"] = str(configuration.get(GROUPING) or "").strip()
        out["names"] = out["grouping"]
        # ⚠️ `none` where the key is absent, which is § 40's default: a project that states no
        # order between its groupings reads one grouping per pass, as it always has.
        out["order"] = str(configuration.get(ORDER) or NOTHING)
        out["sequence"] = [
            str(one).strip() for one in reader.as_list(configuration.get(SEQUENCE) or [])]
    return out


def directory_missing(record: Record) -> bool:
    """Whether the record's directory is absent -- and a stop where that cannot be established.

    ⛔ Asked by `stat` and not by `isdir`, which answers *no* for a directory behind a parent that
    cannot be read: an absence and a question nobody could ask have different remedies (§ 40).
    """
    try:
        held = os.stat(record["dir"])
    except FileNotFoundError:
        return True
    except OSError as error:
        raise Stop(
            f"`{DIR}` resolves to {record['dir']}, which could not be read -- {error}. Whether a "
            "record is there is unestablished (§ 40)."
        ) from error
    if not stat.S_ISDIR(held.st_mode):
        raise Stop(f"`{DIR}` resolves to {record['dir']}, which is not a directory (§ 40).")
    return False


def said_of_missing(record: Record) -> str:
    """The one wording of an absent directory, for the stop and for `--bootstrap` alike."""
    return (
        f"`{DIR}` resolves to {record['dir']}, and that directory is not there. The record and "
        "its baseline may exist elsewhere -- on another machine, under another account, or where "
        "the value pointed before -- so check the value first"
    )


def tiers_of(configuration: reader.Config) -> tuple[str | None, list[str]]:
    """§ 4.6's axis: (the label prefix where the tier is a label, the acceptable tiers).

    ⛔ Read and never written. An item outside the set is **named** and nothing here adds or raises
    a tier: a tier is importance and a place in the ordering is yield, which is § 40's own rule.
    ⚠️ The prefix is `None` where the carrier is not a label, and the tier is then read off the
    item's own field rather than off its labels.
    """
    values = [str(one) for one in reader.as_list(configuration.get("work_item.priority.values"))]
    if configuration.get("work_item.priority.carrier") != "label":
        return None, values
    prefix = str(configuration.get("work_item.priority.label_prefix") or "")
    return prefix, [f"{prefix}{value}" for value in values]


def tier_field(configuration: reader.Config, prefix: str | None) -> str | None:
    """The item field a tier is read off, where the tier is not a label."""
    if prefix is not None:
        return None
    return reader.as_text(configuration.get("work_item.priority.field")) or None


def tier_of(item: reader.Block, prefix: str | None, field: str | None) -> str | None:
    """The tier one item carries, or `None` for an item carrying none.

    ⚠️ `None` is **unranked** rather than the lowest tier, which is § 4.6's own reading: an item
    outside the axis is a legitimate state, and a count that folded it into the bottom tier would
    report a backlog as ranked.
    """
    if prefix is not None:
        carried = [
            str(label.get("name") if isinstance(label, dict) else label)
            for label in reader.as_list(item.get("labels"))
        ]
        found = [one for one in carried if one.startswith(prefix)]
        return found[0] if found else None
    if field:
        value = reader.as_block(item.get("fields")).get(field)
        return str(value) if value not in (None, "") else None
    return None


# --- what the tracker says -------------------------------------------------


def _answered(outcome: ports.Outcome, what: str) -> reader.Value:
    """One port outcome's result, or the stop its absence or its failure produces.

    ⛔ Three readings and never two (§ 3): an operation that **failed** is the host not answering,
    an operation whose capability is **absent** takes its stated fallback, and neither is an empty
    answer. A pass that folded either into *nothing there* would report a clean backlog.
    """
    if outcome.failed:
        raise Stop(f"{what} could not be read -- {outcome.detail}")
    if not outcome.performed:
        raise Stop(f"{what} cannot be asked of this tracker -- {outcome.detail}")
    return reader.as_value(outcome.result)


def backlog(tracker: ports.Port, *, limit: int = BACKLOG_LIMIT) -> Backlog:
    """Every item the tracker holds, placed against § 4.2's terminal role.

    ⛔ **Across every state**, which is `search_items`' own contract: an item that landed is what
    the coverage check needs in order to say a record still places it, so a read narrowed to the
    open ones would answer *nothing to retire* for a record holding every landing there has been.

    ⛔ **The live set is what is short of the terminal role**, asked through the port because the
    role-to-word mapping is the port's -- and ⚠️ **an item nobody could place is reported rather
    than counted either way**, which is § 2's absence-of-signal rule arriving in a count.
    """
    answer = reader.as_block(
        _answered(tracker.invoke("search_items", limit=limit), "this project's backlog"))
    items = reader.as_list(answer.get("items"))
    placed = tracker.short_of(TERMINAL, items)
    by_number: dict[Item, reader.Block] = {}
    for item in reader.as_blocks(items):
        # ⛔ Read as the port names an item, so a tracker answering with keys is keyed here too
        # and its titles and tiers are found (#639).
        number = identifier_of(item)
        if number is not None:
            by_number[number] = item
    # ⛔ The identifier is the key the port's own report uses, not the one a tracker's answer
    # carries: `short_of` places items and names each by whichever identifier shape its
    # implementation answered with, under one key. A reader that took the tracker's field name
    # here placed every item and then found none of them -- the two halves of one read
    # disagreeing, with an empty live set as the symptom.
    live = in_order(
        identifier(one["item"]) for one in reader.as_blocks(placed.get("short"))
        if one.get("item"))
    live_set = set(live)
    landed = in_order(
        identifier(one["item"])
        for one in reader.as_blocks(placed.get("placed"))
        if one.get("item") and identifier(one["item"]) not in live_set
    )
    return {
        "items": by_number,
        "live": live,
        "landed": landed,
        "unplaced_state": reader.as_list(placed.get("unanswered")),
        "at_limit": bool(answer.get("at_limit")),
        "limit": answer.get("limit", limit),
        "detail": placed.get("detail"),
    }


def relations(tracker: ports.Port, numbers: list[Item]) -> tuple[list[Edge], list[Item]]:
    """Every `(blocker, dependent)` edge among `numbers`, and the items that could not be asked.

    ⛔ **Through `read_blockers`, item by item, and never off a tracker's own word for the
    relation** (§ 3). An adapter is free to answer more cheaply than one call per item; what this
    may not do is name the field.

    ⛔ **An item whose blockers could not be read is returned as unreadable rather than as an item
    with none.** A dependency nothing could be asked about reads exactly like no dependency, which
    is the one failure direction that matters in a graph.
    """
    edges: list[Edge] = []
    unreadable: list[Item] = []
    for number in numbers:
        outcome = tracker.invoke("read_blockers", str(number))
        if outcome.failed or not outcome.performed:
            unreadable.append(number)
            continue
        answer = reader.as_block(reader.as_value(outcome.result))
        for blocker in reader.as_blocks(answer.get("blockers")):
            # ⛔ Read as the port names an item: a blocker a tracker answers under its key and
            # read off `number` alone is dropped, and the dependent reads as unblocked (#639).
            held = identifier_of(blocker)
            if held is not None:
                edges.append((held, number))
            # ⛔ And a blocker named by nothing readable is not *no blocker*: the item is reported
            # unreadable, as an item whose blockers could not be asked about is.
            elif number not in unreadable:
                unreadable.append(number)
    return sorted(set(edges), key=edge_order), unreadable


def closed_by(tracker: ports.Port, number: Item) -> Landing:
    """The change that closed one item and the commit it landed as, or what went unread.

    ⚠️ A tracker that cannot be asked leaves the landed record naming the item and reporting the
    change **unread**, which is that operation's own stated fallback -- never *no change closed
    it*, and never the newest change on a branch.
    """
    outcome = tracker.invoke("read_closing_change", str(number))
    if outcome.failed or not outcome.performed:
        return {"number": number, "change": None, "commit": None, "unread": outcome.detail}
    answer = reader.as_block(reader.as_value(outcome.result))
    return {
        "number": number,
        "change": answer.get("change"),
        "commit": answer.get("commit"),
        "unread": None,
    }


# --- the relations, as constraints -----------------------------------------


def layers(live: list[Item], edges: list[Edge]) -> tuple[list[list[Item]], list[Item]]:
    """The relations' own constraints: (the layers, whatever no layer can take).

    Layer 1 is what nothing live blocks, and each later layer is what its own blockers all sit
    above. ⛔ **A layer is not a place in an ordering**: the order *inside* one is yield and
    nothing here derives it, which is § 40's rule on the write side.

    ⚠️ The second answer is acyclicity: whatever no layer can take is in or behind a cycle, which
    is exactly the set a topological pass cannot order.
    """
    blockers: dict[Item, set[Item]] = collections.defaultdict(set)
    live_set = set(live)
    for blocker, dependent in edges:
        if blocker in live_set and dependent in live_set:
            blockers[dependent].add(blocker)
    found: list[list[Item]] = []
    settled: set[Item] = set()
    left = set(live)
    while left:
        layer = in_order(one for one in left if not blockers[one] - settled)
        if not layer:
            break
        found.append(layer)
        settled |= set(layer)
        left -= set(layer)
    return found, in_order(left)


# --- the document carrier --------------------------------------------------


def rows_of(text: str) -> Places:
    """`the row's label -> (its issues cell, the items that cell places)`.

    ⛔ **Only the issues cell places an item.** Naming one in the argument column places nothing,
    which is what keeps a row's reasoning free to mention an item it does not hold.
    ⛔ **A label that is not an integer is a retired row and is skipped**, which is how a row
    whose work has landed stays readable without still placing anything.
    """
    rows: Places = {}
    inside = False
    for line in text.splitlines():
        if ROW_HEADER.match(line):
            inside = True
            continue
        if not inside:
            continue
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not cells[0].isdigit():
            continue
        rows[int(cells[0])] = (cells[1], [one for one, _at in items_named(cells[1])])
    return rows


def same_place_order(cell: str, blocker: Item, dependent: Item) -> str:
    """How one cell states the order a same-place edge needs. Three readings:

    `stated`       -- the blocker is written first with an arrow between the two. Nothing to do.
    `reading`      -- the blocker is written first with no arrow, so the order is implied only.
                      ⛔ A notation gap and not an order: reading order states nothing.
    `contradicted` -- the dependent is written first, so the cell says the opposite of the graph.

    ⛔ **A cell naming only one of the two reads as `contradicted` as well**, which is stated
    because it is a fourth case folded into a third: the pair is same-place by the placements this
    same cell produced, so a cell that does not name both is one whose text and whose membership
    disagree -- and the permissive reading of that is an order nobody wrote.
    """
    first: dict[Item, int] = {}
    for one, at in items_named(cell):
        first.setdefault(one, at)
    if blocker not in first or dependent not in first:
        return "contradicted"
    low, high = first[blocker], first[dependent]
    if low > high:
        return "contradicted"
    between = cell[low:high]
    return "stated" if any(arrow in between for arrow in AN_ARROW) else "reading"


# --- the grouping carrier --------------------------------------------------


def grouping_places(tracker: ports.Port, record: Record, value: str | None) -> Places:
    """The one grouping's membership, in the same shape a row table resolves to.

    ⛔ One place and not several, **where the project states no order between its groupings**:
    § 40's `grouping` names *the* grouping the order is kept in, so coverage here asks whether an
    item is in it rather than which of many it is in.

    ⛔ **The grouping's own value arrives on this role's invocation**, which is § 4.8's `current`
    rule and not a choice here: the tracker's own mark for the open one is read by the filing role
    alone, so that holds under either value of that key. ⚠️ A pass given none is a **stop naming
    what it needs**, never a pass over whichever grouping the tracker happened to answer with --
    an order read off the wrong time box is the one wrong answer that looks right.
    """
    if not str(value or "").strip():
        raise Stop(
            f"this project keeps its order of work in the grouping {record['grouping']!r}, and "
            "which grouping -- which time box, which release -- arrives on this role's "
            "invocation: under either value of § 4.8's `current` this role reads no tracker's "
            "mark for it. Name it with `--in <value>`."
        )
    # ⚠️ The tracker's spelling and not the one asked with: the baseline keeps a reading per
    # grouping under this value, so two spellings of one grouping would be two readings.
    canonical, numbers, _state = _read_grouping(tracker, record, str(value).strip())
    return {0: (canonical, numbers)}


UNREAD_ELSEWHERE = "the other groupings went unread"


def held_elsewhere(tracker: ports.Port, record: Record, value: str) -> tuple[list[Item], str]:
    """`(the items every other open grouping holds, what was read)` for a pass over `value`.

    ⛔ **An item planned into another grouping is that grouping's, and never unplaced here** (§ 40):
    where no order stands between two groupings, a pass over one judges coverage over its own
    items, and reporting the rest as unplaced asks for each to be moved into the wrong set.
    ⚠️ **An item in no open grouping stays this pass's**, which is the unplaced item the check
    exists for -- a grouping that is closed is not listed, so a live item held only there reads as
    unplaced too.

    ⛔ **A listing that went unread is said and is not an empty one**: with nothing to tell an item
    in another grouping from an item in none, every item outside `value` stays in the pass and the
    report names why, rather than dropping items nobody established were planned elsewhere.
    """
    _order, known, read = tracker_order(tracker, record)
    if known is None:
        return [], f"{UNREAD_ELSEWHERE}, so an item outside this one is read as unplaced -- {read}"
    found: set[Item] = set()
    unheld: list[str] = []
    for other in known:
        if other.casefold() == value.casefold():
            continue
        try:
            canonical, numbers, _state = _read_grouping(tracker, record, other)
        except (reader.ConfigError, Stop) as error:
            unheld.append(f"{other!r} ({error})")
            continue
        if canonical.casefold() != value.casefold():
            found |= set(numbers)
    said = f"{len(known)} open grouping(s) listed"
    if unheld:
        said += "; unread, so their items are read as unplaced here: " + "; ".join(unheld)
    return in_order(found), said


def _held_in(tracker: ports.Port, record: Record, value: str) -> list[Item]:
    """The item numbers one grouping value holds, read through the port."""
    return _read_grouping(tracker, record, value)[1]


def _read_grouping(tracker: ports.Port, record: Record, value: str
                   ) -> tuple[str, list[Item], str]:
    """`(the value as the tracker holds it, the item numbers in it, its state word)`.

    ⚠️ **The value comes back as the tracker spells it**, which is not always the spelling asked
    with: an implementation may match a title regardless of case. Two spellings of one grouping
    read as two groupings would place every item in it twice.
    """
    answer = reader.as_block(_answered(
        tracker.items_in(record["grouping"], value),
        f"the items in the grouping {record['grouping']!r} = {value!r}",
    ))
    numbers = in_order(
        found for found in map(identifier_of, reader.as_blocks(answer.get("items")))
        if found is not None
    )
    return str(answer.get("value") or value), numbers, str(answer.get("state") or "").lower()


def tracker_order(tracker: ports.Port, record: Record
                  ) -> tuple[list[str] | None, list[str] | None, str]:
    """`(the tracker's order, every open value, what was read)` for the record's grouping.

    The first is the open values in the tracker's own order, and `None` wherever that order does
    not place every one of them. The second is every open value the listing named, placed or not,
    and `None` where the listing went unread. ⛔ **Never a sort of the names** (§ 4.8): an open
    value with no place in the tracker's order leaves the order unread rather than put at either
    end, and a listing cut by its bound is a listing nobody read whole.

    ⚠️ **A tracker refusing the shape is an answer here, not a crash**: an implementation raises
    the configuration's own refusal for a grouping held where it keeps no order (a sprint field,
    a board's option), and for this pass that is the tracker stating no order to read.
    """
    try:
        outcome = tracker.open_in(record["grouping"])
    except reader.ConfigError as error:
        return None, None, f"the tracker keeps no order for this grouping -- {error}"
    if outcome.failed:
        return None, None, f"the open groupings could not be read -- {outcome.detail}"
    if not outcome.performed:
        return None, None, f"the open groupings cannot be asked of this tracker -- {outcome.detail}"
    answer = reader.as_block(reader.as_value(outcome.result))

    def values(key: str) -> list[str]:
        return [str(one.get("value")) for one in reader.as_blocks(answer.get(key))
                if one.get("value") is not None]

    placed, unplaced = values("open"), values("unplaced")
    by = str(answer.get("order") or "the tracker's own order")
    if answer.get("at_limit"):
        return None, None, f"the open groupings' listing was cut by its bound, so ordered by {by} " \
            "it is a listing nobody read whole"
    if unplaced:
        return None, placed + unplaced, (
            f"open groupings with no place in {by}: "
            + ", ".join(repr(one) for one in unplaced))
    return placed, placed, f"{by}, which places every open grouping"


def _once(values: Iterable[str]) -> list[str]:
    """`values` in their own order, each kept the first time it appears."""
    kept: list[str] = []
    for value in values:
        if value not in kept:
            kept.append(value)
    return kept


def grouping_layout(tracker: ports.Port, record: Record) -> Layout:
    """Every grouping this pass knows of, ranked by the order § 40's `order` states.

    ⛔ **Every grouping at once, and never the one a value named.** An item's grouping is its
    place, and the groupings are ordered places: a pass over one of them reports every live item
    in a later one as unplaced, and the real unplaced items are lost among them.

    The groupings known are the open ones and the ones `sequence` names. ⚠️ A grouping neither open
    nor named is not read, which the coverage line states rather than leaves to be inferred.

    ⛔ **The tracker's own order wins wherever it places every open grouping**, and a disagreement
    with `sequence` is reported as a conflict needing an edit -- to the sequence or to the
    tracker's dates, which is the person's call. A closed grouping comes before every open one and
    keeps its relative place in `sequence`.

    ⚠️ **Every name is the tracker's spelling once it has been read**: the sequence and the open
    listing are each mapped onto the value the grouping's own read answered with, so one grouping
    spelt two ways is read once.
    """
    sequence = list(record.get("sequence") or [])
    order, known, read = tracker_order(tracker, record)
    by_tracker = record.get("order") == BY_TRACKER
    if by_tracker and known is None:
        raise Stop(
            f"`{ORDER}` is `{BY_TRACKER}`, and {read}. The open groupings are what this pass reads "
            f"under that value, so with the listing unread there is nothing to read (§ 40)."
        )
    notes: list[tuple[str, bool]] = []
    spelt: dict[str, str] = {}
    held: dict[str, list[Item]] = {}
    closed_word: set[str] = set()
    for value in _once(sequence + list(known or [])):
        try:
            canonical, numbers, state = _read_grouping(tracker, record, value)
        except reader.ConfigError as error:
            notes.append((f"  NOT HELD           : {value!r} — the tracker does not answer for it "
                          f"-- {error}", True))
            continue
        spelt[value] = canonical
        held.setdefault(canonical, numbers)
        if state == "closed":
            closed_word.add(canonical)
        # ⚠️ A tracker that answers an unknown value with an empty set makes a value it does not
        # hold read as an empty grouping, so one the listing does not name either is said, not
        # passed: a closed grouping keeps what shipped in it, and holding nothing is the odd case.
        if not numbers and value in sequence and (known is None or value not in known):
            notes.append((f"  ⚠️ {value!r} holds nothing and is not listed open — a value this "
                          "tracker does not hold reads exactly like this where it answers an "
                          "unknown value with an empty set", False))
    in_sequence = _once(spelt[one] for one in sequence if one in spelt)
    listed = None if known is None else _once(spelt.get(one, one) for one in known)
    tracker_ranked = None if order is None else _once(spelt.get(one, one) for one in order)
    closed = [one for one in in_sequence
              if (listed is not None and one not in listed)
              or (listed is None and one in closed_word)]

    unordered: str | None = None
    if by_tracker:
        source = f"ordered by the tracker -- {read}"
        if tracker_ranked is None:
            unordered = f"`{ORDER}` is `{BY_TRACKER}`, and {read}"
            # ⛔ An order the project stated and the tracker cannot place is an edit to make, not a
            # check with nothing to compare -- which § 11 forbids reporting as passed.
            notes.append((f"  UNORDERED          : {read} — give each a place in the tracker's "
                          f"order, or state the order with `{ORDER}: stated`", True))
        ranking = list(tracker_ranked or [])
    elif tracker_ranked is not None:
        source = f"ordered by the tracker -- {read}"
        ranking = list(tracker_ranked)
        open_sequence = [one for one in in_sequence if one not in closed]
        in_both = [one for one in open_sequence if one in ranking]
        missing = [one for one in ranking if one not in open_sequence]
        if in_both != [one for one in ranking if one in open_sequence] or missing:
            notes.append((
                "  ORDER CONFLICT     : the tracker orders " + ", ".join(map(repr, ranking))
                + "; the configured sequence orders "
                + (", ".join(map(repr, in_both)) or "none of them")
                + (f" and leaves out {', '.join(map(repr, missing))}" if missing else "")
                + f" — the tracker's order is the one read. Edit `{SEQUENCE}` or the tracker so "
                "the two agree", True))
    else:
        source = f"ordered by `{SEQUENCE}` -- the tracker's own order is not used: {read}"
        ranking = [one for one in in_sequence if one not in closed]
        if known is None:
            notes.append(("  ⚠️ which groupings are open went unread, so a grouping the sequence "
                          "names is read as open unless its own read says it is closed, and one "
                          "it does not name is not read", False))

    in_order = ([one for one in closed + ranking if one in held] if unordered is None else [])
    outside = [one for one in held if one not in in_order]
    if unordered is None:
        for value in outside:
            notes.append((f"  NOT IN THE ORDER   : {value!r} is open and the order does not "
                          "place it — its items are held in it, and no violation is read "
                          "through it", True))
    places: Places = {
        label: (value, held[value]) for label, value in enumerate(in_order + outside, 1)}
    notes.insert(0, (f"groupings            : {len(held)} read, {source}", False))
    return {
        "places": places,
        "ranked": list(range(1, len(in_order) + 1)),
        "closed": [label for label, (value, _numbers) in places.items() if value in closed],
        "unordered": unordered,
        "notes": notes,
        "elsewhere": [],
        "elsewhere_read": None,
    }


def places_of(tracker: ports.Port, record: Record, value: str | None = None
              ) -> tuple[Layout, str | None]:
    """`(the layout, what could not be read)` -- one shape for both carriers.

    ⛔ **The carrier decides, and the pass that reads the answer does not branch again.** What
    differs between a row table and a grouping is where the membership comes from and which places
    are ordered; everything after this -- coverage, the order, the drift -- is the same reading.
    """
    if record["carrier"] == A_GROUPING:
        if states_an_order(record):
            if str(value or "").strip():
                raise Stop(
                    f"`{ORDER}` is `{record.get('order')}`, so a pass reads every grouping in "
                    "that order and takes no value for one -- drop `--in` (§ 40)."
                )
            return grouping_layout(tracker, record), None
        places = grouping_places(tracker, record, value)
        elsewhere, read = held_elsewhere(tracker, record, places[0][0])
        # ⛔ An item this grouping holds is this pass's even where another grouping holds it too,
        # which a grouping carried in a field holding several values allows.
        elsewhere = [one for one in elsewhere if one not in set(places[0][1])]
        return {
            "places": places, "ranked": [], "closed": [],
            "unordered": "the record is a grouping, and the surface states no order between two "
                         f"of them where `{ORDER}` states none (§ 4.8, § 40)",
            "notes": [], "elsewhere": elsewhere, "elsewhere_read": read,
        }, None
    try:
        with open(record["document"], encoding="utf-8") as handle:
            rows = rows_of(handle.read())
    except FileNotFoundError:
        return _no_layout(), (
            f"no {record['names']} in {record['dir']} -- the ordering record for this project "
            "does not exist yet, so there is nothing holding the backlog and the relations to each "
            "other. Draft it with `--bootstrap` (§ 40)."
        )
    except OSError as error:
        return _no_layout(), f"{record['document']} could not be read -- {error}"
    return {"places": rows, "ranked": sorted(rows), "closed": [], "unordered": None,
            "notes": [], "elsewhere": [], "elsewhere_read": None}, None


def _no_layout() -> Layout:
    return {"places": {}, "ranked": [], "closed": [], "unordered": None, "notes": [],
            "elsewhere": [], "elsewhere_read": None}


def states_an_order(record: Record) -> bool:
    """Whether the record's configuration states an order between its places.

    ⛔ **A row table does, and a grouping does where § 40's `order` says so.** A grouping is a set
    an item is planned into, and § 4.8 states no order between two of them; a project that plans
    them in sequence states that order, from the tracker or from a sequence. ⚠️ Where it states
    none, the ordering checks are reported unavailable rather than answered, which is § 11's rule:
    a check with nothing to compare is not a check that passed. ⚠️ A stated order can still be
    unreadable at run time -- `tracker` over an open grouping the tracker places nowhere -- which
    the layout's own `unordered` reports.
    """
    return record["carrier"] == A_DOCUMENT or record.get("order") in (BY_TRACKER, BY_SEQUENCE)


# --- the baseline ----------------------------------------------------------


def digest_of(path: str) -> str | None:
    try:
        with open(path, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()[:12]
    except OSError:
        return None


def read_baseline(path: str) -> reader.Block | None:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except (OSError, ValueError):
        return None
    held = reader.as_value(loaded)
    return held if isinstance(held, dict) else None


# The baseline's key for its readings kept one per grouping.
SECTIONS = "groupings"


def section_of(record: Record, layout: Layout) -> str | None:
    """The grouping value a pass's baseline is kept under, or `None` where it is the whole file.

    ⛔ **One reading per grouping where no order stands between them** (§ 40). A pass over one
    grouping reads that grouping's items, so a baseline it wrote whole would carry no reading at
    all for every other grouping's items -- and the next pass over another grouping would read each
    of them as filed since, and every one it flagged as carried unresolved. Keyed by the value as
    the tracker spells it, so one grouping asked two ways is one section.
    """
    if record["carrier"] != A_GROUPING or states_an_order(record) or not layout["places"]:
        return None
    return layout["places"][min(layout["places"])][0]


def baseline_section(whole: reader.Block | None, section: str | None) -> reader.Block | None:
    """The readings a pass compares against: the whole file, or its grouping's own section.

    ⚠️ A file kept in sections is read for no pass that reads the whole: its readings are each one
    grouping's, so read whole it holds none of the readings a pass compares against, and every
    item would read as filed since.
    """
    if whole is None:
        return None
    if section is None:
        return None if SECTIONS in whole else whole
    found = reader.as_block(whole.get(SECTIONS)).get(section)
    return found if isinstance(found, dict) else None


def write_section(path: str, whole: reader.Block | None, section: str | None,
                  state: Mapping[str, object]) -> None:
    """Write `state` as the baseline, or as its grouping's section with every other one kept.

    ⚠️ A file written whole before sections existed carries readings mixed across groupings, which
    is the defect sections answer, so it is not carried over: its sections start empty.
    """
    if section is None:
        write_baseline(path, state)
        return
    kept = dict(reader.as_block((whole or {}).get(SECTIONS)))
    kept[section] = reader.as_value(dict(state))
    write_baseline(path, {SECTIONS: kept})


def elsewhere_in(whole: reader.Block | None, section: str | None, key: str) -> set[Item]:
    """The items every other grouping's section names under `key`.

    ⚠️ An item moves between groupings, and what a pass learnt about it -- that it was already
    filed, that its relations were tested -- is about the item and not the grouping it was in.
    """
    if whole is None or section is None:
        return set()
    found: set[Item] = set()
    for name, reading in reader.as_block(whole.get(SECTIONS)).items():
        if name != section:
            found |= set(numbers_in(reader.as_block(reading).get(key)))
    return found


def write_baseline(path: str, state: Mapping[str, object]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=1, sort_keys=True)
        handle.write("\n")


# --- the readings a pass reports -------------------------------------------


def report_tiers(configuration: reader.Config, items: dict[Item, reader.Block],
                 live: list[Item]) -> list[tuple[Item, str]]:
    """The tiers, counted and never inferred. Returns the items outside the stated set."""
    prefix, acceptable = tiers_of(configuration)
    field = tier_field(configuration, prefix)
    counted: collections.Counter[str] = collections.Counter()
    outside: list[tuple[Item, str]] = []
    unranked: list[Item] = []
    for number in live:
        tier = tier_of(items.get(number) or {}, prefix, field)
        counted[tier or "unranked"] += 1
        if tier is None:
            unranked.append(number)
        elif tier not in acceptable:
            outside.append((number, tier))
    print("  tiers              : " + ", ".join(
        f"{name} {count}" for name, count in sorted(counted.items())))
    # ⚠️ *Unranked* and never *none*: § 4.6 reads an item carrying no value as outside the axis
    # rather than at the bottom of it, so a count labelled one way beside a line labelled the
    # other reads as two different figures.
    print(f"  unranked           : {shown_list(unranked)}  (a legitimate state)")
    if outside:
        print(
            f"  ⛔ OUTSIDE {', '.join(acceptable) or 'the stated set'}: "
            + ", ".join(f"{shown(number)} {tier}" for number, tier in outside)
            + "   — ask; never add or raise a tier to close the gap"
        )
    return outside


def report_relations(items: dict[Item, reader.Block], live: list[Item], edges: list[Edge],
                     unreadable: list[Item], baseline: set[Item] | None, tested: set[Item]
                     ) -> tuple[list[list[Item]], list[Item], list[Item], list[Item]]:
    """The relations, acyclicity, and the items whose require-not-tolerate test is unrun."""
    live_edges = [(b, n) for b, n in edges if b in set(live) and n in set(live)]
    print(f"relations            : {len(edges)}   live (blocker still live): {len(live_edges)}")
    if unreadable:
        print(f"  ⛔ UNREADABLE       : {shown_list(unreadable)}  — asked and not answered, never "
              "read as none")
    strata, behind = layers(live, edges)
    print("acyclic              : "
          + ("YES" if not behind else f"NO — {len(behind)} item(s) in or behind a cycle"))
    if behind:
        print(f"  IN OR BEHIND CYCLE : {shown_list(behind)}")
    # Edge-free is a legitimate and common state, so what is flagged is scoped to what is new: an
    # item filed since the baseline with no relation either way is the one whose test is unrun.
    touched = {one for pair in edges for one in pair}
    isolated = [one for one in live if one not in touched]
    if baseline is None:
        print(f"  isolated (no edge) : {len(isolated)}  — scoped to new filings once a baseline exists")
        fresh: list[Item] = []
    else:
        fresh = [one for one in isolated if one not in baseline and one not in tested]
        print(f"  isolated (no edge) : {len(isolated)}, of them filed since the last pass: "
              + (f"{shown_list(fresh)}  — apply the require-not-tolerate test to each, then say "
                 "the answer" if fresh else "none"))
    return strata, behind, isolated, fresh


def _placement(places: Places) -> dict[Item, list[int]]:
    """`the item -> every place that holds it`, which is coverage read item-first."""
    found: dict[Item, list[int]] = collections.defaultdict(list)
    for label, (_cell, numbers) in places.items():
        for number in numbers:
            found[number].append(label)
    return found


def report_coverage(tracker: ports.Port, record: Record, layout: Layout, live: list[Item],
                    landed: list[Item]
                    ) -> tuple[dict[Item, list[int]], list[Item], dict[Item, list[int]],
                               list[Item], list[Item]]:
    """Every live item placed exactly once, and every landed item the record still places.

    ⛔ **A landed item in a grouping is not a finding** (§ 40): a grouping keeps its closed items
    as the record of what shipped in it, so asking for one to be taken out would erase that
    record. Retiring a landed item is the document carrier's edit alone, where a row places work
    still to do. ⚠️ **A live item in a closed grouping is** -- the grouping shipped without it.
    """
    places = layout["places"]
    placement = _placement(places)
    live_set = set(live)
    unplaced = [one for one in live if one not in placement]
    twice = {one: where for one, where in placement.items() if len(where) > 1}
    still = in_order(
        one for one in placement if one not in live_set and one in set(landed)
    ) if record["carrier"] == A_DOCUMENT else []
    # ⚠️ An item a field also places in an open grouping is already replanned, which a grouping
    # carried in a field holding several values allows.
    stranded = in_order(
        one for where in layout["closed"] for one in places[where][1]
        if one in live_set and all(at in layout["closed"] for at in placement[one]))
    for line, _needs_edit in layout["notes"]:
        print(line)
    print(f"placed               : {len(live) - len(unplaced)}/{len(live)}")
    if unplaced:
        scope = ""
        if record["carrier"] == A_GROUPING and states_an_order(record):
            scope = " — in none of the groupings read: the open ones" + (
                " and those the sequence names" if record.get("order") == BY_SEQUENCE else
                ", a closed grouping not being read under `order: tracker`")
        print(f"  UNPLACED           : {shown_list(unplaced)}  — place each into a place the "
              f"record already has{scope}")
    if twice:
        print(f"  PLACED TWICE       : {shown_places(twice)}")
    for number in stranded:
        named = [places[where][0] for where in placement[number] if where in layout["closed"]]
        print(f"  LIVE IN A CLOSED GROUPING: {shown(number)} in {', '.join(map(repr, named))} — "
              "the grouping shipped without it; plan it into an open one")
    for number in still:
        landing = closed_by(tracker, number)
        where = placement[number][0]
        others = [one for one in places[where][1] if one != number and one in live_set]
        said = (
            f"closed by #{landing['change']} `{str(landing['commit'] or '')[:7]}`"
            if landing["change"] is not None else
            f"its closing change went unread — {landing['unread'] or 'the tracker holds none'}"
        )
        print(f"  LANDED, still placed: {shown(number)} in {record['carrier']} place {where} — "
              f"{said}")
        if others:
            print(f"      shared with {shown_list(others)} → take {shown(number)} out of the "
                  "membership, keeping the place's own argument as the record of what it cost")
        else:
            print(f"      the only item in its place → retire the place, keeping its argument")
    return placement, unplaced, twice, still, stranded


def report_order(record: Record, layout: Layout, placement: dict[Item, list[int]],
                 live: list[Item], edges: list[Edge]
                 ) -> tuple[list[tuple[Item, int, Item, int]],
                            dict[str, list[tuple[Item, Item, int]]]]:
    """A blocker placed after its dependent, and a same-place edge the record does not order.

    ⚠️ Only the ranked places are compared: a grouping the order does not place has no position
    for a violation to be read against, and is reported as such by the layout. ⛔ **Within one
    grouping the order is yield** (§ 40), so a same-place edge there is counted and never read for
    a notation -- the cell grammar is the document carrier's.
    """
    places = layout["places"]
    if layout["unordered"] is not None:
        print(f"ordering violations  : unavailable — {layout['unordered']}")
        return [], {}
    ranked = set(layout["ranked"])
    violations: list[tuple[Item, int, Item, int]] = []
    same: list[tuple[Item, Item, int]] = []
    live_set = set(live)
    for blocker, dependent in edges:
        if blocker not in live_set or dependent not in live_set:
            continue
        where_b = [one for one in placement.get(blocker, []) if one in ranked]
        where_n = [one for one in placement.get(dependent, []) if one in ranked]
        if not where_b or not where_n:
            continue
        if min(where_b) > min(where_n):
            violations.append((blocker, min(where_b), dependent, min(where_n)))
        elif min(where_b) == min(where_n):
            same.append((blocker, dependent, min(where_b)))

    def at(where: int) -> str:
        if record["carrier"] == A_DOCUMENT:
            return f"row {where}"
        return f"in {places[where][0]!r}, place {where}"

    print(f"ordering violations  : {len(violations)}")

    def violation_order(one: tuple[Item, int, Item, int]) -> tuple[object, ...]:
        return order_key(one[0]), one[1], order_key(one[2]), one[3]

    for blocker, at_b, dependent, at_n in sorted(violations, key=violation_order):
        print(f"  VIOLATION          : {shown(blocker)} ({at(at_b)}) blocks {shown(dependent)} "
              f"({at(at_n)})")
    readings: dict[str, list[tuple[Item, Item, int]]] = collections.defaultdict(list)
    if record["carrier"] != A_DOCUMENT:
        print(f"same-place edges     : {len(same)}  — the order within a grouping is yield (§ 40)")
        return violations, readings
    for blocker, dependent, where in same:
        readings[same_place_order(places[where][0], blocker, dependent)].append(
            (blocker, dependent, where))
    print(f"same-place edges     : {len(same)}  "
          + ", ".join(f"{name} {len(found)}" for name, found in sorted(readings.items())))
    def same_order(one: tuple[Item, Item, int]) -> tuple[object, ...]:
        return order_key(one[0]), order_key(one[1]), one[2]

    for blocker, dependent, where in sorted(readings["contradicted"], key=same_order):
        print(f"  ⛔ CELL CONTRADICTS : row {where}: {shown(blocker)} blocks {shown(dependent)}, "
              f"and the cell writes {shown(dependent)} first")
    for blocker, dependent, where in sorted(readings["reading"], key=same_order):
        print(f"  arrow absent       : row {where}: {shown(blocker)} → {shown(dependent)}, order "
              "implied by reading order only")
    return violations, readings


def report_drift(record: Record, baseline: reader.Block | None, state: State, live: list[Item],
                 edges: list[Edge], elsewhere: Iterable[Item] = (),
                 known_elsewhere: Iterable[Item] = ()) -> None:
    """What was filed, what landed, and which relations moved -- the one reading no query answers.

    ⛔ **Measured against a baseline a pass wrote, and never against a modification time**: no
    tracker bumps an item's own when a relation changes, so a query keyed on one cannot see an edge
    that was added or removed. ⚠️ That is the whole reason the baseline exists.
    """
    if baseline is None:
        print("\nsince last pass      : no baseline yet — run with --stamp to write the first one")
        return
    was_live = set(numbers_in(baseline.get("live")))
    was_edges = {edge_of(edge) for edge in reader.as_list(baseline.get("edges"))}
    now_edges = set(edges)
    print(f"\nsince {baseline.get('at', 'the last pass')} (the baseline the last stamped pass wrote):")

    def edges_shown(found: Iterable[Edge]) -> str:
        return ", ".join(
            f"{shown(b)}→{shown(n)}" for b, n in sorted(found, key=edge_order)) or "none"

    gone = was_edges - now_edges
    # ⚠️ An item now held in another grouping is still live: it left this one, which is a
    # placement that moved and not a landing.
    moved_out = set(elsewhere)
    moved_in = (set(live) - was_live) & set(known_elsewhere)
    filed = in_order(set(live) - was_live - moved_in)
    gone_live = in_order(was_live - set(live) - moved_out)
    print(f"  filed              : {shown_list(filed) if filed else 'none'}")
    if moved_in:
        print(f"  from another grouping: {shown_list(in_order(moved_in))}")
    print(f"  no longer live     : {shown_list(gone_live) if gone_live else 'none'}")
    if was_live & moved_out:
        print(f"  now in another grouping: {shown_list(in_order(was_live & moved_out))}")
    # ⚠️ An edge whose items both left this grouping went with them, which nobody removed.
    gone = {one for one in gone if not set(one) & moved_out}
    # ⚠️ And an edge an item brought with it from another grouping was not added by anybody.
    print(f"  relations added    : "
          f"{edges_shown(one for one in now_edges - was_edges if not set(one) & moved_in)}")
    # An edge also disappears when its dependent leaves the live set; that is the item landing
    # rather than a relation anybody removed, and only the first list is a graph edit to account
    # for.
    print(f"  relations removed  : {edges_shown(one for one in gone if one[1] in set(live))}")
    print(f"  edges off with a landing: "
          f"{edges_shown(one for one in gone if one[1] not in set(live))}")
    # ⛔ Another session's residue, reported as the placements that moved and never repaired
    # (§ 40). ⚠️ **Whose it is cannot be established from the record**, and that is stated rather
    # than guessed: neither a document outside version control nor a grouping a tracker holds
    # carries an author, so what is nameable is *which* placements changed under this pass and not
    # who changed them. Naming a session would be a fabricated attestation.
    # ⚠️ Compared as text, so a baseline a row table wrote with integer labels reads the same as
    # one naming each place by its own word.
    was_places = {
        identifier(one): {str(place) for place in reader.as_list(where)}
        for one, where in reader.as_block(baseline.get("places")).items()
    }
    now_places = {
        identifier(one): set(where) for one, where in (state.get("places") or {}).items()}
    # ⚠️ Under a grouping only the live items are compared: a landed item stays in the grouping it
    # shipped in, and that grouping stops being read once it closes -- which moves nothing.
    moved = in_order(
        one for one in set(was_places) | set(now_places)
        if was_places.get(one, set()) != now_places.get(one, set())
        and (record["carrier"] != A_GROUPING or one in set(live))
    )
    if moved:
        print(f"  placements moved   : {shown_list(moved)}  — ⛔ another pass's edits: report them "
              "and leave them alone. The record carries no author, so whose they are is "
              "unestablished")
    if record["carrier"] == A_DOCUMENT:
        was = baseline.get("record_sha")
        if was not in (None, state.get("record_sha")):
            print("  ⚠️ the record changed since that pass — another session's edit, whose it is "
                  "unestablished. ⛔ Re-read before editing, and repair nothing (§ 40)")


# --- the modes -------------------------------------------------------------


def startable(configuration: reader.Config, tracker: ports.Port) -> int:
    """Which items MAY be started, from the tracker and § 4.6 alone.

    ⛔ **Not an ordering, and the output says so.** What this answers is the *may* question --
    every live item all of whose blockers have left the live set -- grouped by the tier § 4.6
    carries. Which of them to take next is § 12's answer, and § 40's record is where the argument
    for that order lives. ⚠️ **It reads no record and no baseline**, which is what makes it the one
    mode that answers for a project whose record does not exist yet.
    """
    held = backlog(tracker)
    edges, unreadable = relations(tracker, held["live"])
    live = set(held["live"])
    blocked = {n for b, n in edges if b in live}
    ready = [one for one in held["live"] if one not in blocked]
    prefix, acceptable = tiers_of(configuration)
    field = tier_field(configuration, prefix)
    by_tier: dict[str | None, list[Item]] = collections.defaultdict(list)
    for number in ready:
        by_tier[tier_of(held["items"].get(number) or {}, prefix, field)].append(number)
    print(f"tracker              : {configuration.get('tracker.kind')}   "
          "(the port, and nothing outside this project's configuration)")
    print(f"startable now        : {len(ready)} of {len(held['live'])} live — every blocker landed")
    if held["at_limit"]:
        print(f"  ⚠️ AT THE BOUND     : the read filled its bound of {held['limit']}, so this "
              "answer may be short")
    if unreadable:
        print(f"  ⛔ UNREADABLE       : {shown_list(unreadable)}  — blockers asked for and not "
              "answered")

    def show(label: str, numbers: list[Item], note: str = "") -> None:
        for number in numbers:
            title = str((held["items"].get(number) or {}).get("title") or "")
            print(f"  {label:<14}  {shown(number)}  {title[:58]}{note}")

    for tier in acceptable:
        show(tier, in_order(by_tier.get(tier, [])))
    for tier in sorted(one for one in by_tier if one is not None and one not in acceptable):
        show("⛔ " + tier, in_order(by_tier[tier]), "   — a tier the facet does not carry")
    # Last, and never folded into the lowest tier: § 4.6 reads an item carrying no value as
    # unranked, so the order this prints in is arrival and not rank.
    show("unranked", in_order(by_tier.get(None, [])))
    print("\n⚠️ which items MAY be started. Which to take next is the ordering facet's answer "
          "(§ 12), read from the record § 40 states.")
    return 1 if any(
        one is not None and one not in acceptable for one in by_tier
    ) or unreadable else 0


def bootstrap(configuration: reader.Config, tracker: ports.Port, record: Record) -> int:
    """The one run that proceeds with no record: what an ordering would have to order.

    ⛔ **Writes nothing.** Under the document carrier the ordering is drafted, summarised and
    written once the person running the role has approved it; under the grouping carrier the
    grouping is created through the port. Either way a place in the ordering is **yield**, which
    nothing derives, so a run that wrote one would be ordering the work on this toolkit's own
    judgement (§ 12, § 40).
    """
    if directory_missing(record):
        print(f"⚠️ DIRECTORY MISSING : {said_of_missing(record)}. Where this is the project's "
              "first ordering, the directory is created with the record (§ 40).\n")
    held = backlog(tracker)
    edges, unreadable = relations(tracker, held["live"])
    print(f"record               : {record['carrier']} — {record['names']}")
    if record["carrier"] == A_DOCUMENT:
        print(f"  to be written at   : {record['document']}")
    else:
        print("  to be created      : with `--create --in <value>`, which is the port's own "
              "`create_grouping` and nowhere else")
    print(f"live items           : {len(held['live'])}")
    if held["at_limit"]:
        print(f"  ⚠️ AT THE BOUND     : the read filled its bound of {held['limit']}")
    report_tiers(configuration, held["items"], held["live"])
    strata, behind, _isolated, _fresh = report_relations(
        held["items"], held["live"], edges, unreadable, None, set())
    print(f"\nlayers               : {len(strata)}  — the relations' own constraints; "
          "⛔ a layer is not a place, and the order inside one is yield to argue")
    blockers: dict[Item, set[Item]] = collections.defaultdict(set)
    for blocker, dependent in edges:
        blockers[dependent].add(blocker)
    for rank, layer in enumerate(strata, 1):
        print(f"  layer {rank} ({len(layer)} item{'s' if len(layer) != 1 else ''})")
        for number in layer:
            held_by = in_order(blockers[number] & set(held["live"]))
            behind_it = ("← " + ", ".join(shown(one) for one in held_by) + "  ") if held_by else ""
            title = str((held["items"].get(number) or {}).get("title") or "")
            print(f"      {shown(number)}  {behind_it}{title[:60]}")
    if behind:
        print(f"  unorderable        : {shown_list(behind)}  — break the cycle before placing any "
              "of them")
    print("\n⛔ nothing written. Summarise this, and bring the record into existence only once the "
          "person running this has approved the ordering.")
    return 1


PLACE_ASKED, NOT_OPENED = 5, 6

QUOTED = re.compile(r"""(?<![^\s\[,])(?:'(?:[^']|'')*'|"(?:[^"\\]|\\.)*")""")
COMMENT = re.compile(r"(?:^|\s)#")
VERSION = re.compile(r"\d+(?:\.\d+)+")


def _numbers(name: str) -> tuple[int, ...] | None:
    if not VERSION.fullmatch(name):
        return None
    parts = [int(one) for one in name.split(".")]
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def place_of(value: str, sequence: list[str], before: str = "", after: str = "") -> int | None:
    for given, step in ((before, 0), (after, 1)):
        if given:
            found = [at for at, one in enumerate(sequence) if one.casefold() == given.casefold()]
            if not found:
                raise Stop(f"{given!r} is not in `{SEQUENCE}`, which holds "
                           + (", ".join(map(repr, sequence)) or "nothing") + " (§ 40).")
            return found[0] + step
    if not sequence:
        return 0
    new, held = _numbers(value), [_numbers(one) for one in sequence]
    known = [one for one in held if one is not None]
    if new is None or len(known) != len(held) or new in known \
            or any(one >= other for one, other in zip(known, known[1:])):
        return None
    return next((at for at, one in enumerate(known) if one > new), len(known))


def _main_root(root: str) -> str:
    asked = subprocess.run(
        ["git", "-C", root, "rev-parse", "--path-format=absolute", "--show-toplevel",
         "--git-common-dir"], capture_output=True, text=True, check=False)
    lines = asked.stdout.splitlines()
    if asked.returncode != 0 or len(lines) != 2 or os.path.basename(lines[1]) != ".git":
        return root
    inside = os.path.relpath(os.path.realpath(root), os.path.realpath(lines[0]))
    return os.path.normpath(os.path.join(os.path.dirname(lines[1]), inside))


def _places(sequence: list[str], value: str) -> bool:
    return any(one.casefold() == value.casefold() for one in sequence)


def _stated_at(root: str) -> list[str]:
    try:
        return [str(one).strip() for one in reader.as_list(
            reader.load(root, check_paths=False).get(SEQUENCE))]
    except (reader.ConfigError, OSError) as error:
        raise Stop(f"the configuration at {root!r} could not be read -- {error}") from error


def _supplier(root: str) -> str:
    try:
        source = reader.load(root, check_paths=False).get("private.source")
    except reader.ConfigError:
        source = None
    return f"the project's private file, `{source}`" if source else "no file this reader names"


def record_place(root: str, sequence: list[str]) -> str:
    path = os.path.realpath(os.path.join(root, reader.CONFIG_PATH))
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            standing = handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise Stop(f"{path} could not be read, so the order was not changed -- {error}") from error
    shape = Stop(f"`{SEQUENCE}` in {path} is written in a shape this cannot edit. Add the grouping "
                 "there by hand, then run this again.")
    if configure.stated_line(standing, SEQUENCE) is None:
        if configure.states(standing, SEQUENCE):
            raise shape
        raise Stop(f"`{SEQUENCE}` is not stated in {path}, so its place cannot be written there. "
                   f"It comes from {_supplier(root)}. Add the grouping there, then run this again.")
    answers: reader.Block = {"ordering": {"record": {"sequence": list(sequence)}}}
    text, _changed, unplaced = configure.edited(standing, answers)
    if unplaced:
        raise shape

    kept = {line.strip() for line in text.splitlines()}
    lost = [line.strip() for line in standing.splitlines()
            if COMMENT.search(QUOTED.sub("''", line)) and line.strip() not in kept]
    if lost:
        raise Stop(f"`{SEQUENCE}` in {path} carries a comment that writing the place would lose: "
                   f"{lost[0]}. Write the order there by hand as {', '.join(sequence)}, then run "
                   "this again.")

    def put(content: str) -> None:
        handle, beside = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".mjolnir-")
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="") as written:
                written.write(content)
            os.chmod(beside, stat.S_IMODE(os.stat(path).st_mode))
            os.replace(beside, path)
        except OSError:
            os.unlink(beside)
            raise

    try:
        put(text)
    except OSError as error:
        raise Stop(f"{path} could not be written, so nothing was opened -- {error}") from error
    try:
        holds = _stated_at(root) == sequence
        why = "it does not read back"
    except Stop as error:
        holds, why = False, str(error)
    if not holds:
        put(standing)
        raise Stop(f"the new order was taken out of {path} again: {why}. Nothing was opened.")
    return path


def _placed(root: str, record: Record, value: str, before: str, after: str) -> int | None:
    sequence = list(record.get("sequence") or [])
    if not _places(sequence, value):
        at = place_of(value, sequence, before, after)
        if at is None:
            print(f"Where does {value!r} go in the order? It cannot be told from its name.\n"
                  f"  the order now      : {', '.join(sequence)}\n"
                  "  nothing was written and nothing was opened. Ask the person, then run this "
                  "again with `--before <one of them>` or `--after <one of them>`.")
            return PLACE_ASKED
        sequence.insert(at, value)
        path = record_place(root, sequence)
        print(f"place recorded       : {value!r} is place {at + 1} of {', '.join(sequence)}\n"
              f"  written to         : {path}\n"
              "  ⚠️ the edit is not committed: it still has to land like any other change")
    main = _main_root(root)
    if os.path.realpath(main) != os.path.realpath(root) and not _places(_stated_at(main), value):
        print(f"not opened           : the main checkout at {main} does not place {value!r} yet, "
              "and opening it now would stop the queue of every other session. Run this again "
              f"once the edit has landed there, or with `--root {main}`.")
        return NOT_OPENED
    return None


def create(configuration: reader.Config, tracker: ports.Port, record: Record,
           value: str | None, root: str = ".", before: str = "", after: str = "") -> int:
    """The grouping carrier's half of bringing an ordering into existence (§ 40).

    ⛔ **A write through the port and nowhere else.** A grouping the tracker does not hold is one
    no `grouping_items` can read, so a record kept anywhere but the tracker would be an ordering
    the next pass cannot find -- which is why § 40 states this act as the port's.

    ⚠️ **No approval of its own**, which is § 40's own division: what carries an approval is
    *writing an order of work*, and a grouping is a named set. What goes into it is the role's
    ordinary pass.
    """
    if record["carrier"] != A_GROUPING:
        raise Stop(
            f"`--create` brings one of § 4.8's groupings into existence, and this project's record "
            f"is a {record['carrier']}. A document is written by the role once the person running "
            "it has approved the ordering, which is `--bootstrap` and then the write (§ 40)."
        )
    if not str(value or "").strip():
        raise Stop("`--create` needs the grouping's own value: name it with `--in <value>`.")
    if record.get("order") == BY_SEQUENCE:
        if not tracker.implements("create_grouping"):
            raise Stop(f"this tracker cannot open a grouping, so {str(value).strip()!r} was neither "
                       "opened nor placed. Whoever opens it by hand adds it to "
                       f"`{SEQUENCE}` at the same time (§ 3).")
        stopped = _placed(root, record, str(value).strip(), before.strip(), after.strip())
        if stopped is not None:
            return stopped
    elif before or after:
        raise Stop(f"`--before` and `--after` place a grouping in `{SEQUENCE}`, which this project "
                   f"does not order by (`{ORDER}`).")
    answer = reader.as_block(_answered(
        tracker.create_in(record["grouping"], str(value).strip()),
        f"the grouping {record['grouping']!r}",
    ))
    print(f"record               : {record['carrier']} — {record['names']}")
    print(f"  value              : {answer.get('value')}")
    # ⚠️ Said apart, because the two are different facts: one this call made, and one it found.
    # A report that said *created* for both would claim a write that did not happen.
    print("  created            : "
          + ("yes" if answer.get("created") else "no — the tracker already held it"))
    print("\n⛔ nothing is in it yet. The ordinary pass is what places items, and a place in the "
          "ordering is yield (§ 40).")
    return 0


def pass_over(configuration: reader.Config, tracker: ports.Port, record: Record, *,
              stamp: bool, tested: set[Item],
              value: str | None = None, quiet: bool = False, queue: bool = False
              ) -> tuple[int, list[Item]]:
    """One read of the backlog, the relations and the record. Returns (the exit, the queue)."""
    # ⛔ Before either carrier's record is read: an absent directory is an absent *baseline* on
    # both, and a pass that went ahead would report no drift for want of anything to compare.
    if directory_missing(record):
        raise Stop(
            f"{said_of_missing(record)}. Where this is the project's first ordering, run "
            "`--bootstrap` and then create the directory (§ 40)."
        )
    layout, unread = places_of(tracker, record, value)
    if unread is not None:
        raise Stop(unread)
    # ⛔ A queue is refused where the stated order could not be read at run time, for the reason
    # `--queue` refuses an unordered record: a queue this mode could not justify is the toolkit
    # ordering the work on its own judgement (§ 12).
    if queue and layout["unordered"] is not None:
        raise Stop(f"there is no queue for this mode to read out: {layout['unordered']}.")
    # ⛔ And where the order leaves a place out: its items would print after every placed one, an
    # order neither the tracker nor the sequence states.
    unranked = [layout["places"][one][0] for one in layout["places"]
                if one not in set(layout["ranked"])]
    if queue and unranked:
        raise Stop("there is no queue for this mode to read out: the order does not place "
                   + ", ".join(map(repr, unranked)) + " (§ 40).")
    places = layout["places"]
    held = backlog(tracker)
    # ⛔ Every live item's blockers are read, the ones another grouping holds included: an item in
    # this grouping that blocks one elsewhere has a relation only that item's own read names.
    edges, unreadable = relations(tracker, held["live"])
    # ⛔ The pass's own live set is what this grouping holds and what no other open grouping does
    # (§ 40). Where every place is read at once nothing is elsewhere, and this is the whole set.
    everything_live = set(held["live"])
    elsewhere = set(layout["elsewhere"]) & everything_live
    live = [one for one in held["live"] if one not in elsewhere]
    scope = set(live)
    section = section_of(record, layout)
    whole_baseline = read_baseline(record["baseline"])
    baseline = baseline_section(whole_baseline, section)
    state: State = {
        "live": live,
        "edges": [list(edge) for edge in edges if edge[0] in scope or edge[1] in scope],
        # Where each item was placed, so a pass can say **which** placements moved under it.
        # ⛔ Carried because the record has no author: a file outside version control and a
        # grouping a tracker holds neither say who edited them, so what another session's residue
        # can be reported *as* is the placements that changed -- never a name.
        # ⚠️ Each place by its own name -- a row's label, a grouping's value -- and never by its
        # position: a grouping's label is where the order puts it, so a grouping planned ahead of
        # the others would otherwise move every item behind it with nobody having moved one.
        "places": {
            str(one): sorted(
                places[where][0] if record["carrier"] == A_GROUPING else str(where)
                for where in held_at)
            for one, held_at in _placement(places).items()
            if one in scope or one not in everything_live
        },
        "record_sha": digest_of(record.get("document", "")) if record["carrier"] == A_DOCUMENT
        else None,
    }
    if section is None and whole_baseline is not None and baseline is None:
        print(f"⚠️ the baseline at {record['baseline']} keeps one reading per grouping, and this "
              "pass reads every grouping at once, so it is read for none; a stamp writes it whole")
    # ⚠️ What another grouping's section knows about an item that has since moved here is read
    # too, and only once this grouping has a reading of its own: before that there is nothing to
    # measure a filing against, and a stamp of another grouping does not change that.
    known = (set(numbers_in(baseline.get("live"))) | elsewhere_in(whole_baseline, section, "live")
             ) if baseline else None
    settled = (set(numbers_in(baseline.get("tested")))
               | elsewhere_in(whole_baseline, section, "tested")) if baseline else set()
    settled |= tested
    carried = reader.as_block((baseline or {}).get("carried"))
    left_over = set(numbers_in(carried.get("unplaced"))) | set(numbers_in(carried.get("isolated")))
    if known is not None:
        # Anything a stamped pass left unresolved stays *new* for the checks scoped to new
        # filings, or stamping over a residue would hide it from every later run.
        known -= left_over - settled

    print(f"record               : {record['carrier']} — {record['names']}")
    if record["carrier"] == A_DOCUMENT:
        print(f"  at                 : {record['document']}  sha {state['record_sha']}")
    print(f"live items           : {len(live)}"
          + (f" of {len(held['live'])}" if elsewhere else ""))
    if layout["elsewhere_read"] is not None:
        counted = "unread" if layout["elsewhere_read"].startswith(UNREAD_ELSEWHERE) else len(
            elsewhere)
        print(f"  in other groupings : {counted}  — each is its own grouping's to place "
              f"and test, never this pass's ({layout['elsewhere_read']})")
    if section is not None and whole_baseline is not None and baseline is None:
        print(f"  ⚠️ the baseline holds no reading for {section!r} — "
              + ("a stamp writes this grouping's own" if SECTIONS in whole_baseline else
                 "it was written whole, mixing every grouping's items, and is read for none; "
                 "a stamp keeps one reading per grouping"))
    if held["at_limit"]:
        print(f"  ⚠️ AT THE BOUND     : the read filled its bound of {held['limit']}, so every "
              "figure below may be short")
    if held["unplaced_state"]:
        print(f"  ⛔ UNPLACED STATE   : {held['unplaced_state']}  — items no status here maps, "
              "counted as neither live nor landed")
    outside = report_tiers(configuration, held["items"], live)
    _strata, behind, isolated, fresh = report_relations(
        held["items"], live, edges, unreadable, known, settled)
    placement, unplaced, twice, still, stranded = report_coverage(
        tracker, record, layout, live, held["landed"])
    violations, readings = report_order(record, layout, placement, live, edges)
    report_drift(record, baseline, state, live,
                 [edge for edge in edges if edge[0] in scope or edge[1] in scope], elsewhere,
                 elsewhere_in(whole_baseline, section, "live"))

    # Printed in the record's own order, because that order is the whole answer to *which item is
    # next* and the starting role reads this as its queue. An item with no place has no order to be
    # read in, so it sorts and prints last rather than ahead of the first place.
    def place_of(number: Item) -> int | None:
        where = placement.get(number)
        return min(where) if where else None

    def in_record_order(one: Item) -> tuple[bool, int, tuple[int, str, int]]:
        return place_of(one) is None, place_of(one) or 0, order_key(one)

    # ⚠️ A blocker another grouping holds still blocks: it is live, wherever it is planned.
    blocked = {n for b, n in edges if b in everything_live}
    live_set = scope
    ready = sorted((one for one in live if one not in blocked), key=in_record_order)
    if not quiet:
        print(f"\nunblocked now        : {len(ready)}")
        for number in ready:
            where = place_of(number)
            title = str((held["items"].get(number) or {}).get("title") or "")
            print(f"  place {'—' if where is None else where!s:>3}  {shown(number)}  "
                  f"{title[:66]}")

    dirty = bool(
        unplaced or twice or still or stranded or violations or behind or outside or unreadable
        or any(needs_edit for _line, needs_edit in layout["notes"])
        # ⚠️ Read with a default, because the grouping carrier returns no readings at all: the
        # order is unavailable there, and an index into an empty answer would make a pass over
        # that carrier die where its verdict belongs.
        or readings.get("contradicted") or held["unplaced_state"]
    )
    residue = in_order(left_over & (set(unplaced) | set(isolated)) - settled)
    if residue and not quiet:
        print(f"\ncarried unresolved   : {shown_list(residue)}  — flagged by an earlier pass and "
              "still open")
    # ⛔ Said outright rather than left to be read off the figures: a pass with nothing to change
    # is the ordinary outcome, and a report that only ever lists problems leaves *no problems* and
    # *a pass that stopped early* reading alike (§ 11). ⚠️ It states what the pass found and never
    # that the ordering is right -- which is yield, and nobody's but the person's to judge.
    if not dirty and not quiet:
        print("\nnothing to change    : the live set, the tiers, the relations and the record "
              "agree. ⛔ Nothing written, this line included")
    if stamp:
        state.update({
            "at": "stamped",
            "clean": not dirty,
            # Residue left behind, so a stamp cannot bury it: these stay *new* next run.
            "carried": {"unplaced": unplaced, "isolated": fresh},
            "tested": in_order(settled & live_set),
        })
        write_section(record["baseline"], whole_baseline, section, state)
        if not quiet:
            print(f"\nbaseline written     : {record['baseline']}"
                  + ("  ⚠️ written while not clean" if dirty else ""))
    return (1 if dirty else 0), ready


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".", help="the skills root; defaults to the working one")
    parser.add_argument("--in", dest="value", default="",
                        help="the grouping's own value where the record is a grouping and states "
                             "no order between groupings — which time box, which release. § 4.8's "
                             "`current` is read by nothing in the procedure, so this arrives here "
                             "under either of its values. Refused beside a stated order, where a "
                             "pass reads every grouping; `--create` always takes one")
    parser.add_argument("--stamp", action="store_true",
                        help="write the baseline as the new one after reporting")
    parser.add_argument("--tested", default="",
                        help="the items whose require-versus-tolerate test was run and answered "
                             "'no edge'; recorded on --stamp so they stop being re-flagged")
    parser.add_argument("--queue", action="store_true",
                        help="print the takeable items in the record's order, one per line, and "
                             "nothing else")
    parser.add_argument("--startable", action="store_true",
                        help="which items MAY be started, from the tracker and the priority facet "
                             "alone — no record is read, and this is not an ordering")
    parser.add_argument("--bootstrap", action="store_true",
                        help="report the live state and the relations' layers for a project whose "
                             "record does not exist yet, and write nothing")
    parser.add_argument("--create", action="store_true",
                        help="bring the grouping the record names into existence, through the "
                             "port — the grouping carrier's half of the bootstrap")
    placing = parser.add_mutually_exclusive_group()
    placing.add_argument("--before", default="",
                         help="with --create, the grouping the new one goes just before")
    placing.add_argument("--after", default="",
                         help="with --create, the grouping the new one goes just after")
    args = parser.parse_args(argv, namespace=Arguments())
    # ⚠️ A key or a number, each in the shape the tracker names it -- ABC-12 as itself, and `#12`
    # or `12` as the number -- so a project on a keyed tracker can say which items it tested.
    tested = {identifier(one.group(0))
              for one in re.finditer(rf"{A_KEY.pattern}|\d+", args.tested)}
    try:
        configuration = reader.load(args.root, check_paths=False)
    except (reader.ConfigError, OSError) as error:
        print(f"the reader refused this project -- {error}", file=sys.stderr)
        return 2
    tracker = ports.Port(configuration, ports.port_spec())
    try:
        if (args.before or args.after) and not args.create:
            raise Stop("--before and --after place the grouping --create opens, and nothing else")
        if args.startable:
            # ⛔ Before the record is resolved, which is the whole of what this mode is for: the
            # *may* question is answered by the tracker and § 4.6, so a project whose record does
            # not exist yet must not be a refusal here.
            # ⛔ `--create` is in this list because it is a **write**: every other mode refuses the
            # flags that have nothing to act on, and the one flag left out of this guard was the
            # one whose omission is silent -- a pass asked to bring a grouping into existence
            # reported a startable set, exited 0 and created nothing.
            if args.stamp or args.tested or args.queue or args.bootstrap or args.create:
                raise Stop("--startable answers from the tracker alone and writes nothing, so "
                           "--stamp, --tested, --queue, --bootstrap and --create have nothing to "
                           "act on")
            return startable(configuration, tracker)
        record = record_of(configuration)
        # ⚠️ On the error stream, so `--queue`'s output stays the items and nothing else.
        stale = configuration.harness_derived_directories().get(DIR)
        if stale:
            print(f"⚠️ {stale}", file=sys.stderr)
        if args.create:
            if args.stamp or args.tested or args.queue or args.bootstrap:
                raise Stop("--create writes about the grouping alone and reads no record, so "
                           "--stamp, --tested, --queue and --bootstrap have nothing to act on")
            return create(configuration, tracker, record, args.value, args.root,
                          args.before, args.after)
        if args.bootstrap:
            if args.stamp or args.tested or args.queue:
                raise Stop("--bootstrap writes nothing, so --stamp, --tested and --queue have "
                           "nothing to act on here")
            layout, unread = places_of(tracker, record, args.value)
            # ⛔ **An ordering exists where the record places something, which is one reading for
            # both carriers and never a branch here.** A row table that is not there resolves to no
            # places at all, but a grouping always resolves to its own single place -- empty or not
            # -- so a test on the places themselves refused **every** bootstrap on that carrier,
            # telling a project whose ordering does not exist yet that it already orders its
            # backlog. ⚠️ A place that holds nothing is not an order of work: it is the set this
            # mode exists to report the layers of.
            if unread is None and any(held for _cell, held in layout["places"].values()):
                raise Stop(
                    f"this project already orders its backlog in {record['names']!r}, and "
                    "nothing here overwrites one. Run without --bootstrap (§ 40)."
                )
            return bootstrap(configuration, tracker, record)
        if args.queue:
            if args.stamp or args.tested:
                raise Stop("--queue reports a queue and writes nothing, so --stamp and --tested "
                           "have nothing to act on here")
            # ⛔ Refused where the record states no order between its places, rather than printed
            # from whatever order the items happened to come back in. § 12's contract is *most
            # takeable first*, and a queue this mode could not justify would be this toolkit
            # ordering the work on its own judgement -- which is the one judgement § 12 says is
            # never the toolkit's. ⚠️ A project whose record is a grouping states its own
            # `ordering.command` against its tracker's rank; this mode is not it.
            if not states_an_order(record):
                raise Stop(
                    f"this project keeps its order of work in the grouping {record['names']!r}, "
                    f"and states no order between two groupings (`{ORDER}` is `none`) — so "
                    "there is no queue for this mode to read out. What `ordering.command` names "
                    "on such a project is a command against the tracker's own rank, or the "
                    f"order is stated with `{ORDER}` (§ 12, § 40)."
                )
            # The report is suppressed rather than made conditional on a flag threaded through
            # every print: a consumer reading this as data gets the items and nothing else, and a
            # second printing path would be a second answer to one question.
            #
            # ⚠️ The pass's own verdict is deliberately not carried out of this mode. A run exits 1
            # on drift, and a consumer asking *which item is next* has no use for that: the queue
            # it was handed is correct either way, and a non-zero exit would read as *there is no
            # queue*. What the exit answers here is whether the queue could be produced, which is
            # what § 12 says a consumer reads.
            # ⛔ The stream that was there is what is put back, never `sys.__stdout__`: a caller
            # that had already redirected this -- a suite, a role capturing a run -- would
            # otherwise have its own capture replaced by the process's original, and the queue
            # would print somewhere nobody is reading.
            held, standing = io.StringIO(), sys.stdout
            try:
                sys.stdout = held
                _exit, ready = pass_over(
                    configuration, tracker, record, stamp=False, tested=tested,
                    value=args.value, quiet=True, queue=True)
            finally:
                sys.stdout = standing
            for number in ready:
                print(number)
            return 0
        exit_code, _ready = pass_over(
            configuration, tracker, record, stamp=args.stamp, tested=tested, value=args.value)
        return exit_code
    except (Stop, reader.ConfigError) as stop:
        print(f"stopped: {stop}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
