#!/usr/bin/env python3
"""Run an item's legs as one pipeline, owned by the session holding its claim.

The rule is `plugins/mjolnir/config/schema.md § 50`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module runs no leg and judges no leg's work.** It holds the parts of
§ 50 a carrier can hold: whether the project's setting runs the pipeline and
through what, the stages in their order and which of them run for this item,
the one statement of what each leg is told, the workflow's arguments, the
goal read from the reading the `Stop` hook takes, and whether every record the
legs leave for the hooks and the later legs is there. Whether a leg did its
work is that leg's own record, read by whatever reads it today.

Usage:
    orchestrate.py [--skills-root S] decide        whether one carrier runs the legs, and through what
    orchestrate.py [--skills-root S] plan --item N [--root R] [--estimate V]
                                                   the stages in order, each with whether it runs here
    orchestrate.py [--skills-root S] leg --stage K --item N [--root R] [--attempt A]
                                    [--comment-asked TEXT]...
                                                   what one leg is told, for the `subagents` mechanism
    orchestrate.py [--skills-root S] cut --item N [--root R]
                                                   cut the attempt trees, where several attempts run
    orchestrate.py [--skills-root S] settle --item N [--root R]
                                                   grade them, carry the winner, remove every tree
    orchestrate.py [--skills-root S] discard --item N [--root R]
                                                   remove every attempt tree, carrying nothing
    orchestrate.py [--skills-root S] script --item N [--root R] [--change O/R#N]
                                    [--comment-asked TEXT]...
                                                   the workflow's name and its arguments
    orchestrate.py goal [--root R]                 the goal at the tree, as the `Stop` hook reads it
    orchestrate.py [--skills-root S] records --item N --change O/R#N [--root R]
                                                   every record the hooks and later legs read
    orchestrate.py --self-test                     plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `decide`: the pipeline runs; for
`records`: every record due is present; for `goal`: met or unread, so the
pipeline goes on to the merge ask; for `settle` and `discard`: every attempt tree
is gone), 1 a
request was refused, a record due is absent, the goal is open or stopped, or an
attempt tree was left standing, 2 the configuration, the tree or the
host could not be read, 3 `decide`: the project runs no pipeline, and each leg
enters the next as § The loop states.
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
import tempfile
from typing import TYPE_CHECKING, Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the path is set above
import surface

if TYPE_CHECKING:
    HostRun = Callable[[list[str], int], tuple[int, str]]
    GoalRead = Callable[[str], dict[str, object]]

CITATION = "§ 50"
# The workflow ships in a plugin of its own beside this one, and is started by name. ⛔ Never by a
# path into that plugin: an installed copy sits in the harness's plugin cache under a version this
# plugin cannot know, and a session may start a workflow from a path only where it may already
# read. Why it is a second plugin at all is § 50's.
WORKFLOW_PLUGIN = "mjolnir-orchestration"
WORKFLOW_NAME = "item"
WORKFLOW = f"{WORKFLOW_PLUGIN}:{WORKFLOW_NAME}"
MARKETPLACE = "mjolnir"
# The core plugin's root, and the tree both plugins are served from. Read by the suite alone: the
# script and the second plugin's manifest sit beside this plugin in this repository, and nothing
# a carrier runs reads them from here.
CORE = os.path.dirname(HERE)
PLUGINS = os.path.dirname(CORE)
SCRIPT = os.path.join(PLUGINS, WORKFLOW_PLUGIN, "workflows", "item.js")
MODES: tuple[str, ...] = ("none", "subagents", "workflow")
RUNNING: tuple[str, ...] = ("subagents", "workflow")
DEFAULT_MODE = "none"

# The agent types a leg may have dispatched for it, each a reader the surface
# ships. ⛔ No other type is dispatched: a leg run inside a workflow holds no
# agent tool of its own (measured,
# docs/configuration-surface/58-the-item-pipeline-legs-run-as-agents-of.md), so what it
# asks for is dispatched by the pipeline, and a leg naming a general agent would
# be handed tools no reader holds.
READERS: tuple[str, ...] = ("mjolnir:researcher", "mjolnir:web-reader", "mjolnir:test-writer",
                            "mjolnir:critic", "mjolnir:planner")

# How many times one leg may ask for subagents before it hands over. A bound and
# not a measured figure: the implementing leg asks at most once for research
# and once per criterion's test and its critic, rounds the leg batches.
MAX_ROUNDS = 6

# The legs a pipeline enters, in order, each with the role whose carrier it runs
# and the phase it is shown under. The goal is read after every pass, and the
# merge ask is the session's, never a leg's.
LEG_ORDER: tuple[str, ...] = ("implement", "gate", "critics")
# The legs entered only where several attempts run: the tests every attempt is graded by, written
# once in the claim tree, and the implementing leg carried in one attempt's tree.
ATTEMPT_LEGS: tuple[str, ...] = ("tests", "attempt")
LEG_CHOICES: tuple[str, ...] = (*LEG_ORDER, *ATTEMPT_LEGS, "goal")
CODE_LEGS: tuple[str, ...] = ("implement", "tests", "attempt", "gate", "critics")
PHASES: dict[str, str] = {"implement": "Implementation", "tests": "Tests", "attempt": "Attempts",
                          "gate": "Gate", "critics": "Critics", "goal": "Goal"}
ROLES: dict[str, str] = {"implement": "implement", "gate": "finish", "critics": "review"}
SKILL_CARRIER = "skill"
SKILLS: dict[str, str] = {"implement": "mjolnir:implement", "tests": "mjolnir:implement",
                          "attempt": "mjolnir:implement", "gate": "mjolnir:finish",
                          "critics": "mjolnir:review"}
ATTEMPTS_PATH = "orchestration.attempts"

# What each leg carries, stated once: the part of its role it runs, and where it
# stops. The common rules every leg is held to are `LEG_RULES`.
LEG_WORK: dict[str, str] = {
    "implement": (
        "Carry the implementing leg: the item's own acceptance condition worked into the tree, "
        "its design stage (the research, the practice note, the implementation plan and the test "
        "plan, kept on every item), the scenarios the test plan names, written and recorded "
        "before any other edit, and the test each criterion is read by where the role runs it, "
        "to that role's hand-over. On a return, start from what the goal reading below names "
        "open."),
    "gate": (
        "Carry the first finishing pass only: the commit, the push, the change opened (or the "
        "open one pushed to), and the host's answer about it read. Stop before the reviewing "
        "role. Return the change as owner/repo#number and its head commit."),
    "critics": (
        "Carry the reviewing role at the change's head, to the record of its pass: the two "
        "answers it records about itself, written on the change. Its delegated critic is "
        "dispatched for it, so ask for it below. Stop before the second finishing pass."),
    "tests": (
        "Carry the implementing leg up to its tests and not past them: its design stage, the "
        "scenarios its test plan names, written and recorded, and every criterion of the item's "
        "ledger classified, and left with a confirmed test, "
        "with the check the repository already runs, or stood uncovered with its reason "
        "(schema § 44). Write no implementation: {count} "
        "attempts are cut from this tree after you hand over, each carrying the implementation, "
        "and each is graded by the tests you leave."),
    "attempt": (
        "Carry the implementing leg in this attempt's tree, which is attempt {number} of "
        "{count}, cut from the claim tree's head with the criteria's tests laid over it. ⛔ The "
        "tests are registered and confirmed already: register, confirm, record or uncover "
        "nothing in the ledger, and change no test file, since this attempt is graded by "
        "running those tests here and a changed test grades as failing. ⛔ Work in this tree "
        "alone; the other attempts run beside you in theirs. ⛔ An attempt records nothing, so "
        "`ledger.py read` reads every tested criterion open here whatever the work does: the "
        "reading your hand-over is taken on is `ledger.py grade --item {item} --root` this tree. "
        "Hand over once it reads every criterion held, or once the work can be taken no "
        "further in this tree, saying which."),
}

LEG_RULES = (
    "You are one leg of item {item}'s pipeline, run by the session holding the item's claim "
    "(schema {citation}). Invoke the skill `{skill}` with the argument `{item}` and work in the "
    "tree {root}. {work}\n\n"
    "⛔ Stop at that role's own hand-over and return it: the pipeline enters the next role, so "
    "do not enter it yourself, whatever the skill says about entering the next leg. ⛔ You hold "
    "no agent tool and no question tool. Where the role dispatches a subagent, return status "
    "`dispatch` with one entry per subagent: its agentType (one of {readers}) and the whole "
    "brief it starts with. You are entered again with what each returned. Where the role asks "
    "the person, return status `ask` with the question, its options and any text owed whole "
    "before it, and nothing is decided for them. Where the role stops, return status `stopped` "
    "with what stopped it.\n\n"
    "The plugin's scripts are at {scripts} and the skills root is {skills_root}: a shell here "
    "does not set CLAUDE_PLUGIN_ROOT, so name them by these paths.")

GOAL_PROMPT = (
    "Run this one command, verbatim, and return what it printed, as the verdict, the detail and "
    "the brief it names: python3 {script} goal --root {root}\n"
    "Run nothing else, and change nothing.")

# The two steps of several attempts that are commands and not legs: the cut, and the settling
# that grades every attempt, carries the winner's work into the claim tree and removes every
# attempt tree. ⛔ Neither judges anything, so the agent running one runs it verbatim.
COMMAND_PROMPT = (
    "Run this one command, verbatim, and return `ok` true where it exited zero and false "
    "otherwise, what it printed as the detail, and, where it printed a `winner`, that number as "
    "the winner: python3 {script} --skills-root {skills_root} {operation} --item {item} "
    "--root {root}\n"
    "Run nothing else, and change nothing.")
COMMAND_STEPS: tuple[str, ...] = ("cut", "settle")

# Stages the pipeline reports, in the item's own order, each carried by a leg.
# `research`, `contract` and `tests` are steps of the implementing leg, run where
# that role runs them, with their readers dispatched for it.
STAGES: tuple[tuple[str, str], ...] = (
    ("research", "implement"),
    ("contract", "implement"),
    ("tests", "implement"),
    ("attempts", "session"),
    ("implementation", "implement"),
    ("gate", "gate"),
    ("critics", "critics"),
    ("goal", "goal"),
    ("merge_ask", "session"),
)


class OrchestrateError(Exception):
    """A request this carrier refuses."""


def _mode(data: reader.Block, undeclared: list[str]) -> tuple[str, str]:
    stated = reader.as_block(data.get("orchestration")).get("item")
    held_back = [path for path in undeclared if path in ("orchestration", "orchestration.item")]
    if held_back:
        return DEFAULT_MODE, (f"`{held_back[0]}` is a key the surface declares nowhere yet, so "
                              "it resolves nothing")
    if stated is None:
        return DEFAULT_MODE, "the project states no `orchestration.item`"
    if stated not in MODES:
        raise OrchestrateError(f"`orchestration.item` is {stated!r}, which is none of "
                               f"{', '.join(MODES)} ({CITATION}).")
    return str(stated), f"the project states `orchestration.item: {stated}`"


def _legs_enterable(data: reader.Block, why: str) -> None:
    """Refuse a running pipeline over a role no leg can enter.

    ⛔ A leg invokes its role's skill, so a role the project carries any other way -- a command
    or a hook of its own -- is one no leg can enter. Refused rather than replaced by the
    toolkit's skill: which carrier a leg runs through is `carriers`'s answer (§ 7).
    """
    carriers = reader.as_block(data.get("carriers"))
    for role in ROLES.values():
        stated = carriers.get(role)
        if stated is not None and stated != SKILL_CARRIER:
            raise OrchestrateError(
                f"{why}, and `carriers.{role}` is `{stated}`: a leg enters its role through the "
                f"role's skill, so a role carried as a `{stated}` is one no leg can enter. State "
                f"`orchestration.item: none`, or carry the role as a skill ({CITATION}).")


def decide(data: reader.Block, undeclared: list[str]) -> reader.Block:
    """Whether one carrier runs the item's legs, and the mechanism it runs them through."""
    mode, why = _mode(data, undeclared)
    if mode == DEFAULT_MODE:
        return {"mode": mode, "runs": False,
                "reason": f"{why}; each leg enters the next in the session holding the item, "
                          f"as § The loop states ({CITATION})."}
    _legs_enterable(data, why)
    return {"mode": mode, "runs": True,
            "reason": f"{why}; the session holding the claim runs the legs through "
                      f"{'a workflow' if mode == 'workflow' else 'subagents'} and stops at the "
                      f"merge ask ({CITATION})."}


