#!/usr/bin/env python3
"""Whether a label that yields once its grouping is exhausted still stops one item.

The rule is `plugins/mjolnir/config/schema.md § 5 -> A label that yields once its grouping is
exhausted`, cited and not restated: a `label_absent` entry stating `yields: grouping_exhausted`
stops an item only while another item in the item's own grouping is takeable. This module takes
that reading for the starting role, which runs the readiness list and asks this carrier about each
yielding label the item carries.

Usage:
    yields.py read --root DIR --item ITEM --grouping-value VALUE [--grouping NAME]
    yields.py --self-test

`--root` is the skills root. `--grouping-value` is the value the item carries for the grouping, read
off the item by the role as it reads the value `claim.py take` is handed; an item carrying none is
run without it, and every yielding label it carries then holds.

Exit status: 0 every yielding label the item carries yields, or it carries none; 3 at least one
holds, each naming the item that is takeable instead; 2 a reading could not be taken, so the label
holds and the output names what went unread; 1 the configuration or the command line was refused.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Optional, Protocol, TypedDict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402 -- the one reader of the configuration
import named_work  # noqa: E402 -- the one rendering of an item named for the person

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "reading"

CITATION = "schema § 5 → A label that yields once its grouping is exhausted"
ANCHOR = "a-label-that-yields-once-its-grouping-is-exhausted"
SURFACE = HERE.parent / "config" / "schema.md"

YIELDS = 0
REFUSED = 1
UNREAD = 2
HOLDS = 3

# The checks of § 5's library this carrier reads for another item. ⛔ Every other check a project's
# list carries is one it cannot answer for that item, so the item is unanswered and the label holds.
STATE_CHECK = "state_is"
BLOCKERS_CHECK = "no_open_blockers"
CLAIM_CHECK = "claim_free"
ANSWERED_CHECKS = {STATE_CHECK, BLOCKERS_CHECK, config.MARK_CHECK, CLAIM_CHECK}
INITIAL = "initial"
TERMINAL = "terminal"


class Tracker(Protocol):
    """What this carrier asks of the tracker port."""

    def implements(self, operation: str) -> bool: ...

    def invoke(self, operation: str, *args: object, **kwargs: object) -> "Answer": ...

    def items_in(self, grouping: Optional[str] = None, *args: object,
                 **kwargs: object) -> "Answer": ...

    def standing(self, role: str, item: config.Value) -> config.Block: ...


class Answer(Protocol):
    """One answer of the port: whether it was performed, and what it said."""

    @property
    def performed(self) -> bool: ...

    @property
    def result(self) -> object: ...

    @property
    def detail(self) -> str: ...


Blockers = Callable[[str], "tuple[list[str], Optional[str]]"]
Claimed = Callable[[str], Optional[bool]]


class Label(TypedDict):
    """One yielding label the item carries, and which way it went."""

    label: str
    grouping: Optional[str]
    yields: bool
    takeable: list[str]
    unanswered: list[str]
    unread: Optional[str]
    said: str


class Reading(TypedDict):
    """Every yielding label the item carries, and the exit the reading comes to."""

    item: str
    grouping_value: Optional[str]
    labels: list[Label]
    exit: int
    report: list[str]


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _labels_of(answer: object) -> list[str]:
    """The label names an item answer carries, in either shape an answer uses."""
    found: list[str] = []
    listed: list[object] = list(answer) if isinstance(answer, list) else []
    for one in listed:
        name = one.get("name") if isinstance(one, dict) else one
        if isinstance(name, str) and name:
            found.append(name)
    return found


def yielding_entries(readiness: object) -> list[config.Block]:
    """Every `label_absent` entry of § 5's list that states `yields: grouping_exhausted`."""
    listed: list[object] = list(readiness) if isinstance(readiness, list) else []
    found: list[config.Block] = []
    for one in listed:
        if isinstance(one, dict):
            entry: config.Block = one
            if (entry.get("check") == config.MARK_CHECK
                    and entry.get(config.YIELDS_KEY) == config.YIELDS_EXHAUSTED):
                found.append(entry)
    return found


def _startable(readiness: Sequence[config.Block]) -> set[str]:
    """The status roles a start accepts: `state_is`'s roles, or the initial one where none is listed."""
    roles: set[str] = set()
    for entry in readiness:
        if entry.get("check") == STATE_CHECK:
            listed: list[object] = list(entry.get("roles") or []) if isinstance(
                entry.get("roles"), list) else []
            roles.update(str(role) for role in listed if role)
    return roles or {INITIAL}


def _stopping_labels(readiness: Sequence[config.Block]) -> set[str]:
    """Every label a `label_absent` entry names, a yielding one included (§ 5)."""
    return {str(entry.get("label")) for entry in readiness
            if entry.get("check") == config.MARK_CHECK and entry.get("label")}


