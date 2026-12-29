#!/usr/bin/env python3
"""Keep an item's acceptance criteria as a ledger a loop, a critic and a merge can read.

The rule is `plugins/mjolnir/config/schema.md § 44`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never decides whether a criterion is met.** A criterion moves
to `failing` or `passing` only through `record`, which runs the criterion's own
test in the tree and takes the state from how it exited. No subcommand writes
`passing` from a word somebody typed. ⛔ **`record` runs only a test whose red
was observed and which a test critic confirmed**: `test` registers the test and
observes its red, and `confirm` reads the critic's pass over it. What this
module holds is the part a carrier can: the ledger's shape, the binding every
piece of evidence carries, the reading that turns evidence taken at another
state of the tree into `stale`, the test each state is read from, the written
reason an uncovered criterion cannot stand without, and an iteration count kept
outside every window.

Usage:
    ledger.py [--skills-root S] form               the ledger's format and readings
    ledger.py [--skills-root S] path --item N [--root R]
                                                   where the item's ledger is kept
    ledger.py [--skills-root S] init --item N --criterion TEXT... [--root R]
                                                   open the ledger, every criterion `stated`
    ledger.py [--skills-root S] classify --item N --criterion ID --form test|check|reading
                                        [--command CMD --source WHERE] [--reason TEXT] [--root R]
                                                   say which form the criterion is read in
    ledger.py [--skills-root S] brief --item N --criterion ID [--findings F]
                                     --interface FILE --path P... [--comment-asked TEXT]...
                                     [--root R]
                                                   what the test writer is handed for one criterion,
                                                   the rule on comments in code included,
                                                   with what a refused test's critic reproduced
                                                   firing; the criterion's own earlier paths given back
    ledger.py [--skills-root S] test --item N --criterion ID --file P... --command CMD
                                    [--base REF] [--root R]
                                                   register the criterion's test and observe its red
    ledger.py [--skills-root S] confirm --item N --criterion ID --findings F [--root R]
                                                   record the test critic's pass over that test
    ledger.py [--skills-root S] record --item N --criterion ID [--self-contained]
                                      [--input PATH]... [--key KEY]... [--root R]
                                                   run the confirmed test, or the check, in R and
                                                   record the evidence, with what the run read
    ledger.py [--skills-root S] uncover --item N --criterion ID --reason TEXT [--root R]
                                                   stand a criterion with no test form as uncovered
    ledger.py [--skills-root S] iterate --item N [--root R]
                                                   count one more iteration spent on the goal
    ledger.py [--skills-root S] read --item N [--root R]
                                                   every criterion's reading at the tree's state now
    ledger.py [--skills-root S] grade --item N [--root R]
                                                   run every confirmed test in R, recording nothing
    ledger.py writer [--file F]                    hold the test writer's tool list: no tool that reads

Exit status: 0 the answer was produced (for `read`: every criterion passing on
evidence that holds or uncovered with a reason; for `record`: the test exited zero;
for `test`: a red was observed; for `writer`: the tool list holds; for `grade`:
every criterion holds in the tree), 1 a request
was refused, or `read` or `record` found a criterion open, 2 the configuration,
the tree, the ledger, a findings file or an agent definition could not be read,
or the ledger on disk does not hold to the format.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser
import critic  # noqa: E402
import surface  # noqa: E402
from _evidence_inputs import (  # noqa: E402
    INPUTS_FORM, Later as Later, Stated as Stated, handed_search as handed_search,
    malformed, observe,
)
from _record_store import (  # noqa: E402
    BOUND as BOUND, CITATION, CLEAN_WORKTREE as CLEAN_WORKTREE, DIGEST as DIGEST,
    LedgerError as LedgerError, OUTPUT_LINES as OUTPUT_LINES, RECORDS as RECORDS, SHA as SHA,
    Unreadable as Unreadable, _git as _git, _inside, _locked as _locked, _now as _now,
    binding as binding, common_dir as common_dir, config_digest as config_digest,
    file_digests as file_digests, head as head, item_file, record_store as record_store,
    repository_key as repository_key, stale_by as stale_by, text_digest as text_digest,
    top as top, worktree_digest as worktree_digest,
)
from _test_results import (  # noqa: E402
    ENVIRONMENT_KEYS, QAError, RUN_KEYS, counts, handed, passes, ran as ran_as, refuse_live,
)

FORMAT = 2
WRITER = os.path.join(HERE, "..", "agents", "test-writer.md")
COMMENT_RULE = "a-comment-in-code-is-written-where-somebody-asked-for-it-or-a-tool-reads-it"

# The tools the test writer may hold: it writes a new file and reads nothing,
# so nothing of the implementation can reach the context the test is written
# in. ⛔ Anything else is refused, `Edit` included, since an edit reads first.
WRITER_TOOLS = ("Write",)
# Where a test's red may be observed: the tree as it stands, or the base the
# item's branch was cut from with the test laid over it.
RED_AT = ("head", "base")

# The states a ledger stores. ⛔ Each one's meaning is § 44's; what is written
# here is only the spelling the file carries.
STATED, FAILING, PASSING, UNCOVERED = "stated", "failing", "passing", "uncovered"
STATES = (STATED, FAILING, PASSING, UNCOVERED)
# The one reading `read` adds and the file never stores: evidence taken at a
# state of the tree other than the one the reading is taken at.
STALE = "stale"
# A criterion that holds: what lets `read` exit zero.
HOLDING = (PASSING, UNCOVERED)
# The form a criterion is read in. ⛔ Only a `test` criterion is handed to a
# test writer: a `check` is read by a check the repository already runs, and a
# `reading` is a person's, standing uncovered with the reason.
TEST_FORM, CHECK_FORM, READING_FORM = "test", "check", "reading"
FORMS = (TEST_FORM, CHECK_FORM, READING_FORM)

TIMED_OUT = 124
REACHES_OUT = "the command reaches an environment outside the tree"

CRITERION_ID = re.compile(r"^c[1-9][0-9]*$")

FORM: reader.Block = {
    "format": f"JSON, one file per item, `format: {FORMAT}`",
    "fields": {
        "format": FORMAT,
        "item": "the item, by identifier; a ledger read for another item is refused",
        "iterations": "how many iterations the goal has spent, counted by `iterate`",
        "last_iteration": "when `iterate` last counted, UTC; absent before the first",
        "criteria": "one entry per criterion, in the order the item states them",
    },
    "criterion": {
        "id": "c1, c2, ... by position, assigned when the ledger is opened",
        "text": "the criterion as the item states it",
        "state": " | ".join(STATES),
        "form": f"{' | '.join(FORMS)}, written by `classify`; absent before the criterion is "
                "classified, and only a `test` criterion is briefed to a writer",
        "reason": "why no test form exists; required where the state is uncovered, absent otherwise",
        "test": "the test the criterion is read by, registered by `test`; absent before one is",
        "check": "{command, source}: where the form is `check`, the check the repository already "
                 "runs and where it runs it; absent otherwise",
        "briefed": "every path a brief handed a writer for this criterion, which a later brief "
                   "gives back so the writer can write it again",
        "evidence": "required where the state is failing or passing, absent otherwise",
    },
    "test": {
        "files": "each file of the test, {path, digest}, the path relative to the tree's top",
        "command": "the one command that runs the test",
        "red": "{at, commit, status, output, taken}: the run that observed it fail, at the head "
               "or at the base with the test laid over it; its status is never zero",
        "confirmed": "{findings, head, worktree, taken[, dormant]}: the test critic's pass that "
                     "counted no firing finding, written by `confirm`; `dormant` lists each "
                     "reproduced finding the critic stated dormant, {id, claim, dormancy}; absent "
                     "until then, and dropped when the test is registered again",
    },
    "evidence": {
        "criterion": "the id of the criterion it was recorded against",
        "text": "a digest of that criterion's text when it was recorded",
        "head": "the commit the tree stood at",
        "worktree": "a digest of what the tree held beyond that commit",
        "config": "a digest of the configuration file the commands ran under",
        "files": "the test's files as they were when it ran; the confirmed test's, or refused; "
                 "`[]` for a check",
        "commands": "the test's or the check's command, verbatim, with its exit status and its "
                    "output's tail",
        "taken": "when, UTC",
        "inputs": {"optional": "what the run read, which lets passing evidence hold at a later "
                               "commit; without it any commit makes the evidence stale",
                   **INPUTS_FORM},
        "run": "{environment, executed, skipped, report}: present where the command ran in the "
               "environment a QA reading runs in, so one run serves both (§ 48)",
        "withheld": "{inherited, status, executed, output}: that environment's run where it did "
                    "not show a pass, so the evidence is a run in the role's own",
    },
    "readings": {
        STATED: "opened, or a test registered and not yet run under its confirmation",
        FAILING: "the latest evidence is fresh and the confirmed test, or the check, exited "
                 "non-zero",
        PASSING: "the confirmed test, or the check, exited zero, at this state or at an earlier "
                 "commit since which none of its inputs changed; the latter carries `held_at`",
        STALE: "evidence bound to another state, where an input changed (`changed`), its inputs "
               "are not known (`inputs_unknown`), or it is failing",
        UNCOVERED: "no test form, with the written reason",
    },
}

LEDGER_KEYS = {"format", "item", "iterations", "last_iteration", "criteria"}
CRITERION_KEYS = {"id", "text", "state", "form", "reason", "test", "check", "briefed",
                  "evidence"}
CHECK_KEYS = {"command", "source"}
DORMANT_KEYS = {"id", "claim", "dormancy"}
EVIDENCE_KEYS = {"criterion", "text", *BOUND, "files", "commands", "taken",
                 "inputs", "run", "withheld"}
WITHHELD_KEYS = {"inherited", "status", "executed", "output"}
COMMAND_KEYS = {"command", "status", "output"}
TEST_KEYS = {"files", "command", "red", "confirmed"}
FILE_KEYS = {"path", "digest"}
RED_KEYS = {"at", "commit", "status", "output", "taken"}
CONFIRMED_KEYS = {"findings", "head", "worktree", "taken", "dormant"}


class Malformed(Unreadable):
    """A ledger on disk that does not hold to the format, or is another item's."""