def _mapped(data: reader.Block, role: str) -> bool:
    return bool(reader.as_block(data.get("carriers")).get(role))


def _ledger_kept(resolved: reader.Config, root: str, item: str) -> bool:
    import ledger

    return os.path.isfile(ledger.path_for(resolved, root, item))


def attempts(resolved: reader.Config, root: str, item: str) -> tuple[int, str]:
    """How many attempts run for this item, and why.

    ⛔ One wherever the project states one or nothing, so a pipeline reads exactly as it did
    before the key. ⛔ And one where the item keeps no criteria ledger: an attempt is graded by
    the ledger's checks and never by a judgement of its work, so with nothing to grade by, the
    several attempts the project asked for would be chosen between by nobody.
    """
    stated = resolved.get(ATTEMPTS_PATH)
    count = stated if isinstance(stated, int) and not isinstance(stated, bool) else 1
    if count < 2:
        return 1, (f"`{ATTEMPTS_PATH}` is one, so the implementing leg runs once, in the claim "
                   f"tree ({CITATION})")
    if not _ledger_kept(resolved, root, item):
        return 1, (f"`{ATTEMPTS_PATH}` is {count}, and the item keeps no criteria ledger, so "
                   f"nothing would grade the attempts and one runs, in the claim tree "
                   f"({CITATION}, § 44)")
    return count, (f"`{ATTEMPTS_PATH}` is {count}: {count} attempts are cut from the claim "
                   f"tree's head, graded by the ledger's checks, and every tree but the "
                   f"winner's work is removed ({CITATION})")


def spend(count: int) -> str:
    """What several attempts cost, for the reply to state (§ 19's rule that a spend is named)."""
    return (f"{count} attempts run the implementing leg {count} times side by side where one "
            f"would run once: the implementation's spend is {count} times one leg's. The tests "
            "are written once, before the cut, and the gate, the critics and the goal run once, "
            f"over the winner ({CITATION}).")


def plan(resolved: reader.Config, item: str, root: str, estimate: str | None) -> reader.Block:
    """The stages in order, each with whether it runs for this item and why."""
    import research

    data = resolved.data
    decided = decide(data, resolved.undeclared())
    researched = research.decide(data, resolved.undeclared(), "implement", estimate, False)
    scope = resolved.get("contract.scope")
    kept = _ledger_kept(resolved, root, item)
    critics = resolved.get("critics")
    count, counted = attempts(resolved, root, item)
    stages: list[reader.Value] = []
    for key, leg in STAGES:
        if key == "attempts" and count < 2:
            # ⛔ At one attempt the stage is not laid out at all, so the plan is the one it was
            # before the key; why one runs is said on the implementation stage instead.
            continue
        runs: bool
        why: str
        readers: list[reader.Value] = []
        if key == "research":
            runs = researched.get("runs") is True
            why = reader.as_text(researched.get("reason"))
            readers = ["mjolnir:researcher"] if runs else []
        elif key == "contract":
            runs = scope not in (None, "none")
            if not runs:
                why = (f"`contract.scope` resolves to `{scope or 'none'}`: the item's own "
                       "acceptance condition is the only statement of what done means (§ 46)")
            elif kept:
                why = (f"`contract.scope` is `{scope}`, and the item keeps its criteria ledger "
                       "already, so the criteria written before the work stand (§ 44, § 46)")
            else:
                why = (f"`contract.scope` is `{scope}`: the implementing leg opens the item's "
                       "criteria ledger from its acceptance condition before its first edit, "
                       "after the contract critic's pass over them counted nothing (§ 44, § 45, "
                       "§ 46)")
            readers = ["mjolnir:critic"] if runs and not kept else []
        elif key == "tests":
            runs = kept
            why = ("the item keeps a criteria ledger, so each criterion's test is written by the "
                   "blind test writer and confirmed by a critic (§ 44)") if kept else \
                  "the item keeps no criteria ledger, so no test writer is dispatched (§ 44)"
            readers = ["mjolnir:test-writer", "mjolnir:critic"] if kept else []
        elif key == "attempts":
            runs = True
            why = (f"{counted}. The session runs `orchestrate.py cut` after the tests leg, "
                   f"enters an `attempt` leg in each tree, then runs `orchestrate.py settle`. "
                   f"{spend(count)}")
        elif key == "implementation":
            runs = True
            why = ("the project maps the implementing role" if _mapped(data, "implement") else
                   "the project maps no implementing role, and the leg is not skipped for it: "
                   "the pipeline's own leg does the work (§ The loop)")
            if count > 1:
                why += (f"; on the first pass it is carried by the {count} attempts, and on a "
                        "return by the implementing leg in the claim tree")
            elif resolved.get(ATTEMPTS_PATH) not in (None, 1):
                why += f"; {counted}"
        elif key == "gate":
            runs = _mapped(data, "finish")
            why = ("the first finishing pass opens the change and reads the host's runs at its "
                   "head (§ 2, § 13)") if runs else \
                  "the project maps no finishing role, so the route ends with the work in the tree"
        elif key == "critics":
            runs = _mapped(data, "review") and _mapped(data, "finish")
            if runs:
                why = (f"the reviewing role, with {critics} critic(s) reading the diff and one at "
                       "every other point it dispatches one (§ 45)")
                if resolved.get(reader.RADIUS_MODE) == reader.RADIUS_READ:
                    why += ("; a large radius has two or more read the diff, and moves no level "
                            "of a dispatch a workflow makes (§ 57)")
            elif not _mapped(data, "finish"):
                why = ("the project maps no finishing role, so the route ends at the gate and no "
                       "change is opened for a review to read (§ The loop)")
            else:
                why = ("the project maps no reviewing role, so the finishing pass answers its "
                       "record and the merge ask says so (§ The loop)")
            readers = ["mjolnir:critic"] if runs else []
        elif key == "goal":
            runs = True
            why = (f"read after every pass as the `Stop` hook's goal arm reads it, within "
                   f"`goal.budget` {resolved.get('goal.budget')} returns (§ The loop, § 46)")
        else:
            runs = True
            why = ("put by the session holding the claim, never by a leg: a leg holds no "
                   "question tool, and the merge is the person's act (§ The loop)")
        stages.append({"stage": key, "carried_by": leg, "runs": runs, "why": why,
                       "readers": readers})
    answer: reader.Block = {"item": item, "mode": decided["mode"], "runs": decided["runs"],
                            "stages": stages}
    if count > 1:
        answer["attempts"] = count
        answer["spend"] = spend(count)
    return answer


def _comment_rule(skills_root: str, asked: list[str] | None) -> str:
    import ledger

    try:
        rule = surface.whole_unit(ledger.COMMENT_RULE, skills_root)
    except LookupError as error:
        raise OrchestrateError(f"the rule on comments in code cannot be handed to a leg: {error} "
                               f"({CITATION}).") from error
    named = "".join(f"\n- {text}" for text in asked or []) or " none"
    return (f"\n\nThis rule binds every line of code you write in this leg. What the item and the "
            f"project's stated practices ask for, you read yourself. Comments in code the person "
            f"asked for:{named}\n\n{rule}")


