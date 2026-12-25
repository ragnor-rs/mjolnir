#!/usr/bin/env python3
"""List every script mjolnir runs in a project, with the stated checker's verdict on each.

The rule is `plugins/mjolnir/config/schema.md § 54 → The inventory of what a
project runs`, which states it and the argument behind it. Neither is restated
here.

⛔ **This module never judges a type error.** The checker § 54's key states is the
judge, run once per entry at the code root. What this module holds is the part a
carrier can: which script each command the configuration names runs, which of the
project's own skill and hook scripts exist, which checker entry covers each, and
which script the checker's own output names. A script nothing checked is never
listed as one that passed.

Usage:
    inventory.py [--skills-root DIR] [--root DIR] [--no-check]
                                    list every script, each with its verdict
    inventory.py --self-test        plant each verdict and assert the listing

Exit status: 0 every script the project runs passes its checker; 1 a script
fails, or is covered by no checker; 2 the configuration could not be read; 4
nothing fails, and some verdict could not be established (a checker that could
not start, a red run naming no script, a script that is not in the tree, or
`--no-check`).
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser

CITATION = "§ 54"

# Where a script comes from: a configuration key, one of the project's own
# skills, or one of its harness hooks.
CONFIGURATION, SKILL, HOOK = "configuration", "skill", "hook"

# The verdicts. ⛔ Only `passes` is a pass; every other one is either a finding
# (`fails`, `uncovered`) or a reading this run could not take.
PASSES, FAILS, UNCOVERED = "passes", "fails", "uncovered"
UNATTRIBUTED, NOT_RUN, NOT_CHECKED = "unattributed", "not run", "not checked"
MISSING, UNRESOLVED, OUTSIDE = "missing", "unresolved", "outside the code root"
NOT_SCRIPT, TOOLKIT = "not a script", "toolkit"
UNREAD = (UNATTRIBUTED, NOT_RUN, NOT_CHECKED, MISSING, UNRESOLVED)

# The words an interpreter takes before the script it runs, which are not the script.
INTERPRETER_SUBCOMMANDS = ("run",)
# Per language: the options that hand the interpreter an inline program rather
# than a file, and the options that take the next word as their value. ⛔ Read
# only before the script: after it, every word is the script's own argument.
INLINE_OPTIONS = {
    "python": ("-c",), "javascript": ("-e", "--eval", "-p", "--print"),
    "typescript": ("-e", "--eval", "-p", "--print"), "ruby": ("-e",),
    "perl": ("-e", "-E"), "php": ("-r",), "shell": ("-c",), "lua": ("-e",),
}
VALUE_OPTIONS = {
    "python": ("-W", "-X", "--check-hash-based-pycs"),
    "javascript": ("-r", "--require", "--import", "--loader", "--experimental-loader",
                   "--env-file", "--conditions", "-C"),
    "typescript": ("-r", "--require", "--import", "--loader", "--tsconfig"),
    "ruby": ("-I", "-r", "-C"), "perl": ("-I",), "php": ("-c", "-d"), "lua": ("-l",),
    "shell": ("-o", "+o"),
}
VARIABLE = re.compile(r"\$\{?[A-Za-z_]")
# A checker's line naming a file it found an error in: a line opening with
# `path:line` (mypy, pyright, pyre and most linters) or `path: line N` (this
# repository's own gate), and not a `note:` or `warning:` line. A path with no
# extension is read too, so an extensionless script can be named; it counts as
# naming a file only where it matches a listed script or carries a `/` or an
# extension. ⚠️ A checker printing another form leaves its red run
# unattributed, never a pass.
NAMED_FILE = re.compile(r"^\s*(?P<path>[^\s:'\"()]*[./][^\s:'\"()]*|[^\s:'\"()]+):\s*(?:line\s+)?\d+")
NOT_AN_ERROR = re.compile(r"\b(?:note|warning):", re.IGNORECASE)
NOT_STARTED = (126, 127)


class InventoryError(Exception):
    """A tree this module cannot list, named so the role can say why."""


@dataclass
class Entry:
    """One script the project runs, or one command that runs none."""

    source: str
    script: str | None
    command: str | None = None
    language: str | None = None
    named_by: list[str] = field(default_factory=list)
    verdict: str = NOT_CHECKED
    errors: int | None = None
    detail: str = ""

    def as_block(self) -> reader.Block:
        named: list[reader.Value] = list(self.named_by)
        return {
            "source": self.source,
            "script": self.script,
            "command": self.command,
            "language": self.language,
            "named_by": named,
            "verdict": self.verdict,
            "errors": self.errors,
            "detail": self.detail,
        }


# --- what a command runs ----------------------------------------------------


@dataclass
class Resolved:
    """What one command opens: a script, or a program that is none."""

    script: str | None
    language: str | None
    verdict: str | None
    detail: str


def _module_file(module: str, root: str) -> str | None:
    """The file `python -m <module>` runs, where it is in the tree."""
    base = os.path.join(root, *module.split("."))
    for candidate in (base + ".py", os.path.join(base, "__main__.py")):
        if os.path.isfile(candidate):
            return candidate
    return None


def _script_after(first: str, rest: list[str], language: str, root: str) -> tuple[str | None, str]:
    """The script an interpreter is handed, read option by option up to it.

    Returns the script, or None with why: an inline program, a module that is
    not a file in the tree, or no script at all.
    """
    index = 0
    while index < len(rest):
        word = rest[index]
        if word in INLINE_OPTIONS.get(language, ()):
            return None, f"`{first}` runs an inline program, not a file"
        if word == "-m" and language == "python":
            module = rest[index + 1] if index + 1 < len(rest) else ""
            found = _module_file(module, root) if module else None
            if found is None:
                return None, f"`-m {module}` names a module that is not a file in the tree"
            return found, ""
        if word.startswith("-") or word in INTERPRETER_SUBCOMMANDS:
            index += 2 if word in VALUE_OPTIONS.get(language, ()) else 1
            continue
        return word, ""
    return None, f"`{first}` is handed no script"


def resolve(part: str, root: str, project: str | None = None) -> list[Resolved]:
    """What one command, split at its separators, runs at `root`.

    `project` is the directory the harness's `$CLAUDE_PROJECT_DIR` names, the
    skills root; `root` where omitted.
    """
    out: list[Resolved] = []
    for one in reader.COMMAND_SEPARATORS.sub("\n", part).splitlines():
        words = reader.opening_words(one)
        if not words:
            continue
        first = words[0]
        if os.path.basename(first) in reader.SHELLS and "-c" in words[1:]:
            inner = words[words.index("-c") + 1:]
            if inner:
                out.extend(resolve(inner[0], root, project))
            continue
        language = reader.interpreter_language(first)
        script: str | None
        if language is not None:
            found_script, detail = _script_after(first, words[1:], language, root)
            if found_script is None:
                out.append(Resolved(None, language, NOT_SCRIPT, detail))
                continue
            script = found_script
        elif "/" in first or os.path.splitext(first)[1].lower() in reader.SCRIPT_EXTENSIONS:
            script = first
        else:
            out.append(Resolved(None, None, NOT_SCRIPT,
                                f"`{first}` is a program or a builtin, not a script file"))
            continue
        if reader.toolkit_own(script) or reader.toolkit_own(first):
            out.append(Resolved(script, reader.script_language(script, language), TOOLKIT,
                                "the toolkit's own, held to the toolkit's own gate"))
            continue
        script = reader.with_project_dir(script, project or root)
        if VARIABLE.search(script):
            out.append(Resolved(script, reader.script_language(script, language), UNRESOLVED,
                                "the path names a variable this listing cannot resolve"))
            continue
        absolute = os.path.normpath(script if os.path.isabs(script) else os.path.join(root, script))
        relative = os.path.relpath(absolute, root)
        if relative.startswith(os.pardir):
            out.append(Resolved(absolute, reader.script_language(absolute, language), OUTSIDE,
                                "the script is outside the code root, so it is not the "
                                "project's to check"))
            continue
        if not os.path.isfile(absolute):
            out.append(Resolved(relative, reader.script_language(relative, language), MISSING,
                                "no such file in the tree"))
            continue
        out.append(Resolved(relative, reader.script_language(absolute, language), None, ""))
    return out


# --- where the commands are -------------------------------------------------


def configuration_commands(data: reader.Value) -> list[tuple[str, str, bool]]:
    """Every string in the configuration, with its key and whether a command sits there."""
    found: list[tuple[str, str, bool]] = []

    def walk(node: reader.Value, at: str, key: str) -> None:
        if isinstance(node, dict):
            for name, child in node.items():
                walk(child, f"{at}.{name}" if at else str(name), str(name))
        elif isinstance(node, list):
            for index, child in enumerate(node):
                walk(child, f"{at}[{index}]", key)
        elif isinstance(node, str):
            found.append((at, node, key in reader.COMMAND_KEYS))

    walk(data, "", "")
    return found


# --- the listing ------------------------------------------------------------


# Characters a glob or a pattern carries and a script path does not.
PATTERN_CHARACTERS = re.compile(r"[*?\[\]^$()|{}]")


def runs_outside_command_key(command: str, script: str) -> bool:
    """Whether a string outside a command key runs `script`, by § 54's own reading.

    A lone path, a glob or a pattern names a path rather than running one, and
    a word an interpreter is handed in prose is no script: only a file with a
    script's extension, followed by arguments or handed to an interpreter,
    counts.
    """
    if PATTERN_CHARACTERS.search(script) or PATTERN_CHARACTERS.search((command.split() or [""])[0]):
        return False
    if os.path.splitext(script)[1].lower() not in reader.SCRIPT_EXTENSIONS:
        return False
    return len(reader.command_words(command)) > 1


def listing(resolved: reader.Config, root: str) -> tuple[list[Entry], list[str]]:
    """Every script the project runs, each once, and what could not be read.

    The configuration's commands are resolved at the code root, where a role
    runs them. The hooks and the skills are read under the skills root, the
    project directory the harness runs in, and their paths are then stated
    relative to the code root like every other entry's.
    """
    project = os.path.abspath(resolved.skills_root)
    by_script: dict[str, Entry] = {}
    by_command: dict[str, Entry] = {}
    entries: list[Entry] = []
    skill_key = f"{reader.SKILLS_DIRECTORY} (the project's own skill)"

    def at_root(path: str, base: str) -> str:
        return os.path.relpath(os.path.normpath(os.path.join(base, path)), root)

    def add(source: str, key: str, command: str, as_command: bool, base: str) -> None:
        for one in resolve(command, base, project):
            if one.verdict == NOT_SCRIPT:
                # ⛔ A non-script is listed only where a command sits: anywhere else
                # the string is prose, a label or a path, and listing it would read
                # every sentence of the configuration as a program.
                if not as_command:
                    continue
                entry = by_command.get(command)
                if entry is None:
                    entry = Entry(source, None, command=command, language=one.language,
                                  verdict=NOT_SCRIPT, detail=one.detail)
                    by_command[command] = entry
                    entries.append(entry)
                if key not in entry.named_by:
                    entry.named_by.append(key)
                continue
            script = one.script or ""
            if not as_command and not runs_outside_command_key(command, script):
                continue
            if one.verdict in (None, MISSING) and base != root:
                script = at_root(script, base)
            entry = by_script.get(script)
            if entry is None:
                entry = Entry(source, script, language=one.language,
                              verdict=one.verdict or NOT_CHECKED, detail=one.detail)
                by_script[script] = entry
                entries.append(entry)
            if key not in entry.named_by:
                entry.named_by.append(key)

    for key, command, as_command in configuration_commands(resolved.data):
        add(CONFIGURATION, key, command, as_command, root)
    hooks, unread = reader.hook_commands(project)
    for key, command in hooks:
        add(HOOK, key, command, True, project)
    for found in reader.skill_scripts(project):
        script = at_root(found, project)
        if script in by_script:
            by_script[script].named_by.append(skill_key)
            continue
        entry = Entry(SKILL, script,
                      language=reader.script_language(os.path.join(project, found), None),
                      named_by=[skill_key])
        by_script[script] = entry
        entries.append(entry)
    return entries, unread


# --- the verdicts -----------------------------------------------------------


@dataclass
class CheckerRun:
    """One checker entry, run once at the code root."""

    started: bool
    exit: int | None
    named: list[str]
    output: str

    def errors_for(self, script: str) -> int:
        """How many error lines name `script`: by its path, or by a path ending it.

        ⚠️ A checker prints paths relative to the directory it runs in, which
        is not the code root where its command changes directory first, so a
        named path that is a trailing part of the script's own path names it.
        Two scripts sharing that trailing part are both counted, which errs
        towards a failure and never towards a pass.
        """
        return sum(
            1 for path in self.named
            if path == script or script.endswith(os.sep + path)
        )

    def names_a_file(self) -> bool:
        """Whether any error line names something shaped like a file.

        ⛔ A bare word before `:N` (`Took: 12`) is matched only against a listed
        script, never read as the run having named other files: that reading
        is what lets an unnamed script pass a red run.
        """
        return any(os.sep in path or os.path.splitext(path)[1] for path in self.named)


def covers(paths: list[str], script: str) -> bool:
    """Whether an entry's paths cover `script`, both relative to the code root.

    ⛔ A script above the code root (`../`) is covered only by a path that
    names `..` itself: the checker runs at the code root, so `.` or a glob
    there never reads it.
    """
    above = script.startswith(os.pardir + os.sep)
    for path in paths:
        clean = os.path.normpath(path).rstrip("/")
        if above and not clean.startswith(os.pardir):
            continue
        if clean in (".", ""):
            return True
        if script == clean or script.startswith(clean + "/") or fnmatch.fnmatch(script, path):
            return True
    return False


def run_checker(command: str, root: str) -> CheckerRun:
    try:
        done = subprocess.run(command, shell=True, cwd=root, capture_output=True, text=True,
                              check=False)
    except OSError as error:
        return CheckerRun(False, None, [], str(error))
    output = done.stdout + done.stderr
    if done.returncode in NOT_STARTED:
        return CheckerRun(False, done.returncode, [], output)
    real_root = os.path.realpath(root)
    named: list[str] = []
    for line in output.splitlines():
        match = NAMED_FILE.match(line)
        if match is None or NOT_AN_ERROR.search(line):
            continue
        path = match.group("path")
        if os.path.isabs(path):
            path = os.path.relpath(os.path.realpath(path), real_root)
        named.append(os.path.normpath(path))
    return CheckerRun(True, done.returncode, named, output)


def judge(resolved: reader.Config, entries: list[Entry], root: str, *, run: bool) -> list[str]:
    """Give each listed script its verdict, and return a line per checker entry run."""
    carrier = resolved.get(reader.TYPE_CHECK_CARRIER)
    checkers = {
        reader.as_text(block.get("language")).lower(): block
        for block in reader.as_blocks(resolved.get(reader.TYPE_CHECK_CHECKERS))
    } if carrier == reader.TYPE_CHECK_CHECKER else {}
    runs: dict[str, CheckerRun] = {}
    lines: list[str] = []
    for entry in entries:
        if entry.script is None or entry.verdict != NOT_CHECKED:
            continue
        language = (entry.language or "").lower()
        if carrier != reader.TYPE_CHECK_CHECKER:
            entry.verdict = UNCOVERED
            entry.detail = (
                f"the project opted out (`{reader.TYPE_CHECK_CARRIER}: none`)"
                if carrier == "none"
                else f"`{reader.TYPE_CHECK_KEY}` is not stated"
            )
            continue
        checker = checkers.get(language)
        if checker is None:
            entry.verdict = UNCOVERED
            entry.detail = (
                f"`{reader.TYPE_CHECK_CHECKERS}` has no entry for {language}"
                if language else "its language could not be read, so no entry covers it"
            )
            continue
        paths = reader.as_texts(checker.get("paths"))
        if not covers(paths, entry.script):
            entry.verdict = UNCOVERED
            entry.detail = f"outside the paths the {language} entry covers ({', '.join(paths)})"
            continue
        if not run:
            entry.verdict = NOT_CHECKED
            entry.detail = f"covered by the {language} entry, and `--no-check` ran no checker"
            continue
        command = reader.as_text(checker.get("command"))
        ran = runs.get(command)
        if ran is None:
            ran = run_checker(command, root)
            runs[command] = ran
            lines.append(
                f"`{command}` exited {ran.exit}" if ran.started
                else f"`{command}` could not start ({ran.exit if ran.exit is not None else ran.output})"
            )
        if not ran.started:
            entry.verdict = NOT_RUN
            entry.detail = f"the {language} checker could not start, so it never read this script"
        elif ran.exit == 0:
            entry.verdict = PASSES
            entry.detail = f"the {language} checker exited zero"
        elif ran.errors_for(entry.script):
            entry.verdict = FAILS
            entry.errors = ran.errors_for(entry.script)
            entry.detail = f"the {language} checker's output names it on {entry.errors} error line(s)"
        elif ran.names_a_file():
            entry.verdict = PASSES
            entry.detail = (
                f"the {language} checker was red, and its error lines name other scripts "
                "and never this one"
            )
        else:
            entry.verdict = UNATTRIBUTED
            entry.detail = (
                f"the {language} checker was red, and no error line names any file in the "
                "`path:line` form, so which scripts it failed is unread"
            )
    return lines


def inventory(resolved: reader.Config, root: str, *, run: bool = True) -> reader.Block:
    if not os.path.isdir(root):
        raise InventoryError(f"{root!r} is not a directory; the listing reads the code root "
                             f"({CITATION}).")
    entries, unread = listing(resolved, root)
    ran = judge(resolved, entries, root, run=run)
    scripts = [one for one in entries
               if one.script is not None and one.verdict not in (TOOLKIT, OUTSIDE)]
    counts: dict[str, int] = {}
    for one in entries:
        counts[one.verdict] = counts.get(one.verdict, 0) + 1
    failing = [one for one in scripts if one.verdict == FAILS]
    uncovered = [one for one in scripts if one.verdict == UNCOVERED]
    unread_scripts = [one for one in scripts if one.verdict in UNREAD]
    passing = [one for one in scripts if one.verdict == PASSES]
    summary: reader.Block = {
        "scripts": len(scripts),
        "passes": len(passing),
        "fails": len(failing),
        "errors": sum(one.errors or 0 for one in failing),
        "uncovered": len(uncovered),
        "unread": len(unread_scripts),
        "outside": counts.get(OUTSIDE, 0),
        "toolkit": counts.get(TOOLKIT, 0),
        "not_a_script": counts.get(NOT_SCRIPT, 0),
    }
    report = [
        f"{len(scripts)} script(s) of the project's own run here: {len(passing)} pass, "
        f"{len(failing)} fail ({summary['errors']} error line(s)), {len(uncovered)} are "
        f"covered by no checker, and {len(unread_scripts)} could not be read ({CITATION}).",
    ]
    if unread:
        report.append("⛔ Settings that could not be read, so their hooks are not listed: "
                      + "; ".join(unread))
    report.append(
        "⚠️ Scripts a listed script calls in turn, and the application code it imports, are not "
        "followed: the checker's own configuration answers for those."
    )
    blocks: list[reader.Value] = [one.as_block() for one in entries]
    checkers: list[reader.Value] = list(ran)
    return {
        "root": os.path.abspath(root),
        "summary": summary,
        "checkers_run": checkers,
        "entries": blocks,
        "report": [*report],
        "exit": 1 if failing or uncovered else 4 if unread_scripts else 0,
    }


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skills-root", default=".", help="where the configuration is read")
    parser.add_argument("--root", help="the code root the scripts are read at; the "
                        "configuration's own where omitted")
    parser.add_argument("--no-check", action="store_true", help="list, and run no checker")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    self_testing: object = getattr(args, "self_test", False)
    if self_testing:
        return self_test()
    no_check: object = getattr(args, "no_check", False)
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
    except reader.ConfigError as error:
        refusal: reader.Block = {"refused": str(error)}
        print(json.dumps(refusal, indent=2, ensure_ascii=False))
        return 2
    root = _arg(args, "root") or resolved.code_root
    try:
        answer = inventory(resolved, root, run=no_check is not True)
    except InventoryError as error:
        run_refusal: reader.Block = {"refused": str(error)}
        print(json.dumps(run_refusal, indent=2, ensure_ascii=False))
        return 2
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    code = answer.get("exit")
    return code if isinstance(code, int) else 2


# --- the suite --------------------------------------------------------------

# A checker planted in place of a real one: it prints a mypy-form error line for
# every covered file carrying the marker. ⚠️ A plant rather than mypy, because
# the suite's run installs no checker; what is held is the carrier's reading of
# an exit and of the `path:line` form, not any checker's judgement.
PLANTED_CHECKER = """import pathlib, sys
bad = [p for d in sys.argv[1:] for p in sorted(pathlib.Path(d).rglob("*.py"))
       if "A_TYPE_ERROR" in p.read_text()]
