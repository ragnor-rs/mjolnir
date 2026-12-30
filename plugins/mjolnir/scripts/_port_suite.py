from __future__ import annotations

import ast
import contextlib
import inspect
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Mapping, Protocol, Sequence

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402
import _test_transcripts as shapes  # noqa: E402
import _deploy_checks as deploy_checks  # noqa: E402
import found_work  # noqa: E402
import _test_fixtures as fixtures  # noqa: E402
import holder  # noqa: E402
import throttle  # noqa: E402
from _port_contract import (  # noqa: E402
    ABSENT_COLUMN, AbsentForShape, Adapter, HostThrottled, HostUnavailable, OPERATION_COLUMN,
    PortSpec, UNCONFIGURED, VOCABULARY_READ, _row, hold_as_read, hold_as_written, operations,
    surface_ports,
)
from _ports import (  # noqa: E402
    ADAPTERS, ADAPTER_STATES, ASKABLE_AS, ASKS_FIRST, CLOSED_BY, CLOSE_ITEM, CLOSING_LIST,
    CURRENT, DEPLOY, FILED_INTO, GROUPING_ITEMS, LINK_FOR_CLOSE, MARK_RELEASED, NEVER, NONE,
    ORDERER, Outcome, PROCEDURE, Port, READ_RELEASED, REVERSALS, STATE_ABSENT, STATE_REGISTERED,
    STATE_UNCONFIGURED, TERMINAL_ROLE, TRACKER, WRITE_BODY, _discovered, _discovery_failed,
    _item_name, _listed, _mapping, _record, _set_from, _takes_a_list, _text, _word,
    filing_grouping, filing_grouping_refusal, first_in_order, installed, invocation_report, left_out_by, load,
    load_adapters, names_a_tracker, placed, port_spec, refusal_report, register, section_body,
    set_report, tracker_named,
)
from _values import ConfigError  # noqa: E402
import _port_contract  # noqa: E402
import _ports  # noqa: E402
import port  # noqa: E402


def _examples() -> list[str]:
    return sorted(
        os.path.join(config.EXAMPLES, name)
        for name in os.listdir(config.EXAMPLES)
        if name.endswith((".yaml", ".yml"))
    )


def _loaded() -> dict[str, config.Config]:
    out = {}
    for path in _examples():
        with open(path, encoding="utf-8") as handle:
            out[os.path.basename(path)] = config.load_text(handle.read(), config.EXAMPLES)
    return out


def _any_example() -> config.Config:
    """Any whole example, to put a contract question to.

    Taken from the directory rather than named, for the reason `config.py` gives
    for the same choice: a fixture that names one tracker is this toolkit's code
    naming a tracker.
    """
    return _loaded()[os.path.basename(_examples()[0])]


def _needing_two_arguments() -> str:
    """An available operation of this project's tracker that takes two arguments.

    ⛔ Found rather than named, which is every fixture here's rule: an operation
    spelled out would be this suite naming a capability, and a rename would leave
    the arm asserting about an operation the port no longer states. ⚠️ Raises
    where every available operation takes one argument or none -- there is then
    nothing to ask for short, and an arm built on a fallback would assert
    whatever the fallback happened to be.
    """
    answering = load(config.REPO_ROOT, TRACKER, check_paths=False)
    adapter = answering.adapter
    for name in sorted(answering.stated):
        if adapter is None or not adapter.implements(name):
            continue
        # ⚠️ **Required** and not merely declared: an operation whose second
        # parameter carries a default binds with one argument and goes out to the
        # host, so an arm built on *declared* count asserted a failed call
        # instead of a refusal -- measured, on the first spelling of this helper.
        performs = adapter.operations[name]
        if not callable(performs):
            raise TypeError(f"{performs!r} is not a callable object")
        required = []
        for parameter in inspect.signature(performs).parameters.values():
            default: object = parameter.default
            if default is parameter.empty and parameter.kind in (
                parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD
            ):
                required.append(parameter)
        if len(required) > 1:
            return name
    raise ConfigError(
        f"{TRACKER}.operations",
        "no available operation of this project's tracker requires more than one "
        "argument, so the too-few-arguments arm has nothing to ask for and would "
        "assert nothing.",
    )


def _with_statuses(statuses: list[config.Value]) -> config.Config:
    configuration = _any_example()
    configuration.data["statuses"] = statuses
    return configuration


def _with_reversals(
    statuses: list[config.Value], reversals: list[config.Value]
) -> config.Config:
    """A configuration carrying both halves § 32 is read across.

    Both at once because neither half answers alone: a reverse edge names a role
    and the role names a status word, so a fixture setting one of them is a
    fixture whose reversal has nowhere to land.
    """
    configuration = _with_statuses(statuses)
    configuration.data[REVERSALS] = reversals
    return configuration


def _with_grouping(
    statuses: list[config.Value], groupings: dict[str, config.Block]
) -> config.Config:
    """A configuration carrying both halves § 33's publishing act is read across.

    Both at once because neither answers alone: the grouping carries the writer
    the close is held to and `statuses` carries the writer its items are held
    to, and the point of the act is that those are two.

    ⛔ **`groupings` is written onto the resolved attribute rather than into the
    raw block.** § 4.8's two forms are resolved at load, so a fixture editing the
    block would be a second resolver of that facet -- which is the drift the
    reader's own resolution exists to prevent, arriving through a test.
    """
    configuration = _with_statuses(statuses)
    configuration.groupings = dict(groupings)
    return configuration


def _first_in_order_cases(check: Callable[[str, bool, str], None]) -> None:
    now: dict[str, object] = {"value": "9", "name": "now"}
    later: dict[str, object] = {"value": "4", "name": "later"}
    apart: dict[str, object] = {"open": [], "unplaced": [later, now]}
    stated: config.Block = {"order": "stated", "sequence": ["gone", "Now", "later"]}
    short: config.Block = {"order": "stated", "sequence": ["later"]}
    asked_of: list[str] = []

    def holding(ends: list[bool] | None) -> Callable[[str], tuple[list[bool] | None, str]]:
        def read(value: str) -> tuple[list[bool] | None, str]:
            asked_of.append(value)
            return ends, "the host said no"
        return read

    rows: list[tuple[str, dict[str, object], config.Block, list[bool] | None,
                     tuple[str, object], tuple[str, ...]]] = [
        ("the first open one of the stated order is taken, with the reason",
         apart, stated, [True, False], ("order", "9"), ("'now'", "first open", "sequence")),
        ("where the tracker places every open one, its order is read",
         {"open": [later, now], "unplaced": []}, stated, [False], ("order", "4"),
         ("'later'", "the tracker's order")),
        ("one with no items yet is taken", apart, stated, [], ("order", "9"), ("'now'",)),
        ("⛔ one missing from the order is asked about and named, and the next is not taken",
         apart, short, [False], ("ask", None), ("'now'", "does not name it")),
        ("⛔ one the tracker does not place is asked about where no sequence is stated",
         {"open": [now], "unplaced": [later]}, {"order": "tracker"}, [False], ("ask", None),
         ("'later'", "nowhere")),
        ("⛔ with every item of the first one closed it is asked for",
         apart, stated, [True, True], ("ask", None), ("every item of 'now'", "closed")),
        ("⛔ with its items unread it is asked for",
         apart, stated, None, ("ask", None), ("went unread", "the host said no")),
        ("⛔ a listing cut by the page bound is never read as whole",
         {**apart, "at_limit": True}, stated, [False], ("ask", None), ("page bound",)),
        ("with none open nothing is taken",
         {"open": [], "unplaced": []}, stated, [], ("none_open", None), ("created first",)),
    ]
    class Items(Port):
        def __init__(self, stands: list[tuple[bool | None, bool | None]]) -> None:
            self.stands = stands

        def items_in(self, grouping: str | None = None, *args: object, **kwargs: object) -> Outcome:
            return Outcome("items_in_grouping", performed=True, detail="",
                           result={"items": [{"number": at} for at in range(len(self.stands))]})

        def standing(self, role: str, item: config.Value) -> config.Block:
            closed, reached = self.stands[int(str(config.as_block(item)["number"]))]
            return {"closed": closed, "reached": reached}

    unread: list[tuple[str, list[tuple[bool | None, bool | None]], list[bool] | None]] = [
        ("⛔ an item whose state the tracker did not give is never read as open",
         [(True, True), (None, None)], None),
        ("and where another one is open, the grouping is not finished all the same",
         [(None, None), (False, None)], [False]),
    ]
    for label, stands, wanted_ends in unread:
        ends, why = Items(stands)._ends_in(None, "9")  # noqa: SLF001
        check(label, ends == wanted_ends and (ends is not None or "did not say" in why),
              f"{ends} {why}")
    for label, reading, record, ends, wanted, fragments in rows:
        answer = first_in_order(reading, record, holding(ends))
        check(label, (answer["source"], answer["value"]) == wanted
              and all(one in str(answer["report"]) for one in fragments), f"answered {answer!r}")
    check("only the first one's items are ever read", set(asked_of) == {"9", "4"}, str(asked_of))


def _refused(call: Callable[[], object]) -> str | None:
    """The key a call refuses on, or None where it returns instead."""
    try:
        call()
    except ConfigError as error:
        return error.key
    return None


def _slug_kinds() -> list[str]:
    """Every kind, of every port, whose spelling is a slug rather than a word.

    ⛔ **The subject of the forbidding sweep below is wider than one port, and the
    test is the spelling.** A kind compounded out of two words is a *name* and is
    the one spelling nobody writes in prose, which is the whole reason
    `names_a_tracker` joins the parts with a separator class. A single-word kind
    is not reachable this way and is deliberately not swept: `file` is in
    `__file__`, in *a file name*, and in half the prose beside this.

    ⚠️ **So this is not the sweep the tracker port gets** — that one is every kind
    that port states, word-shaped ones included, because each of them is a service
    and this file may name none. The two are unioned at the point of use, and
    what each one reaches is stated rather than left to be read off a run.
    """
    with config.open_surface(config.SURFACE) as handle:
        facts = config.surface_facts(handle.read())
    return sorted(
        kind
        for name in surface_ports(None)
        for kind in facts["enums"].get(name, [])
        if kind != NONE and re.search(r"[-_]", kind)
    )


def _real_tracker_kinds() -> list[str]:
    """Every `tracker.kind` the surface states that is a tracker.

    Derived rather than listed, and the trackerless member is found by asking
    the reader rather than by spelling its name here -- which is the whole point
    of the check this feeds: nothing in this file may name a tracker.
    """
    with config.open_surface(config.SURFACE) as handle:
        facts = config.surface_facts(handle.read())
    kinds = facts["enums"].get(TRACKER, [])
    return [
        kind
        for kind in kinds
        if config.Config({"tracker": {"kind": kind}}, ".", facts).has_tracker
    ]


def _set(configuration: config.Config, path: str, value: config.Value) -> config.Config:
    """One dotted key written into a fixture's own data.

    ⛔ Written rather than defaulted, and on a configuration loaded from the
    examples: the suite states the condition it is testing -- a kind that
    addresses nothing, a kind nothing is installed for -- instead of waiting for
    an example to happen to carry it, which is the discipline `installed={}`
    already has one assertion over.
    """
    parts = path.split(".")
    node = config._block_under(configuration.data, *parts[:-1])
    node[parts[-1]] = value
    return configuration


def _stated_kinds(spec: PortSpec) -> list[str]:
    """Every kind this port states that addresses something.

    Derived from the port's own alternation, and the member that addresses
    nothing is dropped by the shared sentinel rather than by spelling a tracker
    here -- which is the point of the sweep this feeds.
    """
    return [kind for kind in config.facts_for(spec.name) if kind != NONE]


def _echo_status(*_args: object, **kwargs: object) -> object:
    """A `set_state` double answering with the status word it was handed."""
    return kwargs.get("status", "<no status>")


def _answering_with(value: str) -> object:
    """A double answering with `value` whatever it is handed."""

    def operation(*_args: object, **_kwargs: object) -> str:
        return value

    return operation


def _keywords(*_args: object, **kwargs: object) -> list[str]:
    """A double answering with the names of the keywords it was handed."""
    return sorted(kwargs)


def _records_at(answer: Mapping[str, object], key: str) -> list[dict[str, object]]:
    """The mappings an answer lists under `key`; any other shape is a TypeError."""
    return [_record(one) for one in _listed(answer[key])]


class _Check(Protocol):
    """The suite's one assertion: a label, the condition, and what to say if it fails."""

    def __call__(self, label: str, condition: object, detail: str = "") -> None: ...


def _hold_by_type(check: _Check, spec: PortSpec, stated: dict[str, str]) -> None:
    """§ 4.2's workflow per item type, and the move a person writes made on their go.

    The fixture: a Task's workflow has its own in-flight and terminal
    statuses, both the person's, while every other type keeps the project-wide list whose
    terminal status a merge's automation writes.
    """
    configuration = _with_statuses([
        {"name": "Open", "role": "initial", "writer": PROCEDURE},
        {"name": "Doing", "role": "in_flight", "writer": PROCEDURE},
        {"name": "Done", "role": TERMINAL_ROLE, "writer": "automation"},
    ])
    configuration.data["work_item"] = {
        **config.as_block(configuration.data.get("work_item") or {}),
        "type": {"carrier": "native", "values": ["Bug", "Task"], config.STATUSES_BY_TYPE: {
            "Task": [
                {"name": "To Do", "role": "initial", "writer": PROCEDURE},
                {"name": "In Progress", "role": "in_flight", "writer": ORDERER},
                {"name": "Done", "role": TERMINAL_ROLE, "writer": ORDERER},
            ],
        }},
    }
    kinds = {"T-1": "Task", "B-1": "Bug"}

    def read_item(item: object, *_args: object, **_kwargs: object) -> object:
        return {"key": item, "status": "Open", **({"type": kinds[str(item)]} if item in kinds else {})}

    tracker = Port(
        configuration, spec, adapter=Adapter({"read_item": read_item, "set_state": _echo_status}),
        stated=stated,
    )
    bug = tracker.advance_to(TERMINAL_ROLE, "B-1")
    check("a type with no workflow of its own is held to `statuses`",
          bug.refused and bug.writer == "automation", f"got {str(bug)!r}")
    task = tracker.advance_to(TERMINAL_ROLE, "T-1")
    check("a type's own workflow decides its writer, and an `orderer` move with no go is refused",
          task.refused and task.writer == ORDERER, f"got {str(task)!r}")
    went = tracker.advance_to(TERMINAL_ROLE, "T-1", approval="https://host/change#record")
    check("the person's recorded go makes the `orderer` move, with the type's own word",
          went.performed and went.result == "Done", f"got {str(went)!r}")
    unread = tracker.advance_to("in_flight", "U-1")
    check("an item whose type is unread is refused, never moved against `statuses`",
          unread.refused and not unread.performed and "could not be read" in unread.detail,
          f"got {str(unread)!r}")
    check("the word a role names is the item's type's",
          tracker.status_named("in_flight", "T-1") == "In Progress"
          and tracker.status_named("in_flight", "B-1") == "Doing",
          f"{tracker.status_named('in_flight', 'T-1')!r}, {tracker.status_named('in_flight', 'B-1')!r}")
    moves = {key: tracker.after_merge(key).get("move") for key in ("T-1", "B-1", "U-1")}
    check("after a merge, a Task's terminal move is the person's and a Bug's another writer's",
          moves == {"T-1": "person", "B-1": "another", "U-1": "unread"}, f"got {moves!r}")
    placed = tracker.short_of(TERMINAL_ROLE, [
        {"key": "T-1", "type": "Task", "status": "In Progress"},
        {"key": "B-1", "type": "Bug", "status": "Done"},
        {"key": "X-1", "status": "Open"},
    ])
    short = [one.get("item") for one in config.as_blocks(placed.get("short") or [])]
    unanswered = [one.get("item") for one in config.as_blocks(placed.get("unanswered") or [])]
    check("each item is placed on its own type's ladder, an unread type unanswered",
          short == ["T-1"] and unanswered == ["X-1"], f"short {short!r}, unanswered {unanswered!r}")
    def vocabulary(held: list[str]) -> object:
        def read(*_args: object, **_kwargs: object) -> object:
            return {config.STATUSES_BY_TYPE: {"answer": VOCABULARY_READ, "values": {"Task": held}}}
        return read

    def at_load(held: list[str]) -> str | None:
        try:
            Port(configuration, spec, adapter=Adapter({"read_vocabulary": vocabulary(held)}),
                 stated=stated).held_to_workflows()
        except ConfigError as error:
            return error.key
        return None

    refused = at_load(["To Do", "Done"])
    check("⛔ a type's status its tracker's workflow for that type cannot hold is refused at load",
          refused == f"work_item.type.{config.STATUSES_BY_TYPE}.Task[1].name", f"got {refused!r}")
    check("and a type whose every status its workflow holds loads",
          at_load(["To Do", "In Progress", "Done"]) is None, "")
    plain = Port(
        _with_statuses([{"name": "Accepted", "role": "accepted", "writer": ORDERER}]), spec,
        adapter=Adapter({"set_state": _echo_status}), stated=stated,
    )
    check("an `orderer` status with no per-type workflow takes the go the same way",
          plain.advance_to("accepted", approval="a record").performed
          and plain.advance_to("accepted").refused, "")
    nameless = tracker.advance_to(TERMINAL_ROLE, approval="https://host/change#record")
    check("⛔ a move naming no item under a workflow per type is refused, never read on `statuses`",
          nameless.refused and nameless.writer is None and "names no item" in nameless.detail,
          f"got {str(nameless)!r}")
    stood = tracker.standing(TERMINAL_ROLE, {"key": "T-1", "type": "Task", "status": "Done"})
    check("the bar an item is judged against is its own type's word",
          stood.get("reached") is True and stood.get("bar") == "Done", f"got {stood!r}")
    check("a deploy is named as moving no item whose type's status at the role it does not write",
          "`orderer`" in (tracker.deploy_moves(TERMINAL_ROLE, {"key": "T-1", "type": "Task"}) or "")
          and "`automation`" in (tracker.deploy_moves(TERMINAL_ROLE, "B-1") or ""), "")
    classed = Port(
        _with_statuses([{"name": "Done", "role": TERMINAL_ROLE, "writers": [
            {"writer": "automation", "paths": ["app/*"]}, {"writer": ORDERER, "rest": True}]}]),
        spec, adapter=Adapter({}), stated=stated,
    )
    check("a classed terminal status is the person's move for an item in the orderer's class, "
          "another's in another class, and unread with no path",
          [classed.after_merge("X-1", paths).get("move") for paths in (["docs/a"], ["app/a"], [])]
          == ["person", "another", "unread"], "")
    # ⛔ #749: a terminal status two writers reach, the procedure for the paths no image is built
    # from and the deploy for the rest -- one item touching only a document, one touching code.
    two_writers = Port(
        _with_statuses([
            {"name": "Merged", "role": "code_landed", "writer": "automation"},
            {"name": "Done", "role": TERMINAL_ROLE, "writers": [
                {"writer": PROCEDURE, "paths": ["README.md", "docs/*"]},
                {"writer": DEPLOY, "rest": True}]}]),
        spec, adapter=Adapter({"set_state": _echo_status}), stated=stated,
    )
    document, image = ["README.md"], ["app/main.py"]
    check("⛔ after a merge, an item in the procedure's class is the procedure's move and one in "
          "the deploy's class is another writer's",
          [two_writers.after_merge("D-1", paths).get("move") for paths in (document, image)]
          == ["procedure", "another"], "")
    made = two_writers.advance_to(TERMINAL_ROLE, "D-1", paths=document)
    by_deploy = two_writers.advance_to(TERMINAL_ROLE, "D-1", as_writer=DEPLOY, paths=document)
    check("⛔ the finishing role's move of the document item to the terminal status is made, and "
          "the deploy's ask for it is refused naming the procedure as its writer",
          made.performed and made.result == "Done"
          and by_deploy.refused and by_deploy.writer == PROCEDURE,
          f"got {str(made)!r} / {str(by_deploy)!r}")
    check("and the deploy's move of the item built into an image is made",
          two_writers.advance_to(TERMINAL_ROLE, "I-1", as_writer=DEPLOY, paths=image).performed,
          "")
    unread_writer, unread_why, unread_classed = two_writers.class_writer(TERMINAL_ROLE, "D-1")
    check("⛔ which writer a landed item's move belongs to is read off its own class, unread with "
          "no change read, and a status one writer states is no class at all",
          two_writers.class_writer(TERMINAL_ROLE, "D-1", document) == (PROCEDURE, None, True)
          and two_writers.class_writer(TERMINAL_ROLE, "I-1", image) == (DEPLOY, None, True)
          and unread_writer is None and unread_classed
          and unread_why == "the change that closed the item was not read, so its class is unread"
          and two_writers.class_writer("code_landed", "D-1") == ("automation", None, False)
          and two_writers.class_writer("accepted", "D-1") == (None, None, False),
          repr((unread_writer, unread_why, unread_classed)))


