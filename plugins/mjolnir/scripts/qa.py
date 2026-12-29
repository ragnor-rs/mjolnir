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
                                  [--artifact P] [--timeout S] [--self-contained]
                                  [--input PATH]... [--key KEY]... [--root R]
                                                   run one reading in R and keep its evidence, or
                                                   read it off the ledger's run of that command here
    qa.py [--skills-root S] uncover --item N --criterion ID --reason TEXT [--root R]
                                                   stand a criterion no reading can establish
    qa.py [--skills-root S] settle --item N --answer TEXT --record WHERE --by WHO
                                  [--finding ID] [--root R]
                                                   keep an answer the person gave before the
                                                   first edit, or against a finding a refused
                                                   pass counted or a dormant one the confirmed
                                                   pass keeps, handed to every QA critic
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

Exit status: 0 the answer was produced (for `read`: every criterion passing on
a reading that holds at this state of the tree or uncovered with a reason, under a QA
critic's pass that covers each; for `take`: the reading passed; for `ask`:
the ask may be put), 1 a request was refused, `read` or `take` found a
criterion open, or `ask` withdrew the ask, 2 the configuration, the tree, the
ledger, the bundle, a body or a findings file could not be read, the bundle
on disk does not hold to the format, or `ask` could not read the change on the
host.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
from typing import TYPE_CHECKING, Callable, NamedTuple, Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_body_sections as body_grammar  # noqa: E402 -- § 20's reading of a body, never a second
import config as reader  # noqa: E402 -- the one reader, never a second parser
import choices  # noqa: E402
import critic  # noqa: E402
import _merge_record as merge_record  # noqa: E402
import ledger  # noqa: E402 -- § 44's binding and criteria, never a second copy
import ties  # noqa: E402
from _evidence_inputs import INPUTS_FORM, extended, malformed  # noqa: E402
import _qa_dormant as dormancy  # noqa: E402
from _test_results import (  # noqa: E402
    CITATION, ENVIRONMENT_KEYS, FAILING, LOCAL as LOCAL, PASSING, QAError as QAError, Reads,
    _cell, _code, counts as counts, handed, passes, refuse_live,
)
import _host_reads as host_reads  # noqa: E402
import _done_checks as done_checks  # noqa: E402

if TYPE_CHECKING:
    import proof

FORMAT = 1
SUBDIR = "qa"

READING_STATES = (PASSING, FAILING)
# What `read` says of a criterion. ⛔ Only the first two let the bundle hold.
UNCOVERED, OPEN, STALE = "uncovered", "open", "stale"
# The section a change's body carries, rendered from the ledger and the bundle.
# ⛔ Procedure's heading, as the open-items section's is: no key states it.
SECTION = "Evidence"
OPEN_ITEMS = "open items"
NONE = "—"

FORM: reader.Block = {
    "format": f"JSON, one file per item, `format: {FORMAT}`, kept beside the item's ledger",
    "fields": {
        "format": FORMAT,
        "item": "the item, by identifier; a bundle read for another item is refused",
        "criteria": "one entry per criterion the bundle has evidence or a reason for, by the "
                    "ledger's id",
        "confirmed": "{findings, bundle, head, worktree, config, taken, agent, claims, wrote, "
                     "seen, dormant, answered, carried, carried_by, fixed, read_at, touched}: the "
                     "QA critic's pass that counted no firing "
                     "finding, written by `confirm`, with a digest of the readings it judged and, "
                     "where its findings name the critic's agent, that agent and a digest of what "
                     "the critic itself wrote; `dormant` {id, claim, dormancy}, `answered` {id, "
                     "claim, settled, record} and `carried` {id, claim} are the reproduced findings "
                     "it kept rather than refused on, `carried_by` the person who answered carry; "
                     "`wrote` that same digest with or without an agent, `seen` how many `passes` "
                     "there were; where the pass stands past the commit the critic read, `read_at` "
                     "is that commit, `touched` the paths changed since and `fixed` {id, claim} "
                     "the dormant findings that no longer reproduce; "
                     "`judged` [{id, digest}] is each criterion it judged with a digest of that "
                     "reading or reason, and `earlier` each earlier pass that still covers a "
                     "criterion this one did not judge; the bundle is confirmed while every "
                     "criterion is covered by one of them, and a reading taken or a criterion "
                     "uncovered since is not",
        "settled": "[{id, answer, record, by, taken, finding?, head?, pass?}]: the person's "
                   "answers, s1, s2, ..., written by `settle` and handed to every QA critic by "
                   "`read`; one given before the first edit is kept before any reading is taken, "
                   "and one given against a finding the last refused pass counted, or a dormant "
                   "one the confirmed pass keeps, carries that finding, the head and that pass's "
                   "digest, and clears that finding on that pass alone",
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
        "inputs": {"optional": "what the run read, as the ledger's evidence keeps it (§ 44)",
                   **INPUTS_FORM},
        "run_by": "`ledger` where the ledger's evidence is this same run, whichever of the two "
                  "ran it; such a reading is stale once the ledger's passing evidence is of "
                  "another command or is gone",
    },
    "readings": {
        PASSING: "the latest reading passed, at the tree's state now or at an earlier commit since "
                 "which none of its inputs changed; the latter carries `held_from`",
        FAILING: "the latest reading is at the tree's state now, and failed",
        STALE: "the latest reading was taken at another state, and an input changed, its inputs "
               "are not known or it failed: refused",
        OPEN: "no reading was taken",
        UNCOVERED: "no reading can establish it, with the written reason",
    },
}

BUNDLE_KEYS = {"format", "item", "criteria", "confirmed", "settled", "passes"}
CRITERION_KEYS = {"id", "reason", "readings"}
READING_KEYS = {"text", *ledger.BOUND, "environment", "command", "status", "executed",
                "skipped", "report", "output", "artifact", "state", "taken", "inputs", "run_by"}
