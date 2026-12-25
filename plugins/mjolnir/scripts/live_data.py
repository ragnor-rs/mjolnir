#!/usr/bin/env python3
"""The one step of a deploy that cannot be undone, performed in order.

`live_data_step` (§ 35) is a block on a § 33 deploy target, and ⛔ **the ordering
is this module rather than the role**: a role free to reach the write before the
dump has been read back is a role with no rail at all, so what the surface calls
*the ordering and the stops* is performed here and the skill asks rather than
sequencing.

⛔ **What this module states nothing about is the store.** No connection, no
credential, no schema, and no derivation of what is pending: each is
`../config/schema.md § 35`'s middle column, and the commands are the project's
own, stated whole and run as written.

What it owns is the part none of its callers should perform twice:

  * **The ordering**, asserted rather than documented. ⛔ **The sequence itself is
    not written here**: § 35 states it in a table and `PREPARED` below performs
    it, and a third copy in this docstring would be a list free to disagree with
    both. ⛔ **Each stop stops the deploy** rather than the step, and the step
    cannot be entered at the write.
  * **The go, bound to what it is a go for.** A go that does not name this
    target and the verdict the rehearsal came back with is refused — § 29's
    binding for a dispatch, met one facet over, because the act here is as
    irreversible and the evidence is newer.
  * **The hand-over**, where the target states a person performs the write: the
    command is handed back verbatim and ⛔ **no write is made**, which is
    reported in those words.
  * **What the store is left holding** where the write ran and failed, which is
    the one fact a report that stopped here may not omit.

⚠️ **It decides neither the order against the invocation nor whether anything is
pending.** The first is configured -- fixed, or a § 33 choice the run takes a
value of -- and the second is the project's command's own answer. This module
performs what it was handed and says which side it took and where it came from.

Usage:
    live_data.py [--skills-root DIR] --target NAME   what the target states
    live_data.py plan --target NAME [--step S] [--choose N=V]... [--grouping-value V]
                                                     the ordering, nothing run
    live_data.py prepare --target NAME [--step S] [--side SIDE] [--choose N=V]...
                                                     the dump, its reading, the
                                                     rehearsal — and then a stop
    live_data.py apply --target NAME [--step S] [--given TEXT] [--choose N=V]...
                                                     the write, under that go — or
                                                     the no-op a preview stating
                                                     nothing pending licenses
    live_data.py --self-test                         assert every answer against
                                                     planted trees and commands

⚠️ `--step` names one step of a target that lists several, and is refused on a
target with one; `--side` prepares only the phases `sides` and `order` place on
that side of the invocation (§ 35); `--choose` is the run's § 33 choices, exactly
as the deploy was handed them, which a step whose side is a choice is resolved by;
`--grouping-value` is the grouping's own value the go names, placed wherever a
step's command states `{deploy:grouping}` (§ 33). Every action takes both the same.

Exit status, and ⛔ **four values rather than two**: 0 the answer was produced,
1 the step stopped and names where, 2 the configuration could not be read or does
not answer to the step named, 3 this target states no live data step. ⚠️ The last
is § 11's rule at a command line — *no step* collapsed into 0 reads as a step that
ran, and into 1 as a deploy that failed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from typing import Callable, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402 -- the one reader of the surface

Value = config.Value
Block = config.Block


class _Outcome(TypedDict):
    """One of the project's own commands as `_run` reports it."""

    command: str
    ran: bool
    status: int | None
    output: str


class _Ran(_Outcome):
    """An outcome with the step it ran for."""

    step: str


class _Step(TypedDict):
    """One row of § 35's sequence as the plan carries it."""

    step: str
    command: Value
    stated: bool


class _Write(TypedDict):
    """One step of a target as written, a no-op, handed over or not made."""

    step: Value
    state: str
    prepared: list[Value]


class Answer(TypedDict, total=False):
    """A plan, a preparation or a write, as the invocation prints it."""

    target: str
    step: Value
    not_live: Value
    code_root: str
    order: Value
    sides: Block
    side_chosen: list[Block]
    grouping: Value
    apply_by: Value
    steps: list[_Step]
    backup_absent: str | None
    preview_at: str | None
    apply: Value
    record: Value
    reads_record: Value
    go_must_name: list[str]
    report: list[str]
    listed: bool
    plans: list[Answer]
    ran: list[_Ran]
    stopped_at: str | None
    preview: str | None
    rehearsal: str | None
    side: str | None
    record_at: str
    nothing_on_side: bool
    writes: list[_Write]
    written: bool | str
    handed_over: bool
    nothing_pending: bool | None
    nothing_pending_by: Value
    go: str
    preview_shown: Value
    rehearsal_read_as: Value


class Report(TypedDict, total=False):
    """What a target states, read without running any of it."""

    target: str
    live_data_step: Value
    names: Value
    plans: list[Answer]
    order: Value
    sides: Block
    side_chosen: list[Block]
    apply_by: Value
    reads_record: Value
    steps: list[_Step]
    report: Value | list[str]

# ⛔ The exit status this module reserves for the target's stated absence, named
# for the reason `release.py` names its own: a reader comparing against a literal
# would be comparing against a number, and the number is the least readable part
# of the contract it carries.
NO_STEP = 3

# The ordered sequence § 35 states, held here as data so that the plan a caller
# reads and the sequence `prepare` performs are one list rather than two.
# ⛔ **The write is not in it**, and that is the whole point of the split: every
# step below runs without a go, and the one that needs one is a subcommand of its
# own.
PREPARED = ("backup.run", "backup.verify", "preview", "rehearse")

# What the go has to name is **values**, and ⛔ **never a phrase the go is
# composed to carry.** § 29 states the rule for a dispatch and § 35 states it for
# this write: a go is an approval of something, so one that names neither what it
# approves nor the reading it was given is an answer to a question nobody can
# reconstruct. What it approves is the target by its name; the reading is the
# rehearsal's verdict, said in one of the words below.
#
# ⚠️ Each value is matched case-insensitively as a whole token (`_names`), which
# is the loosest form that still carries the fact: a target `prod` is not named by
# *production*, and a grouping value `5.7` is not named by *5.71*.
#
# The verdict is one of a small accepted set rather than a word read out of the
# rehearsal's output, because the verdict *is* the exit status (see `_UNREAD`
# below): a rehearsal that reached the go exited zero, and the person says so in
# whichever of these words they use.
GO_VERDICT_WORDS = ("clean", "passed", "ok", "no divergence")

# What a go on a step stating no rehearsal names in the verdict's place (§ 35):
# the go was asked with *no rehearsal* said, and the answer carries it back.
GO_NO_REHEARSAL = "no rehearsal"

# What a go on a step taking no backup names beside the above (§ 35): an approval
# of an irreversible write with nothing to recover it from is one that said so.
GO_MUST_NAME_NO_BACKUP = "no backup"


def _names(said: str, value: str) -> bool:
    """Whether the go `said` names `value` as a whole token, ignoring case.

    A token boundary is anything but a word character or a hyphen, and a dot is
    a boundary only where no word character follows it -- so `staging` is named
    by *Go staging,* and `5.7` by *5.7.* at a sentence's end, while neither is
    named by *staging-2* or *5.71* or *5.7.1*.
    """
    pattern = r"(?<![\w-])" + re.escape(value.lower()) + r"(?![\w-]|\.\w)"
    return re.search(pattern, said.lower()) is not None


def _verdict_line(rehearsed: bool) -> str:
    """What the go names for the rehearsal, as the plan and a refusal state it."""
    if not rehearsed:
        return f"that there was {GO_NO_REHEARSAL}"
    return "the rehearsal's verdict (" + ", ".join(list(GO_VERDICT_WORDS)[:-1]) + \
        f" or {GO_VERDICT_WORDS[-1]})"

# Where the reading `prepare` took is left for `apply` to find, under the
# directory § 11 states artifacts crossing a role boundary live in.
# ⛔ **A name per target**, because a project with two stepped targets prepares
# each separately and a shared file would let a reading taken against one license
# a write against the other -- ⛔ **and per step where the target lists several**,
# for the same reason one level down: each write has its own go after its own
# evidence (§ 35), so one step's reading may never license another's write.
RECORD = "live-data-step-{target}.json"
RECORD_OF_STEP = "live-data-step-{target}--{step}.json"


def _phase(step: str) -> str:
    """Which phase of § 35's sequence a prepared command belongs to.

    ⛔ Read off the command's own key rather than listed beside `PREPARED`, which
    would be a second statement of that list: `backup.run` and `backup.verify`
    are the backup's, and the dump's reading-back falls where the dump does — a
    verification on the other side of the deploy from its dump would be reading
    a store the new code may already have written.
    """
    return step.split(".", 1)[0]

def _preview_at(block: Block, root: str) -> str | None:
    """The file a step's preview writes to, resolved against the code root, or `None`.

    ⛔ `None` is the preview printing its listing, which the go then carries whole;
    a path is where the listing is read from instead (§ 35).
    """
    preview = block.get("preview")
    at = preview.get("at") if isinstance(preview, dict) else None
    if not isinstance(at, str) or not at.strip():
        return None
    return at if os.path.isabs(at) else os.path.join(root, at)


def _nothing_pending_by(block: Block) -> str | None:
    """How the step's preview states nothing pending, said as the plan reports it, or `None`."""
    stated = config.live_data_nothing_pending(block)
    if stated is None:
        return None
    form, value = stated
    if form == "exit":
        return f"exiting {value}"
    return f"the command `{value}` exiting zero"


def _read_preview(outcome: _Outcome, at: str | None) -> tuple[str | None, str]:
    """What a preview that ran showed, and why it is empty where it is.

    ⛔ Empty is a failure and never a clean answer (§ 35): a preview with nothing
    pending says so, and a go given on nothing is given on nothing.
    """
    if at is None:
        return (outcome["output"] or None), "printed nothing"
    if not os.path.isfile(at):
        return None, f"wrote no file at {at}"
    with open(at, encoding="utf-8", errors="replace") as handle:
        text = handle.read().strip()
    return (text or None), f"left {at} empty"


# ⚠️ What a rehearsal that said nothing is reported as. A stand-in and never a
# default: every arm that would compare against it is dropped instead, which is
# why it says what it is rather than looking like an output somebody might have
# meant.
_UNREAD = "<the rehearsal's output could not be read>"

# ⛔ **No word is matched in a rehearsal's output, and the attempt is recorded
# here rather than left out.** A substring reading was written first and is wrong
# by construction: the surveyed copy's guarded rehearsal states that it must
# report *no divergence* to pass, so the **passing** output carries the word the
# failing one does — and the first run of this module's own suite stopped a clean
# rehearsal on it.
#
# ⚠️ So the verdict is the exit status, which is what § 35 states, and the output
# is carried verbatim for a person to read before the go. ⛔ What that leaves open
# is named in § 35 rather than closed here: a project whose dry variant reports a
# divergence and exits zero anyway has to make that comparison inside its own
# command, and nothing in this module can make it.


class _Unaddressed(Exception):
    """A step asked for that the target does not answer to, said out loud.

    ⛔ Never resolved to the first step: a target listing several is addressed by
    name or not at all, and one with a single step is addressed without one.
    """


def _slug(target: str) -> str:
    """A target's name as a file name, with nothing of the name invented.

    ⚠️ Lossy by construction — two names differing only in punctuation collapse —
    which is why `prepare` writes the name itself into the record and `apply`
    compares that rather than the path it opened.
    """
    return "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in target)


def _record_path(configuration: config.Config, target: str, step: Value = None) -> str:
    # ⛔ The reader's one resolver and never an expansion here: this line once expanded `$VAR`
    # and not `~`, and wrote its records under a literal `./~` inside the code root.
    where = config.run_record_store(configuration)
    name = (
        RECORD.format(target=_slug(target))
        if step is None
        else RECORD_OF_STEP.format(target=_slug(target), step=_slug(str(step)))
    )
    return os.path.join(where, name)


def _held(path: str) -> Block | None:
    """A record on disk, or `None` where there is none or it does not parse."""
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        try:
            loaded: object = json.load(handle)
        except ValueError:
            return None
    held = config.as_value(loaded)
    return held if isinstance(held, dict) else None


def _keep(path: str, record: Block) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(record, handle)


def _the_sides() -> list[str]:
    """§ 35's sides, earlier first -- the order its alternation is written in."""
    return config.facts_for("deploy.live_data_step.order")


def _run(command: str, root: str) -> _Outcome:
    """One of the project's own commands, run whole in the root it was given.

    ⛔ **Nothing is prefixed to it and nothing is read out of it beyond its
    status and its output**, by § 35's boundary: the command is the project's and
    this module has no business parsing what it prints.
    """
    try:
        done = subprocess.run(
            command, shell=True, cwd=root, capture_output=True, text=True,
        )
    except OSError as error:
        # ⚠️ A command that could not be started at all, which is not the same as
        # one that ran and failed: reported as unestablished rather than as a
        # non-zero status nothing produced (§ 11).
        return {
            "command": command,
            "ran": False,
            "status": None,
            "output": f"{error.__class__.__name__}: {error}",
        }
    return {
        "command": command,
        "ran": True,
        "status": done.returncode,
        "output": (done.stdout + done.stderr).strip(),
    }


