#!/usr/bin/env python3
"""Keep the readings a QA critic judges, as an evidence bundle per criterion.

The rule is `plugins/mjolnir/config/schema.md § 48`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never decides whether the running work meets a criterion.** A
reading is a command the dispatching role ran in the item's tree, and its state
is taken from how the command exited and from the count it printed in § 16's
form, never from a word somebody typed. Whether the readings show the
criterion is the QA critic's judgement, and the carrier holds only what it can:
the bundle's shape, the binding every reading carries, the executed count a
passing reading cannot stand without, the reason an uncovered criterion cannot
stand without, the refusal of a command that would reach a live environment,
and the critic's pass recorded against the state it read.

The criteria are the item's ledger's (§ 44), by id. The bundle holds no second
copy of their wording, only a digest of it per reading, so a criterion reworded
since a reading answers nothing.

Usage:
    qa.py [--skills-root S] form                   the bundle's format and readings
    qa.py [--skills-root S] path --item N [--root R]
                                                   where the item's bundle is kept
    qa.py [--skills-root S] take --item N --criterion ID --command CMD
                                  [--artifact P] [--timeout S] [--root R]
                                                   run one reading in R and keep its evidence
    qa.py [--skills-root S] uncover --item N --criterion ID --reason TEXT [--root R]
                                                   stand a criterion no reading can establish
    qa.py [--skills-root S] confirm --item N --findings F [--root R]
                                                   record the QA critic's pass over the bundle
    qa.py [--skills-root S] read --item N [--root R]
                                                   every criterion's evidence at the tree's state now
    qa.py --self-test                              plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `read`: every criterion passing on
a reading at this state of the tree or uncovered with a reason, under a QA
critic's pass read at this state; for `take`: the reading passed), 1 a request
was refused, or `read` or `take` found a criterion open, 2 the configuration,
the tree, the ledger, the bundle or a findings file could not be read, or the
bundle on disk does not hold to the format.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Callable, Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser
import executed  # noqa: E402 -- § 16's grammar, never a second one
import ledger  # noqa: E402 -- § 44's binding and criteria, never a second copy

CITATION = "§ 48"
FORMAT = 1
SUBDIR = "qa"

PASSING, FAILING = "passing", "failing"
READING_STATES = (PASSING, FAILING)
# What `read` says of a criterion. ⛔ Only the first two let the bundle hold.
UNCOVERED, OPEN, STALE = "uncovered", "open", "stale"
LOCAL = "local"
LIVE_GUARD_TOOLS = "live_guard.session_tools"
LIVE_GUARD_LOCAL = "live_guard.local_names"

FORM: reader.Block = {
    "format": f"JSON, one file per item, `format: {FORMAT}`, kept beside the item's ledger",
    "fields": {
        "format": FORMAT,
        "item": "the item, by identifier; a bundle read for another item is refused",
        "criteria": "one entry per criterion the bundle has evidence or a reason for, by the "
                    "ledger's id",
        "confirmed": "{findings, bundle, head, worktree, config, taken, agent, claims}: the QA "
                     "critic's pass that counted no finding, written by `confirm`, with a digest of "
                     "the readings it judged and, where its findings name the critic's agent, that "
                     "agent and a digest of what the critic itself wrote; a reading taken or a "
                     "criterion uncovered since unseats it",
    },
    "criterion": {
        "id": "the ledger's id for it, c1, c2, ...",
        "reason": "why no reading can establish it; present only where it stands uncovered",
        "readings": "the readings taken for it, oldest first; absent where it stands uncovered",
    },
    "reading": {
        "text": "a digest of the criterion's wording in the ledger when the reading was taken",
        "head": "the commit the tree stood at",
        "worktree": "a digest of what the tree held beyond that commit",
        "config": "a digest of the configuration file the command ran under",
        "environment": "{kind, tree, platform, inherited}: kind is always `local`; the names of "
                       "the variables the command was handed",
        "command": "the command, verbatim",
        "status": "its exit status",
        "executed": "the count it printed as `executed N` (§ 16); null where it printed none",
        "skipped": "[{count, wanted}] for each `skipped N <what it wanted>` it printed",
        "report": "every line of its output § 16's grammar matched, verbatim; `executed` and "
                  "`skipped` are read off these lines and refused where they disagree",
        "output": "the tail of its output",
        "artifact": "{path, digest}: a copy kept in the store of a file the run wrote; optional",
        "state": "passing only where it exited zero, executed one case or more and every skip "
                 "says what it wanted; failing otherwise",
        "taken": "when, UTC",
    },
    "readings": {
        PASSING: "the latest reading is at the tree's state now, and passed",
        FAILING: "the latest reading is at the tree's state now, and failed",
        STALE: "the latest reading was taken at another head, tree or configuration: refused",
        OPEN: "no reading was taken",
        UNCOVERED: "no reading can establish it, with the written reason",
    },
}

BUNDLE_KEYS = {"format", "item", "criteria", "confirmed"}
CRITERION_KEYS = {"id", "reason", "readings"}
READING_KEYS = {"text", *ledger.BOUND, "environment", "command", "status", "executed",
                "skipped", "report", "output", "artifact", "state", "taken"}
ENVIRONMENT_KEYS = {"kind", "tree", "platform", "inherited"}
SKIP_KEYS = {"count", "wanted"}
ARTIFACT_KEYS = {"path", "digest"}
CONFIRMED_KEYS = {"findings", "bundle", *ledger.BOUND, "taken", "agent", "claims"}


class Reads(Protocol):
    """What the reading of a command needs of a configuration: one dotted key at a time."""

    def get(self, path: str, default: reader.Value = None) -> reader.Value: ...


class QAError(Exception):
    """A request § 48 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """The tree, the configuration, the ledger or the bundle could not be read."""


class Malformed(Unreadable):
    """A bundle on disk that does not hold to the format, or is another item's."""


# --- where the bundle is kept -----------------------------------------------


def path_for(resolved: reader.Config, root: str, item: str) -> str:
    """The item's bundle: the ledger's store and repository name, under `qa/`."""
    held = ledger.path_for(resolved, root, item)
    repository_dir = os.path.dirname(held)
    store = os.path.dirname(os.path.dirname(repository_dir))
    return os.path.join(store, SUBDIR, os.path.basename(repository_dir), f"{item}.json")


