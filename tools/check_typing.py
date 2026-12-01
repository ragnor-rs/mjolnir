#!/usr/bin/env python3
"""Hold every tracked Python module to strict static typing, with no dynamic typing admitted.

Every tracked module is held to both of the properties below, and none is skipped:

- **mypy reports nothing** for it, at the flag set below: `--strict` plus every flag that
  forbids `Any`, the implicit kind included (`--disallow-any-expr`). A value parsed from JSON,
  YAML, a command line or a subprocess is typed by narrowing it where it is read, never by an
  assertion the checker takes on trust.
- **No escape hatch in its source.** `typing.Any`, `cast`, `no_type_check`, a star import from
  `typing`, a `# type: ignore` comment and a `# mypy:` inline configuration comment each switch
  the checker off for some span of code, or hide that they do, and a gate that admitted them would
  hold only what nobody chose to exempt.

⛔ **There is no exemption, and a carrier for one reddens.** The flag set is carried here and
nowhere else, and mypy is invoked with its configuration file switched off and handed every
tracked module. A change that brings a skip back reddens before it could be relied on: a tracked
mypy configuration file (`mypy.ini`, `.mypy.ini`, a `[mypy…]` section of `setup.cfg` or
`tox.ini`, anything under `tool.mypy` in `pyproject.toml`), the retired baseline file
`tools/typing-baseline.txt` even when empty, and a flag in the set below that excludes a module or
stops following its imports.

⛔ **The checker's version is the workflow's pin**, read from `.github/workflows/type-check.yml`.
A run under any other installed version stops rather than reporting a verdict, because a
checker that moved under the gate reddens a tree nobody changed.

⛔ **The repository has one Python version, stated in `.python-version`.** mypy checks against it,
and a run under any other interpreter stops rather than reporting a verdict. Every job of every
workflow that runs Python is held to installing that version through `actions/setup-python` with
`python-version-file: .python-version` before its first Python command. A workflow reddens where
it states a `python-version` of its own, where a job runs Python with no such step or before it,
or where it calls an interpreter by a versioned name or by a path. Python is counted by name, by a
`shell: python` key, and by a command whose first word is a `.py` script. The one copy outside the
file, the install requirement in `README.md`, reddens unless every `Python 3.N` it names is that
version.

Usage:
    check_typing.py              hold every tracked module
    check_typing.py --self-test  assert the check reddens on each planted violation and stays
                                 green on each planted pass, then hold every tracked module

Exit status: 0 held, 1 a module fails, 2 the check could not run.
"""

from __future__ import annotations

import ast
import io
import os
import re
import subprocess
import sys
import tempfile
import tokenize
from dataclasses import dataclass, field
from importlib import metadata

RETIRED_BASELINE = "tools/typing-baseline.txt"
WORKFLOW = ".github/workflows/type-check.yml"
WORKFLOW_DIR = ".github/workflows/"
VERSION_FILE = ".python-version"

# Where a module's sibling imports resolve: every script here imports its siblings by bare name
# after putting its own directory on `sys.path`, so the checker is handed the same directories.
SEARCH_PATH = (
    "plugins/mjolnir/scripts",
    "plugins/mjolnir/scripts/adapters",
    "plugins/mjolnir/scripts/destinations",
    "plugins/mjolnir/scripts/runs",
)

FLAGS = (
    "--strict",
    "--disallow-any-expr",
    "--disallow-any-explicit",
    "--disallow-any-decorated",
    "--disallow-any-unimported",
    "--warn-return-any",
    "--no-error-summary",
    "--no-color-output",
    "--show-error-codes",
    "--no-pretty",
)

TYPING_MODULES = frozenset({"typing", "typing_extensions"})
FORBIDDEN_NAMES = frozenset({"Any", "cast", "no_type_check"})
FORBIDDEN_COMMENT = re.compile(r"#\s*(?:type:\s*ignore|mypy\s*:)")
ERROR_LINE = re.compile(r"^(?P<path>[^:\n]+\.py):(?P<line>\d+):(?:\d+:)? error: (?P<text>.*)$")
PIN = re.compile(r"mypy==(?P<version>[0-9][0-9A-Za-z.]*)")

