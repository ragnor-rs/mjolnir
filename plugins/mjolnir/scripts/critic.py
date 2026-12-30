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
    critic.py form [--with-areas]                  the findings format, with the field a critic
                                                   given areas states them in
    critic.py agent [--file F]                     hold the agent definition's tool list
    critic.py probes --file F                      list every probe, to be read before any is run
    critic.py reproduce --file F --root R [--timeout S]
                                                   run each probe in R and bind what came back
    critic.py tally --file F --root R              which findings count, at R's state now
    critic.py areas --base B --head H --critics N [--add AREA=WHY]... --root R --skills-root S
                                                   the areas a change needs, shared out over N critics
    critic.py covered --base B --head H --file F... [--add AREA=WHY]... --root R --skills-root S
                                                   which needed area no report states
    critic.py briefs --file F... --skills-root S   hold the briefs of one round, before the dispatch
    critic.py together --file F... --root R [--same 1:f1,2:f3]... [--against 1:f2,2:f4]...
                                                   every finding of several reports, grouped by defect
    critic.py figures --root R --since T [--until T]
                                                   count what the kept diff readings of R's
                                                   repository found, by the tree each was read in
    critic.py --self-test                          plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `agent`: the tool list holds; for
`tally` and `together`: no finding counts; for `covered`: no needed area is
missing; for `briefs`: no brief departs from the rule), 1 a request was refused,
the tool list was refused, `tally` or `together` found a finding that counts, or
`covered` or `briefs` found what it names, 2 a file or the tree could not be
read, or a findings file does not hold to the format, 3 the project gives critics
no areas, so `areas` and `covered` do not run. `figures` prints its counts and
exits 2 where they leave out a report it lists as unread.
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
from collections.abc import Collection, Sequence
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser
import _critic_areas as critic_areas  # noqa: E402
import _record_store as record_store  # noqa: E402 -- § 44's binding, never a second one
import radius  # noqa: E402
from _frontmatter import CITATION, Unreadable as Unreadable, frontmatter, tools_of  # noqa: E402
from _findings_form import (  # noqa: E402
    AGENT_ID as AGENT_ID, _findings, claims_digest as claims_digest,
)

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
CRITERION = re.compile(r"^c[1-9][0-9]*$")
SETTLED = re.compile(r"^s[1-9][0-9]*$")
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")
NONZERO = "nonzero"
NONE_STATED = "none stated"
NO_AREAS = 3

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
                        "not exit as expected, one the shell could not run (126, 127) and one a "
                        "signal ended among them",
        "stale": "the probe ran at another state of the tree, or the probe was edited after it "
                 "ran, so the run reproduced nothing about this tree or this probe",
    },
}

AREAS_FIELD = (f"the areas your brief gave you, as a list out of {', '.join(critic_areas.AREAS)}: "
               "the use `diff` only")
DOCUMENT_KEYS = {"format", "use", "head", "criterion", "findings", "agent", "areas"}
FINDING_KEYS = {"id", "claim", "where", "firing", "dormancy", "answered", "probe", "reproduction"}
PROBE_KEYS = {"command", "expect_exit"}
REPRODUCTION_KEYS = {"command", "expect_exit", "head", "worktree", "status", "output", "taken"}


class CriticError(Exception):
    """A request § 45 refuses, named so the role can fix it."""


class Malformed(Unreadable):
    """A findings file that does not hold to the format."""


# --- the agent's tool list --------------------------------------------------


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
    if "areas" in document:
        if document.get("use") != "diff":
            raise Malformed(f"only a `diff` pass states areas ({CITATION}).")
        wrong = critic_areas.refused_areas(document.get("areas"))
        if wrong is not None:
            raise Malformed(f"the document's areas {wrong} ({CITATION}).")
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


# --- the reproduction and the count -----------------------------------------


OTHERWISE = "probe did not exit as expected"
NOT_RUN = (126, 127)
SIGNALLED = range(129, 193)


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


def _signalled(status: reader.Value) -> bool:
    return isinstance(status, int) and (status < 0 or status in SIGNALLED)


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
        before = {"head": record_store.head(root), "worktree": record_store.worktree_digest(root)}
        status: int | None
        try:
            done = subprocess.run(command, shell=True, cwd=root, capture_output=True,
                                  timeout=timeout, check=False)
            status, output = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired as expired:
            status = None
            output = (expired.stdout or b"") + (expired.stderr or b"") + b"\n(timed out)"
        after = {"head": record_store.head(root), "worktree": record_store.worktree_digest(root)}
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
    now = {"head": record_store.head(root), "worktree": record_store.worktree_digest(root)}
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
            status = reader.as_block(run).get("status") if isinstance(run, dict) else None
            why = ("no probe" if finding.get("probe") is None
                   else "probe not run" if run is None
                   else "probe timed out" if status is None
                   else "the shell could not run the probe" if status in NOT_RUN
                   else "a signal ended the probe" if _signalled(status) else OTHERWISE)
            unreproduced.append({"id": ident, "claim": finding.get("claim"), "why": why})
    # The head the critic read at is reported beside the one the runs are read at, and
    # never counted against: a run at the head being judged is what reproduces a finding.
    return {"use": document.get("use"), "head": now["head"], "read_at": document.get("head"),
            "read_at_this_head": document.get("head") == now["head"], "counted": counted,
            "unreproduced": unreproduced, "stale": stale}


