#!/usr/bin/env python3
"""Hand an item's research to read-only workers, and hold them to writing nothing.

The rule is `plugins/mjolnir/config/schema.md § 47`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never does the research and never judges it.** It holds the
parts of § 47 a carrier can hold: whether a project's setting runs workers for
this item and how many, that a worker's shell runs only the read-only commands
listed here, that each shipped worker definition names only the tools listed
here, that the plan is written before the research, the research before the
implementation plan and that before the test plan on every item, workers or
none, that the implementation plan is refused before the practice note where
§ 59's step runs, that the research is refused where the tree changed while the
workers ran, and that the test plan answers every criterion of the kept
condition (`test_plan.py`). What a worker found, and whether the plans answer
the item, are the dispatching role's reading.

Usage:
    research.py [--skills-root S] decide --point P [--estimate V] [--web] [--deeper]
                                                   whether workers run for this item, and which
    research.py form                               the brief, findings and document formats
    research.py agent                              hold each shipped worker definition's tool list
    research.py guard                              the `PreToolUse` arm, payload on stdin
    research.py [--skills-root S] path --item N [--root R]
                                                   where the item's research documents are kept
    research.py [--skills-root S] write --item N --kind K --file F [--root R]
                                                   keep one document: plan, research,
                                                   implementation, tests
    research.py [--skills-root S] condition --item N --condition acceptance|outcome
                                            --criterion TEXT... [--contract F] [--root R]
                                                   keep the criteria the test plan is held to
    research.py [--skills-root S] scenarios --item N [--root R]
                                                   record the planned scenarios by content, before
                                                   the implementation's first edit
    research.py [--skills-root S] changed --item N [--root R]
                                                   what of the kept test plan and the written
                                                   scenarios changed with no go and no repair
    research.py [--skills-root S] ask-change --item N --change C --why TEXT [--root R]
                                                   the question about one change, for the
                                                   question tool
    research.py [--skills-root S] answer-change --item N --change C
                                         --as approved|kept|rejected --given WORDS --by WHO
                                         [--root R]
                                                   keep the person's answer, on the item too
    research.py [--skills-root S] repair --item N --path P --why TEXT [--root R]
                                                   state a scenario edit that changes no step
                                                   and no expected result
    research.py [--skills-root S] draft --item N --name F --text T [--root R]
                                                   keep a planner's draft in the store
    research.py [--skills-root S] read --item N [--root R]
                                                   which documents are kept, and whether they hold
    research.py [--skills-root S] reject (--item N | --role K --session ID) --file F [--root R]
                                                   keep the options a design question's rejection
                                                   turned down, and the reason given
    research.py [--skills-root S] outcome (--item N | --role K --session ID) --file F [--root R]
                                                   hold a deeper round's outcome to the rejected
                                                   set, and keep it
    research.py [--skills-root S] answer (--item N | --role K --session ID) --option TEXT
                                         [--root R]
                                                   keep the option the person chose after a round
    research.py [--skills-root S] rejected (--item N | --role K --session ID) [--root R]
                                                   the rejected-set record, read back
    research.py [--skills-root S] correction --item N --file F [--root R]
                                                   keep what the research found wrong in the
                                                   item's own text
    research.py [--skills-root S] corrections --item N [--root R]
                                                   every correction kept, and whose move each is
    research.py [--skills-root S] answer-correction --item N --id C --as A --given WORDS --by WHO
                                         [--text T] [--root R]
                                                   keep the person's answer about one
    research.py [--skills-root S] write-corrections --item N [--outcome H] [--acceptance H]
                                         [--read DIGEST] [--root R]
                                                   write onto the item every one that may be;
                                                   the headings are the item's own, needed
                                                   where the project maps none
    research.py [--skills-root S] choice --item N --file F [--root R]
                                                   hold one choice to the four lines, and keep it
                                                   where every line holds
    research.py [--skills-root S] choices --item N [--root R]
                                                   every choice taken without asking
    research.py [--skills-root S] drop-choice --item N --id D --why TEXT [--root R]
                                                   take one off the list, with the reason
    research.py [--skills-root S] read-choice --item N --id D --as holds|fails
                                         [--line L --why TEXT] [--root R]
                                                   keep the review's reading of one at this head
    research.py [--skills-root S] answer-choice --item N --id D --option TEXT --given WORDS
                                         --by WHO [--root R]
                                                   keep what the person chose on one

Exit status: 0 the answer was produced (for `decide`: workers run; for
`agent`: every tool list holds; for `read`: the condition and all four documents
are kept, the test plan states the condition's criteria, and the tree's head
descends from the plan's; for `changed`: nothing waits for the person), 1 a request was refused, a tool list was refused, or
`read` found a document missing, stale or apart from the condition, or `changed`
found a change that waits, 2 the configuration, the tree, a document or a recorded
answer could not be read, 3 `decide`: no worker
runs, and the research is done in the role's own window, its documents kept all
the same; `choice`: the choice is the person's, and nothing was kept; `write-corrections`: the item's text changed since it was read, so
nothing was written and the text is printed to be read. `write-corrections`
exits 1 while a correction is still open, and on the run that closed one because
the item no longer carries its old text.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import os
import re
import shlex
import subprocess
import sys
from typing import TYPE_CHECKING, Callable, Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from _read_only_commands import (  # noqa: E402
    INTERPRETERS, PLANNER_SCRIPTS, SCRIPTS, git_reason, script_reason,
)
from _research_store import (  # noqa: E402
    CHOICES, CITATION, CORRECTIONS, FILES as FILES, FROZEN, REJECTED, ResearchError as ResearchError,
    SUBDIR, Unreadable as Unreadable, _replace, draft, drop_draft, item_dir as item_dir,
)

if TYPE_CHECKING:
    import config as reader
    import corrections

# ⛔ Nothing at module level imports the reader: the guard arm runs on every
# shell call of every session, and an import failure there must not turn into a
# crash. The arms that read a configuration import it where they run.

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. ⛔ The class is the hook's own: the guard
# arm is a hook, and the rest of this file is the carrier the implementing role calls.
CARRIER_CLASS = "guard"

FORMAT = 1
AGENTS = os.path.join(HERE, "..", "agents")
HOOKS = os.path.join(HERE, "..", "hooks", "hooks.json")

# The agent type the harness reports for a worker's tool call, measured live in
# a hook payload (docs/configuration-surface/53-an-items-research-handed-to-workers-that.md).
WORKER = "mjolnir:researcher"
# The design stage's planner, which writes the item's four documents into the store and
# nothing else. Its type is read the same way: the `agent_type` the harness documents for a call
# made inside a subagent.
PLANNER = "mjolnir:planner"
# The agents a planner may dispatch, each read-only by its own containment. ⛔ No tool list can
# narrow a subagent's `Agent` to these: `Agent(type)` holds only a main-thread agent
# (code.claude.com/docs/en/sub-agents), so the guard holds the planner's dispatches instead.
PLANNER_DISPATCHES: tuple[str, ...] = ("mjolnir:researcher", "mjolnir:web-reader")
# The names the harness has given its agent tool.
AGENT_TOOLS: tuple[str, ...] = ("Agent", "Task")

# Each shipped definition this carrier holds, and the only tools it may name. ⛔ Anything
# else is refused, so a tool the harness adds later is refused until somebody
# reads it and adds it here. `Bash` is admitted for the researcher and the planner only because
# the guard below holds every command they run, and `agent` refuses the list where the hooks
# file stops routing a shell call to the guard; `Agent` is admitted for the planner only on the
# same terms, the guard holding every dispatch it makes.
DEFINITIONS: dict[str, tuple[str, ...]] = {
    "researcher.md": ("Read", "Grep", "Glob", "Bash", "Skill"),
    "web-reader.md": ("Read", "Grep", "Glob", "WebFetch", "WebSearch"),
    "planner.md": ("Read", "Grep", "Glob", "Bash", "Skill", "Agent"),
}

MODES: tuple[str, ...] = ("none", "auto", "always")
RUNNING: tuple[str, ...] = ("auto", "always")
DEFAULT_MODE = "none"
# A deeper round's plan, which no project states: the person chose a design question's option
# rejecting every proposal, and the round runs workers whatever `orchestration.research` says
# (§ 47 → A deeper round, after every proposal is rejected).
DEEPER = "deeper"
PLAN_MODES: tuple[str, ...] = (*MODES, DEEPER)
# The slices a deeper round's plan cannot be without: a code reader, the tracker reader, and the
# web reader the rejection option's wording asked for.
DEEPER_SLICES: tuple[str, ...] = ("code", "tracker", "web")
# The points a deeper round can be asked at. Only the implementing role keeps research documents;
# the filing and setup roles ask before any item's research exists.
POINTS: tuple[str, ...] = ("implement", "file", "setup")
# ⛔ No `built` slice: § 42's check comes before the research, so no worker drafts
# it. `practices` is § 59's lookup, handed to the web reader under that section's
# brief, which names no item.
SLICES: tuple[str, ...] = ("code", "tracker", "spec", "practices", "web")
SINGLE: tuple[str, ...] = ("tracker", "spec", "practices", "web")
# The line an implementation plan cites the practice note on, where § 59's step runs.
PRACTICES_LINE = re.compile(r"(?m)^\s*Practices:\s*\S")
# A step of an implementation plan: a line opening on its number. Each one names the files it
# writes and the check that shows it done, so an executor at another level follows it without
# reconstructing what the plan left out.
# A list marker, a heading or emphasis before the number, and a sub-number, are still a step.
STEP = re.compile(r"^\s*(?:[-*+]\s+|#{1,6}\s+)?(?:\*\*|__)?(\d+(?:\.\d+)*)[.)](?:\*\*|__)?\s+\S")
STEP_FILES = re.compile(r"\bFiles:\s*\S")
STEP_CHECK = re.compile(r"\bCheck:\s*\S")
MAX_CODE = 3
KINDS = ("plan", "research", "implementation", "tests")
# What a new plan removes: the documents of the pass it replaces. ⛔ The rejected-set record is
# never one of them, since the round it steers is the one that keeps a new plan.
PASS_DOCUMENTS: tuple[str, ...] = ("research", "implementation", "tests")
KEPT_ACROSS: tuple[str, ...] = (REJECTED, CORRECTIONS, FROZEN, CHOICES)
IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
WORKER_ID = re.compile(r"^w[1-9][0-9]*$")
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")

# --- what a worker's shell may run ------------------------------------------

# ⛔ Refused wherever it appears, quoted or not: each one chains, redirects,
# substitutes or expands, and a command carrying one is no longer the one
# command the list below admits. The braces are brace expansion, which turns one
# word the guard reads -- `{--output=x,-1}` -- into the flags it refuses.
REFUSED_CHARACTERS = (";", "&", "|", "<", ">", "`", "$", "(", ")", "{", "}", "\n", "\r")


def _block(loaded: object) -> dict[str, object]:
    """`loaded` where it is a mapping, else an empty one."""
    if isinstance(loaded, dict):
        pairs: dict[str, object] = loaded
        return pairs
    return {}


def _items(loaded: object) -> list[object]:
    """`loaded` where it is a list, else an empty one."""
    if isinstance(loaded, list):
        items: list[object] = loaded
        return items
    return []


def _outside_single_quotes(text: str) -> str | None:
    """Why a planner's command chains, redirects, substitutes or expands, or None where it does not.

    The planner hands a document's text over as one argument, so its commands may carry any
    character inside single quotes, where POSIX keeps every character literal (POSIX.1-2017
    § 2.2.2). ⛔ The scan follows the shell's own quote state, since a misread state takes an
    expansion for inert text: outside single quotes `\\'` is a literal quote that opens nothing, so
    it is read as one; any other backslash and every double quote are refused there, a double
    quote because `$` and the backquote still expand inside it and `'` does not open a quote.
    """
    found: list[str] = []
    quoted = False
    at = 0
    while at < len(text):
        character = text[at]
        if quoted:
            quoted = character != "'"
        elif character == "'":
            quoted = True
        elif character == "\\":
            if text[at + 1:at + 2] != "'":
                return ("it carries a backslash outside single quotes other than `\\'`, which "
                        "changes how the shell reads what follows")
            at += 1
        elif character == '"':
            return ("it carries a double quote, inside which `$` and the backquote still expand; "
                    "a planner quotes with single quotes only")
        elif character in REFUSED_CHARACTERS and character not in found:
            found.append(character)
        at += 1
    if quoted:
        return "it carries a single quote that is never closed"
    if found:
        shown = ", ".join(repr(character) for character in found)
        return (f"it carries {shown} outside single quotes, which chains, redirects, substitutes "
                "or expands")
    return None


def refusal(command: str, cwd: str, scripts: str = HERE, agent: str = WORKER) -> str | None:
    """Why `agent` may not run `command`, or None where it is one command its table admits.

    A worker runs only commands that read. A planner runs those and the writes that land in the
    research store or the practice note, and its arguments may carry any text single-quoted.
    """
    text = command.strip()
    if not text:
        return "an empty command"
    planner = agent == PLANNER
    if planner:
        reason = _outside_single_quotes(text)
        if reason is not None:
            return reason
    else:
        found = [character for character in REFUSED_CHARACTERS if character in text]
        if found:
            shown = ", ".join(repr(character) for character in found)
            return f"it carries {shown}, which chains, redirects, substitutes or expands"
    try:
        argv = shlex.split(text)
    except ValueError as error:
        return f"it does not parse as one command ({error})"
    if not argv:
        return "an empty command"
    if argv[0] == "git":
        return git_reason(argv[1:])
    if argv[0] in INTERPRETERS:
        if len(argv) < 2 or argv[1].startswith("-"):
            return "the interpreter is run with a flag rather than a script"
        path = os.path.realpath(os.path.join(cwd, argv[1]))
        if os.path.dirname(path) != os.path.realpath(scripts):
            return f"`{argv[1]}` is not one of this plugin's own scripts"
        return script_reason(os.path.basename(path), argv[2:],
                              PLANNER_SCRIPTS if planner else SCRIPTS)
    return f"`{argv[0]}` is neither git nor one of this plugin's own scripts"


HELD = (WORKER, PLANNER)


def guard_answer(payload: dict[str, object], scripts: str = HERE) -> dict[str, object]:
    """The `PreToolUse` answer for one tool call: a denial for a worker's or a planner's write,
    or a planner's dispatch of anything but a read-only worker, else nothing."""
    agent = payload.get("agent_type")
    tool = payload.get("tool_name")
    if agent == PLANNER and tool in AGENT_TOOLS:
        wanted = _block(payload.get("tool_input")).get("subagent_type")
        if wanted in PLANNER_DISPATCHES:
            return {}
        return _deny(f"A planner dispatches only {' and '.join(PLANNER_DISPATCHES)}, each "
                     f"read-only by its own containment ({CITATION}); `{wanted}` is neither. Do "
                     "not dispatch it in another shape; report what you could not establish.")
    if agent not in HELD or tool != "Bash":
        return {}
    command = _block(payload.get("tool_input")).get("command")
    cwd = payload.get("cwd")
    reason = refusal(command if isinstance(command, str) else "",
                     cwd if isinstance(cwd, str) else os.getcwd(), scripts, str(agent))
    if reason is None:
        return {}
    if agent == PLANNER:
        return _deny(f"A planner writes only into the research store and the practice note, "
                     f"through the commands {CITATION} admits: {reason}. Do not run it in "
                     "another shape; report what you could not establish instead.")
    return _deny(f"A research worker writes nothing and runs only the read-only commands "
                 f"{CITATION} admits: {reason}. Do not run it in another shape; report what "
                 "you could not establish instead.")