# Where a skip could be carried. mypy reads none of these while this script switches its
# configuration file off, and each is refused anyway: a section nobody reads is one flag away from
# being read, and a reader of the tree takes it for what the gate does.
CONFIG_FILES = frozenset({"mypy.ini", ".mypy.ini"})
INI_SECTION = re.compile(r"^\s*\[\s*mypy\b", re.MULTILINE)
SECTION_FILES = frozenset({"setup.cfg", "tox.ini", "pyproject.toml"})
# A TOML table header, and a key line: the key's dotted path is read up to its `=`.
TOML_HEADER = re.compile(r"^\s*\[\[?(?P<path>[^\]]*)\]\]?")
TOML_KEY = re.compile(r"^\s*(?P<path>[A-Za-z0-9_\-.\"' ]+?)\s*=")
# Flags that leave a module, or what it imports, unchecked.
SKIPPING_FLAGS = ("--exclude", "--follow-imports", "--ignore-missing-imports")
# The target mypy checks against is the version file's, so a flag stating one is a second source.
TARGET_FLAG = "--python-version"

# The one line `.python-version` holds: a major and a minor version, which is what both
# `actions/setup-python` and mypy's `--python-version` take.
VERSION_LINE = re.compile(r"^3\.\d+$")
# What a workflow's lines are read for. A comment line is skipped, and a command is a `run:`
# value or a line of a `run:` block.
SETUP_PYTHON = re.compile(r"^\s*(?:-\s+)?uses:\s*actions/setup-python@")
FROM_VERSION_FILE = re.compile(r"^\s*python-version-file:\s*([\"']?)\.python-version\1\s*$")
VERSION_KEY = re.compile(r"^\s*(?:-\s+)?python-version:")
RUN_KEY = re.compile(r"^\s*(?:-\s+)?run:(?P<value>.*)$")
SHELL_PYTHON = re.compile(r"^\s*(?:-\s+)?shell:\s*python\b")
# A job's own key, two columns under `jobs:`.
JOB_KEY = re.compile(r"^  (?P<name>[A-Za-z0-9_-]+):\s*$")
PYTHON_CALL = re.compile(r"\bpython(?:3(?:\.\d+)?)?\b")
VERSIONED_CALL = re.compile(r"\bpython3\.\d+\b")
PATH_CALL = re.compile(r"(?<![\w.-])\S*/python(?:3(?:\.\d+)?)?\b")

# The one document that states the version to an adopter, and how it names it: each
# `Python 3.N` it carries must be the version file's.
REQUIREMENT_DOC = "README.md"
REQUIREMENT = re.compile(r"\bPython (3\.\d+)\b")


class CannotRun(Exception):
    """The check has no verdict to give: a reading it needs could not be taken."""


@dataclass
class Measurement:
    """What the checker and the scan found, per module path."""

    errors: dict[str, list[str]] = field(default_factory=dict)
    escapes: dict[str, list[str]] = field(default_factory=dict)


# --- the escape-hatch scan ------------------------------------------------------------------


def escapes(source: str) -> list[str]:
    """Every escape hatch in one module's source, as `line N: what`."""
    found: list[str] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return [f"line {error.lineno}: does not parse ({error.msg})"]
    aliases = set(TYPING_MODULES)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in TYPING_MODULES:
                    aliases.add(alias.asname or alias.name)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in TYPING_MODULES:
            for alias in node.names:
                if alias.name in FORBIDDEN_NAMES or alias.name == "*":
                    found.append(f"line {node.lineno}: imports {node.module}.{alias.name}")
        elif (
            isinstance(node, ast.Attribute)
            and node.attr in FORBIDDEN_NAMES
            and isinstance(node.value, ast.Name)
            and node.value.id in aliases
        ):
            found.append(f"line {node.lineno}: uses {node.value.id}.{node.attr}")
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT and FORBIDDEN_COMMENT.search(token.string):
                found.append(f"line {token.start[0]}: carries `{token.string.strip()}`")
    except (tokenize.TokenError, SyntaxError) as error:
        found.append(f"does not tokenize ({error})")
    return found


