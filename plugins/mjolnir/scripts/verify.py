#!/usr/bin/env python3
"""What a deployed item is judged against, and the record a person is handed.

`verify` (§ 41) is one fact with one reader, and ⛔ **the reader is this module
rather than the role**: the role that accepts a deployed item would otherwise
carry a per-target command, a baseline ref and a list of widths, which is a role
per project. So the skill carries none of those and asks here instead.

⛔ **What this module states nothing about is `../config/schema.md § 41`'s own
rules, cited and not copied here.** What it owns is the part none of its readers
should perform twice:

  * **Resolving a target**, by the name § 33 keys the deploy list on, to the
    command that prints the commit it serves and the repository that command
    runs in. A name no target carries is refused at the load, so what is left
    here is a target the project states and no entry for.
  * **Reading the commit**, by running that command where the entry says. ⛔ Off
    a file inside the running target, never off an artefact digest and never off
    the integration branch -- which is the rule § 41 states and this module
    performs by having no other source.
  * **The record's shape**: every criterion carrying a reading, the environment,
    the instrument and a date, or reported **unanswerable with whose it is to
    supply**. A criterion missing any of those is refused rather than rendered,
    because a record with a hole in it is what a release is then held up or let
    through on.
  * **The ledger's criteria**, where the item keeps a ledger (§ 44): the record
    names them by the ledger's ids, carries the evidence bundle's reading from
    before the merge beside each one (§ 48), refuses a criterion the ledger does
    not hold, and reports one it holds no reading for.
  * **The one arithmetic this facet has**: ⛔ a reading taken before the commit
    the target serves cannot accept the item that commit changed. Refused,
    naming both stamps.
  * **The screenshot reading's instrument**, where the project states one for
    the target: the origin checked against what the target itself allows
    before anything is launched, the gate's credential read from the variable
    it names, one reading per width `breakpoints` carries, and each reading
    held on the record to the instrument and the origin it was taken with. A
    target stating none has **no browser reading**, said in as many words.
  * **The verdict it may not give.** The readings are what is true now; the
    verdict is the status move, which § 4.2 gives to `orderer`. ⛔ This module
    asks for no status at all, and the suite below asserts that the role is
    refused that write however it asks.

⛔ **And it files nothing, fixes nothing and writes no status.** Residue is
carried through to the report in one line; the step back a failing criterion owes
is § 32's, asked for through the port's own `--revert-on` and never invented
here.

Usage:
    verify.py [--skills-root DIR]          what this project states, per target
    verify.py plan --target NAME           what a pass against that target reads
    verify.py commit --target NAME         the commit that target serves, read
                                           by running the project's own command
    verify.py shoot --target NAME --item N one screenshot reading per width,
                                           through the instrument the project
                                           states for that target
    verify.py record --target NAME         the record, held to its own shape and
      --item N --readings FILE             to the commit the target serves; the
      [--item-root DIR]                    item's ledger is read in DIR, or else in
                                           the repository the target's act is in
    verify.py --self-test                  assert every answer against planted
                                           trees, then report this project's own

Exit status, and ⛔ **four values rather than two**: 0 the answer was produced,
1 the answer cannot be given and names why -- a record that does not hold is one
of those, 2 the configuration could not be read, 3 this project judges nothing on
a deploy target. ⚠️ The last is § 11's rule at a command line: *no answer*
collapsed into 0 reads as an item that was accepted, and into 1 as a project
whose readings are all wrong.

⚠️ **A project stating no configuration at all reaches 3 as well**, and that is a
deliberate collapse rather than an oversight: what a consumer asks is whether
there is a judgement to take, and there is not either way. What separates them is
the report, which names which of the two it met.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
import tempfile
from typing import Callable, Optional, Protocol, TypedDict, TypeVar

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402 -- the one reader of the surface

# ⛔ The exit status this module reserves for the project's stated absence, named
# for the reason `release.py` names its own: a reader comparing against a literal
# would be comparing against a number, and the number is the least readable part
# of the contract it carries.
NO_JUDGEMENT = 3

# § 32's trigger a failing criterion steps the item back on. ⛔ **Named here and
# performed nowhere in this module**: the ask goes through the port, which reads
# the project's own `reversals` and refuses where it rules no edge. What this
# constant is for is that the role never spells the trigger itself -- a role that
# composed the word would be inventing the edge § 32 says is configured.
REJECTED = "acceptance_rejected"

# § 4.2's role an acceptance is about, and the writer it belongs to. ⛔ Read for
# the **refusal** and never for a write: this module asks for no status, and what
# these two are for is the suite below asserting that the guard holds against
# every writer a role could ask as.
ACCEPTED_ROLE = "accepted"
ORDERER = "orderer"

# The buckets § 41 states a criterion falls in, and what each one owes the record.
# ⛔ A closed set, and a bucket outside it is refused: a criterion classified as
# something no reader knows is a criterion nothing holds, which is the state the
# whole record exists to prevent.
#
# ⚠️ The readings are owed by three of the four. The fourth owes an **owner**
# instead and owes no reading at all -- a criterion with no referent has nothing
# to measure, and demanding one would be asking a pass to invent the thing it is
# reporting the absence of.
MEASURED = ("reading", "environment", "instrument", "at")
BUCKETS: dict[str, tuple[str, ...]] = {
    "on_target": MEASURED,
    "elsewhere": (*MEASURED, "why_not_the_target"),
    "later_target": MEASURED,
    "no_referent": ("owner",),
}

# ⛔ The one bucket that holds the item whatever the measurable half says, and the
# one that does not. § 41 rules the third bucket **does not** split the item: a
# criterion that cannot be met until a later target runs stays on the item and
# the item is still accepted, because § 33's precondition refuses to carry an
# unaccepted item and the two together would deadlock.
HOLDS_THE_ITEM = ("no_referent",)

# What a target stating no instrument reads as, in the record and at the command
# line. ⛔ Never a reading that passed: § 41 states it as no browser reading.
NO_BROWSER = (
    "no instrument is stated for this target (`verify.browser`), so no screenshot "
    "reading was taken here -- which is no browser reading, never one that passed (§ 41)."
)

# The keys a screenshot reading carries on the record (§ 41), each one owed.
SHOT = ("width", "origin", "instrument", "file", "at", "exit_status")

# What the instrument's command is handed, through its environment and never its
# arguments (§ 41).
ENV_ORIGIN = "MJOLNIR_ORIGIN"
ENV_WIDTH = "MJOLNIR_WIDTH"
ENV_OUT = "MJOLNIR_OUT"
ENV_GATE = "MJOLNIR_GATE_CREDENTIAL"


class CannotAnswer(Exception):
    """The answer cannot be given, and the message says what is missing."""


_T = TypeVar("_T")


class _Resolved(Protocol):
    """The accessors this module reads off a resolved configuration."""

    def verify(self) -> Optional[config.Block]: ...

    def get(self, path: str, /) -> config.Value: ...

    @property
    def code_root(self) -> str: ...

    def root(self, key: str, /) -> _Resolved: ...

    def unavailable(self) -> list[str]: ...


class _Plan(TypedDict):
    """What a pass against one target reads."""

    target: str
    not_live: config.Value
    code_root: config.Value
    root: str
    identity_command: str
    baseline: config.Block
    breakpoints: list[config.Value]
    browser: Optional[config.Block]
    rejection_trigger: str
    rules_rejection: bool


class _ServedRead(TypedDict):
    target: str
    root: str
    command: str
    exit_status: int
    commit: Optional[str]
    stderr: Optional[str]


class _Served(_ServedRead, total=False):
    """The commit a target serves, and why it is unestablished where it is."""

    unestablished: str


class _Rejection(TypedDict):
    trigger: str
    rules_it: bool
    asked_through: str


class _Record(TypedDict):
    """The record one pass produces."""

    item: str
    target: str
    not_live: config.Value
    root: str
    commit: Optional[str]
    committed_at: str
    baseline: config.Block
    breakpoints: list[config.Value]
    criteria: list[config.Block]
    browser: config.Block
    ledger: Optional[str]
    unread: list[config.Block]
    parity: config.Block
    parity_matches: bool
    provisioned: Optional[config.Block]
    residue: list[str]
    holding: list[str]
    holds: bool
    waits_on: str
    rejection: _Rejection


class _Kept(TypedDict):
    """What the item's criteria ledger and evidence bundle hold, read where the record is made.

    `ledger` is where the ledger is kept, None where the item keeps none; `criteria` its
    criteria by id and wording, in its order; `before` the bundle's latest reading per id.
    """

    ledger: Optional[str]
    criteria: list[config.Block]
    before: dict[str, config.Block]


NO_LEDGER: _Kept = {"ledger": None, "criteria": [], "before": {}}


class _ReportStated(TypedDict):
    judges: Optional[list[str]]
    targets: list[config.Value]


class _Report(_ReportStated, total=False):
    """What this project states, per target."""

    unavailable: list[str]
    not_judged: list[config.Value]
    baseline: config.Block
    breakpoints: list[config.Value]
    instruments: list[str]
    rejection_trigger: str


# --- the facet, resolved ----------------------------------------------------


def stated(resolved: _Resolved) -> config.Block | None:
    """§ 41's facet as this project states it, or `None` where it states none."""
    return resolved.verify()


