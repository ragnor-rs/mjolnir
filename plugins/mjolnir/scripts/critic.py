#!/usr/bin/env python3
"""Hold a critic to being read-only, and count only the findings that were reproduced.

The rule is `plugins/mjolnir/config/schema.md § 45`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never judges whether a finding is right.** It holds the two
parts of § 45 a carrier can hold. The first is the critic's tool list: the
shipped agent definition names its tools, and each one is a tool that cannot
write. The second is the count: a finding counts toward a verdict only where
its probe ran in the tree at the head being judged and exited the way the
finding said it would. The carrier computes that from the exit status and
never reads it off the file. Whether a probe tests what its finding claims is
the dispatching role's reading.

Usage:
    critic.py form                                 the findings format
    critic.py agent [--file F]                     hold the agent definition's tool list
    critic.py probes --file F                      list every probe, to be read before any is run
    critic.py reproduce --file F --root R [--timeout S]
                                                   run each probe in R and bind what came back
    critic.py tally --file F --root R              which findings count, at R's state now
    critic.py --self-test                          plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `agent`: the tool list holds; for
`tally`: no finding counts), 1 a request was refused, the tool list was
refused, or `tally` found a finding that counts, 2 a file or the tree could
not be read, or a findings file does not hold to the format.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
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
import ledger  # noqa: E402 -- § 44's binding, never a second one

CITATION = "§ 45"
FORMAT = 1
AGENT = os.path.join(HERE, "..", "agents", "critic.md")

# The four uses § 45 names. ⛔ What each one judges is § 45's; this is only the
# spelling a findings file carries.
USES = ("contract", "test", "qa", "diff")

# The tools a critic may hold: each one reads and none of them writes, runs a
# command or starts another agent. ⛔ Anything else is refused, so a tool the
# harness adds later is refused until somebody reads it and adds it here.
READ_ONLY = ("Read", "Grep", "Glob")

OUTPUT_LINES = 20
FINDING_ID = re.compile(r"^f[1-9][0-9]*$")
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")
NONZERO = "nonzero"

FORM: reader.Block = {
    "format": f"JSON, one document per critic's pass, `format: {FORMAT}`",
    "fields": {
        "format": f"{FORMAT}",
        "use": " | ".join(USES),
        "head": "the commit the critic was handed and read at",
        "findings": "one entry per finding; an empty list is a pass that found nothing",
    },
    "finding": {
        "id": "f1, f2, ... unique within the document",
        "claim": "what is wrong, in one or two sentences",
        "where": "the file and line, the criterion, or the behaviour it is about",
        "firing": "true where the defect acts on the tree as it stands, false where it is dormant",
        "dormancy": "why it is not firing yet; required where firing is false, absent otherwise",
        "probe": "null, or {command, expect_exit}: one shell command run in the item's tree, and "
                 "the exit status it gives where the defect is present (a number, or \"nonzero\")",
        "reproduction": "written by `reproduce`, never by a critic: the probe's run, bound to the tree",
    },
    "reproduction": {
        "head": "the commit the tree stood at when the probe ran",
        "worktree": "a digest of what the tree held beyond that commit (§ 44's binding)",
        "status": "the probe's exit status",
        "output": "the tail of what it printed",
        "taken": "when, UTC",
    },
    "never": "a fix, a patch or a suggested rewrite: a critic critiques and never fixes, so a "
             "finding carrying any key not listed here is refused",
    "readings": {
        "counted": "the probe ran at the tree's state now and exited as expected",
        "unreproduced": "no probe, a probe not yet run, or a probe that did not exit as expected",
        "stale": "the probe ran at another state of the tree, so it reproduced nothing about this one",
    },
}

DOCUMENT_KEYS = {"format", "use", "head", "findings"}
FINDING_KEYS = {"id", "claim", "where", "firing", "dormancy", "probe", "reproduction"}
PROBE_KEYS = {"command", "expect_exit"}
REPRODUCTION_KEYS = {"head", "worktree", "status", "output", "taken"}


class CriticError(Exception):
    """A request § 45 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """A file or the tree could not be read."""


