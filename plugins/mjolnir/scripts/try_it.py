#!/usr/bin/env python3
"""Stand a change up, and hold the run a person's verification is handed with.

The rule is `plugins/mjolnir/config/schema.md § 53`, which states it and the
argument behind it. Neither is restated here. It is also the one source of the
running change the reviewing role drives a plan against, read with `--for review`.

⛔ **This module runs no try-it step.** Which steps exercise a change is the
finishing role's reading of it. What is here is the part a carrier can hold:
whether a target is configured, standing it up from a tree at the change's head
and never a live one, and whether the run record the role wrote is complete
before the check is put. Stopping the stack is § 10's teardown, which the release
runs, so this module stops nothing.

Usage:
    try_it.py decide [--tree T]               whether a target is configured, and what
                                              it is (exit 3 where none is), its services'
                                              addresses resolved for tree T
    try_it.py start --tree T --head SHA       stand the target up from tree T, which is
                                              clean and at SHA, the change's head
    try_it.py form                            the run record's format and fields
    try_it.py check --file F --tree T         hold a run record to § 53, and print the
                                              comment the change carries and the
                                              question the person is asked
    try_it.py --self-test                     plant each refused shape and assert it

`decide` and `start` take `--for finish|review` (default `finish`): the role the
answer is worded for. The reviewing role reads `--for review`.

Exit status: 0 the answer was produced, 1 the record, the tree or the target was
refused or the target did not come up, 2 the configuration or the file could not
be read, 3 no target is configured, from every subcommand.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from typing import Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser

NONE = reader.TRY_IT_NONE
READ = "read"
WRITE = "write"
SHA = re.compile(r"^[0-9a-f]{40}$")
SUBCOMMANDS: tuple[str, ...] = ("decide", "start", "form", "check")
# The two roles that stand a change up: the finishing role before `human_verification`, and
# the reviewing role driving the change's plan (§ 53). Only the wording of an answer differs.
FINISH = "finish"
REVIEW = "review"
ROLES: tuple[str, ...] = (FINISH, REVIEW)
START_SECONDS = 900
# How long a service's `resolve` may take to print its address for a tree (§ 53).
RESOLVE_SECONDS = 10
TAIL_LINES = 20
# The first line of the comment a run writes onto the change, naming the whole head it ran at.
# ⛔ This module's own, written by `_render` and read by `run_heads`: the merge guard and the
# merge ask read a run off the change through it, so a note written by hand is no run (§ 53).
RUN_MARKER = "<!-- mjolnir:try-it-run {head} -->"
RUN_MARKER_LINE = re.compile(r"^<!-- mjolnir:try-it-run (?P<head>[0-9a-f]{40}) -->$")

# The run record's form. ⛔ Each field's meaning is § 53's; what is written here
# is only the spelling a role writes and this module reads.
FORM: reader.Block = {
    "change": "the change's address on the host, as the ask names it",
    "head": "the full commit the target was started from, which is the change's head",
    "target": "the configured target's name",
    "started": "{command, exit}: what `start` ran and how it exited",
    "steps": "a list, one entry per step run or meant to be run: the project's own steps as "
    "`decide` lists them, kind, command and expected answer unchanged, then this change's own",
    "only_reads_because": "where every step is a read: why the change has nothing else to "
    "try. Refused beside any step that is not a read",
}
STEP_FORM: reader.Block = {
    "name": "the step, in a few words; unique in the record",
    "kind": "one of the kinds § 53's surface states for a step",
    "command": "the whole command a person runs to repeat it",
    "expected": "what a working change answers",
    "ran": "true where it ran against the running target, false where it could not",
    "observed": "ran only: what the running target answered",
    "restored": "a write that ran: how the data it changed was returned, and what that answered",
    "not_run_because": "not run only: why",
}
REQUIRED = ("change", "head", "target", "started", "steps")
STEP_REQUIRED = ("name", "kind", "command", "expected", "ran")


class Reads(Protocol):
    """What the reading of a target needs of a configuration: one dotted key at a time."""

    def get(self, path: str, default: reader.Value = None) -> reader.Value: ...


class TryItError(Exception):
    """A target, a tree or a run record § 53 refuses, named so the role can fix it."""


class NotConfigured(TryItError):
    """No target is configured, which every subcommand answers with exit 3 (§ 53)."""


def step_kinds() -> list[str]:
    """The kinds a step may be, read off the surface: the reader's vocabulary, never a copy."""
    with reader.open_surface(reader.SURFACE) as handle:
        facts = reader.surface_facts(handle.read())
    return reader.vocabulary(facts, f"{reader.TRY_IT_STEPS}.kind", "a try-it step's kind")


# --- the configured target --------------------------------------------------


def _resolve_one(service: reader.Block, tree: str | None, why_not: str | None) -> reader.Block:
    """One service stating `resolve`, resolved for `tree`, or marked not resolved with why.

    ⛔ The command runs at the root of the tree the target was started from, with the
    tree in `MJOLNIR_TREE`, as § 10 runs `teardown` and `resource_up`, so a file the
    tree keeps is found. Never the configured value in its place (§ 53, #822).
    """
    command = reader.as_text(service[reader.TRY_IT_SERVICE_RESOLVE])
    out: reader.Block = {"name": service["name"], reader.TRY_IT_SERVICE_RESOLVE: command,
                         "address": None}
    resolves_once = (
        f"it resolves once `{command}` prints the address on one line, exit 0, within "
        f"{RESOLVE_SECONDS} seconds, for the tree in MJOLNIR_TREE"
    )
    if why_not is None and tree is None:
        why_not = "no tree was named, so there is no tree to resolve it for"
    if why_not is None and tree is not None:
        try:
            done = subprocess.run(
                command, shell=True, cwd=tree, env={**os.environ, "MJOLNIR_TREE": tree},
                capture_output=True, text=True, timeout=RESOLVE_SECONDS, check=False,
            )
        except subprocess.TimeoutExpired:
            why_not = f"`{command}` ran past {RESOLVE_SECONDS} seconds"
        except OSError as error:
            why_not = f"`{command}` could not be run: {error}"
        else:
            printed = [line.strip() for line in done.stdout.splitlines() if line.strip()]
            errors = done.stderr.strip().splitlines()
            if done.returncode != 0:
                why_not = f"`{command}` exited {done.returncode}" + (
                    f": {errors[-1]}" if errors else "")
            elif not printed:
                why_not = f"`{command}` printed nothing"
            elif len(printed) > 1:
                why_not = f"`{command}` printed {len(printed)} lines, not one"
            else:
                out["address"] = printed[0]
                return out
    out["unresolved"] = f"{why_not}; {resolves_once}"
    return out