def _ran(outcome: _Outcome, step: str) -> _Ran:
    """An outcome with the step it ran for, its keys in the order it reports them."""
    return {
        "command": outcome["command"],
        "ran": outcome["ran"],
        "status": outcome["status"],
        "output": outcome["output"],
        "step": step,
    }


def _text_or_none(value: Value) -> str | None:
    """A reading kept on record as the text it is, or `None` where it is none."""
    return value if isinstance(value, str) else None


def _steps(block: Block) -> list[_Step]:
    """The ordered sequence, one entry per step, with the command for each.

    ⚠️ A `preview` or `rehearse` the project does not state is **in the list** and
    marked as stated-nowhere rather than dropped: § 35 makes an omitted one a step
    reported as absent, and a list that silently lost the row would be a plan a
    reader counts the steps of and gets the wrong answer.
    """
    out: list[_Step] = []
    for name in PREPARED:
        command: Value
        if name in config.LIVE_DATA_OPTIONAL:
            command = config.live_data_command(block, name)
        else:
            # ⚠️ A step stating `absent_reason` keeps both rows, stated nowhere,
            # for the reason an omitted rehearsal keeps its row (§ 35).
            command = config.as_block(block["backup"]).get(name.split(".", 1)[1])
        out.append({
            "step": name,
            "command": command,
            "stated": isinstance(command, str) and bool(command.strip()),
        })
    return out


def _rehearsal_stated(block: Block) -> bool:
    """Whether the step states a rehearsal, which decides what the go's verdict is."""
    return any(step["step"] == "rehearse" and step["stated"] for step in _steps(block))


def _dump(answer: Answer) -> str:
    """The command that took the dump, read out of the plan **by name**.

    ⛔ By name and never by position. The sequence lives in `PREPARED` and a
    reader that took `steps[0]` would be a second derivation of its order, free
    to name the wrong command the day that list is reordered -- which is the
    restated-derivation class a review reads a diff for.
    """
    if answer.get("backup_absent") is not None:
        return (
            "<no dump was taken: this step takes no backup, because "
            f"{answer['backup_absent']}>"
        )
    for step in answer["steps"]:
        if step["step"] == "backup.run":
            return str(step["command"])
    # ⚠️ Unreachable while `PREPARED` carries the dump, and reported rather than
    # raised: this runs inside the message about a failed write, which is the one
    # place a traceback would replace the fact a reader needs.
    return "<the plan carries no dump>"


def _which(read: Block, step: str | None) -> Block:
    """The one step of a target an invocation addresses, or `_Unaddressed`."""
    steps = config.as_blocks(read["steps"])
    names = [str(block.get("name")) for block in steps]
    if not read.get("listed"):
        if step is not None:
            raise _Unaddressed(
                f"The target states one live data step and no names, so --step "
                f"{step!r} addresses nothing; a single step is addressed without "
                "one (§ 35)."
            )
        return steps[0]
    if step is None:
        raise _Unaddressed(
            "The target lists several live data steps, so the one meant is named "
            f"with --step: {', '.join(names)}. ⛔ Never the first by default — each "
            "write has its own go after its own evidence (§ 35)."
        )
    for block in steps:
        if block.get("name") == step:
            return block
    raise _Unaddressed(
        f"The target lists no live data step named {step!r}; it lists "
        f"{', '.join(names)} (§ 35)."
    )


def _sides_of(block: Block) -> Block:
    """The side every phase of one step falls on: the accessor's, or derived."""
    sides = block.get("sides")
    if isinstance(sides, dict) and set(sides) >= {"backup", "rehearse", "apply"}:
        return dict(sides)
    return config.live_data_sides(block)


def _plan_of(configuration: config.Config, target: str, read: Block, block: Block) -> Answer:
    """The whole ordering of one step, with nothing run and nothing written."""
    entry = config.as_block(read["target"])
    # ⛔ A command left unfilled is neither planned nor run: what the plan shows is
    # what the go approves, and the placement's own text is no value (§ 33).
    if block.get("grouping_unhanded"):
        raise config.ConfigError(
            f"deploy[{target}].live_data_step",
            "places {deploy:grouping} at "
            + ", ".join(config.as_texts(block["grouping_unhanded"]))
            + " and no grouping value was handed over (§ 33). Pass "
            "`--grouping-value` with the value the go names.",
        )
    sides = _sides_of(block)
    side_chosen = config.as_blocks(block.get("side_chosen") or [])
    grouping = block.get("grouping")
    report = [str(line) for line in config.as_list(read["report"])]
    split = len({side for side in sides.values() if side is not None}) > 1
    placement = (
        "; `sides` places its phases apart — "
        + ", ".join(f"{phase} {side}" for phase, side in sides.items() if side)
        if split
        else ""
    )
    if side_chosen:
        report.append(
            f"The order this run takes is {block['order']!r}{placement}. "
            + " ".join(
                f"The side placed at {', '.join(config.as_texts(one['places']))} is the choice "
                f"{one['name']!r}, taken as {one['value']!r} — "
                + (
                    "chosen for this run"
                    if one["chosen"]
                    else "its default, the run choosing none"
                )
                + "".join(f"; ⚠️ {warning}" for warning in config.as_list(one["warnings"]))
                + "."
                for one in side_chosen
            )
            + " ⛔ The go names the side taken, and a different selection is a "
            "different deploy, prepared again (§ 35). ⚠️ What no choice settles is "
            "a write ahead of its own dump or rehearsal, which the write refuses "
            "whatever was chosen."
        )
    else:
        report.append(
            f"The order stated is {block['order']!r}, which is where this step falls "
            "against § 33's invocation"
            + placement
            + ". ⛔ The configured value is what this role proposes and the go is "
            "where it is settled: whether the write belongs before the image depends "
            "on what is pending, and detecting that is the project's own (§ 35). ⚠️ "
            "What the go may not settle is a write ahead of its own dump or "
            "rehearsal, which the write refuses whatever was asked."
        )
    if grouping is not None:
        report.append(
            f"The grouping value this run places is {grouping!r}, at "
            + ", ".join(config.as_texts(block["grouping_places"]))
            + ". ⛔ The go names it, and a reading prepared under another value "
            "licenses no write under this one (§ 33, § 35)."
        )
    if block["apply_by"] == "person":
        report.append(
            "This target states that a person performs the write, so the command "
            "is handed over and ⛔ **no write is made by this role** (§ 35). The "
            "go is still asked: `apply_by` says who runs the command, never "
            "whether it is approved."
        )
    absent = config.backup_absent(block)
    if absent is not None:
        report.append(
            "This step takes no backup, because: " + absent + " ⛔ Nothing will "
            "recover the store from this write, so the go is asked with that said "
            "and names *no backup* beside what every go names (§ 35)."
        )
    if config.live_data_command(block, "preview") is None:
        report.append(
            "This target states no preview, so the go shows nothing of the writes "
            "this deploy would make and ⛔ says no preview is stated rather than "
            "that nothing is pending (§ 35)."
        )
    nothing_by = _nothing_pending_by(block)
    if nothing_by is not None:
        report.append(
            f"This step's preview states nothing pending by {nothing_by}. Where it "
            "answers so, no go is asked and the write is recorded as a no-op, nothing "
            "run against the store. ⛔ Writes pending, or a preview that failed, are "
            "asked for the go as every write is (§ 35)."
        )
    rehearsed = _rehearsal_stated(block)
    if not rehearsed:
        report.append(
            "This target states no rehearsal, which § 35 makes a key a block may "
            "omit. ⛔ Reported as **no rehearsal** rather than as a clean one, and "
            "the go is asked with that said."
        )
    # ⛔ Values, each as the go has to carry it: the deploy role puts the go as an
    # option whose label states every one of them (§ 35).
    go_must_name = [f"the target ({target})", _verdict_line(rehearsed)]
    if absent is not None:
        go_must_name.append(GO_MUST_NAME_NO_BACKUP)
    if block.get("name") is not None:
        go_must_name.append(f"the step's name ({block['name']})")
    for one in side_chosen:
        go_must_name.append(f"the side taken ({one['value']})")
    if grouping is not None:
        go_must_name.append(f"the grouping value ({grouping})")
    return {
        "target": target,
        "step": block.get("name"),
        "not_live": entry.get("not_live"),
        "code_root": configuration.code_root,
        "order": block["order"],
        "sides": sides,
        "side_chosen": side_chosen,
        "grouping": grouping,
        "apply_by": block["apply_by"],
        "steps": _steps(block),
        "backup_absent": absent,
        "preview_at": _preview_at(block, configuration.code_root),
        "nothing_pending_by": nothing_by,
        "apply": block["apply"],
        "record": block["record"],
        # ⛔ Read from live targets only, which is § 35's liveness pairing and is
        # the accessor's answer rather than a second reading here.
        "reads_record": read["reads_record"],
        "go_must_name": go_must_name,
        "report": report,
    }


def plan(
    configuration: config.Config,
    target: str,
    step: str | None = None,
    chosen: list[str] | None = None,
    grouping: str | None = None,
) -> Answer | None:
    """The whole ordering, with nothing run and nothing written, or `None`.

    `None` is the target's stated absence (§ 35) and never an empty plan: this
    target writes no live data, so there is no step rather than a step with
    nothing in it.

    ⚠️ **A target listing several steps, asked about without one, answers every
    step's plan in the order listed** — the preflight's reading, taken before the
    deploy is confirmed — while the commands that run something are addressed to
    one step by name (§ 35).
    """
    read = configuration.live_data_step(target, chosen, grouping)
    if read["found"] is None:
        return None
    if read.get("listed") and step is None:
        plans = [
            _plan_of(configuration, target, read, block)
            for block in config.as_blocks(read["steps"])
        ]
        return {
            "target": target,
            "listed": True,
            "plans": plans,
            "report": [
                "This target lists "
                f"{len(plans)} live data steps — "
                + ", ".join(str(each["step"]) for each in plans)
                + " — performed in that order on each side of the invocation, "
                "each with its own dump, its own reading and its own go (§ 35)."
            ],
        }
    return _plan_of(configuration, target, read, _which(read, step))


def _position(block: Block, index: int, sides: list[str]) -> tuple[int, int]:
    """Where a step's own sequence starts in a deploy: its backup's side, then its place.

    ⛔ The derivation the reset below rests on. A deploy performs, on each side of
    the invocation in turn, the steps of the list in the order stated, and a
    step's sequence starts at its dump -- so a step whose start falls later than
    this one's has not started in this deploy, and a reading on disk for it is an
    earlier deploy's.
    """
    placed = _sides_of(block)
    # ⚠️ A step taking no backup starts at its first phase that has a side: the
    # preview or rehearsal where one is stated, and the write otherwise (§ 35).
    first = next(placed[phase] for phase in config.LIVE_DATA_PHASES if placed[phase])
    return sides.index(str(first)), index


def _clear_later(configuration: config.Config, target: str, read: Block, block: Block) -> None:
    """Drop the readings of every step whose sequence starts after this one's.

    ⛔ **So a report of the writes made reads this deploy rather than the last
    one** (§ 35): a record left by an earlier deploy for a step that has not yet
    started here would otherwise read as a write already made.
    """
    if not read.get("listed"):
        return
    sides = _the_sides()
    blocks = config.as_blocks(read["steps"])
    here = _position(block, blocks.index(block), sides)
    for index, other in enumerate(blocks):
        if _position(other, index, sides) > here:
            path = _record_path(configuration, target, other.get("name"))
            if os.path.exists(path):
                os.remove(path)


def _writes(configuration: config.Config, target: str, read: Block) -> list[_Write]:
    """Every step of the target by name, as written, a no-op, handed over or not made.

    ⛔ Read from what this deploy performed, which the reset in `prepare` keeps
    the records to (§ 35).
    """
    out: list[_Write] = []
    for block in config.as_blocks(read["steps"]):
        name = block.get("name")
        held = _held(_record_path(configuration, target, name))
        if held is None or held.get("target") != target or held.get("step") != name:
            held = {}
        state = (
            "no-op" if held.get("written") == "no-op"
            else "written" if held.get("written")
            else "handed over" if held.get("handed_over")
            else "not made"
        )
        out.append({
            "step": name,
            "state": state,
            "prepared": config.as_list(held.get("verified") or []),
        })
    return out


def _writes_line(writes: list[_Write]) -> str:
    """The writes made and not made, in one sentence a report can carry."""
    parts = []
    for state in ("written", "no-op", "handed over", "not made"):
        named = [str(each["step"]) for each in writes if each["state"] == state]
        parts.append(f"{state}: {', '.join(named) if named else 'none'}")
    return "Of this target's live data steps — " + "; ".join(parts) + " (§ 35)."


def _on_this_side(phases: list[_Step], sides: Block, side: str | None) -> list[_Step]:
    """The prepared commands that fall on the side asked for, or all of them."""
    if side is None:
        return phases
    return [each for each in phases if sides[_phase(each["step"])] == side]