SKIP_KEYS = {"count", "wanted"}
ARTIFACT_KEYS = {"path", "digest"}
CONFIRMED_KEYS = {"findings", "bundle", *ledger.BOUND, "taken", "agent", "claims", "dormant",
                  "answered", "carried", "carried_by", "judged", "earlier", "wrote", "seen", "fixed",
                  "read_at", "touched"}
JUDGED_KEYS = {"id", "digest"}
BY_LEDGER = "ledger"
# What a confirmation keeps of each reproduced finding it did not refuse on, per kind.
KEPT_KEYS = {"dormant": ("id", "claim", "dormancy"), "answered": ("id", "claim", "settled", "record"),
             "carried": ("id", "claim"), "fixed": ("id", "claim")}
STANDS_LATER = ("fixed", "read_at", "touched")
# A settled answer the person gave against one finding carries all three.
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


class Reading(Reads, Protocol):
    """What the guard's reading of a change's done checks needs: the key and the skills root."""

    @property
    def skills_root(self) -> str: ...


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
    if "inputs" in value:
        problem = malformed(value.get("inputs"))
        if problem:
            raise QAError(f"{where}'s `inputs` {problem} ({CITATION}).")
    if value.get("run_by", BY_LEDGER) != BY_LEDGER:
        raise QAError(f"{where}'s `run_by` is {value.get('run_by')!r}, not `{BY_LEDGER}` "
                      f"({CITATION}).")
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
    if value.get("confirmed") is not None:
        _confirmation(value.get("confirmed"), "the bundle's confirmation")
    _settled(value)
    _passes(value)
    return value


def _confirmation(confirmed: reader.Value, where: str, nested: bool = False) -> None:
    if not isinstance(confirmed, dict):
        raise QAError(f"{where} is not a mapping ({CITATION}).")
    _keys(confirmed, CONFIRMED_KEYS, where)
    for part, shape in (("findings", ledger.DIGEST), ("bundle", ledger.DIGEST),
                        ("head", ledger.SHA), ("worktree", ledger.DIGEST),
                        ("config", ledger.DIGEST)):
        _digest(confirmed.get(part), shape, f"{where} `{part}`")
    _text(confirmed.get("taken"), f"{where} `taken`")
    if "agent" in confirmed:
        if not critic.AGENT_ID.fullmatch(_text(confirmed.get("agent"),
                                               f"{where} `agent`")):
            raise QAError(f"{where} `agent` is not an agent id the harness "
                          f"returns (§ 49, {CITATION}).")
        _digest(confirmed.get("claims"), ledger.DIGEST, f"{where} `claims`")
    elif "claims" in confirmed:
        raise QAError(f"{where} carries `claims` and no `agent` ({CITATION}).")
    for kind, parts in KEPT_KEYS.items():
        if kind not in confirmed:
            continue
        kept = confirmed.get(kind)
        if not isinstance(kept, list) or (not kept and kind != "fixed"):
            raise QAError(f"{where} `{kind}` is not a list of findings "
                          f"({CITATION}).")
        for index, held in enumerate(kept):
            one = f"{where} `{kind}` finding {index + 1}"
            if not isinstance(held, dict):
                raise QAError(f"{one} is not a mapping ({CITATION}).")
            _keys(held, set(parts), one)
            for part in parts:
                _text(held.get(part), f"{one}'s `{part}`")
    if ("carried" in confirmed) != ("carried_by" in confirmed):
        raise QAError(f"{where} carries findings with no person who answered "
                      f"carry, or the person with none ({CITATION}).")
    if "carried_by" in confirmed:
        _text(confirmed.get("carried_by"), f"{where} `carried_by`")
    _stands_later(confirmed, where)
    if "judged" in confirmed:
        judged_here = confirmed.get("judged")
        if not isinstance(judged_here, list) or not judged_here:
            raise QAError(f"{where} `judged` is not a list of criteria ({CITATION}).")
        for held in judged_here:
            if not isinstance(held, dict) or set(held) != JUDGED_KEYS:
                raise QAError(f"{where} `judged` holds an entry without {sorted(JUDGED_KEYS)} "
                              f"({CITATION}).")
            _text(held.get("id"), f"{where} `judged` id")
            _digest(held.get("digest"), ledger.DIGEST, f"{where} `judged` digest")
    if "earlier" in confirmed:
        earlier = confirmed.get("earlier")
        if nested or "judged" not in confirmed or not isinstance(earlier, list) or not earlier:
            raise QAError(f"{where} `earlier` is not a list of the earlier passes a pass that names "
                          f"what it judged is read beside ({CITATION}).")
        for number, held in enumerate(earlier):
            named = f"{where}'s earlier pass {number + 1}"
            _confirmation(held, named, nested=True)
            if "judged" not in reader.as_block(held):
                raise QAError(f"{named} names no criterion it judged ({CITATION}).")


def _stands_later(confirmed: reader.Block, where: str) -> None:
    if "wrote" in confirmed:
        _digest(confirmed.get("wrote"), ledger.DIGEST, f"{where} `wrote`")
    seen = confirmed.get("seen", 0)
    if not isinstance(seen, int) or not _int(seen) or seen < 0:
        raise QAError(f"{where} `seen` is {seen!r}, not a count ({CITATION}).")
    held = [part for part in STANDS_LATER if part in confirmed]
    if not held:
        return
    if len(held) != len(STANDS_LATER):
        raise QAError(f"{where} stands past the commit its critic read with only "
                      f"{held}, not all of {list(STANDS_LATER)} ({CITATION}).")
    _digest(confirmed.get("read_at"), ledger.SHA, f"{where} `read_at`")
    touched = confirmed.get("touched")
    if not isinstance(touched, list) or not all(isinstance(path, str) and path for path in touched):
        raise QAError(f"{where} `touched` is not a list of paths ({CITATION}).")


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


