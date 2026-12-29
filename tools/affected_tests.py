#!/usr/bin/env python3
"""Run the self-tests a change reaches: those of the changed scripts and of the scripts importing
them.

Which self-tests there are is read from `host.checks` in `.claude/mjolnir.yaml`. A script's
self-test is its own command, or the test files beside it that `host.checks` names:
`_<name>_suite.py` and `_<name>_suite_<part>.py`. An importer with a self-test is where the search
stops; one without is followed to its own importers. A document reaches no self-test. A path this
cannot place runs every self-test and is named. A script importing by a name it computes counts as
importing every module its own text names in a string.

MJOLNIR_RADIUS says how much the change can break, where the project selects its checks by it. At
`small` a script reaches its own self-test alone, or its importers' where it has none, and a test file
its own and those of the test files importing it; at `medium` it reaches what is said above; at
`large` every self-test runs. The lists `host.checks` states then also place a path: a self-test
whose `paths` hold it runs, a document's included. With the variable unset no list is read.

Usage:
    affected_tests.py [PATH ...]   the self-tests these paths reach; with no path, those the file
                                   MJOLNIR_CHANGED_FILES names lists
    affected_tests.py --all        every self-test
    affected_tests.py --one PATH   one self-test, and how many cases it printed, for a QA reading
    affected_tests.py --self-test  assert the selection and the run, over planted trees

Exit status: 0 every self-test that ran is green or none is reached, 1 one is red, 2 nothing ran:
this Python is not the one `.python-version` states or lacks a package, or no change was named.
`--one` runs itself again under the right Python where this one is not it, exits 1 for a self-test
that printed no case, and 2 for a script `host.checks` runs no self-test of.
"""

from __future__ import annotations

import ast
import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Dict, Iterable, List, NamedTuple, Optional, Set, Tuple

import local_python

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = "plugins/mjolnir/scripts"
TOPS = ("plugins", "tools")
BASE_VARIABLE = "MJOLNIR_BASE"
FILES_VARIABLE = "MJOLNIR_CHANGED_FILES"
RADIUS_VARIABLE = "MJOLNIR_RADIUS"
SMALL, MEDIUM = "small", "medium"
AFFECTS_NO_TEST = "affects no test"
SUITE = " --self-test"
CASE = re.compile(r" {0,2}(?:ok|FAIL|holds|red on|green on|refused)\b")
SKIPPED = re.compile(r"skipped\s+\d+(?:\s|$)")
IMPORTS_BY_NAME = ("import_module", "spec_from_file_location", "__import__")

Commands = Dict[str, List[str]]
Globs = List["re.Pattern[str]"]


class Project(NamedTuple):
    root: str
    commands: Commands
    packages: List[str]
    loaders: List[str]
    test_loaders: List[str]
    environment: Dict[str, str]
    lists: Dict[str, Tuple[Globs, Globs]]
    read_by_none: Globs


class Selection(NamedTuple):
    scripts: List[str]
    unplaced: List[str]


class Imports(NamedTuple):
    named: Dict[str, int]
    strings: Set[str]
    computed: List[int]
    parsed: bool = True


def wrong_version(root: str) -> Optional[str]:
    needed = local_python.stated_version(root)
    here = f"{sys.version_info.major}.{sys.version_info.minor}"
    if here == needed:
        return None
    return (f"Python {needed} is needed, which .python-version states, and this is Python {here}. "
            "No self-test ran, so none failed. `python3 tools/local_python.py` prints the "
            f"directory of a Python {needed} that has what the self-tests need.")