def _hold_port(check: _Check, surface_text: str, spec: PortSpec) -> None:
    """Every assertion the contract makes, against one of the surface's ports.

    ⛔ Takes the port rather than finding one: `self_test` runs this over every
    port the markers declare, so an assertion written here is an assertion made
    about all of them. A port-specific one — § 4.2's writer refusal and § 32's
    reverse edge, both of which hang off `set_state` — is guarded by the
    operation it needs being in that port's own list, which is the port's fact
    and not a branch on its name. ⚠️ **No count of those is written here**: the
    guard is what makes one safe, so a figure over them would be a copy that
    goes stale the next time one is added, green.
    """
    # ⛔ Read the surface through `check` rather than beside it. The reader's
    # own suite learned this the hard way one file over: the command the
    # workflow runs must come back with a verdict, so a section this module
    # cannot parse is a red line and a non-zero exit, never a traceback where
    # the report should be.
    try:
        stated = operations(surface_text, spec.section, spec.prefix)
        broken = None
    except ConfigError as error:
        stated, broken = {}, str(error)
    check("the surface states the operation list this contract holds", bool(stated), broken or "")
    if not stated:
        return

    # Five plants against the port's table, each a shape that silently changes the
    # list or a fallback rather than announcing itself. ⚠️ None of them names a
    # line number or assumes a cell's spacing: a plant that hardcodes the text
    # it plants into turns a reformatted table into a dead self-test, which is
    # the failure the sweep in `tools/` records having paid for.
    first = sorted(stated)[0]
    # Matched on the row's **first cell**, not on the operation appearing
    # anywhere in the line: one fallback names another operation, so a
    # substring match planted into the wrong row and the plants reported a
    # refusal about a different operation while reading green.
    row = next(
        (
            line
            for line in surface_text.splitlines()
            if line.lstrip().startswith("|") and _row(line)[0] == f"`{first}`"
        ),
        None,
    )
    check(
        f"§ {spec.section} states `{first}` in a row this suite can plant into",
        row is not None,
    )

    # ⛔ Every plant is spliced into **this port's own section** and never into the
    # document: a `replace(..., 1)` hits whichever section states the thing first,
    # so for the second port a plant on the operation column's name used to unmake
    # the other port's table, assert nothing about this one, and read green.
    body = section_body(surface_text, spec.section)
    check(
        f"this suite can find § {spec.section} to plant inside",
        bool(body) and (not row or row in body),
        "the section is empty, or states its operation table somewhere else",
    )
    surface_name = os.path.relpath(config.SURFACE, config.PLUGIN_ROOT)

    def with_body(changed: str) -> str:
        return surface_text.replace(body, changed, 1)

    plants = []
    if row and body:
        cells = _row(row)
        a_second_table = "\n".join(
            [
                "| " + " | ".join([OPERATION_COLUMN, "Asks", ABSENT_COLUMN]) + " |",
                "|---|---|---|",
                row,
            ]
        )
        plants += [
            (
                # The header unmade, so the section states rows and no operation
                # table. ⚠️ Unmaking a *row* would not do it: the other rows still
                # make an operation list, so the refusal would never fire.
                "a port's section stating no operation table",
                with_body(body.replace(f"| {OPERATION_COLUMN} |", "| Thing |", 1)),
                surface_name,
            ),
            (
                "an operation stated with no absent case",
                with_body(body.replace(row, "| " + " | ".join(cells[:-1]) + " |  |", 1)),
                f"{spec.prefix}.operations.{first}",
            ),
            (
                "an operation stated twice",
                with_body(body.replace(row, row + "\n" + row, 1)),
                f"{spec.prefix}.operations.{first}",
            ),
            (
                "an operation stated in a row with a cell missing",
                with_body(body.replace(row, "| " + " | ".join(cells[:-1]) + " |", 1)),
                f"{spec.prefix}.operations.{first}",
            ),
            (
                # ⛔ Appended **inside this port's section**. A second table at the
                # end of the document sits under whatever section is last and is
                # refused by `surface_ports` as a table no port names -- a
                # different refusal, which would leave the per-port one unasserted.
                "a second table stating the port's operation list",
                with_body(f"{body}\nand again:\n\n{a_second_table}\n"),
                surface_name,
            ),
        ]
    for label, planted, key in plants:
        refused_on = _refused(
            lambda: operations(planted, spec.section, spec.prefix)
        )
        check(f"{label} is refused, naming {key}", refused_on == key, f"reported {refused_on!r}")

    # A pipe inside a cell is written `\|` and must stay inside it. Planted on
    # the fallback the module exists to carry, because getting this wrong hands
    # a role a truncated instruction that reads as a whole one.
    if row and body:
        cells = _row(row)
        escaped = "| " + " | ".join(cells[:-1] + [r"wait \| then report"]) + " |"
        read_escaped = operations(
            with_body(body.replace(row, escaped, 1)), spec.section, spec.prefix
        )
        check(
            "a pipe escaped inside a fallback stays inside it",
            read_escaped[first] == "wait | then report",
            f"read {read_escaped[first]!r}",
        )

        # A fenced block ends the table above it, so an unrelated table below one
        # cannot contribute operations. ⛔ Planted inside this port's own section,
        # for the reason the plants above are: appended to the document it would
        # sit under the last section and assert nothing about this one.
        #
        # ⛔ And spliced **directly behind the table's last row**, with a row this
        # reader would otherwise accept. The earlier plant put a `Thing | Other`
        # table two blank lines down: those headers are discarded whatever the
        # fence does, and a blank line already ends a table, so the assertion
        # passed identically with the fence handling removed -- measured. What
        # discriminates is a row that *is* operation-shaped, immediately after the
        # fence, with nothing else to end the table.
        glued = with_body(
            body.replace(
                row, f"{row}\n```yaml\nkey: value\n```\n| `telepathy` | asks | x |", 1
            )
        )
        read_back = operations(glued, spec.section, spec.prefix)
        check(
            "a table after a fenced block is not read as part of the operation table",
            "telepathy" not in read_back,
            f"read {sorted(read_back)!r}",
        )

    # § 4.8's positional default, counted over what `open_groupings` answered: the
    # order handed over is kept, a position past the end takes the last, and a
    # listing that is cut or holds an unplaced value is never counted.
    three: dict[str, object] = {
        "open": [{"value": v, "name": v} for v in ("z", "a", "m")], "unplaced": []
    }
    no_open: dict[str, object] = {"open": [], "unplaced": []}
    for label, position, reading, expected in (
        ("the first position is the first in the order handed over, not by name",
         "first", three, ("position", "z", None)),
        ("`last` is the last in that order", "last", three, ("position", "m", None)),
        ("a position past the end takes the last open value",
         "fifth", three, ("position", "m", {"asked": "fifth", "took": "third"})),
        ("an unplaced value makes the position unanswerable",
         "first", {**three, "unplaced": [{"value": "u", "name": "u"}]}, ("ask", None, None)),
        ("a listing cut by a page bound is never counted",
         "first", {**three, "at_limit": True}, ("ask", None, None)),
        ("no open value is a stop", "last", no_open,
         ("none_open", None, None)),
    ):
        answer = placed(position, reading)
        check(label, (answer["source"], answer["value"], answer.get("fallback")) == expected,
              f"answered {answer!r}")

    _first_in_order_cases(check)

    # An absent capability resolves to the stated fallback, for every operation,
    # and nothing raises on the way. This is the acceptance item that would be
    # vacuous if it were only asserted of the adapter for a kind of `none`, so it
    # runs over a double that implements nothing and over one that implements
    # half.
    nothing = Port(_any_example(), spec, adapter=Adapter(), stated=stated)
    fallbacks = {
        operation: nothing.invoke(operation) for operation in sorted(stated)
    }
    check(
        "an absent capability comes back as the surface's stated fallback",
        all(
            not outcome.performed and outcome.detail == stated[operation]
            for operation, outcome in fallbacks.items()
        ),
        f"got {[str(o) for o in fallbacks.values()]!r}",
    )
    # The other way an operation can be unavailable: no implementation at all,
    # rather than one that implements nothing. Both have to come back as the
    # fallback, and the first draft tested only the second.
    configured = [c for c in _loaded().values() if Port(c, spec, stated=stated).configured]
    # ⛔ Asserted here, before anything indexes the list. The guard used to sit a
    # hundred lines below the first `[0]`, so an examples directory with one kind
    # of configuration in it killed the run with an `IndexError` where the verdict
    # belongs -- dead exactly when it was needed.
    check(f"an example configures `{spec.name}`", bool(configured))
    if not configured:
        return
    # ⛔ The registry is **stated**, not taken from whatever happens to be built.
    # Two earlier shapes were both wrong: indexing the first configured example
    # turned this check -- which *invokes every operation* -- into real calls
    # against a live tracker the moment that example's kind had an adapter, and
    # filtering the examples by what is installed made the property untestable the
    # day the last adapter lands, which is a gate that reddens on the project
    # finishing. `installed={}` says *configured kind, nothing built* with no
    # dependence on either.
    uninstalled = Port(configured[0], spec, stated=stated, installed={})
    check(
        "a configured kind with no implementation resolves to no adapter",
        uninstalled.adapter is None,
    )
    check(
        "an operation with no implementation installed falls back too, and does not raise",
        all(
            not uninstalled.invoke(operation).performed
            and uninstalled.invoke(operation).detail == stated[operation]
            for operation in stated
        ),
    )
    # And the seam itself is held: a registry that *does* carry the kind answers
    # from it, so `installed={}` above is proving an absence rather than a
    # parameter nothing reads. ⛔ The operation is taken from this port's own list
    # rather than named, which is what makes this one assertion rather than one
    # per port.
    def _seam(*_args: object, **_kwargs: object) -> str:
        return "seam"

    seam = Adapter({first: _seam})
    stocked = Port(
        configured[0],
        spec,
        stated=stated,
        installed={_text(configured[0].get(spec.name)): seam},
    )
    check(
        "a stated registry carrying the kind answers from it",
        stocked.adapter is seam and stocked.invoke(first).result == "seam",
    )

    def _done(*_args: object, **_kwargs: object) -> str:
        return "done"

    half = sorted(stated)[: max(1, len(stated) // 2)]
    performed = Port(
        _any_example(),
        spec,
        adapter=Adapter({name: _done for name in half}),
        stated=stated,
    )
    check(
        "a declared capability is performed by the implementation",
        all(performed.invoke(name).performed for name in half),
    )

    # The host refusing to answer: a capability that exists and a call that did
    # not go through. ⛔ Held apart from an absence, because the two share
    # `performed: false` and a role that read a broken call as a missing feature
    # would take the fallback -- acting on a decision nobody made.
    def _unreachable(*_args: object, **_kwargs: object) -> object:
        raise HostUnavailable("`gh issue view 1` timed out after 30s")

    one = sorted(stated)[0]
    broke = Port(
        _any_example(), spec, adapter=Adapter({one: _unreachable}), stated=stated
    )
    failure = broke.invoke(one)
    check(
        "a host that does not answer comes back as an outcome, not a traceback",
        not failure.performed and failure.failed,
        f"got {str(failure)!r}",
    )
    check(
        "and names the host's own words rather than the stated fallback",
        "timed out" in failure.detail and failure.detail != stated[one],
        f"got {failure.detail!r}",
    )
    check(
        "while a genuine absence is not marked failed",
        not nothing.invoke(one).failed,
    )
    check(
        "and a host that did not answer is not marked throttled",
        not failure.throttled and failure.wait is None,
        f"got {failure.throttled!r}, {failure.wait!r}",
    )

    # The host refusing for a rate limit: a failure, and one of its own, carrying
    # the wait the refusal named. ⛔ Never *did not answer*, which tells a role to
    # call again at once.
    def _throttled(*_args: object, **_kwargs: object) -> object:
        raise HostThrottled("`gh api a-path` failed: API rate limit exceeded (HTTP 403)", 37)

    limited = Port(
        _any_example(), spec, adapter=Adapter({one: _throttled}), stated=stated
    ).invoke(one)
    limited_report = invocation_report(spec.name, one, limited)
    check(
        "a host refusing for a rate limit is failed and throttled, with the wait",
        limited_report["failed"] is True and limited_report["throttled"] is True
        and limited_report["wait"] == 37,
        f"reported {limited_report!r}",
    )
    check(
        "and its detail names the rate limit and the wait rather than *did not answer*",
        "rate limit" in limited.detail and "37 s" in limited.detail
        and "did not answer" not in limited.detail,
        f"got {limited.detail!r}",
    )

    # An operation the tracker performs on one shape of a facet and not on the
    # one this configuration states. ⛔ The fallback, as for an absence, and
    # never `failed`: the call did not break, there was nothing to do it to.
    def _not_this_shape(*_args: object, **_kwargs: object) -> object:
        raise AbsentForShape("the grouping is held in a field with no such object")

    shaped = Port(
        _any_example(), spec, adapter=Adapter({one: _not_this_shape}), stated=stated
    )
    # Caught here so a port that let it through prints a verdict, not a traceback.
    try:
        absent_here = shaped.invoke(one)
    except Exception as error:
        absent_here = None
        escaped = f"{type(error).__name__}: {error}"
    check(
        "an operation absent for this configuration's shape takes the stated "
        "fallback, with the implementation's reason",
        absent_here is not None
        and not absent_here.performed and not absent_here.failed
        and absent_here.detail.startswith(stated[one])
        and "no such object" in absent_here.detail,
        f"got {str(absent_here)!r}" if absent_here is not None else f"raised {escaped}",
    )

    # ⛔ A list-valued argument: decoded from a JSON array on the command line,
    # and text handed to it refused by name rather than iterated -- which is how
    # one label reached the host as one label per character.
    if {"set_labels", "comment"} <= set(stated):

        def _labels(number: str, labels: list[str]) -> list[object]:
            return [number, labels]

        def _comment(number: str, body: str) -> list[object]:
            return [number, body]

        listing = Port(
            _any_example(),
            spec,
            adapter=Adapter({"set_labels": _labels, "comment": _comment}),
            stated=stated,
        )
        read = listing.from_command_line("set_labels", ["5", '["role", "b"]'])
        check(
            "a list argument written as a JSON array reaches the operation as a list",
            read == ["5", ["role", "b"]]
            and listing.invoke("set_labels", *read).result == ["5", ["role", "b"]],
            f"read {read!r}",
        )
        prefix = f"{spec.prefix}.operations.set_labels"
        check(
            "⛔ text handed to an operation that takes a list is refused, not iterated",
            _refused(lambda: listing.invoke("set_labels", "5", "role")) == prefix,
            f"refused on {_refused(lambda: listing.invoke('set_labels', '5', 'role'))!r}",
        )
        check(
            "and from the command line a list that is not a JSON array is refused",
            all(
                _refused(lambda: listing.from_command_line("set_labels", ["5", value]))
                == prefix
                for value in ("role", '"role"', "[1]", '{"a": 1}')
            ),
        )
        try:
            listing.invoke("set_labels", "5", "role")
            said = ""
        except ConfigError as error:
            said = str(error)
        check(
            "and the refusal names the parameter and how a list is written",
            "`labels`" in said and "JSON array" in said,
            said,
        )
        check(
            "an operation taking text receives exactly what was written",
            listing.from_command_line("comment", ["5", '["x"]']) == ["5", '["x"]']
            and listing.invoke("comment", "5", '["x"]').result == ["5", '["x"]'],
        )

    def _template(p: object) -> None:
        return None

    template = inspect.signature(_template).parameters["p"]

    def _annotated(annotation: object) -> inspect.Parameter:
        return template.replace(annotation=annotation)

    read_as: dict[object, bool] = {
        annotation: _takes_a_list(_annotated(annotation))
        for annotation in (
            "list[str]", "None | list[str]", "Optional[list[str]]", list,
            "str", "dict | int | str", "listing", template.empty,
        )
    }
    check(
        "a list annotation is read as one in whichever position a union names it",
        [annotation for annotation, taken in read_as.items() if taken]
        == ["list[str]", "None | list[str]", "Optional[list[str]]", list],
        f"read {read_as!r}",
    )

    # ⛔ And the implementations this port installs are read the same way: an
    # annotation the reader did not recognise would send text on to be iterated.
    for kind, implementation in sorted(load_adapters(spec).items()):
        for name in ("set_labels", "create_item"):
            if not implementation.implements(name):
                continue
            performs = implementation.operations[name]
            if not callable(performs):
                raise TypeError(f"{performs!r} is not a callable object")
            parameters = inspect.signature(performs).parameters
            check(
                f"`{kind}`'s `{name}` is read as taking its labels as a list",
                "labels" in parameters and _takes_a_list(parameters["labels"]),
                f"its parameters are {list(parameters)!r}",
            )
    # ⛔ The parameter `_filing_grouping` reads is one some installed create takes, so
    # renaming it in an implementation reddens here rather than turning the refusal off.
    # No kind is named: this file names nothing behind the port.
    filing_creates = [
        filer
        for _, implementation in sorted(load_adapters(spec).items())
        if callable(filer := implementation.operations.get("create_item"))
    ]
    if filing_creates:
        # Only a port whose implementations file anything has a create to read.
        check(
            f"some installed `create_item` takes `{FILED_INTO}`, which the filing reading "
            "keys on",
            any(FILED_INTO in inspect.signature(filer).parameters for filer in filing_creates),
            "no installed create takes it",
        )

    def filing_create(
        title: str, body: str, labels: list[str] | None = None, *,
        grouping_value: str | None = None,
    ) -> None:
        return None

    def filing_create_bare(title: str, body: str, labels: list[str] | None = None) -> None:
        return None

    filing_milestone_only: dict[str, config.Block] = {"release": {"carrier": "native_milestone"}}
    filing_beside: dict[str, config.Block] = {
        "release": {"carrier": "native_milestone"}, "sprint": {"carrier": "field"},
    }
    filing_elsewhere: dict[str, config.Block] = {"sprint": {"carrier": "field"}}
    for filing_label, filing_readings, filing_value, filing_wanted in (
        ("a filing naming no milestone, every grouping one, is refused",
         filing_grouping(filing_milestone_only, filing_create), None, True),
        ("a filing naming its milestone is admitted",
         filing_grouping(filing_milestone_only, filing_create), "0.2.0", False),
        ("a filing naming none beside another grouping is admitted",
         filing_grouping(filing_beside, filing_create), None, False),
        ("a milestone named beside another grouping is admitted",
         filing_grouping(filing_beside, filing_create), "0.2.0", False),
        ("a filing naming none with no milestone grouping is admitted",
         filing_grouping(filing_elsewhere, filing_create), None, False),
        ("a milestone named with no milestone grouping is refused",
         filing_grouping(filing_elsewhere, filing_create), "0.2.0", True),
        ("a filing naming none where the create takes no value is admitted",
         filing_grouping(filing_milestone_only, filing_create_bare), None, False),
        ("a milestone named where the create takes no value is refused",
         filing_grouping(filing_milestone_only, filing_create_bare), "0.2.0", True),
        ("a filing naming none with no grouping carried is admitted",
         filing_grouping({}, filing_create), None, False),
    ):
        filing_answer = filing_grouping_refusal(*filing_readings, filing_value)
        check(
            filing_label, (filing_answer is not None) == filing_wanted,
            f"read {filing_readings!r}: {filing_answer!r}",
        )
    # The capability is still declared: a failure is not an absence, so the query
    # must keep answering yes. Reading it the other way would have a role give up
    # on an operation its tracker has because one call timed out.
    check(
        "and the capability still reads as present after a failure",
        broke.implements(one),
    )
    check(
        "the capability query answers from the implementation, not a configuration",
        all(performed.implements(name) for name in half)
        and not any(performed.implements(n) for n in stated if n not in half),
    )
    check(
        "an operation the surface does not state is refused, naming it",
        _refused(lambda: nothing.invoke("telepathy"))
        == f"{spec.prefix}.operations.telepathy",
        f"reported {_refused(lambda: nothing.invoke('telepathy'))!r}",
    )
    check(
        "an adapter implementing an unstated operation is refused, naming it",
        _refused(
            lambda: Port(
                _any_example(),
                spec,
                adapter=Adapter({"telepathy": lambda: None}),
                stated=stated,
            )
        )
        == f"{spec.prefix}.operations.telepathy",
    )

    # The adapter for a kind that addresses nothing: every operation unavailable,
    # and nothing reading as a fault. ⛔ The kind is **written into** a fixture
    # rather than looked for among the examples, for the reason `installed={}`
    # above is stated: a port whose `none` no example happens to carry would leave
    # this -- the contract's own acceptance item -- asserted by nothing.
    unconfigured = Port(_set(_any_example(), spec.name, NONE), spec, stated=stated)
    check(
        "a kind of `none` gets an adapter rather than nothing",
        unconfigured.adapter is UNCONFIGURED,
    )
    check(
        "against it every operation is unavailable",
        not any(unconfigured.implements(operation) for operation in stated),
    )
    none_lines = unconfigured.report()
    check(
        "and it reports a configuration rather than a broken install",
        len(none_lines) == len(stated) + 1 and f"{spec.name}: {NONE}" in none_lines[0],
        f"reported {none_lines!r}",
    )

    # A configured kind with no implementation installed: the same unavailability,
    # reported as the different fact it is.
    # ⛔ `installed={}` again, for the same reason as above: the two reports have
    # to read apart permanently, and that property must not stop being provable
    # the day every kind the surface states has an implementation.
    check(
        "a kind whose implementation is not installed reports that, not a configured none",
        uninstalled.adapter is None
        and _text(uninstalled.kind) in uninstalled.report()[0]
        and uninstalled.report()[0] != none_lines[0],
        f"reported {uninstalled.report()[:1]!r}",
    )

    # ⛔ And the **word** each of those three states comes back as, which is the
    # one thing in this contract a consumer outside this file matches on. ⚠️ Held
    # because its absence was paid for: renaming one of them in `to_dict` left the
    # readiness script's three-way lookup raising `KeyError` for every
    # configuration with no tracker, and no assertion anywhere called `to_dict` at
    # all. ⛔ The set is held closed as well as each member named -- a fourth state
    # added here is a consumer's lookup table silently missing a key.
    states = {
        STATE_UNCONFIGURED: unconfigured,
        STATE_ABSENT: uninstalled,
        STATE_REGISTERED: stocked,
    }
    for word, described_port in states.items():
        described = described_port.to_dict()
        check(
            f"`to_dict` reports the `{word}` state as exactly that word",
            described["adapter"] == word,
            f"reported {described['adapter']!r}",
        )
    check(
        "and those are the only states it has, so a consumer's lookup is complete",
        set(states) == set(ADAPTER_STATES),
        f"this module names {sorted(ADAPTER_STATES)!r}",
    )

    # What performing an operation comes back as. ⛔ Asserted over the report
    # builder rather than by running the command, because invoking an operation
    # for real is a write against whatever this project configures -- a tracker,
    # or somebody's timesheet. ⚠️ A port whose operations no role can reach is a
    # contract nobody can keep, which is why that path exists at all; it shipped
    # with nothing holding its shape, which is how the state words above shipped
    # wrong one field over.
    def _answers_none(*_args: object, **_kwargs: object) -> None:
        return None

    done = Port(
        _any_example(), spec, adapter=Adapter({first: _answers_none}), stated=stated
    ).invoke(first)
    reported = invocation_report(spec.name, first, done)
    check(
        "an operation that answers `None` still reports as performed",
        reported["performed"] and reported["result"] is None,
        f"reported {reported!r}",
    )
    refusal = refusal_report(
        spec.name, "telepathy", ConfigError(f"{spec.prefix}.operations.telepathy", "x")
    )
    check(
        "a refusal reports in the same shape an outcome does, plus the key",
        set(refusal) == set(reported) | {"key"}
        and refusal["refused"]
        and not refusal["performed"],
        f"reported {sorted(refusal)!r} against {sorted(reported)!r}",
    )

    # § 4.2's refusal, which is the one guard above a capability: the procedure
    # asks for a role and is told whose state it is. ⚠️ The role words are taken
    # from the surface's own `role` set rather than written here -- the writers
    # were derived from the start and the roles were not, which left three
    # status words copied into this file with nothing holding them to § 4.2.
    #
    # ⛔ Guarded by the **operation** rather than by the port's name: the status
    # machinery hangs off `set_state`, so a port whose list does not carry it has
    # no advance to refuse. A branch on which port this is would be the thing § 26
    # says this contract must not grow.
    if "set_state" not in stated:
        return
    roles = config.facts_for("role")
    check("the surface states the `role` set this suite advances to", bool(roles))
    a_role, another_role = (roles + roles)[0], (roles + roles)[1]
    for writer in [w for w in config.facts_for("writer") if w != PROCEDURE]:
        configuration = _with_statuses(
            [{"name": "a status", "role": a_role, "writer": writer}]
        )
        outcome = Port(
            configuration, spec, adapter=Adapter(), stated=stated
        ).advance_to(a_role)
        check(
            f"an advance to a status written by `{writer}` is refused, naming the writer",
            outcome.refused and outcome.writer == writer and writer in outcome.detail,
            f"got {str(outcome)!r}",
        )
        if writer == NEVER:
            # § 4.2's strictest case: the procedure writes nothing *and
            # reports*. The generic refusal hands the move to "that writer to
            # make", which for `never` names a writer that does not exist --
            # measured on a shipped example, where three of four statuses carry
            # it.
            check(
                f"the `{NEVER}` refusal hands the move to nobody",
                "writer to make" not in outcome.detail
                and "no other writer" in outcome.detail,
                f"got {str(outcome)!r}",
            )

    # ⛔ The double **returns what it was handed**, rather than a constant. A
    # fixture of `lambda *a, **k: "moved"` swallowed the resolved status word, so
    # the hand-off below could be deleted and this suite stayed green -- the one
    # defect building the first adapter against this method found, held by
    # nothing. What is asserted is the word the configuration mapped, not that a
    # call happened.
    through = Port(
        _with_statuses([{"name": "a status", "role": a_role, "writer": PROCEDURE}]),
        spec,
        adapter=Adapter({"set_state": _echo_status}),
        stated=stated,
    )
    advanced = through.advance_to(a_role)
    check(
        "an advance the procedure may write goes through the capability",
        advanced.performed and not advanced.refused,
        f"got {str(advanced)!r}",
    )
    check(
        "and the implementation is handed the status word the role resolved to",
        advanced.result == "a status",
        f"the implementation received {advanced.result!r}, not the mapped word",
    )
    # The role name is never what arrives: a double that got `a_role` would pass
    # the check above if the two ever coincided, and they must not.
    check(
        "and never the role name in its place",
        advanced.result != a_role,
        f"received the role `{a_role}` where its status word belongs",
    )
    if "read_item" in stated:
        _hold_by_type(check, spec, stated)

    # § 4.2's writer carried on the ask, in both directions and on both sides.
    # ⛔ The green arm is the one no refusal above reaches: a status a project
    # reserves for the deploy is **writable** by the role that asks as the
    # deploy, and without this arm the whole parameter could be deleted with the
    # refusals still red and this suite still green.
    def _asking(writer: str, as_writer: str) -> Outcome:
        return Port(
            _with_statuses([{"name": "a status", "role": a_role, "writer": writer}]),
            spec,
            adapter=Adapter(
                {"set_state": _echo_status}
            ),
            stated=stated,
        ).advance_to(a_role, as_writer=as_writer)

    # ⛔ Every member of the askable set, derived from the set rather than
    # written out: a word added to it would otherwise be refused by nothing in
    # the refusing loop below — which is derived as the complement — and asserted
    # by nothing here, so it would be askable with no arm on either side.
    for askable in ASKABLE_AS:
        allowed = _asking(askable, askable)
        check(
            f"an ask made as `{askable}` reaches the status that writer writes",
            allowed.performed and not allowed.refused,
            f"got {str(allowed)!r}",
        )
    as_the_deploy = _asking(DEPLOY, DEPLOY)
    check(
        f"a status written by `{DEPLOY}` is advanced by the role asking as it",
        as_the_deploy.performed and not as_the_deploy.refused,
        f"got {str(as_the_deploy)!r}",
    )
    check(
        "and the implementation is handed the mapped word on that route too",
        as_the_deploy.result == "a status",
        f"the implementation received {as_the_deploy.result!r}",
    )
    # ⛔ Both wrong pairings, because one of them alone would pass a guard that
    # simply stopped reading the writer: the procedure asking for the deploy's
    # status, and the deploy asking for the procedure's.
    for writer, asker in ((DEPLOY, PROCEDURE), (PROCEDURE, DEPLOY)):
        wrong = _asking(writer, asker)
        check(
            f"a status written by `{writer}` is refused an ask made as `{asker}`",
            wrong.refused and wrong.writer == writer and writer in wrong.detail,
            f"got {str(wrong)!r}",
        )
    # § 4.2's classed form. ⛔ Both writers are askable, so what separates the arms
    # is the item's class alone.
    def _classed_ask(
        paths: list[str], as_writer: str, *writers: config.Value, empty: bool = False
    ) -> Outcome:
        return Port(
            _with_statuses(
                [{"name": "a status", "role": a_role, "writers": list(writers)}]
            ),
            spec,
            adapter=Adapter(
                {"set_state": _echo_status}
            ),
            stated=stated,
        ).advance_to(a_role, as_writer=as_writer, paths=paths, empty_change=empty)

    built: config.Block = {"writer": PROCEDURE, "paths": ["ci/*"]}
    shipped: config.Block = {"writer": DEPLOY, "paths": ["app/*"]}
    the_rest: config.Block = {"writer": DEPLOY, "rest": True}
    for label, paths, writers, belongs_to in (
        ("in one class", ["ci/a"], (built, shipped), PROCEDURE),
        ("in the other class", ["app/a"], (built, shipped), DEPLOY),
        ("in the remainder", ["app/a"], (built, the_rest), DEPLOY),
        ("split between a class and the rest", ["ci/a", "app/a"],
         (built, the_rest), DEPLOY),
        ("wholly in a class stated beside the rest", ["ci/a", "ci/a"],
         (built, the_rest), PROCEDURE),
    ):
        for asker in ASKABLE_AS:
            classed = _classed_ask(paths, asker, *writers)
            check(
                f"an item {label}, asked for as `{asker}`, is moved by `{belongs_to}` alone",
                classed.performed and classed.result == "a status"
                if asker == belongs_to
                else classed.refused and classed.writer == belongs_to,
                f"got {str(classed)!r}",
            )
    in_app: config.Block = {"writer": DEPLOY, "paths": ["*/app"]}
    for label, paths, writers, says in (
        ("in no class", ["other/a"], (built, shipped), "'other/a'"),
        ("split between two classes", ["ci/a", "app/a"], (built, shipped), "no class"),
        ("in two classes", ["ci/app"],
         (built, in_app), "each of"),
        ("whose paths were not handed over", [], (built, the_rest), "unread"),
    ):
        for asker in ASKABLE_AS:
            classed = _classed_ask(paths, asker, *writers)
            check(
                f"an item {label} is refused an ask made as `{asker}`, and the reason named",
                classed.refused
                and not classed.performed
                and classed.writer is None
                and classed.to_role == a_role
                and says in classed.detail,
                f"got {str(classed)!r}",
            )
    # § 4 → An item answered with no change. ⛔ The stated-empty ask and the
    # unread one both hand over no path, so what separates them is the statement.
    answered: config.Block = {"writer": PROCEDURE, "empty": True}
    for asker in ASKABLE_AS:
        stated_empty = _classed_ask([], asker, shipped, answered, empty=True)
        check(
            f"an item stated answered with no change, asked for as `{asker}`, is "
            f"moved by the `empty` class's `{PROCEDURE}` alone",
            stated_empty.performed and stated_empty.result == "a status"
            if asker == PROCEDURE
            else stated_empty.refused and stated_empty.writer == PROCEDURE,
            f"got {str(stated_empty)!r}",
        )
        unread_ask = _classed_ask([], asker, shipped, answered)
        check(
            f"an ask as `{asker}` handing no path and stating no empty change is "
            "refused as unread, the `empty` class notwithstanding",
            unread_ask.refused and unread_ask.writer is None
            and "no changed path was handed over, so its class is unread"
            in unread_ask.detail,
            f"got {str(unread_ask)!r}",
        )
        no_class = _classed_ask([], asker, built, the_rest, empty=True)
        check(
            f"a stated-empty ask as `{asker}` on a status with no `empty` class is "
            "refused naming the status, and `rest` does not answer it",
            no_class.refused and no_class.writer is None
            and "`a status`" in no_class.detail and "empty: true" in no_class.detail,
            f"got {str(no_class)!r}",
        )
    both_ways = _refused(lambda: _classed_ask(["ci/a"], PROCEDURE, built, answered,
                                              empty=True))
    check(
        "an ask stating an empty change and a path is refused as two descriptions",
        both_ways == f"statuses.{config.STATUS_WRITERS}",
        f"reported {both_ways!r}",
    )

    def _closing(implemented: dict[str, object], empty: bool) -> Outcome:
        return Port(
            _with_statuses([{"name": "done", "role": TERMINAL_ROLE,
                             "writers": [shipped, answered]}]),
            spec, adapter=Adapter(implemented), stated=stated,
        ).advance_to(TERMINAL_ROLE, 7, as_writer=PROCEDURE, empty_change=empty)

    closes: list[object] = []

    def _close_recorded(number: object) -> None:
        closes.append(number)

    closed = _closing({"set_state": _echo_status, CLOSE_ITEM: _close_recorded}, True)
    check(
        "a stated-empty move to `terminal` also closes the item, and says so",
        closed.performed and closed.closed is True and closes == [7]
        and invocation_report(spec.name, "set_state", closed)["closed"] is True,
        f"got {str(closed)!r}, closed {closes!r}",
    )
    status_closes = _closing({"set_state": _echo_status}, True)
    check(
        "where the tracker keeps no closed state apart from its status, the move "
        "is the close: nothing is reported open, and the fallback is named",
        status_closes.performed and status_closes.closed is None
        and f"`{CLOSE_ITEM}`:" in status_closes.detail,
        f"got {str(status_closes)!r}",
    )
    for acts_on_a_change in config.CHANGE_WRITERS:
        single = Port(
            _with_statuses([{"name": "done", "role": TERMINAL_ROLE,
                             "writer": acts_on_a_change}]),
            spec, adapter=Adapter({"set_state": _echo_status}), stated=stated,
        ).advance_to(TERMINAL_ROLE, 7, as_writer=PROCEDURE, empty_change=True)
        check(
            f"a stated-empty ask on a status written by `{acts_on_a_change}` alone is "
            "refused naming the status, never reported for that writer",
            single.refused and single.writer is None and "`done`" in single.detail
            and "empty: true" in single.detail,
            f"got {str(single)!r}",
        )
    closed_on_a_change: list[object] = []

    def _close_on_a_change(number: object) -> None:
        closed_on_a_change.append(number)

    through_a_change = Port(
        _with_statuses([{"name": "done", "role": TERMINAL_ROLE,
                         "writers": [{"writer": PROCEDURE, "paths": ["ci/*"]}, answered
                                     | {"writer": "orderer"}]}]),
        spec,
        adapter=Adapter({"set_state": _echo_status, CLOSE_ITEM: _close_on_a_change}),
        stated=stated,
    ).advance_to(TERMINAL_ROLE, 7, as_writer=PROCEDURE, paths=["ci/a"])
    check(
        "an item whose change has paths is moved as before, and nothing closes it here",
        through_a_change.performed and through_a_change.closed is None
        and closed_on_a_change == [],
        f"got {str(through_a_change)!r}, closed {closed_on_a_change!r}",
    )
    for asker in [w for w in config.facts_for("writer") if w not in ASKABLE_AS]:
        classed = _classed_ask(
            ["ci/a"], asker, {"writer": asker, "paths": ["ci/*"]}, the_rest
        )
        check(
            f"a classed status refuses an ask made as `{asker}`, as a claim to be it",
            classed.refused and "claiming to be somebody" in classed.detail,
            f"got {str(classed)!r}",
        )
        # ⛔ And on an item in no class, where a class read first would answer the
        # claim with which paths it lacks.
        classed = _classed_ask(
            [], asker, {"writer": asker, "paths": ["ci/*"]}, the_rest
        )
        check(
            f"and refuses the ask made as `{asker}` as a claim before any class is read",
            classed.refused and "claiming to be somebody" in classed.detail,
            f"got {str(classed)!r}",
        )
    refused_as: object
    for bad in ("../ci/a", "/ci/a", "  ", "ci/../app/a", "./ci/a"):
        try:
            refused_as = _classed_ask([bad], PROCEDURE, built, the_rest)
        except ConfigError as error:
            refused_as = error.key
        check(
            f"a changed path written {bad!r} is refused rather than classed",
            refused_as == f"statuses.{config.STATUS_WRITERS}",
            f"got {str(refused_as)!r}",
        )
    unread = _with_statuses([{"name": "a status", "role": a_role, "writer": PROCEDURE}])
    same = Port(
        unread, spec, adapter=Adapter({"set_state": _keywords}),
        stated=stated,
    ).advance_to(a_role, paths=["anything"])
    check(
        "a status with one writer reads no path and hands none on",
        same.performed and same.result == ["status"],
        f"got {str(same)!r}",
    )
    # ⛔ And `never` is refused whatever a caller claims to be, which is the arm
    # a parameter like this invites getting wrong: it is the writer that is not a
    # party, so there is nobody for a caller to claim to be.
    for asker in ASKABLE_AS:
        claimed = _asking(NEVER, asker)
        check(
            f"a `{NEVER}` status stays refused an ask made as `{asker}`",
            claimed.refused and "no other writer" in claimed.detail,
            f"got {str(claimed)!r}",
        )
    # ⛔ The askable set itself, in both directions — and the refusing direction
    # is what keeps the parameter from inverting the guard: a caller naming a
    # status's own writer would otherwise write that party's status, which is the
    # one thing § 4.2's writer exists to stop. ⚠️ Planted on the status whose
    # writer **matches** what the caller claims, because that is the pairing a
    # guard reading the configuration first would let through.
    for asker in [w for w in config.facts_for("writer") if w not in ASKABLE_AS]:
        claiming = _asking(asker, asker)
        check(
            f"an ask made as `{asker}` is refused whatever the status says",
            claiming.refused
            and not claiming.performed
            and asker in claiming.detail
            and "may ask as" in claiming.detail,
            f"got {str(claiming)!r}",
        )
    # ⛔ The forward direction carries the role as a field too, on every answer it
    # gives. ⚠️ Asserted on the **report** and over all three answers, because the
    # way this fails is one direction being given the fields while the other keeps
    # the role in its prose -- measured exactly that way on § 32's own change.
    for label, outcome in (
        ("a performed advance", advanced),
        (
            "an advance refused by its writer",
            Port(
                _with_statuses([{"name": "a status", "role": a_role, "writer": NEVER}]),
                spec,
                adapter=Adapter(),
                stated=stated,
            ).advance_to(a_role),
        ),
        (
            "an advance to a role no status maps",
            Port(_with_statuses([]), spec, adapter=Adapter(), stated=stated).advance_to(
                another_role
            ),
        ),
    ):
        asked = another_role if "no status maps" in label else a_role
        reported = invocation_report(spec.name, "set_state", outcome)
        check(
            f"{label} reports the role it was about as a field",
            reported["to_role"] == asked,
            f"reported to_role={reported['to_role']!r}, wanted {asked!r}",
        )
    twice = _with_statuses(
        [
            {"name": "one word", "role": a_role, "writer": PROCEDURE},
            {"name": "another", "role": a_role, "writer": PROCEDURE},
        ]
    )
    ambiguous = _refused(
        lambda: Port(twice, spec, adapter=Adapter(), stated=stated).advance_to(a_role)
    )
    check(
        "a role mapped to two status words is refused, naming the key",
        ambiguous == "statuses",
        f"reported {ambiguous!r}",
    )
    unmapped = Port(
        _with_statuses([]), spec, adapter=Adapter(), stated=stated
    ).advance_to(another_role)
    check(
        "an advance to a role no status maps is reported, not refused and not raised",
        not unmapped.performed and not unmapped.refused and another_role in unmapped.detail,
        f"got {str(unmapped)!r}",
    )

    # § 32's step backwards, asked for as one. ⚠️ The trigger words are the
    # surface's own, for the reason the role words above are: a literal here is a
    # vocabulary this file would be allowed to disagree with.
    triggers = config.facts_for(f"{REVERSALS}.trigger")
    check(
        f"the surface states the `{REVERSALS}.trigger` set this suite reverts on",
        bool(triggers),
        f"states {triggers!r}",
    )
    a_trigger, another_trigger = (triggers + triggers)[0], (triggers + triggers)[1]
    a_status: config.Block = {"name": "a status", "role": a_role, "writer": PROCEDURE}
    # ⛔ The first arm, and the one the facet exists for: a project that rules no
    # reverse edge refuses the ask rather than performing it. A `set_state` double
    # that answers is what makes this falsifiable -- if the refusal were dropped,
    # the move would go through and the result would be the status word.
    answering = Adapter({"set_state": _echo_status})
    unruled = Port(
        _with_reversals([a_status], []), spec, adapter=answering, stated=stated
    ).revert_to(a_trigger)
    check(
        "a step backwards no reverse edge rules is refused, naming the key",
        unruled.refused
        and not unruled.performed
        and REVERSALS in unruled.detail
        and unruled.trigger == a_trigger,
        f"got {str(unruled)!r}",
    )
    check(
        "and the refusal names no writer, there being no edge to have one",
        unruled.writer is None,
        f"named `{unruled.writer}`",
    )
    # ⛔ The entry's writer and not the target status's, which is the one place
    # the two directions differ: the status below is one the procedure may write,
    # so a reverse move reading *its* writer would go through.
    for writer in [w for w in config.facts_for("writer") if w != PROCEDURE]:
        outcome = Port(
            _with_reversals(
                [a_status],
                [{"trigger": a_trigger, "to_role": a_role, "writer": writer}],
            ),
            spec,
            adapter=answering,
            stated=stated,
        ).revert_to(a_trigger)
        check(
            f"a step backwards written by `{writer}` is refused, naming the writer",
            outcome.refused
            and not outcome.performed
            and outcome.writer == writer
            and writer in outcome.detail
            and outcome.to_role == a_role,
            f"got {str(outcome)!r}",
        )
        if writer == NEVER:
            check(
                f"and the `{NEVER}` arm hands the step back to nobody here too",
                "writer to make" not in outcome.detail
                and "no other writer" in outcome.detail,
                f"got {str(outcome)!r}",
            )
    # ⛔ The ask's own writer reaches this direction too, which is § 32's rule
    # that the reverse is checked **exactly** as the forward one is — and without
    # this arm the parameter could be deleted from `revert_to` alone with every
    # refusal above still red.
    reversed_by_the_deploy = Port(
        _with_reversals(
            [a_status],
            [{"trigger": a_trigger, "to_role": a_role, "writer": DEPLOY}],
        ),
        spec,
        adapter=answering,
        stated=stated,
    ).revert_to(a_trigger, as_writer=DEPLOY)
    check(
        f"a step backwards written by `{DEPLOY}` goes through for that asker",
        reversed_by_the_deploy.performed and not reversed_by_the_deploy.refused,
        f"got {str(reversed_by_the_deploy)!r}",
    )
    reverting = Port(
        _with_reversals(
            [a_status],
            [{"trigger": a_trigger, "to_role": a_role, "writer": PROCEDURE}],
        ),
        spec,
        adapter=answering,
        stated=stated,
    )
    stepped = reverting.revert_to(a_trigger)
    check(
        "a step backwards the procedure may write goes through the capability",
        stepped.performed and not stepped.refused,
        f"got {str(stepped)!r}",
    )
    check(
        "and the implementation is handed the status word, through one resolver",
        stepped.result == "a status" and stepped.result != a_role,
        f"the implementation received {stepped.result!r}",
    )
    check(
        "and the outcome carries the trigger and the role as fields, not as prose",
        stepped.trigger == a_trigger and stepped.to_role == a_role,
        f"carries trigger={stepped.trigger!r} to_role={stepped.to_role!r}",
    )
    # ⛔ The configuration is read on every call and never resolved once -- which
    # is § 1's rule that the reader is the one answer and not § 32's about an
    # item's role, a distinction worth keeping because the two are easy to
    # conflate here. A port that cached the edge would answer the second ask from
    # the first ask's configuration, so the fixture is **edited between two calls
    # on one port** and the second answer has to follow the edit. ⚠️ A suite that
    # built a second `Port` would pass with the cache in place, which is why this
    # reuses the instance above.
    reverting.config.data[REVERSALS] = [
        {"trigger": a_trigger, "to_role": a_role, "writer": NEVER}
    ]
    again = reverting.revert_to(a_trigger)
    check(
        "the same port asked twice reads the configuration again, not a cached edge",
        again.refused and again.writer == NEVER,
        f"answered {str(again)!r} after the edge was rewritten under it",
    )
    twice_ruled = _refused(
        lambda: Port(
            _with_reversals(
                [a_status],
                [
                    {"trigger": a_trigger, "to_role": a_role, "writer": PROCEDURE},
                    {"trigger": a_trigger, "to_role": a_role, "writer": NEVER},
                ],
            ),
            spec,
            adapter=Adapter(),
            stated=stated,
        ).revert_to(a_trigger)
    )
    check(
        "one trigger ruled twice is refused, naming the key",
        twice_ruled == REVERSALS,
        f"reported {twice_ruled!r}",
    )
    nowhere = Port(
        _with_reversals(
            [],
            [{"trigger": another_trigger, "to_role": another_role, "writer": PROCEDURE}],
        ),
        spec,
        adapter=answering,
        stated=stated,
    ).revert_to(another_trigger)
    check(
        "a reverse edge to a role no status maps is reported, not performed",
        not nowhere.performed
        and not nowhere.refused
        and another_role in nowhere.detail,
        f"got {str(nowhere)!r}",
    )
    # ⛔ Only the role moves. § 32 states a reverse move does not rewrite the
    # item's own text, and the way that fails is a convenience: a reversal that
    # left a note saying why would make itself a second author of the item. The
    # double below implements the operations that would do it, so the assertion
    # is that they were never reached rather than that they were absent.
    touched: list[str] = []

    def _noting(name: str) -> object:
        def operation(*args: object, **kwargs: object) -> object:
            touched.append(name)
            return kwargs.get("status", name)

        return operation

    writes: dict[str, object] = {
        operation: _noting(operation)
        for operation in ("set_state", "comment", "set_labels")
        if operation in stated
    }
    writing = Adapter(writes)
    # ⛔ The double has to implement something besides the move, or the assertion
    # below degrades from *they were never reached* to *they were absent* -- the
    # `if operation in stated` filter is required, `Adapter` refusing an
    # operation the surface does not state, and it is also what would quietly
    # empty this fixture if either of the other two left § 3's table.
    check(
        "the double implements an item-writing operation besides the move itself",
        len(writes) > 1,
        f"implements only {sorted(writes)!r}, so nothing could have been reached",
    )
    only_the_role = Port(
        _with_reversals(
            [a_status],
            [{"trigger": a_trigger, "to_role": a_role, "writer": PROCEDURE}],
        ),
        spec,
        adapter=writing,
        stated=stated,
    ).revert_to(a_trigger)
    check(
        "a step backwards writes the state and nothing else on the item",
        only_the_role.performed and touched == ["set_state"],
        f"the implementation was asked for {touched!r}",
    )
    # ⛔ The fields reach the shape a role actually reads, which is the half the
    # `Outcome` docstring promises and the half that went missing: a role handed
    # only `detail` has to parse the sentence that docstring forbids parsing.
    # ⚠️ Asserted on the report rather than on the outcome, the outcome's own
    # fields being asserted three arms up.
    stepped_report = invocation_report(spec.name, "set_state", stepped)
    check(
        "and a role reads the trigger and the role off the report, not out of the prose",
        stepped_report["trigger"] == a_trigger and stepped_report["to_role"] == a_role,
        f"reported {stepped_report!r}",
    )
    refused_report = invocation_report(
        spec.name,
        "set_state",
        Port(
            _with_reversals(
                [a_status],
                [{"trigger": a_trigger, "to_role": a_role, "writer": NEVER}],
            ),
            spec,
            adapter=answering,
            stated=stated,
        ).revert_to(a_trigger),
    )
    check(
        "and reads the refusing writer off it too, which § 4.2 says the refusal names",
        refused_report["writer"] == NEVER and refused_report["trigger"] == a_trigger,
        f"reported {refused_report!r}",
    )
    # ⛔ The operation is named before anything is resolved, in both directions,
    # and ⚠️ **the fixture has to take a path that never reaches `invoke`** --
    # which is the whole subtlety and cost one no-op plant to find. `invoke`
    # names the operation itself, so a configuration the procedure may write
    # raises from there whether or not these methods name it first, and an arm built
    # on one passes with the early call deleted. What the early call actually
    # buys is the **returning** paths: a refusal or a report is an `Outcome`
    # naming `set_state`, and without the call a role is handed one about an
    # operation the surface has renamed away.
    without = {
        operation: fallback
        for operation, fallback in stated.items()
        if operation != "set_state"
    }
    # ⚠️ The adapter implements nothing, and it has to: `Port` holds an adapter to
    # the stated list as it is built, so one implementing an operation this
    # fixture has removed is refused before either method is reached.
    # ⛔ Both lists empty, so **every** ask takes a returning path whatever the
    # surface's vocabularies hold: no entry rules any trigger and no status maps
    # any role. ⚠️ Written this way rather than with a second trigger and a
    # second role, which is the shape it had first: those come off the surface's
    # own sets by index, so a surface that ever stated one trigger or one role
    # would hand this fixture the same word twice, the ask would reach `invoke`
    # after all, and the arm would go quietly back to asserting nothing.
    renamed = Port(
        _with_reversals([], []),
        spec,
        adapter=Adapter(),
        stated=without,
    )
    for direction, argument in (("revert_to", a_trigger), ("advance_to", a_role)):
        gone = _refused(
            lambda: renamed.revert_to(argument)
            if direction == "revert_to"
            else renamed.advance_to(argument)
        )
        check(
            f"`{direction}` names the operation before it reports anything, and stops without it",
            gone == f"{spec.prefix}.operations.set_state",
            f"reported {gone!r}",
        )
    # ⚠️ The two directions over one configuration, which is what *behaves
    # exactly as it did* has to mean: the reverse edge above is ruled, and the
    # advance is unchanged by its being there.
    both = Port(
        _with_reversals(
            [a_status],
            [{"trigger": a_trigger, "to_role": a_role, "writer": NEVER}],
        ),
        spec,
        adapter=answering,
        stated=stated,
    )
    check(
        "an advance is unaffected by a reverse edge being ruled beside it",
        both.advance_to(a_role).performed,
        f"got {str(both.advance_to(a_role))!r}",
    )

    # § 33's publishing half: the grouping marked, and the bar its items are held
    # to. ⚠️ Every word here comes off the surface's own sets for the reason the
    # two blocks above take theirs there.
    a_grouping = "a-grouping"
    def _marks(*_args: object, **kwargs: object) -> object:
        return _record(kwargs.get("grouping") or {}).get("name")

    def _marked(*_args: object, **_kwargs: object) -> str:
        return "marked"

    marking = Adapter({MARK_RELEASED: _marks})
    # ⛔ The writer read is § 4.8's `closed_by` and never the status's, and this is
    # the arm that proves it: the status below is one the deploy may write, so a
    # close reading *its* writer would go through every refusal in this loop.
    for writer in [w for w in config.facts_for("writer") if w != DEPLOY]:
        outcome = Port(
            _with_grouping(
                [{"name": "a status", "role": a_role, "writer": DEPLOY}],
                {a_grouping: {CLOSED_BY: writer}},
            ),
            spec,
            adapter=marking,
            stated=stated,
        ).mark_released(a_grouping, as_writer=DEPLOY)
        check(
            f"a grouping closed by `{writer}` is refused, naming the writer",
            outcome.refused
            and not outcome.performed
            and outcome.writer == writer
            and writer in outcome.detail
            and outcome.grouping == a_grouping,
            f"got {str(outcome)!r}",
        )
        check(
            f"and the refusal is reported against `{MARK_RELEASED}`, not the status write",
            outcome.operation == MARK_RELEASED,
            f"reported against {outcome.operation!r}",
        )
        if writer == NEVER:
            check(
                f"and the `{NEVER}` arm hands the close to nobody",
                "writer to make" not in outcome.detail
                and "no other writer" in outcome.detail,
                f"got {str(outcome)!r}",
            )
    # ⛔ The two writers honoured **independently**, which is the whole reason this
    # is an operation of its own: a release may be marked by hand while its
    # items advance programmatically, in the same pass. ⚠️ A single arm asserting
    # both halves, because the failure is them sharing an answer -- a port reading
    # one writer for both would be green on either half alone.
    split = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            {a_grouping: {CLOSED_BY: NEVER}},
        ),
        spec,
        adapter=Adapter(
            {
                MARK_RELEASED: _marked,
                "set_state": _echo_status,
            }
        ),
        stated=stated,
    )
    closed = split.mark_released(a_grouping, as_writer=DEPLOY)
    advanced = split.advance_to(a_role, as_writer=DEPLOY)
    check(
        "a grouping nobody may close beside items the deploy may advance: the close "
        "refuses and the advance goes through",
        closed.refused
        and not closed.performed
        and advanced.performed
        and not advanced.refused,
        f"close {str(closed)!r}, advance {str(advanced)!r}",
    )
    # ⛔ And the close that is allowed is handed the resolved block, which is what
    # keeps an implementation from re-reading § 4.8 for itself.
    allowed = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            {a_grouping: {CLOSED_BY: DEPLOY, "carrier": "label"}},
        ),
        spec,
        adapter=marking,
        stated=stated,
    ).mark_released(a_grouping, "a value", as_writer=DEPLOY)
    check(
        f"a grouping closed by `{DEPLOY}` goes through, and the block reaches the "
        "implementation",
        allowed.performed and allowed.result == a_grouping,
        f"got {str(allowed)!r}, the implementation received {allowed.result!r}",
    )
    # ⛔ The shared guard reaches this direction too: a caller asking as a party
    # this procedure is not is refused before the configured writer is read, so the
    # close cannot be had by naming its own writer.
    claimed = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            {a_grouping: {CLOSED_BY: "orderer"}},
        ),
        spec,
        adapter=marking,
        stated=stated,
    ).mark_released(a_grouping, as_writer="orderer")
    check(
        "a close asked for as a writer this procedure is not is refused for the ask",
        claimed.refused and "may ask as" in claimed.detail,
        f"got {str(claimed)!r}",
    )
    # ⛔ The capability absence of this operation: a
    # tracker with no tool for it at all. ⚠️ Not refused and not failed -- the
    # stated fallback is what comes back, and § 33 has the run carry on.
    unmarkable = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            {a_grouping: {CLOSED_BY: DEPLOY}},
        ),
        spec,
        adapter=Adapter(),
        stated=stated,
    ).mark_released(a_grouping, "a value", as_writer=DEPLOY)
    check(
        "a tracker with no tool for marking a release comes back with the fallback",
        not unmarkable.performed
        and not unmarkable.refused
        and not unmarkable.failed
        and unmarkable.detail == stated[MARK_RELEASED],
        f"got {str(unmarkable)!r}",
    )
    # ⛔ A publishing ask handed no value for the grouping is refused against
    # § 4.8's `current`, which is the key that is actually unanswered. ⚠️ The arm
    # that matters is `discoverable`: both this surface and the deploying role
    # describe that value as read, nothing reads it, and without this refusal the
    # ask fell through to the argument-count one -- which names the operation and
    # sends a reader to the port's contract to find out what a release is missing.
    # § 3's released reading: the mark `mark_grouping_released` writes, read back
    # for one value. ⛔ A read, so the block reaches the implementation with no
    # writer consulted, a value is required, and an absent capability is the
    # fallback -- the value read not released -- never a refusal or a failure.
    # ⚠️ Unguarded, as the mark's cases above are: a § 3 table that lost the row
    # reddens here rather than skipping the contract.
    def _reads_mark(*args: object, **kwargs: object) -> object:
        return {"grouping": _record(kwargs.get("grouping") or {}).get("name"),
                "value": args[0] if args else None,
                "released": bool(args) and args[0] == "a closed value"}

    released_port = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            {a_grouping: {CLOSED_BY: NEVER}},
        ),
        spec,
        adapter=Adapter({READ_RELEASED: _reads_mark}),
        stated=stated,
    )
    released_closed = released_port.released_in(a_grouping, "a closed value")
    released_open = released_port.released_in(a_grouping, "an open value")
    check(
        f"`{READ_RELEASED}` hands the block and the value over, whoever closes the "
        "grouping: a planted closed value reads released and an open one does not",
        released_closed.performed and released_open.performed
        and _record(released_closed.result).get("released") is True
        and _record(released_open.result).get("released") is False
        and _record(released_closed.result).get("grouping") == a_grouping
        and released_closed.grouping == a_grouping,
        f"got {str(released_closed)!r} and {str(released_open)!r}",
    )
    released_unasked = _refused(lambda: released_port.released_in(a_grouping))
    check(
        f"`{READ_RELEASED}` asked with no value is refused, naming § 4.8's `current`",
        released_unasked == f"{config.GROUPING_KEY}.{CURRENT}",
        f"reported {released_unasked!r}",
    )
    released_absent = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            {a_grouping: {CLOSED_BY: NEVER}},
        ),
        spec,
        adapter=Adapter(),
        stated=stated,
    ).released_in(a_grouping, "a closed value")
    check(
        f"a tracker with no `{READ_RELEASED}` comes back with § 3's fallback",
        not released_absent.performed
        and not released_absent.refused
        and not released_absent.failed
        and released_absent.detail == stated[READ_RELEASED],
        f"got {str(released_absent)!r}",
    )
    # Every installed implementation, read off the registry rather than a list
    # here, listed as answering the reading or taking the fallback. ⚠️ A listing
    # and not a check: either answer is a legitimate one, so nothing here could
    # redden, and each implementation's own suite holds what it answers.
    for kind, installed in sorted(load_adapters(spec).items()):
        print(f"  list  `{kind}` " + (
            f"answers `{READ_RELEASED}`" if installed.implements(READ_RELEASED)
            else f"leaves `{READ_RELEASED}` to § 3's fallback: {stated[READ_RELEASED]}"))
    currents = config.facts_for(f"{config.GROUPING_KEY}.{CURRENT}")
    check(
        f"the surface states the `{config.GROUPING_KEY}.{CURRENT}` set these arms read",
        bool(currents),
        f"states {currents!r}",
    )
    a_current = currents[0] if currents else None
    for current in currents:
        valueless = _refused(
            lambda: Port(
                _with_grouping(
                    [{"name": "a status", "role": a_role, "writer": DEPLOY}],
                    {a_grouping: {CLOSED_BY: DEPLOY, CURRENT: current}},
                ),
                spec,
                adapter=marking,
                stated=stated,
            ).mark_released(a_grouping, as_writer=DEPLOY)
        )
        check(
            f"a close on a `{current}` grouping with no value is refused, naming that key",
            valueless == f"{config.GROUPING_KEY}.{CURRENT}",
            f"reported {valueless!r}",
        )
    # ⛔ And the green side, which the refusal above cannot assert: a value handed
    # over reaches the implementation. Without it the refusal could be refusing
    # every ask and read as correct.
    valued = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            # ⚠️ The word is the surface's own, as the loop above takes its own:
            # a literal here would go on passing after a rename, the fixture's
            # value being validated by nothing.
            {a_grouping: {CLOSED_BY: DEPLOY, CURRENT: a_current}},
        ),
        spec,
        adapter=marking,
        stated=stated,
    ).mark_released(a_grouping, "a value", as_writer=DEPLOY)
    check(
        "and a close carrying the grouping's own value goes through",
        valued.performed and valued.result == a_grouping,
        f"got {str(valued)!r}",
    )
    # ⛔ A project planning in no grouping raises rather than answering, in both
    # publishing directions: there is no grouping for either ask to be about, and
    # an answer would be this layer choosing one.
    none_planned = _with_grouping(
        [{"name": "a status", "role": a_role, "writer": DEPLOY}], {}
    )
    for direction in ("mark_released", "items_in"):
        unplanned = _refused(
            lambda: Port(none_planned, spec, adapter=marking, stated=stated).mark_released(
                a_grouping
            )
            if direction == "mark_released"
            else Port(none_planned, spec, adapter=marking, stated=stated).items_in(a_grouping)
        )
        check(
            f"`{direction}` on a project planning in no grouping is refused, naming the key",
            unplanned == f"{config.GROUPING_KEY}.carrier",
            f"reported {unplanned!r}",
        )
    # ⛔ An unread grouping is not an empty one, which is the distinction the
    # precondition rests on: the set comes back empty either way and the outcome
    # is what says which, so a caller reading the length alone would publish a
    # release it never checked.
    unreadable = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            {a_grouping: {CLOSED_BY: DEPLOY}},
        ),
        spec,
        adapter=Adapter(),
        stated=stated,
    ).items_in(a_grouping, "a value")
    def _holds_nothing(*_args: object, **_kwargs: object) -> object:
        return {"items": []}

    readable = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            {a_grouping: {CLOSED_BY: DEPLOY}},
        ),
        spec,
        adapter=Adapter({GROUPING_ITEMS: _holds_nothing}),
        stated=stated,
    ).items_in(a_grouping, "a value")
    check(
        "a grouping nothing could read and a grouping holding nothing give the same "
        "set and different outcomes",
        _set_from(unreadable) == _set_from(readable) == []
        and not unreadable.performed
        and readable.performed,
        f"unread {str(unreadable)!r}, empty {str(readable)!r}",
    )

    def _holds_edges(*_args: object, **_kwargs: object) -> object:
        return {
            "items": [],
            "off_board": [{"number": 9}],
            "outside": {"drafts": ["a draft"]},
        }

    edged = Port(
        _with_grouping(
            [{"name": "a status", "role": a_role, "writer": DEPLOY}],
            {a_grouping: {CLOSED_BY: DEPLOY}},
        ),
        spec,
        adapter=Adapter({GROUPING_ITEMS: _holds_edges}),
        stated=stated,
    ).items_in(a_grouping, "a value")
    check(
        "what a set says lies on its edge reaches the report, and a set saying "
        "nothing adds nothing",
        set_report("a port", edged, [], None).get("off_board") == [{"number": 9}]
        and set_report("a port", edged, [], None).get("outside")
        == {"drafts": ["a draft"]}
        and all(
            set(set_report("a port", one, [], None))
            == {"port", "grouping", "set", "short_of"}
            for one in (readable, unreadable, None)
        ),
        f"reported {set_report('a port', edged, [], None)!r}",
    )
    check(
        "an item reported as unplaced says why in the report",
        _item_name({"number": 7, "unplaced": "off the board"})
        == {"item": 7, "unplaced": "off the board"},
        f"named {_item_name({'number': 7, 'unplaced': 'off the board'})!r}",
    )

    # ⛔ The reported set is identities and never whole items, which is what keeps
    # a release's own batch out of the window the reply is written in.
    check(
        "an item reaches a report by identity rather than whole",
        _item_name({"number": 7, "title": "a title", "body": "a body"})
        == {"item": 7, "title": "a title"},
        f"named {_item_name({'number': 7, 'title': 'a title', 'body': 'a body'})!r}",
    )

    # § 33's precondition, which is the one answer here that is not an `Outcome`.
    ladder: list[config.Value] = [
        {"name": "first", "role": a_role, "writer": PROCEDURE},
        {"name": "second", "role": another_role, "writer": DEPLOY},
    ]
    placing = Port(_with_statuses(ladder), spec, adapter=Adapter(), stated=stated)
    verdict = placing.short_of(
        another_role,
        [
            {"number": 1, "status": "first"},
            {"number": 2, "status": "second"},
            {"number": 3, "status": "FIRST"},
            {"number": 4, "status": "a word nothing maps"},
            {"number": 5},
            {"number": 6, "status": None, "state": "second", "unplaced": "why"},
        ],
    )
    # ⛔ **Every** item short, and not the first: § 33 states the refusal names
    # them all, the answer a person needs being what the release waits on.
    check(
        "the precondition names every item short of the role, not the first",
        [entry.get("item") for entry in _records_at(verdict, "short")] == [1, 3],
        f"named {verdict['short']!r}",
    )
    check(
        "an item already at or past the role is not short of it",
        all(entry.get("item") != 2 for entry in _records_at(verdict, "short")),
        f"named {verdict['short']!r}",
    )
    # ⛔ Three answers and never two: a word no status maps, and an item carrying
    # no readable word at all, are **unanswered** rather than either of the other
    # two -- a release held by an item nobody could place reads exactly like one
    # held by nothing.
    check(
        "an item whose word no status maps is unanswered, never short and never clear",
        sorted(str(entry.get("item")) for entry in _records_at(verdict, "unanswered"))
        == ["4", "5", "6"],
        f"named {verdict['unanswered']!r}",
    )
    check(
        "and the placement is case-insensitive, as every implementation's own write is",
        any(
            entry.get("item") == 3 and entry.get("status") == "first"
            for entry in _records_at(verdict, "placed")
        ),
        f"placed {verdict['placed']!r}",
    )
    # ⛔ A bar no status maps places nothing and reports nothing as having cleared
    # it, which is the configuration the reader refuses at load.
    barless = Port(
        _with_statuses([ladder[0]]), spec, adapter=Adapter(), stated=stated
    ).short_of(another_role, [{"number": 1, "status": "first"}])
    check(
        "a precondition naming a role no status maps clears nothing and places nothing",
        barless["status"] is None
        and not barless["short"]
        and not barless["placed"]
        and len(_records_at(barless, "unanswered")) == 1,
        f"answered {barless!r}",
    )

    # § 33's `excludes`, every arm read off the item's own acceptance statement: a
    # grouping whose only short item carries the stated label passes and names it,
    # a short item without it still holds, and a target stating nothing reads
    # exactly as before.
    tracking: config.Block = {"number": 7, "status": "first", "labels": [{"name": "release"}]}
    product: config.Block = {"number": 8, "status": "first", "labels": ["release-notes"]}
    typed: config.Block = {"number": 9, "status": "first", "type": "Chore"}
    # One item's standing, which is what an iteration's progress is counted from:
    # closed on the host and reached the last status are two facts, and neither
    # is guessed where the answer carries nothing to read it from.
    landed = placing.standing(
        another_role, {"number": 5, "title": "a title", "status": "first", "state": "CLOSED",
                       "labels": [{"name": "release"}, "notes"]},
    )
    check(
        "an item closed on the host and short of the role is closed and has not reached it",
        (landed["item"], landed["status"], landed["bar"], landed["reached"], landed["closed"])
        == (5, "first", "second", False, True),
        f"answered {landed!r}",
    )
    check(
        "its labels are names, in either shape an answer uses",
        landed["labels"] == ["release", "notes"],
        f"labels {landed['labels']!r}",
    )
    arrived = placing.standing(another_role, {"number": 6, "status": "second"})
    check(
        "an item at the role has reached it, and one answering no state is not called closed",
        arrived["reached"] is True and arrived["closed"] is None,
        f"answered {arrived!r}",
    )
    adrift = placing.standing(another_role, {"number": 7, "status": "no such word",
                                             "state": "open"})
    check(
        "⛔ an item whose word no status maps has neither reached nor missed the role",
        adrift["reached"] is None and adrift["status"] is None and adrift["closed"] is False,
        f"answered {adrift!r}",
    )
    check(
        "an item closed as not planned is dropped under either spelling of the reason, and "
        "one closed as completed or open is not",
        placing.standing(another_role, {"number": 8, "status": "first", "state": "closed",
                                        "state_reason": "not_planned"})["dropped"] is True
        and placing.standing(another_role, {"number": 8, "status": "first", "state": "CLOSED",
                                            "stateReason": "NOT_PLANNED"})["dropped"] is True
        and landed["dropped"] is False
        and placing.standing(another_role, {"number": 8, "state": "open",
                                            "state_reason": "not_planned"})["dropped"] is False,
        "a close reason was read the wrong way",
    )
    check(
        "the repository an answer names for an item is carried, and none is invented",
        placing.standing(another_role, {"number": 8, "repo": "an-owner/a-repo"})["repo"]
        == "an-owner/a-repo" and landed["repo"] is None,
        "a repository was read the wrong way",
    )
    check(
        "a status category of done is closed, and an archived card is not",
        placing.standing(another_role, {"key": "K-1", "state": "done"})["closed"] is True
        and placing.standing(another_role, {"id": "c", "state": "archived"})["closed"] is False,
        "a coarse state was read the wrong way",
    )
    cleared = placing.short_of(another_role, [tracking], {"labels": ["release"]})
    check(
        "a set whose only short item carries an excluded label clears the bar",
        not cleared["short"] and not cleared["unanswered"],
        f"answered {cleared!r}",
    )
    check(
        "and the answer names the item left out, with what left it out",
        cleared["excluded"] == [{"item": 7, "by": "the label `release`"}],
        f"excluded {cleared['excluded']!r}",
    )
    held = placing.short_of(
        another_role, [tracking, product], {"labels": ["release"]}
    )
    check(
        "a short item without the label still holds the bar, matched whole and not by part",
        [entry.get("item") for entry in _records_at(held, "short")] == [8],
        f"answered {held!r}",
    )
    check(
        "an item is left out by its stated type, in the shape a tracker answers it",
        left_out_by(typed, {"types": ["Chore"]}) == "the type `Chore`"
        and left_out_by(
            {"type": {"name": "Chore"}}, {"types": ["Chore"]}
        ) == "the type `Chore`",
        f"read {left_out_by(typed, {'types': ['Chore']})!r}",
    )
    check(
        "a title is never what leaves an item out",
        left_out_by({"title": "release", "labels": []}, {"labels": ["release"]})
        is None,
        "a title matched an excluded label",
    )
    check(
        "under a label-carried type, the type is read off the prefixed label",
        left_out_by(
            {"labels": [{"name": "type:Chore"}]}, {"types": ["Chore"]},
            type_carrier="label", type_prefix="type:",
        ) == "the type `Chore`"
        and left_out_by(
            {"labels": ["Chore"]}, {"types": ["Chore"]},
            type_carrier="label", type_prefix="type:",
        ) is None,
        "a label-carried type was not read off its prefixed label",
    )
    natively = _with_statuses(ladder)
    natively.data["work_item"] = {
        **config.as_block(natively.data.get("work_item", {})), "type": {"carrier": "native"}
    }
    unread_type = Port(natively, spec, adapter=Adapter(), stated=stated).short_of(
        another_role, [{"number": 10, "status": "first"}], {"types": ["Chore"]}
    )
    check(
        "an item whose type was not read is unanswered, so it neither clears nor is placed",
        [entry.get("item") for entry in _records_at(unread_type, "unanswered")] == [10]
        and not unread_type["placed"]
        and not unread_type["excluded"],
        f"answered {unread_type!r}",
    )
    unchanged = placing.short_of(another_role, [tracking])
    check(
        "a target stating no `excludes` reads the same set it always did",
        [entry.get("item") for entry in _records_at(unchanged, "short")] == [7]
        and unchanged["excluded"] == [],
        f"answered {unchanged!r}",
    )

    # § 3's comparison before a merge. Every reading is derived from the item's
    # own acceptance statement: an extra, a missing one, a commit, no answer.
    def comparing(
        method: str,
        intended: list[object],
        *,
        closes: bool = True,
        listed: Sequence[str] = (),
        said: Sequence[tuple[str, str, str]] = (),
    ) -> dict[str, object]:
        configuration = _set(_any_example(), "host.landing.method", method)
        answer: dict[str, object] = {
            "change": 9, "base": "a-base", "default_branch": "a-default",
            "closes_on_merge": closes, "listed": list(listed),
            "mentions": [
                {"item": item, "where": where, "source": None, "text": text}
                for item, where, text in said
            ],
        }
        def _answers(change: object, *landing: object) -> object:
            return answer

        return Port(
            configuration, spec, stated=stated,
            adapter=Adapter({CLOSING_LIST: _answers}),
        ).closing_against(9, intended)

    negated = ("34", "body", "does not close #34")
    wanted = ("21", "body", "Closes #21")
    stray = ("35", "commit", "fixes #35")
    stopped = comparing("squash", ["21"], listed=["21", "34"], said=[wanted, negated])
    check(
        "an item the host will close and nobody meant stops, with the negated text",
        stopped["matches"] is False
        and [one["item"] for one in _records_at(stopped, "extra")] == ["34"]
        and _records_at(_records_at(stopped, "extra")[0], "text")[0]["text"]
        == "does not close #34"
        and not stopped["missing"],
        f"answered {stopped!r}",
    )
    agreed = comparing("squash", ["#21"], listed=["21"], said=[wanted, negated])
    check(
        "a body phrase the host does not list is no extra, the list being the authority",
        agreed["matches"] is True,
        f"answered {agreed!r}",
    )
    lacking = comparing("squash", ["21", "22"], listed=["21"], said=[wanted])
    check(
        "an intended item the host will not close stops, and says what is absent",
        lacking["matches"] is False
        and [one["item"] for one in _records_at(lacking, "missing")] == ["22"]
        and "no closing phrase" in _text(_records_at(lacking, "missing")[0]["why"]),
        f"answered {lacking!r}",
    )
    check(
        "a commit message that closes an item is an extra under every method",
        all(
            [one["item"] for one in _records_at(
                comparing(method, ["21"], listed=["21"], said=[wanted, stray]), "extra"
            )]
            == ["35"]
            for method in ("squash", "merge_commit", "rebase")
        ),
    )
    check(
        "a commit carries an intended item where it lands whole, and not under a squash",
        comparing("rebase", ["35"], said=[stray])["matches"] is True
        and comparing("squash", ["35"], said=[stray])["matches"] is False,
    )
    titled = [("35", "title", "Fix #35")]
    check(
        "a title that closes an item is an extra, and is never relied on for one",
        comparing("squash", [], said=titled)["matches"] is False
        and comparing("rebase", ["35"], said=titled)["matches"] is False,
    )
    unnamed = comparing("squash", [], listed=["34"])
    check(
        "an extra no text names is reported as linked on the change",
        unnamed["extra"]
        and "linked on the change" in _text(_records_at(unnamed, "extra")[0]["why"]),
        f"answered {unnamed!r}",
    )
    elsewhere = comparing("squash", ["21"], closes=False, said=[wanted, stray])
    check(
        "a base that closes nothing has no extra, and says why an item is missing",
        not elsewhere["extra"]
        and ["a-base" in _text(one["why"]) for one in _records_at(elsewhere, "missing")]
        == [True],
        f"answered {elsewhere!r}",
    )

    def _silent(*_args: object) -> object:
        raise HostUnavailable("a reason the host gave")

    unreadable_list = [
        Port(_any_example(), spec, stated=stated, adapter=adapter).closing_against(9, [])
        for adapter in (Adapter(), Adapter({CLOSING_LIST: _silent}))
    ]
    check(
        "a list nothing could read is no match, and an absence is not a failure",
        [one["matches"] for one in unreadable_list] == [None, None]
        and [one["failed"] for one in unreadable_list] == [False, True]
        and all(one["detail"] for one in unreadable_list),
        f"answered {unreadable_list!r}",
    )
    _held_criteria_arms(spec, stated, check)