for p in bad:
    print(f"{p}:2: error: planted  [misc]")
    print(f"{p}:2: note: a planted note, which is not an error")
print("scripts/good.py:1: note: a planted note on a clean script")
print(f"Found {len(bad)} errors" if bad else "Success: no issues found")
sys.exit(1 if bad else 0)
"""
# A checker printing this repository's own gate's form, `path: line N: message`.
GATE_FORM_CHECKER = (
    "import sys\nprint('Strict typing: 3 modules checked')\n"
    "print('scripts/bad.py: line 3: Incompatible types in assignment  [assignment]')\n"
    "sys.exit(1)\n"
)
# A checker that reddens and names no file in the `path:line` form.
SILENT_CHECKER = "import sys\nprint('something failed')\nsys.exit(1)\n"


def judge_listing(resolved: reader.Config, root: str) -> list[Entry]:
    """The listing at `root` with every verdict given, for the suite."""
    entries, _unread = listing(resolved, root)
    judge(resolved, entries, root, run=True)
    return entries


def _write(root: str, relative: str, text: str, executable: bool = False) -> None:
    path = os.path.join(root, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    if executable:
        os.chmod(path, 0o755)


def _planted(tree: str, type_check: str, ordering: str) -> reader.Config:
    """The first example, with the ordering command and § 54's block as given, at `tree`."""
    example = os.path.join(HERE, "..", "config", "examples", "github-issues.yaml")
    with open(example, encoding="utf-8") as handle:
        text = handle.read()
    text = re.sub(rf"(?m)^{reader.TYPE_CHECK_KEY}:\n(?:(?:  .*)?\n)*?(?=\S)", "", text)
    if f"carrier: {reader.TYPE_CHECK_CHECKER}" not in type_check:
        text = re.sub(r"(?m)^  - \{ check: type_check,.*\n", "", text)
    placeholder = re.search(r"(?m)^  command: \"<the command that prints the ordering[^\n]*$", text)
    if placeholder is None:
        raise InventoryError("the example states no ordering command for the suite to plant")
    text = (text[:placeholder.start()] + "  command: " + json.dumps(ordering)
            + text[placeholder.end():])
    text += "\n" + type_check
    return reader.load_text(text, tree, check_paths=False)