def prepare(
    configuration: config.Config,
    target: str,
    step: str | None = None,
    side: str | None = None,
    chosen: list[str] | None = None,
    grouping: str | None = None,
) -> Answer | None:
    """The dump, the dump read back, the rehearsal — and then a stop.

    ⛔ **The stop is the outcome rather than a failure**: the go is the person's
    and the rehearsal's output is what it is given on, so a pass that ran these
    three and then wrote would have approved on their behalf (§ 35).

    ⛔ **And the dump runs whether or not anything is pending.** What a deploy
    turns out to write against a store is not fully known until it has run, and a
    dump taken afterwards records the damage rather than the state before it.

    ⚠️ **`side` runs only the phases placed on that side of the invocation**,
    which is how a step whose dump falls before the deploy and whose rehearsal
    falls after it is prepared in two calls. Omitted, every phase runs — which is
    the single block exactly as it always was, and is refused for a step whose
    phases fall on both sides.

    ⚠️ **`chosen` is the run's § 33 choices**, which place a chosen side; the
    sides it resolves to are what the record keeps, so a later side or the write
    handed another selection is refused rather than read as this one (§ 35).
    `grouping` is kept beside them for the same reason, where the step places it.
    """
    read = configuration.live_data_step(target, chosen, grouping)
    if read["found"] is None:
        return None
    block = _which(read, step)
    answer = _plan_of(configuration, target, read, block)
    root = answer["code_root"]
    sides = answer["sides"]
    name = block.get("name")
    path = _record_path(configuration, target, name)
    answer["ran"] = []
    answer["stopped_at"] = None
    answer["preview"] = None
    answer["nothing_pending"] = None
    answer["rehearsal"] = None
    answer["side"] = side
    nothing_stated = config.live_data_nothing_pending(block)
    stated = [each for each in answer["steps"] if each["stated"]]
    if side is None and len({sides[_phase(each["step"])] for each in stated}) > 1:
        answer["stopped_at"] = stated[0]["step"]
        answer["report"].insert(
            0,
            "Nothing ran: this step's phases fall on both sides of the invocation, "
            "so it is prepared one side at a time with --side, never all at once — "
            "running them together would take the later phases on the wrong side "
            "of the deploy (§ 35).",
        )
        return answer
    if not stated:
        # ⛔ No backup, preview or rehearsal: nothing is prepared, and the reading
        # is still recorded, so the write is entered no differently (§ 35).
        if os.path.exists(path):
            os.remove(path)
        _clear_later(configuration, target, read, block)
        _keep(path, {"target": target, "step": name, "order": answer["order"],
                     "sides": sides, "grouping": answer["grouping"], "preview": None,
                     "rehearsal": None, "verified": []})
        answer["record_at"] = path
        answer["report"].insert(
            0,
            "Nothing was prepared: this step takes no backup and states no preview "
            "and no rehearsal. ⛔ The step stops here: the write is the person's "
            "act, and the go is asked on the plan above alone (§ 35).",
        )
        return answer
    here = _on_this_side(stated, sides, side)
    if not here:
        answer["nothing_on_side"] = True
        answer["report"].insert(
            0,
            f"No prepared phase of this step falls {side}, so nothing ran and the "
            "reading on record is untouched (§ 35).",
        )
        return answer
    # ⛔ A step's sequence starts at its first stated phase -- the dump, or the
    # first of preview and rehearsal where the step takes no backup (§ 35).
    starts_here = stated[0] in here
    before = [each["step"] for each in stated[: stated.index(here[0])]]
    record: Block | None
    if starts_here:
        # ⛔ A fresh reading: whatever an earlier deploy left for this step, or for
        # a step that starts after it, is not this deploy's evidence.
        if os.path.exists(path):
            os.remove(path)
        _clear_later(configuration, target, read, block)
        record = {
            "target": target, "step": name, "order": answer["order"],
            "sides": sides, "grouping": answer["grouping"], "preview": None,
            "nothing_pending": None, "rehearsal": None, "verified": [],
        }
    else:
        # ⛔ A later side of a sequence that began earlier: what it follows has to
        # be on record, or this side would be a rehearsal with no dump behind it.
        record = _held(path)
        if (
            record is None
            or record.get("target") != target
            or record.get("step") != name
            or record.get("sides") != sides
            or record.get("grouping") != answer["grouping"]
            or not set(before) <= set(config.as_list(record.get("verified")))
        ):
            answer["stopped_at"] = here[0]["step"]
            answer["writes"] = _writes(configuration, target, read)
            answer["report"].insert(
                0,
                f"The deploy stops: {here[0]['step']} falls {side}, after "
                f"{', '.join(before)}, which is not on record for this step"
                + (
                    " under the sides this run takes"
                    if record is not None and record.get("sides") != sides
                    else ""
                )
                + (
                    f" under the grouping value {answer['grouping']!r}"
                    if record is not None and record.get("sides") == sides
                    and record.get("grouping") != answer["grouping"]
                    else ""
                )
                + ", so it would follow nothing. ⛔ What it follows runs first, on "
                "its own side (§ 35). "
                + _writes_line(answer["writes"]),
            )
            return answer
    for each in here:
        if each["step"] == "preview" and answer["preview_at"] and os.path.isfile(
            answer["preview_at"]
        ):
            # ⛔ An earlier run's listing is not this one's: cleared before the
            # command runs, so a preview that wrote nothing reads as empty rather
            # than as the last deploy's pending writes (§ 35).
            os.remove(answer["preview_at"])
        outcome = _run(str(each["command"]), root)
        answer["ran"].append(_ran(outcome, each["step"]))
        # ⛔ The one non-zero status a preview may exit with and not fail: the one
        # the step states as nothing pending. Every other one stops (§ 35).
        none_by_exit = (
            each["step"] == "preview"
            and nothing_stated is not None
            and nothing_stated[0] == "exit"
            and outcome["ran"]
            and outcome["status"] == nothing_stated[1]
        )
        if not outcome["ran"] or (outcome["status"] != 0 and not none_by_exit):
            answer["stopped_at"] = each["step"]
            answer["writes"] = _writes(configuration, target, read)
            answer["report"].insert(
                0,
                f"The deploy stops: {each['step']} "
                + (
                    "could not be run at all, so it is reported unestablished "
                    "rather than failed"
                    if not outcome["ran"]
                    else f"exited {outcome['status']}"
                )
                + ". ⛔ The deploy and not the step (§ 35), and nothing after "
                "this ran."
                + (" " + _writes_line(answer["writes"]) if read.get("listed") else ""),
            )
            return answer
        if each["step"] == "preview":
            shown, why = _read_preview(outcome, answer["preview_at"])
            answer["preview"] = shown
            if shown is None:
                answer["stopped_at"] = each["step"]
                answer["writes"] = _writes(configuration, target, read)
                answer["report"].insert(
                    0,
                    f"The deploy stops: the preview {why}, so the go would show "
                    "nothing of the writes it approves. ⛔ Empty is a failed preview "
                    "and not a clean one (§ 35), and nothing after this ran."
                    + (" " + _writes_line(answer["writes"]) if read.get("listed") else ""),
                )
                return answer
            if nothing_stated is not None and nothing_stated[0] == "exit":
                answer["nothing_pending"] = none_by_exit
            elif nothing_stated is not None:
                # ⛔ Asked only of a preview that succeeded, and read by its exit
                # status alone: anything but zero, or a command that could not run,
                # is writes pending, so a failure here never skips a go (§ 35).
                check = _run(str(nothing_stated[1]), root)
                answer["ran"].append(_ran(check, "preview.nothing_pending_run"))
                answer["nothing_pending"] = check["ran"] and check["status"] == 0
        if each["step"] == "rehearse":
            answer["rehearsal"] = outcome["output"] or _UNREAD
            if not outcome["output"]:
                answer["stopped_at"] = each["step"]
                answer["writes"] = _writes(configuration, target, read)
                answer["report"].insert(
                    0,
                    "The deploy stops: the rehearsal produced no output, so there "
                    "is nothing for a person to read and the go would be given on "
                    "nothing. ⛔ Reported unread rather than clean (§ 11)."
                    + (" " + _writes_line(answer["writes"]) if read.get("listed") else ""),
                )
                return answer
    # ⛔ Written only once every command on this side came back, so a record on
    # disk is evidence that what it lists completed rather than that it started.
    verified = config.as_list(record.get("verified")) + [
        outcome["step"] for outcome in answer["ran"]
    ]
    record["verified"] = verified
    if answer["preview"] is not None:
        record["preview"] = answer["preview"]
        record["nothing_pending"] = answer["nothing_pending"]
    else:
        answer["preview"] = _text_or_none(record.get("preview"))
        kept = record.get("nothing_pending")
        answer["nothing_pending"] = kept if isinstance(kept, bool) else None
    if answer["rehearsal"] is not None:
        record["rehearsal"] = answer["rehearsal"]
    else:
        answer["rehearsal"] = _text_or_none(record.get("rehearsal"))
    _keep(path, record)
    answer["record_at"] = path
    owed = [each["step"] for each in stated if each["step"] not in verified]
    took = (
        "The dump is taken and read back"
        if answer["backup_absent"] is None
        else "This step takes no backup"
    )
    answer["report"].insert(
        0,
        (
            took
            + (
                (
                    f", the preview of the pending writes is at {answer['preview_at']}"
                    if answer["preview_at"]
                    else ", the preview of the pending writes is above, whole"
                )
                + " -- ⛔ a preview and not a rehearsal"
                if answer["preview"]
                else ", this target states no preview"
            )
            + (
                ", the rehearsal ran and its output is above"
                if answer["rehearsal"]
                else " and this target states no rehearsal"
            )
            + (
                f". The preview stated nothing pending by {answer['nothing_pending_by']}, "
                "so no go is asked: the write is entered with none and recorded as a "
                "no-op, nothing run against the store (§ 35)."
                if answer["nothing_pending"]
                else ". ⛔ The step stops here: the write is the person's act, and the go "
                "is asked on what is above rather than before any of it existed (§ 35)."
            )
        )
        if not owed
        else (
            # ⛔ Whatever is owed is named, the preview as much as the rehearsal: a
            # report saying only that the dump was taken reads as a step ready
            # for its go.
            took + "; "
            + ", ".join(owed)
            + " falls on the other side of the invocation and is still owed, so no go "
            "is asked yet — a write is never reached before its own preview or "
            "rehearsal (§ 35)."
        ),
    )
    return answer


