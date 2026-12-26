#!/usr/bin/env python3
"""Hold this repository's scripts to importing one another in one direction, and never a test file.

An import is read wherever it stands: at the top of a file, inside a function, under
`TYPE_CHECKING` or in the `__main__` block. Red are:

  * a file in an import loop that is not listed here, and a listed file that is in none;
  * a script importing a test file that is not listed here, and a listed one that imports none;
  * an import by a computed name outside the files listed here;
  * a script the plugin ships importing one it does not, outside the files listed here.

What it cannot hold is stated in docs/single-source-of-truth.md, under *The scripts import one
another in one direction*.

Usage:
    check_imports.py              hold the tree
    check_imports.py --self-test  assert every rule reddens on its planted violation, then hold
                                  the tree
"""

from __future__ import annotations

import os
import sys
import tempfile
from typing import Dict, FrozenSet, List, NamedTuple, Set

import affected_tests

SHIPPED = "plugins/mjolnir/"
S = affected_tests.SCRIPTS

LOOPED = frozenset(f"{S}/{name}.py" for name in (
    "_announce_suite", "_close_out_suite", "_covers_suite", "_day_log_suite", "_frozen_suite",
    "_hand_back_store", "_leads_suite", "_performance_suite", "_product_documents_suite",
    "_proof_suite", "_release_runs_suite", "_retro_readings", "_retro_suite", "_scenarios_suite",
    "_test_plan_suite", "adapter_suites", "adapters/_comments", "adapters/_github_issues_suite",
    "adapters/_github_projects_suite", "adapters/_jira_suite", "adapters/_policy",
    "adapters/_trello_suite", "adapters/github_issues", "adapters/github_projects",
    "adapters/jira", "adapters/trello", "announce", "approach", "boundary", "built",
    "check_e2e_register", "check_reply_defers_nothing", "claim", "close_out", "corrections",
    "covers", "critic", "day_log", "destinations/_file_suite", "destinations/_google_sheet_suite",
    "destinations/file", "destinations/google_sheet", "documents", "enforce", "entering",
    "figures", "found_work", "frozen", "handback", "held", "holder", "land", "leads", "ledger",
    "levels", "load", "local_checks", "local_tests", "merge_offer", "merge_policy", "milestone",
    "named_work", "needs", "open_change", "orchestrate", "performance", "plan_first", "port",
    "practices", "product_documents", "proof", "prune", "qa", "qa_batch", "release",
    "release_branch", "release_runs", "release_suites", "research", "rules_files",
    "runs/_github_suite", "runs/github", "save", "scenarios", "session_figures", "stop_log",
    "test_plan", "ties", "try_it", "verify", "window",
))

IMPORT_A_TEST_FILE = frozenset(f"{S}/{name}.py" for name in (
    "adapters/github_issues", "adapters/github_projects", "adapters/jira", "adapters/trello",
    "announce", "close_out", "covers", "day_log", "destinations/file",
    "destinations/google_sheet", "leads", "merge_offer", "merge_policy", "open_change",
    "performance", "product_documents", "qa", "release", "release_runs", "research", "retro",
    "runs/github", "scenarios",
))

COMPUTE_A_NAME = frozenset({
    f"{S}/_leads_suite.py",
    f"{S}/_retro_suite.py",
    f"{S}/port.py",
})

REACH_WHAT_IS_NOT_SHIPPED = frozenset({f"{S}/configure.py", f"{S}/surface.py"})


class Listed(NamedTuple):
    looped: FrozenSet[str]
    import_a_test_file: FrozenSet[str]
    compute_a_name: FrozenSet[str]
    reach_what_is_not_shipped: FrozenSet[str]


class Reading(NamedTuple):
    edges: Dict[str, Dict[str, int]]
    computed: Dict[str, List[int]]


LISTED = Listed(LOOPED, IMPORT_A_TEST_FILE, COMPUTE_A_NAME, REACH_WHAT_IS_NOT_SHIPPED)


def read(root: str, packages: List[str]) -> Reading:
    scripts = affected_tests.scripts_under(root)
    named: Dict[str, List[str]] = {}
    for script in scripts:
        named.setdefault(affected_tests.name_of(script, packages), []).append(script)
    edges: Dict[str, Dict[str, int]] = {}
    computed: Dict[str, List[int]] = {}
    for script in scripts:
        found = affected_tests.imports_in(affected_tests.source_of(script, root),
                                          affected_tests.package_of(script, packages))
        edges[script] = {}
        for name, line in found.named.items():
            for target in named.get(name, []):
                if target != script:
                    edges[script].setdefault(target, line)
        if found.computed:
            computed[script] = found.computed
    return Reading(edges, computed)


