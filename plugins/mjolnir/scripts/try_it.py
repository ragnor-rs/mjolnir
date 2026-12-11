#!/usr/bin/env python3
"""Stand a change up, and hold the run a person's verification is handed with.

The rule is `plugins/mjolnir/config/schema.md § 53`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module runs no try-it step.** Which steps exercise a change is the
finishing role's reading of it. What is here is the part a carrier can hold:
whether a target is configured, standing it up from a tree at the change's head
and never a live one, stopping it and reading back that it stopped, and whether
the run record the role wrote is complete before the check is put.

Usage:
    try_it.py decide                          whether a target is configured, and what
                                              it is (exit 3 where none is)
    try_it.py start --tree T --head SHA       stand the target up from tree T, which is
                                              clean and at SHA, the change's head
    try_it.py stop --tree T                   run the stop command in T, then read
                                              `resource_up` back
    try_it.py form                            the run record's format and fields
    try_it.py check --file F --tree T         hold a run record to § 53, and print the
                                              comment the change carries and the
                                              question the person is asked
    try_it.py --self-test                     plant each refused shape and assert it

Exit status: 0 the answer was produced, 1 the record, the tree or the target was
refused or the stack is still up, 2 the configuration or the file could not be
read, 3 no target is configured.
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

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser

NONE = reader.TRY_IT_NONE
READ = "read"
WRITE = "write"
SHA = re.compile(r"^[0-9a-f]{40}$")
SUBCOMMANDS: tuple[str, ...] = ("decide", "start", "stop", "form", "check")
START_SECONDS = 900
STOP_SECONDS = 300
TAIL_LINES = 20

# The run record's form. ⛔ Each field's meaning is § 53's; what is written here
# is only the spelling a role writes and this module reads.
FORM: reader.Block = {
    "change": "the change's address on the host, as the ask names it",
    "head": "the full commit the target was started from, which is the change's head",
    "target": "the configured target's name",
    "started": "{command, exit}: what `start` ran and how it exited",
    "steps": "a list, one entry per step run or meant to be run: the project's own steps by "
    "their names, then this change's own",
    "only_reads_because": "where every step is a read: why the change has nothing else to "
    "try. Refused beside any step that is not a read",
}
STEP_FORM: reader.Block = {
    "name": "the step, in a few words; unique in the record",
    "kind": "read | write | refusal | edge",
    "command": "the whole command a person runs to repeat it",
    "expected": "what a working change answers",
    "ran": "true where it ran against the running target, false where it could not",
    "observed": "ran only: what the running target answered",
    "restored": "a write that ran: how the data it changed was returned, and what that answered",
    "not_run_because": "not run only: why",
}
REQUIRED = ("change", "head", "target", "started", "steps")
STEP_REQUIRED = ("name", "kind", "command", "expected", "ran")


class TryItError(Exception):
    """A target, a tree or a run record § 53 refuses, named so the role can fix it."""


# --- the configured target --------------------------------------------------


def decide(resolved: reader.Config) -> reader.Block:
    """Whether a target is configured, and everything a run of it reads."""
    target = resolved.get(reader.TRY_IT_TARGET)
    if not isinstance(target, str) or target == NONE:
        return {
            "configured": False,
            "reason": "`try_it.target` is `none`, so nothing is stood up before "
            "`human_verification` is put, and the hand-over says no target is configured "
            "(§ 53).",
        }
    return {
        "configured": True,
        "target": target,
        "services": [dict(one) for one in reader.as_blocks(resolved.get(reader.TRY_IT_SERVICES))],
        "stop": resolved.get(reader.TRY_IT_STOP),
        "steps": [dict(one) for one in reader.as_blocks(resolved.get(reader.TRY_IT_STEPS))],
        "reason": f"`try_it.target` is `{target}`, so the finishing role stands it up from the "
        "item's tree, runs every step against it and writes the run onto the change before "
        "`human_verification` is put (§ 53).",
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
    dirty = _git(tree, "status", "--porcelain", "--untracked-files=no").strip()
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


def start(resolved: reader.Config, tree: str, head: str) -> reader.Block:
    decided = decide(resolved)
    if not decided["configured"]:
        raise TryItError(reader.as_text(decided["reason"]))
    tree = os.path.realpath(tree)
    _at_head(tree, head)
    invocation = _invocation(resolved, decided, tree)
    if not os.path.isdir(reader.as_text(invocation["runs_at"])):
        raise TryItError(f"the directory `{invocation['runs_at']}` is not in the tree (§ 53).")
    ran = _run(reader.as_text(invocation["command"]), reader.as_text(invocation["runs_at"]),
               START_SECONDS, {"MJOLNIR_TREE": tree})
    started = ran["exit"] == 0
    return {
        "started": started,
        "target": decided["target"],
        "head": head,
        **ran,
        "services": decided["services"],
        "reason": (
            "the target is up; run every step against it and record the run (§ 53)."
            if started
            else "the target did not start, so no step can run against it. The check is not "
            "put as though one had (§ 53)."
        ),
    }


def stop(resolved: reader.Config, tree: str) -> reader.Block:
    """Run `stop` in the tree, then ask `resource_up` what is still up."""
    import claim  # noqa: PLC0415 -- the one reading of `resource_up`, never a second

    decided = decide(resolved)
    if not decided["configured"]:
        raise TryItError(reader.as_text(decided["reason"]))
    tree = os.path.realpath(tree)
    ran = _run(reader.as_text(decided["stop"]), tree, STOP_SECONDS, {"MJOLNIR_TREE": tree})
    resource_up = resolved.get("branch_model.resource_up")
    up, why = claim.resources_up(tree, tree, reader.as_text(resource_up))
    stopped = ran["exit"] == 0 and why is None and not up
    return {
        "stopped": stopped,
        **ran,
        "still_up": [*up],
        "unanswered": why,
        "reason": (
            "nothing the tree started is up, so the release may remove it (§ 53, § 10)."
            if stopped
            else "the stack is not shown stopped, so the release keeps the tree; clear what is "
            "named and stop again (§ 53, § 10)."
        ),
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
        raise TryItError(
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
    kinds = ["read", "write", "refusal", "edge"]
    seen: list[str] = []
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
    standing = [reader.as_text(one["name"]) for one in reader.as_blocks(decided.get("steps"))]
    missing = [name for name in standing if name not in seen]
    if missing:
        raise TryItError(
            f"the project's own steps {', '.join(repr(m) for m in missing)} are not in the "
            "record; every run includes them (§ 53)."
        )
    only_reads = all(step.get("kind") == READ for step in reader.as_blocks(steps))
    if only_reads:
        _text(record, "only_reads_because", "")
    elif "only_reads_because" in record:
        raise TryItError("`only_reads_because` is stated beside a step that is not a read.")
    return _render(change, head, record, decided)


def _render(change: str, head: str, record: reader.Block, decided: reader.Block) -> reader.Block:
    steps = reader.as_blocks(record["steps"])
    not_run = [step for step in steps if step["ran"] is False]
    where = [f"{one['name']}: {one['address']}" for one in reader.as_blocks(decided["services"])]
    lines = [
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
            f"| {step['name']} | {step['kind']} | {'yes' if step['ran'] else 'no'} | "
            f"{observed.replace('|', '/')} |"
        )
    if record.get("only_reads_because"):
        lines += ["", f"Every step is a read: {record['only_reads_because']}"]
    lines += ["", "Steps for a person to repeat:", ""]
    lines += [f"{n}. {step['name']}: `{step['command']}` (expected: {step['expected']})"
              for n, step in enumerate(steps, 1)]
    question = [
        f"Verify {change} on the running stack.",
        "Running at: " + "; ".join(where) + ".",
        "Repeat these steps; the procedure's own run observed what follows each:",
    ]
    for n, step in enumerate(steps, 1):
        seen = (f"observed: {step['observed']}" if step["ran"]
                else f"NOT RUN by the procedure: {step['not_run_because']}")
        question.append(f"{n}. {step['name']}: {step['command']} -- expected {step['expected']}; "
                        f"{seen}")
    if not_run:
        question.append(
            f"{len(not_run)} of {len(steps)} step(s) were not exercised by the procedure: "
            + ", ".join(reader.as_text(step["name"]) for step in not_run) + "."
        )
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


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", nargs="?", choices=SUBCOMMANDS)
    parser.add_argument("--tree")
    parser.add_argument("--head")
    parser.add_argument("--file")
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
    try:
        if command == "decide":
            answer = decide(resolved)
            code = 0 if answer["configured"] else 3
        elif command == "start":
            answer = start(resolved, tree or "", head or "")
            code = 0 if answer["started"] else 1
        elif command == "stop":
            answer = stop(resolved, tree or "")
            code = 0 if answer["stopped"] else 1
        else:
            try:
                with open(file or "", encoding="utf-8") as handle:
                    loaded: object = json.load(handle)
            except (OSError, ValueError) as error:
                print(f"the record could not be read: {error}", file=sys.stderr)
                return 2
            answer = check(reader.as_value(loaded), decide(resolved), tree or "")
            code = 0
    except TryItError as error:
        refusal: reader.Block = {"holds": False, "refused": str(error)}
        print(json.dumps(refusal, indent=2, ensure_ascii=False))
        return 1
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
        root = os.path.realpath(scratch)
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@t"],
                     ["config", "user.name", "t"]):
            subprocess.run(["git", "-C", root, *args], check=True)
        with open(os.path.join(root, "app.txt"), "w", encoding="utf-8") as handle:
            handle.write("app\n")
        subprocess.run(["git", "-C", root, "add", "app.txt"], check=True)
        subprocess.run(["git", "-C", root, "commit", "-q", "-m", "app"], check=True)
        head = tree_head(root)
        marker = os.path.join(root, ".git", "stack-up")

        def planted(**over: reader.Value) -> reader.Mutation:
            def mutate(data: reader.Block) -> reader.Block:
                data = reader._with_try_it(  # noqa: SLF001 -- the reader's own fixture
                    target_over={"command": f"echo up && touch {marker}"},
                    try_it_over={"stop": f"rm -f {marker}"},
                )(data)
                model = reader.as_block(data["branch_model"])
                model["resource_up"] = f"test -f {marker} && echo stack || true"
                for key, value in over.items():
                    reader.as_block(data[reader.TRY_IT_KEY])[key] = value
                return data
            return mutate

        print("Whether a target is configured:")
        unstated = _resolved(root, None)
        check_that("an unstated block configures nothing, and says the hand-over names it",
                   decide(unstated)["configured"] is False
                   and "no target is configured" in reader.as_text(decide(unstated)["reason"]))
        on = _resolved(root, planted())
        decided = decide(on)
        check_that("a stated target is configured, with its services, stop and steps",
                   decided["configured"] is True
                   and decided["target"] == reader.TRY_IT_PLANTED_TARGET
                   and reader.as_blocks(decided["services"])[0]["name"] == "api"
                   and reader.as_blocks(decided["steps"])[0]["name"] == "health",
                   f"{decided}")

        print("\nStanding it up:")
        ok, detail = refused(lambda: start(on, root, "0" * 40), "not at the change's head")
        check_that("a tree not at the change's head is refused before anything starts",
                   ok and not os.path.exists(marker), detail)
        with open(os.path.join(root, "app.txt"), "a", encoding="utf-8") as handle:
            handle.write("edit\n")
        ok, detail = refused(lambda: start(on, root, head), "carries changes")
        check_that("a dirty tree is refused before anything starts",
                   ok and not os.path.exists(marker), detail)
        subprocess.run(["git", "-C", root, "checkout", "-q", "app.txt"], check=True)
        ok, detail = refused(lambda: start(unstated, root, head), "no target is configured")
        check_that("a start with no target configured is refused", ok, detail)
        answer = start(on, root, head)
        check_that("a clean tree at the head starts the target from the tree",
                   answer["started"] is True and os.path.exists(marker)
                   and answer["runs_at"] == root, f"{answer}")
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

        print("\nStopping it:")
        sticky = _resolved(root, planted(stop="true"))
        answer = stop(sticky, root)
        check_that("a stop that leaves the stack up is read back as still up",
                   answer["stopped"] is False and answer["still_up"] == ["stack"], f"{answer}")
        answer = stop(on, root)
        check_that("a stop that took is read back as nothing up",
                   answer["stopped"] is True and not os.path.exists(marker), f"{answer}")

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
        check_that("the comment the change carries names the head and every step",
                   head in reader.as_text(answer["comment"])
                   and "a disabled clinic is refused" in reader.as_text(answer["comment"]))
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
        check_that("the form names the format `check` reads",
                   "JSON" in reader.as_text(form()["format"]))

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