def services_for(
    resolved: reader.Config, tree: str | None, why_not: str | None = None
) -> list[reader.Value]:
    """The configured services as the ask prints them for `tree`: a fixed `address` unchanged,
    a `resolve` run in that tree, or marked not resolved with why (§ 53)."""
    printed: list[reader.Value] = []
    for one in reader.as_blocks(resolved.get(reader.TRY_IT_SERVICES)):
        if reader.TRY_IT_SERVICE_RESOLVE in one:
            printed.append(_resolve_one(one, tree, why_not))
        else:
            printed.append(dict(one))
    return printed


def target(resolved: Reads) -> str | None:
    """The configured target's name, or None where the project states none (§ 53)."""
    stated = resolved.get(reader.TRY_IT_TARGET)
    return stated if isinstance(stated, str) and stated != NONE else None


def run_heads(comments: list[str]) -> list[str]:
    """The head of each run written onto a change, oldest first, read off `RUN_MARKER`.

    ⛔ Only a comment whose first line is the marker counts: a `### Try-it run at` heading
    written by hand, or a marker naming a short head, is no run of this carrier's.
    """
    heads: list[str] = []
    for body in comments:
        first = body.lstrip().split("\n", 1)[0].strip()
        found = RUN_MARKER_LINE.match(first)
        if found:
            heads.append(found.group("head"))
    return heads


def decide(resolved: reader.Config, role: str = FINISH, tree: str | None = None) -> reader.Block:
    """Whether a target is configured, and everything a run of it reads, worded for `role`.

    Its services carry the addresses resolved for `tree`, where one is named (§ 53)."""
    name = target(resolved)
    if name is None:
        reason = (
            "`try_it.target` is `none`, so the project states no source for a running change: "
            "a plan item that needs one is not run, and is reported under review step 10 with "
            "`try_it.target` named as what would make it runnable. ⛔ Never a launch this role "
            "composes, on the host's ports or another tree's services and data (§ 53 → The "
            "running change a review drives its plan against)."
            if role == REVIEW
            else "`try_it.target` is `none`, so nothing is stood up before "
            "`human_verification` is put, and the hand-over says no target is configured "
            "(§ 53)."
        )
        return {"configured": False, "reason": reason}
    return {
        "configured": True,
        "target": name,
        "services": services_for(resolved, os.path.realpath(tree) if tree else None),
        "steps": [dict(one) for one in reader.as_blocks(resolved.get(reader.TRY_IT_STEPS))],
        "reason": (
            f"`try_it.target` is `{name}`, so the reviewing role starts it from the item's "
            "tree at the change's head and drives its plan against that running copy alone "
            "(§ 53 → The running change a review drives its plan against)."
            if role == REVIEW
            else f"`try_it.target` is `{name}`, so the finishing role stands it up from the "
            "item's tree, runs every step against it and writes the run onto the change before "
            "`human_verification` is put (§ 53)."
        ),
    }


def _refuse_unstartable(answer: reader.Block) -> None:
    """A resolved target this carrier may not start: live, not a command, or not fully stated."""
    target = answer.get("target")
    if answer.get("not_live") is not True:
        raise TryItError(
            f"the target `{target}` is live, so it is never started to exercise a change (§ 53)."
        )
    if answer.get("reached_by") != "command":
        raise TryItError(
            f"the target `{target}` is reached by `{answer.get('reached_by')}`, which stands "
            "nothing up in the tree (§ 53)."
        )
    if answer.get("background") is not None:
        raise TryItError(
            f"the target `{target}` states a `background` run, and a start waits for a command "
            "that returns once the stack is up (§ 53)."
        )
    for condition in reader.as_blocks(answer.get("tree")):
        if condition.get("holds") in ("deploy", "both") and condition.get("condition") != "clean":
            raise TryItError(
                f"the target `{target}` holds its tree to `{condition.get('condition')}`, and the "
                "start stands in the item's tree, clean and at the change's head (§ 53)."
            )
    if answer.get("grouping_unhanded"):
        raise TryItError(
            f"the target `{target}` places a grouping value this run has none of (§ 33), so its "
            "command cannot be run as stated."
        )


def _invocation(resolved: reader.Config, decided: reader.Block, tree: str) -> reader.Block:
    """The target's command as a run would invoke it, moved from the checkout into `tree`.

    ⛔ A live target is refused here as well as at the load, since this is the
    call that starts something: the reader's refusal is what keeps a
    configuration out, and this one is what keeps a run out.
    """
    answer = resolved.deploy_target(reader.as_text(decided["target"]))
    _refuse_unstartable(answer)
    name = answer.get(reader.DEPLOY_CODE_ROOT)
    view = resolved.root(name) if isinstance(name, str) else resolved.only_root
    relative = os.path.relpath(reader.as_text(answer["runs_at"]), view.code_root)
    if relative.split(os.sep)[0] == "..":
        raise TryItError(
            f"the target's command runs at `{answer['runs_at']}`, outside its code root, so no "
            "path inside the item's tree answers for it (§ 53)."
        )
    return {"command": reader.as_text(answer["command"]),
            "runs_at": os.path.normpath(os.path.join(tree, relative))}


# --- the tree ---------------------------------------------------------------


def _git(tree: str, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", tree, *args], capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise TryItError(
            f"`git {' '.join(args)}` failed in `{tree}`: {done.stderr.strip() or done.returncode}"
        )
    return done.stdout


def tree_head(tree: str) -> str:
    return _git(tree, "rev-parse", "HEAD").strip()


def _at_head(tree: str, head: str) -> None:
    """The tree is clean and at `head`, so what is started is built from the change."""
    if not SHA.match(head):
        raise TryItError(f"the head `{head}` is not a full commit; it is the change's head (§ 53).")
    actual = tree_head(tree)
    if actual != head:
        raise TryItError(
            f"the tree `{tree}` is at {actual}, not at the change's head {head}, so what would "
            "run is not what the person is asked about (§ 53). Push, or check the head out."
        )
    # Untracked files count: a source file never committed is built into the stack as
    # readily as an edited one, and § 33's `clean` reads them the same way.
    dirty = _git(tree, "status", "--porcelain", "--untracked-files=normal").strip()
    if dirty:
        raise TryItError(
            f"the tree `{tree}` carries changes its head does not, so what would run is not "
            f"the change (§ 53):\n{dirty}"
        )