def _target(resolved: _Resolved, name: str) -> tuple[config.Block, str]:
    """One § 33 target by name, with § 41's command for it.

    ⛔ **The target list is § 33's and this module carries no vocabulary of its
    own.** A name no entry carries is a stop listing the names the project
    states -- the same resolution § 31's `refused_on` makes against the same
    list, so a reader meets one answer about target names and not two.

    ⚠️ **A target the project deploys to and states no command for is its own
    answer**: no pass may be taken against it, which § 41 makes a reading of the
    configuration rather than a fault. Reported with the targets that do carry
    one, so the reply can say which.
    """
    entries = [
        entry
        for entry in config.as_blocks(resolved.get("deploy"))
        if entry.get("name") == name
    ]
    if not entries:
        named = [entry.get("name") for entry in config.as_blocks(resolved.get("deploy"))]
        raise CannotAnswer(
            f"`{name}` is no target this project deploys to (§ 33). The targets "
            f"it states are: {', '.join(repr(one) for one in named) or 'none'}."
        )
    facet = stated(resolved) or {}
    command = config.as_block(facet.get("identity")).get(name)
    if not isinstance(command, str) or not command:
        judged = sorted(config.as_block(facet.get("identity")))
        raise CannotAnswer(
            f"this project states no `verify.identity` command for the `{name}` "
            "target, so no acceptance pass may be taken against it (§ 41). The "
            f"targets it judges on are: {', '.join(repr(one) for one in judged) or 'none'}."
        )
    return dict(entries[0]), command


def _root_of(resolved: _Resolved, entry: config.Block) -> str:
    """The repository one § 33 target's act is in, read off that target's entry.

    ⛔ **Through the named root's own view and never off the project.** § 1 states
    `roots.code` per code root where a project carries several, so the
    project-level read **refuses** there -- which is the reader working rather
    than a value to reach around. ⚠️ **An entry stating no root is a project with
    one**, and the project-level read is then the one answer there is.

    ⚠️ **Measured rather than read off the accessor's name.** The first form of
    this called `code_root(<the entry's name>)`, which is a property: the
    argument was discarded and the refusal above arrived on the two-root example
    instead. The suite's own stand-in declared that accessor as a **method**, so
    every arm over it passed -- the fake's seam being wider than the reader's.
    """
    named = config.as_text(entry.get("code_root"))
    return (resolved.root(named) if named else resolved).code_root


def _instrument(facet: config.Block, name: str) -> Optional[config.Block]:
    """The instrument § 41's `browser` states for one target, or `None`."""
    entry = config.as_block(facet.get("browser")).get(name)
    return dict(config.as_block(entry)) if isinstance(entry, dict) else None


def plan(resolved: _Resolved, name: str) -> _Plan:
    """What a pass against one target reads, with nothing run.

    ⛔ **Nothing is invoked here**, which is what makes this answerable before a
    person is asked for anything: the command that would read the commit, the
    repository it runs in, the baseline both sides of the comparison are built
    from and the widths a handover may name.
    """
    facet = stated(resolved)
    if facet is None:
        raise CannotAnswer(
            "this project judges nothing on a deploy target "
            "(`verify.carrier: none`), so there is no plan to take (§ 41)."
        )
    entry, command = _target(resolved, name)
    root = _root_of(resolved, entry)
    return {
        "target": name,
        "not_live": entry.get("not_live"),
        "code_root": entry.get("code_root"),
        "root": root,
        "identity_command": command,
        "baseline": dict(config.as_block(facet["baseline"])),
        "breakpoints": list(config.as_list(facet["breakpoints"])),
        # ⚠️ `None` where the target states no instrument, which every reader of
        # this plan reports as no browser reading (§ 41).
        "browser": _instrument(facet, name),
        # ⛔ Named rather than composed by whoever reads this: the step back a
        # failing criterion owes is § 32's trigger, asked for through the port.
        "rejection_trigger": REJECTED,
        "rules_rejection": any(
            isinstance(rule, dict) and rule.get("trigger") == REJECTED
            for rule in config.as_list(resolved.get("reversals"))
        ),
    }


# --- the commit a target serves ---------------------------------------------


def _ran(command: str, root: str) -> subprocess.CompletedProcess[str]:
    """Run a project's own command in a root, whole and unprefixed.

    ⚠️ Through the shell because the command is stated whole: § 33's rule for an
    invocation is this one's too -- nothing is prefixed to it and nothing is read
    out of it but what it printed.
    """
    return subprocess.run(
        command, shell=True, cwd=root, capture_output=True, text=True, timeout=120
    )


def served_commit(resolved: _Resolved, name: str) -> _Served:
    """The commit a target serves, read by running the project's own command.

    ⛔ **This is the only source**, which is how § 41's two wrong readings are
    refused without a key: there is nowhere here for an artefact digest or a
    branch head to come from.

    ⚠️ **A command that printed nothing is unestablished and never *the same
    commit***. What it exited with is carried through, because a command that
    failed and a target serving nothing are different answers and only one of
    them is about the item.
    """
    answer = plan(resolved, name)
    try:
        ran = _ran(answer["identity_command"], answer["root"])
    except (OSError, subprocess.SubprocessError) as broken:
        raise CannotAnswer(
            f"the command reading the commit the `{name}` target serves could not "
            f"be run in {answer['root']!r}: {broken}."
        ) from None
    printed = ran.stdout.strip()
    out: _Served = {
        "target": name,
        "root": answer["root"],
        "command": answer["identity_command"],
        "exit_status": ran.returncode,
        "commit": printed or None,
        "stderr": ran.stderr.strip() or None,
    }
    if ran.returncode != 0 or not printed:
        out["unestablished"] = (
            "the command did not print a commit, so what this target serves is "
            "**unestablished** rather than unchanged (§ 11). A reading taken "
            "against it would be a reading about nothing."
        )
    return out