def apply(
    configuration: config.Config,
    target: str,
    go: str,
    step: str | None = None,
    chosen: list[str] | None = None,
    grouping: str | None = None,
) -> Answer | None:
    """The write, under a go that names what it is a go for. `None` where none.

    ⛔ **Four refusals before anything runs**, and each is a stop rather than a
    warning: no record from `prepare`, a record for another target or step or
    one missing a phase this write follows, a go missing any value it binds to --
    the target by its name, the rehearsal's verdict in one of `GO_VERDICT_WORDS`
    or *no rehearsal* where none is stated, the step on a listed one, *no backup*
    where none is taken, the side taken where the side is a choice, and the
    grouping value where the step places one -- and a target whose configuration states
    that a person performs the write. ⚠️ A reading taken under other sides than
    `chosen` resolves to is no completed preparation for this write (§ 35), and
    neither is one taken under another grouping value; the go names the value
    where the step places it (§ 33).

    ⚠️ **The one write entered with no go is the one that will not happen**: a
    completed preparation whose preview stated nothing pending is recorded as
    `written: no-op`, with nothing run and `go` unread. Any other write with an
    empty `go` is refused (§ 35).
    """
    read = configuration.live_data_step(target, chosen, grouping)
    if read["found"] is None:
        return None
    block = _which(read, step)
    answer = _plan_of(configuration, target, read, block)
    name = block.get("name")
    answer["written"] = False
    # ⛔ A field of its own, because `written: False` is **two** outcomes and the
    # invocation has to tell them apart: a write that was refused or failed, and a
    # write this target states is the operator's. ⚠️ Without it, a target whose
    # `apply_by` is `person` reported every deploy as a stop — measured, and
    # firing on exactly the shape § 35 writes the key for.
    answer["handed_over"] = False
    answer["ran"] = []
    path = _record_path(configuration, target, name)
    held = _held(path)
    on_record: Block = held if held is not None else {}
    # ⛔ **What this write follows has to be on record, whatever the placement**:
    # the dump taken and read back, and the rehearsal where one is stated. A
    # deploy that took the phases out of order, or a go that overruled `order`
    # into a placement that would, reaches no write (§ 35).
    owed = [
        each["step"] for each in answer["steps"]
        if each["stated"]
        and each["step"] not in set(config.as_list(on_record.get("verified")))
    ]
    # ⛔ A reading taken under other sides is another deploy's: a go is for the
    # selection it showed, and one that changed after the dump is prepared again
    # (§ 33, § 35).
    other_sides = held is not None and held.get("sides") != answer["sides"]
    other_grouping = held is not None and held.get("grouping") != answer["grouping"]
    if (
        held is None
        or held.get("target") != target
        or held.get("step") != name
        or owed
        or other_sides
        or other_grouping
    ):
        answer["writes"] = _writes(configuration, target, read)
        answer["report"].insert(
            0,
            "Nothing was written: no completed preparation is on record for "
            f"{target!r}"
            + (f", step {name!r}" if name is not None else "")
            + (
                f" — {', '.join(owed)} is not on record"
                if held is not None and held.get("target") == target
                and held.get("step") == name and owed
                else ""
            )
            + (
                " — the reading on record was taken with the phases placed "
                + ", ".join(
                    f"{phase} {side}"
                    for phase, side in config.as_block(on_record.get("sides") or {}).items()
                    if side
                )
                + ", and this run places them "
                + ", ".join(f"{phase} {side}" for phase, side in answer["sides"].items() if side)
                if other_sides
                else ""
            )
            + (
                f" — the reading on record was taken under the grouping value "
                f"{on_record.get('grouping')!r}, and this run places {answer['grouping']!r}"
                if other_grouping
                else ""
            )
            + ", so its reading is incomplete: the dump unverified or the "
            "rehearsal unread. "
            "⛔ The step cannot be entered at the write (§ 35)."
            + (" " + _writes_line(answer["writes"]) if read.get("listed") else ""),
        )
        return answer
    # ⛔ A preview that stated nothing pending leaves no write for a go to approve:
    # nothing runs against the store and the step is recorded as a no-op. Only a
    # reading kept as `True` by a step that still states how it says so licenses
    # it -- a preview that listed writes or failed never does (§ 35).
    if held.get("nothing_pending") is True and answer["nothing_pending_by"] is not None:
        answer["written"] = "no-op"
        answer["preview_shown"] = held.get("preview")
        answer["rehearsal_read_as"] = held.get("rehearsal")
        _keep(path, {**held, "written": "no-op"})
        answer["writes"] = _writes(configuration, target, read)
        answer["report"].insert(
            0,
            "No go was asked and nothing was written"
            + (f" for step {name!r}" if name is not None else "")
            + f": the preview stated nothing pending by {answer['nothing_pending_by']}, "
            "so the step is recorded as `written: no-op` and the store is unchanged "
            "(§ 35)."
            + (" " + _writes_line(answer["writes"]) if read.get("listed") else ""),
        )
        return answer
    # ⛔ The go held to what it is a go for, which is § 29's binding for a
    # dispatch met one facet over. ⚠️ The words are never composed to satisfy
    # this: a role that filled in the form would have a form rather than an
    # approval, so a go that is short is refused and reported, never rewritten.
    said = go or ""
    missing = []
    # ⛔ The target by its own name: what the write is approved against.
    if not _names(said, target):
        missing.append(f"target {target!r}")
    # ⛔ The rehearsal's verdict in one of the accepted words, or -- where the
    # step states none -- that there was no rehearsal, which is what the go was
    # asked with (§ 35).
    if _rehearsal_stated(block):
        if not any(_names(said, word) for word in GO_VERDICT_WORDS):
            missing.append(_verdict_line(True))
    elif not _names(said, GO_NO_REHEARSAL):
        missing.append(GO_NO_REHEARSAL)
    # ⛔ On a listed step the go names that step too: each write has its own go,
    # and one naming another step, or none, licenses nothing (§ 35).
    if name is not None and not _names(said, str(name)):
        missing.append(f"step {name!r}")
    # ⛔ On a step taking no backup the go says so, or it approved a write it
    # was not told nothing could recover the store from (§ 35).
    if answer["backup_absent"] is not None and not _names(said, GO_MUST_NAME_NO_BACKUP):
        missing.append(GO_MUST_NAME_NO_BACKUP)
    # ⛔ Where the side is a choice the go names the side taken, or it approved a
    # write without saying which side of the new code it lands on (§ 35).
    for one in answer["side_chosen"]:
        if not _names(said, str(one["value"])):
            missing.append(f"side {one['value']!r}")
    # ⛔ Where a command places the grouping value the go names it, or it approved
    # a write against a version it never said (§ 33).
    if answer["grouping"] is not None and not _names(said, str(answer["grouping"])):
        missing.append(f"grouping value {answer['grouping']!r}")
    if missing:
        answer["report"].insert(
            0,
            "Nothing was written: the go names "
            + " and ".join(f"no {what}" for what in missing)
            + ". ⛔ A go is an approval of something, so one that names neither "
            "what it approves nor the reading it was given is an answer nobody "
            "can reconstruct (§ 35). ⚠️ It is reported rather than rewritten.",
        )
        return answer
    answer["go"] = go
    answer["preview_shown"] = held.get("preview")
    answer["rehearsal_read_as"] = held.get("rehearsal")
    if answer["apply_by"] == "person":
        answer["handed_over"] = True
        _keep(path, {**held, "handed_over": True})
        answer["writes"] = _writes(configuration, target, read)
        answer["report"].insert(
            0,
            "⛔ **No write was made.** This target states that a person performs "
            f"it, so the command is handed over whole: {answer['apply']}\n"
            f"Run it in {answer['code_root']}. "
            + (
                "The dump is verified"
                if answer["backup_absent"] is None
                else "No dump was taken, this step taking none"
            )
            + ", the rehearsal where one is stated was read, and the go above is "
            "recorded — what is left is the act, which is yours (§ 35).",
        )
        return answer
    outcome = _run(str(answer["apply"]), answer["code_root"])
    answer["ran"].append(_ran(outcome, "apply"))
    answer["written"] = outcome["ran"] and outcome["status"] == 0
    if answer["written"]:
        _keep(path, {**held, "written": True})
    answer["writes"] = _writes(configuration, target, read)
    if not answer["written"]:
        answer["report"].insert(
            0,
            "The deploy stops: the write "
            + (
                "could not be run at all"
                if not outcome["ran"]
                else f"exited {outcome['status']}"
            )
            + ". ⛔ **What the store is left holding is unestablished by this "
            "module** and is named rather than omitted: the command may have "
            "written part of what it was asked for, and the verified dump is "
            f"what a recovery reads. The dump was taken by: {_dump(answer)} "
            "(§ 35)."
            + (" " + _writes_line(answer["writes"]) if read.get("listed") else ""),
        )
        return answer
    answer["report"].insert(
        0,
        "The write ran and exited zero. ⚠️ **That is a fact about the invocation "
        "and not about what the store now holds** — § 33's own rule for a deploy, "
        "which reads no differently here.",
    )
    return answer


def _report(
    configuration: config.Config,
    target: str,
    chosen: list[str] | None = None,
    grouping: str | None = None,
) -> Report:
    """What this target states, without running any of it."""
    read = configuration.live_data_step(target, chosen, grouping)
    answer = (
        None if read["found"] is None
        else plan(configuration, target, chosen=chosen, grouping=grouping)
    )
    if answer is None:
        return {
            "target": target,
            "live_data_step": None,
            "names": read["names"],
            "report": read["report"],
        }
    if answer.get("listed"):
        return {
            "target": target,
            "live_data_step": read["found"],
            "names": read["names"],
            "plans": answer["plans"],
            "report": answer["report"],
        }
    return {
        "target": target,
        "live_data_step": read["found"],
        "names": read["names"],
        "order": answer["order"],
        "sides": answer["sides"],
        "side_chosen": answer["side_chosen"],
        "apply_by": answer["apply_by"],
        "reads_record": answer["reads_record"],
        "steps": answer["steps"],
        "report": answer["report"],
    }


# --- the suite -------------------------------------------------------------


class _Stated(config.Config):
    """A configuration answering only what this module reads.

    ⛔ **At the accessor seam and not at the reader's**: every arm below is about
    what this module does with a block, and a fake at the parse would make each
    one assert the parse instead. What holds the block's own shape is the
    reader's own suite, where the refusals are.
    """

    def __init__(
        self, block: Value, root: str, *, not_live: bool = False, name: str = "a-target",
        artifacts: str | None = None, choices: list[Value] | None = None,
        grouping: str = "none",
    ) -> None:
        self._block = block
        self._root = root
        self._not_live = not_live
        self._name = name
        self._artifacts = artifacts
        self._choices = choices
        self._grouping = grouping

    # ⛔ A property, because the reader's is one: a fake answering a call where
    # the reader answers an attribute let every arm here pass while the
    # invocation raised on the first real configuration it was given.
    @property
    def code_root(self) -> str:
        return self._root

    def get(self, path: str, default: Value = None) -> Value:
        if path == "context.artifacts.dir":
            return self._artifacts
        if path == "deploy":
            # ⚠️ The one entry the reader's own choice resolution reads, stated
            # in the shape that runs no command, so a planted choice is resolved
            # and refused by `deploy_target` itself rather than by a copy here.
            entry: Block = {"name": self._name, "not_live": self._not_live,
                     "invoke": "by_hand", "workflow": "a-workflow", "ref": "main",
                     "grouping": self._grouping}
            if self._choices:
                entry["choices"] = self._choices
            return [entry]
        return default

    def _resolved(self, target: str, chosen: list[str] | None, grouping: str | None) -> Block:
        """The run's choices and grouping value, by the reader's own `deploy_target`."""
        return config.Config.deploy_target(self, target, chosen, grouping)

    def live_data_step(
        self, target: str, chosen: list[str] | None = None, grouping: str | None = None
    ) -> Block:
        if target != self._name:
            return {
                "target": None, "found": None, "steps": [], "reads_record": False,
                "names": [self._name], "report": ["a planted absence of the target"],
            }
        if self._block is None:
            return {
                "target": {"name": self._name, "not_live": self._not_live},
                "found": None, "steps": [], "reads_record": False,
                "names": [self._name],
                "report": ["a planted target carrying no block"],
            }
        # ⛔ The steps are the accessor's own derivation, called rather than
        # restated: a fake that placed the phases itself would let the arms below
        # assert its placement instead of the one the loader holds.
        listed = isinstance(self._block, list)
        blocks: list[Value] = self._block if isinstance(self._block, list) else [self._block]
        resolved = self._resolved(target, chosen, grouping)
        shown: Block = {
            config.as_text(one["name"]): one for one in config.as_blocks(resolved["choices"])
        }
        resolved_grouping = resolved["grouping"]
        steps = config.live_data_steps(
            blocks, shown, resolved_grouping if isinstance(resolved_grouping, str) else None
        )
        return {
            "target": {"name": self._name, "not_live": self._not_live},
            "found": self._block,
            "steps": steps,
            "listed": listed,
            "reads_record": self._not_live is False,
            "names": [self._name],
            "report": [],
        }


