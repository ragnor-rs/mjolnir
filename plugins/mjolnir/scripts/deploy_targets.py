#!/usr/bin/env python3
"""Several deploy targets taken as one run, and the one advance they share.

§ 33 → Several targets in one run, and the one advance they share states the run:
an invocation naming several targets takes each through what a run of one takes,
in the order named, and the batch moves once, after the last target is verified.
⛔ **What a target is, what it holds and what each outcome means are the
surface's**, read through the one reader of it; what is here is the two readings
a role should not perform by eye:

  * **`plan`, every name resolved before anything is asked or run.** A name the
    facet does not carry, a target `not_implemented`, a name given twice, a choice
    no target of the run declares and a grouping value no target of the run takes
    are each refused here, ahead of any go -- a refusal after the first target's
    deploy is a release half made. Each target is resolved through
    `Config.deploy_target` with the choices routed to it, so every refusal a run
    of one makes is made here too, by the same code.
  * **`verdict`, whether the batch advances.** One outcome per target, from a
    closed vocabulary; only `verified` releases, and a target handed none reads
    as `unread` and holds. ⚠️ A target stating `advances: none` holds the batch
    like any other: its own `--advance-for` verdict cannot, since § 33 refuses
    `advance_requires` beside `none` and the default holds a still-running check
    for nothing.

Usage:
    deploy_targets.py plan --target NAME --target NAME [...]
        [--choose CHOICE=VALUE | --choose TARGET.CHOICE=VALUE ...]
        [--grouping-value VALUE] [--skills-root DIR]
    deploy_targets.py verdict --target NAME --target NAME [...]
        --outcome NAME=OUTCOME [...] [--skills-root DIR]
    deploy_targets.py --self-test

Exit status: `plan` 0 every target resolved, 1 refused with the refusal named.
`verdict` 0 the batch advances, 4 the batch is held, 3 no target of the run
advances anything (holds still reported), 1 an outcome outside the vocabulary or
for a name outside the run. Either act: 2 the configuration could not be read, or
the call itself could not be parsed (argparse's own status) -- a stop either way,
told apart by what was printed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Callable, Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402 -- the one reader of the surface
from _values import Block, Value, as_blocks, as_text

HELD = 4
NONE_ADVANCES = 3

# § 33's outcome vocabulary for one target of a run. ⛔ The words only: what each
# means is the surface's table and is not copied here, and the suite holds this
# set to that table's first column so a word added or dropped there reddens here.
VERIFIED = "verified"
OUTCOMES: tuple[str, ...] = (
    VERIFIED, "held", "running", "unverified", "failed", "declined", "unanswered",
    "stopped", "handed_over",
)
UNREAD = "unread"
ACTS: list[str] = ["plan", "verdict"]


class Refused(Exception):
    """A run this carrier will not plan or read, with why."""


class Targets(Protocol):
    """What this module asks of a configuration: the list, and one target resolved."""

    def get(self, path: str, default: Value = None) -> Value: ...

    def deploy_target(
        self, target: str, chosen: list[str] | None = None, grouping: str | None = None
    ) -> Block: ...


def _names(names: list[str]) -> None:
    """Refuse a run of fewer than two names, or one naming a target twice."""
    if len(names) < 2:
        raise Refused(
            f"names {len(names)} target(s). A run of one is the deploying role's "
            "ordinary run and takes no plan (§ 33)."
        )
    seen: set[str] = set()
    for name in names:
        if name in seen:
            raise Refused(f"names the target {name!r} twice (§ 33).")
        seen.add(name)


def _entries(configuration: Targets, names: list[str]) -> dict[str, Block]:
    """Each named target's entry, the reader's own refusal made for one it lacks."""
    entries = {as_text(one.get("name")): one for one in as_blocks(configuration.get("deploy"))}
    found: dict[str, Block] = {}
    for name in names:
        if name not in entries:
            # ⛔ The reader's refusal, so the names it lists are the reader's too.
            configuration.deploy_target(name)
            raise Refused(f"names no target {name!r} (§ 33).")
        found[name] = entries[name]
    return found


def _declared(entry: Block) -> set[str]:
    return {as_text(choice.get("name")) for choice in as_blocks(entry.get("choices"))}


def _route(names: list[str], entries: dict[str, Block], chosen: list[str]) -> dict[str, list[str]]:
    """Each target's `name=value` list: a bare choice to every target declaring it,
    a `TARGET.CHOICE=VALUE` to the one target it names."""
    routed: dict[str, list[str]] = {name: [] for name in names}
    for stated in chosen:
        left, equals, value = stated.partition("=")
        if not equals:
            raise Refused(f"was handed {stated!r}; a choice is `name=value` (§ 33).")
        scope, dot, choice = left.rpartition(".")
        if dot:
            if scope not in routed:
                raise Refused(
                    f"was handed {stated!r}, scoped to {scope!r}, which is not a target "
                    f"of this run ({', '.join(names)}) (§ 33)."
                )
            routed[scope].append(f"{choice}={value}")
            continue
        reached = [name for name in names if choice in _declared(entries[name])]
        if not reached:
            raise Refused(
                f"was handed {stated!r}, and no target of this run ({', '.join(names)}) "
                f"declares the choice {choice!r} (§ 33)."
            )
        for name in reached:
            routed[name].append(stated)
    return routed


def _scoped(entry: Block) -> bool:
    return as_text(entry.get("grouping", "none")) != "none"


def plan(
    configuration: Targets, names: list[str], chosen: list[str], grouping: str | None
) -> Block:
    """Every target of the run resolved, in the order named, or a refusal."""
    _names(names)
    entries = _entries(configuration, names)
    routed = _route(names, entries, chosen)
    if grouping is not None and not any(_scoped(entries[name]) for name in names):
        raise Refused(
            f"was handed the grouping value {grouping!r}, and no target of this run "
            f"({', '.join(names)}) names a grouping (§ 33)."
        )
    targets: list[Value] = []
    for name in names:
        value = grouping if _scoped(entries[name]) else None
        try:
            resolved = configuration.deploy_target(name, routed[name], value)
        except config.ConfigError as error:
            raise Refused(f"target {name!r}: {error}") from error
        if resolved.get("grouping_unhanded"):
            # ⛔ The reader answers this rather than raising, leaving the refusal to
            # whatever runs the command -- which in a run of several is after the
            # targets before it were deployed.
            raise Refused(
                f"target {name!r} places {{deploy:grouping}} and the run handed no "
                "grouping value (§ 33)."
            )
        advances = as_text(entries[name].get("advances", "none"))
        targets.append(
            {
                "target": name,
                "advances": advances,
                "publishes": bool(entries[name].get("publishes", False)),
                "not_live": resolved.get("not_live"),
                "reached_by": resolved.get("reached_by"),
                "choose": [*routed[name]],
                "grouping_value": value,
            }
        )
    advancing: list[Value] = [
        name for name in names if as_text(entries[name].get("advances", "none")) != "none"
    ]
    holding_only: list[Value] = [name for name in names if name not in advancing]
    return {
        "targets": targets,
        "advancing": advancing,
        "advances_none": holding_only,
        "report": [
            f"{len(names)} targets, taken in the order named: {', '.join(names)}. "
            "Each is preflighted, asked for its go, invoked and verified as a run of one; "
            "no item moves until every one is verified (§ 33)."
        ],
    }


def _outcomes(names: list[str], stated: list[str]) -> dict[str, str]:
    """Each target's outcome, split at the last `=`, refused outside the vocabulary."""
    found: dict[str, str] = {}
    for one in stated:
        name, equals, outcome = one.rpartition("=")
        if not equals or not name:
            raise Refused(f"was handed {one!r}; an outcome is `NAME=OUTCOME` (§ 33).")
        if name not in names:
            raise Refused(
                f"was handed an outcome for {name!r}, which is not a target of this run "
                f"({', '.join(names)}) (§ 33)."
            )
        if outcome not in OUTCOMES:
            raise Refused(
                f"was handed {outcome!r} for {name!r}, which is not an outcome. "
                f"The outcomes are {', '.join(OUTCOMES)} (§ 33)."
            )
        if name in found:
            raise Refused(f"was handed two outcomes for {name!r} (§ 33).")
        found[name] = outcome
    return found


