#!/usr/bin/env python3
"""Answer the `type_check` done check out of each checker's verdict.

The rule is `plugins/mjolnir/config/schema.md § 54`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never judges a type error.** The checker the project states is
the judge. What this module holds is the part a carrier can: whether the project
holds its code to a check at all, which host run answers an entry and which entry
is the finishing role's to run, and that a red checker, or one that could not
run, leaves the check unanswered rather than passed.

Where the project states a baseline, the check is the ratchet instead: every
entry is run here and read file by file, and the change is held to adding no
entry, keeping no entry that passes, and failing no file the baseline does not
name.

Usage:
    type_check.py decide            whether the project holds its code to a check,
                                    and who answers each entry (exit 3 where not)
    type_check.py run --root DIR [--base REF]
                                    run every entry no host run answers, at DIR;
                                    under a baseline, every entry, read against
                                    the baseline the configuration at REF states
    type_check.py seed --root DIR   the baseline the checkers' failures at DIR
                                    propose (exit 1 where a failure is unread)
    type_check.py burn-down         the stated baseline, grouped by directory,
                                    one proposed item per group (exit 3 where none)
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
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser
import inventory  # noqa: E402 -- the one reading of a checker's error lines

CITATION = "§ 54"
HOST, LOCAL = "host", "local"
GREEN, RED, NOT_RUN = "green", "red", "could not run"
UNATTRIBUTED = "unattributed"

# The exits a shell gives a command it could not start: not found, and found but
# not executable. ⛔ Either is a checker that never looked at the code, which is
# never reported as a checker that found nothing.
NOT_STARTED = (126, 127)
# How much of a red checker's output the answer carries: the end, where a
# checker prints its summary.
TAIL_LINES = 20


class TypeCheckError(Exception):
    """A configuration this module cannot answer from, named so the role can say why."""


# --- who answers each entry -------------------------------------------------


def on_a_change(triggers: reader.Value) -> bool:
    stated = [triggers] if isinstance(triggers, str) else reader.as_texts(triggers)
    return not stated or any(text.strip().startswith("pull_request") for text in stated)


def _hosted(resolved: reader.Config) -> dict[str, tuple[str, str, str]]:
    """Each command a host run mirrors, normalised, with the workflow, check and job that run it."""
    out: dict[str, tuple[str, str, str]] = {}
    listed = reader.mirrored_runs(resolved.data)
    first = [one for one in listed if on_a_change(one.get("triggers"))]
    for record in [*first, *listed]:
        command = reader.as_text(record.get("normalised"))
        workflow = reader.as_text(record.get("workflow"))
        if command and workflow:
            out.setdefault(command, (workflow, reader.as_text(record.get("check")) or workflow,
                                     reader.as_text(record.get("job"))))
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
    baseline = baseline_of(resolved)
    entries: list[reader.Value] = []
    for entry in reader.as_list(resolved.get(reader.TYPE_CHECK_CHECKERS)):
        block = reader.as_block(entry)
        command = reader.as_text(block.get("command"))
        workflow, check, job = hosted.get(" ".join(command.split()), (None, None, ""))
        paths: list[reader.Value] = list(reader.as_texts(block.get("paths")))
        # ⚠️ Under a baseline no host run mirrors an entry: the reader refuses
        # one, since its exit stays red while any file is baselined.
        entries.append({
            "language": reader.as_text(block.get("language")),
            "command": command,
            "paths": paths,
            "answered_by": HOST if workflow else LOCAL,
            "workflow": workflow,
            "check": check,
            **({"job": job} if job else {}),
        })
    listed: list[reader.Value] = list(baseline)
    return {
        "runs": True,
        "carrier": carrier,
        "entries": entries,
        "baseline": listed,
        "reason": (
            f"A baseline of {len(baseline)} file(s) is stated, so every entry is run by `run "
            "--root --base` at the tree the change is in and read file by file "
            f"({CITATION})."
            if baseline else
            "Each entry answered by a host run is read from that run's verdict, under § 2's "
            "preconditions, and never run again here. Each `local` entry is run by `run "
            f"--root` at the tree the change is in ({CITATION})."
        ),
    }


# --- the baseline -----------------------------------------------------------


def baseline_of(resolved: reader.Config) -> list[str]:
    """The files the configuration states the checkers fail on today, normalised."""
    return _normalised(reader.as_list(resolved.get(reader.TYPE_CHECK_BASELINE)))


def _normalised(values: list[reader.Value]) -> list[str]:
    return [os.path.normpath(value) for value in values if isinstance(value, str)]


def _file_shaped(named: str) -> bool:
    """A path an error line names, as opposed to a bare word before `:N`."""
    return os.sep in named or bool(os.path.splitext(named)[1])


class _Tree:
    """The files under a root, listed once, to place a path an error line names."""

    def __init__(self, root: str) -> None:
        self.root = root
        self._files: list[str] | None = None

    def files(self) -> list[str]:
        if self._files is None:
            found: list[str] = []
            for directory, subdirectories, names in os.walk(self.root):
                subdirectories[:] = [one for one in subdirectories if one != ".git"]
                found.extend(
                    os.path.relpath(os.path.join(directory, name), self.root) for name in names
                )
            self._files = found
        return self._files

    def place(self, named: str) -> list[str]:
        """Every file `named` can be: itself where it is one, else each file it ends.

        A checker that changes directory first prints paths relative to where
        it went, so a trailing part of a path names that path. ⛔ Where it ends
        several, the caller places it nowhere: matching it to the baselined one
        would read a failure as a pass.
        """
        if os.path.isfile(os.path.join(self.root, named)):
            return [named]
        return [one for one in self.files() if one.endswith(os.sep + named)]


def _base_baseline(resolved: reader.Config, base: str) -> list[str]:
    """The baseline the configuration at `base` states, empty where it states none.

    A base with no configuration, no checker or no baseline states none, and
    the change in front of it is the seed. Raises `TypeCheckError` where the
    base could not be read, which is never read as a base stating no baseline.
    """
    where = os.path.abspath(resolved.skills_root)
    verified = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"],
        cwd=where, capture_output=True, text=True, check=False,
    )
    if verified.returncode != 0:
        raise TypeCheckError(
            f"the base {base!r} names no commit here, so whether the change adds a file to "
            f"the baseline is unread ({CITATION})."
        )
    shown = subprocess.run(
        ["git", "cat-file", "-e", f"{base}:./{reader.CONFIG_PATH}"],
        cwd=where, capture_output=True, text=True, check=False,
    )
    if shown.returncode != 0:
        return []
    text = subprocess.run(
        ["git", "show", f"{base}:./{reader.CONFIG_PATH}"],
        cwd=where, capture_output=True, text=True, check=False,
    )
    if text.returncode != 0:
        raise TypeCheckError(
            f"the configuration at {base!r} could not be read ({text.stderr.strip()}), so "
            f"whether the change adds a file to the baseline is unread ({CITATION})."
        )
    try:
        data = reader._load_yaml(text.stdout, f"{reader.CONFIG_PATH} at {base}")
    except reader.ConfigError as error:
        raise TypeCheckError(
            f"{error}; whether the change adds a file to the baseline is unread ({CITATION})."
        ) from None
    facet = reader.as_block(reader.as_block(data).get(reader.TYPE_CHECK_KEY))
    if facet.get("carrier") != reader.TYPE_CHECK_CHECKER:
        return []
    return _normalised(reader.as_list(facet.get("baseline")))


def _run_entries(
    resolved: reader.Config, root: str,
) -> tuple[list[reader.Value], list[str], list[str], list[str]]:
    """Run every checker entry at `root`, and read which files each one names.

    Returns each entry's reading, every file the red runs named (placed in the
    tree where a trailing part names one file), every name that ends several
    files, and a line per entry whose reading could not be taken.
    """
    ran: list[reader.Value] = []
    named: list[str] = []
    ambiguous: list[str] = []
    unread: list[str] = []
    tree = _Tree(root)
    for block in reader.as_blocks(resolved.get(reader.TYPE_CHECK_CHECKERS)):
        language = reader.as_text(block.get("language"))
        command = reader.as_text(block.get("command"))
        run_ = inventory.run_checker(command, root)
        placed: set[str] = set()
        for one in set(run_.named) if run_.started and run_.exit != 0 else set():
            places = tree.place(one)
            if len(places) == 1:
                placed.add(os.path.normpath(places[0]))
            elif len(places) > 1:
                if one not in ambiguous:
                    ambiguous.append(one)
            elif _file_shaped(one):
                # A path naming no file in the tree is still the file it names.
                placed.add(one)
        files = sorted(placed)
        if not run_.started:
            verdict = NOT_RUN
            unread.append(f"{language} ({NOT_RUN})")
        elif run_.exit == 0:
            verdict, files = GREEN, []
        elif not files and not ambiguous:
            # ⛔ A red run naming no file is never read as a run failing only
            # baselined files: which files it failed is unread.
            verdict = UNATTRIBUTED
            unread.append(f"{language} (red, and no error line names a file)")
        else:
            verdict = RED
        named.extend(one for one in files if one not in named)
        names: list[reader.Value] = list(files)
        ran.append({
            "language": language, "command": command, "verdict": verdict,
            "answered_by": LOCAL, "exit": run_.exit, "root": os.path.abspath(root),
            "named": names, "output": _tail(run_.output),
        })
    return ran, named, ambiguous, unread


def _seedable(root: str, base: str, entry: str) -> bool:
    """Whether `entry` is at the base and the change leaves it as it was there.

    ⛔ A seed names only what already failed: a file the change adds or edits
    could be failing because of the change, and seeding it would let a
    regression in under the baseline.
    """
    there = subprocess.run(["git", "cat-file", "-e", f"{base}:./{entry}"],
                           cwd=root, capture_output=True, check=False)
    if there.returncode != 0:
        return False
    same = subprocess.run(["git", "diff", "--quiet", base, "--", entry],
                          cwd=root, capture_output=True, check=False)
    return same.returncode == 0


def ratchet(resolved: reader.Config, root: str, base: str | None) -> reader.Block:
    """The check under a baseline: no file added, none kept that passes, none failing unnamed."""
    baseline = baseline_of(resolved)
    ran, named, ambiguous, unread = _run_entries(resolved, root)
    findings: list[str] = []

    unbaselined = [one for one in named if one not in baseline]
    unbaselined += [f"{one} (ends several files, so it is read as none of them)"
                    for one in ambiguous]
    if unbaselined:
        findings.append(
            "a file fails that the baseline does not name, and only the files failing "
            "today are baselined: " + ", ".join(unbaselined)
        )

    cleared: list[str] = []
    if not unread:
        paths = [path for block in reader.as_blocks(resolved.get(reader.TYPE_CHECK_CHECKERS))
                 for path in reader.as_texts(block.get("paths"))]
        for entry in baseline:
            if entry in named:
                continue
            cleared.append(
                entry if inventory.covers(paths, entry)
                else f"{entry} (no checker entry's paths cover it)"
            )
        if cleared:
            findings.append(
                "a baselined file no longer fails, so it comes off the baseline in this "
                "change: " + ", ".join(cleared)
            )

    added: list[str] = []
    base_reading: str
    if base is None:
        unread.append("the base (`--base` was not given, so whether the change adds a "
                      "file to the baseline is unread)")
        base_reading = "not named"
    else:
        try:
            before = _base_baseline(resolved, base)
        except TypeCheckError as error:
            unread.append(f"the base ({error})")
            base_reading = "unread"
        else:
            if before:
                added = [entry for entry in baseline if entry not in before]
                base_reading = f"{len(before)} file(s) baselined at {base}"
                if added:
                    findings.append(
                        "the change adds to the baseline, which only shrinks once seeded: "
                        + ", ".join(added)
                    )
            else:
                added = [entry for entry in baseline if not _seedable(root, base, entry)]
                base_reading = (
                    f"{base} states no baseline, so this change's baseline is the seed, and "
                    "it may name only files that are at the base and that it leaves unchanged"
                )
                if added:
                    findings.append(
                        "the seed names a file the change adds or edits, which could be "
                        "failing because of the change: " + ", ".join(added)
                    )

    if findings or unread:
        reason = (
            "⛔ The check is unanswered, so the change does not read as done: "
            + "; ".join([*findings, *(f"unread: {one}" for one in unread)])
            + f" ({CITATION})."
        )
    else:
        reason = (
            f"Every file the checkers fail is on the baseline of {len(baseline)}, every "
            "baselined file still fails, and the change adds none, so the check is answered."
        )
    unbaselined_out: list[reader.Value] = list(unbaselined)
    cleared_out: list[reader.Value] = list(cleared)
    added_out: list[reader.Value] = list(added)
    unread_out: list[reader.Value] = list(unread)
    return {
        "runs": True,
        "answered": not findings and not unread,
        "host": [],
        "ran": ran,
        "baseline": {
            "files": len(baseline),
            "base": base_reading,
            "unbaselined": unbaselined_out,
            "cleared": cleared_out,
            "added": added_out,
            "unread": unread_out,
        },
        "reason": reason,
    }


def seed(resolved: reader.Config, root: str) -> reader.Block:
    """The baseline the checkers' failures at `root` propose: every file a red run names."""
    if not os.path.isdir(root):
        raise TypeCheckError(f"{root!r} is not a directory; the checkers run at the tree ({CITATION}).")
    if resolved.get(reader.TYPE_CHECK_CARRIER) != reader.TYPE_CHECK_CHECKER:
        return {
            "runs": False, "proposed": [], "ran": [], "unread": [],
            "reason": (
                f"`{reader.TYPE_CHECK_CARRIER}` is not `{reader.TYPE_CHECK_CHECKER}`, so there "
                f"is no checker whose failures could seed a baseline ({CITATION})."
            ),
        }
    ran, named, ambiguous, unread = _run_entries(resolved, root)
    unread = [*unread, *(f"{one} (ends several files, so which one fails is unread)"
                         for one in ambiguous)]
    proposed: list[reader.Value] = list(sorted(named))
    unread_out: list[reader.Value] = list(unread)
    if unread:
        reason = (
            "⛔ No baseline is proposed: " + "; ".join(unread) + ". A seed missing a file a "
            f"checker could not attribute would fail the first change that reads it ({CITATION})."
        )
    elif named:
        reason = (
            f"{len(named)} file(s) fail today. Stated as `{reader.TYPE_CHECK_BASELINE}`, they "
            "may keep failing, and nothing else may start to."
        )
    else:
        reason = "Nothing fails today, so no baseline is wanted and none is proposed."
    return {
        "runs": True,
        "proposed": proposed if not unread else [],
        "ran": ran,
        "unread": unread_out,
        "reason": reason,
    }