def judged_each(shown: list[reader.Block]) -> dict[str, str]:
    held: dict[str, str] = {}
    for one in shown:
        judged_here = one.get("latest") or ({"reason": one.get("reason")} if "reason" in one else None)
        if judged_here is not None:
            held[reader.as_text(one.get("id"))] = hashlib.sha256(
                json.dumps(judged_here, sort_keys=True).encode("utf-8")).hexdigest()
    return held


def passes_of(bundle: reader.Block) -> list[reader.Block]:
    confirmed = reader.as_block(bundle.get("confirmed"))
    return [confirmed, *reader.as_blocks(confirmed.get("earlier"))] if confirmed else []


def covered_by(one: reader.Block, shown: list[reader.Block], now: reader.Block, stale: set[str]
               ) -> set[str]:
    each = judged_each(shown)
    read_ones = {reader.as_text(entry.get("id")) for entry in shown if "latest" in entry}
    judged_here = {reader.as_text(held.get("id")): held.get("digest")
                   for held in reader.as_blocks(one.get("judged"))}
    same = {ident for ident, digest in judged_here.items() if each.get(ident) == digest}
    if not ledger.stale_by(one, now):
        return same
    if one.get("worktree") != ledger.CLEAN_WORKTREE:
        return set()
    return same - stale if (same & read_ones) - stale else set()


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
         environ: dict[str, str] | None = None, stated: ledger.Stated = ledger.Stated()
         ) -> reader.Block:
    """Run one reading for a criterion in the item's tree, and keep what it showed.

    Where the ledger's test ran this same command at this state and passed, that run is the
    reading and nothing is run. A passing run of that command here is the ledger's evidence too.
    """
    _text(command, "the reading's command")
    item_ledger = ledger.load(ledger.path_for(resolved, root, item), item)
    text = _ledger_text(item_ledger, ident)
    refuse_live(resolved, command)
    given = dict(os.environ) if environ is None else environ
    shell = handed(resolved, given)
    now = ledger.binding(root, ledger.config_digest(resolved))
    criterion = ledger._criterion(item_ledger, ident)  # noqa: SLF001
    own = ledger.readable_by(criterion, root)
    own = own if own is not None and own[0] == command else None
    held = ledger.one_run(criterion, command, now, shell) if own is not None and not artifact else None
    inputs = (extended(reader.as_block(held.get("inputs")), root, resolved, stated)
              if held is not None else None)
    if own is not None and held is not None and inputs is not None:
        return _keep_both(path, resolved, item, ident, root, {**held, "inputs": inputs}, text, own,
                          None, held)
    artifact_before = _file_digest(os.path.realpath(artifact)) if artifact else None
    try:
        evidence = ledger.observed_evidence(
            root, resolved, command, own[1] if own is not None else [], stated, shell,
            ledger.handed_search(resolved, given.get("PATH")), timeout)
    except ledger.LedgerError as error:
        raise QAError(str(error).replace("while the command ran", "while the reading ran")) \
            from error
    reading = _reading_of(evidence, text)
    left = keep_artifact(path, root, artifact, artifact_before) if artifact else None
    if own is not None and reading["state"] == PASSING:
        return _keep_both(path, resolved, item, ident, root, evidence, text, own, left, None)
    if left is not None:
        reading["artifact"] = left
    return _keep_reading(path, item, ident, reading)


def _keep_both(path: str, resolved: reader.Config, item: str, ident: str, root: str,
               evidence: reader.Block, text: str, own: tuple[str, list[reader.Value]],
               left: reader.Block | None, read_off: reader.Block | None) -> reader.Block:
    reading = {**_reading_of(evidence, text), "run_by": BY_LEDGER,
               **({"artifact": left} if left is not None else {})}
    ledger_path = ledger.path_for(resolved, root, item)
    with ledger._locked(ledger_path):  # noqa: SLF001
        kept = ledger.load(ledger_path, item)
        entry = ledger._criterion(kept, ident)  # noqa: SLF001
        if ledger.readable_by(entry, root) != own \
                or (read_off is not None and entry.get("evidence") != read_off):
            raise QAError(f"criterion {ident}'s test or its evidence was changed in the ledger "
                          f"while the reading was taken; nothing was kept ({CITATION}).")
        ran = {part: held for part, held in evidence.items()
               if part not in ("criterion", "text", "files")}
        ledger.write_passing(kept, ident, ran, own[1])
        return _keep_reading(path, item, ident, reading, lambda: ledger.save(ledger_path, kept))


def _reading_of(evidence: reader.Block, text: str) -> reader.Block:
    ran = reader.as_block(evidence.get("run"))
    command = reader.as_blocks(evidence.get("commands"))[0]
    status, count = command.get("status"), ran.get("executed")
    passed = passes(status if isinstance(status, int) else 1,
                    count if isinstance(count, int) else None, reader.as_list(ran.get("skipped")))
    return {"text": ledger.text_digest(text),
            **{part: evidence.get(part) for part in ledger.BOUND},
            "environment": ran.get("environment"), "command": command.get("command"),
            "status": status, "executed": count, "skipped": ran.get("skipped"),
            "report": ran.get("report"), "output": reader.as_text(command.get("output")),
            "state": PASSING if passed else FAILING, "taken": evidence.get("taken"),
            "inputs": evidence.get("inputs")}


def _off_the_ledger(reading: reader.Block, criterion: reader.Block) -> str:
    if reading.get("run_by") != BY_LEDGER:
        return ""
    held = [one.get("command") for one in reader.as_blocks(
        reader.as_block(criterion.get("evidence")).get("commands"))]
    if criterion.get("state") == PASSING and held == [reading.get("command")]:
        return ""
    own = reader.as_block(criterion.get("check") or criterion.get("test")).get("command")
    return ("the criterion's command was changed in the ledger since the reading"
            if own != reading.get("command") else
            "the ledger no longer holds passing evidence of the run the reading is")


