from __future__ import annotations

import copy
import os
import sys
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _key_inventory import _get  # noqa: E402
from _values import (  # noqa: E402
    Block, ConfigError, Value, _load_yaml, _must_block, as_block, as_list, as_text,
)
from config import (  # noqa: E402
    COMMAND_ROOTS, COMMAND_ROOT_REF, CONFIG_PATH, EXAMPLES, TRY_IT_KEY, _members,
)


def _examples() -> list[str]:
    return sorted(
        os.path.join(EXAMPLES, name)
        for name in os.listdir(EXAMPLES)
        if name.endswith((".yaml", ".yml"))
    )


_PARSED: dict[str, Value] = {}


def _example_at(path: str) -> Value:
    if path not in _PARSED:
        with open(path, encoding="utf-8") as handle:
            _PARSED[path] = _load_yaml(handle.read(), CONFIG_PATH)
    return copy.deepcopy(_PARSED[path])


Mutation = Callable[[Block], Block]


def _a_suite(**overrides: Value | _Dropped) -> Block:
    """§ 31's entry at its valid shape, with keys replaced or removed.

    A key whose override is `_DROP` is **deleted** rather than set to `None`,
    which is the distinction several of these plants turn on: a missing key and a
    key written empty are two different refusals, and a fixture that could only
    write `None` would assert one of them twice and the other never.
    """
    suite: dict[str, Value | _Dropped] = {
        "tier": "integration",
        "needs": ["dependency"],
        "stood_up_by": "run",
        "started": "automatic",
        "selects": "a criterion the cases are chosen by",
    }
    suite.update(overrides)
    return {key: value for key, value in suite.items() if not isinstance(value, _Dropped)}


class _Dropped:
    """The type of `_DROP`, which no parsed value can be."""


_DROP = _Dropped()


def _a_workflow_the_base_states(data: Block) -> str:
    """The name of a workflow the example already mirrors.

    ⛔ Read off the example rather than written here, for the reason
    `_a_valid_example` is found rather than named: a fixture spelling a workflow
    name would be this module naming one project's own, and a plant asserting
    that a *stated* workflow resolves has to use a name the project stated.
    """
    for entry in as_list(_get(data, "host.checks")):
        workflow = entry.get("workflow") if isinstance(entry, dict) else None
        if isinstance(workflow, str):
            return workflow
    raise ConfigError(
        "host.checks",
        "states no workflow in the example these plants are written against, so "
        "a suite naming one could not be written and the arm holding a named "
        "workflow to an entry that exists would be asserted by nothing (§ 31).",
    )


def _two_suites_naming_one_verdict(data: Block) -> Block:
    """Two suites whose verdict is the same workflow (§ 31).

    The identity rule's plant. ⚠️ The two differ in their tier, so what reddens
    is the shared source and not a repeated classification -- planted the other
    way round it would assert nothing, several suites under one tier being
    exactly what the facet admits.
    """
    name = _a_workflow_the_base_states(data)
    data["test_tiers"] = {
        "carrier": "list",
        "tiers": [
            _a_suite(workflow=name),
            _a_suite(tier="end_to_end", needs=["deploy"], stood_up_by=_DROP,
                     workflow=name),
        ],
    }
    return data


def _present(entry: dict[str, Value | _Absent]) -> Block:
    """`entry` with every key whose value is `_ABSENT` left out."""
    return {key: value for key, value in entry.items() if not isinstance(value, _Absent)}


TRY_IT_PLANTED_TARGET = "planted-local-stack"


