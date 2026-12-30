#!/usr/bin/env python3
"""Hold a criterion only a deploy target can answer, and read what holds it.

The rule is `plugins/mjolnir/config/schema.md § 41 → A criterion only a deploy target can
answer`, which states it and the argument behind it, and is not restated here.

What is here is the part a carrier can hold: the record that keeps such a criterion on the item,
in a form the port reads before it writes a closing reference or the last status; which of the
held criteria a reading has answered; and whether a change's body still carries its plan whole.

⛔ **A comment is the record's only by its marker and its author.** A hold is a comment opening
with `HOLD_MARK`; a reading is one opening with `READING_MARK`, and it counts only where its author
wrote the hold it answers. Anyone who can comment can write a look-alike: one that holds is kept,
since holding is the safe direction, and one that would clear a hold is never counted.

Usage:
    held.py hold --item N --criterion TEXT --on TARGET [...]   hold each criterion on the item;
                                                                TARGET is a deploy target
    held.py read --item N                                       what is held, and what is unread
    held.py closing --item N                                    the closing reference, or withheld
    held.py reading --item N --id ID --verdict pass|fail --reading TEXT --by WHO
                                                                record a reading of one criterion
    held.py close --item N --change ADDRESS --criterion TEXT [...]
                                                                close an item whose change merged
                                                                and which waits only for a figure
                                                                over later sessions or merges
    held.py plan --body FILE                                    whether a body's plan is whole
    held.py --self-test                                         plant each refused shape

Exit status: 0 the answer was produced (`read`: every held criterion read passing; `close`: the
item is closed, or its tracker keeps a status and the last one is still to be asked for; `plan`:
the plan is whole), 1 the tracker, the host or the file could not be read or a write failed, 2 the
call was refused, 3 nothing is held on the item (`read`) or the tracker composes no reference
(`closing`), 4 a held criterion is unread or failing, the closing reference is withheld
(`closing`), no role this project maps reads it (`hold`), the change has not merged (`close`), or a
plan line stands outside the plan or unticked (`plan`).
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
from typing import Callable, Iterable, Optional, Protocol, Sequence, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser
from _held_lines import (  # noqa: E402
    CITATION, FAIL, HOLD_COLUMNS, HOLD_MARK, Held, PASS as PASS, READING_COLUMNS, READING_MARK,
    Reading, SESSIONS as SESSIONS, VERDICTS, _cell, _mapping, _members, _text, parse as parse,
)

TERMINAL = "terminal"
AUTOMATION = "automation"
# The writers § 4.2 names that never ask through the port, so its refusal does not reach them.
OUTSIDE_THE_PORT = (AUTOMATION, "never")
NO_READER = "no role this project maps"
READER = "the accepting role (`verify`)"
TASK = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[(?P<mark>[ xX])\]\s+(?P<text>.*)$")
CHANGE = re.compile(r"https?://[^\s/]+/[^\s/]+/[^\s/]+/pull/\d+")
MERGED = "MERGED"
HOST_TIMEOUT = 60
Host = Callable[[Sequence[str]], tuple[int, str]]
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
DECORATION = "*_` "


class Answer(Protocol):
    """What the port answers about one operation: the fields this carrier reads."""

    @property
    def performed(self) -> bool: ...
    @property
    def result(self) -> object: ...
    @property
    def detail(self) -> str: ...
    @property
    def refused(self) -> bool: ...
    @property
    def failed(self) -> bool: ...


class Tracker(Protocol):
    """The tracker port, as far as this carrier asks it anything."""

    def implements(self, operation: str) -> bool: ...
    def invoke(self, operation: str, *args: object, **kwargs: object) -> Answer: ...
    def state_is_the_record(self) -> bool: ...
    def status_named(self, role: str) -> str | None: ...
    def status_writer(self, role: str) -> str | None: ...
    def advance_to(self, role: str, *args: object) -> Answer: ...
    def closing_reference(self, item: object) -> Answer: ...


class Settings(Protocol):
    """The configuration, as far as this carrier reads it."""

    def get(self, path: str, default: reader.Value = None) -> reader.Value: ...


class Plan(TypedDict):
    """Where a body's task-list lines stand: the plan's heading, and every line outside or open."""

    heading: Optional[str]
    outside: list[str]
    unticked: list[str]


# --- the record's form -------------------------------------------------------


def _table(columns: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(_cell(one) for one in row) + " |" for row in rows]
    return lines


def render_hold(held: Sequence[Held]) -> str:
    """The comment a hold is: its marker first, then one row per criterion."""
    return "\n".join([
        HOLD_MARK,
        "",
        "Held past the merge: each criterion below is answered only after it, on a deploy "
        f"target, so the item does not read as complete until each has a passing reading ({CITATION}).",
        "",
        *_table(HOLD_COLUMNS, ((h["id"], h["criterion"], h["target"], h["reader"]) for h in held)),
    ])


def render_reading(reading: Reading) -> str:
    """The comment a reading is: its marker first, then its one row."""
    return "\n".join([
        READING_MARK,
        "",
        *_table(READING_COLUMNS, [(reading["id"], reading["verdict"], reading["reading"],
                                   reading["by"])]),
        "",
        f"Counted only from the author of the hold it answers ({CITATION}).",
    ])


def plan(body: str, collected: Iterable[str] = ()) -> Plan:
    """Where a body's plan lines stand.

    A plan line is a task-list line, bulleted or numbered, at any indent. The plan is the section
    holding the most of them, its sub-headings included, the shallowest and then the first on a
    tie; a task-list line outside it left the plan — except under a heading the project configures
    (§ 20), whose section is that section's and not the plan's.
    """
    configured = {_bare(one) for one in collected}
    stack: list[tuple[int, int, str]] = []
    lines: list[tuple[tuple[tuple[int, int, str], ...], str, bool]] = []
    fenced = False
    order = 0
    for line in body.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced:
            continue
        found = HEADING.match(line)
        if found:
            marks: str = found.group(1)
            title: str = found.group(2)
            stack = [one for one in stack if one[0] < len(marks)]
            order += 1
            stack.append((len(marks), order, title.strip()))
            continue
        task = TASK.match(line)
        if not task or any(_bare(one[2]) in configured for one in stack):
            continue
        said: str = task.group("text")
        mark: str = task.group("mark")
        lines.append((tuple(stack), said.strip(), mark == " "))
    if not lines:
        return {"heading": None, "outside": [], "unticked": []}
    sections = {one for path, _line, _unrun in lines for one in path}

    def rank(section: tuple[int, int, str]) -> tuple[int, int, int]:
        return (-sum(section in path for path, _line, _unrun in lines), section[0], section[1])

    chosen = min(sections, key=rank) if sections else None
    outside: list[str] = []
    unticked: list[str] = []
    for path, text, is_open in lines:
        if chosen is not None and chosen not in path:
            under = path[-1][2] if path else ""
            outside.append(f"{text} (under {under!r})" if under else text)
        elif is_open:
            unticked.append(text)
    return {"heading": chosen[2] if chosen else "", "outside": outside, "unticked": unticked}


def _bare(heading: str) -> str:
    return heading.strip().strip(DECORATION).strip().casefold()


def plan_refusal(found: Plan) -> Optional[str]:
    """Why a plan reads as not run, or `None` where it is whole and every line is ticked."""
    parts: list[str] = []
    if found["outside"]:
        parts.append("a plan line stands under a heading other than the plan's "
                     f"({found['heading']!r}), so it left the plan and is held as unrun: "
                     + "; ".join(found["outside"]))
    if found["unticked"]:
        parts.append("a plan line is unticked: " + "; ".join(found["unticked"]))
    if not parts:
        return None
    return " ".join(parts).rstrip(".") + (
        f". A criterion answered only after the merge is held on the item, never moved out of "
        f"the plan ({CITATION}).")


# --- the carrier --------------------------------------------------------------


def _configuration(skills_root: str) -> Settings:
    return reader.load(skills_root)


def _targets(configuration: Settings) -> list[str]:
    return [reader.as_text(one.get("name")) for one in reader.as_blocks(configuration.get("deploy"))]


def place_refusal(configuration: Settings, place: str) -> Optional[str]:
    """Why `place` is nowhere a criterion can be read after the change lands, or `None`.

    A place is a deploy target the project states.
    """
    if place == SESSIONS:
        return (f"`{SESSIONS}` is no place a criterion is read: an item closes when its change "
                "merges and waits for no figure over later sessions or later merges, so hold "
                "nothing for one")
    stated = _targets(configuration)
    if place in stated:
        return None
    return (f"`{place}` names no deploy target this project states "
            f"({', '.join(stated) or 'it states none'})")


def _reader(configuration: Settings) -> str:
    """The role that reads a criterion held on a deploy target, or that this project maps none."""
    return NO_READER if configuration.get("verify.carrier") in (None, "none") else READER


def _comments(tracker: Tracker, item: str) -> tuple[Optional[list[object]], str]:
    outcome = tracker.invoke("read_comments", item)
    if not outcome.performed:
        return None, outcome.detail
    return _members(_mapping(outcome.result).get("comments")), ""


def _identity(tracker: Tracker) -> Optional[str]:
    """Who the tracker authenticates as, or `None` where that could not be read."""
    if not tracker.implements("read_identity"):
        return None
    answer = tracker.invoke("read_identity")
    login = _text(_mapping(answer.result).get("login")) if answer.performed else ""
    return login or None


def _emit(report: dict[str, object]) -> None:
    print(json.dumps(report, indent=2, ensure_ascii=False))


def outside_the_port(tracker: Tracker) -> Optional[str]:
    """Where a tracker keeps a status and its last one is written outside the port, saying so."""
    writer = tracker.status_writer(TERMINAL)
    if tracker.state_is_the_record() or writer not in OUTSIDE_THE_PORT:
        return None
    return (f"the last status's writer is `{writer}`, which writes outside the port, so nothing "
            "here holds it: the item may read complete before its reading")


def hold(tracker: Tracker, configuration: Settings, item: str, criteria: Sequence[str],
         targets: Sequence[str]) -> int:
    for needed in ("read_comments", "comment"):
        if not tracker.implements(needed):
            _emit({"item": item, "held": [], "detail":
                   f"Refused: this tracker does not implement `{needed}`, so nothing a role "
                   "reads after the merge could hold the criterion. Nothing was written, and "
                   f"the merge ask says that nothing holds it ({CITATION})."})
            return 2
    if not criteria or len(criteria) != len(targets):
        _emit({"item": item, "held": [], "detail":
               "Refused: each `--criterion` is paired with the `--on` target it is read on."})
        return 2
    targets = [target.strip() for target in targets]
    # Where the project states no target, a person records the reading, so any other name holds.
    refused: list[str] = []
    for target in targets:
        if target == SESSIONS or _targets(configuration):
            reason = place_refusal(configuration, target)
            if reason and reason not in refused:
                refused.append(reason)
    if refused:
        _emit({"item": item, "held": [], "detail":
               f"Refused: {'; '.join(refused)}. Nothing was written ({CITATION})."})
        return 2
    comments, why = _comments(tracker, item)
    if comments is None:
        _emit({"item": item, "held": [], "detail": f"Not established: {why} Nothing was "
               "written: a hold written over comments nobody read may hold a criterion twice."})
        return 1
    record = parse(comments, _identity(tracker))
    known = {(h["criterion"].casefold(), h["target"]) for h in record["held"]}
    used = len(record["held"]) + len(record["retired"])
    read_by = _reader(configuration)
    fresh: list[Held] = []
    for criterion, target in zip(criteria, targets):
        if (" ".join(criterion.split()).casefold(), target) in known:
            continue
        fresh.append({"id": f"c{used + len(fresh) + 1}",
                      "criterion": " ".join(criterion.split()), "target": target,
                      "reader": read_by, "author": ""})
    if fresh:
        outcome = tracker.invoke("comment", item, render_hold(fresh))
        if not outcome.performed:
            _emit({"item": item, "held": [], "detail":
                   f"Not written: {outcome.detail} Read the item's comments before writing "
                   "the hold again."})
            return 1
    state_only = tracker.state_is_the_record()
    unmapped = list(criteria) if read_by == NO_READER else []
    _emit({
        "outside_the_port": outside_the_port(tracker),
        "item": item,
        "held": [dict(h) for h in fresh],
        "already_held": [dict(h) for h in record["held"]],
        "read_by": read_by,
        "closing": ("withheld: open/closed is this tracker's only record, so the body carries "
                    "no closing reference and the move that reads the last criterion closes "
                    "the item" if state_only else
                    "stays: the item may close at the merge, and no writer moves it to its last "
                    "status until each criterion reads passing"),
        "detail": (f"No role this project maps reads {unmapped} (`verify.carrier`), so nothing "
                   "reports them as covered: the merge ask says so, and a person records each reading."
                   if unmapped else
                   f"Held for {read_by}, which records each reading."),
    })
    return 4 if unmapped else 0


def read(tracker: Tracker, item: str) -> int:
    if not tracker.implements("read_comments"):
        _emit({"item": item, "held": [], "unread": [], "detail":
               "This tracker does not implement `read_comments`, so nothing can be held on the "
               f"item ({CITATION})."})
        return 3
    comments, why = _comments(tracker, item)
    if comments is None:
        _emit({"item": item, "detail": f"Not established: {why} An unread record is never "
               "read as none."})
        return 1
    record = parse(comments, _identity(tracker))
    _emit({"item": item, "held": [dict(h) for h in record["held"]],
           "retired": [dict(h) for h in record["retired"]],
           "readings": [dict(r) for r in record["readings"]],
           "unread": [dict(h) for h in record["unread"]],
           "ask": [f"{h['id']}: {h['criterion']} — read on {h['target']}, by {h['reader']}"
                   for h in record["unread"]]})
    if not record["held"]:
        return 3
    return 4 if record["unread"] else 0


def closing(tracker: Tracker, item: str) -> int:
    """The closing reference the body carries, or why it carries none."""
    outcome = tracker.closing_reference(item)
    _emit({"item": item, "reference": outcome.result if outcome.performed else None,
           "withheld": outcome.refused, "detail": outcome.detail})
    if outcome.performed:
        return 0
    if outcome.refused:
        return 4
    return 1 if outcome.failed else 3


def reading(tracker: Tracker, item: str, identifier: str, verdict: str, text: str,
            by: str) -> int:
    if verdict not in VERDICTS:
        _emit({"item": item, "detail": f"Refused: a verdict is one of {list(VERDICTS)}."})
        return 2
    comments, why = _comments(tracker, item)
    if comments is None:
        _emit({"item": item, "detail": f"Not established: {why} Nothing was written."})
        return 1
    login = _identity(tracker)
    if login is None:
        _emit({"item": item, "detail": "Not established: who this tracker authenticates as "
               "could not be read, and a reading counts only from that identity. Nothing was "
               f"written ({CITATION})."})
        return 1
    record = parse(comments, login)
    if not any(h["id"] == identifier for h in record["held"]):
        _emit({"item": item, "detail": f"Refused: no hold {login} wrote on item {item} names "
               f"`{identifier}` ({[h['id'] for h in record['held']]}). A hold counts only from "
               f"the identity this tracker authenticates as. Nothing was written ({CITATION})."})
        return 2
    written: Reading = {"id": identifier, "verdict": verdict, "reading": text, "by": by}
    outcome = tracker.invoke("comment", item, render_reading(written))
    if not outcome.performed:
        _emit({"item": item, "detail": f"Not written: {outcome.detail} Read the item's "
               "comments before writing the reading again."})
        return 1
    after = parse([*comments, {"author": login, "body": render_reading(written)}], login)
    moved = ("nothing: a criterion is still unread or failing" if after["unread"]
             else _clear(tracker, item)[1])
    _emit({"item": item, "recorded": dict(written),
           "unread": [dict(h) for h in after["unread"]], "moved": moved})
    return 4 if after["unread"] else 0


def render_unread(change: str, criteria: Sequence[str]) -> str:
    return "\n".join([
        f"The change of this item has merged: {change}. The merge closes the item. What is below "
        "was asked for over later sessions or later merges. It was not read to close the item, "
        "and this is not a pass: an item does not wait for later sessions or later merges.",
        "",
        *(f"- {' '.join(one.split())}" for one in criteria),
    ])


def _host(argv: Sequence[str]) -> tuple[int, str]:
    try:
        done = subprocess.run(list(argv), capture_output=True, text=True, timeout=HOST_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, f"{type(error).__name__}: {error}"
    return done.returncode, done.stdout if done.returncode == 0 else done.stderr.strip()


def _state(change: str, host: Host) -> tuple[Optional[str], str]:
    code, said = host(["gh", "pr", "view", change, "--json", "state"])
    if code != 0:
        return None, said[-500:]
    try:
        answer: object = json.loads(said or "null")
    except json.JSONDecodeError:
        return None, "the answer did not parse"
    return _text(_mapping(answer).get("state")) or None, "the answer names no state"


def close(tracker: Tracker, item: str, change: str, criteria: Sequence[str],
          host: Host = _host) -> int:
    if not CHANGE.fullmatch(change):
        _emit({"item": item, "detail": f"Refused: {change!r} is not the full address of a pull "
               "request, so whether it merged cannot be read. Nothing was written."})
        return 2
    for needed in ("read_comments", "comment"):
        if not tracker.implements(needed):
            _emit({"item": item, "detail": f"Refused: this tracker does not implement `{needed}`, "
                   "so nothing on the item could say that the figure was not read. Nothing was "
                   f"written ({CITATION})."})
            return 2
    comments, why = _comments(tracker, item)
    if comments is None:
        _emit({"item": item, "detail": f"Not established: {why} Nothing was written: a criterion "
               "held on a deploy target may be unread."})
        return 1
    login = _identity(tracker)
    unread = parse(comments, login)["unread"]
    if unread:
        _emit({"item": item, "unread": [dict(h) for h in unread], "moved": "nothing", "detail":
               "Not closed: a criterion held on a deploy target is unread or failing. Nothing was "
               f"written ({CITATION})."})
        return 4
    state, why = _state(change, host)
    if state != MERGED:
        _emit({"item": item, "moved": "nothing", "detail":
               (f"Not established: the host did not say whether {change} merged ({why})."
                if state is None
                else f"Not closed: {change} reads `{state}` on the host, so it has not merged.")
               + " Nothing was written."})
        return 1 if state is None else 4
    said = render_unread(change, criteria)
    entries = [_mapping(one) for one in comments]
    if login is None or not any(_text(one.get("author")) == login
                                and _text(one.get("body")).strip() == said for one in entries):
        outcome = tracker.invoke("comment", item, said)
        if not outcome.performed:
            _emit({"item": item, "detail": f"Not written: {outcome.detail} The item was not "
                   "moved. Read its comments before running this again."})
            return 1
    done, moved = _clear(tracker, item)
    asked = not tracker.state_is_the_record()
    _emit({"item": item, "not_read": list(criteria), "moved": moved, "ask_for_last_status": asked})
    return 0 if done or asked else 1


def _clear(tracker: Tracker, item: str) -> tuple[bool, str]:
    """What an item with no held criterion unread gets, and whether it was moved: on a state-only
    tracker it is closed.

    ⛔ Where the last status's writer is the merge's `automation`, the withheld reference was that
    writer's act, so the status is written here in its place. Any other writer is asked through the
    port as this carrier asks, and its refusal is reported. On a tracker that keeps a status it
    moves nothing: the last status's own writer may write it now.
    """
    if not tracker.state_is_the_record():
        return False, ("nothing: no held criterion is unread, so the last status's own writer "
                       "may write it now")
    word = tracker.status_named(TERMINAL)
    if word is None:
        return False, f"nothing: no status here maps the `{TERMINAL}` role"
    if tracker.status_writer(TERMINAL) == AUTOMATION:
        outcome = tracker.invoke("set_state", item, status=word)
        moved = f"closed: the item now reads `{word}`, in the withheld reference's place"
    else:
        outcome = tracker.advance_to(TERMINAL, item)
        moved = f"advanced: the item now reads `{word}`"
    return outcome.performed, moved if outcome.performed else f"not closed: {outcome.detail}"


class _Arguments(argparse.Namespace):
    """The command line, typed: every value argparse writes is named here."""

    self_test: bool = False
    skills_root: str = "."
    arm: Optional[str] = None
    item: str = ""
    criterion: list[str] = []
    on: list[str] = []
    id: str = ""
    verdict: str = ""
    reading: str = ""
    by: str = ""
    body: str = ""
    change: str = ""
    heading: list[str] = []


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--skills-root", default=".")
    sub = parser.add_subparsers(dest="arm")
    holding = sub.add_parser("hold")
    holding.add_argument("--item", required=True)
    holding.add_argument("--criterion", action="append")
    holding.add_argument("--on", action="append")
    reads = sub.add_parser("read")
    reads.add_argument("--item", required=True)
    closes = sub.add_parser("closing")
    closes.add_argument("--item", required=True)
    records = sub.add_parser("reading")
    records.add_argument("--item", required=True)
    records.add_argument("--id", required=True)
    records.add_argument("--verdict", required=True)
    records.add_argument("--reading", required=True)
    records.add_argument("--by", required=True)
    ends = sub.add_parser("close")
    ends.add_argument("--item", required=True)
    ends.add_argument("--change", required=True)
    ends.add_argument("--criterion", action="append", required=True)
    planning = sub.add_parser("plan")
    planning.add_argument("--body", required=True)
    planning.add_argument("--heading", action="append",
                          help="a heading the project configures (§ 20); read from the "
                               "configuration where none is given")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.arm == "plan":
        try:
            with open(args.body, encoding="utf-8") as handle:
                body = handle.read()
        except OSError as error:
            print(f"Not established: the body could not be read ({error}).")
            return 1
        found = plan(body, args.heading or configured_headings(args.skills_root))
        refusal = plan_refusal(found)
        _emit({**found, "whole": refusal is None, "detail": refusal or "the plan is whole"})
        return 4 if refusal else 0
    if args.arm is None:
        parser.print_help()
        return 2
    import _ports as port  # noqa: E402 -- the tracker is the port's, never a second client

    configuration = _configuration(args.skills_root)
    tracker = port.load(args.skills_root)
    if args.arm == "hold":
        return hold(tracker, configuration, args.item, args.criterion, args.on)
    if args.arm == "read":
        return read(tracker, args.item)
    if args.arm == "closing":
        return closing(tracker, args.item)
    if args.arm == "close":
        return close(tracker, args.item, args.change, args.criterion)
    return reading(tracker, args.item, args.id, args.verdict, args.reading, args.by)


def configured_headings(skills_root: str) -> list[str]:
    """The headings this project's `body_sections` configures, or none where it cannot be read."""
    try:
        configuration = _configuration(skills_root)
    except Exception:  # noqa: BLE001 -- an unreadable configuration configures no heading
        return []
    return [reader.as_text(one.get("heading"))
            for one in reader.as_blocks(configuration.get("body_sections"))]