def _keep_reading(path: str, item: str, ident: str, reading: reader.Block,
                  beside: Callable[[], object] | None = None) -> reader.Block:
    with ledger._locked(path):  # noqa: SLF001 -- one lock discipline for every store record
        bundle = load(path, item)
        entry = _entry(bundle, ident)
        entry.pop("reason", None)
        readings = entry.get("readings")
        entry["readings"] = [*(readings if isinstance(readings, list) else []), reading]
        before = load(path, item) if os.path.exists(path) else None
        save(path, bundle)
        if beside is not None:
            try:
                beside()
            except BaseException:
                if before is None:
                    os.remove(path)
                else:
                    save(path, before)
                raise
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
           root: str | None = None, standing: list[str] | None = None,
           of_pass: str = "") -> reader.Block:
    """Keep one answer the person gave, as the next `s<N>`: before the first edit, or against one
    finding a refused QA pass counted or the confirmed one keeps dormant.

    ⛔ Refused where `by` names the route. Without `finding`, refused once the
    bundle holds any reading or any QA pass: an answer kept after the critic
    read the work could be written to meet a finding. ⚠️ That such an answer was
    given before the first edit is the role's to keep true. With `finding`, the
    answer is bound to the last refused pass at the head `root` stands at, the
    one the person was shown, and refused where that pass did not count the
    finding; `confirm` keeps the finding as answered over that pass alone. A dormant
    finding is one a pass confirmed at that head, or one in `standing`, keeps, with
    none refused since. `of_pass` names the pass where several keep one of that id.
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
            kept_dormant = dormancy.settled_against(bundle, finding or "",
                                                    reader.as_text(binding["head"]), standing or [],
                                                    of_pass)
            if kept_dormant is None and shown is None:
                raise QAError(f"no QA critic's pass refused at {at}, and none confirmed there keeps "
                              f"dormant finding {finding!r}, so there is no finding the answer is "
                              f"given against ({CITATION}).")
            if kept_dormant is None and shown is not None and finding not in reader.as_list(
                    shown.get("counted")):
                raise QAError(f"the last QA critic's pass refused at {at}, the one the person was "
                              f"shown, did not count finding {finding!r}, and none confirmed there "
                              f"keeps it dormant, so there is no such finding the answer is given "
                              f"against ({CITATION}).")
            binding["pass"] = kept_dormant or reader.as_text(reader.as_block(shown).get("findings"))
        elif reader.as_blocks(bundle.get("criteria")) or reader.as_blocks(bundle.get("passes")):
            raise QAError(f"the bundle already holds readings or a QA critic's pass, so an answer "
                          f"kept now is not one given before the first edit; one the person gives "
                          f"against a finding a QA critic's pass counted is kept with "
                          f"`--finding` ({CITATION}).")
        settled = reader.as_blocks(bundle.get("settled"))
        entry: reader.Block = {"id": f"s{len(settled) + 1}", "answer": answer, "record": record,
                               "by": by, **binding, "taken": ledger._now()}  # noqa: SLF001
        bundle["settled"] = [*settled, entry]
        save(path, bundle)
    return entry


def _standing_here(resolved: reader.Config, root: str, item: str) -> list[str]:
    ledger_path = ledger.path_for(resolved, root, item)
    if not os.path.exists(ledger_path):
        return []
    over = _over(load(path_for(resolved, root, item), item), ledger.load(ledger_path, item),
                 ledger.binding(root, ledger.config_digest(resolved)),
                 ledger.Later(root, resolved, os.environ.get("PATH")))
    return [reader.as_text(one.get("wrote")) for one, _ in over.standing]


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
            cap: int = DEFAULT_PASSES, item_ledger: reader.Block | None = None,
            later: ledger.Later | None = None) -> reader.Block:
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
    way the answer was kept, as the critic's reading of it. Findings read at an
    earlier head confirm only as `_qa_dormant.later` admits.
    """
    if findings.get("use") != "qa":
        raise QAError(f"the findings are the critic's {findings.get('use')!r} use; a bundle is "
                      f"confirmed only by the `qa` use (§ 45, {CITATION}).")
    tally = critic.tally(findings, root)
    past = not tally.get("read_at_this_head")
    wrote = critic.claims_digest(findings)
    if past and all(one.get("wrote") != wrote for one in passes_of(load(path, item))):
        raise QAError(f"the critic read at {findings.get('head')!r}, not at the head the tree "
                      f"stands at; it judged another state of the work ({CITATION}).")
    unrun = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("unreproduced"))
             if entry.get("why") == "probe not run"]
    stale = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("stale"))]
    if unrun or stale:
        raise QAError(f"the critic's probes {unrun + stale} were not run at the tree's state now; "
                      f"`critic.py reproduce` runs them first ({CITATION}).")
    digest = hashlib.sha256(json.dumps(findings, sort_keys=True).encode("utf-8")).hexdigest()
    head = reader.as_text(tally.get("head"))
    with ledger._locked(path):  # noqa: SLF001
        bundle = load(path, item)
        if not reader.as_blocks(bundle.get("criteria")):
            raise QAError(f"the bundle holds no reading and no reason, so a pass over it judged "
                          f"nothing ({CITATION}).")
        if past:
            now = ledger.binding(root, config)
            over = _over(bundle, item_ledger, now, later)
            again = next((one for one in passes_of(bundle)
                          if one.get("wrote") == wrote and _same_pass(one, findings, digest, wrote)), {})
            beside = [one for one, _ in over.standing if one is not again]
            elsewhere = {ident for one, covered in over.standing if one is not again
                         for ident in covered}
            stood = dormancy.later({**bundle, "confirmed": again}, findings, tally, root, now,
                                   dormancy.Over(judged, judged_each, over.shown, over.here,
                                                 elsewhere, dormancy.refused_since(bundle, again)))
            bundle["confirmed"] = {**_signed({"findings": digest, **stood}, findings, wrote),
                                   **({"earlier": _alone(beside)} if beside else {})}
            save(path, bundle)
            return reader.as_block(bundle.get("confirmed"))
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
        answers = dormancy.left(bundle, wrote)
        now = ledger.binding(root, config)
        same = next((one for one in passes_of(bundle) if _same_pass(one, findings, digest, wrote)), None)
        view: reader.Block = {**bundle, "confirmed": same or bundle.get("confirmed")}
        kept: dict[str, list[reader.Value]] = {"dormant": [], "answered": []}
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
                kept["answered"].append({"id": ident, "claim": claim, "settled": named,
                                         "record": reader.as_text(settled[named].get("record"))})
            elif entry.get("firing") is False:
                kind, one = dormancy.sorted_out(entry, answers)
                kept[kind].append(one)
            else:
                firing.append({"id": ident, "claim": claim})
        counted = {reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("counted"))}
        unsettled = dormancy.still_kept(view, wrote, now, counted)
        for entry in unsettled.get("dormant", []):
            kind, one = dormancy.sorted_out(entry, answers)
            kept[kind].append(one)
        kept["answered"].extend(unsettled.get("answered", []))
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
        over = _over(bundle, item_ledger, now, later)
        beside = [one for one, _ in over.standing if one is not same] if over.owed or same else []
        dormancy.not_replaced([one for one in passes_of(bundle)
                               if one is not same and one not in beside],
                              [one for one, _ in over.standing], bundle, now)
        each = over.each
        if same is not None and (over.owed or "judged" in same):
            mine = {ident for one, covered in over.standing if one is same for ident in covered}
            if not mine:
                raise QAError(f"nothing this pass judged stands here as it judged it, and it judges no "
                              f"more than it did, so a new pass is owed ({CITATION}).")
            each = {ident: held for ident, held in each.items() if ident in mine}
        elif over.owed and over.standing:
            each = {ident: held for ident, held in each.items() if ident in over.owed}
        pass_record = _signed({"findings": digest, "bundle": judged(bundle), **now, "wrote": wrote,
                               "seen": dormancy.seen(view, wrote, carried_here or bool(bound)),
                               "judged": _judged_list(each)}, findings, wrote)
        if beside:
            pass_record["earlier"] = _alone(beside)
        for kind, entries in kept.items():
            if entries:
                pass_record[kind] = entries
        if firing and carry is not None and carried_here:
            pass_record["carried_by"] = reader.as_text(carry.get("by"))
        elif unsettled.get("carried"):
            pass_record["carried_by"] = reader.as_block(view.get("confirmed")).get("carried_by")
        firing.extend(unsettled.get("carried", []))
        if firing:
            pass_record["carried"] = firing
        bundle["confirmed"] = pass_record
        save(path, bundle)
    return reader.as_block(bundle.get("confirmed"))