def label_reading(
    tracker: Tracker, readiness: Sequence[config.Block], item: str, label: str,
    grouping: Optional[str], value: Optional[str], blockers: Blockers, claimed: Claimed,
) -> Label:
    """Whether `label` still stops `item`: takeable is read for each other item in its grouping."""
    reading: Label = {"label": label, "grouping": grouping, "yields": False, "takeable": [],
                      "unanswered": [], "unread": None, "said": ""}

    def held(why: str) -> Label:
        reading["unread"] = why
        reading["said"] = (f"`{label}` holds: {why}, and a reading that could not be taken "
                           f"holds the label ({CITATION}).")
        return reading

    if not value:
        return held("the item carries no value for the grouping, so there is no grouping to read")
    if not tracker.implements("grouping_items"):
        return held("this tracker cannot list what a grouping holds")
    try:
        answered = tracker.items_in(grouping, value)
    except config.ConfigError as error:
        return held(f"the grouping {value!r} could not be listed ({error})")
    if not answered.performed:
        return held(f"the grouping {value!r} could not be listed ({answered.detail})")
    listing: config.Block = {}
    if isinstance(answered.result, dict):
        listing = answered.result
    if listing.get("at_limit"):
        return held(f"the tracker cut its listing of {value!r}, so it was not read whole")
    unasked = sorted({str(entry.get("check")) for entry in readiness} - ANSWERED_CHECKS)
    startable = _startable(readiness)
    stopping = _stopping_labels(readiness)
    instead: list[str] = []
    raw = listing.get("items")
    others: list[object] = list(raw) if isinstance(raw, list) else []
    for one in others:
        stood = tracker.standing(TERMINAL, config.as_value(one))
        other = _text(stood.get("item")) or str(stood.get("item") or "")
        if not other or other.lstrip("#") == item.lstrip("#"):
            continue
        if stood.get("closed") or stood.get("reached"):
            continue
        # ⛔ Named for the person by number and title (§ 8), the title the listing carries.
        shown = named_work.named(other.lstrip("#"), _text(stood.get("title")) or None,
                                 "the listing carried none")
        role = _text(stood.get("role"))
        if role and role not in startable:
            continue
        if stopping & set(_labels_of(stood.get("labels"))):
            continue
        waiting, unread = blockers(other)
        if unread is not None:
            reading["unanswered"].append(f"{shown}: what blocks it went unread ({unread})")
            continue
        if waiting:
            continue
        taken = claimed(other)
        if taken is None:
            reading["unanswered"].append(f"{shown}: whether a ref claims it went unread")
            continue
        if taken:
            continue
        if not role:
            reading["unanswered"].append(f"{shown}: no status a start accepts was read")
            continue
        if unasked:
            reading["unanswered"].append(
                f"{shown}: the list's {', '.join(unasked)} cannot be read for another item here")
            continue
        reading["takeable"].append(other)
        instead.append(shown)
    if reading["takeable"]:
        reading["said"] = (f"`{label}` holds: {', '.join(instead)} in {value!r} "
                           f"is takeable instead ({CITATION}).")
    elif reading["unanswered"]:
        reading["said"] = (f"`{label}` holds: whether {value!r} is exhausted could not be read "
                           f"for {len(reading['unanswered'])} item(s) ({CITATION}).")
    else:
        reading["yields"] = True
        reading["said"] = (f"`{label}` yields: no other item in {value!r} is takeable — each "
                           f"is closed, started, marked, blocked or claimed ({CITATION}).")
    return reading


def decide(
    configuration: config.Config, tracker: Tracker, item: str, value: Optional[str],
    grouping: Optional[str], blockers: Blockers, claimed: Claimed,
) -> Reading:
    """Every yielding label `item` carries, each read against the item's grouping."""
    raw = configuration.get("readiness")
    listed: list[object] = list(raw) if isinstance(raw, list) else []
    readiness: list[config.Block] = [one for one in listed if isinstance(one, dict)]
    found: Reading = {"item": item, "grouping_value": value, "labels": [], "exit": YIELDS,
                      "report": []}
    entries = yielding_entries(readiness)
    if not entries:
        found["report"] = [f"No `label_absent` entry yields here, so nothing is read ({CITATION})."]
        return found
    answered = tracker.invoke("read_item", item)
    if not answered.performed:
        found["exit"] = UNREAD
        found["report"] = [f"{named_work.named(item.lstrip('#'), None, answered.detail)}: "
                           f"every yielding label is taken as holding ({CITATION})."]
        return found
    item_answer: config.Block = {}
    if isinstance(answered.result, dict):
        item_answer = answered.result
    carried = set(_labels_of(item_answer.get("labels")))
    for entry in entries:
        label = str(entry.get("label"))
        if label not in carried:
            continue
        named = entry.get("grouping")
        reading = label_reading(tracker, readiness, item, label,
                                named if isinstance(named, str) else grouping,
                                value, blockers, claimed)
        found["labels"].append(reading)
        found["report"].append(reading["said"])
    if any(one["unread"] for one in found["labels"]):
        found["exit"] = UNREAD
    elif any(not one["yields"] for one in found["labels"]):
        found["exit"] = HOLDS
    if not found["labels"]:
        title = _text(item_answer.get("title")) or None
        found["report"] = [f"{named_work.named(item.lstrip('#'), title, 'the item carried none')}"
                           f" carries no yielding label ({CITATION})."]
    return found