# --- the readings ---------------------------------------------------------------------------


def git(root: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)


def tracked_files(root: str) -> list[str]:
    listing = git(root, "ls-files", "-z")
    if listing.returncode != 0:
        raise CannotRun(f"`git ls-files` failed: {listing.stderr.strip()}")
    return sorted(path for path in listing.stdout.split("\0") if path)


def skip_carriers(root: str, files: list[str]) -> list[str]:
    """Every file among `files` that carries, or once carried, a way of skipping a module."""
    problems: list[str] = []
    for path in files:
        name = os.path.basename(path)
        if path == RETIRED_BASELINE:
            problems.append(
                f"{path}: the retired baseline is back; no module is exempt from this check"
            )
        elif name in CONFIG_FILES:
            problems.append(f"{path}: a mypy configuration file; the flag set is this script's")
        elif name in SECTION_FILES:
            try:
                with open(os.path.join(root, path), encoding="utf-8") as handle:
                    text = handle.read()
            except (OSError, UnicodeDecodeError) as error:
                problems.append(f"{path}: could not be read for a mypy section ({error})")
                continue
            found = toml_mypy(text) if name == "pyproject.toml" else bool(INI_SECTION.search(text))
            if found:
                problems.append(f"{path}: carries a mypy section; the flag set is this script's")
    return problems


def toml_path(raw: str) -> str:
    """A TOML dotted path with its spacing and quoting taken out: `tool . "mypy"` is `tool.mypy`."""
    return ".".join(part.strip().strip("\"'") for part in raw.split("."))


def toml_mypy(text: str) -> bool:
    """Whether a TOML document states anything under `tool.mypy`, by header or by dotted key.

    The document is read a line at a time, keeping the current table: a header naming
    `tool.mypy…`, and a key whose path joined onto the current table reaches `tool.mypy`, are
    each a mypy section, so `[tool]` with `mypy = …` and a root `tool.mypy.x = …` are found.
    """
    table = ""
    for line in text.splitlines():
        header = TOML_HEADER.match(line)
        if header:
            table = toml_path(header.group("path"))
            full = table
        else:
            key = TOML_KEY.match(line)
            if not key:
                continue
            full = ".".join(part for part in (table, toml_path(key.group("path"))) if part)
        if full == "tool.mypy" or full.startswith("tool.mypy."):
            return True
    return False


def flag_problems(flags: tuple[str, ...]) -> list[str]:
    """Every flag in `flags` that leaves a module unchecked or states a second target."""
    problems: list[str] = []
    for flag in flags:
        if any(flag == skip or flag.startswith(f"{skip}=") for skip in SKIPPING_FLAGS):
            problems.append(
                f"tools/check_typing.py: the flag set carries `{flag}`, which leaves a module "
                "unchecked"
            )
        elif flag == TARGET_FLAG or flag.startswith(f"{TARGET_FLAG}="):
            problems.append(
                f"tools/check_typing.py: the flag set carries `{flag}`; the target is "
                f"{VERSION_FILE}'s"
            )
    return problems


def pinned_python(root: str, files: list[str]) -> str:
    """The repository's one Python version, read from the tracked version file."""
    if VERSION_FILE not in files:
        raise CannotRun(f"{VERSION_FILE} is not tracked, so no Python version is stated")
    try:
        with open(os.path.join(root, VERSION_FILE), encoding="utf-8") as handle:
            lines = [line.strip() for line in handle.read().splitlines() if line.strip()]
    except (OSError, UnicodeDecodeError) as error:
        raise CannotRun(f"{VERSION_FILE} could not be read ({error})")
    if len(lines) != 1 or not VERSION_LINE.match(lines[0]):
        raise CannotRun(f"{VERSION_FILE} must hold one MAJOR.MINOR line; it holds {lines}")
    return lines[0]


def running_python() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}"


