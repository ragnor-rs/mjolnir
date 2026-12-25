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
    critic.py figures --root R --since T [--until T]
                                                   count what the kept diff readings of R's
                                                   repository found, by the tree each was read in
    critic.py --self-test                          plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `agent`: the tool list holds; for
`tally`: no finding counts), 1 a request was refused, the tool list was
refused, or `tally` found a finding that counts, 2 a file or the tree could
not be read, or a findings file does not hold to the format. `figures` prints
its counts and exits 2 where they leave out a report it lists as unread.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser
import ledger  # noqa: E402 -- § 44's binding, never a second one

CITATION = "§ 45"
FORMAT = 1
AGENT = os.path.join(HERE, "..", "agents", "critic.md")
AGENT_TYPE = "mjolnir:critic"

# The four uses § 45 names. ⛔ What each one judges is § 45's; this is only the
# spelling a findings file carries.
USES = ("contract", "test", "qa", "diff")

# The tools a critic may hold: each one reads and none of them writes, runs a
# command or starts another agent. ⛔ Anything else is refused, so a tool the
# harness adds later is refused until somebody reads it and adds it here.
READ_ONLY = ("Read", "Grep", "Glob")

OUTPUT_LINES = 20
FINDING_ID = re.compile(r"^f[1-9][0-9]*$")
# An agent id as the harness spells one: letters, digits, `-` and `_`. ⛔ Nothing
# wider, since the id names a file in the store the hook writes (§ 49).
AGENT_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
CRITERION = re.compile(r"^c[1-9][0-9]*$")
SETTLED = re.compile(r"^s[1-9][0-9]*$")
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")
NONZERO = "nonzero"

FORM: reader.Block = {
    "format": f"JSON, one document per critic's pass, `format: {FORMAT}`",
    "fields": {
        "format": FORMAT,
        "use": " | ".join(USES),
        "head": "the commit the critic was handed and read at",
        "criterion": "the use `test` only, and required there: the id of the criterion whose "
                     "test was judged (§ 44), so one pass confirms one criterion's test",
        "findings": "one entry per finding; an empty list is a pass that found nothing",
        "agent": "optional: the id the harness returned for the critic's dispatch, written by the "
                 "dispatching role; a merge policy reads it against the harness's own record of "
                 "the agent ending (§ 49)",
    },
    "finding": {
        "id": "f1, f2, ... unique within the document",
        "claim": "what is wrong, in one or two sentences",
        "where": "the file and line, the criterion, or the behaviour it is about",
        "firing": "true where the defect acts on the tree as it stands, false where it is dormant",
        "dormancy": "why it is not firing yet; required where firing is false, absent otherwise",
        "answered": "the use `qa` only, and optional: the id (s1, s2, ...) of the person's settled "
                    "answer the finding contradicts, from the settled answers the brief hands over "
                    "(§ 48)",
        "probe": "null, or {command, expect_exit}: one shell command run in the item's tree, and "
                 "the exit status it gives where the defect is present (a number, or \"nonzero\")",
        "reproduction": "written by `reproduce`, never by a critic: the probe's run, bound to the tree",
    },
    "reproduction": {
        "command": "the probe command that ran, verbatim",
        "expect_exit": "the expectation it ran under",
        "head": "the commit the tree stood at when the probe ran",
        "worktree": "a digest of what the tree held beyond that commit (§ 44's binding)",
        "status": "the probe's exit status; null where it timed out",
        "output": "the tail of what it printed",
        "taken": "when, UTC",
    },
    "never": "a fix, a patch or a suggested rewrite: a critic critiques and never fixes, so a "
             "finding carrying any key not listed here is refused",
    "readings": {
        "counted": "the probe ran at the tree's state now and exited as expected",
        "unreproduced": "no probe, a probe not yet run, a probe that timed out, or one that did "
                        "not exit as expected",
        "stale": "the probe ran at another state of the tree, or the probe was edited after it "
                 "ran, so the run reproduced nothing about this tree or this probe",
    },
}