def _claims(root: str) -> Claimed:
    """Whether a published ref claims an item, read off one listing of the remote's refs."""
    import claim  # noqa: PLC0415 -- the one reading of the branch namespace

    try:
        refs = [branch for branch, _sha in claim.all_refs(root, "origin")]
    except Exception:  # noqa: BLE001 -- refs unread are said per item, never read as free
        return lambda _item: None
    return lambda item: any(claim.ref_is_for_item(branch, item) for branch in refs)


# ---- the suite. Each rule is first shown a planted violation it must redden on. ----


class _Said:
    def __init__(self, result: object, performed: bool = True, detail: str = "") -> None:
        self._result, self._performed, self._detail = result, performed, detail

    @property
    def performed(self) -> bool:
        return self._performed

    @property
    def result(self) -> object:
        return self._result

    @property
    def detail(self) -> str:
        return self._detail


class _Fake:
    """A tracker holding one grouping's items: `(number, role, labels, closed)` each."""

    def __init__(self, items: list[tuple[str, str, list[str], bool]], cut: bool = False,
                 lists: bool = True) -> None:
        self.items, self.cut, self.lists = items, cut, lists

    def implements(self, operation: str) -> bool:
        return self.lists or operation != "grouping_items"

    def invoke(self, operation: str, *args: object, **kwargs: object) -> _Said:
        number = str(args[0]) if args else ""
        for one, _role, labels, _closed in self.items:
            if one == number:
                return _Said({"number": number, "title": f"Planted item {number}",
                              "labels": [{"name": l} for l in labels]})
        return _Said(None, performed=False, detail="no such item")

    def items_in(self, grouping: Optional[str] = None, *args: object,
                 **kwargs: object) -> _Said:
        listed: list[object] = [{"number": one} for one, _r, _l, _c in self.items]
        return _Said({"items": listed, "at_limit": self.cut})

    def standing(self, role: str, item: config.Value) -> config.Block:
        number = str(config.as_block(item).get("number"))
        for one, held, labels, closed in self.items:
            if one == number:
                return {"item": one, "title": f"Planted item {one}", "role": held,
                        "labels": labels, "closed": closed, "reached": held == TERMINAL}
        return {"item": number}


class _Planted(config.Config):
    """A configuration holding only a readiness list."""

    def __init__(self, readiness: list[config.Block]) -> None:  # noqa: D107
        self.readiness = readiness

    def get(self, path: str, default: config.Value = None) -> config.Value:
        return config.as_value(self.readiness) if path == "readiness" else default