def burn_down(resolved: reader.Config) -> reader.Block:
    """The stated baseline grouped by directory, one proposed item per group.

    ⛔ Nothing is filed here: what comes back is what the person is offered, and
    filing is the filing role's, on their go.
    """
    baseline = baseline_of(resolved)
    groups: dict[str, list[str]] = {}
    for entry in baseline:
        groups.setdefault(os.path.dirname(entry) or ".", []).append(entry)
    items: list[reader.Value] = []
    for directory in sorted(groups):
        files: list[reader.Value] = list(groups[directory])
        items.append({
            "group": directory,
            "files": files,
            "title": (
                f"The scripts under {directory} fail the static type check, so they stand on "
                "its baseline"
            ),
            "acceptance": [
                f"Every file listed passes `{reader.TYPE_CHECK_CHECKERS}`'s command for its "
                "language, unchanged in what it does.",
                f"Each one is removed from `{reader.TYPE_CHECK_BASELINE}` in the same change.",
                f"Where the change empties the baseline, `{reader.TYPE_CHECK_BASELINE}` is "
                "removed with it.",
            ],
        })
    return {
        "baseline": len(baseline),
        "items": items,
        "reason": (
            f"{len(baseline)} baselined file(s) in {len(items)} group(s), by directory. "
            "⛔ Nothing is filed without the person's go."
            if baseline else
            f"`{reader.TYPE_CHECK_BASELINE}` is not stated, so there is nothing to burn down "
            f"({CITATION})."
        ),
    }