def held_interpreter(root: str, files: list[str], running: str) -> str:
    """The stated version, once the interpreter `running` is shown to be it."""
    version = pinned_python(root, files)
    if running != version:
        raise CannotRun(f"this interpreter is Python {running} and {VERSION_FILE} states {version}")
    return version


@dataclass
class _Job:
    """What one job of a workflow was read to hold: each job starts on a fresh runner."""

    name: str
    setups: list[int] = field(default_factory=list)
    first_call: int | None = None


def _python_call(command: str) -> bool:
    """Whether a step's command starts Python: by name, by path, or as a script run directly."""
    words = command.split()
    return bool(PYTHON_CALL.search(command)) or bool(words and words[0].endswith(".py"))


def workflow_problems(path: str, text: str) -> list[str]:
    """Every way one workflow's Python could differ from the version file's, job by job."""
    problems: list[str] = []
    jobs: list[_Job] = []
    from_file = 0
    setups_total = 0
    block_column: int | None = None
    in_jobs = False
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            in_jobs = stripped == "jobs:"
            block_column = None
            continue
        job = JOB_KEY.match(line)
        if in_jobs and job:
            jobs.append(_Job(job.group("name")))
            block_column = None
            continue
        if block_column is not None and indent <= block_column:
            block_column = None
        command: str | None = None
        run = RUN_KEY.match(line)
        if run:
            raw: str = run.group("value")
            value = raw.strip()
            if value.startswith(("|", ">")):
                block_column = line.index("run:")
            else:
                command = value
        elif block_column is not None:
            command = stripped
        if not jobs:
            jobs.append(_Job(""))
        current = jobs[-1]
        if SETUP_PYTHON.match(line):
            current.setups.append(number)
            setups_total += 1
        if FROM_VERSION_FILE.match(line):
            from_file += 1
        if VERSION_KEY.match(line):
            problems.append(
                f"{path}: line {number} states `python-version`; the version is {VERSION_FILE}'s"
            )
        called = SHELL_PYTHON.match(line) is not None or (
            command is not None and _python_call(command)
        )
        if called and current.first_call is None:
            current.first_call = number
        if command is not None and VERSIONED_CALL.search(command):
            problems.append(
                f"{path}: line {number} calls a versioned interpreter; the version is "
                f"{VERSION_FILE}'s"
            )
        if command is not None and PATH_CALL.search(command):
            problems.append(
                f"{path}: line {number} calls an interpreter by its path, past the version "
                "setup-python installs"
            )
    for current in jobs:
        where = f"job `{current.name}`" if current.name else "it"
        if current.first_call is not None and not current.setups:
            problems.append(
                f"{path}: {where} runs Python (line {current.first_call}) with no "
                "actions/setup-python step, so the runner image decides the version"
            )
        elif current.first_call is not None and current.setups[0] > current.first_call:
            problems.append(
                f"{path}: {where} runs Python (line {current.first_call}) before its "
                f"actions/setup-python step (line {current.setups[0]})"
            )
    if setups_total != from_file:
        problems.append(
            f"{path}: {setups_total} actions/setup-python step(s) and {from_file} reading "
            f"`python-version-file: {VERSION_FILE}`; each step must read it"
        )
    return problems


def requirement_problems(path: str, text: str, version: str) -> list[str]:
    """Whether the install requirement names the version file's version, and only that one."""
    named = sorted({str(match.group(1)) for match in REQUIREMENT.finditer(text)})
    if named == [version]:
        return []
    return [
        f"{path}: names Python {', '.join(named) or 'no version'} as the requirement; "
        f"{VERSION_FILE} states {version}"
    ]


def workflows_problems(root: str, files: list[str]) -> list[str]:
    problems: list[str] = []
    for path in files:
        if path.startswith(WORKFLOW_DIR) and path.endswith((".yml", ".yaml")):
            try:
                with open(os.path.join(root, path), encoding="utf-8") as handle:
                    problems.extend(workflow_problems(path, handle.read()))
            except (OSError, UnicodeDecodeError) as error:
                problems.append(f"{path}: could not be read for its Python version ({error})")
    return problems