def leg_prompt(key: str, item: str, root: str, skills_root: str, count: int = 1,
               number: int | None = None, *, asked: list[str] | None = None) -> str:
    """What one leg is told: the work it carries and the rules every leg is held to.

    `root` is the claim tree for every leg; an `attempt` leg is told its own attempt tree,
    derived from it by the claim's carrier and never composed here.
    """
    import claim

    if key == "goal":
        return GOAL_PROMPT.format(script=os.path.join(HERE, "orchestrate.py"), root=root)
    if key not in LEG_WORK:
        raise OrchestrateError(f"`{key}` is no leg of the pipeline; the legs are "
                               f"{', '.join(LEG_CHOICES)} ({CITATION}).")
    tree = root
    if key in ATTEMPT_LEGS and count < 2:
        raise OrchestrateError(f"the `{key}` leg runs only where several attempts do, and "
                               f"{count} is not several ({CITATION}).")
    if key == "attempt":
        if number is None or not 1 <= number <= count:
            raise OrchestrateError(f"an attempt leg names its attempt, one of 1 to {count} "
                                   f"({CITATION}).")
        # The same top the cut reads, so the tree a leg is told is the tree that was cut.
        tree = str(claim.attempt_tree(_top(root), number))
    work = LEG_WORK[key].format(count=count, number=number, item=item)
    told = LEG_RULES.format(item=item, citation=CITATION, skill=SKILLS[key], root=tree,
                            work=work, readers=", ".join(READERS), scripts=HERE,
                            skills_root=skills_root)
    return told + _comment_rule(skills_root, asked) if key in CODE_LEGS else told


def command_prompt(operation: str, item: str, root: str, skills_root: str) -> str:
    """What the agent running the cut or the settling is told: one command, verbatim."""
    if operation not in COMMAND_STEPS:
        raise OrchestrateError(f"`{operation}` is none of {', '.join(COMMAND_STEPS)} "
                               f"({CITATION}).")
    return COMMAND_PROMPT.format(script=os.path.join(HERE, "orchestrate.py"),
                                 skills_root=skills_root, operation=operation, item=item,
                                 root=root)


def script_args(resolved: reader.Config, item: str, root: str, change: str | None, *,
                asked: list[str] | None = None) -> reader.Block:
    """The workflow's name, the plugin carrying it, and its arguments. ⛔ Refused outside `workflow`."""
    mode, why = _mode(resolved.data, resolved.undeclared())
    if mode != "workflow":
        raise OrchestrateError(f"{why}, so no workflow is run: the script is the `workflow` "
                               f"mechanism's alone ({CITATION}).")
    _legs_enterable(resolved.data, why)
    return {"name": WORKFLOW, "plugin": f"{WORKFLOW_PLUGIN}@{MARKETPLACE}",
            "args": pipeline_args(resolved, item, root, change, asked=asked)}


def pipeline_args(resolved: reader.Config, item: str, root: str, change: str | None,
                  tag: str | None = None, *, asked: list[str] | None = None) -> reader.Block:
    """One item's pipeline arguments: what `item.js` reads, and what `milestone.js` hands each item.

    ⛔ The one statement of an item's pipeline, so a grouping's link (§ 51) runs each item exactly
    as `script` would run it alone. `tag` names the item in every label where several share a run,
    and is absent for one item, so the arguments `script` hands are the ones it handed before.
    """
    skills_root = os.path.abspath(resolved.skills_root)
    # The route ends at the first unmapped finishing role, so nothing after the gate runs
    # without it (§ The loop's absent-leg rules).
    order = ["implement"]
    if _mapped(resolved.data, "finish"):
        order.append("gate")
        if _mapped(resolved.data, "review"):
            order.append("critics")
    legs: list[reader.Value] = [
        {"key": key, "phase": PHASES[key],
         "prompt": leg_prompt(key, item, root, skills_root, asked=asked)}
        for key in (*order, "goal")]
    budget = resolved.get("goal.budget")
    args: reader.Block = {"item": item, "order": list(order), "legs": legs,
                          "readers": list(READERS), "max_rounds": MAX_ROUNDS,
                          "budget": budget if isinstance(budget, int) else 3}
    if change:
        args["change"] = change
    if tag:
        args["tag"] = tag
    # ⛔ At one attempt nothing below is added, so the run is the one it was before the key. ⛔ Nor
    # where a change is already open: attempts are the first implementation of an item, and a run
    # resumed over an open change carries work already settled, which a second set of attempts
    # would spend the multiple on again.
    count, _ = attempts(resolved, root, item)
    if count > 1 and not change:
        legs.append({"key": "tests", "phase": PHASES["tests"],
                     "prompt": leg_prompt("tests", item, root, skills_root, count, asked=asked)})
        for step in COMMAND_STEPS:
            legs.append({"key": step, "phase": PHASES["attempt"],
                         "prompt": command_prompt(step, item, root, skills_root)})
        args["attempts"] = count
        args["attempt_legs"] = [
            {"key": f"attempt-{number}", "number": number, "phase": PHASES["attempt"],
             "prompt": leg_prompt("attempt", item, root, skills_root, count, number,
                                  asked=asked)}
            for number in range(1, count + 1)]
        args["spend"] = spend(count)
    return args


# --- several attempts -------------------------------------------------------


def _held_ledger(resolved: reader.Config, root: str, item: str) -> reader.Block:
    import ledger

    path = ledger.path_for(resolved, root, item)
    if not os.path.isfile(path):
        raise OrchestrateError(f"item {item} keeps no criteria ledger at {path}, so nothing "
                               f"grades an attempt ({CITATION}, § 44).")
    return ledger.load(path, item)


def cut(resolved: reader.Config, item: str, root: str) -> reader.Block:
    """Cut the item's attempt trees from the claim tree's head, its tests laid over each.

    ⛔ Refused where fewer than two attempts run, and where a criterion carries neither a
    confirmed test, a check nor a written reason: an attempt would be graded on nothing for it.
    """
    import claim
    import ledger

    root = _top(root)
    count, why = attempts(resolved, root, item)
    if count < 2:
        raise OrchestrateError(f"{why}, so no attempt tree is cut.")
    held = _held_ledger(resolved, root, item)
    unready = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(held.get("criteria"))
               if entry.get("state") != ledger.UNCOVERED
               and entry.get("form") != ledger.CHECK_FORM
               and not isinstance(reader.as_block(entry.get("test")).get("confirmed"), dict)]
    if unready:
        raise OrchestrateError(
            f"criteria {', '.join(unready)} carry no confirmed test and no check and stand "
            f"uncovered with no reason, so an attempt would be graded on nothing for them. The "
            f"tests leg leaves each one confirmed, a check or uncovered before the cut "
            f"({CITATION}, § 44).")
    laid = ledger.test_paths(held)
    try:
        if claim.attempt_trees(root, root):
            raise OrchestrateError(
                f"attempt trees of {root} are already standing, kept by a settling that refused. "
                f"`orchestrate.py discard` removes them, carrying nothing ({CITATION}).")
        made = claim.cut_attempts(root, root, count, laid)
        base = claim.git(root, "rev-parse", "HEAD").stdout.strip()
    except claim.ClaimError as error:
        raise OrchestrateError(str(error)) from error
    return {"item": item, "base": base, "laid": list(laid),
            "trees": [str(place) for place in made], "spend": spend(count)}


def _attempt_number(tree: str) -> int:
    leaf = os.path.basename(tree.rstrip(os.sep))
    return int(leaf) if leaf.isdigit() else 0


def settle(resolved: reader.Config, item: str, root: str) -> reader.Block:
    """Grade every attempt by the ledger's checks, carry the winner's work, remove every tree.

    ⛔ The winner is the attempt holding the most criteria, the lowest-numbered one on a tie: a
    count, never a reading of the work. Its work is carried into the claim tree as a diff from the
    base, the laid tests left out, since the claim tree already holds them as registered. ⛔ Every
    attempt tree is then removed, the winner's included, and the removal is read back.
    """
    import claim
    import ledger

    root = _top(root)
    held = _held_ledger(resolved, root, item)
    laid = ledger.test_paths(held)
    try:
        trees = sorted(claim.attempt_trees(root, root), key=_attempt_number)
        if not trees:
            raise OrchestrateError(f"no attempt tree of {root} is standing, so there is nothing "
                                   f"to settle ({CITATION}).")
        base = claim.git(root, "rev-parse", "HEAD").stdout.strip()
        extra = claim.dirty_beyond(root, laid)
        if extra:
            raise OrchestrateError(
                f"the claim tree changed while the attempts ran ({', '.join(extra[:5])}), so the "
                f"winner's work cannot be carried into it whole. The attempt trees are kept; "
                f"`orchestrate.py discard` removes them ({CITATION}).")
        config = ledger.config_digest(resolved)
        grades: list[reader.Value] = []
        best: tuple[int, int] | None = None
        winner = ""
        for tree in trees:
            number = _attempt_number(tree)
            moved = claim.git(tree, "merge-base", "--is-ancestor", base, "HEAD", check=False)
            if moved.returncode != 0:
                grades.append({"attempt": number, "tree": tree, "held": 0,
                               "why": "its head does not descend from the claim tree's head"})
                continue
            graded = ledger.grade(held, tree, config)
            grades.append({"attempt": number, "tree": tree, "held": graded["held"],
                           "of": graded["of"], "criteria": graded["criteria"]})
            counted = graded["held"]
            score = counted if isinstance(counted, int) else 0
            if best is None or score > best[0]:
                best, winner = (score, number), tree
        if not winner:
            raise OrchestrateError(f"no attempt descends from the claim tree's head, so none can "
                                   f"be carried. The attempt trees are kept; "
                                   f"`orchestrate.py discard` removes them ({CITATION}).")
        claim.git(winner, "add", "-A")
        excluded = [f":(exclude){path}" for path in laid]
        patch = claim.git(winner, "diff", "--cached", "--binary", base, "--", ".",
                          *excluded).stdout
        changed = claim.git(winner, "diff", "--cached", "--name-only", base, "--", ".",
                            *excluded).stdout.split()
        if patch.strip():
            applied = subprocess.run(["git", "-C", root, "apply", "--binary", "-"], input=patch,
                                     capture_output=True, text=True, check=False)
            if applied.returncode != 0:
                raise OrchestrateError(
                    f"the winning attempt's work did not apply to the claim tree: "
                    f"{applied.stderr.strip()[-300:]}. The attempt trees are kept; "
                    f"`orchestrate.py discard` removes them ({CITATION}).")
        removed, left = claim.remove_attempts(root, root)
    except (claim.ClaimError, ledger.LedgerError) as error:
        raise OrchestrateError(str(error)) from error
    # ⛔ The grade recorded nothing, so the claim tree's ledger would still read every tested
    # criterion open over work that passes it, and the goal would spend a return on it. Each
    # confirmed test, and each check, is therefore run once more where the work now is, through
    # `record`, the one path a criterion moves by (§ 44).
    path = ledger.path_for(resolved, root, item)
    recorded: list[reader.Value] = []
    for entry in reader.as_blocks(held.get("criteria")):
        if entry.get("form") != ledger.CHECK_FORM and not isinstance(
                reader.as_block(entry.get("test")).get("confirmed"), dict):
            continue
        ident = reader.as_text(entry.get("id"))
        try:
            state = reader.as_text(ledger.record(path, item, ident, root, config).get("state"))
            recorded.append({"id": ident, "state": state})
        except ledger.LedgerError as error:
            recorded.append({"id": ident, "state": "unrecorded", "why": str(error)})
    number = _attempt_number(winner)
    tie = [reader.as_block(g).get("attempt") for g in grades
           if best is not None and reader.as_block(g).get("held") == best[0]]
    return {"item": item, "base": base, "winner": number,
            "why": (f"attempt {number} holds {best[0] if best else 0} criteria, the most of any"
                    + (f"; attempts {', '.join(str(t) for t in tie)} tie, and the lowest wins"
                       if len(tie) > 1 else "")),
            "grades": grades, "carried": [*changed], "recorded": recorded,
            "removed": [*removed], "left": [*left], "settled": not left}