# --- the binding ------------------------------------------------------------


# --- where the ledger is kept -----------------------------------------------


def path_for(resolved: reader.Config, root: str, item: str) -> str:
    """Where the item's ledger is kept: the clone's record store (`record_store`, § 11)."""
    return item_file(record_store(resolved, root), repository_key(root), item)


# --- the format -------------------------------------------------------------


def _text(value: reader.Value, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LedgerError(f"{where} is not a non-empty string ({CITATION}).")
    return value


def _count(value: reader.Value) -> bool:
    return type(value) is int


def _keys(value: reader.Block, allowed: set[str], where: str) -> None:
    extra = sorted(set(value) - allowed)
    if extra:
        raise LedgerError(f"{where} carries {extra}, which the format does not ({CITATION}).")


def _evidence(value: reader.Value, where: str, ident: str, text: str) -> reader.Block:
    if not isinstance(value, dict):
        raise LedgerError(f"{where} carries no evidence; a recorded state is bound to one ({CITATION}).")
    _keys(value, EVIDENCE_KEYS, f"{where}'s evidence")
    if value.get("criterion") != ident or value.get("text") != text_digest(text):
        raise LedgerError(
            f"{where}'s evidence was recorded against another criterion or another wording of "
            f"this one; evidence answers the criterion it was taken for ({CITATION})."
        )
    for part, shape in (("head", SHA), ("worktree", DIGEST), ("config", DIGEST)):
        held = value.get(part)
        if not isinstance(held, str) or not shape.match(held):
            raise LedgerError(f"{where}'s evidence carries no `{part}` it is bound to ({CITATION}).")
    _text(value.get("taken"), f"{where}'s evidence `taken`")
    # A check's evidence runs no test file, so it names none; a test's is held to its
    # registered files by `validate`, which refuses an empty list there.
    if value.get("files") != []:
        _files(value.get("files"), f"{where}'s evidence")
    commands = value.get("commands")
    if not isinstance(commands, list) or not commands:
        raise LedgerError(f"{where}'s evidence ran no command ({CITATION}).")
    for index, entry in enumerate(commands):
        if not isinstance(entry, dict):
            raise LedgerError(f"{where}'s command {index + 1} is not a mapping ({CITATION}).")
        _keys(entry, COMMAND_KEYS, f"{where}'s command {index + 1}")
        _text(entry.get("command"), f"{where}'s command {index + 1}")
        if not _count(entry.get("status")):
            raise LedgerError(f"{where}'s command {index + 1} carries no exit status ({CITATION}).")
    if "inputs" in value:
        problem = malformed(value.get("inputs"))
        if problem:
            raise LedgerError(f"{where}'s evidence `inputs` {problem} ({CITATION}).")
    if "run" in value:
        _run_of(value.get("run"), where)
    if "withheld" in value:
        withheld = value.get("withheld")
        if not isinstance(withheld, dict) or set(withheld) != WITHHELD_KEYS \
                or not _count(withheld.get("status")):
            raise LedgerError(f"{where}'s evidence `withheld` does not carry "
                              f"{sorted(WITHHELD_KEYS)} ({CITATION}).")
    return value


def _run_of(value: reader.Value, where: str) -> None:
    if not isinstance(value, dict) or set(value) != RUN_KEYS:
        raise LedgerError(f"{where}'s evidence `run` does not carry {sorted(RUN_KEYS)} "
                          f"({CITATION}).")
    environment = value.get("environment")
    if not isinstance(environment, dict) or set(environment) != ENVIRONMENT_KEYS:
        raise LedgerError(f"{where}'s evidence `run` names no environment it ran in ({CITATION}).")
    report = reader.as_texts(value.get("report"))
    if counts("\n".join(report)) != (value.get("executed"), value.get("skipped")):
        raise LedgerError(f"{where}'s evidence `run` states counts its § 16 lines do not "
                          f"({CITATION}).")


def _files(value: reader.Value, where: str) -> list[reader.Block]:
    if not isinstance(value, list) or not value:
        raise LedgerError(f"{where} names no file ({CITATION}).")
    held: list[reader.Block] = []
    for index, entry in enumerate(value):
        if not isinstance(entry, dict):
            raise LedgerError(f"{where}'s file {index + 1} is not a mapping ({CITATION}).")
        _keys(entry, FILE_KEYS, f"{where}'s file {index + 1}")
        _text(entry.get("path"), f"{where}'s file {index + 1} `path`")
        digest = entry.get("digest")
        if not isinstance(digest, str) or not DIGEST.match(digest):
            raise LedgerError(f"{where}'s file {index + 1} carries no digest ({CITATION}).")
        held.append(entry)
    return held


def _test(value: reader.Value, where: str) -> reader.Block:
    """The criterion's test where it holds to the format; a refusal naming what does not."""
    if not isinstance(value, dict):
        raise LedgerError(f"{where}'s test is not a mapping ({CITATION}).")
    _keys(value, TEST_KEYS, f"{where}'s test")
    _files(value.get("files"), f"{where}'s test")
    _text(value.get("command"), f"{where}'s test `command`")
    red = value.get("red")
    if not isinstance(red, dict):
        raise LedgerError(
            f"{where}'s test carries no observed red; a test is registered only on a red it was "
            f"seen to give ({CITATION})."
        )
    _keys(red, RED_KEYS, f"{where}'s red")
    if red.get("at") not in RED_AT:
        raise LedgerError(f"{where}'s red was taken at {red.get('at')!r}, not one of "
                          f"{', '.join(RED_AT)} ({CITATION}).")
    commit = red.get("commit")
    if not isinstance(commit, str) or not SHA.match(commit):
        raise LedgerError(f"{where}'s red carries no commit it ran at ({CITATION}).")
    status = red.get("status")
    if not _count(status) or status == 0:
        raise LedgerError(
            f"{where}'s red exited {status!r}; a red is a run that exited non-zero, never one "
            f"written over a pass ({CITATION})."
        )
    _text(red.get("taken"), f"{where}'s red `taken`")
    confirmed = value.get("confirmed")
    if confirmed is not None:
        if not isinstance(confirmed, dict):
            raise LedgerError(f"{where}'s confirmation is not a mapping ({CITATION}).")
        _keys(confirmed, CONFIRMED_KEYS, f"{where}'s confirmation")
        for part, shape in (("findings", DIGEST), ("head", SHA), ("worktree", DIGEST)):
            held = confirmed.get(part)
            if not isinstance(held, str) or not shape.match(held):
                raise LedgerError(f"{where}'s confirmation carries no `{part}` ({CITATION}).")
        _text(confirmed.get("taken"), f"{where}'s confirmation `taken`")
        if "dormant" in confirmed:
            dormant = confirmed.get("dormant")
            if not isinstance(dormant, list):
                raise LedgerError(f"{where}'s confirmation `dormant` is not a list ({CITATION}).")
            for index, held in enumerate(dormant):
                if not isinstance(held, dict):
                    raise LedgerError(f"{where}'s dormant finding {index + 1} is not a mapping "
                                      f"({CITATION}).")
                _keys(held, DORMANT_KEYS, f"{where}'s dormant finding {index + 1}")
                for part in sorted(DORMANT_KEYS):
                    _text(held.get(part), f"{where}'s dormant finding {index + 1} `{part}`")
    return value


def _check(value: reader.Value, where: str) -> reader.Block:
    """The criterion's check where it holds to the format; a refusal naming what does not."""
    if not isinstance(value, dict):
        raise LedgerError(f"{where}'s check is not a mapping ({CITATION}).")
    _keys(value, CHECK_KEYS, f"{where}'s check")
    _text(value.get("command"), f"{where}'s check `command`")
    _text(value.get("source"), f"{where}'s check `source`")
    return value


def _statuses(evidence: reader.Block) -> list[int]:
    held: list[int] = []
    for entry in reader.as_blocks(evidence.get("commands")):
        status = entry.get("status")
        if isinstance(status, int) and not isinstance(status, bool):
            held.append(status)
    return held


def validate(value: reader.Value) -> reader.Block:
    """The ledger where it holds to the format; a refusal naming the first thing that does not."""
    if not isinstance(value, dict):
        raise LedgerError(f"the ledger is not a mapping ({CITATION}).")
    _keys(value, LEDGER_KEYS, "the ledger")
    if not _count(value.get("format")) or value.get("format") != FORMAT:
        raise LedgerError(f"the ledger's format is {value.get('format')!r}, not {FORMAT} ({CITATION}).")
    _text(value.get("item"), "the ledger's `item`")
    iterations = value.get("iterations")
    if not isinstance(iterations, int) or not _count(iterations) or iterations < 0:
        raise LedgerError(f"the ledger's `iterations` is {iterations!r}, not a count ({CITATION}).")
    if "last_iteration" in value:
        _text(value.get("last_iteration"), "the ledger's `last_iteration`")
    criteria = value.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        raise LedgerError(f"the ledger carries no criterion ({CITATION}).")
    for index, entry in enumerate(criteria):
        where = f"criterion {index + 1}"
        if not isinstance(entry, dict):
            raise LedgerError(f"{where} is not a mapping ({CITATION}).")
        _keys(entry, CRITERION_KEYS, where)
        ident = entry.get("id")
        if ident != f"c{index + 1}":
            raise LedgerError(f"{where}'s id {ident!r} is not c{index + 1}, its position ({CITATION}).")
        where = f"criterion {ident}"
        text = _text(entry.get("text"), f"{where}'s text")
        state = entry.get("state")
        if state not in STATES:
            raise LedgerError(f"{where}'s state {state!r} is not one of {', '.join(STATES)} ({CITATION}).")
        if state == UNCOVERED:
            reason = entry.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                raise LedgerError(
                    f"{where} stands as uncovered with no written reason; a criterion with no "
                    f"test form stands only with the reason it has none ({CITATION})."
                )
        elif "reason" in entry:
            raise LedgerError(f"{where} carries a reason but is {state}, not uncovered ({CITATION}).")
        form = entry.get("form")
        if "form" in entry and form not in FORMS:
            raise LedgerError(f"{where}'s form {form!r} is not one of {', '.join(FORMS)} "
                              f"({CITATION}).")
        if form == READING_FORM and state != UNCOVERED:
            raise LedgerError(
                f"{where} is a person's reading and stands {state}; a reading stands uncovered, "
                f"with the reason naming who reads it and where ({CITATION})."
            )
        check = _check(entry["check"], where) if "check" in entry else None
        if (check is not None) != (form == CHECK_FORM):
            raise LedgerError(
                f"{where} is of form {form!r} and {'carries' if check else 'carries no'} check; "
                f"a check is carried exactly where the form is `check` ({CITATION})."
            )
        if "test" in entry and form in (CHECK_FORM, READING_FORM):
            raise LedgerError(f"{where} is of form {form!r} and carries a test; only a `test` "
                              f"criterion is read by a test ({CITATION}).")
        briefed = entry.get("briefed")
        if "briefed" in entry and (not isinstance(briefed, list) or not all(
                isinstance(path, str) and path.strip() for path in briefed)):
            raise LedgerError(f"{where}'s `briefed` is not a list of paths ({CITATION}).")
        test = _test(entry["test"], where) if "test" in entry else None
        if state in (FAILING, PASSING) and check is not None:
            evidence = _evidence(entry.get("evidence"), where, f"c{index + 1}", text)
            ran = [reader.as_text(command.get("command"))
                   for command in reader.as_blocks(evidence.get("commands"))]
            if ran != [check.get("command")] or evidence.get("files") != []:
                raise LedgerError(
                    f"{where}'s evidence ran {ran}, not its check; a check's state is read off "
                    f"that check and nothing else ({CITATION})."
                )
            statuses = _statuses(evidence)
            if (state == PASSING) != all(status == 0 for status in statuses):
                raise LedgerError(
                    f"{where} reads {state} over evidence whose commands exited {statuses}; the "
                    f"state is the evidence's, never written over it ({CITATION})."
                )
        elif state in (FAILING, PASSING):
            evidence = _evidence(entry.get("evidence"), where, f"c{index + 1}", text)
            if test is None or not isinstance(test.get("confirmed"), dict):
                raise LedgerError(
                    f"{where} reads {state} with no confirmed test; a criterion moves to failing "
                    f"or passing only on a test whose red was observed and which a test critic "
                    f"confirmed ({CITATION})."
                )
            ran = [reader.as_text(command.get("command"))
                   for command in reader.as_blocks(evidence.get("commands"))]
            if ran != [test.get("command")] or evidence.get("files") != test.get("files"):
                raise LedgerError(
                    f"{where}'s evidence ran {ran} over other files than its confirmed test; "
                    f"a state is read off that same test and nothing else ({CITATION})."
                )
            statuses = _statuses(evidence)
            if (state == PASSING) != all(status == 0 for status in statuses):
                raise LedgerError(
                    f"{where} reads {state} over evidence whose commands exited {statuses}; the "
                    f"state is the evidence's, never written over it ({CITATION})."
                )
        elif "evidence" in entry:
            raise LedgerError(f"{where} carries evidence but is {state} ({CITATION}).")
    return value


def load(path: str, item: str) -> reader.Block:
    """The ledger at `path`, held to the format and to being `item`'s."""
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError as error:
        raise Unreadable(f"no ledger is kept at {path}; `init` opens one ({CITATION}).") from error
    except (OSError, ValueError) as error:
        raise Unreadable(f"the ledger at {path} could not be read: {error}") from error
    try:
        ledger = validate(reader.as_value(loaded))
    except (ValueError, LedgerError) as error:
        raise Malformed(f"the ledger at {path} does not hold to the format: {error}") from error
    if ledger.get("item") != item:
        raise Malformed(
            f"the ledger at {path} is item {ledger.get('item')!r}'s, read as item {item!r}'s "
            f"({CITATION})."
        )
    return ledger


def save(path: str, ledger: reader.Block) -> None:
    """Write the ledger whole, held to the format first, replacing the file in one step."""
    validate(ledger)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".json")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(ledger, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(scratch, path)


def _criterion(ledger: reader.Block, ident: str) -> reader.Block:
    for entry in reader.as_blocks(ledger.get("criteria")):
        if entry.get("id") == ident:
            return entry
    held = ", ".join(reader.as_text(entry.get("id")) for entry in reader.as_blocks(ledger.get("criteria")))
    raise LedgerError(f"the ledger carries no criterion {ident!r}; it carries {held} ({CITATION}).")


# --- the operations ---------------------------------------------------------


def init(path: str, item: str, texts: list[str]) -> reader.Block:
    """Open the item's ledger with every criterion `stated`.

    ⛔ An existing ledger is never reopened: reopening is what would reset the
    iteration count and drop the evidence, which is the window boundary
    resetting a budget by another route.
    """
    criteria: list[reader.Value] = []
    for index, text in enumerate(texts):
        criteria.append({"id": f"c{index + 1}", "text": _text(text, f"criterion {index + 1}"),
                         "state": STATED})
    ledger: reader.Block = {"format": FORMAT, "item": item, "iterations": 0, "criteria": criteria}
    with _locked(path):
        if os.path.exists(path):
            raise LedgerError(
                f"a ledger is already kept for item {item} at {path}; it is never reopened, since "
                f"reopening resets the iteration count ({CITATION})."
            )
        save(path, ledger)
    return ledger


def _tail(output: bytes) -> str:
    lines = output.decode("utf-8", "replace").rstrip("\n").splitlines()
    return "\n".join(lines[-OUTPUT_LINES:])


def run_evidence(root: str, config: str, commands: list[str],
                 timeout: float | None = None) -> reader.Block:
    """Run each command in `root` and bind what came back to the tree it ran against.

    ⛔ The binding is read before and after the run, and evidence over a tree
    that changed under it is refused: it would be evidence about no one state.
    """
    if not commands:
        raise LedgerError(f"evidence runs one command or more ({CITATION}).")
    before = binding(root, config)
    ran: list[reader.Value] = []
    for command in commands:
        _text(command, "a command")
        try:
            done = subprocess.run(command, shell=True, cwd=root, capture_output=True,
                                  timeout=timeout, check=False)
            status, output = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired as expired:
            status = 124
            output = (expired.stdout or b"") + (expired.stderr or b"") + b"\n(timed out)"
        ran.append({"command": command, "status": status, "output": _tail(output)})
    after = binding(root, config)
    moved = stale_by(before, after)
    if moved:
        raise LedgerError(
            f"the tree's {', '.join(moved)} changed while the commands ran, so the evidence is "
            f"about no one state of it; nothing was recorded ({CITATION})."
        )
    return {**before, "commands": ran, "taken": _now()}


def _shell(root: str, command: str, environ: dict[str, str] | None, extra: dict[str, str],
           timeout: float | None) -> tuple[int, bytes]:
    try:
        done = subprocess.run(command, shell=True, cwd=root, capture_output=True,
                              env={**(os.environ if environ is None else environ), **extra},
                              timeout=timeout, check=False)
        return done.returncode, done.stdout + done.stderr
    except subprocess.TimeoutExpired as expired:
        return TIMED_OUT, (expired.stdout or b"") + (expired.stderr or b"") + b"\n(timed out)"


def observed_evidence(root: str, resolved: reader.Config, command: str,
                      files: list[reader.Value], stated: Stated, shell: dict[str, str] | None,
                      search: str | None, timeout: float | None) -> reader.Block:
    _text(command, "a command")
    config = config_digest(resolved)
    before = binding(root, config)
    tests = [reader.as_text(reader.as_block(held).get("path")) for held in files]
    (status, raw), inputs = observe(
        root, resolved, command, tests, before["worktree"] == CLEAN_WORKTREE, stated, search,
        lambda extra: _shell(root, command, shell, extra, timeout))
    moved = stale_by(before, binding(root, config))
    if moved:
        raise LedgerError(
            f"the tree's {', '.join(moved)} changed while the command ran, so the evidence is "
            f"about no one state of it; nothing was recorded ({CITATION})."
        )
    evidence: reader.Block = {
        **before, "commands": [{"command": command, "status": status, "output": _tail(raw)}],
        "taken": _now(), "inputs": inputs}
    if shell is not None:
        evidence["run"] = ran_as(top(root), shell, raw.decode("utf-8", "replace"))
    return evidence


def _evidence_for(root: str, config: str, resolved: reader.Config | None, command: str,
                  files: list[reader.Value], stated: Stated, timeout: float | None,
                  prior: reader.Block) -> reader.Block:
    if resolved is None:
        return run_evidence(root, config, [command], timeout)
    search = os.environ.get("PATH")
    try:
        refuse_live(resolved, command)
    except QAError:
        evidence = observed_evidence(root, resolved, command, files, stated, None, search, timeout)
        return {**evidence, "inputs": {"unknown": REACHES_OUT}}
    shell = handed(resolved, dict(os.environ))
    withheld = reader.as_block(prior.get("withheld"))
    asked = [one.get("command") for one in reader.as_blocks(prior.get("commands"))]
    first: reader.Block | None = None
    if asked != [command] or withheld.get("inherited") != sorted(shell):
        first = observed_evidence(root, resolved, command, files, stated, shell,
                                  handed_search(resolved, search), timeout)
        ran = reader.as_block(first.get("run"))
        count = ran.get("executed")
        shown = isinstance(count, int) and count > 0 and not ran.get("skipped")
        if set(shell) == set(os.environ) or _statuses(first) == [TIMED_OUT] \
                or (_statuses(first) == [0] and shown):
            return first
        withheld = {"inherited": [*sorted(shell)], "status": _statuses(first)[0],
                    "executed": count,
                    "output": reader.as_blocks(first.get("commands"))[0].get("output")}
    own = observed_evidence(root, resolved, command, files, stated, None, search, timeout)
    if first is not None and _statuses(first) == _statuses(own) == [0] and _same_cases(first, own):
        return first
    return {**own, "withheld": withheld}


def _same_cases(first: reader.Block, own: reader.Block) -> bool:
    ran = reader.as_block(first.get("run"))
    count, skipped = counts(reader.as_text(reader.as_blocks(own.get("commands"))[0].get("output")))
    return count is not None and count > 0 and (count, skipped) == (ran.get("executed"),
                                                                    ran.get("skipped"))


def readable_by(entry: reader.Block, root: str) -> tuple[str, list[reader.Value]] | None:
    if entry.get("form") == CHECK_FORM:
        return reader.as_text(reader.as_block(entry.get("check")).get("command")), []
    test = reader.as_block(entry.get("test"))
    if not isinstance(test.get("confirmed"), dict):
        return None
    try:
        held = _registered(entry, root, reader.as_text(entry.get("id")))
    except LedgerError:
        return None
    return reader.as_text(held.get("command")), reader.as_list(held.get("files"))


def one_run(entry: reader.Block, command: str, now: reader.Block, shell: dict[str, str]
            ) -> reader.Block | None:
    evidence = reader.as_block(entry.get("evidence"))
    ran = reader.as_block(evidence.get("run"))
    commands = [held.get("command") for held in reader.as_blocks(evidence.get("commands"))]
    count = ran.get("executed")
    if entry.get("state") != PASSING or commands != [command] or stale_by(evidence, now) \
            or reader.as_block(ran.get("environment")).get("inherited") != sorted(shell) \
            or not passes(0, count if isinstance(count, int) else None,
                          reader.as_list(ran.get("skipped"))):
        return None
    return evidence


def write_passing(ledger: reader.Block, ident: str, evidence: reader.Block,
                  files: list[reader.Value]) -> None:
    entry = _criterion(ledger, ident)
    entry.pop("reason", None)
    entry["evidence"] = {"criterion": ident, "text": text_digest(reader.as_text(entry.get("text"))),
                         **evidence, "files": files}
    entry["state"] = PASSING
    validate(ledger)


def missed(findings: reader.Block) -> list[reader.Value]:
    """What a refused test failed to encode: each firing finding whose probe reproduced.

    Read off the exit status each run gave and never off the binding, since the
    test it was about is gone by the time its successor is briefed. ⛔ A dormant
    finding is not handed on: it names a defect the tree does not have, and a
    writer briefed with every mutation a critic can think of writes a test
    hardened against code nobody wrote, round after round.
    """
    return [{"claim": finding.get("claim"), "where": finding.get("where")}
            for finding in reader.as_blocks(findings.get("findings"))
            if critic.reproduced(finding) and finding.get("firing") is not False]


def _own_paths(entry: reader.Block) -> set[str]:
    """Every path this criterion's briefs handed out or its registered test holds."""
    held = {reader.as_text(path) for path in reader.as_texts(entry.get("briefed") or [])}
    test = reader.as_block(entry.get("test"))
    held |= {reader.as_text(file.get("path")) for file in reader.as_blocks(test.get("files"))}
    return {path for path in held if path}


def _form_is_test(entry: reader.Block, ident: str, act: str, unclassified: bool = False) -> None:
    """Refuse `act` over a criterion not classified as read by a test.

    `unclassified` admits a criterion nobody classified: the brief is where
    classification is required, since it is what dispatches a writer, and a test
    registered without one was written by no writer this carrier briefed.
    """
    form = entry.get("form")
    if form == TEST_FORM or (form is None and unclassified):
        return
    if form is None:
        raise LedgerError(
            f"criterion {ident} is not classified; `classify` says first whether it is read by a "
            f"test, by a check the repository already runs, or by a person, and only a test "
            f"criterion {act} ({CITATION})."
        )
    raise LedgerError(f"criterion {ident} is of form {form!r}; only a test criterion {act} "
                      f"({CITATION}).")


def comment_rule(skills_root: str) -> str:
    try:
        return surface.whole_unit(COMMENT_RULE, skills_root)
    except LookupError as error:
        raise LedgerError(f"the rule on comments in code cannot be handed over: {error} "
                          f"({CITATION}).") from error


def brief(ledger: reader.Block, ident: str, interface: str, root: str,
          paths: list[str], previous: list[reader.Value] | None = None, *,
          asked: list[str] | None = None, skills_root: str = ".") -> reader.Block:
    """What the test writer is handed for one criterion, and nothing of the implementation.

    The criterion is the ledger's own text, verbatim. ⛔ Each path is a file the
    tree does not hold yet, or one this criterion's own earlier brief or test
    holds, which `hand_out` gives back before the writer runs: the writer holds no
    tool that reads, so it can only create a file. Where a test was refused, what
    its critic reproduced firing goes with the brief, so the next test is written
    against what the last one missed. The surface's rule on comments in code goes
    with every brief, beside each comment somebody asked for.
    """
    entry = _criterion(ledger, ident)
    _form_is_test(entry, ident, "is briefed to a test writer")
    _text(interface, "the interface statement")
    if not paths:
        raise LedgerError(f"the writer is handed one path or more to write ({CITATION}).")
    tree = top(root)
    own = _own_paths(entry)
    others: set[str] = set()
    for other in reader.as_blocks(ledger.get("criteria")):
        if other.get("id") != ident:
            others |= _own_paths(other)
    write: list[reader.Value] = []
    for given in paths:
        relative = _inside(root, given)
        if relative in others:
            raise LedgerError(
                f"{relative} is a path another criterion's brief or test holds; a path is one "
                f"criterion's, so giving it back never removes another's test ({CITATION})."
            )
        if os.path.lexists(os.path.join(tree, relative)) and relative not in own:
            raise LedgerError(
                f"{relative} already exists and is not a path this criterion's own brief or test "
                f"holds; the test writer reads nothing, so it writes only a file the tree does "
                f"not hold yet or one the carrier gives back ({CITATION})."
            )
        write.append(relative)
    handed: reader.Block = {"item": ledger.get("item"), "criterion": ident,
                            "text": entry.get("text"), "interface": interface, "write": write,
                            "comments": {"rule": comment_rule(skills_root),
                                         "asked": [*(asked or [])]}}
    if previous:
        handed["missed"] = [*previous]
    return handed


def hand_out(path: str, item: str, ident: str, interface: str, root: str,
             paths: list[str], previous: list[reader.Value] | None = None, *,
             asked: list[str] | None = None, skills_root: str = ".") -> reader.Block:
    """Brief the writer, giving back the criterion's own paths it is to write again.

    ⛔ Only a path this criterion's earlier brief handed out, or its registered
    test holds, is removed, and only once every path of the brief is admitted.
    Removing a registered test's file drops the registration with its evidence:
    a test written again is a new test, read only off its own red.
    """
    tree = top(root)
    with _locked(path):
        ledger = load(path, item)
        handed = brief(ledger, ident, interface, root, paths, previous,
                       asked=asked, skills_root=skills_root)
        entry = _criterion(ledger, ident)
        test_files = {reader.as_text(file.get("path"))
                      for file in reader.as_blocks(reader.as_block(entry.get("test")).get("files"))}
        write = [reader.as_text(relative) for relative in reader.as_texts(handed.get("write") or [])]
        replaced: list[reader.Value] = []
        for relative in write:
            full = os.path.join(tree, relative)
            if os.path.lexists(full):
                os.remove(full)
                replaced.append(relative)
        if test_files & set(write) and "test" in entry:
            for dropped in ("test", "evidence"):
                entry.pop(dropped, None)
            if entry.get("state") in (FAILING, PASSING):
                entry["state"] = STATED
        held = [reader.as_text(given) for given in reader.as_texts(entry.get("briefed") or [])]
        entry["briefed"] = [*held, *[relative for relative in write if relative not in held]]
        save(path, ledger)
    if replaced:
        handed["replaced"] = replaced
    return handed


def _export(root: str, commit: str, where: str) -> None:
    """The tree at `commit`, written out under `where` without registering a work tree."""
    archive = _git(top(root), "archive", "--format=tar", commit)
    with tarfile.open(fileobj=io.BytesIO(archive)) as held:
        if hasattr(tarfile, "data_filter"):
            held.extractall(where, filter="data")
        else:  # pragma: no cover -- a Python older than the filter
            held.extractall(where)


def observe_red(root: str, config: str, files: list[reader.Value], command: str,
                base: str | None = None, timeout: float | None = None) -> reader.Block:
    """Run the test where its behaviour is absent, and return the red it gave.

    Without `base`, at the tree as it stands, which is where a test written
    before the work reddens. With it, at the commit the item's branch shares with
    `base`, the test's files laid over it, which is where a test written after
    the work reddens: the order a test is written in is the implementing leg's,
    and either one has a place its red is observed. ⛔ A run that exited zero, or
    timed out, observed no red, and nothing is registered.
    """
    _text(command, "the test's command")
    tree = top(root)
    offset = os.path.relpath(os.path.realpath(root), os.path.realpath(tree))
    with tempfile.TemporaryDirectory() as scratch:
        if base is None:
            at, commit, cwd = "head", head(root), root
            before = binding(root, config)
        else:
            at = "base"
            commit = _git(tree, "merge-base", "HEAD", base).decode("ascii").strip()
            _export(root, commit, scratch)
            for entry in reader.as_blocks(files):
                relative = reader.as_text(entry.get("path"))
                target = os.path.join(scratch, relative)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(os.path.join(tree, relative), "rb") as source, \
                        open(target, "wb") as out:
                    out.write(source.read())
            cwd = os.path.join(scratch, offset) if offset != os.curdir else scratch
            before = None
        try:
            done = subprocess.run(command, shell=True, cwd=cwd, capture_output=True,
                                  timeout=timeout, check=False)
        except subprocess.TimeoutExpired as expired:
            raise LedgerError(
                f"the test timed out at the {at} after {expired.timeout}s; a run that settled "
                f"nothing observed no red, and nothing was registered ({CITATION})."
            ) from expired
    if before is not None and stale_by(before, binding(root, config)):
        raise LedgerError(f"the tree changed while the test ran, so its red is about no one "
                          f"state of it; nothing was registered ({CITATION}).")
    if done.returncode == 0:
        raise LedgerError(
            f"the test exited 0 at the {at} ({commit[:12]}), so no red was observed; a test is "
            f"registered only on a red, taken where its behaviour is absent -- at the head "
            f"before the work, or at the base after it ({CITATION})."
        )
    return {"at": at, "commit": commit, "status": done.returncode,
            "output": _tail(done.stdout + done.stderr), "taken": _now()}


def command_names(root: str, command: str, files: list[reader.Value]) -> None:
    """Refuse a command that is not bound to the test's files.

    ⛔ The command has to name one of the files, and every untracked file it
    names has to be one of them. An untracked file is where a test lives, and
    one the command runs without registering could be edited after the red and
    the confirmation while `record` still read the result as that same test. A
    tracked file it names is bound by the head instead.
    """
    registered = {reader.as_text(reader.as_block(held).get("path")) for held in files}
    tree = top(root)
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    named: set[str] = set()
    for word in words:
        full = os.path.realpath(word if os.path.isabs(word) else os.path.join(root, word))
        relative = os.path.relpath(full, os.path.realpath(tree))
        if relative.split(os.sep)[0] == os.pardir or not os.path.isfile(full):
            continue
        tracked = subprocess.run(["git", "-C", tree, "ls-files", "--error-unmatch", "--", relative],
                                 capture_output=True, check=False).returncode == 0
        if relative in registered:
            named.add(relative)
        elif not tracked:
            raise LedgerError(
                f"the command runs {relative}, an untracked file the test does not register; it "
                f"could change after the red unseen, so it is registered with `--file` or not run "
                f"({CITATION})."
            )
    if not named:
        raise LedgerError(f"the command names none of the test's files {sorted(registered)}; a "
                          f"test's command runs the test ({CITATION}).")


def register_test(path: str, item: str, ident: str, root: str, files: list[reader.Value],
                  command: str, red: reader.Block) -> reader.Block:
    """Register the criterion's test over the red it gave.

    ⛔ The files are read again under the lock and refused where they moved
    since the red, and registering drops any earlier confirmation and evidence:
    they were about another test, and a state is read only off this one.
    """
    command_names(root, command, files)
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        _form_is_test(entry, ident, "registers a test", unclassified=True)
        now = file_digests(root, [reader.as_text(reader.as_block(held).get("path"))
                                  for held in files])
        if now != files:
            raise LedgerError(f"the test's files changed after its red was observed; nothing was "
                              f"registered ({CITATION}).")
        for dropped in ("reason", "evidence"):
            entry.pop(dropped, None)
        entry["state"] = STATED
        entry["test"] = {"files": files, "command": command, "red": red}
        save(path, ledger)
    return entry


def _registered(entry: reader.Block, root: str, ident: str) -> reader.Block:
    """The criterion's test, refused where none is registered or its files moved since."""
    test = entry.get("test")
    if not isinstance(test, dict):
        raise LedgerError(
            f"criterion {ident} has no registered test; `test` registers one on its observed red "
            f"({CITATION})."
        )
    held = reader.as_block(test)
    files = reader.as_blocks(held.get("files"))
    now = file_digests(root, [reader.as_text(entry.get("path")) for entry in files])
    if now != held.get("files"):
        raise LedgerError(
            f"criterion {ident}'s test files changed since its red was observed; a changed test "
            f"is a new test, registered again on its own red ({CITATION})."
        )
    return held


def confirm(path: str, item: str, ident: str, root: str, findings: reader.Block) -> reader.Block:
    """Record the test critic's pass over the criterion's test, where that pass counted nothing.

    ⛔ Refused unless the pass is the critic's `test` use, read at the head the
    tree stands at, with every probe run at the tree's state now and none of
    them counted firing. A probe left unrun is no confirmation: an unrun probe
    counts nothing, and a pass that never ran its probes would confirm by omission.
    A reproduced finding the critic states dormant -- a mutation the test would
    miss, where the tree has no such defect -- is kept on the confirmation and
    does not refuse it: a critic can always name one more, so a confirmation
    waiting on none never comes.
    """
    if findings.get("use") != "test":
        raise LedgerError(f"the findings are the critic's {findings.get('use')!r} use; a test is "
                          f"confirmed only by the `test` use (§ 45, {CITATION}).")
    if findings.get("criterion") != ident:
        raise LedgerError(
            f"the critic's pass judged criterion {findings.get('criterion')!r}, not {ident}; one "
            f"pass confirms the one criterion's test it names ({CITATION})."
        )
    tally = critic.tally(findings, root)
    if not tally.get("read_at_this_head"):
        raise LedgerError(
            f"the critic read at {findings.get('head')!r}, not at the head the tree stands at; "
            f"it confirmed another state of the test ({CITATION})."
        )
    unrun = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("unreproduced"))
             if entry.get("why") == "probe not run"]
    stale = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(tally.get("stale"))]
    if unrun or stale:
        raise LedgerError(
            f"the critic's probes {unrun + stale} were not run at the tree's state now; "
            f"`critic.py reproduce` runs them before a pass can confirm anything ({CITATION})."
        )
    counted = reader.as_blocks(tally.get("counted"))
    firing = [reader.as_text(entry.get("id")) for entry in counted
              if entry.get("firing") is not False]
    if firing:
        raise LedgerError(
            f"the test critic's firing findings {firing} reproduced against this test, so it is "
            f"not confirmed: write it again from the criterion ({CITATION})."
        )
    dormant: list[reader.Value] = [
        {"id": reader.as_text(entry.get("id")), "claim": reader.as_text(entry.get("claim")),
         "dormancy": reader.as_text(entry.get("dormancy"))} for entry in counted]
    digest = hashlib.sha256(json.dumps(findings, sort_keys=True).encode("utf-8")).hexdigest()
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        _form_is_test(entry, ident, "is confirmed", unclassified=True)
        test = _registered(entry, root, ident)
        confirmation: reader.Block = {"findings": digest, "head": head(root),
                                      "worktree": worktree_digest(root), "taken": _now()}
        if dormant:
            confirmation["dormant"] = dormant
        test["confirmed"] = confirmation
        save(path, ledger)
    return entry


