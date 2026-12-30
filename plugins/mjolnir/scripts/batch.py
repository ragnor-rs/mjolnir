#!/usr/bin/env python3
"""What a deploy's batch command is handed, and what its answer is matched against.

⛔ **The rule is § 33's** -- `../config/schema.md`, under *What the batch command is handed* -- and
this module states none of it. What is here is what the deploying role should not do by eye:

  * **The handed set** -- the backlog read through the port's `search_items` (§ 3), each item
    placed against `statuses` by the port, and the ones holding the roles a purpose hands kept.
  * **The run** -- the project's own command, resolved by the reader with the run's target,
    commit, grouping value and choices put in place, run once per purpose with the handed
    identifiers on its input.
  * **The match** -- what it printed against what it was handed, naming both differences.

⚠️ **Nothing here advances, holds or decides.** The carried set is a candidate list: the role
reads each item's role again where it advances it, and whether a precondition holds the target
is the role's reading of the answer rather than this module's verdict.

Usage:
    batch.py run --target NAME [--commit SHA] [--grouping-value VALUE] [--choose NAME=VALUE ...]
                 [--purpose check]
    batch.py --self-test

Exit status: 0 answered; 2 the configuration, the backlog or the command could not be read or
run; 3 the target carries no batch. ⛔ An answer naming nothing carried is 0 and not 3: a command
that found nothing and a target with no command are not one statement.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
from typing import Callable, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402 -- the one reader of the surface
import _ports as port  # noqa: E402 -- the one door to a tracker

ANSWERED, UNREADABLE, NO_BATCH = 0, 2, 3

# The bound on the backlog read. ⛔ Carried rather than left to an implementation's default,
# which an ordinary backlog fills -- and a handed set cut by a bound reads as a complete one.
LIMIT = 1000

# How long a project's batch command may run. It reads and prints; a deploy is not waiting
# on a build here.
TIMEOUT = 300


class Stop(Exception):
    """A stop this module names, rather than a traceback a caller reads."""


class Backlog(TypedDict):
    """The backlog as `backlog` read it: each item placed, unplaced or left out."""

    at_limit: bool
    excluded: list[config.Block]
    placed: list[config.Block]
    unplaced: list[config.Block]
    # Each placed item as the tracker answered it, by identifier, so a purpose can read its type.
    answered: dict[str, config.Value]


# A project's own command run whole: the command, the directory, what is on its input -- and
# its exit status, what it printed and what it said.
Runner = Callable[[str, str, str], "tuple[int, str, str]"]


def _key(word: str) -> str:
    """One identifier as two answers compare it: `#12` and `12` are one item."""
    return word.strip().lstrip("#").casefold()


def _item(entry: config.Block) -> str:
    """The identifier `backlog` wrote on one entry."""
    return config.as_text(entry.get("item"))


def _placed_each(
    tracker: port.Port, ladder: list[str], items: list[config.Value],
    excludes: config.Block | None,
) -> config.Block:
    """Each item placed against its own type's first role, under a workflow per type (§ 4.2).

    ⛔ Not the project-wide first role: a type whose workflow maps none at it would come back
    unplaced, and so be neither handed nor reported. An unread type is placed on the project-wide
    role, where `short_of` reports it unanswered with the reason.
    """
    got: dict[str, list[config.Value]] = {"placed": [], "unanswered": [], "excluded": []}
    for one in items:
        try:
            own = tracker.roles(one) or ladder
        except port.TypeUnread:
            own = ladder
        answer = config.as_block(tracker.short_of(own[0], [one], excludes))
        for key, kept in got.items():
            kept.extend(config.as_list(answer.get(key) or []))
    return {key: list(kept) for key, kept in got.items()}


def backlog(tracker: port.Port, excludes: config.Block | None = None) -> Backlog | None:
    """Every item the tracker holds, placed against `statuses`, or None where it cannot be read.

    ⛔ **None is the absent capability and never an empty backlog.** A search that failed is a
    stop; a tracker with no search takes § 33's fallback, which the answer names.

    ⛔ **An item the target's `excludes` names is left out here, before any purpose hands
    anything**, so it is neither held against a bar nor advanced -- and it is kept under
    `excluded` with what left it out, which the answer reports.
    """
    outcome = tracker.invoke("search_items", limit=LIMIT)
    if outcome.failed:
        raise Stop(f"the backlog could not be read -- {outcome.detail}")
    if not outcome.performed:
        return None
    answer = config.as_block(config.as_value(outcome.result or {}))
    items = list(config.as_list(answer.get("items") or []))
    ladder = tracker.roles()
    # ⚠️ Any role places every item: what is read off the answer is each item's own
    # role, and the bar the first role sets is one nothing here reads.
    placed = (
        {} if not ladder or not items
        else _placed_each(tracker, ladder, items, excludes) if tracker.differs_by_type()
        else tracker.short_of(ladder[0], items, excludes)
    )
    return {
        "at_limit": bool(answer.get("at_limit")),
        "excluded": [
            {"item": str(one.get("item")), "title": one.get("title"), "by": one["by"]}
            for one in config.as_blocks(placed.get("excluded") or [])
        ],
        "placed": [
            {"item": str(one["item"]), "title": one.get("title"), "role": one["role"]}
            for one in config.as_blocks(placed.get("placed") or [])
            if one.get("item") is not None
        ],
        "unplaced": [
            {"item": str(one.get("item")), "title": one.get("title"), "word": one.get("word")}
            for one in config.as_blocks(placed.get("unanswered") or [])
        ],
        "answered": {str(port.identity_of(one)): one for one in items},
    }


def handed_roles(
    tracker: port.Port, resolved: config.Block, purpose: str, item: object = None
) -> list[str]:
    """The roles § 33 hands the command for one purpose -- on `item`'s own type's ladder,
    handed one (§ 4.2). Raises `port.TypeUnread` where that type is unread."""
    if purpose == config.ADVANCE:
        return tracker.roles_before(config.as_text(resolved["advances"]), item)[-1:]
    if purpose == config.PRECONDITION:
        return tracker.roles_before(config.as_text(resolved["requires_role"]), item)
    if purpose == config.CHECK:
        return tracker.roles(item)
    return []


def _held_on_own_ladder(
    tracker: port.Port, resolved: config.Block, purpose: str, entry: config.Block,
    answered: config.Value,
) -> bool:
    """Whether one placed item stands in a role its own type's ladder hands (§ 4.2)."""
    try:
        return entry["role"] in handed_roles(tracker, resolved, purpose, answered)
    except port.TypeUnread:
        return False