def discard(resolved: reader.Config, item: str, root: str) -> reader.Block:
    """Remove every attempt tree of the claim tree, carrying nothing.

    What clears the trees a refused settling kept, so the item can be cut again or go on in the
    claim tree alone, without giving up its claim. ⛔ Nothing is graded and nothing is carried.
    """
    import claim

    root = _top(root)
    try:
        removed, left = claim.remove_attempts(root, root)
    except claim.ClaimError as error:
        raise OrchestrateError(str(error)) from error
    return {"item": item, "removed": [*removed], "left": [*left], "settled": not left}


def _top(root: str) -> str:
    """The top of the claim tree `root` is in: attempt trees and test paths are read from it."""
    import ledger

    return ledger.top(root)


# --- the goal ---------------------------------------------------------------


def goal(root: str, read: GoalRead | None = None) -> reader.Block:
    """The goal at `root`, from the one reading the `Stop` hook's goal arm takes.

    ⛔ Never a second derivation: a return is counted in the ledger by that
    reading itself, so the pipeline's returns and the hook's are one count.
    """
    if read is None:
        import check_reply_defers_nothing as stop

        def read(cwd: str) -> dict[str, object]:
            return dict(stop.goal_reading(cwd))
    reading = read(root)
    if reading.get("block") is True:
        return {"verdict": "return", "detail": str(reading.get("reason") or ""),
                "brief": str(reading.get("brief") or "")}
    report = reading.get("report")
    if isinstance(report, str) and report:
        return {"verdict": "stop" if reading.get("stop") is True else "unread",
                "detail": report, "brief": ""}
    return {"verdict": "met",
            "detail": ("no criterion is open and no metric is short, or the item keeps no "
                       "criteria ledger to read one from: whether it is implemented is the "
                       "merge ask's to disclose (§ The loop)"),
            "brief": ""}


# --- the records ------------------------------------------------------------

CHANGE = re.compile(r"^(?P<slug>[\w.-]+/[\w.-]+)#(?P<number>[0-9]+)$")