def artifact_dir(path: str) -> str:
    """Where the bundle keeps its copies of the artifacts its readings named."""
    return os.path.splitext(path)[0]


# --- the format -------------------------------------------------------------


def _text(value: reader.Value, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise QAError(f"{where} is not a non-empty string ({CITATION}).")
    return value


def _int(value: reader.Value) -> bool:
    return type(value) is int


def _keys(value: reader.Block, allowed: set[str], where: str) -> None:
    extra = sorted(set(value) - allowed)
    if extra:
        raise QAError(f"{where} carries {extra}, which the format does not ({CITATION}).")


def _digest(value: reader.Value, shape: re.Pattern[str], where: str) -> None:
    if not isinstance(value, str) or not shape.match(value):
        raise QAError(f"{where} is not a digest or commit the format carries ({CITATION}).")


def passes(status: int, count: int | None, skipped: list[reader.Value]) -> bool:
    """Whether a reading passed: exited zero, executed a case, and every skip says what it wanted."""
    said = all(reader.as_text(reader.as_block(skip).get("wanted")).strip() for skip in skipped)
    return status == 0 and count is not None and count > 0 and said


def _reading(value: reader.Value, where: str) -> reader.Block:
    if not isinstance(value, dict):
        raise QAError(f"{where} is not a mapping ({CITATION}).")
    _keys(value, READING_KEYS, where)
    _digest(value.get("text"), ledger.DIGEST, f"{where}'s `text`")
    for part, shape in (("head", ledger.SHA), ("worktree", ledger.DIGEST),
                        ("config", ledger.DIGEST)):
        _digest(value.get(part), shape, f"{where}'s `{part}`")
    environment = value.get("environment")
    if not isinstance(environment, dict):
        raise QAError(f"{where} names no environment it ran in ({CITATION}).")
    _keys(environment, ENVIRONMENT_KEYS, f"{where}'s environment")
    if environment.get("kind") != LOCAL:
        raise QAError(
            f"{where} ran in the environment {environment.get('kind')!r}; a reading is taken in "
            f"the item's own tree and never against a live environment ({CITATION})."
        )
    _text(environment.get("tree"), f"{where}'s environment `tree`")
    _text(environment.get("platform"), f"{where}'s environment `platform`")
    if not isinstance(environment.get("inherited"), list):
        raise QAError(f"{where}'s environment names no variables it was handed ({CITATION}).")
    _text(value.get("command"), f"{where}'s `command`")
    status = value.get("status")
    if not _int(status):
        raise QAError(f"{where} carries no exit status ({CITATION}).")
    count = value.get("executed")
    if count is not None and (not isinstance(count, int) or not _int(count) or count < 0):
        raise QAError(f"{where}'s `executed` is {count!r}, not a count or null ({CITATION}).")
    skipped = value.get("skipped")
    if not isinstance(skipped, list):
        raise QAError(f"{where} carries no `skipped` list ({CITATION}).")
    for index, skip in enumerate(skipped):
        if not isinstance(skip, dict):
            raise QAError(f"{where}'s skip {index + 1} is not a mapping ({CITATION}).")
        _keys(skip, SKIP_KEYS, f"{where}'s skip {index + 1}")
        if not _int(skip.get("count")) or not isinstance(skip.get("wanted"), str):
            raise QAError(f"{where}'s skip {index + 1} carries no count or reason ({CITATION}).")
    if not isinstance(value.get("output"), str):
        raise QAError(f"{where} carries no output ({CITATION}).")
    if "artifact" in value:
        artifact = value.get("artifact")
        if not isinstance(artifact, dict):
            raise QAError(f"{where}'s artifact is not a mapping ({CITATION}).")
        _keys(artifact, ARTIFACT_KEYS, f"{where}'s artifact")
        _text(artifact.get("path"), f"{where}'s artifact `path`")
        _digest(artifact.get("digest"), ledger.DIGEST, f"{where}'s artifact `digest`")
    state = value.get("state")
    if state not in READING_STATES:
        raise QAError(f"{where}'s state {state!r} is not one of {', '.join(READING_STATES)} "
                      f"({CITATION}).")
    if state == PASSING and (count is None or count == 0):
        raise QAError(
            f"{where} reads passing with no executed count; a run that states no count of what "
            f"it executed is no evidence it ran (§ 16, {CITATION})."
        )
    held_count = count if isinstance(count, int) else None
    if (state == PASSING) != passes(status if isinstance(status, int) else 1, held_count,
                                    skipped):
        raise QAError(
            f"{where} reads {state} over a run that exited {status!r} having executed {count!r}; "
            f"the state is the run's, never written over it ({CITATION})."
        )
    report = value.get("report")
    if not isinstance(report, list) or not all(isinstance(line, str) for line in report):
        raise QAError(f"{where} carries no `report`, the § 16 lines it printed ({CITATION}).")
    if counts("\n".join(reader.as_texts(report))) != (count, skipped):
        raise QAError(
            f"{where}'s `executed` {count!r} and `skipped` are not what its § 16 lines say; the "
            f"count is read off what the run printed, never written beside it ({CITATION})."
        )
    _text(value.get("taken"), f"{where}'s `taken`")
    return value


def validate(value: reader.Value) -> reader.Block:
    """The bundle where it holds to the format; a refusal naming the first thing that does not."""
    if not isinstance(value, dict):
        raise QAError(f"the bundle is not a mapping ({CITATION}).")
    _keys(value, BUNDLE_KEYS, "the bundle")
    if not _int(value.get("format")) or value.get("format") != FORMAT:
        raise QAError(f"the bundle's format is {value.get('format')!r}, not {FORMAT} ({CITATION}).")
    _text(value.get("item"), "the bundle's `item`")
    criteria = value.get("criteria")
    if not isinstance(criteria, list):
        raise QAError(f"the bundle carries no criteria list ({CITATION}).")
    seen: set[str] = set()
    for index, entry in enumerate(criteria):
        if not isinstance(entry, dict):
            raise QAError(f"the bundle's criterion {index + 1} is not a mapping ({CITATION}).")
        _keys(entry, CRITERION_KEYS, f"the bundle's criterion {index + 1}")
        ident = entry.get("id")
        if not isinstance(ident, str) or not ledger.CRITERION_ID.match(ident) or ident in seen:
            raise QAError(f"the bundle's criterion {index + 1} carries the id {ident!r}, not a "
                          f"ledger id it holds once ({CITATION}).")
        seen.add(ident)
        where = f"criterion {ident}"
        if "reason" in entry:
            reason = entry.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                raise QAError(
                    f"{where} stands as uncovered with no written reason; a criterion no reading "
                    f"can establish stands only with the reason it has none ({CITATION})."
                )
            if "readings" in entry:
                raise QAError(f"{where} carries a reason and readings; it is uncovered or it is "
                              f"read ({CITATION}).")
            continue
        readings = entry.get("readings")
        if not isinstance(readings, list) or not readings:
            raise QAError(f"{where} carries neither a reason nor a reading ({CITATION}).")
        for number, reading in enumerate(readings):
            _reading(reading, f"{where}'s reading {number + 1}")
    confirmed = value.get("confirmed")
    if confirmed is not None:
        if not isinstance(confirmed, dict):
            raise QAError(f"the bundle's confirmation is not a mapping ({CITATION}).")
        _keys(confirmed, CONFIRMED_KEYS, "the bundle's confirmation")
        for part, shape in (("findings", ledger.DIGEST), ("bundle", ledger.DIGEST),
                            ("head", ledger.SHA), ("worktree", ledger.DIGEST),
                            ("config", ledger.DIGEST)):
            _digest(confirmed.get(part), shape, f"the bundle's confirmation `{part}`")
        _text(confirmed.get("taken"), "the bundle's confirmation `taken`")
        if "agent" in confirmed:
            import critic  # noqa: PLC0415 -- imported here, as `confirm` imports it

            if not critic.AGENT_ID.fullmatch(_text(confirmed.get("agent"),
                                                   "the bundle's confirmation `agent`")):
                raise QAError(f"the bundle's confirmation `agent` is not an agent id the harness "
                              f"returns (§ 49, {CITATION}).")
            _digest(confirmed.get("claims"), ledger.DIGEST, "the bundle's confirmation `claims`")
        elif "claims" in confirmed:
            raise QAError(f"the bundle's confirmation carries `claims` and no `agent` ({CITATION}).")
    return value


def judged(bundle: reader.Block) -> str:
    """A digest of what a QA critic's pass judged: every criterion's readings and reasons."""
    return hashlib.sha256(json.dumps(bundle.get("criteria"), sort_keys=True)
                          .encode("utf-8")).hexdigest()


def empty(item: str) -> reader.Block:
    return {"format": FORMAT, "item": item, "criteria": []}


def load(path: str, item: str) -> reader.Block:
    """The bundle at `path`, held to the format and to being `item`'s; an empty one where none is."""
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError:
        return empty(item)
    except (OSError, ValueError) as error:
        raise Unreadable(f"the bundle at {path} could not be read: {error}") from error
    try:
        bundle = validate(reader.as_value(loaded))
    except (ValueError, QAError) as error:
        raise Malformed(f"the bundle at {path} does not hold to the format: {error}") from error
    if bundle.get("item") != item:
        raise Malformed(f"the bundle at {path} is item {bundle.get('item')!r}'s, read as item "
                        f"{item!r}'s ({CITATION}).")
    return bundle


def save(path: str, bundle: reader.Block) -> None:
    validate(bundle)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".json")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(bundle, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(scratch, path)


def _entry(bundle: reader.Block, ident: str) -> reader.Block:
    for entry in reader.as_blocks(bundle.get("criteria")):
        if entry.get("id") == ident:
            return entry
    created: reader.Block = {"id": ident}
    criteria = bundle.get("criteria")
    if isinstance(criteria, list):
        criteria.append(created)
    return created


def _ledger_text(item_ledger: reader.Block, ident: str) -> str:
    entry = ledger._criterion(item_ledger, ident)  # noqa: SLF001 -- the ledger's own lookup
    return reader.as_text(entry.get("text"))


# --- what a reading may reach -----------------------------------------------


def handed(resolved: Reads, environ: dict[str, str]) -> dict[str, str]:
    """The variables a reading's command is handed: § 14's list, less every credential-shaped name.

    ⛔ A variable the project has not said a role holds is not handed, and `[]`
    hands nothing. Nor is one whose name § 14's report reads as credential-shaped:
    a reading runs in the item's own tree and needs no credential, and one it
    held could reach a live environment.
    """
    import boundary  # noqa: E402 -- § 14's reading of a name, never a second grammar

    stated = reader.as_texts(resolved.get("environment.inherits"))
    return {name: environ[name] for name in stated
            if name in environ and not boundary.CREDENTIAL_NAME.search(name)}


def refuse_live(resolved: Reads, command: str) -> None:
    """Refuse a command that would drive a live environment.

    Two shapes are read from the configuration: a deploy target's own command,
    matched on its text up to its first placeholder with whitespace folded, and
    a command § 21 says opens a session on a machine the project has not named
    local. ⚠️ A target command that opens with a placeholder has no literal to
    match, and what a command reaches by an address written some other way is
    not read here; the credentials withheld by `handed` are what keep a live
    environment out of its reach.
    """
    spoken = " ".join(command.split())
    for target in reader.as_blocks(resolved.get("deploy")):
        invocation = target.get("command")
        literal = " ".join(invocation.split("{", 1)[0].split()) if isinstance(invocation, str) else ""
        if literal and literal in spoken:
            raise QAError(
                f"the command runs deploy target {target.get('name')!r}'s own invocation; a "
                f"reading is taken in the item's tree and never against an environment a deploy "
                f"reaches ({CITATION})."
            )
    if not reader.as_blocks(resolved.get(LIVE_GUARD_TOOLS)):
        return
    import live  # noqa: E402 -- § 21's reading of a command, imported only where it is stated

    local = {str(name).strip() for name in reader.as_texts(resolved.get(LIVE_GUARD_LOCAL))}
    for hold in live.holds(resolved, command):
        machine = hold.get("machine")
        if not (isinstance(machine, str) and machine in local):
            raise QAError(
                f"the command opens a session on {machine or 'a machine it does not name'} "
                f"(§ 21); a reading never drives a live environment ({CITATION})."
            )


def counts(output: str) -> tuple[int | None, list[reader.Value]]:
    """The executed count and the skips a run printed in § 16's form, read off its own lines.

    Only lines § 16's grammar matches are read, so a runner's own output beside
    them is not refused. A count stated twice settles nothing and reads as none.
    """
    lines = [line.strip() for line in output.splitlines()
             if executed.EXECUTED_LINE.match(line.strip())
             or executed.SKIPPED_LINE.match(line.strip())]
    if not any(executed.EXECUTED_LINE.match(line) for line in lines):
        return None, []
    try:
        count, skips = executed.report("\n".join(lines))
    except executed.Unreadable:
        return None, []
    return count, [{"count": number, "wanted": wanted} for number, wanted in skips]


def _file_digest(given: str) -> str | None:
    """A digest of the file at `given`, None where there is none."""
    try:
        with open(given, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()
    except OSError:
        return None


def keep_artifact(path: str, root: str, given: str, before: str | None) -> reader.Block:
    """Copy a file the run wrote into the bundle's store, and name it by its digest.

    ⛔ Refused where the file was not written by this run, since an artifact
    from an earlier run is evidence about an earlier state, and where it sits in
    the tree, since a run that writes into the tree has moved what it is
    evidence about.
    """
    full = os.path.realpath(given)
    tree = os.path.realpath(ledger.top(root))
    if not os.path.isfile(full):
        raise QAError(f"the artifact {given} is not a file the run left behind ({CITATION}).")
    if os.path.commonpath([full, tree]) == tree:
        raise QAError(f"the artifact {given} is inside the tree; a reading writes its artifact "
                      f"outside it, or the tree it is evidence about has moved ({CITATION}).")
    digest = _file_digest(full)
    if digest is None or digest == before:
        raise QAError(f"the artifact {given} was not written by this run: it held the same bytes "
                      f"before the run began, and an earlier run's artifact is evidence about an "
                      f"earlier state ({CITATION}).")
    target_dir = artifact_dir(path)
    os.makedirs(target_dir, exist_ok=True)
    kept = os.path.join(target_dir, f"{digest[:16]}-{os.path.basename(full)}")
    shutil.copyfile(full, kept)
    return {"path": kept, "digest": digest}


# --- the operations ---------------------------------------------------------


def take(path: str, resolved: reader.Config, item: str, ident: str, root: str, command: str,
         artifact: str | None = None, timeout: float | None = None,
         environ: dict[str, str] | None = None) -> reader.Block:
    """Run one reading for a criterion in the item's tree, and keep what it showed."""
    _text(command, "the reading's command")
    item_ledger = ledger.load(ledger.path_for(resolved, root, item), item)
    text = _ledger_text(item_ledger, ident)
    refuse_live(resolved, command)
    shell = handed(resolved, dict(os.environ) if environ is None else environ)
    config = ledger.config_digest(resolved)
    before = ledger.binding(root, config)
    artifact_before = _file_digest(os.path.realpath(artifact)) if artifact else None
    try:
        done = subprocess.run(command, shell=True, cwd=root, capture_output=True, env=shell,
                              timeout=timeout, check=False)
        status, raw = done.returncode, done.stdout + done.stderr
    except subprocess.TimeoutExpired as expired:
        status = 124
        raw = (expired.stdout or b"") + (expired.stderr or b"") + b"\n(timed out)"
    moved = ledger.stale_by(before, ledger.binding(root, config))
    if moved:
        raise QAError(f"the tree's {', '.join(moved)} changed while the reading ran, so it is "
                      f"evidence about no one state of it; nothing was kept ({CITATION}).")
    output = raw.decode("utf-8", "replace")
    report = [line.strip() for line in output.splitlines()
              if executed.EXECUTED_LINE.match(line.strip())
              or executed.SKIPPED_LINE.match(line.strip())]
    count, skipped = counts("\n".join(report))
    reading: reader.Block = {
        "text": ledger.text_digest(text), **before,
        "environment": {"kind": LOCAL, "tree": ledger.top(root), "platform": platform.platform(),
                        "inherited": [*sorted(shell)]},
        "command": command, "status": status, "executed": count, "skipped": skipped,
        "report": [*report],
        "output": "\n".join(output.rstrip("\n").splitlines()[-ledger.OUTPUT_LINES:]),
        "state": PASSING if passes(status, count, skipped) else FAILING,
        "taken": ledger._now(),  # noqa: SLF001 -- one clock for every record of § 44's binding
    }
    if artifact:
        reading["artifact"] = keep_artifact(path, root, artifact, artifact_before)
    with ledger._locked(path):  # noqa: SLF001 -- one lock discipline for every store record
        bundle = load(path, item)
        entry = _entry(bundle, ident)
        entry.pop("reason", None)
        readings = entry.get("readings")
        entry["readings"] = [*(readings if isinstance(readings, list) else []), reading]
        save(path, bundle)
    return reading


def uncover(path: str, item: str, ident: str, reason: str, item_ledger: reader.Block) -> reader.Block:
    """Stand a criterion no reading can establish as uncovered, with the reason it has none."""
    _ledger_text(item_ledger, ident)
    if not reason.strip():
        raise QAError(f"criterion {ident} cannot stand as uncovered with no written reason "
                      f"({CITATION}).")
    with ledger._locked(path):  # noqa: SLF001
        bundle = load(path, item)
        entry = _entry(bundle, ident)
        entry.pop("readings", None)
        entry["reason"] = reason
        save(path, bundle)
    return entry


def confirm(path: str, item: str, root: str, config: str, findings: reader.Block) -> reader.Block:
    """Record the QA critic's pass over the bundle, where that pass counted nothing at this state."""
    import critic  # noqa: E402 -- imported here, since the critic's carrier imports the ledger

    if findings.get("use") != "qa":
        raise QAError(f"the findings are the critic's {findings.get('use')!r} use; a bundle is "
                      f"confirmed only by the `qa` use (§ 45, {CITATION}).")
    tally = critic.tally(findings, root)
    if not tally.get("read_at_this_head"):
        raise QAError(f"the critic read at {findings.get('head')!r}, not at the head the tree "
                      f"stands at; it judged another state of the work ({CITATION}).")
    unrun = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("unreproduced"))
             if entry.get("why") == "probe not run"]
    stale = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("stale"))]
    if unrun or stale:
        raise QAError(f"the critic's probes {unrun + stale} were not run at the tree's state now; "
                      f"`critic.py reproduce` runs them first ({CITATION}).")
    counted = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("counted"))]
    if counted:
        raise QAError(f"the QA critic's findings {counted} reproduced, so the bundle is not "
                      f"confirmed: the work is fixed and the readings taken again ({CITATION}).")
    digest = hashlib.sha256(json.dumps(findings, sort_keys=True).encode("utf-8")).hexdigest()
    with ledger._locked(path):  # noqa: SLF001
        bundle = load(path, item)
        if not reader.as_blocks(bundle.get("criteria")):
            raise QAError(f"the bundle holds no reading and no reason, so a pass over it judged "
                          f"nothing ({CITATION}).")
        pass_record: reader.Block = {"findings": digest, "bundle": judged(bundle),
                                     **ledger.binding(root, config),
                                     "taken": ledger._now()}  # noqa: SLF001
        # The agent the dispatching role says it dispatched, and a digest of what
        # that critic wrote, carried so a merge policy can hold both against the
        # harness's own record of the agent ending (§ 49).
        if isinstance(findings.get("agent"), str):
            pass_record["agent"] = findings.get("agent")
            pass_record["claims"] = critic.claims_digest(findings)
        bundle["confirmed"] = pass_record
        save(path, bundle)
    return reader.as_block(bundle.get("confirmed"))