def record(path: str, item: str, ident: str, root: str, config: str,
           timeout: float | None = None, resolved: reader.Config | None = None,
           stated: Stated = Stated()) -> reader.Block:
    """Run the criterion's confirmed test, and record what it exited as the criterion's state.

    ⛔ Refused where the criterion has no test, where its test was never
    confirmed, and where the test's files moved since: `failing` is reached only
    over a confirmed test, and `passing` only over that same test green at the
    head the evidence is bound to. A criterion of form `check` is read by the
    check the repository already runs instead, with no red and no critic: the
    check was not written from this item's implementation, so there is nothing
    for a red or a critic to tell apart.
    """
    held = _criterion(load(path, item), ident)
    if held.get("form") == CHECK_FORM:
        return _record_check(path, item, ident, root, config, held, timeout, resolved, stated)
    test = _registered(held, root, ident)
    if not isinstance(test.get("confirmed"), dict):
        raise LedgerError(
            f"criterion {ident}'s test was never confirmed; a criterion moves to failing or "
            f"passing only on a test a test critic confirmed (`confirm`, {CITATION})."
        )
    evidence = _evidence_for(root, config, resolved, reader.as_text(test.get("command")),
                             reader.as_list(test.get("files")), stated, timeout,
                             reader.as_block(held.get("evidence")))
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        if entry.get("test") != test:
            raise LedgerError(f"criterion {ident}'s test was registered again while it ran; "
                              f"nothing was recorded ({CITATION}).")
        entry.pop("reason", None)
        entry["evidence"] = {"criterion": ident,
                             "text": text_digest(reader.as_text(entry.get("text"))),
                             **evidence, "files": test.get("files")}
        entry["state"] = PASSING if all(status == 0 for status in _statuses(evidence)) else FAILING
        save(path, ledger)
    return entry


