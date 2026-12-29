#!/usr/bin/env python3
"""What the closing-out role decides, held beside it.

⛔ **Every reading is driven through the port and over a real example**, not over a configuration
written here: a hand-built fixture is a second configuration, free to disagree with every one this
toolkit ships -- which is the contract suite's own rule, taken for the same reason.

⛔ **The tracker is a fake and not a mock.** It answers by *what was asked for* and records every
call, so the two properties that matter can be asserted as facts about the calls rather than as
expectations: that a pass finding nothing to change **writes nothing**, and that the role **never
writes a tier**.

⚠️ **The failure directions here are the quiet ones.** A dependency nothing could be asked about
reads exactly like no dependency; a landed item whose closing change went unread reads exactly like
one nothing closed; a grouping with no order between its places reads exactly like an ordering with
no violations. Each of those has a case of its own below, and each asserts the *reported* reading
rather than the absence of a crash.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from typing import Iterable, Optional, Protocol, TypedDict

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import close_out  # noqa: E402
import config  # noqa: E402
import configure  # noqa: E402
import _ports as port  # noqa: E402

# The example every fixture starts from: the one that states § 40's `document` carrier, since that
# is the carrier whose grammar there is anything to parse. ⛔ Resolved by the carrier it states
# rather than by filename, so renaming an example does not silently take this suite off it.
A_PLACE, ANOTHER_PLACE = 1, 2

# The items the fixtures are written over. ⛔ Distinct integers throughout, and a blocker numbered
# above its dependent in one pair: a fixture whose numbers rose with its places would pass an
# implementation that compared numbers instead of places.
FIRST, SECOND, THIRD, LANDED = 11, 12, 13, 9

A_CHANGE, A_COMMIT = 40, "abcdef1234"

# The project prefix a keyed tracker's fixtures are written under. ⛔ Keys are composed from it and
# never written whole, which is the Jira suite's own rule: a key written as a value reads as one that
# resolves on somebody's tracker.
A_PROJECT, ANOTHER_PROJECT = "ABC", "ABD"


def _key(number: int, project: str = A_PROJECT) -> str:
    """One item's key on a keyed tracker, composed."""
    return f"{project}-{number}"


def _an_example_stating(carrier: str) -> str:
    for name in sorted(os.listdir(config.EXAMPLES)):
        if not name.endswith((".yaml", ".yml")):
            continue
        with open(os.path.join(config.EXAMPLES, name), encoding="utf-8") as handle:
            text = handle.read()
        loaded = config.load_text(text, config.EXAMPLES)
        if loaded.get(close_out.CARRIER) == carrier:
            return name
    raise AssertionError(f"no shipped example states `{close_out.CARRIER}: {carrier}`")


def _descend(node: config.Block, part: str) -> config.Block:
    """The block under `part`, created where absent, as `setdefault` gives it."""
    child = node.setdefault(part, {})
    if not isinstance(child, dict):
        raise TypeError(f"{part!r} holds {type(child).__name__}, not a block")
    return child


def _configuration(carrier: str, directory: str, **more: config.Value) -> config.Config:
    name = _an_example_stating(carrier)
    with open(os.path.join(config.EXAMPLES, name), encoding="utf-8") as handle:
        loaded = config.load_text(handle.read(), config.EXAMPLES)
    record = _descend(_descend(loaded.data, "ordering"), "record")
    record["dir"] = directory
    for key, value in more.items():
        record[key] = value
    return loaded


class _Checks(Protocol):
    def __call__(self, label: str, condition: bool, detail: str = "") -> None: ...


class _Label(TypedDict):
    name: str


class _Item(TypedDict):
    """One backlog item as the fake's reads hand it back."""

    number: int
    title: str
    state: config.Value
    labels: list[_Label]
    url: str


class _ItemFactory(Protocol):
    def __call__(self, number: int, *, landed: bool = False, tier: str | None = None) -> _Item: ...


class _Tracker:
    """A tracker that answers as the port's operations do, and records what was asked.

    `absent` names the operations whose capability this one does not have, which is how the stated
    fallback is reached without building a second adapter.
    """

    def __init__(
        self,
        items: Iterable[_Item],
        blockers: Optional[dict[int, list[int]]] = None,
        closing: Optional[dict[int, dict[str, object]]] = None,
        held: Optional[list[int]] = None,
        absent: Iterable[str] = (),
    ) -> None:
        self.items = list(items)
        self.blockers = dict(blockers or {})
        self.closing = dict(closing or {})
        self.held = list(held or [])
        self.absent = set(absent)
        self.asked: list[tuple[object, ...]] = []
        self.wrote: list[tuple[object, ...]] = []

    def _operations(self) -> dict[str, object]:
        every = {
            "search_items": self._search,
            "read_blockers": self._read_blockers,
            "read_closing_change": self._closing,
            "grouping_items": self._grouping_items,
            "create_grouping": self._create_grouping,
            "set_labels": self._set_labels,
            "set_field": self._set_field,
        }
        return {name: call for name, call in every.items() if name not in self.absent}

    def port(self, configuration: config.Config) -> port.Port:
        return port.Port(configuration, port.port_spec(), adapter=port.Adapter(self._operations()))

    # -- the reads

    def _search(
        self, terms: object = None, *, labels: Optional[list[str]] = None, limit: int = 100
    ) -> dict[str, object]:
        self.asked.append(("search_items", limit))
        return {"terms": terms, "labels": labels or [], "limit": limit,
                "at_limit": len(self.items) >= limit, "items": self.items}

    def _read_blockers(self, number: int | str) -> dict[str, object]:
        self.asked.append(("read_blockers", int(number)))
        return {"number": int(number),
                "blockers": [{"number": one, "state": "open"}
                             for one in self.blockers.get(int(number), [])]}

    def _closing(self, number: int | str) -> dict[str, object]:
        self.asked.append(("read_closing_change", int(number)))
        answer = self.closing.get(int(number)) or {}
        return {"number": int(number), "state": "closed",
                "change": answer.get("change"), "commit": answer.get("commit"),
                "merged": answer.get("change") is not None, "references": []}

    def _grouping_items(
        self, value: str, *, grouping: Optional[dict[str, object]]
    ) -> dict[str, object]:
        self.asked.append(("grouping_items", value))
        return {"grouping": (grouping or {}).get("name"), "value": value,
                "items": [one for one in self.items if one["number"] in self.held]}

    # -- the writes, recorded so a pass that makes one can be caught

    def _create_grouping(self, value: str, *, grouping: object) -> dict[str, object]:
        self.wrote.append(("create_grouping", value))
        return {"value": value, "created": True, "already": False}

    def _set_labels(self, number: int | str, labels: Iterable[str]) -> dict[str, object]:
        self.wrote.append(("set_labels", int(number), list(labels)))
        return {"number": int(number)}

    def _set_field(self, number: int | str, **kwargs: object) -> dict[str, object]:
        self.wrote.append(("set_field", int(number), kwargs))
        return {"number": int(number)}


class _Planned(_Tracker):
    """A tracker holding several groupings, each by its own value, and an open listing.

    `groupings` maps a value to the items it holds; a value outside it is one the tracker does not
    hold, refused as an implementation refuses it. `dated` is the open values the tracker places
    in its own order and `undated` the open ones it places nowhere -- which is how the two
    readings of § 40's tracker order are reached.
    """

    def __init__(
        self,
        items: Iterable[_Item],
        groupings: dict[str, list[int]],
        *,
        dated: Iterable[str] = (),
        undated: Iterable[str] = (),
        blockers: Optional[dict[int, list[int]]] = None,
        closing: Optional[dict[int, dict[str, object]]] = None,
        fold_case: bool = False,
        open_refused: bool = False,
        unknown_empty: bool = False,
        closed: Iterable[str] = (),
    ) -> None:
        super().__init__(items, blockers=blockers, closing=closing)
        self.groupings = dict(groupings)
        self.dated = list(dated)
        self.undated = list(undated)
        # How an implementation may differ: matching a title regardless of case and answering
        # with its own spelling, refusing the open listing for the grouping's shape, answering an
        # unknown value with an empty set, and stating a grouping's own state word.
        self.fold_case = fold_case
        self.open_refused = open_refused
        self.unknown_empty = unknown_empty
        self.closed = set(closed)

    def _operations(self) -> dict[str, object]:
        every = super()._operations()
        every["open_groupings"] = self._open_groupings
        return every

    def _grouping_items(
        self, value: str, *, grouping: Optional[dict[str, object]]
    ) -> dict[str, object]:
        self.asked.append(("grouping_items", value))
        found = value if value in self.groupings else next(
            (one for one in self.groupings
             if self.fold_case and one.casefold() == value.casefold()), None)
        if found is None:
            if self.unknown_empty:
                return {"grouping": (grouping or {}).get("name"), "value": value, "items": []}
            raise config.ConfigError(
                "work_item.grouping", f"names the grouping {value!r}, which is not held here")
        return {"grouping": (grouping or {}).get("name"), "value": found,
                "state": "closed" if found in self.closed else "open",
                "items": [one for one in self.items if one["number"] in self.groupings[found]]}

    def _open_groupings(self, *, grouping: Optional[dict[str, object]]) -> dict[str, object]:
        self.asked.append(("open_groupings",))
        if self.open_refused:
            raise config.ConfigError(
                "work_item.grouping.carrier", "holds no order this tracker keeps")
        return {"grouping": (grouping or {}).get("name"), "order": "the milestone's due date",
                "at_limit": False,
                "open": [{"value": one, "name": one} for one in self.dated],
                "unplaced": [{"value": one, "name": one} for one in self.undated]}


