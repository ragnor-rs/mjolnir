#!/usr/bin/env python3
"""Answer the `type_check` done check out of each checker's verdict.

The rule is `plugins/mjolnir/config/schema.md § 54`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never judges a type error.** The checker the project states is
the judge. What this module holds is the part a carrier can: whether the project
holds its code to a check at all, which host run answers an entry and which entry
is the finishing role's to run, and that a red checker, or one that could not
run, leaves the check unanswered rather than passed.

Usage:
    type_check.py decide            whether the project holds its code to a check,
                                    and who answers each entry (exit 3 where not)
    type_check.py run --root DIR    run every entry no host run answers, at DIR
    type_check.py --self-test       plant each verdict and assert the answer

Exit status: 0 every entry was run here and is green, so the check is answered,
or `decide` found a checker; 1 an entry is red or could not run, so the check is
unanswered; 2 the configuration could not be read; 3 the project states no
checker; 4 nothing run here is red, and the check waits on the host runs named
under `host`, which this module never reads.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser

CITATION = "§ 54"
HOST, LOCAL = "host", "local"
GREEN, RED, NOT_RUN = "green", "red", "could not run"

# The exits a shell gives a command it could not start: not found, and found but
# not executable. ⛔ Either is a checker that never looked at the code, which is
# never reported as a checker that found nothing.
NOT_STARTED = (126, 127)
# How much of a red checker's output the answer carries: the end, where every
# checker this was measured on prints its summary.
TAIL_LINES = 20


class TypeCheckError(Exception):
    """A configuration this module cannot answer from, named so the role can say why."""


# --- who answers each entry -------------------------------------------------


def _hosted(resolved: reader.Config) -> dict[str, str]:
    """Each command a host run mirrors, normalised, mapped to the workflow that runs it."""
    out: dict[str, str] = {}
    for record in reader.mirrored_runs(resolved.data):
        command = reader.as_text(record.get("normalised"))
        workflow = reader.as_text(record.get("workflow"))
        if command and workflow:
            out.setdefault(command, workflow)
    return out


def decide(resolved: reader.Config) -> reader.Block:
    """Whether the project holds its code to a check, and who answers each entry."""
    carrier = resolved.get(reader.TYPE_CHECK_CARRIER)
    if carrier != reader.TYPE_CHECK_CHECKER:
        reason = resolved.get(f"{reader.TYPE_CHECK_KEY}.absent_reason")
        return {
            "runs": False,
            "carrier": carrier,
            "entries": [],
            "reason": (
                f"`{reader.TYPE_CHECK_CARRIER}: none`, so the done list carries no "
                f"`{reader.TYPE_CHECK_DONE}` check and nothing is run ({CITATION}): "
                f"{' '.join(reader.as_text(reason).split())}"
                if carrier == "none"
                else f"`{reader.TYPE_CHECK_KEY}` is not stated and the configuration calls "
                f"no Python, so there is no checker to read ({CITATION})."
            ),
        }
    hosted = _hosted(resolved)
    entries: list[reader.Value] = []
    for entry in reader.as_list(resolved.get(reader.TYPE_CHECK_CHECKERS)):
        block = reader.as_block(entry)
        command = reader.as_text(block.get("command"))
        workflow = hosted.get(" ".join(command.split()))
        paths: list[reader.Value] = list(reader.as_texts(block.get("paths")))
        entries.append({
            "language": reader.as_text(block.get("language")),
            "command": command,
            "paths": paths,
            "answered_by": HOST if workflow else LOCAL,
            "workflow": workflow,
        })
    return {
        "runs": True,
        "carrier": carrier,
        "entries": entries,
        "reason": (
            "Each entry answered by a host run is read from that run's verdict, under § 2's "
            "preconditions, and never run again here. Each `local` entry is run by `run "
            f"--root` at the tree the change is in ({CITATION})."
        ),
    }


# --- the run ----------------------------------------------------------------


def _tail(text: str) -> str:
    return "\n".join(text.rstrip().splitlines()[-TAIL_LINES:])


def run(resolved: reader.Config, root: str) -> reader.Block:
    """Run every local entry at `root`, and answer the check out of their verdicts."""
    if not os.path.isdir(root):
        raise TypeCheckError(f"{root!r} is not a directory; the checkers run at the tree ({CITATION}).")
    decided = decide(resolved)
    if not decided["runs"]:
        return {"answered": False, "ran": [], "reason": decided["reason"], "runs": False}
    ran: list[reader.Value] = []
    unanswered: list[str] = []
    hosted: list[reader.Value] = []
    for entry in reader.as_list(decided["entries"]):
        block = reader.as_block(entry)
        language = reader.as_text(block.get("language"))
        command = reader.as_text(block.get("command"))
        if block.get("answered_by") == HOST:
            hosted.append(block.get("workflow"))
            ran.append({
                "language": language, "command": command, "verdict": None,
                "answered_by": HOST, "workflow": block.get("workflow"),
                "detail": "read from the host run's verdict, not run here (§ 2).",
            })
            continue
        try:
            done = subprocess.run(
                command, shell=True, cwd=root, capture_output=True, text=True, check=False,
            )
        except OSError as error:
            verdict, exit_code, output = NOT_RUN, None, str(error)
        else:
            exit_code = done.returncode
            output = _tail(done.stdout + done.stderr)
            verdict = (
                GREEN if exit_code == 0 else NOT_RUN if exit_code in NOT_STARTED else RED
            )
        if verdict != GREEN:
            unanswered.append(f"{language} ({verdict})")
        ran.append({
            "language": language, "command": command, "verdict": verdict,
            "answered_by": LOCAL, "exit": exit_code, "root": os.path.abspath(root),
            "output": output,
        })
    # ⛔ An entry a host run answers is never answered here: this module reads no
    # run, so a check with one is answered only once that run is read green, and
    # reporting it answered on the local entries alone would be a verdict nothing
    # produced.
    if unanswered:
        reason = (
            "⛔ The check is unanswered, so the change does not read as done: "
            + ", ".join(unanswered)
            + f". A red checker and one that could not run are each unanswered ({CITATION})."
        )
    elif hosted:
        reason = (
            "No checker run here is red, and the check is not answered yet: each workflow "
            "under `host` answers an entry and is read under § 2's preconditions, and the "
            f"check is answered once every one of them is read green ({CITATION})."
        )
    else:
        reason = "Every checker exited zero at this tree, so the check is answered."
    return {
        "runs": True,
        "answered": not unanswered and not hosted,
        "host": hosted,
        "ran": ran,
        "reason": reason,
    }


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    """One text argument of the command line, None where it was not given."""
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", nargs="?", choices=("decide", "run"))
    parser.add_argument("--root", help="the tree the checkers run at")
    parser.add_argument("--skills-root", default=".", help="where the configuration is read")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    self_testing: object = getattr(args, "self_test", False)
    if self_testing:
        return self_test()
    command = _arg(args, "command")
    if command is None:
        parser.error("name `decide` or `run`, or pass --self-test")
    skills_root = _arg(args, "skills_root") or "."
    try:
        resolved = reader.load(skills_root)
    except reader.ConfigError as error:
        refusal: reader.Block = {"refused": str(error)}
        print(json.dumps(refusal, indent=2, ensure_ascii=False))
        return 2
    if command == "decide":
        answer = decide(resolved)
        print(json.dumps(answer, indent=2, ensure_ascii=False))
        return 0 if answer["runs"] else 3
    root = _arg(args, "root")
    if root is None:
        parser.error("`run` takes --root, the tree the change is in")
    try:
        answer = run(resolved, root)
    except TypeCheckError as error:
        run_refusal: reader.Block = {"refused": str(error)}
        print(json.dumps(run_refusal, indent=2, ensure_ascii=False))
        return 2
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    if not answer["runs"]:
        return 3
    if answer["answered"]:
        return 0
    return 4 if reader.as_list(answer.get("host")) and not any(
        reader.as_block(one).get("verdict") in (RED, NOT_RUN)
        for one in reader.as_list(answer.get("ran"))
    ) else 1


# --- the suite --------------------------------------------------------------

# A checker planted in place of a real one: it reddens wherever a covered file
# carries the marker, which stands for a type error. ⚠️ A plant rather than mypy,
# because the suite's run installs no checker; what is held is the carrier's
# reading of an exit, not any checker's judgement.
PLANTED_CHECKER = """import pathlib, sys
bad = [str(p) for p in pathlib.Path(sys.argv[1]).rglob("*.py") if "A_TYPE_ERROR" in p.read_text()]
print("\\n".join(f"{p}: error: planted" for p in bad) or "Success: no issues found")
sys.exit(1 if bad else 0)
"""


def _resolved(block: str | None, mirrored: str | None = None) -> reader.Config:
    """The first example, with § 54's block and its done check as given."""
    example = os.path.join(HERE, "..", "config", "examples", "github-issues.yaml")
    with open(example, encoding="utf-8") as handle:
        text = handle.read()
    text = re.sub(rf"(?m)^{reader.TYPE_CHECK_KEY}:\n(?:(?:  .*)?\n)*?(?=\S)", "", text)
    # The done check goes with the checker: § 54 refuses either without the other.
    if block is None or f"carrier: {reader.TYPE_CHECK_CHECKER}" not in block:
        text = re.sub(r"(?m)^  - \{ check: type_check,.*\n", "", text)
    if block is not None:
        text += "\n" + block
    if mirrored is not None:
        text = text.replace("  checks:\n", "  checks:\n" + mirrored, 1)
    return reader.load_text(text, os.path.dirname(example), check_paths=False)