# --- the suite ----------------------------------------------------------------


class _Outcome:
    def __init__(self, performed: bool, result: object = None, detail: str = "",
                 refused: bool = False) -> None:
        self.performed, self.result, self.detail = performed, result, detail
        self.refused, self.failed = refused, False


class _Tracker:
    """A tracker double: comments in a list, one identity, open/closed or a status."""

    def __init__(self, login: str, *, state_only: bool, writes: bool = True,
                 writer: str = AUTOMATION) -> None:
        self.login, self.state_only, self.writes = login, state_only, writes
        self.writer = writer
        self.comments: list[dict[str, str]] = []
        self.state = "open"
        self.advanced = False

    def implements(self, operation: str) -> bool:
        return self.writes or operation not in ("comment", "read_comments")

    def state_is_the_record(self) -> bool:
        return self.state_only

    def closing_reference(self, item: object) -> _Outcome:
        if self.state_only and parse(self.comments, self.login)["unread"]:
            return _Outcome(False, detail="withheld", refused=True)
        return _Outcome(True, f"Closes #{item}")

    def status_named(self, role: str) -> Optional[str]:
        return "closed" if role == TERMINAL else None

    def status_writer(self, role: str) -> Optional[str]:
        return self.writer if role == TERMINAL else None

    def advance_to(self, role: str, *args: object) -> _Outcome:
        self.advanced = True
        return _Outcome(False, detail=f"refused: `{self.writer}` writes `{role}`", refused=True)

    def invoke(self, operation: str, *args: object, **kwargs: object) -> _Outcome:
        if operation == "read_comments":
            return _Outcome(True, {"comments": list(self.comments)})
        if operation == "comment":
            self.comments.append({"author": self.login, "body": str(args[1])})
            return _Outcome(True)
        if operation == "read_identity":
            return _Outcome(True, {"login": self.login})
        if operation == "set_state":
            self.state = str(kwargs["status"])
            return _Outcome(True)
        return _Outcome(False, detail="absent")