class _Over(NamedTuple):
    shown: list[reader.Block]
    each: dict[str, str]
    owed: list[str]
    here: set[str]
    standing: list[tuple[reader.Block, set[str]]]


def _over(bundle: reader.Block, item_ledger: reader.Block | None, now: reader.Block,
          later: ledger.Later | None) -> _Over:
    if item_ledger is not None:
        shown = latest(bundle, item_ledger)
        refused = {reader.as_text(entry.get("id"))
                   for entry in reader.as_blocks(read(bundle, item_ledger, now, later).get("refused"))}
    else:
        shown = [{**entry, "latest": reader.as_list(entry.get("readings"))[-1]}
                 if entry.get("readings") else entry
                 for entry in reader.as_blocks(bundle.get("criteria"))]
        refused = {reader.as_text(one.get("id")) for one in shown
                   if "latest" in one and ledger.stale_by(reader.as_block(one["latest"]), now)}
    covers = [(one, covered_by(one, shown, now, refused)) for one in passes_of(bundle)]
    owed = reader.as_texts(_critic_answer(bundle, shown, now, refused).get("owed"))
    here = {reader.as_text(one.get("id")) for one in shown if "latest" in one} - refused
    return _Over(shown, judged_each(shown), owed, here,
                 [(one, covered) for one, covered in covers if covered - {*owed}])


def _same_pass(one: reader.Block, findings: reader.Block, digest: str, wrote: str) -> bool:
    if "agent" in one and "agent" in findings and one.get("agent") != findings.get("agent"):
        return False
    return one.get("findings") == digest or one.get("wrote", one.get("claims")) == wrote


def _judged_list(each: dict[str, str]) -> list[reader.Value]:
    return [{"id": ident, "digest": held} for ident, held in each.items()]


def _alone(passes: list[reader.Block]) -> list[reader.Value]:
    return [{part: held for part, held in one.items() if part != "earlier"} for one in passes]


def _signed(pass_record: reader.Block, findings: reader.Block, wrote: str) -> reader.Block:
    # The agent the dispatching role says it dispatched, and a digest of what
    # that critic wrote, carried so a merge policy can hold both against the
    # harness's own record of the agent ending (§ 49).
    signed: reader.Block = {**pass_record, "taken": ledger._now()}  # noqa: SLF001
    if isinstance(findings.get("agent"), str):
        signed["agent"] = findings.get("agent")
        signed["claims"] = wrote
    return signed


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


def _critic_answer(bundle: reader.Block, shown: list[reader.Block], now: reader.Block,
                   stale: set[str]) -> reader.Block:
    held = passes_of(bundle)
    each = judged_each(shown)
    if not held:
        return {"confirmed": False, "owed": [*each]}
    newest = held[0]
    moved = ledger.stale_by(newest, now)
    if "judged" in newest:
        covered: set[str] = set()
        for one in held:
            covered |= covered_by(one, shown, now, stale)
        owed = [ident for ident in each if ident not in covered]
        judged_all = {reader.as_text(entry.get("id")): entry.get("digest") for one in reversed(held)
                      for entry in reader.as_blocks(one.get("judged"))}
        if any(each[ident] != judged_all.get(ident) for ident in owed):
            moved.append("readings")
    else:
        if newest.get("bundle") != judged(bundle):
            moved.append("readings")
        owed = [*each] if moved else []
    answer = {"confirmed": not owed, **_shown_pass(newest)}
    if owed:
        answer["moved"], answer["owed"] = [*moved], [*owed]
    elif newest.get("head") != now.get("head"):
        answer["held_at"] = now.get("head")
    if len(held) > 1:
        answer["earlier"] = [_shown_pass(one) for one in held[1:]]
    return answer