def _run(command: str, cwd: str, seconds: int, variables: dict[str, str]) -> reader.Block:
    """Run one command, its output to files: a stack it leaves running holds a pipe open."""
    environment = {**os.environ, **variables}
    with tempfile.TemporaryFile() as output:
        try:
            done = subprocess.run(
                command, shell=True, cwd=cwd, env=environment, stdout=output,
                stderr=subprocess.STDOUT, timeout=seconds, start_new_session=True, check=False,
            )
            code: int | None = done.returncode
        except subprocess.TimeoutExpired:
            code = None
        output.seek(0)
        printed = output.read().decode("utf-8", "replace")
    return {"command": command, "runs_at": cwd, "exit": code,
            "tail": [*(line for line in printed.splitlines()[-TAIL_LINES:])]}


def _mechanism_present(runs_at: str) -> None:
    """The directory the target runs in exists in the tree: a branch cut from a ref older than
    the project's run mechanism carries none, which is a launch this tree cannot take (§ 53)."""
    if not os.path.isdir(runs_at):
        raise TryItError(
            f"the directory `{runs_at}` is not in the tree, so the target's mechanism is absent "
            "on this branch: it is a launch this tree cannot take, runnable once the branch "
            "carries what the target runs (§ 53)."
        )


def start(resolved: reader.Config, tree: str, head: str, role: str = FINISH) -> reader.Block:
    decided = decide(resolved, role)
    if not decided["configured"]:
        raise NotConfigured(reader.as_text(decided["reason"]))
    tree = os.path.realpath(tree)
    _at_head(tree, head)
    invocation = _invocation(resolved, decided, tree)
    _mechanism_present(reader.as_text(invocation["runs_at"]))
    ran = _run(reader.as_text(invocation["command"]), reader.as_text(invocation["runs_at"]),
               START_SECONDS, {"MJOLNIR_TREE": tree})
    started = ran["exit"] == 0
    if started:
        reason = (
            "the target is up; drive the change's plan against it and nothing else (§ 53)."
            if role == REVIEW
            else "the target is up; run every step against it and record the run (§ 53)."
        )
    elif role == REVIEW:
        reason = (
            "the target did not come up from this tree, which is a launch this tree cannot "
            "take: no plan item needing the running change is run, and each is reported under "
            "review step 10 with this exit and tail and what would make it runnable. What the "
            "start left running is the teardown's, which the release runs (§ 53)."
        )
    else:
        reason = (
            "the target did not come up, which is a stop: no step ran, so the check is "
            "not put. Name this exit and tail in the reply; what the start left running is the "
            "teardown's, which the release runs (§ 53)."
        )
    return {
        "started": started,
        "target": decided["target"],
        "head": head,
        **ran,
        "services": services_for(
            resolved, tree,
            None if started else "the target did not come up from this tree",
        ),
        "reason": reason,
    }


# --- the run record ---------------------------------------------------------


def _text(block: reader.Block, key: str, where: str) -> str:
    value = block.get(key)
    if not isinstance(value, str) or not value.strip():
        raise TryItError(f"{where}`{key}` is {value!r}; it is required text (§ 53).")
    return value.strip()


def check(record: reader.Value, decided: reader.Block, tree: str) -> reader.Block:
    """Refuse a record § 53 refuses; otherwise the comment and the question."""
    if not decided.get("configured"):
        raise NotConfigured(
            "no target is configured, so there is no run to record; put the check saying "
            "no target is configured (§ 53)."
        )
    if not isinstance(record, dict):
        raise TryItError("the record is not a mapping of the fields `form` prints (§ 53).")
    for key in record:
        if key not in FORM:
            raise TryItError(f"`{key}` is not a field of the record; it carries {', '.join(FORM)}.")
    for key in REQUIRED:
        if key not in record:
            raise TryItError(f"`{key}` is missing; the record carries {', '.join(REQUIRED)} (§ 53).")
    change = _text(record, "change", "")
    head = _text(record, "head", "")
    if not SHA.match(head):
        raise TryItError(f"`head` is {head!r}, not a full commit (§ 53).")
    actual = tree_head(os.path.realpath(tree))
    if actual != head:
        raise TryItError(
            f"`head` is {head}, and the tree is at {actual}: the run is not of the change as it "
            "stands, so it is run again at its head (§ 53)."
        )
    if record["target"] != decided["target"]:
        raise TryItError(
            f"`target` is {record['target']!r}; the configured target is "
            f"{decided['target']!r} (§ 53)."
        )
    started = record["started"]
    if not isinstance(started, dict) or started.get("exit") != 0:
        raise TryItError(
            f"`started` is {started!r}; a target that did not start, exit 0, ran no step, so "
            "there is no run to hand over (§ 53)."
        )
    steps = record["steps"]
    if not isinstance(steps, list) or not steps:
        raise TryItError("`steps` is empty; the person would be handed nothing to repeat (§ 53).")
    kinds = step_kinds()
    seen: list[str] = []
    stated: dict[str, reader.Block] = {}
    for index, step in enumerate(steps):
        where = f"steps[{index}]."
        if not isinstance(step, dict):
            raise TryItError(f"steps[{index}] is not a mapping of the fields `form` prints.")
        for key in step:
            if key not in STEP_FORM:
                raise TryItError(f"{where}`{key}` is not a field of a step; it carries "
                                 f"{', '.join(STEP_FORM)}.")
        for key in STEP_REQUIRED:
            if key not in step:
                raise TryItError(f"{where}`{key}` is missing (§ 53).")
        name = _text(step, "name", where)
        if name in seen:
            raise TryItError(f"{where}`name` repeats {name!r}; a name answers for one step.")
        seen.append(name)
        stated[name] = step
        if step["kind"] not in kinds:
            raise TryItError(f"{where}`kind` is {step['kind']!r}; it is {' | '.join(kinds)}.")
        _text(step, "command", where)
        _text(step, "expected", where)
        ran = step["ran"]
        if ran is True:
            _text(step, "observed", where)
            if "not_run_because" in step:
                raise TryItError(f"{where}`not_run_because` is stated on a step that ran.")
            if step["kind"] == WRITE:
                _text(step, "restored", where)
        elif ran is False:
            _text(step, "not_run_because", where)
            for key in ("observed", "restored"):
                if key in step:
                    raise TryItError(
                        f"{where}`{key}` is stated on a step that did not run, which reads as "
                        "a run that happened (§ 53)."
                    )
        else:
            raise TryItError(f"{where}`ran` is {ran!r}; it is true or false.")
    for own in reader.as_blocks(decided.get("steps")):
        name = reader.as_text(own["name"])
        if name not in stated:
            raise TryItError(
                f"the project's own step {name!r} is not in the record; every run includes it "
                "(§ 53)."
            )
        for key in ("kind", "command", "expected"):
            if stated[name].get(key) != own.get(key):
                raise TryItError(
                    f"the project's own step {name!r} is recorded with {key} "
                    f"{stated[name].get(key)!r}, where the project states {own.get(key)!r}. A "
                    "standing step is run and handed over as stated (§ 53)."
                )
    only_reads = all(step.get("kind") == READ for step in reader.as_blocks(steps))
    if only_reads:
        _text(record, "only_reads_because", "")
    elif "only_reads_because" in record:
        raise TryItError("`only_reads_because` is stated beside a step that is not a read.")
    return _render(change, head, record, decided)


