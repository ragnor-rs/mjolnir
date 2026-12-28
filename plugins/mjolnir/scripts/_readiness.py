from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Mapping, Optional, Protocol, Sequence, TypedDict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import claim as carrier  # noqa: E402
import config  # noqa: E402
from _values import Block, Value, as_block, as_blocks, as_list, as_text, as_value  # noqa: E402

# What a position is read against where the remote names itself nothing else.
REMOTE = "origin"


class Answer(Protocol):
    """What the tracker port hands back for one operation."""

    @property
    def performed(self) -> bool: ...

    @property
    def detail(self) -> str: ...

    @property
    def result(self) -> object: ...


class Asks(Protocol):
    """What the opening asks of the tracker port."""

    def implements(self, operation: str, /) -> bool: ...

    def invoke(self, operation: str, *args: object, **kwargs: object) -> Answer: ...

    def current_in(self, grouping: str | None = None) -> Answer: ...

    def open_in(self, grouping: str | None = None) -> Answer: ...

    def items_in(self, grouping: str | None = None, *args: object,
                 **kwargs: object) -> Answer: ...

    def standing(self, role: str, item: Value) -> Block: ...

    def roles_before(self, role: str, item: object = None, /) -> list[str]: ...

    def differs_by_type(self) -> bool: ...

    def deploy_moves(self, role: str, item: object, /) -> str | None: ...

    def class_writer(
        self, role: str, item: object = None, paths: Sequence[str] | None = None, /,
    ) -> tuple[str | None, str | None, bool]: ...


class Change(TypedDict):
    """One open change on the host, by the branch it was opened from."""

    number: Value
    state: str
    url: Optional[str]


class Flight(TypedDict):
    """One item in flight: what it is, where its work is, and who holds it."""

    item: Optional[str]
    title: Optional[str]
    title_unread: Optional[str]
    branch: str
    change: Optional[Change]
    change_unread: bool
    working_copy: Optional[str]
    mine: bool
    landed: bool
    holder: str
    said: str
    unestablished: list[str]


class Stood(TypedDict):
    """One item of an iteration: where it stands, and what a start of it would stop on."""

    item: str
    title: Optional[str]
    status: Optional[str]
    role: Optional[str]
    started: bool
    stopped_by: list[str]
    blocked_by: list[str]
    blockers_read: bool
    owes: list[str]
    finishing: list[str]
    writer_unread: Optional[str]


class _Within(TypedDict, total=False):
    within: str
    outside: str


class Offered(_Within):
    """The item the ordering offers next, which a start would take."""

    item: Optional[str]
    title: Optional[str]
    title_unread: Optional[str]
    passed_over: list[str]
    unchecked: Optional[str]
    cut: bool
    unread: Optional[str]
    # The yielding labels the offered item carries, where nothing else was free (§ 5).
    yielded: list[str]


class Current(TypedDict):
    state: str
    value: Optional[str]
    names: dict[str, str]
    open: list[str]
    missing: list[str]
    why: str


ORDER_READ, ORDER_MISSING, ORDER_UNREAD = "read", "missing", "unread"
NO_ORDER, NO_ORDERING = "no_order", "no_ordering"


class Rooted(Protocol):
    """One code root of a project, as the opening reads it."""

    @property
    def code_root(self) -> str: ...


class Project(Protocol):
    """What the opening asks of a configuration."""

    @property
    def skills_root(self) -> str: ...

    @property
    def groupings(self) -> Mapping[str, Block]: ...

    @property
    def views(self) -> Mapping[str, Rooted]: ...

    def get(self, path: str, /) -> Value: ...

    def route_for(self, values: list[str]) -> Block: ...


Titles = Callable[[str], "tuple[Optional[str], Optional[str]]"]
Orderer = Callable[[str], "tuple[Optional[list[str]], str]"]

# What a start of one item would stop on: (why the project's own checks hold it,
# in the opening's words, the open items it waits on, why that went unread).
Gate = Callable[[str], "tuple[list[str], list[str], Optional[str]]"]

# The status role a closed item stands in (§ 4.2).
TERMINAL = "terminal"