def this_repository(root: str) -> Project:
    sys.path.insert(0, os.path.join(root, SCRIPTS))
    import config
    import globs
    import local_checks
    import _ports as port

    resolved = config.load(root)
    tiers = config.as_blocks(resolved.get("test_tiers.tiers"))
    units = [tier.get("workflow") for tier in tiers if tier.get("tier") == "unit"]
    commands: Commands = {}
    lists: Dict[str, Tuple[Globs, Globs]] = {}
    for mirrored in resolved.mirrors():
        command = config.as_text(mirrored.get("command"))
        words = command.split()
        if len(words) < 2 or words[0] != "python3":
            continue
        if command.endswith(SUITE) or mirrored.get("workflow") in units:
            commands[words[1]] = words[1:]
            if mirrored[config.WATCHES] is not None:
                watched = config.as_block(mirrored[config.WATCHES])
                read, reached = ([globs.glob(one) for one in config.as_texts(watched[key])]
                                 for key in (config.WATCHED_PATHS, config.WATCHED_IMPORTS))
                lists[words[1]] = (read, reached)
    environment = {name: value for name, value in local_checks.environment().items()
                   if name not in (BASE_VARIABLE, FILES_VARIABLE, RADIUS_VARIABLE)}
    packages = [f"{SCRIPTS}/{spec.package}" for spec in port.surface_ports().values()]
    return Project(root, commands, sorted(set(packages)),
                   [f"{SCRIPTS}/_port_suite.py", f"{SCRIPTS}/adapter_suites.py"],
                   [f"{SCRIPTS}/adapter_suites.py"], environment, lists,
                   [globs.glob(one) for one in
                    config.as_texts(resolved.selection()[config.READ_BY_NONE])])


def scripts_under(root: str) -> List[str]:
    found: List[str] = []
    for top in TOPS:
        for directory, below, names in os.walk(os.path.join(root, top)):
            below[:] = [name for name in below if name != "__pycache__"]
            found += [os.path.relpath(os.path.join(directory, name), root).replace(os.sep, "/")
                      for name in names if name.endswith(".py")]
    return sorted(found)


def name_of(script: str, packages: List[str]) -> str:
    directory, _, file_name = script.rpartition("/")
    stem = file_name[:-len(".py")]
    if directory not in packages:
        return stem
    package = directory.rpartition("/")[2]
    return package if stem == "__init__" else f"{package}.{stem}"


def package_of(script: str, packages: List[str]) -> str:
    directory = script.rpartition("/")[0]
    return directory.rpartition("/")[2] if directory in packages else ""


def source_of(script: str, root: str) -> str:
    with open(os.path.join(root, script), encoding="utf-8") as handle:
        return handle.read()


def imports_in(source: str, package: str) -> Imports:
    named: Dict[str, int] = {}
    strings: Set[str] = set()
    computed: List[int] = []
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return Imports(named, strings, computed, False)
    by_name = set(IMPORTS_BY_NAME)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("importlib"):
            by_name.update(alias.asname for alias in node.names
                           if alias.asname and alias.name in IMPORTS_BY_NAME)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            strings.add(os.path.basename(node.value).removesuffix(".py"))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                named.setdefault(alias.name, node.lineno)
        elif isinstance(node, ast.ImportFrom):
            stated = node.module or ""
            base = ".".join(part for part in (package if node.level else "", stated) if part)
            named.setdefault(base, node.lineno)
            for alias in node.names:
                named.setdefault(f"{base}.{alias.name}" if base else alias.name, node.lineno)
        elif isinstance(node, ast.Call):
            called = node.func
            called_as = (called.attr if isinstance(called, ast.Attribute)
                         else called.id if isinstance(called, ast.Name) else "")
            if called_as in by_name:
                stated_as = [word.value for word in node.keywords if word.arg == "name"]
                first = (node.args + stated_as + [None])[0]
                if (isinstance(first, ast.Constant) and isinstance(first.value, str)
                        and not first.value.startswith(".")):
                    named.setdefault(first.value, node.lineno)
                else:
                    computed.append(node.lineno)
    return Imports(named, strings, computed)


def names_imported(source: str, package: str) -> Set[str]:
    read = imports_in(source, package)
    return set(read.named) | read.strings if read.computed else set(read.named)


def importers_of(project: Project) -> Dict[str, Set[str]]:
    importers: Dict[str, Set[str]] = {}
    for script in scripts_under(project.root):
        package = package_of(script, project.packages)
        for name in names_imported(source_of(script, project.root), package):
            importers.setdefault(name, set()).add(script)
        if package:
            importers.setdefault(name_of(script, project.packages), set()).update(
                project.test_loaders if script_tested_by(script) else project.loaders)
    return importers


def script_tested_by(path: str) -> str:
    directory, slash, file_name = path.rpartition("/")
    found = re.fullmatch(r"_(\w+?)_suite(?:_\w+)?\.py", file_name)
    return f"{directory}{slash}{found[1]}.py" if found else ""