def verdict(configuration: Targets, names: list[str], stated: list[str]) -> Block:
    """Whether the batch of a run over `names` advances, every hold named."""
    _names(names)
    entries = _entries(configuration, names)
    outcomes = _outcomes(names, stated)
    targets: list[Value] = []
    holding: list[Value] = []
    for name in names:
        outcome = outcomes.get(name, UNREAD)
        holds = outcome != VERIFIED
        targets.append(
            {
                "target": name,
                "advances": as_text(entries[name].get("advances", "none")),
                "outcome": outcome,
                "holds": holds,
            }
        )
        if holds:
            holding.append({"target": name, "outcome": outcome})
    advancing: list[Value] = [
        name for name in names if as_text(entries[name].get("advances", "none")) != "none"
    ]
    if not advancing:
        decision = "no target of this run advances anything, so nothing moves"
    elif holding:
        decision = "the batch is held: no item moves"
    else:
        decision = "every target is verified: the batch advances once"
    return {
        "targets": targets,
        "holding": holding,
        "advancing": advancing,
        "advances": bool(advancing) and not holding,
        "report": [decision + " (§ 33)."],
    }


def _status(answer: Block) -> int:
    if not answer["advancing"]:
        return NONE_ADVANCES
    return 0 if answer["advances"] else HELD