def reachable(start: str, edges: Dict[str, Dict[str, int]]) -> Set[str]:
    seen: Set[str] = set()
    waiting = list(edges[start])
    while waiting:
        at = waiting.pop()
        if at not in seen:
            seen.add(at)
            waiting += edges[at]
    return seen


def loops(edges: Dict[str, Dict[str, int]]) -> List[List[str]]:
    beyond = {script: reachable(script, edges) for script in edges}
    found = {tuple(sorted(other for other in beyond[script] if script in beyond[other]))
             for script in edges if script in beyond[script]}
    return [list(one) for one in sorted(found, key=len, reverse=True)]


def is_test_file(script: str) -> bool:
    return bool(affected_tests.script_tested_by(script))


def problems(reading: Reading, listed: Listed) -> List[str]:
    said: List[str] = []
    in_a_loop: Set[str] = set()
    for loop in loops(reading.edges):
        in_a_loop.update(loop)
        joined = [script for script in loop if script not in listed.looped]
        for script in joined:
            closing = ", ".join(f"line {line} imports {target}"
                                for target, line in sorted(reading.edges[script].items())
                                if target in loop)
            said.append(f"{script}: is in an import loop of {len(loop)} files: {closing}. Move "
                        "what the two share to a file below both, or have the caller pass it in.")
    said += [f"{script}: is listed as being in an import loop and is in none: take it out of "
             "the list." for script in sorted(listed.looped - in_a_loop)]

    importing: Set[str] = set()
    for script, targets in reading.edges.items():
        tests = [(target, line) for target, line in sorted(targets.items())
                 if is_test_file(target)]
        if tests and not is_test_file(script):
            importing.add(script)
            if script not in listed.import_a_test_file:
                said += [f"{script}: line {line} imports the test file {target}: a test file is "
                         "imported by another one alone." for target, line in tests]
    said += [f"{script}: is listed as importing a test file and imports none: take it out of "
             "the list." for script in sorted(listed.import_a_test_file - importing)]

    said += [f"{script}: line {line} imports a name it computes, which no reading of imports "
             "can follow. Write the name out."
             for script, lines in sorted(reading.computed.items())
             if script not in listed.compute_a_name for line in lines]
    said += [f"{script}: is listed as computing an import's name and computes none: take it out "
             "of the list." for script in sorted(listed.compute_a_name - set(reading.computed))]

    reaching: Set[str] = set()
    for script, targets in reading.edges.items():
        if not script.startswith(SHIPPED):
            continue
        for target, line in sorted(targets.items()):
            if not target.startswith(SHIPPED):
                reaching.add(script)
                if script not in listed.reach_what_is_not_shipped:
                    said.append(f"{script}: line {line} imports {target}, which an installed "
                                "plugin does not have.")
    said += [f"{script}: is listed as importing what the plugin does not ship and imports none: "
             "take it out of the list."
             for script in sorted(listed.reach_what_is_not_shipped - reaching)]
    return said


PLANTED: Dict[str, str] = {
    f"{S}/base.py": "",
    f"{S}/above.py": "import base\n",
    f"{S}/_above_suite.py": "import above\nimport _base_suite\n",
    f"{S}/_base_suite.py": "import base\n",
    f"{S}/kinds/__init__.py": "",
    f"{S}/kinds/one.py": "from . import _shared\n",
    f"{S}/kinds/_shared.py": "import base\n",
    "tools/apart.py": "import base\n",
}
NONE_LISTED = Listed(frozenset(), frozenset(), frozenset(), frozenset())


