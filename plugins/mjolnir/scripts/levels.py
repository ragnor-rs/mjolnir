#!/usr/bin/env python3
"""Read the level a role or a shipped agent is configured at, against the level a session is on.

The rule, the defaults, what applies a level in each place and what a role does with each answer
are `plugins/mjolnir/config/schema.md § 57. The model and the reasoning effort a role runs at`.
None of it is restated here: this module performs that section's tables.

What the module adds is what the surface leaves to its carrier, each stated at the function that
holds it: the order of model families `strongest` is read through, how a session's model and
effort are read, which settings of the harness override what a dispatch asks for, and the wording
of the one question § 57 puts before a dispatch on a family above the session's.

Usage:
    levels.py for (--role KEY [--part PART] | --agent NAME) [--skills-root DIR]
    levels.py check --role KEY [--part PART] [--model MODEL] [--effort LEVEL]
                    [--transcript PATH] [--answer TOKEN] [--skills-root DIR]
    levels.py dispatch (--role KEY [--part PART] | --agent NAME) [--model MODEL]
                       [--answer TOKEN] [--raise-effort LEVEL] [--radius small|medium|large]
                       [--skills-root DIR]
    levels.py radius read --item ID --at item --file TEXT [--root DIR] [--skills-root DIR]
    levels.py radius read --item ID --at plan [--root DIR] [--skills-root DIR]
    levels.py radius read --item ID --at diff --base REF [--head REF] [--root DIR]
                          [--skills-root DIR]
    levels.py radius show --item ID [--root DIR] [--skills-root DIR]
    levels.py --self-test

`--model` is the model the harness told the session it runs on. `--effort` is read from the
shell where it is not given, and both are read from `--transcript` where neither source answers.
`--answer` is the `answer` token of the option the person answered, handed back on every later
call for the same role or agent in the same session. `--raise-effort` is the effort the last round
ran at, for a deeper round's dispatch (§ 47 → A deeper round): the dispatch carries the effort one
step above it, `max` at most, and nothing else of the level changes. `--part` reads the level of
one part of a role a project may state apart from the role, `edits` of `implement` alone today.
`--radius` is how much the change can break, as `radius read` printed it, and moves the effort
only where the project states `levels.radius.mode: read`.

Exit status: 0 the level is printed, the session holds it or goes on, or the dispatch's
arguments are printed; 3 `check`: the role composes in an agent dispatched with the arguments it
printed, which name no family above the session's or one a go covers; 4 `check`: a half of the
level could not be read; 5 `check` and `dispatch`: the dispatch would name a family above the
session's with no go covering it, so nothing is dispatched until the printed `question` is
answered; `radius`: 0 the reading that stands is printed, 3 the project reads no radius, 1
`show`: none is kept; 2 the configuration could not be read or the command line was refused. ⛔ No question
asks the person to change the session's model or effort.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple, NotRequired, Optional, TypedDict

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
ASKS = 5
NONE_KEPT = 1
RADIUS_OFF = 3

RADII = ("small", "medium", "large")
POINTS = ("item", "plan", "diff")
RADIUS_FILE = "radius.json"
ENTRY_STEMS = ("__init__", "index")
GIT_SECONDS = 30
NAMED_BY_FILE = frozenset((
    ".cfg", ".css", ".csv", ".graphql", ".html", ".ini", ".json", ".less", ".md", ".mdx", ".rst",
    ".sass", ".scss", ".sh", ".sql", ".svg", ".toml", ".txt", ".xml", ".yaml", ".yml"))
NAMED_BY_IMPORT = {
    ".py": "python", ".pyi": "python",
    **dict.fromkeys((".cjs", ".cts", ".js", ".jsx", ".mjs", ".mts", ".svelte", ".ts", ".tsx",
                     ".vue"), "script")}

# The model maker's pricing page, the one place a question sends the person for a figure. ⛔ No
# figure is carried here: a price class is read from the family order, which the pricing reading in
# the measurement § 57 links found prices following.
PRICING = "https://platform.claude.com/docs/en/about-claude/pricing"

# What a go allows besides a family: the session's own family at the configured effort, or no
# level argument at all (for a role, composing in the session's own window).
GO_SESSION = "session"
GO_NONE = "none"

# The roles whose default is `levels.composing` (§ 57's first table), by key. A specification
# role, where § 36 admits one, is added here by the change that admits it.
COMPOSING_ROLES = ("file",)

# § 57's default row for each agent the toolkit ships, by name: (model, effort), read wherever a
# project states nothing for that agent. ⛔ The one copy a reader resolves: the surface states the
# same rows in its defaults table, the suite holds the two equal, and setup writes these out.
AGENT_DEFAULTS: dict[str, tuple[str, str]] = {
    "critic": ("opus", "medium"),
    "planner": ("opus", "high"),
    "researcher": ("sonnet", "medium"),
    "test-writer": ("opus", "high"),
    "web-reader": ("sonnet", "medium"),
}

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
    # The part of the role read, where one was asked for, and the halves an entry naming that
    # part states: the halves a dispatch carries even where the session is above them (§ 57).
    part: NotRequired[str]
    lowers: NotRequired[list[str]]
    fixed: NotRequired[bool]


class Ran(TypedDict):
    """The level a session is on, each half with the source it was read from, or None."""

    model: Optional[str]
    effort: Optional[str]
    model_from: str
    effort_from: str


class Option(TypedDict):
    """One answer to the question, and the `answer` token a later call hands back for it."""

    label: str
    description: str
    answer: str


class Question(TypedDict):
    """The one question § 57 puts before a dispatch on a family above the session's."""

    text: str
    options: list[Option]
    on_no_answer: str
    pricing: str


class Dispatch(TypedDict):
    level: Level
    arguments: dict[str, str]
    unapplied: list[str]
    report: list[str]
    question: Optional[Question]


class Check(TypedDict):
    exit: int
    level: Level
    ran: Ran
    model: str
    effort: str
    ran_at: str
    ran_at_session: str
    dispatch: Optional[Dispatch]
    question: Optional[Question]
    report: list[str]


class Go(NamedTuple):
    """A go the person gave in this session: what it allows, and the family it was asked about."""

    allowed: str
    asked: str


def parse_go(token: str) -> Go:
    """An `answer` token as an option printed it: `<allowed>` or `<allowed>:<asked>`.

    `allowed` is a family of the order, `session` or `none`; `asked` is the family the question
    was put about, and is `allowed` where it is left out. A family allowed is never above the one
    asked about, since no option offers more than the question named. ⛔ Anything else is refused,
    never read as a go: a go read from a mistyped token is a dispatch nobody agreed to.
    """
    allowed, _, asked = token.strip().lower().partition(":")
    asked = asked or allowed
    if (allowed not in (*FAMILY_ORDER, GO_SESSION, GO_NONE) or asked not in FAMILY_ORDER
            or (allowed in FAMILY_ORDER and _rank(allowed) < _rank(asked))):
        raise ValueError(f"--answer {token!r} is not a token an option printed: `<allowed>` or "
                         f"`<allowed>:<asked>`, where `allowed` is one of "
                         f"{', '.join((*FAMILY_ORDER, GO_SESSION, GO_NONE))}, `asked` a "
                         f"family, and a family allowed none above the one asked ({CITATION}).")
    return Go(allowed, asked)


def _token(go: Go) -> str:
    return go.allowed if go.allowed == go.asked else f"{go.allowed}:{go.asked}"


def _rank(family: str) -> int:
    return FAMILY_ORDER.index(family)


def above_session(model_argument: str, session_model: Optional[str]) -> bool:
    """Whether a dispatch's model argument names a family above the session's (§ 57).

    ⛔ A session whose model went unread is not read as holding the family, so a dispatch naming
    one over it is above. A session of a family the order does not hold is never ranked against
    it, which is the same reading `strongest` gives it.
    """
    wanted = family_of(model_argument)
    if wanted is None:
        return False
    if not session_model:
        return True
    on = family_of(session_model)
    return on is not None and _rank(wanted) < _rank(on)


def covers(go: Optional[Go], model_argument: str) -> bool:
    """Whether a go covers a dispatch naming this family: one at or below the family it was asked
    about. ⛔ A go asked about a lower family never covers a higher one."""
    wanted = family_of(model_argument)
    return go is not None and wanted is not None and _rank(wanted) >= _rank(go.asked)


def _question(level: Level, model: str, session_model: Optional[str],
              arguments: Mapping[str, str], role: bool) -> Question:
    """The question, its options and the token each hands back (§ 57).

    ⛔ It carries no price figure and no model's full name, the session's included: the price
    class is read from the family order and the figure is the pricing page's. The usage-credits
    line is keyed to the order's head. No option asks the person to change the session.
    """
    # The configured effort, never the dispatch's argument: `check` drops a half the session
    # already holds, and the question still names the level the project configured.
    effort = level["effort"]
    who = f"{level['subject']} `{level['name']}`"
    on = family_of(session_model) if session_model else None
    if on is None:
        session = ("This session's model went unread, so whether that family is above it is "
                   "unestablished, and it is not read as held.")
    else:
        session = f"That family is above this session's `{on}` family in the carrier's family order."
    effort_said = f"effort `{effort}`" if effort != INHERIT else "the session's effort"
    # ⛔ In lines, the ask last and alone (§ 8, a question laid out in lines).
    text = "\n".join([
        f"The {who} is configured to run on the `{model}` family at {effort_said} "
        f"({level['model_from']}).",
        session,
        f"A higher family is a higher price class per token (the pricing page: {PRICING}).",
        "",
        "Which level should the dispatch run at?",
    ])
    if on is None:
        first = (f"Runs on the `{model}` family at {effort_said}. Whether its price class is "
                 "above this session's went unread with the session's model.")
    else:
        first = (f"Runs on the `{model}` family at {effort_said}, a higher price class than this "
                 "session's model.")
    if model == FAMILY_ORDER[0]:
        first += (" On some plans and seat tiers, the order's head family can bill to usage "
                  "credits instead of the plan's included limits.")
    options: list[Option] = [
        {"label": "Dispatch at the configured level", "description": first, "answer": model}]
    cheaper = FAMILY_ORDER[_rank(on) - 1] if on is not None else None
    if cheaper is not None and _rank(cheaper) > _rank(model):
        options.append({
            "label": f"Dispatch on `{cheaper}` instead",
            "description": (f"Runs on the `{cheaper}` family at {effort_said}: still above this "
                            "session's family, and a lower price class than the configured one."),
            "answer": f"{cheaper}:{model}"})
    elif "effort" in arguments:
        options.append({
            "label": "Dispatch on the session's own family",
            "description": (f"Runs on this session's model at {effort_said}, with no model "
                            "argument and so no higher price class."),
            "answer": f"{GO_SESSION}:{model}"})
    last: Option
    if role:
        last = {"label": "Compose in this session at its own level",
                "description": ("Nothing is dispatched. The reply carries `ran_at_session` and "
                                "says the person chose it."),
                "answer": f"{GO_NONE}:{model}"}
    else:
        last = {"label": "Dispatch at the session's own level",
                "description": ("The dispatch carries no model and no effort argument, so it runs "
                                "at this session's model and effort."),
                "answer": f"{GO_NONE}:{model}"}
    options.append(last)
    return {"text": text, "options": options, "on_no_answer": last["answer"], "pricing": PRICING}