# The readiness check that holds an item back by a label it carries (§ 5), which
# is how a project says an item is not a session's to start: reserved for a
# person, waiting on an answer, planned for later.
LABEL_CHECK = "label_absent"

# The readiness check that says which statuses a start accepts (§ 5), and the
# role it accepts where a project lists none.
STATE_CHECK = "state_is"
INITIAL = "initial"
CANDIDATES_READ = 12


def named_item(item: str) -> str:
    """An item's identifier as a person writes it: a bare number takes the host's `#`."""
    return f"#{item}" if item.isdigit() else item


def titles_from(tracker: Asks | None, skills_root: str | Path) -> Titles:
    """An item's title as the tracker holds it, or why it went unread."""

    def titled(item: str) -> tuple[Optional[str], Optional[str]]:
        if tracker is None:
            return None, "the tracker could not be reached"
        if not tracker.implements("read_item"):
            return None, "this tracker cannot be asked for an item"
        try:
            named = carrier.tracker_identifier(item, skills_root=skills_root)
            answered = tracker.invoke("read_item", named)
        except (carrier.ClaimError, config.ConfigError) as error:
            return None, str(error)
        if not answered.performed:
            return None, answered.detail
        held = as_block(as_value(answered.result))
        for key in ("title", "summary", "name"):
            text = as_text(held.get(key)) or as_text(as_block(held.get("fields")).get(key))
            if text.strip():
                return text.strip(), None
        return None, "the tracker's answer carries no title"

    return titled


def label_checks(readiness: Value) -> list[tuple[str, str]]:
    """(label, the project's own stop) for each check of § 5's list that holds an item by a label.

    ⛔ **Read off the project's list and never stated here**: which label means
    *a person writes this one* is the project's, and so are the words for it.
    """
    found: list[tuple[str, str]] = []
    for entry in as_blocks(readiness):
        label = as_text(entry.get("label")).strip()
        if entry.get("check") == LABEL_CHECK and label:
            found.append((label, as_text(entry.get("stop")).strip()))
    return found


def yielding_labels(readiness: Value) -> list[str]:
    """The labels of § 5's list stated to yield once their grouping is exhausted."""
    return [as_text(entry.get("label")).strip() for entry in as_blocks(readiness)
            if entry.get("check") == LABEL_CHECK and as_text(entry.get("label")).strip()
            and entry.get(config.YIELDS_KEY) == config.YIELDS_EXHAUSTED]


def startable_roles(readiness: Value) -> tuple[str, ...]:
    """The status roles a start accepts: § 5's `state_is` roles, or the first one where none is listed."""
    found: list[str] = []
    for entry in as_blocks(readiness):
        if entry.get("check") == STATE_CHECK:
            found.extend(str(role) for role in as_list(entry.get("roles")) if role)
    return tuple(found) or (INITIAL,)


def blocker_bar(readiness: Value) -> str:
    """The status role a blocker clears at: § 5's `no_open_blockers` `clears_at`, else terminal.

    ⛔ **One bar for every reader** -- the start gate, the progress listing, the
    plan's candidates and the yields reading each take it from here, so a listing
    and a start never disagree about the same item. The configuration reader
    refuses two entries stating different bars and a role no status list maps.
    """
    for entry in as_blocks(readiness):
        if (entry.get("check") == config.BLOCKERS_CHECK
                and as_text(entry.get(config.CLEARS_AT_KEY))):
            return as_text(entry.get(config.CLEARS_AT_KEY))
    return TERMINAL


def _forms(item: str) -> set[str]:
    """An identifier in each form a claim and a tracker may carry it in: the key, and its number."""
    keyed = carrier.KEYED_ITEM.match(item.lstrip("#"))
    return {item.lstrip("#"), str(keyed.group(1))} if keyed else {item.lstrip("#")}


def _held_for(stopped_by: Sequence[str], started: bool, status: Optional[str]) -> list[str]:
    """Why a start would stop on an item, in the opening's words; empty where nothing holds it."""
    reasons = [f"held back by `{label}`" for label in stopped_by]
    if started:
        reasons.append(f"already in `{status}`" if status else "already started")
    return reasons


