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
    research.py --self-test                        plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `decide`: workers run; for
`agent`: every tool list holds; for `read`: the condition and all four documents
are kept, the test plan states the condition's criteria, and the tree's head
descends from the plan's; for `changed`: nothing waits for the person), 1 a request was refused, a tool list was refused, or
`read` found a document missing, stale or apart from the condition, or `changed`
found a change that waits, 2 the configuration, the tree, a document or a recorded
answer could not be read, 3 `decide`: no worker
runs, and the research is done in the role's own window, its documents kept all
the same; `write-corrections`: the item's text changed since it was read, so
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
import shutil
import subprocess
import sys
import tempfile
from functools import partial
from typing import TYPE_CHECKING, Callable, Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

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

CITATION = "§ 47"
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
# Where a planner's drafts are kept before a carrier reads them, under the item's directory.
DRAFTS = "drafts"
DRAFT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
MAX_CODE = 3
KINDS = ("plan", "research", "implementation", "tests")
# What a new plan removes: the documents of the pass it replaces. ⛔ The rejected-set record is
# never one of them, since the round it steers is the one that keeps a new plan.
PASS_DOCUMENTS: tuple[str, ...] = ("research", "implementation", "tests")
REJECTED = "rejected"
CORRECTIONS = "corrections"
FROZEN = "frozen"
KEPT_ACROSS: tuple[str, ...] = (REJECTED, CORRECTIONS, FROZEN)
IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SUBDIR = "research"
WORKER_ID = re.compile(r"^w[1-9][0-9]*$")
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")

# --- what a worker's shell may run ------------------------------------------

# ⛔ Refused wherever it appears, quoted or not: each one chains, redirects,
# substitutes or expands, and a command carrying one is no longer the one
# command the list below admits. The braces are brace expansion, which turns one
# word the guard reads -- `{--output=x,-1}` -- into the flags it refuses.
REFUSED_CHARACTERS = (";", "&", "|", "<", ">", "`", "$", "(", ")", "{", "}", "\n", "\r")

INTERPRETERS = ("python3", "python")

# The plugin's own scripts a worker may run, and the subcommands of each that
# write nothing. `None` admits the script with any arguments but the refused
# flags below; a tuple admits only those first arguments.
SCRIPTS: dict[str, tuple[str, ...] | None] = {
    "config.py": None,
    "port.py": None,
    "spec_corpus.py": None,
    "close_out.py": None,
    "built.py": ("decide", "form", "check"),
    "boundary.py": ("read", "env"),
    "claim.py": ("status", "name"),
    "load.py": ("where", "session", "replay"),
    "ledger.py": ("read", "path", "form"),
    "critic.py": ("form",),
    "approach.py": ("decide", "form", "read"),
    "research.py": ("decide", "form", "path", "read", "corrections"),
}

# The planner's scripts: every read a worker may run, and the commands whose writes land in
# the research store or the practice note. ⛔ `practices.py record` is not one: it writes the
# project's record in the tree, which the session does from what the planner reports.
# `boundary.py write` is the outward check § 59's lookup runs on its questions before a web
# reader is sent them: it reads the file and prints a verdict, and writes nothing. It is
# admitted in that one form and no other, which `_outward_check_reason` holds.
PLANNER_SCRIPTS: dict[str, tuple[str, ...] | None] = {
    **SCRIPTS,
    "boundary.py": ("read", "env", "write"),
    "research.py": ("decide", "form", "path", "read", "write", "draft", "corrections",
                    "correction"),
    "practices.py": ("decide", "form", "check", "read", "keep", "questions", "list", "show"),
}

# The one surface a planner's outward check names: § 59's lookup sends its questions to a web
# reader, and a check aimed at any other surface is a write this worker does not make.
OUTWARD_SURFACE = "a web search"
OUTWARD_FORM = ("`boundary.py write` is admitted to a planner only as the lookup's outward "
                f"check, `--file <the questions> --surface '{OUTWARD_SURFACE}' --no-project`")


def _outward_check_reason(args: list[str]) -> str | None:
    """Why a planner's `boundary.py write` with these arguments after `write` is refused, or None
    where it is the lookup's outward check: `--file` with a value, `--surface` naming the web
    search, and a bare `--no-project`, each once and spelled whole. ⛔ An abbreviation is refused
    rather than resolved, though the parser would accept it: only the reviewed form is admitted."""
    seen: dict[str, str | None] = {}
    at = 0
    while at < len(args):
        arg = args[at]
        name, joined, value = arg.partition("=")
        if name not in ("--file", "--surface", "--no-project"):
            return f"{OUTWARD_FORM}, and `{name}` is not one of those"
        if name in seen:
            return f"{OUTWARD_FORM}, and `{name}` is given twice"
        if name == "--no-project":
            if joined:
                return f"{OUTWARD_FORM}, and `--no-project` takes no value"
            seen[name] = None
            at += 1
            continue
        if not joined:
            if at + 1 >= len(args):
                return f"{OUTWARD_FORM}, and `{name}` has no value"
            value = args[at + 1]
            at += 2
        else:
            at += 1
        if not value or value.startswith("-"):
            return f"{OUTWARD_FORM}, and `{name}` has no value"
        seen[name] = value
    missing = [name for name in ("--file", "--surface", "--no-project") if name not in seen]
    if missing:
        return f"{OUTWARD_FORM}, and {', '.join(f'`{name}`' for name in missing)} is missing"
    if seen["--surface"] != OUTWARD_SURFACE:
        return f"{OUTWARD_FORM}, and `--surface` names {seen['--surface']!r}"
    return None

# Flags refused on every script: a suite builds scratch repositories, and the
# rest each write through the tracker, the baseline or the grouping. ⛔ Refused
# in every spelling the script's parser accepts, and argparse accepts any
# unique prefix of a long flag, so an abbreviation of one is refused too.
REFUSED_FLAGS = ("--self-test", "--stamp", "--create", "--advance-to", "--revert-on",
                 "--mark-released", "--intend", "--landing-text", "--as-writer")

# A script's own flag that is also a prefix of a refused one, admitted because a
# parser matches a flag spelled whole before it tries it as an abbreviation.
WHOLE_FLAGS = ("--in",)

# The one flag a script takes before its subcommand. Its value is skipped when
# the subcommand is read, or the value would be read as the subcommand.
GLOBAL_FLAG = "--skills-root"

# The port operations that read. ⛔ Every other operation writes, or reports a
# write it would make, and is refused.
READ_OPERATIONS = ("read_item", "read_comments", "read_blockers", "read_relations",
                   "read_closing_change", "read_closing_list", "read_current_grouping",
                   "read_vocabulary", "search_items", "grouping_items", "open_groupings",
                   "read_grouping_released", "checklist_read", "item_number")

# The git subcommands that read and never write the index. `status`, `diff` and
# `describe --dirty` are none of them: each refreshes the index and writes it
# back where an entry's cached stat is out of date. A worker reads a commit's
# change through `show` or `log -p` instead.
GIT_READS = ("log", "show", "blame", "ls-files", "ls-tree", "rev-parse", "grep",
             "cat-file", "merge-base", "shortlog", "rev-list")
# Long flags that write a file or run a program, refused whole and abbreviated,
# since git accepts any unique prefix of a long option. `grep`'s `-O` takes the
# program attached, so it is refused in any short spelling that carries the letter.
GIT_REFUSED = ("--output", "--open-files-in-pager", "--ext-diff", "--textconv", "--filters")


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


def _flag(arg: str) -> str:
    """A flag's name, without a value joined to it by `=`."""
    return arg.split("=", 1)[0]


def _spells(arg: str, flag: str) -> bool:
    """Whether `arg` is `flag` as a parser reads it: whole, or a prefix of it, with or without `=`."""
    name = _flag(arg)
    return name.startswith("--") and len(name) > 2 and flag.startswith(name)