def _held_criteria_arms(spec: PortSpec, stated: dict[str, str], check: _Check) -> None:
    """§ 41's held criterion, as the port holds it: the reference, the comparison, the advance.

    Each arm is derived from the item's acceptance statement: the host does not close an item at
    the merge where open/closed is the only record, a text closing it stops the merge, and no
    writer moves it to its last status while a criterion is unread.
    """
    import _held_lines
    import held

    if not {LINK_FOR_CLOSE, "read_comments", "read_identity", "set_state",
            CLOSING_LIST} <= set(stated):
        return
    hold = held.render_hold([{"id": "c1", "criterion": "the rerun answers on the target",
                              "target": "a target", "reader": held.READER, "author": ""}])
    passed = held.render_reading({"id": "c1", "verdict": held.PASS, "reading": "it did",
                                  "by": "the accepting role"})

    def tracker(state_only: bool, comments: list[dict[str, str]] | None,
                writer: str = DEPLOY) -> Port:
        def _comments(_item: object) -> object:
            if comments is None:
                raise HostUnavailable("a reason the host gave")
            return {"comments": comments}

        def _closes(change: object, *_landing: object) -> object:
            return {"change": change, "base": "b", "default_branch": "b", "closes_on_merge": True,
                    "listed": ["7"], "mentions": [{"item": "7", "where": "body", "source": None,
                                                   "text": "Closes #7"}]}

        def _link(item: object) -> str:
            return f"Closes #{item}"

        def _write(item: object, status: object) -> dict[str, object]:
            return {"number": item, "state": status}

        def _identity() -> dict[str, object]:
            return {"login": "builder"}

        configuration = _with_statuses([{"name": "open", "role": "initial", "writer": PROCEDURE},
                                        {"name": "closed", "role": TERMINAL_ROLE, "writer": writer}])
        return Port(configuration, spec, stated=stated, adapter=Adapter({
            LINK_FOR_CLOSE: _link,
            "read_comments": _comments,
            "set_state": _write,
            "read_identity": _identity,
            CLOSING_LIST: _closes,
        }, state_only=state_only))

    holding = [{"author": "builder", "body": hold}]
    read = [*holding, {"author": "builder", "body": passed}]
    withheld = tracker(True, holding).closing_reference(7)
    check("a state-only tracker withholds the closing reference while a held criterion is unread",
          not withheld.performed and withheld.refused and "c1" in withheld.detail,
          withheld.detail)
    check("the reference is given once the criterion reads passing, and on a board throughout",
          tracker(True, read).closing_reference(7).result == "Closes #7"
          and tracker(False, holding).closing_reference(7).result == "Closes #7")
    unknown = tracker(True, None).closing_reference(7)
    check("a hold that could not be read gives no reference", unknown.failed, unknown.detail)
    stopped = tracker(True, holding).closing_against(9, ["7"])
    check("a body closing a withheld item stops the merge and names the text",
          stopped["matches"] is False
          and [one["item"] for one in _records_at(stopped, "extra")] == ["7"]
          and "Withheld" in _text(_records_at(stopped, "extra")[0]["why"])
          and _records_at(stopped, "withheld")[0]["item"] == "7",
          f"answered {stopped!r}")
    check("the same body matches once the criterion reads passing",
          tracker(True, read).closing_against(9, ["7"])["matches"] is True)
    for state_only in (True, False):
        refused = tracker(state_only, holding).advance_to(TERMINAL_ROLE, 7, as_writer=DEPLOY)
        check(f"no writer, the deploy's included, moves a held item to its last status "
              f"({'state-only' if state_only else 'a board'})",
              not refused.performed and refused.refused and "c1" in refused.detail,
              refused.detail)
    check("the last status is written once every held criterion reads passing",
          tracker(False, read).advance_to(TERMINAL_ROLE, 7, as_writer=DEPLOY).performed)
    figure: _held_lines.Held = {
        "id": "c2", "criterion": "the share fell", "target": held.SESSIONS,
        "reader": "the starting role (`start`)", "author": ""}
    answers: _held_lines.Held = {
        "id": "c1", "criterion": "the rerun answers on the target", "target": "a target",
        "reader": held.READER, "author": ""}

    def said(body: str) -> dict[str, str]:
        return {"author": "builder", "body": body}

    def judged(one: str, verdict: str) -> dict[str, str]:
        return said(held.render_reading({"id": one, "verdict": verdict, "reading": "read",
                                         "by": "a role"}))

    def judging(comments: list[dict[str, str]] | None) -> Outcome:
        configuration = _with_statuses([
            {"name": "open", "role": "initial", "writer": PROCEDURE},
            {"name": "good", "role": "accepted", "writer": DEPLOY},
            {"name": "closed", "role": TERMINAL_ROLE, "writer": DEPLOY}])
        subject = tracker(False, comments)
        return Port(configuration, spec, stated=stated, adapter=subject.adapter).advance_to(
            "accepted", 7, as_writer=DEPLOY)

    awaiting = [said(held.render_hold([answers]))]
    check("a criterion a later target answers leaves the item free to be accepted",
          judging(awaiting).performed, judging(awaiting).detail)
    failed = judging([*awaiting, judged("c1", _held_lines.FAIL)])
    check("⛔ one last read failing refuses the accepted status and is named",
          failed.refused and "c1" in failed.detail, failed.detail)
    check("until it is read as passing",
          judging([*awaiting, judged("c1", _held_lines.FAIL), judged("c1", held.PASS)]).performed)
    check("⛔ and comments nobody could read accept nothing", judging(None).refused)

    old = said(held.render_hold([figure]))
    for label, comments in (("unread", [old]),
                            ("read as failing", [old, judged("c2", _held_lines.FAIL)])):
        check(f"an old row for a later figure, {label}, holds back neither the reference nor the "
              "last status",
              tracker(True, comments).closing_reference(7).result == "Closes #7"
              and tracker(False, comments).advance_to(
                  TERMINAL_ROLE, 7, as_writer=DEPLOY).performed)
    for label, rows in (("alone", [answers]), ("beside an old row", [answers, figure])):
        both = [said(held.render_hold(rows))]
        for state, comments in (("unread", both),
                                ("failing", [*both, judged("c1", _held_lines.FAIL)])):
            for outcome in (tracker(True, comments).closing_reference(7),
                            tracker(False, comments).advance_to(
                                TERMINAL_ROLE, 7, as_writer=DEPLOY)):
                check(f"⛔ a deploy-target criterion {label}, {state}, refuses "
                      f"`{outcome.operation}` and is the only one named",
                      outcome.refused and "c1" in outcome.detail and "c2" not in outcome.detail,
                      outcome.detail)
        cleared = [*both, judged("c1", held.PASS)]
        check(f"and {label}, its passing reading is all that is waited for",
              tracker(True, cleared).closing_reference(7).result == "Closes #7"
              and tracker(False, cleared).advance_to(
                  TERMINAL_ROLE, 7, as_writer=DEPLOY).performed)
    check("an unreadable hold refuses the last status",
          tracker(False, None).advance_to(TERMINAL_ROLE, 7, as_writer=DEPLOY).refused)
    spoofed = [*holding, {"author": "outsider", "body": hold},
               {"author": "outsider", "body": passed}]
    check("a look-alike reading from another identity clears nothing",
          tracker(True, spoofed).closing_reference(7).refused)
    check("a look-alike hold from another identity holds nothing",
          tracker(True, [{"author": "outsider", "body": hold}]).closing_reference(7).performed)
    check("composing the reference's form reads no hold",
          tracker(True, None).invoke(LINK_FOR_CLOSE, 7).result == "Closes #7")
    split = Port(_with_statuses([{"name": "closed", "role": TERMINAL_ROLE, "writers": [
        {"writer": "automation", "rest": True}, {"writer": PROCEDURE, "empty": True}]}]),
        spec, stated=stated, adapter=Adapter())
    check("the last status's writer for a landed change is read off the `rest` class",
          split.status_writer(TERMINAL_ROLE) == "automation")
    check("an advance to another role reads no hold",
          tracker(False, None, PROCEDURE).advance_to("initial", 7).performed)