def _references(given: Sequence[str], known: Collection[str], option: str) -> list[list[str]]:
    out: list[list[str]] = []
    for one in given:
        named = [part.strip() for part in one.split(",")]
        unknown = [part for part in named if part not in known]
        if unknown:
            raise CriticError(f"`{option} {one}` names {', '.join(unknown)}, which no report holds; "
                              f"a finding is named as `1:f2`, its report's place and its id "
                              f"({CITATION}).")
        if len(named) < 2 or len(set(named)) != len(named):
            raise CriticError(f"`{option} {one}` does not name two different findings or more "
                              f"({CITATION}).")
        out.append(named)
    return out


def together(documents: list[reader.Block], root: str, same: Sequence[str],
             against: Sequence[str]) -> reader.Block:
    held: dict[str, reader.Block] = {}
    for place, document in enumerate(documents, start=1):
        read = tally(document, root)
        states: dict[str, reader.Block] = {}
        for state in ("counted", "unreproduced", "stale"):
            for entry in reader.as_blocks(read[state]):
                said = f"moved: {reader.as_text(entry['moved'])}" if state == "stale" else \
                    reader.as_text(entry.get("why"))
                states[reader.as_text(entry.get("id"))] = {"state": state, "why": said or None}
        for finding in _findings(document):
            ident = reader.as_text(finding.get("id"))
            shown: reader.Block = {"finding": f"{place}:{ident}", "report": place, "id": ident}
            if "areas" in document:
                shown["areas"] = document["areas"]
            for part in ("claim", "where", "firing", "dormancy", "probe"):
                if part in finding:
                    shown[part] = finding[part]
            held[f"{place}:{ident}"] = {**shown, **states[ident], "against": []}
    groups = _references(same, held, "--same")
    placed = [one for group in groups for one in group]
    twice = sorted({one for one in placed if placed.count(one) > 1})
    if twice:
        raise CriticError(f"{', '.join(twice)} is given to two groups; a finding is about one "
                          f"defect, so join the groups or leave it in one ({CITATION}).")
    for contrary in _references(against, held, "--against"):
        for one in contrary:
            marked = reader.as_texts(held[one]["against"])
            held[one]["against"] = [*marked, *(other for other in contrary
                                               if other != one and other not in marked)]
    grouped = {group[0]: group for group in groups}
    shown_groups: list[reader.Value] = []
    for name in held:
        opening = next((first for first, group in grouped.items() if name in group), None)
        if opening is None:
            shown_groups.append({"findings": [held[name]]})
        elif opening in grouped and name == min(grouped[opening], key=list(held).index):
            shown_groups.append({"findings": [held[one] for one in grouped[opening]]})
    return {"head": record_store.head(root), "reports": len(documents), "findings": len(held),
            "counted": sum(one["state"] == "counted" for one in held.values()),
            "groups": shown_groups}


def moment(text: str) -> datetime.datetime:
    try:
        at = datetime.datetime.fromisoformat(text)
    except ValueError as error:
        raise CriticError(f"{text!r} is not an ISO 8601 time ({CITATION}).") from error
    if at.tzinfo is None:
        raise CriticError(f"{text!r} carries no zone ({CITATION}).")
    return at


def _first_reading(at_one_head: list[reader.Block]) -> list[reader.Block]:
    out = at_one_head[:1]
    seen = set(reader.as_texts(out[0].get("areas"))) if out else set[str]()
    for document in at_one_head[1:]:
        areas = set(reader.as_texts(document.get("areas")))
        if seen and areas - seen:
            out.append(document)
            seen |= areas
    return out


def _ran_elsewhere(documents: list[reader.Block]) -> int:
    return sum(not reproduced(one) and isinstance(run := one.get("reproduction"), dict)
               and reader.as_block(run).get("head") != document.get("head")
               for document in documents for one in _findings(document))