def _with_try_it(
    *,
    target_over: Block | None = None,
    try_it_over: Block | None = None,
    human: bool = True,
    resource_up: bool = True,
    teardown: bool = True,
) -> Mutation:
    """A § 53 target that loads, written into an example, with one thing changed.

    ⛔ Built rather than read off an example, so every plant below breaks one key
    of a configuration the green-side arm proves loads, and never reddens on a
    second fault the fixture happened to carry.
    """

    def mutate(data: Block) -> Block:
        entry: Block = {
            "name": TRY_IT_PLANTED_TARGET, "not_live": True, "invoke": "command",
            "command": "make up", "advances": "none", "grouping": "none",
            "requires_role": "none", "publishes": False,
        }
        for key, value in (target_over or {}).items():
            if value is None:
                entry.pop(key, None)
            else:
                entry[key] = value
        deployed = data.get("deploy")
        data["deploy"] = [*(deployed if isinstance(deployed, list) else []), entry]
        done: list[Value] = [
            one for one in as_list(data.get("done"))
            if not (isinstance(one, dict) and one.get("check") == "human_verification")
        ]
        if human:
            asked: Block = {"check": "human_verification", "answered_by": "human",
                            "stop": "Repeat the steps on the running change."}
            done.insert(0, asked)
        data["done"] = done
        model = data.setdefault("branch_model", {})
        if isinstance(model, dict):
            for key, stated, command in (("resource_up", resource_up, "make ps"),
                                         ("teardown", teardown, "make down")):
                if stated:
                    model[key] = command
                else:
                    model.pop(key, None)
        block: Block = {
            "target": TRY_IT_PLANTED_TARGET,
            "services": [{"name": "api", "address": "http://localhost:8000"}],
            "steps": [{"name": "health", "kind": "read", "command": "curl localhost:8000/health",
                       "expected": "200"}],
        }
        for key, value in (try_it_over or {}).items():
            if value is None:
                block.pop(key, None)
            else:
                block[key] = value
        data[TRY_IT_KEY] = block
        return data

    return mutate


def _a_valid_example() -> Block:
    """Any complete example, to break in a stated way.

    Taken from the directory rather than named: a fixture that names one tracker
    is the toolkit's code naming a tracker, which is the thing the procedure
    does not do.
    """
    example = _must_block(_example_at(_examples()[0]))
    as_block(example.get("test_tiers")).pop("at_release", None)
    return example


def _a_deploy_target(**overrides: Value | _Absent) -> Block:
    """§ 33's smallest valid target, to break one key of at a time.

    ⛔ Built here rather than borrowed from whichever example carries the facet,
    for the reason every other fixture in this module is: a plant that broke one
    key of a shipped file would stop asserting the moment that file grew a
    second target, and the half of it that is a *plant* would be invisible.
    ⚠️ It states no `workflow` and no `command_root`, so no arm of it depends on
    what the example it is placed into happens to declare.
    """
    target: dict[str, Value | _Absent] = {
        "name": "a-target",
        "not_live": True,
        "invoke": "command",
        "command": "a-command",
        "advances": "none",
        # § 33's publishing half, in the shape that depends on nothing the example
        # it is placed into happens to carry: a grouping named here would have to
        # be one *that* project plans in, and a role named here one its own
        # `statuses` map.
        "grouping": "none",
        "requires_role": "none",
        "publishes": False,
    }
    target.update(overrides)
    return _present(target)


def _a_verify_of(**overrides: Value | _Absent) -> Block:
    """§ 41's smallest facet that states a judgement, to break one key of at a time.

    ⛔ The carrier is `list` in every plant built on this, for `_a_release_of`'s
    reason: a plant that left it `none` would be refused by the
    stated-beside-an-absent-carrier arm instead -- a different branch under a
    different key, green while asserting nothing about the one it was aimed at.

    ⚠️ `identity` is keyed on `_a_deploy_target`'s own name, so a plant built on
    this has to be placed into a configuration carrying **that** target. The
    helper below is what does it, and nothing here reads a shipped example's
    target names: a fixture that did would stop asserting the moment the example
    it borrowed from renamed an environment.
    """
    facet: dict[str, Value | _Absent] = {
        "carrier": "list",
        "identity": {as_text(_a_deploy_target()["name"]): "a-command"},
        "baseline": {"ref": "a-ref", "harness": "/a/durable/path"},
        "breakpoints": [],
    }
    facet.update(overrides)
    return _stated(facet)


def _judging_one_target(**overrides: Value | _Absent) -> Block:
    """A complete example carrying one § 33 target and § 41's facet over it.

    ⛔ The target is replaced rather than appended to, which is what keeps the
    arms independent of whichever example `_a_valid_example` reads: a project
    whose own `deploy` list grew an entry would otherwise give the `identity`
    rules a second name to resolve against and the green arms would stop being
    about the mapping this fixture states.
    """
    data = _a_valid_example()
    data["deploy"] = [_a_deploy_target()]
    data["verify"] = _a_verify_of(**overrides)
    return data