def _deny(reason: str) -> dict[str, object]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


class Readable(Protocol):
    def read(self) -> str: ...


class Writable(Protocol):
    def write(self, text: str, /) -> int: ...


Answer = Callable[[dict[str, object], str], dict[str, object]]


def hook(stream: Readable, out: Writable | None = None, scripts: str = HERE,
         answer: Answer | None = None) -> int:
    """Answer one payload.

    ⛔ **Fails closed for a worker or a planner and open for everybody else.** A
    payload that names either and could not be answered is denied, because their
    containment is this arm. One that does not parse cannot be told to be a
    worker's, so it is answered with nothing and a message, as the other guards
    answer a failure: a hook that refused every call it could not read would have
    to be turned off to work.
    """
    out = out if out is not None else sys.stdout
    text = stream.read()
    try:
        loaded: object = json.loads(text)
    except ValueError as error:
        message: dict[str, object] = {"systemMessage": f"research guard: the payload did not "
                                                       f"parse ({error}); nothing was held "
                                                       f"({CITATION})."}
        out.write(json.dumps(message))
        return 0
    payload = _block(loaded)
    try:
        answered = (answer or guard_answer)(payload, scripts)
    except Exception as error:  # noqa: BLE001 -- a worker's call fails closed, never crashes
        if payload.get("agent_type") in HELD:
            answered = _deny(f"the research guard could not read this call ({error}), and a "
                             f"worker's or a planner's call it cannot read is refused "
                             f"({CITATION}).")
        else:
            answered = {}
    if answered:
        out.write(json.dumps(answered))
    return 0


# --- the worker definitions -------------------------------------------------


def check_definitions(agents: str = AGENTS, hooks_file: str = HOOKS) -> list[str]:
    """Every reason a shipped worker definition is refused; empty where all hold."""
    import _frontmatter as agent_files  # the one frontmatter reading, never a second one

    reasons: list[str] = []
    for name, admitted in sorted(DEFINITIONS.items()):
        path = os.path.join(agents, name)
        try:
            with open(path, encoding="utf-8") as handle:
                held = agent_files.frontmatter(handle.read())
        except (OSError, agent_files.Unreadable) as error:
            reasons.append(f"{name}: could not be read ({error}).")
            continue
        named = agent_files.tools_of(held)
        if named is None:
            reasons.append(f"{name} names no `tools`, and an agent naming none inherits every "
                           f"tool its session holds ({CITATION}).")
            continue
        if not named:
            reasons.append(f"{name}'s `tools` is empty, which a harness may read as every tool "
                           f"({CITATION}).")
            continue
        reasons += [f"{name}: `{tool}` is not a tool this worker may hold; it holds only "
                    f"{', '.join(admitted)} ({CITATION})." for tool in named if tool not in admitted]
        if "Bash" in named and not _guarded(hooks_file):
            reasons.append(f"{name} holds `Bash`, and the hooks file routes no shell call to "
                           f"`research.py guard`, so nothing holds what it runs ({CITATION}).")
        unrouted = [tool for tool in AGENT_TOOLS if not _guarded(hooks_file, tool)]
        if "Agent" in named and unrouted:
            reasons.append(f"{name} holds `Agent`, and the hooks file routes no agent call made "
                           f"as {', '.join(f'`{tool}`' for tool in unrouted)} to "
                           f"`research.py guard`, so nothing holds what it dispatches "
                           f"({CITATION}).")
    return reasons


