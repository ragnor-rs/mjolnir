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
    qa.py [--skills-root S] settle --item N --answer TEXT --record WHERE --by WHO
                                  [--finding ID] [--root R]
                                                   keep an answer the person gave before the
                                                   first edit, or against a finding a refused
                                                   pass counted, handed to every QA critic
    qa.py [--skills-root S] confirm --item N --findings F [--root R]
                                                   record the QA critic's pass over the bundle
    qa.py [--skills-root S] at-cap --item N --answer keep|carry --by WHO [--root R]
                                                   the person's answer at the pass cap
    qa.py [--skills-root S] read --item N [--root R]
                                                   every criterion's evidence at the tree's state now
    qa.py [--skills-root S] render [--item N... | --no-item] [--into BODY] [--root R]
                                                   the body's evidence section, printed or written
                                                   into BODY in place; the branch names the item
                                                   where neither is given
    qa.py [--skills-root S] ask [--item N... | --no-item] --body BODY --head SHA
                                  --change OWNER/REPO#N [--root R]
                                                   whether the merge ask may be put over BODY,
                                                   reading the change's done checks on the host
    qa.py --self-test                              plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `read`: every criterion passing on
a reading at this state of the tree or uncovered with a reason, under a QA
critic's pass read at this state; for `take`: the reading passed; for `ask`:
the ask may be put), 1 a request was refused, `read` or `take` found a
criterion open, or `ask` withdrew the ask, 2 the configuration, the tree, the
ledger, the bundle, a body or a findings file could not be read, the bundle
on disk does not hold to the format, or `ask` could not read the change on the
host.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from typing import TYPE_CHECKING, Callable, Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_body_sections as body_grammar  # noqa: E402 -- § 20's reading of a body, never a second
import config as reader  # noqa: E402 -- the one reader, never a second parser
import executed  # noqa: E402 -- § 16's grammar, never a second one
import ledger  # noqa: E402 -- § 44's binding and criteria, never a second copy
import rules_files  # noqa: E402 -- the split reading the suite stands in for

if TYPE_CHECKING:
    import proof

CITATION = "§ 48"
FORMAT = 1
SUBDIR = "qa"

PASSING, FAILING = "passing", "failing"
READING_STATES = (PASSING, FAILING)
# What `read` says of a criterion. ⛔ Only the first two let the bundle hold.
UNCOVERED, OPEN, STALE = "uncovered", "open", "stale"
LOCAL = "local"
# The section a change's body carries, rendered from the ledger and the bundle.
# ⛔ Procedure's heading, as the open-items section's is: no key states it.
SECTION = "Evidence"
OPEN_ITEMS = "open items"
NONE = "—"
LIVE_GUARD_TOOLS = "live_guard.session_tools"
LIVE_GUARD_LOCAL = "live_guard.local_names"