DOCUMENT_KEYS = {"format", "use", "head", "criterion", "findings", "agent"}
FINDING_KEYS = {"id", "claim", "where", "firing", "dormancy", "answered", "probe", "reproduction"}
PROBE_KEYS = {"command", "expect_exit"}
REPRODUCTION_KEYS = {"command", "expect_exit", "head", "worktree", "status", "output", "taken"}


class CriticError(Exception):
    """A request § 45 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """A file or the tree could not be read."""


class Malformed(Unreadable):
    """A findings file that does not hold to the format."""


# --- the agent's tool list --------------------------------------------------


def frontmatter(text: str) -> reader.Block:
    """The agent file's frontmatter, parsed as YAML by the one reader.

    ⛔ A YAML parse and never a line reader: a harness reads the frontmatter as
    YAML, so a reading of fewer forms than YAML has is a reading a writer can
    hide in -- a plain scalar continued onto an indented line is one more tool
    to the harness and no tool to a line reader.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise Unreadable(f"the agent definition opens with no frontmatter ({CITATION}).")
    for end, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            try:
                loaded = reader._load_yaml("\n".join(lines[1:end]), "the agent definition")
            except reader.ConfigError as error:
                raise Unreadable(f"{error} ({CITATION}).") from error
            if loaded is None:
                return {}
            if not isinstance(loaded, dict):
                raise Unreadable(f"the agent definition's frontmatter is not a mapping ({CITATION}).")
            return reader.as_block(loaded)
    raise Unreadable(f"the agent definition's frontmatter is never closed ({CITATION}).")


def tools_of(held: reader.Block) -> list[str] | None:
    """The tools the frontmatter names, or None where it names no tool list at all.

    A list entry that is not text is kept as its own spelling, so it is refused
    rather than dropped.
    """
    if "tools" not in held:
        return None
    value = held["tools"]
    if value is None:
        return []
    if isinstance(value, list):
        return [entry.strip() if isinstance(entry, str) else repr(entry) for entry in value
                if entry != ""]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return [repr(value)]


def check_agent(text: str, allowed: tuple[str, ...] = READ_ONLY, holder: str = "a critic",
                kind: str = "read-only", citation: str = CITATION) -> list[str]:
    """Every reason the agent definition's tool list is refused; empty where it holds.

    The list a critic may hold is the default. Another role holding its agent to
    a list of its own -- § 44's test writer, which holds a writer and nothing
    that reads -- passes that list, and what the refusal names it by.
    """
    named = tools_of(frontmatter(text))
    if named is None:
        return [f"the definition names no `tools`, and an agent naming none inherits every tool "
                f"its session holds ({citation})."]
    if not named:
        return [f"the definition's `tools` is empty, which a harness may read as every tool "
                f"rather than none ({citation})."]
    return [f"`{tool}` is not a {kind} tool; {holder} holds only {', '.join(allowed)} "
            f"({citation})." for tool in named if tool not in allowed]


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
    if "agent" in document and not AGENT_ID.fullmatch(
            _text(document.get("agent"), "the document's agent")):
        raise Malformed(f"the document's agent is not an agent id the harness returns "
                        f"(§ 49, {CITATION}).")
    if document.get("use") == "test":
        named = document.get("criterion")
        if not isinstance(named, str) or not CRITERION.fullmatch(named):
            raise Malformed(f"a `test` pass names no criterion it judged; one pass confirms one "
                            f"criterion's test, which it names (§ 44, {CITATION}).")
    elif "criterion" in document:
        raise Malformed(f"only a `test` pass names a criterion ({CITATION}).")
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
        if "answered" in finding:
            if document.get("use") != "qa":
                raise Malformed(f"{where} names a settled answer; only a `qa` pass is handed the "
                                f"person's settled answers (§ 48, {CITATION}).")
            if not SETTLED.fullmatch(_text(finding.get("answered"), f"{where}'s answered")):
                raise Malformed(f"{where}'s answered is not a settled answer's id, s1, s2, ... "
                                f"({CITATION}).")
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
        if status is not None and (isinstance(status, bool) or not isinstance(status, int)):
            raise Malformed(f"{where}'s reproduction's status is neither an exit status nor "
                            f"null for a run that timed out ({CITATION}).")
        _text(ran.get("command"), f"{where}'s reproduction's command")
        _expect(ran.get("expect_exit"), f"{where}'s reproduction")
    return document