def _hold_registration(check: _Check, spec: PortSpec) -> None:
    """Registration and discovery, against one port's own package.

    ⛔ Separate from `_hold_port` because these touch the live registry and the
    import system rather than a fixture, and a failure here is the toolkit's own
    mistake rather than a contract the surface states. ⚠️ Run per port for the
    same reason everything above is: the flags and the registry are keyed by
    package, so a port swept once proves nothing about the other.
    """
    stated = spec.operations()
    first = sorted(stated)[0]

    # The seam the installed adapters register against. The word is taken from
    # the surface rather than written here, for the same reason the fixtures are
    # taken from the examples directory: nothing in this file names a tracker.
    # ⛔ A kind **nothing is installed for**, and ⛔ one the surface does not
    # state either -- **derived** from a stated word rather than chosen out of
    # the stated set. Two earlier shapes were both wrong for the same reason, a
    # step apart: the first-listed kind collided with a real implementation the
    # day it had one, and picking the first stated kind nothing was installed for
    # made this block a gate that **reddens on the project finishing** --
    # measured, on the change that landed the last of them, where there was no
    # free kind left and the whole block went unasserted while the run reported a
    # failure nobody could fix. ⚠️ The `pop` below is the reason the kind must not
    # be a real one: it would uninstall a live implementation mid-run, leaving
    # every later check reading a registry this suite had corrupted.
    kinds = _stated_kinds(spec)
    registry = load_adapters(spec)
    check(f"`{spec.name}` states a kind to register against", bool(kinds))
    # The suffix is this suite's own and the word before it is the surface's, so
    # this names no tracker while being derived from one.
    derived = f"{kinds[0]}-nothing-answers-for" if kinds else None
    free = bool(derived) and derived not in kinds and derived not in registry
    check(
        "and a kind derived from it that nothing states and nothing installed",
        free,
        f"`{derived}` is either stated by the surface or already installed, so "
        "registering a double against it would evict or shadow a real one",
    )
    def _reads(*_args: object, **_kwargs: object) -> str:
        return "read"

    if free and derived is not None:
        kind = derived
        register(spec, kind, Adapter({first: _reads}))
        registered = _set(_any_example(), spec.name, kind)
        port = Port(registered, spec, stated=stated)
        check(
            "a registered implementation answers the capability query for its kind",
            port.adapter is installed(spec)[kind]
            and port.invoke(first).result == "read",
        )
        refusal = _refused(lambda: register(spec, kind, Adapter()))
        check(
            "a second implementation for one kind is refused, naming the kind",
            refusal == f"{spec.prefix}.kind.{kind}",
            f"reported {refusal!r}",
        )
        check(
            "an implementation of an unstated operation is refused at registration",
            _refused(
                lambda: register(
                    spec, kind + "-x", Adapter({"telepathy": lambda: None})
                )
            )
            == f"{spec.prefix}.operations.telepathy",
        )
        installed(spec).pop(kind)

    # Discovery: the directory is the install list, so what is checked is that
    # a sweep installs what is there, that a sweep run again is not refused, and
    # that a module which cannot be installed is refused rather than skipped --
    # on the second ask as well as the first.
    #
    # ⛔ Through `check`, not beside it. A bare `load_adapters()` here was the one
    # place in this suite where a broken module made the gate exit on a traceback
    # with no verdict and no count, which is what the surface read twenty lines
    # into this function is wrapped to avoid.
    swept, sweep_refused = {}, None
    try:
        swept = load_adapters(spec)
    except ConfigError as error:
        sweep_refused = str(error)
    check(
        f"discovery installs at least one implementation from `{spec.package}/`",
        bool(swept),
        sweep_refused or f"{spec.directory} yielded nothing",
    )
    # ⛔ A **real** second sweep, with this package's flag cleared, rather than a
    # second read of the first one's result. Comparing the return against a copy
    # of the registry taken on the line before was the earlier shape and could not
    # fail. What this holds is that re-entry installs the same module objects
    # rather than handing `register` a kind it already has, which would be refused
    # and turn a later capability query into an error.
    was_done = spec.package in _discovered
    _discovered.discard(spec.package)
    try:
        again = load_adapters(spec)
        resweep_refused = None
    except ConfigError as error:
        again, resweep_refused = None, str(error)
    finally:
        if was_done:
            _discovered.add(spec.package)
    check(
        "a sweep run again installs the same implementations rather than being refused",
        again == swept,
        resweep_refused or f"the second sweep gave {again!r}, not {swept!r}",
    )
    # ⛔ Planted in a temporary directory, never in the live package. A probe
    # module written beside the real implementations would be imported by every
    # later run in this tree -- and by any other session sharing it.
    #
    # ⚠️ The plant is a `PortSpec` of its own over a package name no port uses,
    # which is what the per-package flags above buy: the live registry, the live
    # sweep state and the live package are all untouched, so nothing has to be
    # saved and put back. The earlier shape swapped a module global for the
    # directory and restored it in a `finally`, which was one exception away from
    # leaving the contract pointed at a deleted temporary directory.
    import tempfile
    import types

    with tempfile.TemporaryDirectory() as planted:
        package = f"{spec.package}_nothing_installs_from"
        directory = os.path.join(planted, package)
        os.makedirs(directory)
        open(os.path.join(directory, "probe.py"), "w").close()
        # Seeded into the module cache so the import resolves without the
        # temporary directory having to be an importable package.
        sys.modules[f"{package}.probe"] = types.ModuleType("probe")
        was_root = _port_contract.SCRIPTS_DIR
        try:
            _port_contract.SCRIPTS_DIR = planted
            broken_spec = PortSpec(spec.name, spec.section, package)
            check(
                "an implementation that cannot be installed is refused, naming the module",
                _refused(lambda: load_adapters(broken_spec))
                == f"{spec.prefix}.implementations.probe.py",
                f"reported {_refused(lambda: load_adapters(broken_spec))!r}",
            )
            # ⛔ And refused *again*. The flag used to be set before the sweep,
            # so a module that raised left discovery marked done over a half-full
            # registry and every later ask came back clean -- reporting a kind
            # that was built as a kind that never was, which is the single
            # distinction § 3 asks this module to keep.
            check(
                "and refused on the second ask, not quietly skipped",
                _refused(lambda: load_adapters(broken_spec))
                == f"{spec.prefix}.implementations.probe.py",
                "the second ask came back clean, so a broken implementation "
                "would read as an absence from then on",
            )
            # ⛔ And the other port is untouched by it. The flags are per package
            # for exactly this reason: one broken module must not make a sibling
            # port's built implementations read as absent, which is the one
            # distinction § 3 asks this module to keep, one port over.
            #
            # ⛔ Through a refusal that is caught, not a bare call. The regression
            # this assertion exists for -- a failure remembered for the process
            # rather than for the package -- makes the live sweep *raise*, and a
            # bare call would come back as a traceback out of the suite instead of
            # the red line and the count this file holds every other read to.
            # Measured: planted, the run died at this line having printed `ok` for
            # the two assertions above.
            #
            # ⛔ And it is a **real** sweep. With the package still marked swept
            # this returned the memo without looking at a directory -- and
            # `SCRIPTS_DIR` is pointed at the temporary root here, so the live
            # port's own directory does not even exist at this moment. Both are
            # put back for the duration, or the assertion holds the memo rather
            # than the sweep.
            _port_contract.SCRIPTS_DIR = was_root
            _discovered.discard(spec.package)
            try:
                live, live_refused = load_adapters(spec), None
            except ConfigError as error:
                live, live_refused = {}, str(error)
            finally:
                _port_contract.SCRIPTS_DIR = planted
            check(
                "a broken package leaves the live one's implementations installed",
                bool(live),
                live_refused
                or "the live sweep came back empty after a sibling package failed",
            )
        finally:
            _port_contract.SCRIPTS_DIR = was_root
            sys.modules.pop(f"{package}.probe", None)
            _discovery_failed.pop(package, None)
            _discovered.discard(package)
            ADAPTERS.pop(package, None)
            # ⛔ And the temporary root comes back off the path. Discovery appends
            # the package's parent, so leaving it adds one dead entry per port per
            # run -- under a comment claiming nothing has to be put back.
            if planted in sys.path:
                sys.path.remove(planted)