def _ran(command: str, where: str, given: str) -> tuple[int, str, str]:
    """Run a project's own command in its root, whole, with the identifiers on its input."""
    done = subprocess.run(
        command, shell=True, cwd=where, input=given, capture_output=True, text=True,
        timeout=TIMEOUT,
    )
    return done.returncode, done.stdout, done.stderr


def answer(tracker: port.Port, resolved: config.Block, read: Backlog | None,
           run: Runner = _ran) -> config.Block:
    """Every purpose run and matched, over a backlog already read."""
    rows: list[config.Block] = []
    out: config.Block = {
        "target": resolved["target"],
        "commit": resolved["commit"],
        "choices": resolved["choices"],
        "backlog": (
            "unread: this tracker has no search, so the command is the batch's only source "
            "of candidates, nothing it left out can be named, and nothing the target's "
            "`excludes` would leave out could be found (§ 33)"
            if read is None
            else ("read, at its bound, so the handed set may be short" if read["at_limit"]
                  else "read whole")
        ),
        "excluded": None if read is None else [*read["excluded"]],
        "purposes": [],
    }
    for one in config.as_blocks(resolved["purposes"]):
        purpose = config.as_text(one["purpose"])
        roles = handed_roles(tracker, resolved, purpose)
        typed = tracker.differs_by_type()
        # ⛔ Under a workflow per item type each item is drawn on its own type's ladder: the
        # role before `advances` is that list's, which the project-wide one may not share.
        handed = (
            None if read is None
            else [
                entry for entry in read["placed"]
                if purpose == config.CHECK
                or (_held_on_own_ladder(tracker, resolved, purpose, entry,
                                        read["answered"].get(_item(entry)))
                    if typed else entry["role"] in roles)
            ]
        )
        typed_out: list[config.Block] = []
        if handed is not None and read is not None and purpose == config.ADVANCE and typed:
            advances = config.as_text(resolved["advances"])
            kept: list[config.Block] = []
            for entry in handed:
                why = tracker.deploy_moves(advances, read["answered"].get(_item(entry)))
                if why is None:
                    kept.append(entry)
                else:
                    typed_out.append({"item": entry["item"], "by": why})
            handed = kept
        given = "".join(f"{entry['item']}\n" for entry in handed or [])
        command, runs_at = config.as_text(one["command"]), config.as_text(one["runs_at"])
        if one.get("reachable") is False:
            raise Stop(f"the batch command's directory {one['runs_at']!r} is not there")
        try:
            status, printed, said = run(command, runs_at, given)
        except (OSError, subprocess.SubprocessError) as broken:
            raise Stop(f"the batch command could not be run for the {purpose}: {broken}") from None
        if status != 0:
            raise Stop(
                f"the batch command exited {status} for the {purpose}, so what it carries is "
                f"unread rather than nothing: {said.strip() or 'no stderr'}"
                + ("" if purpose != config.CHECK else
                   f". The command is `deploy[].batch` of the target {resolved['target']!r}, and "
                   "it has to answer the purpose `check` (§ 33)")
            )
        returned = list(dict.fromkeys(
            (line.strip() for line in printed.splitlines() if line.strip()), True))
        got = {_key(word) for word in returned}
        row: config.Block = {
            "purpose": purpose,
            "command": one["command"],
            "runs_at": one["runs_at"],
            "handed_roles": [*roles],
            "returned": [*returned],
            "left_out_by_type": [*typed_out],
        }
        if handed is None or read is None:
            row["carried"] = [*returned]
            row["not_returned"] = None
            row["not_handed"] = None
        else:
            held = {_key(_item(entry)) for entry in handed}
            row["handed"] = [entry["item"] for entry in handed]
            row["carried"] = [word for word in returned if _key(word) in held]
            row["not_returned"] = [entry for entry in handed if _key(_item(entry)) not in got]
            row["not_handed"] = [word for word in returned if _key(word) not in held]
            row["unplaced_returned"] = [
                entry for entry in read["unplaced"] if _key(_item(entry)) in got
            ]
        rows.append(row)
        out["purposes"] = [*rows]
    return out