def requirement_doc_problems(root: str, version: str) -> list[str]:
    try:
        with open(os.path.join(root, REQUIREMENT_DOC), encoding="utf-8") as handle:
            return requirement_problems(REQUIREMENT_DOC, handle.read(), version)
    except (OSError, UnicodeDecodeError) as error:
        return [f"{REQUIREMENT_DOC}: could not be read for its Python version ({error})"]


def pinned_version(root: str) -> str:
    try:
        with open(os.path.join(root, WORKFLOW), encoding="utf-8") as handle:
            text = handle.read()
    except OSError as error:
        raise CannotRun(f"{WORKFLOW} could not be read ({error}), so no checker version is pinned")
    pins = {match.group("version") for match in PIN.finditer(text)}
    if len(pins) != 1:
        raise CannotRun(f"{WORKFLOW} pins {sorted(pins) or 'no'} mypy version; it must pin one")
    return pins.pop()


def installed_version() -> str:
    try:
        return metadata.version("mypy")
    except metadata.PackageNotFoundError:
        raise CannotRun(f"mypy is not installed for {sys.executable}")


def measure(root: str, modules: list[str], target: str) -> Measurement:
    """Run the checker over every module at once, against `target`, and scan each source."""
    result = Measurement()
    for path in modules:
        try:
            with open(os.path.join(root, path), encoding="utf-8") as handle:
                found = escapes(handle.read())
        except (OSError, UnicodeDecodeError) as error:
            found = [f"could not be read ({error})"]
        if found:
            result.escapes[path] = found
    env = dict(os.environ)
    env["MYPYPATH"] = os.pathsep.join(os.path.join(root, entry) for entry in SEARCH_PATH)
    command = [
        sys.executable, "-m", "mypy", "--config-file", "", "--cache-dir", os.devnull,
        *FLAGS, TARGET_FLAG, target, "--", *modules,
    ]
    run = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True)
    if run.returncode not in (0, 1):
        raise CannotRun(f"mypy exited {run.returncode}:\n{run.stdout}{run.stderr}")
    for line in run.stdout.splitlines():
        match = ERROR_LINE.match(line)
        if match:
            path = os.path.normpath(match.group("path"))
            result.errors.setdefault(path, []).append(
                f"line {match.group('line')}: {match.group('text')}"
            )
    if run.returncode == 1 and not result.errors:
        raise CannotRun(f"mypy failed and named no module:\n{run.stdout}{run.stderr}")
    return result


# --- the verdict ----------------------------------------------------------------------------


def judge(modules: list[str], found: Measurement, skips: list[str]) -> list[str]:
    """Every problem, one line each; an empty list is a held tree."""
    problems: list[str] = list(skips)
    for path in modules:
        for error in found.errors.get(path, []):
            problems.append(f"{path}: {error}")
        for escape in found.escapes.get(path, []):
            problems.append(f"{path}: escape hatch, {escape}")
    for path in sorted(set(found.errors) - set(modules)):
        problems.append(f"{path}: reported by mypy but not a tracked module")
    return problems


def hold(root: str) -> int:
    try:
        pin = pinned_version(root)
        have = installed_version()
        if have != pin:
            raise CannotRun(f"mypy {have} is installed and {WORKFLOW} pins {pin}")
        files = tracked_files(root)
        version = held_interpreter(root, files, running_python())
        modules = [path for path in files if path.endswith(".py")]
        if not modules:
            raise CannotRun("no tracked Python module: a check that holds nothing is no verdict")
        skips = (
            flag_problems(FLAGS)
            + skip_carriers(root, files)
            + workflows_problems(root, files)
            + requirement_doc_problems(root, version)
        )
        found = measure(root, modules, version)
    except CannotRun as error:
        print(f"Strict typing: no verdict. {error}", file=sys.stderr)
        return 2
    problems = judge(modules, found, skips)
    print(
        f"Strict typing, mypy {pin} on and against Python {version}: all {len(modules)} tracked "
        "modules checked, none skipped; every workflow read for its Python version."
    )
    for problem in problems:
        print(problem)
    return 1 if problems else 0