def _guarded(hooks_file: str, tool: str = "Bash") -> bool:
    """Whether the hooks file routes every `PreToolUse` call of `tool` through the guard."""
    try:
        with open(hooks_file, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except (OSError, ValueError):
        return False
    entries = _block(_block(loaded).get("hooks")).get("PreToolUse")
    for entry in _items(entries):
        held = _block(entry)
        matcher = held.get("matcher")
        if not isinstance(matcher, str) or tool not in matcher.split("|"):
            continue
        listed = held.get("hooks")
        for one in _items(listed):
            args = _items(_block(one).get("args"))
            if [str(arg).rsplit("/", 1)[-1] for arg in args] == ["research.py", "guard"]:
                return True
    return False


# --- whether workers run ----------------------------------------------------


def _rung(estimate: str, ladder: list[float]) -> int | None:
    """The 1-based rung `estimate` stands on, or None where it is no number."""
    try:
        value = float(estimate)
    except ValueError:
        return None
    below = len([rung for rung in ladder if rung < value])
    return min(below + 1, len(ladder))


def decide(data: reader.Block, undeclared: list[str], point: str, estimate: str | None,
           web: bool, deeper: bool = False) -> reader.Block:
    """Whether workers run for this item, how many read code, and which other slices run.

    `deeper` is a deeper round, after the person chose a design question's option rejecting every
    proposal: workers run whatever the setting says, every code reader the cap admits, the tracker
    reader, the specification reader where a corpus is configured, and the web reader.
    """
    import config as reader

    if point not in POINTS:
        raise ResearchError(f"`{point}` is none of {', '.join(POINTS)} ({CITATION}).")
    if deeper:
        workers_deeper: list[reader.Value] = [{"slice": "code", "count": MAX_CODE},
                                              {"slice": "tracker"}]
        corpus_deeper = reader.as_block(data.get("spec_corpus"))
        if corpus_deeper and corpus_deeper.get("carrier") not in (None, "none"):
            workers_deeper.append({"slice": "spec"})
        workers_deeper.append({"slice": "web"})
        return {"mode": DEEPER, "point": point, "runs": True, "workers": workers_deeper,
                "estimate": estimate, "scripts": HERE,
                "reason": (f"a deeper round: the person chose the option rejecting every "
                           f"proposal, so workers run whatever `orchestration.research` states, "
                           f"{MAX_CODE} code reader(s), the tracker reader and the web reader the "
                           f"option's wording asked for ({CITATION} → A deeper round).")}
    if point != "implement":
        raise ResearchError(f"at `{point}` only a deeper round runs: the role asks before any "
                            f"item's research exists ({CITATION} → A deeper round).")

    orchestration = data.get("orchestration")
    stated = reader.as_block(orchestration).get("research") if isinstance(orchestration, dict) \
        else None
    held_back = [path for path in undeclared
                 if path in ("orchestration", "orchestration.research")]
    if held_back:
        mode, why = DEFAULT_MODE, (f"`{held_back[0]}` is a key the surface declares nowhere yet, "
                                   "so it resolves nothing and research stays in the role's window")
    elif stated is None:
        mode, why = DEFAULT_MODE, "the project states no `orchestration.research`"
    elif stated not in MODES:
        raise ResearchError(f"`orchestration.research` is {stated!r}, which is none of "
                            f"{', '.join(MODES)} ({CITATION}).")
    else:
        mode, why = str(stated), f"the project states `orchestration.research: {stated}`"
    answer: reader.Block = {"mode": mode, "point": point, "scripts": HERE}
    window = ("the research is done in the role's own window, and its plan, research and "
              "implementation plan are kept all the same")
    if mode == "none":
        answer.update({"runs": False, "reason": f"{why}; no worker runs, so {window} "
                                                f"({CITATION})."})
        return answer

    work_item = reader.as_block(data.get("work_item"))
    scale = reader.as_block(work_item.get("estimate"))
    values = scale.get("values")
    ladder = sorted(float(rung) for rung in values if isinstance(rung, (int, float))
                    and not isinstance(rung, bool)) if isinstance(values, list) else []
    rung = _rung(estimate, ladder) if estimate is not None and ladder else None
    code: int | None = None
    if rung is not None:
        half = len(ladder) // 2
        code = min(MAX_CODE, rung - half) if rung > half else 0
    if mode == "auto":
        if scale.get("carrier") in (None, "none") or not ladder:
            answer.update({"runs": False, "reason": (
                f"{why}, and the project carries no estimate ladder to scale by, so no worker "
                f"runs and {window} ({CITATION}).")})
            return answer
        if code is None:
            answer.update({"runs": False, "reason": (
                f"{why}, and the item carries no estimate that is a number, so no worker runs "
                f"and {window} ({CITATION}).")})
            return answer
        if code == 0:
            answer.update({"runs": False, "reason": (
                f"{why}, and the item's estimate stands in the lower half of the ladder, where "
                f"workers cost more than they save, so {window} ({CITATION}).")})
            return answer
    if not code:
        code = 1
    workers: list[reader.Value] = [{"slice": "code", "count": code}, {"slice": "tracker"}]
    corpus = reader.as_block(data.get("spec_corpus"))
    if corpus and corpus.get("carrier") not in (None, "none"):
        workers.append({"slice": "spec"})
    practices = reader.as_block(data.get("practices"))
    if practices.get("lookup", "web") != "never":
        workers.append({"slice": "practices"})
    if web:
        workers.append({"slice": "web"})
    answer.update({"runs": True, "workers": workers, "estimate": estimate,
                   "reason": f"{why}; {code} code reader(s) and the slices listed run "
                             f"({CITATION})."})
    return answer


# --- the documents ----------------------------------------------------------

FORM: dict[str, object] = {
    "brief": {
        "id": "w1, w2, ... unique within the plan",
        "slice": " | ".join(SLICES),
        "objective": "the one question this worker answers",
        "boundaries": "what is this worker's and what is another's: the files or areas for a "
                      "code reader, the operations for the tracker reader",
        "output": "the findings format below, which the worker returns as one JSON document",
    },
    "plan": {
        "format": FORMAT,
        "item": "the item, by identifier",
        "mode": " | ".join(PLAN_MODES) + ": `none` where the research is done in the role's "
                "own window, and then `workers` is empty; `deeper` for a deeper round, which "
                "names a code reader, the tracker reader and the web reader",
        "scripts": "the absolute path of the loaded plugin's scripts directory, "
                   "`${CLAUDE_PLUGIN_ROOT}/scripts`, as `research.py decide` prints it and "
                   "never an item tree's copy of it, which every brief names because a "
                   "worker's shell does not set CLAUDE_PLUGIN_ROOT",
        "skills_root": "the absolute path of the skills root, which every brief names so a "
                       "worker's script reads this project's configuration whatever directory "
                       "its shell starts in",
        "tree": "the absolute path of the tree the dispatching role stands in, which every "
                "brief names as the worker's working directory, since an entry made while a "
                "worker runs from another directory cuts its shell (schema.md § 10)",
        "workers": "one brief per worker, the fields above; a `practices` brief carries only "
                   "the general questions and the findings format, and names no item "
                   "(schema.md § 59)",
    },
    "findings": {
        "worker": "the brief's id",
        "findings": "a list of {what, where}: what was found, and the file and line, item, or "
                    "command and output it was read from",
        "unestablished": "a list of what the slice could not answer, each with why",
        "outside": "a list of one-line notes about what lies outside the slice, unfollowed",
    },
    "research": "Markdown: what the workers found, assembled by the role, naming every worker "
                "id in the plan, with each worker's unestablished items kept; in the role's own "
                "window, what the role read and what it could not establish. It states facts, "
                "each with the file and line it was read at; it copies out no code a line can "
                "cite, and argues no design, which is the implementation plan's",
    "rejection": "one JSON object: `question`, the design question as it was put; `options`, "
                 "each proposal it offered, as worded; `reason`, the person's reason, or null "
                 "where none was given",
    "outcome": "one JSON object carrying exactly one of: `options`, a list of {option, finding: "
               "{what, where}}, each option outside the rejected set and citing what this "
               "round's research found; or `dead_end`, {searched: the files, tracker queries and "
               "web questions this round ran, question: the question asking the person for the "
               "direction it is missing}",
    "implementation": "Markdown: the intended change, step by step, one step to a line opening "
                      "on its number (`1.`), each step naming `Files:` the files it writes and "
                      "`Check:` the check that shows it done; where § 59's step runs, a line "
                      "`Practices: <the note>` citing the practice note, and a step that departs "
                      "from a practice in it saying why; the steps § 43's ask carries where the "
                      "project asks for one. It cites the research and does not repeat it",
}

PLAN_KEYS = {"format", "item", "mode", "scripts", "skills_root", "tree", "workers"}
BRIEF_KEYS = {"id", "slice", "objective", "boundaries", "output"}


def validate_plan(value: object, item: str, root: str | None = None,
                  scripts_dir: str | None = None) -> dict[str, object]:
    """The research plan, held to the format whole; refused otherwise.

    Where `root` is given, the plan's tree must be that root: a worker handed another directory
    works from one an entry can cut its shell in (schema.md § 10). Where `scripts_dir` is given,
    which only a plan being written passes, the plan's scripts must be that directory: a plan kept
    under an earlier plugin location is still read, or the item's documents could not be.
    """
    plan = _block(value)
    if not plan:
        raise ResearchError(f"a research plan is one JSON object ({CITATION}).")
    extra = sorted(set(plan) - PLAN_KEYS)
    missing = sorted(PLAN_KEYS - set(plan))
    if extra or missing:
        raise ResearchError(f"the plan carries {extra or 'nothing extra'} and lacks "
                            f"{missing or 'nothing'} ({CITATION}).")
    if plan.get("format") != FORMAT or isinstance(plan.get("format"), bool):
        raise ResearchError(f"the plan is not `format: {FORMAT}` ({CITATION}).")
    if str(plan.get("item")) != item:
        raise ResearchError(f"the plan names item {plan.get('item')!r}, not {item} ({CITATION}).")
    mode = plan.get("mode")
    if mode not in PLAN_MODES:
        raise ResearchError(f"the plan's mode is none of {', '.join(PLAN_MODES)} ({CITATION}).")
    scripts = plan.get("scripts")
    if not isinstance(scripts, str) or not os.path.isabs(scripts) \
            or not os.path.isfile(os.path.join(scripts, "research.py")):
        raise ResearchError(f"the plan's scripts is not the absolute path of the plugin's scripts "
                            f"directory, which a worker's shell cannot resolve for itself "
                            f"({CITATION}).")
    if scripts_dir is not None and os.path.realpath(scripts) != os.path.realpath(scripts_dir):
        raise ResearchError(f"the plan's scripts is `{scripts}`, not the loaded plugin's scripts "
                            f"directory `{scripts_dir}`, the only one research.py guard admits "
                            f"a worker or the planner running a script from "
                            f"({CITATION} → What a brief carries).")
    skills_root = plan.get("skills_root")
    if not isinstance(skills_root, str) or not os.path.isabs(skills_root):
        raise ResearchError(f"the plan's skills_root is not an absolute path ({CITATION}).")
    tree = plan.get("tree")
    if not isinstance(tree, str) or not os.path.isabs(tree):
        raise ResearchError(f"the plan's tree is not an absolute path: every brief names the tree "
                            f"the dispatching role stands in as the worker's working directory "
                            f"({CITATION}; schema.md § 10).")
    if root is not None and os.path.realpath(tree) != os.path.realpath(root):
        raise ResearchError(f"the plan's tree {tree} is not the tree it is kept against, {root}: a "
                            f"worker works from the tree the dispatching role stands in "
                            f"({CITATION}; schema.md § 10).")
    workers = plan.get("workers")
    if not isinstance(workers, list):
        raise ResearchError(f"the plan's workers is not a list ({CITATION}).")
    if mode == DEFAULT_MODE and workers:
        raise ResearchError(f"the plan is `mode: {DEFAULT_MODE}`, where the research is done in "
                            f"the role's own window, and still names workers ({CITATION}).")
    if (mode in RUNNING or mode == DEEPER) and not workers:
        raise ResearchError(f"the plan names no worker ({CITATION}).")
    seen: set[str] = set()
    slices: list[str] = []
    for entry in workers:
        brief = _block(entry)
        ident = brief.get("id")
        if not isinstance(ident, str) or not WORKER_ID.fullmatch(ident) or ident in seen:
            raise ResearchError(f"a brief's id is not w1, w2, ... or repeats one ({CITATION}).")
        seen.add(ident)
        if set(brief) != BRIEF_KEYS:
            raise ResearchError(f"brief {ident} carries {sorted(brief)}, not "
                                f"{sorted(BRIEF_KEYS)} ({CITATION}).")
        for key in ("objective", "boundaries", "output"):
            text = brief.get(key)
            if not isinstance(text, str) or not text.strip():
                raise ResearchError(f"brief {ident} states no {key}: a vague brief is how "
                                    f"workers misread and duplicate each other ({CITATION}).")
        slice_name = brief.get("slice")
        if slice_name not in SLICES:
            raise ResearchError(f"brief {ident}'s slice is none of {', '.join(SLICES)} "
                                f"({CITATION}).")
        slices.append(str(slice_name))
    if slices.count("code") > MAX_CODE:
        raise ResearchError(f"the plan runs {slices.count('code')} code readers, past the cap of "
                            f"{MAX_CODE} ({CITATION}).")
    for name in SINGLE:
        if slices.count(name) > 1:
            raise ResearchError(f"the plan runs the {name} slice twice ({CITATION}).")
    if mode == DEEPER:
        absent = [name for name in DEEPER_SLICES if name not in slices]
        if absent:
            raise ResearchError(f"the plan is a deeper round's and runs no {', no '.join(absent)} "
                                f"slice: a deeper round reads past the first round's code, the "
                                f"tracker and the web the rejection option's wording named "
                                f"({CITATION} → A deeper round).")
    return plan


def _git(root: str, *args: str) -> str:
    try:
        done = subprocess.run(["git", "-C", root, *args], capture_output=True, check=False)
    except OSError as error:
        raise Unreadable(f"git could not be run: {error}") from error
    if done.returncode != 0:
        raise Unreadable(f"`git {' '.join(args)}` in {root} failed: "
                         f"{done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout.decode("utf-8", "replace").strip()


def binding(root: str) -> dict[str, str]:
    """The state of the tree the workers read: its head and what it holds beyond it (§ 44)."""
    import ledger  # § 44's binding, never a second one

    try:
        return {"head": ledger.head(root), "worktree": ledger.worktree_digest(root)}
    except ledger.Unreadable as error:
        raise Unreadable(str(error)) from error


def _hold(root: str, item: str, chosen: str) -> None:
    """Refuse a write into the item's directory from a session not holding its claim.

    ⛔ The directory is keyed by repository and item, so two sessions in one checkout share it,
    and the later write would replace the holder's documents silently (§ 10 → The session holding
    a claim). A dispatched planner's shell carries its parent's session, so it writes as the holder.
    """
    import holder  # noqa: PLC0415 -- the one reader of the holder record

    try:
        holder.guard_write(root, item, f"`research.py {chosen}`")
    except holder.HolderError as error:
        raise ResearchError(str(error)) from error


def _read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError as error:
        raise Unreadable(f"{path} could not be read: {error}") from error


def _plan_at(directory: str, item: str, root: str | None = None) -> dict[str, object]:
    loaded: object = json.loads(_read_text(os.path.join(directory, FILES["plan"])))
    return validate_plan(loaded, item, root)


def _reports_since(directory: str, root: str,
                   handbacks: str | None) -> list[tuple[str, dict[str, object]]]:
    import handback  # noqa: PLC0415 -- the hook that keeps a worker's findings

    if handbacks is None:
        store, repository = handback.store_of(root)
        handbacks = os.path.join(store, handback.SUBDIR, repository)
    since = os.path.getmtime(os.path.join(directory, FILES["plan"]))
    plan_kept: object = json.loads(_read_text(os.path.join(directory, FILES["plan"])))
    tree = _block(plan_kept).get("tree")
    found: list[tuple[str, dict[str, object]]] = []
    with contextlib.suppress(OSError):
        for name in sorted(os.listdir(handbacks)):
            path = os.path.join(handbacks, name)
            if not name.endswith(".json") or name.endswith(handback.RECORD) \
                    or os.path.getmtime(path) < since:
                continue
            try:
                loaded: object = json.loads(_read_text(path))
            except (Unreadable, ValueError):
                continue
            if isinstance(tree, str) and handback.record_of(path).get("tree") == tree:
                found.append((path, _block(loaded)))
    return found


def _standing_corrections(directory: str, root: str, handbacks: str | None) -> list[str]:
    import corrections

    try:
        record = corrections.load(os.path.join(directory, FILES[CORRECTIONS]))
    except corrections.CorrectionError as error:
        raise Unreadable(str(error)) from error
    held = corrections.standing(record)
    if not os.path.exists(os.path.join(directory, FILES["plan"])):
        return held
    known = corrections.quotes_of(record)
    try:
        reports = _reports_since(directory, root, handbacks)
    except Exception:
        return held
    for path, report in reports:
        for one in _items(report.get("corrections")):
            old = _block(one).get("old")
            if old not in known:
                held.append(f"reported in {path} and not kept: {str(old)[:80]!r} (recorded with "
                            "another quote, it carries this one as `reported`)")
    return held


def _unkept(ids: list[str], directory: str, root: str, handbacks: str | None) -> list[str]:
    """Each worker id with no kept hand-back since the plan, or whose kept report changed since.

    ⛔ A worker's findings are kept by the hand-back hook (§ 45), so research a role assembles
    is held to them: only reports kept after the plan, from the tree the plan names, count, since
    worker ids repeat across items and trees do not.
    """
    import handback  # noqa: PLC0415 -- the hook that keeps a worker's findings

    try:
        reports = _reports_since(directory, root, handbacks)
    except (Unreadable, ValueError, OSError):
        raise
    except Exception as error:  # noqa: BLE001 -- an unresolved store keeps nothing
        return [f"the store the hand-back hook keeps reports in could not be resolved "
                f"({error})"]
    found: dict[str, str | None] = {}
    for path, report in reports:
        worker = report.get("worker")
        if isinstance(worker, str) and worker in ids \
                and (worker not in found or found[worker] is not None):
            found[worker] = handback.verify(path) if handback.has_record(path) \
                else f"{path} carries no record of its hand-back"
    return [f"{ident}: {found[ident]}" if found.get(ident) else f"{ident}: no kept hand-back"
            for ident in ids if ident not in found or found[ident] is not None]


def write(directory: str, root: str, item: str, kind: str, text: str,
          note: str | None = None, person: bool | None = False,
          handbacks: str | None = None,
          removes: tuple[str, ...] = PASS_DOCUMENTS,
          suite: reader.Block | None = None,
          source: str | None = None) -> dict[str, object]:
    """Keep one document, in the order § 47 states, and refuse what the order forbids.

    `note` is where § 59's practice note for the item is kept, where that step runs, and None
    where it does not: an implementation plan is written from the practices, so it is refused
    before the note is kept and where it does not cite it.

    `person` is § 7's route for the item: True where it is the person's to write by hand, and
    None where the route went unread. ⛔ The plan is the implementing leg's first write, so a plan
    for the person's item is refused here -- the one place the leg cannot be entered past -- and
    so is one whose route went unread. A test plan is refused on the same two grounds, since no
    design stage runs for such an item.

    `suite` is what `test_plan.suite_of` answers, which a test plan is held to.
    """
    if kind not in KINDS:
        raise ResearchError(f"`{kind}` is none of {', '.join(KINDS)} ({CITATION}).")
    if kind in ("plan", "tests") and person is not False:
        owed = "plan" if kind == "plan" else "test plan"
        raise ResearchError(
            f"item {item} is routed to the person, who writes it by hand, so the implementing "
            f"leg is not entered and no {owed} is kept (§ 7)." if person else
            f"whether item {item} is routed to the person went unread, so no {owed} is kept until "
            "it is read (§ 7)."
        )
    if not text.strip():
        raise ResearchError(f"the {kind} document is empty ({CITATION}).")
    if kind == "plan":
        try:
            loaded: object = json.loads(text)
        except ValueError as error:
            raise ResearchError(f"the plan is not JSON ({error}) ({CITATION}).") from error
        validate_plan(loaded, item, root, scripts_dir=HERE)
        # A new plan is a new pass: what an earlier pass assembled describes another plan.
        cleared = [name for name in KEPT_ACROSS if name in removes]
        if cleared:
            raise ResearchError(f"keeping a new plan would remove the rejected-set record, the "
                                f"record of corrections, the record of what stands or the record of "
                                f"choices ({', '.join(cleared)}), which the round "
                                f"keeping that plan is steered by ({CITATION}).")
        _freeze(directory, item, None)
        for name in removes:
            with contextlib.suppress(FileNotFoundError):
                os.remove(os.path.join(directory, FILES[name]))
        _replace(os.path.join(directory, FILES["binding"]), json.dumps(binding(root)))
        _replace(os.path.join(directory, FILES["plan"]), text)
        drop_draft(directory, source)
        return {"item": item, "kept": "plan", "path": os.path.join(directory, FILES["plan"])}
    if not os.path.exists(os.path.join(directory, FILES["plan"])):
        raise ResearchError(f"no plan is kept for item {item}: the plan is written before any "
                            f"worker is dispatched, and before the {kind} document ({CITATION}).")
    plan = _plan_at(directory, item, root)
    if kind == "research":
        before: object = json.loads(_read_text(os.path.join(directory, FILES["binding"])))
        then, now = _block(before), binding(root)
        moved = [part for part in ("head", "worktree") if then.get(part) != now.get(part)]
        if moved:
            raise ResearchError(
                f"the tree's {' and '.join(moved)} changed between the plan and the research, so "
                f"something wrote while the workers ran, and no worker writes ({CITATION}). Read "
                "the tree's status, put back what was written, and run the research again.")
        workers = plan.get("workers")
        ids = [str(_block(entry).get("id")) for entry in workers] if isinstance(workers, list) \
            else []
        silent = [ident for ident in ids if not re.search(rf"\b{ident}\b", text)]
        if silent:
            raise ResearchError(f"the research names no findings for {', '.join(silent)}: a "
                                f"worker whose answer is not kept is a silence ({CITATION}).")
        if ids:
            unkept = _unkept(ids, directory, root, handbacks)
            if unkept:
                raise ResearchError(f"the research is assembled from findings the hand-back hook "
                                    f"did not keep, or kept and that changed since: "
                                    f"{'; '.join(unkept)} (schema § 45 → A critic's report is "
                                    "kept as it is handed back).")
    if kind == "implementation" and not os.path.exists(os.path.join(directory,
                                                                    FILES["research"])):
        raise ResearchError(f"no research is kept for item {item}: the implementation plan is "
                            f"written from the research ({CITATION}).")
    if kind == "implementation":
        reasons = step_reasons(text)
        if reasons:
            raise ResearchError(f"the implementation plan {'; '.join(reasons)}: each step names "
                                f"the files it writes and the check that shows it done, so an "
                                f"executor at another level follows it ({CITATION}).")
        left = _choices_left_out(directory, text)
        if left:
            raise ResearchError(f"the implementation plan names no {', '.join(left)}: each choice "
                                f"taken without asking is named in the plan by its id, so the plan "
                                f"is written with the option taken ({CITATION}).")
    if kind in ("implementation", "tests"):
        waiting = _standing_corrections(directory, root, handbacks)
        if waiting:
            raise ResearchError(f"the item's own text was found wrong and is neither corrected nor "
                                f"left as it is by the person, so the plan would be written against "
                                f"text known to be wrong: {'; '.join(waiting)} (schema § 47 → A "
                                "correction to the item's own text).")
    if kind == "implementation" and note is not None:
        if not os.path.isfile(note):
            raise ResearchError(f"no practice note is kept for item {item}: the practices are "
                                f"read as part of the research, and the implementation plan is "
                                f"written from them ({CITATION}; schema.md § 59).")
        if not PRACTICES_LINE.search(text):
            raise ResearchError(f"the implementation plan cites no practice note: a line "
                                f"`Practices: <the note>` says which practices its design was "
                                f"read against ({CITATION}; schema.md § 59).")
        waiting = _unanswered(note)
        if waiting:
            raise ResearchError(f"the implementation plan waits for the person: "
                                f"{'; '.join(waiting)}. Return each as a question with both "
                                f"texts, and keep the note again with the `answer` "
                                f"({CITATION}; schema.md § 59).")
    answer: dict[str, object] = {"item": item, "kept": kind}
    if kind == "tests":
        _hold_tests(directory, item, text, suite)
        answer["waiting"] = _freeze(directory, item, text)
    path = os.path.join(directory, FILES[kind])
    _replace(path, text)
    drop_draft(directory, source, last=kind == "tests")
    answer["path"] = path
    return answer


def _choices_left_out(directory: str, plan: str) -> list[str]:
    import choices

    try:
        return choices.unnamed(choices.load(os.path.join(directory, FILES[CHOICES])), plan)
    except choices.Unreadable as error:
        raise Unreadable(str(error)) from error


def _named_only(shown: reader.Block) -> dict[str, object]:
    return {name: value for name, value in shown.items() if name != "id"}


def _freeze(directory: str, item: str, text: str | None) -> list[object]:
    import config as reader
    import frozen
    import test_plan

    new: reader.Block | None = None
    if text is not None:
        loaded: object = json.loads(text)
        new = reader.as_block(reader.as_value(loaded))
    try:
        old = _document(directory, "tests")
        if new is None and old is None:
            return []
        record = frozen.freeze(directory, item, old, new)
        return [_named_only(change.shown()) for change in
                frozen.plan_changes(record, new, _document(directory, "condition"))] \
            if new is not None else []
    except test_plan.Unreadable as error:
        raise Unreadable(str(error)) from error


def _hold_tests(directory: str, item: str, text: str, suite: reader.Block | None) -> None:
    import config as reader
    import test_plan

    if not os.path.exists(os.path.join(directory, FILES["implementation"])):
        raise ResearchError(f"no implementation plan is kept for item {item}: the test plan is "
                            f"written last in the design stage ({CITATION}).")
    condition = _document(directory, "condition")
    if condition is None:
        raise ResearchError(f"no condition is kept for item {item}: `research.py condition` keeps "
                            f"the criteria first, so one the test plan leaves out can be named "
                            f"({CITATION}).")
    if suite is None:
        raise ResearchError(f"whether the project has an end-to-end suite was not read "
                            f"({CITATION}).")
    try:
        loaded: object = json.loads(text)
    except ValueError as error:
        raise ResearchError(f"the test plan is not JSON ({error}) ({CITATION}).") from error
    try:
        test_plan.validate(reader.as_value(loaded), test_plan.validate_condition(condition, item),
                           suite)
    except test_plan.PlanError as error:
        raise ResearchError(str(error)) from error


def _document(directory: str, name: str) -> reader.Block | None:
    import config as reader

    path = os.path.join(directory, FILES[name])
    if not os.path.exists(path):
        return None
    try:
        loaded: object = json.loads(_read_text(path))
    except ValueError as error:
        raise Unreadable(f"{path} is not JSON: {error}") from error
    value = reader.as_value(loaded)
    if not isinstance(value, dict):
        raise Unreadable(f"{path} holds no JSON object")
    return value


def keep_condition(directory: str, root: str, item: str, condition: str, texts: list[str],
                   scope: str, held: reader.Block | None,
                   contract: str | None) -> dict[str, object]:
    import test_plan

    try:
        document = test_plan.condition_of(item, condition, texts)
    except test_plan.PlanError as error:
        raise ResearchError(str(error)) from error
    if held is not None:
        apart = test_plan.differs(document, held)
        if apart:
            raise ResearchError(f"a ledger is kept for item {item} and states other criteria: "
                                f"{'; '.join(apart)} ({CITATION}; schema.md § 44).")
    elif scope != "none":
        _hold_contract(root, contract)
    _replace(os.path.join(directory, FILES["condition"]),
             json.dumps(document, indent=2, ensure_ascii=False))
    return {"item": item, "kept": "condition", "criteria": document["criteria"],
            "path": os.path.join(directory, FILES["condition"])}


def _hold_contract(root: str, contract: str | None) -> None:
    import config as reader
    import critic
    import ledger

    if contract is None:
        raise ResearchError(f"the project keeps a ledger, so the contract critic reads the "
                            f"criteria before they are kept: hand its findings over with "
                            f"`--contract` ({CITATION}; schema.md § 45).")
    try:
        findings = critic.load(contract)
        if findings.get("use") != "contract":
            raise ResearchError(f"{contract} is the critic's `{findings.get('use')}` use, not its "
                                f"`contract` use ({CITATION}; schema.md § 45).")
        tallied = critic.tally(findings, root)
    except (critic.Unreadable, ledger.Unreadable) as error:
        raise Unreadable(str(error)) from error
    counted, stale = reader.as_blocks(tallied.get("counted")), reader.as_blocks(
        tallied.get("stale"))
    if counted:
        raise ResearchError(f"the contract critic showed criteria that cannot be read, which is "
                            f"the person's to settle: "
                            f"{'; '.join(reader.as_text(one.get('claim')) for one in counted)} "
                            f"({CITATION}; schema.md § 45).")
    unrun = [reader.as_text(one.get("id")) for one in reader.as_blocks(tallied.get("unreproduced"))
             if one.get("why") == "probe not run"]
    if unrun:
        raise ResearchError(f"the contract critic's probes for {', '.join(unrun)} were never run, "
                            f"so whether they count is unread: run `critic.py reproduce` first "
                            f"({CITATION}; schema.md § 45).")
    if stale:
        raise ResearchError(f"the contract critic's probes ran at another state of the tree, so "
                            f"none of them counts yet: reproduce them again ({CITATION}; "
                            f"schema.md § 45).")


def record_scenarios(directory: str, root: str, item: str, branch: str, suite: reader.Block,
                     tracker: corrections.Tracker | None = None) -> dict[str, object]:
    import frozen
    import test_plan

    plan = _document(directory, "tests")
    if plan is None:
        raise ResearchError(f"no test plan is kept for item {item}, so no scenario is planned "
                            f"({CITATION}).")
    try:
        record = test_plan.record_of(root, item, branch, plan, suite)
        frozen.record_texts(directory, root, frozen.hold_recording(
            directory, root, item, suite, branch, tracker), suite, branch)
    except (test_plan.PlanError, frozen.FrozenError) as error:
        raise ResearchError(str(error)) from error
    except test_plan.Unreadable as error:
        raise Unreadable(str(error)) from error
    path = os.path.join(directory, FILES["scenarios"])
    _replace(path, json.dumps(record, indent=2, ensure_ascii=False))
    return {"item": item, "kept": "scenarios", "files": record["files"], "path": path}


def _unanswered(note: str) -> list[str]:
    import practices

    try:
        open_ones = practices.open_conflicts(practices.kept(note))
    except practices.Unreadable as error:
        raise Unreadable(str(error)) from error
    return [f"the practice `{one.get('entry')}` contradicts the {one.get('against')} at "
            f"{one.get('where')}, which says `{one.get('says')}`" for one in open_ones]


def step_reasons(text: str) -> list[str]:
    """Every way an implementation plan's steps fall short of the form; empty where all hold."""
    steps = [(match.group(1), line) for line in text.splitlines()
             if (match := STEP.match(line)) is not None]
    if not steps:
        return ["names no step: a step is a line opening on its number, as `1.`"]
    reasons: list[str] = []
    for number, line in steps:
        missing = [name for name, pattern in (("no file", STEP_FILES), ("no check", STEP_CHECK))
                   if not pattern.search(line)]
        if missing:
            reasons.append(f"step {number} names {' and '.join(missing)} "
                           f"(`Files:` and `Check:`)")
    return reasons


def read(directory: str, root: str, item: str,
         handbacks: str | None = None) -> dict[str, object]:
    """Which documents are kept for the item, and whether the tree still descends from theirs.

    The tree moving forward from the commit the plan was kept at is the work itself, so it
    is reported under `moved` and the documents still hold: the work, a return and a resumed
    window start from them. ⛔ A head that does not descend from that commit — the branch cut
    again, rewritten or reset — is `stale`, and the documents do not hold: they outlive the
    tree, so a later pass would otherwise start from research about a tree that is not there.

    `missing` names what is not kept, `disagrees` each criterion the test plan and the kept
    condition do not state alike, and `scenarios` where the planned scenarios stand against their
    record. `waiting` names each change to the test plan that no answer settles, read
    without the item's comments: `changed` is the reading that holds the work. Neither decides whether the documents hold.
    """
    import test_plan

    kept = {kind: os.path.exists(os.path.join(directory, FILES[kind])) for kind in KINDS}
    answer: dict[str, object] = {"item": item, "directory": directory}
    for kind in KINDS:
        answer[kind] = os.path.join(directory, FILES[kind]) if kept[kind] else None
    moved: list[str] = []
    stale = False
    if kept["plan"]:
        _plan_at(directory, item)
        before: object = json.loads(_read_text(os.path.join(directory, FILES["binding"])))
        then, now = _block(before), binding(root)
        moved = [part for part in ("head", "worktree") if then.get(part) != now.get(part)]
        stale = "head" in moved and not _descends(root, str(then.get("head")))
    condition, tests = _document(directory, "condition"), _document(directory, "tests")
    answer["condition"] = None if condition is None \
        else os.path.join(directory, FILES["condition"])
    missing = [name for name in ("plan", "research", "implementation") if not kept[name]]
    missing.extend(name for name, held in (("condition", condition), ("tests", tests))
                   if held is None)
    disagrees = test_plan.differs(condition, tests) \
        if condition is not None and tests is not None else []
    try:
        answer["scenarios"] = {"state": test_plan.NONE_PLANNED, "files": []} if tests is None \
            else test_plan.scenario_state(root, tests, _document(directory, "scenarios"))
    except test_plan.Unreadable as error:
        raise Unreadable(str(error)) from error
    answer["waiting"] = _waiting(directory, root, item, condition)
    answer["moved"] = moved
    answer["stale"] = stale
    answer["missing"] = missing
    answer["disagrees"] = disagrees
    answer["corrections"] = _standing_corrections(directory, root, handbacks)
    answer["holds"] = not missing and not disagrees and not stale and not answer["corrections"]
    return answer


def _waiting(directory: str, root: str, item: str, condition: object) -> list[object]:
    import frozen
    import test_plan

    if condition is None:
        return []
    try:
        held = frozen.reading(directory, root, item, {"stated": False}, None, answered=False)
        return [_named_only(change.shown()) for change in held.waiting]
    except test_plan.Unreadable as error:
        raise Unreadable(str(error)) from error


def _descends(root: str, commit: str) -> bool:
    """Whether the tree's head descends from `commit`; False where the commit is unknown."""
    if not SHA.fullmatch(commit):
        return False
    try:
        done = subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", commit, "HEAD"],
                              capture_output=True, check=False)
    except OSError as error:
        raise Unreadable(f"git could not be run: {error}") from error
    return done.returncode == 0


class PracticesRefused(Exception):
    """§ 59's step could not say where its note is: a source matching no file, by name."""


def _note(resolved: reader.Config, root: str, item: str) -> str | None:
    """Where § 59's note for the item is kept where that step runs, and None where it does not."""
    import practices

    try:
        if practices.decide(resolved, root).get("runs") is not True:
            return None
        return practices.store_path(resolved, root, item)
    except practices.PracticeError as error:
        raise PracticesRefused(str(error)) from error
    except practices.Unreadable as error:
        raise Unreadable(str(error)) from error


# --- the rejected-set record ------------------------------------------------


def session_dir(store: str, root: str, role: str, session: str) -> str:
    """Where a role asking before any item's research exists keeps its rejected-set record."""
    import ledger

    for name, value in (("role", role), ("session", session)):
        if not IDENTIFIER.fullmatch(value):
            raise ResearchError(f"the {name} {value!r} is not an identifier a directory can be "
                                f"named for ({CITATION}).")
    try:
        repository = ledger.repository_key(root)
    except ledger.Unreadable as error:
        raise Unreadable(str(error)) from error
    return os.path.join(store, SUBDIR, repository, f"session-{role}-{session}")


def normalised(text: str) -> str:
    """An option's text with case and whitespace normalised, the form two options are matched in."""
    return " ".join(text.split()).casefold()


def load_record(directory: str) -> dict[str, object]:
    """The rejected-set record kept in `directory`, or an empty one where none is kept."""
    path = os.path.join(directory, FILES[REJECTED])
    if not os.path.exists(path):
        return {"format": FORMAT, "rounds": []}
    try:
        loaded: object = json.loads(_read_text(path))
    except ValueError as error:
        raise Unreadable(f"{path} is not JSON: {error}") from error
    record = _block(loaded)
    if not isinstance(record.get("rounds"), list):
        raise Unreadable(f"{path} carries no list of rounds")
    return record


def _rounds(record: dict[str, object]) -> list[dict[str, object]]:
    rounds = record.get("rounds")
    return [_block(entry) for entry in rounds] if isinstance(rounds, list) else []


def rejected_options(record: dict[str, object]) -> list[str]:
    """Every option the person rejected, in every round, as worded when it was rejected."""
    found: list[str] = []
    for entry in _rounds(record):
        for one in _items(entry.get("rejected")):
            option = _block(one).get("option")
            if isinstance(option, str):
                found.append(option)
    return found


def reject(directory: str, text: str, now: float | None = None) -> dict[str, object]:
    """Keep the options a design question's rejection turned down, as a new round."""
    try:
        loaded: object = json.loads(text)
    except ValueError as error:
        raise ResearchError(f"the rejection is not JSON ({error}) ({CITATION}).") from error
    given = _block(loaded)
    question, reason = given.get("question"), given.get("reason")
    listed = _items(given.get("options"))
    options = [one for one in listed if isinstance(one, str) and one.strip()]
    if not isinstance(question, str) or not question.strip():
        raise ResearchError(f"the rejection names no question ({CITATION} → A deeper round).")
    if not options or len(options) != len(listed):
        raise ResearchError(f"the rejection names no option it turned down ({CITATION} → A "
                            f"deeper round).")
    if reason is not None and not isinstance(reason, str):
        raise ResearchError(f"the rejection's reason is neither text nor null ({CITATION}).")
    record = load_record(directory)
    rounds = _rounds(record)
    if rounds and rounds[-1].get("outcome") is None:
        raise ResearchError(f"the last round's outcome is not kept: a rejection answers a "
                            f"question a round put, so the round's outcome is kept first "
                            f"({CITATION} → A deeper round).")
    rounds.append({"question": question, "at": now if now is not None else datetime.datetime.now(
        datetime.timezone.utc).timestamp(),
        "rejected": [{"option": one, "reason": reason or None} for one in options],
        "outcome": None, "answer": None})
    record["rounds"] = rounds
    _replace(os.path.join(directory, FILES[REJECTED]), json.dumps(record, indent=2,
                                                                 ensure_ascii=False))
    return {"kept": REJECTED, "round": len(rounds), "rejected": rejected_options(record),
            "path": os.path.join(directory, FILES[REJECTED])}


def _since(path: str, since: float) -> bool:
    """Whether `path` exists and was written at or after `since`."""
    return os.path.exists(path) and os.path.getmtime(path) >= since


def _round_reports(handbacks: str | None, since: float) -> str | None:
    """What the workers' reports kept since `since` say, normalised, or None where none is kept."""
    if handbacks is None:
        return None
    found: list[str] = []
    with contextlib.suppress(OSError):
        for name in sorted(os.listdir(handbacks)):
            path = os.path.join(handbacks, name)
            if name.endswith(".json") and not name.endswith(".record.json") \
                    and _since(path, since):
                found.append(_read_text(path))
    return normalised("\n".join(found)) if found else None


def _phrase_in(phrase: str, text: str) -> bool:
    """Whether the normalised `phrase` stands in the normalised `text` as whole words."""
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text) is not None