def _record_check(path: str, item: str, ident: str, root: str, config: str,
                  held: reader.Block, timeout: float | None, resolved: reader.Config | None,
                  stated: Stated) -> reader.Block:
    """Run the criterion's check and record what it exited as the criterion's state."""
    check = reader.as_block(held.get("check"))
    command = reader.as_text(check.get("command"))
    evidence = _evidence_for(root, config, resolved, command, [], stated, timeout,
                             reader.as_block(held.get("evidence")))
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        if entry.get("check") != check:
            raise LedgerError(f"criterion {ident}'s check was classified again while it ran; "
                              f"nothing was recorded ({CITATION}).")
        entry["evidence"] = {"criterion": ident,
                             "text": text_digest(reader.as_text(entry.get("text"))),
                             **evidence, "files": []}
        entry["state"] = PASSING if all(status == 0 for status in _statuses(evidence)) else FAILING
        save(path, ledger)
    return entry


def classify(path: str, item: str, ident: str, form: str, command: str | None = None,
             source: str | None = None, reason: str | None = None) -> reader.Block:
    """Say which form the criterion is read in, before any writer is briefed for it.

    ⛔ A `check` names the command the repository already runs and where it runs
    it; a `reading` names, as its reason, who reads it and where, and stands
    uncovered. Classifying again drops what the earlier form left -- its test,
    its check and its evidence -- since none of it reads the criterion any more.
    """
    if form not in FORMS:
        raise LedgerError(f"the form {form!r} is not one of {', '.join(FORMS)} ({CITATION}).")
    if form == CHECK_FORM and not ((command or "").strip() and (source or "").strip()):
        raise LedgerError(
            f"a check names the command the repository already runs and where it runs it "
            f"(`--command`, `--source`); criterion {ident} carries no check without both "
            f"({CITATION})."
        )
    if form == READING_FORM and not (reason or "").strip():
        raise LedgerError(
            f"a person's reading stands uncovered with a reason naming who reads it and where; "
            f"criterion {ident} carries none ({CITATION})."
        )
    if form != CHECK_FORM and (command or source):
        raise LedgerError(f"`--command` and `--source` name a check, and criterion {ident} is "
                          f"classified {form!r} ({CITATION}).")
    if form != READING_FORM and reason:
        raise LedgerError(f"`--reason` is a reading's, and criterion {ident} is classified "
                          f"{form!r}; `uncover` stands a test criterion with no test form "
                          f"({CITATION}).")
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        previous = entry.get("form")
        # ⛔ A first classification as `test` keeps what the criterion already holds: a test
        # registered before it was classified is still the test that reads it.
        if form != TEST_FORM or previous not in (None, TEST_FORM):
            for dropped in ("test", "check", "evidence", "reason"):
                entry.pop(dropped, None)
            entry["state"] = STATED
        entry["form"] = form
        if form == CHECK_FORM:
            entry["check"] = {"command": (command or "").strip(), "source": (source or "").strip()}
        elif form == READING_FORM:
            entry["state"] = UNCOVERED
            entry["reason"] = (reason or "").strip()
        save(path, ledger)
    return entry