# --- the plants -----------------------------------------------------------------------------

PLANTS = {
    "clean.py": "def double(value: int) -> int:\n    return value * 2\n",
    "wrong.py": "def double(value: int) -> str:\n    return value * 2\n",
    "implicit.py": (
        "import json\n\n\ndef read(text: str) -> object:\n"
        "    parsed = json.loads(text)\n    return parsed\n"
    ),
    "explicit.py": "from typing import Any\n\n\ndef echo(value: Any) -> object:\n    return value\n",
    "casted.py": (
        "import typing\n\n\ndef as_int(value: object) -> int:\n"
        "    return typing.cast(int, value)\n"
    ),
    "ignored.py": "def double(value: int) -> str:\n    return value * 2  # type: ignore\n",
    "inline.py": "# mypy: ignore-errors\ndef double(value: int) -> str:\n    return value * 2\n",
    "unchecked.py": (
        "from typing import no_type_check\n\n\n@no_type_check\n"
        "def double(value: int) -> int:\n    return value * 2\n"
    ),
    "starred.py": "from typing import *\n\n\ndef double(value: int) -> int:\n    return value * 2\n",
    "narrowed.py": (
        "import json\n\n\ndef read(text: str) -> int:\n"
        "    parsed: object = json.loads(text)\n"
        "    if not isinstance(parsed, int):\n        raise ValueError(text)\n    return parsed\n"
    ),
}

# (what is asserted, the modules the case holds, red?)
CASES: tuple[tuple[str, tuple[str, ...], bool], ...] = (
    ("a clean module is held green", ("clean.py",), False),
    ("a type error reddens", ("wrong.py",), True),
    ("an implicit Any expression reddens", ("implicit.py",), True),
    ("a JSON value narrowed where it is read is green", ("narrowed.py",), False),
    ("an explicit Any reddens", ("explicit.py",), True),
    ("a cast reddens", ("casted.py",), True),
    ("a `# type: ignore` reddens", ("ignored.py",), True),
    ("a `# mypy:` inline comment reddens", ("inline.py",), True),
    ("a `no_type_check` reddens", ("unchecked.py",), True),
    ("a star import from typing reddens", ("starred.py",), True),
)

# (what is asserted, the file planted, its text, red?), each planted alone beside a clean module.
SKIP_CASES: tuple[tuple[str, str, str, bool], ...] = (
    ("the retired baseline brought back with an entry reddens",
     RETIRED_BASELINE, "plugins/mjolnir/scripts/config.py\n", True),
    ("the retired baseline brought back empty reddens", RETIRED_BASELINE, "", True),
    ("a mypy.ini reddens", "mypy.ini", "[mypy-config]\nignore_errors = True\n", True),
    ("a nested .mypy.ini reddens", "tools/.mypy.ini", "[mypy]\n", True),
    ("a setup.cfg mypy section reddens",
     "setup.cfg", "[metadata]\nname = x\n\n[mypy-config]\nignore_errors = True\n", True),
    ("a setup.cfg with no mypy section is green", "setup.cfg", "[metadata]\nname = x\n", False),
    ("a tox.ini mypy section reddens", "tox.ini", "[tox]\n\n[mypy]\nexclude = x\n", True),
    ("a pyproject.toml mypy override reddens",
     "pyproject.toml",
     '[project]\nname = "x"\n\n[[tool.mypy.overrides]]\nmodule = "config"\n'
     "ignore_errors = true\n", True),
    ("a pyproject.toml root dotted key under tool.mypy reddens",
     "pyproject.toml", "tool.mypy.ignore_errors = true\n", True),
    ("a pyproject.toml mypy key under [tool] reddens",
     "pyproject.toml", "[tool]\nmypy = { ignore_errors = true }\n", True),
    ("a pyproject.toml quoted, spaced dotted key under [tool] reddens",
     "pyproject.toml", '[tool]\n"mypy" . overrides = [{ module = "config" }]\n', True),
    ("a pyproject.toml with no mypy table is green",
     "pyproject.toml", '[project]\nname = "x"\n\n[tool.ruff]\nline-length = 100\n', False),
    ("a pyproject.toml naming mypy as a dependency is green",
     "pyproject.toml", '[dependency-groups]\nmypy = ["mypy==2.4.1"]\n', False),
)