class _Keyed(_Tracker):
    """A tracker that names its items by key, as a keyed tracker's implementation answers (#639).

    ⛔ **No `number` anywhere in its answers**: an item and a blocker each carry `key`, which is the
    shape the Jira implementation answers with. A pass that read `number` alone, or put an
    identifier through `int()`, fails here -- by dying on the first item, or by reading every
    blocker as absent and every item as startable.
    """

    def __init__(self, items: Iterable[dict[str, object]],
                 blockers: Optional[dict[str, list[str]]] = None,
                 held: Iterable[str] = ()) -> None:
        super().__init__([])
        self.keyed = list(items)
        # A blocker written as `""` is answered with no identifier at all, which is how a blocker
        # named by nothing readable is reached.
        self.keyed_blockers = dict(blockers or {})
        self.held_keys = list(held)

    def _search(
        self, terms: object = None, *, labels: Optional[list[str]] = None, limit: int = 100
    ) -> dict[str, object]:
        self.asked.append(("search_items", limit))
        return {"terms": terms, "labels": labels or [], "limit": limit,
                "at_limit": len(self.keyed) >= limit, "items": self.keyed}

    def _read_blockers(self, number: int | str) -> dict[str, object]:
        key = str(number)
        self.asked.append(("read_blockers", key))
        return {"key": key,
                "blockers": [{"key": one, "state": "new"} if one else {"state": "new"}
                             for one in self.keyed_blockers.get(key, [])]}

    def _grouping_items(
        self, value: str, *, grouping: Optional[dict[str, object]]
    ) -> dict[str, object]:
        self.asked.append(("grouping_items", value))
        return {"grouping": (grouping or {}).get("name"), "value": value,
                "items": [one for one in self.keyed if one["key"] in self.held_keys]}


def _keyed_item(an_item: _ItemFactory, key: str, *, landed: bool = False,
                tier: str | None = None) -> dict[str, object]:
    """One item as a keyed tracker answers it: this example's status words, and a key."""
    shaped = an_item(0, landed=landed, tier=tier)
    return {"key": key, "id": f"1{len(key)}", "title": f"an item, {key}",
            "state": shaped["state"], "labels": shaped["labels"],
            "url": f"https://e.invalid/browse/{key}"}


def _items_of(configuration: config.Config) -> _ItemFactory:
    """An item factory carrying *this example's* own status words (§ 4.2).

    ⛔ **Derived and never written here**, and that is a measured requirement rather than
    tidiness: the live set is what the port places short of the terminal role, so a fixture
    carrying a word the example does not map produces an empty live set and every reading below it
    then passes over nothing. ⚠️ Measured exactly that way -- the two carriers are shown by two
    examples whose status vocabularies differ, and a literal that fitted one emptied the other.
    """
    statuses = config.as_blocks(configuration.get("statuses"))
    live_word = next(one["name"] for one in statuses if one.get("role") == "initial")
    landed_word = next(one["name"] for one in statuses if one.get("role") == "terminal")

    def item(number: int, *, landed: bool = False, tier: str | None = None) -> _Item:
        return {
            "number": number,
            "title": f"an item, #{number}",
            "state": landed_word if landed else live_word,
            "labels": ([{"name": tier}] if tier else []),
            "url": f"https://e.invalid/an-owner/a-name/issues/{number}",
        }

    return item


def _a_record(path: str, rows: list[tuple[str, str]]) -> None:
    """An ordering document carrying one row table, written as a project writes one."""
    lines = [
        "# The order of work",
        "",
        "| row | issues | why |",
        "|---|---|---|",
    ]
    for label, cell in rows:
        lines.append(f"| {label} | {cell} | because |")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def _ran(configuration: config.Config, tracker: _Tracker, argv: list[str]) -> tuple[int, str]:
    """One run of the role's own entry point, with what it printed.

    ⛔ **The streams that were there are what get put back, never `sys.__stdout__`** -- which is the
    rule `--queue` states about its own capture, held here too: a caller that had already
    redirected these (a harness running the suite in-process) would otherwise have its capture
    replaced by the process's original, and everything after the first case would print where
    nobody is reading.
    """
    held, errors = io.StringIO(), io.StringIO()
    opened = tracker.port(configuration)
    # ⚠️ `close_out.reader` and `close_out.ports` are these very modules, imported under other
    # names, so the seams are set on them here and put back with `setattr` -- a stand-in for a
    # function or a class is not that function or that class.
    real_load, real_port = config.load, port.Port
    standing_out, standing_err = sys.stdout, sys.stderr

    def loads(*_a: object, **_k: object) -> config.Config:
        return configuration

    def opens(*_a: object, **_k: object) -> port.Port:
        return opened

    setattr(config, "load", loads)
    setattr(port, "Port", opens)
    try:
        sys.stdout, sys.stderr = held, errors
        code = close_out.main(argv)
    finally:
        sys.stdout, sys.stderr = standing_out, standing_err
        setattr(config, "load", real_load)
        setattr(port, "Port", real_port)
    return code, held.getvalue() + errors.getvalue()


class _Opening(_Planned):
    def __init__(self, items: Iterable[_Item], groupings: dict[str, list[int]], path: str, *,
                 refuses: bool = False) -> None:
        super().__init__(items, groupings, undated=list(groupings))
        self.path, self.refuses = path, refuses
        self.at_opening: list[str] = []

    def _create_grouping(self, value: str, *, grouping: object) -> dict[str, object]:
        with open(self.path, encoding="utf-8") as handle:
            self.at_opening.append(handle.read())
        if self.refuses:
            raise config.ConfigError("work_item.grouping", "planted: the tracker refused it")
        answer = super()._create_grouping(value, grouping=grouping)
        already = value in self.undated
        if not already:
            self.undated.append(value)
            self.groupings.setdefault(value, [])
        return {**answer, "created": not already, "already": already}