def _committed_at(root: str, commit: str) -> str:
    """The stamp of one commit, read out of the repository the target's act is in.

    ⛔ **Read rather than handed in.** The arithmetic below is the whole of what
    makes a reading defensible against the thing it measured, and a stamp a
    caller supplied is a stamp the caller could have chosen.
    """
    try:
        ran = subprocess.run(
            ["git", "-C", root, "show", "-s", "--format=%cI", commit],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as broken:
        raise CannotAnswer(
            f"the stamp of {commit!r} could not be read in {root!r}: {broken}."
        ) from None
    if ran.returncode != 0 or not ran.stdout.strip():
        raise CannotAnswer(
            f"{root!r} does not answer for the commit {commit!r}, so when the "
            "code under judgement arrived is **unestablished** (§ 11) and no "
            "reading can be held against it: "
            f"{ran.stderr.strip() or 'nothing was printed'}."
        )
    return ran.stdout.strip()


def _stamp(value: object, where: str) -> datetime.datetime:
    """One stamp, parsed, or a refusal naming where it was written.

    ⚠️ A date with no zone is refused rather than assumed local: two readings
    written in two places and compared as naive stamps is an ordering nobody
    stated, and the comparison below is what a verdict rests on.
    """
    if not isinstance(value, str) or not value.strip():
        raise CannotAnswer(f"{where} carries no date, and a reading owes one (§ 41).")
    try:
        parsed = datetime.datetime.fromisoformat(value.strip())
    except ValueError:
        raise CannotAnswer(
            f"{where} is {value!r}, which is no date this module can read. Write "
            "it as an ISO 8601 stamp carrying its offset."
        ) from None
    if parsed.tzinfo is None:
        raise CannotAnswer(
            f"{where} is {value!r}, which carries no offset. Two readings "
            "compared as naive stamps are ordered by nothing, and the comparison "
            "against the commit the target serves is what a verdict rests on."
        )
    return parsed


# --- the screenshot readings -------------------------------------------------


def _allowed_origins(command: str, root: str, name: str) -> list[str]:
    """The origins a target allows, read by running the project's own command.

    ⛔ **Read off the target and never assumed**: a command that failed or printed
    nothing leaves the allowed set unestablished, and that stops the pass rather
    than letting a reading be taken on an origin nobody checked.
    """
    try:
        ran = _ran(command, root)
    except (OSError, subprocess.SubprocessError) as broken:
        raise CannotAnswer(
            f"the command printing the origins the `{name}` target allows could not be "
            f"run in {root!r}: {broken}."
        ) from None
    lines = [line.strip().rstrip("/") for line in ran.stdout.splitlines() if line.strip()]
    if ran.returncode != 0 or not lines:
        raise CannotAnswer(
            f"the command printing the origins the `{name}` target allows exited "
            f"{ran.returncode} and printed {len(lines)} origin(s), so the allowed set is "
            "**unestablished** (§ 11) and no screenshot reading is taken against it (§ 41)."
        )
    return lines


def _harness(answer: _Plan) -> str:
    """Where the readings are kept: under the baseline's durable path (§ 41)."""
    harness = config.as_text(config.as_block(answer["baseline"]).get("harness"))
    return harness if os.path.isabs(harness) else os.path.join(answer["root"], harness)


def _now() -> str:
    """This moment, with its offset, which every reading's date owes (§ 41)."""
    return datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(timespec="seconds")


def shoot(resolved: _Resolved, name: str, item: str,
          environ: Optional[dict[str, str]] = None) -> config.Block:
    """One screenshot reading per width, through the instrument the target states.

    ⛔ **In this order, and each a stop before anything is launched**: a target
    stating no instrument has no browser reading; a target serving no commit is a
    reading about nothing; an origin the target does not allow is refused; a gate
    whose variable the shell does not hold is a precondition unmet. Only then is
    the command run, once per width, handed what it is to take through its
    environment.

    ⚠️ **A width whose command failed or wrote no file is unestablished**, carried
    as that and never as a reading: the record refuses it, so it is taken again.
    """
    environ = dict(os.environ if environ is None else environ)
    answer = plan(resolved, name)
    instrument = answer["browser"]
    if instrument is None:
        raise CannotAnswer(NO_BROWSER)
    served = served_commit(resolved, name)
    unestablished = served.get("unestablished")
    if unestablished:
        raise CannotAnswer(unestablished)
    origin = config.as_text(instrument.get("origin")).strip().rstrip("/")
    allowed = _allowed_origins(config.as_text(instrument.get("allowed")), answer["root"], name)
    if origin not in allowed:
        raise CannotAnswer(
            f"the origin {origin!r} is not one the `{name}` target allows "
            f"({', '.join(repr(one) for one in allowed)}), so it is refused before any "
            "reading is taken: a target answers a disallowed origin with a page that looks "
            "broken, and a reading there is about the origin rather than the change (§ 41)."
        )
    gate = config.as_block(instrument.get("gate"))
    variable = config.as_text(gate.get("credential")) if gate else ""
    if variable and not environ.get(variable):
        raise CannotAnswer(
            f"the `{name}` target's gate reads its credential from `{variable}`, which this "
            "shell does not hold, so no reading is taken. That is a precondition unmet and "
            "never a defect in the subject (§ 41); the credential reaches the run through "
            "the environment (§ 14)."
        )
    widths = [width for width in config.as_list(answer["breakpoints"]) if isinstance(width, int)]
    if not widths:
        raise CannotAnswer(
            "`verify.breakpoints` names no width, so there is no width a screenshot "
            "reading may be taken at (§ 41)."
        )
    launch = config.as_text(instrument.get("launch"))
    kept = os.path.join(_harness(answer), "readings", name, str(item),
                        (served["commit"] or "")[:12])
    os.makedirs(kept, exist_ok=True)
    readings: list[config.Value] = []
    for width in widths:
        out = os.path.join(kept, f"{width}.png")
        handed = {**environ, ENV_ORIGIN: origin, ENV_WIDTH: str(width), ENV_OUT: out}
        if variable:
            handed[ENV_GATE] = variable
        try:
            ran = subprocess.run(launch, shell=True, cwd=answer["root"], env=handed,
                                 capture_output=True, text=True, timeout=600)
            status = ran.returncode
            printed = ran.stdout + (f"\n--- stderr ---\n{ran.stderr}" if ran.stderr else "")
        except (OSError, subprocess.SubprocessError) as broken:
            status, printed = -1, str(broken)
        console = os.path.join(kept, f"{width}.console.txt")
        with open(console, "w", encoding="utf-8") as handle:
            handle.write(printed)
        reading: config.Block = {
            "width": width, "origin": origin, "instrument": launch, "file": out,
            "console": console, "at": _now(), "exit_status": status,
        }
        if status != 0 or not os.path.isfile(out) or not os.path.getsize(out):
            reading["unestablished"] = (
                f"the instrument exited {status} and wrote "
                f"{'no file' if not os.path.isfile(out) else 'an empty file'} at {out!r}, "
                "so this width carries no reading (§ 11)."
            )
        readings.append(reading)
    return {
        "target": name, "item": str(item), "commit": served["commit"],
        "instrument": launch, "origin": origin, "allowed": list[config.Value](allowed),
        "readings": readings,
    }


def _browser_on_record(answer: _Plan, stated: config.Value, commit_stamp: datetime.datetime,
                       commit: str, name: str) -> tuple[config.Block, list[str]]:
    """The screenshot readings, held to the instrument the target states (§ 41).

    ⛔ A reading taken with another command, on another origin or at a width the
    project does not name is refused; a width it names with no reading holds the
    item. ⚠️ A target stating no instrument carries no browser reading and says so.
    """
    instrument = answer["browser"]
    given = [] if stated is None else stated
    if not isinstance(given, list):
        raise CannotAnswer("`browser` in the readings is not a list of screenshot readings.")
    if instrument is None:
        if given:
            raise CannotAnswer(
                "the readings carry screenshot readings and this target states no "
                "instrument, so nothing this project states took them (§ 41). " + NO_BROWSER
            )
        return {"instrument": None, "origin": None, "readings": [], "said": NO_BROWSER}, []
    launch = config.as_text(instrument.get("launch"))
    origin = config.as_text(instrument.get("origin")).strip().rstrip("/")
    widths = [width for width in config.as_list(answer["breakpoints"]) if isinstance(width, int)]
    rows: list[config.Value] = []
    seen: list[int] = []
    for index, entry in enumerate(given):
        where = f"browser[{index}]"
        if not isinstance(entry, dict):
            raise CannotAnswer(f"{where} is not a mapping.")
        if entry.get("unestablished"):
            raise CannotAnswer(
                f"{where} is unestablished ({config.as_text(entry['unestablished'])}), and an "
                "unestablished width is taken again rather than recorded (§ 11, § 41)."
            )
        for key in SHOT:
            value = entry.get(key)
            if key in ("width", "exit_status"):
                if isinstance(value, bool) or not isinstance(value, int):
                    raise CannotAnswer(f"{where} states no {key!r}, which a screenshot reading "
                                       "carries beside it (§ 41).")
            elif not isinstance(value, str) or not value.strip():
                raise CannotAnswer(f"{where} states no {key!r}, which a screenshot reading "
                                   "carries beside it (§ 41).")
        width = entry["width"]
        assert isinstance(width, int)
        if width not in widths:
            raise CannotAnswer(f"{where} was taken at {width}, a width `breakpoints` does not "
                               f"name ({', '.join(str(one) for one in widths)}) (§ 41).")
        if width in seen:
            raise CannotAnswer(f"{where} names the width {width} a second time (§ 41).")
        seen.append(width)
        if config.as_text(entry["instrument"]) != launch:
            raise CannotAnswer(f"{where} was taken with {entry['instrument']!r}, and the "
                               f"instrument this target states is {launch!r} (§ 41).")
        if config.as_text(entry["origin"]).strip().rstrip("/") != origin:
            raise CannotAnswer(f"{where} was taken on {entry['origin']!r}, and the origin "
                               f"this target states is {origin!r} (§ 41).")
        # ⛔ Taken through the instrument, and not only named after it: the command
        # exited 0 and wrote a file that is there, under the readings kept beneath
        # the baseline's path, which is where `shoot` and nothing else writes them.
        if entry["exit_status"] != 0:
            raise CannotAnswer(f"{where} records the instrument exiting {entry['exit_status']}, "
                               "so it carries no reading and is taken again (§ 11, § 41).")
        shot = os.path.realpath(config.as_text(entry["file"]))
        readings_root = os.path.realpath(os.path.join(_harness(answer), "readings"))
        if os.path.commonpath([shot, readings_root]) != readings_root:
            raise CannotAnswer(f"{where} names {entry['file']!r}, which is not under "
                               f"{readings_root!r}, where the instrument's readings are kept "
                               "(§ 41).")
        if not os.path.isfile(shot) or not os.path.getsize(shot):
            raise CannotAnswer(f"{where} names {entry['file']!r}, which holds no screenshot, so "
                               "nothing was read at that width (§ 41).")
        at = config.as_text(entry["at"])
        if _stamp(at, f"{where}'s date") < commit_stamp:
            raise CannotAnswer(
                f"{where} was read at {at} and the `{name}` target serves {commit}. A "
                "reading taken before the commit it is about cannot accept the item that "
                "commit changed (§ 41)."
            )
        rows.append({key: entry[key] for key in (*SHOT, "console") if key in entry})
    missing: list[config.Value] = [width for width in widths if width not in seen]
    holding = [f"the width {width} carries no screenshot reading" for width in missing]
    return {"instrument": launch, "origin": origin, "readings": rows, "missing": missing}, holding


# --- the record -------------------------------------------------------------


def kept_for(resolved: config.Config, root: str, item: str) -> _Kept:
    """The item's criteria ledger and evidence bundle (§ 44, § 48), read from the store.

    ⛔ The ledger is the one list of the item's criteria, so where it is kept the
    record names its criteria by the ledger's ids rather than restating them. A
    ledger that is kept and cannot be read names no criteria at all, and is a
    refusal rather than a record taken as though none were kept.
    """
    import ledger  # noqa: E402 -- § 44's store and format, never a second copy
    import qa  # noqa: E402 -- § 48's bundle, never a second copy

    try:
        path = ledger.path_for(resolved, root, item)
        if not os.path.exists(path):
            return {"ledger": None, "criteria": [], "before": {}}
        held = ledger.load(path, item)
        bundle = qa.load(qa.path_for(resolved, root, item), item)
        # ⛔ The bundle's own derivation of each criterion's latest reading or
        # reason, never a second one here: what the merge-time section showed and
        # what this record lines up against are the same answer.
        each = qa.latest(bundle, held)
    except (ledger.Unreadable, ledger.LedgerError, qa.Unreadable, qa.QAError) as broken:
        raise CannotAnswer(
            f"the item's criteria ledger or its evidence bundle could not be read: {broken}. The "
            "record names the criteria the ledger holds (§ 41), and a ledger nobody could read "
            "names none."
        ) from broken
    criteria: list[config.Block] = [
        {"id": config.as_text(one.get("id")), "text": config.as_text(one.get("text"))}
        for one in each
    ]
    before: dict[str, config.Block] = {}
    for one in each:
        ident = config.as_text(one.get("id"))
        if "reason" in one:
            before[ident] = {"state": qa.UNCOVERED, "reason": one.get("reason")}
        elif "latest" in one:
            reading = config.as_block(one.get("latest"))
            before[ident] = {part: reading.get(part) for part in
                             ("state", "head", "command", "executed", "taken")}
    return {"ledger": path, "criteria": criteria, "before": before}


def record(resolved: _Resolved, name: str, item: str, readings: config.Block,
           kept: _Kept = NO_LEDGER) -> _Record:
    """The record one pass produces, held to its shape and to the commit.

    ⛔ **Where the item keeps a criteria ledger, the criteria are the ledger's.**
    Each one the readings name is a ledger id, and carries the ledger's wording
    and the bundle's reading taken before the merge beside the reading taken
    here, so the two line up criterion by criterion. A ledger criterion the
    readings name no reading for is reported, and holds the item.

    ⛔ **Refused rather than rendered with a hole in it.** What a release is held
    up or let through on is this record, so a criterion missing its instrument or
    its date is a refusal naming the criterion -- not a row with a blank cell.

    ⚠️ **What comes back is readings and a standing, never a verdict.** `holds`
    says whether anything in the record stops the item being accepted; who
    accepts it is `orderer`'s, and `waits_on` carries that in as many words so
    the role's report cannot quietly read as the move having been made.
    """
    answer = plan(resolved, name)
    served = served_commit(resolved, name)
    unestablished = served.get("unestablished")
    if unestablished:
        raise CannotAnswer(unestablished)
    at = _committed_at(answer["root"], served["commit"] or "")
    commit_stamp = _stamp(at, f"the commit {served['commit']!r}")

    criteria = readings.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        raise CannotAnswer(
            "the readings state no criteria, and a record over no criterion is a "
            "record of nothing (§ 41). An item whose own acceptance section is "
            "empty is reported as stating none rather than passed."
        )

    held: list[config.Block] = []
    holding: list[str] = []
    stated = {config.as_text(entry.get("id")): config.as_text(entry.get("text"))
              for entry in kept["criteria"]}
    named: list[str] = []
    for index, entry in enumerate(criteria):
        where = f"criteria[{index}]"
        if not isinstance(entry, dict):
            raise CannotAnswer(f"{where} is not a mapping.")
        criterion = entry.get("criterion")
        if not isinstance(criterion, str) or not criterion.strip():
            raise CannotAnswer(f"{where} states no criterion it is about.")
        if kept["ledger"] is not None:
            if criterion not in stated:
                raise CannotAnswer(
                    f"{where} names the criterion {criterion!r}, and the item's ledger holds "
                    f"{', '.join(stated) or 'none'}. Where a ledger is kept the record names its "
                    "criteria by the ledger's ids, so the readings before the merge and after "
                    "the deploy are about the same list (§ 41, § 44)."
                )
            if criterion in named:
                raise CannotAnswer(f"{where} names {criterion!r} a second time; one criterion "
                                   "carries one reading on the record (§ 41).")
            named.append(criterion)
        bucket = entry.get("bucket")
        if bucket not in BUCKETS or not isinstance(bucket, str):
            raise CannotAnswer(
                f"{where} is classified {bucket!r}; § 41 states "
                f"{' | '.join(sorted(BUCKETS))}."
            )
        for key in BUCKETS[bucket]:
            value = entry.get(key)
            if not isinstance(value, str) or not value.strip():
                raise CannotAnswer(
                    f"{where} is classified `{bucket}` and states no {key!r}, "
                    "which § 41 makes part of what a criterion in that bucket "
                    "carries."
                )
        row: config.Block = {"criterion": criterion, "bucket": bucket}
        if kept["ledger"] is not None:
            row["text"] = stated[criterion]
            row["before"] = kept["before"].get(criterion) or "no reading in the evidence bundle"
        for key in BUCKETS[bucket]:
            row[key] = config.as_text(entry[key]).strip()
        if "at" in row:
            taken = _stamp(config.as_text(row["at"]), f"{where}'s date")
            # ⛔ The one arithmetic this facet has. A reading taken before the
            # commit the target serves is a measurement of code the target was
            # not yet running, so it cannot accept the item that commit changed.
            if taken < commit_stamp:
                raise CannotAnswer(
                    f"{where} was read at {row['at']} and the `{name}` target "
                    f"serves {served['commit']} from {at}. A reading taken "
                    "before the commit it is about cannot accept the item that "
                    "commit changed (§ 41): take it again against the commit "
                    "the target is serving now."
                )
        if bucket in HOLDS_THE_ITEM:
            holding.append(criterion)
        held.append(row)

    browser, unshot = _browser_on_record(answer, readings.get("browser"), commit_stamp,
                                         served["commit"] or "", name)
    holding.extend(unshot)

    # ⛔ A ledger criterion with no reading here is reported and holds the item:
    # a record silent about one of the item's criteria reads as one that covered it.
    unread: list[config.Block] = [
        {"id": ident, "text": text} for ident, text in stated.items() if ident not in named
    ]
    for missing in unread:
        holding.append(f"criterion {config.as_text(missing['id'])} "
                       f"({config.as_text(missing['text'])}) carries no reading on this record")

    # ⛔ The content-parity pair is a **reading** the record carries and not a
    # precondition this module asserts: two copies differing in their data is a
    # diff nobody can attribute, and what makes that visible is the pair being
    # on the record where a reader meets it.
    parity = readings.get("parity")
    if not isinstance(parity, dict) or set(parity) != {"baseline", "subject"}:
        raise CannotAnswer(
            "the readings carry no content-parity pair. § 41 makes it a reading "
            "the record states -- `parity: {baseline: <n>, subject: <n>}` -- "
            "because a comparison whose two sides differ in their data is a diff "
            "nobody can attribute."
        )
    for side in ("baseline", "subject"):
        count = parity[side]
        if isinstance(count, bool) or not isinstance(count, int):
            raise CannotAnswer(f"the parity pair's {side!r} count is not a number.")

    # ⚠️ Stated where a fixture was stood up and omitted where none was, which is
    # § 41's own shape: a provisioning run owes its checksum pair and that nothing
    # was left, and ⛔ a fixture left behind holds the item rather than being
    # reported beside a clean record.
    provisioned = readings.get("provisioned")
    if provisioned is not None:
        if not isinstance(provisioned, dict):
            raise CannotAnswer("`provisioned` is not a mapping.")
        for key in ("before", "after", "left"):
            if key not in provisioned:
                raise CannotAnswer(
                    f"`provisioned` states no {key!r}; a provisioning run owes "
                    "its checksum pair and the count it left behind (§ 41)."
                )
        left = provisioned["left"]
        if isinstance(left, bool) or not isinstance(left, int):
            raise CannotAnswer("`provisioned.left` is not a number.")
        if left:
            holding.append(
                f"{left} fixture(s) left behind by the "
                "provisioning run"
            )

    out: _Record = {
        "item": str(item),
        "target": name,
        "not_live": answer["not_live"],
        "root": answer["root"],
        "commit": served["commit"],
        "committed_at": at,
        "baseline": dict(answer["baseline"]),
        "breakpoints": list(answer["breakpoints"]),
        "criteria": held,
        "browser": browser,
        "ledger": kept["ledger"],
        "unread": unread,
        "parity": {"baseline": parity["baseline"], "subject": parity["subject"]},
        "parity_matches": parity["baseline"] == parity["subject"],
        "provisioned": dict(provisioned) if provisioned is not None else None,
        # ⚠️ Carried through in one line each and ⛔ **not filed**: opening an item
        # for a defect belonging to no item is the person's call (§ 41).
        "residue": [
            " ".join(str(line).split())
            for line in _iterated(readings.get("residue") or [])
        ],
        "holding": holding,
        "holds": not holding,
        # ⛔ The standing, said in as many words so that no reader of this record
        # takes it for the move. § 4.2 gives the write to `orderer` and this
        # module asks for no status at all.
        "waits_on": (
            f"the `{ACCEPTED_ROLE}` role is written by `{ORDERER}` (§ 4.2), so "
            "this record is readings and the move waits on that person's word."
        ),
        "rejection": {
            "trigger": REJECTED,
            "rules_it": answer["rules_rejection"],
            # ⛔ Named and not performed: the ask goes through the port, which is
            # the only route to § 32's edge.
            "asked_through": "port.py --revert-on",
        },
    }
    return out


def _iterated(value: config.Value) -> list[object]:
    """What iterating `value` walks, or the `TypeError` iterating it raises."""
    if isinstance(value, (list, dict, str)):
        return list(value)
    raise TypeError(f"'{type(value).__name__}' object is not iterable")


# --- the report -------------------------------------------------------------


def report(resolved: _Resolved) -> _Report:
    """What this project states, per target, with nothing run."""
    facet = stated(resolved)
    targets = [entry.get("name") for entry in config.as_blocks(resolved.get("deploy"))]
    if facet is None:
        return {
            "judges": None,
            "targets": targets,
            "unavailable": [
                line for line in resolved.unavailable() if "verify.carrier" in line
            ],
        }
    judged = sorted(config.as_block(facet["identity"]))
    return {
        "judges": judged,
        "targets": targets,
        # ⚠️ Reported rather than refused: a target this project deploys to and
        # judges nothing on is § 41's own shape, and the role says which.
        "not_judged": [name for name in targets if name not in judged],
        "baseline": dict(config.as_block(facet["baseline"])),
        "breakpoints": list(config.as_list(facet["breakpoints"])),
        # ⚠️ The targets a screenshot reading may be taken on; every other judged
        # target has no browser reading (§ 41).
        "instruments": sorted(config.as_block(facet.get("browser"))),
        "rejection_trigger": REJECTED,
    }


# --- self-test --------------------------------------------------------------
#
# The acceptance check of the work item this carrier was built for, run as code:
# the record's shape held in both directions, the one arithmetic asserted against
# a real repository, the writer refusal asserted against the port rather than
# described, and the project's own stated absence reported as an absence.


def _a_tree(files: dict[str, str]) -> str:
    root = tempfile.mkdtemp(prefix="verify-suite-")
    for name, text in files.items():
        full = os.path.join(root, name)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
    return root


def _git(root: str, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", root, *args],
        capture_output=True,
        text=True,
        timeout=60,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "suite",
            "GIT_AUTHOR_EMAIL": "suite@invalid",
            "GIT_COMMITTER_NAME": "suite",
            "GIT_COMMITTER_EMAIL": "suite@invalid",
            **env,
        },
    )


