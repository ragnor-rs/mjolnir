#!/usr/bin/env python3
"""Read the level a role or a shipped agent is configured at, against the level a session is on.

The rule, the defaults, what applies a level in each place and what a role does with each answer
are `plugins/mjolnir/config/schema.md § 57. The model and the reasoning effort a role runs at`.
None of it is restated here: this module performs that section's tables.

What the module adds is what the surface leaves to its carrier, each stated at the function that
holds it: the order of model families `strongest` is read through, how a session's model and
effort are read, and which settings of the harness override what a dispatch asks for.

Usage:
    levels.py for (--role KEY | --agent NAME) [--skills-root DIR]
    levels.py check --role KEY [--model MODEL] [--effort LEVEL] [--transcript PATH]
                    [--skills-root DIR]
    levels.py dispatch (--role KEY | --agent NAME) [--model MODEL] [--skills-root DIR]
    levels.py --self-test

`--model` is the model the harness told the session it runs on. `--effort` is read from the
shell where it is not given, and both are read from `--transcript` where neither source answers.

Exit status: 0 the level is printed, the session holds it or goes on, or the dispatch's
arguments are printed; 3 `check`: the question it carries is put to the person; 4 `check`: a half
of the level could not be read; 2 the configuration could not be read or the command line was
refused. Which shortfall exits 0 and which 3 is § 57's exit table.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Optional, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the path is set above

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "reading"

CITATION = "schema.md § 57"

HOLDS = 0
USAGE = 2
BELOW = 3
UNREAD = 4

# The roles whose default is `levels.composing` (§ 57's first table), by key. A specification
# role, where § 36 admits one, is added here by the change that admits it.
COMPOSING_ROLES = ("file",)

# The order `strongest` is read through: model families, strongest first. ⛔ Families and never
# versions, so a newer model of a family is read as that family with no edit here, and a model of
# a family this order does not hold is unranked, which § 57 reads as held. The order is the model
# maker's own selection guidance, whose reading and date are in the measurement § 57 links.
FAMILY_ORDER = ("fable", "opus", "sonnet", "haiku")
# The word in a model's name or alias that places it in a family. Two words can name one family:
# a restricted twin of a family's model, and the harness alias that resolves to a family.
FAMILY_WORDS = (
    ("fable", "fable"), ("mythos", "fable"),
    ("opus", "opus"), ("best", "opus"),
    ("sonnet", "sonnet"), ("haiku", "haiku"),
)
# What a dispatch takes for its model: a family alias, never a full name. Read from the harness's
# documentation and from the dispatch tool's own list of models, with § 57's other readings.
DISPATCH_ALIASES = FAMILY_ORDER
# What the harness appends to a model's name to ask for a larger window. It names no other model.
WINDOW_SUFFIX = "[1m]"

EFFORTS = ("low", "medium", "high", "xhigh", "max")

# Where the harness states the session's effort to a role's shell, and the two settings under
# which it does not apply what a dispatch asks for.
EFFORT_VARIABLE = "CLAUDE_EFFORT"
EFFORT_OVERRIDE = "CLAUDE_CODE_EFFORT_LEVEL"
MODEL_FORCE = "CLAUDE_CODE_SUBAGENT_MODEL_FORCE"

INHERIT = reader.LEVEL_INHERIT
STRONGEST = reader.LEVEL_STRONGEST

HELD = "held"
IS_BELOW = "below"
ABOVE = "above"
DIFFERS = "differs"
UNRANKED = "unranked"
NOT_READ = "unread"
INHERITED = "inherit"


class Level(TypedDict):
    """The level one role or agent is configured at, and where each half came from."""

    subject: str
    name: str
    model: str
    effort: str
    model_from: str
    effort_from: str


class Ran(TypedDict):
    """The level a session is on, each half with the source it was read from, or None."""

    model: Optional[str]
    effort: Optional[str]
    model_from: str
    effort_from: str


class Question(TypedDict):
    question: str
    options: list[str]


class Check(TypedDict):
    exit: int
    level: Level
    ran: Ran
    model: str
    effort: str
    ran_at: str
    question: Optional[Question]
    report: list[str]


class Dispatch(TypedDict):
    level: Level
    arguments: dict[str, str]
    unapplied: list[str]
    report: list[str]


def family_of(model: Optional[str]) -> Optional[str]:
    """The family a model's name or alias places it in, or None where the order holds none."""
    if not model:
        return None
    lowered = _plain(model)
    for word, family in FAMILY_WORDS:
        if word in lowered:
            return family
    return None


def _plain(model: str) -> str:
    """A model's name compared as written: lower case, the window suffix taken off."""
    lowered = model.strip().lower()
    return lowered[: -len(WINDOW_SUFFIX)] if lowered.endswith(WINDOW_SUFFIX) else lowered


def known(config: reader.Config, subject: str, name: str) -> bool:
    """Whether a level can be stated for this name at all: a role's key, or a shipped agent."""
    if subject == "agent":
        return name in reader.shipped_agents()
    return name in reader.role_keys(config.data)


