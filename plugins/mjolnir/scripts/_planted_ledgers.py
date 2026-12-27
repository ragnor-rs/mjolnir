from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402
import ledger  # noqa: E402
from ties import END_TO_END, FORMAT, HERE_RUN, PASSING, RAN_ON, scenario_path  # noqa: E402

NAMED_SCRIPT = """\
shift
if [ $# -eq 0 ]; then echo "executed 3"; exit 0; fi
n=$#
case "$*" in *empty*) echo "executed 0"; exit 0;; esac
echo "executed $n"
case "$*" in *broken*) exit 1;; esac
exit 0
"""

E2E_REGISTER = """\
# Scenarios

| Scenario | Covers |
|---|---|
| `e2e/test_flow.py::test_sign_in` | `app` |
| `e2e/test_whole.py` | `app` |

## Uncovered

Nothing yet.
"""


def _git(root: str, *args: str) -> None:
    subprocess.run(["git", "-C", root, *args], capture_output=True, check=True)


def _write(root: str, relative: str, text: str) -> None:
    full = os.path.join(root, relative)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as handle:
        handle.write(text)


def _a_repository(where: str) -> str:
    root = os.path.join(where, "repo")
    os.makedirs(root)
    for git_args in (("init", "-q", "-b", "main"), ("config", "user.email", "the-suite"),
                     ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false")):
        _git(root, *git_args)
    _write(root, "app/core.py", "VALUE = 1\n")
    _write(root, "tests/test_core.py", "def test_value():\n    pass\n\n\n"
                                       "def test_broken():\n    pass\n\n\n"
                                       "def test_empty():\n    pass\n")
    _write(root, "e2e/test_flow.py", "def test_sign_in():\n    pass\n\n\n"
                                     "def test_sign_out():\n    pass\n")
    _write(root, "e2e/test_whole.py", "def test_all():\n    pass\n")
    _write(root, "docs/e2e.md", E2E_REGISTER)
    _write(root, "named.sh", NAMED_SCRIPT)
    _write(root, "VERSION", "0.9.0\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "checkout", "-q", "-b", "feature")
    return root


def _drop_block(text: str, key: str) -> str:
    """The configuration's text with one top-level key and everything under it taken out."""
    out: list[str] = []
    skipping = False
    for line in text.splitlines(keepends=True):
        if line.startswith(f"{key}:"):
            skipping = True
            continue
        if skipping and line.strip() and not line.startswith((" ", "#")):
            skipping = False
        if not skipping:
            out.append(line)
    return "".join(out)


def _a_project(where: str, code_root: str, store: str, register_carried: bool,
               e2e_needs: str, name: str = "project") -> str:
    """A skills root whose configuration states a unit and an end-to-end suite, each `named`."""
    example = os.path.join(HERE, "..", "config", "examples", "none.yaml")
    with open(example, encoding="utf-8") as handle:
        text = handle.read()
    for key in ("context", "roots", "checks_local", "test_tiers", "e2e_register"):
        text = _drop_block(text, key)
    register_text = (
        "e2e_register:\n  carrier: file\n  suite: e2e\n  cases: \"*.py\"\n"
        "  register: docs/e2e.md\n  heading: Scenarios\n  exemptions: Uncovered\n"
        "  judged: [app]\n  covers: Covers\n"
        if register_carried else
        "e2e_register:\n  carrier: none\n  absent_reason: planted\n")
    text += (
        f"\nroots:\n  code: {json.dumps(code_root)}\n"
        f"context:\n  artifacts:\n    carrier: file\n    dir: {json.dumps(store)}\n"
        "checks_local:\n"
        "  - command: \"sh named.sh unit\"\n    proves: the unit cases pass\n"
        "  - command: \"sh named.sh e2e\"\n    proves: the scenarios pass\n"
        "test_tiers:\n  carrier: list\n  tiers:\n"
        "    - tier: unit\n      needs: []\n      started: automatic\n"
        "      selects: every case under tests\n      command: \"sh named.sh unit\"\n"
        "      named:\n        cases: \"tests/*.py\"\n        command: \"sh named.sh unit\"\n"
        f"    - tier: end_to_end\n      needs: [deploy]\n      started: automatic\n"
        "      selects: the register's rows\n      command: \"sh named.sh e2e\"\n"
        "      named:\n        cases: \"e2e/*.py\"\n        command: \"sh named.sh e2e\"\n"
        + register_text)
    if e2e_needs:
        text = text.replace("needs: [deploy]", f"needs: [{e2e_needs}]")
        text = text.replace("      selects: the register's rows\n",
                            "      stood_up_by: run\n      selects: the register's rows\n"
                            "      establish:\n        dependency: \"true\"\n")
        text = text.replace("tier: end_to_end", "tier: integration")
    project = os.path.join(where, name)
    os.makedirs(os.path.join(project, ".claude"), exist_ok=True)
    with open(os.path.join(project, ".claude", "mjolnir.yaml"), "w", encoding="utf-8") as handle:
        handle.write(text)
    return project


def _with_a_target(project: str, serves: str, at_release: str = "",
                   establish: bool = True) -> str:
    path = os.path.join(project, ".claude", "mjolnir.yaml")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    for key in ("deploy", "verify"):
        text = _drop_block(text, key)
    text = text.replace("test_tiers:\n  carrier: list\n",
                        f"test_tiers:\n  carrier: list\n{at_release}", 1)
    if establish:
        text = text.replace(
            "      selects: the register's rows\n",
            "      selects: the register's rows\n      establish:\n        deploy: here\n")
    text += (
        "\ndeploy:\n  - name: here\n    not_live: true\n    invoke: command\n"
        "    command: \"true\"\n    requires_role: none\n    advances: none\n"
        "    batch: none\n    grouping: none\n    publishes: false\n"
        f"verify:\n  carrier: list\n  identity:\n    here: {json.dumps(serves)}\n"
        f"  baseline:\n    ref: main\n    harness: {json.dumps(project)}\n"
        "  breakpoints: [640]\n")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return project


def _a_scenario_run(resolved: reader.Config, root: str, tests: list[str],
                    **over: reader.Value) -> reader.Block:
    now = ledger.binding(root, ledger.config_digest(resolved))
    taken: reader.Block = {
        "suite": 1, "tier": END_TO_END, "tests": [*tests], "command": "sh named.sh e2e", **now,
        "status": 0, "executed": len(tests), "skipped": [], "output": "", "state": PASSING,
        "taken": "2099-01-01T00:00:00Z", "where": HERE_RUN,
        RAN_ON: {"copy": {"tree": os.path.realpath(root), "head": now["head"]}}}
    taken.update(over)
    return taken


def _keep_scenario_runs(resolved: reader.Config, root: str, item: str,
                        *runs: reader.Block) -> None:
    path = scenario_path(resolved, root, item)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    kept: reader.Block = {"format": FORMAT, "item": item, "runs": [*runs], "refused": []}
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(kept, handle)


def _scratch_repository(where: str) -> str:
    root = os.path.join(where, "repo")
    os.makedirs(root)
    for args in (("init", "-q"), ("config", "user.email", "the-suite"),
                 ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false")):
        _git(root, *args)
    with open(os.path.join(root, "a.txt"), "w", encoding="utf-8") as handle:
        handle.write("one\n")
    _git(root, "add", "a.txt")
    _git(root, "commit", "-q", "-m", "one")
    return root


def _scratch_project(where: str, code_root: str, store: str | None) -> str:
    """A skills root holding a configuration whose code root is `code_root` and store `store`.

    A `store` of None states no directory, so the save store is the default (§ 11).
    """
    example = os.path.join(HERE, "..", "config", "examples", "none.yaml")
    with open(example, encoding="utf-8") as handle:
        text = handle.read()
    text = re.sub(r"(?m)^context:\n(?:  .*\n)*", "", text)
    text = re.sub(r"(?m)^roots:\n(?:  .*\n)*", "", text)
    text += (f"\nroots:\n  code: {json.dumps(code_root)}\n"
             "context:\n  artifacts:\n    carrier: file\n")
    if store is not None:
        text += f"    dir: {json.dumps(store)}\n"
    project = os.path.join(where, "project")
    os.makedirs(os.path.join(project, ".claude"))
    with open(os.path.join(project, ".claude", "mjolnir.yaml"), "w", encoding="utf-8") as handle:
        handle.write(text)
    return project