class _Configuration:
    def __init__(self, values: dict[str, reader.Value]) -> None:
        self.values = values

    def get(self, path: str, default: reader.Value = None) -> reader.Value:
        return self.values.get(path, default)


def self_test() -> int:  # noqa: C901 -- one assertion per property, read in order
    failures: list[str] = []

    def check(label: str, condition: bool, detail: str = "") -> None:
        print(("ok   " if condition else "FAIL ") + label + (f" -- {detail}" if detail
                                                             and not condition else ""))
        if not condition:
            failures.append(label)

    quiet = open(os.devnull, "w", encoding="utf-8")
    real = sys.stdout

    def run(call: Callable[[], int]) -> int:
        sys.stdout = quiet
        try:
            return call()
        finally:
            sys.stdout = real

    staged = _Configuration({"deploy": [{"name": "staging"}], "verify.carrier": "skill"})
    tracker = _Tracker("builder", state_only=True)
    check("a hold is written and read back as unread",
          run(lambda: hold(tracker, staged, "7", ["the rerun answers on staging"], ["staging"])) == 0
          and run(lambda: read(tracker, "7")) == 4)
    check("the same criterion is not held twice",
          run(lambda: hold(tracker, staged, "7", ["the  rerun answers on staging"], ["staging"])) == 0
          and len(parse(tracker.comments, "builder")["held"]) == 1)
    two = _Configuration({"deploy": [{"name": "staging"}, {"name": "production"}],
                          "verify.carrier": "skill"})
    both = _Tracker("builder", state_only=True)
    check("and is held once for each target it is read on",
          run(lambda: hold(both, two, "7", ["it answers", "it answers"],
                           ["staging", "production"])) == 0
          and run(lambda: hold(both, two, "7", ["it answers"], ["production"])) == 0
          and [one["target"] for one in parse(both.comments, "builder")["held"]]
          == ["staging", "production"])
    check("a target the project does not state is refused",
          run(lambda: hold(tracker, staged, "7", ["x"], ["production"])) == 2)
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = hold(tracker, staged, "7", ["x", "y"], ["production", "nowhere"])
    check("⛔ and the refusal names every such target, not the first alone",
          code == 2 and "`production`" in said.getvalue() and "`nowhere`" in said.getvalue(),
          said.getvalue())
    check("a criterion with no target is refused",
          run(lambda: hold(tracker, staged, "7", ["x"], [])) == 2)
    check("a tracker that cannot read comments back holds nothing",
          run(lambda: hold(_Tracker("b", state_only=True, writes=False), staged, "7", ["x"],
              ["staging"])) == 2)
    unmapped = _Configuration({"deploy": [], "verify.carrier": "none"})
    check("a last status written outside the port is named, and one asked through it is not",
          outside_the_port(_Tracker("b", state_only=False)) is not None
          and outside_the_port(_Tracker("b", state_only=False, writer="deploy")) is None
          and outside_the_port(_Tracker("b", state_only=True)) is None)
    check("no role reading a target is said, never read as covered",
          run(lambda: hold(_Tracker("b", state_only=False), unmapped, "8", ["x"], ["anywhere"])) == 4)

    def answered(call: Callable[[], int]) -> tuple[int, dict[str, object]]:
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = call()
        loaded: object = json.loads(said.getvalue())
        return code, _mapping(loaded)

    def old_hold(*rows: tuple[str, str, str]) -> dict[str, str]:
        return {"author": "builder", "body": render_hold([
            {"id": one, "criterion": criterion, "target": target,
             "reader": "the starting role (`start`)", "author": ""}
            for one, criterion, target in rows])}

    nowhere = _Configuration({"deploy": [], "verify.carrier": "skill"})
    named = _Configuration({"deploy": [{"name": SESSIONS}], "verify.carrier": "skill"})
    for where, configuration in (("stated targets", staged), ("no target", nowhere),
                                 ("a target of that name", named)):
        for word in (SESSIONS, f" {SESSIONS} "):
            double = _Tracker("builder", state_only=True)
            check(f"⛔ a hold on {word!r} is refused and writes nothing, with {where}",
                  run(lambda: hold(double, configuration, "7", ["the share fell"], [word])) == 2
                  and double.comments == [])
        check(f"and it is no place for the built check either, with {where}",
              "no place" in (place_refusal(configuration, SESSIONS) or ""))
    double = _Tracker("builder", state_only=True)
    check("⛔ and beside a stated target neither is written",
          run(lambda: hold(double, staged, "7", ["it answers", "the share fell"],
                           ["staging", SESSIONS])) == 2 and double.comments == [])
    double = _Tracker("builder", state_only=True)
    check("any other name holds where the project states no target",
          run(lambda: hold(double, nowhere, "7", ["it answers"], ["anywhere"])) == 0
          and [h["target"] for h in parse(double.comments, "builder")["held"]] == ["anywhere"])
    check("a place is a stated target and no other name, a project stating none included",
          place_refusal(staged, "staging") is None
          and "names no deploy target" in (place_refusal(staged, "production") or "")
          and "names no deploy target" in (place_refusal(nowhere, "anywhere") or ""))

    figure = ("c1", "the share fell", SESSIONS)
    for label, comments in (("no hold", []), ("an old row for a later figure", [old_hold(figure)])):
        double = _Tracker("builder", state_only=True)
        double.comments = comments
        code, said_now = answered(lambda: closing(double, "7"))
        check(f"with {label} the closing reference is given",
              (code, said_now["reference"]) == (0, "Closes #7"), str(said_now))
        code, said_now = answered(lambda: read(double, "7"))
        check(f"and with {label} nothing reads as held",
              code == 3 and said_now["held"] == [] and said_now["unread"] == []
              and len(_members(said_now["retired"])) == len(comments), str(said_now))
    double = _Tracker("builder", state_only=True)
    double.comments = [old_hold(figure)]
    check("⛔ a reading of an old row is refused, so it closes nothing",
          run(lambda: reading(double, "7", "c1", PASS, "26 to 18", "me")) == 2
          and double.state == "open" and len(double.comments) == 1)

    for criterion in ("the rerun answers", "the share fell"):
        double = _Tracker("builder", state_only=True)
        double.comments = [old_hold(figure), {"author": "builder", "body": render_reading(
            {"id": "c1", "verdict": PASS, "reading": "26 to 18", "by": "the starting role"})}]
        run(lambda: hold(double, staged, "7", [criterion], ["staging"]))
        code, said_now = answered(lambda: read(double, "7"))
        unread = [_mapping(one) for one in _members(said_now["unread"])]
        check(f"⛔ an old passing reading does not clear a new hold on {criterion!r}",
              code == 4 and [(one["id"], one["criterion"]) for one in unread]
              == [("c2", criterion)], str(said_now))

    change = "https://host.example/o/r/pull/9"

    def merged(_argv: Sequence[str]) -> tuple[int, str]:
        return 0, '{"state": "MERGED"}'

    for label, address, answer, expected in (
            ("no address of a change", "", (0, '{"state": "MERGED"}'), 2),
            ("a change still open", change, (0, '{"state": "OPEN"}'), 4),
            ("a change closed without a merge", change, (0, '{"state": "CLOSED"}'), 4),
            ("a host that did not answer", change, (1, "no route"), 1),
            ("an answer with no state", change, (0, "[]"), 1)):
        double = _Tracker("builder", state_only=True)
        double.comments = [old_hold(figure)]
        check(f"⛔ with {label} it writes and closes nothing",
              run(lambda: close(double, "7", address, ["the share fell"], lambda _argv: answer))
              == expected and double.state == "open" and len(double.comments) == 1)
    double = _Tracker("builder", state_only=True)
    double.comments = [old_hold(figure)]
    check("an item waiting for a later figure alone is closed, with one comment saying why",
          run(lambda: close(double, "7", change, ["the share fell"], merged)) == 0
          and double.state == "closed" and len(double.comments) == 2
          and all(one in double.comments[1]["body"]
                  for one in (change, "the share fell", "It was not read")))
    check("and closing it again writes no second comment",
          run(lambda: close(double, "7", change, ["the share fell"], merged)) == 0
          and len(double.comments) == 2)
    double = _Tracker("builder", state_only=True)
    double.comments = [old_hold(figure, ("c2", "it answers", "staging"))]
    check("⛔ while a deploy-target criterion is unread it writes and closes nothing",
          run(lambda: close(double, "7", change, ["the share fell"], merged)) == 4
          and double.state == "open" and len(double.comments) == 1)
    double = _Tracker("builder", state_only=False)
    code, said_now = answered(lambda: close(double, "7", change, ["the share fell"], merged))
    check("on a tracker keeping a status it writes the comment and leaves the move to the port",
          code == 0 and said_now["ask_for_last_status"] is True and double.state == "open"
          and not double.advanced and len(double.comments) == 1, str(said_now))
    double = _Tracker("builder", state_only=True, writer="deploy")
    check("a close the port refuses is not read as made",
          run(lambda: close(double, "7", change, ["the share fell"], merged)) == 1
          and double.state == "open")
    check("a tracker that cannot write a comment closes nothing",
          run(lambda: close(_Tracker("b", state_only=True, writes=False), "7", change,
                            ["the share fell"], merged)) == 2)

    fallen = _Tracker("builder", state_only=True)
    run(lambda: hold(fallen, staged, "7", ["it answers"], ["staging"]))
    run(lambda: reading(fallen, "7", "c1", PASS, "it did", "the accepting role"))
    check("⛔ a criterion read failing after a pass holds the item again",
          run(lambda: reading(fallen, "7", "c1", FAIL, "it did not", "the accepting role")) == 4
          and len(parse(fallen.comments, "builder")["unread"]) == 1)

    spoofed = _Tracker("builder", state_only=True)
    run(lambda: hold(spoofed, staged, "7", ["the rerun answers on staging"], ["staging"]))
    spoofed.comments.append({"author": "outsider", "body": render_reading(
        {"id": "c1", "verdict": PASS, "reading": "fine", "by": "outsider"})})
    check("a look-alike reading from another identity does not clear a hold",
          len(parse(spoofed.comments, "builder")["unread"]) == 1)
    spoofed.comments.append({"author": "outsider", "body": render_hold(
        [{"id": "c1", "criterion": "more", "target": "t", "reader": "r", "author": ""}])})
    spoofed.comments.append({"author": "outsider", "body": render_reading(
        {"id": "c1", "verdict": PASS, "reading": "fine", "by": "outsider"})})
    check("a look-alike hold reusing an id, then its reading, clears nothing",
          [h["id"] for h in parse(spoofed.comments, "builder")["unread"]] == ["c1"])
    check("a look-alike hold from another identity holds nothing",
          [h["author"] for h in parse(spoofed.comments, "builder")["held"]] == ["builder"])
    check("where the identity is unread, every hold holds and no reading clears",
          len(parse(spoofed.comments)["unread"]) == 2)
    quoted = _Tracker("builder", state_only=True)
    quoted.comments.append({"author": "builder", "body": "As said: " + HOLD_MARK})
    check("a marker that does not open the comment is no record",
          parse(quoted.comments, "builder")["held"] == [])

    check("the closing reference is withheld while a criterion is unread",
          run(lambda: closing(tracker, "7")) == 4)
    check("a reading by another identity is refused",
          run(lambda: reading(_Tracker("other", state_only=True), "7", "c1", PASS, "x", "y")) == 2)
    other = _Tracker("other", state_only=True)
    other.comments = list(tracker.comments)
    check("a reading by an identity that wrote no hold is refused",
          run(lambda: reading(other, "7", "c1", PASS, "read", "me")) == 2 and other.state == "open")
    check("an unknown verdict is refused",
          run(lambda: reading(tracker, "7", "c1", "maybe", "x", "y")) == 2)
    check("a failing reading keeps the item open",
          run(lambda: reading(tracker, "7", "c1", FAIL, "the rerun failed", "the accepting role")) == 4
          and tracker.state == "open")
    check("the last passing reading closes the item on a state-only tracker",
          run(lambda: reading(tracker, "7", "c1", PASS, "the rerun passed", "the accepting role")) == 0
          and tracker.state == "closed" and run(lambda: read(tracker, "7")) == 0
          and run(lambda: closing(tracker, "7")) == 0)
    board = _Tracker("builder", state_only=False)
    run(lambda: hold(board, staged, "7", ["x"], ["staging"]))
    check("on a tracker keeping a status, the last reading moves nothing",
          run(lambda: reading(board, "7", "c1", PASS, "read", "role")) == 0 and board.state == "open")
    check("an item holding nothing reads so", run(lambda: read(_Tracker("b", state_only=True), "7")) == 3)

    escaped = render_hold([{"id": "c1", "criterion": "a | b", "target": "t", "reader": "r",
                            "author": ""}])
    check("a pipe in a criterion survives the table",
          parse([{"author": "a", "body": escaped}], "a")["held"][0]["criterion"] == "a | b")

    whole = "## Summary\n\nWhy.\n\n## Test plan\n\n- [x] ran it\n- [x] ran that\n"
    check("a whole, ticked plan is run", plan_refusal(plan(whole)) is None)
    moved = whole + "\n## After deploy\n\n- [ ] rerun against the served stack\n"
    found = plan(moved)
    check("a plan line under an uncollected heading is held as unrun",
          found["outside"] == ["rerun against the served stack (under 'After deploy')"]
          and plan_refusal(found) is not None)
    check("an unticked plan line holds the plan",
          plan_refusal(plan(whole + "- [ ] not yet\n")) is not None)
    check("a configured section's task lines are that section's",
          plan_refusal(plan(whole + "\n## Deploy steps\n\n- [x] migrate\n",
                            ["**Deploy steps**"])) is None)
    check("a task line inside a fence is no plan line",
          plan_refusal(plan(whole + "\n## Notes\n\n```\n- [ ] example\n```\n")) is None)
    check("a numbered or nested plan line moved out is still read",
          len(plan(whole + "\n## After deploy\n\n1. [ ] rerun\n    - [ ] nested\n")["outside"])
          == 2)
    check("a plan split into sub-headings is one plan",
          plan_refusal(plan("## Summary\n\nWhy.\n\n## Test plan\n\n### Host runs\n\n- [x] a\n"
                            "\n### Local\n\n- [x] b\n- [x] c\n")) is None)
    for writer, closes in ((AUTOMATION, True), ("deploy", False)):
        last = _Tracker("builder", state_only=True, writer=writer)
        run(lambda: hold(last, staged, "7", ["x"], ["staging"]))
        run(lambda: reading(last, "7", "c1", PASS, "read", "role"))
        check(f"the last reading closes in the reference's place only where `{writer}` is "
              "not asked through the port",
              (last.state == "closed") == closes and last.advanced != closes)
    quiet.close()
    print(f"\n{len(failures)} failed" if failures else "\nevery property holds")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