def claims_digest(document: reader.Block) -> str:
    """A digest of what the critic itself wrote: its use, head, criterion and findings.

    ⛔ Without what the dispatching role adds afterwards -- each finding's
    `reproduction` and the document's `agent` -- so the critic's own answer, as
    the harness saw it end, and the file the role kept of it answer the same
    digest (§ 49).
    """
    written: reader.Block = {key: document.get(key) for key in ("use", "head", "criterion")
                             if key in document}
    written["findings"] = [{key: value for key, value in finding.items() if key != "reproduction"}
                           for finding in _findings(document)]
    return hashlib.sha256(json.dumps(written, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def load(path: str) -> reader.Block:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except OSError as error:
        raise Unreadable(f"the findings file {path} could not be read: {error}") from error
    except ValueError as error:
        raise Malformed(f"the findings file {path} is not JSON: {error}") from error
    document = validate(reader.as_value(loaded))
    import handback  # noqa: PLC0415 -- a kept report is held to the digest taken at its hand-back

    if handback.has_record(path):
        reason = handback.verify(path)
        if reason is not None:
            raise Malformed(reason)
    return document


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
    A run that timed out settled nothing, whatever the expectation. A run under
    a probe edited since is read stale by `tally` before this is asked.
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


def edited(finding: reader.Block) -> bool:
    """Whether the probe now on the finding is not the one its reproduction ran."""
    probe = finding.get("probe")
    run = finding.get("reproduction")
    if not isinstance(probe, dict) or not isinstance(run, dict):
        return False
    probed, ran = reader.as_block(probe), reader.as_block(run)
    return any(probed.get(part) != ran.get(part) for part in PROBE_KEYS)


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
        probed = reader.as_block(probe)
        command = reader.as_text(probed.get("command"))
        before = {"head": ledger.head(root), "worktree": ledger.worktree_digest(root)}
        status: int | None
        try:
            done = subprocess.run(command, shell=True, cwd=root, capture_output=True,
                                  timeout=timeout, check=False)
            status, output = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired as expired:
            status = None
            output = (expired.stdout or b"") + (expired.stderr or b"") + b"\n(timed out)"
        after = {"head": ledger.head(root), "worktree": ledger.worktree_digest(root)}
        if after != before:
            raise CriticError(
                f"finding {finding.get('id')}'s probe changed the tree it ran in, so its status is "
                f"about no one state of it; nothing was written ({CITATION})."
            )
        finding["reproduction"] = {"command": command, "expect_exit": probed.get("expect_exit"),
                                   **before, "status": status, "output": _tail(output),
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
            if edited(finding):
                moved.append("probe")
            if moved:
                stale.append({"id": ident, "moved": ", ".join(moved)})
                continue
        if reproduced(finding):
            one: reader.Block = {"id": ident, "claim": finding.get("claim"),
                                 "firing": finding.get("firing"),
                                 "dormancy": finding.get("dormancy")}
            if "answered" in finding:
                one["answered"] = finding.get("answered")
            counted.append(one)
        else:
            timed_out = isinstance(run, dict) and reader.as_block(run).get("status") is None
            why = ("no probe" if finding.get("probe") is None
                   else "probe not run" if run is None
                   else "probe timed out" if timed_out else "probe did not exit as expected")
            unreproduced.append({"id": ident, "claim": finding.get("claim"), "why": why})
    # The head the critic read at is reported beside the one the runs are read at, and
    # never counted against: a run at the head being judged is what reproduces a finding.
    return {"use": document.get("use"), "head": now["head"], "read_at": document.get("head"),
            "read_at_this_head": document.get("head") == now["head"], "counted": counted,
            "unreproduced": unreproduced, "stale": stale}


# --- what the kept readings found, as numbers -------------------------------


def moment(text: str) -> datetime.datetime:
    """A time carrying its zone; ⛔ one without it is refused, never read as this machine's."""
    try:
        at = datetime.datetime.fromisoformat(text)
    except ValueError as error:
        raise CriticError(f"{text!r} is not an ISO 8601 time ({CITATION}).") from error
    if at.tzinfo is None:
        raise CriticError(f"{text!r} carries no zone ({CITATION}).")
    return at


def _counts(documents: list[reader.Block]) -> reader.Block:
    """One tree's diff readings, oldest first, counted.

    `reproduced_first` is the reproduced findings of the first reading at each head, so a head two
    critics read is comparable with a head one read. ⛔ A finding whose probe never ran is
    `not_run`, never one that failed to reproduce. So is one that did not reproduce at a head other
    than the one the critic read, counted under `ran_elsewhere`: a probe run again after the fix
    replaces the run that showed the defect. `reproduced` is then a lower bound, by that many.
    """
    first: dict[str, reader.Block] = {}
    for document in documents:
        first.setdefault(reader.as_text(document.get("head")), document)
    findings = [one for document in documents for one in _findings(document)]
    return {
        "readings": len(documents), "heads": len(first), "findings": len(findings),
        "reproduced": sum(reproduced(one) for one in findings),
        "not_run": sum("reproduction" not in one for one in findings),
        "ran_elsewhere": sum(
            not reproduced(one) and isinstance(run := one.get("reproduction"), dict)
            and reader.as_block(run).get("head") != document.get("head")
            for document in documents for one in _findings(document)),
        "reproduced_first": sum(reproduced(one) for document in first.values()
                                for one in _findings(document)),
    }


def _when_read(reading: tuple[str, str, reader.Block]) -> tuple[str, str]:
    """A reading's place among its tree's: when it was handed back, then its agent."""
    at, agent, _document = reading
    return at, agent


def figures(directory: str, since: datetime.datetime, until: datetime.datetime) -> reader.Block:
    """The diff readings kept from `since` up to `until`, counted by the tree each was read in.

    A tree is one item's, so `heads` is how many states of a change were read until its review
    ended. The runs are read as they were taken, whatever head the tree stands at now, which is
    what `tally` refuses to do for a verdict. ⛔ No finding's text is printed.
    """
    import handback  # noqa: PLC0415 -- the hook that keeps a critic's report

    held: dict[str, list[tuple[str, str, reader.Block]]] = {}
    unread: list[reader.Value] = []
    names = sorted(os.listdir(directory)) if os.path.isdir(directory) else []
    for name in names:
        path = os.path.join(directory, name)
        if not handback.has_record(path):
            continue
        record = reader.as_block(reader.as_value(handback.record_of(path)))
        agent = name[: -len(".json")]
        if record and record.get("agent_type") != AGENT_TYPE:
            continue
        try:
            at = moment(reader.as_text(record.get("at")))
            if not since <= at < until:
                continue
            document = load(path)
        except (Unreadable, CriticError):
            unread.append(agent)
            continue
        if document.get("use") == "diff":
            tree = os.path.basename(reader.as_text(record.get("tree")).rstrip("/")) or "(none)"
            held.setdefault(tree, []).append((at.isoformat(), agent, document))
    by_tree: reader.Block = {}
    for tree, readings in sorted(held.items()):
        ordered = sorted(readings, key=_when_read)
        by_tree[tree] = _counts([document for _at, _agent, document in ordered])
    rows = [reader.as_block(row) for row in by_tree.values()]
    total: reader.Block = {
        key: sum(value for row in rows if isinstance(value := row[key], int))
        for key in _counts([])}
    return {"since": since.isoformat(), "until": until.isoformat(), "trees": len(rows), **total,
            "by_tree": by_tree, "unread": unread}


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
    counted = sub.add_parser("figures")
    counted.add_argument("--root", required=True, help="a tree of the repository")
    counted.add_argument("--since", required=True, help="a time with its zone")
    counted.add_argument("--until", help="a time with its zone; now where it is not given")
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
        if chosen == "figures":
            import handback  # noqa: PLC0415 -- where a kept report is

            since = moment(_arg(args, "since") or "")
            until = moment(_arg(args, "until") or _now())
            if since >= until:
                raise CriticError(f"`--since` is not before `--until`, so the range holds no "
                                  f"reading ({CITATION}).")
            store, repository = handback.store_of(os.path.abspath(_arg(args, "root") or "."))
            counts = figures(os.path.dirname(handback.kept_path(store, repository, "any")),
                             since, until)
            _print(counts)
            return 2 if counts["unread"] else 0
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
    except (Unreadable, ledger.Unreadable) as error:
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


def _figure_cases(where: str) -> int:
    """The counts over kept reports, against values worked out by hand."""
    import handback  # noqa: PLC0415 -- the hook that keeps a critic's report

    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += not ok

    def keep(agent: str, tree: str, minute: int, head: str, *statuses: int | None,
             use: str = "diff", day: str = "10", ran_at: str = "") -> str:
        """One report whose findings each expect a non-zero exit; None is a probe never run."""
        found: list[reader.Value] = []
        for index, status in enumerate(statuses, start=1):
            finding: reader.Block = {"id": f"f{index}", "claim": "zq-claim", "where": "a.txt",
                                     "firing": True,
                                     "probe": {"command": "false", "expect_exit": NONZERO}}
            if status is not None:
                finding["reproduction"] = {
                    "command": "false", "expect_exit": NONZERO,
                    "head": (ran_at or head) * 40, "worktree": "w", "status": status, "output": "", "taken": "t"}
            found.append(finding)
        document: reader.Block = {"format": FORMAT, "use": use, "head": head * 40,
                                  "findings": found}
        path, _digest = handback.keep(os.path.join(where, "kept"), "repo", agent, AGENT_TYPE,
                                      document, f"/t/{tree}")
        record_path = path[: -len(".json")] + handback.RECORD
        record = reader.as_block(reader.as_value(handback.record_of(path)))
        record["at"] = f"2026-01-{day}T10:{minute:02d}:00Z"
        _write(record_path, record)
        return path

    print("what the kept readings found")
    directory = os.path.join(where, "kept", handback.SUBDIR, "repo")
    since, until = moment("2026-01-10T00:00:00Z"), moment("2026-01-11T00:00:00Z")
    # Tree one: two critics at head a, reproducing 2 of 3 (one never run) and 1 of 1, then one at
    # head b finding nothing. Tree two: one reading, 0 of 1 reproduced. Tree three: one reading at
    # head d whose two probes were run again at head e, one still showing the defect. The names
    # sort against the times, so a reading ordered by its agent takes the wrong one as the first.
    keep("agent-1", "1-one", 5, "a", 1)
    keep("agent-9", "1-one", 1, "a", 1, 1, None)
    keep("agent-5", "1-one", 9, "b")
    keep("agent-3", "3-three", 6, "d", 0, 1, ran_at="e")
    keep("fourth", "2-two", 2, "c", 0)
    keep("a-qa-pass", "2-two", 3, "c", 1, use="qa")
    keep("begun-at-until", "2-two", 0, "d", 1, day="11")
    got = figures(directory, since, until)
    check_that("⛔ readings, heads, and findings reproduced or never run, by tree",
               got["by_tree"] == {
                   "1-one": {"readings": 3, "heads": 2, "findings": 4, "reproduced": 3,
                             "not_run": 1, "ran_elsewhere": 0, "reproduced_first": 2},
                   "2-two": {"readings": 1, "heads": 1, "findings": 1, "reproduced": 0,
                             "not_run": 0, "ran_elsewhere": 0, "reproduced_first": 0},
                   "3-three": {"readings": 1, "heads": 1, "findings": 2, "reproduced": 1,
                               "not_run": 0, "ran_elsewhere": 1, "reproduced_first": 1}},
               str(got))
    check_that("and their totals, over the range alone",
               (got["trees"], got["readings"], got["heads"], got["reproduced"],
                got["reproduced_first"], got["unread"]) == (3, 5, 4, 4, 3, []), str(got))
    check_that("⛔ no finding's text is printed", "zq" not in json.dumps(got))
    edited_path = keep("edited", "2-two", 4, "c", 1)
    kept: object = json.loads(Path(edited_path).read_text("utf-8"))
    held = reader.as_block(reader.as_value(kept))
    _findings(held)[0]["claim"] = "reworded"
    _write(edited_path, held)
    after = figures(directory, since, until)
    check_that("⛔ a report edited after its hand-back is listed unread, and in no count",
               after["unread"] == ["edited"] and after["readings"] == 5, str(after))
    check_that("a store that keeps no report counts none",
               figures(os.path.join(where, "nowhere"), since, until)["readings"] == 0)
    refused = False
    try:
        moment("2026-01-10T00:00:00")
    except CriticError:
        refused = True
    check_that("⛔ a time with no zone is refused", refused)
    asked: list[str | None] = []
    real = handback.store_of

    def store_of(cwd: str | None) -> tuple[str, str]:
        asked.append(cwd)
        return os.path.join(where, "kept"), "repo"

    def ran(*more: str) -> tuple[int, reader.Block]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["figures", "--root", where, *more])
        loaded: object = json.loads(out.getvalue())
        return code, reader.as_block(reader.as_value(loaded))

    try:
        setattr(handback, "store_of", store_of)
        listed, printed = ran("--since", "2026-01-10T00:00:00Z")
        backwards, answer = ran("--since", "2026-01-11T00:00:00Z", "--until",
                                "2026-01-10T00:00:00Z")
        os.remove(edited_path)
        clean, _printed = ran("--since", "2026-01-10T00:00:00Z", "--until", "2026-01-11T00:00:00Z")
    finally:
        setattr(handback, "store_of", real)
    check_that("⛔ the command reads the store of `--root` up to now, and exits 2 over an unread one",
               listed == 2 and printed["readings"] == 6 and printed["unread"] == ["edited"]
               and set(asked) == {os.path.abspath(where)}, f"{listed} {printed} {asked}")
    check_that("and 0 where every report in range was read", clean == 0, str(clean))
    check_that("⛔ a range that ends before it opens is refused, never read as no finding",
               backwards == 1 and "refused" in answer and "readings" not in answer,
               f"{backwards} {answer}")
    return failures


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
        "Write on a plain scalar's continuation line, which YAML joins to the first":
            ("name: critic\ntools: Read,\n  Write\n", "`Write`"),
        "a tool list that is a number": ("name: critic\ntools: 3\n", "`3`"),
    }
    for name, (head, fragment) in plants.items():
        reasons = check_agent(f"---\n{head}---\n{body}")
        check_that(f"refused: {name}", any(fragment in reason for reason in reasons),
                   str(reasons) or "held")
    for name, head in (("a block list", "tools:\n  - Read\n  - Grep\n"),
                       ("a block list at no indent", "tools:\n- Read\n- Grep\n"),
                       ("a quoted scalar", 'tools: "Read, Grep"\n'),
                       ("a scalar with a trailing comment", "tools: Read, Grep  # reads only\n")):
        reasons = check_agent(f"---\nname: critic\n{head}---\nx\n")
        check_that(f"held: the same read-only tools as {name}", reasons == [], str(reasons))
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
        check_that("a test pass naming the criterion it judged holds",
                   bool(validate({**good, "use": "test", "criterion": "c2"})))
        answering: object = json.loads(json.dumps(good))
        answering_block = reader.as_block(reader.as_value(answering))
        answering_block["use"] = "qa"
        _findings(answering_block)[0]["answered"] = "s2"
        check_that("a qa finding naming the settled answer it contradicts holds",
                   bool(validate(answering_block)))
        printed = reader.as_block(FORM["fields"]).get("format")
        try:
            validate({**good, "format": printed})
            copied = ""
        except Malformed as error:
            copied = str(error)
        check_that("⛔ the format `form` prints is one the document is held to, since a critic "
                   "copies it", not copied, f"{printed!r}: {copied}")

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
            "a test pass naming no criterion": (lambda d: d.update({"use": "test"}),
                                                "names no criterion"),
            "a test pass naming no criterion id": (
                lambda d: d.update({"use": "test", "criterion": "the first"}), "names no criterion"),
            "a diff pass naming a criterion": (lambda d: d.update({"criterion": "c1"}),
                                               "only a `test` pass"),
            "a diff pass naming a settled answer": (
                lambda d: first(d).update({"answered": "s1"}), "only a `qa` pass"),
            "a qa finding naming no settled answer's id": (
                lambda d: (d.update({"use": "qa"}), first(d).update({"answered": "the menu"})),
                "settled answer's id"),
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
        check_that("tally reports the head the critic read at beside the one it counts at",
                   answer["read_at"] == head and answer["read_at_this_head"] is True, str(answer))

        def edit_probe(part: str, value: reader.Value) -> reader.Block:
            loaded: object = json.loads(json.dumps(after))
            copy = reader.as_block(reader.as_value(loaded))
            for finding in _findings(copy):
                if finding.get("id") == "f2":
                    reader.as_block(finding["probe"])[part] = value
            return copy

        for part, value in (("expect_exit", 1), ("command", "grep -q one a.txt")):
            reread = tally(edit_probe(part, value), root)
            stale_ids = [reader.as_block(entry).get("id")
                         for entry in reader.as_list(reread["stale"])]
            counted_ids = [reader.as_block(entry).get("id")
                           for entry in reader.as_list(reread["counted"])]
            check_that(f"a probe whose {part} was edited after its run reads stale, not counted",
                       "f2" in stale_ids and "f2" not in counted_ids, str(reread))

        hung = planted(lambda d: d.update({"findings": [
            {"id": "f1", "claim": "a probe that hangs", "where": "nowhere", "firing": True,
             "probe": {"command": "sleep 5", "expect_exit": NONZERO}}]}))
        _write(path, hung)
        _quiet_main(["reproduce", "--file", path, "--root", root, "--timeout", "0.5"])
        timed = tally(load(path), root)
        timed_why = [reader.as_block(entry).get("why")
                     for entry in reader.as_list(timed["unreproduced"])]
        check_that("a probe that timed out settles nothing, even against \"nonzero\"",
                   not timed["counted"] and timed_why == ["probe timed out"], str(timed))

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
        _write(path, good)
        not_a_tree = os.path.join(where, "not-a-tree")
        os.makedirs(not_a_tree)
        for operation in ("tally", "reproduce"):
            check_that(f"{operation} over a root that is no work tree exits 2",
                       _quiet_main([operation, "--file", path, "--root", not_a_tree]) == 2)
        import handback  # noqa: PLC0415 -- the hook that keeps a critic's report

        kept, _digest = handback.keep(os.path.join(where, "store"), "repo", "agent-c",
                                      "mjolnir:critic", load(path))
        check_that("a report the hand-back hook kept is read through --file as it was kept",
                   _quiet_main(["probes", "--file", kept]) == 0)
        held = load(kept)
        first(held)["claim"] = "reworded after the hand-back"
        _write(kept, held)
        check_that("⛔ and once it is edited after the hand-back it is refused, naming the digest",
                   _quiet_main(["probes", "--file", kept]) == 2)
        failures += _figure_cases(where)

    print(f"\n{'all held' if not failures else f'{failures} failed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