def outcome(directory: str, text: str, research: str | None,
            handbacks: str | None = None) -> dict[str, object]:
    """Hold a deeper round's outcome to the rejected set, and keep it on the round.

    `research` is the research document this round kept, where the role keeps one: the round
    then holds only once a `mode: deeper` plan and the research were kept after the rejection, and
    each option's finding is held to that research. Where the role asks before any item's research
    exists, `research` is None and `handbacks` is where the workers' reports are kept: the round
    holds only once a report was kept after the rejection, and each finding is held to those.
    """
    try:
        loaded: object = json.loads(text)
    except ValueError as error:
        raise ResearchError(f"the outcome is not JSON ({error}) ({CITATION}).") from error
    given = _block(loaded)
    record = load_record(directory)
    rounds = _rounds(record)
    if not rounds or rounds[-1].get("outcome") is not None:
        raise ResearchError(f"no rejection awaits an outcome: a deeper round starts from the "
                            f"person's choice of the option rejecting every proposal ({CITATION} "
                            f"→ A deeper round).")
    current = rounds[-1]
    at = current.get("at")
    since = float(at) if isinstance(at, (int, float)) else float("inf")
    if research is not None:
        plan_path = os.path.join(directory, FILES["plan"])
        kept_plan: object = None
        if os.path.exists(plan_path):
            kept_plan = json.loads(_read_text(plan_path))
        mode = _block(kept_plan).get("mode")
        if mode != DEEPER or not _since(plan_path, since):
            raise ResearchError(f"no `mode: {DEEPER}` plan was kept after this round's rejection, "
                                f"so no deeper round ran ({CITATION} → A deeper round).")
        if not _since(research, since):
            raise ResearchError(f"the research was kept before this round's rejection, so the "
                                f"round's findings are not in it ({CITATION} → A deeper round).")
        body = normalised(_read_text(research))
    else:
        reports = _round_reports(handbacks, since)
        if reports is None:
            raise ResearchError(f"no worker's report was kept after this round's rejection, so no "
                                f"deeper round ran ({CITATION} → A deeper round).")
        body = reports
    turned_down = {normalised(option): option for option in rejected_options(record)}
    options, dead_end = _items(given.get("options")), given.get("dead_end")
    if options and dead_end:
        raise ResearchError(f"the outcome both offers options and names a dead end; it is one of "
                            f"the two ({CITATION} → A deeper round).")
    if not options and not dead_end:
        raise ResearchError(f"the outcome offers no option outside the rejected set and names no "
                            f"dead end ({CITATION} → A deeper round).")
    for entry in options:
        one = _block(entry)
        option, finding = one.get("option"), _block(one.get("finding"))
        if not isinstance(option, str) or not option.strip():
            raise ResearchError(f"an option of the outcome carries no text ({CITATION}).")
        if normalised(option) in turned_down:
            raise ResearchError(f"the option {option!r} is the rejected "
                                f"{turned_down[normalised(option)]!r} again: a round never "
                                f"offers a rejected option, reworded or not ({CITATION} → A "
                                f"deeper round).")
        what, where = finding.get("what"), finding.get("where")
        if not isinstance(what, str) or not what.strip() \
                or not isinstance(where, str) or not where.strip():
            raise ResearchError(f"the option {option!r} cites no finding from this round's "
                                f"research: each new option names what was found and where "
                                f"({CITATION} → A deeper round).")
        if normalised(where) not in body:
            raise ResearchError(f"the option {option!r} cites {where!r}, which nothing this round "
                                f"kept names ({CITATION} → A deeper round).")
    if not options:
        end = _block(dead_end)
        listed = _items(end.get("searched"))
        searched = [one for one in listed if isinstance(one, str) and one.strip()]
        question = end.get("question")
        if not searched or len(searched) != len(listed):
            raise ResearchError(f"the dead end names no search it ran: an honest dead end says "
                                f"what was read — files, tracker queries, web questions "
                                f"({CITATION} → A deeper round).")
        if not isinstance(question, str) or not question.strip():
            raise ResearchError(f"the dead end puts no question asking the person for the "
                                f"direction it is missing ({CITATION} → A deeper round).")
        asked = normalised(question)
        offered = [option for key, option in turned_down.items() if _phrase_in(key, asked)]
        if offered:
            raise ResearchError(f"the dead end's question offers the rejected {offered[0]!r} "
                                f"again ({CITATION} → A deeper round).")
    current["outcome"] = given
    record["rounds"] = rounds
    _replace(os.path.join(directory, FILES[REJECTED]), json.dumps(record, indent=2,
                                                                 ensure_ascii=False))
    return {"kept": "outcome", "round": len(rounds),
            "ends": "options" if options else "dead_end",
            "path": os.path.join(directory, FILES[REJECTED])}