def _cell(value: reader.Value) -> str:
    """One table cell: a line break or a pipe would end the cell or the row it is in."""
    return " ".join(reader.as_text(value).splitlines()).replace("|", "\\|")


def _render(change: str, head: str, record: reader.Block, decided: reader.Block) -> reader.Block:
    steps = reader.as_blocks(record["steps"])
    not_run = [step for step in steps if step["ran"] is False]
    # ⛔ One line whatever a `resolve` command spans: the «Running at» line stays in the
    # question's first group (§ 8), as a table cell stays in its row.
    where = [
        " ".join((
            f"{one['name']}: {one['address']}" if one.get("address") is not None
            else f"{one['name']}: NOT RESOLVED for this tree ({one.get('unresolved')})"
        ).splitlines())
        for one in reader.as_blocks(decided["services"])
    ]
    lines = [
        RUN_MARKER.format(head=head),
        f"### Try-it run at {head[:12]}",
        "",
        f"Target `{decided['target']}`, started from the item's tree at `{head}`.",
        "",
        "| Step | Kind | Ran | Observed |",
        "|---|---|---|---|",
    ]
    for step in steps:
        observed = (
            reader.as_text(step["observed"])
            + (f" (restored: {step['restored']})" if step.get("restored") else "")
            if step["ran"]
            else f"not run: {step['not_run_because']}"
        )
        lines.append(
            f"| {_cell(step['name'])} | {_cell(step['kind'])} | {'yes' if step['ran'] else 'no'} "
            f"| {_cell(observed)} |"
        )
    if record.get("only_reads_because"):
        lines += ["", f"Every step is a read: {record['only_reads_because']}"]
    lines += ["", "Steps for a person to repeat:", ""]
    lines += [f"{n}. {step['name']}: `{step['command']}` (expected: {step['expected']})"
              for n, step in enumerate(steps, 1)]
    # ⛔ In lines and grouped, the ask last and alone (§ 8, a question laid out in lines): what
    # runs, then the steps under their one label, a blank line between the groups.
    question = [
        f"The change: {change}.",
        "Running at: " + "; ".join(where) + ".",
        "",
        "Repeat these steps; the procedure's own run observed what follows each:",
    ]
    for n, step in enumerate(steps, 1):
        seen = (f"observed: {step['observed']}" if step["ran"]
                else f"NOT RUN by the procedure: {step['not_run_because']}")
        question.append(f"{n}. {step['name']}: {step['command']} -- expected {step['expected']}; "
                        f"{seen}")
    if not_run:
        question += [
            "",
            f"{len(not_run)} of {len(steps)} step(s) were not exercised by the procedure: "
            + ", ".join(reader.as_text(step["name"]) for step in not_run) + ".",
        ]
    question += ["", "Does the change work on the running stack as these steps say?"]
    return {
        "all_run": not not_run,
        "not_run": [step["name"] for step in not_run],
        "comment": "\n".join(lines),
        "question": "\n".join(question),
    }


def form() -> reader.Block:
    return {
        "format": "JSON, one mapping of the fields below",
        "fields": dict(FORM),
        "step": dict(STEP_FORM),
    }


# --- the invocation ---------------------------------------------------------


def _exit_for(error: TryItError) -> int:
    """3 where no target is configured, from every subcommand; 1 for any other refusal."""
    return 3 if isinstance(error, NotConfigured) else 1


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", nargs="?", choices=SUBCOMMANDS)
    parser.add_argument("--tree")
    parser.add_argument("--head")
    parser.add_argument("--file")
    parser.add_argument("--for", dest="role", choices=ROLES, default=FINISH)
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        return self_test()
    command = _arg(args, "command")
    if command == "form":
        print(json.dumps(form(), indent=2, ensure_ascii=False))
        return 0
    if command is None:
        parser.print_usage(sys.stderr)
        return 2
    tree, head, file = _arg(args, "tree"), _arg(args, "head"), _arg(args, "file")
    if command != "decide" and not tree:
        parser.error(f"`{command}` takes --tree")
    if command == "start" and not head:
        parser.error("`start` takes --head, the change's head")
    if command == "check" and not file:
        parser.error("`check` takes --file, the run record")
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
    except reader.ConfigError as error:
        print(f"{reader.REFUSAL_PREFACE} {error}", file=sys.stderr)
        return 2
    role = _arg(args, "role") or FINISH
    try:
        if command == "decide":
            answer = decide(resolved, role, tree)
            code = 0 if answer["configured"] else 3
        elif command == "start":
            answer = start(resolved, tree or "", head or "", role)
            code = 0 if answer["started"] else 1
        else:
            try:
                with open(file or "", encoding="utf-8") as handle:
                    loaded: object = json.load(handle)
            except (OSError, ValueError) as error:
                print(f"the record could not be read: {error}", file=sys.stderr)
                return 2
            answer = check(reader.as_value(loaded), decide(resolved, tree=tree), tree or "")
            code = 0
    except TryItError as error:
        refusal: reader.Block = {"holds": False, "refused": str(error)}
        print(json.dumps(refusal, indent=2, ensure_ascii=False))
        return _exit_for(error)
    except reader.ConfigError as error:
        print(f"{reader.REFUSAL_PREFACE} {error}", file=sys.stderr)
        return 2
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return code