def script_reason(script: str, args: list[str],
                   table: dict[str, tuple[str, ...] | None] | None = None) -> str | None:
    """Why a plugin script with these arguments is refused, or None where the table admits it."""
    table = SCRIPTS if table is None else table
    if script not in table:
        return f"`{script}` is not one of the scripts a worker may run"
    for arg in args:
        if _flag(arg) in WHOLE_FLAGS:
            continue
        hit = next((flag for flag in REFUSED_FLAGS if _spells(arg, flag)), None)
        if hit is not None:
            return f"`{_flag(arg)}` is `{hit}`, which writes or builds a scratch repository"
    allowed = table[script]
    if allowed is not None:
        at = 0
        while at < len(args) and (args[at] == GLOBAL_FLAG
                                  or args[at].startswith(GLOBAL_FLAG + "=")):
            at += 1 if "=" in args[at] else 2
        first = args[at] if at < len(args) else None
        if first not in allowed:
            return (f"`{script}` is admitted only as {', '.join(allowed)}, named first after "
                    f"`{GLOBAL_FLAG}` and its value")
        if table is PLANNER_SCRIPTS and script == "boundary.py" and first == "write":
            return _outward_check_reason(args[at + 1:])
    if script == "port.py":
        for at, arg in enumerate(args):
            if not _spells(arg, "--invoke"):
                continue
            operation = arg.split("=", 1)[1] if "=" in arg else (
                args[at + 1] if at + 1 < len(args) else None)
            if operation not in READ_OPERATIONS:
                return f"the port operation `{operation}` is not one that only reads"
    return None


def git_reason(args: list[str], reads: tuple[str, ...] = GIT_READS) -> str | None:
    """Why a git call is refused, or None where it reads only. `reads` is the subcommands
    admitted, for a caller whose question the index refresh does not change."""
    rest = list(args)
    while rest and rest[0] in ("--no-pager", "-C"):
        if rest[0] == "-C":
            if len(rest) < 2:
                return "`-C` names no directory"
            rest = rest[2:]
        else:
            rest = rest[1:]
    if not rest:
        return "git with no subcommand"
    if rest[0] not in reads:
        return f"`git {rest[0]}` is not a subcommand that only reads"
    for arg in rest[1:]:
        hit = next((flag for flag in GIT_REFUSED if _spells(arg, flag)
                    or _flag(arg).startswith(flag)), None)
        if hit is not None:
            return f"`{_flag(arg)}` is `{hit}`, which writes a file or runs a program"
        if rest[0] == "grep" and arg.startswith("-") and not arg.startswith("--") \
                and "O" in arg:
            return f"`{arg}` carries `-O`, which runs a program on the matching files"
    return None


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
    import critic  # the one frontmatter reading, never a second one

    reasons: list[str] = []
    for name, admitted in sorted(DEFINITIONS.items()):
        path = os.path.join(agents, name)
        try:
            with open(path, encoding="utf-8") as handle:
                held = critic.frontmatter(handle.read())
        except (OSError, critic.Unreadable) as error:
            reasons.append(f"{name}: could not be read ({error}).")
            continue
        named = critic.tools_of(held)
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


class ResearchError(Exception):
    """A request § 47 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """A file, the configuration or the tree could not be read."""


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


def item_dir(store: str, root: str, item: str) -> str:
    """The directory the item's research documents are kept in, outside every tree."""
    import ledger

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", item):
        raise ResearchError(f"the item {item!r} is not an identifier a directory can be named "
                            f"for ({CITATION}).")
    try:
        repository = ledger.repository_key(root)
    except ledger.Unreadable as error:
        raise Unreadable(str(error)) from error
    return os.path.join(store, SUBDIR, repository, item)


FILES = {"plan": "plan.json", "research": "research.md", "implementation": "implementation.md",
         "binding": "binding.json", REJECTED: "rejected.json", "tests": "tests.json",
         "condition": "condition.json", "scenarios": "scenarios.json",
         CORRECTIONS: "corrections.json", FROZEN: "frozen.json"}


def _read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError as error:
        raise Unreadable(f"{path} could not be read: {error}") from error