class Malformed(Unreadable):
    """A findings file that does not hold to the format."""


# --- the agent's tool list --------------------------------------------------


def frontmatter(text: str) -> dict[str, str | list[str]]:
    """The agent file's frontmatter, as text values and block lists.

    ⚠️ Only what the tool-list check reads: a `key: value` line, and a key
    followed by `- item` lines. A value in brackets is read as a list.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise Unreadable(f"the agent definition opens with no frontmatter ({CITATION}).")
    held: dict[str, str | list[str]] = {}
    current: str | None = None
    for line in lines[1:]:
        if line.strip() == "---":
            return held
        listed = re.match(r"^\s+-\s*(.*)$", line)
        if listed and current is not None:
            entry = held.get(current)
            items = entry if isinstance(entry, list) else []
            item: str = listed.group(1)
            items.append(item.strip().strip("'\""))
            held[current] = items
            continue
        keyed = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", line)
        if keyed:
            name: str = keyed.group(1)
            stated: str = keyed.group(2)
            current = name
            value = stated.strip()
            if value.startswith("[") and value.endswith("]"):
                held[current] = [part.strip().strip("'\"") for part in value[1:-1].split(",")
                                 if part.strip()]
            else:
                held[current] = value
    raise Unreadable(f"the agent definition's frontmatter is never closed ({CITATION}).")


def tools_of(held: dict[str, str | list[str]]) -> list[str] | None:
    """The tools the frontmatter names, or None where it names no tool list at all."""
    if "tools" not in held:
        return None
    value = held["tools"]
    if isinstance(value, list):
        return [entry for entry in value if entry]
    return [part.strip() for part in value.split(",") if part.strip()]


def check_agent(text: str) -> list[str]:
    """Every reason the agent definition's tool list is refused; empty where it holds."""
    named = tools_of(frontmatter(text))
    if named is None:
        return [f"the definition names no `tools`, and an agent naming none inherits every tool "
                f"its session holds, the writing ones included ({CITATION})."]
    if not named:
        return [f"the definition's `tools` is empty, which a harness may read as every tool "
                f"rather than none ({CITATION})."]
    return [f"`{tool}` is not a read-only tool; a critic holds only {', '.join(READ_ONLY)} "
            f"({CITATION})." for tool in named if tool not in READ_ONLY]


# --- the findings file ------------------------------------------------------