def _establishing(
    *, second_target: bool = False, **suite_overrides: Value | _Dropped
) -> Block:
    """§ 41's judging fixture carrying one end-to-end suite that establishes its needs.

    ⛔ The suite's deploy is established through the one target `identity` reads
    and its credential by a preflight, so a plant replacing one way at a time
    reaches the arm it is aimed at and no other. ⚠️ `second_target` adds a
    target `identity` states nothing for -- the only fixture that reaches the
    no-command arm, a project with one target having no such target to name.
    """
    data = _judging_one_target()
    if second_target:
        data["deploy"] = [*as_list(data["deploy"]), _a_deploy_target(name="another-target")]
    suite: dict[str, Value | _Dropped] = {
        "tier": "end_to_end",
        "needs": ["deploy", "credential"],
        "stood_up_by": _DROP,
        "establish": {"deploy": as_text(_a_deploy_target()["name"]), "credential": "true"},
    }
    suite.update(suite_overrides)
    data["test_tiers"] = {"carrier": "list", "tiers": [_a_suite(**suite)]}
    return data


class _Absent:
    """The type of `_ABSENT`, of which that sentinel is the one instance."""


def _stated(block: dict[str, Value | _Absent]) -> Block:
    """`block` with every key `_ABSENT` leaves out taken out."""
    return {key: value for key, value in block.items() if not isinstance(value, _Absent)}


def _a_collection_example() -> Block | None:
    for path in _examples():
        data = _example_at(path)
        if isinstance(data, dict) and isinstance(_get(data, "roots.code"), dict):
            return data
    return None


# § 1's command roots. ⛔ The **shipped** collection again, for the reason stated
# above it: what an adopter copies is what is held, and a hand-built block would
# be a shape this repository ships nowhere. ⚠️ Which root carries the facet is
# found by shape rather than named, so an example that moves it is still held.
def _a_command_root_root() -> str:
    """The key of the code root the shipped collection declares command roots on."""
    for key, entry in _must_block(_get(_a_collection_example() or {}, "roots.code") or {}).items():
        if isinstance(entry, dict) and entry.get(COMMAND_ROOTS):
            return key
    return ""


def _a_single_form_with_command_roots() -> Block:
    """A single-root example carrying § 1's command roots at the top level.

    ⛔ The one place a command-root fixture is built rather than shipped, and the
    reason is § 4.7's built fixture's: the shipped collection can only carry the
    facet *inside* an entry, so the single form's own spelling -- the block at the
    top level beside `host` and `branch_model`, which is where every per-root
    block of a single-root project is written -- would be exercised by nothing.
    ⚠️ The block is **lifted off the shipped collection** rather than written
    here, so what is held is still the shape an adopter copies.
    """
    data = _a_valid_example()
    source = _get(_a_collection_example(), f"roots.code.{_a_command_root_root()}")
    data[COMMAND_ROOTS] = copy.deepcopy(_must_block(source)[COMMAND_ROOTS])
    return data


def _a_one_root_collection_with_command_roots() -> Block:
    """§ 1's collection carrying one root, whose entry states its command roots.

    ⛔ Built from `_a_single_form_with_command_roots` by moving its path and its
    block into one entry, so the two fixtures differ in the form alone. ⚠️ An
    entry of `host.checks` names one of the command roots through a job, which
    is the reference a walk of the project's own dict refused: the block it
    resolves against is inside the entry.
    """
    data = _a_single_form_with_command_roots()
    named = next(iter(_must_block(data[COMMAND_ROOTS])))
    host = _must_block(data["host"])
    host["checks"] = _members(host.get("checks") or []) + [{
        "workflow": "A per-root workflow",
        "jobs": [{"job": "a-job", COMMAND_ROOT_REF: named, "mirrors": "a-root-command"}],
    }]
    roots = _must_block(data["roots"])
    data["roots"] = {
        **roots,
        "code": {"a-root": {"path": roots["code"], COMMAND_ROOTS: data.pop(COMMAND_ROOTS)}},
    }
    return data