def keep_answer(directory: str, option: str) -> dict[str, object]:
    """Keep the option the person chose after the last round, which may be one rejected before."""
    record = load_record(directory)
    rounds = _rounds(record)
    if not rounds or rounds[-1].get("outcome") is None:
        raise ResearchError(f"no round's outcome awaits an answer ({CITATION} → A deeper round).")
    if not option.strip():
        raise ResearchError(f"the answer names no option ({CITATION}).")
    rounds[-1]["answer"] = option
    record["rounds"] = rounds
    _replace(os.path.join(directory, FILES[REJECTED]), json.dumps(record, indent=2,
                                                                 ensure_ascii=False))
    return {"kept": "answer", "round": len(rounds), "answer": option}


def rejected_read(directory: str) -> dict[str, object]:
    """The record read back: every option rejected, every answer chosen, and each round."""
    record = load_record(directory)
    rounds = _rounds(record)
    chosen = [str(entry.get("answer")) for entry in rounds if isinstance(entry.get("answer"), str)]
    chosen_keys = {normalised(one) for one in chosen}
    return {"kept": bool(rounds), "rejected": rejected_options(record),
            "chosen_later": [one for one in rejected_options(record)
                             if normalised(one) in chosen_keys],
            "answers": chosen, "rounds": rounds,
            "awaits": ("outcome" if rounds and rounds[-1].get("outcome") is None else
                       "answer" if rounds and rounds[-1].get("answer") is None else None)}


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    value: object = getattr(args, name, None)
    return value if isinstance(value, str) else None