# --- the suite -------------------------------------------------------------


def _target(name: str, **more: Value) -> Block:
    """A target reached by hand, which the reader resolves without a root."""
    entry: Block = {
        "name": name,
        "not_live": False,
        "invoke": "by_hand",
        "workflow": "deploy",
        "ref": "main",
        "advances": "none",
        "grouping": "none",
        "requires_role": "none",
        "publishes": False,
    }
    entry.update(more)
    return entry


def _configuration(*entries: Block) -> config.Config:
    with config.open_surface(config.SURFACE) as handle:
        facts = config.surface_facts(handle.read())
    return config.Config({"deploy": [*entries]}, ".", facts)


class _Unhanded:
    """A configuration whose first target places the grouping and was handed none."""

    def get(self, path: str, default: Value = None) -> Value:
        return [_target("a", grouping="release_scope"), _target("b")]

    def deploy_target(
        self, target: str, chosen: list[str] | None = None, grouping: str | None = None
    ) -> Block:
        return {"not_live": False, "reached_by": "command",
                "grouping_unhanded": target == "a" and grouping is None}


def _surface_outcomes() -> list[str]:
    """The first column of § 33's outcome table for a run of several, as the surface states it."""
    part = os.path.join(
        os.path.dirname(config.SURFACE), "schema",
        "36-s33-the-deploy-targets-and-what-reaching-one.md",
    )
    with open(part, encoding="utf-8") as handle:
        text = handle.read()
    section = text[text.index("### Several targets in one run"):]
    following = section.find("\n### ", 1)
    if following != -1:
        section = section[:following]
    words: list[str] = []
    for line in section.splitlines():
        if line.startswith("| `"):
            words.append(line.strip("| ").split("|")[0].strip().strip("`"))
    return words