def _counts(documents: list[reader.Block]) -> reader.Block:
    heads: dict[str, list[reader.Block]] = {}
    for document in documents:
        heads.setdefault(reader.as_text(document.get("head")), []).append(document)
    first = [document for held in heads.values() for document in _first_reading(held)]
    findings = [one for document in documents for one in _findings(document)]
    return {
        "readings": len(documents), "heads": len(heads),
        "heads_several": sum(len(held) > 1 for held in heads.values()),
        "no_area": sum("areas" not in document for document in documents),
        "findings": len(findings),
        "reproduced": sum(reproduced(one) for one in findings),
        "not_run": sum("reproduction" not in one for one in findings),
        "ran_elsewhere": _ran_elsewhere(documents),
        "reproduced_first": sum(reproduced(one) for document in first
                                for one in _findings(document)),
        "ran_elsewhere_first": _ran_elsewhere(first),
    }


def _by_area(documents: list[reader.Block]) -> reader.Block:
    rows: dict[str, list[reader.Block]] = {}
    for document in documents:
        for area in reader.as_texts(document.get("areas")) or [NONE_STATED]:
            rows.setdefault(area, []).append(document)
    return {area: {"readings": len(rows[area]),
                   "findings": sum(len(_findings(one)) for one in rows[area]),
                   "reproduced": sum(reproduced(found) for one in rows[area]
                                     for found in _findings(one))}
            for area in (*critic_areas.AREAS, NONE_STATED) if area in rows}


def _when_read(reading: tuple[str, str, reader.Block]) -> tuple[str, str]:
    at, agent, _document = reading
    return at, agent


def figures(directory: str, since: datetime.datetime, until: datetime.datetime) -> reader.Block:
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
            "by_area": _by_area([document for readings in held.values()
                                 for _at, _agent, document in readings]),
            "by_tree": by_tree, "unread": unread}


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _args(args: argparse.Namespace, name: str) -> list[str]:
    given: object = getattr(args, name, None)
    return reader.as_texts(reader.as_value(given))


def _areas_command(chosen: str, args: argparse.Namespace) -> int:
    config = reader.load(_arg(args, "skills_root") or ".")
    if config.get(reader.CRITIC_AREAS_KEY) != reader.CRITIC_AREAS_BY_CHANGE:
        _print({"runs": False, "reason": (
            f"`{reader.CRITIC_AREAS_KEY}` is not `{reader.CRITIC_AREAS_BY_CHANGE}`, so every critic "
            f"is given the same brief and no area ({CITATION}).")})
        return NO_AREAS
    run = radius.git_runner(os.path.abspath(_arg(args, "root") or "."))
    base, head = _arg(args, "base") or "", _arg(args, "head") or ""
    read = critic_areas.needs(run, config, base, head,
                              critic_areas.additions(_args(args, "add")))
    answer = critic_areas.answer(read)
    if chosen == "areas":
        count: object = getattr(args, "critics", None)
        held = critic_areas.shared_out(list(read.needed), count if isinstance(count, int) else 0)
        _print({"runs": True, "critics": [
            {"areas": list[reader.Value](one), "brief_line": critic_areas.areas_line(one)}
            for one in held], **answer})
        return 0
    missing, reports = critic_areas.covered(
        list(read.needed), {one: load(one) for one in _args(args, "file")},
        critic_areas.change_commits(run, base, head))
    _print({"runs": True, "holds": not missing, "missing": list[reader.Value](missing),
            "brief_line": critic_areas.areas_line(missing or list(read.needed)),
            "reports": reports, **answer})
    return 1 if missing else 0


def _briefs_command(args: argparse.Namespace) -> int:
    config = reader.load(_arg(args, "skills_root") or ".")
    texts = [Path(one).read_text(encoding="utf-8") for one in _args(args, "file")]
    departures = critic_areas.brief_departures(
        texts, config.get(reader.CRITIC_AREAS_KEY) == reader.CRITIC_AREAS_BY_CHANGE)
    _print({"briefs": len(texts), "holds": not departures, "departures": departures})
    return 1 if departures else 0