def _a_repository(stamp: str) -> tuple[str, str]:
    """A tree with one commit, made at a stated time, and that commit's name.

    ⛔ A real repository rather than a stubbed stamp reader: the arithmetic this
    suite is about compares a reading against a **commit's own** date, and a fake
    at the stamp seam would assert the comparison against a value the suite
    chose -- which is the arm, not the subject.

    ⚠️ **The committer date and not the author one**, which is the stamp this
    module reads: `--date` sets the author's, so a fixture that set only that
    would have planted a commit whose arrival time was *now* -- and every arm
    below would then have asserted against the clock. Measured: the first form of
    this helper did exactly that.
    """
    root = _a_tree({"served.txt": "a\n"})
    _git(root, "init", "-q")
    made = _git(
        root,
        "-c",
        "user.name=suite",
        "-c",
        "user.email=suite@invalid",
        "commit",
        "-q",
        "--allow-empty",
        "--date",
        stamp,
        "-m",
        "the commit the target serves",
        GIT_COMMITTER_DATE=stamp,
    )
    if made.returncode != 0:
        raise RuntimeError(f"the suite could not make a commit: {made.stderr}")
    named = _git(root, "rev-parse", "HEAD")
    return root, named.stdout.strip()


class _Stated:
    """A project's stated facets and roots, with no configuration file.

    ⛔ A stand-in at the accessor seam rather than at the reader's: what this
    module reads is `verify()`, `get()`, `code_root()` and `unavailable()`, so a
    fake answering those four replaces exactly what it has to and leaves every
    rule the reader performs -- the target-name resolution, the width type, the
    baseline's two halves -- where it is. ⚠️ Which is why the suite also loads a
    planted facet **through the reader**, in the arm asserting that a
    configuration this module accepts is one the reader does.
    """

    def __init__(
        self,
        root: str,
        *,
        facet: config.Block | None = None,
        deploy: list[config.Value] | None = None,
        reversals: tuple[config.Value, ...] | list[config.Value] = (),
    ) -> None:
        self._root = root
        self._facet = facet
        self._deploy: list[config.Value] = deploy or []
        self._reversals: list[config.Value] = list(reversals)

    def verify(self) -> config.Block | None:
        return dict(self._facet) if self._facet else None

    def get(self, key: str) -> config.Value:
        if key == "deploy":
            return self._deploy
        if key == "reversals":
            return self._reversals
        raise AssertionError(f"the suite's stand-in was asked for {key!r}")

    # ⛔ A **property**, as the reader declares it, and a `root` that answers with
    # this same object. The first form of this declared the first as a method
    # taking a name, which is wider than the reader's seam -- so every arm over it
    # passed while the shipped path raised on the two-root example. ⚠️ **A probe
    # against a real configuration is what found it**, not an arm here, which is
    # why one of the arms below now drives the reader's own seams.
    @property
    def code_root(self) -> str:
        return self._root

    def root(self, name: str) -> _Stated:
        return self

    def unavailable(self) -> list[str]:
        return ["Nothing is judged on a deploy target (`verify.carrier: none`)."]


