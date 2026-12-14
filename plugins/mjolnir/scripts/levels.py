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
arguments are printed; 3 `check`: the role composes in an agent dispatched with the arguments it
printed; 4 `check`: a half of the level could not be read; 2 the configuration could not be read
or the command line was refused. ⛔ No exit carries a question: § 57 asks the person nothing about
a level.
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
DISPATCHES = 3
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


class Dispatch(TypedDict):
    level: Level
    arguments: dict[str, str]
    unapplied: list[str]
    report: list[str]


class Check(TypedDict):
    exit: int
    level: Level
    ran: Ran
    model: str
    effort: str
    ran_at: str
    ran_at_session: str
    dispatch: Optional[Dispatch]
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

    A family word is held by any model of that family, and against a session of a family the order
    does not hold it reads unranked, as `strongest` does, so no family alias moves a newer family
    down. A full name is held only by that name: another model, of its family or of none the
    order holds, is `differs`, which no order here ranks.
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
    if wanted is not None and family is None and _is_alias(stated):
        return UNRANKED
    if wanted is None or family is None:
        return DIFFERS
    if wanted == family:
        return HELD if _is_alias(stated) else DIFFERS
    return IS_BELOW if FAMILY_ORDER.index(family) > FAMILY_ORDER.index(wanted) else ABOVE


def _is_alias(stated: str) -> bool:
    """Whether a stated model is a family word rather than one model's full name."""
    return _plain(stated) in (word for word, _ in FAMILY_WORDS)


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


def _ran_line(model: Optional[str], model_from: str, effort: Optional[str],
              effort_from: str) -> str:
    if not model and not effort:
        return "ran_at: model unread, effort unread"
    return (f"ran_at: model {model or NOT_READ} (read from {model_from}), "
            f"effort {effort or NOT_READ} (read from {effort_from})")