def _hold_own_configuration(check: _Check, spec: PortSpec) -> None:
    """This repository's own configuration, through one port.

    Held for the reason `config.py` holds the same file: the one configuration the
    project actually runs on is otherwise held by nothing. ⚠️ Per port, because
    what *this* project configures differs per port -- one kind has an
    implementation here and another may not yet -- and that is the fact the
    assertions below are about.
    """
    own = os.path.join(config.REPO_ROOT, config.CONFIG_PATH)
    if not os.path.exists(own):
        return
    stated = spec.operations()
    # Through `check`, not printed beside it: a configuration this repository
    # cannot load is a red line and a count, the way the reader reports the
    # same file, rather than a traceback where the verdict belongs.
    try:
        port, refused = load(config.REPO_ROOT, spec.name), None
    except ConfigError as error:
        port, refused = None, str(error)
    check(
        f"this repository's own {config.CONFIG_PATH} loads through `{spec.name}`",
        port is not None,
        refused or "",
    )
    if port is None:
        return
    # ⛔ Asserted as a **relation** and never as a list of names or a count: the
    # lines a report carries are exactly the operations the installed
    # implementation leaves alone. Spelling either side out would put an
    # implementation's capabilities in the contract -- which the sweep in
    # `self_test` forbids -- and would need editing every time an adapter grew an
    # operation.
    own_adapter = port.adapter
    check(
        "this repository's own configuration gets an installed implementation",
        own_adapter is not None and own_adapter is not UNCONFIGURED,
        f"resolved to the adapter for `{NONE}`"
        if own_adapter is UNCONFIGURED
        else "no implementation is installed for its kind",
    )
    if own_adapter is None or own_adapter is UNCONFIGURED:
        return
    absent = sorted(op for op in stated if not port.implements(op))
    check(
        "and performs at least one operation, so the install is load-bearing",
        len(absent) < len(stated),
    )
    check(
        "its report names the absent operations and nothing else -- no fault line",
        len(port.report()) == len(absent)
        and all(
            line.startswith(f"`{operation}` is unavailable: ")
            for operation, line in zip(absent, port.report())
        ),
        f"reported {port.report()!r}",
    )