def check_writer(text: str) -> list[str]:
    """Every reason the test writer's definition is refused; empty where it holds."""
    return critic.check_agent(text, WRITER_TOOLS, "the test writer", "writing", CITATION)


def uncover(path: str, item: str, ident: str, reason: str) -> reader.Block:
    """Stand a criterion with no test form as uncovered, with the reason it has none."""
    if not reason.strip():
        raise LedgerError(
            f"criterion {ident} cannot stand as uncovered with no written reason ({CITATION})."
        )
    with _locked(path):
        ledger = load(path, item)
        entry = _criterion(ledger, ident)
        if entry.get("form") == CHECK_FORM:
            raise LedgerError(
                f"criterion {ident} is read by the check {reader.as_block(entry.get('check'))}; "
                f"`classify` it again before standing it uncovered ({CITATION})."
            )
        entry.pop("evidence", None)
        entry["state"] = UNCOVERED
        entry["reason"] = reason
        save(path, ledger)
    return entry


def iterate(path: str, item: str) -> int:
    """Count one more iteration spent on the item's goal, and return the count."""
    with _locked(path):
        ledger = load(path, item)
        held = ledger.get("iterations")
        count = (held if isinstance(held, int) else 0) + 1
        ledger["iterations"] = count
        ledger["last_iteration"] = _now()
        save(path, ledger)
    return count