# (what is asserted, the flag set, red?)
FLAG_CASES: tuple[tuple[str, tuple[str, ...], bool], ...] = (
    ("the flag set this script carries is green", FLAGS, False),
    ("an --exclude flag reddens", (*FLAGS, "--exclude", "config"), True),
    ("a --follow-imports=skip flag reddens", (*FLAGS, "--follow-imports=skip"), True),
    ("an --ignore-missing-imports flag reddens", (*FLAGS, "--ignore-missing-imports"), True),
    ("a --python-version flag reddens", (*FLAGS, "--python-version", "3.10"), True),
)

_CHECKOUT = "    steps:\n      - uses: actions/checkout@v4\n"
_SETUP = (
    "      - uses: actions/setup-python@v5\n        with:\n"
    "          python-version-file: .python-version\n"
)
_RUN = "      - run: python3 tools/check_typing.py --self-test\n"

# (what is asserted, the workflow's text, red?)
WORKFLOW_CASES: tuple[tuple[str, str, bool], ...] = (
    ("a workflow reading the version file before its Python is green",
     _CHECKOUT + _SETUP + _RUN, False),
    ("a workflow running no Python and installing none is green",
     _CHECKOUT + "      - run: echo nothing\n", False),
    ("a multi-line run block after the step is green",
     _CHECKOUT + _SETUP + "      - run: |\n          echo first\n          python3 x.py\n", False),
    ("a python-version comment line is green",
     _CHECKOUT + "      # python-version: 3.9 is a comment\n" + _SETUP + _RUN, False),
    ("a stated python-version reddens",
     _CHECKOUT + "      - uses: actions/setup-python@v5\n        with:\n"
     '          python-version: "3.12"\n' + _RUN, True),
    ("Python run with no setup step reddens", _CHECKOUT + _RUN, True),
    ("Python in a run block with no setup step reddens",
     _CHECKOUT + "      - run: |\n          echo first\n          python3 x.py\n", True),
    ("Python run before the setup step reddens", _CHECKOUT + _RUN + _SETUP, True),
    ("a setup step reading another file reddens",
     _CHECKOUT + "      - uses: actions/setup-python@v5\n        with:\n"
     "          python-version-file: other-version\n" + _RUN, True),
    ("a versioned interpreter call reddens",
     _CHECKOUT + _SETUP + "      - run: python3.12 tools/check_typing.py\n", True),
    ("an interpreter called by its path reddens",
     _CHECKOUT + _SETUP + "      - run: /usr/bin/python3 x.py\n", True),
    ("a step keyed `shell: python` with no setup step reddens",
     _CHECKOUT + "      - shell: python\n        run: print(1)\n", True),
    ("a script run directly with no setup step reddens",
     _CHECKOUT + "      - run: ./tools/check_typing.py --self-test\n", True),
    ("a step key after a run block is not read as its command",
     _CHECKOUT + "      - run: |\n          echo hi\n        working-directory: python3.12\n", False),
    ("a second job running Python with no setup step of its own reddens",
     "jobs:\n  a:\n    runs-on: x\n" + _CHECKOUT + _SETUP + _RUN
     + "  b:\n    runs-on: x\n" + _CHECKOUT + _RUN, True),
    ("two jobs each with their own setup step are green",
     "jobs:\n  a:\n    runs-on: x\n" + _CHECKOUT + _SETUP + _RUN
     + "  b:\n    runs-on: x\n" + _CHECKOUT + _SETUP + _RUN, False),
)