def _shown_pass(one: reader.Block) -> reader.Block:
    return {part: one.get(part) for part in ("taken", "head", "agent", "wrote", *KEPT_KEYS, "carried_by",
                                           "read_at", "touched") if part in one}


def read(bundle: reader.Block, item_ledger: reader.Block, now: reader.Block,
         later: ledger.Later | None = None) -> reader.Block:
    """Every criterion of the ledger with its evidence at the binding `now`, and whether it holds."""
    readings: list[reader.Value] = []
    open_ids: list[reader.Value] = []
    refused: list[reader.Value] = []
    criteria = {reader.as_text(entry.get("id")): entry
                for entry in reader.as_blocks(item_ledger.get("criteria"))}
    each = latest(bundle, item_ledger)
    for one in each:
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
        elif _off_the_ledger(latest_reading, criteria[ident]):
            shown["reading"] = STALE
            shown["why"] = _off_the_ledger(latest_reading, criteria[ident])
        else:
            moved = ledger.stale_by(latest_reading, now)
            standing = (later.standing(latest_reading, now) if moved and later is not None
                        and latest_reading.get("state") == PASSING else None)
            if standing is not None and standing.holds:
                shown["reading"] = PASSING
                if latest_reading.get("head") != now.get("head"):
                    shown["held_from"] = latest_reading.get("head")
                    shown["held_at"] = now.get("head")
            elif moved:
                shown["reading"] = STALE
                why = (f"evidence from an earlier {', '.join(moved)}: taken at "
                       f"{reader.as_text(latest_reading.get('head'))[:12]}")
                if standing is not None:
                    why += (f", and changed since: {', '.join(standing.changed)}"
                            if standing.changed else
                            f", and its inputs are not known: {standing.unknown}")
                shown["why"] = why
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
    critic_reading = _critic_answer(bundle, each, now, {
        reader.as_text(reader.as_block(entry).get("id")) for entry in refused})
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
    for one in (critic_reading, *reader.as_blocks(critic_reading.get("earlier"))):
        lines += _kept_lines(one)
    return lines


def _kept_lines(critic_reading: reader.Block) -> list[str]:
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
    return [*lines, *dormancy.fixed_lines(critic_reading)]


def current(resolved: reader.Config, root: str, item: str) -> reader.Block | None:
    """`read`'s answer at the tree's state now; None where the item keeps no ledger.

    The tests tied to each criterion (§ 55) ride beside it under `ties`, read
    at the same state, so the section shows them and the ask holds them.
    """
    ledger_path = ledger.path_for(resolved, root, item)
    if not os.path.exists(ledger_path):
        return None
    item_ledger = ledger.load(ledger_path, item)
    now = ledger.binding(root, ledger.config_digest(resolved))
    answer = read(load(path_for(resolved, root, item), item), item_ledger, now,
                  ledger.Later(root, resolved, os.environ.get("PATH")))
    try:
        tied = ties.current(resolved, root, item)
    except ties.Unreadable as error:
        raise Unreadable(str(error)) from error
    if tied is not None and tied.get("tied") is True:
        answer["ties"] = tied
    return answer


# --- the section a change's body carries, and the ask it holds --------------


def _flat(text: str) -> str:
    """One list line: the text on one line, nothing else changed."""
    return " ".join(text.split())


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


def held_from(answer: reader.Block) -> list[tuple[str, list[str]]]:
    held: dict[str, list[str]] = {}
    for entry in reader.as_blocks(answer.get("criteria")):
        commit = entry.get("held_from")
        if isinstance(commit, str) and entry.get("reading") == PASSING:
            held.setdefault(commit, []).append(reader.as_text(entry.get("id")))
    return [*held.items()]


def _held_words(answer: reader.Block) -> str:
    held = held_from(answer)
    return "" if not held else " Evidence held from an earlier commit: " + "; ".join(
        f"{', '.join(idents)} from `{commit[:12]}`" for commit, idents in held) + "."


def _ledger_lines(answer: reader.Block) -> tuple[str, list[str]]:
    at = reader.as_text(reader.as_block(answer.get("at")).get("head"))
    critic_reading = reader.as_block(answer.get("critic"))
    moved = reader.as_texts(critic_reading.get("moved"))
    if critic_reading.get("confirmed") is True:
        read_at = reader.as_text(critic_reading.get("read_at"))
        past = (f", past the commit `{read_at}` the critic read, on the fix of what it kept dormant"
                if read_at else "")
        passed = f"the QA critic's pass is confirmed at this state{past}"
        if critic_reading.get("held_at"):
            passed = (f"the QA critic's pass, confirmed at "
                      f"`{reader.as_text(critic_reading.get('head'))[:12]}`{past}, holds here")
    elif moved:
        passed = (f"the QA critic's pass was taken before its {', '.join(moved)} moved, and "
                  f"confirms nothing")
    elif critic_reading.get("head"):
        passed = (f"the QA critic's pass does not cover criteria "
                  f"{', '.join(reader.as_texts(critic_reading.get('owed')))}")
    else:
        passed = "no QA critic's pass is recorded"
    holds = "The bundle holds." if answer.get("holds") is True else "The bundle does not hold."
    # ⛔ The tests column is rendered only where the item ties something (§ 55), so an item
    # tying nothing renders the section exactly as it did before that section existed.
    tied = reader.as_block(answer.get("ties"))
    tests = {reader.as_text(entry.get("id")): entry for entry in reader.as_blocks(tied.get("criteria"))}
    told = (f"The criteria ledger and the evidence bundle of issue "
            f"{reader.as_text(answer.get('item'))} ({CITATION}), read at `{at}`: {passed}. {holds}"
            f"{_held_words(answer)}")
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
        elif entry.get("held_from"):
            shown = f"{state}, held from {reader.as_text(entry.get('held_from'))[:12]}"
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