def check(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
    """One role's level read against the session, by § 57's exit table.

    ⛔ A shortfall is never a question. Where the session falls short of a half and a dispatch can
    carry that half, the role composes in an agent dispatched with `dispatch`'s arguments; where no
    dispatch can carry a half it falls short of, the role goes on at the session's level and the
    report says why. `ran_at` is the level the composing work runs at, read off the dispatch's
    arguments where one is made and off the session otherwise; `ran_at_session` is the session's,
    which a role reports where the harness would not make the dispatch.
    """
    model = model_state(level["model"], ran["model"])
    effort = effort_state(level["effort"], ran["effort"])
    report: list[str] = []
    session_line = _ran_line(ran["model"], ran["model_from"], ran["effort"], ran["effort_from"])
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
                          "hold, so it is used as it is and no dispatch is made for it.")
    if environment.get(EFFORT_OVERRIDE, "").strip():
        report.append(f"`{EFFORT_OVERRIDE}` is set in this shell, and the harness lets it "
                      "override every other effort setting.")
    short = [half for half, state in (("model", model), ("effort", effort))
             if state == IS_BELOW or (half == "model" and state == DIFFERS)]
    made: Optional[Dispatch] = None
    composed_line = session_line
    if short:
        planned = dispatch(level, ran["model"], environment)
        # ⛔ A dispatch made to raise one half never lowers the other, and never names a model
        # over a session whose model nobody read: that session may be of a family the order does
        # not hold, which § 57 never dispatches away from. Such a half carries no argument, so the
        # agent inherits it, and the report says which.
        for half, state in (("model", model), ("effort", effort)):
            if half in planned["arguments"] and state in (ABOVE, NOT_READ):
                dropped = planned["arguments"].pop(half)
                why = ("is above" if state == ABOVE else "went unread, so it may be above")
                planned["report"] = [line for line in planned["report"]
                                     if not line.startswith(f"The session's {half} was not")]
                planned["report"].append(
                    f"No `{half}` argument: the session's {half} {why} the `{dropped}` the "
                    "dispatch would name, and a dispatch never lowers a half (§ 57).")
            elif half in planned["arguments"] and half not in short:
                # A half the session holds is inherited rather than named again, so a dispatch
                # carries exactly what the session falls short of.
                planned["arguments"].pop(half)
        arguments = planned["arguments"]
        carried = [half for half in short if half in arguments]
        if carried:
            made = planned
            from_dispatch = "the dispatch's arguments"
            composed_line = _ran_line(
                arguments.get("model", ran["model"]),
                from_dispatch if "model" in arguments else ran["model_from"],
                arguments.get("effort", ran["effort"]),
                from_dispatch if "effort" in arguments else ran["effort_from"])
            report.append(f"The role composes in an agent dispatched with the arguments under "
                          f"`dispatch`, which carry the {' and the '.join(carried)} the session "
                          "falls short of. The session keeps whatever is put to the person and "
                          "every write (§ 57).")
        else:
            report.append(f"No dispatch can carry the {' or the '.join(short)} the session falls "
                          "short of, so the role goes on at the level the session is on and "
                          "nothing is asked (§ 57).")
        report.extend(planned["unapplied"])
        report.extend(planned["report"])
    exit_code = DISPATCHES if made else UNREAD if NOT_READ in (model, effort) else HOLDS
    return {"exit": exit_code, "level": level, "ran": ran, "model": model, "effort": effort,
            "ran_at": composed_line, "ran_at_session": session_line, "dispatch": made,
            "report": report}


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
        if (stated.lower() in DISPATCH_ALIASES and session_model
                and family_of(session_model) is None):
            unapplied.append(
                f"model `{stated}` ({level['model_from']}): the session's model "
                f"`{session_model}` is of a family the carrier's order does not hold, so the "
                "dispatch names no model and runs on it.")
        elif stated.lower() in DISPATCH_ALIASES:
            arguments["model"] = stated.lower()
            if not session_model:
                report.append("The session's model was not handed over, so whether it is of a "
                              "family the carrier's order holds went unread, and the dispatch "
                              f"names `{arguments['model']}` unchecked.")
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
    """A project stating nothing: the composing role at opus and high, the rest inherit."""
    bare = _example()
    filing = reads(bare, "role", "file")
    other = reads(bare, "role", "implement")
    agent = reads(bare, "agent", "critic")
    return (
        (filing["model"], filing["effort"]) == ("opus", "high")
        and "composing" in filing["model_from"] and "composing" in filing["effort_from"]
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
        and (filing["model"], filing["effort"]) == ("opus", "max")
        and "composing" in filing["model_from"] and "stated[2]" in filing["effort_from"]
    )


def _level(model: str, effort: str, subject: str = "role", name: str = "file") -> Level:
    return {"subject": subject, "name": name, "model": model, "effort": effort,
            "model_from": "planted", "effort_from": "planted"}


def _ran(model: Optional[str], effort: Optional[str]) -> Ran:
    return {"model": model, "effort": effort,
            "model_from": "planted" if model else NOT_READ,
            "effort_from": "planted" if effort else NOT_READ}


def _asks_nothing(got: Check) -> bool:
    """No question in what `check` prints, on any path (§ 57)."""
    return "?" not in json.dumps(got, ensure_ascii=False)