def _texts(args: argparse.Namespace, name: str) -> list[str]:
    value: object = getattr(args, name, None)
    return [one for one in _items(value) if isinstance(one, str)]


def _ledger_of(resolved: reader.Config, root: str, item: str) -> reader.Block | None:
    import ledger

    try:
        path = ledger.path_for(resolved, root, item)
        return ledger.load(path, item) if os.path.exists(path) else None
    except ledger.Unreadable as error:
        raise Unreadable(str(error)) from error


def _print(answer: object) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    sub = parser.add_subparsers(dest="operation")
    one = sub.add_parser("decide", help="whether workers run for this item, and which")
    one.add_argument("--point", required=True, choices=POINTS)
    one.add_argument("--estimate")
    one.add_argument("--web", action="store_true")
    one.add_argument("--deeper", action="store_true",
                     help="a deeper round, after every proposal of a design question is rejected")
    sub.add_parser("form", help="the brief, findings and document formats")
    sub.add_parser("agent", help="hold each shipped worker definition's tool list")
    sub.add_parser("guard", help="the PreToolUse arm, payload on stdin")
    for name, about in (("path", "where the item's research documents are kept"),
                        ("read", "which documents are kept, and whether they hold")):
        each = sub.add_parser(name, help=about)
        each.add_argument("--item", required=True)
        each.add_argument("--root", default=".")
    keep = sub.add_parser("write", help="keep one document: plan, research, implementation, tests")
    keep.add_argument("--item", required=True)
    keep.add_argument("--kind", required=True, choices=KINDS)
    keep.add_argument("--file", required=True)
    keep.add_argument("--root", default=".")
    criteria = sub.add_parser("condition", help="keep the criteria the test plan is held to")
    criteria.add_argument("--item", required=True)
    criteria.add_argument("--condition", required=True, choices=("acceptance", "outcome"))
    criteria.add_argument("--criterion", action="append", required=True,
                          help="a criterion as the item states it, once per criterion, in order")
    criteria.add_argument("--contract", help="the contract critic's findings, where a ledger is due")
    criteria.add_argument("--root", default=".")
    recorded = sub.add_parser("scenarios", help="record the planned scenarios by content")
    recorded.add_argument("--item", required=True)
    recorded.add_argument("--root", default=".")
    for name, about in (("changed", "what of the test plan and the scenarios changed with no go"),
                        ("ask-change", "the question about one change, for the question tool"),
                        ("answer-change", "keep the person's answer about one change"),
                        ("repair", "state a scenario edit that changes no step and no result")):
        each = sub.add_parser(name, help=about)
        each.add_argument("--item", required=True)
        each.add_argument("--root", default=".")
        if name in ("ask-change", "answer-change"):
            each.add_argument("--change", required=True, help="the id `changed` prints")
        if name == "repair":
            each.add_argument("--path", required=True)
        if name in ("ask-change", "repair"):
            each.add_argument("--why", required=True)
        if name == "answer-change":
            each.add_argument("--as", required=True, dest="chosen",
                              help="approved, kept or rejected")
            each.add_argument("--given", required=True, help="the person's words")
            each.add_argument("--by", required=True, help="who answered")
    for name, about in (("reject", "keep the options a design question's rejection turned down"),
                        ("outcome", "hold a deeper round's outcome to the rejected set"),
                        ("answer", "keep the option the person chose after a round"),
                        ("rejected", "the rejected-set record, read back")):
        each = sub.add_parser(name, help=about)
        scope = each.add_mutually_exclusive_group(required=True)
        scope.add_argument("--item")
        scope.add_argument("--role")
        each.add_argument("--session")
        each.add_argument("--root", default=".")
        if name in ("reject", "outcome"):
            each.add_argument("--file", required=True)
        if name == "answer":
            each.add_argument("--option", required=True)
    for name, about in (("correction", "keep what the research found wrong in the item's text"),
                        ("corrections", "every correction kept, and whose move each is"),
                        ("answer-correction", "keep the person's answer about one correction"),
                        ("write-corrections", "write onto the item every one that may be")):
        each = sub.add_parser(name, help=about)
        each.add_argument("--item", required=True)
        each.add_argument("--root", default=".")
        if name == "correction":
            each.add_argument("--file", required=True)
        if name == "answer-correction":
            each.add_argument("--id", required=True)
            each.add_argument("--as", required=True, dest="chosen",
                              help="proposed, own or declined")
            each.add_argument("--given", required=True, help="the person's words")
            each.add_argument("--by", required=True, help="who answered")
            each.add_argument("--text", help="the person's own text, with `--as own`")
        if name == "write-corrections":
            each.add_argument("--read", dest="digest",
                              help="the digest of a changed text, once it was read")
            for part in ("outcome", "acceptance"):
                each.add_argument(f"--{part}", help=f"the heading of the item's {part} section, as "
                                  "you read it; left out where the item has none")
    for name, about in (("choice", "hold one choice to the four lines, and keep it where all hold"),
                        ("choices", "every choice taken without asking"),
                        ("drop-choice", "take one choice off the list"),
                        ("read-choice", "keep the review's reading of one at this head"),
                        ("answer-choice", "keep what the person chose on one")):
        each = sub.add_parser(name, help=about)
        each.add_argument("--item", required=True)
        each.add_argument("--root", default=".")
        if name == "choice":
            each.add_argument("--file", required=True)
        if name in ("drop-choice", "read-choice", "answer-choice"):
            each.add_argument("--id", required=True)
        if name in ("drop-choice", "read-choice"):
            each.add_argument("--why", required=name == "drop-choice")
        if name == "read-choice":
            each.add_argument("--as", required=True, dest="chosen", help="holds or fails")
            each.add_argument("--line", help="the line that fails: subject, undecided, small, "
                                             "complete")
        if name == "answer-choice":
            each.add_argument("--option", required=True, help="the option the person chose")
            each.add_argument("--given", required=True, help="the person's words")
            each.add_argument("--by", required=True, help="who answered")
    drafted = sub.add_parser("draft", help="keep a planner's draft in the store, and say where")
    drafted.add_argument("--item", required=True)
    drafted.add_argument("--name", required=True)
    drafted.add_argument("--text", required=True)
    drafted.add_argument("--root", default=".")
    return parser