def _a_tree(files: dict[str, str]) -> str:
    """A throwaway tree carrying the given files, each made executable."""
    root = tempfile.mkdtemp(prefix="mjolnir-live-data-")
    for name, text in files.items():
        full = os.path.join(root, name)
        os.makedirs(os.path.dirname(full) or root, exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(full, 0o755)
    return root


def _a_block(**overrides: Value) -> Block:
    """The smallest block this module reads, to break one key of at a time.

    ⚠️ Every command is a script in the planted tree rather than a shell builtin:
    an arm asserting a non-zero status has to be able to *produce* one, and a
    builtin would make the arm depend on which shell the host runs.
    """
    block: Block = {
        "backup": {"run": "./dump", "verify": "./read-back"},
        "rehearse": "./dry",
        "apply": "./write",
        "apply_by": "procedure",
        "order": "before_invoke",
        "record": "./released",
    }
    block.update(overrides)
    return {key: value for key, value in block.items() if value is not None}


def _scripts(**status: tuple[int, str]) -> dict[str, str]:
    """A tree of commands, each exiting and printing what the arm needs.

    The default is every command succeeding and the rehearsal saying something a
    person can read, which is the state every arm about a *failure* breaks one
    command of.
    """
    out: dict[str, str] = {}
    for name, (code, says) in {
        "dump": (0, "wrote a dump"),
        "read-back": (0, "every table is in it"),
        "dry": (0, "no divergence; two statements would run"),
        "preview": (0, "pending: store/0002.sql, store/0003.sql"),
        "write": (0, "two statements ran"),
        "released": (0, "store/0001.sql"),
    }.items():
        code, says = status.get(name, (code, says))
        out[name] = f"#!/bin/sh\nprintf '%s\\n' {shlex.quote(says)}\nexit {code}\n"
    return out


def _a_go() -> str:
    """A go naming the values § 35 binds one to, written as a person would."""
    return "Go a-target, rehearsal clean."


def _a_go_unrehearsed() -> str:
    """The same go on a step stating no rehearsal, which it says in the verdict's place."""
    return "Go a-target, no rehearsal."


def _answered(answer: Answer | None) -> Answer:
    """The answer for a step an arm planted, which is never the stated absence."""
    if answer is None:
        raise AssertionError("a planted step was answered as absent")
    return answer


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, saw: str = "") -> None:
        nonlocal failures
        if held:
            print(f"  ok    {label}")
        else:
            failures += 1
            print(f"  FAIL  {label}" + (f": {saw}" if saw else ""))

    print("The ordering, which is what this module is for:")
    root = _a_tree(_scripts())
    stated = _Stated(_a_block(), root, artifacts=_a_tree({}))
    answer = _answered(plan(stated, "a-target"))
    check(
        "the plan names every step in the order § 35 states",
        [step["step"] for step in answer["steps"]] == list(PREPARED),
        f"planned {[step['step'] for step in answer['steps']]!r}",
    )
    check(
        "and the plan runs nothing",
        "ran" not in answer,
        f"answered {sorted(answer)!r}",
    )
    check(
        "a target this project does not state answers None rather than an empty plan",
        plan(stated, "another-target") is None,
    )
    check(
        "a target carrying no block answers None too, and says which it was",
        plan(_Stated(None, root), "a-target") is None,
    )

    print("\nEvery stop, each planted alone — and each stops the deploy:")
    for label, broken, at in (
        ("a dump that cannot be taken", {"dump": (1, "no such store")}, "backup.run"),
        ("a dump nothing can read back", {"read-back": (1, "not an archive")},
         "backup.verify"),
        # ⛔ Where a divergence has to land: § 35 states the exit status is the
        # verdict, so a project whose dry variant finds one makes its own command
        # say so. ⚠️ A reading of the *output* was written first and removed — the
        # passing output carries the same word as the failing one.
        ("a rehearsal that exits non-zero on a divergence",
         {"dry": (2, "DIVERGENCE: a statement no longer applies")}, "rehearse"),
        # ⛔ And the one § 11 makes a stop rather than a pass: a rehearsal with no
        # output is a go given on nothing.
        ("a rehearsal that printed nothing", {"dry": (0, "")}, "rehearse"),
    ):
        broken_at = _a_tree({})
        tree = _a_tree(_scripts(**broken))
        answer = _answered(prepare(
            _Stated(_a_block(), tree, artifacts=broken_at), "a-target"
        ))
        check(
            f"{label} stops at {at}",
            answer["stopped_at"] == at and answer.get("record_at") is None,
            f"stopped at {answer['stopped_at']!r}",
        )
        # ⛔ The path is this run's own, derived from the same artifacts directory
        # `prepare` was handed. ⚠️ Written as a bare `_Stated` first, which
        # resolved to the system temporary directory instead and made every one of
        # these arms pass without asserting anything.
        check(
            f"and {label} leaves no record for an apply to find",
            not os.path.exists(
                _record_path(_Stated(_a_block(), tree, artifacts=broken_at), "a-target")
            ),
        )

    print("\nWhat a completed preparation is, and what it refuses to do next:")
    artifacts = _a_tree({})
    tree = _a_tree(_scripts())
    ready = _Stated(_a_block(), tree, artifacts=artifacts)
    # ⛔ Issue 485: `~` was left literal and the record landed under `./~` in the code root.
    homed = _record_path(_Stated(_a_block(), tree, artifacts=os.path.join("~", "a-store")), "a-target")
    check(
        "a `~` store puts the record in the home directory, never under a literal `~`",
        os.path.dirname(homed) == os.path.join(os.path.expanduser("~"), "a-store"),
        homed,
    )
    in_tree = _record_path(
        _Stated(_a_block(), tree, artifacts=os.path.join(tree, "r")), "a-target"
    )
    check(
        "a store inside the code root puts the record in the temporary directory, not the tree",
        os.path.dirname(in_tree) == tempfile.gettempdir(),
        in_tree,
    )
    answer = _answered(prepare(ready, "a-target"))
    check(
        "every step the block states ran, in order",
        [outcome["step"] for outcome in answer["ran"]]
        == ["backup.run", "backup.verify", "rehearse"],
        f"ran {[outcome['step'] for outcome in answer['ran']]!r}",
    )
    check(
        "the rehearsal's output is carried for a person to read",
        answer["rehearsal"] and "no divergence" in answer["rehearsal"],
        f"read {answer['rehearsal']!r}",
    )
    check("and a record is left for the write to find", os.path.exists(answer["record_at"]))
    # ⛔ The stop is the outcome: nothing in a completed preparation says the
    # write happened, and an arm asserting that is what keeps a later edit from
    # quietly running it here.
    check(
        "a completed preparation writes nothing itself",
        "written" not in answer,
        f"answered {sorted(answer)!r}",
    )

    print("\nThe go, held to what it is a go for:")
    for label, go in (
        ("a go that is merely a yes", "yes"),
        ("a go naming the target and not the reading", "yes, deploy a-target"),
        ("a go naming the reading and not the target",
         "the rehearsal's verdict was no divergence"),
        # ⛔ The placeholder phrases are not the values: a go carrying them and
        # neither the target's name nor a verdict word approved nothing.
        ("a go carrying the placeholder phrases and no value",
         "yes, the target, and the rehearsal's verdict"),
        ("a go naming a target that only contains the name", "go a-target-2, clean"),
        ("a go that is empty", ""),
    ):
        answer = _answered(apply(ready, "a-target", go))
        check(
            f"{label} is refused and nothing is written",
            answer["written"] is False and "the go names" in " ".join(answer["report"]),
            f"reported {answer['report'][:1]!r}",
        )
    answer = _answered(apply(ready, "a-target", _a_go()))
    check(
        "a go naming both writes",
        answer["written"] is True,
        f"reported {answer['report'][:1]!r}",
    )
    check(
        "and says that exiting zero is a fact about the invocation",
        "not about what the store now holds" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )

    print("\nThe write that cannot be entered without a preparation:")
    fresh = _Stated(_a_block(), _a_tree(_scripts()), artifacts=_a_tree({}))
    answer = _answered(apply(fresh, "a-target", _a_go()))
    check(
        "a write with no completed preparation on record is refused",
        answer["written"] is False
        and "no completed preparation" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    # ⛔ A record written for another target may not license this one's write, and
    # ⚠️ **the arm that reaches that comparison is the one the file name cannot
    # catch**: a record is kept per target, so two differently-named targets
    # already miss each other by path. What collides is a pair of names the slug
    # cannot tell apart — `a target` and `a-target` — which is why `prepare`
    # writes the name itself into the record and this compares that.
    #
    # ⚠️ Measured: written first as two plainly different names, the arm stayed
    # green with the comparison removed, having been refused by the
    # does-the-file-exist branch above it instead.
    shared = _a_tree({})
    spaced = _Stated(
        _a_block(), _a_tree(_scripts()), artifacts=shared, name="a target"
    )
    prepared_elsewhere = _answered(prepare(spaced, "a target"))
    borrowed = _Stated(_a_block(), _a_tree(_scripts()), artifacts=shared)
    check(
        "the two names collide on one record path, which is what makes the arm below reach",
        prepared_elsewhere["record_at"] == _record_path(borrowed, "a-target"),
        f"prepared at {prepared_elsewhere['record_at']!r}",
    )
    answer = _answered(apply(borrowed, "a-target", _a_go()))
    check(
        "and one prepared for another target is refused as well",
        answer["written"] is False
        and "no completed preparation" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )

    print("\nThe hand-over, where the target states a person performs the write:")
    by_hand_artifacts = _a_tree({})
    by_hand_tree = _a_tree(_scripts())
    by_hand = _Stated(
        _a_block(apply_by="person"), by_hand_tree, artifacts=by_hand_artifacts
    )
    prepared = _answered(prepare(by_hand, "a-target"))
    check(
        "the preparation runs in full, the hand-over being about the write alone",
        prepared["stopped_at"] is None and prepared.get("record_at"),
        f"stopped at {prepared['stopped_at']!r}",
    )
    answer = _answered(apply(by_hand, "a-target", _a_go()))
    check(
        "the write is handed over and nothing is written",
        answer["written"] is False
        and "No write was made" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    check(
        "and the command is handed over whole",
        config.as_text(_a_block()["apply"]) in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    # ⛔ **A hand-over is an outcome and not a stop**, which § 35 states and which
    # the invocation has to agree with: a target whose write is the operator's
    # reaches this on every single deploy, so reading it as a failure would report
    # every such deploy as broken. ⚠️ Reproduced before the field existed —
    # `written` was `False` for both a hand-over and a refused go, and the
    # invocation read the two the same way and exited 1 for each.
    check(
        "the hand-over is marked as one, so the invocation does not read it as a stop",
        answer.get("handed_over") is True and answer.get("stopped_at") is None,
        f"answered {answer.get('handed_over')!r}",
    )
    refused = _answered(apply(by_hand, "a-target", "yes"))
    check(
        "while a refused go on the same target is not marked handed over",
        refused.get("handed_over") is not True,
        f"answered {refused.get('handed_over')!r}",
    )
    # ⛔ The go is asked either way, which is what `apply_by` does *not* decide:
    # a short go is refused before the hand-over is reached, so the key says who
    # runs the command and never whether it was approved.
    answer = _answered(apply(by_hand, "a-target", "yes"))
    check(
        "a hand-over under a go that names nothing is still refused",
        "the go names" in " ".join(answer["report"])
        and "No write was made" not in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )

    print("\nThe write that ran and failed, and what the report may not omit:")
    broken_artifacts = _a_tree({})
    broken_tree = _a_tree(_scripts(write=(1, "one statement of two applied")))
    failing = _Stated(_a_block(), broken_tree, artifacts=broken_artifacts)
    prepare(failing, "a-target")
    answer = _answered(apply(failing, "a-target", _a_go()))
    check(
        "a failed write is reported as a stop",
        answer["written"] is False and "The deploy stops" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    check(
        "and names what the store is left holding as unestablished",
        "left holding is unestablished" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    check(
        "and names the dump a recovery reads",
        config.as_text(config.as_block(_a_block()["backup"])["run"])
        in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )

    print("\nThe rehearsal a project does not state:")
    none_artifacts = _a_tree({})
    without = _Stated(
        _a_block(rehearse=None), _a_tree(_scripts()), artifacts=none_artifacts
    )
    answer = _answered(prepare(without, "a-target"))
    check(
        "the step completes with no rehearsal run",
        answer["stopped_at"] is None
        and [outcome["step"] for outcome in answer["ran"]]
        == ["backup.run", "backup.verify"],
        f"ran {[outcome['step'] for outcome in answer['ran']]!r}",
    )
    # ⛔ Reported as *no rehearsal* and never as a clean one, which is § 35's own
    # rule and the direction a reader would otherwise read silence in.
    check(
        "and the report says there was none rather than that it passed",
        "states no rehearsal" in " ".join(answer["report"]),
        f"reported {answer['report']!r}",
    )
    check(
        "while the row stays in the plan, marked stated nowhere",
        [step["stated"] for step in answer["steps"]] == [True, True, False, False],
        f"planned {answer['steps']!r}",
    )

    print("\nThe preview of the pending writes, which is never a rehearsal:")
    with_preview = _Stated(
        _a_block(preview={"run": "./preview"}), _a_tree(_scripts()), artifacts=_a_tree({})
    )
    answer = _answered(prepare(with_preview, "a-target"))
    check(
        "the preview runs after the verified dump and before the rehearsal",
        [outcome["step"] for outcome in answer["ran"]]
        == ["backup.run", "backup.verify", "preview", "rehearse"],
        f"ran {[outcome['step'] for outcome in answer['ran']]!r}",
    )
    check(
        "its output is carried whole for the go, beside the rehearsal's and apart from it",
        answer["preview"] == "pending: store/0002.sql, store/0003.sql"
        and "no divergence" in (answer["rehearsal"] or "")
        and "pending" not in (answer["rehearsal"] or ""),
        f"preview {answer['preview']!r}, rehearsal {answer['rehearsal']!r}",
    )
    answer = _answered(apply(with_preview, "a-target", _a_go()))
    check(
        "and the write made under the go carries the preview it was shown",
        answer["written"] is True
        and answer.get("preview_shown") == "pending: store/0002.sql, store/0003.sql",
        f"reported {answer['report'][:1]!r}",
    )
    # ⛔ The target the key was written for: a preview and no rehearsal. The
    # listing is shown and the step is still reported as having no rehearsal.
    alone = _Stated(
        _a_block(preview={"run": "./preview"}, rehearse=None),
        _a_tree(_scripts()), artifacts=_a_tree({}),
    )
    answer = _answered(prepare(alone, "a-target"))
    check(
        "a preview with no rehearsal is reported as no rehearsal, the preview beside it",
        answer["stopped_at"] is None
        and answer["rehearsal"] is None
        and answer["preview"]
        and "states no rehearsal" in answer["report"][0]
        and "a preview and not a rehearsal" in answer["report"][0],
        f"reported {answer['report'][:1]!r}",
    )
    at_path = _a_tree(dict(_scripts(), **{
        "preview-to-file": "#!/bin/sh\necho 'pending: store/0002.sql' > pending.txt\n",
    }))
    answer = _answered(prepare(
        _Stated(_a_block(preview={"run": "./preview-to-file", "at": "pending.txt"}),
                at_path, artifacts=_a_tree({})),
        "a-target",
    ))
    check(
        "a preview written to a stated path is read back there, and the go names the path",
        answer["stopped_at"] is None
        and answer["preview_at"] == os.path.join(at_path, "pending.txt")
        and answer["preview"] == "pending: store/0002.sql"
        and os.path.join(at_path, "pending.txt") in answer["report"][0],
        f"reported {answer['report'][:1]!r}",
    )
    stale = _a_tree(dict(_scripts(), **{"pending.txt": "an earlier deploy's listing"}))
    answer = _answered(prepare(
        _Stated(_a_block(preview={"run": "./preview", "at": "pending.txt"}),
                stale, artifacts=_a_tree({})),
        "a-target",
    ))
    check(
        "a file an earlier run left at the stated path is not read as this run's preview",
        answer["stopped_at"] == "preview" and answer["preview"] is None,
        f"read {answer['preview']!r}",
    )
    preview_breaks: tuple[tuple[str, dict[str, tuple[int, str]], Block], ...] = (
        ("a preview that exits non-zero", {"preview": (1, "no such store")},
         {"preview": {"run": "./preview"}}),
        ("a preview that printed nothing", {"preview": (0, "")},
         {"preview": {"run": "./preview"}}),
        ("a preview that wrote no file at its stated path", {},
         {"preview": {"run": "./preview", "at": "never-written.txt"}}),
        ("a preview that left its stated path empty", {},
         {"preview": {"run": "./preview", "at": "empty.txt"}}),
    )
    for label, broken, overrides in preview_breaks:
        tree = _a_tree(dict(_scripts(**broken), **{"empty.txt": ""}))
        stated_here = _Stated(_a_block(**overrides), tree, artifacts=_a_tree({}))
        answer = _answered(prepare(stated_here, "a-target"))
        check(
            f"{label} stops the deploy at the preview, with no rehearsal run",
            answer["stopped_at"] == "preview"
            and "rehearse" not in [outcome["step"] for outcome in answer["ran"]]
            and answer.get("record_at") is None,
            f"stopped at {answer['stopped_at']!r}",
        )
        check(
            f"and after {label} the write is refused",
            _answered(apply(stated_here, "a-target", _a_go()))["written"] is False,
        )

    print("\nA preview stating nothing pending, and the go then not asked:")
    # ⚠️ The write leaves a mark, so an arm can tell a no-op from a write that ran.
    marking = {
        "write": "#!/bin/sh\ntouch wrote.txt\n",
        "pending-none": "#!/bin/sh\nexit 0\n",
        "pending-some": "#!/bin/sh\nexit 1\n",
    }

    def none_pending_tree(**status: tuple[int, str]) -> str:
        return _a_tree(dict(_scripts(**status), **marking))

    def kept_as(stated_here: _Stated, step: str | None = None) -> Value:
        held = _held(_record_path(stated_here, "a-target", step)) or {}
        return held.get("written")

    tree = none_pending_tree(preview=(3, "none pending"))
    by_exit = _Stated(
        _a_block(preview={"run": "./preview", "nothing_pending_exit": 3}), tree,
        artifacts=_a_tree({}),
    )
    answer = _answered(plan(by_exit, "a-target"))
    check(
        "the plan says how the preview states nothing pending",
        answer["nothing_pending_by"] == "exiting 3"
        and any("states nothing pending by exiting 3" in line for line in answer["report"]),
        f"answered {answer.get('nothing_pending_by')!r}",
    )
    answer = _answered(prepare(by_exit, "a-target"))
    check(
        "a preview exiting its stated status is no failure: the rehearsal still runs",
        answer["stopped_at"] is None and answer["nothing_pending"] is True
        and [outcome["step"] for outcome in answer["ran"]]
        == ["backup.run", "backup.verify", "preview", "rehearse"]
        and "no go is asked" in answer["report"][0],
        f"stopped at {answer['stopped_at']!r}, reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(by_exit, "a-target", ""))
    check(
        "and the write is entered with no go, recorded as a no-op, nothing run",
        answer["written"] == "no-op" and answer["ran"] == []
        and not os.path.exists(os.path.join(tree, "wrote.txt"))
        and kept_as(by_exit) == "no-op"
        and "No go was asked" in answer["report"][0]
        and "nothing pending" in answer["report"][0],
        f"written {answer['written']!r}, reported {answer['report'][:1]!r}",
    )

    # ⛔ The arm the item names: a step that can say nothing is pending, whose
    # preview listed writes, never has its go skipped.
    tree = none_pending_tree()
    pending = _Stated(
        _a_block(preview={"run": "./preview", "nothing_pending_exit": 3}), tree,
        artifacts=_a_tree({}),
    )
    answer = _answered(prepare(pending, "a-target"))
    check(
        "a preview exiting zero lists writes pending, and the go is asked",
        answer["stopped_at"] is None and answer["nothing_pending"] is False
        and "The step stops here" in answer["report"][0],
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(pending, "a-target", ""))
    check(
        "a write with writes pending and no go is refused, nothing run",
        answer["written"] is False and answer["ran"] == []
        and not os.path.exists(os.path.join(tree, "wrote.txt"))
        and "the go names no target" in answer["report"][0]
        and kept_as(pending) is None,
        f"written {answer['written']!r}, reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(pending, "a-target", _a_go()))
    check(
        "and under its go the write runs as before",
        answer["written"] is True and os.path.exists(os.path.join(tree, "wrote.txt")),
        f"written {answer['written']!r}",
    )

    # ⛔ A status a failure also produces is never read as nothing pending, even
    # where a block stating it reached the carrier: a missing preview exits 127.
    tree = none_pending_tree()
    not_found = _Stated(
        _a_block(preview={"run": "./no-such-preview", "nothing_pending_exit": 127}), tree,
        artifacts=_a_tree({}),
    )
    answer = _answered(prepare(not_found, "a-target"))
    check(
        "a preview not found, on a step stating 127, is a failed preview",
        answer["stopped_at"] == "preview" and answer["nothing_pending"] is None,
        f"stopped at {answer['stopped_at']!r}, read {answer['nothing_pending']!r}",
    )
    answer = _answered(apply(not_found, "a-target", ""))
    check(
        "and the write after it with no go is refused, never a no-op",
        answer["written"] is False,
        f"written {answer['written']!r}",
    )

    none_breaks: tuple[tuple[str, dict[str, tuple[int, str]]], ...] = (
        ("a preview exiting a status other than the stated one", {"preview": (1, "no store")}),
        ("a preview exiting the stated status with nothing said", {"preview": (3, "")}),
    )
    for label, broken in none_breaks:
        tree = none_pending_tree(**broken)
        stated_here = _Stated(
            _a_block(preview={"run": "./preview", "nothing_pending_exit": 3}), tree,
            artifacts=_a_tree({}),
        )
        answer = _answered(prepare(stated_here, "a-target"))
        check(
            f"{label} is a failed preview, never nothing pending",
            answer["stopped_at"] == "preview" and answer["nothing_pending"] is None,
            f"stopped at {answer['stopped_at']!r}",
        )
        answer = _answered(apply(stated_here, "a-target", ""))
        check(
            f"and after {label} a write with no go is refused",
            answer["written"] is False
            and not os.path.exists(os.path.join(tree, "wrote.txt")),
            f"written {answer['written']!r}",
        )

    by_command: tuple[tuple[str, str, bool], ...] = (
        ("a command exiting zero", "./pending-none", True),
        ("a command exiting non-zero", "./pending-some", False),
        ("a command that cannot be run", "./no-such-check", False),
    )
    for label, command, none in by_command:
        tree = none_pending_tree()
        stated_here = _Stated(
            [dict(_a_block(preview={"run": "./preview", "nothing_pending_run": command}),
                  name="after-image")],
            tree, artifacts=_a_tree({}),
        )
        answer = _answered(prepare(stated_here, "a-target", step="after-image"))
        check(
            f"{label} after a preview that succeeded reads as "
            + ("nothing pending" if none else "writes pending"),
            answer["stopped_at"] is None and answer["nothing_pending"] is none
            and "preview.nothing_pending_run" in [o["step"] for o in answer["ran"]],
            f"read {answer['nothing_pending']!r}, ran {[o['step'] for o in answer['ran']]!r}",
        )
        answer = _answered(apply(stated_here, "a-target", "", step="after-image"))
        if none:
            check(
                "and the no-op names the step, in the writes a later pass reads",
                answer["written"] == "no-op"
                and "for step 'after-image'" in answer["report"][0]
                and "no-op: after-image" in answer["report"][0]
                and kept_as(stated_here, "after-image") == "no-op"
                and not os.path.exists(os.path.join(tree, "wrote.txt")),
                f"reported {answer['report'][:1]!r}",
            )
        else:
            check(
                f"and after {label} a write with no go is refused",
                answer["written"] is False
                and not os.path.exists(os.path.join(tree, "wrote.txt")),
                f"written {answer['written']!r}",
            )
    tree = none_pending_tree(preview=(1, "no store"))
    stated_here = _Stated(
        _a_block(preview={"run": "./preview", "nothing_pending_run": "./pending-none"}),
        tree, artifacts=_a_tree({}),
    )
    answer = _answered(prepare(stated_here, "a-target"))
    check(
        "a preview that failed is never followed by the nothing-pending command",
        answer["stopped_at"] == "preview"
        and "preview.nothing_pending_run" not in [o["step"] for o in answer["ran"]],
        f"ran {[o['step'] for o in answer['ran']]!r}",
    )
    tree = none_pending_tree(preview=(3, "none pending"))
    stating_none = _Stated(_a_block(preview={"run": "./preview"}), tree, artifacts=_a_tree({}))
    answer = _answered(prepare(stating_none, "a-target"))
    check(
        "a step stating no nothing-pending answer reads no exit status as one",
        answer["stopped_at"] == "preview" and answer["nothing_pending_by"] is None,
        f"stopped at {answer['stopped_at']!r}",
    )
    stating_none = _Stated(
        _a_block(preview={"run": "./preview"}), none_pending_tree(), artifacts=_a_tree({})
    )
    _answered(prepare(stating_none, "a-target"))
    answer = _answered(apply(stating_none, "a-target", ""))
    check(
        "and a write on it with no go is refused, as before the key existed",
        answer["written"] is False
        and "the go names no target" in answer["report"][0],
        f"reported {answer['report'][:1]!r}",
    )

    # ⛔ The placement rule for the new phase: a preview owed on the later side
    # holds the write however good the go.
    before, after = _the_sides()
    owed = _Stated(
        _a_block(preview={"run": "./preview"}, rehearse=None, order=before,
                 sides={"preview": after, "apply": after}),
        _a_tree(_scripts()), artifacts=_a_tree({}),
    )
    answer = _answered(prepare(owed, "a-target", side=before))
    check(
        "the earlier side names the preview still owed and asks no go, with no rehearsal stated",
        "preview falls on the other side" in answer["report"][0]
        and "no go is asked yet" in answer["report"][0],
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(owed, "a-target", _a_go()))
    check(
        "the write is refused while its preview is still owed",
        answer["written"] is False and "preview is not on record" in answer["report"][0],
        f"reported {answer['report'][:1]!r}",
    )
    prepare(owed, "a-target", side=after)
    check(
        "and made once the later side has shown it",
        _answered(apply(owed, "a-target", _a_go_unrehearsed()))["written"] is True,
    )
    check(
        "a step stating no preview says so in its plan rather than that nothing is pending",
        "states no preview" in " ".join(_answered(plan(ready, "a-target"))["report"]),
    )

    print("\nWhat the plan says about the order and who performs the write:")
    for order in ("before_invoke", "after_invoke"):
        answer = _answered(plan(_Stated(_a_block(order=order), root), "a-target"))
        check(
            f"the plan carries {order} and says the go settles it",
            answer["order"] == order
            and "the go is where it is settled" in " ".join(answer["report"]),
            f"reported {answer['report']!r}",
        )
    # ⛔ The liveness pairing § 35 reads the released set from, asserted in both
    # directions: a step on a target the project states is not live must not have
    # its record read, and one that says nothing cannot occur -- the reader
    # refuses it at the load.
    check(
        "a live target's released set is read",
        _answered(plan(_Stated(_a_block(), root, not_live=False), "a-target"))["reads_record"]
        is True,
    )
    check(
        "and a target the session is the only user of has its own left unread",
        _answered(plan(_Stated(_a_block(), root, not_live=True), "a-target"))["reads_record"]
        is False,
    )

    print("\nA step whose phases fall on both sides of the invocation:")
    before, after = _the_sides()
    split_block = _a_block(order=before, sides={"rehearse": after, "apply": after})
    split = _Stated(split_block, _a_tree(_scripts()), artifacts=_a_tree({}))
    answer = _answered(prepare(split, "a-target"))
    check(
        "prepared with no side named, nothing runs — the later phases would land on "
        "the wrong side of the deploy",
        answer["ran"] == [] and answer["stopped_at"] is not None
        and answer.get("record_at") is None,
        f"ran {[outcome['step'] for outcome in answer['ran']]!r}",
    )
    answer = _answered(prepare(split, "a-target", side=before))
    check(
        "the earlier side takes the dump and reads it back, and runs no rehearsal",
        [outcome["step"] for outcome in answer["ran"]] == ["backup.run", "backup.verify"],
        f"ran {[outcome['step'] for outcome in answer['ran']]!r}",
    )
    # ⛔ The rule § 35 states for every placement: the write follows its own
    # rehearsal, so with the rehearsal still owed on the later side the write is
    # refused however good the go.
    answer = _answered(apply(split, "a-target", _a_go()))
    check(
        "the write is refused while its rehearsal is still owed",
        answer["written"] is False and answer["ran"] == []
        and "rehearse is not on record" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(prepare(split, "a-target", side=after))
    check(
        "the later side runs the rehearsal alone, after the dump on record",
        [outcome["step"] for outcome in answer["ran"]] == ["rehearse"]
        and "no divergence" in (answer["rehearsal"] or ""),
        f"ran {[outcome['step'] for outcome in answer['ran']]!r}",
    )
    answer = _answered(apply(split, "a-target", _a_go()))
    check(
        "and then the write is made, under its go",
        answer["written"] is True,
        f"reported {answer['report'][:1]!r}",
    )

    print("\nA side chosen for one run, from values the target states (§ 35):")
    before, after = _the_sides()
    # ⛔ One target, and both of its orders: the item this is written for is a
    # project whose releases need the write on either side, decided per release.
    side_choice: Block = {
        "name": "side", "values": [before, after], "default": before,
        "warnings": {after: "the new code serves before the write lands"},
    }

    def chosen_target(**overrides: Value) -> _Stated:
        return _Stated(
            _a_block(order="{choose:side}", **overrides), _a_tree(_scripts()),
            artifacts=_a_tree({}), choices=[dict(side_choice)],
        )

    def a_go_naming(side: str) -> str:
        return _a_go() + f" The write lands {side}."

    for label, chosen, side in (
        ("a run choosing nothing takes the default side", None, before),
        ("a run choosing the other side takes it", [f"side={after}"], after),
    ):
        target_here = chosen_target()
        answer = _answered(plan(target_here, "a-target", chosen=chosen))
        check(
            f"{label}, and the plan says which and where it came from",
            answer["order"] == side
            and set(v for v in answer["sides"].values() if v) == {side}
            and answer["side_chosen"][0]["value"] == side
            and answer["side_chosen"][0]["chosen"] is (chosen is not None)
            and f"taken as {side!r}" in " ".join(answer["report"]),
            f"answered order {answer['order']!r}, {answer['side_chosen']!r}",
        )
        check(
            f"and its go must name {side}",
            f"the side taken ({side})" in answer["go_must_name"],
            f"must name {answer['go_must_name']!r}",
        )
        answer = _answered(prepare(target_here, "a-target", chosen=chosen))
        check(
            f"prepared on {side}, the dump still runs first and the sequence whole",
            [outcome["step"] for outcome in answer["ran"]]
            == ["backup.run", "backup.verify", "rehearse"]
            and answer["stopped_at"] is None,
            f"ran {[outcome['step'] for outcome in answer['ran']]!r}",
        )
        refused = _answered(apply(target_here, "a-target", _a_go(), chosen=chosen))
        check(
            f"a go on {side} that does not name the side writes nothing",
            refused["written"] is False and refused["ran"] == []
            and f"no side {side!r}" in refused["report"][0],
            f"reported {refused['report'][:1]!r}",
        )
        answer = _answered(apply(target_here, "a-target", a_go_naming(side), chosen=chosen))
        check(
            f"and a go naming {side} makes the write",
            answer["written"] is True,
            f"reported {answer['report'][:1]!r}",
        )
    check(
        "the warning declared for a side is in the plan when that side is taken",
        "the new code serves before the write lands" in " ".join(
            _answered(plan(chosen_target(), "a-target", chosen=[f"side={after}"]))["report"]
        ),
    )

    # ⛔ A go is for the selection it showed: a reading taken under one side does
    # not license a write handed the other.
    switched = chosen_target()
    prepare(switched, "a-target", chosen=[f"side={before}"])
    answer = _answered(apply(switched, "a-target", a_go_naming(after), chosen=[f"side={after}"]))
    check(
        "a reading taken on one side licenses no write handed the other",
        answer["written"] is False and answer["ran"] == []
        and "this run places them" in answer["report"][0],
        f"reported {answer['report'][:1]!r}",
    )

    # ⛔ The dump fixed before the invocation, the rest chosen: the shape where a
    # chosen side moves the write and never the backup ahead of it.
    split_chosen = chosen_target(sides={"backup": before})
    answer = _answered(prepare(split_chosen, "a-target", side=before, chosen=[f"side={after}"]))
    check(
        "with the backup fixed before and the side chosen after, the earlier side "
        "takes the dump alone",
        [outcome["step"] for outcome in answer["ran"]] == ["backup.run", "backup.verify"],
        f"ran {[outcome['step'] for outcome in answer['ran']]!r}",
    )
    prepare(split_chosen, "a-target", side=after, chosen=[f"side={after}"])
    check(
        "and the write, after its rehearsal on the later side, is made under a go naming it",
        _answered(apply(split_chosen, "a-target", a_go_naming(after),
              chosen=[f"side={after}"]))["written"] is True,
    )

    refusal: str | None = None
    try:
        plan(chosen_target(), "a-target", chosen=["side=whenever"])
    except config.ConfigError as refused_choice:
        refusal = refused_choice.key
    check(
        "a side the choice does not allow is refused by § 33's resolution, before anything",
        refusal == "deploy.choices.side",
        f"refused on {refusal!r}",
    )
    fixed = _answered(plan(_Stated(_a_block(), root), "a-target"))
    check(
        "a step stating a fixed order carries no chosen side and its go names none",
        fixed["side_chosen"] == []
        and not any("side taken" in what for what in fixed["go_must_name"]),
        f"answered {fixed['side_chosen']!r}, {fixed['go_must_name']!r}",
    )
    # ⚠️ The later side reached with no dump on record — a deploy that skipped
    # the earlier side, or an earlier deploy's reading for another target.
    orphan = _Stated(split_block, _a_tree(_scripts()), artifacts=_a_tree({}))
    answer = _answered(prepare(orphan, "a-target", side=after))
    check(
        "a later side with no dump on record stops before running anything",
        answer["ran"] == [] and answer["stopped_at"] == "rehearse"
        and "not on record" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    # ⚠️ And a record that is this step's but carries no dump on it — what a
    # hand-edited or truncated file reads as. Planted directly, there being no
    # sequence of this module's own calls that writes one.
    _keep(_record_path(orphan, "a-target"),
          {"target": "a-target", "step": None, "verified": [], "rehearsal": None})
    answer = _answered(prepare(orphan, "a-target", side=after))
    check(
        "a record of this step with no dump on it stops the later side as well",
        answer["ran"] == [] and answer["stopped_at"] == "rehearse",
        f"ran {[outcome['step'] for outcome in answer['ran']]!r}",
    )
    answer = _answered(prepare(_Stated(_a_block(order=before), _a_tree(_scripts()),
                             artifacts=_a_tree({})), "a-target", side=after))
    check(
        "a side no phase of the step falls on runs nothing and is no stop",
        answer.get("nothing_on_side") is True and answer["stopped_at"] is None,
        f"answered {answer.get('nothing_on_side')!r}",
    )

    print("\nThe grouping value the go named, placed in the step's commands (§ 33):")

    def grouped_target() -> _Stated:
        # ⛔ The write and its rehearsal place the value; the dump does too, so a
        # project dumping per version is the shape planted.
        return _Stated(
            _a_block(
                backup={"run": "./dump {deploy:grouping}", "verify": "./read-back"},
                rehearse="./write --dry {deploy:grouping}",
                apply="./write {deploy:grouping}",
            ),
            _a_tree(_scripts()), artifacts=_a_tree({}), grouping="a-release",
        )

    grouped = grouped_target()
    answer = _answered(plan(grouped, "a-target", grouping="5.7"))
    check(
        "the plan shows the commands with the value placed, and where it was placed",
        answer["apply"] == "./write 5.7" and answer["grouping"] == "5.7"
        and "'5.7'" in " ".join(answer["report"])
        and "the grouping value (5.7)" in answer["go_must_name"],
        f"answered {answer['apply']!r}, {answer['go_must_name']!r}",
    )
    said: str | None = None
    try:
        plan(grouped, "a-target")
    except config.ConfigError as error:
        said = str(error)
    check(
        "a step placing the value with none handed is neither planned nor run",
        said is not None and "apply" in said and "--grouping-value" in said,
        f"raised {said!r}",
    )
    answer = _answered(prepare(grouped, "a-target", grouping="5.7"))
    check(
        "prepared under the value, the dump and the rehearsal run with it placed",
        [outcome["step"] for outcome in answer["ran"]]
        == ["backup.run", "backup.verify", "rehearse"]
        and [outcome["command"] for outcome in answer["ran"]]
        == ["./dump 5.7", "./read-back", "./write --dry 5.7"]
        and answer["stopped_at"] is None,
        f"ran {[outcome['command'] for outcome in answer['ran']]!r}",
    )
    refused = _answered(apply(grouped, "a-target", _a_go(), grouping="5.7"))
    check(
        "a go that does not name the grouping value writes nothing",
        refused["written"] is False and refused["ran"] == []
        and "no grouping value '5.7'" in refused["report"][0],
        f"reported {refused['report'][:1]!r}",
    )
    refused = _answered(apply(grouped, "a-target", _a_go() + " For 5.8.", grouping="5.8"))
    check(
        "a reading prepared under one value licenses no write under another",
        refused["written"] is False and refused["ran"] == []
        and "grouping value '5.7'" in refused["report"][0],
        f"reported {refused['report'][:1]!r}",
    )
    answer = _answered(apply(grouped, "a-target", _a_go() + " For 5.7.", grouping="5.7"))
    check(
        "a go naming the value makes the write, with the value placed",
        answer["written"] is True
        and [o["command"] for o in answer["ran"] if o["step"] == "apply"] == ["./write 5.7"],
        f"reported {answer['report'][:1]!r}",
    )
    fixed = _answered(plan(_Stated(_a_block(), _a_tree(_scripts()), artifacts=_a_tree({})),
                 "a-target"))
    check(
        "a step placing no value carries none and its go is asked for none",
        fixed["grouping"] is None
        and not any("grouping value" in what for what in fixed["go_must_name"]),
        f"answered {fixed['grouping']!r}, {fixed['go_must_name']!r}",
    )

    print("\nA go naming the values, written as a person answers the option set (§ 35):")

    def staging_target() -> _Stated:
        # ⛔ Every value the go binds to is in play at once: a named target, a
        # named step, a placed grouping value, no backup, and a clean rehearsal.
        return _Stated(
            [dict(
                _a_block(
                    backup={"absent_reason": "the staging store is rebuilt nightly"},
                    rehearse="./write --dry {deploy:grouping}",
                    apply="./write {deploy:grouping}",
                ),
                name="before-image",
            )],
            _a_tree(_scripts()), name="staging", artifacts=_a_tree({}),
            grouping="a-release",
        )

    valued_go = "Go staging before-image 5.7, rehearsal clean, no backup"
    staged = staging_target()
    asked = _answered(plan(staged, "staging", step="before-image", grouping="5.7"))
    check(
        "the plan asks for the values themselves, the target's name among them",
        "the target (staging)" in asked["go_must_name"]
        and any("clean" in what for what in asked["go_must_name"])
        and not any(what == "the target" for what in asked["go_must_name"]),
        f"asks {asked['go_must_name']!r}",
    )
    prepare(staged, "staging", step="before-image", grouping="5.7")
    refused = _answered(apply(staged, "staging", valued_go.replace("staging ", ""),
                    step="before-image", grouping="5.7"))
    check(
        "the same go with the target's name removed is refused, naming the target",
        refused["written"] is False and refused["ran"] == []
        and "no target 'staging'" in refused["report"][0],
        f"reported {refused['report'][:1]!r}",
    )
    answer = _answered(apply(staged, "staging", valued_go, step="before-image", grouping="5.7"))
    check(
        "a go naming the target, step, value, verdict and no backup writes",
        answer["written"] is True
        and [o["command"] for o in answer["ran"] if o["step"] == "apply"] == ["./write 5.7"],
        f"reported {answer['report'][:1]!r}",
    )
    for word in GO_VERDICT_WORDS:
        fresh = staging_target()
        prepare(fresh, "staging", step="before-image", grouping="5.7")
        answer = _answered(apply(fresh, "staging", valued_go.replace("clean", word),
                       step="before-image", grouping="5.7"))
        check(f"the verdict said as {word!r} is accepted", answer["written"] is True,
              f"reported {answer['report'][:1]!r}")

    print("\nSeveral steps on one target, each addressed by name:")
    listed_tree = _a_tree(dict(
        _scripts(), **{"write-fails": "#!/bin/sh\necho 'half of it ran'\nexit 1\n"}
    ))
    listed_artifacts = _a_tree({})
    listed = _Stated(
        [
            dict(_a_block(order=before), name="first"),
            dict(_a_block(order=after), name="second"),
            dict(_a_block(order=after, apply="./write-fails"), name="third"),
        ],
        listed_tree, artifacts=listed_artifacts,
    )
    answer = _answered(plan(listed, "a-target"))
    check(
        "the preflight's plan names every step in the order listed",
        [each["step"] for each in answer["plans"]] == ["first", "second", "third"],
        f"planned {answer.get('plans')!r}",
    )
    unaddressed: tuple[tuple[str, Callable[[], Answer | None]], ...] = (
        ("a step asked for by no name on a listed target is refused",
         lambda: prepare(listed, "a-target")),
        ("a step the target does not list is refused",
         lambda: prepare(listed, "a-target", step="fourth")),
        ("a name on a target with one step is refused",
         lambda: prepare(ready, "a-target", step="first")),
    )
    for label, call in unaddressed:
        try:
            call()
            was_refused = False
        except _Unaddressed:
            was_refused = True
        check(label, was_refused)

    def a_go_for(step: str) -> str:
        return _a_go() + f" This is the go for {step}."

    prepare(listed, "a-target", step="first", side=before)
    # ⛔ One step's reading may never license another's write: each write has its
    # own go after its own evidence (§ 35).
    answer = _answered(apply(listed, "a-target", a_go_for("second"), step="second"))
    check(
        "one step's preparation does not license another step's write",
        answer["written"] is False and answer["ran"] == []
        and "no completed preparation" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    # ⚠️ The arm above is refused by the record's path alone, the two names
    # slugging apart. What reaches the comparison of the step written *inside*
    # the record is a pair the slug cannot tell apart, which is the per-target
    # arm's own lesson one level down.
    twins = _Stated(
        [dict(_a_block(), name="a step"), dict(_a_block(), name="a-step")],
        _a_tree(_scripts()), artifacts=_a_tree({}),
    )
    prepared_twin = _answered(prepare(twins, "a-target", step="a step"))
    check(
        "two step names collide on one record path, which is what makes the arm below reach",
        prepared_twin["record_at"] == _record_path(twins, "a-target", "a-step"),
        f"prepared at {prepared_twin['record_at']!r}",
    )
    answer = _answered(apply(twins, "a-target", a_go_for("a-step"), step="a-step"))
    check(
        "and the reading taken for one is refused for the other",
        answer["written"] is False and answer["ran"] == [],
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(listed, "a-target", _a_go(), step="first"))
    check(
        "a go that does not name its step is refused, on a listed target",
        answer["written"] is False and "step 'first'" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(listed, "a-target", a_go_for("second"), step="first"))
    check(
        "and so is a go naming another step",
        answer["written"] is False and "step 'first'" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(listed, "a-target", a_go_for("first"), step="first"))
    check("a go naming its own step writes", answer["written"] is True,
          f"reported {answer['report'][:1]!r}")
    # The invocation, then the later side.
    prepare(listed, "a-target", step="second", side=after)
    apply(listed, "a-target", a_go_for("second"), step="second")
    prepare(listed, "a-target", step="third", side=after)
    answer = _answered(apply(listed, "a-target", a_go_for("third"), step="third"))
    states = {each["step"]: each["state"] for each in answer.get("writes") or []}
    check(
        "a write failing after the invocation names the writes made and not made",
        answer["written"] is False
        and states == {"first": "written", "second": "written", "third": "not made"}
        and "written: first, second" in " ".join(answer["report"])
        and "not made: third" in " ".join(answer["report"]),
        f"reported {states!r} / {answer['report'][:1]!r}",
    )
    # ⛔ And what the next deploy reads is its own: the first step's fresh dump
    # drops the readings every later-starting step left, so they read not made
    # rather than as the last deploy's writes.
    prepare(listed, "a-target", step="first", side=before)
    states = {each["step"]: each["state"] for each in _writes(
        listed, "a-target", listed.live_data_step("a-target"))}
    check(
        "a new deploy's first dump drops the readings an earlier deploy left",
        states == {"first": "not made", "second": "not made", "third": "not made"},
        f"read {states!r}",
    )

    print("\nA step that takes no backup, and the go that says so (§ 35):")
    reason = "the staging store is rebuilt from fixtures every night"
    unbacked = _a_block(backup={"absent_reason": reason})
    # ⛔ The dump scripts fail in this tree, so an arm that ran either of them
    # would stop the deploy: what holds is that neither is run.
    root = _a_tree(_scripts(dump=(1, "must not run"), **{"read-back": (1, "must not run")}))
    stated = _Stated(unbacked, root, artifacts=_a_tree({}))
    answer = _answered(plan(stated, "a-target"))
    check(
        "the plan says the step takes no backup, quoting the reason",
        answer["backup_absent"] == reason
        and any("takes no backup" in line and reason in line for line in answer["report"]),
        f"reported {answer['report']!r}",
    )
    check(
        "and the go it asks for names no backup",
        GO_MUST_NAME_NO_BACKUP in answer["go_must_name"],
        f"asks {answer['go_must_name']!r}",
    )
    check(
        "a step that takes a backup asks for no such words",
        GO_MUST_NAME_NO_BACKUP not in _answered(plan(
            _Stated(_a_block(), root), "a-target"))["go_must_name"],
    )
    answer = _answered(prepare(stated, "a-target"))
    check(
        "preparing it runs the rehearsal alone, and no dump",
        answer["stopped_at"] is None
        and [outcome["step"] for outcome in answer["ran"]] == ["rehearse"],
        f"ran {[outcome['step'] for outcome in answer['ran']]!r} / {answer['report'][:1]!r}",
    )
    answer = _answered(apply(stated, "a-target", _a_go()))
    check(
        "a go that does not say there is no backup is refused",
        answer["written"] is False and "no no backup" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(
        apply(stated, "a-target", _a_go() + " There is no backup, and that is accepted.")
    )
    check(
        "a go that says so writes",
        answer["written"] is True,
        f"reported {answer['report'][:1]!r}",
    )
    # ⛔ After the write fails, the report names that no dump exists rather than a
    # dump a recovery would look for.
    failing = _Stated(unbacked, _a_tree(_scripts(write=(1, "half applied"))),
                      artifacts=_a_tree({}))
    prepare(failing, "a-target")
    answer = _answered(apply(failing, "a-target", _a_go() + " No backup, understood."))
    check(
        "a failed write reports that no dump was taken, with the reason",
        answer["written"] is False
        and "no dump was taken" in " ".join(answer["report"])
        and reason in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    previewed = _Stated(
        _a_block(backup={"absent_reason": reason}, preview={"run": "./preview"}),
        root, artifacts=_a_tree({}))
    answer = _answered(prepare(previewed, "a-target"))
    check(
        "with a preview stated, the sequence starts at the preview and no dump runs",
        answer["stopped_at"] is None
        and [outcome["step"] for outcome in answer["ran"]] == ["preview", "rehearse"],
        f"ran {[outcome['step'] for outcome in answer['ran']]!r} / {answer['report'][:1]!r}",
    )
    bare = _Stated(_a_block(backup={"absent_reason": reason}, rehearse=None),
                   root, artifacts=_a_tree({}))
    answer = _answered(prepare(bare, "a-target"))
    check(
        "with no rehearsal either, nothing is prepared and the reading is recorded",
        answer["ran"] == [] and answer.get("record_at") is not None
        and "Nothing was prepared" in answer["report"][0],
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(bare, "a-target", _a_go() + " No backup."))
    check(
        "a go giving a verdict where no rehearsal ran is refused, naming no rehearsal",
        answer["written"] is False and "no no rehearsal" in " ".join(answer["report"]),
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(bare, "a-target", _a_go_unrehearsed() + " No backup."))
    check(
        "and its write is entered under a go that says so",
        answer["written"] is True,
        f"reported {answer['report'][:1]!r}",
    )
    # ⛔ A step whose phases fall on both sides: with no dump, its sequence starts
    # at the rehearsal on the earlier side, and the write follows on the later one.
    before, after = _the_sides()
    split = _Stated(
        _a_block(backup={"absent_reason": reason},
                 sides={"rehearse": before, "apply": after}),
        root, artifacts=_a_tree({}))
    answer = _answered(prepare(split, "a-target", side=before))
    check(
        "a split step taking no backup starts its sequence at the rehearsal",
        answer["stopped_at"] is None
        and [outcome["step"] for outcome in answer["ran"]] == ["rehearse"],
        f"reported {answer['report'][:1]!r}",
    )
    answer = _answered(apply(split, "a-target", _a_go() + " No backup."))
    check(
        "and the write after the invocation is made under its go",
        answer["written"] is True,
        f"reported {answer['report'][:1]!r}",
    )

    print("\nAnd this project's own configuration:")
    try:
        resolved = config.load(config.REPO_ROOT)
        targets = resolved.get("deploy") or []
        check(
            "this project states no deploy target, so it states no live data step",
            not targets,
            f"states {len(config.as_list(targets))} target(s)",
        )
    except config.ConfigError as error:
        failures += 1
        print(f"  FAIL  this repository's own configuration: {error}")

    print(
        "\n"
        + ("All green." if not failures else f"{failures} failure(s).")
    )
    return 1 if failures else 0


def _print_json(value: object) -> None:
    """One answer of the invocation, printed as the JSON a caller reads."""
    print(json.dumps(value, indent=2, ensure_ascii=False))


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    action: str | None
    target: str | None
    given: str | None
    step: str | None
    side: str | None
    choose: list[str] | None
    grouping_value: str | None
    skills_root: str | None
    self_test: bool


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=True, description=__doc__)
    parser.add_argument("action", nargs="?", choices=("plan", "prepare", "apply"))
    parser.add_argument("--target", help="the § 33 target this step belongs to")
    # ⛔ `--given`, which is this toolkit's own word for an answer a gate reads
    # back, and ⚠️ **not `--go`**: the names check reads that spelling as the build
    # tool of the same name and refuses the command, which is a false refusal the
    # flag is renamed around rather than argued with.
    parser.add_argument("--given", help="the answer licensing the write, in their words")
    parser.add_argument(
        "--step", default=None,
        help="the step's name, where the target lists several (§ 35)",
    )
    parser.add_argument(
        "--side", default=None,
        help="prepare only the phases placed on this side of the invocation (§ 35)",
    )
    parser.add_argument(
        "--choose", action="append", default=None, metavar="NAME=VALUE",
        help="one of the run's § 33 choices, repeated per choice -- exactly what "
             "the deploy was handed, which a chosen side is resolved by (§ 35)",
    )
    parser.add_argument(
        "--grouping-value", default=None, metavar="VALUE",
        help="the grouping's own value the go names, placed wherever a step's "
             "command states {deploy:grouping} (§ 33)",
    )
    parser.add_argument("--skills-root", default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv, namespace=_Arguments())

    if args.self_test:
        return self_test()
    if not args.target:
        parser.error("--target is required: a step belongs to one § 33 target")
    if args.side is not None and args.side not in _the_sides():
        parser.error(f"--side is one of {' | '.join(_the_sides())} (§ 35)")
    if args.side is not None and args.action != "prepare":
        parser.error("--side is read by prepare alone: the write's side is the go's (§ 35)")
    try:
        resolved = config.load(args.skills_root or os.getcwd())
    except config.ConfigError as error:
        _print_json({"error": str(error)})
        return 2

    # ⚠️ `--given` is not refused here when absent: whether a write needs a go is
    # the preparation's reading, which `apply` reads. With no go it records a
    # no-op where the preview stated nothing pending and refuses every other
    # write, naming what the go must carry (§ 35).
    answer: Answer | None = None
    report: Report | None = None
    try:
        if args.action == "plan":
            answer = plan(resolved, args.target, args.step, args.choose,
                          args.grouping_value)
        elif args.action == "prepare":
            answer = prepare(resolved, args.target, args.step, args.side, args.choose,
                             args.grouping_value)
        elif args.action == "apply":
            answer = apply(resolved, args.target, args.given or "", args.step, args.choose,
                           args.grouping_value)
        else:
            report = _report(resolved, args.target, args.choose, args.grouping_value)
    except (_Unaddressed, config.ConfigError) as error:
        # ⛔ The configuration does not answer to the step named, or to a choice
        # the run was handed (§ 33), which is a reading that could not be taken
        # rather than a step that stopped.
        _print_json({"error": str(error)})
        return 2
    if report is not None:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return NO_STEP if report["live_data_step"] is None else 0

    if answer is None:
        read = resolved.live_data_step(args.target)
        _print_json({
            "target": args.target,
            "live_data_step": None,
            "names": read["names"],
            "report": read["report"],
        })
        return NO_STEP
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    if args.action == "plan":
        return 0
    # ⛔ A hand-over is excluded by name rather than by the absence of a stop: it
    # is the outcome § 35 states for `apply_by: person`, so a status reading it as
    # a failure would report every deploy to such a target as broken.
    stopped = answer.get("stopped_at") is not None or (
        args.action == "apply"
        and answer.get("written") is False
        and not answer.get("handed_over")
    )
    return 1 if stopped else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