def _spans(lines: list[str], wanted: str = SECTION) -> list[tuple[int, int]]:
    """Each section under the heading, from its heading to the next at its level or above.

    ⛔ A subheading is inside the section, so text written by hand under one is
    part of what is replaced and of what is compared.
    """
    headings = _headings(lines)
    spans: list[tuple[int, int]] = []
    for place, (start, level, title) in enumerate(headings):
        if title != wanted.lower():
            continue
        end = next((index for index, depth, _ in headings[place + 1:] if depth <= level),
                   len(lines))
        spans.append((start, end))
    return spans


def into(body: str, rendered: str, title: str = SECTION) -> str:
    """`body` with its section replaced by `rendered`, or added before the open-items section."""
    lines = body.splitlines()
    block = [f"## {title}", "", *rendered.splitlines(), ""]
    mine = _spans(lines, title)
    if len(mine) > 1:
        raise QAError(f"the body states `{title}` {len(mine)} times; there is one section to "
                      f"render into ({CITATION}).")
    if mine:
        start, end = mine[0]
        lines[start:end] = block
    else:
        before = [index for index, _, one in _headings(lines) if one == OPEN_ITEMS]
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


def sections(answers: list[reader.Block], proven: proof.Proof) -> dict[str, str]:
    return {SECTION: section(answers, proven), choices.SECTION: choices.rendered(proven.choices)}


def write_into(body: str, rendered: dict[str, str]) -> str:
    for title, text in rendered.items():
        body = into(body, text, title)
    return body


def apart(body: str, rendered: dict[str, str]) -> str:
    found: list[str] = []
    lines = {line.rstrip() for line in body.splitlines()}
    for title, text in rendered.items():
        why = differs(body, text, title)
        gone = [line.removeprefix("- ") for line in text.splitlines()
                if line.startswith("- **") and line.rstrip() not in lines]
        if why:
            found.append(why + (f". It leaves out {'; '.join(gone)}"
                                if gone and title == choices.SECTION else ""))
    return "; ".join(found)


def differs(body: str, rendered: str, title: str = SECTION) -> str:
    lines = body.splitlines()
    found = [lines[start + 1:end] for start, end in _spans(lines, title)]
    if not found:
        return f"the body carries no `{title}` section; `qa.py render --into` writes it"
    if len(found) > 1:
        return f"the body states `{title}` {len(found)} times"
    if _trimmed(found[0]) != _trimmed(rendered.splitlines()):
        return (f"the body's `{title}` section is not what the kept records render at this "
                f"state: it was written by hand or rendered at another state, and "
                f"`qa.py render --into` writes it again")
    return ""


def ask(answers: list[reader.Block], proven: proof.Proof, body: str, change_head: str,
        tree_head: str, clean: bool, held: list[str] | None = None, offer: bool = False,
        facts: str | None = None, mode: str | None = None, question: bool = True) -> reader.Block:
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
    person reads it there. A dormant finding the pass keeps withdraws it until it is
    fixed or the person decided to leave it. `held` is every reason the change's
    done checks hold the ask, read on the host by `done_held` (§ 7), each withdrawing it.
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
        elif critic_reading.get("head") and critic_reading.get("confirmed") is not True:
            withdrawn.append(f"the QA critic's pass does not cover criteria "
                             f"{', '.join(reader.as_texts(critic_reading.get('owed')))}")
        elif critic_reading.get("confirmed") is not True:
            withdrawn.append("no QA critic's pass is recorded over the bundle, so no reader "
                             "judged the readings")
        withdrawn.extend(dormancy.withheld(critic_reading))
        tied = reader.as_block(answer.get("ties"))
        for tie_refusal in reader.as_texts(tied.get("refused")):
            withdrawn.append(f"a tie does not hold (§ 55): {tie_refusal}")
        for stale in reader.as_texts(tied.get("stale")):
            withdrawn.append(f"{stale}, so the named tests were not run at the head about to "
                             f"merge (§ 55)")
    withdrawn.extend(proven.refusals)
    rendered = sections(answers, proven)
    differing = apart(body, rendered)
    if differing:
        withdrawn.append(differing)
    withdrawn.extend(choices.withheld(proven.choices, change_head))
    if question and facts is None and mode == merge_record.PERSON_ON_HOST:
        withdrawn.extend(f"{choices.undecided(one)}: no merge question is put here, so put this one "
                         "on its own and keep the answer with `research.py answer-choice`"
                         for one in proven.choices if choices.is_the_persons(one))
    elif question and proven.choices and not (facts is None and mode == merge_record.AUTO):
        withdrawn.extend(["the change lists choices taken without asking, and the text of the merge "
                          "question was not given: pass it as `--facts`"] if facts is None else
                         choices.left_out(proven.choices, facts))
    withdrawn.extend(held or [])
    return {
        "item": ", ".join(plan.item for plan in proven.plans if plan.item) or None,
        "head": change_head,
        "ledger": bool(answers),
        "section": SECTION,
        "summary": rendered[SECTION].splitlines()[0],
        "choices": [reader.as_value(one) for one in choices.lines(proven.choices)],
        "criteria": [{"id": entry.get("id"), "reading": entry.get("reading")}
                     for answer in answers for entry in reader.as_blocks(answer.get("criteria"))],
        "held_from": [{"id": ident, "commit": commit} for answer in answers
                      for commit, idents in held_from(answer) for ident in idents],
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
            command.add_argument("--facts", default=None,
                                 help="the text of the merge question, which names each choice "
                                      "taken without asking")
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
            ledger.add_stated(command)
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
                                 help="the finding it answers: one the last refused QA pass counted, or "
                                      "one the confirmed pass keeps dormant")
            command.add_argument("--pass", dest="of_pass", default=None,
                                 help="the start of the `wrote` digest of the pass that keeps it, where "
                                      "several keep a finding of that id")
        if name == "at-cap":
            command.add_argument("--answer", required=True, choices=GOES)
            command.add_argument("--by", required=True, help="the person who answered")
    return parser