GRADED_FAILING, UNGRADED = "failing", "ungraded"


def test_paths(ledger: reader.Block) -> list[str]:
    """Every file of every registered test, relative to the tree's top, each once."""
    paths: set[str] = set()
    for entry in reader.as_blocks(ledger.get("criteria")):
        test = reader.as_block(entry.get("test"))
        for held in reader.as_blocks(test.get("files")):
            paths.add(reader.as_text(held.get("path")))
    return sorted(path for path in paths if path)


def grade(ledger: reader.Block, root: str, config: str,
          timeout: float | None = None) -> reader.Block:
    """Run every confirmed test in `root` and count the criteria the tree holds, writing nothing.

    ⛔ What § 50 grades an attempt by: the ledger's own checks, run in the attempt's tree, and
    never a judgement of its work. ⛔ Nothing is recorded -- the ledger is one file for every tree
    of the repository, and evidence taken in a tree the pipeline then removes is evidence about no
    state anything reads. A criterion standing uncovered holds in every tree alike; one whose test
    files the tree changed grades as failing, since a changed test is a new test; one with no
    confirmed test is ungraded and named.
    """
    rows: list[reader.Value] = []
    held = 0
    ungraded: list[reader.Value] = []
    for entry in reader.as_blocks(ledger.get("criteria")):
        ident = reader.as_text(entry.get("id"))
        if entry.get("state") == UNCOVERED:
            rows.append({"id": ident, "reading": UNCOVERED})
            held += 1
            continue
        if entry.get("form") == CHECK_FORM:
            command = reader.as_text(reader.as_block(entry.get("check")).get("command"))
            statuses = _statuses(run_evidence(root, config, [command], timeout))
            passed = all(status == 0 for status in statuses)
            held += 1 if passed else 0
            rows.append({"id": ident, "reading": PASSING if passed else GRADED_FAILING,
                         "status": statuses[0] if statuses else None})
            continue
        test = reader.as_block(entry.get("test"))
        if not isinstance(test.get("confirmed"), dict):
            ungraded.append(ident)
            rows.append({"id": ident, "reading": UNGRADED,
                         "why": "no confirmed test is registered for it"})
            continue
        try:
            registered = _registered(entry, root, ident)
            evidence = run_evidence(root, config, [reader.as_text(registered.get("command"))],
                                    timeout)
        except LedgerError as error:
            rows.append({"id": ident, "reading": GRADED_FAILING, "why": str(error)})
            continue
        passed = all(status == 0 for status in _statuses(evidence))
        held += 1 if passed else 0
        rows.append({"id": ident, "reading": PASSING if passed else GRADED_FAILING,
                     "status": _statuses(evidence)[0] if _statuses(evidence) else None})
    return {"item": ledger.get("item"), "at": head(root), "criteria": rows, "held": held,
            "of": len(rows), "ungraded": ungraded}