FORM: reader.Block = {
    "format": f"JSON, one file per item, `format: {FORMAT}`, kept beside the item's ledger",
    "fields": {
        "format": FORMAT,
        "item": "the item, by identifier; a bundle read for another item is refused",
        "criteria": "one entry per criterion the bundle has evidence or a reason for, by the "
                    "ledger's id",
        "confirmed": "{findings, bundle, head, worktree, config, taken, agent, claims, dormant, "
                     "answered, carried, carried_by}: the QA critic's pass that counted no firing "
                     "finding, written by `confirm`, with a digest of the readings it judged and, "
                     "where its findings name the critic's agent, that agent and a digest of what "
                     "the critic itself wrote; `dormant` {id, claim, dormancy}, `answered` {id, "
                     "claim, settled, record} and `carried` {id, claim} are the reproduced findings "
                     "it kept rather than refused on, `carried_by` the person who answered carry; "
                     "a reading taken or a criterion uncovered since unseats it",
        "settled": "[{id, answer, record, by, taken, finding?, head?, pass?}]: the person's "
                   "answers, s1, s2, ..., written by `settle` and handed to every QA critic by "
                   "`read`; one given before the first edit is kept before any reading is taken, "
                   "and one given against a finding the last refused pass counted carries that "
                   "finding, the head and that pass's digest, and clears that finding on that "
                   "pass alone",
        "passes": "[{head, findings, counted, taken} | {head, answer, findings, by, taken}]: each "
                  "QA critic's pass that refused on a firing finding, by a digest of what the "
                  "critic wrote, and each answer the person gave at the cap, bound to the refused "
                  "pass they were shown",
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

BUNDLE_KEYS = {"format", "item", "criteria", "confirmed", "settled", "passes"}
CRITERION_KEYS = {"id", "reason", "readings"}
READING_KEYS = {"text", *ledger.BOUND, "environment", "command", "status", "executed",
                "skipped", "report", "output", "artifact", "state", "taken"}
ENVIRONMENT_KEYS = {"kind", "tree", "platform", "inherited"}
SKIP_KEYS = {"count", "wanted"}
ARTIFACT_KEYS = {"path", "digest"}
CONFIRMED_KEYS = {"findings", "bundle", *ledger.BOUND, "taken", "agent", "claims", "dormant",
                  "answered", "carried", "carried_by"}
# What a confirmation keeps of each reproduced finding it did not refuse on, per kind.
KEPT_KEYS = {"dormant": ("id", "claim", "dormancy"), "answered": ("id", "claim", "settled", "record"),
             "carried": ("id", "claim")}
# A settled answer the person gave against one finding of a refused pass carries all three.
SETTLED_BINDING = ("finding", "head", "pass")
SETTLED_KEYS = {"id", "answer", "record", "by", "taken", *SETTLED_BINDING}
SETTLED_ID = re.compile(r"^s[1-9][0-9]*$")
PASS_KEYS = {"head", "findings", "counted", "taken"}
ANSWER_KEYS = {"head", "answer", "findings", "by", "taken"}
KEEP, CARRY = "keep", "carry"
GOES = (KEEP, CARRY)
# § 46's `qa_passes`: the QA critic's passes on one head that may refuse before the person is asked.
PASSES_KEY = "qa_passes"
DEFAULT_PASSES = 3


class Reads(Protocol):
    """What the reading of a command needs of a configuration: one dotted key at a time."""

    def get(self, path: str, default: reader.Value = None) -> reader.Value: ...


class Reading(Reads, Protocol):
    """What the guard's reading of a change's done checks needs: the key and the skills root."""

    @property
    def skills_root(self) -> str: ...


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
        for kind, parts in KEPT_KEYS.items():
            if kind not in confirmed:
                continue
            kept = confirmed.get(kind)
            if not isinstance(kept, list) or not kept:
                raise QAError(f"the bundle's confirmation `{kind}` is not a list of findings "
                              f"({CITATION}).")
            for index, held in enumerate(kept):
                where = f"the bundle's confirmation `{kind}` finding {index + 1}"
                if not isinstance(held, dict):
                    raise QAError(f"{where} is not a mapping ({CITATION}).")
                _keys(held, set(parts), where)
                for part in parts:
                    _text(held.get(part), f"{where}'s `{part}`")
        if ("carried" in confirmed) != ("carried_by" in confirmed):
            raise QAError(f"the bundle's confirmation carries findings with no person who answered "
                          f"carry, or the person with none ({CITATION}).")
        if "carried_by" in confirmed:
            _text(confirmed.get("carried_by"), "the bundle's confirmation `carried_by`")
    _settled(value)
    _passes(value)
    return value


def _settled(value: reader.Block) -> None:
    settled = value.get("settled")
    if settled is None:
        return
    if not isinstance(settled, list):
        raise QAError(f"the bundle's settled answers are not a list ({CITATION}).")
    seen: set[str] = set()
    for index, entry in enumerate(settled):
        where = f"the bundle's settled answer {index + 1}"
        if not isinstance(entry, dict):
            raise QAError(f"{where} is not a mapping ({CITATION}).")
        _keys(entry, SETTLED_KEYS, where)
        ident = entry.get("id")
        if not isinstance(ident, str) or not SETTLED_ID.match(ident) or ident in seen:
            raise QAError(f"{where} carries the id {ident!r}, not s1, s2, ... held once "
                          f"({CITATION}).")
        seen.add(ident)
        for part in ("answer", "record", "by", "taken"):
            _text(entry.get(part), f"{where}'s `{part}`")
        bound = [part for part in SETTLED_BINDING if part in entry]
        if bound and len(bound) != len(SETTLED_BINDING):
            raise QAError(f"{where} binds a finding with only {bound}, not all of "
                          f"{list(SETTLED_BINDING)} ({CITATION}).")
        if bound:
            _text(entry.get("finding"), f"{where}'s `finding`")
            _digest(entry.get("head"), ledger.SHA, f"{where}'s `head`")
            _digest(entry.get("pass"), ledger.DIGEST, f"{where}'s `pass`")


def _passes(value: reader.Block) -> None:
    passes = value.get("passes")
    if passes is None:
        return
    if not isinstance(passes, list):
        raise QAError(f"the bundle's passes are not a list ({CITATION}).")
    for index, entry in enumerate(passes):
        where = f"the bundle's pass {index + 1}"
        if not isinstance(entry, dict):
            raise QAError(f"{where} is not a mapping ({CITATION}).")
        _digest(entry.get("head"), ledger.SHA, f"{where}'s `head`")
        _digest(entry.get("findings"), ledger.DIGEST, f"{where}'s `findings`")
        _text(entry.get("taken"), f"{where}'s `taken`")
        if "answer" in entry:
            _keys(entry, ANSWER_KEYS, where)
            if entry.get("answer") not in GOES:
                raise QAError(f"{where}'s answer {entry.get('answer')!r} is not one of "
                              f"{', '.join(GOES)} ({CITATION}).")
            _text(entry.get("by"), f"{where}'s `by`")
            continue
        _keys(entry, PASS_KEYS, where)
        counted = entry.get("counted")
        if not isinstance(counted, list) or not counted or not all(
                isinstance(ident, str) and ident for ident in counted):
            raise QAError(f"{where} names no finding it refused on ({CITATION}).")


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


def _route_named(by: str, what: str) -> None:
    """Refuse `by` where it names the route rather than a person, by § 43's reading of it."""
    import approach  # noqa: E402 -- § 43's reading of who answered, never a second one

    _text(by, "who answered")
    route = approach.names_the_route(by)
    if route is not None:
        raise QAError(f"{what} is recorded as given by {by!r}, which names the route ({route!r}); "
                      f"it is the person's ({CITATION}).")


def settle(path: str, item: str, answer: str, record: str, by: str, finding: str | None = None,
           root: str | None = None) -> reader.Block:
    """Keep one answer the person gave, as the next `s<N>`: before the first edit, or against one
    finding a refused QA pass counted.

    ⛔ Refused where `by` names the route. Without `finding`, refused once the
    bundle holds any reading or any QA pass: an answer kept after the critic
    read the work could be written to meet a finding. ⚠️ That such an answer was
    given before the first edit is the role's to keep true. With `finding`, the
    answer is bound to the last refused pass at the head `root` stands at, the
    one the person was shown, and refused where that pass did not count the
    finding; `confirm` keeps the finding as answered over that pass alone.
    """
    _text(answer, "the answer")
    _text(record, "the record the answer was given in")
    _route_named(by, "the settled answer")
    binding: reader.Block = {}
    if finding is not None:
        _text(finding, "the finding the answer is given against")
        binding = {"finding": finding, "head": ledger.head(root or ".")}
    with ledger._locked(path):  # noqa: SLF001
        bundle = load(path, item)
        if binding:
            at = reader.as_text(binding["head"])[:12]
            shown = last_refused(bundle, reader.as_text(binding["head"]))
            if shown is None:
                raise QAError(f"no QA critic's pass refused at {at}, so there is no finding the "
                              f"answer is given against ({CITATION}).")
            if finding not in reader.as_list(shown.get("counted")):
                raise QAError(f"the last QA critic's pass refused at {at}, the one the person was "
                              f"shown, did not count finding {finding!r}, so there is no such "
                              f"finding the answer is given against ({CITATION}).")
            binding["pass"] = reader.as_text(shown.get("findings"))
        elif reader.as_blocks(bundle.get("criteria")) or reader.as_blocks(bundle.get("passes")):
            raise QAError(f"the bundle already holds readings or a QA critic's pass, so an answer "
                          f"kept now is not one given before the first edit; one the person gives "
                          f"against a finding a refused pass counted is kept with `--finding` "
                          f"({CITATION}).")
        settled = reader.as_blocks(bundle.get("settled"))
        entry: reader.Block = {"id": f"s{len(settled) + 1}", "answer": answer, "record": record,
                               "by": by, **binding, "taken": ledger._now()}  # noqa: SLF001
        bundle["settled"] = [*settled, entry]
        save(path, bundle)
    return entry


def last_refused(bundle: reader.Block, head: str) -> reader.Block | None:
    """The last QA critic's pass refused at `head`, the one the person is shown; none where none."""
    refused = [entry for entry in reader.as_blocks(bundle.get("passes"))
               if entry.get("head") == head and "answer" not in entry]
    return refused[-1] if refused else None


def at_cap(bundle: reader.Block, head: str) -> tuple[int, reader.Block | None, str | None]:
    """At `head`, since the person's last `keep` there: the refused passes, a `carry` after them,
    and the digest of the last refused pass, which is the one the person is shown."""
    count: int = 0
    carry: reader.Block | None = None
    last: str | None = None
    for entry in reader.as_blocks(bundle.get("passes")):
        if entry.get("head") != head:
            continue
        if entry.get("answer") == KEEP:
            count, carry = 0, None
        elif entry.get("answer") == CARRY:
            carry = entry
        else:
            count += 1
            last = reader.as_text(entry.get("findings"))
    return count, carry, last


def _cap_stop(count: int, cap: int, head: str) -> str:
    return (f"{count} QA critic passes at {head[:12]} refused with none confirmed, and the cap is "
            f"{cap} (`{PASSES_KEY}`, § 46): stop and ask the person, naming the last pass's open "
            f"findings, whether to keep going (`qa.py at-cap --answer {KEEP}`) or to carry them to "
            f"the merge ask, which discloses them (`qa.py at-cap --answer {CARRY}`, then `confirm` "
            f"again over that same pass)")


def confirm(path: str, item: str, root: str, config: str, findings: reader.Block,
            cap: int = DEFAULT_PASSES) -> reader.Block:
    """Record the QA critic's pass over the bundle, where it counted no firing finding at this state.

    ⛔ A reproduced finding the critic states dormant, or one naming an answer
    the person settled, is kept on the confirmation and does not refuse it: a
    critic can always name one more, so a confirmation waiting on none never
    comes. A pass refused on a firing finding is recorded by a digest of what the
    critic wrote, so the same pass handed over again is not counted twice. Once
    `cap` of them have refused at one head the next is refused before it is
    judged, until the person answers at the cap. Their `carry` confirms the pass
    they were shown, and only that one, with its firing findings kept as carried.
    A firing finding the person answered with `settle --finding` is kept as
    answered only on the pass they were shown, the last refused at this head,
    and only that pass is judged past the cap. A finding a critic names as
    contradicting a settled answer is kept as answered on any pass, whichever
    way the answer was kept, as the critic's reading of it.
    """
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
    digest = hashlib.sha256(json.dumps(findings, sort_keys=True).encode("utf-8")).hexdigest()
    wrote = critic.claims_digest(findings)
    head = reader.as_text(tally.get("head"))
    with ledger._locked(path):  # noqa: SLF001
        bundle = load(path, item)
        if not reader.as_blocks(bundle.get("criteria")):
            raise QAError(f"the bundle holds no reading and no reason, so a pass over it judged "
                          f"nothing ({CITATION}).")
        count, carry, last = at_cap(bundle, head)
        carried_here = carry is not None and carry.get("findings") == wrote
        settled = {reader.as_text(entry.get("id")): entry
                   for entry in reader.as_blocks(bundle.get("settled"))}
        # The person's answers given against a finding of the last refused pass at this head, the
        # one they were shown, and only where that pass is this one.
        bound = {reader.as_text(entry.get("finding")): ident for ident, entry in settled.items()
                 if entry.get("head") == head and entry.get("pass") == wrote} if wrote == last else {}
        if count >= cap and not carried_here and not bound:
            raise QAError(f"{_cap_stop(count, cap, head)} ({CITATION}).")
        dormant: list[reader.Value] = []
        answered: list[reader.Value] = []
        firing: list[reader.Value] = []
        for entry in reader.as_blocks(tally.get("counted")):
            ident, claim = reader.as_text(entry.get("id")), reader.as_text(entry.get("claim"))
            named = entry.get("answered")
            if not isinstance(named, str) and entry.get("firing") is not False:
                named = bound.get(ident)
            if isinstance(named, str):
                if named not in settled:
                    raise QAError(f"finding {ident} names the settled answer {named!r}, which the "
                                  f"bundle does not keep; `qa.py settle` keeps the person's "
                                  f"answers ({CITATION}).")
                answered.append({"id": ident, "claim": claim, "settled": named,
                                 "record": reader.as_text(settled[named].get("record"))})
            elif entry.get("firing") is False:
                dormant.append({"id": ident, "claim": claim,
                                "dormancy": reader.as_text(entry.get("dormancy"))})
            else:
                firing.append({"id": ident, "claim": claim})
        if firing and not carried_here:
            ids: list[reader.Value] = [reader.as_block(entry).get("id") for entry in firing]
            seen = any(entry.get("head") == head and entry.get("findings") == wrote
                       for entry in reader.as_blocks(bundle.get("passes")))
            if seen:
                raise QAError(f"the QA critic's firing findings {ids} reproduced, and this pass "
                              f"was already counted at this head: the work is fixed and the "
                              f"readings taken again, or a new pass dispatched ({CITATION}).")
            bundle["passes"] = [*reader.as_blocks(bundle.get("passes")),
                                {"head": head, "findings": wrote, "counted": ids,
                                 "taken": ledger._now()}]  # noqa: SLF001
            save(path, bundle)
            stop = (f" {_cap_stop(count + 1, cap, head)}." if count + 1 >= cap else
                    f" This is refused pass {count + 1} of {cap} at this head.")
            raise QAError(f"the QA critic's firing findings {ids} reproduced, so the bundle is not "
                          f"confirmed: the work is fixed and the readings taken again "
                          f"({CITATION}).{stop}")
        pass_record: reader.Block = {"findings": digest, "bundle": judged(bundle),
                                     **ledger.binding(root, config),
                                     "taken": ledger._now()}  # noqa: SLF001
        # The agent the dispatching role says it dispatched, and a digest of what
        # that critic wrote, carried so a merge policy can hold both against the
        # harness's own record of the agent ending (§ 49).
        if isinstance(findings.get("agent"), str):
            pass_record["agent"] = findings.get("agent")
            pass_record["claims"] = wrote
        if dormant:
            pass_record["dormant"] = dormant
        if answered:
            pass_record["answered"] = answered
        if firing and carry is not None and carried_here:
            pass_record["carried"] = firing
            pass_record["carried_by"] = reader.as_text(carry.get("by"))
        bundle["confirmed"] = pass_record
        save(path, bundle)
    return reader.as_block(bundle.get("confirmed"))


def answer_at_cap(path: str, item: str, root: str, answer: str, by: str,
                  cap: int = DEFAULT_PASSES) -> reader.Block:
    """Record the person's answer at the pass cap: `keep` opens `cap` more passes, `carry` confirms
    the last refused pass, the one they were shown.

    ⛔ Refused before the cap is reached, since nothing was asked, and refused
    where `by` names the route rather than a person (§ 43's reading of it).
    """
    if answer not in GOES:
        raise QAError(f"the answer {answer!r} is not one of {', '.join(GOES)} ({CITATION}).")
    _route_named(by, "the answer at the cap")
    head = ledger.head(root)
    with ledger._locked(path):  # noqa: SLF001
        bundle = load(path, item)
        count, _, last = at_cap(bundle, head)
        if count < cap or last is None:
            raise QAError(f"{count} QA critic passes at {head[:12]} refused, below the cap of {cap}; "
                          f"nothing was asked, so there is no answer to record ({CITATION}).")
        entry: reader.Block = {"head": head, "answer": answer, "findings": last, "by": by,
                               "taken": ledger._now()}  # noqa: SLF001
        bundle["passes"] = [*reader.as_blocks(bundle.get("passes")), entry]
        save(path, bundle)
    return entry


def latest(bundle: reader.Block, item_ledger: reader.Block) -> list[reader.Block]:
    """Each ledger criterion in its order, with its uncovered reason or its latest reading.

    ⛔ The one derivation of what the bundle says per criterion, read by `read`
    here and by the accepting role's record (§ 41), so the two cannot line up
    differently. A criterion the ledger stands uncovered is uncovered here
    with the ledger's reason, a bundle criterion the ledger does not hold is
    refused, and a criterion with neither carries no `latest`.
    """
    entries = {reader.as_text(entry.get("id")): entry
               for entry in reader.as_blocks(bundle.get("criteria"))}
    known = {reader.as_text(entry.get("id")) for entry in reader.as_blocks(item_ledger.get("criteria"))}
    strays = sorted(set(entries) - known)
    if strays:
        raise Malformed(f"the bundle carries criteria {strays} the item's ledger does not "
                        f"({CITATION}).")
    held: list[reader.Block] = []
    for criterion in reader.as_blocks(item_ledger.get("criteria")):
        ident = reader.as_text(criterion.get("id"))
        entry = entries.get(ident, {})
        one: reader.Block = {"id": ident, "text": reader.as_text(criterion.get("text"))}
        if criterion.get("state") == ledger.UNCOVERED or "reason" in entry:
            one["reason"] = entry.get("reason") or criterion.get("reason")
        else:
            taken = reader.as_blocks(entry.get("readings"))
            if taken:
                one["latest"] = taken[-1]
        held.append(one)
    return held


def read(bundle: reader.Block, item_ledger: reader.Block, now: reader.Block) -> reader.Block:
    """Every criterion of the ledger with its evidence at the binding `now`, and whether it holds."""
    readings: list[reader.Value] = []
    open_ids: list[reader.Value] = []
    refused: list[reader.Value] = []
    for one in latest(bundle, item_ledger):
        ident = reader.as_text(one.get("id"))
        text = reader.as_text(one.get("text"))
        shown: reader.Block = {"id": ident, "text": text}
        if "reason" in one:
            shown["reading"] = UNCOVERED
            shown["reason"] = one.get("reason")
            readings.append(shown)
            continue
        if "latest" not in one:
            shown["reading"] = OPEN
            open_ids.append(ident)
            readings.append(shown)
            continue
        latest_reading = reader.as_block(one.get("latest"))
        shown["evidence"] = {part: latest_reading.get(part) for part in
                             ("command", "status", "executed", "skipped", "environment", "head",
                              "artifact", "taken") if part in latest_reading}
        if latest_reading.get("text") != ledger.text_digest(text):
            shown["reading"] = STALE
            shown["why"] = "the criterion was reworded in the ledger since the reading"
        else:
            moved = ledger.stale_by(latest_reading, now)
            if moved:
                shown["reading"] = STALE
                shown["why"] = (f"evidence from an earlier {', '.join(moved)}: taken at "
                                f"{reader.as_text(latest_reading.get('head'))[:12]}")
            else:
                shown["reading"] = reader.as_text(latest_reading.get("state"))
        artifact = latest_reading.get("artifact")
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
        for kind in KEPT_KEYS:
            if kind in confirmed:
                critic_reading[kind] = confirmed.get(kind)
        if "carried_by" in confirmed:
            critic_reading["carried_by"] = confirmed.get("carried_by")
        if moved:
            critic_reading["moved"] = [*moved]
    answer: reader.Block = {
        "item": bundle.get("item"),
        "at": {**now},
        "criteria": readings,
        "open": open_ids,
        "refused": refused,
        "critic": critic_reading,
        "holds": not open_ids and critic_reading["confirmed"] is True,
    }
    # The person's settled answers ride on every read, so the brief that hands a
    # QA critic the bundle hands it them too (§ 48).
    settled = reader.as_blocks(bundle.get("settled"))
    if settled:
        answer["settled"] = [{"id": entry.get("id"), "answer": entry.get("answer"),
                              "record": entry.get("record")} for entry in settled]
    return answer


def disclosed(critic_reading: reader.Block) -> list[str]:
    """Each finding the QA critic's pass kept rather than refused on, one line each, for the person.

    ⛔ Only a pass confirmed at this state discloses: one unseated since judged
    other readings, and what it kept is about them.
    """
    if critic_reading.get("confirmed") is not True:
        return []
    lines: list[str] = []
    for held in reader.as_blocks(critic_reading.get("dormant")):
        lines.append(f"dormant finding {reader.as_text(held.get('id'))}: "
                     f"{reader.as_text(held.get('claim'))} (dormant: "
                     f"{reader.as_text(held.get('dormancy'))})")
    for held in reader.as_blocks(critic_reading.get("answered")):
        lines.append(f"answered finding {reader.as_text(held.get('id'))}: "
                     f"{reader.as_text(held.get('claim'))} (against settled answer "
                     f"{reader.as_text(held.get('settled'))}, {reader.as_text(held.get('record'))})")
    by = reader.as_text(critic_reading.get("carried_by"))
    for held in reader.as_blocks(critic_reading.get("carried")):
        lines.append(f"open finding {reader.as_text(held.get('id'))} carried to the merge ask by "
                     f"{by} at the pass cap: {reader.as_text(held.get('claim'))}")
    return lines


def current(resolved: reader.Config, root: str, item: str) -> reader.Block | None:
    """`read`'s answer at the tree's state now; None where the item keeps no ledger.

    The tests tied to each criterion (§ 55) ride beside it under `ties`, read
    at the same state, so the section shows them and the ask holds them.
    """
    import ties  # noqa: E402 -- imported here, since the ties carrier imports this one

    ledger_path = ledger.path_for(resolved, root, item)
    if not os.path.exists(ledger_path):
        return None
    item_ledger = ledger.load(ledger_path, item)
    now = ledger.binding(root, ledger.config_digest(resolved))
    answer = read(load(path_for(resolved, root, item), item), item_ledger, now)
    try:
        tied = ties.current(resolved, root, item)
    except ties.Unreadable as error:
        raise Unreadable(str(error)) from error
    if tied is not None and tied.get("tied") is True:
        answer["ties"] = tied
    return answer


# --- the section a change's body carries, and the ask it holds --------------


def _cell(text: str) -> str:
    """One table cell: one line, its backslashes and then its pipes escaped."""
    return " ".join(text.split()).replace("\\", "\\\\").replace("|", "\\|")


def _flat(text: str) -> str:
    """One list line: the text on one line, nothing else changed."""
    return " ".join(text.split())


def _code(text: str) -> str:
    """A code span over one cell's text, wide enough for any backtick inside it."""
    flat = _cell(text)
    return f"`` {flat} ``" if "`" in flat else f"`{flat}`"


def section(answers: list[reader.Block], proven: proof.Proof) -> str:
    """The body section, rendered from the kept records and from nothing else (§ 48).

    ⛔ Nothing in it is typed by a role: what the tests showed is `proof.read`'s, and every ledger
    line is the ledger's criteria and the bundle's readings at the state `answers` were read at.
    """
    import proof  # noqa: PLC0415

    kept = [_ledger_lines(answer) for answer in answers]
    lines = [" ".join([proof.summary(proven), *[told for told, _ in kept]]), ""]
    for _told, below in kept:
        lines += [*below, ""]
    return "\n".join([*lines, *proof.rendered(proven)]).rstrip("\n")


def _ledger_lines(answer: reader.Block) -> tuple[str, list[str]]:
    at = reader.as_text(reader.as_block(answer.get("at")).get("head"))
    critic_reading = reader.as_block(answer.get("critic"))
    moved = reader.as_texts(critic_reading.get("moved"))
    if critic_reading.get("confirmed") is True:
        passed = "the QA critic's pass is confirmed at this state"
    elif moved:
        passed = (f"the QA critic's pass was taken before its {', '.join(moved)} moved, and "
                  f"confirms nothing")
    else:
        passed = "no QA critic's pass is recorded"
    holds = "The bundle holds." if answer.get("holds") is True else "The bundle does not hold."
    # ⛔ The tests column is rendered only where the item ties something (§ 55), so an item
    # tying nothing renders the section exactly as it did before that section existed.
    tied = reader.as_block(answer.get("ties"))
    tests = {reader.as_text(entry.get("id")): entry for entry in reader.as_blocks(tied.get("criteria"))}
    told = (f"The criteria ledger and the evidence bundle of issue "
            f"{reader.as_text(answer.get('item'))} ({CITATION}), read at `{at}`: {passed}. {holds}")
    lines: list[str] = []
    kept_findings = disclosed(critic_reading)
    if kept_findings:
        lines += ["Kept on the QA critic's pass rather than refused on:", "",
                  *[f"- {_flat(line)}" for line in kept_findings], ""]
    if tied:
        refused_ties = reader.as_texts(tied.get("refused"))
        lines += [f"The tests tied to the criteria (§ 55): "
                      + ("every tie holds." if not refused_ties else
                         "; ".join(refused_ties) + "."), ""]
        lines += ["| Criterion | Reading | Command | Executed | Artifact | Tests |",
                  "|---|---|---|---|---|---|"]
    else:
        lines += ["| Criterion | Reading | Command | Executed | Artifact |",
                  "|---|---|---|---|---|"]
    for entry in reader.as_blocks(answer.get("criteria")):
        state = reader.as_text(entry.get("reading"))
        shown = state
        if state == UNCOVERED:
            shown = f"{UNCOVERED}: {reader.as_text(entry.get('reason'))}"
        elif state == STALE:
            shown = f"{STALE}: {reader.as_text(entry.get('why'))}"
        elif state == OPEN:
            shown = f"{OPEN}: no reading taken"
        evidence = reader.as_block(entry.get("evidence"))
        command = reader.as_text(evidence.get("command"))
        count = evidence.get("executed")
        artifact = reader.as_block(evidence.get("artifact"))
        kept = reader.as_text(artifact.get("path"))
        digest = reader.as_text(artifact.get("digest"))[:12]
        cells = [f"{reader.as_text(entry.get('id'))}: {_cell(reader.as_text(entry.get('text')))}",
                 _cell(shown), _code(command) if command else NONE,
                 str(count) if isinstance(count, int) else NONE,
                 f"{_code(os.path.basename(kept))} {_code(digest)}" if kept else NONE]
        if tied:
            import ties  # noqa: E402 -- imported here, since the ties carrier imports this one

            shown_tests = ties.cell(tests.get(reader.as_text(entry.get("id")), {}))
            cells.append(_cell(shown_tests) if shown_tests else NONE)
        lines.append(f"| {' | '.join(cells)} |")
    return told, lines


def _shown_by(command: str, proven: proof.Proof) -> list[proof.Row]:
    try:
        words = shlex.split(command)
    except ValueError:
        return []
    if any(os.path.basename(word) == "scenarios.py" for word in words) and "read" in words:
        named = [words[at + 1] for at, word in enumerate(words[:-1]) if word == "--scenario"]
        rows = [row for name in named for row in proven.scenarios if row.test == name]
        return rows if len(rows) == len(named) else []
    normal = reader._normalised_command(command)  # noqa: SLF001
    return [row for row in proven.units if row.owed
            and reader._normalised_command(row.test) == normal]  # noqa: SLF001


def reconciled(answer: reader.Block, proven: proof.Proof) -> reader.Block:
    criteria: list[reader.Value] = []
    refused = [*reader.as_list(answer.get("refused"))]
    open_ids = [*reader.as_list(answer.get("open"))]
    for entry in reader.as_blocks(answer.get("criteria")):
        evidence = reader.as_block(entry.get("evidence"))
        rows = _shown_by(reader.as_text(evidence.get("command")), proven)
        if rows and entry.get("reading") == STALE:
            entry = {**entry, "evidence": {**evidence, "executed": None}}
        if not rows or entry.get("reading") not in READING_STATES:
            criteria.append(entry)
            continue
        counts_kept = {row.executed for row in rows}
        if (entry.get("reading") == PASSING) != all(row.holds for row in rows):
            why = ("the kept test record says otherwise: "
                   + "; ".join(f"{row.test}: {row.result}" for row in rows))
            criteria.append({**entry, "reading": STALE, "why": why,
                             "evidence": {**evidence, "executed": None}})
            refused.append({"id": entry.get("id"), "why": why})
            open_ids += [entry.get("id")] if entry.get("id") not in open_ids else []
            continue
        criteria.append({**entry, "evidence": {
            **evidence, "executed": counts_kept.pop() if len(counts_kept) == 1 else None}})
    return {**answer, "criteria": criteria, "refused": refused, "open": open_ids,
            "holds": answer.get("holds") is True and not open_ids}


def ledgers(resolved: reader.Config, root: str, items: list[str],
            proven: proof.Proof) -> list[reader.Block]:
    kept = [current(resolved, root, item) for item in items]
    return [reconciled(answer, proven) for answer in kept if answer is not None]


def _headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """Every heading outside a fenced block: its line, its level, and its text as § 20 reads it."""
    found: list[tuple[int, int, str]] = []
    fenced = False
    for index, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        match = None if fenced else body_grammar.HEADING.match(line)
        if match:
            hashes: str = match.group(1)
            titled: str = match.group(2)
            found.append((index, len(hashes),
                          titled.strip().strip(body_grammar.DECORATION).strip().lower()))
    return found


def _spans(lines: list[str]) -> list[tuple[int, int]]:
    """Each section under the heading, from its heading to the next at its level or above.

    ⛔ A subheading is inside the section, so text written by hand under one is
    part of what is replaced and of what is compared.
    """
    headings = _headings(lines)
    spans: list[tuple[int, int]] = []
    for place, (start, level, title) in enumerate(headings):
        if title != SECTION.lower():
            continue
        end = next((index for index, depth, _ in headings[place + 1:] if depth <= level),
                   len(lines))
        spans.append((start, end))
    return spans


def into(body: str, rendered: str) -> str:
    """`body` with its section replaced by `rendered`, or added before the open-items section."""
    lines = body.splitlines()
    block = [f"## {SECTION}", "", *rendered.splitlines(), ""]
    mine = _spans(lines)
    if len(mine) > 1:
        raise QAError(f"the body states `{SECTION}` {len(mine)} times; there is one section to "
                      f"render into ({CITATION}).")
    if mine:
        start, end = mine[0]
        lines[start:end] = block
    else:
        before = [index for index, _, title in _headings(lines) if title == OPEN_ITEMS]
        if before:
            lines[before[0]:before[0]] = block
        else:
            lines.extend(["", *block] if lines and lines[-1].strip() else block)
    return "\n".join(lines).rstrip("\n") + "\n"


def _trimmed(lines: list[str]) -> list[str]:
    held = [line.rstrip() for line in lines]
    while held and not held[0]:
        held.pop(0)
    while held and not held[-1]:
        held.pop()
    return held


def differs(body: str, rendered: str) -> str:
    lines = body.splitlines()
    found = [lines[start + 1:end] for start, end in _spans(lines)]
    if not found:
        return f"the body carries no `{SECTION}` section; `qa.py render --into` writes it"
    if len(found) > 1:
        return f"the body states `{SECTION}` {len(found)} times"
    if _trimmed(found[0]) != _trimmed(rendered.splitlines()):
        return (f"the body's `{SECTION}` section is not what the kept records render at this "
                f"state: it was written by hand or rendered at another state, and "
                f"`qa.py render --into` writes it again")
    return ""


def ask(answers: list[reader.Block], proven: proof.Proof, body: str, change_head: str,
        tree_head: str, clean: bool, held: list[str] | None = None, offer: bool = False) -> reader.Block:
    """Whether the merge ask may be put over this body, and every reason it is withdrawn.

    ⛔ Withdrawn where the bundle predates the change's head: a reading taken at
    an earlier state, a QA critic's pass that is not confirmed at this state
    over these readings (none recorded included), or a tree standing anywhere
    but the head about to merge with nothing beyond it (`clean`). Withdrawn too
    where the body's section is not what the ledger and the bundle render now,
    since a section written by hand, or rendered at an earlier state, shows the
    person something other than the evidence. Where the item ties its criteria
    to tests (§ 55), withdrawn too over a tie that does not hold and over a
    named test whose latest run is stale. An open, failing or uncovered
    criterion withdraws nothing by itself: it is shown in the section, and the
    person reads it there. `held` is every reason the change's done checks hold the ask,
    read on the host by `done_held` (§ 7), each withdrawing it.
    """
    if not ledger.SHA.match(change_head):
        raise QAError(f"the change's head {change_head!r} is not a whole commit name; the ask is "
                      f"held against the head the host reports ({CITATION}).")
    withdrawn: list[reader.Value] = []
    if change_head != tree_head:
        withdrawn.append(f"the change is at {change_head} and the tree at {tree_head}, so the "
                         f"bundle was not read at the head about to merge")
    if not clean:
        withdrawn.append("the tree carries changes beyond its head, so evidence read over it is "
                         "about content the change does not hold")
    for answer in answers:
        for refusal in reader.as_blocks(answer.get("refused")):
            withdrawn.append(f"criterion {reader.as_text(refusal.get('id'))}'s reading is stale: "
                             f"{reader.as_text(refusal.get('why'))}")
        critic_reading = reader.as_block(answer.get("critic"))
        moved = reader.as_texts(critic_reading.get("moved"))
        if moved:
            withdrawn.append(f"the QA critic's pass was taken before its {', '.join(moved)} moved")
        elif critic_reading.get("confirmed") is not True:
            withdrawn.append("no QA critic's pass is recorded over the bundle, so no reader "
                             "judged the readings")
        tied = reader.as_block(answer.get("ties"))
        for tie_refusal in reader.as_texts(tied.get("refused")):
            withdrawn.append(f"a tie does not hold (§ 55): {tie_refusal}")
        for stale in reader.as_texts(tied.get("stale")):
            withdrawn.append(f"{stale}, so the named tests were not run at the head about to "
                             f"merge (§ 55)")
    withdrawn.extend(proven.refusals)
    rendered = section(answers, proven)
    apart = differs(body, rendered)
    if apart:
        withdrawn.append(apart)
    withdrawn.extend(held or [])
    return {
        "item": ", ".join(plan.item for plan in proven.plans if plan.item) or None,
        "head": change_head,
        "ledger": bool(answers),
        "section": SECTION,
        "summary": rendered.splitlines()[0],
        "criteria": [{"id": entry.get("id"), "reading": entry.get("reading")}
                     for answer in answers for entry in reader.as_blocks(answer.get("criteria"))],
        "put": not withdrawn,
        "offer": offer,
        "put_as": ("the merge offer `merge_offer.py compose` prints, which carries "
                   "`human_verification`" if offer else "the merge ask") if not withdrawn else None,
        "withdrawn": withdrawn,
        "disclosed": [line for answer in answers
                      for line in disclosed(reader.as_block(answer.get("critic")))],
    }


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def passes_cap(resolved: Reads) -> int:
    """§ 46's `qa_passes`, which the reader has held to a whole number of one or more."""
    stated = resolved.get(PASSES_KEY, DEFAULT_PASSES)
    return stated if isinstance(stated, int) and not isinstance(stated, bool) else DEFAULT_PASSES


def _print(answer: reader.Value) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def _body(given: str) -> str:
    """A change's body read from a file; an absent or unreadable one is never read as empty."""
    try:
        with open(given, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise Unreadable(f"the body at {given} could not be read: {error}") from error


# The subcommands that write the item's record, each refused to a session not holding its claim.
WRITES = ("take", "uncover", "settle", "confirm", "at-cap")


def build_parser() -> argparse.ArgumentParser:
    """The command line. ⚠️ The subcommand's dest is `operation`, never `command`."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("form")
    for name in ("path", "take", "uncover", "settle", "confirm", "at-cap", "read", "render", "ask"):
        command = sub.add_parser(name)
        if name in ("render", "ask"):
            command.add_argument("--item", action="append", default=None,
                                 help="an item the change carries, where the branch names none")
            command.add_argument("--no-item", action="store_true",
                                 help="no item is behind the change")
        else:
            command.add_argument("--item", required=True)
        command.add_argument("--root", default=".", help="the tree the item's work is in")
        if name == "render":
            command.add_argument("--into", default=None,
                                 help="a body file the section is written into, in place")
        if name == "ask":
            command.add_argument("--body", required=True,
                                 help="the change's body, as the host holds it")
            command.add_argument("--head", required=True,
                                 help="the change's head commit, whole, as the host reports it")
            # ⛔ Required: an optional address is one a role skips, which is how a done check
            # went unput before the ask (issue 801).
            command.add_argument("--change", required=True,
                                 help="the change's address on the host, <owner>/<repo>#<number>")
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
        if name == "settle":
            command.add_argument("--answer", required=True,
                                 help="the answer the person gave, in their words")
            command.add_argument("--record", required=True,
                                 help="where it was given: the approach record, the question")
            command.add_argument("--by", required=True, help="the person who gave it")
            command.add_argument("--finding", default=None,
                                 help="the finding a refused QA pass counted that it answers")
        if name == "at-cap":
            command.add_argument("--answer", required=True, choices=GOES)
            command.add_argument("--by", required=True, help="the person who answered")
    return parser


def done_held(resolved: Reading, change: str, head: str,
              host: Callable[[list[str], int], tuple[int, str]] | None = None,
              ) -> tuple[list[str], bool]:
    """Every reason the change's done checks withdraw the ask, read on the host (§ 7), and whether
    the ask is put as the merge offer.

    ⛔ The merge guard's own reading (`enforce.done_held`), never a second one: the
    person-answered checks before `merged`, and a configured try-it target's run, at
    the change's head. A host that does not answer is `Unreadable`, never no reason.
    """
    import enforce  # noqa: E402 -- imported here, since only `ask` reads the guard

    held, unread, offer = enforce.done_held(resolved, change, head, host=host)
    if unread:
        raise Unreadable(f"the change's done checks could not be read on the host: {unread}. "
                         f"The ask is neither put nor withdrawn until the host answers "
                         f"({CITATION}).")
    return held, offer


def documents_held(resolved: reader.Config, root: str, items: list[str], head: str, base: str
                   ) -> list[str]:
    import product_documents  # noqa: PLC0415

    if head != ledger.head(root):
        return []
    try:
        return [why for item in items
                for why in product_documents.withheld(resolved, root, item, head, base)]
    except product_documents.Unreadable as error:
        raise Unreadable(f"the reading of the documents that describe the product is unread: {error}"
                         ) from error


def _base_of(change: str, host: Callable[[list[str], int], tuple[int, str]] | None) -> str:
    import enforce  # noqa: PLC0415

    slug, _, number = change.rpartition("#")
    _head, base, unread = enforce.change_head(slug, number, run=host)
    if unread:
        raise Unreadable(f"the branch `{change}` is against could not be read on the host: {unread} "
                         "(§ 62)")
    return base


def asked(resolved: reader.Config, items: list[str], root: str, body: str, change: str, head: str,
          host: Callable[[list[str], int], tuple[int, str]] | None = None,
          no_item: bool = False) -> reader.Block:
    answers, proven = proven_at(resolved, items, root, no_item, head)
    clean = ledger.worktree_digest(root) == ledger.CLEAN_WORKTREE
    held, offer = done_held(resolved, change, head, host)
    carried = [plan.item for plan in proven.plans if plan.item]
    if carried:
        held = [*held, *documents_held(resolved, root, carried, head, _base_of(change, host))]
    return ask(answers, proven, body, head, ledger.head(root), clean, held, offer)


def proven_at(resolved: reader.Config, items: list[str], root: str, no_item: bool,
              commit: str = "") -> tuple[list[reader.Block], proof.Proof]:
    carried, proven = proof_at(resolved, items, root, no_item, commit)
    return ledgers(resolved, root, carried, proven), proven


def proof_at(resolved: reader.Config, items: list[str], root: str, no_item: bool,
             commit: str = "") -> tuple[list[str], proof.Proof]:
    import local_checks  # noqa: PLC0415
    import proof  # noqa: PLC0415
    import test_plan  # noqa: PLC0415

    try:
        branch = local_checks.branch_of(root)
        carried = proof.items_of(resolved, root, branch, items, no_item)
    except proof.ProofError as error:
        raise QAError(str(error)) from error
    except (local_checks.Unreadable, test_plan.Unreadable) as error:
        raise Unreadable(str(error)) from error
    return carried, proof.read(resolved, root, branch, commit or ledger.head(root), carried)


def main(argv: list[str], *,
         host: Callable[[list[str], int], tuple[int, str]] | None = None) -> int:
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

    named: object = getattr(args, "item", None)
    listed: list[object] = named if isinstance(named, list) else []
    items = [one for one in listed if isinstance(one, str)]
    without: object = getattr(args, "no_item", False)
    item, root = _arg(args, "item") or "", os.path.abspath(_arg(args, "root") or ".")
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        if chosen == "render":
            answers, proven = proven_at(resolved, items, root, without is True)
            rendered = section(answers, proven)
            target = _arg(args, "into")
            if target is None:
                print(rendered)
                return 0
            written = into(_body(target), rendered)
            with open(target, "w", encoding="utf-8") as out:
                out.write(written)
            _print({"item": [plan.item for plan in proven.plans if plan.item], "into": target,
                    "section": SECTION, "summary": rendered.splitlines()[0]})
            return 0
        if chosen == "ask":
            verdict = asked(resolved, items, root, _body(_arg(args, "body") or ""),
                            _arg(args, "change") or "", _arg(args, "head") or "", host,
                            without is True)
            _print(verdict)
            return 0 if verdict["put"] else 1
        path = path_for(resolved, root, item)
        if chosen == "path":
            _print({"item": item, "path": path, "kept": os.path.exists(path)})
            return 0
        cap = passes_cap(resolved)
        if chosen in WRITES:
            # ⛔ One record per item for every tree of the repository: a second session on a
            # claimed item is refused rather than settling over the holder (§ 10 → The session
            # holding a claim).
            import holder  # noqa: PLC0415 -- the one reader of the holder record

            try:
                holder.guard_write(root, item, f"`qa.py {chosen}`")
            except holder.HolderError as error:
                raise QAError(str(error)) from error
        if chosen == "settle":
            _print(settle(path, item, _arg(args, "answer") or "", _arg(args, "record") or "",
                          _arg(args, "by") or "", _arg(args, "finding"), root))
            return 0
        if chosen == "at-cap":
            _print(answer_at_cap(path, item, root, _arg(args, "answer") or "", _arg(args, "by") or "", cap))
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
            _print(confirm(path, item, root, config, critic.load(_arg(args, "findings") or ""),
                           cap))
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
    import _product_documents_suite  # noqa: PLC0415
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
        listing = _Shim(resolved, {"environment": {"inherits": [
            "HOME", "CLAUDE_CODE_MESSAGING_TOKEN"]}})
        shell = handed(listing, {"HOME": "/h", "CLAUDE_CODE_MESSAGING_TOKEN": "t"})
        check_that("a harness-set token is withheld, even where § 14 lists it",
                   "CLAUDE_CODE_MESSAGING_TOKEN" not in shell and shell.get("HOME") == "/h",
                   str(shell))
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

        def owed_by(answer: reader.Block | None) -> proof.Proof:
            item = "70" if answer is None else reader.as_text(answer.get("item"))
            return proven_at(resolved, [item], repo, False)[1]

        def its_section(answer: reader.Block | None) -> str:
            return section([] if answer is None else [answer], owed_by(answer))

        def put(answer: reader.Block | None, body: str, at: str, tree_at: str, clean: bool,
                held: list[str] | None = None, offer: bool = False) -> reader.Block:
            return ask([] if answer is None else [answer], owed_by(answer), body, at, tree_at,
                       clean, held, offer)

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
        unjudged = put(answer, into("## Summary\n\nx\n", its_section(answer)), ledger.head(repo),
                       ledger.head(repo), True)
        check_that("fresh readings no QA critic's pass judged withdraw the ask",
                   unjudged["put"] is False
                   and "no QA critic's pass is recorded" in str(unjudged["withdrawn"]),
                   str(unjudged))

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

        # § 49 reads the agent and the digest a pass carries.
        written: reader.Block = {"format": critic.FORMAT, "use": "qa", "head": head,
                                 "findings": []}
        critic.save(findings, {**written, "agent": "agent-7"})
        named_pass = confirm(path, "7", repo, config, critic.load(findings))
        check_that("a pass whose findings name the critic's agent carries it, and the digest of "
                   "what the critic wrote", named_pass.get("agent") == "agent-7"
                   and named_pass.get("claims") == critic.claims_digest(written), str(named_pass))
        kept_bundle = load(path, "7")
        kept_pass = reader.as_block(kept_bundle.get("confirmed"))
        for shape, mutated, wanted in (
            ("an agent that is no agent id", {**kept_pass, "agent": "../x"}, "agent id"),
            ("an agent with no digest beside it",
             {key: value for key, value in kept_pass.items() if key != "claims"}, "claims"),
            ("a digest with no agent beside it",
             {key: value for key, value in kept_pass.items() if key != "agent"}, "no `agent`"),
        ):
            planted_pass: reader.Block = {**kept_bundle, "confirmed": mutated}
            ok, detail = refused(lambda: validate(planted_pass), wanted)
            check_that(f"a pass carrying {shape} is refused", ok, detail)

        print("dormant and answered findings, and the pass cap")
        ledger_nine = ledger.path_for(resolved, repo, "9")
        ledger.init(ledger_nine, "9", ["the menu lists the account"])
        path_nine = path_for(resolved, repo, "9")
        record_nine = "the approach record on item 9"
        ok, detail = refused(lambda: settle(path_nine, "9", "server-rendered", record_nine,
                                            "the implementing role"), "names the route")
        check_that("an answer the route gave itself is not kept as settled", ok, detail)
        kept_answer = settle(path_nine, "9", "the countdown is rendered on the server",
                             record_nine, "the person")
        check_that("`settle` keeps the person's answer as s1, with who gave it",
                   kept_answer.get("id") == "s1" and kept_answer.get("by") == "the person",
                   str(kept_answer))
        take(path_nine, resolved, "9", "c1", repo, "printf 'executed 1\\n'")
        ok, detail = refused(lambda: settle(path_nine, "9", "a later answer", record_nine,
                                            "the person"), "already holds readings")
        check_that("⛔ an answer kept once a reading is taken is refused, since it could be "
                   "written to meet a finding", ok, detail)
        probe: reader.Block = {"command": "true", "expect_exit": 0}
        dormant_one: reader.Block = {"id": "f2", "claim": "the reading's pattern is greedy",
                                     "where": "c1", "firing": False,
                                     "dormancy": "no page carries a second match", "probe": probe}
        answered_one: reader.Block = {"id": "f3", "claim": "the countdown is rendered on the server",
                                      "where": "c1", "firing": True, "answered": "s1",
                                      "probe": probe}

        def firing_one(seen: int) -> reader.Block:
            """A firing finding as the critic's pass number `seen` words it, so each pass differs."""
            return {"id": "f1", "claim": f"the menu check reads the whole page ({seen})",
                    "where": "c1", "firing": True, "probe": probe}

        def qa_pass(*entries: reader.Block) -> reader.Block:
            critic.save(findings, {"format": critic.FORMAT, "use": "qa", "head": head,
                                   "findings": [*entries]})
            return critic.reproduce(critic.load(findings), repo)

        stray = {**answered_one, "answered": "s2"}
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, qa_pass(stray)),
                             "does not keep")
        check_that("a finding naming a settled answer the bundle does not keep is refused", ok,
                   detail)
        nine_ledger = ledger.load(ledger_nine, "9")
        settled_read = read(load(path_nine, "9"), nine_ledger, now)
        check_that("`read` hands the settled answers over, so every QA critic's brief carries them",
                   [entry.get("id") for entry in reader.as_blocks(settled_read.get("settled"))]
                   == ["s1"], str(settled_read.get("settled")))
        first_pass = qa_pass(firing_one(1), dormant_one)
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, first_pass), "['f1']")
        check_that("⛔ beside a dormant finding, a firing one still refuses, and only it is named",
                   ok and "f2" not in detail, detail)
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, first_pass),
                             "already counted")
        check_that("the same pass handed over again is refused and not counted a second time",
                   ok and at_cap(load(path_nine, "9"), head)[0] == 1, detail)
        ok, detail = refused(lambda: answer_at_cap(path_nine, "9", repo, KEEP, "the person"),
                             "below the cap")
        check_that("an answer at the cap before the cap is reached is refused", ok, detail)
        nine_pass = confirm(path_nine, "9", repo, config, qa_pass(dormant_one, answered_one))
        check_that("a pass whose every counted finding is dormant or answered confirms",
                   reader.as_blocks(nine_pass.get("dormant")) == [
                       {"id": "f2", "claim": dormant_one["claim"],
                        "dormancy": dormant_one["dormancy"]}]
                   and reader.as_blocks(nine_pass.get("answered")) == [
                       {"id": "f3", "claim": answered_one["claim"], "settled": "s1",
                        "record": record_nine}], str(nine_pass))
        nine_now = current(resolved, repo, "9")
        nine_section = its_section(nine_now)
        check_that("the Evidence section names the dormant finding and the answered one, with "
                   "the record it contradicts",
                   "dormant finding f2" in nine_section and "answered finding f3" in nine_section
                   and record_nine in nine_section, nine_section)
        nine_ask = put(nine_now, into("## Summary\n\nx\n", nine_section), head, head, True)
        check_that("the merge ask carries each kept finding under `disclosed`",
                   nine_ask["put"] is True and len(reader.as_list(nine_ask["disclosed"])) == 2,
                   str(nine_ask))
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config,
                                             qa_pass(firing_one(2))), "refused pass 2 of 3")
        check_that("a refused pass names its count against the cap", ok, detail)
        third_pass = qa_pass(firing_one(3))
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, third_pass),
                             "stop and ask the person")
        check_that("the pass that reaches the cap says to stop and ask the person", ok, detail)
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, qa_pass()),
                             "the cap is 3")
        check_that("⛔ past the cap, a pass is refused before it is judged", ok, detail)
        ok, detail = refused(lambda: answer_at_cap(path_nine, "9", repo, CARRY,
                                                   "the implementing role"), "names the route")
        check_that("an answer at the cap the route gave itself is refused", ok, detail)
        answer_at_cap(path_nine, "9", repo, KEEP, "the person")
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config,
                                             qa_pass(firing_one(4))), "refused pass 1 of 3")
        check_that("the person's keep opens as many passes again as the cap", ok, detail)
        for seen in (5, 6):
            refused(lambda: confirm(path_nine, "9", repo, config, qa_pass(firing_one(seen))), "")
        shown = qa_pass(firing_one(6))
        answer_at_cap(path_nine, "9", repo, CARRY, "the person")
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config,
                                             qa_pass(firing_one(7))), "stop and ask the person")
        check_that("⛔ the person's carry confirms no pass but the one they were shown", ok, detail)
        carried_pass = confirm(path_nine, "9", repo, config, shown)
        check_that("the person's carry confirms the pass they were shown, its firing findings "
                   "kept as carried",
                   reader.as_blocks(carried_pass.get("carried")) == [
                       {"id": "f1", "claim": firing_one(6)["claim"]}]
                   and carried_pass.get("carried_by") == "the person", str(carried_pass))
        carried_section = its_section(current(resolved, repo, "9"))
        check_that("the Evidence section names a carried finding and who carried it",
                   "open finding f1 carried to the merge ask by the person" in carried_section,
                   carried_section)
        print("a person's answer given after the first edit, against a finding a pass counted")
        ledger.init(ledger.path_for(resolved, repo, "10"), "10", ["the tag group shows its tags"])
        path_ten = path_for(resolved, repo, "10")
        record_ten = "the person's reply in the review of item 10"
        take(path_ten, resolved, "10", "c1", repo, "printf 'executed 1\\n'")
        ok, detail = refused(lambda: settle(path_ten, "10", "the design's six tags prevail",
                                            record_ten, "the person", "f1", repo),
                             "no QA critic's pass refused")
        check_that("⛔ an answer against a finding no refused pass counted is refused", ok, detail)
        shown_ten = qa_pass(firing_one(10))
        ok, detail = refused(lambda: confirm(path_ten, "10", repo, config, shown_ten), "['f1']")
        check_that("the pass the person is shown refuses on its firing finding", ok, detail)
        ok, detail = refused(lambda: settle(path_ten, "10", "the design prevails", record_ten,
                                            "the person", "f9", repo), "'f9'")
        check_that("an answer against a finding the refused pass did not count is refused", ok,
                   detail)
        ok, detail = refused(lambda: settle(path_ten, "10", "the design prevails", record_ten,
                                            "the reviewing role", "f1", repo), "names the route")
        check_that("⛔ an answer against a finding that the route gave itself is refused", ok,
                   detail)
        ten_answer = settle(path_ten, "10", "the design's six tags prevail", record_ten,
                            "the person", "f1", repo)
        check_that("`settle --finding` keeps the answer bound to the finding, the head and the "
                   "pass the person was shown",
                   ten_answer.get("finding") == "f1" and ten_answer.get("head") == head
                   and ten_answer.get("pass") == critic.claims_digest(shown_ten),
                   str(ten_answer))
        later_ten = qa_pass(firing_one(11))
        ok, detail = refused(lambda: confirm(path_ten, "10", repo, config, later_ten),
                             "refused pass 2 of 3")
        check_that("⛔ the answer clears no other pass at its head", ok, detail)
        ok, detail = refused(lambda: confirm(path_ten, "10", repo, config, shown_ten),
                             "already counted")
        check_that("⛔ once a later pass refused, the answer no longer clears the pass it was "
                   "given against, which is no longer the one the person is shown", ok, detail)
        settle(path_ten, "10", "the design's six tags prevail", record_ten, "the person", "f1",
               repo)
        ten_pass = confirm(path_ten, "10", repo, config, later_ten)
        check_that("the pass the person was shown last confirms, its finding kept as answered",
                   reader.as_blocks(ten_pass.get("answered")) == [
                       {"id": "f1", "claim": firing_one(11)["claim"], "settled": "s2",
                        "record": record_ten}] and "carried" not in ten_pass, str(ten_pass))
        check_that("confirming over the answered pass records no further refused pass",
                   at_cap(load(path_ten, "10"), head)[0] == 2, str(load(path_ten, "10")))
        ten_section = its_section(current(resolved, repo, "10"))
        check_that("the Evidence section names the answered finding with the record it was given "
                   "in", "answered finding f1" in ten_section and record_ten in ten_section,
                   ten_section)
        ledger.init(ledger.path_for(resolved, repo, "11"), "11", ["the tag group shows its tags"])
        path_eleven = path_for(resolved, repo, "11")
        take(path_eleven, resolved, "11", "c1", repo, "printf 'executed 1\\n'")
        for seen in (12, 13, 14):
            refused(lambda: confirm(path_eleven, "11", repo, config, qa_pass(firing_one(seen))), "")
        capped = qa_pass(firing_one(14))
        settle(path_eleven, "11", "the design prevails", "the review", "the person", "f1", repo)
        ok, detail = refused(lambda: confirm(path_eleven, "11", repo, config,
                                             qa_pass(firing_one(15))), "the cap is 3")
        check_that("⛔ past the cap, another pass counting the same finding is still refused", ok,
                   detail)
        ok, detail = refused(lambda: confirm(path_eleven, "11", repo, config,
                                             qa_pass({**answered_one, "answered": "s9"})),
                             "the cap is 3")
        check_that("⛔ past the cap, a pass is refused before its findings are judged", ok, detail)
        eleven_pass = confirm(path_eleven, "11", repo, config, capped)
        check_that("at the cap, the pass the person answered every firing finding of confirms",
                   [reader.as_block(held).get("id") for held in
                    reader.as_list(eleven_pass.get("answered"))] == ["f1"], str(eleven_pass))
        cli_refused = _quiet(lambda: main(["--skills-root", project, "settle", "--item", "11",
                                           "--root", repo, "--answer", "a", "--record", "b",
                                           "--by", "the person", "--finding", "f9"]))
        cli_kept = _quiet(lambda: main(["--skills-root", project, "settle", "--item", "11",
                                        "--root", repo, "--answer", "a", "--record", "b",
                                        "--by", "the person", "--finding", "f1"]))
        cli_settled = reader.as_blocks(load(path_eleven, "11").get("settled"))
        check_that("`settle --finding` runs from the command line: a finding the shown pass "
                   "counted is kept bound to it, and one it did not count is refused",
                   cli_refused == 1 and cli_kept == 0 and len(cli_settled) == 2
                   and cli_settled[-1].get("finding") == "f1"
                   and cli_settled[-1].get("pass") == critic.claims_digest(capped),
                   str(cli_settled))
        eleven_bundle = load(path_eleven, "11")
        eleven_answer = reader.as_blocks(eleven_bundle.get("settled"))[0]
        for shape, bad, wanted in (
            ("an answer bound to a finding with no pass digest",
             {key: value for key, value in eleven_answer.items() if key != "pass"}, "only"),
            ("an answer bound to a head that is no commit", {**eleven_answer, "head": "HEAD"},
             "`head`"),
        ):
            planted_eleven: reader.Block = {**eleven_bundle, "settled": [bad]}
            ok, detail = refused(lambda: validate(planted_eleven), wanted)
            check_that(f"a bundle carrying {shape} is refused", ok, detail)
        check_that("`qa_passes` is read from the configuration, its default where none is stated",
                   passes_cap(_Shim(resolved, {"qa_passes": 2})) == 2
                   and passes_cap(_Shim(resolved, {})) == DEFAULT_PASSES, "")
        check_that("`settle` and `at-cap` run from the command line, each refusing the route",
                   _quiet(lambda: main(["--skills-root", project, "settle", "--item", "9",
                                        "--root", repo, "--answer", "a", "--record", "b",
                                        "--by", "the person"])) == 1
                   and _quiet(lambda: main(["--skills-root", project, "at-cap", "--item", "9",
                                            "--root", repo, "--answer", KEEP,
                                            "--by", "the agent"])) == 1, "")
        nine_bundle = load(path_nine, "9")
        nine_confirmed = reader.as_block(nine_bundle.get("confirmed"))
        nine_shapes: list[tuple[str, reader.Block, str]] = [
            ("a dormant finding with no dormancy",
             {"confirmed": {**nine_confirmed, "dormant": [{"id": "f2", "claim": "c"}]}}, "dormancy"),
            ("carried findings with nobody who carried them",
             {"confirmed": {key: value for key, value in nine_confirmed.items()
                            if key != "carried_by"}}, "carry"),
            ("an answer at the cap that is neither keep nor carry",
             {"passes": [{"head": head, "answer": "maybe", "findings": "0" * 64, "by": "p",
                          "taken": "t"}]}, "maybe"),
            ("a refused pass naming no digest of what the critic wrote",
             {"passes": [{"head": head, "counted": ["f1"], "taken": "t"}]}, "`findings`"),
            ("a settled answer whose id is not s1, s2, ...",
             {"settled": [{"id": "x", "answer": "a", "record": "r", "by": "p", "taken": "t"}]},
             "'x'"),
            ("a settled answer naming nobody who gave it",
             {"settled": [{"id": "s1", "answer": "a", "record": "r", "taken": "t"}]}, "`by`"),
        ]
        for shape, edit, wanted in nine_shapes:
            planted_nine: reader.Block = {**nine_bundle, **edit}
            ok, detail = refused(lambda: validate(planted_nine), wanted)
            check_that(f"a bundle carrying {shape} is refused", ok, detail)

        print("the body's section, rendered from the ledger")
        holding = current(resolved, repo, "7")
        rendered = its_section(holding)
        rows = [line for line in rendered.splitlines() if line.startswith("| c")]
        check_that("the section has one row per ledger criterion, in the ledger's order",
                   [row.split(":", 1)[0] for row in rows] == ["| c1", "| c2", "| c3"], rendered)
        check_that("each row carries the ledger's wording and the bundle's reading",
                   "the page lists every order" in rows[0] and f"| {PASSING} |" in rows[0]
                   and "no customer channel exists outside production" in rows[2], rendered)
        check_that("each row is five cells, a pipe inside a cell escaped",
                   all(len(re.split(r"(?<!\\)\|", row)) == 7 for row in rows)
                   and _cell("a | b\nc") == "a \\| b c", rendered)
        check_that("the section names the head it was read at and that the bundle holds",
                   head in rendered.splitlines()[0] and "The bundle holds." in rendered, rendered)
        draft = "## Summary\n\nWhat changed.\n\n## Open items\n\nNone.\n"
        body = into(draft, rendered)
        check_that("the section is written before the open-items section",
                   body.index(f"## {SECTION}") < body.index("## Open items")
                   and body.startswith("## Summary"), body)
        check_that("writing it again over the same state changes nothing",
                   into(body, rendered) == body, into(body, rendered))
        verdict = put(holding, body, head, head, True)
        check_that("a body carrying the section as rendered at the head puts the ask",
                   verdict["put"] is True, str(verdict))
        edited = body.replace(f"| {PASSING} |", f"| {PASSING} (checked by hand) |", 1)
        verdict = put(holding, edited, head, head, True)
        check_that("a section edited by hand withdraws the ask",
                   verdict["put"] is False and "written by hand" in str(verdict["withdrawn"]),
                   str(verdict))
        verdict = put(holding, draft, head, head, True)
        check_that("a body with no section withdraws the ask",
                   verdict["put"] is False and "no `Evidence` section" in str(verdict["withdrawn"]),
                   str(verdict))
        doubled = body + f"\n## {SECTION}\n\n{rendered}\n"
        check_that("a body stating the section twice withdraws the ask",
                   put(holding, doubled, head, head, True)["put"] is False, "put")
        ok, detail = refused(lambda: into(doubled, rendered), "2 times")
        check_that("a body stating the section twice is not written into", ok, detail)
        verdict = put(holding, body, "1" * 40, head, True)
        check_that("a change whose head is not the tree's withdraws the ask",
                   verdict["put"] is False and "not read at the head" in str(verdict["withdrawn"]),
                   str(verdict))
        ok, detail = refused(lambda: put(holding, body, head[:12], head, True), "whole commit")
        check_that("an abbreviated head is refused", ok, detail)
        verdict = put(holding, body, head, head, False)
        check_that("a tree carrying changes beyond its head withdraws the ask",
                   verdict["put"] is False and "beyond its head" in str(verdict["withdrawn"]),
                   str(verdict))
        annotated = body.replace("## Open items",
                                 "### c1\n\npassing, checked by hand\n\n## Open items", 1)
        verdict = put(holding, annotated, head, head, True)
        check_that("text written by hand under a subheading inside the section withdraws the ask",
                   verdict["put"] is False and "written by hand" in str(verdict["withdrawn"]),
                   str(verdict))
        check_that("rendering into such a body replaces the subheading with the section",
                   into(annotated, rendered) == body, into(annotated, rendered))
        check_that("a backslash before a pipe in a cell is escaped too, so the cell stays one",
                   _cell("a \\| b") == "a \\\\\\| b"
                   and len(re.split(r"(?<!\\)(?:\\\\)*\|", f"| {_cell('a \\| b')} |")) == 3,
                   _cell("a \\| b"))
        lone = ledger.load(ledger_path, "7")
        copied: object = json.loads(json.dumps(load(path, "7")))
        planted_bundle = reader.as_block(reader.as_value(copied))
        planted_bundle["criteria"] = [*reader.as_blocks(planted_bundle.get("criteria")),
                                      {"id": "c9", "reason": "x"}]
        ok, detail = malformed(lambda: latest(planted_bundle, lone), "c9")
        check_that("a bundle criterion the ledger does not hold is refused by the one derivation",
                   ok, detail)
        bare = into(draft, its_section(None))
        verdict = put(None, bare, head, head, True)
        check_that("an item keeping no ledger renders what its change owes, and the ask is put over it",
                   "No test plan is kept for issue 70" in its_section(None) and verdict["put"] is True
                   and verdict["ledger"] is False, str(verdict))
        body_file = os.path.join(where, "body.md")
        with open(body_file, "w", encoding="utf-8") as out:
            out.write(draft)
        check_that("`render --into` writes the section into the body file",
                   _quiet(lambda: main(["--skills-root", project, "render", "--item", "7",
                                        "--root", repo, "--into", body_file])) == 0
                   and _body(body_file) == body, _body(body_file))
        import enforce  # noqa: E402 -- the guard's reading `ask` holds the change to
        import try_it  # noqa: E402 -- § 53's run marker

        a_change = "an-owner/a-repository#7"

        def on_host(at: str, comments: list[str] | None = None,
                    code: int = 0) -> Callable[[list[str], int], tuple[int, str]]:
            return enforce._a_host(comments=comments, head=at, code=code)  # noqa: SLF001

        def asked(at: str, host: Callable[[list[str], int], tuple[int, str]] | None = None,
                  *, change: str | None = a_change) -> int:
            argv = ["--skills-root", project, "ask", "--item", "7", "--root", repo,
                    "--body", body_file, "--head", at]
            if change is not None:
                argv += ["--change", change]
            try:
                return _quiet(lambda: main(argv, host=host or on_host(at)))
            except SystemExit as stopped:
                return stopped.code if isinstance(stopped.code, int) else 2

        check_that("⛔ `ask` exits 1 where nobody read the documents that describe the product (§ 62)",
                   asked(head) == 1, "")
        for each in ("7", "70"):
            _product_documents_suite.plant(reader.load(project), repo, each)
        check_that("`ask` exits 0 where the ask may be put", asked(head) == 0, "")
        shapes: tuple[tuple[str, str | None], ...] = (
            ("no review of the documents is kept", None),
            ("a finding of that review is open", "open"))
        for label, reviewed in shapes:
            _product_documents_suite.plant(reader.load(project), repo, "7", review=reviewed)
            check_that(f"⛔ `ask` exits 1 where {label}", asked(head) == 1, "")
        _product_documents_suite.plant(reader.load(project), repo, "7")
        check_that("⛔ `ask` with no `--change` is refused at the command line, exit 2",
                   asked(head, change=None) == 2, "")
        check_that("⛔ `ask` exits 2 where the host does not answer, never 0",
                   asked(head, on_host(head, code=1)) == 2, "")
        check_that("⛔ `ask` exits 1 where the change's head on the host has moved",
                   asked(head, on_host("b" * 40)) == 1, "")

        print("the done checks the ask is held to (§ 7, issue 801)")
        checked = "human_verification"
        project_done = enforce._a_config([])  # noqa: SLF001 -- the guard's own stand-in
        project_done.data["done"] = [{"check": checked, "answered_by": "human", "stop": "x"},
                                     {"check": "merged", "answered_by": "procedure", "stop": "x"}]
        answered = enforce.record_body(checked, "it works", "a-person", "x", head,
                                       enforce.APPROVED)
        withheld, as_offer = done_held(project_done, a_change, head, on_host(head))
        check_that("an unanswered `human_verification` withdraws nothing: the ask is put as the "
                   "merge offer (issue 873)", withheld == [] and as_offer, f"{withheld}")
        verdict = put(None, into(draft, its_section(None)), head, head, True, withheld, as_offer)
        check_that("and `ask` says so, naming the command that composes it",
                   verdict["put"] is True and verdict["offer"] is True
                   and "merge_offer.py compose" in str(verdict["put_as"]), str(verdict))
        verdict = put(None, into(draft, its_section(None)), head, head, True)
        check_that("where no check waits it is the plain ask", verdict["offer"] is False
                   and verdict["put_as"] == "the merge ask", str(verdict))
        failed = enforce.record_body(checked, "it fails", "a-person", "x", head, "declined")
        withheld, as_offer = done_held(project_done, a_change, head, on_host(head, [failed]))
        check_that("⛔ one a person declined at this head withdraws the ask, naming the check",
                   len(withheld) == 1 and f"`{checked}`" in withheld[0] and not as_offer,
                   f"{withheld}")
        verdict = put(None, into(draft, its_section(None)), head, head, True, withheld)
        check_that("and the reason stands among the ask's withdrawals",
                   verdict["put"] is False and withheld[0] in reader.as_texts(verdict["withdrawn"]),
                   str(verdict))
        project_done.data["try_it"] = {"target": "a-local-stack"}
        withheld, _ = done_held(project_done, a_change, head, on_host(head, [answered]))
        check_that("⛔ with a target set, the answer alone withdraws it for the missing run, "
                   "naming `try_it.py start`",
                   len(withheld) == 1 and "no try-it run" in withheld[0]
                   and "try_it.py start" in withheld[0], f"{withheld}")
        run = try_it.RUN_MARKER.format(head=head) + "\n### Try-it run"
        check_that("the run at the head and the answer: nothing withdraws it",
                   done_held(project_done, a_change, head, on_host(head, [run, answered]))
                   == ([], False))
        unread_ok, unread_detail = False, "held"
        try:
            done_held(project_done, a_change, head, on_host(head, code=1))
        except Unreadable as error:
            unread_ok, unread_detail = "could not be read on the host" in str(error), str(error)
        check_that("⛔ a host that does not answer is unreadable, never no reason", unread_ok,
                   unread_detail)
        print("the newest run of a body-reading gate the ask is held to (§ 7, issue 839)")

        def gate_project(types: str) -> str:
            # A project of its own, so the suite's configuration and its digest stay as they are.
            beside = os.path.join(where, f"gated-{len(types)}")
            os.makedirs(beside, exist_ok=True)
            made = ledger._scratch_project(beside, repo,  # noqa: SLF001
                                           os.path.join(beside, "store"))
            gated_yaml = os.path.join(made, ".claude", "mjolnir.yaml")
            with open(gated_yaml, encoding="utf-8") as handle:
                text = handle.read()
            with open(gated_yaml, "w", encoding="utf-8") as handle:
                handle.write(text.replace(
                    'repo: "OWNER/REPO"', 'repo: "an-owner/a-repository"', 1).replace(
                    "  checks: []",
                    '  checks:\n    - workflow: "A body-reading workflow"\n'
                    f'      triggers: ["pull_request({types}) -> *"]', 1))
            return made

        gate_body = os.path.join(where, "gate-body.md")
        with open(gate_body, "w", encoding="utf-8") as out:
            out.write(into(draft, its_section(None)))

        def a_gate_run(ident: int, status: str, conclusion: str, started: str) -> reader.Block:
            return {"databaseId": ident, "status": status, "conclusion": conclusion,
                    "createdAt": started, "startedAt": started, "event": "pull_request",
                    "url": f"https://a-host/runs/{ident}"}

        early_green = a_gate_run(21, "completed", "success", "2026-01-01T00:00:10Z")
        gate_shapes: dict[str, list[reader.Value]] = {
            "queued": [early_green, a_gate_run(22, "queued", "", "2026-01-01T00:05:00Z")],
            "green": [early_green, a_gate_run(22, "completed", "success",
                                              "2026-01-01T00:05:00Z")],
            "red": [early_green, a_gate_run(22, "completed", "failure",
                                            "2026-01-01T00:05:00Z")],
            "stale": [early_green],
        }

        def gate_asked(made: str, shape: str, code: int = 0) -> tuple[int, str]:
            host = enforce._a_host(head=head, gate=gate_shapes[shape],  # noqa: SLF001
                                   edited="2026-01-01T00:04:00Z", gate_code=code)
            # Item 70 keeps no ledger: the store is the clone's (§ 11), so a configuration of
            # its own no longer hides item 7's.
            argv = ["--skills-root", made, "ask", "--item", "70", "--root", repo,
                    "--body", gate_body, "--head", head, "--change", a_change]
            printed = io.StringIO()
            # This project's change is the stand-in host's alone, with no commit of it in the
            # clone, so § 38's reading of a rules file's split is stood in for: `rules_files.py`
            # and `enforce.py` hold it over real commits.
            read_split = rules_files.landing_reason

            def no_split(_root: str, _base: str, _head: str, _config: reader.Config) -> list[str]:
                return []

            setattr(rules_files, "landing_reason", no_split)
            try:
                with contextlib.redirect_stdout(printed), \
                        contextlib.redirect_stderr(io.StringIO()):
                    try:
                        exited = main(argv, host=host)
                    except SystemExit as stopped:
                        exited = stopped.code if isinstance(stopped.code, int) else 2
            finally:
                setattr(rules_files, "landing_reason", read_split)
            return exited, printed.getvalue()

        edited_gate = gate_project("opened, edited, synchronize")
        exited, printed = gate_asked(edited_gate, "queued")
        check_that("⛔ PR 831's shape: the newer gate run queued, `ask` exits 1 printing the "
                   "workflow, the queued run and settle's wait",
                   exited == 1 and "A body-reading workflow" in printed
                   and "run 22" in printed and "--invoke settle" in printed
                   and "--argument wait" in printed, f"{exited} {printed[:300]}")
        exited, printed = gate_asked(edited_gate, "green")
        check_that("the newer gate run concluded green: `ask` exits 0", exited == 0,
                   f"{exited} {printed[:300]}")
        exited, printed = gate_asked(edited_gate, "red")
        check_that("⛔ the newer gate run concluded red: exit 1, the earlier green not counted",
                   exited == 1 and "run 21" in printed and "not counted" in printed,
                   f"{exited} {printed[:300]}")
        exited, printed = gate_asked(edited_gate, "stale")
        check_that("⛔ the newest green started before the last body edit: exit 1, naming "
                   "run 21 to re-run",
                   exited == 1 and "--invoke rerun" in printed and "--argument 21" in printed,
                   f"{exited} {printed[:300]}")
        check_that("⛔ a gate listing the host does not answer: exit 2",
                   gate_asked(edited_gate, "queued", code=1)[0] == 2, "")
        unedited_gate = gate_project("opened, synchronize")
        for shape in ("queued", "red", "stale"):
            check_that(f"a workflow whose triggers do not name `edited` withdraws nothing "
                       f"({shape}): exit 0", gate_asked(unedited_gate, shape)[0] == 0, "")
        dirt = os.path.join(repo, "dirt.txt")
        with open(dirt, "w", encoding="utf-8") as out:
            out.write("not committed\n")
        try:
            check_that("`ask` exits 1 where the tree carries a file beyond its head",
                       asked(head) == 1, "")
        finally:
            os.remove(dirt)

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
        moved_head = ledger.head(repo)
        verdict = put(answer, body, moved_head, moved_head, True)
        check_that("a bundle that predates the head withdraws the ask, naming each stale reading",
                   verdict["put"] is False
                   and "criterion c1's reading is stale" in str(verdict["withdrawn"])
                   and "QA critic's pass was taken before" in str(verdict["withdrawn"]),
                   str(verdict))
        verdict = put(answer, into(body, its_section(answer)), moved_head, moved_head, True)
        check_that("rendering the section again at the new head does not put the ask",
                   verdict["put"] is False and verdict["withdrawn"] != [], str(verdict))
        check_that("`ask` exits 1 where the bundle predates the head",
                   asked(moved_head) == 1, "")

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

        def newest(bundle: reader.Block, ident: str) -> reader.Block:
            for entry in reader.as_blocks(bundle.get("criteria")):
                if entry.get("id") == ident:
                    return reader.as_blocks(entry.get("readings"))[-1]
            raise AssertionError(ident)

        def no_count(bundle: reader.Block) -> None:
            newest(bundle, "c1")["executed"] = None

        def zero_count(bundle: reader.Block) -> None:
            newest(bundle, "c1")["executed"] = 0

        def passing_over_red(bundle: reader.Block) -> None:
            newest(bundle, "c1")["status"] = 1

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
            reader.as_block(newest(bundle, "c1")["environment"])["kind"] = "production"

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

    print("\nWhat a change's tests have shown, and the section that shows it (proof.py):")
    import _proof_suite  # noqa: PLC0415

    failures += _proof_suite.self_test()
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
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