def read(bundle: reader.Block, item_ledger: reader.Block, now: reader.Block) -> reader.Block:
    """Every criterion of the ledger with its evidence at the binding `now`, and whether it holds."""
    entries = {reader.as_text(entry.get("id")): entry
               for entry in reader.as_blocks(bundle.get("criteria"))}
    known = {reader.as_text(entry.get("id")) for entry in reader.as_blocks(item_ledger.get("criteria"))}
    strays = sorted(set(entries) - known)
    if strays:
        raise Malformed(f"the bundle carries criteria {strays} the item's ledger does not "
                        f"({CITATION}).")
    readings: list[reader.Value] = []
    open_ids: list[reader.Value] = []
    refused: list[reader.Value] = []
    for criterion in reader.as_blocks(item_ledger.get("criteria")):
        ident = reader.as_text(criterion.get("id"))
        text = reader.as_text(criterion.get("text"))
        entry = entries.get(ident, {})
        shown: reader.Block = {"id": ident, "text": text}
        if criterion.get("state") == ledger.UNCOVERED or "reason" in entry:
            shown["reading"] = UNCOVERED
            shown["reason"] = entry.get("reason") or criterion.get("reason")
            readings.append(shown)
            continue
        taken = reader.as_blocks(entry.get("readings"))
        if not taken:
            shown["reading"] = OPEN
            open_ids.append(ident)
            readings.append(shown)
            continue
        latest = taken[-1]
        shown["evidence"] = {part: latest.get(part) for part in
                             ("command", "status", "executed", "skipped", "environment", "head",
                              "artifact", "taken") if part in latest}
        if latest.get("text") != ledger.text_digest(text):
            shown["reading"] = STALE
            shown["why"] = "the criterion was reworded in the ledger since the reading"
        else:
            moved = ledger.stale_by(latest, now)
            if moved:
                shown["reading"] = STALE
                shown["why"] = (f"evidence from an earlier {', '.join(moved)}: taken at "
                                f"{reader.as_text(latest.get('head'))[:12]}")
            else:
                shown["reading"] = reader.as_text(latest.get("state"))
        artifact = latest.get("artifact")
        if isinstance(artifact, dict) and shown["reading"] == PASSING:
            kept = reader.as_text(reader.as_block(artifact).get("path"))
            try:
                with open(kept, "rb") as handle:
                    intact = hashlib.sha256(handle.read()).hexdigest() == artifact.get("digest")
            except OSError:
                intact = False
            if not intact:
                shown["reading"] = STALE
                shown["why"] = "the artifact the reading kept is gone or changed"
        if shown["reading"] == STALE:
            refused.append({"id": ident, "why": shown.get("why")})
        if shown["reading"] != PASSING:
            open_ids.append(ident)
        readings.append(shown)
    confirmed = bundle.get("confirmed")
    critic_reading: reader.Block = {"confirmed": False}
    if isinstance(confirmed, dict):
        moved = ledger.stale_by(reader.as_block(confirmed), now)
        if confirmed.get("bundle") != judged(bundle):
            moved.append("readings")
        critic_reading = {"confirmed": not moved, "taken": confirmed.get("taken"),
                          "head": confirmed.get("head")}
        if "agent" in confirmed:
            critic_reading["agent"] = confirmed.get("agent")
        if moved:
            critic_reading["moved"] = [*moved]
    return {
        "item": bundle.get("item"),
        "at": {**now},
        "criteria": readings,
        "open": open_ids,
        "refused": refused,
        "critic": critic_reading,
        "holds": not open_ids and critic_reading["confirmed"] is True,
    }


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _print(answer: reader.Value) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    """The command line. ⚠️ The subcommand's dest is `operation`, never `command`."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("form")
    for name in ("path", "take", "uncover", "confirm", "read"):
        command = sub.add_parser(name)
        command.add_argument("--item", required=True)
        command.add_argument("--root", default=".", help="the tree the item's work is in")
        if name in ("take", "uncover"):
            command.add_argument("--criterion", required=True, help="the ledger's id for it")
        if name == "take":
            command.add_argument("--command", required=True, help="the command the reading runs")
            command.add_argument("--artifact", default=None,
                                 help="a file the run writes outside the tree, kept as evidence")
            command.add_argument("--timeout", type=float, default=None)
        if name == "uncover":
            command.add_argument("--reason", required=True)
        if name == "confirm":
            command.add_argument("--findings", required=True,
                                 help="the QA critic's findings file, its probes run")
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
    import critic  # noqa: E402 -- imported here, since the critic's carrier imports the ledger

    item, root = _arg(args, "item") or "", os.path.abspath(_arg(args, "root") or ".")
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        path = path_for(resolved, root, item)
        if chosen == "path":
            _print({"item": item, "path": path, "kept": os.path.exists(path)})
            return 0
        ident = _arg(args, "criterion") or ""
        if chosen == "take":
            timeout: object = getattr(args, "timeout", None)
            reading = take(path, resolved, item, ident, root, _arg(args, "command") or "",
                           _arg(args, "artifact"), timeout if isinstance(timeout, float) else None)
            _print(reading)
            return 0 if reading["state"] == PASSING else 1
        item_ledger = ledger.load(ledger.path_for(resolved, root, item), item)
        if chosen == "uncover":
            _print(uncover(path, item, ident, _arg(args, "reason") or "", item_ledger))
            return 0
        config = ledger.config_digest(resolved)
        if chosen == "confirm":
            _print(confirm(path, item, root, config, critic.load(_arg(args, "findings") or "")))
            return 0
        answer = read(load(path, item), item_ledger, ledger.binding(root, config))
        _print(answer)
        return 0 if answer["holds"] else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (Unreadable, ledger.Unreadable, critic.Unreadable) as error:
        print(str(error), file=sys.stderr)
        return 2
    except (QAError, ledger.LedgerError, critic.CriticError) as error:
        _print({"holds": False, "refused": str(error)})
        return 1


# --- the suite --------------------------------------------------------------


def _quiet(call: Callable[[], int]) -> int:
    with open(os.devnull, "w", encoding="utf-8") as sink:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            return call()


def self_test() -> int:
    import critic  # noqa: E402

    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except QAError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    def malformed(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except Malformed as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    with tempfile.TemporaryDirectory() as where:
        where = os.path.realpath(where)
        repo = ledger._scratch_repository(where)  # noqa: SLF001 -- the ledger suite's own scratch
        store = os.path.join(where, "store")
        project = ledger._scratch_project(where, repo, store)  # noqa: SLF001
        stated = os.path.join(project, ".claude", "mjolnir.yaml")
        with open(stated, encoding="utf-8") as handle:
            text = handle.read()
        with open(stated, "w", encoding="utf-8") as handle:
            handle.write(text.replace("inherits: []",
                                      'inherits: ["PATH", "HOME", "TMPDIR", "QA_SUITE_TOKEN"]', 1))
        resolved = reader.load(project)
        check_that("the suite's project states its own inherited list",
                   "QA_SUITE_TOKEN" in reader.as_texts(resolved.get("environment.inherits")),
                   str(resolved.get("environment.inherits")))
        ledger_path = ledger.path_for(resolved, repo, "7")
        ledger.init(ledger_path, "7", ["the page lists every order", "the export is a CSV file",
                                       "nothing is sent to a customer"])
        path = path_for(resolved, repo, "7")
        config = ledger.config_digest(resolved)
        good = "printf 'driving the page\\nexecuted 3\\nskipped 1 a seeded database\\n'"

        print("where the bundle is kept")
        check_that("beside the ledger, under qa/",
                   os.path.dirname(os.path.dirname(os.path.dirname(path)))
                   == os.path.dirname(os.path.dirname(os.path.dirname(ledger_path)))
                   and f"{os.sep}{SUBDIR}{os.sep}" in path, path)

        print("a reading and its executed count")
        first = take(path, resolved, "7", "c1", repo, good)
        check_that("a run that exited zero and executed cases reads passing",
                   first["state"] == PASSING and first["executed"] == 3, str(first))
        check_that("the skip and what it wanted are kept",
                   first["skipped"] == [{"count": 1, "wanted": "a seeded database"}],
                   str(first["skipped"]))
        check_that("the environment is the local tree, with the names it was handed",
                   reader.as_block(first["environment"]).get("kind") == LOCAL
                   and "PATH" in reader.as_texts(reader.as_block(first["environment"])
                                                 .get("inherited")), str(first["environment"]))
        silent = take(path, resolved, "7", "c2", repo, "true")
        check_that("a run that exited zero and printed no executed count reads failing",
                   silent["state"] == FAILING and silent["executed"] is None, str(silent))
        zero = take(path, resolved, "7", "c2", repo, "printf 'executed 0\\n'")
        check_that("a run that executed nothing reads failing", zero["state"] == FAILING,
                   str(zero))
        bare_skip = take(path, resolved, "7", "c2", repo, "printf 'executed 2\\nskipped 1\\n'")
        check_that("a run whose skip says nothing of what it wanted reads failing",
                   bare_skip["state"] == FAILING, str(bare_skip))
        twice = take(path, resolved, "7", "c2", repo, "printf 'executed 2\\nexecuted 2\\n'")
        check_that("a count stated twice reads as none", twice["executed"] is None, str(twice))
        check_that("a criterion the ledger does not hold is refused",
                   isinstance(_refusal(lambda: take(path, resolved, "7", "c9", repo, good)),
                              ledger.LedgerError), "held")

        print("what a reading may reach")
        os.environ["QA_SUITE_SECRET"] = "x"
        try:
            leaked = take(path, resolved, "7", "c2", repo,
                          'test -z "$QA_SUITE_SECRET" && printf "executed 1\\n"')
        finally:
            del os.environ["QA_SUITE_SECRET"]
        check_that("a variable § 14 does not list is not handed to the command",
                   leaked["state"] == PASSING, str(leaked))
        shell = handed(resolved, {"PATH": "/bin", "HOME": "/h", "QA_SUITE_TOKEN": "t"})
        check_that("a credential-shaped name § 14 lists is withheld, the rest handed",
                   "QA_SUITE_TOKEN" not in shell and shell.get("HOME") == "/h", str(shell))
        nothing = handed(_Shim(resolved, {"environment": {"inherits": []}}),
                         {"PATH": "/bin", "HOME": "/h", "TMPDIR": "/t"})
        check_that("a stated `[]` hands nothing", nothing == {}, str(nothing))
        deploying = dict(resolved.data)
        deploying["deploy"] = [{"name": "production", "command": "make  ship-it",
                                "requires": []},
                               {"name": "staging", "command": "./ship.sh --env {choose:env}"}]
        ok, detail = refused(lambda: refuse_live(_Shim(resolved, deploying),
                                                 "make ship-it && echo done"), "deploy target")
        check_that("a deploy target's own invocation is refused, whatever its spacing", ok,
                   detail)
        ok, detail = refused(lambda: refuse_live(_Shim(resolved, deploying),
                                                 "./ship.sh   --env production"), "deploy target")
        check_that("a deploy command with a placeholder is refused once its value is filled", ok,
                   detail)
        sessions = dict(resolved.data)
        sessions["live_guard"] = {"session_tools": [{"command": "ssh"}],
                                  "local_names": ["localhost"]}
        ok, detail = refused(lambda: refuse_live(_Shim(resolved, sessions), "ssh prod-box true"),
                             "opens a session")
        check_that("a § 21 session command naming a machine not stated local is refused", ok,
                   detail)
        held_local = _refusal(lambda: refuse_live(_Shim(resolved, sessions),
                                                  "ssh localhost true"))
        check_that("the same command naming a machine stated local is let through",
                   held_local is None, str(held_local))
        planted = os.path.join(repo, "plant.txt")
        ok, detail = refused(lambda: take(path, resolved, "7", "c2", repo,
                                          f"touch {planted}; printf 'executed 1\\n'"),
                             "changed while the reading ran")
        check_that("a reading that writes into the tree is refused", ok, detail)
        if os.path.exists(planted):
            os.remove(planted)

        print("an artifact")
        shot = os.path.join(where, "shot.png")
        with_art = take(path, resolved, "7", "c1", repo,
                        f"printf png > {shot}; printf 'executed 1\\n'", artifact=shot)
        art = reader.as_block(with_art.get("artifact"))
        check_that("a file the run wrote outside the tree is kept by its digest",
                   os.path.isfile(reader.as_text(art.get("path"))), str(art))
        old = os.path.join(where, "old.png")
        with open(old, "w", encoding="utf-8") as handle:
            handle.write("old")
        past = time.time() - 3600
        os.utime(old, (past, past))
        ok, detail = refused(lambda: take(path, resolved, "7", "c1", repo,
                                          "printf 'executed 1\\n'", artifact=old),
                             "not written by this run")
        check_that("an artifact an earlier run wrote is refused", ok, detail)
        fresh = os.path.join(where, "fresh.png")
        with open(fresh, "w", encoding="utf-8") as handle:
            handle.write("left a moment before")
        ok, detail = refused(lambda: take(path, resolved, "7", "c1", repo,
                                          "printf 'executed 1\n'", artifact=fresh),
                             "not written by this run")
        check_that("a file left just before the run, which it never wrote, is refused", ok,
                   detail)
        rewritten = take(path, resolved, "7", "c1", repo,
                         f"printf new > {fresh}; printf 'executed 1\n'", artifact=fresh)
        check_that("an existing file the run rewrote is kept", "artifact" in rewritten,
                   str(rewritten))

        print("uncovered, and its reason")
        item_ledger = ledger.load(ledger_path, "7")
        ok, detail = refused(lambda: uncover(path, "7", "c3", "  ", item_ledger), "no written reason")
        check_that("an uncovered criterion with a blank reason is refused", ok, detail)
        uncover(path, "7", "c3", "no customer channel exists outside production", item_ledger)

        print("the reading at the tree's state now")
        take(path, resolved, "7", "c2", repo, "printf 'executed 2\\n'; exit 1")
        now = ledger.binding(repo, config)
        answer = read(load(path, "7"), item_ledger, now)
        states = {reader.as_text(entry.get("id")): entry.get("reading")
                  for entry in reader.as_blocks(answer["criteria"])}
        check_that("each criterion reads its latest reading or its reason",
                   states == {"c1": PASSING, "c2": FAILING, "c3": UNCOVERED}, str(states))
        check_that("a bundle with a failing criterion does not hold", answer["holds"] is False,
                   str(answer))
        take(path, resolved, "7", "c2", repo, "printf 'executed 4\\n'")
        answer = read(load(path, "7"), item_ledger, now)
        check_that("every criterion passing or uncovered still waits on the QA critic",
                   answer["open"] == [] and answer["holds"] is False, str(answer))

        findings = os.path.join(where, "findings.json")
        head = ledger.head(repo)
        ok, detail = refused(lambda: confirm(path_for(resolved, repo, "8"), "8", repo, config,
                                             {"format": critic.FORMAT, "use": "qa",
                                              "head": head, "findings": []}), "judged nothing")
        check_that("a pass over an empty bundle confirms nothing", ok, detail)
        critic.save(findings, {"format": critic.FORMAT, "use": "test", "criterion": "c1",
                               "head": head, "findings": []})
        ok, detail = refused(lambda: confirm(path, "7", repo, config, critic.load(findings)),
                             "`qa` use")
        check_that("a pass of another use confirms nothing", ok, detail)
        critic.save(findings, {"format": critic.FORMAT, "use": "qa", "head": "0" * 40,
                               "findings": []})
        ok, detail = refused(lambda: confirm(path, "7", repo, config, critic.load(findings)),
                             "not at the head")
        check_that("a pass read at another head confirms nothing", ok, detail)
        critic.save(findings, {"format": critic.FORMAT, "use": "qa", "head": head, "findings": [
            {"id": "f1", "claim": "the list drops the last order", "where": "c1",
             "firing": True, "probe": {"command": "true", "expect_exit": 0}}]})
        ok, detail = refused(lambda: confirm(path, "7", repo, config, critic.load(findings)),
                             "were not run")
        check_that("a pass with an unrun probe confirms nothing", ok, detail)
        reproduced = critic.reproduce(critic.load(findings), repo)
        ok, detail = refused(lambda: confirm(path, "7", repo, config, reproduced), "reproduced")
        check_that("a pass with a reproduced finding confirms nothing", ok, detail)
        critic.save(findings, {"format": critic.FORMAT, "use": "qa", "head": head,
                               "findings": []})
        confirm(path, "7", repo, config, critic.load(findings))
        answer = read(load(path, "7"), item_ledger, now)
        check_that("every criterion passing or uncovered under a fresh pass holds",
                   answer["holds"] is True, str(answer))
        take(path, resolved, "7", "c2", repo, "printf 'executed 4\n'")
        answer = read(load(path, "7"), item_ledger, now)
        check_that("a reading taken after the pass, at the same head, unseats it",
                   reader.as_block(answer["critic"]).get("confirmed") is False
                   and answer["holds"] is False, str(answer["critic"]))
        confirm(path, "7", repo, config, critic.load(findings))

        print("evidence from an earlier head")
        with open(os.path.join(repo, "a.txt"), "w", encoding="utf-8") as handle:
            handle.write("two\n")
        ledger._git(repo, "commit", "-q", "-am", "two")  # noqa: SLF001
        later = ledger.binding(repo, config)
        answer = read(load(path, "7"), item_ledger, later)
        refusals = {reader.as_text(entry.get("id")) for entry in reader.as_blocks(answer["refused"])}
        check_that("a passing criterion read at a later head is refused, never passing",
                   refusals == {"c1", "c2"} and answer["holds"] is False, str(answer))
        check_that("the critic's pass at the earlier head no longer confirms",
                   reader.as_block(answer["critic"]).get("confirmed") is False, str(answer))

        print("a bundle edited by hand")
        with open(path, encoding="utf-8") as handle:
            on_disk: object = json.load(handle)
        kept = reader.as_block(reader.as_value(on_disk))

        def plant(edit: Callable[[reader.Block], None], fragment: str, name: str) -> None:
            parsed: object = json.loads(json.dumps(kept))
            copy = reader.as_block(reader.as_value(parsed))
            edit(copy)
            with open(path, "w", encoding="utf-8") as out:
                json.dump(copy, out)
            ok, detail = malformed(lambda: load(path, "7"), fragment)
            check_that(name, ok, detail)

        def latest(bundle: reader.Block, ident: str) -> reader.Block:
            for entry in reader.as_blocks(bundle.get("criteria")):
                if entry.get("id") == ident:
                    return reader.as_blocks(entry.get("readings"))[-1]
            raise AssertionError(ident)

        def no_count(bundle: reader.Block) -> None:
            latest(bundle, "c1")["executed"] = None

        def zero_count(bundle: reader.Block) -> None:
            latest(bundle, "c1")["executed"] = 0

        def passing_over_red(bundle: reader.Block) -> None:
            latest(bundle, "c1")["status"] = 1

        def failing_made_passing(bundle: reader.Block) -> None:
            for entry in reader.as_blocks(bundle.get("criteria")):
                if entry.get("id") == "c2":
                    reader.as_blocks(entry.get("readings"))[0]["state"] = PASSING

        def count_not_printed(bundle: reader.Block) -> None:
            for entry in reader.as_blocks(bundle.get("criteria")):
                if entry.get("id") == "c2":
                    first_reading = reader.as_blocks(entry.get("readings"))[0]
                    first_reading["executed"] = 1
                    first_reading["state"] = PASSING

        def reasonless(bundle: reader.Block) -> None:
            for entry in reader.as_blocks(bundle.get("criteria")):
                if entry.get("id") == "c3":
                    entry["reason"] = ""

        def live_env(bundle: reader.Block) -> None:
            reader.as_block(latest(bundle, "c1")["environment"])["kind"] = "production"

        def another_item(bundle: reader.Block) -> None:
            bundle["item"] = "8"

        plant(no_count, "no executed count", "a passing reading with no executed count is refused")
        plant(zero_count, "no executed count", "a passing reading that executed nothing is refused")
        plant(passing_over_red, "the state is the run's", "passing over a non-zero exit is refused")
        plant(failing_made_passing, "no executed count",
              "a failing reading rewritten as passing is refused")
        plant(count_not_printed, "not what its § 16 lines say",
              "an executed count its own § 16 lines never printed is refused")
        plant(reasonless, "no written reason", "an uncovered criterion with no reason is refused")
        plant(live_env, "never against a live environment",
              "a reading naming another environment than the local tree is refused")
        plant(another_item, "item '8'", "a bundle read for another item is refused")
        with open(path, "w", encoding="utf-8") as out:
            json.dump(kept, out)

        print("the command line")
        check_that("`read` exits 1 on a bundle that does not hold",
                   _quiet(lambda: main(["--skills-root", project, "read", "--item", "7",
                                        "--root", repo])) == 1, "")
        check_that("`take` exits 0 on a passing reading",
                   _quiet(lambda: main(["--skills-root", project, "take", "--item", "7",
                                        "--criterion", "c1", "--root", repo,
                                        "--command", good])) == 0, "")
        check_that("`uncover` with a blank reason exits 1",
                   _quiet(lambda: main(["--skills-root", project, "uncover", "--item", "7",
                                        "--criterion", "c2", "--reason", " ",
                                        "--root", repo])) == 1, "")
        check_that("`read` with no ledger kept exits 2",
                   _quiet(lambda: main(["--skills-root", project, "read", "--item", "99",
                                        "--root", repo])) == 2, "")

    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


def _refusal(call: Callable[[], object]) -> Exception | None:
    try:
        call()
    except Exception as error:  # noqa: BLE001 -- the suite names which refusal it was
        return error
    return None


class _Shim:
    """A configuration reading `data` in place of the loaded one, for the suite's live arms."""

    def __init__(self, resolved: reader.Config, data: reader.Block) -> None:
        self.resolved = resolved
        self.data = data

    def get(self, path: str, default: reader.Value = None) -> reader.Value:
        held: reader.Value = self.data
        for part in path.split("."):
            if not isinstance(held, dict) or part not in held:
                return default
            held = held[part]
        return held


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