def _run(args: list[str], root: str) -> tuple[int, str]:
    try:
        done = subprocess.run([sys.executable, *args], cwd=root, capture_output=True, text=True,
                              timeout=120, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        return 2, f"{type(error).__name__}"
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def _branch(root: str) -> str:
    done = subprocess.run(["git", "-C", root, "symbolic-ref", "--short", "-q", "HEAD"],
                          capture_output=True, text=True, timeout=10, check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def records(resolved: reader.Config, item: str, change: str, root: str,
            host: HostRun | None = None,
            run: Callable[[list[str], str], tuple[int, str]] = _run) -> reader.Block:
    """Every record the hooks and the later legs read, each present, absent or not due."""
    import claim
    import enforce

    matched = CHANGE.match(change)
    if not matched:
        raise OrchestrateError(f"`{change}` is not a change named as owner/repo#number "
                               f"({CITATION}).")
    slug, number = matched.group("slug"), matched.group("number")
    rows: list[reader.Value] = []

    def row(name: str, state: str, detail: str, read_by: str) -> None:
        rows.append({"record": name, "state": state, "detail": detail, "read_by": read_by})

    branch = _branch(root)
    on_item = bool(branch) and claim.ref_is_for_item(branch, item)
    published: str | None = None
    if on_item:
        try:
            published = claim.remote_ref_sha(root, "origin", branch, timeout=30)
        except claim.ClaimError as error:
            row("claim", "unread", str(error), "claim.py status, every later start")
    if on_item and published:
        row("claim", "present", f"`{branch}` is published at {published[:12]}",
            "claim.py status, every later start")
    elif not rows:
        row("claim", "absent", f"the tree is on `{branch or 'no branch'}`, which is "
            + ("not published" if on_item else f"no claim on item {item}"),
            "claim.py status, every later start")

    head, _, unread = enforce.change_head(slug, number, run=host)
    if unread:
        row("change", "unread", unread, "the finishing role's second pass, enforce.py guard")
    else:
        row("change", "present", f"{change} at {head[:12]}",
            "the finishing role's second pass, enforce.py guard")
    comments, unread_comments = enforce.host_comments(slug, number, run=host)
    # Due whether or not the project maps a reviewing role: with none, the
    # finishing pass answers both about its own pass (§ The loop).
    for question in ("review_depth", "plan_run_by"):
        if unread_comments:
            row(question, "unread", unread_comments, "the merge ask, which discloses it")
            continue
        answer = enforce.recorded_answer(comments, question)
        if answer is None:
            row(question, "absent", f"no answer to `{question}` is recorded on {change}",
                "the merge ask, which discloses it")
        else:
            at = answer.get("at commit", "")
            row(question, "present", f"{answer['answer']!r}, by {answer['answered by']}"
                + (f", at {at[:12]}" if at else ""), "the merge ask, which discloses it")

    import ledger
    import qa

    if _ledger_kept(resolved, root, item):
        code, said = run([os.path.join(HERE, "ledger.py"), "--skills-root", resolved.skills_root,
                          "read", "--item", item, "--root", root], root)
        row("ledger", "present" if code in (0, 1) else "unread",
            "every criterion passing or uncovered" if code == 0 else
            ("a criterion is open" if code == 1 else said.strip()[-300:]),
            "the `Stop` hook's goal arm, the reviewing role, the merge setting")
        bundle = qa.path_for(resolved, root, item)
        if os.path.isfile(bundle):
            code, said = run([os.path.join(HERE, "qa.py"), "--skills-root", resolved.skills_root,
                              "read", "--item", item, "--root", root], root)
            row("qa_bundle", "present" if code in (0, 1) else "unread",
                "every criterion read at this head" if code == 0 else said.strip()[-300:],
                "the reviewing role's 8b, the merge ask")
        else:
            row("qa_bundle", "absent", f"no evidence bundle is kept at {bundle}",
                "the reviewing role's 8b, the merge ask")
    else:
        where = ledger.path_for(resolved, root, item)
        row("ledger", "not_due", f"the item keeps no criteria ledger ({where})",
            "the `Stop` hook's goal arm")
        row("qa_bundle", "not_due", "no ledger, so 8b takes no readings",
            "the reviewing role's 8b")

    # ⛔ Due on every item, workers or none: § 47 keeps the four documents either way.
    code, said = run([os.path.join(HERE, "research.py"), "--skills-root",
                      resolved.skills_root, "read", "--item", item, "--root", root], root)
    # Exit 1 is a document missing; anything else is a reader that could not answer.
    row("research", "present" if code == 0 else ("absent" if code == 1 else "unread"),
        "the plan, the research, the implementation plan and the test plan, over this tree"
        if code == 0 else said.strip()[-300:], "the implementing leg on a return or a resumed window, "
        "the approach ask, the reviewing role")

    due = [r for r in rows if reader.as_block(r).get("state") != "not_due"]
    holds = all(reader.as_block(r).get("state") == "present" for r in due)
    return {"item": item, "change": change, "records": rows, "holds": holds}


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    value: object = getattr(args, name, None)
    return value if isinstance(value, str) else None


def comments_asked(args: argparse.Namespace) -> list[str]:
    given: object = getattr(args, "comment_asked", None)
    if not isinstance(given, list):
        return []
    held: list[object] = given
    return [entry for entry in held if isinstance(entry, str)]


def _print(answer: object) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("decide", help="whether one carrier runs the legs, and through what")
    one = sub.add_parser("plan", help="the stages in order, each with whether it runs here")
    one.add_argument("--item", required=True)
    one.add_argument("--root", default=".")
    one.add_argument("--estimate")
    told = sub.add_parser("leg", help="what one leg is told")
    told.add_argument("--stage", required=True, choices=LEG_CHOICES)
    told.add_argument("--item", required=True)
    told.add_argument("--root", default=".")
    told.add_argument("--attempt", type=int, default=None,
                      help="the attempt an `attempt` leg carries, numbered from one")
    for step, said in (("cut", "cut the item's attempt trees from the claim tree's head"),
                       ("settle", "grade every attempt, carry the winner, remove every tree"),
                       ("discard", "remove every attempt tree, carrying nothing")):
        node = sub.add_parser(step, help=said)
        node.add_argument("--item", required=True)
        node.add_argument("--root", default=".")
    run = sub.add_parser("script", help="the workflow's name and its arguments")
    run.add_argument("--item", required=True)
    run.add_argument("--root", default=".")
    run.add_argument("--change")
    for node in (told, run):
        node.add_argument("--comment-asked", action="append", default=None,
                          help="a comment in code the person asked for, in their own words, "
                               "once per ask")
    reading = sub.add_parser("goal", help="the goal at the tree, as the Stop hook reads it")
    reading.add_argument("--root", default=".")
    kept = sub.add_parser("records", help="every record the hooks and later legs read")
    kept.add_argument("--item", required=True)
    kept.add_argument("--change", required=True)
    kept.add_argument("--root", default=".")
    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    testing: object = args.self_test
    if testing:
        return self_test()
    chosen = _arg(args, "operation")
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    root = os.path.abspath(_arg(args, "root") or ".")
    import ledger

    if chosen == "goal":
        answer = goal(root)
        _print(answer)
        return 0 if answer["verdict"] in ("met", "unread") else 1
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        item = _arg(args, "item") or ""
        if chosen == "decide":
            answer = decide(resolved.data, resolved.undeclared())
            _print(answer)
            return 0 if answer["runs"] is True else 3
        if chosen == "plan":
            _print(plan(resolved, item, root, _arg(args, "estimate")))
            return 0
        if chosen == "leg":
            number: object = getattr(args, "attempt", None)
            stage = _arg(args, "stage") or ""
            # Read only for the legs that run where attempts do, so every other leg is told what
            # it was told before the key, whatever the tree.
            count = attempts(resolved, root, item)[0] if stage in ATTEMPT_LEGS else 1
            print(leg_prompt(stage, item, root, os.path.abspath(resolved.skills_root), count,
                             number if isinstance(number, int) else None,
                             asked=comments_asked(args)))
            return 0
        if chosen == "cut":
            _print(cut(resolved, item, root))
            return 0
        if chosen in ("settle", "discard"):
            settled = (settle if chosen == "settle" else discard)(resolved, item, root)
            _print(settled)
            return 0 if settled["settled"] is True else 1
        if chosen == "script":
            _print(script_args(resolved, item, root, _arg(args, "change"),
                               asked=comments_asked(args)))
            return 0
        held = records(resolved, item, _arg(args, "change") or "", root)
        _print(held)
        return 0 if held["holds"] is True else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except ledger.Unreadable as error:
        # The tree the item's ledger is keyed by could not be read: no answer, never a stage
        # read as not running.
        print(str(error), file=sys.stderr)
        return 2
    except OrchestrateError as error:
        _print({"refused": str(error)})
        return 1


# --- the suite --------------------------------------------------------------

EXAMPLES = os.path.join(HERE, "..", "config", "examples")
# The example the plants start from: one mapping the finishing and reviewing
# roles and not the implementing one, so both arms of `_mapped` have a subject.
BASE = "github-issues.yaml"


def _example(**overrides: reader.Value) -> reader.Config:
    import yaml

    with open(os.path.join(EXAMPLES, BASE), encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = reader.as_block(reader.as_value(loaded))
    for path, value in overrides.items():
        block, *rest = path.split(".")
        if rest:
            inner = dict(reader.as_block(data.get(block)))
            inner[rest[0]] = value
            data[block] = inner
        elif value is None:
            data.pop(block, None)
        else:
            data[block] = value
    return reader.load_text(yaml.safe_dump(data, sort_keys=False), EXAMPLES)


# The workflow script run under node with a planted `agent`: a leg that always asks for a
# dispatch, and one that asks the bound's worth of times and then hands over. ⛔ Node absent is
# a failed check rather than a skip, so the suite never reads as held over a script it never ran.
ROUNDS_HARNESS = r"""
const fs = require('fs')
const src = fs.readFileSync(process.argv[2], 'utf8').replace('export const meta', 'const meta')
const bound = Number(process.argv[3])
const F = Object.getPrototypeOf(async function () {}).constructor
async function run(handAfter) {
  let entries = 0
  const agent = async (p, o) => {
    if (o.schema && o.schema.properties.verdict) return { verdict: 'met', detail: 'm' }
    if (o.schema) {
      entries++
      if (handAfter !== null && entries > handAfter) return { status: 'handed_over', detail: 'h' }
      return { status: 'dispatch', detail: 'd',
               dispatch: [{ id: 'x', agentType: 'mjolnir:critic', brief: 'b' }] }
    }
    return 'read'
  }
  const parallel = async ts => Promise.all(ts.map(t => t()))
  const args = { readers: ['mjolnir:critic'], max_rounds: bound, budget: 3, order: ['implement'],
    legs: [{ key: 'implement', phase: 'Implementation', prompt: 'p' },
           { key: 'goal', phase: 'Goal', prompt: 'g' }] }
  const r = await new F('args', 'agent', 'parallel', 'log', src)(args, agent, parallel, () => {})
  return { entries, dispatched: r.journal.filter(j => j.dispatched).length, outcome: r.outcome }
}
(async () => {
  console.log(JSON.stringify({ always: await run(null), bound: await run(bound) }))
})()
"""


def _run_script_rounds() -> reader.Block:
    """What the shipped script does with the two legs `ROUNDS_HARNESS` plants."""
    with tempfile.TemporaryDirectory() as where:
        harness = os.path.join(where, "rounds.js")
        with open(harness, "w", encoding="utf-8") as handle:
            handle.write(ROUNDS_HARNESS)
        try:
            done = subprocess.run(["node", harness, SCRIPT, str(MAX_ROUNDS)], capture_output=True,
                                  text=True, timeout=60, check=False)
        except (OSError, subprocess.SubprocessError) as error:
            return {"unrun": f"node could not be run ({type(error).__name__})"}
    if done.returncode != 0:
        return {"unrun": done.stderr.strip()[-300:]}
    parsed: object = json.loads(done.stdout)
    return reader.as_block(reader.as_value(parsed))


# The workflow script run with two attempts and a planted `agent` that hands over every leg and
# names attempt 2 the winner: the order the agents are started in, and every option they carry.
ATTEMPTS_HARNESS = r"""
const fs = require('fs')
const src = fs.readFileSync(process.argv[2], 'utf8').replace('export const meta', 'const meta')
const F = Object.getPrototypeOf(async function () {}).constructor
const calls = []
const agent = async (p, o) => {
  calls.push({ label: o.label, phase: o.phase, keys: Object.keys(o).sort() })
  if (o.schema && o.schema.properties.verdict) return { verdict: 'met', detail: 'm' }
  if (o.schema && o.schema.properties.ok) return { ok: true, detail: 'd', winner: 2 }
  return { status: 'handed_over', detail: o.label }
}
const parallel = async ts => Promise.all(ts.map(t => t()))
const leg = (key, phase) => ({ key, phase, prompt: key })
const args = { readers: ['mjolnir:critic'], max_rounds: 6, budget: 3, order: ['implement', 'gate'],
  legs: [leg('implement', 'Implementation'), leg('gate', 'Gate'), leg('goal', 'Goal'),
         leg('tests', 'Tests'), leg('cut', 'Attempts'), leg('settle', 'Attempts')],
  attempts: 2, spend: 's',
  attempt_legs: [{ ...leg('attempt-1', 'Attempts'), number: 1 },
                 { ...leg('attempt-2', 'Attempts'), number: 2 }] }
;(async () => {
  const r = await new F('args', 'agent', 'parallel', 'log', src)(args, agent, parallel, () => {})
  console.log(JSON.stringify({ calls, outcome: r.outcome }))
})()
"""


def _run_script_attempts() -> reader.Block:
    """What the shipped script starts, in order, with two attempts planted."""
    with tempfile.TemporaryDirectory() as where:
        harness = os.path.join(where, "attempts.js")
        with open(harness, "w", encoding="utf-8") as handle:
            handle.write(ATTEMPTS_HARNESS)
        try:
            done = subprocess.run(["node", harness, SCRIPT], capture_output=True, text=True,
                                  timeout=60, check=False)
        except (OSError, subprocess.SubprocessError) as error:
            return {"unrun": f"node could not be run ({type(error).__name__})"}
    if done.returncode != 0:
        return {"unrun": done.stderr.strip()[-300:]}
    parsed: object = json.loads(done.stdout)
    return reader.as_block(reader.as_value(parsed))


def _ledger_with_a_confirmed_test(resolved: reader.Config, root: str, item: str) -> None:
    """Open the item's ledger in `root` with c1 read by a confirmed test, red at the head."""
    import critic
    import ledger

    path = ledger.path_for(resolved, root, item)
    ledger.init(path, item, ["done.txt exists", "the guide reads clearly"])
    os.makedirs(os.path.join(root, "checks"))
    with open(os.path.join(root, "checks", "c1.sh"), "w", encoding="utf-8") as handle:
        handle.write("test -f done.txt\n")
    config = ledger.config_digest(resolved)
    files = ledger.file_digests(root, ["checks/c1.sh"])
    command = "sh checks/c1.sh"
    ledger.register_test(path, item, "c1", root, files, command,
                         ledger.observe_red(root, config, files, command, None))
    ledger.confirm(path, item, "c1", root, {"format": critic.FORMAT, "use": "test",
                                            "head": ledger.head(root), "criterion": "c1",
                                            "findings": []})
    ledger.uncover(path, item, "c2", "prose for a person; no command reads it")


def _without(*roles: str) -> reader.Config:
    """The base example running the workflow, with `roles` unmapped and their staging dropped."""
    import yaml

    with open(os.path.join(EXAMPLES, BASE), encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = reader.as_block(reader.as_value(loaded))
    carriers = {k: v for k, v in reader.as_block(data.get("carriers")).items() if k not in roles}
    commit = dict(reader.as_block(data.get("commit")))
    commit["staging"] = {k: v for k, v in reader.as_block(commit.get("staging")).items()
                         if k not in roles}
    overrides: dict[str, reader.Value] = {"orchestration.item": "workflow",
                                          "carriers": carriers, "commit": commit}
    return _example(**overrides)


def _scratch_repository(where: str, branch: str) -> str:
    root = os.path.join(where, "repo")
    os.makedirs(root)
    steps: tuple[tuple[str, ...], ...] = (
        ("init", "-q"), ("config", "user.email", "the-suite"), ("config", "user.name", "suite"),
        ("config", "commit.gpgsign", "false"))
    for step in steps:
        subprocess.run(["git", "-C", root, *step], check=True, capture_output=True, text=True)
    with open(os.path.join(root, "a.txt"), "w", encoding="utf-8") as handle:
        handle.write("one\n")
    after: tuple[tuple[str, ...], ...] = (
        ("add", "a.txt"), ("commit", "-q", "-m", "one"), ("checkout", "-q", "-b", branch))
    for step in after:
        subprocess.run(["git", "-C", root, *step], check=True, capture_output=True, text=True)
    # A bare `origin` that holds `main` and not the branch: a claim nobody published.
    bare = os.path.join(where, "origin.git")
    subprocess.run(["git", "init", "-q", "--bare", bare], check=True, capture_output=True,
                   text=True)
    for step in (("remote", "add", "origin", bare), ("push", "-q", "origin", "HEAD:refs/heads/main")):
        subprocess.run(["git", "-C", root, *step], check=True, capture_output=True, text=True)
    return root


def _hold_attempts(check: Callable[[str, bool, str], None]) -> None:
    """§ 50's several attempts: one changes nothing, and several are cut, graded and removed."""
    import claim

    print("\nSeveral attempts:")
    with tempfile.TemporaryDirectory() as where:
        root = _scratch_repository(where, "feature/7-the-export")
        def counted(number: int) -> reader.Config:
            overrides: dict[str, reader.Value] = {"orchestration.item": "workflow",
                                                  "orchestration.attempts": number}
            return _example(**overrides)

        unstated = _example(**{"orchestration.item": "workflow"})
        one, three = counted(1), counted(3)
        check("⛔ `attempts: 1` hands the workflow exactly the arguments stating nothing does",
              script_args(one, "7", root, None) == script_args(unstated, "7", root, None), "")
        check("and lays out exactly the same stages",
              plan(one, "7", root, None) == plan(unstated, "7", root, None), "")
        check("⛔ which are the stages laid out before the key, with no attempts stage among them",
              [reader.as_block(s).get("stage") for s in
               reader.as_list(plan(one, "7", root, None).get("stages"))]
              == ["research", "contract", "tests", "implementation", "gate", "critics", "goal",
                  "merge_ask"], "")
        no_ledger = script_args(three, "7", root, None)
        check("⛔ three attempts over an item keeping no ledger run one, since nothing grades them",
              no_ledger == script_args(unstated, "7", root, None)
              and "no criteria ledger" in attempts(three, root, "7")[1],
              attempts(three, root, "7")[1])
        refused: Exception | None = None
        try:
            cut(three, "7", root)
        except OrchestrateError as error:
            refused = error
        check("and no attempt tree is cut for it", refused is not None
              and not claim.attempts_dir(root).exists(), str(refused))

        two = counted(2)
        _ledger_with_a_confirmed_test(two, root, "7")
        handed = reader.as_block(script_args(two, "7", root, None).get("args"))
        attempt_legs = [reader.as_block(leg) for leg in reader.as_list(handed.get("attempt_legs"))]
        check("two attempts over an item keeping a ledger are handed to the workflow, with the "
              "spend stated", handed.get("attempts") == 2 and "2 times one leg's"
              in reader.as_text(handed.get("spend")), repr(handed.get("spend")))
        check("⛔ every attempt leg is told the tree mjolnir's claim derives for it",
              [str(claim.attempt_tree(_top(root), n)) in reader.as_text(leg.get("prompt"))
               for n, leg in zip((1, 2), attempt_legs)] == [True, True], "")
        check("and is told to leave the ledger and the tests alone",
              all("register, confirm, record or uncover nothing" in
                  reader.as_text(leg.get("prompt")) for leg in attempt_legs), "")
        check("⛔ and to take its hand-over on the grade at its tree, never on `ledger.py read`",
              all("ledger.py grade --item 7 --root" in reader.as_text(leg.get("prompt"))
                  for leg in attempt_legs), "")
        resumed = reader.as_block(script_args(two, "7", root, "o/r#9").get("args"))
        check("⛔ a run started over an open change runs no attempts",
              "attempts" not in resumed and "attempt_legs" not in resumed, repr(list(resumed)))
        laid_out = {reader.as_text(reader.as_block(s).get("stage")): reader.as_block(s)
                    for s in reader.as_list(plan(two, "7", root, None).get("stages"))}
        check("the plan runs the attempts stage, naming the cut, the settling and the spend",
              laid_out["attempts"]["runs"] is True and "orchestrate.py settle" in
              reader.as_text(laid_out["attempts"]["why"]), repr(laid_out["attempts"]))

        branches_before = claim.git(root, "branch", "--list").stdout
        made = cut(two, "7", root)
        trees = reader.as_list(made.get("trees"))
        check("the cut makes one tree per attempt, where the claim derives them",
              trees == [str(claim.attempt_tree(_top(root), n)) for n in (1, 2)], repr(trees))
        check("each with the registered test laid over it",
              all(os.path.isfile(os.path.join(reader.as_text(t), "checks", "c1.sh"))
                  for t in trees), "")
        with open(os.path.join(reader.as_text(trees[1]), "done.txt"), "w",
                  encoding="utf-8") as handle:
            handle.write("done\n")
        with open(os.path.join(reader.as_text(trees[0]), "elsewhere.txt"), "w",
                  encoding="utf-8") as handle:
            handle.write("not what was asked\n")
        settled = settle(two, "7", root)
        check("⛔ the attempt holding more criteria by the ledger's checks wins",
              settled.get("winner") == 2, repr(settled.get("why")))
        check("and its work is carried into the claim tree, the loser's not",
              os.path.isfile(os.path.join(root, "done.txt"))
              and not os.path.exists(os.path.join(root, "elsewhere.txt")), "")
        check("⛔ no attempt tree remains, the winner's included",
              claim.attempt_trees(root, root) == [] and not claim.attempts_dir(root).exists()
              and settled.get("settled") is True, repr(settled.get("left")))
        check("⛔ and no branch was made or left by any attempt",
              claim.git(root, "branch", "--list").stdout == branches_before, "")
        import ledger

        after = ledger.read(ledger.load(ledger.path_for(two, root, "7"), "7"),
                            ledger.binding(root, ledger.config_digest(two)))
        check("⛔ the carried work is recorded in the claim tree, so the goal reads nothing open",
              after["holds"] is True and settled.get("recorded") == [{"id": "c1",
                                                                       "state": "passing"}],
              repr(after.get("open")))

        refused = None
        try:
            cut(two, "7", root)
        except OrchestrateError as error:
            refused = error
        check("⛔ a claim tree holding work beyond its head and its tests is not cut from",
              refused is not None and "done.txt" in str(refused), str(refused))
        claim.git(root, "add", "done.txt")
        claim.git(root, "commit", "-q", "-m", "the winner's work")
        from_inside = cut(two, "7", os.path.join(root, "checks"))
        check("⛔ a cut asked from inside the claim tree cuts beside its top",
              reader.as_list(from_inside.get("trees"))
              == [str(claim.attempt_tree(_top(root), n)) for n in (1, 2)],
              repr(from_inside.get("trees")))
        tied = settle(two, "7", root)
        check("on a tie the lowest-numbered attempt wins, and the tie is named",
              tied.get("winner") == 1 and "tie" in reader.as_text(tied.get("why")),
              repr(tied.get("why")))

        cut(two, "7", root)
        stray = os.path.join(root, "stray.txt")
        with open(stray, "w", encoding="utf-8") as handle:
            handle.write("written while the attempts ran\n")
        refused = None
        try:
            settle(two, "7", root)
        except OrchestrateError as error:
            refused = error
        check("a settling over a claim tree that moved is refused, the trees kept and `discard` "
              "named", refused is not None and "discard" in str(refused)
              and len(claim.attempt_trees(root, root)) == 2, str(refused))
        os.remove(stray)
        refused = None
        try:
            cut(two, "7", root)
        except OrchestrateError as error:
            refused = error
        check("and a cut over the kept trees is refused, naming `discard`",
              refused is not None and "discard" in str(refused), str(refused))
        cleared = discard(two, "7", root)
        check("⛔ `discard` removes every kept tree, carrying nothing, without the release",
              cleared.get("settled") is True and claim.attempt_trees(root, root) == []
              and not claim.attempts_dir(root).exists(), repr(cleared))
        check("so the item can be cut again with its claim kept",
              len(reader.as_list(cut(two, "7", root).get("trees"))) == 2, "")
        discard(two, "7", root)

    with open(SCRIPT, encoding="utf-8") as handle:
        source = handle.read()
    check("⛔ the script starts no agent under the runtime's isolation",
          not re.search(r"isolation\s*:", source), "")
    ran = _run_script_attempts()
    calls = [reader.as_block(c) for c in reader.as_list(ran.get("calls"))]
    labels = [reader.as_text(c.get("label")) for c in calls]
    first = [label.split(" ")[0] for label in labels]
    check("with two attempts the script writes the tests, cuts, runs each attempt, settles, "
          "then goes on", first[:5] == ["tests", "cut", "attempt-1", "attempt-2", "settle"]
          and first[5:] == ["gate", "goal"] and ran.get("outcome") == "merge_ask", repr(labels))
    check("⛔ and no agent it starts carries an isolation option",
          all("isolation" not in reader.as_list(c.get("keys")) for c in calls), repr(calls))


def self_test() -> int:
    # ⛔ The examples keep their run records under `$TMPDIR`, which a host's runner may not set,
    # and an unset variable is refused rather than read as a directory (§ 11). The suite points
    # it at a scratch directory of its own, so it reads the same everywhere and writes nothing
    # outside that directory.
    before = os.environ.get("TMPDIR")
    with tempfile.TemporaryDirectory() as scratch:
        os.environ["TMPDIR"] = scratch
        try:
            return _suite()
        finally:
            if before is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = before


def _suite() -> int:
    import enforce

    failures = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'} {name}" + ("" if ok or not detail else f": {detail}"))
        if not ok:
            failures += 1

    print("§ 50, whether one carrier runs the legs:")
    unstated = _example(orchestration=None)
    at_default = _example()
    check("a project stating nothing runs no pipeline",
          decide(unstated.data, unstated.undeclared())["runs"] is False)
    check("and reads exactly as one stating `none`",
          decide(unstated.data, unstated.undeclared())["mode"]
          == decide(at_default.data, at_default.undeclared())["mode"] == "none")
    check("and the reader reports nothing about the key",
          not any("orchestration.item" in line for line in unstated.unavailable()))
    for mode in RUNNING:
        stated = _example(**{"orchestration.item": mode})
        answer = decide(stated.data, stated.undeclared())
        check(f"`{mode}` runs the pipeline, acted on rather than resolved to the default",
              answer["runs"] is True and answer["mode"] == mode, repr(answer))
        check(f"and `{mode}` is not reported as an unread value",
              "orchestration.item" not in stated.unread, repr(stated.unread))
    refused: Exception | None = None
    try:
        decide({"orchestration": {"item": "teams"}}, [])
    except OrchestrateError as error:
        refused = error
    check("a value outside the alternation is refused, never run", refused is not None)
    for role in ROLES.values():
        refused = None
        carried: reader.Block = {"orchestration": {"item": "workflow"},
                                 "carriers": {"implement": "skill", "finish": "skill",
                                              "review": "skill", role: "command"}}
        try:
            decide(carried, [])
        except OrchestrateError as error:
            refused = error
        check(f"a pipeline over `carriers.{role}: command` is refused, never run through the "
              "toolkit's skill", refused is not None and f"carriers.{role}" in str(refused))
    check("and a project running no pipeline is not refused for one",
          decide({"carriers": {"review": "command"}}, [])["runs"] is False)
    with tempfile.TemporaryDirectory() as where:
        os.makedirs(os.path.join(where, ".claude"))
        with open(os.path.join(EXAMPLES, BASE), encoding="utf-8") as handle:
            text = handle.read()
        with open(os.path.join(where, ".claude", "mjolnir.yaml"), "w", encoding="utf-8") as out:
            out.write(text)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = main(["--skills-root", where, "decide"])
        check("`decide` exits 3 where no pipeline runs", code == 3, str(code))

    print("\nThe stages, in the item's order:")
    with tempfile.TemporaryDirectory() as where:
        root = _scratch_repository(where, "feature/7-the-export")
        unscoped: dict[str, reader.Value] = {"orchestration.item": "workflow",
                                             "contract": {"scope": "none"}}
        workflow = _example(**unscoped)
        laid = plan(workflow, "7", root, None)
        names = [reader.as_text(reader.as_block(s).get("stage"))
                 for s in reader.as_list(laid.get("stages"))]
        check("every stage the item names is there, in its order",
              names == [key for key, _ in STAGES if key != "attempts"], repr(names))
        by = {reader.as_text(reader.as_block(s).get("stage")): reader.as_block(s)
              for s in reader.as_list(laid.get("stages"))}
        check("the contract does not run where the project writes no criteria before the work",
              by["contract"]["runs"] is False)
        scoping: dict[str, reader.Value] = {"orchestration.item": "workflow",
                                            "contract": {"scope": "item"}}
        scoped = plan(_example(**scoping), "7", root, None)
        contract_stage = next(reader.as_block(s) for s in reader.as_list(scoped.get("stages"))
                              if reader.as_block(s).get("stage") == "contract")
        check("⛔ an item contract runs it, the contract critic dispatched before the ledger opens "
              "(§ 51)", contract_stage.get("runs") is True
              and contract_stage.get("readers") == ["mjolnir:critic"]
              and "ledger.py" not in reader.as_text(contract_stage.get("why")),
              repr(contract_stage))
        check("no test writer is dispatched for an item keeping no ledger",
              by["tests"]["runs"] is False and by["tests"]["readers"] == [])
        check("research runs as § 47's setting says, here not at all",
              by["research"]["runs"] is False)
        check("the merge ask is the session's, never a leg's",
              by["merge_ask"]["carried_by"] == "session")
        bare = _without("finish", "review")
        stripped = {reader.as_text(reader.as_block(s).get("stage")): reader.as_block(s)
                    for s in reader.as_list(plan(bare, "7", root, None).get("stages"))}
        check("an unmapped finishing role ends the route at the gate",
              stripped["gate"]["runs"] is False and "route ends" in
              reader.as_text(stripped["gate"]["why"]))

        print("\nWhat each leg is told:")
        for key in LEG_ORDER:
            told = leg_prompt(key, "7", root, EXAMPLES)
            check(f"the {key} leg names its skill and its tree",
                  SKILLS[key] in told and root in told)
            check(f"and is told not to enter the next role", "do not enter it yourself" in told)
            check(f"and that it holds no agent or question tool, so it asks for a dispatch",
                  "no agent tool and no question tool" in told and "`dispatch`" in told)
        check("the goal leg runs this carrier's reading and nothing else",
              "orchestrate.py goal --root" in leg_prompt("goal", "7", root, EXAMPLES))
        refused = None
        try:
            leg_prompt("merge_ask", "7", root, EXAMPLES)
        except OrchestrateError as error:
            refused = error
        check("the merge ask is no leg a prompt is written for", refused is not None)

        import ledger

        def carries_rule(told: str) -> bool:
            return surface.whole_unit(ledger.COMMENT_RULE) in told

        for key in CODE_LEGS:
            several = key in ATTEMPT_LEGS
            told = leg_prompt(key, "7", root, EXAMPLES, 2 if several else 1,
                              1 if key == "attempt" else None)
            check(f"the {key} leg carries the rule on comments in code as the surface states it",
                  carries_rule(told))
            check(f"⛔ and the {key} leg's prompt with the rule cut out does not",
                  not carries_rule(told.replace(surface.whole_unit(ledger.COMMENT_RULE), "")))
        check("the goal leg writes no code and is not handed it",
              not carries_rule(leg_prompt("goal", "7", root, EXAMPLES)))
        check("with nothing asked for, a code leg is told so",
              "the person asked for: none\n" in leg_prompt("implement", "7", root, EXAMPLES))
        unit = "the unit beside each timeout"
        check("and what the person asked for reaches it in their own words",
              f"\n- {unit}\n" in leg_prompt("implement", "7", root, EXAMPLES, asked=[unit]))
        run_legs = reader.as_list(pipeline_args(workflow, "7", root, None, asked=[unit])["legs"])
        check("and reaches every leg of a workflow's run that writes code",
              [reader.as_text(reader.as_block(leg).get("key")) for leg in run_legs
               if unit in reader.as_text(reader.as_block(leg).get("prompt"))]
              == ["implement", "gate", "critics"])
        with tempfile.TemporaryDirectory() as elsewhere:
            own_copy = os.path.join(elsewhere, reader.PLUGIN_IN_REPO, "config",
                                    os.path.basename(reader.SURFACE))
            os.makedirs(os.path.dirname(own_copy))
            with open(own_copy, "w", encoding="utf-8") as handle:
                handle.write("# Planted\n\n### Another rule\n\nplanted\n")
            refused = None
            try:
                leg_prompt("implement", "7", root, elsewhere)
            except OrchestrateError as error:
                refused = error
            check("⛔ a surface stating no rule on comments is refused by name",
                  refused is not None and ledger.COMMENT_RULE in str(refused), repr(refused))

        print("\nThe workflow's script and arguments:")
        for mode in ("none", "subagents"):
            refused = None
            try:
                script_args(_example(**{"orchestration.item": mode}), "7", root, None)
            except OrchestrateError as error:
                refused = error
            check(f"no script is handed out at `{mode}`", refused is not None)
        refused = None
        try:
            script_args(_example(**{"orchestration.item": "workflow",
                                    "carriers.review": "command"}), "7", root, None)
        except OrchestrateError as error:
            refused = error
        check("no script is handed out over a role carried as a command",
              refused is not None and "carriers.review" in str(refused))
        handed = script_args(workflow, "7", root, "o/r#9")
        args = reader.as_block(handed.get("args"))
        check("the workflow is handed over by its name, and never by a path",
              handed.get("name") == WORKFLOW and "scriptPath" not in handed, repr(handed.keys()))
        check("with the plugin that carries it", handed.get("plugin") == "mjolnir-orchestration@mjolnir",
              repr(handed.get("plugin")))
        check("the legs run in the stated order, the goal read after them",
              args.get("order") == ["implement", "gate", "critics"]
              and [reader.as_block(leg).get("key") for leg in reader.as_list(args.get("legs"))]
              == ["implement", "gate", "critics", "goal"], repr(args.get("order")))
        check("the readers are the shipped ones alone", args.get("readers") == list(READERS))
        check("the budget is § 46's", args.get("budget") == 3, repr(args.get("budget")))
        check("a named change is carried into the run", args.get("change") == "o/r#9")
        bare_order = reader.as_block(script_args(
            _without("review"),
            "7", root, None).get("args")).get("order")
        check("an unmapped reviewing role drops its leg from the order",
              bare_order == ["implement", "gate"], repr(bare_order))
        no_finish = _without("finish")
        unfinished = reader.as_block(script_args(no_finish, "7", root, None).get("args"))
        check("an unmapped finishing role ends the order at the implementing leg, a mapped "
              "reviewing role included", unfinished.get("order") == ["implement"],
              repr(unfinished.get("order")))
        nothing_to_review = {reader.as_text(reader.as_block(s).get("stage")): reader.as_block(s)
                             for s in reader.as_list(plan(no_finish, "7", root, None)
                                                     .get("stages"))}
        check("and the plan runs no critics there", nothing_to_review["critics"]["runs"] is False)

    print("\nWhere the workflow ships:")
    check("the core plugin carries no `workflows/` directory",
          not os.path.exists(os.path.join(CORE, "workflows")))
    def manifest(path: str) -> reader.Block:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
        return reader.as_block(reader.as_value(loaded))

    core_manifest = manifest(os.path.join(CORE, ".claude-plugin", "plugin.json"))
    check("and its manifest names no `workflows` location", "workflows" not in core_manifest,
          repr(sorted(core_manifest)))
    shipped = [os.path.relpath(os.path.join(where, name), CORE)
               for where, _, names in os.walk(CORE) for name in names if name.endswith(".js")]
    check("and no workflow script sits anywhere in it", shipped == [], repr(shipped))
    second = os.path.join(PLUGINS, WORKFLOW_PLUGIN)
    second_manifest = manifest(os.path.join(second, ".claude-plugin", "plugin.json"))
    check("the second plugin is named as the handed-over name's namespace",
          second_manifest.get("name") == WORKFLOW_PLUGIN, repr(second_manifest.get("name")))
    check("and the script sits in its `workflows/` directory", os.path.isfile(SCRIPT))
    market = manifest(os.path.join(os.path.dirname(PLUGINS), ".claude-plugin", "marketplace.json"))
    listed = {reader.as_text(reader.as_block(p).get("name")):
              reader.as_text(reader.as_block(p).get("source"))
              for p in reader.as_list(market.get("plugins"))}
    check("the marketplace is the one the plugin's id names",
          market.get("name") == MARKETPLACE, repr(market.get("name")))
    check("and it lists the second plugin from that directory",
          listed.get(WORKFLOW_PLUGIN) == f"./plugins/{WORKFLOW_PLUGIN}", repr(listed))
    check("beside the core one", listed.get("mjolnir") == "./plugins/mjolnir", repr(listed))

    with open(SCRIPT, encoding="utf-8") as handle:
        source = handle.read()
    check("the script opens with its meta literal", source.startswith("export const meta = {"))
    check("and its meta name is the handed-over name's own",
          f"\n  name: '{WORKFLOW_NAME}',\n" in source.split("\n  phases:", 1)[0])
    check("and calls nothing a resumed run cannot replay",
          not re.search(r"Date\.now|Math\.random|new Date\(\)", source))
    meta_phases = [found.group(1) for found in
                   re.finditer(r"\{ title: '([^']+)'", source.split("}\n\n", 1)[0])]
    check("every phase a leg is shown under is a phase the meta names",
          sorted(meta_phases) == sorted(PHASES.values()), repr(meta_phases))
    check("and it dispatches only from the reader list it is handed",
          "READERS.includes(d.agentType)" in source and "agentType: d.agentType" in source)
    check("and no leg prompt is written in it", "Invoke the skill" not in source)
    with open(os.path.join(os.path.dirname(SCRIPT), "milestone.js"), encoding="utf-8") as handle:
        link_source = handle.read()

    def pipeline_block(text: str) -> str:
        begin, end = "// --- the item pipeline: begin", "// --- the item pipeline: end"
        return text[text.find(begin):text.find(end)] if begin in text and end in text else ""

    check("⛔ the item pipeline a grouping's link runs is item.js's own, byte for byte (§ 51)",
          pipeline_block(source) != "" and pipeline_block(source) == pipeline_block(link_source))
    rounds = _run_script_rounds()
    check("a leg that always asks for a dispatch gets the bound in dispatches and one entry "
          "more to read the last, then stops", rounds.get("always") ==
          {"entries": MAX_ROUNDS + 1, "dispatched": MAX_ROUNDS, "outcome": "stopped"},
          repr(rounds))
    check("a leg that asks the bound's worth of times and then hands over reaches the merge ask",
          rounds.get("bound") ==
          {"entries": MAX_ROUNDS + 1, "dispatched": MAX_ROUNDS, "outcome": "merge_ask"},
          repr(rounds))

    _hold_attempts(check)

    print("\nThe goal, from the `Stop` hook's own reading:")
    check("an open goal the reading counted is a return, with its brief",
          goal(".", lambda _: {"block": True, "reason": "r", "brief": "b"})
          == {"verdict": "return", "detail": "r", "brief": "b"})
    check("a spent budget is a stop",
          goal(".", lambda _: {"stop": True, "report": "spent"})["verdict"] == "stop")
    check("a goal that could not be read is reported unread, and never a return",
          goal(".", lambda _: {"report": "the goal was not read"})["verdict"] == "unread")
    check("nothing open is met", goal(".", lambda _: {})["verdict"] == "met")

    print("\nThe records the hooks and later legs read:")
    with tempfile.TemporaryDirectory() as where:
        root = _scratch_repository(where, "feature/7-the-export")
        workflow = _example(**{"orchestration.item": "workflow"})
        head = "a" * 40
        review = [enforce.record_body("review_depth", "delegated", "the suite", "now", head),
                  enforce.record_body("plan_run_by", "the reviewing role", "the suite", "now",
                                      head)]

        def host(comments: list[str]) -> HostRun:
            def answer(argv: list[str], _timeout: int) -> tuple[int, str]:
                if argv[-1].split("?")[0].endswith("/comments"):
                    bodies: list[dict[str, str]] = [{"body": body} for body in comments]
                    return 0, json.dumps(bodies)
                pull: dict[str, dict[str, str]] = {"head": {"sha": head}, "base": {"ref": "main"}}
                return 0, json.dumps(pull)
            return answer

        def table(found: reader.Block) -> dict[str, str]:
            return {reader.as_text(reader.as_block(r).get("record")):
                    reader.as_text(reader.as_block(r).get("state"))
                    for r in reader.as_list(found.get("records"))}

        none_recorded = records(workflow, "7", "o/r#9", root, host=host([]))
        states = table(none_recorded)
        check("a change with no review recorded does not hold",
              none_recorded["holds"] is False and states["review_depth"] == "absent"
              and states["plan_run_by"] == "absent", repr(states))
        check("an unpublished claim is absent, never assumed", states["claim"] == "absent",
              repr(states))
        subprocess.run(["git", "-C", root, "push", "-q", "origin", "feature/7-the-export"],
                       check=True, capture_output=True, text=True)
        published = table(records(workflow, "7", "o/r#9", root, host=host([])))
        check("a published claim is present", published["claim"] == "present", repr(published))
        subprocess.run(["git", "-C", root, "remote", "set-url", "origin",
                        os.path.join(where, "no-such-remote.git")],
                       check=True, capture_output=True, text=True)
        gone = table(records(workflow, "7", "o/r#9", root, host=host([])))
        check("a remote that does not answer leaves the claim unread, never absent",
              gone["claim"] == "unread", repr(gone))
        subprocess.run(["git", "-C", root, "remote", "set-url", "origin",
                        os.path.join(where, "origin.git")],
                       check=True, capture_output=True, text=True)
        check("the change's head is read from the host", states["change"] == "present")
        check("a ledger the item does not keep is not due", states["ledger"] == "not_due"
              and states["qa_bundle"] == "not_due")

        def none_kept(_argv: list[str], _cwd: str) -> tuple[int, str]:
            return 1, "a document is missing"

        unworked = table(records(workflow, "7", "o/r#9", root, host=host([]), run=none_kept))
        check("⛔ the research documents are due where no worker runs, and absent until kept",
              unworked["research"] == "absent", repr(unworked))
        recorded = table(records(workflow, "7", "o/r#9", root, host=host(review)))
        check("each review answer recorded on the change is present",
              recorded["review_depth"] == "present" and recorded["plan_run_by"] == "present",
              repr(recorded))

        def silent(_argv: list[str], _timeout: int) -> tuple[int, str]:
            return 1, ""

        unread = table(records(workflow, "7", "o/r#9", root, host=silent))
        check("a host that does not answer leaves the records unread, never absent",
              unread["change"] == "unread" and unread["review_depth"] == "unread",
              repr(unread))
        refused = None
        try:
            records(workflow, "7", "9", root, host=host([]))
        except OrchestrateError as error:
            refused = error
        check("a change named by number alone is refused", refused is not None)

        researched = _example(**{"orchestration.item": "workflow",
                                 "orchestration.research": "always"})
        for code, wanted in ((0, "present"), (1, "absent"), (2, "unread")):
            def reader_exits(_argv: list[str], _cwd: str, code: int = code) -> tuple[int, str]:
                return code, "the reader's answer"
            found = table(records(researched, "7", "o/r#9", root, host=host(review),
                                  run=reader_exits))
            check(f"research documents a reader exits {code} on read {wanted}",
                  found["research"] == wanted, repr(found))

    print(f"\n{'all held' if not failures else f'{failures} failed'}")
    return 0 if not failures else 1


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