# (what is asserted, the requirement document's text, red?), against a version file of 3.14.
REQUIREMENT_CASES: tuple[tuple[str, str, bool], ...] = (
    ("an install requirement naming the version file's version is green",
     "You need Python 3.14 as `python3`.\n", False),
    ("an install requirement naming another version reddens",
     "You need Python 3.13 as `python3`.\n", True),
    ("an install requirement naming two versions reddens",
     "You need Python 3.14, or Python 3.9 on macOS.\n", True),
    ("an install requirement naming no version reddens", "You need `python3`.\n", True),
)

# (what is asserted, the version file's text or None for untracked, the interpreter, red?)
VERSION_CASES: tuple[tuple[str, str | None, str, bool], ...] = (
    ("a version file naming the running interpreter is green", "3.14\n", "3.14", False),
    ("a version file naming another interpreter gives no verdict", "3.14\n", "3.12", True),
    ("a version file with a patch level gives no verdict", "3.14.4\n", "3.14", True),
    ("a version file with two lines gives no verdict", "3.14\n3.13\n", "3.14", True),
    ("an untracked version file gives no verdict", None, "3.14", True),
)


def planted_version(text: str | None, running: str) -> list[str]:
    """What the version reading answers for one planted file, against a stated interpreter."""
    with tempfile.TemporaryDirectory() as planted:
        files: list[str] = []
        if text is not None:
            with open(os.path.join(planted, VERSION_FILE), "w", encoding="utf-8") as handle:
                handle.write(text)
            files.append(VERSION_FILE)
        try:
            held_interpreter(planted, files, running)
        except CannotRun as error:
            return [str(error)]
        return []


def planted_skips(name: str, text: str) -> list[str]:
    """What `skip_carriers` finds in a tree holding a clean module and the one planted file."""
    with tempfile.TemporaryDirectory() as planted:
        path = os.path.join(planted, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return skip_carriers(planted, ["clean.py", name])


def self_test(root: str) -> int:
    try:
        pin = pinned_version(root)
        have = installed_version()
        if have != pin:
            raise CannotRun(f"mypy {have} is installed and {WORKFLOW} pins {pin}")
        version = held_interpreter(root, tracked_files(root), running_python())
        with tempfile.TemporaryDirectory() as planted:
            for name, source in PLANTS.items():
                with open(os.path.join(planted, name), "w", encoding="utf-8") as handle:
                    handle.write(source)
            found = measure(planted, sorted(PLANTS), version)
    except CannotRun as error:
        print(f"Strict typing self-test: no verdict. {error}", file=sys.stderr)
        return 2
    outcomes: list[tuple[str, list[str], bool]] = []
    for what, modules, red in CASES:
        # Every plant is measured in one run; each case sees only its own modules' readings.
        own = Measurement(
            errors={path: lines for path, lines in found.errors.items() if path in modules},
            escapes={path: lines for path, lines in found.escapes.items() if path in modules},
        )
        outcomes.append((what, judge(list(modules), own, []), red))
    for what, name, text, red in SKIP_CASES:
        outcomes.append((what, planted_skips(name, text), red))
    for what, flags, red in FLAG_CASES:
        outcomes.append((what, flag_problems(flags), red))
    for what, text, red in WORKFLOW_CASES:
        outcomes.append((what, workflow_problems(f"{WORKFLOW_DIR}planted.yml", text), red))
    for what, version_text, running, red in VERSION_CASES:
        outcomes.append((what, planted_version(version_text, running), red))
    for what, text, red in REQUIREMENT_CASES:
        outcomes.append((what, requirement_problems(REQUIREMENT_DOC, text, "3.14"), red))
    failed = 0
    for what, problems, red in outcomes:
        ok = bool(problems) == red
        failed += 0 if ok else 1
        print(f"{'ok  ' if ok else 'FAIL'} {what}" + ("" if ok else f": {problems or 'green'}"))
    if failed:
        print(f"Strict typing self-test: {failed} of {len(outcomes)} cases failed.")
        return 1
    print(f"Strict typing self-test: all {len(outcomes)} cases held.")
    return hold(root)


def main(argv: list[str]) -> int:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if argv == ["--self-test"]:
        return self_test(root)
    if argv:
        print(__doc__, file=sys.stderr)
        return 2
    return hold(root)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