def _checker(command: str, paths: str = '["scripts"]') -> str:
    return (
        "type_check:\n  carrier: checker\n  checkers:\n    - language: python\n"
        f"      command: {json.dumps(command)}\n      paths: {paths}\n"
    )


def self_test() -> int:
    failures = 0

    def check_that(name: str, held: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {name}" + ("" if held else f": {detail}"))
        if not held:
            failures += 1

    def by_script(answer: reader.Block) -> dict[str, reader.Block]:
        return {
            reader.as_text(block.get("script")): block
            for block in reader.as_blocks(answer.get("entries"))
            if block.get("script") is not None
        }

    def by_command(answer: reader.Block) -> dict[str, reader.Block]:
        return {
            reader.as_text(block.get("command")): block
            for block in reader.as_blocks(answer.get("entries"))
            if block.get("script") is None
        }

    with tempfile.TemporaryDirectory() as tree:
        _write(tree, "checker.py", PLANTED_CHECKER)
        _write(tree, "silent.py", SILENT_CHECKER)
        _write(tree, "scripts/bad.py", "def one() -> int:\n    return 1\nA_TYPE_ERROR = 1\n")
        _write(tree, "scripts/good.py", "def one() -> int:\n    return 1\n")
        _write(tree, ".claude/skills/own/scripts/run.sh", "#!/bin/sh\necho hi\n", True)
        _write(tree, ".claude/skills/own/scripts/helper.py", "print('hi')\n")
        _write(tree, ".claude/skills/own/tool", "#!/usr/bin/env python3\nprint('hi')\n", True)
        _write(tree, ".claude/skills/own/SKILL.md", "# own\n")
        settings: reader.Block = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR\"/scripts/good.py"},
            {"type": "command",
             "command": "python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/enforce.py\" pre"},
        ]}]}}
        _write(tree, ".claude/settings.json", json.dumps(settings))
        ordering = "python3 scripts/bad.py --queue && scripts/gone.py"
        checker = f"{sys.executable} checker.py scripts"
        held = _planted(tree, _checker(checker), ordering)
        answer = inventory(held, tree)
        scripts = by_script(answer)
        commands = by_command(answer)

        print("The listing:")
        bad = scripts.get("scripts/bad.py", {})
        check_that("⛔ a configured command whose script fails is listed failing, with its key",
                   bad.get("verdict") == FAILS and bad.get("errors") == 1
                   and "ordering.command" in reader.as_texts(bad.get("named_by")), bad)
        good = scripts.get("scripts/good.py", {})
        check_that("a hook's script is listed with the settings key that runs it, and passes "
                   "where a red run names only other scripts",
                   good.get("verdict") == PASSES and good.get("source") == HOOK
                   and any("hooks.PreToolUse" in one
                           for one in reader.as_texts(good.get("named_by"))), good)
        npm = commands.get("npm test", {})
        check_that("⛔ a command that runs no script file is listed as not a script, never passing",
                   npm.get("verdict") == NOT_SCRIPT
                   and "host.checks[0].mirrors" in reader.as_texts(npm.get("named_by")), npm)
        shell = scripts.get(".claude/skills/own/scripts/run.sh", {})
        check_that("⛔ a skill script in a language with no checker entry is uncovered",
                   shell.get("verdict") == UNCOVERED and shell.get("language") == "shell"
                   and shell.get("source") == SKILL, shell)
        helper = scripts.get(".claude/skills/own/scripts/helper.py", {})
        check_that("⛔ a Python script outside the entry's paths is uncovered, never passing",
                   helper.get("verdict") == UNCOVERED
                   and "outside the paths" in reader.as_text(helper.get("detail")), helper)
        tool = scripts.get(".claude/skills/own/tool", {})
        check_that("an executable with no extension is read by its `#!` line",
                   tool.get("language") == "python" and tool.get("verdict") == UNCOVERED, tool)
        gone = scripts.get("scripts/gone.py", {})
        check_that("a script named and not in the tree is listed missing",
                   gone.get("verdict") == MISSING, gone)
        toolkit = [block for block in reader.as_blocks(answer.get("entries"))
                   if block.get("verdict") == TOOLKIT]
        check_that("the toolkit's own script is listed as the toolkit's, not checked",
                   len(toolkit) == 1, toolkit)
        check_that("a sentence of prose is never listed",
                   all(block.get("verdict") != NOT_SCRIPT
                       or any(key.endswith(tuple(reader.COMMAND_KEYS)) or "hooks." in key
                              for key in reader.as_texts(block.get("named_by")))
                       for block in reader.as_blocks(answer.get("entries"))),
                   commands)
        check_that("a failing script makes the run exit 1", answer.get("exit") == 1, answer)

        check_that("a `note:` line is not counted as an error",
                   bad.get("errors") == 1 and good.get("verdict") == PASSES, [bad, good])
        _write(tree, "gate.py", GATE_FORM_CHECKER)
        gate = by_script(inventory(_planted(tree, _checker(f"{sys.executable} gate.py"), ordering),
                                   tree)).get("scripts/bad.py", {})
        check_that("the `path: line N` form is read as naming the script",
                   gate.get("verdict") == FAILS and gate.get("errors") == 1, gate)

        _write(tree, "scripts/tool", "#!/usr/bin/env python3\nprint(1)\n", True)
        _write(tree, "both.py", "import sys\nprint('scripts/bad.py:1: error: planted')\n"
               "print('scripts/tool:2: error: planted')\nsys.exit(1)\n")
        both = by_script(inventory(_planted(
            tree, _checker(f"{sys.executable} both.py"),
            "python3 scripts/bad.py --q && python3 scripts/tool --q"), tree))
        check_that("⛔ an extensionless script the red run names is listed failing, never passing",
                   both.get("scripts/tool", {}).get("verdict") == FAILS, both.get("scripts/tool"))
        _write(tree, "cd.py", "import sys\nprint('bad.py:1: error: planted')\nsys.exit(1)\n")
        moved = by_script(inventory(_planted(
            tree, _checker(f"cd scripts && {sys.executable} ../cd.py"), ordering), tree))
        check_that("⛔ a checker that changes directory still names the script it failed",
                   moved.get("scripts/bad.py", {}).get("verdict") == FAILS,
                   moved.get("scripts/bad.py"))
        _write(tree, "word.py", "import sys\nprint('Took: 12 seconds, error')\nsys.exit(1)\n")
        worded = by_script(inventory(_planted(
            tree, _checker(f"{sys.executable} word.py"), ordering), tree))
        check_that("a bare word before `:N` is not read as the run naming another file",
                   worded.get("scripts/bad.py", {}).get("verdict") == UNATTRIBUTED,
                   worded.get("scripts/bad.py"))
        dotted = _planted(tree, _checker("true", paths='["."]'), ordering)
        above = {one.script: one for one in judge_listing(dotted, os.path.join(tree, "scripts"))}
        helper_above = above.get(os.path.join(os.pardir, ".claude", "skills", "own", "scripts",
                                              "helper.py"))
        check_that("⛔ a script above the code root is not covered by a `.` path, so never passes",
                   helper_above is not None and helper_above.verdict == UNCOVERED,
                   helper_above)

        print("\nThe verdicts that are not a pass:")
        silent = inventory(_planted(tree, _checker(f"{sys.executable} silent.py"), ordering), tree)
        bad = by_script(silent).get("scripts/bad.py", {})
        check_that("⛔ a red run that names no file leaves the script unattributed, never passing",
                   bad.get("verdict") == UNATTRIBUTED, bad)
        missing = inventory(_planted(tree, _checker("a-checker-nobody-installed scripts"),
                                     ordering), tree)
        bad = by_script(missing).get("scripts/bad.py", {})
        check_that("⛔ a checker that could not start leaves the script not run",
                   bad.get("verdict") == NOT_RUN, bad)
        opted = inventory(_planted(
            tree, "type_check:\n  carrier: none\n  absent_reason: \"a planted reason\"\n",
            ordering), tree)
        bad = by_script(opted).get("scripts/bad.py", {})
        check_that("⛔ under the opt-out every script is uncovered, never passing",
                   bad.get("verdict") == UNCOVERED and "opted out" in reader.as_text(
                       bad.get("detail")), bad)
        listed = inventory(held, tree, run=False)
        bad = by_script(listed).get("scripts/bad.py", {})
        check_that("`--no-check` runs nothing and reads as not checked",
                   bad.get("verdict") == NOT_CHECKED, bad)

        inner = os.path.join(tree, "scripts")
        nested, _nested_unread = listing(held, inner)
        nested_scripts = {one.script: one for one in nested if one.script is not None}
        check_that(
            "where the code root is below the skills root, the hooks and skills are still read "
            "under the skills root, each stated relative to the code root",
            "good.py" in nested_scripts
            and os.path.join(os.pardir, ".claude", "skills", "own", "scripts", "run.sh")
            in nested_scripts,
            sorted(str(one) for one in nested_scripts),
        )

        print("\nCommand shapes:")
        shapes = [
            ("uv run python -m scripts.good", "scripts/good.py"),
            ("bash -c 'python3 scripts/good.py'", "scripts/good.py"),
            ("FOO=1 env python3 -u scripts/good.py", "scripts/good.py"),
            ("python3 scripts/good.py -c a-config.yaml", "scripts/good.py"),
            ("python3 scripts/good.py -m a-mode", "scripts/good.py"),
            ("python3 -W error scripts/good.py", "scripts/good.py"),
            ("uv run --with mypy python scripts/good.py", "scripts/good.py"),
            ("bash -e .claude/skills/own/scripts/run.sh", ".claude/skills/own/scripts/run.sh"),
        ]
        for command, wanted in shapes:
            found = [one.script for one in resolve(command, tree)]
            check_that(f"`{command}` resolves to {wanted}", found == [wanted], found)
        for text, path, runs_it in (
            ("**.ts", "**.ts", False),
            ("test_*.py", "test_*.py", False),
            ("^(./)?(scripts/)?deploy.sh", "^(./)?(scripts/)?deploy.sh", False),
            ("scripts/queue.py", "scripts/queue.py", False),
            ("scripts/queue.py --all", "scripts/queue.py", True),
        ):
            check_that(
                f"outside a command key, `{text}` {'runs' if runs_it else 'names'} a path",
                runs_outside_command_key(text, path) is runs_it, text,
            )
        inline = resolve("python3 -c 'print(1)'", tree)
        check_that("an inline program is not a script",
                   [one.verdict for one in inline] == [NOT_SCRIPT], inline)

        try:
            inventory(held, os.path.join(tree, "not-there"))
        except InventoryError:
            check_that("a root that is not there is refused", True)
        else:
            check_that("a root that is not there is refused", False, "it listed")

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
