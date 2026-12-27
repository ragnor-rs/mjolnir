#!/usr/bin/env python3
"""Whether a label that yields once its grouping is exhausted still stops one item.

The rule is `plugins/mjolnir/config/schema.md § 5 -> A label that yields once its grouping is
exhausted`, cited and not restated: a `label_absent` entry stating `yields: grouping_exhausted`
stops an item only while another item in the item's own grouping is takeable. This module takes
that reading for the starting role, which runs the readiness list and asks this carrier about each
yielding label the item carries.

Usage:
    yields.py read --root DIR [--code-root DIR] --item ITEM --grouping-value VALUE \
        [--grouping NAME]
    yields.py --self-test

`--root` is the skills root, and `--code-root` the repository the item belongs to, whose refs are
the claims read (the skills root where it is not given). `--grouping-value` is the value the item
carries for the grouping, read off the item by the role as it reads the value `claim.py take` is
handed; an item carrying none is run without it, and every yielding label it carries then holds.

Exit status: 0 every yielding label the item carries yields, or it carries none; 3 at least one
holds, each naming the item that is takeable instead; 2 a reading could not be taken, so the label
holds and the output names what went unread, an item whose own reading went unread included; 1 the
configuration or the command line was refused.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NoReturn, Optional, Protocol, TypedDict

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
BLOCKERS_CHECK = config.BLOCKERS_CHECK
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


def _startable(readiness: Sequence[config.Block]) -> Optional[set[str]]:
    """The status roles `state_is` accepts, or None where the list carries no `state_is` (§ 5)."""
    roles: Optional[set[str]] = None
    for entry in readiness:
        if entry.get("check") == STATE_CHECK:
            stated = entry.get("roles")
            listed: list[config.Value] = stated if isinstance(stated, list) else [INITIAL]
            roles = (roles or set()) | {str(role) for role in listed if role}
    return roles


def _stopping_labels(readiness: Sequence[config.Block]) -> set[str]:
    """Every label a `label_absent` entry names, a yielding one included (§ 5)."""
    return {str(entry.get("label")) for entry in readiness
            if entry.get("check") == config.MARK_CHECK and entry.get("label")}


def label_reading(
    tracker: Tracker, readiness: Sequence[config.Block], item: str, label: str,
    grouping: Optional[str], value: Optional[str], blockers: Blockers, claimed: Claimed,
    own_repo: Optional[str] = None,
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
    asks_blockers = any(entry.get("check") == BLOCKERS_CHECK for entry in readiness)
    itself = False
    stopping = _stopping_labels(readiness)
    instead: list[str] = []
    raw = listing.get("items")
    others: list[object] = list(raw) if isinstance(raw, list) else []
    for one in others:
        stood = tracker.standing(TERMINAL, config.as_value(one))
        other = _text(stood.get("item")) or str(stood.get("item") or "")
        if not other:
            continue
        held_in = _text(stood.get("repo")) or None
        # ⛔ A number is the item only in its own repository: one held in another is told apart.
        elsewhere = held_in is not None and held_in != own_repo
        if other.lstrip("#") == item.lstrip("#") and not elsewhere:
            itself = True
            continue
        if stood.get("closed") or stood.get("reached"):
            continue
        # ⛔ Named for the person by number and title (§ 8), the title the listing carries.
        shown = named_work.named(f"{held_in}#{other.lstrip('#')}" if elsewhere
                                 else other.lstrip("#"), _text(stood.get("title")) or None,
                                 "the listing carried none")
        role = _text(stood.get("role"))
        if startable is not None and role and role not in startable:
            continue
        if stopping & set(_labels_of(stood.get("labels"))):
            continue
        if elsewhere:
            reading["unanswered"].append(
                f"{shown}: held in another repository, whose claims are not read here")
            continue
        if asks_blockers:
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
        if startable is not None and not role:
            reading["unanswered"].append(f"{shown}: no status a start accepts was read")
            continue
        if unasked:
            reading["unanswered"].append(
                f"{shown}: the list's {', '.join(unasked)} cannot be read for another item here")
            continue
        reading["takeable"].append(other)
        instead.append(shown)
    if not itself:
        return held(f"the item is not in the listing of {value!r}, so that is not the grouping "
                    "it carries")
    if reading["takeable"]:
        reading["said"] = (f"`{label}` holds: {', '.join(instead)} in {value!r} "
                           f"is takeable instead ({CITATION}).")
    elif reading["unanswered"]:
        return held(f"whether {value!r} is exhausted could not be read for "
                    f"{len(reading['unanswered'])} item(s): {'; '.join(reading['unanswered'])}")
    else:
        reading["yields"] = True
        reading["said"] = (f"`{label}` yields: no other item in {value!r} is takeable — each "
                           f"is closed, started, marked, blocked or claimed ({CITATION}).")
    return reading


def decide(
    configuration: config.Config, tracker: Tracker, item: str, value: Optional[str],
    grouping: Optional[str], blockers: Blockers, claimed: Claimed,
    own_repo: Optional[str] = None,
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
    if not isinstance(item_answer.get("labels"), list):
        found["exit"] = UNREAD
        found["report"] = [f"{named_work.named(item.lstrip('#'), None, 'its answer was unread')}:"
                           f" the tracker's answer carries no label list, so every yielding label"
                           f" is taken as holding ({CITATION})."]
        return found
    carried = set(_labels_of(item_answer.get("labels")))
    for entry in entries:
        label = str(entry.get("label"))
        if label not in carried:
            continue
        named = entry.get("grouping")
        reading = label_reading(tracker, readiness, item, label,
                                named if isinstance(named, str) else grouping,
                                value, blockers, claimed, own_repo)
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
    """Whether a claim holds an item, as § 10 reads one: a ref whose work landed holds none.

    One listing of the remote's refs finds the candidates; only an item a ref names is read
    through `claim.status_for_item`, whose `contending` leaves out a landed ref.
    """
    import claim  # noqa: PLC0415 -- the one reading of the branch namespace

    try:
        refs = [branch for branch, _sha in claim.all_refs(root, "origin")]
    except Exception:  # noqa: BLE001 -- refs unread are said per item, never read as free
        return lambda _item: None

    def claimed(item: str) -> Optional[bool]:
        if not any(claim.ref_is_for_item(branch, item) for branch in refs):
            return False
        try:
            return bool(claim.status_for_item(root, item).contending())
        except Exception:  # noqa: BLE001 -- a claim unread holds the label, never reads as free
            return None

    return claimed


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
                 lists: bool = True, *, elsewhere: Sequence[tuple[str, str]] = (),
                 hidden: Sequence[str] = (), bare: bool = False) -> None:
        self.items, self.cut, self.lists = items, cut, lists
        # `elsewhere`: (number, repository) of free items listed from another repository;
        # `hidden`: numbers the listing leaves out; `bare`: an item answer with no label list.
        self.elsewhere, self.hidden, self.bare = elsewhere, hidden, bare

    def implements(self, operation: str) -> bool:
        return self.lists or operation != "grouping_items"

    def invoke(self, operation: str, *args: object, **kwargs: object) -> _Said:
        number = str(args[0]) if args else ""
        for one, _role, labels, _closed in self.items:
            if one == number:
                if self.bare:
                    return _Said({"number": number, "title": f"Planted item {number}"})
                return _Said({"number": number, "title": f"Planted item {number}",
                              "labels": [{"name": l} for l in labels]})
        return _Said(None, performed=False, detail="no such item")

    def items_in(self, grouping: Optional[str] = None, *args: object,
                 **kwargs: object) -> _Said:
        listed: list[object] = [{"number": one} for one, _r, _l, _c in self.items
                                if one not in self.hidden]
        listed.extend({"number": one, "repo": repo} for one, repo in self.elsewhere)
        return _Said({"items": listed, "at_limit": self.cut})

    def standing(self, role: str, item: config.Value) -> config.Block:
        number = str(config.as_block(item).get("number"))
        repo = config.as_block(item).get("repo")
        if isinstance(repo, str):
            return {"item": number, "repo": repo, "title": f"Planted item {number}",
                    "role": INITIAL, "labels": [], "closed": False, "reached": False}
        for one, held, labels, closed in self.items:
            if one == number:
                carried: list[config.Value] = list(labels)
                return {"item": one, "title": f"Planted item {one}", "role": held,
                        "labels": carried, "closed": closed, "reached": held == TERMINAL}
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
            lists: bool = True, configuration: config.Config = planted,
            fake: Optional[_Fake] = None, own_repo: Optional[str] = None) -> Reading:
        return decide(configuration, fake or _Fake(items, cut, lists), "1", value, None,
                      blockers, claimed, own_repo)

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
        ("a free item with the same number held in another repository",
         run([], fake=_Fake([marked], elsewhere=[("1", "o/b")]), own_repo="o/a")),
        ("an item the listing of the value handed over does not hold",
         run([], fake=_Fake([marked], hidden=["1"]))),
        ("an item answer carrying no label list", run([], fake=_Fake([marked], bare=True))),
    ):
        check(label + ", said as unread", reading["exit"] == UNREAD
              and not any(one["yields"] for one in reading["labels"]), json.dumps(reading))

    print("\nTakeable applies the list's own predicates, and no others:")
    blocked_two = run([marked, ("2", "review", [], False)],
                      blockers=lambda one: ((["9"], None) if one == "2" else ([], None)),
                      configuration=_Planted([one for one in readiness
                                              if one.get("check") == config.MARK_CHECK]))
    check("a list carrying neither `state_is` nor `no_open_blockers` counts a blocked item in "
          "any open status as takeable, as its own gate would admit it",
          blocked_two["exit"] == HOLDS and blocked_two["labels"][0]["takeable"] == ["2"],
          json.dumps(blocked_two))

    print("\nPlanted violations, each of which must be caught:")

    two_marked = [marked, ("7", INITIAL, [mark], False)]
    global _stopping_labels
    honest = _stopping_labels

    def only_marks(readiness: Sequence[config.Block]) -> set[str]:
        return {str(one.get("label")) for one in readiness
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
          json.dumps(planted_reading) + json.dumps(held_reading))
    never = run([marked], configuration=_Planted(
        [dict(one, yields=config.YIELDS_NEVER) if one.get("label") == mark else one
         for one in readiness]))
    check("a label stating `never` is read by nothing here", never["labels"] == []
          and never["exit"] == YIELDS, json.dumps(never))
    unmarked = decide(planted, _Fake([("1", INITIAL, [], False)]), "1", "0.2", None,
                      none_block, free)
    check("an item carrying no yielding label reads nothing", unmarked["labels"] == [],
          json.dumps(unmarked))

    try:
        refused = main(["read", "--root", "."])
    except SystemExit as stopped:
        refused = stopped.code if isinstance(stopped.code, int) else UNREAD
    check("a command line missing `--item` exits as refused, never as unread", refused == REFUSED,
          str(refused))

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
    code_root: Optional[str] = None
    item: str = ""
    grouping_value: Optional[str] = None
    grouping: Optional[str] = None


class _Parser(argparse.ArgumentParser):
    """A parser whose refusal exits 1, the refused exit, and never 2, which means unread here."""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        print(f"refused: {message}", file=sys.stderr)
        sys.exit(REFUSED)


def main(argv: list[str]) -> int:
    parser = _Parser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    reading = sub.add_parser("read", help="whether each yielding label the item carries holds")
    reading.add_argument("--root", required=True, help="the skills root")
    reading.add_argument("--code-root", default=None,
                         help="the repository the item belongs to, whose refs are the claims")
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
    code_root = args.code_root or args.root
    try:
        configuration = config.load(args.root)
        import _git_refs as git_refs  # noqa: PLC0415 -- the one reading of a remote's repository
        import load  # noqa: PLC0415 -- the brief's own blocker reading
        import _ports as port  # noqa: PLC0415 -- the tracker, asked only here

        tracker = port.load(args.root)
    except (config.ConfigError, OSError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return REFUSED

    own_repo = git_refs.host_slug(git_refs.remote_url(code_root, "origin") or "") or None

    bar = load.blocker_bar(configuration.get("readiness"))

    def blockers(other: str) -> tuple[list[str], Optional[str]]:
        return load.blockers_of(tracker, other, own_repo, bar)

    got = decide(configuration, tracker, args.item, args.grouping_value, args.grouping,
                 blockers, _claims(code_root), own_repo)
    print(json.dumps(got, indent=2, ensure_ascii=False))
    return got["exit"]


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