def configured(config: reader.Config, subject: str, name: str) -> Level:
    """§ 57's first table and a project's entries, resolved for one role or agent.

    ⛔ A name that is no role's key and no shipped agent is refused, never answered `inherit`:
    a level read for nothing reads exactly like a level nobody raised.
    """
    if not known(config, subject, name):
        names = reader.shipped_agents() if subject == "agent" else reader.role_keys(config.data)
        raise reader.ConfigError(
            f"--{subject}", f"{name!r} is not one of {', '.join(names)} ({CITATION}).")
    composing = subject == "role" and name in COMPOSING_ROLES
    if composing:
        # Both carry a marked default, and the reader refuses either written with no value.
        model = reader.as_text(config.get(reader.LEVELS_COMPOSING_MODEL))
        effort = reader.as_text(config.get(reader.LEVELS_COMPOSING_EFFORT))
        origin = "`levels.composing`"
    else:
        model, effort = INHERIT, INHERIT
        origin = "the default for a role or agent that composes nothing"
    level: Level = {"subject": subject, "name": name, "model": model, "effort": effort,
                    "model_from": origin, "effort_from": origin}
    for index, entry in enumerate(reader.as_blocks(config.get(reader.LEVELS_STATED))):
        if reader.as_text(entry.get(subject)) != name:
            continue
        where = f"`{reader.LEVELS_STATED}[{index}]`"
        if entry.get("model") is not None:
            level["model"], level["model_from"] = reader.as_text(entry.get("model")), where
        if entry.get("effort") is not None:
            level["effort"], level["effort_from"] = reader.as_text(entry.get("effort")), where
    return level


def from_transcript(path: str) -> tuple[Optional[str], Optional[str]]:
    """The model and the effort the last turn of a transcript ran at, each None where unread.

    A turn's record carries the model under `message.model` and the effort beside the message.
    ⛔ Both halves come from one record, the last that names a model, so the pair is a level a
    turn ran at. A record the harness wrote itself names a placeholder in angle brackets and no
    model, and is passed over. ⚠️ Measured and not a format the harness documents, so a
    transcript that carries neither is read as unread, never as an error.
    """
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None, None
    for line in reversed(lines):
        try:
            loaded: object = json.loads(line)
        except ValueError:
            continue
        record = reader.as_block(reader.as_value(loaded))
        if record.get("type") != "assistant":
            continue
        said = reader.as_block(record.get("message")).get("model")
        if not isinstance(said, str) or not said.strip() or said.strip().startswith("<"):
            continue
        beside = record.get("effort")
        return said.strip(), beside if isinstance(beside, str) and beside.strip() else None
    return None, None


def ran_at(model: Optional[str], effort: Optional[str], transcript: Optional[str],
           environment: Mapping[str, str]) -> Ran:
    """What the session is on, each half from the first source that answers (§ 57).

    ⛔ Never the configuration: a half no source answers is None, which every caller reports as
    unread.
    """
    ran: Ran = {"model": None, "effort": None, "model_from": NOT_READ, "effort_from": NOT_READ}
    if model and model.strip():
        ran["model"], ran["model_from"] = model.strip(), "what the harness told the session"
    stated = (effort or "").strip() or environment.get(EFFORT_VARIABLE, "").strip()
    if stated:
        ran["effort"] = stated
        ran["effort_from"] = "the invocation" if (effort or "").strip() else f"${EFFORT_VARIABLE}"
    if transcript and (ran["model"] is None or ran["effort"] is None):
        seen_model, seen_effort = from_transcript(transcript)
        if ran["model"] is None and seen_model:
            ran["model"], ran["model_from"] = seen_model, "the session's transcript"
        if ran["effort"] is None and seen_effort:
            ran["effort"], ran["effort_from"] = seen_effort, "the session's transcript"
    return ran


def model_state(stated: str, on: Optional[str]) -> str:
    """§ 57's `strongest` table, and a named model read against the session's.

    A family word is held by any model of that family. A full name is held only by that name:
    another model of its family is `differs`, which no order here ranks and `check` asks about.
    """
    if stated == INHERIT:
        return INHERITED
    if on is None:
        return NOT_READ
    family = family_of(on)
    if stated == STRONGEST:
        if family is None:
            return UNRANKED
        return HELD if family == FAMILY_ORDER[0] else IS_BELOW
    wanted = family_of(stated)
    if _plain(stated) == _plain(on):
        return HELD
    if wanted is None or family is None:
        return DIFFERS
    if wanted == family:
        return HELD if _plain(stated) in (word for word, _ in FAMILY_WORDS) else DIFFERS
    return IS_BELOW if FAMILY_ORDER.index(family) > FAMILY_ORDER.index(wanted) else ABOVE