def _named(args: argparse.Namespace, name: str) -> str | None:
    """One optional text argument of the command line, None where it was not given."""
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def run(args: argparse.Namespace, tracker: port.Port, resolved_by: config.Config | None = None,
        ran: Runner = _ran) -> int:
    """`run`, over whichever tracker and reader it was handed."""
    chosen: object = args.choose
    target = _named(args, "target") or ""
    resolved = (resolved_by or config.load(_named(args, "skills_root") or ".")).deploy_batch(
        target, config.as_texts(config.as_value(chosen)) if chosen is not None else None,
        _named(args, "commit"), _named(args, "grouping_value"), _named(args, "purpose"),
    )
    if resolved["batch"] is None:
        print(f"The target {target!r} carries no batch (§ 33), so nothing is handed "
              "and nothing is matched.")
        return NO_BATCH
    excludes = resolved.get("excludes")
    read = backlog(tracker, excludes if isinstance(excludes, dict) else None)
    print(json.dumps(answer(tracker, resolved, read, ran), indent=2, ensure_ascii=False))
    return ANSWERED


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="what")
    running = sub.add_parser("run")
    running.add_argument("--skills-root", default=".")
    running.add_argument("--target", required=True, help="the target's `name` (§ 33)")
    running.add_argument("--commit", help="the commit this deploy serves, as the run read it")
    running.add_argument("--choose", action="append", metavar="NAME=VALUE",
                         help="one of the run's choices, exactly as the go shows it")
    running.add_argument("--grouping-value", metavar="VALUE",
                         help="the grouping's own value the go names, for a command "
                         "placing {deploy:grouping}")
    running.add_argument("--purpose", choices=(config.CHECK,),
                         help="run the command for this purpose alone, which no deploy derives")
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        return self_test()
    what: object = args.what
    if what is None:
        parser.error("`run` is needed")
    try:
        return run(args, port.load(_named(args, "skills_root") or "."))
    except (Stop, config.ConfigError, OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return UNREADABLE


# --- the suite -------------------------------------------------------------

def self_test() -> int:
    from contextlib import redirect_stdout

    failures = 0

    def check(label: str, condition: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if condition else 'FAIL'}  {label}"
              + ("" if condition else f": {detail}"))
        failures += not condition

    # ⛔ The one shipped example whose code root is the directory it sits in, so a command run
    # here runs somewhere real; its own ladder is what every role below is read off.
    shipped_at = os.path.join(config.EXAMPLES, "github-projects.yaml")
    with open(shipped_at, encoding="utf-8") as handle:
        shipped = config.as_block(config._load_yaml(handle.read(), shipped_at))
    statuses = config.as_blocks(shipped["statuses"])
    ladder = [config.as_text(status["role"]) for status in statuses]
    words = {config.as_text(status["role"]): status["name"] for status in statuses}
    first, early, landed, last = ladder[0], ladder[1], ladder[-2], ladder[-1]

    def reader(**target: config.Value) -> config.Config:
        data = dict(shipped)
        entry: config.Block = {
            "name": "a-target", "not_live": True, "invoke": "command", "command": "a-command",
            "advances": last, "grouping": "none", "requires_role": "none", "publishes": False,
            "batch": "a-batch {deploy:purpose}", **target,
        }
        data["deploy"] = [{key: value for key, value in entry.items() if value is not None}]
        return config.load_text(config._dump_yaml(data), config.EXAMPLES)

    asked: list[int] = []

    def tracker(configuration: config.Config, items: list[config.Block] | None = None, *,
                failing: bool = False, at_limit: bool = False) -> port.Port:
        def search(terms: object = None, *, labels: object = None, fields: object = None,
                   limit: int = 100) -> config.Block:
            asked.append(limit)
            if failing:
                raise port.HostUnavailable("planted")
            listed: list[config.Value] = []
            listed.extend(items or [])
            return {"items": listed, "at_limit": at_limit, "limit": limit}
        return port.Port(configuration, port.port_spec(), adapter=port.Adapter(
            {} if items is None and not failing else {"search_items": search}))

    def item(number: int, role: str) -> config.Block:
        return {"number": number, "title": f"item {number}", "status": words[role]}

    backlog_items: list[config.Block] = [
        item(1, first), item(2, early), item(3, landed), item(4, landed),
        item(5, last), {"number": 6, "title": "unplaced", "status": "no-such"}]
    runs: list[tuple[str, str, str]] = []

    def printing(*lines: str, status: int = 0) -> Runner:
        def ran(command: str, where: str, given: str) -> tuple[int, str, str]:
            runs.append((command, where, given))
            return status, "".join(f"{line}\n" for line in lines), "planted stderr"
        return ran

    def answered(configuration: config.Config, ran: Runner,
                 items: list[config.Block] | None = backlog_items, commit: str | None = None,
                 choose: list[str] | None = None, failing: bool = False,
                 at_limit: bool = False, purpose: str | None = None) -> config.Block:
        resolved = configuration.deploy_batch("a-target", choose, commit, purpose=purpose)
        subject = tracker(configuration, items, failing=failing, at_limit=at_limit)
        return answer(subject, resolved,
                      backlog(subject, config.as_block(resolved["excludes"])), ran)

    def rows(got: config.Block) -> list[config.Block]:
        """The rows of an answer, one per purpose."""
        return config.as_blocks(got["purposes"])

    def stopped(call: Callable[[], object]) -> bool:
        try:
            call()
        except Stop:
            return True
        return False

    print("What the command is handed:")
    runs.clear()
    got = answered(reader(), printing("3", "#5", "9"))
    advance = rows(got)[0]
    check("the bound is this module's own", asked[-1] == LIMIT, asked)
    check("an advance hands the items in the role immediately before the one it advances to",
          advance["handed_roles"] == [landed] and advance["handed"] == ["3", "4"], advance)
    check("the handed identifiers arrive on the command's input, one per line",
          runs[-1][2] == "3\n4\n", runs)
    check("and the purpose reaches the command where it places it",
          runs[-1][0] == "a-batch advance", runs)
    check("the command runs in the directory the reader resolved",
          runs[-1][1] == os.path.normpath(os.path.join(config.EXAMPLES, ".")), runs)

    print("What its answer is matched against:")
    check("what it returned and was handed is carried", advance["carried"] == ["3"], advance)
    check("an item in the role it did not return is named, with its title",
          advance["not_returned"] == [{"item": "4", "title": "item 4", "role": landed}], advance)
    check("an identifier it returned and was not handed is named",
          advance["not_handed"] == ["#5", "9"], advance)
    check("a returned identifier is matched whether or not it carries a `#`",
          rows(answered(reader(), printing("#3")))[0]["carried"] == ["#3"])
    got = answered(reader(), printing("6"))
    check("a returned item the port could not place is named as unplaced",
          [one["item"] for one in config.as_blocks(rows(got)[0]["unplaced_returned"])] == ["6"],
          got)

    print("A workflow per item type (§ 4.2):")
    typing = config.as_block(config.as_block(shipped["work_item"])["type"])
    prefix, kinds = config.as_text(typing.get("label_prefix")), config.as_texts(typing["values"])
    own, other = kinds[-1], kinds[0]
    shipped_kept = shipped
    shipped = {**shipped, "work_item": {
        **config.as_block(shipped["work_item"]),
        "type": {**typing, config.STATUSES_BY_TYPE: {own: [
            {"name": words[landed], "role": landed, "writer": "automation"},
            {"name": words[last], "role": last, "writer": "orderer"}]}}}}
    typed_items: list[config.Block] = [
        {**item(3, landed), "labels": [f"{prefix}{own}"]},
        {**item(4, landed), "labels": [f"{prefix}{other}"]},
    ]
    advance = rows(answered(reader(), printing("4"), items=typed_items))[0]
    check("an advance never hands an item whose type's workflow the deploy does not move",
          advance["handed"] == ["4"]
          and [one["item"] for one in config.as_blocks(advance["left_out_by_type"])] == ["3"]
          and "`orderer`" in str(advance["left_out_by_type"]), advance)
    check("and a type with no workflow of its own is handed as before",
          advance["carried"] == ["4"], advance)
    shipped = {**shipped, "work_item": {
        **config.as_block(shipped["work_item"]),
        "type": {**typing, config.STATUSES_BY_TYPE: {own: [
            {"name": words[first], "role": first, "writer": "procedure"},
            {"name": words[last], "role": last, "writer": "deploy"}]}}}}
    advance = rows(answered(reader(), printing("3", "4"), items=[
        {**item(3, first), "labels": [f"{prefix}{own}"]},
        {**item(4, landed), "labels": [f"{prefix}{other}"]},
    ]))[0]
    check("⛔ an item is drawn from the role before the advance on its own type's ladder",
          advance["handed"] == ["3", "4"] and advance["left_out_by_type"] == [], advance)
    shipped = shipped_kept

    print("The precondition:")
    runs.clear()
    got = answered(reader(requires_role=landed), printing("1", "3"))
    purposes = {config.as_text(row["purpose"]): row for row in rows(got)}
    check("a bar over no grouping runs the command a second time, for the precondition",
          list(purposes) == ["advance", "precondition"], got)
    bar: config.Block = purposes.get("precondition", {})
    check("it hands every item short of the bar, never only the ones the advance draws from",
          bar.get("handed_roles") == [first, early] and bar.get("handed") == ["1", "2"], bar)
    check("and what it returns of those is what holds the target",
          bar.get("carried") == ["1"], bar)
    check("the purpose is told apart on the command line",
          [one[0] for one in runs] == ["a-batch advance", "a-batch precondition"], runs)

    print("The check of a whole target:")
    runs.clear()
    got = answered(reader(requires_role=landed), printing("1", "5", "6"), purpose=config.CHECK,
                   at_limit=True)
    whole = rows(got)[0]
    check("a check hands every placed item in any role, an accepted one included, and runs alone",
          len(rows(got)) == 1 and whole["handed"] == ["1", "2", "3", "4", "5"]
          and whole["carried"] == ["1", "5"] and runs[-1][0] == "a-batch check", got)
    check("and names the item it could not place and the bound it read at",
          [one["item"] for one in config.as_blocks(whole["unplaced_returned"])] == ["6"]
          and "may be short" in config.as_text(got["backlog"]), got)
    refusal = ""
    try:
        answered(reader(), printing(status=2), purpose=config.CHECK)
    except Stop as stop:
        refusal = str(stop)
    check("a command that refuses the word is a stop naming the purpose and the setting",
          "`check`" in refusal and "`deploy[].batch`" in refusal, refusal)
    derived: list[config.Block] = [
        {}, {"advances": last}, {"requires_role": landed, "grouping": "none"}]
    check("and no deploy ever runs it",
          all(config.CHECK not in config.batch_purposes(entry) for entry in derived))

    print("What the target leaves out:")
    tracking: config.Block = {**item(4, landed), "labels": [{"name": "release"}]}
    # ⚠️ The shipped example carries its type as a `type:` label (§ 4.1), so that is
    # where the excluded type is read.
    chore: config.Block = {**item(2, early), "labels": ["type:task"]}
    leaving = reader(requires_role=landed, excludes={"labels": ["release"], "types": ["task"]})
    runs.clear()
    got = answered(leaving, printing("1", "3"),
                   items=[item(1, first), chore, item(3, landed), tracking, item(5, last)])
    purposes = {config.as_text(row["purpose"]): row for row in rows(got)}
    check("an item carrying an excluded label is not handed for the advance",
          purposes["advance"].get("handed") == ["3"], purposes["advance"])
    check("and one of an excluded type is not handed for the precondition",
          purposes["precondition"].get("handed") == ["1"], purposes["precondition"])
    check("every item left out is reported with what left it out",
          got["excluded"] == [
              {"item": "2", "title": "item 2", "by": "the type `task`"},
              {"item": "4", "title": "item 4", "by": "the label `release`"},
          ], got["excluded"])
    got = answered(reader(), printing("3"))
    check("a target stating no `excludes` hands what it always did and leaves nothing out",
          rows(got)[0]["handed"] == ["3", "4"] and got["excluded"] == [], got)

    print("The run's own inputs:")
    runs.clear()
    commit = "0123abcd"
    chosen = reader(
        command="ship {choose:scope}",
        choices=[{"name": "scope", "values": ["some", "all"], "default": "some"}],
        batch="carried {deploy:target} {deploy:commit} {choose:scope}",
    )
    answered(chosen, printing(), commit=commit, choose=["scope=all"])
    check("the target, the commit and the run's choice reach the command",
          runs[-1][0] == f"carried a-target {commit} all", runs)
    runs.clear()
    answered(reader(batch="carried"), printing("3"))
    check("a command placing nothing runs as written and is still handed the identifiers",
          runs[-1][0] == "carried" and runs[-1][2] == "3\n4\n", runs)

    print("What the backlog read cannot answer:")
    got = answered(reader(), printing("3", "9"), items=None)
    row = rows(got)[0]
    check("a tracker with no search hands nothing and carries what the command returned",
          row["carried"] == ["3", "9"] and row["not_returned"] is None
          and config.as_text(got["backlog"]).startswith("unread"), got)
    check("a search that failed is a stop",
          stopped(lambda: answered(reader(), printing(), failing=True)))
    got = answered(reader(), printing(), at_limit=True)
    check("a backlog read at its bound says the handed set may be short",
          "may be short" in config.as_text(got["backlog"]), got)
    check("a command that failed is a stop, never an empty batch",
          stopped(lambda: answered(reader(), printing("3", status=1))))

    print("A real command:")
    got = answered(reader(batch="cat"), _ran)
    check("a command echoing its input carries exactly the handed set",
          rows(got)[0]["carried"] == ["3", "4"]
          and rows(got)[0]["not_returned"] == [], got)

    print("The command line:")
    printed = io.StringIO()
    args = argparse.Namespace(target="a-target", choose=None, commit=None, skills_root=".")
    with redirect_stdout(printed):
        status = run(args, tracker(reader(), backlog_items), reader(), printing("3"))
    shown: object = json.loads(printed.getvalue())
    check("an answer exits zero and prints the match",
          status == ANSWERED
          and rows(config.as_block(config.as_value(shown)))[0]["carried"] == ["3"],
          printed.getvalue())
    unbatched = reader(advances="none", batch=None)
    with redirect_stdout(io.StringIO()):
        status = run(args, tracker(unbatched, backlog_items), unbatched, printing())
    check("a target carrying no batch exits three", status == NO_BATCH, status)

    print("The role:")
    role = config.role_text(os.path.join(HERE, "..", "skills", "deploy"))
    invocation = f'/scripts/{os.path.basename(__file__)}" run '
    check("the deploying role runs this carrier", invocation in role)
    moved_held, moved_reddened = config.probe_follows_a_move(
        role, invocation, lambda text: invocation in text)
    check("and still does where the command is moved into a reference", moved_held)
    check("and reddens where it is deleted from both", moved_reddened)

    print(f"\n{'FAILED' if failures else 'OK'}")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