def self_test() -> int:
    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        if not held:
            failures += 1

    mark, gate = "by-hand", "needs-questions"
    readiness: list[config.Block] = [
        {"check": "state_is", "roles": [INITIAL], "stop": "…"},
        {"check": "no_open_blockers", "stop": "…"},
        {"check": "label_absent", "label": mark, "yields": config.YIELDS_EXHAUSTED, "stop": "…"},
        {"check": "label_absent", "label": gate, "stop": "…"},
    ]
    planted = _Planted(readiness)

    def none_block(_item: str) -> tuple[list[str], Optional[str]]:
        return [], None

    def free(_item: str) -> Optional[bool]:
        return False

    def run(items: list[tuple[str, str, list[str], bool]], *, blockers: Blockers = none_block,
            claimed: Claimed = free, value: Optional[str] = "0.2", cut: bool = False,
            lists: bool = True, configuration: config.Config = planted) -> Reading:
        return decide(configuration, _Fake(items, cut, lists), "1", value, None, blockers,
                      claimed)

    marked = ("1", INITIAL, [mark], False)
    print("The label holds while another item in the grouping is takeable:")
    one_free = run([marked, ("2", INITIAL, [], False)])
    check("a free, unblocked, unmarked open item holds the label, and is named by title",
          one_free["exit"] == HOLDS and one_free["labels"][0]["takeable"] == ["2"]
          and '#2 "Planted item 2"' in one_free["report"][0]
          and named_work.bare(one_free["report"][0]) == [], json.dumps(one_free))

    print("\nThe label yields once nothing else in the grouping is takeable:")
    exhausted = run([
        marked,
        ("2", INITIAL, [], False),                # blocked, below
        ("3", INITIAL, [], False),                # claimed, below
        ("4", "in_flight", [], False),            # started
        ("5", TERMINAL, [], True),                # done
        ("6", INITIAL, [gate], False),            # marked by the not-ready label
        ("7", INITIAL, [mark], False),            # marked by the yielding label itself
    ], blockers=lambda one: ((["9"], None) if one == "2" else ([], None)),
        claimed=lambda one: one == "3")
    check("blocked, claimed, started, closed and marked items leave the label yielding",
          exhausted["exit"] == YIELDS and exhausted["labels"][0]["yields"],
          json.dumps(exhausted))
    check("and the reading says the label yielded and why",
          "yields" in exhausted["report"][0] and "0.2" in exhausted["report"][0],
          str(exhausted["report"]))

    print("\nA reading that could not be taken holds the label:")
    for label, reading in (
        ("another item whose blockers went unread",
         run([marked, ("2", INITIAL, [], False)],
             blockers=lambda _one: ([], "planted: the tracker said no"))),
        ("another item whose claim went unread",
         run([marked, ("2", INITIAL, [], False)], claimed=lambda _one: None)),
        ("a listing the tracker cut", run([marked], cut=True)),
        ("a tracker that cannot list a grouping", run([marked], lists=False)),
        ("an item carrying no value for the grouping", run([marked], value=None)),
        ("a check the carrier cannot read for another item",
         run([marked, ("2", INITIAL, [], False)],
             configuration=_Planted(readiness + [{"check": "field_present", "field": "x"}]))),
    ):
        check(label, reading["exit"] in (HOLDS, UNREAD)
              and not any(one["yields"] for one in reading["labels"]), json.dumps(reading))

    print("\nPlanted violations, each of which must be caught:")

    two_marked = [marked, ("7", INITIAL, [mark], False)]
    global _stopping_labels
    honest = _stopping_labels

    def only_marks(entries: Sequence[config.Block]) -> set[str]:
        return {str(one.get("label")) for one in entries
                if one.get("check") == config.MARK_CHECK and one.get("label")
                and one.get(config.YIELDS_KEY) != config.YIELDS_EXHAUSTED}

    _stopping_labels = only_marks
    try:
        planted_reading = run(two_marked)
    finally:
        _stopping_labels = honest
    held_reading = run(two_marked)
    check("a reading leaving the yielding label out of what stops another item is caught: "
          "two marked items would each count the other takeable",
          planted_reading["exit"] == HOLDS and held_reading["exit"] == YIELDS,
          json.dumps([planted_reading, held_reading]))
    never = run([marked], configuration=_Planted(
        [dict(one, yields=config.YIELDS_NEVER) if one.get("label") == mark else one
         for one in readiness]))
    check("a label stating `never` is read by nothing here", never["labels"] == []
          and never["exit"] == YIELDS, json.dumps(never))
    unmarked = decide(planted, _Fake([("1", INITIAL, [], False)]), "1", "0.2", None,
                      none_block, free)
    check("an item carrying no yielding label reads nothing", unmarked["labels"] == [],
          json.dumps(unmarked))

    print("\nThe surface and the reader:")
    try:
        surface = config.read_surface(str(SURFACE))
    except OSError:
        surface = ""
    check(f"the surface carries the subsection this carrier cites (#{ANCHOR})",
          "### A label that yields once its grouping is exhausted" in surface)
    check("and the alternation the reader holds `yields` to",
          "yields:  never | grouping_exhausted" in surface)

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


class _Arguments(argparse.Namespace):
    self_test: bool = False
    command: Optional[str] = None
    root: str = "."
    item: str = ""
    grouping_value: Optional[str] = None
    grouping: Optional[str] = None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    reading = sub.add_parser("read", help="whether each yielding label the item carries holds")
    reading.add_argument("--root", required=True, help="the skills root")
    reading.add_argument("--item", required=True)
    reading.add_argument("--grouping-value", default=None,
                         help="the value the item carries for the grouping")
    reading.add_argument("--grouping", default=None,
                         help="which grouping, where the project carries several")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.command != "read":
        parser.print_help()
        return REFUSED
    try:
        configuration = config.load(args.root)
        import load  # noqa: PLC0415 -- the brief's own blocker reading
        import port  # noqa: PLC0415 -- the tracker, asked only here

        tracker = port.load(args.root)
    except (config.ConfigError, OSError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return REFUSED

    def blockers(other: str) -> tuple[list[str], Optional[str]]:
        return load.blockers_of(tracker, other)

    got = decide(configuration, tracker, args.item, args.grouping_value, args.grouping,
                 blockers, _claims(args.root))
    print(json.dumps(got, indent=2, ensure_ascii=False))
    return got["exit"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