# --- the suite --------------------------------------------------------------


def _resolved(root: str, mutation: reader.Mutation | None) -> reader.Config:
    """A single-root example that cuts trees, with a § 53 target planted where `mutation` is given."""
    import yaml  # noqa: PLC0415 -- the suite's own fixture writer

    example = os.path.join(HERE, "..", "config", "examples", "github-issues.yaml")
    with open(example, encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if mutation is not None:
        data = mutation(data)
    return reader.load_text(yaml.safe_dump(data), root, check_paths=False)


def self_test() -> int:
    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except TryItError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    with tempfile.TemporaryDirectory() as scratch:
        root = os.path.join(os.path.realpath(scratch), "checkout")
        os.makedirs(root)
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@t"],
                     ["config", "user.name", "t"]):
            subprocess.run(["git", "-C", root, *args], check=True)
        with open(os.path.join(root, "app.txt"), "w", encoding="utf-8") as handle:
            handle.write("app\n")
        # The tree keeps the port its stack answers on in an ignored file, as a project
        # running one stack per tree does, so writing it leaves the tree clean (#822).
        with open(os.path.join(root, ".gitignore"), "w", encoding="utf-8") as handle:
            handle.write("slot\n")
        subprocess.run(["git", "-C", root, "add", "app.txt", ".gitignore"], check=True)
        subprocess.run(["git", "-C", root, "commit", "-q", "-m", "app"], check=True)
        head = tree_head(root)
        # The item's tree is a tree of its own, so a start that ran at the checkout instead
        # of the tree it was handed reads differently from one that did not.
        item = os.path.join(os.path.realpath(scratch), "item")
        subprocess.run(["git", "-C", root, "worktree", "add", "-q", "-b", "item", item],
                       check=True)
        marker = os.path.join(os.path.realpath(scratch), "stack-up")

        def planted(command: str | None = None) -> reader.Mutation:
            def mutate(data: reader.Block) -> reader.Block:
                return reader._with_try_it(  # noqa: SLF001 -- the reader's own fixture
                    target_over={"command": command or f"pwd > {marker}"},
                )(data)
            return mutate

        print("Whether a target is configured:")
        unstated = _resolved(root, None)
        check_that("an unstated block configures nothing, and says the hand-over names it",
                   decide(unstated)["configured"] is False
                   and "no target is configured" in reader.as_text(decide(unstated)["reason"]))
        on = _resolved(root, planted())
        decided = decide(on)
        check_that("a stated target is configured, with its services and steps",
                   decided["configured"] is True
                   and decided["target"] == reader.TRY_IT_PLANTED_TARGET
                   and reader.as_blocks(decided["services"])[0]["name"] == "api"
                   and reader.as_blocks(decided["steps"])[0]["name"] == "health",
                   f"{decided}")

        print("\nStanding it up:")
        ok, detail = refused(lambda: start(on, item, "0" * 40), "not at the change's head")
        check_that("a tree not at the change's head is refused before anything starts",
                   ok and not os.path.exists(marker), detail)
        with open(os.path.join(item, "app.txt"), "a", encoding="utf-8") as handle:
            handle.write("edit\n")
        ok, detail = refused(lambda: start(on, item, head), "carries changes")
        check_that("a tree with an edit is refused before anything starts",
                   ok and not os.path.exists(marker), detail)
        subprocess.run(["git", "-C", item, "checkout", "-q", "app.txt"], check=True)
        untracked = os.path.join(item, "new.py")
        with open(untracked, "w", encoding="utf-8") as handle:
            handle.write("x\n")
        ok, detail = refused(lambda: start(on, item, head), "carries changes")
        check_that("⛔ a tree with an untracked file is refused, since it would be built too",
                   ok and not os.path.exists(marker), detail)
        os.remove(untracked)
        ok, detail = refused(lambda: start(unstated, item, head), "no target is configured")
        check_that("a start with no target configured is refused as not configured",
                   ok and detail.startswith("`try_it.target` is `none`"), detail)
        answer = start(on, item, head)
        with open(marker, encoding="utf-8") as handle:
            ran_in = handle.read().strip()
        check_that("⛔ a clean tree at the head starts the target in that tree, not the checkout",
                   answer["started"] is True and answer["runs_at"] == item and ran_in == item,
                   f"{answer}; the command ran in {ran_in}")
        failing = _resolved(root, planted("echo it broke && exit 4"))
        answer = start(failing, item, head)
        check_that("⛔ a start that did not come up is a stop, naming its exit and tail",
                   answer["started"] is False and answer["exit"] == 4
                   and answer["tail"] == ["it broke"]
                   and "the check is not put" in reader.as_text(answer["reason"]),
                   f"{answer}")
        print("\nThe running change a review drives its plan against (§ 53):")
        # The measured case (#760): no target, no ledger, and the pass ran the app host-side
        # on the main checkout's database. The answer under `none` is a stop naming the key.
        unset = reader.as_text(decide(unstated, REVIEW)["reason"])
        check_that("⛔ with no target, the review answer names `try_it.target` as unset, the "
                   "item reported under step 10, and no composed launch",
                   decide(unstated, REVIEW)["configured"] is False
                   and "`try_it.target` is `none`" in unset and "review step 10" in unset
                   and "Never a launch this role composes" in unset
                   and "human_verification" not in unset, unset)
        check_that("and a configured target is the review's one source, started from the tree",
                   "reviewing role starts it from the item's tree"
                   in reader.as_text(decide(on, REVIEW)["reason"]))
        ok, detail = refused(lambda: start(unstated, item, head, REVIEW), "review step 10")
        check_that("⛔ a review start with no target is refused as not configured, naming step 10",
                   ok, detail)
        # A tree cut from a ref older than the project's run mechanism: the start finds nothing
        # to run, so it is the launch this tree cannot take, never one composed in its place.
        absent = _resolved(root, planted("test -f stack.yml || (echo no stack.yml; exit 1)"))
        answer = start(absent, item, head, REVIEW)
        reason = reader.as_text(answer["reason"])
        check_that("⛔ a review start the tree cannot take names itself so, with what would make "
                   "it runnable, and puts no check",
                   answer["started"] is False and answer["tail"] == ["no stack.yml"]
                   and "a launch this tree cannot take" in reason
                   and "what would make it runnable" in reason
                   and "check is not put" not in reason, f"{answer}")
        ok, detail = refused(lambda: _mechanism_present(os.path.join(item, "stack")),
                             "mechanism is absent on this branch")
        check_that("⛔ a target whose directory the tree lacks is named as the launch the tree "
                   "cannot take, with what would make it runnable",
                   ok and "a launch this tree cannot take" in detail
                   and "runnable once the branch carries" in detail, detail)
        check_that("and a directory the tree carries is no refusal",
                   not refused(lambda: _mechanism_present(item), "")[0])
        review_up = start(on, item, head, REVIEW)
        check_that("and a review start that came up drives the plan against it alone",
                   review_up["started"] is True
                   and "nothing else" in reader.as_text(review_up["reason"]), f"{review_up}")
        skill = os.path.join(HERE, "..", "skills", "review", "SKILL.md")
        with open(skill, encoding="utf-8") as handle:
            body = handle.read()
        step_six = body.split("## 6. ", 1)[-1].split("\n## ", 1)[0]
        ledgerless = body.split("### 8b. ", 1)[-1].split("\n## ", 1)[0]
        check_that("⛔ the shipped review step 6 reads its running change from this carrier",
                   'try_it.py" decide --for review' in step_six
                   and "try_it.target" in step_six, step_six[:200])
        check_that("⛔ and 8b's absent-ledger case names step 6's source", "step 6's source"
                   in ledgerless, ledgerless[:200])

        resolved_target = on.deploy_target(reader.TRY_IT_PLANTED_TARGET)
        ok, detail = refused(lambda: _refuse_unstartable({**resolved_target, "not_live": False}),
                             "is live")
        check_that("⛔ a live target is refused at the start as well as at the load", ok, detail)
        ok, detail = refused(
            lambda: _refuse_unstartable({**resolved_target, "reached_by": "dispatch"}),
            "stands nothing up",
        )
        check_that("⛔ a dispatching target is refused at the start", ok, detail)
        ok, detail = refused(lambda: _refuse_unstartable(resolved_target), "")
        check_that("and the configured not-live command target is not", not ok, detail)
        ok, detail = refused(
            lambda: _refuse_unstartable({**resolved_target, "background": {"log": "up.log"}}),
            "`background` run",
        )
        check_that("⛔ a target run in the background is refused at the start", ok, detail)
        ok, detail = refused(
            lambda: _refuse_unstartable({**resolved_target, "tree": [
                {"condition": "primary_checkout", "holds": "deploy"}]}),
            "primary_checkout",
        )
        check_that("⛔ a target held to another tree is refused at the start", ok, detail)

        print("\nThe run record:")

        def record(**over: reader.Value) -> reader.Block:
            base: reader.Block = {
                "change": "owner/repo#38",
                "head": head,
                "target": reader.TRY_IT_PLANTED_TARGET,
                "started": {"command": "make up", "exit": 0},
                "steps": [
                    {"name": "health", "kind": "read", "command": "curl localhost:8000/health",
                     "expected": "200", "ran": True, "observed": "200"},
                    {"name": "create a clinic", "kind": "write",
                     "command": "curl -X POST localhost:8000/clinics", "expected": "201",
                     "ran": True, "observed": "201 id 7", "restored": "DELETE /clinics/7: 204"},
                    {"name": "a disabled clinic is refused", "kind": "refusal",
                     "command": "curl -X POST localhost:8000/clinics/9/bookings",
                     "expected": "409", "ran": True, "observed": "409"},
                ],
            }
            base.update(over)
            return {k: v for k, v in base.items() if v is not None}

        def steps_with(index: int, **over: reader.Value) -> list[reader.Value]:
            steps = [dict(one) for one in reader.as_blocks(record()["steps"])]
            for key, value in over.items():
                if value is None:
                    steps[index].pop(key, None)
                else:
                    steps[index][key] = value
            listed: list[reader.Value] = [*steps]
            return listed

        answer = check(record(), decided, root)
        question = reader.as_text(answer["question"])
        check_that("a complete run holds, and the ask carries the address, where it runs, the "
                   "steps and what the run observed",
                   answer["all_run"] is True and "owner/repo#38" in question
                   and "http://localhost:8000" in question
                   and "curl -X POST localhost:8000/clinics" in question
                   and "observed: 201 id 7" in question, f"{answer}")
        asked_lines = question.split("\n")
        check_that("the ask is the question's last line, alone, after the facts it rests on "
                   "(§ 8)", asked_lines[-1].endswith("?") and asked_lines[-2] == "", question)
        run_on = question.replace("\n\nDoes the change", " Does the change")
        planted_lines = run_on.split("\n")
        check_that("an ask run onto the last fact's line is caught",
                   not (planted_lines[-1].endswith("?") and planted_lines[-2] == ""), run_on)

        steps_label = "Repeat these steps; the procedure's own run observed what follows each:"

        def grouped(text: str) -> bool:
            """What runs and the steps are two groups: a blank line before the steps' one label,
            each step numbered under it, the label said once (§ 8, grouped)."""
            lines = text.split("\n")
            if lines.count(steps_label) != 1:
                return False
            at = lines.index(steps_label)
            return lines[at - 1] == "" and lines[at + 1].startswith("1. ")

        check_that("⛔ what runs and the steps are two groups, a blank line before the steps' "
                   "one label (§ 8)", grouped(question), question)
        flat = question.replace(f"\n\n{steps_label}", f"\n{steps_label}", 1)
        check_that("⛔ the steps run into what runs, with no blank line, are caught",
                   not grouped(flat), flat)
        check_that("the comment the change carries names the head and every step",
                   head in reader.as_text(answer["comment"])
                   and "a disabled clinic is refused" in reader.as_text(answer["comment"]))
        comment = reader.as_text(answer["comment"])
        check_that("⛔ the comment opens on the marker naming the whole head, which the merge "
                   "guard and the merge ask read",
                   comment.split("\n", 1)[0] == RUN_MARKER.format(head=head), comment[:120])
        check_that("and the run is read back off the change by its head",
                   run_heads(["an unrelated comment", comment]) == [head],
                   f"{run_heads([comment])}")
        by_hand = comment.split("\n", 1)[1]
        check_that("⛔ a `### Try-it run at` note written without the marker is no run",
                   by_hand.startswith("### Try-it run at") and run_heads([by_hand]) == [],
                   by_hand[:80])
        check_that("⛔ a marker naming a short head is no run",
                   run_heads([RUN_MARKER.format(head=head[:12])]) == [])
        check_that("⛔ a marker below the first line is no run",
                   run_heads([f"a note\n{RUN_MARKER.format(head=head)}"]) == [])
        check_that("the configured target is read by name, and `none` reads as no target",
                   target(on) == reader.TRY_IT_PLANTED_TARGET and target(unstated) is None,
                   f"{target(on)}, {target(unstated)}")
        not_run = check(record(steps=steps_with(
            2, ran=False, observed=None, not_run_because="no disabled clinic in the seed data"
        )), decided, root)
        check_that("⛔ a step not run is named as not run with why, and the ask says so",
                   not_run["all_run"] is False
                   and not_run["not_run"] == ["a disabled clinic is refused"]
                   and "NOT RUN by the procedure: no disabled clinic" in
                   reader.as_text(not_run["question"])
                   and "1 of 3 step(s) were not exercised" in reader.as_text(not_run["question"]),
                   f"{not_run}")
        unexercised = reader.as_text(not_run["question"])

        def summary_apart(text: str) -> bool:
            """The not-exercised summary is a group of its own, a blank line before it (§ 8)."""
            lines = text.split("\n")
            at = next((n for n, line in enumerate(lines) if "were not exercised" in line), 0)
            return at > 0 and lines[at - 1] == ""

        check_that("⛔ the not-exercised summary is set apart from the steps by a blank line",
                   summary_apart(unexercised), unexercised)
        check_that("⛔ a summary run onto the last step is caught",
                   not summary_apart(unexercised.replace("\n\n1 of 3", "\n1 of 3", 1)),
                   unexercised)

        for name, planted_record, fragment in (
            ("a write with no restoration", record(steps=steps_with(1, restored=None)),
             "`restored`"),
            ("a step that ran with nothing observed", record(steps=steps_with(0, observed=None)),
             "`observed`"),
            ("a step not run with no reason",
             record(steps=steps_with(2, ran=False, observed=None)), "`not_run_because`"),
            ("a step not run that carries an observation",
             record(steps=steps_with(2, ran=False, not_run_because="x")),
             "did not run"),
            ("a run of reads alone that says nothing about why",
             record(steps=[steps_with(0)[0]]), "`only_reads_because`"),
            ("a run missing the project's own step", record(steps=steps_with(0, name="ping")),
             "'health'"),
            ("a run at another head", record(head="1" * 40), "the tree is at"),
            ("a run of a target that did not start",
             record(started={"command": "make up", "exit": 1}), "did not start"),
            ("a run of another target", record(target="staging"), "configured target"),
            ("a run with no steps", record(steps=[]), "nothing to repeat"),
            ("a step of a kind outside the alternation",
             record(steps=steps_with(0, kind="look")), "`kind`"),
            ("a field the record does not carry", record(restore="x"), "not a field"),
            ("the project's own step recorded with another command",
             record(steps=steps_with(0, command="true")), "recorded with command"),
            ("the project's own step recorded as another kind",
             record(steps=steps_with(0, kind="write", restored="n/a")), "recorded with kind"),
        ):
            def run_check(planted_one: reader.Block = planted_record) -> reader.Block:
                return check(planted_one, decided, root)
            ok, detail = refused(run_check, fragment)
            check_that(f"⛔ {name} is refused", ok, detail)
        reads = check(record(steps=[steps_with(0)[0]],
                             only_reads_because="the change adds a read-only report"),
                      decided, root)
        check_that("a run of reads alone holds where it states why", reads["all_run"] is True)
        ok, detail = refused(lambda: check(record(), decide(unstated), root),
                             "no target is configured")
        check_that("a record with no target configured is refused, naming the absence", ok, detail)
        multiline = check(record(steps=steps_with(
            1, name="create | list", observed="HTTP/1.1 201\n{\"id\": 7}"
        )), decided, root)
        rows = [line for line in reader.as_text(multiline["comment"]).splitlines()
                if line.startswith("| create")]
        check_that("⛔ an observation over several lines, and a pipe in a name, stay in one row",
                   len(rows) == 1 and rows[0].endswith("|") and "create \\| list" in rows[0]
                   and "HTTP/1.1 201 {\"id\": 7}" in rows[0], f"{rows}")
        # The two kinds this module branches on are the surface's, so a renamed kind there
        # reddens here rather than leaving a rule that reads a word nothing states.
        check_that("the step kinds are read off the surface, and carry the two this module reads",
                   {READ, WRITE} <= set(step_kinds()), f"{step_kinds()}")
        check_that("the form names the format `check` reads",
                   "JSON" in reader.as_text(form()["format"]))

        print("\nThe addresses the ask carries are the item tree's (§ 53, #822):")
        with open(os.path.join(item, "slot"), "w", encoding="utf-8") as handle:
            handle.write("8010\n")
        fixed_address = "http://localhost:8000"
        tree_address = "http://localhost:8010"

        def per_tree(resolve: str, command: str | None = None) -> reader.Config:
            def mutate(data: reader.Block) -> reader.Block:
                return reader._with_try_it(  # noqa: SLF001 -- the reader's own fixture
                    target_over={"command": command or f"pwd > {marker}"},
                    try_it_over={"services": [{"name": "api", "resolve": resolve}]},
                )(data)
            return _resolved(root, mutate)

        tree_resolved = per_tree('printf "http://localhost:%s\\n" "$(cat slot)"')

        def api_line(text: str) -> str:
            return next((line for line in text.split("\n") if line.startswith("Running at:")), "")

        def names_tree(services: reader.Value, question: str | None = None) -> bool:
            """The api service, and the question's line, carry the tree's address alone."""
            listed = reader.as_blocks(services)
            ok = [one.get("address") for one in listed] == [tree_address]
            if question is not None:
                line = api_line(question)
                ok = ok and f"api: {tree_address}" in line and fixed_address not in line
            return ok

        by_decide = decide(tree_resolved, tree=item)
        by_start = start(tree_resolved, item, head)
        by_check = check(record(), decide(tree_resolved, tree=item), item)
        check_that("⛔ decide, start and check print the address resolved in the item's tree, "
                   "never the one a fixed configuration states",
                   names_tree(by_decide["services"]) and by_start["started"] is True
                   and names_tree(by_start["services"])
                   and names_tree(by_decide["services"], reader.as_text(by_check["question"])),
                   f"{by_decide['services']}; {by_start['services']}; {by_check['question']}")
        planted_list: list[reader.Value] = [{"name": "api", "address": fixed_address}]
        planted_question = reader.as_text(by_check["question"]).replace(tree_address,
                                                                       fixed_address)
        check_that("and a services list, or a question, naming the configured address is caught",
                   not names_tree(planted_list)
                   and not names_tree(by_decide["services"], planted_question),
                   planted_question)

        marker_text = "api: NOT RESOLVED for this tree ("

        def marked(services: reader.Value, question: str) -> bool:
            """An unresolved address is no address, and the question marks it with why."""
            listed = reader.as_blocks(services)
            return (all(one.get("address") is None and one.get("unresolved") for one in listed)
                    and marker_text in api_line(question)
                    and "it resolves once" in api_line(question))

        for name, unresolved, fragment in (
            ("a resolve that exits nonzero", decide(per_tree("exit 3"), tree=item), "exited 3"),
            ("a resolve that prints nothing", decide(per_tree("true"), tree=item),
             "printed nothing"),
            ("a resolve that prints two lines",
             decide(per_tree("echo http://a; echo http://b"), tree=item), "printed 2 lines"),
            ("a decide naming no tree", decide(tree_resolved), "no tree was named"),
            ("a start that did not come up",
             {**decide(tree_resolved),
              "services": start(per_tree("cat slot", "exit 4"), item, head)["services"]},
             "did not come up from this tree"),
        ):
            asked = reader.as_text(check(record(), unresolved, item)["question"])
            check_that(f"⛔ {name} prints the address as not resolved, with why",
                       marked(unresolved["services"], asked) and fragment in api_line(asked),
                       api_line(asked))
        bare = reader.as_text(check(record(), decide(per_tree("exit 3"), tree=item),
                                    item)["question"])
        bare_planted = bare.replace(api_line(bare), f"Running at: api: {fixed_address}.")
        check_that("and a question printing a bare address for an unresolved service is caught",
                   not marked([{"name": "api", "address": None, "unresolved": "x"}],
                              bare_planted), bare_planted)
        # The tree reaches the command through MJOLNIR_TREE as well as its working directory:
        # a command leaving the tree's root finds the tree only through the variable.
        through_variable = decide(per_tree(
            'cd / && printf "http://localhost:%s\\n" "$(cat "$MJOLNIR_TREE/slot")"'), tree=item)
        check_that("⛔ a resolve finds the tree through MJOLNIR_TREE, wherever it runs from",
                   names_tree(through_variable["services"]), f"{through_variable['services']}")

        def grouped_where(question: str) -> bool:
            """The «Running at» line is one line, the blank before the steps right after it."""
            lines = question.split("\n")
            at = next((n for n, line in enumerate(lines) if line.startswith("Running at:")), -1)
            return at >= 0 and lines[at + 1] == "" and lines[at + 2] == steps_label
        spanning = reader.as_text(check(record(), decide(per_tree("exit 3\n# a second line"),
                                                         tree=item), item)["question"])
        check_that("⛔ an unresolved command over several lines keeps «Running at» on one line",
                   grouped_where(spanning) and marker_text in api_line(spanning), spanning)
        check_that("and a «Running at» line broken across lines is caught",
                   not grouped_where(spanning.replace("exit 3 # a", "exit 3\n# a", 1)), spanning)

        # The command line the finishing role runs, end to end: `decide --tree` and `check
        # --tree` resolve in the tree they are named, as the functions do.
        import contextlib  # noqa: PLC0415 -- the suite's own capture
        import io  # noqa: PLC0415
        import yaml  # noqa: PLC0415 -- the suite's own fixture writer

        kit = os.path.join(os.path.realpath(scratch), "kit")
        os.makedirs(os.path.join(kit, ".claude"))
        with open(os.path.join(HERE, "..", "config", "examples", "github-issues.yaml"),
                  encoding="utf-8") as handle:
            stated = reader._with_try_it(  # noqa: SLF001 -- the reader's own fixture
                try_it_over={"services": [
                    {"name": "api", "resolve": 'printf "http://localhost:%s\\n" "$(cat slot)"'}]},
            )(yaml.safe_load(handle))
        stated["roots"] = {"code": root}
        with open(os.path.join(kit, reader.CONFIG_PATH), "w", encoding="utf-8") as handle:
            yaml.safe_dump(stated, handle)
        record_file = os.path.join(os.path.realpath(scratch), "record.json")
        with open(record_file, "w", encoding="utf-8") as handle:
            json.dump(record(), handle)

        def run_main(*argv: str) -> tuple[int, str]:
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
                code = main([*argv, "--skills-root", kit])
            return code, printed.getvalue()

        decided_code, decided_out = run_main("decide", "--tree", item)
        checked_code, checked_out = run_main("check", "--file", record_file, "--tree", item)
        parsed: object = None
        if checked_code == 0:
            parsed = json.loads(checked_out)
        checked = reader.as_value(parsed)
        on_line = (reader.as_text(checked.get("question", ""))
                   if isinstance(checked, dict) else "")
        check_that("⛔ the command line's decide --tree and check --tree print the tree's address",
                   decided_code == 0 and tree_address in decided_out
                   and f"api: {tree_address}" in api_line(on_line),
                   f"decide {decided_code}: {decided_out[:300]}; check {checked_code}: "
                   f"{checked_out[:300]}")

        fixed_list: list[reader.Value] = [{"name": "api", "address": fixed_address}]
        check_that("⛔ a fixed address is printed as today, byte for byte, whatever the tree",
                   decide(on)["services"] == fixed_list
                   and decide(on, tree=item)["services"] == fixed_list
                   and start(on, item, head)["services"] == fixed_list
                   and api_line(reader.as_text(check(record(), decide(on, tree=item),
                                                     item)["question"]))
                   == f"Running at: api: {fixed_address}.",
                   f"{decide(on, tree=item)['services']}")

        print("\nThe exit a role reads:")
        unconfigured: list[tuple[str, Callable[[], reader.Block]]] = [
            ("start", lambda: start(unstated, item, head)),
            ("check", lambda: check(record(), decide(unstated), item)),
        ]
        for what, call in unconfigured:
            try:
                call()
                check_that(f"⛔ `{what}` with no target configured is not-configured (exit 3)",
                           False, "it held")
            except TryItError as error:
                check_that(f"⛔ `{what}` with no target configured is not-configured (exit 3)",
                           _exit_for(error) == 3, f"{type(error).__name__}: {error}")
        check_that("and a refusal of a configured target is exit 1",
                   _exit_for(TryItError("refused")) == 1)

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