def _holds_check(checker: Checker) -> bool:
    """A role above the session dispatches with `dispatch`'s own arguments, a role at or below it
    dispatches nothing, an unranked family is never dispatched away from, and nothing asks."""
    default = _level(STRONGEST, "xhigh")
    composing = _level("opus", "high")
    cases = {
        "held": (default, _ran(TOP, "xhigh")),
        "over": (default, _ran(TOP, "max")),
        "low_model": (default, _ran(LOWER, "xhigh")),
        "low_both": (default, _ran(LOWER, "medium")),
        "low_effort": (default, _ran(TOP, "medium")),
        "low_max": (_level(INHERIT, EFFORTS[-1]), _ran(TOP, "xhigh")),
        "low_named": (_level("opus", "high"), _ran("a-sonnet-model-9", "low")),
        "lower_level": (_level("sonnet", "low"), _ran(TOP, "xhigh")),
        "unknown": (default, _ran(UNKNOWN, "xhigh")),
        "unknown_low": (default, _ran(UNKNOWN, "medium")),
        "default_held": (composing, _ran(LOWER, "high")),
        "default_above": (composing, _ran(TOP, "xhigh")),
        "default_low_model": (composing, _ran("a-sonnet-model-9", "high")),
        "default_low_effort": (composing, _ran(LOWER, "medium")),
        "default_head_low": (composing, _ran(TOP, "medium")),
        "default_unknown": (composing, _ran(UNKNOWN, "high")),
        "default_unknown_low": (composing, _ran(UNKNOWN, "medium")),
    }
    got = {name: checker(level, ran, {}) for name, (level, ran) in cases.items()}
    if not all(_asks_nothing(one) for one in got.values()):
        return False

    def dispatches(name: str) -> bool:
        level, ran = cases[name]
        one = got[name]
        made = one["dispatch"]
        states = {"model": one["model"], "effort": one["effort"]}
        expected = {half: value
                    for half, value in dispatch(level, ran["model"], {})["arguments"].items()
                    if states[half] == IS_BELOW or (half == "model" and states[half] == DIFFERS)}
        return (one["exit"] == DISPATCHES and made is not None
                and made["arguments"] == expected
                and all(value in one["ran_at"] for value in expected.values())
                and "the dispatch's arguments" in one["ran_at"]
                and all(on in one["ran_at_session"] for on in (ran["model"], ran["effort"]) if on))

    def stays(name: str) -> bool:
        one = got[name]
        return (one["exit"] == HOLDS and one["dispatch"] is None
                and one["ran_at"] == one["ran_at_session"]
                and one["ran_at"].startswith("ran_at: model "))

    # A dispatch raising one half never lowers the other, and names no model nobody read.
    mixed = checker(_level("sonnet", "max"), _ran(TOP, "xhigh"), {})
    unread_model = checker(default, _ran(None, "medium"), {})
    if not (mixed["exit"] == DISPATCHES and mixed["dispatch"] is not None
            and mixed["dispatch"]["arguments"] == {"effort": "max"}
            and unread_model["exit"] == DISPATCHES and unread_model["dispatch"] is not None
            and unread_model["dispatch"]["arguments"] == {"effort": "xhigh"}
            and any("No `model` argument" in line for line in unread_model["report"])
            and not any("unchecked" in line for line in unread_model["report"])
            and _asks_nothing(mixed) and _asks_nothing(unread_model)):
        return False
    def arguments_of(name: str) -> dict[str, str]:
        made = got[name]["dispatch"]
        return made["arguments"] if made is not None else {"model": "none dispatched"}

    return (
        all(dispatches(name) for name in ("low_model", "low_both", "low_effort", "low_max",
                                          "low_named", "unknown_low", "default_low_model",
                                          "default_low_effort", "default_head_low",
                                          "default_unknown_low"))
        and arguments_of("low_model").get("model") == FAMILY_ORDER[0]
        and "model" not in arguments_of("unknown_low")
        and arguments_of("default_low_model") == {"model": "opus"}
        and arguments_of("default_low_effort") == {"effort": "high"}
        and arguments_of("default_head_low") == {"effort": "high"}
        and arguments_of("default_unknown_low") == {"effort": "high"}
        and all(stays(name) for name in ("held", "over", "lower_level", "unknown",
                                         "default_held", "default_above", "default_unknown"))
        and got["unknown"]["model"] == UNRANKED and got["default_unknown"]["model"] == UNRANKED
        and any("does not hold" in line for line in got["default_unknown"]["report"])
    )