def gate(planned: Dispatch, session_model: Optional[str], go: Optional[Go],
         role: bool) -> tuple[Dispatch, bool]:
    """§ 57's go, applied to a planned dispatch: whether it asks, and what a go leaves of it.

    Returns the dispatch and whether a go covered it. A dispatch naming no family above the
    session's is returned unasked. One that does, with no go covering it, carries the question and
    no argument, so nothing passed from it can dispatch. One a go covers is held to what the go
    allows and asks nothing.
    """
    arguments = planned["arguments"]
    model = arguments.get("model")
    if model is None or not above_session(model, session_model):
        if "effort" in arguments:
            planned["report"].append(
                f"The dispatch carries effort `{arguments['effort']}` and names no family above "
                "the session's, so nothing is asked (§ 57).")
        return planned, False
    if go is None or not covers(go, model):
        planned["question"] = _question(planned["level"], model, session_model, arguments, role)
        planned["arguments"] = {}
        planned["report"].append(
            f"The dispatch would name the `{model}` family, above the session's, and no go given "
            "in this session covers it: nothing is dispatched until the person answers "
            "`question`, and the option's `answer` is handed back with `--answer` (§ 57).")
        return planned, False
    if go.allowed == GO_NONE:
        planned["arguments"] = {}
    elif go.allowed == GO_SESSION:
        arguments.pop("model")
    else:
        if _rank(go.allowed) > _rank(model):
            arguments["model"] = go.allowed
        if not above_session(arguments["model"], session_model):
            arguments.pop("model")
    planned["report"].append(
        f"The go given in this session (`{_token(go)}`) covers this dispatch, so nothing is asked "
        "again; it is held to what that go allows (§ 57).")
    return planned, True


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


def agent_origin(name: str) -> str:
    """Where an agent's default half came from, as `for` names it."""
    return f"§ 57's default row for the agent `{name}`"


def configured(config: reader.Config, subject: str, name: str,
               part: Optional[str] = None) -> Level:
    """§ 57's first table and a project's entries, resolved for one role or agent, or one part.

    ⛔ A name that is no role's key and no shipped agent is refused, never answered `inherit`:
    a level read for nothing reads exactly like a level nobody raised. So is a part the role does
    not have. A part reads the role's level, and an entry naming the part overrides it half by
    half; an entry naming a part never moves the role as a whole.
    """
    if not known(config, subject, name):
        names = reader.shipped_agents() if subject == "agent" else reader.role_keys(config.data)
        raise reader.ConfigError(
            f"--{subject}", f"{name!r} is not one of {', '.join(names)} ({CITATION}).")
    parts = reader.LEVEL_PARTS.get(name, ()) if subject == "role" else ()
    if part is not None and part not in parts:
        raise reader.ConfigError(
            f"--{reader.LEVEL_PART}",
            f"{part!r} is no part of the {subject} {name!r}, which has "
            f"{', '.join(parts) or 'none'} ({CITATION}).")
    composing = subject == "role" and name in COMPOSING_ROLES
    if composing:
        # Both carry a marked default, and the reader refuses either written with no value.
        model = reader.as_text(config.get(reader.LEVELS_COMPOSING_MODEL))
        effort = reader.as_text(config.get(reader.LEVELS_COMPOSING_EFFORT))
        origin = "`levels.composing`"
    elif subject == "agent" and name in AGENT_DEFAULTS:
        model, effort = AGENT_DEFAULTS[name]
        origin = agent_origin(name)
    else:
        model, effort = INHERIT, INHERIT
        origin = "the default for a role or agent that composes nothing"
    level: Level = {"subject": subject, "name": name, "model": model, "effort": effort,
                    "model_from": origin, "effort_from": origin}
    entries = list(enumerate(reader.as_blocks(config.get(reader.LEVELS_STATED))))
    lowers: list[str] = []
    # The role's own entry first, then the part's, so the part's halves win whatever the order.
    for wanted in (None, part) if part is not None else (None,):
        for index, entry in entries:
            if reader.as_text(entry.get(subject)) != name:
                continue
            if (reader.as_text(entry.get(reader.LEVEL_PART)) or None) != wanted:
                continue
            where = f"`{reader.LEVELS_STATED}[{index}]`"
            if entry.get("model") is not None:
                level["model"], level["model_from"] = reader.as_text(entry.get("model")), where
            if entry.get("effort") is not None:
                level["effort"], level["effort_from"] = reader.as_text(entry.get("effort")), where
            if entry.get(reader.LEVEL_FIXED) is True:
                level["fixed"] = True
            if wanted is not None:
                lowers += [half for half in reader.LEVEL_HALVES if entry.get(half) is not None]
    if part is not None:
        level["part"], level["lowers"] = part, lowers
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


def check(level: Level, ran: Ran, environment: Mapping[str, str],
          go: Optional[Go] = None) -> Check:
    """One role's level read against the session, by § 57's exit table.

    Where the session falls short of a half and a dispatch can carry that half, the role composes
    in an agent dispatched with `dispatch`'s arguments; where no dispatch can carry a half it
    falls short of, the role goes on at the session's level and the report says why. ⛔ A shortfall
    asks the person only where the dispatch would name a family above the session's and no go
    covers it (`gate`), and never asks them to change the session. `ran_at` is the level the
    composing work runs at, read off the dispatch's arguments where one is made and off the
    session otherwise; `ran_at_session` is the session's, which a role reports where the harness
    would not make the dispatch.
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
    # ⛔ The one exception to "a dispatch never lowers" (§ 57): a half an entry states for a part
    # of the role is carried where the session is above it, so a project's stated lower level
    # for implement's edits is dispatched on rather than read and dropped.
    lowered = [half for half, state in (("model", model), ("effort", effort))
               if state == ABOVE and half in level.get("lowers", [])]
    short = [half for half, state in (("model", model), ("effort", effort))
             if state == IS_BELOW or (half == "model" and state == DIFFERS) or half in lowered]
    made: Optional[Dispatch] = None
    question: Optional[Question] = None
    composed_line = session_line
    if short:
        planned = _arguments(level, ran["model"], environment)
        # ⛔ A dispatch made to raise one half never lowers the other, and never names a model
        # over a session whose model nobody read: that session may be of a family the order does
        # not hold, which § 57 never dispatches away from. Such a half carries no argument, so the
        # agent inherits it, and the report says which.
        # A part dispatched at its stated level carries every half the part's entry states, a
        # half the session happens to hold included, so the agent runs at the stated level and
        # not at whatever the session moves to. A model nobody read is still never named.
        stated_part = [half for half, state in (("model", model), ("effort", effort))
                       if lowered and half in level.get("lowers", [])
                       and not (half == "model" and state == NOT_READ)]
        for half, state in (("model", model), ("effort", effort)):
            if half in stated_part:
                if half in lowered and half in planned["arguments"]:
                    planned["report"].append(
                        f"`{half}` argument `{planned['arguments'][half]}`: the session's {half} "
                        f"is above it, and the {level.get('part')} part of `{level['name']}` is "
                        "stated at it, the one lowering a role's check dispatches (§ 57).")
            elif half in planned["arguments"] and state in (ABOVE, NOT_READ):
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
        planned, covered = gate(planned, ran["model"], go, role=True)
        question = planned["question"]
        arguments = planned["arguments"]
        carried = [half for half in short if half in arguments]
        if question is not None:
            report.append("The role puts `question` to the person through the harness's question "
                          "tool before anything is dispatched, and composes in this session where "
                          "no answer comes (§ 57).")
        elif covered and not carried:
            report.append("The go given in this session leaves no half to dispatch for, so the "
                          "role composes in this session at its own level and its reply carries "
                          "`ran_at_session` (§ 57).")
        elif carried:
            made = planned
            from_dispatch = "the dispatch's arguments"
            composed_line = _ran_line(
                arguments.get("model", ran["model"]),
                from_dispatch if "model" in arguments else ran["model_from"],
                arguments.get("effort", ran["effort"]),
                from_dispatch if "effort" in arguments else ran["effort_from"])
            if lowered:
                report.append(f"The {level.get('part')} part of `{level['name']}` runs in an "
                              "agent dispatched with the arguments under `dispatch`, at the lower "
                              "level the project states for it. The session keeps every "
                              "question, the ledger's and the critics' dispatches, and every "
                              "write to the tracker or the host (§ 57).")
            else:
                report.append(f"The role composes in an agent dispatched with the arguments "
                              f"under `dispatch`, which carry the {' and the '.join(carried)} "
                              "the session falls short of. The session keeps whatever is put to "
                              "the person and every write (§ 57).")
        else:
            report.append(f"No dispatch can carry the {' or the '.join(short)} the session falls "
                          "short of, so the role goes on at the level the session is on and "
                          "nothing is asked (§ 57).")
        report.extend(planned["unapplied"])
        report.extend(planned["report"])
    exit_code = (ASKS if question is not None else DISPATCHES if made
                 else UNREAD if NOT_READ in (model, effort) else HOLDS)
    return {"exit": exit_code, "level": level, "ran": ran, "model": model, "effort": effort,
            "ran_at": composed_line, "ran_at_session": session_line, "dispatch": made,
            "question": question, "report": report}


def dispatch(level: Level, session_model: Optional[str], environment: Mapping[str, str],
             go: Optional[Go] = None, raise_from: Optional[str] = None,
             radius: Optional[str] = None) -> Dispatch:
    """The arguments a dispatch of one agent or leg carries, what it cannot carry, and the
    question put first where it would name a family above the session's (§ 57).

    `raise_from` is the effort the last round ran at, where the dispatch is a deeper round's: its
    effort is raised one step, and the raise touches no other argument."""
    level, note = (level, None) if radius is None else moved(level, radius)
    planned = _arguments(level, session_model, environment)
    if note is not None:
        planned["report"].append(note)
    if raise_from is not None:
        planned = raise_effort(planned, raise_from, environment)
    return gate(planned, session_model, go, role=False)[0]


def raise_effort(planned: Dispatch, ran: str, environment: Mapping[str, str]) -> Dispatch:
    """The planned dispatch with its effort one step above `ran`, `max` at most (§ 47 → A deeper
    round). ⛔ The raise names no model: a model argument is the level's alone, so a family above
    the session's is still asked about by the gate, and an effort raise alone asks nothing."""
    if ran not in EFFORTS:
        raise ValueError(f"`{ran}` is none of {', '.join(EFFORTS)}, so no step above it can be "
                         f"read ({CITATION}).")
    step = EFFORTS[min(EFFORTS.index(ran) + 1, len(EFFORTS) - 1)]
    configured_effort = planned["level"]["effort"]
    if configured_effort in EFFORTS and EFFORTS.index(configured_effort) > EFFORTS.index(step):
        step = configured_effort  # ⛔ a raise never lowers the level's own effort (§ 57)
    arguments = dict(planned["arguments"])
    unapplied = list(planned["unapplied"])
    report = [line for line in planned["report"] if "carries no model and no effort" not in line]
    if environment.get(EFFORT_OVERRIDE, "").strip():
        arguments.pop("effort", None)
        unapplied.append(f"effort `{step}` (the deeper round's raise): `{EFFORT_OVERRIDE}` is set "
                         "in this shell, and the harness lets it override a dispatch's effort.")
    else:
        arguments["effort"] = step
        report.append(f"The effort is raised one step above `{ran}`, the level the last round ran "
                      f"at, to `{step}`" + (", the top of the order" if step == ran else "")
                      + " (schema.md § 47 → A deeper round).")
    return {"level": planned["level"], "arguments": arguments, "unapplied": unapplied,
            "report": report, "question": planned["question"]}


def _arguments(level: Level, session_model: Optional[str],
               environment: Mapping[str, str]) -> Dispatch:
    """The arguments the level asks a dispatch for, before § 57's go is applied to them."""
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
    return {"level": level, "arguments": arguments, "unapplied": unapplied, "report": report,
            "question": None}


class Signals(TypedDict):
    files: list[str]
    guarded: list[str]
    irreversible: list[str]
    dependents: dict[str, int]
    unread: list[str]


class Thresholds(NamedTuple):
    small: int
    large: int


class Reading(TypedDict):
    at: str
    radius: str
    because: list[str]
    files: list[str]
    unread: list[str]
    head: str


Runner = Callable[[Sequence[str]], Optional[tuple[int, str]]]


def radius_of(signals: Signals, thresholds: Thresholds) -> tuple[str, list[str]]:
    because = [f"`{path}` matches `{key}`" for key, paths in (
        ("guarded", signals["guarded"]), ("irreversible", signals["irreversible"]))
        for path in paths]
    because += [f"{count} files name `{path}`" for path, count in signals["dependents"].items()
                if count >= thresholds.large]
    if because:
        return "large", because
    most = max(signals["dependents"].values(), default=0)
    if not signals["unread"] and signals["files"] and most <= thresholds.small:
        return "small", [f"no path matched, and no touched file is named by more than {most}"]
    if most > thresholds.small:
        return "medium", [f"{count} files name `{path}`"
                          for path, count in signals["dependents"].items()
                          if count > thresholds.small]
    return "medium", ["a signal was not read, so the change is not taken for a small one"]