def _print(answer: reader.Value) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    form = sub.add_parser("form")
    form.add_argument("--with-areas", action="store_true",
                      help="print the field a critic given areas states them in")
    agent = sub.add_parser("agent")
    agent.add_argument("--file", default=AGENT, help="the agent definition to hold")
    for name in ("probes", "reproduce", "tally"):
        command = sub.add_parser(name)
        command.add_argument("--file", required=True, help="the findings file")
        if name != "probes":
            command.add_argument("--root", required=True, help="the tree the probes run in")
        if name == "reproduce":
            command.add_argument("--timeout", type=float, default=300.0)
    for name in ("areas", "covered"):
        command = sub.add_parser(name)
        command.add_argument("--base", required=True, help="the ref the change merges into")
        command.add_argument("--head", required=True, help="the change's head")
        command.add_argument("--add", action="append", default=list[str](), metavar="AREA=WHY",
                             help="an area the role sees the change needs, and why")
        command.add_argument("--root", required=True, help="the tree the change is in")
        command.add_argument("--skills-root", required=True, help="the skills root (§ 1)")
        if name == "areas":
            command.add_argument("--critics", type=int, required=True,
                                 help="how many critics read the diff")
        else:
            command.add_argument("--file", action="append", default=list[str](), help="a findings file")
    briefs = sub.add_parser("briefs")
    briefs.add_argument("--file", action="append", required=True, help="one critic's brief")
    briefs.add_argument("--skills-root", required=True, help="the skills root (§ 1)")
    joined = sub.add_parser("together")
    joined.add_argument("--file", action="append", required=True, help="a findings file")
    joined.add_argument("--root", required=True, help="the tree the probes ran in")
    joined.add_argument("--same", action="append", default=list[str](), metavar="1:f1,2:f3",
                        help="findings about one defect, each as its report's place and its id")
    joined.add_argument("--against", action="append", default=list[str](), metavar="1:f2,2:f4",
                        help="findings that contradict each other")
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
        with_areas: object = getattr(args, "with_areas", False)
        _print({**FORM, "fields": {**reader.as_block(FORM["fields"]), "areas": AREAS_FIELD}}
               if with_areas else FORM)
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
        if chosen in ("areas", "covered"):
            return _areas_command(chosen, args)
        if chosen == "briefs":
            return _briefs_command(args)
        if chosen == "together":
            shown = together([load(one) for one in _args(args, "file")],
                             os.path.abspath(_arg(args, "root") or "."), _args(args, "same"),
                             _args(args, "against"))
            _print(shown)
            return 1 if shown["counted"] else 0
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
    except (Unreadable, record_store.Unreadable) as error:
        print(str(error), file=sys.stderr)
        return 2
    except (reader.ConfigError, critic_areas.UnreadError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except (CriticError, critic_areas.AreaError) as error:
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
    import handback  # noqa: PLC0415 -- the hook that keeps a critic's report

    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += not ok

    def keep(agent: str, tree: str, minute: int, head: str, *statuses: int | None,
             use: str = "diff", day: str = "10", ran_at: str = "",
             areas: Sequence[str] = ()) -> str:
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
        if areas:
            document["areas"] = list[reader.Value](areas)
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
                   "1-one": {"readings": 3, "heads": 2, "heads_several": 1, "no_area": 3,
                             "findings": 4, "reproduced": 3, "not_run": 1, "ran_elsewhere": 0,
                             "reproduced_first": 2, "ran_elsewhere_first": 0},
                   "2-two": {"readings": 1, "heads": 1, "heads_several": 0, "no_area": 1,
                             "findings": 1, "reproduced": 0, "not_run": 0, "ran_elsewhere": 0,
                             "reproduced_first": 0, "ran_elsewhere_first": 0},
                   "3-three": {"readings": 1, "heads": 1, "heads_several": 0, "no_area": 1,
                               "findings": 2, "reproduced": 1, "not_run": 0, "ran_elsewhere": 1,
                               "reproduced_first": 1, "ran_elsewhere_first": 1}},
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
    day = moment("2026-01-05T00:00:00Z"), moment("2026-01-06T00:00:00Z")
    keep("code", "4-four", 1, "f", 1, 1, day="05", areas=("behaviour", "harm"))
    keep("docs", "4-four", 2, "f", 1, 0, day="05", areas=("texts",), ran_at="e")
    keep("docs-again", "4-four", 3, "f", 1, 1, 1, day="05", areas=("texts",))
    keep("unstated", "4-four", 4, "f", 1, day="05")
    split = reader.as_block(reader.as_block(figures(directory, *day)["by_tree"])["4-four"])
    check_that("⛔ two reports of one round with different areas are one first reading, and a second "
               "reading of an area, or one stating none, is not in it",
               (split["reproduced_first"], split["ran_elsewhere_first"], split["reproduced"],
                split["heads"], split["heads_several"], split["no_area"]) == (3, 1, 7, 1, 1, 1),
               str(split))
    check_that("and what each area's reports found is counted by area, those stating none apart",
               figures(directory, *day)["by_area"] == {
                   "behaviour": {"readings": 1, "findings": 2, "reproduced": 2},
                   "texts": {"readings": 2, "findings": 5, "reproduced": 4},
                   "harm": {"readings": 1, "findings": 2, "reproduced": 2},
                   NONE_STATED: {"readings": 1, "findings": 1, "reproduced": 1}},
               str(figures(directory, *day)["by_area"]))
    keep("before-areas", "5-five", 1, "f", 1, day="06")
    keep("with-areas", "5-five", 2, "f", 1, day="06", areas=("texts",))
    closed = figures(directory, moment("2026-01-06T00:00:00Z"), moment("2026-01-07T00:00:00Z"))
    check_that("a first report that states no area is the first reading by itself",
               closed["reproduced_first"] == 1 and closed["no_area"] == 1, str(closed))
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


