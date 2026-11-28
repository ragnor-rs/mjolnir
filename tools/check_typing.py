#!/usr/bin/env python3
"""Hold every tracked Python module to strict static typing, with no dynamic typing admitted.

Three properties are held, and a module is either held to all three or named on the baseline:

- **mypy reports nothing** for it, at the flag set below: `--strict` plus every flag that
  forbids `Any`, the implicit kind included (`--disallow-any-expr`). A value parsed from JSON,
  YAML, a command line or a subprocess is typed by narrowing it where it is read, never by an
  assertion the checker takes on trust.
- **No escape hatch in its source.** `typing.Any`, `cast`, `no_type_check`, a star import from
  `typing`, a `# type: ignore` comment and a `# mypy:` inline configuration comment each switch
  the checker off for some span of code, or hide that they do, and a gate that admitted them would
  hold only what nobody chose to exempt.
- **It is not on the baseline**, which is `tools/typing-baseline.txt`: the modules that failed
  when the gate landed. The list only shrinks. A change that adds an entry to it reddens, a
  module on it that now passes both mypy and the scan reddens until its entry is removed, and an
  entry naming no tracked file reddens.

⛔ **The flag set is carried here and nowhere else.** mypy is invoked with its configuration
file switched off, so no `mypy.ini`, `setup.cfg` or `pyproject.toml` section can loosen a flag
or exempt a module behind this check's back; the one exemption is the baseline, which this check
reads and holds.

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

BASELINE = "tools/typing-baseline.txt"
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


class CannotRun(Exception):
    """The check has no verdict to give: a reading it needs could not be taken."""


@dataclass
class Measurement:
    """What the checker and the scan found, per module path, before the baseline is applied."""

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


def tracked_modules(root: str) -> list[str]:
    listing = git(root, "ls-files", "-z", "--", "*.py")
    if listing.returncode != 0:
        raise CannotRun(f"`git ls-files` failed: {listing.stderr.strip()}")
    return sorted(path for path in listing.stdout.split("\0") if path)


def baseline_entries(text: str) -> list[str]:
    """The module paths a baseline names, in its own order; blank and `#` lines are not entries."""
    entries: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            entries.append(stripped)
    return entries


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


def base_baseline(root: str) -> list[str] | None:
    """The baseline at the change's merge base, or None where there is no base to compare with.

    The base is the pull request's own (`GITHUB_BASE_REF`) where the host names one, and the
    remote's default branch otherwise. No base, or a base carrying no baseline file, leaves
    nothing to compare: the change that introduces the baseline adds every entry it has.
    """
    named = os.environ.get("GITHUB_BASE_REF", "")
    if named:
        candidate = f"origin/{named}"
    else:
        head = git(root, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
        if head.returncode != 0:
            return None
        candidate = head.stdout.strip().removeprefix("refs/remotes/")
    merge_base = git(root, "merge-base", "HEAD", candidate)
    if merge_base.returncode != 0:
        return None
    shown = git(root, "show", f"{merge_base.stdout.strip()}:{BASELINE}")
    if shown.returncode != 0:
        return None
    return baseline_entries(shown.stdout)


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


def judge(
    modules: list[str],
    found: Measurement,
    baseline: list[str],
    base: list[str] | None,
) -> list[str]:
    """Every problem, one line each; an empty list is a held tree."""
    problems: list[str] = []
    listed = set(baseline)
    for path in modules:
        if path in listed:
            continue
        for error in found.errors.get(path, []):
            problems.append(f"{path}: {error}")
        for escape in found.escapes.get(path, []):
            problems.append(f"{path}: escape hatch, {escape}")
    for path in sorted(set(found.errors) - set(modules)):
        problems.append(f"{path}: reported by mypy but not a tracked module")
    tracked = set(modules)
    seen: set[str] = set()
    for path in baseline:
        if path in seen:
            problems.append(f"{BASELINE}: names {path} twice")
        seen.add(path)
        if path not in tracked:
            problems.append(f"{BASELINE}: names {path}, which is not a tracked module")
        elif path not in found.errors and path not in found.escapes:
            problems.append(
                f"{BASELINE}: names {path}, which now passes; remove its entry so it stays held"
            )
    if base is not None:
        for path in sorted(listed - set(base)):
            problems.append(f"{BASELINE}: adds {path}; the baseline only shrinks")
    return problems


def hold(root: str) -> int:
    try:
        pin = pinned_version(root)
        have = installed_version()
        if have != pin:
            raise CannotRun(f"mypy {have} is installed and {WORKFLOW} pins {pin}")
        modules = tracked_modules(root)
        if not modules:
            raise CannotRun("no tracked Python module: a check that holds nothing is no verdict")
        try:
            with open(os.path.join(root, BASELINE), encoding="utf-8") as handle:
                baseline = baseline_entries(handle.read())
        except FileNotFoundError:
            baseline = []
        base = base_baseline(root)
        found = measure(root, modules)
    except CannotRun as error:
        print(f"Strict typing: no verdict. {error}", file=sys.stderr)
        return 2
    problems = judge(modules, found, baseline, base)
    held = len(modules) - len(baseline)
    print(f"Strict typing, mypy {pin}: {held} of {len(modules)} modules held, "
          f"{len(baseline)} on {BASELINE}.")
    if base is None:
        print("No baseline at a merge base to compare with, so no entry is read as added.")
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

# (what is asserted, the modules the case holds, its baseline, the base's baseline, red?)
CASES: tuple[tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...] | None, bool], ...] = (
    ("a clean module is held green", ("clean.py",), (), None, False),
    ("a type error reddens", ("wrong.py",), (), None, True),
    ("a type error on the baseline is not held", ("wrong.py",), ("wrong.py",), None, False),
    ("an implicit Any expression reddens", ("implicit.py",), (), None, True),
    ("a JSON value narrowed where it is read is green", ("narrowed.py",), (), None, False),
    ("an explicit Any reddens", ("explicit.py",), (), None, True),
    ("a cast reddens", ("casted.py",), (), None, True),
    ("a `# type: ignore` reddens", ("ignored.py",), (), None, True),
    ("a `# mypy:` inline comment reddens", ("inline.py",), (), None, True),
    ("a `no_type_check` reddens", ("unchecked.py",), (), None, True),
    ("a star import from typing reddens", ("starred.py",), (), None, True),
    ("a passing module left on the baseline reddens", ("clean.py",), ("clean.py",), None, True),
    ("a baselined module mypy passes but an escape hatch holds stays listed",
     ("casted.py",), ("casted.py",), None, False),
    ("an entry added to the baseline reddens",
     ("clean.py", "wrong.py"), ("wrong.py",), (), True),
    ("an entry kept from the base is green",
     ("clean.py", "wrong.py"), ("wrong.py",), ("wrong.py",), False),
    ("an entry removed since the base is green", ("clean.py",), (), ("wrong.py",), False),
    ("an entry naming no tracked module reddens", ("clean.py",), ("gone.py",), None, True),
    ("an entry named twice reddens",
     ("wrong.py",), ("wrong.py", "wrong.py"), ("wrong.py",), True),
)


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
    failed = 0
    for what, modules, baseline, base, red in CASES:
        # Every plant is measured in one run; each case sees only its own modules' readings.
        own = Measurement(
            errors={path: lines for path, lines in found.errors.items() if path in modules},
            escapes={path: lines for path, lines in found.escapes.items() if path in modules},
        )
        problems = judge(list(modules), own, list(baseline), None if base is None else list(base))
        ok = bool(problems) == red
        failed += 0 if ok else 1
        print(f"{'ok  ' if ok else 'FAIL'} {what}" + ("" if ok else f": {problems or 'green'}"))
    if failed:
        print(f"Strict typing self-test: {failed} of {len(CASES)} cases failed.")
        return 1
    print(f"Strict typing self-test: all {len(CASES)} cases held.")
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