def self_test() -> int:
    failures = 0

    def check(label: str, condition: object, detail: str = "") -> None:
        nonlocal failures
        if condition:
            print(f"  ok    {label}")
        else:
            failures += 1
            print(f"  FAIL  {label}{': ' + detail if detail else ''}")

    with config.open_surface(config.SURFACE) as handle:
        surface_text = handle.read()

    # ⛔ The ports come off the surface, and that read is itself through `check`:
    # a surface this module cannot resolve ports from is a red line and a
    # non-zero exit, never a traceback where the verdict belongs.
    try:
        specs, unreadable = surface_ports(surface_text), None
    except ConfigError as error:
        specs, unreadable = {}, str(error)
    check("the surface declares the ports this contract holds", bool(specs), unreadable or "")
    if not specs:
        print(f"\n{failures} assertion(s) did not hold.")
        return 1

    # ⛔ The one recognizer every GitHub transport reads a throttle through, held
    # here because the port's contract is what turns its reading into an outcome
    # (`HostThrottled`, and `throttled` with the wait on the report).
    check("the throttle recognizer holds its own plants", throttle.self_test() == 0)

    # ⛔ More than one, asserted rather than assumed. Every assertion below runs
    # per port, so a surface that had lost a marker would run the whole suite
    # against one port and report green -- which is the generality § 26 claims
    # going unheld while reading as held.
    check(
        "it declares more than one, so the contract is held as the machine it is",
        len(specs) > 1,
        f"declares only {sorted(specs)!r}",
    )
    # ⛔ And the port `load()` answers for with no argument is one of them. The
    # one port name this module spells: held here so that renaming the key on the
    # surface reddens the build instead of leaving every role's default unresolvable.
    check(
        f"`{TRACKER}` is among them, which is what `load()` defaults to",
        TRACKER in specs,
        f"declares {sorted(specs)!r}",
    )
    # ⛔ A port no marker declares is refused by name rather than resolved to the
    # default, which is the plausible-thing-first failure the surface keeps naming.
    check(
        "a port the surface does not declare is refused, naming it",
        _refused(lambda: port_spec("telepathy.kind")) == "telepathy.kind",
        f"reported {_refused(lambda: port_spec('telepathy.kind'))!r}",
    )
    # ⛔ An operation table under a section no marker names is refused **here**,
    # the per-port lookup being unable to see it: § 26's *one port per table*, and
    # the half that would otherwise let a whole operation list sit on the surface
    # holding no adapter to anything.
    orphan = surface_text + "\n## A section no marker names\n\n" + "\n".join(
        [
            "| " + " | ".join([OPERATION_COLUMN, "Asks", ABSENT_COLUMN]) + " |",
            "|---|---|---|",
            "| `telepathy` | everything | nothing |",
        ]
    ) + "\n"
    check(
        "an operation table under no declared port is refused, naming the surface",
        _refused(lambda: surface_ports(orphan))
        == os.path.relpath(config.SURFACE, config.PLUGIN_ROOT),
        f"reported {_refused(lambda: surface_ports(orphan))!r}",
    )
    # ⛔ And the other direction of the same rule, which the orphan check cannot
    # see. Both plants copy a declared marker onto a second key: one leaves the
    # section it sits under alone, so two ports read one table; the other gives it
    # its own section and keeps the directory, so two ports resolve one registry
    # and the second answers from an implementation held to the first's list.
    # Neither was refused before this was written.
    # ⚠️ The plant declares a whole block of its own, because the marker is read
    # only on a `kind`: copying the clause onto a neighbouring key is refused by
    # that rule instead and never reaches this one. Measured while writing it.
    one = specs[sorted(specs)[0]]
    body = section_body(surface_text, one.section)
    heading = body.splitlines()[0]
    second = (
        f"{heading}\n\n```yaml\n"
        "a_port_this_suite_planted:\n"
        f"  kind: a | b          # port: {one.package}\n"
        "```\n"
    )
    twinned = surface_text.replace(body, body.replace(heading, second, 1), 1)
    check(
        "two ports declared under one section are refused, naming the surface",
        _refused(lambda: surface_ports(twinned))
        == os.path.relpath(config.SURFACE, config.PLUGIN_ROOT),
        f"reported {_refused(lambda: surface_ports(twinned))!r}",
    )

    # Each port's own kinds, needed below and asserted before anything indexes it.
    kinds = _real_tracker_kinds()
    check("the surface states a tracker kind to sweep for", bool(kinds))
    # ⛔ And the slug-shaped kinds of **every** port, which is the other half of
    # the subject the sweep below has. Asserted non-empty for the same reason:
    # with nothing in it the sweep holds nothing while reporting green.
    slugs = _slug_kinds()
    check("the surface states a slug-shaped kind to sweep for", bool(slugs))
    swept = sorted(set(kinds) | set(slugs))
    # ⛔ And the plants for the new half come off a kind the old half does **not**
    # already reach. Measured: `slugs` is sorted and its first member is a
    # *tracker* kind, so the second half's evidence was taken off a subject the
    # first half had covered since before this port existed -- which is the
    # failure the comment beside the plants names, produced by the plants
    # themselves.
    others = [kind for kind in slugs if kind not in set(kinds)]
    check(
        "a slug-shaped kind of some port other than the tracker is stated",
        bool(others),
        f"slug-shaped {slugs!r} against tracker {kinds!r}",
    )

    for name, spec in sorted(specs.items()):
        print(f"\n--- the `{name}` port, § {spec.section} " + "-" * max(0, 24 - len(name)))
        _hold_port(check, surface_text, spec)
        _hold_registration(check, spec)
        _hold_own_configuration(check, spec)

    print()
    # ⛔ One registry per port, and not one shared across them. Nothing on this
    # surface stops two ports stating the same kind word, and with the registries
    # merged the second port's implementation for that word is refused as a second
    # adapter for one kind -- or, where it is not, resolved for the wrong port with
    # the capability query answering yes. ⚠️ Asserted because the plant was
    # measured: merging the two registries left every assertion above green, the
    # kinds the two ports happen to state not colliding today.
    if len(specs) > 1:
        two = [specs[name] for name in sorted(specs)][:2]
        shared = "a-kind-more-than-one-port-states"
        answered: dict[str, str] = {}
        refused_at: str | None = None
        try:
            for spec in two:
                own = sorted(spec.operations())[0]
                answered[spec.name] = own
                register(
                    spec, shared, Adapter({own: _answering_with(own)})
                )
            check(
                "two ports may state one kind word, each resolving its own adapter",
                all(
                    Port(_set(_any_example(), spec.name, shared), spec)
                    .invoke(answered[spec.name])
                    .result
                    == answered[spec.name]
                    for spec in two
                ),
                "a port resolved an implementation registered for the other one",
            )
        except ConfigError as error:
            refused_at = str(error)
        finally:
            for spec in two:
                installed(spec).pop(shared, None)
        if refused_at is not None:
            check(
                "two ports may state one kind word, each resolving its own adapter",
                False,
                f"registering it for the second port was refused: {refused_at}",
            )
    # The sentinels this module spells out, held to the surface so that renaming
    # one there reddens the build instead of silently turning a refusal into the
    # wrong words. ⛔ `deploy` is here for the same reason and not because it is
    # a third of the same kind: it is the one writer **besides** the procedure
    # that a role in this procedure asks as, so a rename on the surface would
    # leave the deploying role asking as a writer no project can configure and
    # being refused on every item.
    for sentinel in (PROCEDURE, NEVER, DEPLOY):
        check(
            f"the surface still states `{sentinel}` in its `writer` set",
            sentinel in config.facts_for("writer"),
            f"states {config.facts_for('writer')!r}",
        )
    # § 32's key, held the same way and for the same reason: a refusal above
    # tells somebody which key to edit, and a key the surface has renamed sends
    # them to one that is not there. ⚠️ **Through `surface_facts` and not
    # `facts_for`**, which is the sibling above's idiom and reaches `enums`
    # alone -- a `# required` marker is not an alternation, so there is nothing
    # to read it through. ⛔ And over the text this function already holds rather
    # than opening the surface a third time.
    declared = config.surface_facts(surface_text)["required"]
    check(
        f"the surface still declares `{REVERSALS}` as a required key",
        REVERSALS in declared,
        f"declares {sorted(declared)!r}",
    )
    # ⛔ And the one every port shares, held to **every** port's own kind set
    # rather than to one: a port whose alternation lost the word would have this
    # module resolve `none` as a kind somebody forgot to build, which is the one
    # distinction § 3 asks it to keep.
    for name, spec in sorted(specs.items()):
        check(
            f"`{name}` still states `{NONE}` among its kinds",
            NONE in config.facts_for(name),
            f"states {config.facts_for(name)!r}",
        )

    # ⛔ The contract names **nothing behind any port**, in either spelling. This
    # is the mechanical half of "no shared procedure contains a kind-specific
    # branch": a carrier root is swept by the gate in `tools/`, and `scripts/`
    # sits outside that sweep's strict set, so the contract holds itself here --
    # and to the same grammar, because a slug is the one spelling nobody writes
    # in prose. The planted violations below are what show it can fail at all.
    #
    # ⚠️ **The subject is the union above and not the tracker's kinds alone**, and
    # which half reaches which kind is `_slug_kinds`'s docstring: every tracker
    # kind, plus every slug-shaped kind of every other port. ⛔ A word-shaped kind
    # of another port is **not** held here, which is stated rather than left to be
    # discovered -- `file` cannot be forbidden in a file about files.
    source = "".join(inspect.getsource(one) for one in (port, _ports, _port_contract))
    check(
        "the contract itself names nothing behind a port the surface declares",
        not names_a_tracker(source, swept),
        f"names {names_a_tracker(source, swept)!r}",
    )
    # ⛔ One planted spelling set per half, so neither half can be the only one
    # the evidence covers: a sweep extended to a second port with its plant taken
    # off the first port's kind would report green over a subject it never read.
    for label, pool in (("tracker", kinds), ("non-tracker slug-shaped", others)):
        if not pool:
            continue
        for spelling in (pool[0], pool[0].replace("-", " ").title(), pool[0].upper()):
            planted = source + f"\n# a branch on {spelling} would go here\n"
            check(
                f"a {label} kind named as `{spelling}` reddens that check",
                names_a_tracker(planted, swept) == [pool[0]],
                f"reported {names_a_tracker(planted, swept)!r}",
            )

    # ⛔ *Three answers, never a traceback* held on the path a role actually
    # uses, which is the command run as a **script**. A class the command defined
    # would exist twice there, once as `__main__` and once under the
    # implementations' own import, and `invoke`'s `except` would catch neither.
    #
    # ⚠️ What the arm below provokes is a *failed* call, and only an implementation
    # that reaches its host through a client on the path can be made to fail with
    # no host, so this one holds the command whatever the kind.
    defined = [one.name for one in ast.walk(ast.parse(inspect.getsource(port)))
               if isinstance(one, ast.ClassDef)]
    check(
        "the command defines no class an implementation could raise",
        not defined,
        f"it defines {defined!r}",
    )

    # ⚠️ **A subprocess, because the fault only exists in one**, which is the
    # shape `docs/single-source-of-truth.md` records as the plant that cannot be
    # in-suite.
    #
    # ⛔ **The child is handed a minimal environment rather than this one with the
    # path emptied**, and that is not tidiness: an implementation speaking its own
    # transport does not need a client at all, so a child inheriting this shell
    # could carry a credential and make a **live call out of a self-test** the
    # host runs with no credential precisely to prevent it. What is passed is what
    # the configuration reader needs to resolve a project and nothing else, so
    # *no host and no credential* is a property of the call rather than a claim in
    # a comment.
    own = os.path.join(config.REPO_ROOT, config.CONFIG_PATH)
    if os.path.exists(own) and TRACKER in specs:
        bare = {
            name: os.environ[name]
            for name in ("HOME", "TMPDIR", "LANG", "LC_ALL")
            if name in os.environ
        }
        try:
            run = subprocess.run(
                [
                    sys.executable, os.path.abspath(port.__file__),
                    "--skills-root", config.REPO_ROOT,
                    "--invoke", "read_item", "--argument", "1",
                ],
                capture_output=True, text=True, env=dict(bare, PATH=""), timeout=60,
            )
        except subprocess.TimeoutExpired:
            # ⛔ Reported rather than raised. A transport that hangs would
            # otherwise kill the run with a traceback where a verdict belongs,
            # which is the defect one layer up from the one this case is about.
            run = None
            check(
                "the script answered at all, rather than hanging",
                False,
                "the child did not return within its bound, so the end-to-end arm "
                "could not be read",
            )
        if run is not None:
            # ⚠️ Read off stdout rather than off the exit status: a failed outcome
            # and a traceback both exit non-zero, so the status cannot tell them
            # apart and asserting on it would have passed before the fix.
            try:
                reported: object = json.loads(run.stdout)
            except ValueError:
                reported = None
            # ⛔ The traceback arm holds whatever the child answered, because it
            # is the one that is kind-independent: a refusal, a fallback and a
            # failure are all outcomes, and none of them is a traceback.
            check(
                "run as a script, no traceback reaches the person running it",
                "Traceback (most recent call last)" not in run.stderr,
                f"stderr carried {run.stderr.strip()[:200]!r}",
            )
            child_answer = _mapping(reported)
            if child_answer is not None and child_answer.get("failed") is True:
                check(
                    "and a call that could not go out came back as a failed outcome",
                    True,
                )
            else:
                # ⛔ Named as unprovoked rather than passed or failed, which is
                # § 11's rule about what a report could not establish: this
                # project's configured kind could not be made to fail without a
                # host, so the end-to-end half of the dispatch is unheld here and
                # the arm above is what holds it.
                print(
                    "  --    the failed-call arm is UNPROVOKED under this project's "
                    f"kind: the child answered {str(reported)[:90]!r}, which is an "
                    "outcome and not a failure"
                )

        # ⛔ The two halves of the status-move route, asserted through the script
        # rather than through the methods above: the guard § 4.2 states lives
        # inside `advance_to`, so what has to be held is that **no invocation
        # reaches the implementation around it**. ⚠️ The refusal is the arm that
        # matters -- without it the flag beside it is a second route rather than
        # the only one, and both would read green.
        def _ran(*flags: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [
                    sys.executable, os.path.abspath(port.__file__),
                    "--skills-root", config.REPO_ROOT, *flags,
                ],
                capture_output=True, text=True, env=dict(bare, PATH=""), timeout=60,
            )

        try:
            named = _ran("--invoke", "set_state", "--argument", "1")
            by_role = _ran("--advance-to", "initial", "--argument", "1")
            # § 4.2's class is read off `--path`, on this route and no other.
            misplaced = _ran(
                "--revert-on", "acceptance_rejected", "--argument", "1",
                "--path", "ci/a",
            )
            check(
                "a path handed to any route but the advance is refused, named",
                misplaced.returncode == 2 and "--path" in misplaced.stderr,
                f"exited {misplaced.returncode} saying {misplaced.stderr.strip()[:160]!r}",
            )
            # § 4 → An item answered with no change: the statement has one
            # route, never beside a path, and the close is never asked by name.
            for label, flags, says in (
                ("an empty change stated off the advance is refused, named",
                 ("--revert-on", "acceptance_rejected", "--argument", "1",
                  "--empty-change"), "--empty-change"),
                ("an empty change stated beside a path is refused as two descriptions",
                 ("--advance-to", "terminal", "--argument", "1", "--empty-change",
                  "--path", "ci/a"), "two descriptions"),
                (f"`{CLOSE_ITEM}` asked for by name is refused, naming the move it rides",
                 ("--invoke", CLOSE_ITEM, "--argument", "1"), "--empty-change"),
            ):
                refused_cli = _ran(*flags)
                check(
                    label,
                    refused_cli.returncode == 2 and says in refused_cli.stderr,
                    f"exited {refused_cli.returncode} saying "
                    f"{refused_cli.stderr.strip()[:160]!r}",
                )
            handed: list[object] = []
            emptied: list[object] = []

            class _Records:
                name = "tracker.kind"

                def advance_to(self, role: str, *args: object, **kwargs: object) -> Outcome:
                    handed.append(kwargs.get("paths"))
                    emptied.append(kwargs.get("empty_change"))
                    return Outcome("set_state", performed=False, detail="recorded")

            def _loads_records(*_args: object, **_kwargs: object) -> _Records:
                return _Records()

            kept_load: object = getattr(port, "load")
            setattr(port, "load", _loads_records)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    port.main(["--advance-to", "initial", "--argument", "1",
                               "--path", "ci/a", "--path", "app/b"])
            finally:
                setattr(port, "load", kept_load)
            check(
                "and the advance is handed every path the invocation carried",
                handed == [["ci/a", "app/b"]] and emptied == [False],
                f"handed {handed!r}, empty change {emptied!r}",
            )
            setattr(port, "load", _loads_records)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    port.main(["--advance-to", "terminal", "--argument", "1", "--empty-change"])
            finally:
                setattr(port, "load", kept_load)
            check(
                "and an empty change stated on the invocation reaches the advance",
                emptied[-1:] == [True] and handed[-1:] == [[]],
                f"handed {handed!r}, empty change {emptied!r}",
            )
            # ⛔ The reverse direction's own route, which had no invocation at
            # all until § 39's role came to ask for one. ⚠️ This project rules no
            # edge for this trigger, so what is asserted is that the ask
            # **reaches the facet and is refused by it** -- never that a move was
            # made, which would be an assertion about a configuration this arm
            # must not depend on.
            by_trigger = _ran(
                "--revert-on", "acceptance_rejected", "--argument", "1"
            )
            both_ways = _ran(
                "--advance-to", "initial",
                "--revert-on", "acceptance_rejected",
                "--argument", "1",
            )
            # ⛔ An operation asked for with arguments it does not take, which
            # was a traceback out of `invoke` until the arm below was written.
            # ⚠️ The operation is read off this port's own report rather than
            # named, so the arm survives a renamed capability: what is wanted is
            # any available operation taking more than one argument.
            short = _ran("--invoke", _needing_two_arguments(), "--argument", "1")
            # ⛔ A read, so a type dropped on the way leaves nothing on a tracker.
            typed = _ran("--invoke", "read_item", "--argument", "1", "--type", "a type")
            typed_alone = _ran("--type", "a type")
        except subprocess.TimeoutExpired:
            check(
                "the status-move route answered at all, rather than hanging",
                False,
                "a child did not return within its bound",
            )
        else:
            check(
                "naming `set_state` on the invocation is refused, pointing at the role",
                named.returncode == 2 and "--advance-to" in named.stderr,
                f"exited {named.returncode} saying {named.stderr.strip()[:160]!r}",
            )
            check(
                "and the refusal says why rather than only that it refused",
                "writer guard" in named.stderr,
                f"said {named.stderr.strip()[:160]!r}",
            )
            # ⚠️ Asserted on the answer's shape and not on the move going
            # through: whether this project maps the role, and whether its host
            # is reachable, are facts about the configuration this arm must not
            # depend on. What is held is that the flag reaches the guarded route
            # and comes back as an outcome.
            try:
                moved: object = json.loads(by_role.stdout)
            except ValueError:
                moved = None
            moved_answer = _mapping(moved)
            check(
                "asking by role reaches the guarded route and answers as an outcome",
                moved_answer is not None and moved_answer.get("operation") == "set_state",
                f"answered {by_role.stdout.strip()[:160]!r}",
            )
            check(
                "and no traceback reaches the person running it either",
                "Traceback (most recent call last)" not in by_role.stderr,
                f"stderr carried {by_role.stderr.strip()[:160]!r}",
            )
            try:
                reverted: object = json.loads(by_trigger.stdout)
            except ValueError:
                reverted = None
            reverted_answer = _mapping(reverted)
            check(
                "asking by trigger reaches the reverse route and answers as an outcome",
                reverted_answer is not None
                and reverted_answer.get("operation") == "set_state",
                f"answered {by_trigger.stdout.strip()[:160]!r}",
            )
            check(
                "and a project ruling no edge for it is refused with `reversals` named",
                isinstance(reverted, dict)
                and REVERSALS in json.dumps(reverted),
                f"answered {by_trigger.stdout.strip()[:220]!r}",
            )
            check(
                "naming both directions at once is refused rather than ordered",
                both_ways.returncode == 2
                and "--revert-on" in both_ways.stderr,
                f"exited {both_ways.returncode} saying "
                f"{both_ways.stderr.strip()[:160]!r}",
            )
            check(
                "a type reaches the operation, and one taking none refuses it",
                typed.returncode == 1 and "arguments it does not take" in typed.stdout
                and "'type'" in typed.stdout,
                f"exited {typed.returncode} saying {typed.stdout.strip()[:160]!r}",
            )
            check(
                "and a type with no operation to carry it is refused",
                typed_alone.returncode == 2 and "--type" in typed_alone.stderr,
                f"exited {typed_alone.returncode}",
            )
            check(
                "an operation asked for with too few arguments is a refusal, not a "
                "traceback",
                "Traceback (most recent call last)" not in short.stderr
                and "arguments it does not take" in short.stdout,
                f"stderr carried {short.stderr.strip()[:120]!r}, "
                f"stdout {short.stdout.strip()[:160]!r}",
            )

    for filing_from, filing_configuration in _loaded().items():
        filing_port = Port(filing_configuration)
        filing_to = tracker_named(filing_port)
        check(
            f"{filing_from}: the tracker is named by its kind and an address, or not at all",
            bool(re.fullmatch(r"\S+: \S.*", filing_to)) if filing_port.configured
            else not filing_to,
            filing_to,
        )
        if filing_configuration.get("tracker.project.number") is not None:
            check(
                f"{filing_from}: a board is named with the repository its items are created in",
                filing_to.endswith(f", {filing_configuration.get('host.repo')}"),
                filing_to,
            )

    _hold_filing(check)
    _hold_body_write(check)

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