def self_tests_of(script: str, project: Project) -> Set[str]:
    return {command for command in project.commands
            if script in (command, script_tested_by(command))}


def reached_from(script: str, project: Project, importers: Dict[str, Set[str]]) -> Set[str]:
    reached = self_tests_of(script, project)
    seen = {script}
    waiting = [script]
    while waiting:
        name = name_of(waiting.pop(), project.packages)
        for importer in sorted(importers.get(name, set()) - seen):
            seen.add(importer)
            its_own = self_tests_of(importer, project)
            reached |= its_own
            if not its_own:
                waiting.append(importer)
    return reached


def listed_for(path: str, project: Project, radius: str) -> Set[str]:
    def held(position: int) -> Set[str]:
        return {script for script, lists in project.lists.items()
                if any(one.fullmatch(path) for one in lists[position])}

    read = held(0)
    return read if read and radius == SMALL else read | held(1)


def select(changed: Iterable[str], project: Project, radius: Optional[str] = None) -> Selection:
    if radius not in (None, SMALL, MEDIUM):
        return Selection(sorted(project.commands), [])
    importers = importers_of(project)
    reached: Set[str] = set()
    unplaced: List[str] = []
    for path in changed:
        listed = listed_for(path, project, radius) if radius is not None else set()
        reached |= listed
        if path.endswith(".md") or path.startswith("docs/"):
            continue
        is_script = path.endswith(".py") and path.partition("/")[0] in TOPS
        its_own_alone = is_script and radius == SMALL and not script_tested_by(path)
        found = self_tests_of(path, project) if its_own_alone else set()
        if is_script and not found:
            found = reached_from(path, project, importers)
        if not found and not listed and not (radius is not None and any(
                one.fullmatch(path) for one in project.read_by_none)):
            unplaced.append(path)
        reached |= found
    return Selection(sorted(project.commands if unplaced else reached), unplaced)


def run_one(project: Project, script: str) -> Tuple[int, str]:
    beside = os.path.dirname(sys.executable)
    environment = {**project.environment, "GITHUB_EVENT_NAME": "push",
                   "PATH": beside + os.pathsep + project.environment.get("PATH", "")}
    ran = subprocess.run([sys.executable, *project.commands[script]], cwd=project.root,
                         env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors="replace", check=False)
    return ran.returncode, ran.stdout


def run_all(project: Project, scripts: List[str]) -> int:
    def one(script: str) -> Tuple[int, str]:
        return run_one(project, script)

    with ThreadPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) // 2)) as side_by_side:
        ended = list(side_by_side.map(one, scripts))
    red = 0
    for script, (status, output) in zip(scripts, ended):
        command = " ".join(["python3", *project.commands[script]])
        beside_others = ""
        if status != 0 and len(scripts) > 1:
            status, again = run_one(project, script)
            if status == 0:
                beside_others = ", after failing beside the others"
            else:
                output = again
        print(f"{'green' if status == 0 else 'RED  '}  {command}{beside_others}")
        if status != 0 or beside_others:
            print("".join(f"  | {line}\n" for line in output.splitlines()), end="")
        red += 1 if status != 0 else 0
    print(f"{red} of {len(scripts)} self-tests red" if red else "every self-test is green")
    print(f"executed {len(scripts)}")
    return 1 if red else 0


def built_here(root: str) -> str:
    return local_python.build(root, local_python.store_of(root))


def run_again(script: str, root: str, built: Callable[[str], str], why: str) -> int:
    try:
        beside = built(root)
    except (local_python.CannotBuild, OSError) as error:
        print(f"{why} {error}", file=sys.stderr)
        return 2
    if os.path.realpath(beside) == os.path.realpath(os.path.dirname(sys.executable)):
        print(why, file=sys.stderr)
        return 2
    ran = subprocess.run([os.path.join(beside, "python3"), os.path.abspath(__file__), "--one",
                          script], cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         text=True, errors="replace", check=False)
    print(ran.stdout, end="")
    return ran.returncode