def self_test() -> int:
    import _planted_configs as planted_configs  # noqa: PLC0415

    failures: list[str] = []

    def check(label: str, held: object, detail: str = "") -> None:
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + (
            "" if held else f": {detail}"))
        if not held:
            failures.append(label)

    def refused(call: Callable[[], object]) -> str | None:
        try:
            call()
        except CannotAnswer as answer:
            return str(answer)
        return None

    # ⛔ Every green-side call goes through this rather than being made directly.
    # An arm has to survive the defect it tests: a refusal raised where this
    # suite expected an answer would otherwise stop the run at that line and take
    # every arm after it with it -- reported as one red where the truth is one red
    # and a dozen unrun. ⚠️ `None` comes back, and each caller guards on it.
    #
    # ⛔ **Every exception and not this module's own**, which is measured rather
    # than cautious: planting back the accessor defect this suite was extended
    # for raised a `TypeError` at the first green-side call and killed the run
    # there, so the plant reddened and said nothing about the arm written for it.
    def produced(label: str, call: Callable[[], _T]) -> _T | None:
        try:
            return call()
        except Exception as answer:
            check(label, False, f"raised {type(answer).__name__}: {answer}")
            return None

    # The commit's own date, and a reading on either side of it. ⚠️ Fixed stamps
    # rather than *now*, because what is asserted is an ordering and a suite that
    # read the clock would assert whichever side the clock fell on.
    made_at = "2026-03-01T12:00:00+00:00"
    after = "2026-03-01T12:00:01+00:00"
    before = "2026-03-01T11:59:59+00:00"

    try:
        root, commit = _a_repository(made_at)
    except (RuntimeError, OSError, subprocess.SubprocessError) as broken:
        print(f"  --    this suite needs a repository it can make: {broken}")
        return 1

    def a_facet(**overrides: config.Value) -> config.Block:
        facet: config.Block = {
            "identity": {"a-target": f"echo {commit}"},
            "baseline": {"ref": "a-ref", "harness": "/a/durable/path"},
            "breakpoints": [640],
        }
        facet.update(overrides)
        return facet

    def a_project(**overrides: config.Value) -> _Stated:
        return _Stated(
            root,
            facet=a_facet(**overrides),
            deploy=[{"name": "a-target", "not_live": True}],
            reversals=[{"trigger": REJECTED, "to_role": "ready", "writer": ORDERER}],
        )

    def a_criterion(**overrides: config.Value) -> config.Block:
        row: config.Block = {
            "criterion": "the page carries the component",
            "bucket": "on_target",
            "reading": "the served fragment's digest matches the reference",
            "environment": "the target itself",
            "instrument": "a digest of the served fragment",
            "at": after,
        }
        row.update(overrides)
        return row

    def some_readings(**overrides: config.Value) -> config.Block:
        readings: config.Block = {
            "criteria": [a_criterion()],
            "parity": {"baseline": 7, "subject": 7},
        }
        readings.update(overrides)
        return readings

    # ⛔ One guard over every arm, so that a raise is **one** red and a count
    # of what still ran rather than a dead run. Measured: planting back the
    # accessor defect the real-configuration arm was written for raised at the
    # first green-side call, and the suite stopped there -- red, and silent
    # about the arm that was supposed to answer for it.
    ran_before_it = 0
    try:
        print("What a target resolves to, and the two answers that are not a fault:")
        answer = plan(a_project(), "a-target")
        check("a target the project judges on resolves to its own command",
              answer["identity_command"] == f"echo {commit}",
              f"resolved {answer['identity_command']!r}")
        check("and the baseline and the widths come with it",
              answer["baseline"]["harness"] == "/a/durable/path"
              and answer["breakpoints"] == [640],
              f"resolved {answer!r}")
        check("the step back's trigger is named rather than left to be composed",
              answer["rejection_trigger"] == REJECTED and answer["rules_rejection"],
              f"answered {answer['rejection_trigger']!r}")
        said = refused(lambda: plan(a_project(), "another-target"))
        check("a name no target carries is refused, listing the ones that exist",
              said is not None and "a-target" in said,
              f"said {said!r}")
        # ⚠️ The second answer that is not a fault: a target this project deploys to
        # and judges nothing on. § 41 makes it a reading of the configuration.
        judging_elsewhere = _Stated(
            root,
            facet=a_facet(identity={"a-second-target": "echo x"}),
            deploy=[{"name": "a-target"}, {"name": "a-second-target"}],
        )
        said = refused(lambda: plan(judging_elsewhere, "a-target"))
        check("a target with no command is refused as one no pass may be taken against",
              said is not None and "no acceptance pass may be taken" in said,
              f"said {said!r}")
        check("and the refusal names the targets this project does judge on",
              said is not None and "a-second-target" in said,
              f"said {said!r}")

        print("\nThe commit a target serves, and the readings that are not it:")
        served = served_commit(a_project(), "a-target")
        check("the commit comes back from the project's own command",
              served["commit"] == commit, f"read {served['commit']!r}")
        check("and nothing else is read for it",
              served["command"] == f"echo {commit}", f"ran {served['command']!r}")
        # ⛔ A command that printed nothing is **unestablished**, never *unchanged*.
        silent = served_commit(a_project(identity={"a-target": "true"}), "a-target")
        check("a command that printed nothing reports unestablished, not a commit",
              silent["commit"] is None and "unestablished" in silent["unestablished"],
              f"answered {silent!r}")
        failed = served_commit(a_project(identity={"a-target": "exit 3"}), "a-target")
        check("and a command that failed carries its own status through",
              failed["exit_status"] == 3 and failed.get("unestablished"),
              f"answered {failed!r}")

        print("\nThe record's shape, held in both directions:")
        made = record(a_project(), "a-target", "1", some_readings())
        check("a record whose criteria are complete holds",
              made["holds"] and made["criteria"][0]["instrument"],
              f"answered {made!r}")
        check("and it carries the commit it was taken against, with its date",
              made["commit"] == commit and made["committed_at"],
              f"answered {made['commit']!r} at {made.get('committed_at')!r}")
        check("and the parity pair is on the record rather than asserted away",
              made["parity"] == {"baseline": 7, "subject": 7} and made["parity_matches"],
              f"answered {made['parity']!r}")
        check("and the record says in as many words whose the move is",
              ORDERER in made["waits_on"] and ACCEPTED_ROLE in made["waits_on"],
              f"said {made['waits_on']!r}")
        # ⛔ The four keys a measured criterion owes, each dropped on its own: a
        # record rendered with one of them blank is what a release is then let
        # through on.
        for key in MEASURED:
            said = refused(lambda: record(
                a_project(), "a-target", "1",
                some_readings(criteria=[{
                    field: value for field, value in a_criterion().items()
                    if field != key
                }]),
            ))
            check(f"a criterion stating no {key!r} is refused rather than rendered",
                  said is not None and key in said, f"said {said!r}")
        said = refused(lambda: record(
            a_project(), "a-target", "1",
            some_readings(criteria=[a_criterion(bucket="a-bucket")]),
        ))
        check("a bucket outside the four is refused, naming the four",
              said is not None and "no_referent" in said, f"said {said!r}")
        said = refused(lambda: record(
            a_project(), "a-target", "1", some_readings(criteria=[]),
        ))
        check("a record over no criterion at all is refused",
              said is not None and "record of nothing" in said, f"said {said!r}")
        said = refused(lambda: record(
            a_project(), "a-target", "1", {"criteria": [a_criterion()]},
        ))
        check("readings carrying no parity pair are refused",
              said is not None and "content-parity" in said, f"said {said!r}")

        print("\nThe two buckets that are answers rather than readings:")
        # ⛔ A criterion with no referent owes an owner and no reading, and it holds
        # the item whatever the measurable half says.
        unanswerable = record(a_project(), "a-target", "1", some_readings(criteria=[
            a_criterion(),
            {"criterion": "it matches the drawing nobody drew",
             "bucket": "no_referent",
             "owner": "whoever owns the design source"},
        ]))
        check("a criterion with no referent is reported with whose it is to supply",
              unanswerable["criteria"][1]["owner"] == "whoever owns the design source",
              f"answered {unanswerable['criteria'][1]!r}")
        check("and it holds the item rather than being reported beside a clean record",
              not unanswerable["holds"] and unanswerable["holding"],
              f"answered holds={unanswerable['holds']!r}")
        said = refused(lambda: record(
            a_project(), "a-target", "1", some_readings(criteria=[
                {"criterion": "a criterion", "bucket": "no_referent"},
            ]),
        ))
        check("and one stating no owner is refused rather than reported unowned",
              said is not None and "owner" in said, f"said {said!r}")
        # ⛔ The bucket that does **not** hold the item, which is § 41's deadlock
        # ruling: a criterion that cannot be met until a later target runs stays on
        # the item and the item is still accepted.
        later = record(a_project(), "a-target", "1", some_readings(criteria=[
            a_criterion(bucket="later_target",
                        reading="unmeasurable until the release runs",
                        environment="the release target",
                        instrument="the release's own run"),
        ]))
        check("a criterion not measurable until a later target does not hold the item",
              later["holds"], f"answered holds={later['holds']!r}, {later['holding']!r}")
        # ⛔ And the bucket that owes a fifth field: why the target could not be it.
        said = refused(lambda: record(
            a_project(), "a-target", "1",
            some_readings(criteria=[a_criterion(bucket="elsewhere")]),
        ))
        check("a criterion measured elsewhere owes why the target could not be it",
              said is not None and "why_not_the_target" in said, f"said {said!r}")

        print("\nThe one arithmetic, asserted against a real commit:")
        said = refused(lambda: record(
            a_project(), "a-target", "1",
            some_readings(criteria=[a_criterion(at=before)]),
        ))
        check("a reading taken before the commit the target serves is refused",
              said is not None and "cannot accept the item that commit changed" in said,
              f"said {said!r}")
        check("and the refusal names both stamps rather than only that it refused",
              said is not None and before in said and commit in said,
              f"said {said!r}")
        # ⚠️ The green side, which the plant above would redden either way: a reading
        # taken at the commit's own second is not before it.
        same = record(a_project(), "a-target", "1",
                      some_readings(criteria=[a_criterion(at=made_at)]))
        check("a reading taken at the commit's own stamp holds",
              same["holds"], f"answered {same['holding']!r}")
        said = refused(lambda: record(
            a_project(), "a-target", "1",
            some_readings(criteria=[a_criterion(at="2026-03-01 12:00:01")]),
        ))
        check("a date carrying no offset is refused rather than read as local",
              said is not None and "offset" in said, f"said {said!r}")
        # ⛔ And the stamp is read rather than handed in: a commit the repository
        # does not answer for is unestablished, never *now*.
        said = refused(lambda: record(
            a_project(identity={"a-target": "echo " + "0" * 40}),
            "a-target", "1", some_readings(),
        ))
        check("a commit the repository does not answer for is unestablished",
              said is not None and "unestablished" in said, f"said {said!r}")

        print("\nThe provisioning pair, and the fixture that holds the item:")
        clean = record(a_project(), "a-target", "1", some_readings(
            provisioned={"before": "aaa", "after": "aaa", "left": 0}))
        check("a provisioning run reports its checksum pair and holds nothing",
              clean["holds"] and config.as_block(clean["provisioned"])["before"] == "aaa",
              f"answered {clean['provisioned']!r}")
        left = record(a_project(), "a-target", "1", some_readings(
            provisioned={"before": "aaa", "after": "bbb", "left": 2}))
        check("and a fixture left behind holds the item",
              not left["holds"] and any("fixture" in line for line in left["holding"]),
              f"answered {left['holding']!r}")
        said = refused(lambda: record(
            a_project(), "a-target", "1",
            some_readings(provisioned={"before": "aaa"}),
        ))
        check("a provisioning run stating no checksum pair is refused",
              said is not None and "checksum pair" in said, f"said {said!r}")

        print("\nResidue is carried and never filed:")
        carried = record(a_project(), "a-target", "1", some_readings(
            residue=["a defect belonging to no item"]))
        check("residue reaches the record in one line",
              carried["residue"] == ["a defect belonging to no item"],
              f"answered {carried['residue']!r}")
        check("and it does not hold the item, opening one being the person's call",
              carried["holds"], f"answered holds={carried['holds']!r}")

        print("\nThe criteria are the ledger's, where the item keeps one:")
        import ledger as the_ledger
        import qa as the_bundle

        with tempfile.TemporaryDirectory() as where:
            where = os.path.realpath(where)
            repo = the_ledger._scratch_repository(where)  # noqa: SLF001 -- its own scratch
            project = the_ledger._scratch_project(where, repo, os.path.join(where, "store"))  # noqa: SLF001
            scratch_config = config.load(project)
            none_kept = produced("an item keeping no ledger is read as keeping none",
                                 lambda: kept_for(scratch_config, repo, "4"))
            check("an item keeping no ledger names no criteria and no store",
                  none_kept == NO_LEDGER, f"answered {none_kept!r}")
            the_ledger.init(the_ledger.path_for(scratch_config, repo, "4"), "4",
                            ["the page lists every order", "the export is a CSV file",
                             "nothing is sent to a customer"])
            bundle_path = the_bundle.path_for(scratch_config, repo, "4")
            the_bundle.take(bundle_path, scratch_config, "4", "c1", repo, "printf 'executed 3\\n'")
            the_bundle.uncover(bundle_path, "4", "c3", "no customer channel outside production",
                               the_ledger.load(the_ledger.path_for(scratch_config, repo, "4"), "4"))
            kept = produced("a kept ledger and bundle are read", lambda: kept_for(scratch_config, repo, "4"))
            check("the criteria come back by the ledger's ids and wording, in its order",
                  kept is not None
                  and [entry["id"] for entry in kept["criteria"]] == ["c1", "c2", "c3"]
                  and kept["criteria"][1]["text"] == "the export is a CSV file",
                  f"answered {kept!r}")
            check("and the bundle's reading before the merge comes with each one read",
                  kept is not None and kept["before"]["c1"]["state"] == "passing"
                  and kept["before"]["c3"]["state"] == "uncovered" and "c2" not in kept["before"],
                  f"answered {kept!r}")
            if kept is not None:
                lined = produced("a record naming every ledger criterion is made", lambda: record(
                    a_project(), "a-target", "4", some_readings(criteria=[
                        a_criterion(criterion="c1"), a_criterion(criterion="c2"),
                        a_criterion(criterion="c3")]), kept))
                check("each row carries the ledger's wording and the reading before the merge",
                      lined is not None and lined["holds"] and lined["unread"] == []
                      and lined["criteria"][0]["text"] == "the page lists every order"
                      and config.as_block(lined["criteria"][0]["before"]).get("executed") == 3
                      and lined["criteria"][1]["before"] == "no reading in the evidence bundle",
                      f"answered {lined!r}")
                short = produced("a record omitting a ledger criterion is made", lambda: record(
                    a_project(), "a-target", "4", some_readings(criteria=[
                        a_criterion(criterion="c1"), a_criterion(criterion="c3")]), kept))
                check("a ledger criterion the record has no reading for is reported",
                      short is not None and short["unread"]
                      == [{"id": "c2", "text": "the export is a CSV file"}],
                      f"answered {short!r}")
                check("and it holds the item",
                      short is not None and not short["holds"]
                      and any("c2" in line for line in short["holding"]),
                      f"answered {short!r}")
                said = refused(lambda: record(
                    a_project(), "a-target", "4",
                    some_readings(criteria=[a_criterion()]), kept))
                check("a criterion the ledger does not hold is refused, naming the ledger's ids",
                      said is not None and "c1, c2, c3" in said, f"said {said!r}")
                said = refused(lambda: record(
                    a_project(), "a-target", "4", some_readings(criteria=[
                        a_criterion(criterion="c1"), a_criterion(criterion="c1")]), kept))
                check("a ledger criterion named twice is refused",
                      said is not None and "second time" in said, f"said {said!r}")
            ledger_file = the_ledger.path_for(scratch_config, repo, "4")
            the_ledger.uncover(ledger_file, "4", "c2", "the export has no test form here")
            uncovered = produced("a criterion the ledger stands uncovered is read",
                                 lambda: kept_for(scratch_config, repo, "4"))
            merged_time = the_bundle.current(scratch_config, repo, "4")
            check("a criterion the ledger stands uncovered reads uncovered, as the section did",
                  uncovered is not None and merged_time is not None
                  and uncovered["before"]["c2"]
                  == {"state": "uncovered", "reason": "the export has no test form here"}
                  and [entry["reading"] for entry in config.as_blocks(merged_time["criteria"])
                       if entry["id"] == "c2"] == ["uncovered"],
                  f"answered {uncovered!r}")
            bundle_file = the_bundle.path_for(scratch_config, repo, "4")
            with open(bundle_file, encoding="utf-8") as handle:
                original = handle.read()
            parsed: object = json.loads(original)
            stray = config.as_block(config.as_value(parsed))
            stray["criteria"] = [*config.as_blocks(stray.get("criteria")),
                                 {"id": "c9", "reason": "a criterion nobody stated"}]
            with open(bundle_file, "w", encoding="utf-8") as out:
                json.dump(stray, out)
            said = refused(lambda: kept_for(scratch_config, repo, "4"))
            check("a bundle carrying a criterion the ledger does not hold is refused",
                  said is not None and "c9" in said, f"said {said!r}")
            with open(bundle_file, "w", encoding="utf-8") as out:
                out.write(original)
            with open(the_ledger.path_for(scratch_config, repo, "4"), "w", encoding="utf-8") as damaged:
                damaged.write("{")
            said = refused(lambda: kept_for(scratch_config, repo, "4"))
            check("a kept ledger nobody could read is refused, not read as none kept",
                  said is not None and "could not be read" in said, f"said {said!r}")

        print("\nThe screenshot readings, through the instrument a target states:")
        # ⛔ A real command run in a real directory, rather than a stub at the
        # subprocess seam: what is asserted is what the command was handed and
        # what it wrote, which a stub would answer with whatever the suite chose.
        harness = tempfile.mkdtemp(prefix="verify-suite-harness-")
        launched = os.path.join(harness, "launched")
        allowed_both = "printf 'https://a-frontend.invalid\\nhttps://b-frontend.invalid/\\n'"
        writes = (f"echo launched >> {launched}; "
                  'printf "%s" "$MJOLNIR_WIDTH" > "$MJOLNIR_OUT"; '
                  'echo "gate=$MJOLNIR_GATE_CREDENTIAL origin=$MJOLNIR_ORIGIN"')

        def an_instrument(**overrides: config.Value) -> config.Block:
            entry: config.Block = {"launch": writes, "origin": "https://a-frontend.invalid",
                                   "allowed": allowed_both}
            entry.update(overrides)
            return entry

        def shooting(**overrides: config.Value) -> _Stated:
            return a_project(baseline={"ref": "a-ref", "harness": harness},
                             breakpoints=[640, 1024],
                             browser={"a-target": an_instrument(**overrides)})

        def times_launched() -> int:
            if not os.path.exists(launched):
                return 0
            with open(launched, encoding="utf-8") as handle:
                return len(handle.read().splitlines())

        check("the plan carries the instrument the target states",
              config.as_block(plan(shooting(), "a-target")["browser"]).get("launch") == writes,
              f"answered {plan(shooting(), 'a-target')['browser']!r}")
        check("and none where the target states none",
              plan(a_project(), "a-target")["browser"] is None,
              f"answered {plan(a_project(), 'a-target')['browser']!r}")
        said = refused(lambda: shoot(a_project(), "a-target", "1", environ={}))
        check("a target stating no instrument is reported as having no browser reading",
              said is not None and "no browser reading" in said and "never one that passed" in said,
              f"said {said!r}")

        said = refused(lambda: shoot(shooting(origin="https://c-frontend.invalid"),
                                     "a-target", "1", environ={}))
        check("an origin the target does not allow is refused",
              said is not None and "not one the `a-target` target allows" in said,
              f"said {said!r}")
        check("and refused before any reading is taken",
              times_launched() == 0, f"launched {times_launched()} time(s)")
        said = refused(lambda: shoot(shooting(allowed="true"), "a-target", "1", environ={}))
        check("an allowed set the target's command printed nothing for is unestablished",
              said is not None and "unestablished" in said and times_launched() == 0,
              f"said {said!r}, launched {times_launched()}")

        gated = shooting(gate={"credential": "A_GATE_CREDENTIAL"})
        said = refused(lambda: shoot(gated, "a-target", "1", environ={}))
        check("a gate whose variable the shell does not hold stops the pass as a precondition",
              said is not None and "A_GATE_CREDENTIAL" in said and "precondition" in said
              and times_launched() == 0,
              f"said {said!r}, launched {times_launched()}")

        secret_value = "a-gate-" + "value-only-the-shell-holds"
        shot = produced("a gated target is shot with its variable held", lambda: shoot(
            gated, "a-target", "7", environ={**os.environ, "A_GATE_CREDENTIAL": secret_value}))
        if shot is not None:
            taken = config.as_blocks(shot["readings"])
            check("one reading per width the project names, and the command ran once each",
                  [one.get("width") for one in taken] == [640, 1024] and times_launched() == 2,
                  f"took {[one.get('width') for one in taken]!r}, launched {times_launched()}")
            check("each reading carries the instrument and the origin beside it",
                  all(one.get("instrument") == writes
                      and one.get("origin") == "https://a-frontend.invalid" for one in taken),
                  f"took {taken!r}")
            check("the command was handed its width through the environment",
                  all(open(config.as_text(one["file"]), encoding="utf-8").read()
                      == str(one["width"]) for one in taken),
                  f"took {taken!r}")
            consoles = "".join(open(config.as_text(one["console"]), encoding="utf-8").read()
                               for one in taken)
            check("and handed the gate's variable by name, never its value",
                  "gate=A_GATE_CREDENTIAL" in consoles and secret_value not in consoles
                  and secret_value not in json.dumps(shot),
                  f"printed {consoles!r}")
            check("the readings are kept under the baseline's durable path",
                  all(config.as_text(one["file"]).startswith(os.path.join(harness, "readings"))
                      for one in taken),
                  f"took {taken!r}")

            on_record = produced("a record over the readings taken is made", lambda: record(
                gated, "a-target", "7", some_readings(browser=list[config.Value](taken))))
            check("the record carries the screenshot readings with their instrument and origin",
                  on_record is not None and on_record["holds"]
                  and on_record["browser"]["instrument"] == writes
                  and on_record["browser"]["origin"] == "https://a-frontend.invalid"
                  and len(config.as_list(on_record["browser"]["readings"])) == 2,
                  f"answered {on_record!r}")
            one_short = produced("a record missing a width is made", lambda: record(
                gated, "a-target", "7", some_readings(browser=list[config.Value](taken[:1]))))
            check("a width the project names with no reading holds the item",
                  one_short is not None and not one_short["holds"]
                  and any("1024" in line for line in one_short["holding"]),
                  f"answered {one_short!r}")
            for label, planted, words in (
                ("a reading taken on another origin is refused",
                 {**taken[0], "origin": "https://b-frontend.invalid"}, "origin this target"),
                ("a reading taken with another command is refused",
                 {**taken[0], "instrument": "another-command"}, "instrument this target"),
                ("a reading at a width the project does not name is refused",
                 {**taken[0], "width": 800}, "does not name"),
                ("a reading stating no instrument is refused",
                 {key: value for key, value in taken[0].items() if key != "instrument"},
                 "'instrument'"),
                ("a reading taken before the commit the target serves is refused",
                 {**taken[0], "at": before}, "cannot accept the item"),
                ("a reading naming a file that was never written is refused",
                 {**taken[0], "file": os.path.join(harness, "readings", "never-written.png")},
                 "holds no screenshot"),
                ("a reading naming a file outside the kept readings is refused",
                 {**taken[0], "file": launched}, "is not under"),
                ("a reading whose instrument exited nonzero is refused, its mark removed or not",
                 {**taken[0], "exit_status": 4}, "exiting 4"),
            ):
                said = refused(lambda: record(gated, "a-target", "7",
                                              some_readings(browser=[planted, taken[1]])))
                check(label, said is not None and words in said, f"said {said!r}")

        failing = produced("a width whose command fails is shot", lambda: shoot(
            shooting(launch="echo the-reason >&2; exit 4"), "a-target", "8", environ={}))
        check("a width whose command failed is unestablished, never a reading",
              failing is not None
              and all(one.get("unestablished") for one in config.as_blocks(failing["readings"])),
              f"answered {failing!r}")
        check("and what the command said on its error stream is kept with the reading",
              failing is not None and all(
                  "the-reason" in open(config.as_text(one["console"]), encoding="utf-8").read()
                  for one in config.as_blocks(failing["readings"])),
              f"answered {failing!r}")
        if failing is not None:
            said = refused(lambda: record(shooting(launch="echo the-reason >&2; exit 4"),
                                          "a-target", "8",
                                          some_readings(browser=failing["readings"])))
            check("and the record refuses it, so it is taken again",
                  said is not None and "unestablished" in said, f"said {said!r}")

        unshot = record(a_project(), "a-target", "1", some_readings())
        check("a record on a target stating no instrument says it has no browser reading",
              unshot["browser"]["instrument"] is None
              and "no browser reading" in config.as_text(unshot["browser"]["said"]),
              f"answered {unshot['browser']!r}")
        said = refused(lambda: record(a_project(), "a-target", "1", some_readings(
            browser=[{"width": 640, "origin": "https://a.invalid", "instrument": "x",
                      "file": "f", "at": after}])))
        check("and screenshot readings on such a target are refused, nothing stated took them",
              said is not None and "states no instrument" in said, f"said {said!r}")

        print("\nThe verdict this module may not give:")
        # ⛔ Asserted against the port rather than described: § 4.2 gives the
        # `accepted` role to `orderer`, so what has to hold is that an ask made as
        # anything else is refused -- including as the procedure, which is what every
        # role but § 33's asks as.
        try:
            import _ports as the_port
        except ImportError as broken:  # pragma: no cover -- a sibling module
            check("the port is importable, so the writer arms have a subject", False,
                  str(broken))
        else:
            statuses: list[config.Value] = [
                {"name": "open", "role": "initial", "writer": "procedure"},
                {"name": "accepted", "role": ACCEPTED_ROLE, "writer": ORDERER},
            ]

            class _Config(config.Config):
                def __init__(self) -> None:
                    pass

                def get(self, path: str, default: config.Value = None) -> config.Value:
                    return statuses if path == "statuses" else None

            spec = the_port.port_spec()
            asking = the_port.Port(
                _Config(),
                spec,
                adapter=the_port.Adapter(),
                # ⚠️ The surface's own fallbacks, read through the port rather than
                # stubbed: an operation the surface has renamed must stop this arm
                # rather than have it assert a guard around a capability that is no
                # longer declared.
                stated=the_port.surface_operations(),
            )
            for writer in ("procedure", "deploy", "automation", "sweep"):
                outcome = asking.advance_to(ACCEPTED_ROLE, "1", as_writer=writer)
                check(
                    f"an ask for the accepted role made as `{writer}` is refused",
                    outcome.refused and not outcome.performed,
                    f"answered {str(outcome)!r}",
                )
            check(
                "and the refusal names the writer the configuration states",
                ORDERER in str(asking.advance_to(ACCEPTED_ROLE, "1", as_writer="procedure")),
                f"said {str(asking.advance_to(ACCEPTED_ROLE, '1'))!r}",
            )
            # ⛔ **And there is no writer it could ask as**, which is the arm that
            # makes this a bar rather than a wrong-writer mistake. § 4.2 closes the
            # set an ask may be *made* as to the procedure and the deploy, and the
            # configured writer here is neither -- so the two never meet, and naming
            # the configured writer is refused before the configuration is read at
            # all, as a claim to be somebody. ⚠️ Measured rather than assumed: the
            # first form of this suite asserted the opposite and reddened here.
            claimed = asking.advance_to(ACCEPTED_ROLE, "1", as_writer=ORDERER)
            check(
                "and naming the configured writer is refused too, as a claim to be it",
                claimed.refused and ORDERER in str(claimed),
                f"answered {str(claimed)!r}",
            )
            # ⚠️ The green side, so that the four arms above are about **this role**
            # and not about every move being refused: a role the procedure does write
            # goes through the same guard and is not refused.
            permitted = asking.advance_to("initial", "1")
            check(
                "while a role the procedure does write is not refused by the guard",
                not permitted.refused,
                f"answered {str(permitted)!r}",
            )
        # ⛔ And this module itself never asks: the record carries the standing and
        # names no status word at all.
        check(
            "the record names no status word, carrying the standing instead",
            "set_state" not in json.dumps(made) and made["waits_on"],
            f"answered {made!r}",
        )

        print("\nWhat a planted facet reads as through the reader, not only here:")
        # ⚠️ The arm that keeps the stand-in honest: a facet this module accepts has
        # to be one the reader accepts too, which is where every rule the reader
        # performs is asserted rather than bypassed.
        loaded: config.Config | None = None
        try:
            with config.open_surface(config.SURFACE) as handle:
                facts = config.surface_facts(handle.read())
            for path in planted_configs._examples():
                with open(path, encoding="utf-8") as handle:
                    data = config._load_yaml(handle.read(), config.CONFIG_PATH)
                if config._get(data, "verify.carrier") == "list":
                    loaded = config._resolve(config.as_block(data), config.EXAMPLES, facts, False)
                    break
        except config.ConfigError as broken:
            check("a shipped example states the facet and loads", False, str(broken))
        check(
            "a shipped example states a judgement, so this arm has a subject",
            loaded is not None,
            "no example states `verify.carrier: list`",
        )
        if loaded is not None:
            answered = report(loaded)
            check("the report names the targets this project judges on",
                  answered["judges"] and set(answered["judges"]) <= set(answered["targets"]),
                  f"answered {answered!r}")
            check("and the targets it judges nothing on, rather than leaving them out",
                  answered["not_judged"] is not None,
                  f"answered {answered!r}")
            # ⛔ **The plan driven against that same real configuration**, which is
            # the one arm whose accessors are all the reader's own: the stand-in
            # answers four of them, and a seam it declares differently from the
            # reader is invisible everywhere else here.
            #
            # ⚠️ **Measured, and this arm is not what caught it.** The first form
            # of this module read the code root by calling a **property** with the
            # entry's name; the fake declared that accessor as a method taking a
            # name, so every arm over it passed while the shipped path raised. A
            # probe against a real configuration found it, and what reports it now
            # is the guard around these arms -- a wrong call shape raises at the
            # first of them. ⛔ **So this arm's own subject is the divergence that
            # does not raise**: an accessor renamed on the reader and left standing
            # on the fake, which answers here and nowhere else.
            judged = sorted(answered["judges"] or [])[0]
            drove = produced(
                "the plan resolves against a real configuration, not only the stand-in",
                lambda: plan(loaded, judged),
            )
            if drove is not None:
                check("the plan resolves against a real configuration, not only the stand-in",
                      bool(drove["root"]), f"answered {drove!r}")
                # ⚠️ The example this arm finds carries two code roots and states one
                # on the judged target, which is the configuration the project-level
                # read refuses -- so what is held is that the root came back and that
                # it is the **named** root's rather than a project-level answer.
                check("and the root is the one the target's own entry names",
                      drove["code_root"] is None
                      or drove["root"] == loaded.root(config.as_text(drove["code_root"])).code_root,
                      f"resolved {drove['root']!r} for {drove['code_root']!r}")

        print("\nThis project's own answer, which is the absence:")
        try:
            own = config.load(".")
        except config.ConfigError as broken:
            print(f"  --    this project's configuration did not resolve: {broken}")
        else:
            answered = report(own)
            if answered["judges"] is None:
                check("this project reports no judgement rather than an empty one",
                      answered["unavailable"],
                      f"answered {answered!r}")
            else:
                check("this project states a judgement, and it resolves",
                      bool(answered["judges"]), f"answered {answered!r}")

    except Exception as broken:
        check(
            "every arm ran, rather than one raising and taking the rest",
            False,
            f"{type(broken).__name__}: {broken} -- raised after "
            f"{len(failures) + ran_before_it} reported arm(s), so every arm "
            "below it is unrun rather than green",
        )

    if failures:
        print(f"\n{len(failures)} assertion(s) did not hold.")
    return 1 if failures else 0