def _hold_body_write(check: Callable[[str, object, str], None]) -> None:
    import tempfile
    from pathlib import Path

    print("\n  an item's body replaced:")
    body = {"held": "## Outcome\r\n\r\nA path is `old.py`.  \n\n"}
    read = "## Outcome\n\nA path is `old.py`."

    def write_body(number: str, new: str, before: str) -> dict[str, object]:
        hold_as_read(number, body["held"], before)
        body["held"] = new
        hold_as_written(number, body["held"], new)
        return {"number": number, "body": body["held"]}

    def careless(number: str, new: str, before: str) -> dict[str, object]:
        body["held"] = new
        return {"number": number, "body": new, "before": before}

    def through(performs: Callable[[str, str, str], object], before: str) -> Outcome:
        return Port(_any_example(), adapter=Adapter({WRITE_BODY: performs})).invoke(
            WRITE_BODY, "1", "a new body", before)

    def changed_is_refused(outcome: Outcome) -> bool:
        return outcome.refused and not outcome.failed and not outcome.performed

    fallback = port_spec().operations()[WRITE_BODY]
    moved = through(write_body, "another body")
    check("⛔ a body changed since it was read is refused, and is neither a failure nor the fallback",
          changed_is_refused(moved) and fallback not in moved.detail
          and "read the item again" in moved.detail and "old.py" in body["held"], str(moved))
    kept = body["held"]
    planted = through(careless, "another body")
    check("and an implementation writing with no comparison reddens that",
          not changed_is_refused(planted) and body["held"] != kept, str(planted))
    body["held"] = kept
    check("line endings and trailing whitespace are no change, so the same body is written",
          through(write_body, read).performed and body["held"] == "a new body", body["held"])
    absent = Port(_any_example(), adapter=Adapter()).invoke(WRITE_BODY, "1", "new", read)
    check("a tracker without the operation answers the comment fallback",
          not absent.performed and not absent.refused and not absent.failed
          and absent.detail == fallback and "comment" in fallback, str(absent))

    with tempfile.TemporaryDirectory() as raw:
        checkout, tree = fixtures.plant_repository(Path(raw))
        holder.record(tree, "session-a")

        def ask(item: str, session: str) -> tuple[int, str]:
            done = subprocess.run(
                [sys.executable, os.path.abspath(port.__file__), "--skills-root", str(checkout),
                 "--invoke", WRITE_BODY, "--argument", item, "--argument", "new",
                 "--argument", "old"],
                capture_output=True, text=True, cwd=str(checkout), timeout=60, check=False,
                env={**os.environ, holder.SESSION_ENV: session,
                     "CLAUDE_CONFIG_DIR": str(Path(raw) / "home")})
            return done.returncode, done.stdout + done.stderr

        def refused(answer: tuple[int, str]) -> bool:
            return answer[0] == 2 and "write-corrections" in answer[1]

        own = ask("7", "session-a")
        check("⛔ the body of the item the session holds is not written by name", refused(own),
              own[1][-300:])
        for label, answer in (("another item", ask("8", "session-a")),
                              ("a session holding no item", ask("7", "session-b"))):
            check(f"{label} goes on to the configuration", not refused(answer)
                  and "Traceback" not in answer[1], answer[1][-300:])