def done_held(resolved: Reading, change: str, head: str,
              host: Callable[[list[str], int], tuple[int, str]] | None = None,
              ) -> tuple[list[str], bool]:
    """Every reason the change's done checks withdraw the ask, read on the host (§ 7), and whether
    the ask is put as the merge offer.

    ⛔ The merge guard's own reading (`_done_checks.done_held`), never a second one: the
    person-answered checks before `merged`, and a configured try-it target's run, at
    the change's head. A host that does not answer is `Unreadable`, never no reason.
    """
    held, unread, offer = done_checks.done_held(resolved, change, head, host=host)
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
    slug, _, number = change.rpartition("#")
    _head, base, unread = host_reads.change_head(slug, number, run=host)
    if unread:
        raise Unreadable(f"the branch `{change}` is against could not be read on the host: {unread} "
                         "(§ 62)")
    return base


def base_held(resolved: reader.Config, root: str, change: str, head: str,
              host: Callable[[list[str], int], tuple[int, str]] | None = None) -> list[str]:
    import base_runs  # noqa: PLC0415

    view = base_runs.for_change(resolved, change.rpartition("#")[0])
    if view is None or not base_runs.applies(view):
        return []
    try:
        return base_runs.held(view, root, _base_of(change, host), head, host)
    except base_runs.Unread as error:
        raise Unreadable(f"{error} The ask is neither put nor withdrawn until the host answers"
                         ) from error


def asked(resolved: reader.Config, items: list[str], root: str, body: str, change: str, head: str,
          host: Callable[[list[str], int], tuple[int, str]] | None = None,
          no_item: bool = False, facts: str | None = None,
          question: bool = True) -> reader.Block:
    answers, proven = proven_at(resolved, items, root, no_item, head)
    clean = ledger.worktree_digest(root) == ledger.CLEAN_WORKTREE
    held, offer = done_held(resolved, change, head, host)
    carried = [plan.item for plan in proven.plans if plan.item]
    if carried:
        held = [*held, *documents_held(resolved, root, carried, head, _base_of(change, host))]
    held = [*held, *base_held(resolved, root, change, head, host)]
    return ask(answers, proven, body, head, ledger.head(root), clean, held, offer, facts,
               reader.as_text(resolved.get("merge.mode")) or None, question)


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
    proven = proof.read(resolved, root, branch, commit or ledger.head(root), carried)
    try:
        return carried, dataclasses.replace(
            proven, choices=tuple(choices.of_items(resolved, root, carried)))
    except choices.Unreadable as error:
        return carried, dataclasses.replace(proven, refusals=(*proven.refusals, str(error)))


def main(argv: list[str], *,
         host: Callable[[list[str], int], tuple[int, str]] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    chosen = _arg(args, "operation")
    if chosen == "form":
        _print(FORM)
        return 0
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    named: object = getattr(args, "item", None)
    listed: list[object] = named if isinstance(named, list) else []
    items = [one for one in listed if isinstance(one, str)]
    without: object = getattr(args, "no_item", False)
    item, root = _arg(args, "item") or "", os.path.abspath(_arg(args, "root") or ".")
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        if chosen == "render":
            answers, proven = proven_at(resolved, items, root, without is True)
            rendered = sections(answers, proven)
            target = _arg(args, "into")
            if target is None:
                print("\n\n".join(f"## {title}\n\n{text}" for title, text in rendered.items()))
                return 0
            written = write_into(_body(target), rendered)
            with open(target, "w", encoding="utf-8") as out:
                out.write(written)
            _print({"item": [plan.item for plan in proven.plans if plan.item], "into": target,
                    "section": SECTION, "sections": [*rendered],
                    "summary": rendered[SECTION].splitlines()[0]})
            return 0
        if chosen == "ask":
            told = _arg(args, "facts")
            verdict = asked(resolved, items, root, _body(_arg(args, "body") or ""),
                            _arg(args, "change") or "", _arg(args, "head") or "", host,
                            without is True, None if told is None else _body(told))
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
            choices.hold_answer(resolved, root, item, _arg(args, "answer") or "")
            _print(settle(path, item, _arg(args, "answer") or "", _arg(args, "record") or "",
                          _arg(args, "by") or "", _arg(args, "finding"), root,
                          _standing_here(resolved, root, item), _arg(args, "of_pass") or ""))
            return 0
        if chosen == "at-cap":
            _print(answer_at_cap(path, item, root, _arg(args, "answer") or "", _arg(args, "by") or "", cap))
            return 0
        ident = _arg(args, "criterion") or ""
        if chosen == "take":
            timeout: object = getattr(args, "timeout", None)
            reading = take(path, resolved, item, ident, root, _arg(args, "command") or "",
                           _arg(args, "artifact"), timeout if isinstance(timeout, float) else None,
                           stated=ledger.stated_of(args))
            _print(reading)
            return 0 if reading["state"] == PASSING else 1
        item_ledger = ledger.load(ledger.path_for(resolved, root, item), item)
        if chosen == "uncover":
            _print(uncover(path, item, ident, _arg(args, "reason") or "", item_ledger))
            return 0
        config = ledger.config_digest(resolved)
        later = ledger.Later(root, resolved, os.environ.get("PATH"))
        if chosen == "confirm":
            _print(confirm(path, item, root, config, critic.load(_arg(args, "findings") or ""),
                           cap, item_ledger, later))
            return 0
        answer = read(load(path, item), item_ledger, ledger.binding(root, config), later)
        _print(answer)
        return 0 if answer["holds"] else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (Unreadable, ledger.Unreadable, critic.Unreadable, choices.Unreadable) as error:
        print(str(error), file=sys.stderr)
        return 2
    except (QAError, ledger.LedgerError, critic.CriticError, choices.ChoiceError) as error:
        _print({"holds": False, "refused": str(error)})
        return 1


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