def one(script: str, root: str, read: Callable[[str], Project],
        built: Callable[[str], str] = built_here) -> int:
    try:
        stopped = wrong_version(root)
        project = read(root) if stopped is None else None
    except (local_python.CannotBuild, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except SystemExit as error:
        stopped, project = f"No self-test ran: {error}.", None
    if project is None:
        return run_again(script, root, built, stopped or "")
    named = os.path.normpath(script).replace(os.sep, "/")
    if named not in project.commands:
        print(f"{script!a} is no script whose self-test `host.checks` runs, so nothing ran.",
              file=sys.stderr)
        return 2
    status, output = run_one(project, named)
    lines = output.splitlines()
    cases = sum(1 for line in lines if CASE.match(line))
    command = " ".join(["python3", *project.commands[named]])
    print(f"{'green' if status == 0 else 'RED  '}  {command}")
    print("".join(f"  | {line}\n" for line in lines), end="")
    print(f"executed {cases}")
    print("".join(f"{line.strip()}\n" for line in lines if SKIPPED.match(line.strip())), end="")
    return 0 if status == 0 and cases else 1


def changed_paths(given: List[str]) -> Optional[List[str]]:
    if given:
        return [os.path.normpath(path).replace(os.sep, "/") for path in given]
    listed = os.environ.get(FILES_VARIABLE)
    if not listed:
        return None
    with open(listed, encoding="utf-8", errors="surrogateescape") as handle:
        return [line for line in handle.read().splitlines() if line]


def answer(argv: List[str], root: str, read: Callable[[str], Project]) -> int:
    try:
        stopped = wrong_version(root)
        everything = argv == ["--all"]
        changed = [] if everything else changed_paths(argv)
    except (local_python.CannotBuild, OSError) as error:
        stopped, everything, changed = str(error), False, None
    if stopped is None and changed is None:
        stopped = (f"No change was named: give its paths, or the file listing them in "
                   f"{FILES_VARIABLE}, or --all.")
    if stopped is not None or changed is None:
        print(stopped, file=sys.stderr)
        return 2
    try:
        project = read(root)
    except SystemExit as error:
        print(f"No self-test ran, so none failed: {error}. `python3 tools/local_python.py` prints "
              "the directory of a Python that has what the self-tests need.", file=sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 -- a module of the toolkit that no longer imports
        print(f"RED    the toolkit's own modules could not be loaded: "
              f"{type(error).__name__}: {error}")
        return 1
    chosen = (Selection(sorted(project.commands), []) if everything
              else select(changed, project, os.environ.get(RADIUS_VARIABLE)))
    for path in chosen.unplaced:
        print(f"{path!a}: what it reaches cannot be told, so every self-test runs")
    if not chosen.scripts:
        print("The change affects no self-test.")
        print(AFFECTS_NO_TEST)
        return 0
    print(f"{len(chosen.scripts)} of {len(project.commands)} self-tests to run")
    return run_all(project, chosen.scripts)


GREEN = "import sys\nprint('ran')\n"
PLANTED: Dict[str, str] = {
    "plugins/mjolnir/scripts/base.py": GREEN,
    "plugins/mjolnir/scripts/direct.py": "import base\n" + GREEN,
    "plugins/mjolnir/scripts/inside.py": "def late():\n    from base import x\n" + GREEN,
    "plugins/mjolnir/scripts/through.py": "import base\n",
    "plugins/mjolnir/scripts/beyond.py": "import importlib\ndef late():\n"
                                         "    importlib.import_module('through')\n" + GREEN,
    "plugins/mjolnir/scripts/named.py": "import importlib\ndef late(name):\n"
                                        "    importlib.import_module(name)\n"
                                        "if 0:\n    late('base')\n" + GREEN,
    "plugins/mjolnir/scripts/further.py": "import direct\n" + GREEN,
    "plugins/mjolnir/scripts/unrelated.py": GREEN,
    "plugins/mjolnir/scripts/lonely.py": "",
    "plugins/mjolnir/scripts/torn.py": "import base\ndef (\n",
    "plugins/mjolnir/scripts/tested.py": "import base\n",
    "plugins/mjolnir/scripts/_tested_suite.py": "import tested\n" + GREEN,
    "plugins/mjolnir/scripts/after_tested.py": "import tested\n" + GREEN,
    "plugins/mjolnir/scripts/parted.py": "import base\n",
    "plugins/mjolnir/scripts/_parted_suite_one.py": "import parted\n" + GREEN,
    "plugins/mjolnir/scripts/_parted_suite_two.py": "import _parted_suite_one\n" + GREEN,
    "plugins/mjolnir/scripts/after_parted.py": "import parted\n" + GREEN,
    "plugins/mjolnir/scripts/port.py": GREEN,
    "plugins/mjolnir/scripts/kinds/__init__.py": "",
    "plugins/mjolnir/scripts/kinds/one.py": "from . import _shared\n",
    "plugins/mjolnir/scripts/kinds/_shared.py": "",
    "plugins/mjolnir/scripts/kinds/_one_suite.py": "",
}
WITH_SUITES = ("base", "direct", "inside", "beyond", "named", "further", "unrelated", "port",
               "_tested_suite", "after_tested", "_parted_suite_one", "_parted_suite_two",
               "after_parted")


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += 0 if ok else 1

    here = f"{sys.version_info.major}.{sys.version_info.minor}"
    with tempfile.TemporaryDirectory() as root:
        def write(path: str, text: str) -> None:
            at = os.path.join(root, path)
            os.makedirs(os.path.dirname(at), exist_ok=True)
            with open(at, "w", encoding="utf-8") as out:
                out.write(text)

        def planted(at: str) -> Project:
            commands = {f"{SCRIPTS}/{name}.py": [f"{SCRIPTS}/{name}.py", "--self-test"]
                        for name in WITH_SUITES}
            return Project(at, commands, [f"{SCRIPTS}/kinds"], [f"{SCRIPTS}/port.py"],
                           [f"{SCRIPTS}/unrelated.py"], dict(os.environ), {
                               f"{SCRIPTS}/unrelated.py": ([re.compile("settings[.]yaml|docs/a[.]md")],
                                                           []),
                               f"{SCRIPTS}/further.py": ([re.compile("other[.]yaml")],
                                                         [re.compile("settings[.]yaml|far[.]txt")])},
                           [re.compile("notes[.]txt")])

        def stems(*changed: str) -> List[str]:
            chosen = select(changed, planted(root)).scripts
            return [os.path.basename(script)[:-len(".py")] for script in chosen]

        def said(*argv: str) -> Tuple[int, str, str]:
            printed, warned = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(warned):
                status = answer(list(argv), root, planted)
            return status, printed.getvalue(), warned.getvalue()

        for path, text in PLANTED.items():
            write(path, text)
        write(".python-version", here + "\n")
        everything = sorted(WITH_SUITES)

        reached = stems(f"{SCRIPTS}/base.py")
        check("a changed script selects its own self-test and those of the scripts importing it, "
              "one importing it inside a function included",
              {"base", "direct", "inside"} <= set(reached), reached)
        check("an importer with no self-test is followed to the scripts importing it",
              "beyond" in reached, reached)
        check("a script importing by a name it computes is selected by a string naming the module",
              "named" in reached, reached)
        check("an unrelated script, and an importer past one with a self-test, are left out",
              not {"unrelated", "further", "port"} & set(reached), reached)
        check("a module of a port package selects the self-test that loads its directory",
              stems(f"{SCRIPTS}/kinds/one.py") == ["port"], stems(f"{SCRIPTS}/kinds/one.py"))
        check("the test file of such a module selects the self-test that loads it, and no other",
              stems(f"{SCRIPTS}/kinds/_one_suite.py") == ["unrelated"],
              stems(f"{SCRIPTS}/kinds/_one_suite.py"))
        check("a changed test file selects itself alone",
              stems(f"{SCRIPTS}/_tested_suite.py") == ["_tested_suite"],
              stems(f"{SCRIPTS}/_tested_suite.py"))
        check("a changed script with a test file selects that file and its importers' self-tests",
              stems(f"{SCRIPTS}/tested.py") == ["_tested_suite", "after_tested"],
              stems(f"{SCRIPTS}/tested.py"))
        check("a changed script whose test file is in parts selects each part",
              stems(f"{SCRIPTS}/parted.py")
              == ["_parted_suite_one", "_parted_suite_two", "after_parted"],
              stems(f"{SCRIPTS}/parted.py"))
        check("an importer with a test file, or parts of one, is where the search stops",
              {"_tested_suite", "_parted_suite_one", "_parted_suite_two"} <= set(reached)
              and not {"after_tested", "after_parted"} & set(reached), reached)
        check("a script no self-test reaches selects every one",
              stems(f"{SCRIPTS}/lonely.py") == everything, stems(f"{SCRIPTS}/lonely.py"))
        def at(radius: Optional[str], *changed: str) -> List[str]:
            return [os.path.basename(script)[:-len(".py")]
                    for script in select(changed, planted(root), radius).scripts]

        check("a small change to a script runs its own self-test and no other",
              at("small", f"{SCRIPTS}/base.py") == ["base"], at("small", f"{SCRIPTS}/base.py"))
        check("a small change to a script with no self-test runs those of its importers",
              at("small", f"{SCRIPTS}/through.py") == ["beyond"],
              at("small", f"{SCRIPTS}/through.py"))
        check("a changed test file selects each test file importing it too, whatever the radius",
              at("small", f"{SCRIPTS}/_parted_suite_one.py")
              == at("medium", f"{SCRIPTS}/_parted_suite_one.py")
              == at(None, f"{SCRIPTS}/_parted_suite_one.py")
              == ["_parted_suite_one", "_parted_suite_two"],
              at("small", f"{SCRIPTS}/_parted_suite_one.py"))
        check("a medium change runs the self-tests a change told no radius runs",
              at("medium", f"{SCRIPTS}/base.py") == reached, at("medium", f"{SCRIPTS}/base.py"))
        for radius in ("large", "unheard-of"):
            check(f"a change told `{radius}` runs every self-test",
                  at(radius, f"{SCRIPTS}/base.py") == everything, at(radius, f"{SCRIPTS}/base.py"))
        check("a file that is no script runs the self-tests whose list says they read it",
              at("small", "settings.yaml") == ["unrelated"], at("small", "settings.yaml"))
        check("and at a medium radius also those whose list says they reach it",
              at("medium", "settings.yaml") == ["further", "unrelated"],
              at("medium", "settings.yaml"))
        check("a small change to a file only reached runs the self-tests that reach it",
              at("small", "far.txt") == ["further"], at("small", "far.txt"))
        check("a file in no list runs every self-test, whatever the radius",
              at("small", "nowhere.txt") == at("medium", "nowhere.txt") == everything)
        check("a file stated as read by no check runs no self-test, and every one with no radius told",
              at("small", "notes.txt") == at("medium", "notes.txt") == []
              and at(None, "notes.txt") == everything, at("small", "notes.txt"))
        check("a document a list holds runs the self-test reading it, and one in no list runs none",
              at("small", "docs/a.md") == ["unrelated"] and at("small", "docs/b.md") == [],
              at("small", "docs/a.md"))
        check("told no radius, no list is read",
              at(None, "settings.yaml") == everything and at(None, "docs/a.md") == [])
        workflow = ".github/workflows/one.yml"
        status, printed, _ = said(workflow, f"{SCRIPTS}/unrelated.py")
        check("a path that cannot be placed runs every self-test, and is named",
              status == 0 and workflow in printed and f"executed {len(everything)}" in printed,
              printed)
        os.unlink(os.path.join(root, SCRIPTS, "base.py"))
        check("a deleted script still selects the self-tests of the scripts naming it",
              {"direct", "inside", "beyond"} <= set(stems(f"{SCRIPTS}/base.py")))
        write(f"{SCRIPTS}/base.py", GREEN)

        status, printed, _ = said("README.md", "docs/a-picture.png")
        check("a change to documents alone runs nothing and says so alone on its line",
              status == 0 and AFFECTS_NO_TEST in printed.splitlines()
              and "executed" not in printed, printed)

        write(f"{SCRIPTS}/direct.py", "import base\nprint('executed 9')\nraise SystemExit(1)\n")
        status, printed, _ = said(f"{SCRIPTS}/base.py")
        counts = [line for line in printed.splitlines() if line.strip().startswith("executed")]
        check("a planted defect turns the run red and names the self-test",
              status == 1 and f"RED    python3 {SCRIPTS}/direct.py --self-test" in printed,
              printed)
        check("a red self-test's own count leaves the run with one", counts == ["executed 8"],
              counts)
        write(f"{SCRIPTS}/direct.py", PLANTED[f"{SCRIPTS}/direct.py"])
        status, printed, _ = said(f"{SCRIPTS}/base.py")
        check("the same run is green once the defect is taken out", status == 0, printed)
        once = os.path.join(root, "failed-once")
        write(f"{SCRIPTS}/direct.py", "import os, sys\nif not os.path.exists(" + repr(once)
              + "):\n    open(" + repr(once) + ", 'w').close()\n    sys.exit(1)\n")
        status, printed, _ = said("--all")
        check("one that fails beside the others and passes alone is green, and is reported",
              status == 0 and "after failing beside the others" in printed, printed)

        sys.path.insert(0, os.path.join(ROOT, SCRIPTS))
        import _test_results

        def judged(name: str, text: str) -> Tuple[Tuple[int, bool, Optional[int]], str]:
            write(f"{SCRIPTS}/{name}.py", text)
            printed_one = io.StringIO()
            with contextlib.redirect_stdout(printed_one):
                ended = one(f"{SCRIPTS}/{name}.py", root, planted)
            count, skips = _test_results.counts(printed_one.getvalue())
            passed = _test_results.passes(ended, count, skips)
            return (ended, passed, count), printed_one.getvalue()

        cases = "print('  ok  one')\nprint('ok   two')\nprint('holds: three')\n" \
                "print('  red on four')\nprint('    ok  not a case')\nprint('okay')\n"
        got, shown = judged("direct", cases)
        check("one green self-test reads as passing, with the cases it printed counted",
              got == (0, True, 4), shown)
        got, shown = judged("direct", cases + "print('  FAIL  five')\nraise SystemExit(1)\n")
        check("a red one reads as failing, whatever it counted", got == (1, False, 5), shown)
        got, shown = judged("direct", GREEN)
        check("one that ends green and printed no case reads as failing",
              got == (1, False, 0), shown)
        got, shown = judged("direct", cases + "print('executed 9')\n")
        check("one that prints a count of its own still gives one count, this runner's",
              got == (0, True, 4), shown)
        got, shown = judged("direct", cases + "print('skipped 3')\n")
        check("one that skipped cases and gives no reason reads as failing",
              got == (0, False, 4), shown)
        write(f"{SCRIPTS}/direct.py", PLANTED[f"{SCRIPTS}/direct.py"])
        for name in (f"{SCRIPTS}/through.py", "README.md"):
            printed_no, warned_no = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(printed_no), contextlib.redirect_stderr(warned_no):
                status = one(name, root, planted)
            check(f"{name} has no self-test the host runs, so it is refused with no count",
                  status == 2 and printed_no.getvalue() == "" and name in warned_no.getvalue(),
                  warned_no.getvalue())

        beside = os.path.join(root, "beside")
        write("beside/python3", "#!/bin/sh\necho \"$2 $3\"\necho 'executed 7'\n")
        os.chmod(os.path.join(beside, "python3"), 0o755)

        def no_build(_root: str) -> str:
            raise local_python.CannotBuild("a planted build fails")

        def lacking(_root: str) -> Project:
            sys.exit("a planted package is missing")

        def itself(_root: str) -> str:
            return os.path.dirname(sys.executable)

        def other(_root: str) -> str:
            return beside

        for name, version, reads, build, wanted in (
            ("another version", "3.999", planted, other, (0, 7)),
            ("a Python lacking a package", here, lacking, other, (0, 7)),
            ("another version nothing can be built for", "3.999", planted, no_build, (2, None)),
            ("a package the built Python lacks too", here, lacking, itself, (2, None)),
        ):
            write(".python-version", version + "\n")
            printed_two = io.StringIO()
            with contextlib.redirect_stdout(printed_two), contextlib.redirect_stderr(io.StringIO()):
                status = one(f"{SCRIPTS}/base.py", root, reads, build)
            count = _test_results.counts(printed_two.getvalue())[0]
            check(f"{name} " + ("runs the self-test again under the right one" if wanted[0] == 0
                                else "stops the reading with no count"),
                  (status, count) == wanted
                  and (wanted[0] != 0 or f"--one {SCRIPTS}/base.py" in printed_two.getvalue()),
                  (status, count, printed_two.getvalue()))

        write(".python-version", "3.999\n")
        status, printed, warned = said("--all")
        check("another version stops the run, naming both, with nothing run and no count",
              status == 2 and "Python 3.999 is needed" in warned and f"Python {here}." in warned
              and "none failed" in warned and printed == "", (status, printed, warned))
        write(".python-version", here + "\n")

        listed = os.path.join(root, "listed")
        write("listed", "README.md\n")
        kept = os.environ.pop(FILES_VARIABLE, None)
        try:
            status, printed, warned = said()
            check("a run told no change stops and names both ways to give one",
                  status == 2 and FILES_VARIABLE in warned and "paths" in warned, warned)
            os.environ[FILES_VARIABLE] = listed
            status, printed, _ = said()
            check("the change is read from the file the variable names",
                  status == 0 and AFFECTS_NO_TEST in printed.splitlines(), printed)
        finally:
            os.environ.pop(FILES_VARIABLE, None)
            if kept is not None:
                os.environ[FILES_VARIABLE] = kept

        def bare(_root: str) -> Project:
            sys.exit("a planted package is missing")

        warned_there = io.StringIO()
        with contextlib.redirect_stderr(warned_there):
            status = answer(["--all"], root, bare)
        check("a Python lacking a package stops the run and is not a red",
              status == 2 and "planted package" in warned_there.getvalue()
              and "none failed" in warned_there.getvalue(), warned_there.getvalue())

        def broken(_root: str) -> Project:
            raise ImportError("a planted module does not import")

        printed_there = io.StringIO()
        with contextlib.redirect_stdout(printed_there):
            status = answer(["--all"], root, broken)
        check("a toolkit that no longer imports is red and not a stop",
              status == 1 and "planted module" in printed_there.getvalue(),
              printed_there.getvalue())

    own = this_repository(ROOT)
    absent = [script for script in own.commands
              if not os.path.isfile(os.path.join(ROOT, script))]
    check("every self-test this repository states names a script it has",
          bool(own.commands) and not absent, absent)
    installed = [script for script in scripts_under(ROOT)
                 if script.rpartition("/")[0] in own.packages
                 and not os.path.basename(script).startswith("_")]
    adapter = select(installed[:1], own).scripts
    loading = {f"{SCRIPTS}/_port_suite.py", f"{SCRIPTS}/adapter_suites.py"}
    check("an implementation of this repository's own port selects the suites that load it",
          bool(installed) and loading <= set(adapter), adapter)
    past = f"{SCRIPTS}/_claim_suite.py"
    check("and not the self-test of a script that only asks a port",
          past in select([f"{SCRIPTS}/_ports.py"], own).scripts and past not in adapter, adapter)
    directory, _, file_name = installed[0].rpartition("/")
    its_test = select([f"{directory}/_{file_name[:-len('.py')]}_suite.py"], own).scripts
    check("a change to the test file of that implementation alone runs the suite that loads it",
          its_test == [f"{SCRIPTS}/adapter_suites.py"], its_test)
    config_suite = f"{SCRIPTS}/_config_suite.py"
    check("a change to the test file of `config.py` alone runs that one self-test",
          select([config_suite], own).scripts == [config_suite], select([config_suite], own))
    print(f"{failures} failed" if failures else "every case holds")
    return 1 if failures else 0


def main(argv: List[str]) -> int:
    if argv == ["--self-test"]:
        try:
            stopped = wrong_version(ROOT)
        except local_python.CannotBuild as error:
            stopped = str(error)
        if stopped is not None:
            print(stopped, file=sys.stderr)
            return 2
        return self_test()
    if len(argv) == 2 and argv[0] == "--one" and not argv[1].startswith("-"):
        return one(argv[1], ROOT, this_repository)
    if any(word.startswith("-") for word in argv) and argv != ["--all"]:
        print((__doc__ or "").strip(), file=sys.stderr)
        return 2
    return answer(argv, ROOT, this_repository)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