def _text(value: reader.Value, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Malformed(f"{where} is not a non-empty text ({CITATION}).")
    return value


def _keys(value: reader.Block, allowed: set[str], where: str) -> None:
    extra = sorted(set(value) - allowed)
    if extra:
        raise Malformed(
            f"{where} carries {', '.join(extra)}, which the format does not; a critic critiques "
            f"and never fixes, so nothing beyond the listed keys travels with a finding ({CITATION})."
        )


def _expect(value: reader.Value, where: str) -> int | str:
    if value == NONZERO:
        return NONZERO
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
        raise Malformed(f"{where}'s expect_exit is neither an exit status nor \"{NONZERO}\" "
                        f"({CITATION}).")
    return value


def validate(value: reader.Value) -> reader.Block:
    """The findings document, held to the format whole; refused as Malformed otherwise."""
    if not isinstance(value, dict):
        raise Malformed(f"a findings file holds one JSON object ({CITATION}).")
    document = reader.as_block(value)
    _keys(document, DOCUMENT_KEYS, "the document")
    if document.get("format") != FORMAT or isinstance(document.get("format"), bool):
        raise Malformed(f"the document is not `format: {FORMAT}` ({CITATION}).")
    if document.get("use") not in USES:
        raise Malformed(f"the document's use is not one of {', '.join(USES)} ({CITATION}).")
    if not SHA.fullmatch(_text(document.get("head"), "the document's head")):
        raise Malformed(f"the document's head is not a commit ({CITATION}).")
    findings = document.get("findings")
    if not isinstance(findings, list):
        raise Malformed(f"the document's findings are not a list ({CITATION}).")
    seen: set[str] = set()
    for entry in findings:
        if not isinstance(entry, dict):
            raise Malformed(f"a finding is not an object ({CITATION}).")
        finding = reader.as_block(entry)
        ident = _text(finding.get("id"), "a finding's id")
        where = f"finding {ident}"
        if not FINDING_ID.fullmatch(ident) or ident in seen:
            raise Malformed(f"{where}'s id is not f1, f2, ... or repeats one ({CITATION}).")
        seen.add(ident)
        _keys(finding, FINDING_KEYS, where)
        _text(finding.get("claim"), f"{where}'s claim")
        _text(finding.get("where"), f"{where}'s where")
        firing = finding.get("firing")
        if not isinstance(firing, bool):
            raise Malformed(f"{where} does not say whether it is firing ({CITATION}).")
        if firing and "dormancy" in finding:
            raise Malformed(f"{where} is firing and still states a dormancy ({CITATION}).")
        if not firing:
            _text(finding.get("dormancy"), f"{where}'s dormancy, which a dormant finding states")
        probe = finding.get("probe")
        if probe is None:
            if "reproduction" in finding:
                raise Malformed(f"{where} carries a reproduction and no probe ({CITATION}).")
            continue
        if not isinstance(probe, dict):
            raise Malformed(f"{where}'s probe is neither null nor an object ({CITATION}).")
        probed = reader.as_block(probe)
        _keys(probed, PROBE_KEYS, f"{where}'s probe")
        _text(probed.get("command"), f"{where}'s probe command")
        _expect(probed.get("expect_exit"), where)
        run = finding.get("reproduction")
        if run is None:
            continue
        if not isinstance(run, dict):
            raise Malformed(f"{where}'s reproduction is not an object ({CITATION}).")
        ran = reader.as_block(run)
        _keys(ran, REPRODUCTION_KEYS, f"{where}'s reproduction")
        if set(ran) != REPRODUCTION_KEYS:
            raise Malformed(f"{where}'s reproduction is missing a part ({CITATION}).")
        status = ran.get("status")
        if isinstance(status, bool) or not isinstance(status, int):
            raise Malformed(f"{where}'s reproduction carries no exit status ({CITATION}).")
    return document


def load(path: str) -> reader.Block:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except OSError as error:
        raise Unreadable(f"the findings file {path} could not be read: {error}") from error
    except ValueError as error:
        raise Malformed(f"the findings file {path} is not JSON: {error}") from error
    return validate(reader.as_value(loaded))


def save(path: str, document: reader.Block) -> None:
    validate(document)
    temporary = f"{path}.{os.getpid()}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(document, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(temporary, path)


def _findings(document: reader.Block) -> list[reader.Block]:
    return reader.as_blocks(document.get("findings"))


# --- the reproduction and the count -----------------------------------------


def reproduced(finding: reader.Block) -> bool:
    """Whether the probe's run exited the way the finding said it would.

    ⛔ Computed from the status and the expectation every time, never stored:
    a file that said `reproduced` would be a word, and the count is the run's.
    """
    probe = finding.get("probe")
    run = finding.get("reproduction")
    if not isinstance(probe, dict) or not isinstance(run, dict):
        return False
    expect = _expect(reader.as_block(probe).get("expect_exit"), "the probe")
    status = reader.as_block(run).get("status")
    if not isinstance(status, int) or isinstance(status, bool):
        return False
    return status != 0 if expect == NONZERO else status == expect


def _tail(output: bytes) -> str:
    lines = output.decode("utf-8", "replace").rstrip("\n").splitlines()
    return "\n".join(lines[-OUTPUT_LINES:])


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def reproduce(document: reader.Block, root: str, timeout: float | None = None) -> reader.Block:
    """Run every finding's probe in `root` and bind each run to the tree it ran against.

    ⛔ A probe whose run changed the tree is refused and nothing is written: its
    status describes no one state, and the plant it left is the dispatcher's
    to clear.
    """
    for finding in _findings(document):
        probe = finding.get("probe")
        if not isinstance(probe, dict):
            continue
        command = reader.as_text(reader.as_block(probe).get("command"))
        before = {"head": ledger.head(root), "worktree": ledger.worktree_digest(root)}
        try:
            done = subprocess.run(command, shell=True, cwd=root, capture_output=True,
                                  timeout=timeout, check=False)
            status, output = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired as expired:
            status = 124
            output = (expired.stdout or b"") + (expired.stderr or b"") + b"\n(timed out)"
        after = {"head": ledger.head(root), "worktree": ledger.worktree_digest(root)}
        if after != before:
            raise CriticError(
                f"finding {finding.get('id')}'s probe changed the tree it ran in, so its status is "
                f"about no one state of it; nothing was written ({CITATION})."
            )
        finding["reproduction"] = {**before, "status": status, "output": _tail(output),
                                   "taken": _now()}
    return document


def tally(document: reader.Block, root: str) -> reader.Block:
    """Which findings count toward a verdict at `root`'s state now, and which do not."""
    now = {"head": ledger.head(root), "worktree": ledger.worktree_digest(root)}
    counted: list[reader.Value] = []
    unreproduced: list[reader.Value] = []
    stale: list[reader.Value] = []
    for finding in _findings(document):
        ident = finding.get("id")
        run = finding.get("reproduction")
        if isinstance(run, dict):
            ran = reader.as_block(run)
            moved = [part for part in ("head", "worktree") if ran.get(part) != now[part]]
            if moved:
                stale.append({"id": ident, "moved": ", ".join(moved)})
                continue
        if reproduced(finding):
            counted.append({"id": ident, "claim": finding.get("claim"),
                            "firing": finding.get("firing"), "dormancy": finding.get("dormancy")})
        else:
            why = ("no probe" if finding.get("probe") is None
                   else "probe not run" if run is None else "probe did not exit as expected")
            unreproduced.append({"id": ident, "claim": finding.get("claim"), "why": why})
    return {"use": document.get("use"), "head": now["head"], "counted": counted,
            "unreproduced": unreproduced, "stale": stale}


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _print(answer: reader.Value) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("form")
    agent = sub.add_parser("agent")
    agent.add_argument("--file", default=AGENT, help="the agent definition to hold")
    for name in ("probes", "reproduce", "tally"):
        command = sub.add_parser(name)
        command.add_argument("--file", required=True, help="the findings file")
        if name != "probes":
            command.add_argument("--root", required=True, help="the tree the probes run in")
        if name == "reproduce":
            command.add_argument("--timeout", type=float, default=300.0)
    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        return self_test()
    chosen = _arg(args, "operation")
    if chosen == "form":
        _print(FORM)
        return 0
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    path = _arg(args, "file") or ""
    try:
        if chosen == "agent":
            try:
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            except OSError as error:
                raise Unreadable(f"the agent definition {path} could not be read: {error}") from error
            reasons = check_agent(text)
            _print({"agent": path, "holds": not reasons, "refused": list[reader.Value](reasons)})
            return 1 if reasons else 0
        document = load(path)
        if chosen == "probes":
            _print([{"id": finding.get("id"), "probe": finding.get("probe")}
                    for finding in _findings(document)])
            return 0
        root = os.path.abspath(_arg(args, "root") or ".")
        if chosen == "reproduce":
            timeout: object = getattr(args, "timeout", None)
            save(path, reproduce(document, root, timeout if isinstance(timeout, float) else None))
            _print(tally(document, root))
            return 0
        answer = tally(document, root)
        _print(answer)
        return 1 if answer["counted"] else 0
    except Unreadable as error:
        print(str(error), file=sys.stderr)
        return 2
    except CriticError as error:
        _print({"refused": str(error)})
        return 1


# --- the suite --------------------------------------------------------------


def _git(root: str, *args: str) -> None:
    subprocess.run(["git", "-C", root, *args], capture_output=True, check=True)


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


def _quiet_main(argv: list[str]) -> int:
    with open(os.devnull, "w", encoding="utf-8") as sink:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            return main(argv)


def _write(path: str, value: reader.Value) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle)