def _project_at(root: str, store: str, sequence: list[str]) -> str:
    with open(os.path.join(config.EXAMPLES, _an_example_stating(close_out.A_GROUPING)),
              encoding="utf-8") as handle:
        text = handle.read()
    text, _changed, unplaced = configure.edited(text, {"ordering": {"record": {
        "dir": store, "order": "stated", "sequence": list(sequence)}}})
    assert not unplaced
    path = os.path.join(root, config.CONFIG_PATH)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    os.makedirs(store, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def _ran_at(root: str, tracker: _Tracker, argv: list[str]) -> tuple[int, str]:
    real_port = port.Port

    def opens(configuration: config.Config, *_a: object, **_k: object) -> port.Port:
        setattr(port, "Port", real_port)
        try:
            return tracker.port(configuration)
        finally:
            setattr(port, "Port", opens)

    held, errors = io.StringIO(), io.StringIO()
    setattr(port, "Port", opens)
    try:
        with contextlib.redirect_stdout(held), contextlib.redirect_stderr(errors):
            code = close_out.main(["--root", root, *argv])
    finally:
        setattr(port, "Port", real_port)
    return code, held.getvalue() + errors.getvalue()


def _places_nothing(root: str, record: close_out.Record, value: str, before: str,
                    after: str) -> int | None:
    return None


def _hold_the_placing(check: _Checks, items: list[_Item]) -> None:
    order = ["0.2.0", "0.3.0"]
    check("a version goes between its neighbours, first or last, its parts compared as numbers",
          [close_out.place_of(one, order) for one in ("0.2.1", "0.1.0", "1.0.0")] == [1, 0, 2]
          and close_out.place_of("0.10.0", ["0.9.0", "1.0.0"]) == 1
          and close_out.place_of("0.2.1", []) == 0)
    check("a name that is no version, an order holding one, one that is not ascending and an "
          "equal version have no place",
          [close_out.place_of(value, held) for value, held in (
              ("spring", order), ("0.2.1", ["0.2.0", "spring"]), ("0.2.1", ["0.3.0", "0.2.0"]),
              ("0.2", order))] == [None] * 4)
    check("a place given wins, by either neighbour",
          close_out.place_of("spring", order, before="0.3.0") == 1
          and close_out.place_of("spring", order, after="0.3.0") == 2)

    with tempfile.TemporaryDirectory() as tmp:
        root, store = os.path.join(tmp, "one"), os.path.join(tmp, "store")
        path = _project_at(root, store, order)

        def text() -> str:
            with open(path, encoding="utf-8") as handle:
                return handle.read()

        def sequence() -> config.Value:
            return config.load(root, check_paths=False).get(close_out.SEQUENCE)

        before = text()
        planned = {"0.2.0": [FIRST], "0.3.0": [THIRD]}

        planted = _Opening(items, dict(planned), path)
        held = close_out._placed
        setattr(close_out, "_placed", _places_nothing)
        try:
            _ran_at(root, planted, ["--create", "--in", "0.2.1"])
        finally:
            setattr(close_out, "_placed", held)
        code, said = _ran_at(root, planted, ["--queue"])
        check("⛔ a creation that opens the milestone and records no place is caught by the queue",
              code == 2 and "does not place" in said and "'0.2.1'" in said, f"{code}: {said}")

        refused = _Opening(items, dict(planned), path, refuses=True)
        code, said = _ran_at(root, refused, ["--create", "--in", "0.2.1"])
        queue = _ran_at(root, refused, ["--queue"])
        check("⛔ the place is in the file before the tracker is asked, and a refused opening leaves "
              "a queue that prints",
              code == 2 and len(refused.at_opening) == 1 and "0.2.1" in refused.at_opening[0]
              and queue[0] == 0, f"{code}: {said} {queue}")

        opening = _Opening(items, dict(planned), path)
        recorded = text()
        code, said = _ran_at(root, opening, ["--create", "--in", "0.2.1"])
        check("the same command run again opens it and writes the place once",
              code == 0 and text() == recorded and "created            : yes" in said
              and sequence() == ["0.2.0", "0.2.1", "0.3.0"], f"{code}: {said}")
        opening.groupings["0.2.1"] = [SECOND]
        code, said = _ran_at(root, opening, ["--queue"])
        check("⛔ the queue then prints with the new milestone in its place",
              code == 0 and said.split() == [str(FIRST), str(SECOND), str(THIRD)],
              f"{code}: {said!r}")
        old, new = before.splitlines(), text().splitlines()
        check("every comment and every other key of the file is as it was",
              [one for one in old if one not in new] == []
              and [one.strip() for one in new if one not in old] == ["- 0.2.1"],
              repr([one for one in new if one not in old]))

        unasked = _Opening(items, dict(planned), path)
        standing = text()
        code, said = _ran_at(root, unasked, ["--create", "--in", "spring"])
        check("⛔ a name whose place cannot be told prints the question, writing and opening "
              "nothing",
              code == close_out.PLACE_ASKED and "Where does 'spring' go" in said
              and text() == standing and not unasked.at_opening and not unasked.wrote,
              f"{code}: {said}")
        for at, held_order in enumerate((["0.2.0", "spring"], ["0.3.0", "0.2.0"])):
            other = os.path.join(tmp, f"asked{at}")
            where = _project_at(other, store, held_order)
            with open(where, encoding="utf-8") as handle:
                as_it_was = handle.read()
            asked = _Opening(items, {one: [] for one in held_order}, where)
            code, said = _ran_at(other, asked, ["--create", "--in", "0.2.1"])
            with open(where, encoding="utf-8") as handle:
                kept_as_is = handle.read() == as_it_was
            check(f"⛔ the order {', '.join(held_order)} gives 0.2.1 no place, so it is asked for",
                  code == close_out.PLACE_ASKED and "Where does '0.2.1' go" in said and kept_as_is
                  and not asked.at_opening and not asked.wrote, f"{code}: {said}")

        unable = _Opening(items, dict(planned), path)
        unable.absent = {"create_grouping"}
        code, said = _ran_at(root, unable, ["--create", "--in", "0.2.2"])
        check("⛔ a tracker that cannot open a grouping has no place written for one",
              code == 2 and "neither opened nor placed" in said and text() == standing,
              f"{code}: {said}")

        real_edit = configure.edited

        def loses(standing_text: str, answers: config.Block) -> tuple[str, list[str], list[str]]:
            return standing_text + "\n# planted\n", [], []

        setattr(configure, "edited", loses)
        try:
            code, said = _ran_at(root, unasked, ["--create", "--in", "0.2.2"])
        finally:
            setattr(configure, "edited", real_edit)
        check("⛔ a write that does not read back is undone, and nothing is opened",
              code == 2 and "taken out of" in said and text() == standing
              and not unasked.at_opening, f"{code}: {said}")

        linked = os.path.join(tmp, "linked")
        link = _project_at(linked, store, order)
        shared = os.path.join(tmp, "shared.yaml")
        os.rename(link, shared)
        os.symlink(shared, link)
        close_out.record_place(linked, ["0.2.0", "0.2.1", "0.3.0"])
        with open(shared, encoding="utf-8") as handle:
            check("a configuration that is a link is written where it points, the link kept",
                  os.path.islink(link) and "0.2.1" in handle.read())

        noted = os.path.join(tmp, "noted")
        with_note = _project_at(noted, store, order)
        with open(with_note, encoding="utf-8") as handle:
            commented = handle.read().replace("- 0.2.0", "- 0.2.0  # planted: why it is first", 1)
        with open(with_note, "w", encoding="utf-8") as handle:
            handle.write(commented)
        refusal = ""
        try:
            close_out.record_place(noted, ["0.2.0", "0.2.1", "0.3.0"])
        except close_out.Stop as stop:
            refusal = str(stop)
        with open(with_note, encoding="utf-8") as handle:
            check("⛔ a comment on a value of the order is never lost: the write is refused, quoting it",
                  "planted: why it is first" in refusal and handle.read() == commented, refusal)

        hashed = os.path.join(tmp, "hashed")
        os.makedirs(os.path.join(hashed, ".claude"))
        named = os.path.join(hashed, ".claude", "mjolnir.yaml")
        for written, wanted in (
                ("record:\n    order: stated\n    sequence: ['Sprint #3']\n", ""),
                ("record:\n    order: stated\n    sequence: ['Sprint #3'] # planted\n",
                 "carries a comment"),
                ("record: {order: stated, sequence: ['Sprint #3']}\n", "a shape this cannot edit")):
            with open(named, "w", encoding="utf-8") as handle:
                handle.write("ordering:\n  " + written)
            refusal = ""
            try:
                close_out.record_place(hashed, ["Sprint #3", "Sprint #4"])
            except close_out.Stop as stop:
                refusal = str(stop)
            check(f"a name holding a hash is no comment, and each refusal says why: {wanted or 'none'}",
                  "comment" in refusal if wanted == "carries a comment" else
                  wanted in refusal if wanted else "carries a comment" not in refusal, refusal)

        elsewhere = os.path.join(tmp, "elsewhere")
        bare = _project_at(elsewhere, store, order)
        with open(bare, encoding="utf-8") as handle:
            unstated = "\n".join(line for line in handle.read().split("\n")
                                 if line.strip() not in ("sequence:", "- 0.2.0", "- 0.3.0"))
        with open(bare, "w", encoding="utf-8") as handle:
            handle.write(unstated)
        refusal = ""
        try:
            close_out.record_place(elsewhere, ["0.2.0", "0.2.1"])
        except close_out.Stop as stop:
            refusal = str(stop)
        with open(bare, encoding="utf-8") as handle:
            check("⛔ an order the file does not state itself is refused, the file left as it was",
                  "is not stated in" in refusal and "It comes from" in refusal and handle.read() == unstated, refusal)

        code, said = _ran_at(root, unasked, ["--create", "--in", "spring", "--after", "0.2.1"])
        check("and with the place given it goes there, the output saying where",
              code == 0 and sequence() == ["0.2.0", "0.2.1", "spring", "0.3.0"]
              and "'spring' is place 3" in said and "still has to land" in said, f"{code}: {said}")

        main, tree = os.path.join(tmp, "main"), os.path.join(tmp, "tree")
        kept = _project_at(main, store, order)
        for words in (["init", "--quiet", "--initial-branch=main"], ["add", "-A"],
                      ["-c", "user.email=t", "-c", "user.name=T", "commit", "--quiet", "-m", "x"],
                      ["worktree", "add", "--quiet", "-b", "feature/1-x", tree]):
            subprocess.run(["git", "-C", main, *words], check=True, capture_output=True)
        in_tree = _Opening(items, dict(planned), kept)
        code, said = _ran_at(tree, in_tree, ["--create", "--in", "0.2.1"])
        with open(kept, encoding="utf-8") as handle:
            untouched = "0.2.1" not in handle.read()
        check("⛔ in a linked tree the place is written there and nothing is opened until the main "
              "checkout places it",
              code == close_out.NOT_OPENED and not in_tree.at_opening and untouched
              and "not opened" in said, f"{code}: {said}")
        code, said = _ran_at(main, in_tree, ["--create", "--in", "0.2.1"])
        again = _ran_at(tree, in_tree, ["--create", "--in", "0.2.1"])
        check("in the main checkout it is written there and opened, and the tree then finds it",
              code == 0 and len(in_tree.at_opening) == 2 and again[0] == 0
              and "the tracker already held it" in again[1], f"{code}: {said} {again}")


def _first(values: config.Value) -> config.Value:
    """`values[0]`, refused as indexing refuses it where `values` holds no first."""
    if isinstance(values, (list, str)):
        return values[0]
    raise TypeError(f"{type(values).__name__!r} object is not subscriptable")


def self_test() -> int:  # noqa: PLR0915 -- one suite, read top to bottom
    failures = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal failures
        if condition:
            print(f"  ok    {label}")
        else:
            failures += 1
            print(f"  FAIL  {label}{': ' + detail if detail else ''}")

    # --- the document carrier's grammar, which is procedure (§ 40) ------------
    #
    # ⛔ Only the issues cell places an item, and a label that is not an integer is a retired row.
    # Both arms in one table, because a parser that read the argument column would place items the
    # table deliberately only mentions.
    rows = close_out.rows_of(
        "| row | issues | why |\n|---|---|---|\n"
        f"| 1 | **#{FIRST}** → #{SECOND} | and #{THIRD} is mentioned here |\n"
        f"| — | **#{LANDED}** | ✅ landed |\n"
        f"| 2 | #{THIRD} | because |\n"
    )
    check(
        "the issues cell places an item and the argument column places none",
        sorted(rows) == [1, 2]
        and rows[1][1] == [FIRST, SECOND]
        and rows[2][1] == [THIRD],
        f"read {rows!r}",
    )
    check(
        "a label that is not an integer is a retired place and holds nothing",
        LANDED not in {one for _cell, held in rows.values() for one in held},
        f"read {rows!r}",
    )
    # ⛔ Three readings of a same-place edge and never two: reading order states nothing, so an
    # implementation that accepted it would report a notation gap as an order.
    for label, cell, expected in (
        ("an arrow between the two", f"#{FIRST} → #{SECOND}", "stated"),
        ("reading order alone", f"#{FIRST}, #{SECOND}", "reading"),
        ("the dependent written first", f"#{SECOND} → #{FIRST}", "contradicted"),
        ("one of the two absent", f"#{FIRST} alone", "contradicted"),
    ):
        check(
            f"a same-place edge with {label} reads as `{expected}`",
            close_out.same_place_order(cell, FIRST, SECOND) == expected,
            f"read {close_out.same_place_order(cell, FIRST, SECOND)!r}",
        )

    with tempfile.TemporaryDirectory() as store:
        configuration = _configuration(close_out.A_DOCUMENT, store, document="the-order.md")
        record = close_out.record_of(configuration)
        document, baseline = record["document"], record["baseline"]
        # ⛔ Derived and never configured, which is § 40's reason: the two cannot be pointed at
        # different places, and a pass that found no drift because they were is the failure.
        check(
            "the baseline is derived beside the record rather than configured",
            os.path.dirname(baseline) == os.path.dirname(document)
            and baseline.endswith(close_out.BASELINE),
            f"{baseline!r} beside {document!r}",
        )

        tier = str(configuration.get("work_item.priority.label_prefix")) + str(
            _first(configuration.get("work_item.priority.values") or ["top"]))
        an_item = _items_of(configuration)
        live = [an_item(FIRST, tier=tier), an_item(SECOND),
                an_item(THIRD, tier=f"{configuration.get('work_item.priority.label_prefix')}invented")]
        landed = an_item(LANDED, landed=True)

        # --- a pass with nothing to change writes nothing -------------------
        _a_record(document, [("1", f"**#{FIRST}** → #{SECOND}"), ("2", f"#{THIRD}")])
        before = open(document, encoding="utf-8").read()
        tracker = _Tracker([*live, landed], blockers={SECOND: [FIRST]})
        code, said = _ran(configuration, tracker, [])
        check(
            "a pass writes nothing: no baseline unless it is asked for, and the record untouched",
            not os.path.exists(baseline)
            and open(document, encoding="utf-8").read() == before,
            f"baseline {os.path.exists(baseline)}",
        )
        # ⛔ The ordinary outcome is **said**, not left to be read off the figures: a report that
        # only ever lists problems leaves *nothing wrong* and *a pass that stopped early* reading
        # alike. ⚠️ This fixture has a tier outside the stated set in it, so the clean arm is
        # asserted below on a backlog that carries none.
        clean = _Tracker([an_item(FIRST), an_item(SECOND)], blockers={SECOND: [FIRST]})
        _a_record(document, [("1", f"**#{FIRST}** → #{SECOND}")])
        code, quiet = _ran(configuration, clean, [])
        check(
            "a pass with nothing to change says so, and exits 0",
            code == 0 and "nothing to change" in quiet,
            f"exit {code}: {quiet}",
        )
        _a_record(document, [("1", f"**#{FIRST}** → #{SECOND}"), ("2", f"#{THIRD}")])
        # ⛔ The tier arm: an item outside the stated set is **named** and no tier is written. The
        # second half is a fact about the calls, which is the only form that holds it.
        check(
            "an item outside the stated tiers is named, and no tier is written",
            f"#{THIRD} priority:invented" in said
            and not [one for one in tracker.wrote if one[0] in ("set_labels", "set_field")],
            f"wrote {tracker.wrote!r}\n{said}",
        )
        check(
            "an item carrying no tier is counted as unranked rather than as the lowest",
            f"unranked           : [{SECOND}]" in said,
            said,
        )
        # ⛔ The landed record: the closing change and its commit, read through the port.
        check(
            "a landed item the record still places is named with its closing change",
            f"LANDED, still placed: #{LANDED}" not in said,
            "a landed item nothing places was reported as placed",
        )

        # --- coverage: unplaced, placed twice, landed-but-placed -------------
        _a_record(document, [
            ("1", f"**#{FIRST}** → #{SECOND}, #{LANDED}"),
            ("2", f"#{SECOND}"),
        ])
        tracker = _Tracker(
            [*live, landed],
            blockers={SECOND: [FIRST]},
            closing={LANDED: {"change": A_CHANGE, "commit": A_COMMIT}},
        )
        code, said = _ran(configuration, tracker, [])
        check(
            "an unplaced live item, an item placed twice and a landed item still placed are each named",
            f"UNPLACED           : [{THIRD}]" in said
            and f"PLACED TWICE       : {{{SECOND}: [1, 2]}}" in said
            and f"LANDED, still placed: #{LANDED}" in said
            and f"closed by #{A_CHANGE} `{A_COMMIT[:7]}`" in said,
            said,
        )
        check("and the pass reports that something needs an edit", code == 1, f"exit {code}")
        # ⛔ A tracker that cannot be asked what closed an item reports the change **unread** and
        # never *nothing closed it*, which is the quiet reading § 3's fallback exists for.
        unreadable = _Tracker(
            [*live, landed], blockers={SECOND: [FIRST]}, absent=("read_closing_change",))
        _code, said = _ran(configuration, unreadable, [])
        check(
            "a closing change that cannot be asked for is reported unread, not as none",
            "went unread" in said and "closed by #" not in said,
            said,
        )

        # --- the order, and the violation a record can state ----------------
        _a_record(document, [("1", f"#{SECOND}"), ("2", f"#{FIRST}, #{THIRD}")])
        tracker = _Tracker([*live], blockers={SECOND: [FIRST]})
        _code, said = _ran(configuration, tracker, [])
        check(
            "a blocker placed after its dependent is reported as a violation",
            f"VIOLATION          : #{FIRST} (row 2) blocks #{SECOND} (row 1)" in said,
            said,
        )
        _a_record(document, [("1", f"#{SECOND}, #{FIRST}")])
        tracker = _Tracker([*live], blockers={SECOND: [FIRST]})
        _code, said = _ran(configuration, tracker, [])
        check(
            "a same-place edge whose cell writes the dependent first is reported as contradicted",
            "CELL CONTRADICTS" in said,
            said,
        )

        # --- a dependency nothing could be asked about ----------------------
        _a_record(document, [("1", f"**#{FIRST}** → #{SECOND}"), ("2", f"#{THIRD}")])
        blind = _Tracker([*live], absent=("read_blockers",))
        _code, said = _ran(configuration, blind, [])
        check(
            "an item whose blockers could not be read is reported unreadable, never as having none",
            "UNREADABLE" in said and str(FIRST) in said,
            said,
        )

        # --- the drift, measured against a baseline and no modification time -
        tracker = _Tracker([*live], blockers={SECOND: [FIRST]})
        _code, _said = _ran(configuration, tracker, ["--stamp"])
        check("--stamp writes the baseline", os.path.exists(baseline))
        loaded: object = json.load(open(baseline, encoding="utf-8"))
        stamped = config.as_block(config.as_value(loaded))
        check(
            "the baseline holds the live set and the edges, which is what drift is read from",
            stamped.get("live") == sorted([FIRST, SECOND, THIRD])
            and [FIRST, SECOND] in [list(config.as_list(one))
                                    for one in config.as_list(stamped.get("edges") or [])],
            json.dumps(stamped),
        )
        # An edge added and an edge removed between two passes, with no item's own modification
        # time involved anywhere: the fake carries none, so an implementation that consulted one
        # could not have answered at all.
        moved = _Tracker([*live], blockers={THIRD: [SECOND]})
        _code, said = _ran(configuration, moved, [])
        check(
            "a relation added and a relation removed since the baseline are both reported",
            f"relations added    : #{SECOND}→#{THIRD}" in said
            and f"relations removed  : #{FIRST}→#{SECOND}" in said,
            said,
        )
        # ⛔ The record changing under the pass is another session's residue: reported, with the
        # remedy named, and never repaired here.
        _a_record(document, [("1", f"**#{FIRST}** → #{SECOND}"), ("2", f"#{THIRD}, #{SECOND}")])
        _code, said = _ran(configuration, _Tracker([*live], blockers={SECOND: [FIRST]}), [])
        check(
            "a record that changed since the baseline is reported as another session's edit",
            "another session's edit" in said and "repair nothing" in said,
            said,
        )
        # ⛔ And the residue is reported as the placements that **moved**, with whose it is stated
        # as unestablished rather than guessed: neither carrier's record holds an author, so a
        # name here would be a fabricated attestation.
        check(
            "the placements another pass moved are named, and whose they are is unestablished",
            f"placements moved   : [{SECOND}]" in said
            and "whose they are is unestablished" in said
            and "leave them alone" in said,
            said,
        )

        # --- the queue, which is what § 12's command reads -------------------
        _a_record(document, [("1", f"#{SECOND}"), ("2", f"#{FIRST}, #{THIRD}")])
        tracker = _Tracker([*live], blockers={SECOND: [FIRST]})
        code, said = _ran(configuration, tracker, ["--queue"])
        check(
            "--queue prints the takeable items in the record's order and nothing else",
            said.split() == [str(FIRST), str(THIRD)],
            repr(said),
        )
        # ⚠️ The pass's own verdict is deliberately not carried out of this mode: that run has an
        # ordering violation in it, and a non-zero exit would read as *there is no queue*.
        check("and exits 0 even where the pass itself found something to edit", code == 0,
              f"exit {code}")

        # --- the bootstrap, and the record it must not overwrite -------------
        code, said = _ran(configuration, _Tracker([*live]), ["--bootstrap"])
        check(
            "--bootstrap on a project that already orders its backlog is refused by name",
            code == 2 and "already orders its backlog" in said,
            f"exit {code}: {said}",
        )
        os.remove(document)
        tracker = _Tracker([*live], blockers={SECOND: [FIRST], THIRD: [SECOND]})
        code, said = _ran(configuration, tracker, ["--bootstrap"])
        check(
            "--bootstrap with no record reports the layers, writes nothing, and says so",
            code == 1
            and "layers               : 3" in said
            and "nothing written" in said
            and not os.path.exists(document)
            and not tracker.wrote,
            f"exit {code}, wrote {tracker.wrote!r}:\n{said}",
        )
        # ⛔ And a pass over a record that is not there is a stop naming it, rather than a pass
        # over an empty ordering -- which would report every item unplaced and nothing wrong.
        code, said = _ran(configuration, _Tracker([*live]), [])
        check(
            "a pass with no record at all stops and names it",
            code == 2 and "does not exist yet" in said,
            f"exit {code}: {said}",
        )
        # ⛔ `--create` is the grouping carrier's half and is refused on a document, naming the
        # act that writes one instead: a create that fell through to a file would be this carrier
        # bringing a record into existence with nobody's approval.
        made = _Tracker([*live])
        code, said = _ran(configuration, made, ["--create", "--in", "anything"])
        check(
            "--create on a document record is refused, naming the act that writes one",
            code == 2 and "approved the ordering" in said and not made.wrote,
            f"exit {code}, wrote {made.wrote!r}: {said}",
        )

    # --- a directory that is missing, and one the harness derived (§ 40) -----
    for carrier, more, value in (
        (close_out.A_DOCUMENT, {"document": "the-order.md"}, []),
        (close_out.A_GROUPING, {}, ["--in", "a time box"]),
    ):
        with tempfile.TemporaryDirectory() as store:
            gone = os.path.join(store, "not-there")
            configuration = _configuration(carrier, gone, **more)
            an_item = _items_of(configuration)
            live = [an_item(FIRST), an_item(SECOND)]
            for mode in ([], ["--stamp"]):
                code, said = _ran(configuration, _Tracker(live), [*mode, *value])
                check(
                    f"a missing directory stops a {carrier} pass {mode}, naming it and the key",
                    code == 2 and close_out.DIR in said and gone in said
                    and "may exist elsewhere" in said and "does not exist yet" not in said
                    and not os.path.exists(gone),
                    f"exit {code}: {said}",
                )
            blocked = _Tracker(live, blockers={SECOND: [FIRST]})
            code, said = _ran(configuration, blocked, ["--bootstrap", *value])
            check(
                f"--bootstrap on a missing directory says so before any layer ({carrier})",
                code == 1 and "DIRECTORY MISSING" in said and "layers               : 2" in said
                and said.index("DIRECTORY MISSING") < said.index("layers  ")
                and not os.path.exists(gone),
                f"exit {code}: {said}",
            )
            # A file where the directory should be is neither answer.
            with open(gone, "w", encoding="utf-8"):
                pass
            code, said = _ran(configuration, _Tracker(live), ["--bootstrap", *value])
            check(
                f"a directory that is a file is neither missing nor there ({carrier})",
                code == 2 and "not a directory" in said,
                f"exit {code}: {said}",
            )
    with tempfile.TemporaryDirectory() as store:
        for label, parts, reported in (
            ("under the harness's store", (".claude", "projects", "-a-checkout"), True),
            ("outside it", ("state", "a-project"), False),
        ):
            where = os.path.join(store, *parts)
            os.makedirs(where)
            configuration = _configuration(close_out.A_DOCUMENT, where, document="the-order.md")
            an_item = _items_of(configuration)
            _a_record(os.path.join(where, "the-order.md"), [("1", f"#{FIRST}")])
            code, said = _ran(configuration, _Tracker([an_item(FIRST)]), [])
            check(
                f"a directory {label} {'is' if reported else 'is not'} reported as derived",
                code == 0 and reported == (
                    close_out.DIR in said and "goes stale" in said and
                    config.offered_directory(close_out.DIR, None) in said),
                f"exit {code}: {said}",
            )

    # --- the grouping carrier ------------------------------------------------
    with tempfile.TemporaryDirectory() as store:
        configuration = _configuration(close_out.A_GROUPING, store)
        record = close_out.record_of(configuration)
        check(
            "the grouping carrier still names a directory, which is the baseline's",
            record["dir"] == store and "document" not in record,
            f"resolved {record!r}",
        )
        an_item = _items_of(configuration)
        live = [an_item(FIRST), an_item(SECOND), an_item(THIRD)]
        # ⛔ A pass given no value for the grouping is a **stop naming what it needs**: § 4.8's
        # `current` is read by no role here, so a pass that went ahead would be
        # reading the order off whichever grouping the tracker answered with.
        code, said = _ran(configuration, _Tracker(live), [])
        check(
            "a grouping-carried record asked for with no value is a stop naming what it needs",
            code == 2 and "--in <value>" in said,
            f"exit {code}: {said}",
        )
        A_VALUE = "a time box"
        tracker = _Tracker(live, blockers={SECOND: [FIRST]}, held=[FIRST, SECOND])
        _code, said = _ran(configuration, tracker, ["--in", A_VALUE])
        check(
            "the value handed over is the one the port is asked with, not one composed here",
            ("grouping_items", A_VALUE) in tracker.asked,
            f"asked {tracker.asked!r}",
        )
        check(
            "coverage on the grouping carrier reads the grouping's membership through the port",
            any(one[0] == "grouping_items" for one in tracker.asked),
            f"asked {tracker.asked!r}",
        )
        check(
            "an item the grouping does not hold is reported unplaced",
            f"UNPLACED           : [{THIRD}]" in said,
            said,
        )
        # ⛔ The quiet reading this carrier would otherwise give: § 4.8 states no order between two
        # groupings, so *no violations* would be a check that never ran. Reported unavailable.
        check(
            "ordering violations on the grouping carrier are reported unavailable, not as zero",
            "ordering violations  : unavailable" in said
            and "ordering violations  : 0" not in said,
            said,
        )
        # ⛔ And the same absence refuses `--queue` rather than printing an order this mode cannot
        # justify: § 12's contract is *most takeable first*, and a queue read off a set with no
        # order in it would be the toolkit ordering the work on its own judgement.
        code, said = _ran(configuration, _Tracker(live, held=[FIRST]), ["--queue", "--in", A_VALUE])
        check(
            "--queue is refused where the record states no order between its places",
            code == 2 and "no queue for this mode to read out" in said,
            f"exit {code}: {said}",
        )
        # ⛔ The create is a **write through the port** and the report says which of the two
        # happened: one this call made, or one it found. A report saying *created* for both would
        # claim a write that did not happen.
        making = _Tracker(live)
        code, said = _ran(configuration, making, ["--create", "--in", A_VALUE])
        check(
            "--create brings the grouping into existence through the port, and says it did",
            code == 0
            and ("create_grouping", A_VALUE) in making.wrote
            and "created            : yes" in said,
            f"exit {code}, wrote {making.wrote!r}: {said}",
        )
        code, said = _ran(configuration, _Tracker(live), ["--create"])
        check(
            "--create with no value for the grouping is a stop naming what it needs",
            code == 2 and "--in <value>" in said,
            f"exit {code}: {said}",
        )
        # ⛔ The bootstrap has to be **reachable** on this carrier, and its refusal is keyed on the
        # record placing something rather than on the places a read answered with. ⚠️ The quiet
        # failure both arms hold: a grouping always resolves to its own one place, empty or not, so
        # a test on the places themselves told every project on this carrier that it already
        # orders its backlog -- the one state `--bootstrap` exists for.
        empty = _Tracker(live, blockers={SECOND: [FIRST]}, held=[])
        code, said = _ran(configuration, empty, ["--bootstrap", "--in", A_VALUE])
        check(
            "--bootstrap on a grouping that holds nothing reports the layers and writes nothing",
            code == 1
            and "layers               : 2" in said
            and "nothing written" in said
            and not empty.wrote,
            f"exit {code}, wrote {empty.wrote!r}:\n{said}",
        )
        code, said = _ran(configuration, _Tracker(live, held=[FIRST]),
                          ["--bootstrap", "--in", A_VALUE])
        check(
            "and on a grouping that holds an item it is refused by name, as on a document",
            code == 2 and "already orders its backlog" in said,
            f"exit {code}: {said}",
        )

    # --- one grouping's pass, where no order stands between groupings (§ 40) --
    #
    # ⛔ The quiet failure here is a correct-looking report over the wrong set: every item another
    # grouping holds read as unplaced, with a remedy that moves it into this one, and a stamp that
    # turned each of them into a fresh flag for the next pass over its own grouping.
    NOW, LATER = "0.2", "1.0"
    FOURTH, FIFTH = 14, 15
    with tempfile.TemporaryDirectory() as store:
        configuration = _configuration(close_out.A_GROUPING, store)
        an_item = _items_of(configuration)
        one_each = {NOW: [FIRST], LATER: [SECOND]}
        everyone = [an_item(FIRST), an_item(SECOND), an_item(THIRD)]
        code, said = _ran(configuration, _Planned(everyone, one_each, dated=[NOW, LATER]),
                          ["--in", NOW])
        check(
            "a pass over one grouping does not read an item another grouping holds as unplaced",
            "in other groupings : 1" in said and f"{SECOND}]" not in said.split("UNPLACED")[-1]
            .split("\n")[0],
            f"exit {code}: {said}",
        )
        _code, alone = _ran(configuration, _Planned(everyone, {NOW: [FIRST, SECOND], LATER: []},
                                                    dated=[NOW, LATER]), ["--in", NOW])
        check(
            "an item no grouping holds is still reported unplaced in that pass",
            f"UNPLACED           : [{THIRD}]" in alone and "in other groupings : 0" in alone,
            alone,
        )
        shared = {NOW: [FIRST, SECOND], LATER: [SECOND]}
        _code, og_both = _ran(configuration, _Planned(everyone, shared, dated=[NOW, LATER]),
                              ["--in", NOW])
        check(
            "an item this grouping holds is its pass's, even where another grouping holds it too",
            "live items           : 3\n" in og_both and "in other groupings : 0" in og_both,
            og_both,
        )
        code, said = _ran(configuration, _Tracker(everyone, held=[FIRST]), ["--in", NOW])
        check(
            "with the other groupings unread, every item outside this one stays unplaced, and why "
            "is said",
            f"UNPLACED           : [{SECOND}, {THIRD}]" in said and "went unread" in said
            and "in other groupings : unread" in said,
            said,
        )

        # The stamp of one grouping's pass leaves another grouping's next pass as it would have been.
        baseline = close_out.record_of(configuration)["baseline"]
        later = [an_item(FIRST), an_item(SECOND), an_item(THIRD), an_item(FOURTH)]
        grown = {NOW: [FIRST, THIRD], LATER: [SECOND, FOURTH]}
        _ran(configuration, _Planned(everyone, {NOW: [FIRST, THIRD], LATER: [SECOND]},
                                     dated=[NOW, LATER]), ["--in", LATER, "--stamp"])
        _code, before = _ran(configuration, _Planned(later, grown, dated=[NOW, LATER]),
                             ["--in", LATER])
        _ran(configuration, _Planned(later, grown, dated=[NOW, LATER]), ["--in", NOW, "--stamp"])
        _code, after = _ran(configuration, _Planned(later, grown, dated=[NOW, LATER]),
                            ["--in", LATER])
        check(
            "stamping one grouping's pass leaves another grouping's next pass unchanged",
            before == after and f"filed since the last pass: [{FOURTH}]" in after,
            f"before:\n{before}\nafter:\n{after}",
        )
        kept = config.as_block(close_out.read_baseline(baseline) or {})
        sections = config.as_block(kept.get("groupings"))
        check(
            "the baseline keeps one reading per grouping, each holding only its own items",
            sorted(sections) == sorted([NOW, LATER])
            and config.as_block(sections.get(NOW)).get("live") == [FIRST, THIRD]
            and config.as_block(sections.get(LATER)).get("live") == [SECOND],
            json.dumps(kept),
        )

        # A grouping whose own items are placed, related and tested exits 0, however untidy the
        # others are.
        tidy = {NOW: [FIRST, SECOND], LATER: [FOURTH, FIFTH]}
        items = [an_item(FIRST), an_item(SECOND), an_item(FOURTH), an_item(FIFTH)]
        code, said = _ran(configuration, _Planned(items, tidy, dated=[NOW, LATER],
                                                  blockers={SECOND: [FIRST]}), ["--in", NOW])
        check(
            "a pass over a grouping whose own items are placed, related and tested exits 0",
            code == 0 and "UNPLACED" not in said and "nothing to change" in said,
            f"exit {code}: {said}",
        )

        # The tracker's spelling keys the reading, so one grouping asked two ways is one reading.
        _ran(configuration, _Planned(items, {"V9": [FIRST]}, dated=["V9"], fold_case=True),
             ["--in", "v9", "--stamp"])
        _code, said = _ran(configuration, _Planned(items, {"V9": [FIRST]}, dated=["V9"],
                                                   fold_case=True), ["--in", "V9"])
        check(
            "a grouping stamped in one spelling is read in another as the same grouping",
            "holds no reading" not in said and "no baseline yet" not in said,
            said,
        )

    # An item replanned into another grouping keeps what a pass learnt about it.
    with tempfile.TemporaryDirectory() as store:
        configuration = _configuration(close_out.A_GROUPING, store)
        an_item = _items_of(configuration)
        pair = [an_item(FIRST), an_item(SECOND)]
        apart = {NOW: [FIRST], LATER: [SECOND]}
        _ran(configuration, _Planned(pair, apart, dated=[NOW, LATER]), ["--in", NOW, "--stamp"])
        _ran(configuration, _Planned(pair, apart, dated=[NOW, LATER]),
             ["--in", LATER, "--tested", str(SECOND), "--stamp"])
        _code, said = _ran(configuration, _Planned(pair, {NOW: [FIRST, SECOND], LATER: []},
                                                   dated=[NOW, LATER]), ["--in", NOW])
        check(
            "an item moved into this grouping is neither filed since nor untested again",
            f"from another grouping: [{SECOND}]" in said
            and "of them filed since the last pass: none" in said,
            said,
        )
        # And a baseline kept in sections is read for no pass that reads every grouping at once.
        ordered = _configuration(close_out.A_GROUPING, store, order="stated",
                                 sequence=list[config.Value]([NOW, LATER]))
        _code, said = _ran(ordered, _Planned(pair, apart, dated=[NOW, LATER]), [])
        check(
            "a baseline kept one reading per grouping is said and read for none under an order",
            "keeps one reading per grouping" in said and "no baseline yet" in said,
            said,
        )

    with tempfile.TemporaryDirectory() as store:
        configuration = _configuration(close_out.A_GROUPING, store)
        an_item = _items_of(configuration)
        baseline = close_out.record_of(configuration)["baseline"]
        whole: config.Block = {"live": [FIRST, SECOND, THIRD], "edges": [], "places": {},
                               "carried": {"unplaced": [SECOND], "isolated": []}}
        close_out.write_baseline(baseline, whole)
        code, said = _ran(configuration,
                          _Planned([an_item(FIRST), an_item(SECOND)],
                                   {NOW: [FIRST], LATER: [SECOND]}, dated=[NOW, LATER]),
                          ["--in", NOW])
        check(
            "a baseline written whole, before one per grouping, is said and read for none",
            "written whole" in said and "carried unresolved" not in said
            and "no baseline yet" in said,
            said,
        )

    # --- the order between groupings (§ 40) ----------------------------------
    #
    # ⛔ Three milestones taken in sequence, named so that a sort of the names would put them in
    # the opposite order to the one stated: an implementation that sorted would pass nothing below.
    LATE, MIDDLE, EARLY = "c-first", "b-second", "a-third"
    STATED = [LATE, MIDDLE, EARLY]
    with tempfile.TemporaryDirectory() as store:
        ordered = _configuration(close_out.A_GROUPING, store, order="stated",
                                 sequence=list[config.Value](STATED))
        an_item = _items_of(ordered)
        live = [an_item(FIRST), an_item(SECOND), an_item(THIRD)]

        # A blocker in the third milestone holding an item in the first: the first cannot finish.
        planned = _Planned(live, {LATE: [SECOND], MIDDLE: [], EARLY: [FIRST]},
                           undated=STATED, blockers={SECOND: [FIRST]})
        code, said = _ran(ordered, planned, [])
        check(
            "a blocker in a later milestone than its dependent is a VIOLATION, and the pass exits 1",
            code == 1
            and f"VIOLATION          : #{FIRST} (in {EARLY!r}, place 3) blocks #{SECOND} "
                f"(in {LATE!r}, place 1)" in said,
            f"exit {code}:\n{said}",
        )
        check(
            "every milestone is read at once, and none of them through a value on the invocation",
            all(("grouping_items", one) in planned.asked for one in STATED),
            f"asked {planned.asked!r}",
        )
        check(
            "an item in no milestone is UNPLACED, scoped to the groupings read, and no item in a "
            "later milestone is",
            f"UNPLACED           : [{THIRD}]" in said
            and "the open ones and those the sequence names" in said,
            said,
        )
        # Moving either item so the blocker is no later than its dependent clears it.
        for label, groupings in (
            ("the blocker moved up", {LATE: [SECOND, FIRST], MIDDLE: [], EARLY: [THIRD]}),
            ("the dependent moved down", {LATE: [], MIDDLE: [], EARLY: [FIRST, SECOND, THIRD]}),
        ):
            code, said = _ran(ordered, _Planned(live, groupings, undated=STATED,
                                                blockers={SECOND: [FIRST]}), [])
            check(
                f"and {label}, the violation clears and the pass exits 0",
                code == 0 and "ordering violations  : 0" in said and "nothing to change" in said,
                f"exit {code}:\n{said}",
            )

        # ⛔ A milestone keeps its closed items as the record of what shipped in it: none of them
        # is a finding, and the pass over a correct milestone exits 0.
        landed = an_item(LANDED, landed=True)
        shipped = _Planned(
            [*live, landed], {LATE: [LANDED, FIRST, SECOND], MIDDLE: [THIRD], EARLY: []},
            undated=STATED, blockers={SECOND: [FIRST]},
            closing={LANDED: {"change": A_CHANGE, "commit": A_COMMIT}})
        code, said = _ran(ordered, shipped, [])
        check(
            "a milestone holding closed and open items, every open one placed, exits 0 and reports "
            "no closed item as still placed",
            code == 0 and "LANDED, still placed" not in said
            and not any(one[0] == "read_closing_change" for one in shipped.asked),
            f"exit {code}:\n{said}",
        )
        # The same holds with no order stated: the scope the item widened to.
        unordered = _configuration(close_out.A_GROUPING, store)
        code, said = _ran(unordered, _Planned([*live, landed], {LATE: [LANDED, FIRST, SECOND,
                                                                       THIRD]}),
                          ["--in", LATE])
        check(
            "with no order stated, a closed item in the grouping is not reported as still placed",
            code == 0 and "LANDED, still placed" not in said,
            f"exit {code}:\n{said}",
        )

        # The tracker's own order wins where it places every open milestone; a disagreement with
        # the sequence is reported as a conflict, and the violation is read by the tracker's order.
        dated = _Planned(live, {LATE: [FIRST], MIDDLE: [THIRD], EARLY: [SECOND]},
                         dated=[EARLY, MIDDLE, LATE], blockers={SECOND: [FIRST]})
        code, said = _ran(ordered, dated, [])
        check(
            "where every open milestone is dated, the due-date order is read and a conflict with "
            "the sequence is reported",
            code == 1 and "ORDER CONFLICT" in said
            and "ordered by the tracker" in said
            and f"VIOLATION          : #{FIRST} (in {LATE!r}, place 3) blocks #{SECOND} "
                f"(in {EARLY!r}, place 1)" in said,
            f"exit {code}:\n{said}",
        )
        agreeing = _configuration(close_out.A_GROUPING, store, order="stated",
                                  sequence=[EARLY, MIDDLE, LATE])
        code, said = _ran(agreeing, _Planned(live, {EARLY: [FIRST, SECOND], MIDDLE: [THIRD],
                                                    LATE: []},
                                             dated=[EARLY, MIDDLE, LATE],
                                             blockers={SECOND: [FIRST]}), [])
        check(
            "and where the two agree, no conflict is reported and the pass exits 0",
            code == 0 and "ORDER CONFLICT" not in said,
            f"exit {code}:\n{said}",
        )
        # ⚠️ `order: tracker` over an open milestone with no date has no order to read, and says
        # so rather than placing the undated one at either end.
        by_tracker = _configuration(close_out.A_GROUPING, store, order="tracker")
        code, said = _ran(by_tracker, _Planned(live, {EARLY: [FIRST], LATE: [SECOND, THIRD]},
                                               dated=[EARLY], undated=[LATE],
                                               blockers={SECOND: [FIRST]}), [])
        check(
            "`order: tracker` over an undated open milestone reports the order unavailable, naming "
            "it, and exits 1 on the edit that would place it",
            code == 1 and "ordering violations  : unavailable" in said and repr(LATE) in said
            and "UNORDERED" in said and "nothing to change" not in said
            and "VIOLATION   " not in said and "UNPLACED" not in said,
            f"exit {code}:\n{said}",
        )

        # A live item in a closed milestone, a value the tracker does not hold, and an open
        # milestone the order does not place -- each reported, none silently placed or dropped.
        GONE, STRAY = "z-shipped", "y-unplanned"
        odd = _configuration(close_out.A_GROUPING, store, order="stated",
                             sequence=[GONE, LATE, "x-not-held"])
        tangled = _Planned(live, {GONE: [FIRST], LATE: [SECOND], STRAY: [THIRD]},
                           undated=[LATE, STRAY])
        code, said = _ran(odd, tangled, [])
        check(
            "a live item in a closed milestone is reported as its own finding",
            code == 1 and f"LIVE IN A CLOSED GROUPING: #{FIRST} in {GONE!r}" in said,
            f"exit {code}:\n{said}",
        )
        check(
            "a value the sequence names and the tracker does not hold is reported",
            "NOT HELD           : 'x-not-held'" in said,
            said,
        )
        check(
            "an open milestone the order does not place is reported, and its items are not unplaced",
            f"NOT IN THE ORDER   : {STRAY!r}" in said and "UNPLACED" not in said,
            said,
        )

        # The queue, grouping by grouping in the stated order; and a value on the invocation is
        # refused beside a stated order rather than narrowing the pass to one grouping.
        queued = _Planned(live, {LATE: [THIRD], MIDDLE: [], EARLY: [FIRST]}, undated=STATED)
        code, said = _ran(ordered, queued, ["--queue"])
        check(
            "--queue prints the takeable items in the stated order of their milestones",
            code == 0 and said.split() == [str(THIRD), str(FIRST), str(SECOND)],
            f"exit {code}: {said!r}",
        )
        code, said = _ran(ordered, queued, ["--in", LATE])
        check(
            "a value on the invocation beside a stated order is refused, naming the key",
            code == 2 and close_out.ORDER in said and "--in" in said,
            f"exit {code}: {said}",
        )

    # --- the order between groupings: the readings a real tracker gives (§ 40) -
    with tempfile.TemporaryDirectory() as store:
        ordered = _configuration(close_out.A_GROUPING, store, order="stated",
                                 sequence=list[config.Value](STATED))
        by_tracker = _configuration(close_out.A_GROUPING, store, order="tracker")
        an_item = _items_of(ordered)
        live = [an_item(FIRST), an_item(SECOND), an_item(THIRD)]

        # One grouping spelt two ways -- the sequence's and the tracker's -- is one grouping: not
        # a closed one, not placed twice, and no conflict with a sequence that names it.
        folded = _configuration(close_out.A_GROUPING, store, order="stated",
                                sequence=[LATE.upper(), MIDDLE])
        code, said = _ran(folded, _Planned(live, {LATE: [FIRST, SECOND], MIDDLE: [THIRD]},
                                           dated=[LATE, MIDDLE], fold_case=True), [])
        check(
            "a sequence value the tracker spells differently is read once, under its spelling",
            code == 0 and "PLACED TWICE" not in said and "CLOSED GROUPING" not in said
            and "ORDER CONFLICT" not in said,
            f"exit {code}:\n{said}",
        )
        # A sequence that leaves out an open, dated milestone conflicts with the tracker.
        partial = _configuration(close_out.A_GROUPING, store, order="stated",
                                 sequence=[LATE, MIDDLE])
        code, said = _ran(partial, _Planned(live, {LATE: [FIRST], MIDDLE: [SECOND],
                                                   EARLY: [THIRD]},
                                            dated=[LATE, MIDDLE, EARLY]), [])
        check(
            "a sequence leaving out an open milestone the tracker places is a conflict naming it",
            code == 1 and "ORDER CONFLICT" in said and f"leaves out {EARLY!r}" in said,
            f"exit {code}:\n{said}",
        )
        # The open listing refused for the grouping's shape: `stated` falls back to the sequence
        # and says so, and `tracker` has nothing to read and stops naming why.
        refused = _Planned(live, {LATE: [FIRST], MIDDLE: [SECOND], EARLY: [THIRD]},
                           open_refused=True, closed=[LATE])
        code, said = _ran(ordered, refused, [])
        check(
            "with the open listing refused, a stated sequence is read and the gap is said, and a "
            "grouping's own closed state still marks it closed",
            f"ordered by `{close_out.SEQUENCE}`" in said and "keeps no order" in said
            and "went unread" in said
            and f"LIVE IN A CLOSED GROUPING: #{FIRST} in {LATE!r}" in said,
            f"exit {code}:\n{said}",
        )
        code, said = _ran(by_tracker, refused, [])
        check(
            "and under `order: tracker` the pass stops, naming the listing it could not read",
            code == 2 and "keeps no order" in said and "nothing to read" in said,
            f"exit {code}: {said}",
        )
        # A tracker answering an unknown value with an empty set: the value is said, not passed.
        misspelt = _configuration(close_out.A_GROUPING, store, order="stated",
                               sequence=[LATE, "a-misspelt-one"])
        code, said = _ran(misspelt, _Planned(live, {LATE: [FIRST, SECOND, THIRD]},
                                          undated=[LATE], unknown_empty=True), [])
        check(
            "a sequence value that holds nothing and is not listed open is reported",
            "'a-misspelt-one' holds nothing and is not listed open" in said,
            f"exit {code}:\n{said}",
        )
        # An item a field places in a closed grouping and an open one is already replanned.
        GONE = "z-shipped"
        replanned = _configuration(close_out.A_GROUPING, store, order="stated",
                                   sequence=[GONE, LATE])
        code, said = _ran(replanned, _Planned(live, {GONE: [FIRST], LATE: [FIRST, SECOND, THIRD]},
                                         undated=[LATE]), [])
        check(
            "an item placed in a closed grouping and an open one is not reported stranded",
            "CLOSED GROUPING" not in said and f"PLACED TWICE       : {{{FIRST}:" in said,
            f"exit {code}:\n{said}",
        )
        # A queue over an order that leaves a milestone out is refused, rather than the left-out
        # milestone's items printed last in an order nobody stated.
        STRAY = "y-unplanned"
        code, said = _ran(ordered, _Planned(live, {LATE: [], MIDDLE: [SECOND], EARLY: [],
                                                   STRAY: [FIRST, THIRD]},
                                            undated=[*STATED, STRAY]), ["--queue"])
        check(
            "--queue is refused where the order leaves an open milestone out, naming it",
            code == 2 and "does not place" in said and repr(STRAY) in said,
            f"exit {code}: {said!r}",
        )

    # ⛔ The drift names a placement by the grouping it is in, never by the grouping's position: a
    # new milestone planned ahead of the others moves nobody, and a pass reporting every item behind
    # it as another session's edit is reporting residue that does not exist.
    with tempfile.TemporaryDirectory() as store:
        AHEAD = "d-ahead"
        first_order = _configuration(close_out.A_GROUPING, store, order="stated",
                                sequence=[LATE, MIDDLE])
        an_item = _items_of(first_order)
        held = {AHEAD: [], LATE: [FIRST], MIDDLE: [SECOND]}
        live = [an_item(FIRST), an_item(SECOND)]
        _ran(first_order, _Planned(live, held, undated=[LATE, MIDDLE]), ["--stamp"])
        grown_order = _configuration(close_out.A_GROUPING, store, order="stated",
                               sequence=[AHEAD, LATE, MIDDLE])
        code, said = _ran(grown_order, _Planned(live, held, undated=[AHEAD, LATE, MIDDLE]), [])
        check(
            "a grouping planned ahead of the others moves no placement in the drift",
            "placements moved" not in said and "relations removed  : none" in said,
            f"exit {code}:\n{said}",
        )
        moved = _Planned(live, {AHEAD: [FIRST], LATE: [], MIDDLE: [SECOND]},
                         undated=[AHEAD, LATE, MIDDLE])
        code, said = _ran(grown_order, moved, [])
        check(
            "and an item that did change grouping is named as moved",
            f"placements moved   : [{FIRST}]" in said,
            f"exit {code}:\n{said}",
        )
    # ⚠️ A landed item stays in the grouping it shipped in, which stops being read once it closes:
    # that moves nothing either.
    with tempfile.TemporaryDirectory() as store:
        by_tracker = _configuration(close_out.A_GROUPING, store, order="tracker")
        an_item = _items_of(by_tracker)
        closed_out = [an_item(FIRST), an_item(LANDED, landed=True)]
        _ran(by_tracker, _Planned(closed_out, {LATE: [LANDED], MIDDLE: [FIRST]},
                                  dated=[LATE, MIDDLE]), ["--stamp"])
        code, said = _ran(by_tracker, _Planned(closed_out, {LATE: [LANDED], MIDDLE: [FIRST]},
                                               dated=[MIDDLE]), [])
        check(
            "a landed item whose milestone closed and stopped being read is not named as moved",
            "placements moved" not in said,
            f"exit {code}:\n{said}",
        )

    # --- `--startable`, which reads no record at all -------------------------
    with tempfile.TemporaryDirectory() as store:
        configuration = _configuration(close_out.A_DOCUMENT, store, document="absent.md")
        an_item = _items_of(configuration)
        tracker = _Tracker(
            [an_item(FIRST), an_item(SECOND)], blockers={SECOND: [FIRST]})
        code, said = _ran(configuration, tracker, ["--startable"])
        check(
            "--startable answers with no record present, and says it is not an ordering",
            f"#{FIRST}" in said and f"#{SECOND}" not in said
            and "which items MAY be started" in said,
            f"exit {code}: {said}",
        )
        # ⛔ And the one flag in that mode's guard whose omission was silent: `--create` is a
        # **write**, so a pass asked for both answered the read, exited 0 and created nothing.
        # ⚠️ Asserted as a fact about the calls, not about the text: a refusal that still wrote
        # would read the same in the report.
        both = _Tracker([an_item(FIRST)])
        code, said = _ran(configuration, both, ["--startable", "--create", "--in", "a value"])
        check(
            "--startable beside --create is refused, naming it, and writes nothing",
            code == 2 and "--create" in said and not both.wrote,
            f"exit {code}, wrote {both.wrote!r}: {said}",
        )

        # --- a tracker that names its items by key (#639) ------------------------
        #
        # ⛔ Keys in the shape a keyed tracker answers with, and no number anywhere. ABC-10 is
        # blocked by ABC-9, so a pass that dropped a blocker answered under `key` would list it
        # as startable; and ABC-9 sorts before ABC-10, which a sort of the text would reverse.
        top = str(configuration.get("work_item.priority.label_prefix")) + str(
            _first(configuration.get("work_item.priority.values") or ["top"]))
        keyed = _Keyed(
            [_keyed_item(an_item, _key(10)), _keyed_item(an_item, _key(9)),
             _keyed_item(an_item, _key(11), tier=top), _keyed_item(an_item, _key(12)),
             _keyed_item(an_item, _key(1), landed=True)],
            blockers={_key(12): [_key(9)], _key(10): [_key(1)]})
        code, said = _ran(configuration, keyed, ["--startable"])
        lines = said.splitlines()

        def listed(key: str) -> int:
            return next((at for at, line in enumerate(lines) if f"  {key}  " in line), -1)

        check(
            "--startable over a keyed tracker runs to completion and lists live items by key",
            code == 0 and listed(_key(9)) >= 0 and listed(_key(10)) >= 0
            and listed(_key(11)) >= 0 and f"#{A_PROJECT}" not in said,
            f"exit {code}: {said}",
        )
        check(
            "a blocker answered under its key blocks, and a landed one does not",
            listed(_key(12)) == -1 and listed(_key(1)) == -1 and listed(_key(10)) >= 0
            and "startable now        : 3 of 4 live" in said,
            said,
        )
        check(
            "keys are grouped by tier, and within one sort by sequence number rather than as text",
            listed(_key(11)) < listed(_key(9)) < listed(_key(10))
            and top in lines[listed(_key(11))],
            said,
        )
        # ⛔ Every blocker read was asked by the key itself, never by a number derived from it.
        asked = [one[1] for one in keyed.asked if one[0] == "read_blockers"]
        check(
            "each item's blockers are asked for by its key",
            sorted(map(str, asked)) == [_key(10), _key(11), _key(12), _key(9)],
            f"asked {asked!r}",
        )
        # The other run that reads no record: its layers are drawn over the same keys.
        code, said = _ran(configuration, keyed, ["--bootstrap"])
        check(
            "--bootstrap over a keyed tracker draws its layers by key, the blocked one later",
            code == 1 and f"{_key(12)}  ← {_key(9)}" in said and "layer 2" in said,
            f"exit {code}: {said}",
        )
        # ⛔ A blocker named by nothing readable is not *no blocker*: the item is reported
        # unreadable and the run exits 1, and the list prints the key as a person reads it rather
        # than as a quoted literal.
        nameless = _Keyed([_keyed_item(an_item, _key(5))], blockers={_key(5): [""]})
        code, said = _ran(configuration, nameless, ["--startable"])
        check(
            "a blocker answered with no identifier reports its dependent unreadable, unquoted",
            code == 1 and f"UNREADABLE       : [{_key(5)}]" in said and "'" + _key(5) not in said,
            f"exit {code}: {said}",
        )

    # --- a keyed tracker's ordinary pass and its baseline (#639) -----------------
    #
    # ⛔ The pass that reads a grouping and writes a baseline, over keys: the grouping's membership
    # is read by key, the baseline round-trips each key through JSON as the key it was, and
    # `--tested` names a key. A pass that read `number` or applied `int()` anywhere on that route
    # dies here, or reads every key as filed again on the next pass.
    with tempfile.TemporaryDirectory() as store:
        keyed_config = _configuration(close_out.A_GROUPING, store)
        a_keyed = _items_of(keyed_config)
        keyed_record = close_out.record_of(keyed_config)
        in_a_box = ["--in", "a time box"]
        backlog = [_keyed_item(a_keyed, _key(number)) for number in (9, 10, 11)]
        boxed = _Keyed(backlog, blockers={_key(10): [_key(9)]}, held=[_key(9), _key(10)])
        code, said = _ran(keyed_config, boxed, [*in_a_box, "--stamp", "--tested", _key(11)])
        stamped = config.as_block(config.as_block(
            (close_out.read_baseline(keyed_record["baseline"]) or {}).get("groupings")
        ).get("a time box"))
        check(
            "a keyed grouping's pass places by key, and names the one it does not hold unquoted",
            f"UNPLACED           : [{_key(11)}]" in said and "placed               : 2/3" in said,
            f"exit {code}: {said}",
        )
        check(
            "the baseline keeps every key as the key it was, --tested included",
            stamped.get("live") == [_key(9), _key(10), _key(11)]
            and stamped.get("edges") == [[_key(9), _key(10)]]
            and stamped.get("tested") == [_key(11)]
            and sorted(config.as_block(stamped.get("places"))) == [_key(10), _key(9)],
            f"wrote {stamped!r}",
        )
        boxed = _Keyed([*backlog, _keyed_item(a_keyed, _key(12))],
                       blockers={_key(10): [_key(9)]}, held=[_key(9), _key(10), _key(12)])
        code, said = _ran(keyed_config, boxed, in_a_box)
        check(
            "read back, the baseline measures drift by key: only the new key is filed or moved",
            f"filed              : [{_key(12)}]" in said
            and "relations added    : none" in said
            and f"placements moved   : [{_key(12)}]" in said,
            f"exit {code}: {said}",
        )

    # --- a keyed tracker's row table (#639) --------------------------------------
    #
    # ⛔ The document carrier's issues cell names a key as it is written. A grammar reading `#` and
    # digits alone places none of them, and every live item then reads as unplaced on every pass
    # with no edit that clears it. ⚠️ And a key's shape elsewhere in a row places nothing.
    key_rows = close_out.rows_of(
        "| row | issues | why |\n|---|---|---|\n"
        f"| 1 | **{_key(9)}** → {_key(10)} | UTF-8 and {_key(11)} are mentioned here |\n"
        f"| 2 | {_key(11)} | because |\n"
    )
    check(
        "an issues cell places a key written as it is, and the argument column places none",
        key_rows[1][1] == [_key(9), _key(10)] and key_rows[2][1] == [_key(11)],
        f"read {key_rows!r}",
    )
    check(
        "a same-place edge between two keys reads by the cell's arrow",
        close_out.same_place_order(f"{_key(9)} → {_key(10)}", _key(9), _key(10)) == "stated"
        and close_out.same_place_order(f"{_key(10)} → {_key(9)}", _key(9), _key(10))
        == "contradicted",
    )
    with tempfile.TemporaryDirectory() as store:
        keyed_rows = _configuration(close_out.A_DOCUMENT, store, document="the-order.md")
        a_row_item = _items_of(keyed_rows)
        _a_record(close_out.record_of(keyed_rows)["document"],
                  [("1", f"**{_key(9)}** → {_key(10)}"), ("2", _key(11))])
        in_rows = _Keyed([_keyed_item(a_row_item, _key(number)) for number in (11, 10, 9)],
                         blockers={_key(10): [_key(9)]})
        code, said = _ran(keyed_rows, in_rows, [])
        check(
            "a pass over a keyed row table places every key and finds nothing to change",
            code == 0 and "placed               : 3/3" in said and "nothing to change" in said,
            f"exit {code}: {said}",
        )
        code, said = _ran(keyed_rows, in_rows, ["--queue"])
        check(
            "--queue over a keyed row table prints the takeable keys in the record's order",
            code == 0 and said.split() == [_key(9), _key(11)],
            f"exit {code}: {said!r}",
        )

    # --- an identifier, in the shape it was given (#639) -------------------------
    check(
        "an identifier keeps a key as text and reads a number spelt as digits as that number",
        close_out.identifier(_key(782)) == _key(782) and close_out.identifier("12") == 12
        and close_out.identifier(12) == 12
        and close_out.in_order([_key(10), _key(9), _key(1, ANOTHER_PROJECT)])
        == [_key(9), _key(10), _key(1, ANOTHER_PROJECT)],
        f"{close_out.in_order([_key(10), _key(9), _key(1, ANOTHER_PROJECT)])!r}",
    )
    check(
        "a digit string that would print back as another string stays the text it was",
        close_out.identifier("007") == "007" and close_out.identifier("١٢") == "١٢",
        f"{close_out.identifier('007')!r}",
    )
    check(
        "an item's identifier is read as the port names it -- number, then key, then id",
        close_out.identifier_of({"key": _key(3), "id": "10003"}) == _key(3)
        and close_out.identifier_of({"number": 7}) == 7
        and close_out.identifier_of({"title": "nothing names it"}) is None,
    )

    grouped = _items_of(_configuration(close_out.A_GROUPING, tempfile.gettempdir()))
    _hold_the_placing(check, [grouped(FIRST), grouped(SECOND), grouped(THIRD)])

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