# --- entry point -----------------------------------------------------------


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    what: str | None
    skills_root: str | None
    target: str | None
    item: str | None
    item_root: str | None
    readings: str | None
    self_test: bool


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    whats: list[str] = ["plan", "commit", "shoot", "record"]
    parser.add_argument("what", nargs="?", choices=whats)
    parser.add_argument("--skills-root", default=None)
    parser.add_argument("--target", help="the `deploy` entry's own name")
    parser.add_argument("--item", help="the work item the readings are about")
    parser.add_argument(
        "--item-root",
        help="the repository the item's work and its ledger are in, where it is not the "
        "repository the target's act is in (§ 1, § 4.7)",
    )
    parser.add_argument(
        "--readings",
        help="a file stating the criteria, the parity pair and any residue",
    )
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv, namespace=_Arguments())

    if args.self_test:
        print("Holding the acceptance carrier to the surface and to a repository:")
        return self_test()

    try:
        resolved = config.load(args.skills_root or ".")
    except config.ConfigError as broken:
        print(str(broken), file=sys.stderr)
        return 2

    # ⛔ The stated absence answers first and with its own status, before any
    # argument is read: what a consumer asks is whether there is a judgement to
    # take, and an absence reported as a failure reads as readings that are all
    # wrong.
    if stated(resolved) is None:
        print(json.dumps(report(resolved), indent=2, ensure_ascii=False))
        return NO_JUDGEMENT

    if args.what is None:
        print(json.dumps(report(resolved), indent=2, ensure_ascii=False))
        return 0

    if not args.target:
        print("`--target` names the `deploy` entry this pass is about.",
              file=sys.stderr)
        return 2

    answer: _Plan | _Served | _Record | config.Block
    unestablished = ""
    holds = True
    try:
        if args.what == "plan":
            answer = plan(resolved, args.target)
        elif args.what == "shoot":
            if not args.item:
                print("`shoot` wants `--item`.", file=sys.stderr)
                return 2
            shot = shoot(resolved, args.target, args.item)
            answer = shot
            unestablished = "; ".join(
                config.as_text(one.get("unestablished"))
                for one in config.as_blocks(shot.get("readings")) if one.get("unestablished"))
        elif args.what == "commit":
            served = served_commit(resolved, args.target)
            answer = served
            unestablished = served.get("unestablished") or ""
        else:
            if not (args.item and args.readings):
                print("`record` wants `--item` and `--readings`.", file=sys.stderr)
                return 2
            with open(args.readings, encoding="utf-8") as handle:
                readings = config._load_yaml(handle.read(), args.readings)
            kept = kept_for(resolved, args.item_root or plan(resolved, args.target)["root"],
                            args.item)
            made = record(resolved, args.target, args.item, config.as_block(readings), kept)
            answer = made
            holds = made["holds"]
    except CannotAnswer as refusal:
        unanswered: dict[str, object] = {"answered": False, "because": str(refusal)}
        print(json.dumps(unanswered, indent=2, ensure_ascii=False))
        return 1
    except config.ConfigError as broken:
        print(str(broken), file=sys.stderr)
        return 2

    print(json.dumps(answer, indent=2, ensure_ascii=False, default=str))
    if args.what in ("commit", "shoot") and unestablished:
        return 1
    if args.what == "record" and not holds:
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover -- the entry point
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