def self_test() -> int:
    failures: list[str] = []

    def check(label: str, held: object, saw: object = "") -> None:
        if held:
            print(f"  ok  {label}")
        else:
            failures.append(f"{label}: {saw}")

    def refused(label: str, act: Callable[[], object]) -> None:
        try:
            act()
        except (Refused, config.ConfigError):
            print(f"  ok  {label} is refused")
            return
        failures.append(f"{label}: not refused")

    region: Block = {"name": "region", "values": ["eu", "us"], "default": "eu"}
    size: Block = {"name": "size", "values": ["s", "l"], "default": "s"}
    a = _target("a", advances="deployed", choices=[region], grouping="release_scope")
    b = _target("b", choices=[region, size])
    planned = _target("later", invoke="not_implemented", reason="no host yet")
    two = _configuration(a, b, planned)

    # The order kept as named.
    answer = plan(two, ["b", "a"], [], None)
    order = [as_text(one.get("target")) for one in as_blocks(answer["targets"])]
    check("the order is the one named", order == ["b", "a"], order)
    check("b advances nothing", answer["advances_none"] == ["b"], answer["advances_none"])
    check("a advances", answer["advancing"] == ["a"], answer["advancing"])

    # Every refusal, before anything is resolved.
    refused("one name", lambda: plan(two, ["a"], [], None))
    refused("a name twice", lambda: plan(two, ["a", "a"], [], None))
    refused("an unknown name", lambda: plan(two, ["a", "nope"], [], None))
    refused("a target not implemented", lambda: plan(two, ["a", "later"], [], None))
    refused("a bare choice nobody declares", lambda: plan(two, ["a", "b"], ["colour=red"], None))
    refused("a scoped choice outside the run", lambda: plan(two, ["a", "b"], ["c.size=l"], None))
    refused("a value the target refuses", lambda: plan(two, ["a", "b"], ["region=mars"], None))
    refused("a scoped choice the target lacks", lambda: plan(two, ["a", "b"], ["a.size=l"], None))
    refused("a choice with no value", lambda: plan(two, ["a", "b"], ["region"], None))
    unscoped = _configuration(_target("x"), _target("y"))
    refused("a grouping value nobody takes", lambda: plan(unscoped, ["x", "y"], [], "1.0"))

    # Choices routed: bare to every target declaring it, scoped to one.
    answer = plan(two, ["a", "b"], ["region=us", "b.size=l"], "1.0")
    by_name = {as_text(one.get("target")): one for one in as_blocks(answer["targets"])}
    check("a bare choice reaches a", by_name["a"]["choose"] == ["region=us"], by_name["a"])
    check(
        "a bare choice and a scoped one reach b",
        by_name["b"]["choose"] == ["region=us", "size=l"],
        by_name["b"],
    )
    check("the grouping value reaches a", by_name["a"]["grouping_value"] == "1.0", by_name["a"])
    check("no grouping value reaches b", by_name["b"]["grouping_value"] is None, by_name["b"])

    # The verdict.
    every = verdict(two, ["a", "b"], ["a=verified", "b=verified"])
    check("every target verified releases", _status(every) == 0, every)
    incident = verdict(two, ["a", "b"], ["a=verified", "b=running"])
    check("a verified and b running holds", _status(incident) == HELD, incident)
    held_names = [as_text(one.get("target")) for one in as_blocks(incident["holding"])]
    check("the hold names b", held_names == ["b"], held_names)
    for outcome in OUTCOMES:
        if outcome == VERIFIED:
            continue
        one = verdict(two, ["a", "b"], ["a=verified", f"b={outcome}"])
        check(f"{outcome} holds", _status(one) == HELD, one)
    missing = verdict(two, ["a", "b"], ["a=verified"])
    check("a missing outcome holds", _status(missing) == HELD, missing)
    reads = [as_text(one.get("outcome")) for one in as_blocks(missing["holding"])]
    check("a missing outcome reads unread", reads == [UNREAD], reads)
    check("b is not advancing", every["advancing"] == ["a"], every["advancing"])
    neither = verdict(unscoped, ["x", "y"], ["x=verified", "y=verified"])
    check("a run where none advances exits 3", _status(neither) == NONE_ADVANCES, neither)
    refused("an unknown outcome", lambda: verdict(two, ["a", "b"], ["a=done"]))
    refused("an outcome outside the run", lambda: verdict(two, ["a", "b"], ["c=verified"]))
    refused(
        "two outcomes for one target",
        lambda: verdict(two, ["a", "b"], ["a=verified", "a=failed"]),
    )
    refused("a verdict over one target", lambda: verdict(two, ["a"], ["a=verified"]))

    # A grouping placement with no value handed is refused in the plan, before any go.
    refused(
        "a grouping placement handed no value",
        lambda: plan(_Unhanded(), ["a", "b"], [], None),
    )
    handed = plan(_Unhanded(), ["a", "b"], [], "1.0")
    check("the same run handed the value plans", len(as_blocks(handed["targets"])) == 2, handed)

    # The vocabulary is the surface's: every word it states and nothing else, plus the
    # one reading of a target handed none.
    stated = _surface_outcomes()
    check(
        "the outcomes are the surface table's first column",
        sorted([*OUTCOMES, UNREAD]) == sorted(stated),
        f"carrier {sorted([*OUTCOMES, UNREAD])}, surface {sorted(stated)}",
    )

    for failure in failures:
        print(f"FAIL {failure}")
    print(f"deploy_targets self-test: {'FAIL' if failures else 'ok'} ({len(failures)} failing)")
    return 1 if failures else 0


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    act: str | None
    target: list[str] | None
    choose: list[str] | None
    grouping_value: str | None
    outcome: list[str] | None
    skills_root: str | None
    self_test: bool


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=True, description=__doc__)
    parser.add_argument("act", nargs="?", choices=ACTS)
    parser.add_argument("--target", action="append", help="a § 33 target, in run order")
    parser.add_argument("--choose", action="append", metavar="[TARGET.]CHOICE=VALUE")
    parser.add_argument("--grouping-value", default=None)
    parser.add_argument("--outcome", action="append", metavar="NAME=OUTCOME")
    parser.add_argument("--skills-root", default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv, namespace=_Arguments())

    if args.self_test:
        return self_test()
    if args.act is None:
        parser.error("name `plan` or `verdict`")
    try:
        resolved = config.load(args.skills_root or os.getcwd())
    except config.ConfigError as error:
        failed: dict[str, str] = {"error": str(error)}
        print(json.dumps(failed, indent=2, ensure_ascii=False))
        return 2
    names = args.target or []
    try:
        if args.act == "plan":
            answer = plan(resolved, names, args.choose or [], args.grouping_value)
        else:
            answer = verdict(resolved, names, args.outcome or [])
    except (Refused, config.ConfigError) as error:
        refused: dict[str, str] = {"refused": str(error)}
        print(json.dumps(refused, indent=2, ensure_ascii=False))
        return 1
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return 0 if args.act == "plan" else _status(answer)


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