def moved(level: Level, radius: str) -> tuple[Level, Optional[str]]:
    name, effort = level["name"], level["effort"]
    step = {"small": -1, "large": 1}.get(radius, 0) if name == "planner" else (
        1 if radius == "large" else 0)
    if level["subject"] != "agent" or name not in reader.RADIUS_AGENTS or step == 0:
        return level, None
    kept = f"The {name}'s effort stays at `{effort}` for a {radius} radius: "
    if level.get("fixed"):
        return level, kept + "its entry states `fixed: true` (§ 57)."
    if effort not in EFFORTS:
        return level, kept + "it has no step in the order of efforts (§ 57)."
    place = EFFORTS.index(effort) + step
    if not 0 <= place < len(EFFORTS):
        return level, kept + "it is at that end of the order already (§ 57)."
    changed = level.copy()
    changed["effort"] = EFFORTS[place]
    changed["effort_from"] = f"{level['effort_from']}, moved one step for a {radius} radius"
    return changed, (f"The {name}'s effort moves from `{effort}` to `{EFFORTS[place]}` for a "
                     f"{radius} radius (§ 57).")


def critic_count(critics: int, radius: str, fixed: bool) -> int:
    return max(critics, 2) if radius == "large" and not fixed else critics


def git_runner(root: str) -> Runner:
    def run(words: Sequence[str]) -> Optional[tuple[int, str]]:
        try:
            ran = subprocess.run(["git", "-C", root, *words], capture_output=True, text=True,
                                 errors="replace", timeout=GIT_SECONDS, check=False)
        except (OSError, subprocess.SubprocessError):
            return None
        return ran.returncode, ran.stdout

    return run


def _listed(run: Runner, words: Sequence[str]) -> Optional[list[str]]:
    ran = run(words)
    if ran is None or ran[0] != 0:
        return None
    return [one for one in ran[1].split("\0") if one]


def _tracked(run: Runner, revision: str) -> Optional[list[str]]:
    return _listed(run, ["ls-tree", "-r", "-z", "--name-only", "--full-tree", revision])


def _escaped(name: str) -> str:
    return re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", name)


def _bounded(name: str) -> str:
    return f"(^|[^A-Za-z0-9_.-]){_escaped(name)}($|[^A-Za-z0-9_-])"


def _python_import(module: str) -> list[str]:
    gap, word = "[[:space:]]", "[A-Za-z0-9_]"
    renamed = f"({gap}+as{gap}+{word}+)?"
    return [f"^{gap}*(from|import){gap}(.*[^A-Za-z0-9_])?{module}($|[^A-Za-z0-9_])",
            f"^{gap}*({word}+{renamed}{gap}*,{gap}*)*{module}{renamed}{gap}*([,)#].*)?$"]


def _names(path: str, tracked: Sequence[str]) -> tuple[list[str], Optional[str]]:
    base = os.path.basename(path)
    stem, extension = os.path.splitext(base)
    extension = extension.lower()
    language = NAMED_BY_IMPORT.get(extension)
    others = [one for one in tracked if one != path]
    patterns = [_bounded(path)]
    if any(os.path.basename(one) == base for one in others):
        narrower = "/".join(path.split("/")[-2:])
        if "/" in path and not any(
                one == narrower or one.endswith("/" + narrower) for one in others):
            patterns.append(_bounded(narrower))
        return patterns, f"all that depends on `{path}`: another file carries the same name"
    patterns.append(_bounded(base))
    if language is None and extension not in NAMED_BY_FILE:
        return patterns, (f"all that depends on `{path}`: nothing here reads that for its kind "
                          "of file")
    if language == "python":
        patterns += _python_import(_escaped(stem))
    elif language == "script":
        patterns.append(f"['\"]([^'\"]*/)?{_escaped(stem)}([.][cm]?[jt]sx?)?['\"]")
    if language is not None and stem in ENTRY_STEMS:
        return patterns, (f"all that depends on `{path}`: a package's entry file is imported by "
                          "its directory")
    return patterns, None


def dependents(run: Runner, path: str, revision: str, tracked: Sequence[str],
               uncounted: Sequence[re.Pattern[str]]) -> tuple[Optional[int], Optional[str]]:
    patterns, unread = _names(path, tracked)
    words = ["grep", "-l", "-z", "-I", "-E", "--full-name"]
    for pattern in patterns:
        words += ["-e", pattern]
    ran = run([*words, revision, "--", ":/"])
    if ran is None or ran[0] not in (0, 1):
        return None, f"what depends on `{path}`: the search failed or ran out of time"
    found = {one.removeprefix(f"{revision}:") for one in ran[1].split("\0") if one} - {path}
    return (sum(not any(glob.fullmatch(one) for glob in uncounted) for one in found), unread)


ADDRESS = re.compile(r"\w+://\S+")
FILE_WORD = re.compile(r"[\w@.-]+(?:/[\w@.-]+)*")
PLAN_FILES = re.compile(r"\bFiles?:(.*?)(?=\bCheck:|$)", re.M)


def _once(words: Iterable[str]) -> list[str]:
    out: list[str] = []
    for word in words:
        if word not in out:
            out.append(word)
    return out


def named_files(text: str, tracked: Sequence[str],
                planned: bool) -> tuple[list[str], list[str]]:
    held = set(tracked)
    files: list[str] = []
    unread: list[str] = []
    words: list[str] = FILE_WORD.findall(ADDRESS.sub(" ", text))
    for word in _once(words):
        name = word.rstrip(".").removeprefix("./")
        extension = os.path.splitext(name)[1].lower()
        if not extension and name not in held and not (planned and "/" in name):
            continue
        ending = [name] if name in held else [one for one in tracked if one.endswith("/" + name)]
        if len(ending) == 1:
            files.append(ending[0])
        elif ending:
            unread.append(f"which file `{name}` means: {len(ending)} tracked files carry it")
        elif planned or "/" in name:
            files.append(name)
        elif extension in NAMED_BY_FILE or extension in NAMED_BY_IMPORT:
            unread.append(f"whether `{name}` is a file to add: no tracked file carries it")
    return _once(files), unread


def _changed(run: Runner, base: str, head: str) -> Optional[tuple[list[str], list[str]]]:
    words = _listed(run, ["diff", "--name-status", "-z", "-M", f"{base}...{head}"])
    if words is None:
        return None
    present: list[str] = []
    gone: list[str] = []
    rest = iter(words)
    for status in rest:
        first = next(rest, "")
        if status[:1] in ("R", "C"):
            if status[:1] == "R":
                gone.append(first)
            first = next(rest, "")
        (gone if status[:1] == "D" else present).append(first)
    return present, gone


def signals_of(run: Runner, config: reader.Config, present: Sequence[str], gone: Sequence[str],
               head: str, base: Optional[str], unread: Sequence[str]) -> Signals:
    import merge_policy  # noqa: PLC0415

    def globs(key: str) -> list[re.Pattern[str]]:
        return [merge_policy.glob(one) for one in reader.as_texts(config.get(key))]

    files = [*present, *gone]
    out: Signals = {"files": files, "guarded": [], "irreversible": [], "dependents": {},
                    "unread": list(unread)}
    out["guarded"] = [path for path in files
                      if any(one.fullmatch(path) for one in globs(reader.RADIUS_GUARDED))]
    out["irreversible"] = [path for path in files if any(
        one.fullmatch(path) for one in globs(reader.RADIUS_IRREVERSIBLE))]
    if not files:
        out["unread"].append("the files the change touches: none was named")
    uncounted = globs(reader.RADIUS_UNCOUNTED)
    for revision, paths in ((head, present), (base, gone)):
        if not paths or revision is None:
            continue
        tracked = _tracked(run, revision)
        if tracked is None:
            out["unread"].append("what depends on the touched files: git did not list the tree")
            continue
        for path in paths:
            if any(glob.fullmatch(path) for glob in uncounted):
                out["dependents"][path] = 0
                continue
            count, missing = dependents(run, path, revision, tracked, uncounted)
            if missing is not None:
                out["unread"].append(missing)
            if count is not None:
                out["dependents"][path] = count
    return out


def read_at(run: Runner, config: reader.Config, point: str, text: str, base: str,
            head: str) -> Signals:
    if point == "diff":
        changed = _changed(run, base, head)
        fork = _listed(run, ["merge-base", base, head])
        if changed is None or fork is None:
            return signals_of(run, config, [], [], head, None,
                              [f"the paths between `{base}` and `{head}`: git did not answer"])
        return signals_of(run, config, *changed, head, fork[0].strip(), [])
    tracked = _tracked(run, head)
    if tracked is None:
        return signals_of(run, config, [], [], head, None,
                          ["the files the text names: git did not list the tree"])
    if point == "plan":
        stated: list[str] = PLAN_FILES.findall(text)
        text = "\n".join(stated) or text
        files, unread = named_files(text, tracked, bool(stated))
    else:
        files, unread = named_files(text, tracked, False)
    return signals_of(run, config, files, [], head, None, unread)