def _corrections(chosen: str, args: argparse.Namespace, resolved: reader.Config, item: str,
                 path: str) -> int:
    import corrections
    import _ports as port

    try:
        if chosen == "corrections":
            _print(corrections.report(corrections.load(path)))
            return 0
        tracker = port.Port(resolved)
        if chosen == "correction":
            given: object = json.loads(_read_text(_arg(args, "file") or ""))
            _print(corrections.add(path, resolved, item, corrections.body_of(tracker, item), given))
            return 0
        if chosen == "answer-correction":
            as_what = _arg(args, "chosen") or ""
            body = corrections.body_of(tracker, item) if as_what == corrections.OWN else None
            _print(corrections.answer(path, body, _arg(args, "id") or "", as_what,
                                      _arg(args, "given") or "", _arg(args, "by") or "",
                                      _arg(args, "text")))
            return 0
        came = corrections.write(path, tracker, resolved, item, _arg(args, "digest"),
                                 stated={name: _arg(args, name) for name in corrections.CONDITION})
    except corrections.CorrectionError as error:
        raise ResearchError(str(error)) from error
    _print(came)
    if came.get("moved") is True:
        return 3
    return 1 if any(came.get(name) for name in ("ask", "write", "gone")) else 0


def _choices(chosen: str, args: argparse.Namespace, item: str, root: str, directory: str) -> int:
    import approach
    import choices
    import ledger

    path, ident = os.path.join(directory, FILES[CHOICES]), _arg(args, "id") or ""
    try:
        if chosen == "choices":
            entries = choices.standing(choices.load(path))
            _print({"item": item, "choices": entries, "lines": choices.lines(entries)})
            return 0
        if chosen == "choice":
            given: object = json.loads(_read_text(_arg(args, "file") or ""))
            said = choices.take(path, item, given, rejected_options(load_record(directory)))
            _print(said)
            return 0 if said.get("kept") else 3
        if chosen == "drop-choice":
            _print(choices.drop(path, ident, _arg(args, "why") or ""))
            return 0
        head = ledger.head(root)
        if chosen == "read-choice":
            _print(choices.read_as(path, ident, _arg(args, "chosen") or "", head,
                                   _arg(args, "line"), _arg(args, "why")))
            return 0
        by = _arg(args, "by") or ""
        route = approach.names_the_route(by)
        if route:
            raise ResearchError(f"the answer is recorded as given by {by!r}, and `{route}` names the "
                                f"route rather than a person ({choices.CITATION}).")
        _print(choices.answer(path, ident, _arg(args, "option") or "", _arg(args, "given") or "",
                              by, head))
        return 0
    except choices.ChoiceError as error:
        raise ResearchError(str(error)) from error
    except (choices.Unreadable, ledger.Unreadable) as error:
        raise Unreadable(str(error)) from error