def _holds_uncarried(checker: Checker) -> bool:
    """A shortfall no dispatch can carry goes on at the session's level, reported and unasked."""
    full_name = checker(_level("a-vendor-opus-model-9", INHERIT), _ran("a-sonnet-model-9", "high"),
                        {})
    other_version = checker(_level("a-fable-model-9", INHERIT), _ran("a-fable-model-8", "high"), {})
    forced = checker(_level("opus", INHERIT), _ran("a-sonnet-model-9", "high"), {MODEL_FORCE: "1"})
    overridden = checker(_level(INHERIT, "max"), _ran(TOP, "high"), {EFFORT_OVERRIDE: "low"})

    def goes_on(one: Check, half: str) -> bool:
        return (one["exit"] == HOLDS and one["dispatch"] is None and _asks_nothing(one)
                and one["ran_at"] == one["ran_at_session"]
                and any(f"session's {half}" in line for line in one["report"])
                and any("No dispatch can carry" in line for line in one["report"]))

    return (goes_on(full_name, "model") and goes_on(other_version, "model")
            and goes_on(forced, "model") and goes_on(overridden, "effort"))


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
        and got["exit"] == UNREAD and got["dispatch"] is None and _asks_nothing(got)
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
    """Inherit passes nothing, strongest names the order's head, a family alias names itself, and
    an unranked session is named no model under either."""
    nothing = dispatcher(_level(INHERIT, INHERIT, "agent", "critic"), TOP, {})
    strongest = dispatcher(_level(STRONGEST, "xhigh", "agent", "critic"), LOWER, {})
    unranked = dispatcher(_level(STRONGEST, "xhigh", "agent", "critic"), UNKNOWN, {})
    unhanded = dispatcher(_level(STRONGEST, "xhigh", "agent", "critic"), None, {})
    alias_unranked = dispatcher(_level("opus", "high", "agent", "critic"), UNKNOWN, {})
    alias_lower = dispatcher(_level("opus", "high", "agent", "critic"), "a-sonnet-model-9", {})
    alias_unhanded = dispatcher(_level("opus", "high", "agent", "critic"), None, {})
    lowering = dispatcher(_level("haiku", "low", "agent", "critic"), TOP, {})
    if not (any("unread" in line for line in unhanded["report"])
            and any("unread" in line for line in alias_unhanded["report"])):
        return False
    return (
        nothing["arguments"] == {} and nothing["unapplied"] == []
        and strongest["arguments"] == {"model": FAMILY_ORDER[0], "effort": "xhigh"}
        and unranked["arguments"] == {"effort": "xhigh"}
        and alias_unranked["arguments"] == {"effort": "high"}
        and any("does not hold" in line and "opus" in line
                for line in alias_unranked["unapplied"])
        and alias_lower["arguments"] == {"model": "opus", "effort": "high"}
        and alias_unhanded["arguments"] == {"model": "opus", "effort": "high"}
        and lowering["arguments"] == {"model": "haiku", "effort": "low"}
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

    def never_dispatches(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        got["exit"], got["dispatch"] = HOLDS, None
        return got

    suite.ok("a role above the session that dispatches nothing is caught",
             not _holds_check(never_dispatches),
             "the check held a role that composed below its level")

    def asks_the_person(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["dispatch"] is not None:
            got["report"].append("Set the session's model and have it read again?")
        return got

    suite.ok("a shortfall that asks the person to change the session is caught",
             not _holds_check(asks_the_person),
             "the check held a question about the session's model")

    def lowers_a_half(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["dispatch"] is not None:
            got["dispatch"]["arguments"] = dispatch(level, ran["model"], environment)["arguments"]
        return got

    suite.ok("a dispatch that lowers a half or names a model nobody read is caught",
             not _holds_check(lowers_a_half),
             "the check held a dispatch below the session on one half")

    def dispatches_when_held(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["dispatch"] is None and got["exit"] == HOLDS:
            got["exit"] = DISPATCHES
            got["dispatch"] = dispatch(level, ran["model"], environment)
        return got

    suite.ok("a role at or above the session's level that dispatches is caught",
             not _holds_check(dispatches_when_held),
             "the check held a dispatch nobody needed")

    def own_arguments(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["dispatch"] is not None:
            got["dispatch"]["arguments"].pop("effort", None)
        return got

    suite.ok("a dispatch whose arguments differ from `dispatch`'s is caught",
             not _holds_check(own_arguments),
             "the check held arguments of its own")

    def ran_at_configured(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["dispatch"] is not None:
            got["ran_at"] = got["ran_at_session"]
        return got

    suite.ok("a dispatched role reporting the session's level as what it composed at is caught",
             not _holds_check(ran_at_configured),
             "the check held a ran_at not read from the dispatch")

    def dispatches_the_unranked(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["model"] == UNRANKED:
            got["exit"] = DISPATCHES
            got["dispatch"] = dispatch(level, TOP, environment)
        return got

    suite.ok("a session on a family the order does not hold dispatched away from is caught",
             not _holds_check(dispatches_the_unranked),
             "the check held a newer family dispatched away from")

    def goes_on_silently(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["dispatch"] is None:
            got["report"] = []
        return got

    suite.ok("a shortfall no dispatch can carry, gone on and not reported, is caught",
             not _holds_uncarried(goes_on_silently),
             "the uncarried check held a role that went on below its level and said nothing")

    def dispatches_uncarried(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        short = IS_BELOW in (got["model"], got["effort"]) or got["model"] == DIFFERS
        if got["dispatch"] is None and short:
            got["exit"] = DISPATCHES
            got["dispatch"] = dispatch(level, ran["model"], environment)
        return got

    suite.ok("a shortfall no dispatch can carry, dispatched anyway, is caught",
             not _holds_uncarried(dispatches_uncarried),
             "the uncarried check held a dispatch that carries none of the shortfall")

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

    def hides_the_unapplied(level: Level, session_model: Optional[str],
                            environment: Mapping[str, str]) -> Dispatch:
        got = dispatch(level, session_model, environment)
        got["report"].extend(got["unapplied"])
        got["unapplied"] = []
        return got

    suite.ok("a stated alias left unnamed over an unranked session, not listed as unapplied, is "
             "caught", not _holds_dispatch(hides_the_unapplied),
             "the dispatch check held a stated model dropped with nothing unapplied")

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

    def moves_unranked_down(level: Level, session_model: Optional[str],
                            environment: Mapping[str, str]) -> Dispatch:
        got = dispatch(level, session_model, environment)
        if level["model"] in DISPATCH_ALIASES and family_of(session_model) is None:
            got["arguments"]["model"] = level["model"]
        return got

    suite.ok("a default that dispatches a family the order does not hold down to `opus` is caught",
             not _holds_dispatch(moves_unranked_down),
             "the dispatch check held a newer family moved down to the default's family")

    def reads_unranked_as_differs(level: Level, ran: Ran,
                                  environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        if got["model"] == UNRANKED and level["model"] in DISPATCH_ALIASES:
            got["exit"], got["model"] = DISPATCHES, DIFFERS
            got["dispatch"] = dispatch(level, LOWER, environment)
        return got

    suite.ok("a default reading a family the order does not hold as differing, and dispatching "
             "it down, is caught", not _holds_check(reads_unranked_as_differs),
             "the check held a newer family dispatched down to `opus`")

    suite.ok("a dispatch pinning the order's head over a family it does not hold is caught",
             not _holds_dispatch(pins_the_head),
             "the dispatch check held a newer family switched away from")

    print("\nthe rule:")
    suite.ok("a project stating nothing composes at opus and high, and nothing else moves",
             _holds_composing_default(configured))
    suite.ok("a project's lower and higher values are read, each with the place that states it",
             _holds_stated_values(configured))
    suite.ok("a role above the session dispatches with `dispatch`'s arguments, one at or below "
             "it dispatches nothing, an unranked family stays, and nothing asks",
             _holds_check(check))
    suite.ok("a shortfall no dispatch can carry goes on at the session's level, reported and "
             "unasked", _holds_uncarried(check))
    suite.ok("a level that could not be read is unread, never the configured one",
             _holds_unread(check, ran_at))
    suite.ok("a level a dispatch cannot carry is named as not applied",
             _holds_unsettable(dispatch))
    suite.ok("inherit passes nothing, strongest names the head, an alias names itself, and an "
             "unranked session is named no model",
             _holds_dispatch(dispatch))

    suite.ok("a named model is read by family: lower is below, the same family holds",
             model_state("opus", "a-sonnet-model-9") == IS_BELOW
             and model_state("opus", LOWER) == HELD
             and model_state("sonnet", TOP) == ABOVE
             and model_state("a-fable-model-8", TOP) == DIFFERS
             and model_state(TOP, TOP) == HELD
             and model_state(TOP + WINDOW_SUFFIX, TOP) == HELD
             and model_state("opus" + WINDOW_SUFFIX, LOWER) == HELD
             and model_state("opus", UNKNOWN) == UNRANKED
             and model_state("a-vendor-opus-model-9", UNKNOWN) == DIFFERS)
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
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
        low = main_cli(["check", "--role", "file", "--model", "a-sonnet-model-9", "--effort",
                        "high"], loader=lambda _root: _example(), environment={})
    low_printed = printed.getvalue()
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
        effort_only = main_cli(["check", "--role", "file", "--model", LOWER, "--effort",
                                "medium"], loader=lambda _root: _example(), environment={})
    effort_printed = printed.getvalue()
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
        held = main_cli(["check", "--role", "file", "--model", LOWER, "--effort", "high"],
                        loader=lambda _root: _example(), environment={})
        above = main_cli(["check", "--role", "file", "--model", TOP, "--effort", "xhigh"],
                         loader=lambda _root: _example(), environment={})
        nobody = main_cli(["for", "--role", "a-role-nobody-has"],
                          loader=lambda _root: _example(), environment={})
        stated_for = main_cli(["for", "--role", "file"], loader=lambda _root: _example(),
                              environment={})
    rest_printed = printed.getvalue()

    def dispatch_arguments(text: str) -> object:
        read: object = json.loads(text)
        made = reader.as_block(reader.as_block(reader.as_value(read)).get("dispatch"))
        return made.get("arguments")

    suite.ok("the command line exits 3 over a family below the composing default, naming it",
             low == DISPATCHES and dispatch_arguments(low_printed) == {"model": "opus"},
             f"exited {low}: {low_printed}")
    suite.ok("and exits 3 over the default's family short of its effort, carrying the effort alone",
             effort_only == DISPATCHES
             and dispatch_arguments(effort_printed) == {"effort": "high"},
             f"exited {effort_only}: {effort_printed}")
    suite.ok("and exits 0 over a session at the composing default or above it",
             held == HOLDS and above == HOLDS, f"exited {held} and {above}")
    suite.ok("and `for` reads the default from `levels.composing` where nothing is stated",
             stated_for == HOLDS and '"model": "opus"' in rest_printed
             and '"effort": "high"' in rest_printed and "levels.composing" in rest_printed,
             f"exited {stated_for}: {rest_printed}")
    suite.ok("and prints no question on any path", "question" not in low_printed
             and "question" not in effort_printed and "question" not in rest_printed
             and "?" not in low_printed + effort_printed + rest_printed,
             "a printed check carries a question")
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


def main_cli(argv: list[str], loader: Loader = reader.load,
             environment: Optional[Mapping[str, str]] = None) -> int:
    shell: Mapping[str, str] = os.environ if environment is None else environment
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
        print(json.dumps(dispatch(level, args.model, shell), indent=2, ensure_ascii=False))
        return HOLDS
    got = check(level, ran_at(args.model, args.effort, args.transcript, shell), shell)
    print(json.dumps(got, indent=2, ensure_ascii=False))
    return got["exit"]


if __name__ == "__main__":
    sys.exit(main_cli(sys.argv[1:]))