def _whole_number(value: reader.Value, otherwise: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else otherwise


def thresholds_of(config: reader.Config) -> Thresholds:
    return Thresholds(_whole_number(config.get(reader.RADIUS_SMALL), 0),
                      _whole_number(config.get(reader.RADIUS_LARGE), 1))


def kept_readings(directory: str) -> list[Reading]:
    try:
        with open(os.path.join(directory, RADIUS_FILE), encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as error:
        raise ValueError(f"the readings kept for the item could not be read: {error}") from error
    out: list[Reading] = []
    for one in reader.as_blocks(reader.as_block(reader.as_value(loaded)).get("readings")):
        radius, at = reader.as_text(one.get("radius")), reader.as_text(one.get("at"))
        if radius not in RADII or at not in POINTS:
            raise ValueError(f"the readings kept for the item hold {radius!r} at {at!r}, which "
                             f"is no reading ({CITATION}).")
        out.append({"at": at, "radius": radius, "because": reader.as_texts(one.get("because")),
                    "files": reader.as_texts(one.get("files")),
                    "unread": reader.as_texts(one.get("unread")),
                    "head": reader.as_text(one.get("head"))})
    return out


def keep_reading(directory: str, reading: Reading) -> list[Reading]:
    readings = [*kept_readings(directory), reading]
    os.makedirs(directory, exist_ok=True)
    document: dict[str, object] = {"readings": readings}
    handle, temporary = tempfile.mkstemp(dir=directory)
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(document, out, indent=2, ensure_ascii=False)
    os.replace(temporary, os.path.join(directory, RADIUS_FILE))
    return readings


def _radius_rank(reading: Reading) -> int:
    return RADII.index(reading["radius"])


def standing(readings: Sequence[Reading]) -> Reading:
    return max(reversed(readings), key=_radius_rank)


class Shown(TypedDict):
    radius: str
    critics: int
    raised: bool
    standing: Reading
    latest: Reading
    line: str


def shown(config: reader.Config, readings: Sequence[Reading]) -> Shown:
    held, latest = standing(readings), readings[-1]
    raised = len(readings) > 1 and (
        _radius_rank(held) > _radius_rank(standing(readings[:-1])))
    critic = configured(config, "agent", "critic")
    count = critic_count(_whole_number(config.get(reader.CRITICS_KEY), 1), held["radius"],
                         critic.get("fixed", False))
    said = [f"Radius: {held['radius']}, read at the {held['at']} from {len(held['files'])} "
            f"file(s): {'; '.join(held['because'])}."]
    others = _once(f"{one['radius']} at the {one['at']}" for one in readings
                   if (one["radius"], one["at"]) != (held["radius"], held["at"]))
    if others:
        said.append(f"It was also read {', '.join(others)}.")
    missing = _once(line for one in (held, latest) for line in one["unread"])
    if missing:
        said.append(f"Not read: {'; '.join(missing)}.")
    planned_at = max((place for place, one in enumerate(readings, 1) if one["at"] == "item"),
                     default=0)
    planner = configured(config, "agent", "planner")
    for level, radius in ((planner, standing(readings[:planned_at])["radius"]
                           if planned_at else None),
                          (critic, held["radius"])):
        asked, note = (level, None) if radius is None else moved(level, radius)
        said.append(f"The {level['name']} is asked for at {asked['model']}, {asked['effort']} "
                    f"effort{', as configured' if note is None else ''}."
                    + (f" {note}" if note is not None else ""))
    said.append(f"Critics on the diff: {count}.")
    return {"radius": held["radius"], "critics": count, "raised": raised, "standing": held,
            "latest": latest, "line": " ".join(said)}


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
GoChecker = Callable[[Level, Ran, Optional[Go]], Check]
Dispatcher = Callable[[Level, Optional[str], Mapping[str, str]], Dispatch]
GoDispatcher = Callable[[Level, Optional[str], Optional[Go]], Dispatch]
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
    """A project stating nothing: the composing role at opus and high, each shipped agent at its
    row, and every other role at inherit."""
    bare = _example()
    filing = reads(bare, "role", "file")
    other = reads(bare, "role", "implement")
    return (
        (filing["model"], filing["effort"]) == ("opus", "high")
        and "composing" in filing["model_from"] and "composing" in filing["effort_from"]
        and (other["model"], other["effort"]) == (INHERIT, INHERIT)
        and _holds_bare_rows(reads, bare)
    )


def _holds_bare_rows(reads: Configured, bare: reader.Config) -> bool:
    """Every shipped agent, on a configuration stating nothing for it, at its row and naming it."""
    if sorted(AGENT_DEFAULTS) != reader.shipped_agents():
        return False
    for name, row in AGENT_DEFAULTS.items():
        got = reads(bare, "agent", name)
        if ((got["model"], got["effort"]) != row
                or got["model_from"] != agent_origin(name)
                or got["effort_from"] != agent_origin(name)):
            return False
    return True


AgentDispatcher = Callable[[Level, Optional[str]], Dispatch]


def _holds_agent_rows(reads: Configured, dispatches: AgentDispatcher) -> bool:
    """§ 57's agent rows: (a) each read with its source on a bare configuration; (b) the
    researcher's lowering dispatched from an Opus session, unasked; (c) the critic's raise over a
    Sonnet session asked first; (d) an entry overriding one half leaves the other at the row."""
    bare = _example()
    lowered = dispatches(reads(bare, "agent", "researcher"), LOWER)
    raised = dispatches(reads(bare, "agent", "critic"), SONNET)
    one_half = reads(_example({"stated": [{"agent": "critic", "effort": "high"}]}),
                     "agent", "critic")
    return (
        _holds_bare_rows(reads, bare)
        and lowered["arguments"] == {"model": "sonnet", "effort": "medium"}
        and lowered["question"] is None
        and raised["arguments"] == {} and raised["question"] is not None
        and (one_half["model"], one_half["effort"]) == ("opus", "high")
        and one_half["model_from"] == agent_origin("critic")
        and "stated[0]" in one_half["effort_from"]
    )


# The one half an example states away from its row on purpose, to show an entry overriding a row:
# (example file, agent, half) to the value it states. Every other agent half an example writes out
# is the row, so a row changed here and not there is caught rather than left as stale prose.
EXAMPLE_DEPARTURES: dict[tuple[str, str, str], str] = {
    ("github-issues.yaml", "critic", "effort"): "high",
}


def example_entries() -> dict[str, list[reader.Block]]:
    """Every example configuration's `levels.stated` entries, read raw, by file name."""
    import yaml

    read: dict[str, list[reader.Block]] = {}
    for name in sorted(os.listdir(EXAMPLES)):
        if not name.endswith(".yaml"):
            continue
        with open(os.path.join(EXAMPLES, name), encoding="utf-8") as handle:
            loaded: object = yaml.safe_load(handle)
        levels_block = reader.as_block(reader.as_block(reader.as_value(loaded)).get(
            reader.LEVELS_KEY))
        read[name] = reader.as_blocks(levels_block.get("stated"))
    return read


def _holds_example_rows(examples: Mapping[str, list[reader.Block]]) -> bool:
    """Each example writes every shipped agent out at its row, both halves, but a departure
    `EXAMPLE_DEPARTURES` names."""
    for name, entries in examples.items():
        agents = {reader.as_text(one.get("agent")): one for one in entries
                  if one.get("agent") is not None}
        if sorted(agents) != sorted(AGENT_DEFAULTS):
            return False
        for agent, (model, effort) in AGENT_DEFAULTS.items():
            for half, row in (("model", model), ("effort", effort)):
                wanted = EXAMPLE_DEPARTURES.get((name, agent, half), row)
                if agents[agent].get(half) != wanted:
                    return False
    return True


SURFACE_PART = os.path.join(HERE, "..", "config", "schema",
                            "60-s57-the-model-and-the-reasoning-effort-a.md")
SURFACE_ROW = re.compile(r"^\| the agent `([\w-]+)` \| `(\w+)` and `(\w+)` \|")


def surface_rows(text: str) -> dict[str, tuple[str, str]]:
    """§ 57's agent rows as its defaults table states them."""
    rows: dict[str, tuple[str, str]] = {}
    for line in text.splitlines():
        found = SURFACE_ROW.match(line)
        if found:
            rows[found.group(1)] = (found.group(2), found.group(3))
    return rows


def _holds_surface_rows(rows: Mapping[str, tuple[str, str]]) -> bool:
    """The rows this carrier reads are the rows the surface states, every shipped agent one."""
    with open(SURFACE_PART, encoding="utf-8") as handle:
        stated = surface_rows(handle.read())
    return stated == dict(rows) and sorted(stated) == reader.shipped_agents()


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


def _asks_nothing(got: object) -> bool:
    """No question in what `check` or `dispatch` prints (§ 57), on a path naming no higher
    family."""
    printed = json.dumps(got, ensure_ascii=False)
    return "?" not in printed and _no_question(printed)


def _no_question(printed: str) -> bool:
    """Whether a printed `check` or `dispatch` carries no question at its own top level, read off
    the key rather than off text a nested block can also print."""
    loaded: object = json.loads(printed)
    return reader.as_block(reader.as_value(loaded)).get("question") is None


SONNET = "a-sonnet-model-9"
# The go the person gives to the question a dispatch on the order's head is put under.
HEAD_GO = Go(FAMILY_ORDER[0], FAMILY_ORDER[0])


def _holds_check(checker: Checker) -> bool:
    """A role above the session dispatches with `dispatch`'s own arguments once a go covers a
    higher family, asks first where none does, dispatches nothing at or below it, never
    dispatches away from an unranked family, and asks nothing where no higher family is named."""
    default = _level(STRONGEST, "xhigh")
    composing = _level("opus", "high")
    cases = {
        "held": (default, _ran(TOP, "xhigh")),
        "over": (default, _ran(TOP, "max")),
        "low_model": (default, _ran(LOWER, "xhigh")),
        "low_both": (default, _ran(LOWER, "medium")),
        "low_effort": (default, _ran(TOP, "medium")),
        "low_max": (_level(INHERIT, EFFORTS[-1]), _ran(TOP, "xhigh")),
        "low_named": (_level("opus", "high"), _ran(SONNET, "low")),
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
    higher = ("low_model", "low_both", "low_named", "default_low_model")
    got = {name: checker(level, ran, {}) for name, (level, ran) in cases.items()}
    if not all(_asks_nothing(one) for name, one in got.items() if name not in higher):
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

    def asks(name: str) -> bool:
        one = got[name]
        return (one["exit"] == ASKS and one["dispatch"] is None and one["question"] is not None
                and one["ran_at"] == one["ran_at_session"])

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
        all(dispatches(name) for name in ("low_effort", "low_max", "unknown_low",
                                          "default_low_effort", "default_head_low",
                                          "default_unknown_low"))
        and all(asks(name) for name in higher)
        and "model" not in arguments_of("unknown_low")
        and arguments_of("default_low_effort") == {"effort": "high"}
        and arguments_of("default_head_low") == {"effort": "high"}
        and arguments_of("default_unknown_low") == {"effort": "high"}
        and all(stays(name) for name in ("held", "over", "lower_level", "unknown",
                                         "default_held", "default_above", "default_unknown"))
        and got["unknown"]["model"] == UNRANKED and got["default_unknown"]["model"] == UNRANKED
        and any("does not hold" in line for line in got["default_unknown"]["report"])
    )


def _question_text(question: Optional[Question]) -> str:
    if question is None:
        return ""
    return " ".join([question["text"], *(f"{option['label']} {option['description']}"
                                          for option in question["options"])])


def _holds_go(checker: GoChecker, dispatcher: GoDispatcher) -> bool:
    """(a) a dispatch on a higher family asks first where no go covers it; (d) one a go covers is
    not asked again, and is held to what the go allows; (e) a go asked about a lower family never
    covers a higher one."""
    default = _level(STRONGEST, "xhigh")
    critic = _level("opus", "high", "agent", "critic")
    leg = _level("opus", INHERIT, "role", "implement")
    # (a)
    for one in (checker(default, _ran(LOWER, "xhigh"), None),
                checker(_level("opus", "high"), _ran(SONNET, "high"), None)):
        if one["exit"] != ASKS or one["question"] is None or one["dispatch"] is not None:
            return False
    for made in (dispatcher(critic, SONNET, None), dispatcher(leg, SONNET, None),
                 dispatcher(default, LOWER, None), dispatcher(critic, None, None)):
        if made["question"] is None or made["arguments"]:
            return False
    unread = dispatcher(critic, None, None)
    if "went unread" not in _question_text(unread["question"]):
        return False
    # (d): the go answers each option, and a later call inside it asks nothing.
    given = checker(default, _ran(LOWER, "medium"), HEAD_GO)
    again = dispatcher(default, LOWER, HEAD_GO)
    lower_one = dispatcher(critic, SONNET, Go("opus", "opus"))
    under_head = dispatcher(critic, SONNET, HEAD_GO)
    cheaper = checker(default, _ran(SONNET, "medium"), Go("opus", FAMILY_ORDER[0]))
    own_family = dispatcher(default, LOWER, Go(GO_SESSION, FAMILY_ORDER[0]))
    declined = checker(default, _ran(LOWER, "xhigh"), Go(GO_NONE, FAMILY_ORDER[0]))
    declined_agent = dispatcher(default, LOWER, Go(GO_NONE, FAMILY_ORDER[0]))
    if not (given["exit"] == DISPATCHES and given["question"] is None
            and given["dispatch"] is not None
            and given["dispatch"]["arguments"] == {"model": FAMILY_ORDER[0], "effort": "xhigh"}
            and again["question"] is None
            and again["arguments"] == {"model": FAMILY_ORDER[0], "effort": "xhigh"}
            and lower_one["question"] is None
            and lower_one["arguments"] == {"model": "opus", "effort": "high"}
            and under_head["question"] is None
            and under_head["arguments"] == {"model": "opus", "effort": "high"}
            and cheaper["exit"] == DISPATCHES and cheaper["dispatch"] is not None
            and cheaper["dispatch"]["arguments"] == {"model": "opus", "effort": "xhigh"}
            and own_family["question"] is None and own_family["arguments"] == {"effort": "xhigh"}
            and declined["exit"] == HOLDS and declined["dispatch"] is None
            and declined["question"] is None
            and declined["ran_at"] == declined["ran_at_session"]
            and declined_agent["question"] is None and declined_agent["arguments"] == {}):
        return False
    # Answered, the dispatch carries only the halves the session falls short of.
    head_only = checker(default, _ran(LOWER, "xhigh"), HEAD_GO)
    opus_only = checker(_level("opus", "high"), _ran(SONNET, "high"), Go("opus", "opus"))
    if not (head_only["dispatch"] is not None
            and head_only["dispatch"]["arguments"] == {"model": FAMILY_ORDER[0]}
            and opus_only["dispatch"] is not None
            and opus_only["dispatch"]["arguments"] == {"model": "opus"}):
        return False
    # (e)
    for one in (checker(default, _ran(SONNET, "xhigh"), Go("opus", "opus")),
                checker(default, _ran(SONNET, "xhigh"), Go(GO_NONE, "opus"))):
        if one["exit"] != ASKS or one["question"] is None:
            return False
    return dispatcher(default, SONNET, Go("opus", "opus"))["question"] is not None


def _holds_unasked(checker: GoChecker, dispatcher: GoDispatcher) -> bool:
    """(b) nothing is asked where no higher family is named: the level held, the session above it,
    `inherit`, an unranked session, a stated agent family at or below the session's, an
    effort-only raise, and a session model nobody read under `check`."""
    checks = (
        checker(_level(STRONGEST, "xhigh"), _ran(TOP, "xhigh"), None),
        checker(_level("sonnet", "low"), _ran(TOP, "xhigh"), None),
        checker(_level(INHERIT, INHERIT), _ran(SONNET, "low"), None),
        checker(_level(STRONGEST, "xhigh"), _ran(UNKNOWN, "medium"), None),
        checker(_level(STRONGEST, "xhigh"), _ran(TOP, "medium"), None),
        checker(_level(INHERIT, "max"), _ran(SONNET, "low"), None),
        checker(_level(STRONGEST, "xhigh"), _ran(None, "medium"), None),
    )
    dispatches = (
        dispatcher(_level(INHERIT, INHERIT, "agent", "critic"), SONNET, None),
        dispatcher(_level(INHERIT, INHERIT, "agent", "critic"), None, None),
        dispatcher(_level("opus", "high", "agent", "critic"), LOWER, None),
        dispatcher(_level("opus", "high", "agent", "critic"), TOP, None),
        dispatcher(_level("sonnet", INHERIT, "agent", "critic"), LOWER, None),
        dispatcher(_level(STRONGEST, "xhigh", "agent", "critic"), UNKNOWN, None),
        dispatcher(_level("opus", "high", "agent", "critic"), UNKNOWN, None),
        dispatcher(_level(INHERIT, "max", "agent", "critic"), SONNET, None),
    )
    effort_only = dispatches[-1]
    return (all(_asks_nothing(one) for one in (*checks, *dispatches))
            and checks[4]["exit"] == DISPATCHES and checks[5]["exit"] == DISPATCHES
            and any("effort `max`" in line for line in effort_only["report"]))


SWITCHING = ("switch", "/model", "change the session", "change this session")
PRICE_MARKS = ("$", "mtok", "per million")


def _laid_out(text: str) -> bool:
    """Each fact on a line of its own and the ask last and alone (§ 8, a question laid out in
    lines)."""
    lines = text.split("\n")
    return len(lines) >= 4 and lines[-2] == "" and lines[-1].endswith("?") and all(
        "?" not in line for line in lines[:-1])


def _holds_question(dispatcher: GoDispatcher) -> bool:
    """(c) no option asks to switch the session; (f) the question names the configured family
    and effort, carries the usage-credits line over the order's head and only there, links the
    pricing page, and carries no price figure and no model's full name."""
    head = dispatcher(_level(STRONGEST, "xhigh", "agent", "critic"), LOWER, None)["question"]
    middle = dispatcher(_level("opus", "high", "agent", "critic"), SONNET, None)["question"]
    role = check(_level(STRONGEST, "xhigh"), _ran(SONNET, "high"), {})["question"]
    # The effort the session already holds is dropped from the dispatch, never from the question.
    held_effort = check(_level("opus", "high"), _ran(SONNET, "high"), {})["question"]
    unread = dispatcher(_level("opus", "high", "agent", "critic"), None, None)["question"]
    if head is None or middle is None or role is None or held_effort is None or unread is None:
        return False
    # Over a session nobody read, no option claims to know the price class against it.
    if "higher price class than this session" in _question_text(unread):
        return False
    for question, family, effort, session in ((head, FAMILY_ORDER[0], "xhigh", LOWER),
                                              (middle, "opus", "high", SONNET),
                                              (role, FAMILY_ORDER[0], "xhigh", SONNET),
                                              (held_effort, "opus", "high", SONNET)):
        said = _question_text(question)
        lowered = said.lower()
        first = question["options"][0]
        if any(mark in lowered for mark in SWITCHING):
            return False
        if not (f"`{family}`" in first["description"] and f"`{effort}`" in first["description"]
                and first["answer"] == family and question["pricing"] == PRICING
                and PRICING in question["text"] and "?" in question["text"]
                and _laid_out(question["text"])
                and session not in said and len(question["options"]) >= 2
                and question["on_no_answer"] == question["options"][-1]["answer"]
                and question["on_no_answer"].startswith(f"{GO_NONE}:")
                and not any(mark in lowered.replace(PRICING.lower(), "")
                            for mark in PRICE_MARKS)):
            return False
        credits = "usage credits" in said
        if credits != (family == FAMILY_ORDER[0]):
            return False
        for option in question["options"]:
            parse_go(option["answer"])
    # The cheaper family the carrier names sits between the session's and the configured one.
    cheaper = [option["answer"] for option in role["options"]]
    return cheaper[1] == f"opus:{FAMILY_ORDER[0]}" and len(role["options"]) == 3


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
    head = strongest["question"]
    return (
        nothing["arguments"] == {} and nothing["unapplied"] == []
        and head is not None and head["options"][0]["answer"] == FAMILY_ORDER[0]
        and "effort `xhigh`" in head["options"][0]["description"]
        and unranked["arguments"] == {"effort": "xhigh"}
        and alias_unranked["arguments"] == {"effort": "high"}
        and any("does not hold" in line and "opus" in line
                for line in alias_unranked["unapplied"])
        # Above the session, or over one whose model went unread, the alias is asked about first,
        # and the configured option names it.
        and alias_lower["arguments"] == {} and alias_lower["question"] is not None
        and alias_lower["question"]["options"][0]["answer"] == "opus"
        and alias_unhanded["arguments"] == {} and alias_unhanded["question"] is not None
        and alias_unhanded["question"]["options"][0]["answer"] == "opus"
        and "went unread" in _question_text(alias_unhanded["question"])
        and lowering["arguments"] == {"model": "haiku", "effort": "low"}
    )


PartReader = Callable[[reader.Config, str, str, Optional[str]], Level]
EDITS = "edits"


def _holds_part_lowering(reads: PartReader, checker: Checker) -> bool:
    """§ 57's one lowering (#796): implement's edits stated at `sonnet`/`medium` over an Opus
    session dispatch at both halves, unasked; with nothing stated the edits dispatch nothing; the
    entry moves neither the role as a whole nor anything a whole-role entry states; and another
    role stated lower than the session still holds it."""
    edits_entry: reader.Block = {"role": "implement", "part": EDITS, "model": "sonnet",
                                 "effort": "medium"}
    stated = _example({"stated": [edits_entry]})
    beside = _example({"stated": [{"role": "implement", "model": "sonnet", "effort": "medium"},
                                  {"role": "file", "model": "sonnet", "effort": "medium"}]})
    session = _ran(LOWER, "xhigh")
    lowered = checker(reads(stated, "role", "implement", EDITS), session, {})
    absent = checker(reads(_example(), "role", "implement", EDITS), session, {})
    whole = checker(reads(stated, "role", "implement", None), session, {})
    whole_lower = checker(reads(beside, "role", "implement", None), session, {})
    other = checker(reads(beside, "role", "file", None), session, {})
    # A session above the model and already at the stated effort: the dispatch still carries
    # the effort, so the edits run at the stated level and not at whatever the session moves to.
    held = checker(reads(stated, "role", "implement", EDITS), _ran(LOWER, "medium"), {})
    made = lowered["dispatch"]
    held_made = held["dispatch"]
    return (
        lowered["exit"] == DISPATCHES and made is not None
        and made["arguments"] == {"model": "sonnet", "effort": "medium"}
        and lowered["question"] is None and made["question"] is None
        and held["exit"] == DISPATCHES and held_made is not None
        and held_made["arguments"] == {"model": "sonnet", "effort": "medium"}
        and all(one["exit"] == HOLDS and one["dispatch"] is None
                for one in (absent, whole, whole_lower, other))
    )


Raiser = Callable[[Level, Optional[str], str], Dispatch]


def _holds_raise(raiser: Raiser) -> bool:
    """A deeper round's raise lifts the effort one step to `max` at most, adds no model argument
    and asks nothing, and a level naming a family above the session's is still asked about."""
    plain = raiser(_level(INHERIT, INHERIT, "agent", "researcher"), LOWER, "high")
    capped = raiser(_level(INHERIT, "low", "agent", "researcher"), LOWER, "max")
    lower = raiser(_level("sonnet", "medium", "agent", "researcher"), LOWER, "medium")
    above = raiser(_level(FAMILY_ORDER[0], "medium", "agent", "researcher"), LOWER, "medium")
    kept = raiser(_level(INHERIT, "max", "agent", "researcher"), LOWER, "low")
    return (plain["arguments"] == {"effort": "xhigh"} and plain["question"] is None
            and kept["arguments"] == {"effort": "max"}
            and capped["arguments"] == {"effort": "max"} and capped["question"] is None
            and lower["arguments"] == {"model": "sonnet", "effort": "high"}
            and lower["question"] is None
            and above["arguments"] == {} and above["question"] is not None)


RadiusReader = Callable[[Signals, Thresholds], tuple[str, list[str]]]
Mover = Callable[[Level, str], tuple[Level, Optional[str]]]
Counter = Callable[[int, str, bool], int]
AT = Thresholds(5, 20)


def _signals(count: int = 0, unread: Sequence[str] = (), guarded: Sequence[str] = (),
             irreversible: Sequence[str] = (), files: Sequence[str] = ("a.py",)) -> Signals:
    return {"files": list(files), "guarded": list(guarded), "irreversible": list(irreversible),
            "dependents": {files[0]: count} if files else {}, "unread": list(unread)}


def _holds_radius(reads: RadiusReader) -> bool:
    many = tuple(f"src/{number}.py" for number in range(400))
    return (
        [reads(_signals(count), AT)[0] for count in (0, 5, 6, 19, 20)]
        == ["small", "small", "medium", "medium", "large"]
        and reads(_signals(guarded=["a.py"]), AT)[0] == "large"
        and reads(_signals(irreversible=["a.py"]), AT)[0] == "large"
        and reads(_signals(unread=["what depends on `a.go`"]), AT)[0] == "medium"
        and reads(_signals(20, unread=["what depends on `a.go`"]), AT)[0] == "large"
        and reads(_signals(files=()), AT)[0] == "medium"
        and reads(_signals(files=many), AT)[0] == "small"
        and "guarded" in reads(_signals(guarded=["a.py"]), AT)[1][0]
        and "20 files name `a.py`" in reads(_signals(20), AT)[1])


def _holds_moves(moves: Mover, counts: Counter) -> bool:
    planner = _level("opus", "high", "agent", "planner")
    critic = _level("opus", "medium", "agent", "critic")
    fixed = critic.copy()
    fixed["fixed"] = True

    def efforts(level: Level) -> list[str]:
        return [moves(level, radius)[0]["effort"] for radius in RADII]

    others = [_level("sonnet", "medium", "agent", name)
              for name in AGENT_DEFAULTS if name not in reader.RADIUS_AGENTS]
    ends = [(_level("opus", "max", "agent", "planner"), "large"),
            (_level("opus", "low", "agent", "planner"), "small"),
            (_level("opus", INHERIT, "agent", "critic"), "large"), (fixed, "large")]
    return (
        efforts(planner) == ["medium", "high", "xhigh"]
        and efforts(critic) == ["medium", "medium", "high"]
        and all(moves(level, radius)[0]["model"] == level["model"]
                for level in (planner, critic) for radius in RADII)
        and all(moves(level, radius) == (level, None) for level in others for radius in RADII)
        and all(got["effort"] == level["effort"] and note is not None and "stays" in note
                for level, radius in ends for got, note in [moves(level, radius)])
        and [counts(1, radius, False) for radius in RADII] == [1, 1, 2]
        and [counts(3, radius, False) for radius in RADII] == [3, 3, 3]
        and counts(1, "large", True) == 1)


RADIUS_ROW = re.compile(
    r"^\| `(small|medium|large)` \| (one step (?:up|down)|as configured) "
    r"\| (one step (?:up|down)|as configured) \|(.*)\|$", re.M)
STEPS = {"one step down": -1, "as configured": 0, "one step up": 1}


def _holds_radius_rows(text: str) -> bool:
    rows: list[tuple[str, str, str, str]] = RADIUS_ROW.findall(text)
    planner = _level("opus", "high", "agent", "planner")
    critic = _level("opus", "medium", "agent", "critic")

    def step(level: Level, radius: str) -> int:
        return EFFORTS.index(moved(level, radius)[0]["effort"]) - EFFORTS.index(level["effort"])

    return [row[0] for row in rows] == list(RADII) and all(
        step(planner, radius) == STEPS[plans] and step(critic, radius) == STEPS[judges]
        and (critic_count(1, radius, False) == 2) == ("never fewer than two" in count)
        for radius, plans, judges, count in rows)


def _reading(at: str, radius: str, unread: Sequence[str] = ()) -> Reading:
    return {"at": at, "radius": radius, "because": [f"planted {radius}"], "files": ["a.py"],
            "unread": list(unread), "head": "h"}


def _with_radius(stated: Sequence[reader.Block] = ()) -> reader.Config:
    return _example({"stated": list(stated),
                     "radius": {"mode": "read", "guarded": ["auth/**"],
                                "irreversible": ["migrations/*.sql"],
                                "uncounted": ["docs/**"],
                                "dependents": {"small": 1, "large": 3}}})


def _holds_shown(shows: Callable[[reader.Config, Sequence[Reading]], Shown]) -> bool:
    config = _with_radius()
    raised = shows(config, [_reading("item", "small"), _reading("diff", "large", ["one signal"])])
    again = shows(config, [_reading("item", "small"), _reading("diff", "large"),
                           _reading("diff", "small")])
    small = shows(config, [_reading("item", "small")])
    stepped = shows(config, [_reading("item", "small"), _reading("plan", "medium"),
                             _reading("diff", "large")])
    same = shows(config, [_reading("item", "medium"), _reading("diff", "medium")])
    restarted = shows(config, [_reading("item", "small"), _reading("diff", "large"),
                               _reading("item", "small")])
    fixed = shows(_with_radius([{"agent": "critic", "effort": "medium", "fixed": True}]),
                  [_reading("diff", "large")])
    return (
        raised["critics"] == 2 and raised["raised"]
        and all(word in raised["line"] for word in (
            "Radius: large", "read small at the item", "Not read: one signal",
            "from `high` to `medium`", "from `medium` to `high`", "Critics on the diff: 2"))
        and again["radius"] == "large" and again["critics"] == 2 and not again["raised"]
        and all(word in stepped["line"] for word in (
            "read at the diff", "small at the item, medium at the plan"))
        and "read at the diff" in same["line"] and "medium at the item" in same["line"]
        and "from `high` to `xhigh`" in restarted["line"]
        and small["critics"] == 1 and "Not read" not in small["line"]
        and fixed["critics"] == 1 and "fixed: true" in fixed["line"])


def _planted_repository(where: str) -> None:
    files = {
        "src/core.py": "x = 1\n", "src/uses.py": "from src import core\n",
        "src/calls.py": "import src.core\n", "tools/run.sh": "python3 src/core.py\n",
        "docs/index.md": "src/core.py and src/leaf.py\n", "src/leaf.py": "y = 1\n",
        "src/score.py": "scored = 'core'\n", "web/button.ts": "export {}\n",
        "web/page.tsx": "import { b } from './button'\n", "auth/login.py": "z = 1\n",
        "a/same.py": "", "b/same.py": "", "main.go": "package main\n", "moved.py": "w = 1\n" * 9,
        "src/listed.py": "from src import (\n    leaf as l,\n    core,\n)\n",
        "web/built.mts": "import { b } from \"./button.js\"\n", "pkg/__init__.py": "",
        "a/set.json": "", "b/set.json": "", "a/run.sh": "cat set.json\n"}
    for name, text in files.items():
        path = Path(where, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    run = git_runner(where)
    for words in (["init", "-q"], ["config", "user.name", "suite"],
                  ["config", "user.email", "suite"], ["config", "commit.gpgsign", "false"],
                  ["add", "."], ["commit", "-q", "-m", "one"], ["branch", "base"],
                  ["mv", "moved.py", "auth/moved.py"], ["rm", "-q", "src/core.py"]):
        run(words)
    Path(where, "src/leaf.py").write_text("y = 2\n", encoding="utf-8")
    run(["commit", "-q", "-a", "-m", "two"])


def _signal_cases(suite: _Suite) -> None:
    config = _with_radius()
    with tempfile.TemporaryDirectory() as where:
        _planted_repository(where)
        run = git_runner(where)

        def at(point: str, text: str = "", head: str = "base") -> Signals:
            return read_at(run, config, point, text, "base", head)

        core = at("item", "Change `src/core.py`, see https://example.com/a.b/c.")
        suite.ok("a module's dependents are its importers and what names its path, an uncounted "
                 "file and a longer name left out",
                 core["dependents"] == {"src/core.py": 4} and core["unread"] == [], repr(core))
        button = at("item", "button.ts")
        suite.ok("a script's importer is counted, its extension left out or the built one's",
                 button["dependents"] == {"web/button.ts": 2}, repr(button))
        for label, text in (("a file name two files carry", "same.py"),
                            ("a file of a kind nothing here reads", "main.go"),
                            ("a package's entry file", "pkg/__init__.py"),
                            ("a file whose name another file carries too", "a/set.json"),
                            ("a file the text adds at the top", "Edit src/leaf.py, add new.sql"),
                            ("a text naming no file", "Make it faster.")):
            got = at("item", text)
            suite.ok(f"{label} is a named unread signal, and never small",
                     bool(got["unread"]) and radius_of(got, AT)[0] == "medium", repr(got))
        same = at("plan", "Read main.go. Files: a/same.py, src/new.py. Check: src/core.py runs.")
        suite.ok("a plan's files are the ones after `Files:`, one it will add included",
                 same["files"] == ["a/same.py", "src/new.py"], repr(same))
        added = at("item", "Add `migrations/7.sql`, edit `src/leaf.py`; https://a.example/b/c.py")
        suite.ok("a path the item adds is matched, and an address is no path",
                 added["files"] == ["migrations/7.sql", "src/leaf.py"]
                 and added["irreversible"] == ["migrations/7.sql"], repr(added))
        new = at("plan", "Files: deploy/Dockerfile, schema.sql. Check: none.")
        suite.ok("a plan's new file is read with no extension, or at the top",
                 new["files"] == ["deploy/Dockerfile", "schema.sql"], repr(new))
        below = read_at(git_runner(str(Path(where, "src"))), config, "item", "src/core.py",
                        "base", "base")
        suite.ok("a root below the repository's top reads the same dependents",
                 below["dependents"] == core["dependents"], repr(below))
        diff = at("diff", head="HEAD")
        suite.ok("a diff reads both paths of a rename, and a deleted file's dependents at the base",
                 set(diff["files"]) == {"moved.py", "auth/moved.py", "src/core.py", "src/leaf.py"}
                 and diff["guarded"] == ["auth/moved.py"]
                 and diff["dependents"]["src/core.py"] == 4
                 and diff["dependents"]["src/leaf.py"] == 1, repr(diff))
        suite.ok("a file under `uncounted` has no dependents read",
                 at("item", "docs/index.md")["dependents"] == {"docs/index.md": 0})

        def fails(verb: str, code: Optional[int]) -> Runner:
            def failing(words: Sequence[str]) -> Optional[tuple[int, str]]:
                if words[0] != verb:
                    return run(words)
                return None if code is None else (code, "")
            return failing

        for verb, code, point in (("grep", None, "item"), ("grep", 2, "item"),
                                  ("ls-tree", 128, "item"), ("diff", 128, "diff"),
                                  ("diff", None, "diff")):
            got = read_at(fails(verb, code), config, point, "src/leaf.py", "base", "HEAD")
            suite.ok(f"a git {verb} that {'times out' if code is None else 'fails'} is a named "
                     "unread signal, and never small",
                     bool(got["unread"]) and radius_of(got, AT)[0] != "small", repr(got))

        kept = os.path.join(where, "kept")
        keep_reading(kept, _reading("item", "small"))
        readings = keep_reading(kept, _reading("diff", "large"))
        suite.ok("a reading is kept beside the ones before it",
                 kept_readings(kept) == readings and len(readings) == 2, repr(readings))
        Path(kept, RADIUS_FILE).write_text('{"readings": [{"radius": "tiny"}]}', encoding="utf-8")
        try:
            kept_readings(kept)
            suite.ok("a kept reading that is none is refused", False)
        except ValueError:
            suite.ok("a kept reading that is none is refused", True)


def _radius_cases(suite: _Suite) -> None:
    def unread_is_small(signals: Signals, at: Thresholds) -> tuple[str, list[str]]:
        cleared = signals.copy()
        cleared["unread"] = []
        cleared["files"] = signals["files"] or ["a.py"]
        return radius_of(cleared, at)

    def by_size(signals: Signals, at: Thresholds) -> tuple[str, list[str]]:
        return ("large", ["size"]) if len(signals["files"]) > 50 else radius_of(signals, at)

    suite.ok("an unread signal read as small is caught", not _holds_radius(unread_is_small))
    suite.ok("the size of a change read as a signal is caught", not _holds_radius(by_size))
    suite.ok("each radius is read as § 57's table states", _holds_radius(radius_of))

    def one_critic(critics: int, _radius: str, _fixed: bool) -> int:
        return critics

    def lowers_critic(level: Level, radius: str) -> tuple[Level, Optional[str]]:
        changed, note = moved(level, radius)
        if radius == "small" and level["name"] == "critic":
            changed = changed.copy()
            changed["effort"] = "low"
        return changed, note

    def moves_model(level: Level, radius: str) -> tuple[Level, Optional[str]]:
        changed, note = moved(level, radius)
        if radius == "large":
            changed = changed.copy()
            changed["model"] = FAMILY_ORDER[0]
        return changed, note

    def moves_fixed(level: Level, radius: str) -> tuple[Level, Optional[str]]:
        loose = level.copy()
        loose.pop("fixed", None)
        return moved(loose, radius)

    suite.ok("a large change read by one critic is caught", not _holds_moves(moved, one_critic))
    for label, planted in (("a small change whose critic is lowered", lowers_critic),
                           ("a model a radius moved", moves_model),
                           ("a fixed entry a radius moved", moves_fixed)):
        suite.ok(f"{label} is caught", not _holds_moves(planted, critic_count))
    suite.ok("each radius moves the planner, the critic and the number of critics as § 57's "
             "table states, and nothing else", _holds_moves(moved, critic_count))

    with open(SURFACE_PART, encoding="utf-8") as handle:
        surface = handle.read()
    suite.ok("the moves this carrier makes are the ones § 57's table states",
             _holds_radius_rows(surface))
    suite.ok("a row of that table edited alone is caught", not _holds_radius_rows(
        surface.replace("| `small` | one step down |", "| `small` | as configured |")))

    def latest_stands(config: reader.Config, readings: Sequence[Reading]) -> Shown:
        return shown(config, readings[-1:])

    suite.ok("a later, smaller reading that lowers the one standing is caught",
             not _holds_shown(latest_stands))
    suite.ok("the largest reading stands, and the line names both readings, the unread signals, "
             "the levels and the critics", _holds_shown(shown))

    def printed(argv: list[str], config: reader.Config) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main_cli(argv, loader=lambda _root: config, environment={})
        return code, out.getvalue()

    silent = _example()
    off = _example({"radius": {"mode": "none"}})
    asked = [["dispatch", "--agent", name, "--model", LOWER] for name in AGENT_DEFAULTS]
    suite.ok("with the setting off, every agent's dispatch is the same with a radius and without",
             all(printed(argv, silent) == printed([*argv, "--radius", radius], config)
                 for argv in asked for radius in RADII for config in (silent, off)))
    on = _with_radius()
    suite.ok("with it on, `--radius` moves the planner's dispatch and prints that it did",
             '"effort": "xhigh"' in printed([*asked[1], "--radius", "large"], on)[1]
             and "from `high` to `xhigh`" in printed([*asked[1], "--radius", "large"], on)[1]
             and printed(asked[1], on) == printed(asked[1], silent))
    above, question = printed(["dispatch", "--agent", "planner", "--model", SONNET,
                               "--radius", "large"], on)
    suite.ok("a model above the session's family is still asked about at a large radius",
             above == ASKS and '"arguments": {}' in question, question)
    suite.ok("`radius` exits 3 where the project reads none, reading nothing",
             all(printed(["radius", action, "--item", "1"], config)[0] == RADIUS_OFF
                 for action in ("read", "show") for config in (silent, off)))
    _signal_cases(suite)


def self_test() -> int:
    suite = _Suite()
    print("The radius of a change, and what it moves:")
    _radius_cases(suite)
    print()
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

    def agents_inherit(config: reader.Config, subject: str, name: str) -> Level:
        got = configured(config, subject, name)
        if subject == "agent" and got["model_from"] == agent_origin(name):
            got["model"], got["effort"] = INHERIT, INHERIT
        return got

    def agent_dispatch(level: Level, session_model: Optional[str]) -> Dispatch:
        return dispatch(level, session_model, {})

    suite.ok("(a) a shipped agent left at the session's level by default is caught",
             not _holds_composing_default(agents_inherit)
             and not _holds_agent_rows(agents_inherit, agent_dispatch),
             "the agent-row checks held every agent at inherit")

    def unnamed_source(config: reader.Config, subject: str, name: str) -> Level:
        got = configured(config, subject, name)
        if got["model_from"] == agent_origin(name):
            got["model_from"] = got["effort_from"] = "the default for a role or agent"
        return got

    suite.ok("(a) an agent's row read with its source unnamed is caught",
             not _holds_agent_rows(unnamed_source, agent_dispatch),
             "the agent-row check held a row whose source it did not name")

    def never_lowers(level: Level, session_model: Optional[str]) -> Dispatch:
        got = dispatch(level, session_model, {})
        if level["name"] == "researcher":
            got["arguments"].pop("model", None)
        return got

    suite.ok("(b) the researcher's row dropped from an Opus session's dispatch is caught",
             not _holds_agent_rows(configured, never_lowers),
             "the agent-row check held a researcher dispatched at the session's model")

    def never_asks(level: Level, session_model: Optional[str]) -> Dispatch:
        return gate(_arguments(level, session_model, {}), session_model,
                    Go(FAMILY_ORDER[0], FAMILY_ORDER[0]), role=False)[0]

    suite.ok("(c) the critic's raise over a Sonnet session dispatched unasked is caught",
             not _holds_agent_rows(configured, never_asks),
             "the agent-row check held a raise nobody was asked about")

    def entry_replaces_row(config: reader.Config, subject: str, name: str) -> Level:
        got = configured(config, subject, name)
        if subject == "agent" and got["model_from"] == agent_origin(name) \
                and got["effort_from"] != agent_origin(name):
            got["model"], got["model_from"] = INHERIT, got["effort_from"]
        return got

    suite.ok("(d) an entry stating one half that drops the row's other half is caught",
             not _holds_agent_rows(entry_replaces_row, agent_dispatch),
             "the agent-row check held an entry that dropped the row's model")

    drifted = dict(AGENT_DEFAULTS, critic=("sonnet", "medium"))
    suite.ok("a carrier row the surface does not state is caught",
             not _holds_surface_rows(drifted),
             "the surface-row check held a critic row the surface does not state")

    stale_example = example_entries()
    stale_example["none.yaml"] = [dict(one, effort="low") if one.get("agent") == "researcher"
                                  else one for one in stale_example["none.yaml"]]
    suite.ok("an example writing an agent out at a value its row no longer states is caught",
             not _holds_example_rows(stale_example),
             "the example-row check held a researcher written at an effort its row lacks")

    def never_dispatches(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        got["exit"], got["dispatch"] = HOLDS, None
        return got

    suite.ok("a role above the session that dispatches nothing is caught",
             not _holds_check(never_dispatches),
             "the check held a role that composed below its level")

    def ignores_the_part(config: reader.Config, subject: str, name: str,
                         part: Optional[str]) -> Level:
        return configured(config, subject, name)

    def lowers_the_part_never(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        unlowered = level.copy()
        unlowered.pop("lowers", None)
        return check(unlowered, ran, environment)

    def lowers_by_default(config: reader.Config, subject: str, name: str,
                          part: Optional[str]) -> Level:
        got = configured(config, subject, name, part)
        if part == EDITS and not got.get("lowers"):
            got["model"], got["effort"], got["lowers"] = "sonnet", "medium", ["model", "effort"]
        return got

    def drops_a_held_half(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        got = check(level, ran, environment)
        made = got["dispatch"]
        if made is not None:
            for half, state in (("model", got["model"]), ("effort", got["effort"])):
                if state == HELD:
                    made["arguments"].pop(half, None)
        return got

    suite.ok("a part's dispatch leaving a half the session holds to the session is caught",
             not _holds_part_lowering(configured, drops_a_held_half),
             "the part check held a dispatch missing a stated half")
    suite.ok("implement's edits lowered where no entry states them is caught",
             not _holds_part_lowering(lowers_by_default, check),
             "the part check held a lowering nobody stated")
    suite.ok("implement's edits stated lower and read but never dispatched on is caught",
             not _holds_part_lowering(ignores_the_part, check)
             and not _holds_part_lowering(configured, lowers_the_part_never),
             "the part check held a stated lowering left in the session's window")

    def part_moves_the_role(config: reader.Config, subject: str, name: str,
                            part: Optional[str]) -> Level:
        return configured(config, subject, name, EDITS if name == "implement" else part)

    def lowers_every_role(level: Level, ran: Ran, environment: Mapping[str, str]) -> Check:
        widened = level.copy()
        widened["lowers"] = list(reader.LEVEL_HALVES)
        return check(widened, ran, environment)

    suite.ok("a lowering dispatched for the whole role or for another role is caught",
             not _holds_part_lowering(part_moves_the_role, check)
             and not _holds_part_lowering(configured, lowers_every_role),
             "the part check held a lowering beyond implement's edits")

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
            got["dispatch"]["arguments"] = _arguments(level, ran["model"],
                                                      environment)["arguments"]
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

    def checks(level: Level, ran: Ran, go: Optional[Go]) -> Check:
        return check(level, ran, {}, go)

    def dispatches(level: Level, session_model: Optional[str], go: Optional[Go]) -> Dispatch:
        return dispatch(level, session_model, {}, go)

    def never_asks_check(level: Level, ran: Ran, go: Optional[Go]) -> Check:
        return check(level, ran, {}, go if go is not None else HEAD_GO)

    def never_asks_dispatch(level: Level, session_model: Optional[str],
                            go: Optional[Go]) -> Dispatch:
        got = dispatch(level, session_model, {}, go)
        if got["question"] is not None:
            got = _arguments(level, session_model, {})
        return got

    def raises(level: Level, session_model: Optional[str], ran: str) -> Dispatch:
        return dispatch(level, session_model, {}, raise_from=ran)

    def raise_names_a_model(level: Level, session_model: Optional[str], ran: str) -> Dispatch:
        got = dispatch(level, session_model, {}, raise_from=ran)
        if got["question"] is None:
            got["arguments"]["model"] = family_of(session_model) or FAMILY_ORDER[0]
        return got

    def raise_asks(level: Level, session_model: Optional[str], ran: str) -> Dispatch:
        got = dispatch(level, session_model, {}, raise_from=ran)
        if got["question"] is None:
            got["question"] = _question(level, FAMILY_ORDER[0], session_model, got["arguments"],
                                        role=False)
        return got

    def raise_passes_max(level: Level, session_model: Optional[str], ran: str) -> Dispatch:
        got = dispatch(level, session_model, {}, raise_from=ran)
        if ran == EFFORTS[-1]:
            got["arguments"]["effort"] = "beyond-max"
        return got

    suite.ok("a deeper round's raise that adds a model argument is caught",
             not _holds_raise(raise_names_a_model), "the raise check held a model it added")
    suite.ok("a deeper round's effort-only raise that asks the person is caught",
             not _holds_raise(raise_asks), "the raise check held a question on an effort raise")
    def raise_lowers(level: Level, session_model: Optional[str], ran: str) -> Dispatch:
        got = dispatch(level, session_model, {}, raise_from=ran)
        if "effort" in got["arguments"] and ran in EFFORTS:
            got["arguments"]["effort"] = EFFORTS[min(EFFORTS.index(ran) + 1, len(EFFORTS) - 1)]
        return got

    suite.ok("a deeper round's raise that lowers the level's own effort is caught",
             not _holds_raise(raise_lowers), "the raise check held an effort lowered")
    suite.ok("a deeper round's raise past `max` is caught",
             not _holds_raise(raise_passes_max), "the raise check held an effort above max")

    suite.ok("(a) a dispatch on a higher family printed with no question and no go is caught",
             not _holds_go(never_asks_check, dispatches)
             and not _holds_go(checks, never_asks_dispatch),
             "the go check held a higher family dispatched unasked")

    def always_asks_check(level: Level, ran: Ran, go: Optional[Go]) -> Check:
        got = check(level, ran, {}, go)
        if got["question"] is None:
            got["question"] = _question(level, FAMILY_ORDER[0], ran["model"], {}, True)
        return got

    def always_asks_dispatch(level: Level, session_model: Optional[str],
                             go: Optional[Go]) -> Dispatch:
        got = dispatch(level, session_model, {}, go)
        if got["question"] is None:
            got["question"] = _question(level, FAMILY_ORDER[0], session_model, {}, False)
        return got

    suite.ok("(b) a question for a dispatch naming no higher family is caught",
             not _holds_unasked(always_asks_check, dispatches)
             and not _holds_unasked(checks, always_asks_dispatch),
             "the unasked check held a question nothing needed")

    def offers_a_switch(level: Level, session_model: Optional[str],
                        go: Optional[Go]) -> Dispatch:
        got = dispatch(level, session_model, {}, go)
        if got["question"] is not None:
            got["question"]["options"].append({
                "label": "Switch this session to the configured model",
                "description": "Run /model, then the role reads the session again.",
                "answer": FAMILY_ORDER[0]})
        return got

    suite.ok("(c) a question whose options ask to switch the session is caught",
             not _holds_question(offers_a_switch),
             "the question check held an option switching the session")

    def ignores_the_go_check(level: Level, ran: Ran, go: Optional[Go]) -> Check:
        return check(level, ran, {}, None)

    def ignores_the_go_dispatch(level: Level, session_model: Optional[str],
                                go: Optional[Go]) -> Dispatch:
        return dispatch(level, session_model, {}, None)

    suite.ok("(d) a dispatch a handed-over go covers, asked again, is caught",
             not _holds_go(ignores_the_go_check, dispatches)
             and not _holds_go(checks, ignores_the_go_dispatch),
             "the go check held a covered dispatch asked again")

    def widens(go: Optional[Go]) -> Optional[Go]:
        return Go(go.allowed, FAMILY_ORDER[0]) if go is not None else None

    def any_go_covers_check(level: Level, ran: Ran, go: Optional[Go]) -> Check:
        return check(level, ran, {}, widens(go))

    def any_go_covers_dispatch(level: Level, session_model: Optional[str],
                               go: Optional[Go]) -> Dispatch:
        return dispatch(level, session_model, {}, widens(go))

    suite.ok("(e) a go for a lower family read as covering a higher one is caught",
             not _holds_go(any_go_covers_check, dispatches)
             and not _holds_go(checks, any_go_covers_dispatch),
             "the go check held a lower family's go covering the head")

    def edits_the_question(edit: Callable[[Question], None]) -> GoDispatcher:
        def edited(level: Level, session_model: Optional[str], go: Optional[Go]) -> Dispatch:
            got = dispatch(level, session_model, {}, go)
            if got["question"] is not None:
                edit(got["question"])
            return got
        return edited

    def drops_the_level(question: Question) -> None:
        question["options"][0]["description"] = "Runs at the configured level."

    def drops_the_credits(question: Question) -> None:
        for option in question["options"]:
            option["description"] = option["description"].split(" On some plans")[0]

    def credits_everywhere(question: Question) -> None:
        if "usage credits" not in question["options"][0]["description"]:
            question["options"][0]["description"] += " This can bill to usage credits."

    def carries_a_price(question: Question) -> None:
        question["text"] += " It costs $8 per input MTok."

    def one_paragraph(question: Question) -> None:
        question["text"] = " ".join(line for line in question["text"].split("\n") if line)

    suite.ok("a question run into one paragraph is caught",
             not _holds_question(edits_the_question(one_paragraph)),
             "the question check held a one-paragraph question")
    suite.ok("(f) a question missing the family and effort, the usage-credits line over the "
             "head, or carrying it elsewhere or a price figure, is caught",
             not any(_holds_question(edits_the_question(edit))
                     for edit in (drops_the_level, drops_the_credits, credits_everywhere,
                                  carries_a_price)),
             "the question check held a question missing what § 57 requires")

    print("\nthe rule:")
    suite.ok("implement's edits stated lower dispatch at the stated level, unasked; nothing "
             "stated dispatches nothing; and no other role or whole role is lowered",
             _holds_part_lowering(configured, check))
    suite.ok("a project stating nothing composes at opus and high, and nothing else moves",
             _holds_composing_default(configured))
    suite.ok("each shipped agent reads its § 57 row and names it, the researcher's lowering is "
             "dispatched unasked, the critic's raise is asked, and an entry overrides one half",
             _holds_agent_rows(configured, lambda level, model: dispatch(level, model, {})))
    suite.ok("the agent rows this carrier reads are the rows § 57's table states",
             _holds_surface_rows(AGENT_DEFAULTS))
    suite.ok("every example configuration writes each shipped agent out at its row, but the "
             "departure it names", _holds_example_rows(example_entries()))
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
    suite.ok("a deeper round's raise lifts the effort one step, to max at most, names no model "
             "and asks nothing, and a family above the session's is still asked about",
             _holds_raise(raises))
    suite.ok("a dispatch on a higher family asks first, one a go covers is not asked again and "
             "is held to it, and a lower family's go never covers a higher one",
             _holds_go(checks, dispatches))
    suite.ok("nothing is asked where no higher family is named, an effort-only raise reported",
             _holds_unasked(checks, dispatches))
    suite.ok("the question names the level, credits only over the head, links pricing, carries "
             "no figure, and never offers to switch the session", _holds_question(dispatches))
    suite.ok("a question block with no question mark in it is still read as a question",
             not _asks_nothing({"question": {"text": "Which level.", "options": []},
                                "dispatch": {"question": None}}))
    suite.ok("a go token an option did not print is refused",
             all(_refused_go(token) for token in ("", "best", "session", "opus:session",
                                                  "a-fable-model-9", "opus:none", "fable:opus",
                                                  "opus:haiku")))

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
    def run(argv: list[str]) -> tuple[int, str]:
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
            code = main_cli(argv, loader=lambda _root: _example(), environment={})
        return code, printed.getvalue()

    def read_block(text: str, key: str) -> reader.Block:
        read: object = json.loads(text)
        return reader.as_block(reader.as_block(reader.as_value(read)).get(key))

    below = ["check", "--role", "file", "--model", SONNET, "--effort", "high"]
    low, low_printed = run(below)
    gone, gone_printed = run([*below, "--answer", "opus"])
    effort_only, effort_printed = run(["check", "--role", "file", "--model", LOWER,
                                       "--effort", "medium"])
    held, held_printed = run(["check", "--role", "file", "--model", LOWER, "--effort", "high"])
    above, above_printed = run(["check", "--role", "file", "--model", TOP, "--effort", "xhigh"])
    stated_for, for_printed = run(["for", "--role", "file"])
    agent_asks, _ = run(["dispatch", "--agent", "critic", "--model", LOWER])
    nobody, _ = run(["for", "--role", "a-role-nobody-has"])
    mistyped, _ = run([*below, "--answer", "yes"])
    suite.ok("the command line exits 5 over a family below the composing default, printing the "
             "question and no dispatch", low == ASKS and not read_block(low_printed, "dispatch")
             and bool(read_block(low_printed, "question")), f"exited {low}: {low_printed}")
    suite.ok("and exits 3 naming that family once the answer is handed back",
             gone == DISPATCHES
             and read_block(gone_printed, "dispatch").get("arguments") == {"model": "opus"},
             f"exited {gone}: {gone_printed}")
    suite.ok("and exits 3 over the default's family short of its effort, carrying the effort alone",
             effort_only == DISPATCHES
             and read_block(effort_printed, "dispatch").get("arguments") == {"effort": "high"},
             f"exited {effort_only}: {effort_printed}")
    suite.ok("and exits 0 over a session at the composing default or above it",
             held == HOLDS and above == HOLDS, f"exited {held} and {above}")
    suite.ok("and `for` reads the default from `levels.composing` where nothing is stated",
             stated_for == HOLDS and '"model": "opus"' in for_printed
             and '"effort": "high"' in for_printed and "levels.composing" in for_printed,
             f"exited {stated_for}: {for_printed}")
    suite.ok("and prints no question on a path naming no higher family",
             all("?" not in one and _no_question(one)
                 for one in (gone_printed, effort_printed, held_printed, above_printed))
             and "?" not in for_printed,
             "a printed check naming no higher family carries a question")
    suite.ok("and `dispatch` exits 0 for a shipped agent a project states nothing for",
             agent_asks == HOLDS, f"exited {agent_asks}")
    suite.ok("and refuses a role that is no role's key, and an answer no option printed",
             nobody == USAGE and mistyped == USAGE, f"exited {nobody}, {mistyped}")
    no_part, _ = run(["for", "--role", "file", "--part", EDITS])
    agent_part, _ = run(["for", "--agent", "critic", "--part", EDITS])
    bare_edits, bare_printed = run(["check", "--role", "implement", "--part", EDITS,
                                    "--model", LOWER, "--effort", "xhigh"])
    suite.ok("and refuses a part on a role or an agent that has none, and reads implement's "
             "edits at inherit where nothing states them",
             no_part == USAGE and agent_part == USAGE and bare_edits == HOLDS
             and not read_block(bare_printed, "dispatch"),
             f"exited {no_part}, {agent_part}, {bare_edits}")
    print()
    if suite.failed:
        print(f"{suite.failed} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


def _refused_go(token: str) -> bool:
    try:
        parse_go(token)
    except ValueError:
        return True
    return False


def _surface_efforts() -> list[str]:
    with reader.open_surface(reader.SURFACE) as handle:
        facts = reader.surface_facts(handle.read())
    return reader.vocabulary(facts, reader.LEVELS_COMPOSING_EFFORT, "a composing effort")


class _Arguments(argparse.Namespace):
    self_test: bool = False
    command: Optional[str] = None
    role: Optional[str] = None
    agent: Optional[str] = None
    part: Optional[str] = None
    model: Optional[str] = None
    effort: Optional[str] = None
    transcript: Optional[str] = None
    answer: Optional[str] = None
    raise_effort: Optional[str] = None
    radius: Optional[str] = None
    skills_root: str = "."
    action: str = "show"
    item: str = ""
    at: Optional[str] = None
    file: Optional[str] = None
    base: Optional[str] = None
    head: str = "HEAD"
    root: str = "."


Loader = Callable[[str], reader.Config]


def radius_cli(args: _Arguments, config: reader.Config) -> int:
    import holder  # noqa: PLC0415
    import ledger  # noqa: PLC0415
    import research  # noqa: PLC0415

    if config.get(reader.RADIUS_MODE) != reader.RADIUS_READ:
        off: dict[str, object] = {"reads": False, "reason": (
            f"`{reader.RADIUS_MODE}` is not `{reader.RADIUS_READ}`, so no level moves (§ 57).")}
        print(json.dumps(off, indent=2, ensure_ascii=False))
        return RADIUS_OFF
    try:
        directory = research.item_dir(ledger.record_store(config, args.root), args.root, args.item)
        if args.action == "show":
            readings = kept_readings(directory)
            if not readings:
                empty: dict[str, object] = {"reads": True, "kept": 0}
                print(json.dumps(empty, indent=2))
                return NONE_KEPT
        else:
            wanted = {"item": args.file, "plan": ".", "diff": args.base}.get(args.at or "")
            if wanted is None:
                raise ValueError("`radius read` names its point with --at: `item` with --file, "
                                 "`plan`, or `diff` with --base.")
            text = ""
            if args.at != "diff":
                source = args.file if args.at == "item" and args.file else os.path.join(
                    directory, research.FILES["implementation"])
                text = Path(source).read_text(encoding="utf-8")
            holder.guard_write(args.root, args.item, "`levels.py radius read`")
            run = git_runner(args.root)
            head = _listed(run, ["rev-parse", args.head])
            signals = read_at(run, config, args.at or "", text, args.base or "", args.head)
            radius, because = radius_of(signals, thresholds_of(config))
            readings = keep_reading(directory, {
                "at": args.at or "", "radius": radius, "because": because,
                "files": signals["files"], "unread": signals["unread"],
                "head": head[0].strip() if head else NOT_READ})
        print(json.dumps(shown(config, readings), indent=2, ensure_ascii=False))
    except (OSError, ValueError, research.ResearchError, research.Unreadable, ledger.Unreadable,
            holder.HolderError) as error:
        print(str(error), file=sys.stderr)
        return USAGE
    return HOLDS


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
        one.add_argument("--part", default=None,
                         help="a part of the role stated apart from it: `edits` of `implement`")
        if name != "check":
            one.add_argument("--agent", default=None, help="an agent the toolkit ships, by name")
        if name != "for":
            one.add_argument("--model", default=None,
                             help="the model the harness told the session it runs on")
        if name != "for":
            one.add_argument("--answer", default=None,
                             help="the `answer` token of the option the person answered, in this "
                                  "session, for this role or agent")
        if name == "dispatch":
            one.add_argument("--raise-effort", default=None, choices=EFFORTS,
                             help="the effort the last round ran at: a deeper round's dispatch "
                                  "carries the effort one step above it (§ 47)")
            one.add_argument("--radius", default=None, choices=RADII,
                             help="how much the change can break, as `radius read` printed it")
        if name == "check":
            one.add_argument("--effort", default=None,
                             help=f"the session's effort; read from ${EFFORT_VARIABLE} otherwise")
            one.add_argument("--transcript", default=None,
                             help="the session's transcript, read where no other source answers")
        one.add_argument("--skills-root", default=".", help="the skills root (§ 1)")
    reads = sub.add_parser("radius", help="how much an item's change can break")
    reads.add_argument("action", choices=("read", "show"))
    reads.add_argument("--item", required=True, help="the item, by its identifier")
    reads.add_argument("--at", default=None, choices=POINTS, help="the point it is read at")
    reads.add_argument("--file", default=None, help="the item's text, read at `item`")
    reads.add_argument("--base", default=None, help="the ref the change merges into")
    reads.add_argument("--head", default="HEAD", help="the change's head")
    reads.add_argument("--root", default=".", help="the tree the change is in")
    reads.add_argument("--skills-root", default=".", help="the skills root (§ 1)")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.command == "radius":
        try:
            return radius_cli(args, loader(args.skills_root))
        except reader.ConfigError as error:
            print(str(error), file=sys.stderr)
            return USAGE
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
        go = parse_go(args.answer) if args.answer is not None else None
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return USAGE
    try:
        config = loader(args.skills_root)
        level = configured(config, subject, name, args.part)
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return USAGE
    if args.command == "for":
        print(json.dumps(level, indent=2, ensure_ascii=False))
        return HOLDS
    if args.command == "dispatch":
        radius = args.radius if config.get(reader.RADIUS_MODE) == reader.RADIUS_READ else None
        made = dispatch(level, args.model, shell, go, args.raise_effort, radius)
        print(json.dumps(made, indent=2, ensure_ascii=False))
        return ASKS if made["question"] is not None else HOLDS
    got = check(level, ran_at(args.model, args.effort, args.transcript, shell), shell, go)
    print(json.dumps(got, indent=2, ensure_ascii=False))
    return got["exit"]


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main_cli(sys.argv[1:])))