def self_test(root: str) -> int:
    failures = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += 0 if ok else 1

    def said(changed: Dict[str, str], listed: Listed = NONE_LISTED) -> List[str]:
        with tempfile.TemporaryDirectory(dir=root) as tree:
            for path, text in {**PLANTED, **changed}.items():
                at = os.path.join(tree, path)
                os.makedirs(os.path.dirname(at), exist_ok=True)
                with open(at, "w", encoding="utf-8") as out:
                    out.write(text)
            return problems(read(tree, [f"{S}/kinds"]), listed)

    def reddens(name: str, changed: Dict[str, str], *expected: str,
                listed: Listed = NONE_LISTED) -> None:
        found = said(changed, listed)
        check(name, len(found) == len(expected)
              and all(any(one.startswith(want) for one in found) for want in expected), found)

    check("a tree importing in one direction is green", said({}) == [], said({}))
    in_a_function = {f"{S}/base.py": "def late():\n    import above\n"}
    reddens("a loop through an import inside a function", in_a_function,
            f"{S}/base.py: is in an import loop of 2 files: line 2 imports {S}/above.py",
            f"{S}/above.py: is in an import loop of 2 files: line 1 imports {S}/base.py")
    reddens("a loop through an import for types alone",
            {f"{S}/base.py": "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n"
                             "    from above import x\n"},
            f"{S}/base.py: is in an import loop", f"{S}/above.py: is in an import loop")
    reddens("a loop through the `__main__` block",
            {f"{S}/base.py": "if __name__ == '__main__':\n    import above\n"},
            f"{S}/base.py: is in an import loop", f"{S}/above.py: is in an import loop")
    reddens("a loop through a package's own import",
            {f"{S}/kinds/_shared.py": "from . import one\n"},
            f"{S}/kinds/_shared.py: is in an import loop", f"{S}/kinds/one.py: is in an import")
    reddens("a loop through a name given to `import_module`",
            {f"{S}/base.py": "import importlib\nimportlib.import_module('above')\n"},
            f"{S}/base.py: is in an import loop", f"{S}/above.py: is in an import loop")
    both = NONE_LISTED._replace(looped=frozenset({f"{S}/base.py", f"{S}/above.py"}))
    reddens("the files listed as looping are allowed to", in_a_function, listed=both)
    reddens("a file that joins a listed loop",
            {**in_a_function, f"{S}/above.py": "import base\nimport joining\n",
             f"{S}/joining.py": "import base\n"},
            f"{S}/joining.py: is in an import loop of 3 files", listed=both)
    reddens("a listed file that has left its loop", {},
            f"{S}/base.py: is listed as being in an import loop and is in none",
            f"{S}/above.py: is listed as being in an import loop and is in none", listed=both)
    imports_a_test = {"tools/apart.py": "def late():\n    import _base_suite\n"}
    reddens("a script that imports a test file", imports_a_test,
            f"tools/apart.py: line 2 imports the test file {S}/_base_suite.py")
    apart = NONE_LISTED._replace(import_a_test_file=frozenset({"tools/apart.py"}))
    reddens("a script listed as importing one is allowed to", imports_a_test, listed=apart)
    reddens("a listed script that no longer imports one", {},
            "tools/apart.py: is listed as importing a test file and imports none", listed=apart)
    computes = {f"{S}/above.py": "import importlib\ndef late(x):\n"
                                 "    importlib.import_module(x)\n"}
    reddens("an import by a computed name", computes,
            f"{S}/above.py: line 3 imports a name it computes")
    above = frozenset({f"{S}/above.py"})
    reddens("a file listed as computing one is allowed to", computes,
            listed=NONE_LISTED._replace(compute_a_name=above))
    reddens("a listed file that computes none", {},
            f"{S}/above.py: is listed as computing",
            listed=NONE_LISTED._replace(compute_a_name=above))
    reaches = {f"{S}/above.py": "import apart\n"}
    reddens("a shipped script importing from `tools/`", reaches,
            f"{S}/above.py: line 1 imports tools/apart.py, which an installed plugin")
    reddens("a script listed as reaching it is allowed to", reaches,
            listed=NONE_LISTED._replace(reach_what_is_not_shipped=above))
    reddens("a listed script that reaches nothing outside", {},
            f"{S}/above.py: is listed as importing what the plugin does not ship",
            listed=NONE_LISTED._replace(reach_what_is_not_shipped=above))
    print(f"{failures} failed" if failures else "every rule reddens on its plant")
    return failures


def main(argv: List[str]) -> int:
    if argv not in ([], ["--self-test"]):
        print(__doc__, file=sys.stderr)
        return 2
    failures = 0
    if argv:
        with tempfile.TemporaryDirectory() as scratch:
            failures = self_test(scratch)
    project = affected_tests.this_repository(affected_tests.ROOT)
    found = problems(read(project.root, project.packages), LISTED)
    for problem in found:
        print(f"  {problem}")
    if not found:
        print(f"No import closes a loop but among the {len(LOOPED)} files listed, and no script "
              f"imports a test file but the {len(IMPORT_A_TEST_FILE)} listed.")
    return 1 if failures or found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
