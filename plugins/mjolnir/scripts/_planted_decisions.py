from __future__ import annotations

import dataclasses
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
READS_THE_BASE, WATCHES, ASKS_THE_HOST, READS_A_RUN = (
    "_base_conflict_suite.py", "_conflict_watch_suite.py", "runs/_github_suite.py",
    "host_checks.py")
SUITES = (READS_THE_BASE, WATCHES, ASKS_THE_HOST, READS_A_RUN)
BOUND = 100.0


@dataclasses.dataclass(frozen=True)
class Decision:
    name: str
    file: str
    stands: str
    removed: str
    suite: str


DECISIONS = (
    Decision("a branch that has landed is not in conflict", "_base_conflict.py",
             "if files and _landed(", "if files and not files and _landed(", READS_THE_BASE),
    Decision("a merge in progress holds the reading back", "_base_conflict.py",
             "            if begun:\n", "            if begun and not begun:\n", READS_THE_BASE),
    Decision("uncommitted work is read as well", "_base_conflict.py",
             "scratch, budget) if with_the_tree else head", "scratch, budget) if False else head",
             READS_THE_BASE),
    Decision("a base that could not be read is said to be unread", "_base_conflict.py",
             "return Reading(UNREAD, str(error), branch, base, onto, head)",
             "return Reading(CLEAN, str(error), branch, base, onto, head)", READS_THE_BASE),
    Decision("a conflict ends the work", "_base_conflict.py",
             "                if one.conflicting and not over.is_set():",
             "                if False:", READS_THE_BASE),
    Decision("a critic is stopped", "conflict_watch.py",
             'STOPPED = ("mjolnir:critic", ', "STOPPED = (", WATCHES),
    Decision("a web reader goes on", "conflict_watch.py",
             'GOES_ON = ("mjolnir:web-reader", ', "GOES_ON = (", WATCHES),
    Decision("the merge waits for an agent that writes", "conflict_watch.py",
             "        if agents.wait:\n            return _deny(",
             "        if False:\n            return _deny(", WATCHES),
    Decision("the merge waits until a critic is stopped", "conflict_watch.py",
             "if agents.stop and reads(tree, HOOK_SECONDS).conflicting:", "if False:", WATCHES),
    Decision("no agent that writes is started in a conflict", "conflict_watch.py",
             "if reading is not None and reading.conflicting:",
             "if reading is not None and not reading.conflicting:", WATCHES),
    Decision("one conflict is told once", "conflict_watch.py",
             "        if _key(reading) in told:\n", "        if False:\n", WATCHES),
    Decision("an idle session has the host's runs cancelled first", "conflict_watch.py",
             'cancelling = cancels(tree, commit, session) if commit else ""', 'cancelling = ""',
             WATCHES),
    Decision("a newer watch takes over from an older one", "conflict_watch.py",
             ' and _kept(path).get("watch") == newest:', ":", WATCHES),
    Decision("a branch in no conflict has nothing cancelled", "runs/github.py",
             "    if not reading.conflicting:\n        raise ", "    if False:\n        raise ",
             ASKS_THE_HOST),
    Decision("a branch another session holds has nothing cancelled", "runs/github.py",
             "    if not place.ours:\n", "    if False:\n", ASKS_THE_HOST),
    Decision("a deploy is never cancelled", "runs/github.py",
             "for one in bound.defined_runs()} - deploys", "for one in bound.defined_runs()}",
             ASKS_THE_HOST),
    Decision("the runs of the fix are never cancelled", "runs/github.py",
             "            if at != sha and not CARRIES(place.tree, at, sha):\n",
             "            if False:\n", ASKS_THE_HOST),
    Decision("a run that was stopped has not failed", "host_checks.py",
             "    if stopped and not passed:\n", "    if False:\n", READS_A_RUN),
)


def _compiled(_directory: str, _names: list[str]) -> set[str]:
    return {"__pycache__"}


def _planted(scratch: str, name: str) -> Path:
    root = Path(scratch, name).resolve()
    plugin = root / "plugins" / "mjolnir"
    plugin.mkdir(parents=True)
    for source, into, left_out in ((ROOT, root, "plugins"), (HERE.parent, plugin, HERE.name)):
        for one in source.iterdir():
            if one.name not in (left_out, ".git"):
                os.symlink(one, into / one.name)
    shutil.copytree(HERE, plugin / HERE.name, ignore=_compiled)
    return plugin / HERE.name


def _run(scripts: Path, suite: str) -> tuple[int | None, str]:
    try:
        done = subprocess.run([sys.executable, str(scripts / suite), "--self-test"],
                              capture_output=True, text=True, timeout=BOUND, check=False)
    except subprocess.TimeoutExpired:
        return None, "the suite did not end"
    return done.returncode, done.stdout + done.stderr


def as_it_stands(scratch: str, suite: str) -> tuple[int | None, str]:
    return _run(_planted(scratch, f"whole-{Path(suite).stem}"), suite)


def without(scratch: str, decision: Decision) -> tuple[int | None, str]:
    scripts = _planted(scratch, f"without-{DECISIONS.index(decision)}")
    at = scripts / decision.file
    text = at.read_text(encoding="utf-8")
    if text.count(decision.stands) != 1:
        raise AssertionError(f"{decision.file} holds {text.count(decision.stands)} of the text "
                             f"that decides that {decision.name}")
    at.write_text(text.replace(decision.stands, decision.removed), encoding="utf-8")
    return _run(scripts, decision.suite)