def blockers_of(
    tracker: Asks, item: str, repo: str | None = None, clears_at: str = TERMINAL,
) -> tuple[list[str], Optional[str]]:
    """(the open items `item` waits on, why they went unread).

    ⛔ **Asked of the port's own `read_blockers`**, which is what § 5's blocker
    check reads, and never read off an item's body. ⛔ **A blocker is cleared
    only by having reached the project's bar**: `clears_at`, the role § 5's
    `no_open_blockers` states (`blocker_bar`), terminal where it states none --
    a status at or past that role's, or closed with its work done. One closed
    without its work -- not planned, a duplicate -- still blocks at any bar,
    since what the dependent waits on was never produced; and one whose
    standing could not be placed is counted as open, an unplaced blocker read
    as landed being an item offered that a start would refuse. A blocker held
    in another repository than `repo` is named with its repository.
    """
    if not tracker.implements("read_blockers"):
        return [], "this tracker cannot be asked what blocks an item"
    try:
        answered = tracker.invoke("read_blockers", item)
    except (carrier.ClaimError, config.ConfigError) as error:
        return [], str(error)
    if not answered.performed:
        return [], answered.detail
    waiting: list[str] = []
    for one in as_blocks(as_block(as_value(answered.result)).get("blockers")):
        try:
            stood = tracker.standing(clears_at, one)
        except config.ConfigError as error:
            return [], str(error)
        if not stood.get("dropped") and (stood.get("reached") or stood.get("closed")):
            continue
        named = str(stood.get("item"))
        abroad = as_text(stood.get("repo"))
        if abroad and repo and abroad.casefold() != repo.casefold():
            named = f"{abroad}#{named}"
        waiting.append(named)
    return waiting, None