def _answered(argv: list[str]) -> tuple[int, reader.Block]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = main(argv)
    loaded: object = json.loads(out.getvalue() or "{}")
    return code, reader.as_block(reader.as_value(loaded))


def _area_cases(where: str) -> int:
    failures = 0

    def check_that(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += not ok

    print("the areas, and the classes that belong to them")
    surface = Path(critic_areas.SURFACE_PART).read_text(encoding="utf-8")
    check_that("⛔ the areas are the ones the surface's table states",
               critic_areas.surface_areas(surface) == critic_areas.AREAS,
               critic_areas.surface_areas(surface))
    row = next(line for line in surface.splitlines() if line.startswith("| `harm` |"))
    for name, planted in (("lacks an area", surface.replace(row + "\n", "")),
                          ("adds one", surface.replace(row, f"{row}\n{row.replace('harm', 'speed')}"))):
        check_that(f"⛔ a table that {name} no longer agrees",
                   critic_areas.surface_areas(planted) != critic_areas.AREAS)
    listed = Path(critic_areas.CLASS_LIST).read_text(encoding="utf-8")
    check_that("every class of the review's list belongs to exactly one area",
               critic_areas.class_refusals(listed) == [], critic_areas.class_refusals(listed))
    marker = "**A restated fact.** Area: `texts`."
    for name, entry in (("whose name takes two lines", "- **A planted\n  class.** Its text.\n"),
                        ("whose name is not in bold", "- A planted class.\n")):
        refusals = critic_areas.class_refusals(
            listed.replace(critic_areas.CLOSES, f"{entry}\n{critic_areas.CLOSES}", 1))
        check_that(f"⛔ a class of no area {name} is refused",
                   len(refusals) == 1 and "'A planted class.'" in refusals[0], refusals)
    for name, now, said in (("no area", "**A restated fact.**", "states no area"),
                            ("two areas", f"{marker} Area: `harm`.", "states 2 areas"),
                            ("an unknown area", marker.replace("texts", "speed"), "'speed'")):
        refusals = critic_areas.class_refusals(listed.replace(marker, now))
        check_that(f"⛔ a class of {name} is refused by its name",
                   len(refusals) == 1 and "'A restated fact.'" in refusals[0]
                   and said in refusals[0], refusals)
    check_that("⛔ a list that is not found is refused, never read as one that holds",
               bool(critic_areas.class_refusals("nothing here")))

    print("the areas a change needs")
    root = os.path.join(where, "changed")
    os.makedirs(root)
    for words in (("init", "-q"), ("config", "user.email", "the-suite"),
                  ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false")):
        _git(root, *words)

    def change(branch: str, files: dict[str, str]) -> str:
        _git(root, "checkout", "-q", *(("-b", branch, "base") if branch != "base" else
                                       ("-b", branch)))
        for name, text in files.items():
            path = Path(root, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        _git(root, "add", ".")
        _git(root, "commit", "-q", "-m", branch)
        return record_store.head(root)

    change("base", {"auth/login.py": "x = 1\n", "app.py": "import helper\n", "a.py": "y = 1\n",
                    "notes.md": "one\n", "drop/old.sql": "1\n"})
    both = change("both", {"auth/login.py": "x = 2\n", "notes.md": "two\n"})
    neither = change("neither", {"a.py": "y = 2\n"})
    change("outward", {"helper.py": "z = 1\n", "alone.py": "w = 1\n"})
    change("one-way", {"drop/old.sql": "2\n"})
    with open(os.path.join(HERE, "..", "config", "examples", "none.yaml"),
              encoding="utf-8") as handle:
        example = handle.read()

    def project(name: str, setting: str, lists: bool) -> str:
        skills = os.path.join(where, name)
        os.makedirs(os.path.join(skills, ".claude"))
        stated = example.replace("\ncritic_areas: none\n", f"\n{setting}\n")
        loaded: object = reader._load_yaml(stated, name)
        document = reader.as_block(reader.as_value(loaded))
        levels = reader.as_block(document.get("levels"))
        levels["radius"] = {"mode": "read", "guarded": ["auth/**"], "irreversible": ["drop/*.sql"]} \
            if lists else {"mode": "none"}
        document["levels"] = levels
        _write(os.path.join(skills, ".claude", "mjolnir.yaml"), document)
        return skills

    on, off = project("on", "critic_areas: by_change", True), project("off", "", True)
    none = project("none", "critic_areas: none", True)
    unlisted = project("unlisted", "critic_areas: by_change", False)

    def areas(head: str, *more: str, skills: str = on, count: int = 1,
              base: str = "base") -> tuple[int, reader.Block]:
        return _answered(["areas", "--base", base, "--head", head, "--critics", str(count),
                          "--root", root, "--skills-root", skills, *more])

    def names(answer: reader.Block, key: str) -> list[str]:
        return [reader.as_text(one.get("area")) for one in reader.as_blocks(answer.get(key))]

    code, read = areas("both")
    check_that("⛔ a guarded path and a document need harm and texts, each with why",
               code == 0 and names(read, "needed") == ["behaviour", "texts", "harm"]
               and all(one.get("why") for one in reader.as_blocks(read["needed"])), read)
    code, read = areas("neither")
    said = reader.as_text(read.get("reply_line"))
    check_that("⛔ a change touching neither needs neither, and the reply's line names each area left "
               "out with the reason",
               code == 0 and names(read, "needed") == ["behaviour"]
               and names(read, "left_out") == ["texts", "harm", "structure"]
               and all(f"{one['area']} ({one['why']})" in said
                       for one in reader.as_blocks(read["left_out"])), read)
    check_that("a path that cannot be undone needs harm",
               names(areas("one-way")[1], "needed") == ["behaviour", "harm"])
    code, read = areas("outward")
    why = str(reader.as_blocks(read["needed"])[-1].get("why"))
    check_that("an added file another names needs structure, and one nothing names does not",
               names(read, "needed") == ["behaviour", "structure"] and "helper.py" in why
               and "alone.py" not in why, read)
    code, read = areas("both", base="no-such-ref")
    check_that("⛔ a change that cannot be read needs every area, and says so",
               names(read, "needed") == list(critic_areas.AREAS)
               and "could not be read" in str(read["needed"]), read)
    check_that("a project that lists no guarded path has harm read on every change",
               "harm" in names(areas("neither", skills=unlisted)[1], "needed"))
    code, read = areas("neither", "--add", "harm=it sends money")
    check_that("an area the role adds is needed, with its reason, and no longer left out",
               names(read, "needed") == ["behaviour", "harm"] and "it sends money" in str(read)
               and "harm" not in names(read, "left_out"), read)
    for name, given in (("an unknown area", "speed=x"), ("no reason", "harm= ")):
        code, read = areas("neither", "--add", given)
        check_that(f"⛔ an addition with {name} is refused", code == 1 and "refused" in read, read)
    for name, skills in (("unstated", off), ("at `none`", none)):
        code, read = areas("both", skills=skills)
        check_that(f"⛔ with the setting {name} no area is read and no line is printed",
                   code == NO_AREAS and set(read) == {"runs", "reason"}, read)
        code, _read = _answered(["covered", "--base", "base", "--head", "both", "--root", root,
                                 "--skills-root", skills])
        check_that("and no review is held to one", code == NO_AREAS, code)

    shares = [(count, wanted, critic_areas.shared_out(critic_areas.AREAS[:wanted], count))
              for count in range(1, 6) for wanted in range(1, 5)]
    check_that("⛔ the areas never add a critic, and each needed area is held by one",
               all(len(held) == count and all(held)
                   and {area for one in held for area in one} == set(critic_areas.AREAS[:wanted])
                   for count, wanted, held in shares), shares)
    code, read = areas("both", count=2)
    check_that("the command prints as many critics as it was given, each with its brief's line",
               [one.get("brief_line") for one in reader.as_blocks(read["critics"])]
               == [critic_areas.areas_line(["behaviour", "harm"]),
                   critic_areas.areas_line(["texts"])], read)

    print("the areas the reports cover")

    def report(name: str, head: str, areas_read: Sequence[str]) -> str:
        path = os.path.join(where, f"{name}.json")
        document: reader.Block = {"format": FORMAT, "use": "diff", "head": head, "findings": []}
        if areas_read:
            document["areas"] = list[reader.Value](areas_read)
        _write(path, document)
        return path

    _git(root, "checkout", "-q", "both")
    Path(root, "a.py").write_text("y = 3\n", encoding="utf-8")
    _git(root, "commit", "-q", "-am", "fixed")

    def covering(*files: str) -> tuple[int, reader.Block]:
        return _answered(["covered", "--base", "base", "--head", "both", "--root", root,
                          "--skills-root", on, *(word for one in files for word in ("--file", one))])

    code_report = report("code", both, ("behaviour",))
    texts_report = report("texts", both, ("texts",))
    harm_report = report("harm", record_store.head(root), ("harm",))
    code, read = covering(code_report, texts_report)
    check_that("⛔ a needed area no report states is named, and the review does not end",
               code == 1 and read["missing"] == ["harm"]
               and read["brief_line"] == critic_areas.areas_line(["harm"]), read)
    code, read = covering(code_report, texts_report, harm_report)
    check_that("reports of the change's earlier commit count, and the full set exits 0, with the line "
               "one more critic would carry",
               code == 0 and read["missing"] == []
               and read["brief_line"] == critic_areas.areas_line(["behaviour", "texts", "harm"]), read)
    for name, path in (("read on another branch", report("other", neither, ("harm",))),
                       ("that states no area", report("silent", both, ()))):
        code, read = covering(code_report, texts_report, path)
        check_that(f"⛔ a report {name} covers nothing, and says why",
                   code == 1 and read["missing"] == ["harm"]
                   and bool(reader.as_blocks(read["reports"])[-1].get("why")), read)

    check_that("⛔ a change whose commits cannot be read exits 2, never as an area with no report",
               _quiet_main(["covered", "--base", "no-such-ref", "--head", "both", "--root", root,
                            "--skills-root", on, "--file", code_report]) == 2)

    print("the briefs")

    def briefs(skills: str, *texts: str) -> tuple[int, reader.Block]:
        words = ["briefs", "--skills-root", skills]
        for index, text in enumerate(texts):
            path = os.path.join(where, f"brief-{index}.md")
            Path(path).write_text(text, encoding="utf-8")
            words += ["--file", path]
        return _answered(words)

    whole = ("You read only, and never fix. Only the probe settles whether a defect is real. Only "
             "lines the change adds are read for a comment. Another critic reads the same diff.\n")
    line = critic_areas.areas_line
    check_that("two equal briefs hold with the setting off, ordinary uses of `only` included",
               briefs(off, whole, whole)[0] == 0, briefs(off, whole, whole))
    check_that("two equal briefs hold with the setting at `none`, and two that differ do not",
               briefs(none, whole, whole)[0] == 0
               and briefs(none, whole, whole + "And look at the port.\n")[0] == 1)
    forbids = whole + ("Do not limit yourself to the documents, never read only part of the change, "
                       "and don't skip the rest.\n")
    check_that("a brief that forbids a partial reading is not reported",
               briefs(off, forbids, forbids)[0] == 0, briefs(off, forbids, forbids))
    check_that("⛔ with it off, two briefs that differ do not hold",
               briefs(off, whole, whole + "And look at the port.\n")[0] == 1)
    check_that("⛔ nor do briefs that state areas",
               briefs(off, whole + line(["texts"]), whole + line(["texts"]))[0] == 1)
    two = whole + line(["behaviour"]), whole + line(["texts", "harm"])
    check_that("with it on, two briefs that differ in their areas line alone hold",
               briefs(on, *two)[0] == 0, briefs(on, *two))
    check_that("⛔ with it on, a brief with no areas line, or another difference, does not hold",
               briefs(on, whole, whole)[0] == 1
               and briefs(on, two[0], two[1] + "\nLook at the port.\n")[0] == 1)
    for name, skills, tail in (("off", off, ""), ("on", on, line(["texts"]))):
        for told in ("Your half is the code.", "**Your part is** the texts.",
                      "Read only the\ndocuments.", "A second critic reads the code itself.",
                      "Do not read the rest.", "Limit yourself to the scripts."):
            code, read = briefs(skills, f"{whole}{told}\n{tail}")
            found = [reader.as_text(one.get("words")) for one in reader.as_blocks(read["departures"])]
            check_that(f"⛔ with it {name}, {told!r} is reported with the words",
                       code == 1 and len(found) == 1 and bool(found[0]), read)

        halves = [f"{whole}Your half is the {part}.\n{tail}" for part in ("code", "texts")]
        code, read = briefs(skills, *halves)
        check_that(f"⛔ with it {name}, each of two briefs that hand over a half is reported",
                   code == 1 and [one.get("brief") for one in reader.as_blocks(read["departures"])
                                  if one.get("words") == "Your half"] == [1, 2], read)

    print("the field a report states its areas in")
    digested: reader.Block = {"use": "diff", "head": both, "findings": []}
    plain: reader.Block = {"format": FORMAT, **digested}
    check_that("⛔ a report without the field keeps the digest it had before the field existed",
               claims_digest(plain) == hashlib.sha256(json.dumps(
                   digested, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest())
    check_that("and one with it is bound to what it stated",
               claims_digest({**plain, "areas": ["texts"]})
               != claims_digest({**plain, "areas": ["harm"]}))
    fields: dict[str, reader.Block] = {
        "an unknown area": {"areas": ["speed"]}, "an area twice": {"areas": ["texts", "texts"]},
        "an empty list": {"areas": list[reader.Value]()},
        "areas on another use": {"use": "qa", "areas": ["texts"]}}
    for name, field in fields.items():
        refused = False
        try:
            validate({**plain, **field})
        except Malformed:
            refused = True
        check_that(f"refused: {name}", refused)
    check_that("the format prints the field only where it is asked for",
               "areas" not in reader.as_block(_answered(["form"])[1]["fields"])
               and "areas" in reader.as_block(_answered(["form", "--with-areas"])[1]["fields"]))

    print("the findings of several critics")

    def raised(name: str, *probes: str) -> str:
        path = os.path.join(where, f"{name}.json")
        _write(path, {"format": FORMAT, "use": "diff", "head": both, "findings": [
            {"id": f"f{index}", "claim": f"{name} {index}", "where": "a.py", "firing": True,
             "probe": {"command": probe, "expect_exit": 0}}
            for index, probe in enumerate(probes, start=1)]})
        _quiet_main(["reproduce", "--file", path, "--root", root])
        return path

    one, other = raised("one", "true", "test 1 = 1", "false"), raised("other", "false", "test 2 = 2")

    def shown(*more: str) -> tuple[int, reader.Block]:
        return _answered(["together", "--file", one, "--file", other, "--root", root, *more])

    code, read = shown("--same", "1:f1,2:f2", "--against", "1:f2,2:f1")
    groups = [[reader.as_text(found.get("finding")) for found in
               reader.as_blocks(group.get("findings"))] for group in reader.as_blocks(read["groups"])]
    every = {reader.as_text(found.get("finding")): found for group in reader.as_blocks(read["groups"])
             for found in reader.as_blocks(group.get("findings"))}
    check_that("⛔ one defect is one group with both ids and both probes",
               ["1:f1", "2:f2"] in groups
               and [reader.as_block(every[ref]["probe"])["command"] for ref in ("1:f1", "2:f2")]
               == ["true", "test 2 = 2"], read)
    check_that("⛔ a finding one critic raised is shown, and as many are shown as were read",
               ["1:f3"] in groups and len(every) == read["findings"] == 5, read)
    check_that("⛔ two that contradict each other are both shown, each marked with the other",
               every["1:f2"]["against"] == ["2:f1"] and every["2:f1"]["against"] == ["1:f2"], read)
    check_that("each carries its own state, and a finding that counts exits 1",
               code == 1 and read["counted"] == 3 and every["2:f1"]["state"] == "unreproduced", read)
    for name, more in (("a finding no report holds", ("--same", "1:f1,2:f9")),
                       ("a finding in two groups", ("--same", "1:f1,2:f1", "--same", "1:f1,2:f2")),
                       ("a group of one", ("--same", "1:f1"))):
        code, read = shown(*more)
        check_that(f"⛔ refused: {name}", code == 1 and "refused" in read, read)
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

        for command, reason in (("no-such-command-here", "the shell could not run the probe"),
                                ("./a.txt", "the shell could not run the probe"),
                                ("kill -9 $$", "a signal ended the probe"),
                                ("sh -c 'kill -9 $$'; exit $?", "a signal ended the probe")):
            not_run = planted(lambda d: d.update({"findings": [
                {"id": "f1", "claim": "a probe no shell runs", "where": "nowhere", "firing": True,
                 "probe": {"command": command, "expect_exit": 0}}]}))
            _write(path, not_run)
            _quiet_main(["reproduce", "--file", path, "--root", root])
            settled = tally(load(path), root)
            settled_why = [reader.as_block(entry).get("why")
                           for entry in reader.as_list(settled["unreproduced"])]
            check_that(f"`{command}` is told apart from a probe that ran and exited otherwise",
                       not settled["counted"] and settled_why == [reason], str(settled))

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
        planting["head"] = record_store.head(root)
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
        stopped = handback.kept_path(os.path.join(where, "store"), "repo", "agent-stopped")
        for operation in ("tally", "reproduce"):
            check_that(f"⛔ a critic stopped before it ended has no report, and {operation} gives "
                       "no verdict", not handback.has_record(stopped) and _quiet_main(
                           [operation, "--file", stopped, "--root", root]) == 2)
        held = load(kept)
        first(held)["claim"] = "reworded after the hand-back"
        _write(kept, held)
        check_that("⛔ and once it is edited after the hand-back it is refused, naming the digest",
                   _quiet_main(["probes", "--file", kept]) == 2)
        failures += _figure_cases(where)
        failures += _area_cases(where)

    print(f"\n{'all held' if not failures else f'{failures} failed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