def read(ledger: reader.Block, now: reader.Block, later: Later | None = None) -> reader.Block:
    """Every criterion's reading at the binding `now`, and whether the ledger holds."""
    readings: list[reader.Value] = []
    open_ids: list[reader.Value] = []
    for entry in reader.as_blocks(ledger.get("criteria")):
        state = reader.as_text(entry.get("state"))
        reading: reader.Block = {"id": entry.get("id"), "text": entry.get("text"), "stored": state}
        if "form" in entry:
            reading["form"] = entry.get("form")
        if "check" in entry:
            reading["check"] = entry.get("check")
        evidence = reader.as_block(entry.get("evidence"))
        if state in (FAILING, PASSING):
            moved = stale_by(evidence, now)
            reading["reading"] = STALE if moved else state
            reading["taken_at"] = evidence.get("head")
            if moved and later is not None and state == PASSING:
                standing = later.standing(evidence, now)
                if standing.holds:
                    reading["reading"] = PASSING
                    reading["held_at"] = now.get("head")
                elif standing.unknown:
                    reading["inputs_unknown"] = standing.unknown
                else:
                    reading["changed"] = [*standing.changed]
            if reading["reading"] == STALE:
                reading["moved"] = [*moved]
            withheld = reader.as_block(evidence.get("withheld"))
            if withheld:
                reading["withheld"] = {part: withheld.get(part) for part in ("status", "executed")}
        else:
            reading["reading"] = state
        if state == UNCOVERED:
            reading["reason"] = entry.get("reason")
        if reading["reading"] not in HOLDING:
            open_ids.append(entry.get("id"))
        readings.append(reading)
    return {
        "item": ledger.get("item"),
        "iterations": ledger.get("iterations"),
        "at": {**now},
        "criteria": readings,
        "open": open_ids,
        "holds": not open_ids,
    }


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    """One text argument of the command line, None where it was not given."""
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _args(args: argparse.Namespace, name: str) -> list[str]:
    """A repeated text argument of the command line, empty where it was not given."""
    given: object = getattr(args, name, None)
    if not isinstance(given, list):
        return []
    held: list[object] = given
    return [entry for entry in held if isinstance(entry, str)]