def effort_state(stated: str, on: Optional[str]) -> str:
    """The session's effort against the level's. ⛔ A word the order does not hold is unread.

    Unlike a model family, an effort word outside the order says nothing about which side of the
    level it falls on, so it is never read as held.
    """
    if stated == INHERIT:
        return INHERITED
    word = (on or "").strip().lower()
    if word not in EFFORTS:
        return NOT_READ
    held, wanted = EFFORTS.index(word), EFFORTS.index(stated)
    return HELD if held == wanted else IS_BELOW if held < wanted else ABOVE


def _target_model(stated: str) -> str:
    return FAMILY_ORDER[0] if stated == STRONGEST else stated


def at_the_top(level: Level, below: list[str]) -> bool:
    """Whether a half the session falls short of is the head of its order (§ 57).

    Read from the orders themselves, so a new head of either moves what asks with no other edit.
    """
    return (("model" in below and family_of(_target_model(level["model"])) == FAMILY_ORDER[0])
            or ("effort" in below and level["effort"] == EFFORTS[-1]))


def check(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
    """One role's level read against the session, by § 57's exit table."""
    model = model_state(level["model"], ran["model"])
    effort = effort_state(level["effort"], ran["effort"])
    report: list[str] = []
    ran_line = (
        f"ran_at: model {ran['model'] or NOT_READ} (read from {ran['model_from']}), "
        f"effort {ran['effort'] or NOT_READ} (read from {ran['effort_from']})"
        if ran["model"] or ran["effort"] else "ran_at: model unread, effort unread"
    )
    for half, state, stated, on in (("model", model, level["model"], ran["model"]),
                                    ("effort", effort, level["effort"], ran["effort"])):
        origin = level["model_from"] if half == "model" else level["effort_from"]
        if state == NOT_READ:
            seen = f" (it read `{on}`, a word the carrier's order does not hold)" if on else ""
            report.append(f"The session's {half} went unread{seen}, so whether it holds "
                          f"`{stated}` ({origin}) is unestablished. ⛔ It is not reported as "
                          f"`{stated}`.")
        elif state in (IS_BELOW, ABOVE, DIFFERS):
            relation = "which differs from" if state == DIFFERS else state
            report.append(f"The session's {half} is `{on}`, {relation} the `{stated}` "
                          f"{origin} states.")
        elif state == UNRANKED:
            report.append(f"The session's {half} is `{on}`, which the carrier's order does not "
                          "hold, so it is used as it is and nothing is asked.")
    if environment.get(EFFORT_OVERRIDE, "").strip():
        report.append(f"`{EFFORT_OVERRIDE}` is set in this shell, and the harness lets it "
                      "override every other effort setting.")
    question: Optional[Question] = None
    below = [half for half, state in (("model", model), ("effort", effort))
             if state == IS_BELOW or (half == "model" and state == DIFFERS)]
    if below and not at_the_top(level, below):
        report.append("Neither half the session falls short of is the top of its order "
                      f"(model family `{FAMILY_ORDER[0]}`, effort `{EFFORTS[-1]}`), so nothing "
                      "is asked and the role goes on at the level the session is on (§ 57).")
        below = []
    if below:
        wanted = []
        if "model" in below:
            wanted.append(f"model `{_target_model(level['model'])}` (the session is on "
                          f"`{ran['model']}`)")
        if "effort" in below:
            wanted.append(f"effort `{level['effort']}` (the session is on `{ran['effort']}`)")
        question = {
            "question": (
                f"The {level['name']} role is configured to run at {' and '.join(wanted)}. "
                "Nothing can move a running session from a configuration. Set it with the "
                "harness's own model and effort commands and have it read again, or go on at "
                "the level the session is on?"
            ),
            "options": [
                "Set: read the session again",
                "Go on at the level the session is on",
            ],
        }
    exit_code = BELOW if below else UNREAD if NOT_READ in (model, effort) else HOLDS
    return {"exit": exit_code, "level": level, "ran": ran, "model": model, "effort": effort,
            "ran_at": ran_line, "question": question, "report": report}


def dispatch(level: Level, session_model: Optional[str],
             environment: Mapping[str, str]) -> Dispatch:
    """The arguments a dispatch of one agent or leg carries, and what it cannot carry (§ 57)."""
    arguments: dict[str, str] = {}
    unapplied: list[str] = []
    report: list[str] = []
    stated = level["model"]
    if stated == STRONGEST:
        if session_model and family_of(session_model) is None:
            report.append(f"The session's model `{session_model}` is of a family the carrier's "
                          "order does not hold, so the dispatch names no model and runs on it.")
        else:
            arguments["model"] = FAMILY_ORDER[0]
            if not session_model:
                report.append("The session's model was not handed over, so whether it is of a "
                              "family the carrier's order holds went unread, and the dispatch "
                              f"names `{FAMILY_ORDER[0]}` unchecked.")
    elif stated != INHERIT:
        if stated.lower() in DISPATCH_ALIASES:
            arguments["model"] = stated.lower()
        else:
            unapplied.append(
                f"model `{stated}` ({level['model_from']}): a dispatch takes a family alias "
                f"({', '.join(DISPATCH_ALIASES)}) and no other name, so the "
                f"{level['subject']} runs on the model its dispatch inherits."
            )
    if "model" in arguments and environment.get(MODEL_FORCE, "").strip():
        unapplied.append(f"model `{arguments.pop('model')}`: `{MODEL_FORCE}` is set in this "
                         "shell, under which the harness ignores a dispatch's model.")
    if level["effort"] != INHERIT:
        if environment.get(EFFORT_OVERRIDE, "").strip():
            unapplied.append(f"effort `{level['effort']}` ({level['effort_from']}): "
                             f"`{EFFORT_OVERRIDE}` is set in this shell, and the harness lets it "
                             "override a dispatch's effort.")
        else:
            arguments["effort"] = level["effort"]
    if not arguments and not unapplied:
        report.append("The dispatch carries no model and no effort argument: the "
                      f"{level['subject']} runs at the level its dispatch inherits.")
    return {"level": level, "arguments": arguments, "unapplied": unapplied, "report": report}


def front_matter_levels(plugin_root: str) -> list[str]:
    """Every skill and agent definition of the core plugin whose front matter states a level.

    § 57 → What applies a level, place by place: none carries a `model` or an `effort` line.
    """
    found: list[str] = []
    root = Path(plugin_root)
    for path in sorted([*root.glob("skills/*/SKILL.md"), *root.glob("agents/*.md")]):
        lines = path.read_text(encoding="utf-8").splitlines()
        if not lines or lines[0].strip() != "---":
            continue
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key = line.split(":", 1)[0].strip()
            if key in ("model", "effort"):
                found.append(f"{path.relative_to(root)}: `{key}`")
    return found


# ---- The suite. Each case is held by a check that is first shown a planted violation. ----

EXAMPLES = os.path.join(HERE, "..", "config", "examples")
BASE = "github-issues.yaml"

Configured = Callable[[reader.Config, str, str], Level]
Checker = Callable[[Level, Ran, Mapping[str, str]], Check]
Dispatcher = Callable[[Level, Optional[str], Mapping[str, str]], Dispatch]
RanAt = Callable[[Optional[str], Optional[str], Optional[str], Mapping[str, str]], Ran]


class _Suite:
    def __init__(self) -> None:
        self.failed = 0

    def ok(self, label: str, held: bool, why: str = "") -> None:
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        if not held:
            self.failed += 1


def _example(levels: Optional[reader.Block] = None) -> reader.Config:
    import yaml

    with open(os.path.join(EXAMPLES, BASE), encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = reader.as_block(reader.as_value(loaded))
    # ⚠️ The example states a block of its own, so a project stating nothing is the key removed.
    data.pop(reader.LEVELS_KEY, None)
    if levels is not None:
        data[reader.LEVELS_KEY] = levels
    return reader.load_text(yaml.safe_dump(data, sort_keys=False), EXAMPLES)


TOP = "a-fable-model-9"
LOWER = "an-opus-model-9"
UNKNOWN = "a-model-of-no-family-here"


def _holds_composing_default(reads: Configured) -> bool:
    """A project stating nothing: the composing role at strongest and xhigh, the rest inherit."""
    bare = _example()
    filing = reads(bare, "role", "file")
    other = reads(bare, "role", "implement")
    agent = reads(bare, "agent", "critic")
    return (
        (filing["model"], filing["effort"]) == (STRONGEST, "xhigh")
        and (other["model"], other["effort"]) == (INHERIT, INHERIT)
        and (agent["model"], agent["effort"]) == (INHERIT, INHERIT)
    )


def _holds_stated_values(reads: Configured) -> bool:
    """A project's lower and higher values, each visible as a stated value with its place."""
    lowered = _example({"composing": {"model": "sonnet", "effort": "medium"}})
    low = reads(lowered, "role", "file")
    raised = _example({"stated": [{"role": "implement", "effort": "high"},
                                  {"agent": "critic", "model": "opus", "effort": "max"},
                                  {"role": "file", "effort": "max"}]})
    worker = reads(raised, "role", "implement")
    critic = reads(raised, "agent", "critic")
    filing = reads(raised, "role", "file")
    return (
        (low["model"], low["effort"]) == ("sonnet", "medium")
        and (worker["model"], worker["effort"]) == (INHERIT, "high")
        and "stated[0]" in worker["effort_from"]
        and (critic["model"], critic["effort"]) == ("opus", "max")
        and (filing["model"], filing["effort"]) == (STRONGEST, "max")
        and "composing" in filing["model_from"] and "stated[2]" in filing["effort_from"]
    )


def _level(model: str, effort: str, subject: str = "role", name: str = "file") -> Level:
    return {"subject": subject, "name": name, "model": model, "effort": effort,
            "model_from": "planted", "effort_from": "planted"}


def _ran(model: Optional[str], effort: Optional[str]) -> Ran:
    return {"model": model, "effort": effort,
            "model_from": "planted" if model else NOT_READ,
            "effort_from": "planted" if effort else NOT_READ}


def _holds_check(checker: Checker) -> bool:
    """A shortfall of the top asks, any other shortfall goes on reported, at or above goes on,
    and an unranked family is never asked to move."""
    default = _level(STRONGEST, "xhigh")
    held = checker(default, _ran(TOP, "xhigh"), {})
    over = checker(default, _ran(TOP, "max"), {})
    low_model = checker(default, _ran(LOWER, "xhigh"), {})
    low_both = checker(default, _ran(LOWER, "medium"), {})
    low_effort = checker(default, _ran(TOP, "medium"), {})
    low_max = checker(_level(INHERIT, EFFORTS[-1]), _ran(TOP, "xhigh"), {})
    low_named = checker(_level("opus", "high"), _ran("a-sonnet-model-9", "low"), {})
    unknown = checker(default, _ran(UNKNOWN, "xhigh"), {})
    other_version = checker(_level("a-fable-model-9", INHERIT), _ran("a-fable-model-8", "high"), {})
    if other_version["exit"] != BELOW or other_version["question"] is None:
        return False

    def goes_on_reported(got: Check, *halves: str) -> bool:
        return (got["exit"] == HOLDS and got["question"] is None
                and got["ran_at"].startswith("ran_at: model ")
                and all(on in got["ran_at"] for on in (got["ran"]["model"], got["ran"]["effort"])
                        if on)
                and all(any(f"session's {half}" in line and IS_BELOW in line
                            for line in got["report"]) for half in halves))

    return (
        held["exit"] == HOLDS and held["question"] is None
        and over["exit"] == HOLDS
        and low_model["exit"] == BELOW and low_model["question"] is not None
        and FAMILY_ORDER[0] in low_model["question"]["question"]
        and low_both["exit"] == BELOW and low_both["question"] is not None
        and FAMILY_ORDER[0] in low_both["question"]["question"]
        and "xhigh" in low_both["question"]["question"]
        and goes_on_reported(low_effort, "effort")
        and low_max["exit"] == BELOW and low_max["question"] is not None
        and EFFORTS[-1] in low_max["question"]["question"]
        and goes_on_reported(low_named, "model", "effort")
        and unknown["exit"] == HOLDS and unknown["question"] is None
        and unknown["model"] == UNRANKED
    )


def _holds_unread(checker: Checker, reads: RanAt) -> bool:
    """A level that could not be read is unread, never the configured one."""
    nothing = reads(None, None, None, {})
    got = checker(_level(STRONGEST, "xhigh"), nothing, {})
    half = checker(_level(STRONGEST, "xhigh"), reads(TOP, None, None, {}), {})
    odd_word = checker(_level(STRONGEST, "xhigh"), reads(TOP, "a-word-of-no-level", None, {}), {})
    if odd_word["exit"] != UNREAD or odd_word["effort"] != NOT_READ:
        return False
    return (
        nothing["model"] is None and nothing["effort"] is None
        and got["exit"] == UNREAD and got["question"] is None
        and "unread" in got["ran_at"] and "xhigh" not in got["ran_at"]
        and STRONGEST not in got["ran_at"]
        and half["exit"] == UNREAD and half["model"] == HELD and half["effort"] == NOT_READ
    )


def _holds_unsettable(dispatcher: Dispatcher) -> bool:
    """A level the harness cannot set at a dispatch is named as not applied, never passed."""
    full_name = dispatcher(_level("a-vendor-opus-model-9", "high", "agent", "critic"), TOP, {})
    forced = dispatcher(_level("opus", "high", "agent", "critic"), TOP, {MODEL_FORCE: "1"})
    overridden = dispatcher(_level("opus", "high", "agent", "critic"), TOP,
                            {EFFORT_OVERRIDE: "low"})
    return (
        "model" not in full_name["arguments"] and len(full_name["unapplied"]) == 1
        and full_name["arguments"].get("effort") == "high"
        and "model" not in forced["arguments"] and len(forced["unapplied"]) == 1
        and "effort" not in overridden["arguments"] and overridden["arguments"] == {"model": "opus"}
        and len(overridden["unapplied"]) == 1
    )


def _holds_dispatch(dispatcher: Dispatcher) -> bool:
    """Inherit passes nothing, strongest names the order's head, an unranked session names none."""
    nothing = dispatcher(_level(INHERIT, INHERIT, "agent", "critic"), TOP, {})
    strongest = dispatcher(_level(STRONGEST, "xhigh", "agent", "critic"), LOWER, {})
    unranked = dispatcher(_level(STRONGEST, "xhigh", "agent", "critic"), UNKNOWN, {})
    unhanded = dispatcher(_level(STRONGEST, "xhigh", "agent", "critic"), None, {})
    if not any("unread" in line for line in unhanded["report"]):
        return False
    return (
        nothing["arguments"] == {} and nothing["unapplied"] == []
        and strongest["arguments"] == {"model": FAMILY_ORDER[0], "effort": "xhigh"}
        and unranked["arguments"] == {"effort": "xhigh"}
    )


def self_test() -> int:
    suite = _Suite()
    print("Each case is shown a planted violation it must redden on, then the rule is held.\n")
    print("planted violations:")

    def composing_inherits(config: reader.Config, subject: str, name: str) -> Level:
        got = configured(config, subject, name)
        if name in COMPOSING_ROLES and "composing" in got["model_from"]:
            got["model"], got["effort"] = INHERIT, INHERIT
        return got

    suite.ok("a composing role left at the session's level by default is caught",
             not _holds_composing_default(composing_inherits),
             "the default check held a composing role at inherit")

    def every_role_raised(config: reader.Config, subject: str, name: str) -> Level:
        got = configured(config, subject, name)
        if got["effort"] == INHERIT:
            got["effort"] = "xhigh"
        return got

    suite.ok("a role that composes nothing raised by default is caught",
             not _holds_composing_default(every_role_raised),
             "the default check held a raised implementing role")

    def ignores_entries(config: reader.Config, subject: str, name: str) -> Level:
        return configured(_example(), subject, name)

    suite.ok("a project's stated values read as the default are caught",
             not _holds_stated_values(ignores_entries),
             "the stated-values check held a reading that dropped them")

    def never_asks(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        got["exit"], got["question"] = HOLDS, None
        return got

    suite.ok("a session below its level that is not asked about is caught",
             not _holds_check(never_asks), "the check held a role that went on below its level")

    def asks_any_shortfall(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["question"] is None and IS_BELOW in (got["model"], got["effort"]):
            got["exit"] = BELOW
            got["question"] = {"question": "raise the session?", "options": []}
        return got

    suite.ok("a shortfall below the top of either order that asks is caught",
             not _holds_check(asks_any_shortfall),
             "the check held a question about a level below the top")

    def goes_on_silently(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["question"] is None:
            got["report"] = []
        return got

    suite.ok("a shortfall not asked about and not reported is caught",
             not _holds_check(goes_on_silently),
             "the check held a role that went on below its level and said nothing")

    def drops_ran_at(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["question"] is None and IS_BELOW in (got["model"], got["effort"]):
            got["ran_at"] = ""
        return got

    suite.ok("a shortfall gone on unasked whose ran_at line is dropped is caught",
             not _holds_check(drops_ran_at),
             "the check held a role that went on below its level and said nothing it ran at")

    def asks_only_the_model(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["model"] != IS_BELOW and got["model"] != DIFFERS:
            got["exit"], got["question"] = HOLDS, None
        return got

    suite.ok("a session below the topmost effort that is not asked about is caught",
             not _holds_check(asks_only_the_model),
             "the check held a role that went on below the topmost effort")

    def asks_the_unranked(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["model"] == UNRANKED:
            got["exit"] = BELOW
            got["question"] = {"question": f"switch to {FAMILY_ORDER[0]}?", "options": []}
        return got

    suite.ok("a session on a family the order does not hold asked to move is caught",
             not _holds_check(asks_the_unranked),
             "the check held a newer family asked to switch down")

    def unread_as_configured(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if NOT_READ in (got["model"], got["effort"]):
            got["exit"] = HOLDS
            got["ran_at"] = f"ran_at: model {level['model']}, effort {level['effort']}"
        return got

    suite.ok("an unread level reported as the configured one is caught",
             not _holds_unread(unread_as_configured, ran_at),
             "the unread check held a level nobody read")

    def reads_the_configuration(model: Optional[str], effort: Optional[str],
                                transcript: Optional[str], environment: Mapping[str, str]) -> Ran:
        got = ran_at(model, effort, transcript, environment)
        if got["effort"] is None:
            got["effort"], got["effort_from"] = "xhigh", "the configuration"
        return got

    suite.ok("a session's level filled in from the configuration is caught",
             not _holds_unread(check, reads_the_configuration),
             "the unread check held a level taken from the configuration")

    def passes_anything(level: Level, session_model: Optional[str],
                        environment: Mapping[str, str]) -> Dispatch:
        got = dispatch(level, session_model, {})
        if level["model"] not in (INHERIT, STRONGEST):
            got["arguments"]["model"] = level["model"]
        got["unapplied"] = []
        return got

    suite.ok("a level the harness cannot set passed as though it were applied is caught",
             not _holds_unsettable(passes_anything),
             "the unsettable check held a full name passed at a dispatch")

    def pins_the_head(level: Level, session_model: Optional[str],
                      environment: Mapping[str, str]) -> Dispatch:
        return dispatch(level, session_model if session_model != UNKNOWN else TOP, environment)

    def silent_when_unhanded(level: Level, session_model: Optional[str],
                             environment: Mapping[str, str]) -> Dispatch:
        got = dispatch(level, session_model, environment)
        got["report"] = [line for line in got["report"] if "unread" not in line]
        return got

    suite.ok("a dispatch not handed the session's model that says nothing about it is caught",
             not _holds_dispatch(silent_when_unhanded),
             "the dispatch check held a head named over a model nobody read")

    def odd_effort_held(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if ran["effort"] == "a-word-of-no-level":
            got["exit"], got["effort"] = HOLDS, HELD
        return got

    suite.ok("an effort word the order does not hold read as held is caught",
             not _holds_unread(odd_effort_held, ran_at),
             "the unread check held an effort nothing ranks")

    def other_version_held(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["model"] == DIFFERS:
            got["exit"], got["question"] = HOLDS, None
        return got

    suite.ok("another model of the family a project named in full, not asked about, is caught",
             not _holds_check(other_version_held),
             "the check held a session on another version than the one stated")

    suite.ok("a dispatch pinning the order's head over a family it does not hold is caught",
             not _holds_dispatch(pins_the_head),
             "the dispatch check held a newer family switched away from")

    print("\nthe rule:")
    suite.ok("a project stating nothing composes at strongest and xhigh, and nothing else moves",
             _holds_composing_default(configured))
    suite.ok("a project's lower and higher values are read, each with the place that states it",
             _holds_stated_values(configured))
    suite.ok("a shortfall of the top asks, any other goes on reported, and an unranked family "
             "is never asked to move", _holds_check(check))
    suite.ok("a level that could not be read is unread, never the configured one",
             _holds_unread(check, ran_at))
    suite.ok("a level a dispatch cannot carry is named as not applied",
             _holds_unsettable(dispatch))
    suite.ok("inherit passes nothing, strongest names the head, an unranked session names none",
             _holds_dispatch(dispatch))

    suite.ok("a named model is read by family: lower asks, the same family holds",
             model_state("opus", "a-sonnet-model-9") == IS_BELOW
             and model_state("opus", LOWER) == HELD
             and model_state("sonnet", TOP) == ABOVE
             and model_state("a-fable-model-8", TOP) == DIFFERS
             and model_state(TOP, TOP) == HELD
             and model_state(TOP + WINDOW_SUFFIX, TOP) == HELD
             and model_state("opus" + WINDOW_SUFFIX, LOWER) == HELD)
    suite.ok("a twin of a family and the harness alias for one are read as that family",
             family_of("a-mythos-model-9") == "fable" and family_of("best") == "opus"
             and family_of(UNKNOWN) is None and family_of(None) is None)
    suite.ok("the effort is read from the invocation first, then the shell",
             ran_at(None, "high", None, {EFFORT_VARIABLE: "low"})["effort"] == "high"
             and ran_at(None, None, None, {EFFORT_VARIABLE: "low"})["effort"] == "low"
             and EFFORT_VARIABLE
             in ran_at(None, None, None, {EFFORT_VARIABLE: "low"})["effort_from"])
    with tempfile.TemporaryDirectory() as tmp:
        transcript = os.path.join(tmp, "t.jsonl")
        turns: list[reader.Block] = [
            {"type": "user", "message": {"content": "x"}},
            {"type": "assistant", "effort": "low", "message": {"model": LOWER}},
            {"type": "assistant", "effort": "high", "message": {"model": TOP}},
            {"type": "assistant", "message": {"model": "<a-placeholder>"}},
        ]
        written = [json.dumps(turn) for turn in turns]
        Path(transcript).write_text(
            "\n".join([*written[:2], "{ not json", *written[2:]]) + "\n", encoding="utf-8")
        one_turn = os.path.join(tmp, "one-turn.jsonl")
        no_effort: reader.Block = {"type": "assistant", "message": {"model": TOP}}
        Path(one_turn).write_text("\n".join([written[1], json.dumps(no_effort)]) + "\n",
                                  encoding="utf-8")
        suite.ok("both halves come from one turn, never the model of one and the effort of another",
                 from_transcript(one_turn) == (TOP, None))
        seen = ran_at(None, None, transcript, {})
        suite.ok("a transcript answers both halves from its last turn where nothing else does",
                 (seen["model"], seen["effort"]) == (TOP, "high")
                 and "transcript" in seen["model_from"])
        bare = os.path.join(tmp, "bare.jsonl")
        empty_turn: reader.Block = {"type": "assistant", "message": {}}
        Path(bare).write_text(json.dumps(empty_turn) + "\n", encoding="utf-8")
        suite.ok("a transcript carrying neither half, and one that is absent, read as unread",
                 from_transcript(bare) == (None, None)
                 and from_transcript(os.path.join(tmp, "absent.jsonl")) == (None, None))

        planted_root = os.path.join(tmp, "plugin")
        os.makedirs(os.path.join(planted_root, "skills", "a-role"))
        os.makedirs(os.path.join(planted_root, "agents"))
        Path(planted_root, "skills", "a-role", "SKILL.md").write_text(
            "---\nname: a-role\neffort: max\n---\n\nmodel: in the body is no front matter\n",
            encoding="utf-8")
        Path(planted_root, "agents", "a-reader.md").write_text(
            "---\nname: a-reader\nmodel: opus\ntools: Read\n---\n", encoding="utf-8")
        planted = front_matter_levels(planted_root)
        suite.ok("a planted skill and a planted agent stating a level in front matter are caught",
                 len(planted) == 2 and any("effort" in one for one in planted)
                 and any("model" in one for one in planted), f"found {planted!r}")
    carried = front_matter_levels(os.path.join(HERE, ".."))
    suite.ok("no skill and no agent definition of the core plugin states a level in front matter",
             carried == [], f"found {carried!r}")
    stating_nothing = _example()
    suite.ok("a level is answered for every shipped role's key and agent, and for no other name",
             all(known(stating_nothing, "role", role) for role in COMPOSING_ROLES)
             and len(reader.shipped_roles()) > len(COMPOSING_ROLES)
             and all(known(stating_nothing, "role", role) for role in reader.shipped_roles())
             and bool(reader.shipped_agents())
             and all(known(stating_nothing, "agent", agent) for agent in reader.shipped_agents())
             and not known(stating_nothing, "role", "a-role-nobody-has")
             and not known(stating_nothing, "role", reader.NO_ROLE)
             and not known(stating_nothing, "agent", "an-agent-nobody-ships"),
             f"roles {reader.shipped_roles()!r}, agents {reader.shipped_agents()!r}")
    suite.ok("every effort the surface allows is one the carrier ranks, and the reverse",
             sorted([*EFFORTS, INHERIT]) == sorted(_surface_efforts()),
             f"the surface allows {_surface_efforts()!r}")
    silenced = io.StringIO()
    with contextlib.redirect_stdout(silenced), contextlib.redirect_stderr(silenced):
        low = main_cli(["check", "--role", "file", "--model", LOWER, "--effort", "medium"],
                       loader=lambda _root: _example())
        effort_only = main_cli(["check", "--role", "file", "--model", TOP, "--effort", "medium"],
                               loader=lambda _root: _example())
        nobody = main_cli(["for", "--role", "a-role-nobody-has"], loader=lambda _root: _example())
    suite.ok("the command line exits 3 over a session below the composing default", low == BELOW,
             f"exited {low}")
    suite.ok("and exits 0 over a session short of the composing effort alone", effort_only == HOLDS,
             f"exited {effort_only}")
    suite.ok("and refuses a role that is no role's key", nobody == USAGE, f"exited {nobody}")
    print()
    if suite.failed:
        print(f"{suite.failed} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


def _surface_efforts() -> list[str]:
    with open(reader.SURFACE, encoding="utf-8") as handle:
        facts = reader.surface_facts(handle.read())
    return reader.vocabulary(facts, reader.LEVELS_COMPOSING_EFFORT, "a composing effort")


class _Arguments(argparse.Namespace):
    self_test: bool = False
    command: Optional[str] = None
    role: Optional[str] = None
    agent: Optional[str] = None
    model: Optional[str] = None
    effort: Optional[str] = None
    transcript: Optional[str] = None
    skills_root: str = "."


Loader = Callable[[str], reader.Config]


def main_cli(argv: list[str], loader: Loader = reader.load) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true",
                        help="plant a violation per case, then hold the rule")
    sub = parser.add_subparsers(dest="command")
    for name, summary in (("for", "the level one role or agent is configured at"),
                          ("check", "the session read against one role's level"),
                          ("dispatch", "the arguments a dispatch of one agent or leg carries")):
        one = sub.add_parser(name, help=summary)
        one.add_argument("--role", default=None, help="a role, by its key")
        if name != "check":
            one.add_argument("--agent", default=None, help="an agent the toolkit ships, by name")
        if name != "for":
            one.add_argument("--model", default=None,
                             help="the model the harness told the session it runs on")
        if name == "check":
            one.add_argument("--effort", default=None,
                             help=f"the session's effort; read from ${EFFORT_VARIABLE} otherwise")
            one.add_argument("--transcript", default=None,
                             help="the session's transcript, read where no other source answers")
        one.add_argument("--skills-root", default=".", help="the skills root (§ 1)")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.command not in ("for", "check", "dispatch"):
        parser.print_help()
        return USAGE
    named = [(subject, value) for subject, value in (("role", args.role), ("agent", args.agent))
             if value]
    if len(named) != 1:
        print("name exactly one of --role and --agent" if args.command != "check"
              else "name the role with --role", file=sys.stderr)
        return USAGE
    subject, name = named[0]
    try:
        level = configured(loader(args.skills_root), subject, name)
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return USAGE
    if args.command == "for":
        print(json.dumps(level, indent=2, ensure_ascii=False))
        return HOLDS
    if args.command == "dispatch":
        print(json.dumps(dispatch(level, args.model, os.environ), indent=2, ensure_ascii=False))
        return HOLDS
    got = check(level, ran_at(args.model, args.effort, args.transcript, os.environ), os.environ)
    print(json.dumps(got, indent=2, ensure_ascii=False))
    return got["exit"]


if __name__ == "__main__":
    sys.exit(main_cli(sys.argv[1:]))