# --- the run ----------------------------------------------------------------


def _tail(text: str) -> str:
    return "\n".join(text.rstrip().splitlines()[-TAIL_LINES:])


def run(resolved: reader.Config, root: str, base: str | None = None) -> reader.Block:
    """Run every local entry at `root`, and answer the check out of their verdicts.

    Under a baseline, the ratchet answers instead, read against `base`.
    """
    if not os.path.isdir(root):
        raise TypeCheckError(f"{root!r} is not a directory; the checkers run at the tree ({CITATION}).")
    decided = decide(resolved)
    if not decided["runs"]:
        return {"answered": False, "ran": [], "reason": decided["reason"], "runs": False}
    if baseline_of(resolved):
        return ratchet(resolved, root, base)
    ran: list[reader.Value] = []
    unanswered: list[str] = []
    hosted: list[reader.Value] = []
    for entry in reader.as_list(decided["entries"]):
        block = reader.as_block(entry)
        language = reader.as_text(block.get("language"))
        command = reader.as_text(block.get("command"))
        if block.get("answered_by") == HOST:
            hosted.append(block.get("check"))
            ran.append({
                "language": language, "command": command, "verdict": None,
                "answered_by": HOST, "workflow": block.get("workflow"),
                "check": block.get("check"),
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
            "No checker run here is red, and the check is not answered yet: each check "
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
    parser.add_argument("command", nargs="?", choices=("decide", "run", "seed", "burn-down"))
    parser.add_argument("--root", help="the tree the checkers run at")
    parser.add_argument("--base", help="the ref the change merges into, whose configuration "
                        "states the baseline the change is held against")
    parser.add_argument("--skills-root", default=".", help="where the configuration is read")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    self_testing: object = getattr(args, "self_test", False)
    if self_testing:
        return self_test()
    command = _arg(args, "command")
    if command is None:
        parser.error("name `decide`, `run`, `seed` or `burn-down`, or pass --self-test")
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
    if command == "burn-down":
        answer = burn_down(resolved)
        print(json.dumps(answer, indent=2, ensure_ascii=False))
        return 0 if reader.as_list(answer.get("items")) else 3
    root = _arg(args, "root")
    if root is None:
        parser.error(f"`{command}` takes --root, the tree the checkers run at")
    try:
        if command == "seed":
            seeded = seed(resolved, root)
            print(json.dumps(seeded, indent=2, ensure_ascii=False))
            if seeded.get("runs") is False:
                return 3
            return 1 if reader.as_list(seeded.get("unread")) else 0
        answer = run(resolved, root, _arg(args, "base"))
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


EXAMPLE = os.path.join(HERE, "..", "config", "examples", "github-issues.yaml")


def _resolved(block: str | None, mirrored: str | None = None) -> reader.Config:
    """The first example, with § 54's block and its done check as given."""
    return reader.load_text(_text(block, mirrored), os.path.dirname(EXAMPLE), check_paths=False)


def _text(block: str | None, mirrored: str | None = None) -> str:
    """The first example's text, with § 54's block and its done check as given."""
    with open(EXAMPLE, encoding="utf-8") as handle:
        text = handle.read()
    text = re.sub(rf"(?m)^{reader.TYPE_CHECK_KEY}:\n(?:(?:  .*)?\n)*?(?=\S)", "", text)
    # The done check goes with the checker: § 54 refuses either without the other.
    if block is None or f"carrier: {reader.TYPE_CHECK_CHECKER}" not in block:
        text = re.sub(r"(?m)^  - \{ check: type_check,.*\n", "", text)
    if block is not None:
        text += "\n" + block
    if mirrored is not None:
        text = text.replace("  checks:\n", "  checks:\n" + mirrored, 1)
    return text


def _checker(command: str, baseline: list[str] | None = None) -> str:
    return (
        "type_check:\n  carrier: checker\n  checkers:\n    - language: python\n"
        f"      command: {json.dumps(command)}\n      paths: [\"scripts\"]\n"
        + (f"  baseline: {json.dumps(baseline)}\n" if baseline else "")
    )


def _git(tree: str, *words: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=suite", "-c", "user.email=suite",
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *words],
        cwd=tree, check=True, capture_output=True,
    )


def _committed(tree: str, text: str | None) -> None:
    """Commit `text` as the tree's configuration, or a tree with none, as the base."""
    path = os.path.join(tree, reader.CONFIG_PATH)
    if text is None:
        if os.path.exists(path):
            os.remove(path)
    else:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
    _git(tree, "add", "-A")
    _git(tree, "commit", "--allow-empty", "-q", "-m", "a planted base")


def _baseline_suite(check_that: Callable[[str, bool, str], None]) -> None:
    """The ratchet, the seed and the burn-down, each against a planted base."""
    print("\nUnder a baseline, the ratchet:")
    with tempfile.TemporaryDirectory() as tree:
        _git(tree, "init", "-q")
        for relative, text in (
            ("checker.py", inventory.PLANTED_CHECKER),
            ("silent.py", inventory.SILENT_CHECKER),
            ("scripts/bad.py", "def one() -> int:\n    return 1\nA_TYPE_ERROR = 1\n"),
            ("scripts/also.py", "def one() -> int:\n    return 1\nA_TYPE_ERROR = 1\n"),
            ("scripts/good.py", "def one() -> int:\n    return 1\n"),
            ("scripts/hooks/late.py", "def one() -> int:\n    return 1\nA_TYPE_ERROR = 1\n"),
        ):
            path = os.path.join(tree, relative)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        command = f"{sys.executable} checker.py scripts"
        failing = ["scripts/also.py", "scripts/bad.py", "scripts/hooks/late.py"]
        held = _text(_checker(command, failing))
        _committed(tree, held)

        def at_head(block: str) -> reader.Config:
            return reader.load_text(_text(block), tree, check_paths=False)

        def said(answer: reader.Block) -> str:
            return json.dumps(answer.get("baseline"))

        steady = run(at_head(_checker(command, failing)), tree, "HEAD")
        check_that("every failing file baselined and none added answers the check",
                   steady["answered"] is True, said(steady))

        seeded = seed(at_head(_checker(command)), tree)
        check_that("the seed proposes exactly the files the checker's red run names",
                   reader.as_list(seeded["proposed"]) == failing, f"{seeded}")

        _committed(tree, _text(_checker(command, ["scripts/bad.py", "scripts/hooks/late.py"])))
        grown = run(at_head(_checker(command, failing)), tree, "HEAD")
        check_that("⛔ a change that adds a file to the baseline leaves the check unanswered",
                   grown["answered"] is False
                   and reader.as_block(grown["baseline"]).get("added") == ["scripts/also.py"],
                   said(grown))
        _committed(tree, held)

        with open(os.path.join(tree, "scripts", "bad.py"), "w", encoding="utf-8") as handle:
            handle.write("def one() -> int:\n    return 1\n")
        kept = run(at_head(_checker(command, failing)), tree, "HEAD")
        check_that("⛔ a baselined file that passes and stays on the baseline leaves it unanswered",
                   kept["answered"] is False
                   and reader.as_block(kept["baseline"]).get("cleared") == ["scripts/bad.py"],
                   said(kept))
        shrunk = run(at_head(_checker(command, ["scripts/also.py", "scripts/hooks/late.py"])),
                     tree, "HEAD")
        check_that("and taking it off the baseline in the same change answers it",
                   shrunk["answered"] is True, said(shrunk))
        with open(os.path.join(tree, "scripts", "bad.py"), "w", encoding="utf-8") as handle:
            handle.write("def one() -> int:\n    return 1\nA_TYPE_ERROR = 1\n")

        with open(os.path.join(tree, "scripts", "new.py"), "w", encoding="utf-8") as handle:
            handle.write("A_TYPE_ERROR = 1\n")
        fresh = run(at_head(_checker(command, failing)), tree, "HEAD")
        check_that("⛔ a new failing script the baseline does not name leaves it unanswered",
                   fresh["answered"] is False
                   and reader.as_block(fresh["baseline"]).get("unbaselined") == ["scripts/new.py"],
                   said(fresh))
        os.remove(os.path.join(tree, "scripts", "new.py"))

        print("\nThe base, and the seed it allows:")
        _committed(tree, _text("type_check:\n  carrier: none\n  absent_reason: \"untyped\"\n"))
        turned = run(at_head(_checker(command, failing)), tree, "HEAD")
        check_that("a base holding the code to no checker makes this change's baseline the seed",
                   turned["answered"] is True, said(turned))
        _committed(tree, None)
        adopted = run(at_head(_checker(command, failing)), tree, "HEAD")
        check_that("and so does a base with no configuration at all",
                   adopted["answered"] is True, said(adopted))
        _committed(tree, held)
        unnamed = run(at_head(_checker(command, failing)), tree, None)
        check_that("⛔ no base named leaves the check unanswered, never read as nothing added",
                   unnamed["answered"] is False
                   and "--base" in json.dumps(reader.as_block(unnamed["baseline"]).get("unread")),
                   said(unnamed))
        nowhere = run(at_head(_checker(command, failing)), tree, "a-ref-nobody-made")
        check_that("⛔ a base that names no commit leaves it unanswered",
                   nowhere["answered"] is False
                   and "names no commit" in json.dumps(nowhere["baseline"]), said(nowhere))

        print("\nWhat the ratchet cannot read:")
        silent = run(at_head(_checker(f"{sys.executable} silent.py", failing)), tree, "HEAD")
        check_that("⛔ a red run naming no file is unread, never a run failing only the baseline",
                   silent["answered"] is False
                   and [reader.as_block(one).get("verdict") for one in reader.as_list(silent["ran"])]
                   == [UNATTRIBUTED], f"{silent}")
        missing = run(at_head(_checker("a-checker-nobody-installed scripts", failing)),
                      tree, "HEAD")
        check_that("⛔ a checker that could not start is unanswered, and clears no baselined file",
                   missing["answered"] is False
                   and [reader.as_block(one).get("verdict")
                        for one in reader.as_list(missing["ran"])] == [NOT_RUN]
                   and reader.as_block(missing["baseline"]).get("cleared") == [], said(missing))
        unseeded = seed(at_head(_checker(f"{sys.executable} silent.py")), tree)
        check_that("⛔ a seed whose red run names no file proposes nothing",
                   reader.as_list(unseeded["proposed"]) == []
                   and reader.as_list(unseeded["unread"]) != [], f"{unseeded}")

        print("\nAn entry a host run mirrors, under a baseline:")
        hosted_command = "python3 tools/a_planted_gate.py"
        entry = (
            "    - workflow: \"A planted gate\"\n"
            f"      mirrors: \"{hosted_command}\"\n"
            "      triggers: [\"pull_request -> *\"]\n"
        )
        try:
            reader.load_text(_text(_checker(hosted_command, failing), mirrored=entry),
                             tree, check_paths=False)
        except reader.ConfigError as error:
            check_that("⛔ is refused on the baseline: that run's one exit stays red, and the "
                       "gate would read it red on every change",
                       error.key == reader.TYPE_CHECK_BASELINE, str(error))
        else:
            check_that("⛔ is refused on the baseline", False, "it loaded")

        print("\nWhere an error line's path names a file:")
        _committed(tree, held)
        for relative, text in (("tools/bad.py", "x = 1\n"), ("deploy", "x = 1\n"),
                               ("twice.py", "import sys\nprint('bad.py:1: error: a')\n"
                                            "print('bad.py:1: error: b')\nsys.exit(1)\n"),
                               ("bare.py", "import sys\nprint('deploy:3: error: a')\n"
                                           "sys.exit(1)\n")):
            path = os.path.join(tree, relative)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        _git(tree, "add", "-A")
        _git(tree, "commit", "-q", "-m", "planted names")

        def run_with(command_: str, baseline: list[str], paths: str) -> reader.Block:
            text = _text(_checker(command_, baseline)).replace(
                'paths: ["scripts"]', f"paths: {paths}")
            _committed(tree, text)
            return run(reader.load_text(text, tree, check_paths=False), tree, "HEAD")

        masked = run_with(f"cd scripts && {sys.executable} ../twice.py", ["scripts/bad.py"],
                          '["scripts", "tools"]')
        check_that("⛔ a name ending two files is placed on neither, so a failing file sharing "
                   "a baselined one's name is never read as baselined",
                   masked["answered"] is False
                   and "ends several files" in json.dumps(masked["baseline"]), said(masked))
        bare = run_with(f"{sys.executable} bare.py", ["deploy"], '["."]')
        check_that("an extensionless script at the root, named bare, is read as itself",
                   bare["answered"] is True, said(bare))
        os.remove(os.path.join(tree, "tools", "bad.py"))
        os.remove(os.path.join(tree, "deploy"))
        _committed(tree, held)

        print("\nThe seed, against a base that already holds a checker:")
        _committed(tree, _text(_checker(command)))
        late = run(at_head(_checker(command, failing)), tree, "HEAD")
        check_that("a base stating a checker and no baseline makes this change's baseline the "
                   "seed", late["answered"] is True, said(late))
        with open(os.path.join(tree, "scripts", "also.py"), "a", encoding="utf-8") as handle:
            handle.write("# edited by the change\n")
        edited = run(at_head(_checker(command, failing)), tree, "HEAD")
        check_that("⛔ a seed naming a file the change edits is read as an addition",
                   edited["answered"] is False
                   and reader.as_block(edited["baseline"]).get("added") == ["scripts/also.py"],
                   said(edited))
        _git(tree, "checkout", "--", "scripts/also.py")
        with open(os.path.join(tree, "scripts", "brand_new.py"), "w", encoding="utf-8") as handle:
            handle.write("A_TYPE_ERROR = 1\n")
        newly = run(at_head(_checker(command, [*failing, "scripts/brand_new.py"])), tree, "HEAD")
        check_that("⛔ and so is a seed naming a file the change adds",
                   newly["answered"] is False
                   and reader.as_block(newly["baseline"]).get("added") == ["scripts/brand_new.py"],
                   said(newly))
        os.remove(os.path.join(tree, "scripts", "brand_new.py"))
        opted_out = seed(at_head("type_check:\n  carrier: none\n  absent_reason: \"x\"\n"), tree)
        check_that("a seed asked of a project stating no checker runs nothing",
                   opted_out["runs"] is False and reader.as_list(opted_out["proposed"]) == [],
                   f"{opted_out}")

        print("\nThe burn-down:")
        offered = burn_down(at_head(_checker(command, failing)))
        groups = [(reader.as_block(one).get("group"), reader.as_block(one).get("files"))
                  for one in reader.as_list(offered["items"])]
        check_that("one proposed item per directory of baselined files",
                   groups == [("scripts", ["scripts/also.py", "scripts/bad.py"]),
                              ("scripts/hooks", ["scripts/hooks/late.py"])], f"{groups}")
        none = burn_down(at_head(_checker(command)))
        check_that("and none where no baseline is stated",
                   reader.as_list(none["items"]) == [], f"{none}")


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
            nightly = (f"    - workflow: \"Nightly\"\n      mirrors: \"{hosted_command}\"\n"
                       "      triggers: \"push -> main\"\n")
            by_job = ("    - workflow: \"Several jobs\"\n      triggers: \"pull_request -> *\"\n"
                      f"      jobs: [{{job: \"types\", mirrors: \"{hosted_command}\"}}]\n")
            of_two = reader.as_block(reader.as_list(decide(_resolved(
                _checker(hosted_command), mirrored=nightly + by_job))["entries"])[0])
            check_that("of two workflows running it, the one a change starts answers, by its job",
                       (of_two["workflow"], of_two.get("job")) == ("Several jobs", "types"), f"{of_two}")
            ran = run(hosted, tree)
            check_that("and is never run a second time here",
                       [reader.as_block(one).get("verdict") for one in reader.as_list(ran["ran"])]
                       == [None], f"{ran}")
            check_that("⛔ and the check is not answered until that run is read",
                       ran["answered"] is False
                       and reader.as_list(ran["host"]) == ["A planted gate"], f"{ran}")

        shared = _resolved(_checker(hosted_command), mirrored=(
            "    - workflow: \"A planted group\"\n"
            "      jobs:\n"
            "        - job: a-job\n"
            "          step: \"A planted gate\"\n"
            f"          mirrors: \"{hosted_command}\"\n"
            "        - job: a-job\n"
            "          step: \"Another gate\"\n"
            "          mirrors: \"python3 tools/another.py\"\n"
            "      triggers: [\"pull_request -> *\"]\n"))
        in_a_group = run(shared, tree)
        check_that("a checker that is a step of a shared job is answered by its own check",
                   [(one.get("workflow"), one.get("check"))
                    for one in reader.as_blocks(in_a_group["ran"])]
                   == [("A planted group", "A planted gate")]
                   and in_a_group["host"] == ["A planted gate"], f"{in_a_group}")

        try:
            run(held, os.path.join(tree, "not-there"))
        except TypeCheckError:
            check_that("a tree that is not there is refused", True)
        else:
            check_that("a tree that is not there is refused", False, "it ran")

    _baseline_suite(check_that)

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