def _print(answer: reader.Block) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


# The subcommands that write the ledger, each refused to a session not holding the item's claim.
WRITES = ("init", "classify", "brief", "test", "confirm", "record", "uncover", "iterate")


def add_stated(command: argparse.ArgumentParser) -> None:
    command.add_argument("--self-contained", action="store_true",
                         help="state that the command starts everything it drives and builds it "
                              "from the tree, keeping nothing from an earlier run and cloning no "
                              "file; without it the evidence holds at this commit alone")
    command.add_argument("--input", action="append", default=None,
                         help="a file the run depends on beyond what it is seen to read")
    command.add_argument("--key", action="append", default=None,
                         help="a configuration key the run depends on beyond those the carrier "
                              "applies")


def stated_of(args: argparse.Namespace) -> Stated:
    whole: object = getattr(args, "self_contained", False)
    return Stated(whole is True, tuple(_args(args, "input")), tuple(_args(args, "key")))


def build_parser() -> argparse.ArgumentParser:
    """The command line. ⚠️ The subcommand's dest is `operation`, never `command`, which
    `record --command` writes."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("form")
    writer = sub.add_parser("writer")
    writer.add_argument("--file", default=WRITER, help="the test writer's definition to hold")
    for name in ("path", "init", "classify", "brief", "test", "confirm", "record", "uncover",
                 "iterate", "read", "grade"):
        command = sub.add_parser(name)
        command.add_argument("--item", required=True)
        command.add_argument("--root", default=".", help="the tree the item's work is in")
        if name == "init":
            command.add_argument("--criterion", action="append", required=True,
                                 help="a criterion as the item states it, once per criterion")
        if name in ("classify", "brief", "test", "confirm", "record", "uncover"):
            command.add_argument("--criterion", required=True, help="the criterion's id")
        if name == "classify":
            command.add_argument("--form", required=True, choices=FORMS,
                                 help="test: a writer writes its test; check: a check the "
                                      "repository already runs; reading: a person's")
            command.add_argument("--command", default=None,
                                 help="for a check: the command the repository already runs")
            command.add_argument("--source", default=None,
                                 help="for a check: where the repository runs it")
            command.add_argument("--reason", default=None,
                                 help="for a reading: who reads it, and where")
        if name == "brief":
            command.add_argument("--interface", required=True,
                                 help="a file stating how the behaviour is called, and no more")
            command.add_argument("--path", action="append", required=True,
                                 help="a file the writer is to create, once per file")
            command.add_argument("--findings", default=None,
                                 help="the test critic's findings over the test this one replaces")
            command.add_argument("--comment-asked", action="append", default=None,
                                 help="a comment the person, the item or a stated practice asks "
                                      "for, in its own words, once per ask")
        if name == "test":
            command.add_argument("--file", action="append", required=True,
                                 help="a file of the test, once per file")
            command.add_argument("--command", required=True, help="the command that runs it")
            command.add_argument("--base", default=None,
                                 help="observe the red at the commit shared with this ref")
        if name == "confirm":
            command.add_argument("--findings", required=True,
                                 help="the test critic's findings file, its probes run")
        if name == "record":
            add_stated(command)
        if name in ("test", "record", "grade"):
            command.add_argument("--timeout", type=float, default=None)
        if name == "uncover":
            command.add_argument("--reason", required=True)
    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    chosen = _arg(args, "operation")
    if chosen == "form":
        _print(FORM)
        return 0
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    if chosen == "writer":
        definition = _arg(args, "file") or WRITER
        try:
            with open(definition, encoding="utf-8") as handle:
                reasons = check_writer(handle.read())
        except (OSError, critic.Unreadable) as error:
            print(f"{definition}: {error}", file=sys.stderr)
            return 2
        _print({"file": definition, "holds": not reasons, "refused": [*reasons]})
        return 0 if not reasons else 1
    item, root = _arg(args, "item") or "", os.path.abspath(_arg(args, "root") or ".")
    timeout: object = getattr(args, "timeout", None)
    limit = timeout if isinstance(timeout, float) else None
    import test_plan

    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        path = path_for(resolved, root, item)
        ident = _arg(args, "criterion") or ""
        if chosen in WRITES:
            # ⛔ The ledger is one file for every tree of the repository, so a second session on a
            # claimed item is refused here rather than writing over the holder's (§ 10 → The
            # session holding a claim).
            import holder  # noqa: PLC0415 -- the one reader of the holder record

            try:
                holder.guard_write(root, item, f"`ledger.py {chosen}`")
            except holder.HolderError as error:
                raise LedgerError(str(error)) from error
        if chosen == "path":
            _print({"item": item, "path": path, "kept": os.path.exists(path)})
            return 0
        planned = test_plan.kept(resolved, root, item) \
            if chosen in ("init", "classify", "uncover", "read") else None
        if chosen == "init":
            texts = _args(args, "criterion")
            if planned is not None:
                stated_as: list[reader.Value] = [{"id": f"c{index}", "text": text}
                                                 for index, text in enumerate(texts, 1)]
                apart = test_plan.differs(planned, {"criteria": stated_as})
                if apart:
                    raise LedgerError(f"the test plan states other criteria: {'; '.join(apart)} "
                                      f"({CITATION}; § 47).")
            _print({"path": path, **init(path, item, texts)})
            return 0
        if chosen == "brief":
            interface = _arg(args, "interface") or ""
            try:
                with open(interface, encoding="utf-8") as handle:
                    stated = handle.read()
            except OSError as error:
                raise Unreadable(f"the interface statement {interface} could not be read: "
                                 f"{error}") from error
            refused_by = _arg(args, "findings")
            previous = missed(critic.load(refused_by)) if refused_by else None
            _print(hand_out(path, item, ident, stated, root, _args(args, "path"), previous,
                            asked=_args(args, "comment_asked"),
                            skills_root=resolved.skills_root))
            return 0
        if chosen == "classify":
            test_plan.hold_entry(planned, ident, {
                "id": ident, "state": STATED, "form": _arg(args, "form"),
                "check": {"command": _arg(args, "command"), "source": _arg(args, "source")},
                "reason": _arg(args, "reason")})
            _print(classify(path, item, ident, _arg(args, "form") or "", _arg(args, "command"),
                            _arg(args, "source"), _arg(args, "reason")))
            return 0
        if chosen == "uncover":
            test_plan.hold_entry(planned, ident, {"id": ident, "state": UNCOVERED})
            _print(uncover(path, item, ident, _arg(args, "reason") or ""))
            return 0
        if chosen == "iterate":
            _print({"item": item, "iterations": iterate(path, item)})
            return 0
        if chosen == "confirm":
            _criterion(load(path, item), ident)
            findings = critic.load(_arg(args, "findings") or "")
            _print(confirm(path, item, ident, root, findings))
            return 0
        config = config_digest(resolved)
        if chosen == "test":
            _criterion(load(path, item), ident)
            files = file_digests(root, _args(args, "file"))
            command = _arg(args, "command") or ""
            command_names(root, command, files)
            red = observe_red(root, config, files, command, _arg(args, "base"), limit)
            _print(register_test(path, item, ident, root, files, command, red))
            return 0
        if chosen == "record":
            entry = record(path, item, ident, root, config, limit, resolved, stated_of(args))
            _print(entry)
            return 0 if entry["state"] == PASSING else 1
        if chosen == "grade":
            graded = grade(load(path, item), root, config, limit)
            _print(graded)
            return 0 if graded["held"] == graded["of"] else 1
        held = load(path, item)
        answer = read(held, binding(root, config),
                      Later(root, resolved, os.environ.get("PATH")))
        if planned is not None:
            disagrees = test_plan.ledger_disagreements(planned, held)
            answer["disagrees"] = [*disagrees]
            answer["holds"] = answer["holds"] is True and not disagrees
        _print(answer)
        return 0 if answer["holds"] else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (Unreadable, critic.Unreadable, test_plan.Unreadable) as error:
        print(str(error), file=sys.stderr)
        return 2
    except (LedgerError, test_plan.PlanError) as error:
        _print({"holds": False, "refused": str(error)})
        return 1


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