def ordering(resolved: config.Config) -> tuple[list[str] | None, str]:
    """The § 12 ordering, as its command printed it, or `None` with why it could not be read."""
    if resolved.get("ordering.carrier") != "command":
        return None, ("the project keeps no ordering (`ordering.carrier: none`), so no item is "
                      "offered by position: a run over a grouping takes items in the ordering's "
                      "order and has none to read (§ 12)")
    command = config.as_text(resolved.get("ordering.command"))
    try:
        done = subprocess.run(command, shell=True, cwd=os.path.abspath(resolved.skills_root),
                              capture_output=True, text=True, timeout=300, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        return None, f"the ordering command could not be run ({type(error).__name__}) (§ 12)"
    if done.returncode != 0:
        return None, (f"the ordering command failed with {done.returncode}: "
                      f"{done.stderr.strip()[-300:]} (§ 12)")
    return [line.strip() for line in done.stdout.splitlines() if line.strip()], "read"


def read_ordering(root: str) -> tuple[Optional[list[str]], str]:
    """The ordering the configuration at `root` states, through its one runner (§ 12)."""
    try:
        resolved = config.load(root)
    except (config.ConfigError, OSError, ValueError) as error:
        return None, f"the configuration could not be read ({type(error).__name__}: {error})"
    return ordering(resolved)


def key_line(text: str, path: str) -> Optional[int]:
    wanted = path.split(".")
    matched: list[int] = []
    inside: list[Optional[int]] = [0]
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip(" ")
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(stripped)
        while matched and indent <= matched[-1]:
            matched.pop()
            inside.pop()
        if inside[-1] is None:
            inside[-1] = indent
        found = re.match(r"[\"']?([\w-]+)[\"']?\s*:", stripped)
        name = str(found.group(1)) if found is not None else ""
        if indent != inside[-1] or name != wanted[len(matched)]:
            continue
        if len(matched) + 1 == len(wanted):
            return number
        matched.append(indent)
        inside.append(None)
    return None


def _repair_at(configuration: Project, key: str) -> str:
    path = os.path.join(str(configuration.skills_root), ".claude", "mjolnir.yaml")
    line: Optional[int] = None
    try:
        line = key_line(Path(path).read_text(encoding="utf-8"), key)
    except (OSError, UnicodeDecodeError):
        line = None
    return f"`{key}` in `{path}`" + (f", line {line}" if line else "")


def current_value(configuration: Project, tracker: Asks | None) -> Current:
    got: Current = {"state": ORDER_UNREAD, "value": None, "names": {}, "open": [],
                    "missing": [], "why": ""}
    record = {key: configuration.get(f"ordering.record.{key}")
              for key in ("carrier", "grouping", "order", "sequence")}
    order = record["order"]
    if record["carrier"] != "grouping" or order not in ("tracker", "stated"):
        return {**got, "state": NO_ORDER, "why": "the project states no order between milestones"}
    if tracker is None:
        return {**got, "why": "the tracker could not be reached"}
    grouping = as_text(record["grouping"]) or None
    sequence = [str(one).strip() for one in as_list(record["sequence"])]
    kept = ""
    held: Block = {}
    try:
        answered = tracker.open_in(grouping)
        if not answered.performed:
            kept = answered.detail
        held = as_block(as_value(answered.result))
        failed: object = getattr(answered, "failed", False)
        if failed is True:
            return {**got, "why": f"which milestones are open could not be read: {answered.detail}"}
    except config.ConfigError as error:
        kept = str(error)
    if held.get("at_limit"):
        kept = "the tracker cut its listing of open milestones"
    if kept:
        if order != "stated":
            return {**got, "why": f"which milestones are open could not be read: {kept}"}
        return _by_sequence(got, tracker, grouping, sequence)
    placed, loose = as_blocks(held.get("open")), as_blocks(held.get("unplaced"))

    def names(one: Block) -> set[str]:
        return {str(one.get("value")).casefold(), as_text(one.get("name")).casefold()}

    def shown(one: Block) -> str:
        return as_text(one.get("name")) or str(one.get("value"))

    everything = [*placed, *loose]
    if not loose:
        ranked, missing = placed, []
    elif order == "tracker":
        ranked, missing = placed, loose
    else:
        ranked = [one for value in sequence for one in everything if value.casefold() in names(one)]
        missing = [one for one in everything if not any(
            value.casefold() in names(one) for value in sequence)]
    got["open"] = [str(one.get("value")) for one in ranked]
    got["names"] = {str(one.get("value")): shown(one) for one in ranked}
    if missing:
        said = ", ".join(shown(one) for one in missing)
        got["missing"] = [shown(one) for one in missing]
        repair = (f"Add it to {_repair_at(configuration, 'ordering.record.sequence')}, in the "
                  "place it has" if order == "stated" else
                  "Give it a due date on the tracker, whose order is the one read by "
                  f"{_repair_at(configuration, 'ordering.record.order')}")
        return {**got, "state": ORDER_MISSING,
                "why": f"milestone {said} is open and the order does not place it. {repair}"}
    return {**got, "state": ORDER_READ, "value": got["open"][0] if got["open"] else None,
            "why": "read"}


def _by_sequence(got: Current, tracker: Asks, grouping: Optional[str],
                 sequence: Sequence[str]) -> Current:
    left: list[str] = []
    for value in sequence:
        try:
            answered = tracker.items_in(grouping, value)
            if not answered.performed:
                return {**got, "why": f"the issues of {value} could not be read: {answered.detail}"}
            held = as_block(as_value(answered.result))
            if held.get("state") == "closed":
                continue
            standing = [tracker.standing(TERMINAL, one) for one in as_blocks(held.get("items"))]
        except config.ConfigError as error:
            return {**got, "why": f"the issues of {value} could not be read: {error}"}
        if held.get("state") == "open" or any(not one.get("reached") and not one.get("closed") for one in standing):
            left.append(value)
    return {**got, "state": ORDER_READ, "open": left, "value": left[0] if left else None,
            "names": {one: one for one in left}, "why": "read"}


def next_offered(
    skills_root: str | Path, flights: list[Flight], *, titles: Titles | None = None,
    orderer: Orderer | None = None, gate: Gate | None = None,
    read: int = CANDIDATES_READ, namer: Callable[[str], str] | None = None,
    yielding: Sequence[str] = (),
) -> Offered:
    """The item the ordering offers next that can actually be taken.

    ⛔ **Reported and never taken** (§ 24): naming it is a report, and claiming it
    is the starting role's act. ⛔ **Read and never re-derived** (§ 12): the
    first candidate the ordering printed that nothing in flight names, the
    claims being the ones `in_flight` already read. A candidate somebody holds
    is passed over, and so is one whose work has already merged: it is not open
    work, whatever the ordering still lists.

    ⛔ **A candidate a start would stop on is passed over too** (#634): one
    carrying a label the project's own checks hold an item back by, one already
    past the statuses a start accepts, and one waiting on an open item. An ordering offers and does not gate, so its first
    line is routinely an item nobody can start. Where what holds a candidate
    could not be read it is offered with `unchecked` saying so, never as free;
    and past `read` candidates the answer is `cut`, never a longer wait.
    `namer` names each item passed over, where a reader shows them with titles.

    ⛔ **A candidate held only by labels that yield** (§ 5, `yielding`) is passed
    over while anything later is free, and offered once nothing is, with
    `yielded` naming them: the start's own reading of its grouping decides.
    """
    naming = namer or named_item
    offered: Offered = {
        "item": None, "title": None, "title_unread": None, "passed_over": [],
        "unchecked": None, "cut": False, "unread": None, "yielded": [],
    }
    fallback: Optional[tuple[str, list[str], Optional[str]]] = None
    candidates, why = (orderer or read_ordering)(str(skills_root))
    if candidates is None:
        offered["unread"] = why
        return offered
    held: dict[str, Flight] = {}
    for flight in flights:
        named = flight["item"]
        if named is None:
            continue
        held.setdefault(named, flight)
        keyed = carrier.KEYED_ITEM.match(named)
        if keyed:
            held.setdefault(str(keyed.group(1)), flight)
    asked = 0
    for candidate in candidates:
        bare = candidate.lstrip("#")
        match = carrier.KEYED_ITEM.match(bare)
        holder = held.get(bare) or (held.get(str(match.group(1))) if match else None)
        if holder is not None:
            offered["passed_over"].append(f"{naming(bare)} ({holder['said']})")
            continue
        if gate is not None:
            if asked >= read:
                offered["cut"] = True
                return offered
            asked += 1
            stopped, waiting, unread = gate(bare)
            only = [label for label in yielding if f"held back by `{label}`" in stopped]
            if stopped and not waiting and len(only) == len(stopped) and fallback is None:
                # ⚠️ A label that held it stopped the reading before its blockers were asked.
                fallback = (bare, only,
                            unread or "what blocks it was not read while a label held it")
            if stopped:
                offered["passed_over"].append(f"{naming(bare)} ({'; '.join(stopped)})")
                continue
            if waiting:
                offered["passed_over"].append(
                    f"{naming(bare)} (blocked by "
                    f"{', '.join(naming(one) for one in waiting)})"
                )
                continue
            offered["unchecked"] = unread
        return _offer(offered, bare, titles)
    if fallback is not None:
        bare, offered["yielded"], offered["unchecked"] = fallback
        offered["passed_over"] = [one for one in offered["passed_over"]
                                  if not one.startswith(f"{naming(bare)} (")]
        return _offer(offered, bare, titles)
    return offered


def _offer(offered: Offered, bare: str, titles: Titles | None) -> Offered:
    """`offered` naming `bare` as the item, with its title read where a reader is handed."""
    offered["item"] = bare
    if titles:
        offered["title"], offered["title_unread"] = titles(bare)
    else:
        offered["title_unread"] = "the tracker was not asked"
    return offered


def gate_from(
    tracker: Asks | None, skills_root: str | Path, checks: Sequence[tuple[str, str]],
    known: Mapping[str, Stood], *, startable: Sequence[str] = (INITIAL,),
    repo: str | None = None, clears_at: str = TERMINAL,
) -> Gate:
    """What a start of one item would stop on, from what the iteration already read or the tracker."""
    by_form: dict[str, Stood] = {}
    for stood in known.values():
        for form in _forms(stood["item"]):
            by_form.setdefault(form, stood)

    def gate(item: str) -> tuple[list[str], list[str], Optional[str]]:
        seen = next((by_form[form] for form in _forms(item) if form in by_form), None)
        if seen is not None:
            held = _held_for(seen["stopped_by"], seen["started"], seen["status"])
            if held or seen["blockers_read"]:
                return held, seen["blocked_by"], None
        if tracker is None:
            return [], [], "the tracker could not be reached"
        try:
            named = carrier.tracker_identifier(item, skills_root=skills_root)
            if seen is None:
                if not tracker.implements("read_item"):
                    return [], [], "this tracker cannot be asked for an item"
                answered = tracker.invoke("read_item", named)
                if not answered.performed:
                    return [], [], answered.detail
                read = tracker.standing(TERMINAL, as_value(answered.result))
                carried = [str(one) for one in as_list(read.get("labels"))]
                role = as_text(read.get("role")) or None
                held = _held_for(
                    [label for label, _stop in checks if label in carried],
                    role is not None and role not in startable,
                    as_text(read.get("status")) or None,
                )
                if held:
                    return held, [], None
        except (carrier.ClaimError, config.ConfigError) as error:
            return [], [], str(error)
        waiting, unread = blockers_of(tracker, named, repo, clears_at)
        return [], waiting, unread

    return gate


ROUTE_UNREAD = "a carrier, or not: its route could not be read"


def router(configuration: Project, tracker: Asks,
           ) -> Callable[[Mapping[str, Value], Optional[str]], Optional[str]]:
    # ⚠️ A listing need not carry an item's type -- GitHub's milestone listing does not -- so
    # where a route reads a type that is not a label, the type is read off the item itself.
    by_type = configuration.get("work_item.type.carrier") != "label" and any(
        entry.get("type") is not None
        for entry in as_blocks(configuration.get("carrier_routes")))

    def route_of(one: Mapping[str, Value], type_from: Optional[str]) -> Optional[str]:
        labels = [as_text(as_block(label).get("name")) or str(label)
                  for label in as_list(one.get("labels"))]
        kind = as_text(one.get("type"))
        if by_type and not kind and type_from is not None:
            read = tracker.invoke("read_item", type_from)
            if not read.performed:
                return "a type route, and the item's type could not be read"
            kind = as_text(as_block(as_value(read.result)).get("type"))
        try:
            route = configuration.route_for([*labels, kind])
        except config.ConfigError:
            # ⛔ A route the reader refuses is still a route: the item is not the loop's.
            return "a route the reader refused"
        if not route.get("routed"):
            return None
        return as_text(route.get("carrier")) or (
            "the person" if route.get("kind") == "person" else "a carrier")

    return route_of


def route_reader(configuration: Project,
                 tracker: Asks | None) -> Optional[Callable[[str], Optional[str]]]:
    if not as_blocks(configuration.get("carrier_routes")):
        return None
    if tracker is None:
        return lambda _item: ROUTE_UNREAD
    asked = tracker
    route_of = router(configuration, asked)

    def one_route(item: str) -> Optional[str]:
        try:
            read = asked.invoke("read_item", carrier.tracker_identifier(
                item.lstrip("#"), skills_root=configuration.skills_root))
            if not read.performed:
                return ROUTE_UNREAD
            return route_of(as_block(as_value(read.result)), None)
        except Exception:  # noqa: BLE001
            return ROUTE_UNREAD

    return one_route


def past_routes(gate: Gate, route_of: Optional[Callable[[str], Optional[str]]]) -> Gate:
    if route_of is None:
        return gate
    routes = route_of

    def routed(item: str) -> tuple[list[str], list[str], Optional[str]]:
        route = routes(item)
        if route:
            return [f"routed to `{route}` by the project"], [], None
        return gate(item)

    return routed


def own_repo(configuration: Project) -> str | None:
    """Which repository this is, for a blocker held in another.

    ⚠️ One root's own remote, and none where the project carries several.
    """
    views = configuration.views
    if len(views) != 1:
        return None
    return carrier.host_slug(
        carrier.remote_url(next(iter(views.values())).code_root, REMOTE) or "") or None
