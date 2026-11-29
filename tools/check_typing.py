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

The checker targets Python 3.10, the lowest version mypy accepts. What it cannot see is a
construct that type-checks there and fails at runtime under an older interpreter a hook is
started with; what this repository's modules owe that interpreter is stated with the check, in
`docs/single-source-of-truth.md § Strict typing`.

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
    "--python-version",
    "3.10",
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
    """Every flag in `flags` that leaves a module, or what it imports, unchecked."""
    return [
        f"tools/check_typing.py: the flag set carries `{flag}`, which leaves a module unchecked"
        for flag in flags
        if any(flag == skip or flag.startswith(f"{skip}=") for skip in SKIPPING_FLAGS)
    ]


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


def measure(root: str, modules: list[str]) -> Measurement:
    """Run the checker over every module at once and scan each module's source."""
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
        *FLAGS, "--", *modules,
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
        modules = [path for path in files if path.endswith(".py")]
        if not modules:
            raise CannotRun("no tracked Python module: a check that holds nothing is no verdict")
        skips = flag_problems(FLAGS) + skip_carriers(root, files)
        found = measure(root, modules)
    except CannotRun as error:
        print(f"Strict typing: no verdict. {error}", file=sys.stderr)
        return 2
    problems = judge(modules, found, skips)
    print(f"Strict typing, mypy {pin}: all {len(modules)} tracked modules checked, none skipped.")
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
)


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
        with tempfile.TemporaryDirectory() as planted:
            for name, source in PLANTS.items():
                with open(os.path.join(planted, name), "w", encoding="utf-8") as handle:
                    handle.write(source)
            found = measure(planted, sorted(PLANTS))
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