def _replace(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(text)
    os.replace(temporary, path)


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
                                f"record of corrections or the record of what stands ({', '.join(cleared)}), which the round "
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


def drop_draft(directory: str, source: str | None, *, last: bool = False) -> None:
    drafts = os.path.realpath(os.path.join(directory, DRAFTS))
    spent: list[str] = []
    if last:
        with contextlib.suppress(OSError):
            spent = [os.path.join(drafts, name) for name in os.listdir(drafts)]
    elif source is not None:
        spent = [one for one in [os.path.realpath(source)] if os.path.dirname(one) == drafts]
    for path in spent:
        with contextlib.suppress(OSError):
            os.remove(path)
    with contextlib.suppress(OSError):
        os.rmdir(drafts)


def draft(directory: str, name: str, text: str) -> dict[str, object]:
    """Keep a planner's draft under the item's directory, outside every tree, and say where.

    ⛔ The planner holds no tool that writes a file, so a document it composes reaches the
    carriers that read `--file` through here, and only here: one path segment under `drafts/`.
    """
    if not DRAFT_NAME.fullmatch(name):
        raise ResearchError(f"the draft's name {name!r} is not one path segment of letters, "
                            f"digits, dots, dashes and underscores ({CITATION}).")
    if not text.strip():
        raise ResearchError(f"the draft {name} is empty ({CITATION}).")
    path = os.path.join(directory, DRAFTS, name)
    _replace(path, text)
    return {"draft": name, "path": path}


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
    parser.add_argument("--self-test", action="store_true")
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
    drafted = sub.add_parser("draft", help="keep a planner's draft in the store, and say where")
    drafted.add_argument("--item", required=True)
    drafted.add_argument("--name", required=True)
    drafted.add_argument("--text", required=True)
    drafted.add_argument("--root", default=".")
    return parser


def _corrections(chosen: str, args: argparse.Namespace, resolved: reader.Config, item: str,
                 path: str) -> int:
    import corrections
    import port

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


def _changes(chosen: str, args: argparse.Namespace, resolved: reader.Config, item: str,
             root: str, directory: str) -> int:
    import frozen
    import port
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
                                 _arg(args, "given") or "", _arg(args, "by") or ""))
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
    testing: object = args.self_test
    if testing:
        return self_test()
    chosen = _arg(args, "operation")
    if chosen == "form":
        import corrections
        import test_plan

        _print({**FORM, "correction": corrections.FORM,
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
                      "answer-correction", "write-corrections", "answer-change", "repair"):
            _hold(root, item, chosen)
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
            import port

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


# --- the suite --------------------------------------------------------------


def _scratch_repository(where: str) -> str:
    root = os.path.join(where, "repo")
    os.makedirs(root)
    for args in (("init", "-q"), ("config", "user.email", "the-suite"),
                 ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false")):
        _git(root, *args)
    with open(os.path.join(root, "a.txt"), "w", encoding="utf-8") as handle:
        handle.write("one\n")
    _git(root, "add", "a.txt")
    _git(root, "commit", "-q", "-m", "one")
    return root


def _plan(item: str, workers: list[dict[str, object]] | None = None) -> dict[str, object]:
    brief: dict[str, object] = {"id": "w1", "slice": "code", "objective": "where X is read",
                                "boundaries": "scripts/ only", "output": "the findings format"}
    return {"format": FORMAT, "item": item, "mode": "always", "scripts": HERE,
            "skills_root": os.path.dirname(HERE), "workers": workers if workers is not None else [brief]}


def self_test() -> int:
    import config as reader

    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except ResearchError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    print("research.py self-test")
    here = os.getcwd()
    script = os.path.join(HERE, "port.py")

    # --- the guard: what a worker's shell may run ---
    admitted = [
        f"python3 {script} --invoke read_item --argument 7",
        f"python3 {script} --invoke search_items --argument 'a phrase'",
        f"python3 {script}",
        f"python3 {os.path.join(HERE, 'config.py')} --root-for 'a label'",
        f"python3 {os.path.join(HERE, 'built.py')} decide --point implement",
        f"python3 {os.path.join(HERE, 'claim.py')} status --repo-root /x --item 7",
        f"python3 {os.path.join(HERE, 'spec_corpus.py')} --role implement",
        f"python3 {os.path.join(HERE, 'close_out.py')} --queue",
        "git log --oneline -5",
        "git -C /somewhere show HEAD:a.txt",
        "git --no-pager grep -n needle",
        "git log -p -3",
        f"python3 {os.path.join(HERE, 'close_out.py')} --queue --in x",
        f"python3 {os.path.join(HERE, 'ledger.py')} --skills-root /p read --item 7",
        f"python3 {os.path.join(HERE, 'research.py')} --skills-root=/p decide --point implement",
        f"python3 {script} --invoke=read_item --argument 7",
        f"python3 {os.path.relpath(script, here)} --invoke read_comments --argument 7",
    ]
    for command in admitted:
        check_that(f"a worker may run: {command[-60:]}", refusal(command, here) is None,
                   str(refusal(command, here)))
    # ⛔ § 47 → What a brief carries: an item tree's copy of these scripts is refused.
    tree_copy = "/elsewhere/.claude/worktrees/items/9-x/plugins/mjolnir/scripts"
    planted = {
        "a chain": (f"python3 {script} --invoke read_item; touch x", "chains"),
        "a pipe": ("git log | tee out", "chains"),
        "a redirect": ("git log > out", "chains"),
        "an expansion": ("python3 ${CLAUDE_PLUGIN_ROOT}/scripts/port.py", "expands"),
        "a substitution": ("git show $(git rev-parse HEAD)", "expands"),
        "a newline": ("git log\ntouch x", "chains"),
        "a writer": ("touch x", "neither git nor"),
        "a branch": ("git branch new", "only reads"),
        "a worktree": ("git worktree add ../t", "only reads"),
        "a fetch": ("git fetch origin", "only reads"),
        "git status, which writes the index": ("git status", "only reads"),
        "git diff, which writes the index": ("git diff", "only reads"),
        "git describe, which writes the index": ("git describe --dirty", "only reads"),
        "git log --output": ("git log --output=patch", "writes a file"),
        "git log --out, an abbreviation of --output": ("git log --out=patch", "writes a file"),
        "git grep -O": ("git grep -O needle", "runs a program"),
        "git grep -O with the program attached": ("git grep -Otouch needle", "runs a program"),
        "git grep -O bundled": ("git grep -nOtouch needle", "runs a program"),
        "git grep --open, an abbreviation": ("git grep --open=touch needle", "runs a program"),
        "git cat-file --filters": ("git cat-file --filters HEAD:a.txt", "runs a program"),
        "a refused flag abbreviated": (f"python3 {os.path.join(HERE, 'close_out.py')} --sta",
                                       "writes"),
        "another refused flag abbreviated": (
            f"python3 {os.path.join(HERE, 'close_out.py')} --cr --in x", "writes"),
        "a port write flag abbreviated": (f"python3 {script} --mark", "writes"),
        "a port write flag abbreviated with a value": (f"python3 {script} --adv done",
                                                       "writes"),
        "--invoke abbreviated to a write": (f"python3 {script} --inv comment --argument 7",
                                           "only reads"),
        "--invoke abbreviated with =": (f"python3 {script} --invo=set_state", "only reads"),
        "a suite abbreviated": (f"python3 {os.path.join(HERE, 'config.py')} --self-tes",
                                "writes"),
        "a writing subcommand behind the global flag's value": (
            f"python3 {os.path.join(HERE, 'ledger.py')} --skills-root read record --item 7 "
            "--criterion c1 --command x", "admitted only as"),
        "a go record behind the global flag's value": (
            f"python3 {os.path.join(HERE, 'approach.py')} --skills-root decide record --item 7",
            "admitted only as"),
        "a document write behind the global flag's value": (
            f"python3 {os.path.join(HERE, 'research.py')} --skills-root read write --item 7",
            "admitted only as"),
        "a subcommand after an end-of-options marker": (
            f"python3 {os.path.join(HERE, 'ledger.py')} -- record", "admitted only as"),
        "a script elsewhere": ("python3 /tmp/port.py --invoke read_item", "own scripts"),
        "a tree copy of this plugin's scripts": (
            f"python3 {tree_copy}/port.py --invoke read_item --argument 7", "own scripts"),
        "python -c": ("python3 -c print", "with a flag"),
        "a writing port operation": (f"python3 {script} --invoke comment --argument 7",
                                     "only reads"),
        "a writing port operation after =": (f"python3 {script} --invoke=set_state",
                                             "only reads"),
        "a port write by flag": (f"python3 {script} --mark-released", "writes"),
        "a suite": (f"python3 {os.path.join(HERE, 'built.py')} --self-test", "writes"),
        "a claim taken": (f"python3 {os.path.join(HERE, 'claim.py')} take --item 7",
                          "admitted only as"),
        "a baseline stamped": (f"python3 {os.path.join(HERE, 'close_out.py')} --stamp",
                               "writes"),
        "an unlisted script": (f"python3 {os.path.join(HERE, 'configure.py')}", "not one of"),
        "a research document written": (f"python3 {os.path.join(HERE, 'research.py')} write "
                                        "--item 7 --kind plan --file p", "admitted only as"),
        "an environment prefix": ("A=1 git log", "neither git nor"),
        "a brace expansion into a refused flag": ("git log {--output=README.md,-1}", "expands"),
        "an unbalanced quote": ("git log 'x", "does not parse"),
    }
    for name, (command, fragment) in planted.items():
        reason = refusal(command, here)
        check_that(f"a worker is refused {name}", reason is not None and fragment in reason,
                   str(reason))

    # --- the guard: what a planner's shell may run ---
    research_script = os.path.join(HERE, "research.py")
    practices_script = os.path.join(HERE, "practices.py")
    planner_admitted = [
        f"python3 {research_script} write --item 7 --kind plan --file /store/drafts/plan.json",
        f"python3 {research_script} draft --item 7 --name plan.json --text "
        "'{\"a\": \"$(x) `y` (z); a | b > c\"}\nline two'",
        f"python3 {research_script} draft --item 7 --name r.md --text 'it'\\''s here'",
        f"python3 {research_script} draft --item 7 --name l.md --text='- a list $(x)'",
        f"python3 {practices_script} keep --item 7 --file /store/drafts/note.json",
        f"python3 {practices_script} questions --file /store/drafts/q.txt",
        f"python3 {practices_script} list --root /tree",
        f"python3 {practices_script} show --rule 'Speak GraphQL' --root /tree",
        f"python3 {os.path.join(HERE, 'boundary.py')} write --file /store/drafts/q.txt "
        "--surface 'a web search' --no-project",
        f"python3 {os.path.join(HERE, 'boundary.py')} write --no-project "
        "--surface='a web search' --file=/store/drafts/q.txt",
        f"python3 {os.path.join(HERE, 'built.py')} check --file /store/drafts/f.json",
        f"python3 {script} --invoke read_item --argument 7",
        "git log --oneline -5",
    ]
    for command in planner_admitted:
        reason = refusal(command, here, agent=PLANNER)
        check_that(f"a planner may run: {command[-60:]!r}", reason is None, str(reason))
    reference = os.path.join(HERE, "..", "skills", "implement", "references", "practices.md")
    with open(reference, encoding="utf-8") as handle:
        spelled = handle.read().replace("\\\n", " ")
    carrier = '"${CLAUDE_PLUGIN_ROOT}/scripts/practices.py"'
    record_reads = [line for line in spelled.splitlines()
                    if line.startswith((f"python3 {carrier} list", f"python3 {carrier} show"))]
    check_that("the planner's reference spells both reads of the record", len(record_reads) == 2,
               f"{record_reads}")
    for line in record_reads:
        filled = re.sub(r"\[[^\]]*\]…?", "", line).replace(carrier, practices_script) \
            .replace("<work-root>", "/tree")
        reason = refusal(filled, here, agent=PLANNER)
        check_that(f"⛔ a planner may run it as spelled: {filled[-50:]!r}", reason is None,
                   str(reason))
    check_that("⛔ a worker is still refused a document write a planner may make",
               refusal(planner_admitted[0], here) is not None)
    # The lookup's outward check is the planner's (§ 59, measured refused on #822's design
    # stage), and stays outside a researcher's list, which runs no lookup.
    outward_check = next(command for command in planner_admitted if "boundary.py" in command)
    check_that("⛔ and a worker is refused the lookup's outward check a planner may run",
               refusal(outward_check, here) is not None, outward_check)
    planner_planted = {
        "a commit": ("git commit -m x", "only reads"),
        "a tree copy of this plugin's research.py": (
            f"python3 {tree_copy}/research.py write --item 7 --kind plan --file p", "own scripts"),
        "a redirect into the tree": (f"python3 {research_script} read --item 7 > notes.md",
                                     "outside single quotes"),
        "a tracker write": (f"python3 {script} --invoke comment --argument 7",
                            "only reads"),
        "the project's practice record, which is in the tree": (
            f"python3 {practices_script} record --rule r --case c", "admitted only as"),
        "a writer": ("touch x", "neither git nor"),
        "a double-quoted substitution": (f"python3 {research_script} draft --item 7 --name a "
                                         "--text \"$(touch x)\"", "double quote"),
        "a single quote inside double quotes, which opens nothing": (
            f"python3 {research_script} draft --item 7 --name a --text \"'$(touch x)'\"",
            "double quote"),
        "an escaped quote taken for an opening one": (
            f"python3 {research_script} draft --item 7 --name a --text \\'$(touch x)\\'",
            "outside single quotes"),
        "a backslash before anything but a quote": (
            f"python3 {research_script} draft --item 7 --name a --text \\$x", "backslash"),
        "a quote never closed": (f"python3 {research_script} draft --item 7 --name a --text 'x",
                                 "never closed"),
        "a chain after a closed quote": (
            f"python3 {research_script} draft --item 7 --name a --text 'x'; touch y",
            "outside single quotes"),
        "a suite": (f"python3 {research_script} --self-test", "writes"),
        "a brace expansion into a refused git flag": ("git log {--output=README.md,-1}",
                                                      "outside single quotes"),
        "a brace expansion into a tracker write": (
            f"python3 {script} {{--invoke,comment}} --argument 7", "outside single quotes"),
        "a brace expansion behind the global flag's value": (
            f"python3 {research_script} --skills-root {{.,--self-test}} read",
            "outside single quotes"),
    }
    # The outward check is admitted in the one form § 59's lookup runs, and no other (#842).
    boundary_script = os.path.join(HERE, "boundary.py")
    outward_planted = {
        "a write aimed at another surface": "--surface 'the item' --no-project --file q",
        "a write aimed at another surface, joined": (
            "--surface='a comment on the item' --no-project --file q"),
        "the web search without --no-project": "--file q --surface 'a web search'",
        "the web search with a target root": (
            "--file q --surface 'a web search' --no-project --target-root /x"),
        "the web search with a source root": (
            "--file q --surface 'a web search' --no-project --source-root /x"),
        "an abbreviated --surface": "--file q --surf 'a web search' --no-project",
        "an abbreviated --no-project": "--file q --surface 'a web search' --no-p",
        "a repeated --surface": (
            "--file q --surface 'a web search' --surface 'the item' --no-project"),
        "no --file, which reads stdin": "--surface 'a web search' --no-project",
        "--file with no value": "--surface 'a web search' --no-project --file",
        "--file joined to an empty value, which reads stdin": (
            "--file= --surface 'a web search' --no-project"),
        "--file given an empty word": "--file '' --surface 'a web search' --no-project",
        "--file given a value opening on a dash": (
            "--file -x --surface 'a web search' --no-project"),
        "--no-project carrying a value": "--file q --surface 'a web search' --no-project=1",
    }
    for name, tail in outward_planted.items():
        planner_planted[name] = (f"python3 {boundary_script} write {tail}", "outward check")
    for name, (command, fragment) in planner_planted.items():
        reason = refusal(command, here, agent=PLANNER)
        check_that(f"a planner is refused {name}", reason is not None and fragment in reason,
                   str(reason))

    def answered(payload: dict[str, object]) -> dict[str, object]:
        out = _Sink()
        hook(_Source(json.dumps(payload)), out)
        if not out.text:
            return {}
        loaded: object = json.loads(out.text)
        return _block(loaded)

    def denied(payload: dict[str, object]) -> bool:
        return _block(answered(payload).get("hookSpecificOutput")).get("permissionDecision") \
            == "deny"

    worker_write: dict[str, object] = {"tool_name": "Bash", "agent_type": WORKER, "cwd": here,
                    "tool_input": {"command": "touch x"}}
    check_that("the guard denies a worker's write", denied(worker_write))
    check_that("the guard answers nothing for the same command outside a worker",
               answered({**worker_write, "agent_type": None}) == {}
               and answered({k: v for k, v in worker_write.items() if k != "agent_type"}) == {})
    check_that("the guard answers nothing for another agent type",
               answered({**worker_write, "agent_type": "mjolnir:critic"}) == {})
    check_that("the guard answers nothing for a worker's read",
               answered({**worker_write, "tool_input": {"command": "git log -1"}}) == {})
    check_that("the guard denies a worker's call that carries no command",
               denied({**worker_write, "tool_input": {}}))
    check_that("the guard answers a payload that does not parse with a message and no denial",
               "systemMessage" in _answer_text("not json"))
    planner_write: dict[str, object] = {**worker_write, "agent_type": PLANNER}
    check_that("the guard denies a planner's write", denied(planner_write))
    check_that("the guard answers nothing for a planner's document kept in the store",
               answered({**planner_write,
                         "tool_input": {"command": planner_admitted[0]}}) == {})
    dispatch: dict[str, object] = {"tool_name": "Agent", "agent_type": PLANNER, "cwd": here,
                                   "tool_input": {"subagent_type": "mjolnir:researcher",
                                                  "prompt": "a brief"}}
    check_that("the guard answers nothing for a planner dispatching a researcher",
               answered(dispatch) == {})
    check_that("nor for a planner dispatching a web reader",
               answered({**dispatch, "tool_input": {"subagent_type": "mjolnir:web-reader"}})
               == {})
    for wanted in ("general-purpose", "mjolnir:planner", "mjolnir:test-writer", None):
        check_that(f"⛔ the guard denies a planner dispatching {wanted}",
                   denied({**dispatch, "tool_input": {"subagent_type": wanted}}))
    check_that("⛔ and under the agent tool's older name",
               denied({**dispatch, "tool_name": "Task",
                       "tool_input": {"subagent_type": "general-purpose"}}))
    check_that("the guard answers nothing for another agent's dispatch",
               answered({**dispatch, "agent_type": None,
                         "tool_input": {"subagent_type": "general-purpose"}}) == {})
    check_that("the guard denies a planner's call it cannot read",
               _block(_block(_crashing(planner_write)).get("hookSpecificOutput"))
               .get("permissionDecision") == "deny")
    check_that("the guard denies a worker's call it cannot read",
               _block(_block(_crashing(worker_write)).get("hookSpecificOutput"))
               .get("permissionDecision") == "deny")
    check_that("the guard answers nothing for another's call it cannot read",
               _crashing({**worker_write, "agent_type": None}) == {})

    # --- the definitions ---
    check_that("the shipped worker definitions hold", check_definitions() == [],
               "; ".join(check_definitions()))
    with tempfile.TemporaryDirectory() as where:
        agents = os.path.join(where, "agents")
        os.makedirs(agents)
        hooks_file = os.path.join(where, "hooks.json")
        shutil.copy(HOOKS, hooks_file)
        for name in DEFINITIONS:
            shutil.copy(os.path.join(AGENTS, name), os.path.join(agents, name))
        researcher = os.path.join(agents, "researcher.md")
        original = _read_text(researcher)

        def plant(tools_line: str | None) -> list[str]:
            text = re.sub(r"(?m)^tools:.*\n", "" if tools_line is None else tools_line + "\n",
                          original)
            _replace(researcher, text)
            return check_definitions(agents, hooks_file)

        check_that("a definition naming a writer is refused",
                   any("`Write`" in reason for reason in plant("tools: Read, Bash, Write")))
        check_that("a definition naming an agent is refused",
                   any("`Agent`" in reason for reason in plant("tools: Read, Agent")))
        check_that("a definition naming no tools is refused",
                   any("inherits every tool" in reason for reason in plant(None)))
        check_that("a definition naming an empty list is refused",
                   any("empty" in reason for reason in plant("tools:")))
        plant("tools: Read, Grep, Glob, Bash, Skill")
        planner = os.path.join(agents, "planner.md")
        planner_text = _read_text(planner)
        for tool in ("Edit", "Write", "NotebookEdit"):
            _replace(planner, re.sub(r"(?m)^tools:.*$", f"tools: Read, Bash, Agent, {tool}",
                                     planner_text))
            check_that(f"⛔ a planner definition naming {tool} is refused",
                       any(f"`{tool}`" in reason
                           for reason in check_definitions(agents, hooks_file)))
        _replace(planner, planner_text)
        check_that("the shipped planner definition holds over the shipped hooks",
                   check_definitions(agents, hooks_file) == [],
                   "; ".join(check_definitions(agents, hooks_file)))
        loaded_hooks: object = json.loads(_read_text(hooks_file))
        shell_only = dict(_block(loaded_hooks))
        events = dict(_block(shell_only.get("hooks")))
        events["PreToolUse"] = [entry for entry in _items(events.get("PreToolUse"))
                                if "Agent" not in str(_block(entry).get("matcher"))]
        shell_only["hooks"] = events
        _replace(hooks_file, json.dumps(shell_only))
        check_that("⛔ a definition holding Agent is refused where no hook routes Agent to the "
                   "guard", any("routes no agent call" in reason
                                for reason in check_definitions(agents, hooks_file)))
        events["PreToolUse"] = [*_items(events.get("PreToolUse")), {
            "matcher": "Agent",
            "hooks": [{"type": "command", "command": "python3",
                       "args": ["${CLAUDE_PLUGIN_ROOT}/scripts/research.py", "guard"]}]}]
        shell_only["hooks"] = events
        _replace(hooks_file, json.dumps(shell_only))
        check_that("⛔ and where the hooks route the agent tool's current name but not its older "
                   "one", any("`Task`" in reason
                              for reason in check_definitions(agents, hooks_file)))
        unrouted: dict[str, object] = {"hooks": {"PreToolUse": []}}
        _replace(hooks_file, json.dumps(unrouted))
        check_that("a definition holding Bash is refused where no hook routes Bash to the guard",
                   any("routes no shell call" in reason
                       for reason in check_definitions(agents, hooks_file)))

    # --- whether workers run ---
    ladder: reader.Block = {"work_item": {"estimate": {"carrier": "field", "unit": "points",
                                                       "values": [1, 2, 5, 8, 13]}}}

    def decided(mode: str | None, estimate: str | None, data: reader.Block | None = None,
                undeclared: list[str] | None = None, web: bool = False) -> reader.Block:
        base: reader.Block = dict(data if data is not None else ladder)
        if mode is not None:
            base["orchestration"] = {"research": mode}
        return decide(base, undeclared or [], "implement", estimate, web)

    check_that("a project stating nothing runs no worker",
               decided(None, "13").get("runs") is False
               and decided(None, "13").get("mode") == "none")
    check_that("`none` runs no worker", decided("none", "13").get("runs") is False)
    check_that("an undeclared key resolves nothing and runs no worker",
               decided("always", "13", undeclared=["orchestration.research"]).get("runs")
               is False)
    check_that("auto runs no worker on a small item", decided("auto", "2").get("runs") is False)
    check_that("auto runs no worker on an item with no estimate",
               decided("auto", None).get("runs") is False)
    check_that("auto runs no worker where the project carries no estimate ladder",
               decided("auto", "13", data={}).get("runs") is False)

    def code_of(answer: reader.Block) -> object:
        workers = answer.get("workers")
        first = workers[0] if isinstance(workers, list) and workers else None
        return reader.as_block(first).get("count") if isinstance(first, dict) else None

    check_that("auto scales code readers with the estimate",
               [code_of(decided("auto", value)) for value in ("5", "8", "13", "40")]
               == [1, 2, 3, 3])
    check_that("always runs on an item with no estimate, with one code reader",
               decided("always", None).get("runs") is True
               and code_of(decided("always", None)) == 1)
    check_that("a web reader runs only where the invocation asks for one",
               "web" not in json.dumps(decided("always", None).get("workers"))
               and "web" in json.dumps(decided("always", None, web=True).get("workers")))
    check_that("a spec reader runs only where the project configures a corpus",
               "spec" not in json.dumps(decided("always", None).get("workers"))
               and "spec" in json.dumps(decided(
                   "always", None, data={"spec_corpus": {"carrier": "repository"}})
                   .get("workers")))
    check_that("⛔ no worker drafts the built check, which comes before the research",
               "built" not in json.dumps(decided("always", None, data={
                   "built_check": {"points": ["implement"]}}).get("workers")))
    check_that("the practice lookup is one slice of the research unless the project looks "
               "nothing up",
               "practices" in json.dumps(decided("always", None).get("workers"))
               and "practices" not in json.dumps(decided("always", None, data={
                   "practices": {"lookup": "never"}}).get("workers")))
    check_that("a project running no worker is told the documents are kept all the same",
               "kept all the same" in str(decided("none", "13").get("reason")))
    check_that("an undeclared sibling under orchestration does not hold the stated mode back",
               decided("always", None, undeclared=["orchestration.typo"]).get("runs") is True)
    ok, detail = refused(lambda: decided("sometimes", None), "none of")
    check_that("a mode outside the alternation is refused", ok, detail)
    check_that("decide names the loaded plugin's scripts directory in every mode",
               all(answer.get("scripts") == HERE for answer in (
                   decided("none", "13"), decided("auto", "2"), decided("always", None))))

    # --- the documents ---
    with tempfile.TemporaryDirectory() as where:
        root = _scratch_repository(where)
        directory = os.path.join(where, "store", "7")
        kept_plan: dict[str, object] = {**_plan("7"), "tree": root}
        plan = json.dumps(kept_plan)
        ok, detail = refused(lambda: write(directory, root, "7", "research", "w1 found"),
                             "no plan is kept")
        check_that("the research is refused before a plan is kept", ok, detail)
        copy = os.path.join(where, "copy", "plugins", "mjolnir", "scripts")
        os.makedirs(copy)
        open(os.path.join(copy, "research.py"), "w", encoding="utf-8").close()
        for name, bad, fragment in (
                ("a plan naming a scripts directory other than the loaded plugin's",
                 {**_plan("7"), "scripts": copy}, "loaded plugin"),
                ("a plan for another item", _plan("8"), "not 7"),
                ("a plan with no worker", _plan("7", []), "no worker"),
                ("a plan whose brief states no boundaries",
                 _plan("7", [{"id": "w1", "slice": "code", "objective": "x", "boundaries": " ",
                              "output": "y"}]), "boundaries"),
                ("a plan past the code-reader cap",
                 _plan("7", [{"id": f"w{n}", "slice": "code", "objective": "x",
                              "boundaries": "y", "output": "z"} for n in range(1, 5)]), "cap"),
                ("a plan running a slice twice",
                 _plan("7", [{"id": f"w{n}", "slice": "tracker", "objective": "x",
                              "boundaries": "y", "output": "z"} for n in (1, 2)]), "twice"),
                ("a plan whose brief carries an extra key",
                 _plan("7", [{"id": "w1", "slice": "code", "objective": "x", "boundaries": "y",
                              "output": "z", "write": "a.txt"}]), "carries"),
                ("a plan with a relative scripts path",
                 {**_plan("7"), "scripts": "plugins/mjolnir/scripts"}, "absolute"),
                ("a plan with a relative skills root",
                 {**_plan("7"), "skills_root": "."}, "skills_root"),
                ("a plan naming no tree", _plan("7"), "lacks ['tree']"),
                ("a plan with a relative tree", {**_plan("7"), "tree": "."}, "tree is not"),
                ("a plan naming a tree other than the one it is kept against",
                 {**_plan("7"), "tree": os.path.dirname(root)}, "not the tree it is kept")):
            shaped: dict[str, object] = dict(_block(bad))
            if name != "a plan naming no tree":
                shaped.setdefault("tree", root)
            ok, detail = refused(_writer(directory, root, json.dumps(shaped)), fragment)
            check_that(f"{name} is refused", ok, detail)
        try:
            validate_plan({**_plan("7"), "scripts": copy, "tree": root}, "7", root)
            held_on_read = True
        except ResearchError:
            held_on_read = False
        check_that("a kept plan naming an earlier plugin location is still read", held_on_read)
        # ⛔ § 7's route to the person: the implementing leg's first write is refused on an
        # item the person writes by hand, and on one whose route went unread.
        ok, detail = refused(lambda: write(directory, root, "7", "plan", plan, person=True),
                             "routed to the person")
        check_that("⛔ a plan for an item routed to the person is refused", ok, detail)
        ok, detail = refused(lambda: write(directory, root, "7", "plan", plan, person=None),
                             "went unread")
        check_that("⛔ and so is one whose route went unread", ok, detail)
        write(directory, root, "7", "plan", plan)
        ok, detail = refused(lambda: write(directory, root, "7", "implementation", "step 1"),
                             "no research is kept")
        check_that("the implementation plan is refused before the research", ok, detail)
        ok, detail = refused(lambda: write(directory, root, "7", "research", "nothing named"),
                             "w1")
        check_that("research that names no findings for a worker is refused", ok, detail)
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("written while the workers ran\n")
        ok, detail = refused(lambda: write(directory, root, "7", "research", "w1 found it"),
                             "changed between the plan and the research")
        check_that("research over a tree that changed since the plan is refused", ok, detail)
        _git(root, "checkout", "--", "a.txt")
        import handback  # noqa: PLC0415 -- the hook that keeps a worker's findings

        handbacks = os.path.join(where, "handbacks")
        os.makedirs(handbacks)
        ok, detail = refused(lambda: write(directory, root, "7", "research",
                                           "## w1\nfound it at a.txt:1", handbacks=handbacks),
                             "w1: no kept hand-back")
        check_that("⛔ research from a worker whose findings the hand-back hook never kept is "
                   "refused", ok, detail)
        one_finding: dict[str, reader.Value] = {"what": "it", "where": "a.txt:1"}
        findings: dict[str, reader.Value] = {"worker": "w1", "findings": [one_finding],
                                             "unestablished": [], "outside": []}
        elsewhere, _digest = handback.keep(os.path.join(where, "hb"), "repo", "agent-other",
                                           "mjolnir:researcher", findings, "/another/tree")
        ok, detail = refused(lambda: write(directory, root, "7", "research",
                                           "## w1\nfound it at a.txt:1",
                                           handbacks=os.path.dirname(elsewhere)),
                             "w1: no kept hand-back")
        check_that("⛔ and so is research leaning on a w1 another item's tree kept", ok, detail)
        os.remove(elsewhere)
        kept, _digest = handback.keep(os.path.join(where, "hb"), "repo", "agent-w1",
                                      "mjolnir:researcher", findings, root)
        handbacks = os.path.dirname(kept)
        edited: dict[str, reader.Value] = dict(findings)
        edited["findings"] = []
        with open(kept, "w", encoding="utf-8") as handle:
            json.dump(edited, handle)
        ok, detail = refused(lambda: write(directory, root, "7", "research",
                                           "## w1\nfound it at a.txt:1", handbacks=handbacks),
                             "digest")
        check_that("⛔ and so is research from kept findings edited since their hand-back", ok,
                   detail)
        handback.keep(os.path.join(where, "hb"), "repo", "agent-w1", "mjolnir:researcher",
                      findings, root)
        write(directory, root, "7", "research", "## w1\nfound it at a.txt:1", handbacks=handbacks)
        check_that("the read is open before the implementation plan",
                   read(directory, root, "7").get("holds") is False)
        write(directory, root, "7", "implementation", ONE_STEP)
        early = read(directory, root, "7")
        check_that("⛔ the three documents without a test plan do not hold, what is missing named",
                   early.get("holds") is False
                   and early.get("missing") == ["condition", "tests"], str(early))
        _with_tests(directory, root)
        check_that("all four documents kept read as holding",
                   read(directory, root, "7").get("holds") is True)
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("the tree moved after the research\n")
        moved = read(directory, root, "7")
        check_that("documents over a tree the work moved forward still hold, the move reported",
                   moved.get("holds") is True and moved.get("moved") == ["worktree"]
                   and moved.get("stale") is False, str(moved))
        _git(root, "commit", "-q", "-am", "the work")
        committed = read(directory, root, "7")
        check_that("a commit on top of the plan's head is the work, and the documents hold",
                   committed.get("holds") is True and committed.get("stale") is False,
                   str(committed))
        bound: object = json.loads(_read_text(os.path.join(directory, FILES["binding"])))
        recut = dict(_block(bound))
        recut["head"] = "0" * 40
        _replace(os.path.join(directory, FILES["binding"]), json.dumps(recut))
        unrelated = read(directory, root, "7")
        check_that("⛔ documents over a head that does not descend from the plan's read as stale, "
                   "not holding", unrelated.get("holds") is False and unrelated.get("stale") is True,
                   str(unrelated))
        _git(root, "reset", "-q", "--hard", "HEAD~1")
        write(directory, root, "7", "plan", plan)
        cleared = read(directory, root, "7")
        check_that("a new plan clears what an earlier pass assembled, and keeps the condition",
                   cleared.get("research") is None and cleared.get("tests") is None
                   and cleared.get("condition") is not None, str(cleared))
        with open(os.path.join(root, "new.txt"), "w", encoding="utf-8") as handle:
            handle.write("untracked\n")
        ok, detail = refused(lambda: write(directory, root, "7", "research", "w1 found"),
                             "worktree")
        check_that("an untracked file written while the workers ran is refused", ok, detail)
        os.remove(os.path.join(root, "new.txt"))

        # --- the documents in the role's own window, and the practice note ---
        window: dict[str, object] = {**_plan("7", []), "mode": "none", "tree": root}
        crewed: dict[str, object] = dict(window)
        crewed["workers"] = _plan("7")["workers"]
        ok, detail = refused(_writer(directory, root, json.dumps(crewed)), "still names workers")
        check_that("a window plan naming workers is refused", ok, detail)
        moded: dict[str, object] = dict(window)
        moded["mode"] = "sometimes"
        ok, detail = refused(_writer(directory, root, json.dumps(moded)), "none of")
        check_that("a plan whose mode is outside the alternation is refused", ok, detail)
        write(directory, root, "7", "plan", json.dumps(window))
        write(directory, root, "7", "research", "read a.txt; nothing unestablished")
        note = os.path.join(where, "note.json")
        cites = f"Practices: the item's note\n{ONE_STEP}"
        ok, detail = refused(lambda: write(directory, root, "7", "implementation", cites, note),
                             "no practice note is kept")
        check_that("⛔ an implementation plan kept before the practice note is refused", ok,
                   detail)
        with open(note, "w", encoding="utf-8") as handle:
            handle.write("{}\n")
        ok, detail = refused(lambda: write(directory, root, "7", "implementation",
                                           ONE_STEP, note), "cites no practice note")
        check_that("an implementation plan that cites no practice note is refused", ok, detail)
        for against, where_it_is in (("specification", "docs/spec.md"), ("check", "lint.toml")):
            open_note: reader.Block = {"conflicts": [{
                "entry": "Speak GraphQL", "against": against, "where": where_it_is,
                "says": "only REST"}]}
            with open(note, "w", encoding="utf-8") as handle:
                json.dump(open_note, handle)
            ok, detail = refused(lambda: write(directory, root, "7", "implementation", cites,
                                               note), "waits for the person")
            check_that(f"⛔ a practice that contradicts a {against} stops the plan, both texts "
                       "named", ok and "Speak GraphQL" in detail and "only REST" in detail,
                       detail)
        answered_note: reader.Block = {"conflicts": [{
            "entry": "Speak GraphQL", "against": "check", "where": "lint.toml",
            "says": "only REST", "answer": "the practice holds"}]}
        with open(note, "w", encoding="utf-8") as handle:
            json.dump(answered_note, handle)
        write(directory, root, "7", "implementation", cites, note)
        _with_tests(directory, root)
        check_that("all four documents kept in the role's own window read as holding",
                   read(directory, root, "7").get("holds") is True)
        write(directory, root, "7", "plan", json.dumps(window))
        write(directory, root, "7", "research", "read a.txt")
        write(directory, root, "7", "implementation", ONE_STEP, None)
        _with_tests(directory, root)
        check_that("where § 59's step does not run, no note is asked of the plan",
                   read(directory, root, "7").get("holds") is True)

        # --- the implementation plan's step form ---
        for name, text, fragment in (
            ("a plan naming no step", "edit a.txt somewhere", "names no step"),
            ("a step naming no file", "1. edit a.txt — Check: git show reads it",
             "step 1 names no file"),
            ("a step naming no check", "1. edit a.txt — Files: a.txt", "step 1 names no check"),
            ("a later step naming neither", f"{ONE_STEP}\n2) and then b.txt",
             "step 2 names no file and no check"),
            ("a sub-numbered step", f"{ONE_STEP}\n2.1. rewrite the parser", "step 2.1 names"),
            ("a step behind a list marker", f"{ONE_STEP}\n- 3. add the tests", "step 3 names"),
            ("a step behind a heading", f"{ONE_STEP}\n### 4. wire the hook", "step 4 names"),
            ("a bold step", f"{ONE_STEP}\n**5.** and the docs", "step 5 names"),
        ):
            ok, detail = refused(partial(write, directory, root, "7", "implementation", text,
                                         None), fragment)
            check_that(f"⛔ {name} is refused, the step named", ok, detail)
        whole = (f"{ONE_STEP}\n"
                 "2. add b.txt — Files: b.txt — Check: `git ls-files b.txt` lists it")
        write(directory, root, "7", "implementation", whole, None)
        check_that("a plan whose every step names its files and its check is kept",
                   _read_text(os.path.join(directory, FILES["implementation"])) == whole)

        # --- a planner's draft ---
        drafted = draft(directory, "plan.json", "{'a': '$(x)'}\nline two")
        check_that("a draft is kept under the item's drafts directory, outside the tree",
                   drafted["path"] == os.path.join(directory, DRAFTS, "plan.json")
                   and _read_text(str(drafted["path"])) == "{'a': '$(x)'}\nline two",
                   str(drafted))
        for name, fragment in (("../escape", "one path segment"), ("a/b", "one path segment"),
                               (".hidden", "one path segment")):
            ok, detail = refused(partial(draft, directory, name, "text"), fragment)
            check_that(f"⛔ a draft named {name!r} is refused", ok, detail)
        ok, detail = refused(lambda: draft(directory, "empty.md", "  \n"), "empty")
        check_that("an empty draft is refused", ok, detail)
        short = str(draft(directory, "short.md", "1. edit a.txt")["path"])
        ok, detail = refused(partial(write, directory, root, "7", "implementation",
                                     _read_text(short), None, source=short), "names no file")
        check_that("⛔ a refused document's draft stays, to be fixed",
                   ok and os.path.isfile(short), detail)
        spent = str(draft(directory, "research.md", "what was read")["path"])
        drop_draft(directory, spent)
        check_that("⛔ the draft of a document kept before the last goes, and no other draft does",
                   not os.path.exists(spent) and os.path.isfile(short))
        elsewhere = os.path.join(where, "mine.md")
        _replace(elsewhere, whole)
        drop_draft(directory, elsewhere)
        check_that("⛔ a document handed over from outside the drafts is not removed, and takes no "
                   "draft with it", os.path.isfile(elsewhere) and os.path.isfile(short))
        linked, link = str(draft(directory, "linked.md", "x")["path"]), elsewhere + ".link"
        os.symlink(linked, link)
        drop_draft(directory, link)
        check_that("⛔ a draft handed over through a link is the file removed, never the link",
                   os.path.islink(link) and not os.path.exists(linked))
        waiting = str(draft(directory, "tests.json", "{}")["path"])
        drafted_plan = str(draft(directory, "implementation.md", whole)["path"])
        write(directory, root, "7", "implementation", whole, None,
              source=drafted_plan)
        check_that("⛔ keeping the implementation plan leaves the test plan's draft, which is kept "
                   "after it",
                   not os.path.exists(drafted_plan) and os.path.isfile(waiting))
        _with_tests(directory, root, source=elsewhere)
        check_that("⛔ a test plan handed over from elsewhere clears the drafts too, and stays "
                   "where it stood",
                   os.path.isfile(elsewhere)
                   and not os.path.exists(os.path.join(directory, DRAFTS)))
        draft(directory, "left.md", "x")
        final = str(draft(directory, "tests.json", "{}")["path"])
        _with_tests(directory, root, source=final)
        check_that("⛔ the test plan ends the design stage, so every draft goes with it",
                   not os.path.exists(os.path.join(directory, DRAFTS))
                   and os.path.isfile(os.path.join(directory, FILES["tests"])))
        # --- a deeper round, and the rejected-set record ---
        quiet: reader.Block = {"orchestration": {"research": "none"}}
        deeper = decide(quiet, [], "implement", None, False, deeper=True)
        slices = [_block(one).get("slice") for one in _items(deeper.get("workers"))]
        check_that("a deeper round under `none` runs workers: code readers, the tracker and the web",
                   deeper.get("runs") is True and all(name in slices for name in DEEPER_SLICES),
                   str(deeper))
        unestimated = decide({"orchestration": {"research": "auto"}}, [], "implement", None,
                             False, deeper=True)
        check_that("a deeper round under `auto` for an item with no estimate runs workers",
                   unestimated.get("runs") is True, str(unestimated))
        filing = decide(quiet, [], "file", None, False, deeper=True)
        check_that("a deeper round runs at the filing role's point too", filing.get("runs") is True,
                   str(filing))
        ok, detail = refused(lambda: decide(quiet, [], "file", None, False), "only a deeper round")
        check_that("the filing role's point runs nothing but a deeper round", ok, detail)
        briefs: list[dict[str, object]] = [
            {"id": f"w{index}", "slice": name, "objective": "o", "boundaries": "b", "output": "f"}
            for index, name in enumerate(("code", "tracker", "web"), 1)]
        deep_plan: dict[str, object] = {**_plan("7", briefs), "mode": DEEPER, "tree": root}
        planted_idle: dict[str, object] = {**deep_plan, "workers": []}
        ok, detail = refused(_writer(directory, root, json.dumps(planted_idle)),
                             "names no worker")
        check_that("⛔ planted: a deeper round's plan that runs no worker is refused", ok, detail)
        planted_blind: dict[str, object] = {**deep_plan, "workers": briefs[:2]}
        ok, detail = refused(_writer(directory, root, json.dumps(planted_blind)), "no web")
        check_that("⛔ planted: a deeper round's plan with no web slice is refused", ok, detail)
        record_dir = os.path.join(where, "record")
        os.makedirs(record_dir)
        first_given: dict[str, object] = {
            "question": "Which store?", "options": ["Keep it in the tree", "Keep it in memory"],
            "reason": "both lose it"}
        first = json.dumps(first_given)
        reject(record_dir, first)
        ok, detail = refused(lambda: reject(record_dir, first), "outcome is not kept")
        check_that("a second rejection before the round's outcome is kept is refused", ok, detail)
        write(directory, root, "7", "plan", json.dumps(window))
        with open(os.path.join(directory, FILES[REJECTED]), "w", encoding="utf-8") as handle:
            handle.write(_read_text(os.path.join(record_dir, FILES[REJECTED])))
        ok, detail = refused(lambda: write(directory, root, "7", "plan", json.dumps(deep_plan),
                                           removes=(*PASS_DOCUMENTS, REJECTED)),
                             "rejected-set record")
        check_that("⛔ planted: a plan write that deletes the record with the research is refused",
                   ok, detail)
        write(directory, root, "7", "plan", json.dumps(deep_plan))
        survived = rejected_read(directory)
        check_that("a round-two plan leaves the round-one record whole",
                   survived.get("rejected") == ["Keep it in the tree", "Keep it in memory"]
                   and survived.get("awaits") == "outcome", str(survived))
        research_path = os.path.join(record_dir, "research.md")
        plan_path = os.path.join(record_dir, FILES["plan"])
        found = "w1 found the store under `scripts/config.py:40` and nothing else\n"
        good: dict[str, object] = {"options": [
            {"option": "Keep it in the store",
             "finding": {"what": "the store", "where": "scripts/config.py:40"}}]}
        for name, plan_mode, research_text in (
                ("an outcome with no deeper plan kept since the rejection", "none", found),):
            with open(plan_path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(_mode(plan_mode)))
            with open(research_path, "w", encoding="utf-8") as handle:
                handle.write(research_text)
            ok, detail = refused(_outcome_of(record_dir, good, research_path), "no `mode: deeper`")
            check_that(f"⛔ planted: {name} is refused", ok, detail)
        with open(plan_path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(_mode(DEEPER)))
        stale = os.path.getmtime(plan_path) - 60
        os.utime(research_path, (stale, stale))
        ok, detail = refused(_outcome_of(record_dir, good, research_path), "kept before")
        check_that("⛔ planted: research kept before the rejection is refused", ok, detail)
        with open(research_path, "w", encoding="utf-8") as handle:
            handle.write(found)
        outcomes: dict[str, tuple[dict[str, object], str]] = {
            "an outcome with no option and no dead end": ({}, "no option outside"),
            "a rejected option again, case and spacing changed": (
                {"options": [{"option": "keep  it IN the tree",
                              "finding": {"what": "x", "where": "scripts/config.py:40"}}]},
                "rejected"),
            "an option citing no finding": ({"options": [{"option": "Keep it in the store"}]},
                                            "cites no finding"),
            "an option citing a finding this round's research does not name": (
                {"options": [{"option": "Keep it in the store",
                              "finding": {"what": "x", "where": "elsewhere.py:1"}}]},
                "nothing this round kept"),
            "a dead end naming no search": ({"dead_end": {"searched": [], "question": "Which?"}},
                                            "names no search"),
            "a dead end whose question offers a rejected option": (
                {"dead_end": {"searched": ["scripts/"], "question":
                              "Should it Keep it in memory after all?"}}, "offers the rejected"),
        }
        for name, (given, fragment) in outcomes.items():
            ok, detail = refused(_outcome_of(record_dir, given, research_path), fragment)
            check_that(f"⛔ planted: {name} is refused", ok, detail)
        dead: dict[str, object] = {"dead_end": {
            "searched": ["scripts/config.py", "tracker: 'store'"],
            "question": "Should it keep it in memoryless mode, or which direction is missing?"}}
        kept_dead = outcome(record_dir, json.dumps(dead), research_path)
        check_that("a dead end naming its searches, its question carrying a rejected option's "
                   "words only inside others, is admitted", kept_dead.get("ends") == "dead_end",
                   str(kept_dead))
        second_given: dict[str, object] = {"question": "Which?", "options": ["A third way"],
                                           "reason": None}
        reject(record_dir, json.dumps(second_given))
        with open(plan_path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(_mode(DEEPER)))
        with open(research_path, "w", encoding="utf-8") as handle:
            handle.write(found)
        kept_good = outcome(record_dir, json.dumps(good), research_path)
        check_that("an option outside the rejected set citing this round's finding is admitted",
                   kept_good.get("ends") == "options", str(kept_good))
        session_store = session_dir(where, root, "file", "s-1")
        os.makedirs(session_store)
        reject(session_store, first)
        check_that("a record kept against the role and the session reads back for the next question",
                   rejected_read(session_dir(where, root, "file", "s-1")).get("rejected")
                   == ["Keep it in the tree", "Keep it in memory"])
        reports = os.path.join(where, "round-reports")
        os.makedirs(reports)
        ok, detail = refused(_outcome_of(session_store, good, None, reports),
                             "no worker's report")
        check_that("⛔ planted: a session-scope outcome with no worker's report since the "
                   "rejection is refused", ok, detail)
        with open(os.path.join(reports, "a1.json"), "w", encoding="utf-8") as handle:
            report: dict[str, object] = {"worker": "w1", "findings": [
                {"what": "the store", "where": "scripts/config.py:40"}]}
            handle.write(json.dumps(report))
        sourceless: dict[str, object] = {"options": [
            {"option": "In the store", "finding": {"what": "remembered", "where": "?"}}]}
        ok, detail = refused(_outcome_of(session_store, sourceless, None, reports),
                             "nothing this round kept")
        check_that("⛔ planted: a session-scope option citing a source no report names is refused",
                   ok, detail)
        kept_session = outcome(session_store, json.dumps(good), None, reports)
        check_that("a session-scope option citing a worker's report is admitted",
                   kept_session.get("ends") == "options", str(kept_session))

    import _frozen_suite
    import _test_plan_suite

    _test_plan_suite.cases(check_that)
    _frozen_suite.cases(check_that)
    import corrections
    import item_sections

    with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two, \
            tempfile.TemporaryDirectory() as three:
        corrections.suite(
            check_that,
            item_sections._a_project(one),
            item_sections._a_project(two, carrier_none=True),
            item_sections._a_project(three, addendum="Added {date}"))
    with tempfile.TemporaryDirectory() as where:
        root = _scratch_repository(where)
        directory = os.path.join(where, "kept")
        handbacks = os.path.join(where, "handbacks")
        os.makedirs(handbacks)

        def implementing() -> Callable[[], object]:
            return lambda: write(directory, root, "7", "implementation", ONE_STEP,
                                 handbacks=handbacks)

        planned = {**_plan("7", []), "mode": "none", "tree": root}
        write(directory, root, "7", "plan", json.dumps(planned))
        write(directory, root, "7", "research", "what was read", handbacks=handbacks)
        path = os.path.join(directory, FILES[CORRECTIONS])
        document = {"item": "7", "condition": {"outcome": "Outcome",
                                               "acceptance": "Acceptance check"},
                    "corrections": [{"old": "`lib/old_test.py`", "new": "`lib/new_test.py`",
                                     "where": "lib/new_test.py:1", "changes": "criterion"}]}
        with tempfile.TemporaryDirectory() as project:
            bare = item_sections._a_project(project, carrier_none=True)
            corrections.add(path, bare, "7", corrections.SAMPLE, document)
            check_that("⛔ the implementation plan is refused while a correction is open",
                       *refused(implementing(), "the person has not answered"))
            write(directory, root, "7", "plan", json.dumps(planned))
            write(directory, root, "7", "research", "what was read", handbacks=handbacks)
            check_that("a new plan leaves the record of corrections in place",
                       len(corrections.open_entries(corrections.load(path))) == 1)
            check_that("⛔ and a plan whose keeping would clear it is refused", *refused(
                lambda: write(directory, root, "7", "plan", json.dumps(planned),
                              removes=(*PASS_DOCUMENTS, CORRECTIONS)), "record of corrections"))
            corrections.answer(path, None, "c1", corrections.DECLINED, "leave it", "a person")
            implementing()()
            _with_tests(directory, root)
            held = read(directory, root, "7", handbacks)
            check_that("one the person declined lets the plan through, and the documents hold",
                       held["holds"] is True and held["corrections"] == [], str(held))
            again = {**document, "corrections": [{
                "old": "`lib/old.py`", "new": "`lib/new.py`", "where": "lib/new.py:1",
                "changes": "fact"}]}
            corrections.add(path, bare, "7", corrections.SAMPLE, again)
            held = read(directory, root, "7", handbacks)
            check_that("⛔ a correction found after the plan was kept stops the documents holding",
                       held["holds"] is False and "not written yet" in str(held["corrections"]),
                       str(held))
            check_that("⛔ and a fact not written yet refuses the plan as well",
                       *refused(implementing(), "not written yet"))
            check_that("⛔ and the test plan with it",
                       *refused(lambda: _with_tests(directory, root), "not written yet"))
            corrections.write(path, corrections.FakeTracker(corrections.SAMPLE), bare, "7",
                              stated={"outcome": "Outcome", "acceptance": "Acceptance check"})
            implementing()()
        import handback

        handed: dict[str, object] = {"worker": "planner", "findings": [], "corrections": [
            {"old": "a line nobody kept", "new": "x", "where": "y", "changes": "fact"}]}
        reported_at = os.path.join(handbacks, "one.json")
        _replace(reported_at, json.dumps(handed))
        from_tree: dict[str, object] = {"tree": root}
        _replace(reported_at[:-len(".json")] + handback.RECORD, json.dumps(from_tree))
        check_that("⛔ a correction a planner reported and nobody kept refuses the plan",
                   *refused(implementing(), "a line nobody kept"))
        _replace(path, "not a record")
        try:
            read(directory, root, "7", handbacks)
            unreadable = "it was read"
        except Unreadable as error:
            unreadable = str(error)
        check_that("⛔ a record of corrections that cannot be read is named, never passed over",
                   "could not be read" in unreadable, unreadable)

    planner_may = f"python3 {os.path.join(HERE, 'research.py')} "
    for operation, who, admitted_to in (
            ("correction --item 7 --file x", PLANNER, True), ("corrections --item 7", PLANNER, True),
            ("corrections --item 7", WORKER, True), ("correction --item 7 --file x", WORKER, False),
            ("answer-correction --item 7 --id c1", PLANNER, False),
            ("write-corrections --item 7", PLANNER, False)):
        why = refusal(planner_may + operation, here, agent=who)
        check_that(f"{'' if admitted_to else '⛔ '}`{operation.split()[0]}` is "
                   f"{'admitted to' if admitted_to else 'refused to'} {who}",
                   (why is None) is admitted_to, str(why))

    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


def _with_tests(directory: str, root: str, source: str | None = None) -> None:
    keep_condition(directory, root, "7", "acceptance", ["a.txt is edited"], "none", None, None)
    planned: dict[str, object] = {
        "format": 1, "item": "7", "no_suite": "planted", "criteria": [
            {"id": "c1", "text": "a.txt is edited", "units": [{"checks": "the edit is there"}]}]}
    write(directory, root, "7", "tests", json.dumps(planned),
          suite={"stated": False, "reason": "planted"}, source=source)


def _mode(mode: str) -> dict[str, object]:
    """A plan document carrying only its mode, which is all `outcome` reads of it."""
    return {"mode": mode}


def _outcome_of(directory: str, given: dict[str, object], research: str | None,
                handbacks: str | None = None) -> Callable[[], object]:
    """An outcome for the suite to hand `refused`, bound now rather than when it runs."""
    return lambda: outcome(directory, json.dumps(given), research, handbacks)
# An implementation plan of one step in the form: the file it writes and the check.
ONE_STEP = "1. edit a.txt — Files: a.txt — Check: `git show HEAD:a.txt` reads the edit"


def _writer(directory: str, root: str, text: str) -> Callable[[], object]:
    """A plan write for the suite to hand `refused`, bound now rather than when it runs."""
    return lambda: write(directory, root, "7", "plan", text)


class _Sink:
    """A stream the guard writes its answer to, kept for the suite to read."""

    def __init__(self) -> None:
        self.text = ""

    def write(self, text: str) -> int:
        self.text += text
        return len(text)


class _Source:
    """A stream holding one payload, for the suite to hand the guard."""

    def __init__(self, text: str) -> None:
        self.text = text

    def read(self) -> str:
        return self.text


def _answer_text(text: str) -> str:
    out = _Sink()
    hook(_Source(text), out)
    return out.text


def _crashing(payload: dict[str, object]) -> object:
    """The guard's answer where reading the call raised, standing in for any failure in it."""
    def explode(payload: dict[str, object], scripts: str) -> dict[str, object]:
        raise RuntimeError("planted")

    out = _Sink()
    hook(_Source(json.dumps(payload)), out, answer=explode)
    if not out.text:
        return {}
    loaded: object = json.loads(out.text)
    return loaded


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