def _hold_filing(check: Callable[[str, object, str], None]) -> None:
    """`create_item` through the command, while a planted session holds item 7 and after it landed.

    ⛔ The port runs as a child, as a role runs it, with the session, the harness's store and the
    working directory planted: nothing of the session running this suite reaches it. A create that
    passes this refusal is met by the configuration's own, the planted project stating none, so
    nothing is ever asked of a host. Where a question is put, the project states an example's
    configuration, and a stand-in for the host's command records what reached it and fails.
    """
    import tempfile
    from pathlib import Path

    words = "file an issue for the export bug"
    with tempfile.TemporaryDirectory() as raw:
        scratch = Path(raw)
        checkout, tree = fixtures.plant_repository(scratch)
        other = scratch / "another-repository"
        other.mkdir()
        holder.record(tree, "session-a")
        home = scratch / "home"
        store = home / config.HARNESS_STORE
        stand_in, reached = scratch / "bin", scratch / "reached"
        stand_in.mkdir()
        command = stand_in / "gh"
        command.write_text(f'#!/bin/sh\necho "$@" >> "{reached}"\nexit 1\n', encoding="utf-8")
        command.chmod(0o755)
        here = shapes.prompt("go on", cwd=str(checkout))
        shapes.write_transcript(store / "-p" / "session-a.jsonl", [
            here, shapes.pick(words)])
        shapes.write_transcript(store / "-p" / "session-b.jsonl", [here])

        def create(session: str = "session-a", asked: str | None = None,
                   skills_root: Path = checkout, cwd: Path = checkout, title: str = "A title",
                   *more: str) -> tuple[int, str]:
            env = {**os.environ, holder.SESSION_ENV: session, "CLAUDE_CONFIG_DIR": str(home),
                   "PATH": os.pathsep.join([str(stand_in), os.environ.get("PATH", "")])}
            words_given = [] if asked is None else [found_work.ASKED_FLAG, asked]
            done = subprocess.run(
                [sys.executable, os.path.abspath(port.__file__), "--skills-root", str(skills_root),
                 "--invoke", "create_item", "--argument", title, *more, *words_given],
                capture_output=True, text=True, env=env, cwd=str(cwd), timeout=60, check=False)
            return done.returncode, done.stdout + done.stderr

        def refused(answer: tuple[int, str]) -> bool:
            return (answer[0] == 2 and "Refused: " in answer[1]
                    and "a new item is not filed" in answer[1]
                    and "belongs to item 7" in answer[1])

        def passed(answer: tuple[int, str]) -> bool:
            return ("belongs to item 7" not in answer[1] and "Traceback" not in answer[1]
                    and answer[0] != ASKS_FIRST)

        def hold(state: str) -> None:
            bare_create = create()
            check(f"⛔ {state}: a create is refused, naming item 7 and that the work is its",
                  refused(bare_create), bare_create[1][-300:])
            picked = create(asked=words)
            check(f"⛔ {state}: refused where the only ask is the person's pick from a question",
                  refused(picked) and "Refused: the words passed as" in picked[1],
                  picked[1][-300:])
            check(f"{state}: a session that took no item files, and files again",
                  passed(create("session-b")) and passed(create("session-b")), "")

        print("\n  a filing while a session holds an item, and after it landed:")
        hold("held")
        holder.record(tree, "session-c")
        unread = create("session-c")
        check("⛔ held, the transcript missing: refused, saying the prompts could not be read",
              refused(unread) and "could not be read" in unread[1], unread[1][-300:])
        holder.record(tree, "session-a")
        kept: object = getattr(found_work, "create_verdict")
        planted_env = {holder.SESSION_ENV: "session-a", "CLAUDE_CONFIG_DIR": str(home)}
        before = {name: os.environ.get(name) for name in planted_env}

        def in_process() -> str:
            printed = io.StringIO()
            with contextlib.redirect_stderr(printed), contextlib.redirect_stdout(printed):
                port.main(["--skills-root", str(checkout), "--invoke", "create_item",
                           "--argument", "A title"])
            return printed.getvalue()

        os.environ.update(planted_env)
        try:
            control = in_process()
            setattr(found_work, "create_verdict", _never_refused)
            planted = in_process()
        finally:
            setattr(found_work, "create_verdict", kept)
            for name, value in before.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
        check("with the refusal planted away the same create goes on (so it is what refuses)",
              "belongs to item 7" in control and "belongs to item" not in planted,
              f"{control[-200:]} / {planted[-200:]}")
        subprocess.run(["git", "-C", str(checkout), "worktree", "remove", "--force", str(tree)],
                       check=True, capture_output=True)
        hold("landed")

        shapes.write_transcript(store / "-p" / "session-a.jsonl", [
            here, shapes.prompt(f"Good. {words}.")])
        check("landed: admitted on the person's typed words", passed(create(asked=words)), "")
        subprocess.run(["git", "-C", str(checkout), "worktree", "add", "-q", str(tree),
                        "feature/7-x"], check=True, capture_output=True)
        holder.record(tree, "session-a")
        check("held: admitted on the person's typed words", passed(create(asked=words)), "")
        shapes.write_transcript(store / "-p" / "session-a.jsonl", [
            here, shapes.replied("The export drops rows. Should I file it?"),
            shapes.prompt("yes")])
        agreed = create(asked="yes", title="Export drops rows")
        check("held: admitted on a typed yes to the one question, whether to file the named work",
              passed(agreed), agreed[1][-300:])
        shapes.write_transcript(store / "-p" / "session-a.jsonl", [
            here, shapes.prompt(f"Good. {words}.")])
        abroad = create(asked=words, skills_root=other, cwd=other)
        check("⛔ and in another repository, on the same typed words", passed(abroad),
              abroad[1][-300:])
        unasked = create(skills_root=other, cwd=other)
        check("where without them it is refused, the item held elsewhere still found",
              refused(unasked), unasked[1][-300:])

        print("\n  a request, and a message that says nothing of filing, put to the person:")
        example, address = _filing_into_the_repository()
        stated_at = other / config.CONFIG_PATH
        stated_at.parent.mkdir(parents=True)
        stated_at.write_text(Path(example).read_text(encoding="utf-8"), encoding="utf-8")

        def file_as(asked: str, title: str = "Export drops rows", *more: str) -> tuple[int, str]:
            return create("session-a", asked, other, other, title, "--argument", "A body",
                          "--grouping-value", "0.1.0", "--no-check-paths", *more)

        def sent() -> bool:
            was = reached.exists()
            reached.unlink(missing_ok=True)
            return was

        def transcript(*records: Mapping[str, object]) -> None:
            shapes.write_transcript(store / "-p" / "session-a.jsonl", [here, *records])

        def printed(answer: tuple[int, str]) -> dict[str, object]:
            try:
                parsed: object = json.loads(answer[1])
            except ValueError:
                return {}
            return _mapping((_mapping(parsed) or {}).get("question")) or {}

        whether = shapes.replied("The export drops rows. Should I file it?")
        for asked in shapes.MISREAD:
            transcript(whether, shapes.prompt(asked))
            given = file_as(asked)
            check(f"{asked!r} reaches the host with no question", sent() and not printed(given),
                  given[1][-400:])

        asked, first, second = shapes.SILENT[0], "Export drops rows", "Import hangs"
        also = [found_work.ALSO_FLAG, second]
        transcript(shapes.prompt(asked))
        put = file_as(asked, first, *also)
        its = printed(put)
        read = found_work.read_its_question(its)
        check(f"words saying nothing of filing exit {ASKS_FIRST} with one question naming both "
              "titles and the tracker, and nothing reaches the host",
              put[0] == ASKS_FIRST and read is not None and read.titles == (first, second)
              and address in read.tracker and not sent(), put[1][-400:])
        came = [shapes.prompt(asked), shapes.put_question(its)]
        transcript(*came, shapes.answered(its, found_work.FILE_ALL), shapes.prompt("now the import"))
        for title in (first, second):
            agreed = file_as(asked, title)
            check(f"after one yes and a message about other work {title!r} reaches the host, the "
                  "answer printed", sent() and '"asked_answer"' in agreed[1], agreed[1][-400:])
        third = file_as(asked, "The word list is slow")
        check("⛔ and a third title is asked about", third[0] == ASKS_FIRST and not sent(),
              third[1][-300:])
        transcript(*came, shapes.answered(its, found_work.LEAVE_ALL))
        for title in (first, second):
            turned = file_as(asked, title)
            check(f"⛔ a no refuses {title!r}", turned[0] == 2 and not sent(), turned[1][-300:])

        transcript(shapes.prompt(asked))
        its = printed(file_as(asked))
        transcript(shapes.prompt(asked), shapes.put_question(its),
                   shapes.answered(its, shapes.TYPED_ANSWER))
        for title, passed_words in ((first, asked), (second, "file this bug too")):
            typed = file_as(passed_words, title)
            check(f"the answer issue 990 quotes, typed into the question, files {title!r} on "
                  f"{passed_words!r}", sent() and not printed(typed), typed[1][-400:])

        for flag, value in ((found_work.ASKED_FLAG, words), (found_work.ALSO_FLAG, second),
                            (deploy_checks.FLAG, "staging-1")):
            beside = subprocess.run(
                [sys.executable, os.path.abspath(port.__file__), "--invoke", "read_item",
                 "--argument", "1", flag, value],
                capture_output=True, text=True, timeout=60, check=False)
            check(f"`{flag}` is refused beside any other operation",
                  beside.returncode == 2 and flag in beside.stderr, beside.stderr)


def _never_refused(*_args: object, **_kwargs: object) -> found_work.Verdict:
    return found_work.Verdict()


def _filing_into_the_repository() -> tuple[str, str]:
    """An example whose tracker states no address of its own, and the repository it files into."""
    for example in _examples():
        configuration = _loaded()[os.path.basename(example)]
        repository = None if configuration.per_root("host.repo") else _word(
            configuration.get("host.repo"))
        if repository and tracker_named(Port(configuration)).endswith(f": {repository}"):
            return example, repository
    raise AssertionError("no example files into its own repository")


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