def self_test() -> int:
    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def malformed(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except Malformed as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    print("the agent's tool list")
    with open(AGENT, encoding="utf-8") as handle:
        shipped = handle.read()
    check_that("the shipped critic's tool list holds", check_agent(shipped) == [],
               str(check_agent(shipped)))
    body = shipped.split("\n---\n", 1)[1]
    plants = {
        "a definition naming no tools, which inherits every tool": ("name: critic\n", "inherits"),
        "an empty tool list": ("name: critic\ntools:\n", "empty"),
        "Bash, which runs anything": ("name: critic\ntools: Read, Grep, Glob, Bash\n", "`Bash`"),
        "a narrowed Bash, still a shell": ("name: critic\ntools: Read, Bash(ls:*)\n", "`Bash(ls:*)`"),
        "Write": ("name: critic\ntools: Read, Write\n", "`Write`"),
        "Edit": ("name: critic\ntools: Read, Edit\n", "`Edit`"),
        "NotebookEdit": ("name: critic\ntools: Read, NotebookEdit\n", "`NotebookEdit`"),
        "Agent, which starts a writer": ("name: critic\ntools: Read, Agent\n", "`Agent`"),
        "Write in a bracketed list": ("name: critic\ntools: [Read, Write]\n", "`Write`"),
        "Write in a block list": ("name: critic\ntools:\n  - Read\n  - Write\n", "`Write`"),
    }
    for name, (head, fragment) in plants.items():
        reasons = check_agent(f"---\n{head}---\n{body}")
        check_that(f"refused: {name}", any(fragment in reason for reason in reasons),
                   str(reasons) or "held")
    check_that("held: the same tools as a block list",
               check_agent("---\nname: critic\ntools:\n  - Read\n  - Grep\n---\nx\n") == [])
    for name, text in (("no frontmatter", "tools: Read\n"),
                       ("an unclosed frontmatter", "---\ntools: Read\n")):
        try:
            check_agent(text)
            check_that(f"unreadable: {name}", False, "read")
        except Unreadable:
            check_that(f"unreadable: {name}", True)

    with tempfile.TemporaryDirectory() as where:
        root = _scratch_repository(where)
        head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True,
                              check=True).stdout.decode("ascii").strip()
        path = os.path.join(where, "findings.json")
        good: reader.Block = {"format": FORMAT, "use": "diff", "head": head, "findings": [
            {"id": "f1", "claim": "a.txt says one", "where": "a.txt:1", "firing": True,
             "probe": {"command": "grep -q one a.txt", "expect_exit": 0}},
            {"id": "f2", "claim": "a.txt says two", "where": "a.txt:1", "firing": True,
             "probe": {"command": "grep -q two a.txt", "expect_exit": 0}},
            {"id": "f3", "claim": "the reader is sure", "where": "a.txt", "firing": False,
             "dormancy": "nothing reads a.txt yet", "probe": None},
            {"id": "f4", "claim": "false fails", "where": "nowhere", "firing": True,
             "probe": {"command": "false", "expect_exit": NONZERO}},
        ]}

        print("the findings format")
        check_that("a well-formed document holds", bool(validate(good)))

        def planted(edit: Callable[[reader.Block], object]) -> reader.Block:
            loaded: object = json.loads(json.dumps(good))
            copy = reader.as_block(reader.as_value(loaded))
            edit(copy)
            return copy

        def first(document: reader.Block) -> reader.Block:
            return _findings(document)[0]

        shapes: dict[str, tuple[Callable[[reader.Block], object], str]] = {
            "a finding carrying a fix": (lambda d: first(d).update({"fix": "say two"}),
                                         "never fixes"),
            "a finding carrying a patch": (lambda d: first(d).update({"patch": "-one\n+two"}),
                                           "never fixes"),
            "a use the format does not name": (lambda d: d.update({"use": "style"}), "use"),
            "a dormant finding stating no dormancy": (
                lambda d: first(d).update({"firing": False}), "dormancy"),
            "a finding that does not say whether it fires": (
                lambda d: first(d).pop("firing"), "firing"),
            "a repeated id": (lambda d: _findings(d)[1].update({"id": "f1"}), "repeats"),
            "an expectation that is no exit status": (
                lambda d: reader.as_block(first(d)["probe"]).update({"expect_exit": "fails"}),
                "expect_exit"),
            "a reproduction with no probe": (
                lambda d: _findings(d)[2].update({"reproduction": {"status": 0}}), "no probe"),
            "a stored reproduced flag": (
                lambda d: first(d).update({"reproduced": True}), "never fixes"),
            "a head that is no commit": (lambda d: d.update({"head": "main"}), "commit"),
        }
        def validating(edit: Callable[[reader.Block], object]) -> Callable[[], object]:
            return lambda: validate(planted(edit))

        for name, (edit, fragment) in shapes.items():
            ok, detail = malformed(validating(edit), fragment)
            check_that(f"refused: {name}", ok, detail)

        print("the count")
        _write(path, good)
        check_that("tally before any probe ran counts nothing and exits 0",
                   _quiet_main(["tally", "--file", path, "--root", root]) == 0)
        unrun = tally(load(path), root)
        check_that("every finding reads unreproduced before its probe ran",
                   len(reader.as_list(unrun["unreproduced"])) == 4 and not unrun["counted"],
                   str(unrun))
        check_that("reproduce runs every probe and writes the runs",
                   _quiet_main(["reproduce", "--file", path, "--root", root]) == 0)
        after = load(path)
        answer = tally(after, root)
        ids = [reader.as_block(entry).get("id") for entry in reader.as_list(answer["counted"])]
        check_that("the two probes that exited as expected are what counts", ids == ["f1", "f4"],
                   str(answer))
        why = {reader.as_block(entry).get("id"): reader.as_block(entry).get("why")
               for entry in reader.as_list(answer["unreproduced"])}
        check_that("a probe that did not exit as expected is unreproduced, not counted",
                   why.get("f2") == "probe did not exit as expected", str(why))
        check_that("a finding with no probe is unreproduced, never counted",
                   why.get("f3") == "no probe", str(why))
        check_that("tally exits 1 where a finding counts",
                   _quiet_main(["tally", "--file", path, "--root", root]) == 1)

        only_unreproduced = planted(lambda d: d.update({"findings": list[reader.Value](_findings(d)[1:3])}))
        _write(path, only_unreproduced)
        _quiet_main(["reproduce", "--file", path, "--root", root])
        check_that("a pass whose every finding is unreproduced exits 0: none counts toward a verdict",
                   _quiet_main(["tally", "--file", path, "--root", root]) == 0)

        print("the binding")
        _write(path, after)
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("more\n")
        moved = tally(load(path), root)
        check_that("a run taken before the tree changed reads stale and counts nothing",
                   not moved["counted"] and len(reader.as_list(moved["stale"])) == 3, str(moved))
        _git(root, "commit", "-q", "-am", "two")
        committed = tally(load(path), root)
        check_that("a commit after the run stales it too",
                   not committed["counted"] and len(reader.as_list(committed["stale"])) == 3,
                   str(committed))

        planting = planted(lambda d: d.update({"findings": [
            {"id": "f1", "claim": "a probe that plants", "where": "b.txt", "firing": True,
             "probe": {"command": "echo x > b.txt", "expect_exit": 0}}]}))
        planting["head"] = ledger.head(root)
        _write(path, planting)
        check_that("a probe that writes into the tree is refused and nothing is recorded",
                   _quiet_main(["reproduce", "--file", path, "--root", root]) == 1
                   and "reproduction" not in _findings(load(path))[0])

        print("the command line")
        check_that("agent holds the shipped definition", _quiet_main(["agent"]) == 0)
        bad = os.path.join(where, "bad.md")
        with open(bad, "w", encoding="utf-8") as handle:
            handle.write("---\nname: critic\ntools: Read, Bash\n---\nx\n")
        check_that("agent refuses a definition holding Bash",
                   _quiet_main(["agent", "--file", bad]) == 1)
        broken = os.path.join(where, "broken.json")
        with open(broken, "w", encoding="utf-8") as handle:
            handle.write("{")
        check_that("a findings file that is not JSON exits 2",
                   _quiet_main(["tally", "--file", broken, "--root", root]) == 2)

    print(f"\n{'all held' if not failures else f'{failures} failed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
