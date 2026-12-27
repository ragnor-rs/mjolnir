#!/usr/bin/env python3
"""Hold this repository's scripts to importing one another in one direction, and never a test file.

An import is read wherever it stands: at the top of a file, inside a function, under
`TYPE_CHECKING` or in the `__main__` block. Red are:

  * a file in an import loop that is not listed here, and a listed file that is in none;
  * a script importing a test file it is not listed with here, and a listed pair that is not;
  * a script that does not parse;
  * an import by a computed name outside the files listed here;
  * a script the plugin ships importing one it does not, outside the files listed here.

What it cannot hold is stated in docs/single-source-of-truth.md, under *The scripts import one
another in one direction*.

Usage:
    check_imports.py              hold the tree
    check_imports.py --self-test  assert every rule reddens on its planted violation, then hold
                                  the tree, and load each shipped script from a copy of what ships
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, FrozenSet, List, NamedTuple, Set, Tuple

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

TESTS_IMPORTED = {
    "adapters/github_issues": ("adapters/_github_issues_suite",),
    "adapters/github_projects": ("adapters/_github_projects_suite",),
    "adapters/jira": ("adapters/_jira_suite",),
    "adapters/trello": ("adapters/_trello_suite",),
    "announce": ("_announce_suite",),
    "close_out": ("_close_out_suite",),
    "covers": ("_covers_suite",),
    "day_log": ("_day_log_suite",),
    "destinations/file": ("destinations/_file_suite",),
    "destinations/google_sheet": ("destinations/_google_sheet_suite",),
    "leads": ("_leads_suite",),
    "merge_offer": ("_product_documents_suite",),
    "merge_policy": ("_product_documents_suite",),
    "open_change": ("_product_documents_suite", "_proof_suite",),
    "performance": ("_performance_suite",),
    "product_documents": ("_product_documents_suite",),
    "qa": ("_product_documents_suite", "_proof_suite",),
    "release": ("_release_runs_suite",),
    "release_runs": ("_release_runs_suite",),
    "research": ("_frozen_suite", "_test_plan_suite",),
    "retro": ("_retro_suite",),
    "runs/github": ("runs/_github_suite",),
    "scenarios": ("_scenarios_suite",),
}
IMPORT_A_TEST_FILE = frozenset((f"{S}/{script}.py", f"{S}/{test}.py")
                               for script, tests in TESTS_IMPORTED.items() for test in tests)

COMPUTE_A_NAME = frozenset({
    f"{S}/_leads_suite.py",
    f"{S}/_retro_suite.py",
    f"{S}/port.py",
})

REACH_WHAT_IS_NOT_SHIPPED = frozenset({f"{S}/configure.py", f"{S}/surface.py"})


class Listed(NamedTuple):
    looped: FrozenSet[str]
    import_a_test_file: FrozenSet[Tuple[str, str]]
    compute_a_name: FrozenSet[str]
    reach_what_is_not_shipped: FrozenSet[str]


class Reading(NamedTuple):
    edges: Dict[str, Dict[str, int]]
    computed: Dict[str, List[int]]
    unparsed: Tuple[str, ...] = ()


LISTED = Listed(LOOPED, IMPORT_A_TEST_FILE, COMPUTE_A_NAME, REACH_WHAT_IS_NOT_SHIPPED)


def read(root: str, packages: List[str]) -> Reading:
    scripts = affected_tests.scripts_under(root)
    named: Dict[str, List[str]] = {}
    for script in scripts:
        named.setdefault(affected_tests.name_of(script, packages), []).append(script)
    edges: Dict[str, Dict[str, int]] = {}
    computed: Dict[str, List[int]] = {}
    unparsed: List[str] = []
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
        if not found.parsed:
            unparsed.append(script)
    return Reading(edges, computed, tuple(unparsed))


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


def back_to(start: str, edges: Dict[str, Dict[str, int]]) -> List[str]:
    paths = [[start]]
    seen: Set[str] = set()
    for path in paths:
        for target in sorted(edges[path[-1]]):
            if target == start:
                return [f"{one} line {edges[one][after]} imports {after}"
                        for one, after in zip(path, path[1:] + [start])]
            if target not in seen:
                seen.add(target)
                paths.append(path + [target])
    return []


def loaded_alone(root: str, packages: List[str]) -> List[str]:
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    environment.pop("PYTHONPATH", None)

    def load(script: str) -> str:
        name = affected_tests.name_of(script, packages)
        paths = [os.path.join(root, S), os.path.dirname(os.path.join(root, script))]
        ran = subprocess.run(
            [sys.executable, "-c", f"import importlib, sys; sys.path[:0] = {paths!r}; "
                                   f"importlib.import_module({name!r})"],
            cwd=root, env=environment, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        if not ran.returncode:
            return ""
        last = (ran.stderr.strip().splitlines() or [f"exit {ran.returncode}"])[-1]
        return f"{script}: does not load from what the plugin ships: {last}"

    with ThreadPoolExecutor(max_workers=max(2, (os.cpu_count() or 2) // 2)) as pool:
        return [said for said in pool.map(load, affected_tests.scripts_under(root)) if said]


def caches(_directory: str, names: List[str]) -> List[str]:
    return [name for name in names if name == "__pycache__"]


def shipped_alone(root: str, packages: List[str], scratch: str) -> List[str]:
    with tempfile.TemporaryDirectory(dir=scratch) as copy:
        shutil.copytree(os.path.join(root, SHIPPED), os.path.join(copy, SHIPPED),
                        ignore=caches)
        return loaded_alone(copy, packages)


def is_test_file(script: str) -> bool:
    return bool(affected_tests.script_tested_by(script))


def problems(reading: Reading, listed: Listed) -> List[str]:
    said = [f"{script}: does not parse, so what it imports was not read."
            for script in reading.unparsed]
    in_a_loop: Set[str] = set()
    for loop in loops(reading.edges):
        in_a_loop.update(loop)
        joined = [script for script in loop if script not in listed.looped]
        for script in joined:
            closing = "; ".join(back_to(script, reading.edges))
            said.append(f"{script}: is in an import loop of {len(loop)} files: {closing}. Move "
                        "what the two share to a file below both, or have the caller pass it in.")
    said += [f"{script}: is listed as being in an import loop and is in none: take it out of "
             "the list." for script in sorted(listed.looped - in_a_loop)]

    importing = {(script, target): line for script, targets in reading.edges.items()
                 for target, line in targets.items()
                 if is_test_file(target) and not is_test_file(script)}
    said += [f"{script}: line {line} imports the test file {target}: a test file is imported by "
             "another one alone." for (script, target), line in sorted(importing.items())
             if (script, target) not in listed.import_a_test_file]
    said += [f"{script}: is listed as importing the test file {target} and does not: take it out "
             "of the list."
             for script, target in sorted(listed.import_a_test_file - set(importing))]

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
            f"{S}/base.py: is in an import loop of 2 files: {S}/base.py line 2 imports "
            f"{S}/above.py; {S}/above.py line 1 imports {S}/base.py. Move",
            f"{S}/above.py: is in an import loop of 2 files: {S}/above.py line 1 imports ")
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
            f"{S}/joining.py: is in an import loop of 3 files: {S}/joining.py line 1 imports "
            f"{S}/base.py; {S}/base.py line 2 imports {S}/above.py; {S}/above.py line 2 imports "
            f"{S}/joining.py. Move", listed=both)
    reddens("a listed file that has left its loop", {},
            f"{S}/base.py: is listed as being in an import loop and is in none",
            f"{S}/above.py: is listed as being in an import loop and is in none", listed=both)
    for form, text in (
            ("`__import__`", "__import__('above')\n"),
            ("`import_module` under another name",
             "from importlib import import_module as late\nlate('above')\n"),
            ("a name given to `import_module` by its keyword",
             "import importlib\nimportlib.import_module(name='above')\n")):
        reddens(f"a loop through {form}", {f"{S}/base.py": text},
                f"{S}/base.py: is in an import loop", f"{S}/above.py: is in an import loop")
    imports_a_test = {"tools/apart.py": "def late():\n    import _base_suite\n"}
    reddens("a script that imports a test file", imports_a_test,
            f"tools/apart.py: line 2 imports the test file {S}/_base_suite.py")
    apart = NONE_LISTED._replace(
        import_a_test_file=frozenset({("tools/apart.py", f"{S}/_base_suite.py")}))
    reddens("a script listed as importing one is allowed to", imports_a_test, listed=apart)
    reddens("a script listed as importing one that imports another",
            {"tools/apart.py": "import _base_suite\nimport _above_suite\n"},
            f"tools/apart.py: line 2 imports the test file {S}/_above_suite.py", listed=apart)
    reddens("a listed script that no longer imports one", {},
            f"tools/apart.py: is listed as importing the test file {S}/_base_suite.py",
            listed=apart)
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
    with tempfile.TemporaryDirectory(dir=root) as tree:
        for path, text in {**PLANTED, **reaches}.items():
            at = os.path.join(tree, path)
            os.makedirs(os.path.dirname(at), exist_ok=True)
            with open(at, "w", encoding="utf-8") as out:
                out.write(text)
        alone = shipped_alone(tree, [f"{S}/kinds"], root)
    check("a script that needs a file the plugin does not ship fails to load alone",
          [one.partition(":")[0] for one in alone] == [f"{S}/_above_suite.py", f"{S}/above.py"],
          alone)
    reddens("a script that does not parse", {f"{S}/above.py": "import base\ndef (\n"},
            f"{S}/above.py: does not parse, so what it imports was not read")
    print(f"{failures} failed" if failures else "every rule reddens on its plant")
    return failures


def main(argv: List[str]) -> int:
    if argv not in ([], ["--self-test"]):
        print(__doc__, file=sys.stderr)
        return 2
    project = affected_tests.this_repository(affected_tests.ROOT)
    found = problems(read(project.root, project.packages), LISTED)
    failures = 0
    if argv:
        with tempfile.TemporaryDirectory() as scratch:
            failures = self_test(scratch)
            found += shipped_alone(project.root, project.packages, scratch)
    for problem in found:
        print(f"  {problem}")
    if not found:
        print(f"No import closes a loop but among the {len(LOOPED)} files listed, and no script "
              f"imports a test file but the {len(TESTS_IMPORTED)} listed.")
    return 1 if failures or found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