def _hold_not_a_choice(directory: str, words: str, within: bool = True) -> None:
    import choices

    try:
        choices.refuse_as_answer(os.path.join(directory, FILES[CHOICES]), words, within)
    except choices.ChoiceError as error:
        raise ResearchError(str(error)) from error
    except choices.Unreadable as error:
        raise Unreadable(str(error)) from error


def _changes(chosen: str, args: argparse.Namespace, resolved: reader.Config, item: str,
             root: str, directory: str) -> int:
    import frozen
    import _ports as port
    import test_plan

    suite, tracker = test_plan.suite_of(resolved), port.Port(resolved)
    try:
        held = frozen.reading(directory, root, item, suite, frozen.TreeFiles(root),
                              tracker=tracker)
        if chosen == "changed":
            said = frozen.report(item, held)
            _print(said)
            if said.get("holds") is not True:
                print(frozen.refusal(said), file=sys.stderr)
                return 1
            return 0
        if chosen == "ask-change":
            _print(frozen.ask(held, _arg(args, "change") or "", _arg(args, "why") or ""))
        elif chosen == "repair":
            _print(frozen.repair(directory, root, item, held, _arg(args, "path") or "",
                                 _arg(args, "why") or ""))
        else:
            _print(frozen.answer(directory, root, item, held, suite, tracker,
                                 _arg(args, "change") or "", _arg(args, "chosen") or "",
                                 _arg(args, "given") or "", _arg(args, "by") or "",
                                 configuration=resolved))
    except (frozen.FrozenError, test_plan.PlanError) as error:
        raise ResearchError(str(error)) from error
    except test_plan.Unreadable as error:
        raise Unreadable(str(error)) from error
    return 0


def main(argv: list[str]) -> int:
    if argv == ["guard"]:
        return hook(sys.stdin)
    parser = build_parser()
    args = parser.parse_args(argv)
    chosen = _arg(args, "operation")
    if chosen == "form":
        import choices
        import corrections
        import test_plan

        _print({**FORM, "correction": corrections.FORM, "choice": choices.FORM,
                "condition": "written by `research.py condition` and by nothing else: the "
                             "item's criteria, numbered c1, c2, ...",
                "tests": test_plan.FORM})
        return 0
    if chosen == "agent":
        reasons = check_definitions()
        _print({"holds": not reasons, "refused": reasons})
        return 0 if not reasons else 1
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    import config as reader
    import ledger  # § 11's record store, never a second one

    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        if chosen == "decide":
            web: object = getattr(args, "web", False)
            deeper: object = getattr(args, "deeper", False)
            decided = decide(resolved.data, resolved.undeclared(), _arg(args, "point") or "",
                             _arg(args, "estimate"), web is True, deeper is True)
            if decided.get("runs") is True:
                decided["skills_root"] = os.path.abspath(resolved.skills_root)
            _print(decided)
            return 0 if decided.get("runs") is True else 3
        if chosen in ("reject", "outcome", "answer", "rejected"):
            root = os.path.abspath(_arg(args, "root") or ".")
            store = ledger.record_store(resolved, root)
            item_given = _arg(args, "item")
            if item_given is not None:
                directory = item_dir(store, root, item_given)
                if chosen != "rejected":
                    _hold(root, item_given, chosen)
            else:
                session = _arg(args, "session")
                if session is None:
                    raise ResearchError(f"a record kept against a role names the session too: "
                                        f"--role and --session ({CITATION} → A deeper round).")
                directory = session_dir(store, root, _arg(args, "role") or "", session)
            if chosen == "reject":
                _print(reject(directory, _read_text(_arg(args, "file") or "")))
            elif chosen == "outcome":
                research = os.path.join(directory, FILES["research"]) \
                    if item_given is not None else None
                import handback  # noqa: PLC0415 -- where a worker's report is kept

                try:
                    kept_in, repository = handback.store_of(root)
                    reports: str | None = os.path.join(kept_in, handback.SUBDIR, repository)
                except Exception:  # noqa: BLE001 -- an unresolved store keeps no report
                    reports = None
                _print(outcome(directory, _read_text(_arg(args, "file") or ""), research,
                               reports))
            elif chosen == "answer":
                _hold_not_a_choice(directory, _arg(args, "option") or "")
                _print(keep_answer(directory, _arg(args, "option") or ""))
            else:
                _print(rejected_read(directory))
            return 0
        item = _arg(args, "item") or ""
        root = os.path.abspath(_arg(args, "root") or ".")
        directory = item_dir(ledger.record_store(resolved, root), root, item)
        if chosen == "path":
            _print({"item": item, "directory": directory})
            return 0
        if chosen in ("draft", "write", "condition", "scenarios", "correction",
                      "answer-correction", "write-corrections", "answer-change", "repair", "choice",
                      "drop-choice", "read-choice", "answer-choice"):
            _hold(root, item, chosen)
        if chosen in ("answer-change", "answer-correction"):
            _hold_not_a_choice(directory, _arg(args, "given") or "", within=False)
        if chosen in ("choice", "choices", "drop-choice", "read-choice", "answer-choice"):
            return _choices(chosen, args, item, root, directory)
        if chosen in ("changed", "ask-change", "answer-change", "repair"):
            return _changes(chosen, args, resolved, item, root, directory)
        if chosen in ("correction", "corrections", "answer-correction", "write-corrections"):
            return _corrections(chosen, args, resolved, item,
                                os.path.join(directory, FILES[CORRECTIONS]))
        import test_plan

        if chosen == "condition":
            _print(keep_condition(directory, root, item, _arg(args, "condition") or "",
                                  _texts(args, "criterion"),
                                  reader.as_text(resolved.get("contract.scope")) or "none",
                                  _ledger_of(resolved, root, item), _arg(args, "contract")))
            return 0
        if chosen == "scenarios":
            import frozen
            import _ports as port

            try:
                branch = frozen.base_branch(root)
            except test_plan.Unreadable as error:
                raise Unreadable(str(error)) from error
            _print(record_scenarios(directory, root, item, branch, test_plan.suite_of(resolved),
                                    port.Port(resolved)))
            return 0
        if chosen == "draft":
            _print(draft(directory, _arg(args, "name") or "", _arg(args, "text") or ""))
            return 0
        if chosen == "write":
            import claim  # noqa: PLC0415 -- only a plan write reads the item's route

            person = claim.route_of(item, skills_root=resolved.skills_root,
                                    timeout=claim.ROUTE_TIMEOUT_SECONDS).person
            kind = _arg(args, "kind") or ""
            answer = write(directory, root, item, kind, _read_text(_arg(args, "file") or ""),
                           _note(resolved, root, item), person=person,
                           suite=test_plan.suite_of(resolved),
                           source=_arg(args, "file"))
            kept_ledger = _ledger_of(resolved, root, item) if kind == "tests" else None
            kept_tests = _document(directory, "tests")
            if kept_ledger is not None and kept_tests is not None:
                answer["ledger"] = test_plan.ledger_disagreements(kept_tests, kept_ledger)
            _print(answer)
            return 0
        held = read(directory, root, item)
        _print(held)
        return 0 if held["holds"] is True else 1
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    except PracticesRefused as error:
        _print({"refused": str(error)})
        return 1
    except (Unreadable, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except ResearchError as error:
        _print({"refused": str(error)})
        return 1


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