def _checker(command: str) -> str:
    return (
        "type_check:\n  carrier: checker\n  checkers:\n    - language: python\n"
        f"      command: {json.dumps(command)}\n      paths: [\"scripts\"]\n"
    )


def self_test() -> int:
    failures = 0

    def check_that(name: str, held: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {name}" + ("" if held else f": {detail}"))
        if not held:
            failures += 1

    print("Whether the project holds its code to a check:")
    opted = _resolved(
        "type_check:\n  carrier: none\n  absent_reason: \"a planted reason\"\n"
    )
    said = decide(opted)
    check_that("the opt-out runs nothing, and carries its reason",
               said["runs"] is False and "a planted reason" in reader.as_text(said["reason"]),
               f"{said}")

    with tempfile.TemporaryDirectory() as tree:
        scripts = os.path.join(tree, "scripts")
        os.makedirs(scripts)
        with open(os.path.join(tree, "checker.py"), "w", encoding="utf-8") as handle:
            handle.write(PLANTED_CHECKER)
        clean = os.path.join(scripts, "a.py")
        with open(clean, "w", encoding="utf-8") as handle:
            handle.write("def one() -> int:\n    return 1\n")
        command = f"{sys.executable} checker.py scripts"
        held = _resolved(_checker(command))
        decided = decide(held)
        entries = [reader.as_block(one) for one in reader.as_list(decided["entries"])]
        check_that("a stated checker no host run mirrors is the finishing role's to run",
                   decided["runs"] is True and [one["answered_by"] for one in entries] == [LOCAL],
                   f"{decided}")

        print("\nThe check, answered out of the checker's verdict:")
        green = run(held, tree)
        check_that("a clean tree answers the check", green["answered"] is True, f"{green}")
        with open(clean, "a", encoding="utf-8") as handle:
            handle.write("A_TYPE_ERROR = 'planted'\n")
        red = run(held, tree)
        verdicts = [reader.as_block(one).get("verdict") for one in reader.as_list(red["ran"])]
        check_that("⛔ a type error in a covered script leaves the check unanswered",
                   red["answered"] is False and verdicts == [RED]
                   and "unanswered" in reader.as_text(red["reason"]), f"{red}")
        check_that("and the answer carries the checker's own output",
                   "a.py: error: planted" in json.dumps(red["ran"]), f"{red['ran']}")

        missing = run(_resolved(_checker("a-checker-nobody-installed scripts")), tree)
        verdicts = [reader.as_block(one).get("verdict") for one in reader.as_list(missing["ran"])]
        check_that("⛔ a checker that could not run is unanswered, never found nothing",
                   missing["answered"] is False and verdicts == [NOT_RUN], f"{missing}")

        print("\nAn entry a host run answers:")
        hosted_command = "python3 tools/a_planted_gate.py"
        entry = (
            "    - workflow: \"A planted gate\"\n"
            f"      mirrors: \"{hosted_command}\"\n"
            "      triggers: [\"pull_request -> *\"]\n"
        )
        try:
            hosted = _resolved(_checker(hosted_command), mirrored=entry)
        except reader.ConfigError as error:
            check_that("a configuration whose checker a host run mirrors loads", False, str(error))
        else:
            decided = decide(hosted)
            entries = [reader.as_block(one) for one in reader.as_list(decided["entries"])]
            check_that("the entry is answered by the host run that mirrors it",
                       [(one["answered_by"], one["workflow"]) for one in entries]
                       == [(HOST, "A planted gate")], f"{decided}")
            ran = run(hosted, tree)
            check_that("and is never run a second time here",
                       [reader.as_block(one).get("verdict") for one in reader.as_list(ran["ran"])]
                       == [None], f"{ran}")
            check_that("⛔ and the check is not answered until that run is read",
                       ran["answered"] is False
                       and reader.as_list(ran["host"]) == ["A planted gate"], f"{ran}")

        try:
            run(held, os.path.join(tree, "not-there"))
        except TypeCheckError:
            check_that("a tree that is not there is refused", True)
        else:
            check_that("a tree that is not there is refused", False, "it ran")

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
